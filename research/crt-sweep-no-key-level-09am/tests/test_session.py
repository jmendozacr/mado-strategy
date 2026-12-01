from datetime import date

from conftest import M15, flat_bucket, ny_ts, override

from core.candle import Candle, OHLCSeries
from core.config import BacktestConfig, DetectorConfig
from primitives.swing import detect_swings

from nkl.session import (
    EXPIRED, MISSING_DATA, NO_DAILY_BIAS, NO_SWEEP_BY_1300, evaluate_session,
)

SESSION_DATE = date(2024, 6, 10)
H4_COUNT = 16


def _config(min_risk_reward=2.0, trading_cost_price=0.0):
    backtest = BacktestConfig(
        sl_buffer_atr_multiple=0.3, min_stop_distance_price=0.0, min_risk_reward=min_risk_reward,
        trading_cost_price=trading_cost_price, kill_zone_gated=False, max_fill_wait=20,
        partial_fraction=0.0, breakeven_after_partial=False,
    )
    return DetectorConfig(backtest=backtest)


def _reference_bucket(session_date, high, low, base=None):
    """16 M15 bars (05:00-09:00 NY), flat except one bar carrying the
    bucket's own high/low -- same technique as test_h4_setup.py's
    `_reference_and_current`."""
    base = base if base is not None else (high + low) / 2
    reference_open = ny_ts(session_date.year, session_date.month, session_date.day, 5)
    candles = flat_bucket(reference_open, H4_COUNT, base=base, flat_delta=0.0001)
    override(candles, 0, open=base, high=high, low=low, close=base)
    return candles


def _confirm_sequence(open_ts):
    """The same zero-invalidation bullish anchor/engulf/retest/confirm
    sequence verified by research/raza-h4-fvg-9am-variant/tests/
    test_m15_entry.py and test_candidate_and_fill.py -- anchor at bar 0
    (low=1.00), confirms at bar 4 (close=1.06)."""
    return [
        Candle(open_ts + 0 * M15, open=1.02, high=1.03, low=1.00, close=1.01),
        Candle(open_ts + 1 * M15, open=1.01, high=1.02, low=0.95, close=0.96),
        Candle(open_ts + 2 * M15, open=0.97, high=1.06, low=0.96, close=1.05),
        Candle(open_ts + 3 * M15, open=1.05, high=1.06, low=0.99, close=1.03),
        Candle(open_ts + 4 * M15, open=1.04, high=1.07, low=1.03, close=1.06),
    ]


def _m15_series(candles):
    return OHLCSeries(candles=tuple(candles), instrument="TEST", timeframe="M15")


def _swings_for(m15, config):
    swings = detect_swings(m15, config.swing)
    return swings, [s.index for s in swings]


def test_missing_data_when_reference_candle_incomplete():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    # Only 4 bars of the required 16-bar 05:00-09:00 bucket exist.
    candles = flat_bucket(current_open_ts - 4 * M15, 4, base=1.10)
    m15 = _m15_series(candles)
    config = _config()
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.outcome == MISSING_DATA


def test_no_daily_bias_passed_through_when_bias_is_none_and_not_missing_data():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    m15 = _m15_series(flat_bucket(current_open_ts, 1, base=1.10))
    config = _config()

    result = evaluate_session(m15, current_open_ts, None, "NO_SWEEP", config, [], [])
    assert result.outcome == NO_DAILY_BIAS
    assert result.bias_reason == "NO_SWEEP"


def test_missing_data_when_bias_is_none_for_missing_data_reason():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    m15 = _m15_series(flat_bucket(current_open_ts, 1, base=1.10))
    config = _config()

    result = evaluate_session(m15, current_open_ts, None, "MISSING_DATA", config, [], [])
    assert result.outcome == MISSING_DATA


def test_no_sweep_by_1300_when_price_never_breaches_reference_low():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.1005, low=1.0995, base=1.1000)
    # Window stays flat, inside the reference range -- never sweeps the low.
    window = flat_bucket(current_open_ts, 16, base=1.1000, flat_delta=0.0001)
    candles = reference + window
    m15 = _m15_series(candles)
    config = _config()
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.outcome == NO_SWEEP_BY_1300
    assert result.reference_high == 1.1005
    assert result.reference_low == 1.0995


def test_equal_touch_of_reference_low_is_not_a_sweep():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.1005, low=1.0995, base=1.1000)
    window = flat_bucket(current_open_ts, 16, base=1.1000, flat_delta=0.0001)
    # bar 0's low lands EXACTLY on reference.low -- a touch, not a breach.
    override(window, 0, low=1.0995)
    candles = reference + window
    m15 = _m15_series(candles)
    config = _config()
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.outcome == NO_SWEEP_BY_1300


def test_expired_when_sweep_occurs_but_model1_never_confirms():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.1005, low=1.0995, base=1.1000)
    window = flat_bucket(current_open_ts, 16, base=1.1000, flat_delta=0.0001)
    override(window, 0, low=1.0900)  # sweeps the low, but nothing ever confirms
    candles = reference + window
    m15 = _m15_series(candles)
    config = _config()
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.outcome == EXPIRED
    assert result.sweep_index is not None


def test_enter_when_sweep_and_model1_confirm_and_price_touches_entry():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    # reference.high=1.50 gives a wide bullish target; reference.low=1.01
    # sits just above the confirm sequence's own anchor-bar low (1.00), so
    # that bar is both the sweep AND the Model-1 anchor -- one event, not two.
    reference = _reference_bucket(SESSION_DATE, high=1.50, low=1.01, base=1.25)
    seq = _confirm_sequence(current_open_ts)
    touch_bar = [Candle(current_open_ts + 5 * M15, open=1.06, high=1.07, low=0.50, close=1.06)]
    rest_of_window = flat_bucket(current_open_ts + 6 * M15, 10, base=1.06, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=1.06, flat_delta=0.001)
    candles = reference + seq + touch_bar + rest_of_window + post_window
    m15 = _m15_series(candles)
    config = _config(min_risk_reward=2.0)
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.outcome == "ENTERED"
    assert result.sweep_index is not None
    assert result.confirmation_index is not None
    assert result.confirmation_index > result.sweep_index
    assert result.confirmed_at_1300_boundary is False
    assert result.trade_outcome in ("win", "loss", "open")


def test_confirmed_at_1300_boundary_is_tagged():
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.50, low=1.01, base=1.25)
    # Push the confirm sequence to the LAST 5 bars of the 16-bar window
    # (window-relative offsets 11-15), so confirmation lands on the final
    # bar, whose own close is exactly 13:00 NY.
    prefix = flat_bucket(current_open_ts, 11, base=1.25, flat_delta=0.0001)
    seq = _confirm_sequence(current_open_ts + 11 * M15)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=1.06, flat_delta=0.001)
    candles = reference + prefix + seq + post_window
    m15 = _m15_series(candles)
    config = _config(min_risk_reward=0.0)  # isolate the boundary tag from the RR/fill path
    swings, indices = _swings_for(m15, config)

    result = evaluate_session(m15, current_open_ts, "bullish", "OK", config, swings, indices)
    assert result.confirmation_index == 11 + len(reference) + 4
    assert result.confirmed_at_1300_boundary is True
