"""S10-S12: 2D/3D CRT bias construction (fixed trading-day-index grouping,
frozen before any outcome is inspected) and Version A/B resolution.

Generalizes `raza_h4fvg.daily_bias_for_session`'s own rule (adjacent-pair
sweep + close-inside, S1) to 2-day and 3-day groups of the SAME daily
candles, instead of inventing a different persistence model per timeframe.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
for _path in (AUDIT_ROOT, RAZA_H4FVG_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from raza_h4fvg.candles import classify_sweep_and_close, complete_candle_with_close  # noqa: E402
from raza_h4fvg.daily_bias import DAILY_DURATION, DAILY_EXPECTED_COUNT  # noqa: E402
from raza_h4fvg.trading_calendar import is_scheduled_9am_session, previous_trading_day  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")


def _daily_open_utc(close_date: date) -> datetime:
    """Same convention as `raza_h4fvg.daily_bias.daily_bias_for_session`'s
    own `_daily_open_utc(close_today - timedelta(days=1))` call: the candle
    that CLOSES at 17:00 NY on `close_date` OPENS at 17:00 NY on the single
    preceding CALENDAR day (never two days back, and never a trading-day
    step -- for a Monday close that is Sunday, the documented FX week-open).
    Reimplemented as this one-liner rather than importing a private symbol
    across labs."""
    open_date = close_date - timedelta(days=1)
    local = datetime(open_date.year, open_date.month, open_date.day, 17, tzinfo=_NY)
    return local.astimezone(_UTC).replace(tzinfo=None)


@dataclass(frozen=True)
class DailyCandle:
    close_date: date  # the trading day this candle's own 17:00 NY close belongs to
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class HTFBiasResult:
    bias: str | None  # "bullish" / "bearish" / None
    reason: str  # "OK" / "MISSING_DATA" / "NO_SWEEP" / "DOUBLE_SWEEP" / "NOT_INSIDE"


def trading_days_covered(first_day: date, last_day: date) -> list[date]:
    """Every scheduled (Mon-Fri) NY calendar date in `[first_day, last_day]`,
    in order -- the fixed index S10 groups 2D/3D candles over."""
    days = []
    d = first_day
    while d <= last_day:
        if is_scheduled_9am_session(d):
            days.append(d)
        d += timedelta(days=1)
    return days


def build_daily_candles(
    m15_timestamps: list[datetime], m15_candles: tuple, trading_days: list[date],
) -> list[DailyCandle | None]:
    """One slot per `trading_days` entry (`None` if that day's own 17:00-NY-
    close daily candle, 96 M15 bars, cannot be fully reconstructed)."""
    out = []
    for d in trading_days:
        c = complete_candle_with_close(
            m15_timestamps, m15_candles, _daily_open_utc(d), DAILY_DURATION, DAILY_EXPECTED_COUNT,
        )
        out.append(DailyCandle(d, c.high, c.low, c.close) if c is not None else None)
    return out


def group_candles(daily: list[DailyCandle | None], group_size: int) -> list[DailyCandle | None]:
    """Fixed, non-overlapping groups of `group_size`, in trading-day-index
    order, starting at index 0 -- a group is `None` (MISSING_DATA) if ANY
    member day is `None`. A trailing partial group (fewer than `group_size`
    days left) is dropped, never silently padded."""
    groups = []
    n = len(daily)
    for i in range(0, n - group_size + 1, group_size):
        members = daily[i:i + group_size]
        if any(m is None for m in members):
            groups.append(None)
        else:
            groups.append(DailyCandle(
                close_date=members[-1].close_date,
                high=max(m.high for m in members), low=min(m.low for m in members),
                close=members[-1].close,
            ))
    return groups


def _bias_for_pair(prev: DailyCandle | None, curr: DailyCandle | None) -> HTFBiasResult:
    """S1's own rule (`daily_bias_for_session`'s `classify_sweep_and_close`
    branch), generalized to any two consecutive same-timeframe groups."""
    if prev is None or curr is None:
        return HTFBiasResult(None, "MISSING_DATA")
    close_position, sweep_side = classify_sweep_and_close(prev.high, prev.low, curr.high, curr.low, curr.close)
    if close_position != "INSIDE":
        return HTFBiasResult(None, "NOT_INSIDE")
    if sweep_side == "LOW_ONLY":
        return HTFBiasResult("bullish", "OK")
    if sweep_side == "HIGH_ONLY":
        return HTFBiasResult("bearish", "OK")
    if sweep_side == "BOTH":
        return HTFBiasResult(None, "DOUBLE_SWEEP")
    return HTFBiasResult(None, "NO_SWEEP")


def bias_for_session_at_timeframe(
    groups: list[DailyCandle | None], session_date: date,
) -> HTFBiasResult:
    """The last-observable pair of `groups` (by `close_date`) strictly
    before 09:00 NY on `session_date` -- same "last observable, no
    lookahead" discipline as S1, generalized to groups instead of single
    daily candles."""
    cutoff = previous_trading_day(session_date)
    close_dates = [g.close_date if g is not None else None for g in groups]
    # bisect needs a sortable key list; close_date is monotonically
    # increasing by construction (groups are built in trading-day-index
    # order), so searching by position is equivalent to searching by date.
    idx = None
    for i, cd in enumerate(close_dates):
        if cd is not None and cd <= cutoff:
            idx = i
        elif cd is not None and cd > cutoff:
            break
    if idx is None or idx == 0:
        return HTFBiasResult(None, "MISSING_DATA")
    return _bias_for_pair(groups[idx - 1], groups[idx])


@dataclass(frozen=True)
class ResolvedBias:
    bias: str | None
    reason: str
    source: str | None  # "1d" / "2d_only" / "3d_only" / "2d_3d_agreement" / None


def resolve_version_a(bias_1d: HTFBiasResult) -> ResolvedBias:
    """S11: 1D bias only -- identical to the standalone S1 run."""
    source = "1d" if bias_1d.bias is not None else None
    return ResolvedBias(bias_1d.bias, bias_1d.reason, source)


def resolve_version_b(bias_1d: HTFBiasResult, bias_2d: HTFBiasResult, bias_3d: HTFBiasResult) -> ResolvedBias:
    """S12: every directional 1D decision is preserved unchanged; 2D/3D are
    consulted ONLY when 1D is a genuine neutral reading (`reason` not
    `MISSING_DATA`) -- a directional 1D session never even computes a
    2D/3D-sourced bias, so there is structurally no "override an active 1D
    bias" case here (that question is explicitly out of scope, S12)."""
    if bias_1d.bias is not None:
        return ResolvedBias(bias_1d.bias, bias_1d.reason, "1d")
    if bias_1d.reason == "MISSING_DATA":
        return ResolvedBias(None, "MISSING_DATA", None)

    if bias_2d.bias is not None and bias_3d.bias is not None:
        if bias_2d.bias == bias_3d.bias:
            return ResolvedBias(bias_2d.bias, "OK", "2d_3d_agreement")
        return ResolvedBias(None, "HTF_BIAS_CONFLICT", None)
    if bias_2d.bias is not None:
        return ResolvedBias(bias_2d.bias, "OK", "2d_only")
    if bias_3d.bias is not None:
        return ResolvedBias(bias_3d.bias, "OK", "3d_only")
    return ResolvedBias(None, "NO_DAILY_BIAS", None)
