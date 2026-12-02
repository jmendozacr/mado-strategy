"""Per-symbol, per-session orchestration: build the full persistent-CRT
lifecycle once (from the symbol's own first available M15 bar, S8's
warm-up), then evaluate both arms for every scheduled 09:00 session in
range -- Arm A by calling `nkl.session.evaluate_session` with
`raza_h4fvg.daily_bias.daily_bias_for_session` (imported, unmodified, per
the protocol's read-only boundary), Arm B via this lab's own
`evaluate_session_arm_b`.
"""
from __future__ import annotations

import bisect
import sys
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
NKL_ROOT = REPO_ROOT / "research" / "crt-sweep-no-key-level-09am"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT, RAZA_H4FVG_ROOT, NKL_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from primitives.swing import detect_swings  # noqa: E402

from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

from raza_h4fvg.daily_bias import daily_bias_for_session  # noqa: E402
from raza_h4fvg.trading_calendar import is_scheduled_9am_session  # noqa: E402

from nkl.bias_htf import build_daily_candles, trading_days_covered  # noqa: E402
from nkl.session import evaluate_session as evaluate_session_arm_a  # noqa: E402

from pcrt.daily_crt_lifecycle import build_lifecycle  # noqa: E402
from pcrt.session import evaluate_session_arm_b  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
ONE_DAY = timedelta(days=1)
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
START_DATE = datetime(2015, 1, 1)  # same standing scope decision as the rest of this research line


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
    crts = build_lifecycle(trading_days, daily_candles, m15.candles, m15_timestamps)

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

        k_0900 = bisect.bisect_left(m15_timestamps, current_open_ts)

        bias_1d = daily_bias_for_session(m15_timestamps, m15.candles, current_day)
        outcome_a = evaluate_session_arm_a(
            m15, current_open_ts, bias_1d.bias, bias_1d.reason, config, swings, indices,
            bias_source="1d" if bias_1d.bias is not None else None,
        )
        outcome_b = evaluate_session_arm_b(m15, current_open_ts, crts, k_0900, config, swings, indices)

        sessions[day_key] = {"arm_a": asdict(outcome_a), "arm_b": asdict(outcome_b)}

    crt_records = [
        {
            "crt_id": c.crt_id, "direction": c.direction, "c1_date": c.c1_date.isoformat(),
            "c2_date": c.c2_date.isoformat(), "activation_index": c.activation_index,
            "target": c.target, "protected_level": c.protected_level, "resolution": c.resolution,
            "resolved_at_index": c.resolved_at_index, "tracking_gap": c.tracking_gap,
        }
        for c in crts
    ]
    return {"symbol": symbol, "sessions": sessions, "crts": crt_records}
