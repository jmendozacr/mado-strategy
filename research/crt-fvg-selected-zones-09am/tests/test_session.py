from datetime import date, timedelta

from conftest import (
    M15, bearish_confirm_sequence, default_config, flat_bucket, m15_series, ny_ts, override,
    tiny_origin_series, trading_days_range,
)

from primitives.fvg import FVG
from primitives.swing import detect_swings

from pcrt.daily_crt_lifecycle import DailyCRT
from fvgsel.session import (
    CRT_RESOLVED_BEFORE_CONFIRMATION, ENTERED, NO_FVG_TOUCH_BY_CONFIRMATION, evaluate_session_variant,
)

SESSION_DATE = date(2024, 6, 10)
H4_COUNT = 16
H4_DURATION = timedelta(hours=4)


def _reference_bucket(session_date, high, low, base=None):
    base = base if base is not None else (high + low) / 2
    reference_open = ny_ts(session_date.year, session_date.month, session_date.day, 5)
    candles = flat_bucket(reference_open, H4_COUNT, base=base, flat_delta=0.0001)
    override(candles, 0, open=base, high=high, low=low, close=base)
    return candles


def _live_bearish_crt():
    return DailyCRT(
        crt_id=0, direction="bearish", c1_date=date(2024, 6, 7), c2_date=date(2024, 6, 10),
        activation_index=0, target=0.97, protected_level=99.0,
        resolution="LIVE_AT_DATA_END", resolved_at_index=None, tracking_gap=False,
    )


def _zone_fvg(current_open_ts, top, bottom, hours_before_0900=8, direction="bearish"):
    close_at = current_open_ts - timedelta(hours=hours_before_0900)
    series = tiny_origin_series(close_at, H4_DURATION)
    fvg = FVG(start_index=0, end_index=2, top=top, bottom=bottom, direction=direction, fill_status="open")
    return [fvg], series


def _trading_context(session_date):
    trading_days = trading_days_range(date(2024, 5, 1), session_date)
    return trading_days, trading_days.index(session_date)


def _build_session(fvg_top, fvg_bottom, empty_zones=False):
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    m15 = m15_series(candles)
    k_0900 = len(reference)

    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = _live_bearish_crt()
    trading_days, session_day_index = _trading_context(SESSION_DATE)

    if empty_zones:
        h4_fvgs, h4_series = [], tiny_origin_series(current_open_ts - timedelta(hours=8), H4_DURATION)
    else:
        h4_fvgs, h4_series = _zone_fvg(current_open_ts, fvg_top, fvg_bottom)

    return dict(
        m15_series=m15, current_open_ts=current_open_ts, crts=[crt], k_0900=k_0900, config=config,
        swings=swings, indices=indices, session_day_index=session_day_index, trading_days=trading_days,
        h4_fvgs=h4_fvgs, h4_series=h4_series, d1_fvgs=[], d1_series=h4_series,
    )


def test_opened_inside_at_the_sweep_bar_resolves_via_exit_then_reentry():
    # The zone [1.01, 1.03] already overlaps the window's own first bar (bar 0, the sweep bar
    # itself: high=1.02) -- S5's "opened inside" case, never an immediate touch even though it
    # coincides with the sweep. bar1 (low=1.00) stays inside; bar2 (low=0.96) exits below 1.01;
    # the post-window flat filler at base=0.96 never re-enters [1.01,1.03], so NO valid touch
    # exists from this zone within the window -- confirming the rule does not silently treat
    # "overlaps the sweep bar" as sufficient.
    kwargs = _build_session(fvg_top=1.03, fvg_bottom=1.01)
    result = evaluate_session_variant(**kwargs)
    assert result.opened_inside_timeframes == ("H4",)
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "zone_untouched"
    assert result.lenient_touch_index == result.sweep_index  # the lenient diagnostic WOULD have passed immediately


def test_classify_touch_order_three_way():
    from fvgsel.zones import classify_touch_order
    assert classify_touch_order(3, 5) == "touch_before_sweep"
    assert classify_touch_order(7, 5) == "sweep_before_touch"
    assert classify_touch_order(5, 5) == "same_bar_unresolved"


