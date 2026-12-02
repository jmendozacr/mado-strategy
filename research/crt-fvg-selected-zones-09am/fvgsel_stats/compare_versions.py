"""Control reconciliation (every gate-passing Variant session must
match Control exactly) and the paired Variant-vs-Control comparison.
Primary metric: net R per common evaluable instrument-session, Variant
minus Control, date-block bootstrap. Excluded FILLED trades (Control
ENTERED, Variant did not pass) are reported separately from rejected
signals that already carried zero Control R.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
N_BOOTSTRAP = 5000
SEED = 20261201

GATE_PASSED_OUTCOMES = ("RR_FLOOR_REJECTED", "UNFILLED_ORDER", "ENTERED")
RECONCILE_FIELDS = (
    "outcome", "daily_bias", "sweep_index", "confirmation_index", "risk_reward", "r_multiple", "trade_outcome",
)


def load_pairs() -> dict[tuple[str, str], dict]:
    merged = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"fvgsel_sessions_{symbol}.json"
        if not path.exists():
            missing.append(symbol)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_key, record in data["sessions"].items():
            merged[(symbol, day_key)] = record
    if missing:
        raise FileNotFoundError(f"missing session artifacts for {missing}")
    return merged


def reconcile_retained_trades(pairs: dict) -> dict:
    mismatches = []
    n_checked = 0
    for key, rec in pairs.items():
        variant = rec["variant"]
        if variant["outcome"] not in GATE_PASSED_OUTCOMES:
            continue
        n_checked += 1
        control = rec["control"]
        diffs = {f: (control.get(f), variant.get(f)) for f in RECONCILE_FIELDS if control.get(f) != variant.get(f)}
        if diffs:
            mismatches.append({"symbol": key[0], "date": key[1], "diffs": diffs})
    return {"n_gate_passed_sessions_checked": n_checked, "n_mismatches": len(mismatches), "mismatches": mismatches[:20]}


def _realized_r(outcome: dict) -> float:
    if outcome["outcome"] == "ENTERED" and outcome.get("trade_outcome") != "open" and outcome.get("r_multiple") is not None:
        return outcome["r_multiple"]
    return 0.0


def common_evaluable_sessions(pairs: dict, unambiguous_only: bool = False) -> dict:
    out = {}
    for k, rec in pairs.items():
        if rec["control"]["outcome"] == "MISSING_DATA" and rec["variant"]["outcome"] == "MISSING_DATA":
            continue
        if unambiguous_only and rec["control"].get("bias_reason") == "CRT_DIRECTION_CONFLICT":
            continue
        if unambiguous_only and rec["control"].get("state_uncertain"):
            continue
        out[k] = rec
    return out


def per_session_diff(pairs: dict, unambiguous_only: bool = False) -> dict[tuple[str, str], float]:
    evaluable = common_evaluable_sessions(pairs, unambiguous_only)
    return {k: _realized_r(rec["variant"]) - _realized_r(rec["control"]) for k, rec in evaluable.items()}


def excluded_signals_breakdown(pairs: dict) -> dict:
    """The filter's own exclusions, split into two DISTINCT categories
    the user asked never to conflate: sessions Control actually FILLED
    (ENTERED, real R at stake) that this filter now rejects, vs.
    sessions the original (unrestricted) check already rejected with
    zero Control R either way."""
    excluded_filled = []  # Control ENTERED, Variant did not pass the gate
    excluded_zero_r = []  # Control did not enter anyway (RR floor / unfilled / etc.)
    for key, rec in pairs.items():
        control, variant = rec["control"], rec["variant"]
        if variant["outcome"] == "NO_FVG_TOUCH_BY_CONFIRMATION":
            if control["outcome"] == "ENTERED":
                excluded_filled.append(key)
            elif control["outcome"] in ("RR_FLOOR_REJECTED", "UNFILLED_ORDER"):
                excluded_zero_r.append(key)
    filled_r = sum(_realized_r(pairs[k]["control"]) for k in excluded_filled)
    return {
        "n_excluded_filled_trades": len(excluded_filled), "excluded_filled_trades_control_r": filled_r,
        "n_excluded_zero_r_signals": len(excluded_zero_r),
        "excluded_filled_dates": [{"symbol": s, "date": d} for s, d in excluded_filled],
    }


def added_signals_breakdown(pairs: dict) -> dict:
    """Sessions Variant enters that Control did not (should not occur by
    this filter's own design -- a pure gate on Control's existing
    decision -- but checked, never assumed)."""
    added = [k for k, rec in pairs.items() if rec["variant"]["outcome"] == "ENTERED" and rec["control"]["outcome"] != "ENTERED"]
    added_r = sum(_realized_r(pairs[k]["variant"]) for k in added)
    return {"n_added_by_filter": len(added), "added_variant_r": added_r}


def block_bootstrap_by_date(pairs: dict, unambiguous_only: bool, n_boot: int = N_BOOTSTRAP, seed: int = SEED) -> dict:
    diffs = per_session_diff(pairs, unambiguous_only)
    by_date: dict[str, list[float]] = defaultdict(list)
    for (_, day_key), d in diffs.items():
        by_date[day_key].append(d)
    dates = sorted(by_date.keys())
    n_dates = len(dates)
    if n_dates == 0:
        return {"error": "no evaluable sessions"}

    point_estimate = sum(v for vals in by_date.values() for v in vals)
    rng = random.Random(seed)
    boot_totals = []
    for _ in range(n_boot):
        total = 0.0
        for _ in range(n_dates):
            d = dates[rng.randrange(n_dates)]
            total += sum(by_date[d])
        boot_totals.append(total)
    boot_totals.sort()
    lo_idx = int(0.025 * n_boot)
    hi_idx = int(0.975 * n_boot) - 1
    return {
        "n_dates": n_dates, "point_estimate_total_r_diff": point_estimate,
        "bootstrap_ci_95_total_r_diff": [boot_totals[lo_idx], boot_totals[hi_idx]],
        "n_bootstrap_resamples": n_boot, "seed": seed,
    }


def run() -> dict:
    pairs = load_pairs()
    full = common_evaluable_sessions(pairs)
    unambiguous = common_evaluable_sessions(pairs, unambiguous_only=True)
    return {
        "reconciliation": reconcile_retained_trades(pairs),
        "n_common_evaluable_sessions": len(full),
        "n_unambiguous_sessions": len(unambiguous),
        "excluded_signals_breakdown": excluded_signals_breakdown(pairs),
        "added_signals_breakdown": added_signals_breakdown(pairs),
        "primary_metric_full_population": block_bootstrap_by_date(pairs, unambiguous_only=False),
        "primary_metric_unambiguous_subset": block_bootstrap_by_date(pairs, unambiguous_only=True),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "fvgsel_compare_versions.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
