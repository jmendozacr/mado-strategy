"""S2-S5: five-session age limit (schedule-only index), direction +
price-location eligibility (no distance buffer), newest-qualifying-
zone-per-timeframe selection, and the opening-inside-a-zone touch
state machine.
"""
from __future__ import annotations

import bisect
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
for _path in (DETECTOR_ROOT, AUDIT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.candle import OHLCSeries  # noqa: E402
from primitives.fvg import FVG  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
MAX_AGE_SESSIONS = 5


@dataclass(frozen=True)
class SelectedZone:
    timeframe: str  # "D1" / "H4"
    start_index: int
    end_index: int
    formation_closed_at: datetime  # the TRUE close instant (open + duration), never the open
    top: float
    bottom: float
    direction: str
    age_sessions: int
    location_category: str  # "between" / "straddling" / "beyond"
    already_filled_before_0900: bool


def formation_trading_day_index(closed_at: datetime, trading_days: list[date]) -> int | None:
    """S2: the scheduled trading day (never a data-availability-conditioned
    one) whose calendar date matches the formation candle's own TRUE close
    instant, converted to its NY calendar date. `None` only if that date is
    somehow not itself a scheduled day (should not occur for real feed
    data; guarded rather than assumed)."""
    ny_date = closed_at.replace(tzinfo=_UTC).astimezone(_NY).date()
    idx = bisect.bisect_left(trading_days, ny_date)
    if idx < len(trading_days) and trading_days[idx] == ny_date:
        return idx
    return None


def _location_category(
    direction: str, zone_top: float, zone_bottom: float, open_price: float, reference_high: float, reference_low: float,
) -> str | None:
    """S3: eligibility (no distance buffer) + the three mutually exclusive
    descriptive categories, relative to the swept edge only."""
    if direction == "bearish":
        if not (zone_top > open_price):
            return None
        if zone_top <= reference_high:
            return "between"
        if zone_bottom < reference_high < zone_top:
            return "straddling"
        return "beyond"
    if not (zone_bottom < open_price):
        return None
    if zone_bottom >= reference_low:
        return "between"
    if zone_bottom < reference_low < zone_top:
        return "straddling"
    return "beyond"


def _h4_close_instant(candle) -> datetime:
    """The production H4 series' own `.timestamp` is each candle's OPEN
    (the whole codebase's convention, `causal_intrabar.available_at`
    adds the duration to reach the close)."""
    return ci.available_at(candle, ci.H4_DURATION)


def _d1_close_instant(candle) -> datetime:
    """`fvgf.zones.build_daily_ohlc_series` sets each D1 candle's own
    `.timestamp` to its CLOSE directly (not its open) -- using
    `available_at` here would double-count the 24h duration and could
    push a Friday close onto a Saturday, silently failing
    `formation_trading_day_index`. Verified, not assumed: this is the
    bug this function exists to avoid re-introducing."""
    return candle.timestamp


def select_zones(
    direction: str, current_open_ts: datetime, session_day_index: int, trading_days: list[date],
    open_price: float, reference_high: float, reference_low: float,
    h4_fvgs: list[FVG], h4_series: OHLCSeries, d1_fvgs: list[FVG], d1_series: OHLCSeries,
) -> list[SelectedZone]:
    """S1-S4: known-by-09:00, age<=5, direction+location eligible, newest
    per timeframe -- at most one D1 and one H4 zone, frozen at 09:00."""
    sources = (
        ("H4", h4_fvgs, h4_series, _h4_close_instant),
        ("D1", d1_fvgs, d1_series, _d1_close_instant),
    )
    selected: list[SelectedZone] = []
    for timeframe, fvgs, origin_series, close_instant in sources:
        best: tuple[datetime, FVG, int, str, bool] | None = None
        for f in fvgs:
            if f.direction != direction:
                continue
            origin_candle = origin_series.candles[f.end_index]
            closed_at = close_instant(origin_candle)
            if not (closed_at < current_open_ts):
                continue  # not yet known at 09:00
            j = formation_trading_day_index(closed_at, trading_days)
            if j is None:
                continue
            age = session_day_index - j
            if not (0 <= age <= MAX_AGE_SESSIONS):
                continue
            category = _location_category(direction, f.top, f.bottom, open_price, reference_high, reference_low)
            if category is None:
                continue
            already_filled = (
                f.fill_status == "filled"
                and close_instant(origin_series.candles[f.fill_index]) < current_open_ts
            )
            if best is None or closed_at > best[0]:
                best = (closed_at, f, age, category, already_filled)
        if best is not None:
            closed_at, f, age, category, already_filled = best
            selected.append(SelectedZone(
                timeframe=timeframe, start_index=f.start_index, end_index=f.end_index,
                formation_closed_at=closed_at, top=f.top, bottom=f.bottom, direction=f.direction,
                age_sessions=age, location_category=category, already_filled_before_0900=already_filled,
            ))
    return selected


def _overlaps(bar, zone: SelectedZone) -> bool:
    return bar.high >= zone.bottom and bar.low <= zone.top


def valid_touch_index(zone: SelectedZone, m15_candles: tuple, window: tuple[int, int]) -> int | None:
    """S5: if the window's own first bar already overlaps the zone, a
    valid touch requires an observable EXIT followed by a RE-ENTRY
    (opening inside never counts by itself); otherwise the first overlap
    is the valid touch directly."""
    start_idx, end_idx = window
    if _overlaps(m15_candles[start_idx], zone):
        exited = False
        for j in range(start_idx, end_idx + 1):
            if not _overlaps(m15_candles[j], zone):
                exited = True
            elif exited:
                return j
        return None
    for j in range(start_idx, end_idx + 1):
        if _overlaps(m15_candles[j], zone):
            return j
    return None


def lenient_touch_index(zone: SelectedZone, m15_candles: tuple, window: tuple[int, int]) -> int | None:
    """Diagnostic only (S5): the simpler alternative where opening inside
    counts as an immediate touch -- never used to gate anything, only to
    measure how many sessions depend on the stricter primary assumption."""
    start_idx, end_idx = window
    for j in range(start_idx, end_idx + 1):
        if _overlaps(m15_candles[j], zone):
            return j
    return None


def classify_touch_order(touch_index: int, sweep_index: int) -> str:
    """S5: whether the touch preceded the sweep, followed it, or landed
    on the exact same M15 bar (OHLC alone cannot say which happened
    first within one bar) -- recorded, never gated."""
    if touch_index < sweep_index:
        return "touch_before_sweep"
    if touch_index > sweep_index:
        return "sweep_before_touch"
    return "same_bar_unresolved"


def session_touch(
    zones: list[SelectedZone], m15_candles: tuple, window: tuple[int, int],
) -> tuple[int | None, tuple[str, ...], int | None]:
    """Returns (strict touch_index, timeframes touched at that bar, lenient
    touch_index diagnostic) -- the session's own touch is the EARLIER of
    the selected zones' own valid touch indices."""
    valid = {z.timeframe: valid_touch_index(z, m15_candles, window) for z in zones}
    lenient_vals = [v for v in (lenient_touch_index(z, m15_candles, window) for z in zones) if v is not None]
    lenient = min(lenient_vals) if lenient_vals else None

    candidates = [(idx, tf) for tf, idx in valid.items() if idx is not None]
    if not candidates:
        return None, (), lenient
    touch_index = min(idx for idx, _ in candidates)
    timeframes = tuple(sorted(tf for idx, tf in candidates if idx == touch_index))
    return touch_index, timeframes, lenient
