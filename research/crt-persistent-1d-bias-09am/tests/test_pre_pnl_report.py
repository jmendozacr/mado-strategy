from pcrt_stats.pre_pnl_report import (
    classification, crts_completed_between_0900_and_confirmation, overlap_and_conflict_counts,
    transition_matrix,
)


def _a(outcome, daily_bias=None):
    return {"outcome": outcome, "daily_bias": daily_bias}


def _b(outcome, daily_bias=None, bias_reason=None, n_live_same_direction=0, state_uncertain=False, r_multiple=None, trade_outcome=None):
    return {
        "outcome": outcome, "daily_bias": daily_bias, "bias_reason": bias_reason,
        "n_live_same_direction": n_live_same_direction, "state_uncertain": state_uncertain,
        "r_multiple": r_multiple, "trade_outcome": trade_outcome,
    }


def test_classification_missing_data_is_excluded_not_neutral():
    assert classification(_a("MISSING_DATA")) is None
    assert classification(_a("NO_DAILY_BIAS")) == "neutral"
    assert classification(_a("ENTERED", daily_bias="bullish")) == "bullish"


def test_transition_matrix_counts_neutral_to_directional():
    sessions = {
        ("EURUSD", "2024-01-01"): {"arm_a": _a("NO_DAILY_BIAS"), "arm_b": _b("ENTERED", daily_bias="bearish", bias_reason="OK")},
        ("EURUSD", "2024-01-02"): {"arm_a": _a("ENTERED", daily_bias="bullish"), "arm_b": _b("NO_SWEEP_BY_1300", daily_bias="bullish", bias_reason="OK")},
        ("EURUSD", "2024-01-03"): {"arm_a": _a("MISSING_DATA"), "arm_b": _b("ENTERED", daily_bias="bullish", bias_reason="OK")},
    }
    result = transition_matrix(sessions)
    assert result["matrix"]["neutral"]["bearish"] == 1
    assert result["matrix"]["bullish"]["bullish"] == 1  # same direction, downstream outcome differs -- still "bullish->bullish"
    assert result["n_excluded_missing_data"] == 1
    assert result["n_sessions_compared"] == 2
    assert result["n_changed"] == 1


def test_crts_completed_between_0900_and_confirmation_reports_arm_a_side_by_side():
    sessions = {
        ("EURUSD", "2024-01-01"): {
            "arm_a": _a("ENTERED", daily_bias="bearish"),
            "arm_b": {**_b("CRT_RESOLVED_BEFORE_CONFIRMATION", daily_bias="bearish", bias_reason="OK")},
        },
        ("USDCAD", "2024-01-01"): {"arm_a": _a("NO_DAILY_BIAS"), "arm_b": _b("EXPIRED", daily_bias="bearish", bias_reason="OK")},
    }
    # patch arm_a's r_multiple for the hit session
    sessions[("EURUSD", "2024-01-01")]["arm_a"]["r_multiple"] = 2.5
    result = crts_completed_between_0900_and_confirmation(sessions)
    assert result["n_total"] == 1
    assert result["by_instrument"] == {"EURUSD": 1}
    assert result["arm_a_outcome_on_same_sessions"] == {"ENTERED": 1}


def test_overlap_and_conflict_counts():
    sessions = {
        ("EURUSD", "2024-01-01"): {"arm_a": _a("NO_DAILY_BIAS"), "arm_b": _b("NO_SWEEP_BY_1300", daily_bias="bearish", bias_reason="OK", n_live_same_direction=2)},
        ("USDCAD", "2024-01-01"): {"arm_a": _a("NO_DAILY_BIAS"), "arm_b": _b("NO_ACTIVE_CRT", bias_reason="CRT_DIRECTION_CONFLICT")},
        ("AUDUSD", "2024-01-02"): {"arm_a": _a("NO_DAILY_BIAS"), "arm_b": _b("NO_SWEEP_BY_1300", daily_bias="bullish", bias_reason="OK", n_live_same_direction=1, state_uncertain=True)},
    }
    result = overlap_and_conflict_counts(sessions)
    assert result["n_live_same_direction_distribution"] == {1: 1, 2: 1}
    assert result["n_multi_crt_sessions"] == 1
    assert result["conflict_total"] == 1
    assert result["conflict_by_instrument"] == {"USDCAD": 1}
    assert result["state_uncertain_total"] == 1
