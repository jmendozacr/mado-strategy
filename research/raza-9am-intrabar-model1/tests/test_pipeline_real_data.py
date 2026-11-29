from datetime import datetime

from raza_9am_model1.pipeline import run_symbol


def test_run_symbol_on_a_real_tight_range_produces_a_consistent_taxonomy():
    """Real-data smoke test (fast, tight range): every confirmed signal
    gets a cohort and a close-position label; Arm B never accepts a
    signal whose own close-position gate failed; the dedup-interaction
    check runs without error."""
    result = run_symbol("EURUSD", start_date=datetime(2015, 1, 1), end_date=datetime(2015, 6, 1))
    assert result["n_confirmed"] > 0
    assert result["n_confirmed"] == len(result["signals"])

    for sid, record in result["signals"].items():
        assert record["cohort"] in ("primary", "boundary", "after_13_anomaly")
        assert record["close_position"] in ("INSIDE", "OUTSIDE", "EXACT_BOUNDARY", "MISSING_OR_INCOMPLETE")
        # Arm B is a strict gate on close_position: never a candidate if rejected.
        if record["close_position"] != "INSIDE":
            assert record["arm_b"]["candidate"] is False
            assert record["arm_b"]["filled"] is False
            assert record["arm_b"]["outcome"] is None
        # Order placement never lands after the H4 close becomes final (9AM window ends at 13:00 NY).
        assert record["order_placed_ts"] <= record["h4_close_available_ts"]

    assert "n_groups_with_collision" in result["dedup_check"]
    assert result["dedup_check"]["n_different_winner"] >= 0  # key exists, non-negative


def test_run_symbol_arm_a_candidate_is_superset_of_arm_b_candidate_except_dedup_rescues():
    """Every Arm-B candidate must either also be an Arm-A candidate, or be
    explained by the dedup-interaction check (a signal that only wins its
    dedup group once a sibling is removed by the close gate)."""
    result = run_symbol("EURUSD", start_date=datetime(2015, 1, 1), end_date=datetime(2015, 6, 1))
    dedup_rescued_sids = {
        ex["winner_b_stable_id"] for ex in result["dedup_check"]["examples"]
    }
    unexplained = [
        sid for sid, record in result["signals"].items()
        if record["arm_b"]["candidate"] and not record["arm_a"]["candidate"] and sid not in dedup_rescued_sids
    ]
    assert unexplained == []
