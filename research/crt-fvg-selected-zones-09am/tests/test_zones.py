from datetime import date, timedelta

from conftest import ny_ts, tiny_d1_origin_series, tiny_origin_series, trading_days_range

from primitives.fvg import FVG

from fvgsel.zones import (
    formation_trading_day_index, lenient_touch_index, select_zones, session_touch, valid_touch_index,
)
from fvgsel.zones import SelectedZone


def test_age_exactly_five_is_eligible_six_is_not():
    # S2's own worked example: Monday 2024-06-10.
    trading_days = trading_days_range(date(2024, 5, 20), date(2024, 6, 10))
    session_day = date(2024, 6, 10)
    i = trading_days.index(session_day)
    age5_day = trading_days[i - 5]
    age6_day = trading_days[i - 6]
    assert age5_day == date(2024, 6, 3)
    assert age6_day == date(2024, 5, 31)

    closed_at_age5 = ny_ts(age5_day.year, age5_day.month, age5_day.day, 17)
    closed_at_age6 = ny_ts(age6_day.year, age6_day.month, age6_day.day, 17)
    j5 = formation_trading_day_index(closed_at_age5, trading_days)
    j6 = formation_trading_day_index(closed_at_age6, trading_days)
    assert i - j5 == 5  # eligible (inclusive cutoff)
    assert i - j6 == 6  # not eligible


def test_trading_day_schedule_is_calendar_based_never_data_conditioned():
    # A full Mon-Fri week has exactly 5 scheduled sessions regardless of
    # whether any day's own M15/daily data could be reconstructed --
    # `formation_trading_day_index`/`trading_days_range` never look at
    # price data at all, so a data gap can never compress this count.
    days = trading_days_range(date(2024, 6, 3), date(2024, 6, 7))  # Mon-Fri
    assert days == [date(2024, 6, 3), date(2024, 6, 4), date(2024, 6, 5), date(2024, 6, 6), date(2024, 6, 7)]


def _origin_and_fvg(session_date, hours_before, top, bottom, direction, duration=timedelta(hours=4)):
    """An FVG whose end_index=2 candle's own close lands exactly
    `hours_before` before the session's own 09:00 NY instant."""
    current_open_ts = ny_ts(session_date.year, session_date.month, session_date.day, 9)
    close_at = current_open_ts - timedelta(hours=hours_before)
    series = tiny_origin_series(close_at, duration)
    fvg = FVG(start_index=0, end_index=2, top=top, bottom=bottom, direction=direction, fill_status="open")
    return series, fvg, current_open_ts


def test_location_eligibility_excludes_the_wrong_side_of_open():
    session_date = date(2024, 6, 10)
    series, fvg_wrong_side, current_open_ts = _origin_and_fvg(session_date, 8, top=0.90, bottom=0.80, direction="bearish")
    trading_days = trading_days_range(date(2024, 5, 1), session_date)
    i = trading_days.index(session_date)
    # bearish needs zone.top > open_price; here zone is entirely BELOW the open (1.00) -- excluded.
    zones = select_zones(
        "bearish", current_open_ts, i, trading_days, open_price=1.00, reference_high=1.05, reference_low=0.95,
        h4_fvgs=[fvg_wrong_side], h4_series=series, d1_fvgs=[], d1_series=series,
    )
    assert zones == []


def test_location_categories_between_straddling_beyond():
    session_date = date(2024, 6, 10)
    trading_days = trading_days_range(date(2024, 5, 1), session_date)
    i = trading_days.index(session_date)
    open_price, reference_high, reference_low = 1.00, 1.05, 0.95

    series, fvg_between, open_ts = _origin_and_fvg(session_date, 8, top=1.03, bottom=1.01, direction="bearish")
    zones = select_zones("bearish", open_ts, i, trading_days, open_price, reference_high, reference_low, [fvg_between], series, [], series)
    assert zones[0].location_category == "between"

    series, fvg_straddle, open_ts = _origin_and_fvg(session_date, 8, top=1.07, bottom=1.02, direction="bearish")
    zones = select_zones("bearish", open_ts, i, trading_days, open_price, reference_high, reference_low, [fvg_straddle], series, [], series)
    assert zones[0].location_category == "straddling"

    series, fvg_beyond, open_ts = _origin_and_fvg(session_date, 8, top=1.20, bottom=1.10, direction="bearish")
    zones = select_zones("bearish", open_ts, i, trading_days, open_price, reference_high, reference_low, [fvg_beyond], series, [], series)
    assert zones[0].location_category == "beyond"


