"""S9: what is measured BEFORE any P&L -- the 09:00 classification
transition matrix, CRT-completes-between-09:00-and-confirmation counts,
overlap/conflict/state_uncertain counts. No net-R figure appears anywhere
in this module.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
STATES = ("bullish", "bearish", "neutral")


def load_all_sessions() -> dict[tuple[str, str], dict]:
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


def classification(outcome: dict) -> str | None:
    """`None` means MISSING_DATA (excluded from the transition matrix,
    counted separately) -- never silently folded into "neutral". Every
    other non-directional reason (`NO_DAILY_BIAS` for Arm A;
    `NO_ACTIVE_CRT`/`CRT_DIRECTION_CONFLICT` for Arm B) is "neutral"."""
    if outcome["outcome"] == "MISSING_DATA":
        return None
    if outcome["daily_bias"] in ("bullish", "bearish"):
        return outcome["daily_bias"]
    return "neutral"


def transition_matrix(sessions: dict) -> dict:
    matrix = {a: {b: 0 for b in STATES} for a in STATES}
    excluded_missing_data = 0
    for rec in sessions.values():
        a_state = classification(rec["arm_a"])
        b_state = classification(rec["arm_b"])
        if a_state is None or b_state is None:
            excluded_missing_data += 1
            continue
        matrix[a_state][b_state] += 1
    n_changed = sum(matrix[a][b] for a in STATES for b in STATES if a != b)
    n_total = sum(matrix[a][b] for a in STATES for b in STATES)
    return {"matrix": matrix, "n_sessions_compared": n_total, "n_changed": n_changed, "n_excluded_missing_data": excluded_missing_data}


def transition_matrix_by_instrument(sessions: dict) -> dict:
    return {s: transition_matrix({k: v for k, v in sessions.items() if k[0] == s}) for s in SYMBOLS}


def crts_completed_between_0900_and_confirmation(sessions: dict) -> dict:
    """Sessions where Arm B's own S6 re-check fired (Model-1 confirmed,
    but the supporting CRT had already completed) -- with what Arm A did
    on the exact same session, side by side."""
    hits = []
    for (sym, day), rec in sessions.items():
        if rec["arm_b"]["outcome"] == "CRT_RESOLVED_BEFORE_CONFIRMATION":
            hits.append({
                "symbol": sym, "date": day, "arm_a_outcome": rec["arm_a"]["outcome"],
                "arm_a_r_multiple": rec["arm_a"].get("r_multiple"),
            })
    by_instrument = Counter(h["symbol"] for h in hits)
    by_year = Counter(h["date"][:4] for h in hits)
    what_arm_a_did = Counter(h["arm_a_outcome"] for h in hits)
    return {
        "n_total": len(hits), "by_instrument": dict(by_instrument), "by_year": dict(sorted(by_year.items())),
        "arm_a_outcome_on_same_sessions": dict(what_arm_a_did), "examples": hits[:20],
    }


def overlap_and_conflict_counts(sessions: dict) -> dict:
    same_direction_dist: Counter = Counter()
    conflict_by_instrument: Counter = Counter()
    conflict_by_year: Counter = Counter()
    state_uncertain_count = 0
    for (sym, day), rec in sessions.items():
        b = rec["arm_b"]
        if b["bias_reason"] == "CRT_DIRECTION_CONFLICT":
            conflict_by_instrument[sym] += 1
            conflict_by_year[day[:4]] += 1
        elif b["bias_reason"] == "OK":
            same_direction_dist[b["n_live_same_direction"]] += 1
        if b.get("state_uncertain"):
            state_uncertain_count += 1
    return {
        "n_live_same_direction_distribution": dict(sorted(same_direction_dist.items())),
        "n_multi_crt_sessions": sum(v for k, v in same_direction_dist.items() if k >= 2),
        "conflict_total": sum(conflict_by_instrument.values()),
        "conflict_by_instrument": dict(conflict_by_instrument),
        "conflict_by_year": dict(sorted(conflict_by_year.items())),
        "state_uncertain_total": state_uncertain_count,
    }


def run() -> dict:
    sessions = load_all_sessions()
    return {
        "transition_matrix_pooled": transition_matrix(sessions),
        "transition_matrix_by_instrument": transition_matrix_by_instrument(sessions),
        "crts_completed_between_0900_and_confirmation": crts_completed_between_0900_and_confirmation(sessions),
        "overlap_and_conflict": overlap_and_conflict_counts(sessions),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "pcrt_pre_pnl_report.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
