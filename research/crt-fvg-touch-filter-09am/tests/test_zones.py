from datetime import date, timedelta

from conftest import flat_bucket, ny_ts, override

from core.candle import Candle, OHLCSeries
from primitives.fvg import FVG

from fvgf.zones import build_daily_ohlc_series, first_touch_index, known_zones_at


def test_build_daily_ohlc_series_drops_incomplete_days():
    day = date(2024, 6, 10)
    open_ts = ny_ts(2024, 6, 9, 17)  # day - 1, 17:00 NY
    complete = flat_bucket(open_ts, 96, base=1.10)
    incomplete = flat_bucket(ny_ts(2024, 6, 10, 17), 10, base=1.11)  # next day, only 10 bars
    candles = tuple(complete + incomplete)
    timestamps = [c.timestamp for c in candles]

    series = build_daily_ohlc_series(timestamps, candles, [day, date(2024, 6, 11)])
    assert len(series.candles) == 1  # only the complete day survives
    assert series.candles[0].timestamp == ny_ts(2024, 6, 10, 17)


def test_known_zones_at_filters_by_direction_and_timing():
    origin_ts = ny_ts(2024, 6, 10, 8)  # H4 candle opening 08:00 NY-equivalent UTC, closes +4h
    origin_series = OHLCSeries(
        candles=(
            Candle(origin_ts - timedelta(hours=4), 1.0, 1.0, 1.0, 1.0),
            Candle(origin_ts, 1.0, 1.0, 1.0, 1.0),
            Candle(origin_ts + timedelta(hours=4), 1.0, 1.0, 1.0, 1.0),  # end_index=2, closes origin_ts+8h
        ),
        instrument="TEST", timeframe="H4",
    )
    bullish_fvg = FVG(start_index=0, end_index=2, top=1.20, bottom=1.10, direction="bullish", fill_status="open")
    bearish_fvg = FVG(start_index=0, end_index=2, top=1.30, bottom=1.25, direction="bearish", fill_status="open")

    close_instant = origin_ts + timedelta(hours=8)  # exactly when end_index's candle closes
    # Instant strictly AFTER close -> known.
    known = known_zones_at([bullish_fvg, bearish_fvg], origin_series, close_instant + timedelta(minutes=1), "bullish", "H4", timedelta(hours=4))
    assert len(known) == 1
    assert known[0].direction == "bullish"
    assert known[0].top == 1.20

    # Instant AT OR BEFORE close -> not yet known.
    not_yet = known_zones_at([bullish_fvg], origin_series, close_instant, "bullish", "H4", timedelta(hours=4))
    assert not_yet == []


def test_first_touch_index_counts_the_windows_own_first_bar():
    from fvgf.zones import KnownZone
    base_ts = ny_ts(2024, 6, 10, 9)
    candles = flat_bucket(base_ts, 16, base=1.10, flat_delta=0.0001)  # all bars overlap [1.0995,1.1005]... adjust zone
    zone = KnownZone(timeframe="H4", start_index=0, end_index=2, origin_closed_at=base_ts, top=1.1010, bottom=1.0990, direction="bullish")
    touch_index, timeframes = first_touch_index([zone], tuple(candles), (0, 15))
    assert touch_index == 0  # the window's own first bar already overlaps
    assert timeframes == ("H4",)


def test_first_touch_index_returns_none_when_never_touched():
    from fvgf.zones import KnownZone
    base_ts = ny_ts(2024, 6, 10, 9)
    candles = flat_bucket(base_ts, 16, base=1.10, flat_delta=0.0001)
    zone = KnownZone(timeframe="D1", start_index=0, end_index=2, origin_closed_at=base_ts, top=2.00, bottom=1.90, direction="bullish")
    touch_index, timeframes = first_touch_index([zone], tuple(candles), (0, 15))
    assert touch_index is None
    assert timeframes == ()


def test_first_touch_index_labels_both_timeframes_on_the_same_bar():
    from fvgf.zones import KnownZone
    base_ts = ny_ts(2024, 6, 10, 9)
    candles = flat_bucket(base_ts, 16, base=1.10, flat_delta=0.0001)
    d1_zone = KnownZone(timeframe="D1", start_index=0, end_index=2, origin_closed_at=base_ts, top=1.1010, bottom=1.0990, direction="bullish")
    h4_zone = KnownZone(timeframe="H4", start_index=0, end_index=2, origin_closed_at=base_ts, top=1.1008, bottom=1.0992, direction="bullish")
    touch_index, timeframes = first_touch_index([d1_zone, h4_zone], tuple(candles), (0, 15))
    assert touch_index == 0
    assert timeframes == ("D1", "H4")
