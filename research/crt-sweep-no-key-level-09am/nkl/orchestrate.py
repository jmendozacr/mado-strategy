"""Per-symbol, per-session orchestration: S1 (1D bias) + S10 (2D/3D bias)
-> S11/S12 (Version A/B resolution) -> S2-S7 (`evaluate_session`, run
once per version) -> S14's identity-preservation check, for every NY
calendar date the M15 series covers.

The standalone experiment (S1-S9) IS Version A's own run -- never
duplicated: S11 is defined as identical to S1.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT, RAZA_H4FVG_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from primitives.swing import detect_swings  # noqa: E402

from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

from raza_h4fvg.daily_bias import daily_bias_for_session  # noqa: E402
from raza_h4fvg.trading_calendar import is_scheduled_9am_session  # noqa: E402

from nkl.bias_htf import (  # noqa: E402
    HTFBiasResult, bias_for_session_at_timeframe, build_daily_candles, group_candles,
    resolve_version_a, resolve_version_b, trading_days_covered,
)
from nkl.session import evaluate_session  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
ONE_DAY = timedelta(days=1)
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
START_DATE = datetime(2015, 1, 1)  # same standing scope decision as the rest of this research line


@dataclass(frozen=True)
class SessionPair:
    session_date: str
    version_a: dict
    version_b: dict
    identity_preserved: bool | None  # None when inapplicable (1D not directional, so S14 does not claim identity)


def run_symbol(symbol: str, start_date=START_DATE, end_date=None) -> dict:
    h4, m15, daily = _load_symbol_data(symbol)
    config = DetectorConfig(backtest=SYMBOL_CONFIG[symbol])
    m15_timestamps = [c.timestamp for c in m15.candles]
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]

    first_day = m15.candles[0].timestamp.replace(tzinfo=_UTC).astimezone(_NY).date()
    last_day = m15.candles[-1].timestamp.replace(tzinfo=_UTC).astimezone(_NY).date()

    trading_days = trading_days_covered(first_day, last_day)
    daily_candles = build_daily_candles(m15_timestamps, m15.candles, trading_days)
    groups_2d = group_candles(daily_candles, group_size=2)
    groups_2d_dates = [g.close_date if g is not None else None for g in groups_2d]
    groups_3d = group_candles(daily_candles, group_size=3)
    groups_3d_dates = [g.close_date if g is not None else None for g in groups_3d]

    sessions: dict[str, dict] = {}
    day = first_day
    while day <= last_day:
        current_day = day
        day = day + ONE_DAY

        if not is_scheduled_9am_session(current_day):
            continue

        current_open_ts = ci.ny_anchored_open_utc(current_day, 9)
        day_key = current_day.isoformat()
        if start_date is not None and current_open_ts < start_date:
            continue
        if end_date is not None and current_open_ts > end_date:
            continue

        bias_1d = daily_bias_for_session(m15_timestamps, m15.candles, current_day)
        bias_1d_result = HTFBiasResult(bias_1d.bias, bias_1d.reason)
        bias_2d_result = bias_for_session_at_timeframe(groups_2d, current_day)
        bias_3d_result = bias_for_session_at_timeframe(groups_3d, current_day)

        resolved_a = resolve_version_a(bias_1d_result)
        resolved_b = resolve_version_b(bias_1d_result, bias_2d_result, bias_3d_result)

        outcome_a = evaluate_session(
            m15, current_open_ts, resolved_a.bias, resolved_a.reason, config, swings, indices,
            bias_source=resolved_a.source,
        )
        outcome_b = evaluate_session(
            m15, current_open_ts, resolved_b.bias, resolved_b.reason, config, swings, indices,
            bias_source=resolved_b.source,
        )

        identity_preserved = (asdict(outcome_a) == asdict(outcome_b)) if bias_1d_result.bias is not None else None

        sessions[day_key] = asdict(SessionPair(
            session_date=day_key,
            version_a={**asdict(outcome_a), "bias_2d": bias_2d_result.bias, "bias_2d_reason": bias_2d_result.reason,
                       "bias_3d": bias_3d_result.bias, "bias_3d_reason": bias_3d_result.reason},
            version_b=asdict(outcome_b),
            identity_preserved=identity_preserved,
        ))

    return {"symbol": symbol, "sessions": sessions}
