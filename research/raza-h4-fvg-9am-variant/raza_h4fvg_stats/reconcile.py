"""Reconciles the corrected run (`artifacts/h4fvg_sessions_*.json`)
against the published baseline (`artifacts/baseline_7e60f96/
h4fvg_sessions_*.json`), per Protocol Amendment 1
(`docs/05-calendar-correction-protocol-amendment.md`).

Produces, over the union of `(instrument, NY session date)` across both
runs: a before/after funnel with every stage's denominator explicit, and
a per-date divergence classification (removed-as-weekend / calendar-
corrected / unchanged / unexplained) feeding `docs/06-...`.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")

DAILY_BIAS_REASONS = {"MISSING_DATA", "NOT_INSIDE", "NO_SWEEP", "DOUBLE_SWEEP"}
QUALIFYING_OUTCOMES = (
    "ENTERED", "DISCARD_SWEPT_EXTREME_BREACH", "DISCARD_TARGET_BEFORE_ENTRY",
    "EXPIRED", "RR_FLOOR_REJECTED", "UNFILLED_ORDER",
)


def _load(path: Path) -> dict[tuple[str, str], dict]:
    merged: dict[tuple[str, str], dict] = {}
    for symbol in SYMBOLS:
        data = json.loads((path / f"h4fvg_sessions_{symbol}.json").read_text(encoding="utf-8"))
        for day_key, record in data["sessions"].items():
            merged[(symbol, day_key)] = record
    return merged


def load_baseline() -> dict[tuple[str, str], dict]:
    return _load(LAB_ROOT / "artifacts" / "baseline_7e60f96")


def load_corrected() -> dict[tuple[str, str], dict]:
    return _load(LAB_ROOT / "artifacts")


def funnel_table(sessions: dict[tuple[str, str], dict]) -> dict:
    """Every stage's denominator explicit, for either run: `n_calendar_dates`
    is every enumerated record (including weekends, if any are present --
    the published baseline has them, the corrected run never does)."""
    n_calendar_dates = len(sessions)
    weekend = {
        k: v for k, v in sessions.items() if date.fromisoformat(k[1]).weekday() >= 5
    }
    n_weekend = len(weekend)
    n_scheduled = n_calendar_dates - n_weekend

    scheduled = {k: v for k, v in sessions.items() if date.fromisoformat(k[1]).weekday() <= 4}
    no_bias = {k: v for k, v in scheduled.items() if v["outcome"] == "NO_DAILY_BIAS"}
    calendar_uncertain = {k: v for k, v in no_bias.items() if v["reason"] == "MISSING_DATA"}
    valid_no_bias = {k: v for k, v in no_bias.items() if v["reason"] != "MISSING_DATA"}
    n_evaluable = n_scheduled - len(calendar_uncertain)

    h4_missing_data = {
        k: v for k, v in scheduled.items()
        if v["outcome"] not in ("NO_DAILY_BIAS",) and v.get("reason") == "MISSING_DATA"
    }
    qualifying = {k: v for k, v in scheduled.items() if v.get("qualifying_h4_setup")}
    entered = {k: v for k, v in qualifying.items() if v["outcome"] == "ENTERED"}

    return {
        "n_calendar_dates": n_calendar_dates,
        "n_weekend_records": n_weekend,
        "n_scheduled_sessions": n_scheduled,
        "n_calendar_uncertain_missing_data_at_daily_bias": len(calendar_uncertain),
        "n_evaluable_sessions": n_evaluable,
        "n_valid_no_bias_sessions": len(valid_no_bias),
        "n_h4_stage_missing_data": len(h4_missing_data),
        "n_qualifying_h4_setup": len(qualifying),
        "n_entered": len(entered),
        "outcome_counts": dict(Counter(v["outcome"] for v in scheduled.values())),
        "entered_r_values": sorted(
            v["r_multiple"] for v in entered.values() if v.get("r_multiple") is not None
        ),
    }


def funnel_by_instrument(sessions: dict[tuple[str, str], dict]) -> dict:
    return {
        symbol: funnel_table({k: v for k, v in sessions.items() if k[0] == symbol})
        for symbol in SYMBOLS
    }


def entered_trades(sessions: dict[tuple[str, str], dict]) -> list[dict]:
    return sorted(
        (
            {"instrument": k[0], "date": k[1], "r_multiple": v.get("r_multiple")}
            for k, v in sessions.items() if v["outcome"] == "ENTERED"
        ),
        key=lambda r: (r["instrument"], r["date"]),
    )


def reconcile(baseline: dict[tuple[str, str], dict], corrected: dict[tuple[str, str], dict]) -> dict:
    all_keys = set(baseline) | set(corrected)

    removed_as_weekend = []
    calendar_corrected = []
    unchanged = []
    unexplained = []

    for key in sorted(all_keys):
        is_weekend = date.fromisoformat(key[1]).weekday() >= 5
        in_baseline = key in baseline
        in_corrected = key in corrected
        if is_weekend:
            assert in_baseline and not in_corrected, f"{key}: expected weekend removed in corrected run"
            removed_as_weekend.append(key)
            continue
        assert in_baseline and in_corrected, f"{key}: scheduled weekday missing from one run"
        b, c = baseline[key], corrected[key]
        if b["outcome"] == c["outcome"] and b.get("reason") == c.get("reason") and b.get("r_multiple") == c.get("r_multiple"):
            unchanged.append(key)
        else:
            weekday = date.fromisoformat(key[1]).weekday()
            if weekday in (0, 1) and b["outcome"] == "NO_DAILY_BIAS" and b.get("reason") == "MISSING_DATA":
                calendar_corrected.append(key)
            else:
                unexplained.append({"key": key, "baseline": b, "corrected": c})

    return {
        "baseline_funnel": funnel_table(baseline),
        "baseline_funnel_by_instrument": funnel_by_instrument(baseline),
        "corrected_funnel": funnel_table(corrected),
        "corrected_funnel_by_instrument": funnel_by_instrument(corrected),
        "baseline_entered_trades": entered_trades(baseline),
        "corrected_entered_trades": entered_trades(corrected),
        "n_removed_as_weekend": len(removed_as_weekend),
        "n_calendar_corrected": len(calendar_corrected),
        "n_unchanged": len(unchanged),
        "n_unexplained": len(unexplained),
        "unexplained": unexplained[:50],
        "calendar_corrected_sample": calendar_corrected[:20],
    }


def main() -> dict:
    result = reconcile(load_baseline(), load_corrected())
    out_path = LAB_ROOT / "artifacts" / "reconciliation.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(
        {k: v for k, v in result.items() if k not in ("unexplained", "calendar_corrected_sample")},
        indent=2, default=str,
    ))
    return result


if __name__ == "__main__":
    main()
