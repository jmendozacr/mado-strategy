"""S10: standalone funnel/metrics for each arm, by instrument and year,
open trades separated. Same drawdown/net-R conventions as
`research/crt-sweep-no-key-level-09am/nkl_stats/report.py`.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")

ARM_A_FUNNEL = (
    ("n_missing_data", {"MISSING_DATA"}),
    ("n_no_daily_bias", {"NO_DAILY_BIAS"}),
    ("n_no_sweep_by_1300", {"NO_SWEEP_BY_1300"}),
    ("n_expired", {"EXPIRED"}),
    ("n_rr_floor_rejected", {"RR_FLOOR_REJECTED"}),
    ("n_unfilled_order", {"UNFILLED_ORDER"}),
)
ARM_B_FUNNEL = (
    ("n_missing_data", {"MISSING_DATA"}),
    ("n_no_bias", {"NO_ACTIVE_CRT", "CRT_DIRECTION_CONFLICT"}),
    ("n_no_sweep_by_1300", {"NO_SWEEP_BY_1300"}),
    ("n_expired", {"EXPIRED"}),
    ("n_crt_resolved_before_confirmation", {"CRT_RESOLVED_BEFORE_CONFIRMATION"}),
    ("n_rr_floor_rejected", {"RR_FLOOR_REJECTED"}),
    ("n_unfilled_order", {"UNFILLED_ORDER"}),
)


def load_all_sessions(arm: str) -> dict[tuple[str, str], dict]:
    merged = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"pcrt_sessions_{symbol}.json"
        if not path.exists():
            missing.append(symbol)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_key, record in data["sessions"].items():
            merged[(symbol, day_key)] = record[arm]
    if missing:
        raise FileNotFoundError(f"missing session artifacts for {missing}")
    return merged


def funnel(sessions: dict, stages) -> dict:
    n_scheduled = len(sessions)
    outcome_counts = Counter(r["outcome"] for r in sessions.values())
    stage_counts = {}
    remaining = n_scheduled
    for name, outcomes in stages:
        n_excluded = sum(outcome_counts.get(o, 0) for o in outcomes)
        stage_counts[name] = n_excluded
        remaining -= n_excluded
    n_open = sum(1 for r in sessions.values() if r["outcome"] == "ENTERED" and r.get("trade_outcome") == "open")
    n_closed = remaining - n_open
    return {
        "n_scheduled": n_scheduled, **stage_counts, "n_filled": remaining,
        "n_open_trades": n_open, "n_closed_trades": n_closed,
        "outcome_counts": dict(outcome_counts),
    }


def net_r_metrics(sessions: dict) -> dict:
    evaluable = {k: r for k, r in sessions.items() if r["outcome"] != "MISSING_DATA"}
    closed_rs = [
        r["r_multiple"] for r in evaluable.values()
        if r["outcome"] == "ENTERED" and r.get("trade_outcome") != "open" and r.get("r_multiple") is not None
    ]
    open_count = sum(1 for r in evaluable.values() if r["outcome"] == "ENTERED" and r.get("trade_outcome") == "open")
    per_session_r = [
        r["r_multiple"] if (r["outcome"] == "ENTERED" and r.get("trade_outcome") != "open"
                            and r.get("r_multiple") is not None) else 0.0
        for r in evaluable.values()
    ]
    wins = sum(1 for v in closed_rs if v > 0)
    return {
        "n_evaluable_sessions": len(evaluable), "n_closed_trades": len(closed_rs), "n_open_trades": open_count,
        "net_r_per_evaluable_session": sum(per_session_r),
        "mean_net_r_per_evaluable_session": (sum(per_session_r) / len(per_session_r)) if per_session_r else None,
        "net_r_closed_trades_only": sum(closed_rs),
        "mean_r_per_closed_trade": (sum(closed_rs) / len(closed_rs)) if closed_rs else None,
        "win_rate_closed_trades": (wins / len(closed_rs)) if closed_rs else None,
    }


def max_drawdown(sessions: dict) -> dict:
    dated = sorted(
        ((day_key, r["r_multiple"]) for (sym, day_key), r in sessions.items()
         if r["outcome"] == "ENTERED" and r.get("trade_outcome") != "open" and r.get("r_multiple") is not None),
        key=lambda pair: pair[0],
    )
    equity, peak, max_dd = 0.0, 0.0, 0.0
    for _, r in dated:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
    return {"max_drawdown_r": max_dd, "final_equity_r": equity, "n_trades_in_curve": len(dated)}


def by_year(sessions: dict, stages) -> dict:
    groups: dict[str, dict] = defaultdict(dict)
    for (sym, day_key), r in sessions.items():
        groups[day_key[:4]][(sym, day_key)] = r
    return {
        year: {"funnel": funnel(sub, stages), "net_r": net_r_metrics(sub), "drawdown": max_drawdown(sub)}
        for year, sub in sorted(groups.items())
    }


def by_instrument(sessions: dict, stages) -> dict:
    return {
        s: {
            "funnel": funnel({k: v for k, v in sessions.items() if k[0] == s}, stages),
            "net_r": net_r_metrics({k: v for k, v in sessions.items() if k[0] == s}),
            "drawdown": max_drawdown({k: v for k, v in sessions.items() if k[0] == s}),
        }
        for s in SYMBOLS
    }


def run_for_arm(arm: str, stages) -> dict:
    sessions = load_all_sessions(arm)
    return {
        "pooled": {"funnel": funnel(sessions, stages), "net_r": net_r_metrics(sessions), "drawdown": max_drawdown(sessions)},
        "by_instrument": by_instrument(sessions, stages),
        "by_year": by_year(sessions, stages),
    }


def run() -> dict:
    return {"arm_a": run_for_arm("arm_a", ARM_A_FUNNEL), "arm_b": run_for_arm("arm_b", ARM_B_FUNNEL)}


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "pcrt_report.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"arm_a_pooled": result["arm_a"]["pooled"], "arm_b_pooled": result["arm_b"]["pooled"]}, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