def test_touch_strictly_after_sweep_is_recorded():
    # Zone positioned so the sweep bar (0) does NOT touch it, but a later bar (before confirmation) does.
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    # bar 1 (window-relative) has high=1.07 (bar1 of seq) -- place a zone that only bar1 touches, not bar0.
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    m15 = m15_series(candles)
    k_0900 = len(reference)
    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = _live_bearish_crt()
    trading_days, session_day_index = _trading_context(SESSION_DATE)
    # zone [1.065, 1.075]: bar0 range [0.99,1.02] no overlap; bar1 range [1.00,1.07] overlaps (high=1.07>=1.065).
    h4_fvgs, h4_series = _zone_fvg(current_open_ts, top=1.075, bottom=1.065)

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices, session_day_index, trading_days,
        h4_fvgs, h4_series, [], h4_series,
    )
    assert result.sweep_index == k_0900  # sweep at bar 0
    assert result.touch_index == k_0900 + 1  # touch at bar 1, strictly after the sweep
    assert result.touch_order == "sweep_before_touch"


def test_no_qualifying_zone_at_0900():
    kwargs = _build_session(fvg_top=None, fvg_bottom=None, empty_zones=True)
    result = evaluate_session_variant(**kwargs)
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "no_qualifying_zone"


def test_touch_only_after_confirmation_does_not_rescue_the_candidate():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    # Zone [1.08, 1.10]: above the open (1.00, bearish-eligible) and above every one of the
    # confirm sequence's own bars (max high 1.07) and the default rest-of-window filler (0.96ish)
    # -- touched only via the explicit override at window-relative bar 10 (well after
    # confirmation at bar 4).
    override(candles, len(reference) + 10, low=1.085, high=1.095, open=1.09, close=1.09)
    m15 = m15_series(candles)
    k_0900 = len(reference)
    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = _live_bearish_crt()
    trading_days, session_day_index = _trading_context(SESSION_DATE)
    h4_fvgs, h4_series = _zone_fvg(current_open_ts, top=1.10, bottom=1.08)

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices, session_day_index, trading_days,
        h4_fvgs, h4_series, [], h4_series,
    )
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "touch_after_confirmation"
    assert result.touch_index > result.confirmation_index


def test_full_gate_pass_reaches_resolve_candidate():
    # Same reference/sequence as test_touch_strictly_after_sweep_is_recorded (proven to sweep at
    # bar 0 and reach confirmation) -- zone [1.065, 1.075] is touched naturally by bar 1's own
    # high (1.07), with no manual override needed. reference.low=0.10 is far from the entry,
    # giving an easy RR pass for a bearish trade (target = reference.low).
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    m15 = m15_series(candles)
    k_0900 = len(reference)
    config = default_config(min_risk_reward=2.0)
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = _live_bearish_crt()
    trading_days, session_day_index = _trading_context(SESSION_DATE)
    h4_fvgs, h4_series = _zone_fvg(current_open_ts, top=1.075, bottom=1.065)

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices, session_day_index, trading_days,
        h4_fvgs, h4_series, [], h4_series,
    )
    assert result.opened_inside_timeframes == ()
    assert result.touch_index == k_0900 + 1
    assert result.touch_order == "sweep_before_touch"  # sweep at bar 0, touch at bar 1
    assert result.outcome in (ENTERED, "RR_FLOOR_REJECTED", "UNFILLED_ORDER")


def test_crt_resolved_before_confirmation_short_circuits_before_the_zone_selection():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    m15 = m15_series(candles)
    k_0900 = len(reference)
    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = DailyCRT(
        crt_id=0, direction="bearish", c1_date=date(2024, 6, 7), c2_date=date(2024, 6, 10),
        activation_index=0, target=0.97, protected_level=99.0,
        resolution="COMPLETED", resolved_at_index=k_0900 + 2, tracking_gap=False,
    )
    trading_days, session_day_index = _trading_context(SESSION_DATE)
    h4_fvgs, h4_series = _zone_fvg(current_open_ts, top=1.03, bottom=1.01)

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices, session_day_index, trading_days,
        h4_fvgs, h4_series, [], h4_series,
    )
    assert result.outcome == CRT_RESOLVED_BEFORE_CONFIRMATION
    assert result.n_selected_zones == 0  # the zone-selection step was never reached
