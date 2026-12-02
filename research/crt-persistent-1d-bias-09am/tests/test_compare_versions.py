from pcrt_stats.compare_versions import (
    block_bootstrap_by_date, common_evaluable_sessions, per_session_diff, trade_change_breakdown,
)


def _outcome(outcome, daily_bias=None, bias_reason=None, r_multiple=None, trade_outcome=None, state_uncertain=False):
    return {
        "outcome": outcome, "daily_bias": daily_bias, "bias_reason": bias_reason,
        "r_multiple": r_multiple, "trade_outcome": trade_outcome, "state_uncertain": state_uncertain,
    }


def test_common_evaluable_excludes_only_both_missing_and_can_drop_conflicts():
    pairs = {
        ("EURUSD", "2024-01-01"): {"arm_a": _outcome("MISSING_DATA"), "arm_b": _outcome("MISSING_DATA")},
        ("EURUSD", "2024-01-02"): {"arm_a": _outcome("MISSING_DATA"), "arm_b": _outcome("NO_ACTIVE_CRT", bias_reason="NO_ACTIVE_CRT")},
        ("EURUSD", "2024-01-03"): {"arm_a": _outcome("NO_DAILY_BIAS"), "arm_b": _outcome("NO_ACTIVE_CRT", bias_reason="CRT_DIRECTION_CONFLICT")},
    }
    full = common_evaluable_sessions(pairs)
    assert len(full) == 2  # only the first (both missing) is dropped
    unambiguous = common_evaluable_sessions(pairs, unambiguous_only=True)
    assert len(unambiguous) == 1  # the conflict session is also dropped here


def test_unambiguous_subset_also_drops_state_uncertain_sessions_not_just_conflicts():
    """Regression test for the post-publication correction: the first
    published run excluded only CRT_DIRECTION_CONFLICT from the
    unambiguous subset, missing state_uncertain entirely."""
    pairs = {
        ("EURUSD", "2024-01-01"): {"arm_a": _outcome("NO_DAILY_BIAS"), "arm_b": _outcome("NO_ACTIVE_CRT", bias_reason="NO_ACTIVE_CRT")},
        ("EURUSD", "2024-01-02"): {"arm_a": _outcome("NO_DAILY_BIAS"), "arm_b": _outcome("NO_ACTIVE_CRT", bias_reason="CRT_DIRECTION_CONFLICT")},
        ("EURUSD", "2024-01-03"): {
            "arm_a": _outcome("ENTERED", daily_bias="bullish", trade_outcome="win", r_multiple=1.0),
            "arm_b": _outcome("ENTERED", daily_bias="bullish", trade_outcome="win", r_multiple=1.0, state_uncertain=True),
        },
    }
    full = common_evaluable_sessions(pairs)
    assert len(full) == 3
    unambiguous = common_evaluable_sessions(pairs, unambiguous_only=True)
    assert len(unambiguous) == 1  # both the conflict AND the state_uncertain session are dropped
    assert ("EURUSD", "2024-01-01") in unambiguous


def test_added_removed_shared_changed_classification():
    pairs = {
        ("EURUSD", "2024-01-01"): {  # added: only B enters
            "arm_a": _outcome("NO_DAILY_BIAS"),
            "arm_b": _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=2.0),
        },
        ("EURUSD", "2024-01-02"): {  # removed: only A enters
            "arm_a": _outcome("ENTERED", daily_bias="bullish", trade_outcome="loss", r_multiple=-1.0),
            "arm_b": _outcome("CRT_RESOLVED_BEFORE_CONFIRMATION", daily_bias="bullish"),
        },
        ("EURUSD", "2024-01-03"): {  # shared: both enter, same direction
            "arm_a": _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=3.0),
            "arm_b": _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=3.0),
        },
        ("EURUSD", "2024-01-04"): {  # changed: both enter, different direction
            "arm_a": _outcome("ENTERED", daily_bias="bullish", trade_outcome="win", r_multiple=1.5),
            "arm_b": _outcome("ENTERED", daily_bias="bearish", trade_outcome="loss", r_multiple=-0.5),
        },
        ("EURUSD", "2024-01-05"): {"arm_a": _outcome("NO_DAILY_BIAS"), "arm_b": _outcome("NO_ACTIVE_CRT")},  # neither
    }
    result = trade_change_breakdown(pairs)
    assert result["added"]["n_sessions"] == 1
    assert result["added"]["r_diff_contribution"] == 2.0
    assert result["removed"]["n_sessions"] == 1
    assert result["removed"]["r_diff_contribution"] == 1.0  # 0 - (-1.0)
    assert result["shared"]["n_sessions"] == 1
    assert result["shared"]["r_diff_contribution"] == 0.0
    assert result["changed"]["n_sessions"] == 1
    assert result["changed"]["r_diff_contribution"] == -2.0  # -0.5 - 1.5
    assert result["neither"]["n_sessions"] == 1


def test_block_bootstrap_point_estimate_matches_sum_of_diffs():
    pairs = {
        ("EURUSD", "2024-01-01"): {
            "arm_a": _outcome("NO_DAILY_BIAS"),
            "arm_b": _outcome("ENTERED", daily_bias="bullish", trade_outcome="win", r_multiple=2.0),
        },
        ("USDCAD", "2024-01-02"): {"arm_a": _outcome("NO_DAILY_BIAS"), "arm_b": _outcome("NO_ACTIVE_CRT")},
    }
    result = block_bootstrap_by_date(pairs, unambiguous_only=False, n_boot=50, seed=1)
    assert result["point_estimate_total_r_diff"] == 2.0
    assert result["n_dates"] == 2
