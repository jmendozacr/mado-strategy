"""S8: standalone funnel/metrics report for the no-key-level experiment
(Version A == the standalone S1-S9 run). By instrument and by year, open
trades reported separately from closed ones.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")

# S7's taxonomy, in pipeline order.
FUNNEL_STAGES = (
    "scheduled", "evaluable", "daily_bias_resolved", "directional_sweep_observed",
    "m15_confirmed", "rr_qualified", "filled", "closed",
)
CONFIRMED_OUTCOMES = ("RR_FLOOR_REJECTED", "UNFILLED_ORDER", "ENTERED")
RR_QUALIFIED_OUTCOMES = ("UNFILLED_ORDER", "ENTERED")


def load_all_sessions(version: str = "version_a") -> dict[tuple[str, str], dict]:
    merged = {}
    missing = []
    for symbol in SYMBOLS:
        path = LAB_ROOT / "artifacts" / f"nkl_sessions_{symbol}.json"
        if not path.exists():
            missing.append(symbol)
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for day_key, record in data["sessions"].items():
            merged[(symbol, day_key)] = record[version]
    if missing:
        raise FileNotFoundError(f"missing session artifacts for {missing}")
    return merged


def funnel(sessions: dict) -> dict:
    n_scheduled = len(sessions)
    n_missing = sum(1 for r in sessions.values() if r["outcome"] == "MISSING_DATA")
    n_evaluable = n_scheduled - n_missing
    n_no_bias = sum(1 for r in sessions.values() if r["outcome"] == "NO_DAILY_BIAS")
    n_bias_resolved = n_evaluable - n_no_bias
    n_no_sweep = sum(1 for r in sessions.values() if r["outcome"] == "NO_SWEEP_BY_1300")
    n_sweep_observed = n_bias_resolved - n_no_sweep
    n_expired = sum(1 for r in sessions.values() if r["outcome"] == "EXPIRED")
    n_confirmed = n_sweep_observed - n_expired
    n_rr_rejected = sum(1 for r in sessions.values() if r["outcome"] == "RR_FLOOR_REJECTED")
    n_rr_qualified = n_confirmed - n_rr_rejected
    n_unfilled = sum(1 for r in sessions.values() if r["outcome"] == "UNFILLED_ORDER")
    n_filled = n_rr_qualified - n_unfilled
    n_open = sum(1 for r in sessions.values() if r["outcome"] == "ENTERED" and r.get("trade_outcome") == "open")
    n_closed = n_filled - n_open
    n_boundary = sum(1 for r in sessions.values() if r.get("confirmed_at_1300_boundary") is True)
    return {
        "n_scheduled": n_scheduled, "n_missing_data": n_missing, "n_evaluable": n_evaluable,
        "n_no_daily_bias": n_no_bias, "n_daily_bias_resolved": n_bias_resolved,
        "n_no_sweep_by_1300": n_no_sweep, "n_directional_sweep_observed": n_sweep_observed,
        "n_expired": n_expired, "n_m15_confirmed": n_confirmed,
        "n_rr_floor_rejected": n_rr_rejected, "n_rr_qualified": n_rr_qualified,
        "n_unfilled_order": n_unfilled, "n_filled": n_filled,
        "n_open_trades": n_open, "n_closed_trades": n_closed,
        "n_confirmed_exactly_at_1300_boundary": n_boundary,
        "outcome_counts": dict(Counter(r["outcome"] for r in sessions.values())),
    }


def net_r_metrics(sessions: dict) -> dict:
    """Net R per EVALUABLE instrument-session (S8/S13's shared convention):
    0 for every non-ENTERED outcome, open trades' running R counted here
    but ALSO reported on their own line, never silently dropped."""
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
        "n_evaluable_sessions": len(evaluable),
        "n_closed_trades": len(closed_rs),
        "n_open_trades": open_count,
        "net_r_per_evaluable_session": sum(per_session_r),
        "mean_net_r_per_evaluable_session": (sum(per_session_r) / len(per_session_r)) if per_session_r else None,
        "net_r_closed_trades_only": sum(closed_rs),
        "mean_r_per_closed_trade": (sum(closed_rs) / len(closed_rs)) if closed_rs else None,
        "win_rate_closed_trades": (wins / len(closed_rs)) if closed_rs else None,
        "closed_r_values": sorted(closed_rs),
    }


def max_drawdown(sessions: dict) -> dict:
    """Sequential equity-curve drawdown, pooled across instruments in NY
    calendar-date order (closed trades only) -- the standard convention
    used when no single committed portfolio-drawdown implementation
    applies across this research line's separate labs; stated explicitly,
    not asserted as THE project convention."""
    dated = sorted(
        ((day_key, r["r_multiple"]) for (sym, day_key), r in sessions.items()
         if r["outcome"] == "ENTERED" and r.get("trade_outcome") != "open" and r.get("r_multiple") is not None),
        key=lambda pair: pair[0],
    )
    equity, peak, max_dd = 0.0, 0.0, 0.0
    curve = []
    for _, r in dated:
        equity += r
        peak = max(peak, equity)
        max_dd = max(max_dd, peak - equity)
        curve.append(equity)
    return {"max_drawdown_r": max_dd, "final_equity_r": equity, "n_trades_in_curve": len(dated)}


def by_year(sessions: dict) -> dict:
    groups: dict[str, dict] = defaultdict(dict)
    for (sym, day_key), r in sessions.items():
        year = day_key[:4]
        groups[year][(sym, day_key)] = r
    return {
        year: {"funnel": funnel(sub), "net_r": net_r_metrics(sub), "drawdown": max_drawdown(sub)}
        for year, sub in sorted(groups.items())
    }


def by_instrument(sessions: dict) -> dict:
    out = {}
    for symbol in SYMBOLS:
        sub = {k: v for k, v in sessions.items() if k[0] == symbol}
        out[symbol] = {"funnel": funnel(sub), "net_r": net_r_metrics(sub), "drawdown": max_drawdown(sub)}
    return out


def run() -> dict:
    sessions = load_all_sessions("version_a")
    return {
        "pooled": {"funnel": funnel(sessions), "net_r": net_r_metrics(sessions), "drawdown": max_drawdown(sessions)},
        "by_instrument": by_instrument(sessions),
        "by_year": by_year(sessions),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "nkl_report.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result["pooled"], indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
