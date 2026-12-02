"""S8: chart-selection validation against Josue's two reviewed EURUSD
replays. Runs S2-S4's zone-SELECTION logic using Josue's own stated
direction even where the production control pipeline stops earlier,
and separately reports what the control actually did.
"""
from __future__ import annotations

import bisect
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
PCRT_ROOT = REPO_ROOT / "research" / "crt-persistent-1d-bias-09am"
for _path in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT, PCRT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from raza_h4fvg.candles import complete_candle_with_close  # noqa: E402

from pcrt.daily_crt_lifecycle import build_lifecycle, resolve_direction_at  # noqa: E402
from pcrt.session import evaluate_session_arm_b  # noqa: E402

from fvgsel.orchestrate import build_common  # noqa: E402
from fvgsel.zones import select_zones  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
H4_DURATION = timedelta(hours=4)
H4_EXPECTED_COUNT = 16

REPLAYS = (
    {"symbol": "EURUSD", "date": date(2016, 3, 14), "direction": "bullish", "josue_top": 1.10803, "josue_bottom": 1.10349, "timeframe": "D1"},
    {"symbol": "EURUSD", "date": date(2019, 8, 27), "direction": "bearish", "josue_top": 1.11319, "josue_bottom": 1.11242, "timeframe": "H4"},
)


def check_replay(replay: dict, ctx: dict) -> dict:
    m15, config, swings, indices = ctx["m15"], ctx["config"], ctx["swings"], ctx["indices"]
    trading_days, crts = ctx["trading_days"], ctx["crts"]
    h4, d1_series, h4_fvgs, d1_fvgs = ctx["h4"], ctx["d1_series"], ctx["h4_fvgs"], ctx["d1_fvgs"]
    m15_timestamps = [c.timestamp for c in m15.candles]

    current_open_ts = ci.ny_anchored_open_utc(replay["date"], 9)
    k_0900 = bisect.bisect_left(m15_timestamps, current_open_ts)
    session_day_index = bisect.bisect_left(trading_days, replay["date"])

    # What the production control actually does (never overwritten).
    control = evaluate_session_arm_b(m15, current_open_ts, crts, k_0900, config, swings, indices)
    bias_at_0900 = resolve_direction_at(crts, k_0900)

    # S8: force Josue's own stated direction for the selection check only.
    reference = complete_candle_with_close(
        m15_timestamps, m15.candles, current_open_ts - H4_DURATION, H4_DURATION, H4_EXPECTED_COUNT,
    )
    open_price = m15.candles[k_0900].open
    zones = select_zones(
        replay["direction"], current_open_ts, session_day_index, trading_days, open_price,
        reference.high, reference.low, h4_fvgs, h4, d1_fvgs, d1_series,
    )

    matched = None
    for z in zones:
        if z.timeframe == replay["timeframe"] and abs(z.top - replay["josue_top"]) < 1e-4 and abs(z.bottom - replay["josue_bottom"]) < 1e-4:
            matched = z
            break

    return {
        "symbol": replay["symbol"], "date": replay["date"].isoformat(), "forced_direction": replay["direction"],
        "control_outcome_at_0900": control.outcome, "control_bias_reason": bias_at_0900.reason,
        "reference_high": reference.high, "reference_low": reference.low, "open_price_0900": open_price,
        "zones_selected": [
            {"timeframe": z.timeframe, "top": z.top, "bottom": z.bottom, "age_sessions": z.age_sessions,
             "location_category": z.location_category, "already_filled_before_0900": z.already_filled_before_0900,
             "formation_closed_at": z.formation_closed_at}
            for z in zones
        ],
        "josue_zone_was_selected": matched is not None,
        "josue_zone": {"timeframe": replay["timeframe"], "top": replay["josue_top"], "bottom": replay["josue_bottom"]},
    }


def run() -> list[dict]:
    results = []
    for symbol in {r["symbol"] for r in REPLAYS}:
        ctx = build_common(symbol)
        for replay in REPLAYS:
            if replay["symbol"] != symbol:
                continue
            results.append(check_replay(replay, ctx))
    return results


def main() -> list[dict]:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "fvgsel_chart_selection_check.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
