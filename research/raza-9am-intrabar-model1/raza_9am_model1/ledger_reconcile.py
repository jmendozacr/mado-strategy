"""Reconciles Arm A's own execution results against the real D3/C2
ledger (`trades_d3_c2_2015plus_run2.csv`, filtered to the 9AM model),
against the published baseline counts, and against `research/raza-crt-
candle2-9am`'s own thirteen-oclock boundary-cohort population. Protocol:
`docs/01-protocol.md`, "Reconciliation requirement".
"""
from __future__ import annotations

import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
if str(LPD_ROOT) not in sys.path:
    sys.path.insert(0, str(LPD_ROOT))

from extract.from_causal_lookahead_audit import extract as extract_ledger  # noqa: E402

PUBLISHED_BASELINE = {"n_confirmed": 3311, "n_candidates": 1806, "n_filled": 1427, "n_closed": 1424, "n_open": 3}
THIRTEEN_OCLOCK_BASELINE = {"n_confirmed": 232, "n_filled": 119}


def load_9am_ledger(repo_root: Path) -> dict[str, object]:
    return {
        r.identification.event_id: r for r in extract_ledger(repo_root)
        if r.identification.session_label == "9am"
    }


def reconcile_population(all_signals: dict[str, dict]) -> dict:
    computed = {
        "n_confirmed": len(all_signals),
        "n_candidates": sum(1 for s in all_signals.values() if s["arm_a"]["candidate"]),
        "n_filled": sum(1 for s in all_signals.values() if s["arm_a"]["filled"]),
        "n_closed": sum(1 for s in all_signals.values() if s["arm_a"]["outcome"] in ("win", "loss")),
        "n_open": sum(1 for s in all_signals.values() if s["arm_a"]["outcome"] == "open"),
    }
    return {"computed": computed, "published": PUBLISHED_BASELINE, "matches": computed == PUBLISHED_BASELINE}


def reconcile_boundary_cohort(all_signals: dict[str, dict]) -> dict:
    boundary = {sid: s for sid, s in all_signals.items() if s["cohort"] == "boundary"}
    computed = {
        "n_confirmed": len(boundary),
        "n_filled": sum(1 for s in boundary.values() if s["arm_a"]["filled"]),
    }
    return {"computed": computed, "published": THIRTEEN_OCLOCK_BASELINE, "matches": computed == THIRTEEN_OCLOCK_BASELINE}


def reconcile_ledger_join(all_signals: dict[str, dict], ledger_9am: dict[str, object]) -> dict:
    mismatches = []
    n_checked = 0
    for sid, s in all_signals.items():
        if not s["arm_a"]["filled"]:
            continue
        n_checked += 1
        row = ledger_9am.get(sid)
        if row is None:
            mismatches.append({"stable_id": sid, "issue": "missing_from_ledger"})
            continue
        ledger_outcome = row.operation.outcome.value
        if s["arm_a"]["outcome"] != ledger_outcome:
            mismatches.append({
                "stable_id": sid, "issue": "outcome_mismatch",
                "computed": s["arm_a"]["outcome"], "ledger": ledger_outcome,
            })
            continue
        if ledger_outcome == "open":
            continue
        computed_r, ledger_r = s["arm_a"]["r_multiple"], row.operation.r_multiple
        if computed_r is None or ledger_r is None or abs(computed_r - ledger_r) > 1e-4:
            mismatches.append({
                "stable_id": sid, "issue": "r_multiple_mismatch", "computed": computed_r, "ledger": ledger_r,
            })
    return {"n_checked": n_checked, "n_mismatches": len(mismatches), "mismatches": mismatches[:50]}
