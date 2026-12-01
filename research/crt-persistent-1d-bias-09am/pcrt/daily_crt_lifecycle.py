"""S1-S4: DailyCRT formation, resolution (target-touch vs. close-invalidation,
whichever occurs first, scanned day by day from activation), the single
bar-index liveness query, and direction resolution across every live CRT
(never a "newest wins" selection -- S0/S4).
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
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
NKL_ROOT = REPO_ROOT / "research" / "crt-sweep-no-key-level-09am"
for _path in (AUDIT_ROOT, RAZA_H4FVG_ROOT, NKL_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from raza_h4fvg.candles import classify_sweep_and_close  # noqa: E402

from nkl.bias_htf import DailyCandle  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
_TOL = 1e-9


def _daily_close_utc(trading_day: date) -> datetime:
    """17:00 NY on `trading_day` itself, converted to UTC -- the instant a
    daily candle CLOSES (distinct from `nkl.bias_htf._daily_open_utc`,
    which computes a candle's OPEN, one calendar day earlier)."""
    local = datetime(trading_day.year, trading_day.month, trading_day.day, 17, tzinfo=_NY)
    return local.astimezone(_UTC).replace(tzinfo=None)


@dataclass(frozen=True)
class DailyCRT:
    crt_id: int
    direction: str  # "bullish" / "bearish"
    c1_date: date
    c2_date: date
    activation_index: int
    target: float
    protected_level: float
    resolution: str  # "COMPLETED" / "INVALIDATED" / "LIVE_AT_DATA_END"
    resolved_at_index: int | None
    tracking_gap: bool


def detect_formations(
    daily_candles: list[DailyCandle | None], trading_days: list[date],
) -> list[tuple[int, str, date, date, float, float]]:
    """One `(c2_day_index, direction, c1_date, c2_date, target, protected_level)`
    per qualifying adjacent pair -- S1's rule, `classify_sweep_and_close`
    reused verbatim, identical geometry to the rolling rule (only what
    happens AFTER formation differs, S2)."""
    out = []
    for i in range(1, len(daily_candles)):
        c1, c2 = daily_candles[i - 1], daily_candles[i]
        if c1 is None or c2 is None:
            continue
        close_position, sweep_side = classify_sweep_and_close(c1.high, c1.low, c2.high, c2.low, c2.close)
        if close_position != "INSIDE":
            continue
        if sweep_side == "HIGH_ONLY":
            out.append((i, "bearish", trading_days[i - 1], trading_days[i], c1.low, c2.high))
        elif sweep_side == "LOW_ONLY":
            out.append((i, "bullish", trading_days[i - 1], trading_days[i], c1.high, c2.low))
    return out


def _touched(direction: str, bar_low: float, bar_high: float, target: float) -> bool:
    if direction == "bearish":
        return (target - bar_low) >= -_TOL  # bar_low <= target + _TOL, exact touch included
    return (bar_high - target) >= -_TOL  # bar_high >= target - _TOL


def _invalidating_close(direction: str, close: float, protected_level: float) -> bool:
    if direction == "bearish":
        return (close - protected_level) > _TOL  # strictly above
    return (protected_level - close) > _TOL  # strictly below


def resolve_crt(
    formation: tuple[int, str, date, date, float, float],
    daily_by_day: dict[date, DailyCandle | None],
    trading_days: list[date],
    day_close_index: dict[date, int],
    m15_candles: tuple,
    crt_id: int,
) -> DailyCRT:
    c2_day_index, direction, c1_date, c2_date, target, protected_level = formation
    activation_index = day_close_index[c2_date]
    cursor = activation_index
    tracking_gap = False

    for day in trading_days[c2_day_index + 1:]:
        day_close_idx = day_close_index[day]
        touch_idx = None
        for j in range(cursor, day_close_idx):
            bar = m15_candles[j]
            if _touched(direction, bar.low, bar.high, target):
                touch_idx = j
                break
        if touch_idx is not None:
            return DailyCRT(
                crt_id, direction, c1_date, c2_date, activation_index, target, protected_level,
                "COMPLETED", touch_idx, tracking_gap,
            )
        daily = daily_by_day.get(day)
        if daily is None:
            tracking_gap = True
        elif _invalidating_close(direction, daily.close, protected_level):
            return DailyCRT(
                crt_id, direction, c1_date, c2_date, activation_index, target, protected_level,
                "INVALIDATED", day_close_idx, tracking_gap,
            )
        cursor = day_close_idx

    return DailyCRT(
        crt_id, direction, c1_date, c2_date, activation_index, target, protected_level,
        "LIVE_AT_DATA_END", None, tracking_gap,
    )


def build_lifecycle(
    trading_days: list[date], daily_candles: list[DailyCandle | None], m15_candles: tuple, m15_timestamps: list[datetime],
) -> list[DailyCRT]:
    daily_by_day = dict(zip(trading_days, daily_candles))
    day_close_index = {d: bisect.bisect_left(m15_timestamps, _daily_close_utc(d)) for d in trading_days}
    formations = detect_formations(daily_candles, trading_days)
    return [
        resolve_crt(formation, daily_by_day, trading_days, day_close_index, m15_candles, crt_id)
        for crt_id, formation in enumerate(formations)
    ]


def live_crts_at_index(crts: list[DailyCRT], k: int) -> list[DailyCRT]:
    """S3's single liveness rule, governing both the 09:00 check and the
    confirmation-time re-check -- never a second, divergent definition."""
    return [c for c in crts if c.activation_index <= k and (c.resolved_at_index is None or k < c.resolved_at_index)]


@dataclass(frozen=True)
class ArmBBias:
    direction: str | None
    reason: str  # "OK" / "NO_ACTIVE_CRT" / "CRT_DIRECTION_CONFLICT"
    n_live_same_direction: int
    state_uncertain: bool
    live_crt_ids: tuple[int, ...]


def resolve_direction_at(crts: list[DailyCRT], k: int) -> ArmBBias:
    """S4: direction alone decides the session; multiplicity in the same
    direction is counted, never suppressed; opposing directions conflict
    and carry no bias -- never resolved by a "newest wins" guess."""
    live = live_crts_at_index(crts, k)
    bullish = [c for c in live if c.direction == "bullish"]
    bearish = [c for c in live if c.direction == "bearish"]
    state_uncertain = any(c.tracking_gap for c in live)
    if bullish and bearish:
        return ArmBBias(None, "CRT_DIRECTION_CONFLICT", 0, state_uncertain, tuple(c.crt_id for c in live))
    if bullish:
        return ArmBBias("bullish", "OK", len(bullish), state_uncertain, tuple(c.crt_id for c in bullish))
    if bearish:
        return ArmBBias("bearish", "OK", len(bearish), state_uncertain, tuple(c.crt_id for c in bearish))
    return ArmBBias(None, "NO_ACTIVE_CRT", 0, state_uncertain, ())
