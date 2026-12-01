import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
NKL_ROOT = REPO_ROOT / "research" / "crt-sweep-no-key-level-09am"

for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT, NKL_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.candle import Candle, OHLCSeries  # noqa: E402
from core.config import DetectorConfig  # noqa: E402

_NY = ZoneInfo("America/New_York")
M15 = timedelta(minutes=15)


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


def daily_candle_bucket(trading_day, high, low, close, base=None):
    """96 M15 bars (17:00 NY on trading_day-1 -> 17:00 NY on trading_day),
    flat except one bar carrying the bucket's own high/low/close."""
    base = base if base is not None else (high + low) / 2
    open_date = date(trading_day.year, trading_day.month, trading_day.day) - timedelta(days=1)
    open_ts = ny_ts(open_date.year, open_date.month, open_date.day, 17)
    candles = flat_bucket(open_ts, 96, base=base, flat_delta=0.0001)
    override(candles, 0, open=base, high=high, low=low, close=base)
    override(candles, 95, close=close)
    return candles


def default_config():
    return DetectorConfig()
