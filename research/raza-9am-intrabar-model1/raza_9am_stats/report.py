"""Funnel/outcome report, paired decomposition, and bootstrap CI for the
confirming-bar close-gate experiment. Protocol: `docs/01-protocol.md`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
if str(LPD_ROOT) not in sys.path:
    sys.path.insert(0, str(LPD_ROOT))

from stats.bootstrap import block_bootstrap_paired_diff_ci  # noqa: E402

SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
ARMS = ("arm_a", "arm_b")
BOOTSTRAP_SEED = 20261129
BOOTSTRAP_RESAMPLES = 2000
BOOTSTRAP_CI = 0.95


def load_all_signals() -> dict[tuple[str, str], dict]:
    merged: dict[tuple[str, str], dict] = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"raza_9am_model1_{symbol}.json"
        if not path.exists():
            missing.append(symbol)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for sid, record in data["signals"].items():
            merged[(symbol, sid)] = record
    if missing:
        raise FileNotFoundError(f"missing artifacts for {missing}")
    return merged


def funnel_and_outcome(signals: dict, arm: str) -> dict:
    values = list(signals.values())
    n = len(values)
    n_candidate = sum(1 for s in values if s[arm]["candidate"])
    n_filled = sum(1 for s in values if s[arm]["filled"])
    closed = [s[arm]["r_multiple"] for s in values if s[arm]["outcome"] in ("win", "loss")]
    n_open = sum(1 for s in values if s[arm]["outcome"] == "open")
    n_win = sum(1 for s in values if s[arm]["outcome"] == "win")
    total_r = sum(closed)
    return {
        "n_confirmed": n, "n_candidate": n_candidate, "n_filled": n_filled,
        "n_closed": len(closed), "n_open": n_open,
        "total_net_r": total_r,
        "mean_r_per_confirmation": (total_r / n) if n else None,
        "mean_r_per_closed_trade": (total_r / len(closed)) if closed else None,
        "win_rate": (n_win / len(closed)) if closed else None,
    }


def funnel_by_instrument(signals: dict, arm: str) -> dict:
    return {
        symbol: funnel_and_outcome({k: v for k, v in signals.items() if k[0] == symbol}, arm)
        for symbol in SYMBOLS
    }


def classify_pair(a_outcome, a_r, b_outcome, b_r) -> str:
    """Pre-declared categories (`docs/01-protocol.md`, "Decomposition"),
    plus `DEDUP_RESCUED` -- a logically necessary addition the protocol's
    own dedup-interaction check anticipates at the population level but
    does not name as a per-signal decomposition category; logged here
    explicitly as a deviation, never silently folded into another label."""
    a_open, b_open = a_outcome == "open", b_outcome == "open"
    if a_open or b_open:
        if a_open and not b_open:
            return "NO_LONGER_CENSORED"
        if b_open and not a_open:
            return "NEWLY_CENSORED"
        return "UNAFFECTED"
    a_closed, b_closed = a_outcome in ("win", "loss"), b_outcome in ("win", "loss")
    if not a_closed and not b_closed:
        return "BOTH_ZERO"
    if a_closed and b_closed:
        return "UNAFFECTED"
    if a_closed and not b_closed:
        return "LOSS_AVOIDED" if a_r < 0 else "GAIN_FORGONE"
    return "DEDUP_RESCUED"  # b_closed and not a_closed


def decomposition(signals: dict, cohort: str | None = "primary") -> dict:
    counts: dict[str, int] = {}
    r_sums: dict[str, float] = {}
    examples: dict[str, list] = {}
    for (symbol, sid), s in signals.items():
        if cohort is not None and s["cohort"] != cohort:
            continue
        category = classify_pair(
            s["arm_a"]["outcome"], s["arm_a"]["r_multiple"], s["arm_b"]["outcome"], s["arm_b"]["r_multiple"],
        )
        counts[category] = counts.get(category, 0) + 1
        if category in ("LOSS_AVOIDED", "GAIN_FORGONE"):
            r_sums[category] = r_sums.get(category, 0.0) + s["arm_a"]["r_multiple"]
            examples.setdefault(category, []).append({"symbol": symbol, "stable_id": sid})
    return {
        "counts": counts, "sum_baseline_r_by_category": r_sums,
        "examples": {k: v[:10] for k, v in examples.items()},
    }


def primary_paired_diff_ci(signals: dict, cohort: str = "primary") -> dict:
    """Paired net R per confirmation, B - A, non-censored pairs only
    (`docs/01-protocol.md`, "Primary metric" + "Uncertainty"). Blocks are
    whole NY trading dates pooled across all three instruments --
    `block = ("date", ny_date_iso)`, never per-instrument."""
    pairs = []
    for (_symbol, _sid), s in signals.items():
        if s["cohort"] != cohort:
            continue
        a_outcome, b_outcome = s["arm_a"]["outcome"], s["arm_b"]["outcome"]
        if a_outcome == "open" or b_outcome == "open":
            continue  # censored in at least one arm -- excluded from the paired sum, per protocol
        a_r = s["arm_a"]["r_multiple"] if a_outcome in ("win", "loss") else 0.0
        b_r = s["arm_b"]["r_multiple"] if b_outcome in ("win", "loss") else 0.0
        ny_date = s["current_open_ts"].split("T")[0] if isinstance(s["current_open_ts"], str) else s["current_open_ts"].date().isoformat()
        pairs.append((b_r, a_r, ("date", ny_date)))

    def _mean(values: list[float]) -> float:
        return sum(values) / len(values) if values else float("nan")

    result = block_bootstrap_paired_diff_ci(
        pairs, _mean, n_resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED, ci=BOOTSTRAP_CI,
    )
    result["n_pairs"] = len(pairs)
    return result


def run() -> dict:
    signals = load_all_signals()
    primary = {k: v for k, v in signals.items() if v["cohort"] == "primary"}
    boundary = {k: v for k, v in signals.items() if v["cohort"] == "boundary"}
    anomaly = {k: v for k, v in signals.items() if v["cohort"] == "after_13_anomaly"}

    return {
        "n_total_confirmed": len(signals),
        "n_primary": len(primary), "n_boundary": len(boundary), "n_after_13_anomaly": len(anomaly),
        "primary": {
            "funnel_arm_a": funnel_and_outcome(primary, "arm_a"),
            "funnel_arm_b": funnel_and_outcome(primary, "arm_b"),
            "funnel_arm_a_by_instrument": funnel_by_instrument(primary, "arm_a"),
            "funnel_arm_b_by_instrument": funnel_by_instrument(primary, "arm_b"),
            "decomposition": decomposition(signals, cohort="primary"),
            "paired_diff_ci": primary_paired_diff_ci(signals, cohort="primary"),
        },
        "boundary_cohort": {
            "funnel_arm_a": funnel_and_outcome(boundary, "arm_a"),
            "funnel_arm_b": funnel_and_outcome(boundary, "arm_b"),
            "decomposition": decomposition(signals, cohort="boundary"),
            "paired_diff_ci": primary_paired_diff_ci(signals, cohort="boundary"),
        },
        "close_position_counts": _count_close_positions(signals),
    }


def _count_close_positions(signals: dict) -> dict:
    counts: dict[str, int] = {}
    for s in signals.values():
        counts[s["close_position"]] = counts.get(s["close_position"], 0) + 1
    return counts


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "raza_9am_model1_report.json").write_text(
        json.dumps(result, indent=2, default=str), encoding="utf-8",
    )
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
