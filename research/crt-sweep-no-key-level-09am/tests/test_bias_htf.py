from datetime import date, timedelta

from conftest import flat_bucket, ny_ts, override

from nkl.bias_htf import (
    DailyCandle, HTFBiasResult, bias_for_session_at_timeframe, build_daily_candles, group_candles,
    resolve_version_a, resolve_version_b, trading_days_covered,
)


def test_trading_days_covered_excludes_weekends():
    # 2024-06-07 is a Friday, 2024-06-08/09 are Sat/Sun, 2024-06-10 is Monday.
    days = trading_days_covered(date(2024, 6, 7), date(2024, 6, 10))
    assert days == [date(2024, 6, 7), date(2024, 6, 10)]


def test_build_daily_candles_marks_incomplete_day_as_none():
    day = date(2024, 6, 10)
    open_date = day - timedelta(days=1)
    open_ts = ny_ts(open_date.year, open_date.month, open_date.day, 17)
    # Only 10 of the required 96 bars exist for this day's own candle.
    candles = flat_bucket(open_ts, 10, base=1.10)
    timestamps = [c.timestamp for c in candles]

    result = build_daily_candles(timestamps, tuple(candles), [day])
    assert result == [None]


def test_group_candles_pairs_by_fixed_index_and_propagates_missing_data():
    d0 = DailyCandle(date(2024, 6, 3), high=1.10, low=1.09, close=1.095)
    d1 = DailyCandle(date(2024, 6, 4), high=1.12, low=1.08, close=1.11)
    d2 = DailyCandle(date(2024, 6, 5), high=1.13, low=1.11, close=1.12)
    d3 = None  # a MISSING_DATA day
    groups = group_candles([d0, d1, d2, d3], group_size=2)
    assert len(groups) == 2
    assert groups[0].close_date == date(2024, 6, 4)
    assert groups[0].high == 1.12 and groups[0].low == 1.08
    assert groups[1] is None  # (d2, d3) -- d3 missing propagates


def test_group_candles_drops_trailing_partial_group():
    d0 = DailyCandle(date(2024, 6, 3), 1.10, 1.09, 1.095)
    d1 = DailyCandle(date(2024, 6, 4), 1.12, 1.08, 1.11)
    d2 = DailyCandle(date(2024, 6, 5), 1.13, 1.11, 1.12)
    groups = group_candles([d0, d1, d2], group_size=2)
    assert len(groups) == 1  # (d0,d1); d2 alone is a dropped trailing partial


def test_bias_for_session_at_timeframe_bullish_on_low_only_sweep_close_inside():
    yesterday_group = DailyCandle(date(2024, 6, 3), high=1.1050, low=1.0950, close=1.1000)
    today_group = DailyCandle(date(2024, 6, 5), high=1.1040, low=1.0900, close=1.1010)  # sweeps low, closes inside
    groups = [yesterday_group, today_group]
    result = bias_for_session_at_timeframe(groups, session_date=date(2024, 6, 10))
    assert result.bias == "bullish"
    assert result.reason == "OK"


def test_bias_for_session_at_timeframe_no_prior_group_is_missing_data():
    only_group = DailyCandle(date(2024, 6, 5), high=1.10, low=1.09, close=1.095)
    result = bias_for_session_at_timeframe([only_group], session_date=date(2024, 6, 10))
    assert result.bias is None
    assert result.reason == "MISSING_DATA"


def test_resolve_version_a_uses_1d_only():
    bias_1d = HTFBiasResult("bearish", "OK")
    resolved = resolve_version_a(bias_1d)
    assert resolved.bias == "bearish"
    assert resolved.source == "1d"


def test_resolve_version_b_preserves_directional_1d_untouched():
    bias_1d = HTFBiasResult("bullish", "OK")
    # 2D/3D disagree, but must never be consulted -- 1D is directional.
    bias_2d = HTFBiasResult("bearish", "OK")
    bias_3d = HTFBiasResult("bearish", "OK")
    resolved = resolve_version_b(bias_1d, bias_2d, bias_3d)
    assert resolved.bias == "bullish"
    assert resolved.source == "1d"


def test_resolve_version_b_promotes_2d_only_when_1d_neutral():
    bias_1d = HTFBiasResult(None, "NO_SWEEP")
    bias_2d = HTFBiasResult("bullish", "OK")
    bias_3d = HTFBiasResult(None, "NOT_INSIDE")
    resolved = resolve_version_b(bias_1d, bias_2d, bias_3d)
    assert resolved.bias == "bullish"
    assert resolved.source == "2d_only"


def test_resolve_version_b_agreement_when_2d_and_3d_agree():
    bias_1d = HTFBiasResult(None, "DOUBLE_SWEEP")
    bias_2d = HTFBiasResult("bearish", "OK")
    bias_3d = HTFBiasResult("bearish", "OK")
    resolved = resolve_version_b(bias_1d, bias_2d, bias_3d)
    assert resolved.bias == "bearish"
    assert resolved.source == "2d_3d_agreement"


def test_resolve_version_b_conflict_when_2d_and_3d_disagree():
    bias_1d = HTFBiasResult(None, "NO_SWEEP")
    bias_2d = HTFBiasResult("bullish", "OK")
    bias_3d = HTFBiasResult("bearish", "OK")
    resolved = resolve_version_b(bias_1d, bias_2d, bias_3d)
    assert resolved.bias is None
    assert resolved.reason == "HTF_BIAS_CONFLICT"


def test_resolve_version_b_missing_1d_data_never_promoted():
    bias_1d = HTFBiasResult(None, "MISSING_DATA")
    bias_2d = HTFBiasResult("bullish", "OK")
    bias_3d = HTFBiasResult("bullish", "OK")
    resolved = resolve_version_b(bias_1d, bias_2d, bias_3d)
    assert resolved.bias is None
    assert resolved.reason == "MISSING_DATA"