def test_newest_per_timeframe_selection_picks_the_younger_zone():
    from core.candle import OHLCSeries

    session_date = date(2024, 6, 10)
    trading_days = trading_days_range(date(2024, 5, 1), session_date)
    i = trading_days.index(session_date)
    current_open_ts = ny_ts(session_date.year, session_date.month, session_date.day, 9)
    duration = timedelta(hours=4)

    # Older H4 zone (closed 20h before 09:00, end_index=2) and a younger one
    # (closed 8h before, end_index=5) in one combined 6-candle series -- both eligible.
    older_close = current_open_ts - timedelta(hours=20)
    younger_close = current_open_ts - timedelta(hours=8)
    older_candles = tiny_origin_series(older_close, duration).candles
    younger_candles = tiny_origin_series(younger_close, duration).candles
    series = OHLCSeries(candles=older_candles + younger_candles, instrument="TEST", timeframe="H4")

    older_fvg = FVG(start_index=0, end_index=2, top=1.03, bottom=1.01, direction="bearish", fill_status="open")
    younger_fvg = FVG(start_index=3, end_index=5, top=1.04, bottom=1.02, direction="bearish", fill_status="open")

    zones = select_zones(
        "bearish", current_open_ts, i, trading_days, open_price=1.00, reference_high=1.05, reference_low=0.95,
        h4_fvgs=[older_fvg, younger_fvg], h4_series=series, d1_fvgs=[], d1_series=series,
    )
    assert len(zones) == 1
    assert zones[0].top == 1.04 and zones[0].bottom == 1.02  # the younger zone, not the older one


def test_d1_zone_formed_friday_is_age_one_on_monday_not_dropped_by_a_weekend_timestamp_bug():
    """Regression test: `fvgf.zones.build_daily_ohlc_series` sets each D1
    candle's own `.timestamp` to its CLOSE directly, never its open.
    Calling `available_at` (which ADDS a duration) on a D1 candle would
    double-count the 24h and could push a Friday close onto a Saturday,
    which `formation_trading_day_index` cannot map to any trading day --
    silently dropping the zone. Caught via the real chart-selection
    check (S8) before this test existed; pinned here so it cannot
    regress silently."""
    session_date = date(2024, 6, 10)  # Monday
    trading_days = trading_days_range(date(2024, 5, 1), session_date)
    i = trading_days.index(session_date)
    friday = date(2024, 6, 7)
    close_at = ny_ts(friday.year, friday.month, friday.day, 17)  # Friday 17:00 NY close
    series = tiny_d1_origin_series(close_at)
    current_open_ts = ny_ts(session_date.year, session_date.month, session_date.day, 9)
    fvg = FVG(start_index=0, end_index=2, top=1.03, bottom=1.01, direction="bearish", fill_status="open")

    zones = select_zones(
        "bearish", current_open_ts, i, trading_days, open_price=1.00, reference_high=1.05, reference_low=0.95,
        h4_fvgs=[], h4_series=series, d1_fvgs=[fvg], d1_series=series,
    )
    assert len(zones) == 1
    assert zones[0].age_sessions == 1  # Friday -> Monday is exactly 1 trading session, never age 2+


def test_opening_inside_requires_exit_then_reentry():
    from conftest import flat_bucket, override
    current_open_ts = ny_ts(2024, 6, 10, 9)
    candles = flat_bucket(current_open_ts, 16, base=1.02, flat_delta=0.0001)  # bar0 already ~[1.0199,1.0201]
    zone = SelectedZone("H4", 0, 2, current_open_ts, top=1.03, bottom=1.01, direction="bearish", age_sessions=0, location_category="between", already_filled_before_0900=False)
    # bar0 overlaps (inside at open). bar1-3 stay inside (no exit). bar4 exits (low jumps above 1.03). bar5 re-enters.
    override(candles, 4, low=1.031, high=1.032, open=1.0315, close=1.0315)  # exits above the zone
    override(candles, 5, low=1.015, high=1.020, open=1.018, close=1.018)   # re-enters
    touch = valid_touch_index(zone, tuple(candles), (0, 15))
    assert touch == 5

    lenient = lenient_touch_index(zone, tuple(candles), (0, 15))
    assert lenient == 0  # the lenient diagnostic counts the window's own first bar


def test_opening_inside_with_no_reentry_yields_no_touch_from_that_zone_but_other_zone_still_counts():
    from conftest import flat_bucket, override
    current_open_ts = ny_ts(2024, 6, 10, 9)
    candles = flat_bucket(current_open_ts, 16, base=1.02, flat_delta=0.0001)
    zone_inside = SelectedZone("D1", 0, 2, current_open_ts, top=1.03, bottom=1.01, direction="bearish", age_sessions=0, location_category="between", already_filled_before_0900=False)
    # D1 zone covers the whole flat series -- never exits, so it contributes no touch.
    zone_other = SelectedZone("H4", 10, 12, current_open_ts, top=5.05, bottom=5.00, direction="bearish", age_sessions=0, location_category="beyond", already_filled_before_0900=False)
    override(candles, 7, low=5.00, high=5.05, open=5.02, close=5.02)  # H4 zone touched normally at bar 7

    touch_index, timeframes, lenient = session_touch([zone_inside, zone_other], tuple(candles), (0, 15))
    assert touch_index == 7
    assert timeframes == ("H4",)
