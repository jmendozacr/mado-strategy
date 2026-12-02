from fvgf_stats.compare_versions import (
    block_bootstrap_by_date, excluded_trades_r, reconcile_retained_trades,
)


def _outcome(outcome, daily_bias=None, bias_reason=None, r_multiple=None, trade_outcome=None,
             sweep_index=None, confirmation_index=None, risk_reward=None, state_uncertain=False):
    return {
        "outcome": outcome, "daily_bias": daily_bias, "bias_reason": bias_reason,
        "r_multiple": r_multiple, "trade_outcome": trade_outcome, "sweep_index": sweep_index,
        "confirmation_index": confirmation_index, "risk_reward": risk_reward,
        "state_uncertain": state_uncertain,
    }


def test_reconciliation_passes_when_gate_passing_session_matches_control():
    control = _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=2.0, sweep_index=5, confirmation_index=9, risk_reward=3.0)
    variant = _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=2.0, sweep_index=5, confirmation_index=9, risk_reward=3.0)
    pairs = {("EURUSD", "2024-01-01"): {"control": control, "variant": variant}}
    result = reconcile_retained_trades(pairs)
    assert result["n_gate_passed_sessions_checked"] == 1
    assert result["n_mismatches"] == 0


def test_reconciliation_flags_a_real_mismatch():
    control = _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=2.0, sweep_index=5, confirmation_index=9, risk_reward=3.0)
    variant = _outcome("ENTERED", daily_bias="bearish", trade_outcome="loss", r_multiple=-1.0, sweep_index=5, confirmation_index=9, risk_reward=3.0)
    pairs = {("EURUSD", "2024-01-01"): {"control": control, "variant": variant}}
    result = reconcile_retained_trades(pairs)
    assert result["n_mismatches"] == 1
    assert "r_multiple" in result["mismatches"][0]["diffs"]


def test_reconciliation_skips_sessions_where_the_gate_did_not_pass():
    control = _outcome("ENTERED", daily_bias="bearish", trade_outcome="win", r_multiple=2.0)
    variant = _outcome("NO_FVG_TOUCH_BY_CONFIRMATION", daily_bias="bearish")
    pairs = {("EURUSD", "2024-01-01"): {"control": control, "variant": variant}}
    result = reconcile_retained_trades(pairs)
    assert result["n_gate_passed_sessions_checked"] == 0


def test_excluded_trades_r_separates_removed_and_added():
    pairs = {
        ("EURUSD", "2024-01-01"): {  # removed by the filter
            "control": _outcome("ENTERED", trade_outcome="win", r_multiple=3.0),
            "variant": _outcome("NO_FVG_TOUCH_BY_CONFIRMATION"),
        },
        ("EURUSD", "2024-01-02"): {  # added (should not happen by design, but checked, not assumed)
            "control": _outcome("NO_SWEEP_BY_1300"),
            "variant": _outcome("ENTERED", trade_outcome="loss", r_multiple=-1.0),
        },
    }
    result = excluded_trades_r(pairs)
    assert result["n_removed_by_filter"] == 1
    assert result["removed_control_r"] == 3.0
    assert result["n_added_by_filter"] == 1
    assert result["added_variant_r"] == -1.0


def test_block_bootstrap_point_estimate():
    pairs = {
        ("EURUSD", "2024-01-01"): {
            "control": _outcome("ENTERED", trade_outcome="win", r_multiple=3.0),
            "variant": _outcome("NO_FVG_TOUCH_BY_CONFIRMATION"),
        },
        ("USDCAD", "2024-01-02"): {
            "control": _outcome("NO_SWEEP_BY_1300"),
            "variant": _outcome("NO_SWEEP_BY_1300"),
        },
    }
    result = block_bootstrap_by_date(pairs, unambiguous_only=False, n_boot=50, seed=1)
    assert result["point_estimate_total_r_diff"] == -3.0
    assert result["n_dates"] == 2
