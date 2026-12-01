from nkl_stats.compare_versions import (
    added_sessions_breakdown, block_bootstrap_by_date, conflict_and_missing_counts,
    verify_identity_on_directional_1d,
)


def _outcome(outcome, daily_bias=None, bias_source=None, bias_reason=None, r_multiple=None, trade_outcome=None):
    return {
        "outcome": outcome, "daily_bias": daily_bias, "bias_reason": bias_reason, "bias_source": bias_source,
        "reference_high": None, "reference_low": None, "sweep_index": None, "confirmation_index": None,
        "confirmed_at_1300_boundary": None, "completed_h4_crt_label": None, "risk_reward": None,
        "r_multiple": r_multiple, "trade_outcome": trade_outcome,
    }


def test_identity_check_passes_when_versions_agree_on_directional_1d():
    a = _outcome("NO_SWEEP_BY_1300", daily_bias="bullish", bias_source="1d", bias_reason="OK")
    a_record = {**a, "bias_2d": None, "bias_2d_reason": "NOT_INSIDE", "bias_3d": None, "bias_3d_reason": "NOT_INSIDE"}
    b = _outcome("NO_SWEEP_BY_1300", daily_bias="bullish", bias_source="1d", bias_reason="OK")
    pairs = {("EURUSD", "2024-01-01"): {"version_a": a_record, "version_b": b}}

    result = verify_identity_on_directional_1d(pairs)
    assert result["n_directional_1d_sessions"] == 1
    assert result["n_identity_violations"] == 0


def test_identity_check_flags_a_real_violation():
    a = _outcome("ENTERED", daily_bias="bullish", bias_source="1d", bias_reason="OK", r_multiple=2.0, trade_outcome="win")
    a_record = {**a, "bias_2d": None, "bias_2d_reason": "OK", "bias_3d": None, "bias_3d_reason": "OK"}
    b = _outcome("EXPIRED", daily_bias="bullish", bias_source="1d", bias_reason="OK")  # should never happen -- a planted bug
    pairs = {("EURUSD", "2024-01-01"): {"version_a": a_record, "version_b": b}}

    result = verify_identity_on_directional_1d(pairs)
    assert result["n_identity_violations"] == 1


def test_added_sessions_breakdown_only_counts_sessions_1d_had_no_bias():
    a1 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="NO_SWEEP")
    a1_record = {**a1, "bias_2d": "bullish", "bias_2d_reason": "OK", "bias_3d": None, "bias_3d_reason": "NOT_INSIDE"}
    b1 = _outcome("ENTERED", daily_bias="bullish", bias_source="2d_only", bias_reason="OK", r_multiple=3.0, trade_outcome="win")

    a2 = _outcome("ENTERED", daily_bias="bearish", bias_source="1d", bias_reason="OK", r_multiple=1.0, trade_outcome="win")
    a2_record = {**a2, "bias_2d": None, "bias_2d_reason": "OK", "bias_3d": None, "bias_3d_reason": "OK"}
    b2 = _outcome("ENTERED", daily_bias="bearish", bias_source="1d", bias_reason="OK", r_multiple=1.0, trade_outcome="win")

    pairs = {
        ("EURUSD", "2024-01-01"): {"version_a": a1_record, "version_b": b1},
        ("USDCAD", "2024-01-01"): {"version_a": a2_record, "version_b": b2},
    }
    result = added_sessions_breakdown(pairs)
    assert "2d_only" in result
    assert result["2d_only"]["n_sessions"] == 1
    assert result["2d_only"]["total_r_contribution"] == 3.0
    assert "1d" not in result  # the already-directional session never counts as "added"


def test_conflict_and_missing_counts():
    a1 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="DOUBLE_SWEEP")
    a1_record = {**a1, "bias_2d": "bullish", "bias_2d_reason": "OK", "bias_3d": "bearish", "bias_3d_reason": "OK"}
    b1 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="HTF_BIAS_CONFLICT")

    a2 = _outcome("MISSING_DATA", daily_bias=None, bias_reason="MISSING_DATA")
    a2_record = {**a2, "bias_2d": None, "bias_2d_reason": "MISSING_DATA", "bias_3d": None, "bias_3d_reason": "MISSING_DATA"}
    b2 = _outcome("MISSING_DATA", daily_bias=None, bias_reason="MISSING_DATA")

    pairs = {
        ("EURUSD", "2024-01-01"): {"version_a": a1_record, "version_b": b1},
        ("USDCAD", "2024-01-02"): {"version_a": a2_record, "version_b": b2},
    }
    result = conflict_and_missing_counts(pairs)
    assert result["conflict_total"] == 1
    assert result["conflict_counts_by_instrument"] == {"EURUSD": 1}
    assert result["missing_1d_data_total"] == 1
    assert result["missing_1d_data_counts_by_instrument"] == {"USDCAD": 1}


def test_block_bootstrap_point_estimate_matches_sum_of_diffs():
    a1 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="NO_SWEEP")
    a1_record = {**a1, "bias_2d": "bullish", "bias_2d_reason": "OK", "bias_3d": None, "bias_3d_reason": "NOT_INSIDE"}
    b1 = _outcome("ENTERED", daily_bias="bullish", bias_source="2d_only", bias_reason="OK", r_multiple=3.0, trade_outcome="win")

    a2 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="NO_SWEEP")
    a2_record = {**a2, "bias_2d": None, "bias_2d_reason": "NOT_INSIDE", "bias_3d": None, "bias_3d_reason": "NOT_INSIDE"}
    b2 = _outcome("NO_DAILY_BIAS", daily_bias=None, bias_reason="NO_DAILY_BIAS")

    pairs = {
        ("EURUSD", "2024-01-01"): {"version_a": a1_record, "version_b": b1},
        ("USDCAD", "2024-01-02"): {"version_a": a2_record, "version_b": b2},
    }
    result = block_bootstrap_by_date(pairs, n_boot=100, seed=1)
    assert result["point_estimate_total_r_diff"] == 3.0  # only session 1 contributes (3.0 - 0.0)
    assert result["n_dates"] == 2
