from raza_h4fvg_stats.reconcile import funnel_table, reconcile


def test_funnel_table_separates_weekend_calendar_uncertainty_and_qualifying_stages():
    sessions = {
        ("EURUSD", "2024-06-08"): {"outcome": "NO_DAILY_BIAS", "reason": "MISSING_DATA", "qualifying_h4_setup": False},  # Saturday
        ("EURUSD", "2024-06-09"): {"outcome": "NO_DAILY_BIAS", "reason": "MISSING_DATA", "qualifying_h4_setup": False},  # Sunday
        ("EURUSD", "2024-06-10"): {"outcome": "NO_DAILY_BIAS", "reason": "MISSING_DATA", "qualifying_h4_setup": False},  # Monday, calendar-uncertain
        ("EURUSD", "2024-06-11"): {"outcome": "NO_DAILY_BIAS", "reason": "NOT_INSIDE", "qualifying_h4_setup": False},  # Tuesday, genuine no-bias
        ("EURUSD", "2024-06-12"): {"outcome": "EXPIRED", "qualifying_h4_setup": True, "reason": None},  # Wednesday, qualifying
        ("EURUSD", "2024-06-13"): {"outcome": "ENTERED", "qualifying_h4_setup": True, "r_multiple": 2.5, "reason": None},  # Thursday
    }
    result = funnel_table(sessions, scheduled_only=False)
    assert result["n_calendar_dates"] == 6
    assert result["n_weekend_records"] == 2
    assert result["n_scheduled_sessions"] == 4
    assert result["n_calendar_uncertain_missing_data_at_daily_bias"] == 1
    assert result["n_evaluable_sessions"] == 3
    assert result["n_valid_no_bias_sessions"] == 1
    assert result["n_qualifying_h4_setup"] == 2
    assert result["n_entered"] == 1
    assert result["entered_r_values"] == [2.5]


def test_reconcile_classifies_weekend_removal_calendar_correction_and_unchanged_dates():
    baseline = {
        ("EURUSD", "2024-06-08"): {"outcome": "NO_DAILY_BIAS", "reason": "MISSING_DATA"},  # Saturday, buggy "session"
        ("EURUSD", "2024-06-10"): {"outcome": "NO_DAILY_BIAS", "reason": "MISSING_DATA"},  # Monday, forced by the bug
        ("EURUSD", "2024-06-12"): {"outcome": "EXPIRED", "reason": None, "r_multiple": None},  # Wednesday, unaffected
    }
    corrected = {
        # Saturday: never enumerated in the corrected run.
        ("EURUSD", "2024-06-10"): {"outcome": "ENTERED", "reason": None, "r_multiple": 1.5},  # Monday, real outcome now
        ("EURUSD", "2024-06-12"): {"outcome": "EXPIRED", "reason": None, "r_multiple": None},  # Wednesday, identical
    }
    result = reconcile(baseline, corrected)
    assert result["n_removed_as_weekend"] == 1
    assert result["n_calendar_corrected"] == 1
    assert result["n_unchanged"] == 1
    assert result["n_unexplained"] == 0
