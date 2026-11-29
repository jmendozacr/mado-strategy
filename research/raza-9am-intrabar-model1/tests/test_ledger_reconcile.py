from types import SimpleNamespace

from raza_9am_model1.ledger_reconcile import (
    PUBLISHED_BASELINE,
    reconcile_boundary_cohort,
    reconcile_ledger_join,
    reconcile_population,
)


def _signal(cohort, candidate, filled, outcome, r_multiple):
    return {
        "cohort": cohort,
        "arm_a": {"candidate": candidate, "filled": filled, "outcome": outcome, "r_multiple": r_multiple},
    }


def test_reconcile_population_matches_when_counts_equal_the_published_baseline():
    signals = {}
    for i in range(PUBLISHED_BASELINE["n_confirmed"]):
        if i < PUBLISHED_BASELINE["n_candidates"]:
            if i < PUBLISHED_BASELINE["n_filled"]:
                if i < PUBLISHED_BASELINE["n_closed"]:
                    outcome = "win"
                else:
                    outcome = "open"
                signals[f"sid-{i}"] = _signal("primary", True, True, outcome, 1.0 if outcome == "win" else None)
            else:
                signals[f"sid-{i}"] = _signal("primary", True, False, None, None)
        else:
            signals[f"sid-{i}"] = _signal("primary", False, False, None, None)

    result = reconcile_population(signals)
    assert result["matches"] is True
    assert result["computed"] == PUBLISHED_BASELINE


def test_reconcile_population_reports_mismatch_explicitly():
    signals = {"sid-1": _signal("primary", True, True, "win", 1.0)}
    result = reconcile_population(signals)
    assert result["matches"] is False
    assert result["computed"]["n_confirmed"] == 1


def test_reconcile_boundary_cohort_only_counts_boundary_signals():
    signals = {
        "sid-1": _signal("boundary", True, True, "win", 1.0),
        "sid-2": _signal("primary", True, True, "win", 1.0),
    }
    result = reconcile_boundary_cohort(signals)
    assert result["computed"]["n_confirmed"] == 1
    assert result["computed"]["n_filled"] == 1


def test_reconcile_ledger_join_flags_outcome_mismatch():
    signals = {"sid-1": _signal("primary", True, True, "win", 2.0)}
    ledger = {
        "sid-1": SimpleNamespace(
            identification=SimpleNamespace(event_id="sid-1"),
            operation=SimpleNamespace(outcome=SimpleNamespace(value="loss"), r_multiple=-1.0),
        ),
    }
    result = reconcile_ledger_join(signals, ledger)
    assert result["n_checked"] == 1
    assert result["n_mismatches"] == 1
    assert result["mismatches"][0]["issue"] == "outcome_mismatch"


def test_reconcile_ledger_join_flags_missing_ledger_row():
    signals = {"sid-1": _signal("primary", True, True, "win", 2.0)}
    result = reconcile_ledger_join(signals, {})
    assert result["n_mismatches"] == 1
    assert result["mismatches"][0]["issue"] == "missing_from_ledger"


def test_reconcile_ledger_join_passes_when_outcome_and_r_multiple_match():
    signals = {"sid-1": _signal("primary", True, True, "win", 2.0)}
    ledger = {
        "sid-1": SimpleNamespace(
            identification=SimpleNamespace(event_id="sid-1"),
            operation=SimpleNamespace(outcome=SimpleNamespace(value="win"), r_multiple=2.0),
        ),
    }
    result = reconcile_ledger_join(signals, ledger)
    assert result["n_mismatches"] == 0


def test_reconcile_ledger_join_skips_signals_not_filled():
    signals = {"sid-1": _signal("primary", True, False, None, None)}
    result = reconcile_ledger_join(signals, {})
    assert result["n_checked"] == 0
