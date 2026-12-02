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

from raza_h4fvg.trading_calendar import is_scheduled_9am_session  # noqa: E402

_NY = ZoneInfo("America/New_York")
M15 = timedelta(minutes=15)
_MIRROR_PIVOT = 2.02


def ny_ts(y, m, d, hour_ny):
    return ci.ny_anchored_open_utc(date(y, m, d), hour_ny)


def trading_days_range(first: date, last: date) -> list[date]:
    out = []
    d = first
    while d <= last:
        if is_scheduled_9am_session(d):
            out.append(d)
        d += timedelta(days=1)
    return out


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
    orig = [
        (1.02, 1.03, 1.00, 1.01), (1.01, 1.02, 0.95, 0.96), (0.97, 1.06, 0.96, 1.05),
        (1.05, 1.06, 0.99, 1.03), (1.04, 1.07, 1.03, 1.06),
    ]
    out = []
    for i, (o, h, l, c) in enumerate(orig):
        mo, mh, ml, mc = _MIRROR_PIVOT - o, _MIRROR_PIVOT - l, _MIRROR_PIVOT - h, _MIRROR_PIVOT - c
        out.append(Candle(open_ts + i * M15, open=mo, high=mh, low=ml, close=mc))
    return out


def default_config(min_risk_reward=0.0):
    backtest = BacktestConfig(
        sl_buffer_atr_multiple=0.3, min_stop_distance_price=0.0, min_risk_reward=min_risk_reward,
        trading_cost_price=0.0, kill_zone_gated=False, max_fill_wait=20,
        partial_fraction=0.0, breakeven_after_partial=False,
    )
    return DetectorConfig(backtest=backtest)


def m15_series(candles):
    return OHLCSeries(candles=tuple(candles), instrument="TEST", timeframe="M15")


def tiny_d1_origin_series(close_at):
    """A 3-candle series matching `fvgf.zones.build_daily_ohlc_series`'s
    own convention: each candle's `.timestamp` IS its own close directly
    (never its open) -- the end_index=2 candle's own `.timestamp` is
    exactly `close_at`."""
    day = timedelta(hours=24)
    return OHLCSeries(
        candles=(
            Candle(close_at - 2 * day, 1.0, 1.0, 1.0, 1.0),
            Candle(close_at - day, 1.0, 1.0, 1.0, 1.0),
            Candle(close_at, 1.0, 1.0, 1.0, 1.0),
        ),
        instrument="TEST", timeframe="D_NY17",
    )


def tiny_origin_series(close_at, duration):
    """A 3-candle series whose own end_index=2 candle's OWN close instant
    (`causal_intrabar.available_at`, i.e. its open + `duration`) is
    exactly `close_at` -- so the candle opens at `close_at - 3*duration`
    (3 candles of `duration` each precede and include it)."""
    origin_open_ts = close_at - 3 * duration
    return OHLCSeries(
        candles=(
            Candle(origin_open_ts, 1.0, 1.0, 1.0, 1.0),
            Candle(origin_open_ts + duration, 1.0, 1.0, 1.0, 1.0),
            Candle(origin_open_ts + 2 * duration, 1.0, 1.0, 1.0, 1.0),
        ),
        instrument="TEST", timeframe="X",
    )
