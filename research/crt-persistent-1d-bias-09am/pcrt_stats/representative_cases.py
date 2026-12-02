"""S9.4: representative dated cases, candle-by-candle -- at least one
where persistence enables a setup Arm A would have missed, one where an
intraday target touch prevents a confirmation (S6), and every S4
"choice between live CRTs would change the trade" conflict case found in
the real run (checked explicitly, never assumed to exist or not).
"""
from __future__ import annotations

import bisect
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
NKL_ROOT = REPO_ROOT / "research" / "crt-sweep-no-key-level-09am"
for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT, RAZA_H4FVG_ROOT, NKL_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from primitives.swing import detect_swings  # noqa: E402

from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402

from pcrt.daily_crt_lifecycle import DailyCRT  # noqa: E402
from pcrt.session import evaluate_session_arm_b  # noqa: E402

SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")


def load_sessions_and_crts(symbol: str) -> tuple[dict, list[DailyCRT]]:
    path = LAB_ROOT / "artifacts" / f"pcrt_sessions_{symbol}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    crts = [
        DailyCRT(
            crt_id=c["crt_id"], direction=c["direction"],
            c1_date=date.fromisoformat(c["c1_date"]), c2_date=date.fromisoformat(c["c2_date"]),
            activation_index=c["activation_index"], target=c["target"], protected_level=c["protected_level"],
            resolution=c["resolution"], resolved_at_index=c["resolved_at_index"], tracking_gap=c["tracking_gap"],
        )
        for c in data["crts"]
    ]
    return data["sessions"], crts


def find_persistence_enables_setup() -> dict | None:
    """Arm A neutral (no 1D bias); Arm B actually trades, because a CRT
    formed on an EARLIER day is still live -- the strongest form of
    "persistence enables a setup Arm A would have missed"."""
    for symbol in SYMBOLS:
        sessions, crts = load_sessions_and_crts(symbol)
        for day_key, rec in sessions.items():
            a, b = rec["arm_a"], rec["arm_b"]
            if a["daily_bias"] is None and b["outcome"] == "ENTERED":
                supporting = [asdict(c) for c in crts if c.crt_id in b["live_crt_ids"]]
                return {"symbol": symbol, "date": day_key, "record": rec, "supporting_crts": supporting}
    return None


def find_intraday_touch_prevents_confirmation() -> dict | None:
    for symbol in SYMBOLS:
        sessions, crts = load_sessions_and_crts(symbol)
        for day_key, rec in sessions.items():
            if rec["arm_b"]["outcome"] == "CRT_RESOLVED_BEFORE_CONFIRMATION":
                live_ids = rec["arm_b"]["live_crt_ids"]
                supporting = [asdict(c) for c in crts if c.crt_id in live_ids]
                return {"symbol": symbol, "date": day_key, "record": rec, "supporting_crts": supporting}
    return None


def find_conflicts_that_would_change_the_trade() -> list[dict]:
    """For every session Arm B read as `CRT_DIRECTION_CONFLICT`, check
    what EACH candidate direction (bullish-only / bearish-only, among the
    live CRTs) would have produced -- isolates only the cases where that
    choice would actually change whether a trade happens, never resolves
    the conflict for real use (S4)."""
    out = []
    for symbol in SYMBOLS:
        sessions, crts = load_sessions_and_crts(symbol)
        conflict_days = [d for d, rec in sessions.items() if rec["arm_b"].get("bias_reason") == "CRT_DIRECTION_CONFLICT"]
        if not conflict_days:
            continue
        h4, m15, daily = _load_symbol_data(symbol)
        config = DetectorConfig(backtest=SYMBOL_CONFIG[symbol])
        m15_timestamps = [c.timestamp for c in m15.candles]
        swings = detect_swings(m15, config.swing)
        indices = [s.index for s in swings]

        for day_key in conflict_days:
            day = date.fromisoformat(day_key)
            current_open_ts = ci.ny_anchored_open_utc(day, 9)
            k_0900 = bisect.bisect_left(m15_timestamps, current_open_ts)
            bullish_only = [c for c in crts if c.direction == "bullish"]
            bearish_only = [c for c in crts if c.direction == "bearish"]
            hypo_bull = evaluate_session_arm_b(m15, current_open_ts, bullish_only, k_0900, config, swings, indices)
            hypo_bear = evaluate_session_arm_b(m15, current_open_ts, bearish_only, k_0900, config, swings, indices)
            if (hypo_bull.outcome == "ENTERED") != (hypo_bear.outcome == "ENTERED"):
                out.append({
                    "symbol": symbol, "date": day_key,
                    "bullish_only_outcome": hypo_bull.outcome, "bearish_only_outcome": hypo_bear.outcome,
                })
    return out


def run() -> dict:
    return {
        "persistence_enables_setup": find_persistence_enables_setup(),
        "intraday_touch_prevents_confirmation": find_intraday_touch_prevents_confirmation(),
        "conflicts_that_would_change_the_trade": find_conflicts_that_would_change_the_trade(),
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "pcrt_representative_cases.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
