"""Per-symbol, per-session orchestration: build the persistent-CRT
lifecycle and the D1/H4 FVG catalogs once, then evaluate Control
(`pcrt.session.evaluate_session_arm_b`, unmodified) and Variant
(`fvgsel.session.evaluate_session_variant`) for every scheduled 09:00
session in range.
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
PCRT_ROOT = REPO_ROOT / "research" / "crt-persistent-1d-bias-09am"
FVGF_ROOT = REPO_ROOT / "research" / "crt-fvg-touch-filter-09am"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT, RAZA_H4FVG_ROOT, NKL_ROOT, PCRT_ROOT, FVGF_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from primitives.fvg import detect_fvgs  # noqa: E402
from primitives.swing import detect_swings  # noqa: E402

from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

from raza_h4fvg.trading_calendar import is_scheduled_9am_session  # noqa: E402

from nkl.bias_htf import build_daily_candles, trading_days_covered  # noqa: E402

from pcrt.daily_crt_lifecycle import build_lifecycle  # noqa: E402
from pcrt.session import evaluate_session_arm_b  # noqa: E402

from fvgf.zones import build_daily_ohlc_series  # noqa: E402

from fvgsel.session import evaluate_session_variant  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
ONE_DAY = timedelta(days=1)
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
START_DATE = datetime(2015, 1, 1)  # same standing scope decision as the rest of this research line


def build_common(symbol: str):
    """Everything S2-S4 needs, built once per symbol: the M15 series,
    swings, the CRT lifecycle, the trading-day schedule, and the D1/H4
    FVG catalogs. Returned as a dict so both the real run and the
    chart-selection validation (S8) share one construction path."""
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

    d1_series = build_daily_ohlc_series(m15_timestamps, m15.candles, trading_days)
    h4_fvgs = detect_fvgs(h4, config.fvg)
    d1_fvgs = detect_fvgs(d1_series, config.fvg)

    return {
        "h4": h4, "m15": m15, "config": config, "swings": swings, "indices": indices,
        "trading_days": trading_days, "crts": crts, "d1_series": d1_series,
        "h4_fvgs": h4_fvgs, "d1_fvgs": d1_fvgs, "first_day": first_day, "last_day": last_day,
    }


def run_symbol(symbol: str, start_date=START_DATE, end_date=None) -> dict:
    ctx = build_common(symbol)
    m15, config, swings, indices = ctx["m15"], ctx["config"], ctx["swings"], ctx["indices"]
    trading_days, crts = ctx["trading_days"], ctx["crts"]
    h4, d1_series, h4_fvgs, d1_fvgs = ctx["h4"], ctx["d1_series"], ctx["h4_fvgs"], ctx["d1_fvgs"]
    m15_timestamps = [c.timestamp for c in m15.candles]

    sessions: dict[str, dict] = {}
    day = ctx["first_day"]
    while day <= ctx["last_day"]:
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
        session_day_index = bisect.bisect_left(trading_days, current_day)

        control = evaluate_session_arm_b(m15, current_open_ts, crts, k_0900, config, swings, indices)
        variant = evaluate_session_variant(
            m15, current_open_ts, crts, k_0900, config, swings, indices, session_day_index, trading_days,
            h4_fvgs, h4, d1_fvgs, d1_series,
        )

        sessions[day_key] = {"control": asdict(control), "variant": asdict(variant)}

    return {"symbol": symbol, "sessions": sessions, "n_h4_fvgs": len(h4_fvgs), "n_d1_fvgs": len(d1_fvgs)}
