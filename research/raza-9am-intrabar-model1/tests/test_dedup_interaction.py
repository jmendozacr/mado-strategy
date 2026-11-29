from datetime import datetime, timedelta
from types import SimpleNamespace

from core.candle import Candle

from raza_9am_model1.pipeline import SignalClassification, dedup_interaction_check

_T0 = datetime(2024, 6, 10, 13, 0)
M15 = timedelta(minutes=15)


def _candles(n=5, base=1.1000):
    return tuple(
        Candle(_T0 + i * M15, open=base, high=base + 0.0005, low=base - 0.0005, close=base)
        for i in range(n)
    )


def _record(anchor_index, direction, entry_type, origin_index, signal_id, confirmation_index=4):
    signal = SimpleNamespace(
        anchor_index=anchor_index, direction=direction, entry_type=entry_type,
        origin_index=origin_index, signal_id=signal_id,
    )
    aligned = SimpleNamespace(ltf_signal=signal)
    return SimpleNamespace(aligned=aligned, confirmation_index=confirmation_index)


def _classification(close_position):
    return SignalClassification(
        stable_id="sid", symbol="EURUSD", direction="bullish",
        current_open_ts=_T0, order_placed_ts=_T0, h4_close_available_ts=_T0,
        cohort="primary", confirming_close=1.1000, reference_low=1.0990, reference_high=1.1010,
        close_position=close_position,
    )


def test_two_colliding_signals_same_winner_in_both_arms_when_both_pass_gate():
    candles = _candles()
    r1 = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=5, signal_id="sig-low-origin")
    r2 = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=9, signal_id="sig-high-origin")
    confirmed = [(r1, "sid-1"), (r2, "sid-2")]
    classifications = {"sid-1": _classification("INSIDE"), "sid-2": _classification("INSIDE")}

    result = dedup_interaction_check(confirmed, classifications, candles)
    assert result["n_groups_with_collision"] == 1
    assert result["n_agree"] == 1
    assert result["n_different_winner"] == 0
    assert result["n_group_disappeared"] == 0


def test_gate_removing_the_arm_a_winner_lets_the_other_signal_win_in_b():
    candles = _candles()
    winner_a = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=5, signal_id="sig-winner-a")
    loser_a = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=9, signal_id="sig-loser-a")
    confirmed = [(winner_a, "sid-winner"), (loser_a, "sid-loser")]
    classifications = {"sid-winner": _classification("OUTSIDE"), "sid-loser": _classification("INSIDE")}

    result = dedup_interaction_check(confirmed, classifications, candles)
    assert result["n_groups_with_collision"] == 1
    assert result["n_different_winner"] == 1
    assert result["examples"][0]["winner_a_stable_id"] == "sid-winner"
    assert result["examples"][0]["winner_b_stable_id"] == "sid-loser"


def test_entire_dedup_group_rejected_by_gate_is_reported_as_disappeared():
    candles = _candles()
    r1 = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=5, signal_id="sig-1")
    r2 = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=9, signal_id="sig-2")
    confirmed = [(r1, "sid-1"), (r2, "sid-2")]
    classifications = {"sid-1": _classification("OUTSIDE"), "sid-2": _classification("EXACT_BOUNDARY")}

    result = dedup_interaction_check(confirmed, classifications, candles)
    assert result["n_group_disappeared"] == 1
    assert result["n_different_winner"] == 0


def test_no_collision_when_signals_have_distinct_dedup_keys():
    candles = _candles()
    r1 = _record(anchor_index=0, direction="bullish", entry_type="wick", origin_index=5, signal_id="sig-1")
    r2 = _record(anchor_index=1, direction="bullish", entry_type="wick", origin_index=9, signal_id="sig-2")
    confirmed = [(r1, "sid-1"), (r2, "sid-2")]
    classifications = {"sid-1": _classification("INSIDE"), "sid-2": _classification("INSIDE")}

    result = dedup_interaction_check(confirmed, classifications, candles)
    assert result["n_groups_with_collision"] == 0
