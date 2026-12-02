"""S10: paired Arm B vs. Arm A comparison. Primary metric: net R per
common evaluable instrument-session, B minus A. Reported alongside the
"unambiguous" subset -- the protocol (S10) excludes BOTH
`CRT_DIRECTION_CONFLICT` sessions (S4) AND `state_uncertain` sessions
(S2/S8's tracking-gap flag) from it, never substituted for the
full-population metric. Shared/added/removed/changed trade breakdown;
date-block paired bootstrap, same method as
`research/crt-sweep-no-key-level-09am/nkl_stats/compare_versions.py`.

CORRECTION (post-publication review): the first published run of this
module excluded only `CRT_DIRECTION_CONFLICT` from the unambiguous
subset, missing the `state_uncertain` exclusion the protocol also
requires -- 71 additional sessions. Fixed here; see
`docs/02-results.md`'s correction note for the reconciled numbers.
"""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
N_BOOTSTRAP = 5000
SEED = 20261201


def load_pairs() -> dict[tuple[str, str], dict]:
    merged = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"pcrt_sessions_{symbol}.json"
        if not path.exists():
            missing.append(symbol)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_key, record in data["sessions"].items():
            merged[(symbol, day_key)] = record
    if missing:
        raise FileNotFoundError(f"missing session artifacts for {missing}")
    return merged


def _realized_r(outcome: dict) -> float:
    if outcome["outcome"] == "ENTERED" and outcome.get("trade_outcome") != "open" and outcome.get("r_multiple") is not None:
        return outcome["r_multiple"]
    return 0.0


def common_evaluable_sessions(pairs: dict, unambiguous_only: bool = False) -> dict:
    """"Unambiguous" (S10) excludes BOTH `CRT_DIRECTION_CONFLICT` sessions
    (S4 -- no bias Arm B could honestly assign) AND `state_uncertain`
    sessions (S2/S8 -- a data gap occurred during some live CRT's own
    tracking window, so Arm B's read for that session is not fully
    trustworthy either) -- never only the former."""
    out = {}
    for k, rec in pairs.items():
        if rec["arm_a"]["outcome"] == "MISSING_DATA" and rec["arm_b"]["outcome"] == "MISSING_DATA":
            continue
        if unambiguous_only and rec["arm_b"].get("bias_reason") == "CRT_DIRECTION_CONFLICT":
            continue
        if unambiguous_only and rec["arm_b"].get("state_uncertain"):
            continue
        out[k] = rec
    return out


def per_session_diff(pairs: dict, unambiguous_only: bool = False) -> dict[tuple[str, str], float]:
    evaluable = common_evaluable_sessions(pairs, unambiguous_only)
    return {k: _realized_r(rec["arm_b"]) - _realized_r(rec["arm_a"]) for k, rec in evaluable.items()}


def trade_change_breakdown(pairs: dict) -> dict:
    """Shared/added/removed/changed, each group's own R contribution to
    the total B-A difference."""
    groups = {"shared": [], "added": [], "removed": [], "changed": [], "neither": []}
    for key, rec in pairs.items():
        a, b = rec["arm_a"], rec["arm_b"]
        a_entered = a["outcome"] == "ENTERED"
        b_entered = b["outcome"] == "ENTERED"
        if a_entered and b_entered:
            groups["shared" if a["daily_bias"] == b["daily_bias"] else "changed"].append(key)
        elif b_entered and not a_entered:
            groups["added"].append(key)
        elif a_entered and not b_entered:
            groups["removed"].append(key)
        else:
            groups["neither"].append(key)
    out = {}
    for name, keys in groups.items():
        r_a = sum(_realized_r(pairs[k]["arm_a"]) for k in keys)
        r_b = sum(_realized_r(pairs[k]["arm_b"]) for k in keys)
        out[name] = {"n_sessions": len(keys), "arm_a_r": r_a, "arm_b_r": r_b, "r_diff_contribution": r_b - r_a}
    return out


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
    conflicts_only_excluded = {
        k: rec for k, rec in full.items() if rec["arm_b"].get("bias_reason") == "CRT_DIRECTION_CONFLICT"
    }
    state_uncertain_additionally_excluded = {
        k: rec for k, rec in full.items()
        if rec["arm_b"].get("bias_reason") != "CRT_DIRECTION_CONFLICT" and rec["arm_b"].get("state_uncertain")
    }
    return {
        "n_common_evaluable_sessions": len(full),
        "n_unambiguous_sessions": len(unambiguous),
        "n_excluded_from_unambiguous_total": len(full) - len(unambiguous),
        "n_excluded_for_conflict": len(conflicts_only_excluded),
        "n_excluded_additionally_for_state_uncertain": len(state_uncertain_additionally_excluded),
        "trade_change_breakdown": trade_change_breakdown(pairs),
        "primary_metric_full_population": block_bootstrap_by_date(pairs, unambiguous_only=False),
        "primary_metric_unambiguous_subset": block_bootstrap_by_date(pairs, unambiguous_only=True),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "pcrt_compare_versions.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
