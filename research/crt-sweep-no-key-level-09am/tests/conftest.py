import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"

for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT):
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
    """n M15 candles, flat/no-op by default -- overridden candle-by-candle
    by callers that need specific OHLC shapes at specific offsets. Same
    convention as research/raza-h4-fvg-9am-variant/tests/conftest.py."""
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


def session_m15_series(session_date, overrides=None, base=1.1000, hours_before=5, hours_after=8):
    """One flat M15 series spanning [09:00 - hours_before, 09:00 + hours_after)
    NY on `session_date`, 4 bars/hour -- enough to cover the 05:00-09:00
    reference candle and the 09:00-13:00(-15:00 for fill) window. `overrides`
    is {offset_from_start: kwargs} applied via `override`."""
    start = ny_ts(session_date.year, session_date.month, session_date.day, 9) - timedelta(hours=hours_before)
    n = (hours_before + hours_after) * 4
    candles = flat_bucket(start, n, base=base)
    for idx, kwargs in (overrides or {}).items():
        override(candles, idx, **kwargs)
    series = OHLCSeries(candles=tuple(candles), instrument="TEST", timeframe="15M")
    return series, start


def default_config():
    return DetectorConfig()
