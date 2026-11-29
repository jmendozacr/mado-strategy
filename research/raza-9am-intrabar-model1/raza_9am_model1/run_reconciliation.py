"""Runs the full reconciliation requirement (`docs/01-protocol.md`,
"Reconciliation requirement") over the saved per-symbol artifacts, and
saves the result -- population vs. the published D3/C2 baseline,
boundary cohort vs. `raza-crt-candle2-9am`'s own thirteen-oclock
population, and Arm A's own executed trades vs. the real ledger, joined
by `stable_id` (never by a `(symbol, stable_id)` tuple -- `stable_id`
already embeds the symbol and is globally unique on its own).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))


def main() -> dict:
    from raza_9am_model1.ledger_reconcile import (
        load_9am_ledger, reconcile_boundary_cohort, reconcile_ledger_join, reconcile_population,
    )
    from raza_9am_stats.report import load_all_signals

    tuple_keyed = load_all_signals()
    flat = {sid: s for (_symbol, sid), s in tuple_keyed.items()}

    population = reconcile_population(flat)
    boundary = reconcile_boundary_cohort(flat)
    ledger = load_9am_ledger(REPO_ROOT)
    ledger_join = reconcile_ledger_join(flat, ledger)

    result = {
        "population": population, "boundary_cohort": boundary, "ledger_join": ledger_join,
        "n_ledger_9am_rows": len(ledger),
    }
    out_path = LAB_ROOT / "artifacts" / "reconciliation.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
