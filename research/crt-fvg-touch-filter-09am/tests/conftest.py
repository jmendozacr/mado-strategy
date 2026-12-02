import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
PCRT_ROOT = REPO_ROOT / "research" / "crt-persistent-1d-bias-09am"

for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT, PCRT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.candle import Candle, OHLCSeries  # noqa: E402
from core.config import BacktestConfig, DetectorConfig  # noqa: E402

_NY = ZoneInfo("America/New_York")
M15 = timedelta(minutes=15)
_MIRROR_PIVOT = 2.02


def ny_ts(y, m, d, hour_ny):
    return ci.ny_anchored_open_utc(date(y, m, d), hour_ny)


def flat_bucket(open_ts, n, base=1.1000, flat_delta=0.0005):
    candles = []
    for i in range(n):
        candles.append(Candle(
            open_ts + i * M15, open=base, high=base + flat_delta, low=base - flat_delta, close=base,
        ))
    return candles


def override(candles, index, **kwargs):
    c = candles[index]
    fields = {"open": c.open, "high": c.high, "low": c.low, "close": c.close}
    fields.update(kwargs)
    candles[index] = Candle(c.timestamp, **fields)
    return candles


def bearish_confirm_sequence(open_ts):
    """Mirror (price' = 2.02 - price) of the SAME zero-invalidation
    bullish anchor/engulf/retest/confirm sequence verified throughout
    this research line's own tests. Anchor at window-relative bar 1,
    confirms at bar 4 -- verified once by direct `confirm_in_ltf_window`
    call (scratch, not committed)."""
    orig = [
        (1.02, 1.03, 1.00, 1.01), (1.01, 1.02, 0.95, 0.96), (0.97, 1.06, 0.96, 1.05),
        (1.05, 1.06, 0.99, 1.03), (1.04, 1.07, 1.03, 1.06),
    ]
    out = []
    for i, (o, h, l, c) in enumerate(orig):
        mo, mh, ml, mc = _MIRROR_PIVOT - o, _MIRROR_PIVOT - l, _MIRROR_PIVOT - h, _MIRROR_PIVOT - c
        out.append(Candle(open_ts + i * M15, open=mo, high=mh, low=ml, close=mc))
    return out


def bullish_confirm_sequence(open_ts):
    """The original (unmirrored) bullish anchor/engulf/retest/confirm
    sequence, verified by research/crt-sweep-no-key-level-09am/tests/
    test_session.py."""
    return [
        Candle(open_ts + 0 * M15, open=1.02, high=1.03, low=1.00, close=1.01),
        Candle(open_ts + 1 * M15, open=1.01, high=1.02, low=0.95, close=0.96),
        Candle(open_ts + 2 * M15, open=0.97, high=1.06, low=0.96, close=1.05),
        Candle(open_ts + 3 * M15, open=1.05, high=1.06, low=0.99, close=1.03),
        Candle(open_ts + 4 * M15, open=1.04, high=1.07, low=1.03, close=1.06),
    ]


def default_config(min_risk_reward=0.0):
    backtest = BacktestConfig(
        sl_buffer_atr_multiple=0.3, min_stop_distance_price=0.0, min_risk_reward=min_risk_reward,
        trading_cost_price=0.0, kill_zone_gated=False, max_fill_wait=20,
        partial_fraction=0.0, breakeven_after_partial=False,
    )
    return DetectorConfig(backtest=backtest)


def m15_series(candles):
    return OHLCSeries(candles=tuple(candles), instrument="TEST", timeframe="M15")
