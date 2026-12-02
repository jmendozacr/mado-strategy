"""S0-S1: FVG zone construction (D1 and H4, `detect_fvgs` reused verbatim
on each), "known by 09:00" eligibility, and the window touch scan.
"""
from __future__ import annotations

import bisect
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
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
from core.candle import Candle, OHLCSeries  # noqa: E402
from core.config import FVGConfig  # noqa: E402
from primitives.fvg import FVG, detect_fvgs  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
DAILY_DURATION = timedelta(hours=24)
DAILY_EXPECTED_COUNT = 96


def _daily_open_utc(trading_day: date) -> datetime:
    """17:00 NY close -> open is 17:00 NY the single preceding calendar
    day -- same convention as every other daily-candle builder in this
    research line (`raza_h4fvg.daily_bias`, `nkl.bias_htf`)."""
    open_date = trading_day - timedelta(days=1)
    local = datetime(open_date.year, open_date.month, open_date.day, 17, tzinfo=_NY)
    return local.astimezone(_UTC).replace(tzinfo=None)


def build_daily_ohlc_series(
    m15_timestamps: list[datetime], m15_candles: tuple, trading_days: list[date],
) -> OHLCSeries:
    """One 17:00-NY-close `Candle` per scheduled trading day (96 complete
    M15 bars required); a day with incomplete M15 coverage is DROPPED
    from the series entirely (FVG formation needs a dense, gap-free
    index -- unlike the bias/CRT lifecycle, which tracks `None` slots
    explicitly, a missing daily candle here simply cannot participate in
    any 3-candle gap, so there is nothing to track)."""
    candles = []
    for day in trading_days:
        open_ts = _daily_open_utc(day)
        close_ts = open_ts + DAILY_DURATION
        start = bisect.bisect_left(m15_timestamps, open_ts)
        end = bisect.bisect_left(m15_timestamps, close_ts)
        bucket = m15_candles[start:end]
        if len(bucket) != DAILY_EXPECTED_COUNT:
            continue
        candles.append(Candle(
            timestamp=close_ts, open=bucket[0].open,
            high=max(c.high for c in bucket), low=min(c.low for c in bucket), close=bucket[-1].close,
        ))
    return OHLCSeries(candles=tuple(candles), instrument="", timeframe="D_NY17")


@dataclass(frozen=True)
class KnownZone:
    timeframe: str  # "D1" / "H4"
    start_index: int
    end_index: int
    origin_closed_at: datetime
    top: float
    bottom: float
    direction: str


def known_zones_at(
    fvgs: list[FVG], origin_series: OHLCSeries, instant: datetime, direction: str, timeframe: str,
    duration: timedelta,
) -> list[KnownZone]:
    """S1: a zone is known at `instant` once its own `end_index` candle
    has closed (`causal_intrabar.available_at`, the same function
    `raza_h4fvg.h4_setup.known_fvgs_at` already uses for H4 -- generalized
    here to accept either timeframe's own candle duration, never a
    second implementation of the "known by" rule)."""
    out = []
    for fvg in fvgs:
        if fvg.direction != direction:
            continue
        origin_candle = origin_series.candles[fvg.end_index]
        if ci.available_at(origin_candle, duration) < instant:
            out.append(KnownZone(
                timeframe=timeframe, start_index=fvg.start_index, end_index=fvg.end_index,
                origin_closed_at=origin_candle.timestamp, top=fvg.top, bottom=fvg.bottom,
                direction=fvg.direction,
            ))
    return out


def first_touch_index(
    zones: list[KnownZone], m15_candles: tuple, window: tuple[int, int],
) -> tuple[int | None, tuple[str, ...]]:
    """S3: the first M15 bar (wick-inclusive overlap, boundary-inclusive --
    same convention as `core.candle.first_overlap_index`, and the window's
    own first bar counts if it already overlaps, S1.4) within `window`
    touching ANY of `zones`. Returns `(touch_index, timeframes_touched)` --
    every distinct timeframe touched AT that exact bar (for the
    D1_only/H4_only/both label, S4), never just the first zone matched.
    """
    start_idx, end_idx = window
    for j in range(start_idx, end_idx + 1):
        bar = m15_candles[j]
        touched_timeframes = {
            z.timeframe for z in zones if bar.high >= z.bottom and bar.low <= z.top
        }
        if touched_timeframes:
            return j, tuple(sorted(touched_timeframes))
    return None, ()
