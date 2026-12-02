from datetime import date, timedelta

from conftest import (
    M15, bearish_confirm_sequence, default_config, flat_bucket, m15_series, ny_ts, override,
)

from core.candle import Candle, OHLCSeries
from primitives.fvg import FVG
from primitives.swing import detect_swings

from pcrt.daily_crt_lifecycle import DailyCRT
from fvgf.session import (
    CRT_RESOLVED_BEFORE_CONFIRMATION, ENTERED, NO_FVG_TOUCH_BY_CONFIRMATION, evaluate_session_variant,
)

SESSION_DATE = date(2024, 6, 10)
H4_COUNT = 16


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


def _known_zone_series(origin_close_ts):
    """A tiny 3-candle OHLCSeries whose own `end_index`=2 candle closes
    exactly at `origin_close_ts` -- `available_at` makes the zone known
    strictly after that instant."""
    return OHLCSeries(
        candles=(
            Candle(origin_close_ts - 2 * timedelta(hours=4), 1.0, 1.0, 1.0, 1.0),
            Candle(origin_close_ts - timedelta(hours=4), 1.0, 1.0, 1.0, 1.0),
            Candle(origin_close_ts - timedelta(hours=4), 1.0, 1.0, 1.0, 1.0),
        ),
        instrument="TEST", timeframe="H4",
    )


def _build_session(fvg_top, fvg_bottom, touch_override_index=None, touch_value=None, empty_zones=False):
    """Bearish CRT live throughout; H4 reference tuned so the mirrored
    bearish confirm sequence's own bar 0 triggers the sweep AND is the
    Model-1 anchor (same fixture technique as pcrt/tests/test_session.py).
    """
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    if touch_override_index is not None:
        override(candles, touch_override_index, **touch_value)
    m15 = m15_series(candles)
    k_0900 = len(reference)

    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = _live_bearish_crt()

    if empty_zones:
        h4_fvgs, d1_fvgs = [], []
    else:
        h4_fvgs = [FVG(start_index=0, end_index=2, top=fvg_top, bottom=fvg_bottom, direction="bearish", fill_status="open")]
        d1_fvgs = []
    origin_series = _known_zone_series(current_open_ts - timedelta(hours=4))

    return dict(
        m15_series=m15, current_open_ts=current_open_ts, crts=[crt], k_0900=k_0900, config=config,
        swings=swings, indices=indices, h4_fvgs=h4_fvgs, h4_series=origin_series,
        d1_fvgs=d1_fvgs, d1_series=origin_series,
    )


def test_gate_passes_when_zone_touched_before_confirmation():
    # bar0 of the mirrored bearish sequence has high=1.02 -- zone [1.01, 1.03] overlaps it.
    kwargs = _build_session(fvg_top=1.03, fvg_bottom=1.01)
    result = evaluate_session_variant(**kwargs)
    assert result.touch_index == kwargs["k_0900"]  # window-relative 0 == k_0900 global
    assert result.confirmation_index > result.touch_index
    assert result.touch_timeframes == ("H4",)
    assert result.outcome in (ENTERED, "RR_FLOOR_REJECTED", "UNFILLED_ORDER")


def test_no_qualifying_zone_at_0900():
    kwargs = _build_session(fvg_top=None, fvg_bottom=None, empty_zones=True)
    result = evaluate_session_variant(**kwargs)
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "no_qualifying_zone"
    assert result.n_known_zones == 0


def test_zone_present_but_never_touched():
    # Zone far away from all price action in the window.
    kwargs = _build_session(fvg_top=5.00, fvg_bottom=4.90)
    result = evaluate_session_variant(**kwargs)
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "zone_untouched"
    assert result.n_known_zones == 1


def test_touch_only_after_confirmation_does_not_authorize():
    # Confirmation happens at window-relative bar 4; the zone [0.80, 0.82] overlaps NONE of the
    # confirm sequence's own bars (ranges [0.95, 1.07]) nor the default rest-of-window filler
    # ([0.959, 0.961]) -- only the explicit override at window-relative bar 10 touches it.
    kwargs = _build_session(
        fvg_top=0.82, fvg_bottom=0.80,
        touch_override_index=len(_reference_bucket(SESSION_DATE, 1.01, 0.10)) + 10,
        touch_value=dict(low=0.805, high=0.815),
    )
    result = evaluate_session_variant(**kwargs)
    assert result.outcome == NO_FVG_TOUCH_BY_CONFIRMATION
    assert result.fvg_no_touch_reason == "touch_after_confirmation"
    assert result.touch_index is not None and result.touch_index > result.confirmation_index


def test_crt_resolved_before_confirmation_short_circuits_before_the_fvg_gate():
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
    # CRT resolves (target 0.97 touched) right at the sweep bar itself -- before confirmation.
    crt = DailyCRT(
        crt_id=0, direction="bearish", c1_date=date(2024, 6, 7), c2_date=date(2024, 6, 10),
        activation_index=0, target=0.97, protected_level=99.0,
        resolution="COMPLETED", resolved_at_index=k_0900 + 2, tracking_gap=False,
    )
    h4_fvgs = [FVG(start_index=0, end_index=2, top=1.03, bottom=1.01, direction="bearish", fill_status="open")]
    origin_series = _known_zone_series(current_open_ts - timedelta(hours=4))

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices,
        h4_fvgs, origin_series, [], origin_series,
    )
    assert result.outcome == CRT_RESOLVED_BEFORE_CONFIRMATION
    assert result.fvg_no_touch_reason is None  # the FVG gate was never reached


def test_touch_at_1300_boundary_is_tagged():
    # Push confirmation to the window's LAST bar (window-relative 15 = 11-bar prefix + bar 4 of
    # the 5-bar sequence), and tune the FVG zone to overlap ONLY that same last bar's own range
    # ([0.95, 0.99], the mirrored sequence's bar 4) -- not bars 0-3 (lows >= 0.96) and not the
    # flat prefix/post-window filler (1.25 / 0.96±0.001) -- so touch and confirmation coincide
    # on the window's final, boundary bar.
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    # Same reference bounds as the default fixture: reference.high=1.01 sits just below the
    # confirm sequence's own bar-0 high (1.02), so the sweep (and Model-1 anchor) trigger
    # exactly when the sequence starts, at window-relative 11.
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    prefix = flat_bucket(current_open_ts, 11, base=0.5, flat_delta=0.0001)
    seq = bearish_confirm_sequence(current_open_ts + 11 * M15)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=1.06, flat_delta=0.001)
    candles = reference + prefix + seq + post_window
    m15 = m15_series(candles)
    k_0900 = len(reference)
    config = default_config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]
    crt = DailyCRT(
        crt_id=0, direction="bearish", c1_date=date(2024, 6, 7), c2_date=date(2024, 6, 10),
        activation_index=0, target=0.10, protected_level=99.0,
        resolution="LIVE_AT_DATA_END", resolved_at_index=None, tracking_gap=False,
    )
    h4_fvgs = [FVG(start_index=0, end_index=2, top=0.955, bottom=0.945, direction="bearish", fill_status="open")]
    origin_series = _known_zone_series(current_open_ts - timedelta(hours=4))

    result = evaluate_session_variant(
        m15, current_open_ts, [crt], k_0900, config, swings, indices,
        h4_fvgs, origin_series, [], origin_series,
    )
    assert result.confirmation_index == k_0900 + 15  # window-relative 11+4=15, the window's last bar
    assert result.touch_index == k_0900 + 15
    assert result.touch_at_1300_boundary is True
