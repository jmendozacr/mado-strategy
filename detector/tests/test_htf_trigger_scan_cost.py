"""Cost and equivalence guards for the 1AM/9AM trigger scan: work must not be
repeated per trigger over the whole LTF history, and the shared first-breach
lookup must pick exactly what a per-window rescan of every range picks.
"""

from datetime import datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

import causal.htf_trigger as htf_trigger
from causal.htf_trigger import MODEL_9AM, find_1am_9am_aligned_signals, ltf_window_indices
from core.candle import Candle, OHLCSeries
from core.config import CRTRangeConfig, Model1Config
from core.key_level import KeyLevel
from core.results import DetectionStatus
from entries.model1 import _track_anchor
from primitives.crt_range import detect_crt_ranges, first_breach_index

_DAY = datetime(2026, 1, 5)
_M15 = timedelta(minutes=15)
_ZONE = KeyLevel(kind="fvg", top=1.1040, bottom=1.1030, origin_index=0, expiry_index=None)


def _flat(ts):
    return Candle(timestamp=ts, open=1.1, high=1.1, low=1.1, close=1.1)


def _rescan_confirm(candles, ranges, window, direction, config):
    """Reference: rescan every range against the window-truncated history."""
    start, end = window
    truncated = candles[: end + 1]
    side = "high" if direction == "bearish" else "low"
    found = []
    for r in ranges:
        resolved_at = min(r.resolved_at_index, end)
        if r.start_index >= resolved_at:
            continue
        anchor = first_breach_index(truncated, r.start_index, resolved_at, **{side: getattr(r, side)})
        if anchor is not None and start <= anchor <= end:
            found.append((anchor, r))
    if not found:
        return None
    anchor, winner = min(found, key=lambda pair: (pair[0], pair[1].start_index))
    while True:
        result = _track_anchor(
            truncated, anchor, direction, getattr(winner, side), "purge_engulf", config, winner.start_index
        )
        if result is None or result.status != DetectionStatus.INVALIDATED:
            return result
        anchor = result.confirmation_index


@st.composite
def _series(draw):
    price = 100
    candles = []
    for i in range(draw(st.integers(4, 60))):
        close = price + draw(st.integers(-4, 4))
        high = max(price, close) + draw(st.integers(0, 3))
        low = min(price, close) - draw(st.integers(0, 3))
        candles.append(Candle(timestamp=_DAY + _M15 * i, open=price, high=high, low=low, close=close))
        price = close
    return OHLCSeries(candles=tuple(candles), instrument="X", timeframe="15M")


@settings(max_examples=150, deadline=None)
@given(_series())
def test_shared_first_breaches_match_a_full_rescan_for_every_window(series):
    ranges = detect_crt_ranges(series, CRTRangeConfig())
    config = Model1Config()
    last = len(series.candles) - 1
    for direction in ("bullish", "bearish"):
        breaches = htf_trigger._first_breaches(series.candles, ranges, direction)
        for start in range(0, last + 1, 3):
            window = (start, min(start + 6, last))
            expected = _rescan_confirm(series.candles, ranges, window, direction, config)
            assert htf_trigger._confirm_from_breaches(series.candles, breaches, window, direction, config) == expected
            assert htf_trigger.confirm_in_ltf_window(series.candles, ranges, window, direction, config) == expected


def test_each_ltf_range_is_scanned_once_regardless_of_trigger_count(monkeypatch):
    days = 8
    htf = tuple(
        candle
        for d in range(days)
        for candle in (
            Candle(_DAY + timedelta(days=d, hours=8), 1.1000, 1.1020, 1.0980, 1.1010),
            Candle(_DAY + timedelta(days=d, hours=12), 1.1010, 1.1035, 1.1000, 1.1005),
        )
    )
    ltf = tuple(
        Candle(_DAY + _M15 * i, 1.1, 1.1 + 0.0001 * (i % 7), 1.1 - 0.0001 * (i % 5), 1.1)
        for i in range(days * 96)
    )
    series = OHLCSeries(candles=ltf, instrument="X", timeframe="15M")
    ranges = detect_crt_ranges(series, CRTRangeConfig())
    assert len(htf_trigger.find_turtle_soup_triggers(htf, [_ZONE], MODEL_9AM)) == days

    calls = 0

    def counting(*args, **kwargs):
        nonlocal calls
        calls += 1
        return first_breach_index(*args, **kwargs)

    monkeypatch.setattr(htf_trigger, "first_breach_index", counting)
    find_1am_9am_aligned_signals(htf, series, [_ZONE], CRTRangeConfig(), Model1Config(), models=(MODEL_9AM,))
    assert 0 < calls <= 2 * len(ranges)


def test_window_lookup_does_not_walk_the_whole_history():
    reads = 0

    class CountingCandle:
        def __init__(self, ts):
            self._ts = ts

        @property
        def timestamp(self):
            nonlocal reads
            reads += 1
            return self._ts

    candles = tuple(CountingCandle(_DAY + _M15 * i) for i in range(4096))
    assert ltf_window_indices(candles, _DAY + _M15 * 2000, _DAY + _M15 * 2006) == (2000, 2005)
    assert reads < 64


def test_window_lookup_edges():
    candles = tuple(_flat(_DAY + _M15 * i) for i in range(4))
    assert ltf_window_indices((), _DAY, _DAY + _M15) is None
    assert ltf_window_indices(candles, _DAY - _M15, _DAY + _M15 * 9) == (0, 3)
    assert ltf_window_indices(candles, _DAY + _M15 * 4, _DAY + _M15 * 9) is None
    assert ltf_window_indices(candles, _DAY + _M15 * 2, _DAY + _M15 * 2) is None
