from datetime import date, timedelta

from conftest import flat_bucket, override

from raza_h4fvg.trading_calendar import daily_candle_close_dates
from raza_h4fvg.daily_bias import daily_bias_for_session

M15_COUNT_24H = 96


def _two_day_series(session_date, yesterday_overrides=None, today_overrides=None, base=1.1000):
    """Builds yesterday's and today's 96-bar daily buckets, anchored to
    the two most recently completed 17:00-NY daily-candle close dates
    per Protocol Amendment 1 (`docs/05-...`) -- NOT assumed contiguous
    across a weekend (a Monday session's "today" candle closes Friday,
    its own open Thursday; "yesterday" closes Thursday, opening
    Wednesday -- the two buckets are adjacent to each other, but the gap
    back to a hypothetical Saturday/Sunday bucket is never built, since
    no such bucket exists)."""
    from raza_h4fvg.daily_bias import _daily_open_utc
    close_today, close_yesterday = daily_candle_close_dates(session_date)
    yesterday_open = _daily_open_utc(close_yesterday - timedelta(days=1))
    today_open = _daily_open_utc(close_today - timedelta(days=1))

    yesterday = flat_bucket(yesterday_open, M15_COUNT_24H, base=base, flat_delta=0.0005)
    today = flat_bucket(today_open, M15_COUNT_24H, base=base, flat_delta=0.0005)
    for idx, kwargs in (yesterday_overrides or {}).items():
        override(yesterday, idx, **kwargs)
    for idx, kwargs in (today_overrides or {}).items():
        override(today, idx, **kwargs)
    return tuple(yesterday + today)


def test_low_sweep_and_inside_close_gives_bullish_bias():
    session_date = date(2024, 6, 10)
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.0995, high=1.1005, low=1.0970, close=1.0995),  # the sweep (low)
            95: dict(open=1.0995, high=1.1000, low=1.0990, close=1.0995),  # the bucket's own last bar sets the final close
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias == "bullish"
    assert result.reason == "OK"


def test_high_sweep_and_inside_close_gives_bearish_bias():
    session_date = date(2024, 6, 10)
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.1005, high=1.1030, low=1.0995, close=1.1005),  # the sweep (high)
            95: dict(open=1.1005, high=1.1008, low=1.1000, close=1.1005),  # the bucket's own last bar sets the final close
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias == "bearish"
    assert result.reason == "OK"


def test_double_sweep_gives_no_bias():
    session_date = date(2024, 6, 10)
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.0995, high=1.1030, low=1.0970, close=1.0995),  # both sides swept
            95: dict(open=1.0995, high=1.1000, low=1.0990, close=1.0995),
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias is None
    assert result.reason == "DOUBLE_SWEEP"


def test_close_outside_range_gives_no_bias():
    session_date = date(2024, 6, 10)
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.0995, high=1.1005, low=1.0960, close=1.0965),
            95: dict(open=1.0965, high=1.0970, low=1.0960, close=1.0965),  # the bucket's own LAST bar sets the final close
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias is None
    assert result.reason == "NOT_INSIDE"


def test_missing_daily_data_is_reported_not_silently_dropped():
    session_date = date(2024, 6, 10)
    from raza_h4fvg.daily_bias import _daily_open_utc
    close_today, _ = daily_candle_close_dates(session_date)
    today_open = _daily_open_utc(close_today - timedelta(days=1))
    today = flat_bucket(today_open, M15_COUNT_24H)
    timestamps = [c.timestamp for c in today]  # yesterday's bucket is entirely absent
    result = daily_bias_for_session(timestamps, tuple(today), session_date)
    assert result.bias is None
    assert result.reason == "MISSING_DATA"


def test_a_single_missing_m15_bar_in_a_weekday_session_remains_detectable():
    """A genuine data gap (one missing bar inside an otherwise-scheduled
    weekday's daily bucket) must still be caught -- the calendar
    correction only changes WHICH dates are selected, never relaxes the
    existing completeness check."""
    session_date = date(2024, 6, 12)  # Wednesday -- unaffected by the correction itself
    candles = _two_day_series(session_date)
    today_start = M15_COUNT_24H  # the "today" bucket is the second half of the tuple
    pruned = candles[:today_start] + candles[today_start + 1:]  # drop one bar from "today"
    timestamps = [c.timestamp for c in pruned]
    result = daily_bias_for_session(timestamps, pruned, session_date)
    assert result.bias is None
    assert result.reason == "MISSING_DATA"


def test_ordinary_monday_session_gets_a_real_bias_not_forced_missing_data():
    """Regression for the calendar bug itself: before the fix, EVERY
    Monday session_date forced today_open onto a Saturday, so this
    exact scenario (a real low-sweep/inside-close bullish setup, built
    on the correctly-dated Friday/Thursday candles) would wrongly
    resolve to MISSING_DATA instead of a real bullish bias."""
    session_date = date(2024, 6, 10)  # Monday
    assert session_date.weekday() == 0
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.0995, high=1.1005, low=1.0970, close=1.0995),
            95: dict(open=1.0995, high=1.1000, low=1.0990, close=1.0995),
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias == "bullish"
    assert result.reason == "OK"


def test_ordinary_tuesday_session_gets_a_real_bias_not_forced_missing_data():
    """Same regression, for Tuesday (today_open used to land on Sunday)."""
    session_date = date(2024, 6, 11)  # Tuesday
    assert session_date.weekday() == 1
    candles = _two_day_series(
        session_date,
        yesterday_overrides={0: dict(open=1.10, high=1.1010, low=1.0990, close=1.10)},
        today_overrides={
            50: dict(open=1.1005, high=1.1030, low=1.0995, close=1.1005),
            95: dict(open=1.1005, high=1.1008, low=1.1000, close=1.1005),
        },
    )
    timestamps = [c.timestamp for c in candles]
    result = daily_bias_for_session(timestamps, candles, session_date)
    assert result.bias == "bearish"
    assert result.reason == "OK"
