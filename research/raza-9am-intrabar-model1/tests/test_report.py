from raza_9am_stats.report import classify_pair, funnel_and_outcome, primary_paired_diff_ci


def test_classify_pair_both_closed_is_unaffected():
    assert classify_pair("win", 1.5, "win", 1.5) == "UNAFFECTED"


def test_classify_pair_both_never_execute_is_both_zero():
    assert classify_pair(None, None, None, None) == "BOTH_ZERO"


def test_classify_pair_a_loss_b_rejected_is_loss_avoided():
    assert classify_pair("loss", -1.2, None, None) == "LOSS_AVOIDED"


def test_classify_pair_a_win_b_rejected_is_gain_forgone():
    assert classify_pair("win", 2.0, None, None) == "GAIN_FORGONE"


def test_classify_pair_b_only_execution_is_dedup_rescued():
    assert classify_pair(None, None, "win", 1.0) == "DEDUP_RESCUED"


def test_classify_pair_a_open_b_not_open_is_no_longer_censored():
    assert classify_pair("open", None, None, None) == "NO_LONGER_CENSORED"


def test_classify_pair_b_open_a_not_open_is_newly_censored():
    assert classify_pair("win", 1.0, "open", None) == "NEWLY_CENSORED"


def test_funnel_and_outcome_counts_and_means():
    signals = {
        ("EURUSD", "s1"): {"arm_a": {"candidate": True, "filled": True, "outcome": "win", "r_multiple": 2.0}},
        ("EURUSD", "s2"): {"arm_a": {"candidate": True, "filled": True, "outcome": "loss", "r_multiple": -1.0}},
        ("EURUSD", "s3"): {"arm_a": {"candidate": True, "filled": False, "outcome": None, "r_multiple": None}},
        ("EURUSD", "s4"): {"arm_a": {"candidate": False, "filled": False, "outcome": None, "r_multiple": None}},
    }
    result = funnel_and_outcome(signals, "arm_a")
    assert result["n_confirmed"] == 4
    assert result["n_candidate"] == 3
    assert result["n_filled"] == 2
    assert result["n_closed"] == 2
    assert result["total_net_r"] == 1.0
    assert result["mean_r_per_confirmation"] == 0.25
    assert result["mean_r_per_closed_trade"] == 0.5
    assert result["win_rate"] == 0.5


def test_primary_paired_diff_ci_zero_when_arms_identical():
    signals = {
        ("EURUSD", "s1"): {
            "cohort": "primary", "current_open_ts": "2024-06-10T13:00:00",
            "arm_a": {"outcome": "win", "r_multiple": 2.0}, "arm_b": {"outcome": "win", "r_multiple": 2.0},
        },
        ("EURUSD", "s2"): {
            "cohort": "primary", "current_open_ts": "2024-06-11T13:00:00",
            "arm_a": {"outcome": "loss", "r_multiple": -1.0}, "arm_b": {"outcome": "loss", "r_multiple": -1.0},
        },
    }
    result = primary_paired_diff_ci(signals, cohort="primary")
    assert result["n_pairs"] == 2
    assert result["point_estimate"] == 0.0


def test_primary_paired_diff_ci_excludes_open_trades_and_other_cohorts():
    signals = {
        ("EURUSD", "s1"): {
            "cohort": "primary", "current_open_ts": "2024-06-10T13:00:00",
            "arm_a": {"outcome": "win", "r_multiple": 2.0}, "arm_b": {"outcome": "win", "r_multiple": 3.0},
        },
        ("EURUSD", "s2"): {
            "cohort": "primary", "current_open_ts": "2024-06-11T13:00:00",
            "arm_a": {"outcome": "open", "r_multiple": None}, "arm_b": {"outcome": None, "r_multiple": None},
        },
        ("EURUSD", "s3"): {
            "cohort": "boundary", "current_open_ts": "2024-06-12T13:00:00",
            "arm_a": {"outcome": "win", "r_multiple": 5.0}, "arm_b": {"outcome": "win", "r_multiple": 5.0},
        },
    }
    result = primary_paired_diff_ci(signals, cohort="primary")
    assert result["n_pairs"] == 1
    assert result["point_estimate"] == 1.0
