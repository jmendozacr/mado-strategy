"""S13-S14: paired Version B vs Version A comparison (the 2D/3D bias-
fallback amendment). Primary metric: net R per common evaluable
instrument-session, B minus A. A block/circular bootstrap resamples
whole calendar DATES (not individual instrument-sessions) to preserve
cross-instrument date dependence.
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
N_BOOTSTRAP = 5000
SEED = 20261201  # today's date, fixed once, never re-rolled after seeing a result


def load_pairs() -> dict[tuple[str, str], dict]:
    merged = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"nkl_sessions_{symbol}.json"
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


def verify_identity_on_directional_1d(pairs: dict) -> dict:
    """S14's precondition check, not an assumption: every session where
    1D (Version A) is directional must produce a byte-identical Version B
    record."""
    violations = []
    n_directional_1d = 0
    for key, rec in pairs.items():
        if rec["version_a"]["daily_bias"] is None:
            continue
        n_directional_1d += 1
        a_outcome = {k: v for k, v in rec["version_a"].items() if k not in ("bias_2d", "bias_2d_reason", "bias_3d", "bias_3d_reason")}
        b_outcome = rec["version_b"]
        if a_outcome != b_outcome:
            violations.append({"symbol": key[0], "date": key[1]})
    return {
        "n_directional_1d_sessions": n_directional_1d,
        "n_identity_violations": len(violations),
        "violations": violations[:20],  # first 20 only, if any -- a full list would never be needed if the design is correct
    }


def common_evaluable_sessions(pairs: dict) -> dict:
    """"Common evaluable" per S13: either version produces a non-missing-
    data bias read."""
    return {
        k: rec for k, rec in pairs.items()
        if rec["version_a"]["outcome"] != "MISSING_DATA" or rec["version_b"]["outcome"] != "MISSING_DATA"
    }


def per_session_diff(pairs: dict) -> dict[tuple[str, str], float]:
    evaluable = common_evaluable_sessions(pairs)
    return {k: _realized_r(rec["version_b"]) - _realized_r(rec["version_a"]) for k, rec in evaluable.items()}


def added_sessions_breakdown(pairs: dict) -> dict:
    """Sessions Version B admits that Version A (1D-only) did not: 1D was
    MISSING_DATA/NO_DAILY_BIAS but Version B resolved a bias from 2D/3D.
    Split by `bias_source`; each with its own path sweep -> confirmation
    -> fill (same funnel shape as S8)."""
    buckets: dict[str, list] = defaultdict(list)
    for key, rec in pairs.items():
        a, b = rec["version_a"], rec["version_b"]
        if a["daily_bias"] is not None:
            continue  # 1D already directional -- not an added session
        source = b.get("bias_source")
        if source in ("2d_only", "3d_only", "2d_3d_agreement"):
            buckets[source].append({"symbol": key[0], "date": key[1], "b": b})
    out = {}
    for source, records in buckets.items():
        outcome_counts = Counter(r["b"]["outcome"] for r in records)
        added_r = sum(_realized_r(r["b"]) for r in records)
        n_open = sum(1 for r in records if r["b"]["outcome"] == "ENTERED" and r["b"].get("trade_outcome") == "open")
        out[source] = {
            "n_sessions": len(records), "outcome_counts": dict(outcome_counts),
            "total_r_contribution": added_r, "n_open_trades": n_open,
        }
    return out


def conflict_and_missing_counts(pairs: dict) -> dict:
    conflicts = Counter()
    missing_1d_data = Counter()
    for key, rec in pairs.items():
        a = rec["version_a"]
        if a["outcome"] == "MISSING_DATA":
            missing_1d_data[key[0]] += 1
        elif a["daily_bias"] is None and rec["version_b"]["bias_reason"] == "HTF_BIAS_CONFLICT":
            conflicts[key[0]] += 1
    return {
        "conflict_counts_by_instrument": dict(conflicts), "conflict_total": sum(conflicts.values()),
        "missing_1d_data_counts_by_instrument": dict(missing_1d_data), "missing_1d_data_total": sum(missing_1d_data.values()),
    }


def disagreement_with_active_1d_descriptive(pairs: dict) -> dict:
    """Descriptive only (S12): counts sessions where 1D IS directional and
    2D and/or 3D would have disagreed, had they been consulted -- never
    acted on, since Version B never even computes 2D/3D when 1D is
    directional. Recovered here only from the descriptive bias_2d/bias_3d
    fields Version A's own record carries for reporting."""
    n_1d_directional = n_2d_disagrees = n_3d_disagrees = 0
    for rec in pairs.values():
        a = rec["version_a"]
        if a["daily_bias"] is None:
            continue
        n_1d_directional += 1
        if a.get("bias_2d") is not None and a["bias_2d"] != a["daily_bias"]:
            n_2d_disagrees += 1
        if a.get("bias_3d") is not None and a["bias_3d"] != a["daily_bias"]:
            n_3d_disagrees += 1
    return {
        "n_1d_directional_sessions": n_1d_directional,
        "n_sessions_2d_would_disagree": n_2d_disagrees,
        "n_sessions_3d_would_disagree": n_3d_disagrees,
    }


def block_bootstrap_by_date(pairs: dict, n_boot: int = N_BOOTSTRAP, seed: int = SEED) -> dict:
    """Resamples whole NY calendar dates (pooling every symbol sharing
    that date) with replacement -- preserves cross-instrument date
    dependence (the same calendar day's news can move all 3 pairs)."""
    diffs = per_session_diff(pairs)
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
        "n_dates": n_dates,
        "point_estimate_total_r_diff": point_estimate,
        "bootstrap_ci_95_total_r_diff": [boot_totals[lo_idx], boot_totals[hi_idx]],
        "n_bootstrap_resamples": n_boot,
        "seed": seed,
    }


def run() -> dict:
    pairs = load_pairs()
    return {
        "s14_identity_check": verify_identity_on_directional_1d(pairs),
        "added_sessions_breakdown": added_sessions_breakdown(pairs),
        "conflict_and_missing_counts": conflict_and_missing_counts(pairs),
        "disagreement_with_active_1d_descriptive_only": disagreement_with_active_1d_descriptive(pairs),
        "paired_bootstrap": block_bootstrap_by_date(pairs),
        "n_common_evaluable_sessions": len(common_evaluable_sessions(pairs)),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "nkl_compare_versions.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
