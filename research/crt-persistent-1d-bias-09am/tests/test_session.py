from datetime import date

from conftest import M15, flat_bucket, ny_ts, override

from core.candle import Candle, OHLCSeries
from core.config import BacktestConfig, DetectorConfig
from primitives.swing import detect_swings

from pcrt.daily_crt_lifecycle import DailyCRT
from pcrt.session import CRT_RESOLVED_BEFORE_CONFIRMATION, ENTERED, evaluate_session_arm_b

SESSION_DATE = date(2024, 6, 10)
H4_COUNT = 16
_MIRROR_PIVOT = 2.02


def _config(min_risk_reward=0.0):
    backtest = BacktestConfig(
        sl_buffer_atr_multiple=0.3, min_stop_distance_price=0.0, min_risk_reward=min_risk_reward,
        trading_cost_price=0.0, kill_zone_gated=False, max_fill_wait=20,
        partial_fraction=0.0, breakeven_after_partial=False,
    )
    return DetectorConfig(backtest=backtest)


def _reference_bucket(session_date, high, low, base=None):
    base = base if base is not None else (high + low) / 2
    reference_open = ny_ts(session_date.year, session_date.month, session_date.day, 5)
    candles = flat_bucket(reference_open, H4_COUNT, base=base, flat_delta=0.0001)
    override(candles, 0, open=base, high=high, low=low, close=base)
    return candles


def _bearish_confirm_sequence(open_ts):
    """Mirror (price' = 2.02 - price) of the SAME zero-invalidation bullish
    anchor/engulf/retest/confirm sequence verified throughout this research
    line's own tests -- an affine reflection preserves every geometric
    relation `_track_anchor` checks, flipping bullish into bearish. Verified
    once by direct `confirm_in_ltf_window` call (scratch, not committed):
    CONFIRMED, bearish, anchor_index=1, confirmation_index=4 (window-relative)."""
    orig = [
        (1.02, 1.03, 1.00, 1.01), (1.01, 1.02, 0.95, 0.96), (0.97, 1.06, 0.96, 1.05),
        (1.05, 1.06, 0.99, 1.03), (1.04, 1.07, 1.03, 1.06),
    ]
    out = []
    for i, (o, h, l, c) in enumerate(orig):
        mo, mh, ml, mc = _MIRROR_PIVOT - o, _MIRROR_PIVOT - l, _MIRROR_PIVOT - h, _MIRROR_PIVOT - c
        out.append(Candle(open_ts + i * M15, open=mo, high=mh, low=ml, close=mc))
    return out


def _m15_series(candles):
    return OHLCSeries(candles=tuple(candles), instrument="TEST", timeframe="M15")


def _build_session(target_resolved_at_offset, resolution="COMPLETED"):
    """Reference H4 bucket (tuned so the mirrored sequence's own bar 0
    triggers the bearish H4 sweep AND is the Model-1 anchor, same as the
    no-key-level lab's own ENTER fixture), the bearish confirm sequence at
    the window's start, and a flat tail. Returns (series, current_open_ts,
    k_0900, crt)."""
    current_open_ts = ny_ts(SESSION_DATE.year, SESSION_DATE.month, SESSION_DATE.day, 9)
    reference = _reference_bucket(SESSION_DATE, high=1.01, low=0.10, base=0.5)
    seq = _bearish_confirm_sequence(current_open_ts)
    rest_of_window = flat_bucket(current_open_ts + 5 * M15, 11, base=0.96, flat_delta=0.001)
    post_window = flat_bucket(current_open_ts + 16 * M15, 40, base=0.96, flat_delta=0.001)
    candles = reference + seq + rest_of_window + post_window
    m15 = _m15_series(candles)
    k_0900 = len(reference)  # first bar of the window, right after the 16-bar reference bucket

    crt = DailyCRT(
        crt_id=0, direction="bearish", c1_date=date(2024, 6, 7), c2_date=date(2024, 6, 10),
        activation_index=0, target=0.97, protected_level=99.0,
        resolution=resolution,
        resolved_at_index=(k_0900 + target_resolved_at_offset) if target_resolved_at_offset is not None else None,
        tracking_gap=False,
    )
    return m15, current_open_ts, k_0900, crt


def test_crt_completed_before_confirmation_blocks_the_trade():
    # Target touched at window-relative bar 2 (09:30); Model-1 confirms at bar 4 (10:00) --
    # the brief's own acceptance case.
    m15, current_open_ts, k_0900, crt = _build_session(target_resolved_at_offset=2)
    config = _config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]

    result = evaluate_session_arm_b(m15, current_open_ts, [crt], k_0900, config, swings, indices)
    assert result.sweep_index is not None
    assert result.confirmation_index is not None
    assert result.outcome == CRT_RESOLVED_BEFORE_CONFIRMATION


def test_crt_still_live_at_confirmation_authorizes_normal_processing():
    # Target touched only at window-relative bar 10 -- well AFTER confirmation (bar 4).
    m15, current_open_ts, k_0900, crt = _build_session(target_resolved_at_offset=10)
    config = _config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]

    result = evaluate_session_arm_b(m15, current_open_ts, [crt], k_0900, config, swings, indices)
    assert result.outcome != CRT_RESOLVED_BEFORE_CONFIRMATION
    assert result.outcome in (ENTERED, "RR_FLOOR_REJECTED", "UNFILLED_ORDER")


def test_crt_live_at_data_end_also_authorizes_normal_processing():
    m15, current_open_ts, k_0900, crt = _build_session(target_resolved_at_offset=None, resolution="LIVE_AT_DATA_END")
    config = _config()
    swings = detect_swings(m15, config.swing)
    indices = [s.index for s in swings]

    result = evaluate_session_arm_b(m15, current_open_ts, [crt], k_0900, config, swings, indices)
    assert result.outcome != CRT_RESOLVED_BEFORE_CONFIRMATION


def test_no_active_crt_at_0900_short_circuits():
    m15, current_open_ts, k_0900, _ = _build_session(target_resolved_at_offset=2)
    config = _config()
    result = evaluate_session_arm_b(m15, current_open_ts, [], k_0900, config, [], [])
    assert result.outcome == "NO_ACTIVE_CRT"
