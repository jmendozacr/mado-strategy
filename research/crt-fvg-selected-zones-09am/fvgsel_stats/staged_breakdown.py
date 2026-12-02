"""S9: staged descriptive breakdown -- unrestricted historical zones
(reused from the prior lab's own saved result) -> + five-session age
limit -> + newest-per-timeframe selection -> + location eligibility ->
+ S5's fresh-touch handling (the full pre-registered primary variant,
reused from this lab's own real run). Descriptive only: never a second
registered comparison, see docs/01-protocol.md S9.
"""
from __future__ import annotations

import bisect
import json
import sys
from datetime import date, timedelta
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
PCRT_ROOT = REPO_ROOT / "research" / "crt-persistent-1d-bias-09am"
FVGF_ROOT = REPO_ROOT / "research" / "crt-fvg-touch-filter-09am"
for _p in (LAB_ROOT, DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT, PCRT_ROOT, FVGF_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import causal_intrabar as ci  # noqa: E402
from causal.htf_trigger import confirm_in_ltf_window, ltf_window_indices  # noqa: E402
from core.results import DetectionStatus  # noqa: E402
from primitives.crt_range import CRTRange, first_breach_index  # noqa: E402

from raza_h4fvg.candles import classify_sweep_and_close, complete_candle_with_close  # noqa: E402
from raza_h4fvg.trading_calendar import is_scheduled_9am_session  # noqa: E402

from pcrt.daily_crt_lifecycle import resolve_direction_at  # noqa: E402

from fvgsel.orchestrate import START_DATE, SYMBOLS, build_common  # noqa: E402
from fvgsel.zones import (  # noqa: E402
    MAX_AGE_SESSIONS, SelectedZone, _d1_close_instant, _h4_close_instant,
    _location_category, formation_trading_day_index, lenient_touch_index,
)

H4_DURATION = timedelta(hours=4)
H4_EXPECTED_COUNT = 16
STAGE_CONFIGS = (
    ("stage2_age_limit_only", True, False, False),
    ("stage3_plus_newest_per_timeframe", True, False, True),
    ("stage4_plus_location_eligibility", True, True, True),
)


def _reached_check_sessions(ctx) -> dict:
    """Mirror `evaluate_session_variant`'s own pipeline exactly through
    confirmation -- the same population the prior lab's gate reached.
    `orchestrate.run_symbol` restricts the real run to sessions at or
    after `START_DATE` (2015-01-01) even though `build_common`'s own
    `first_day`/`last_day` reflect the full M15 history -- that same
    scope decision must be reproduced here, or this undercounts the
    restriction's effect by nearly doubling the reached-check population
    with pre-2015 history the real run never considers."""
    m15, config, swings, indices = ctx["m15"], ctx["config"], ctx["swings"], ctx["indices"]
    trading_days, crts = ctx["trading_days"], ctx["crts"]
    m15_candles = m15.candles
    m15_timestamps = [c.timestamp for c in m15_candles]
    out = {}
    day = ctx["first_day"]
    while day <= ctx["last_day"]:
        current_day = day
        day = day + timedelta(days=1)
        if not is_scheduled_9am_session(current_day):
            continue
        current_open_ts = ci.ny_anchored_open_utc(current_day, 9)
        if current_open_ts < START_DATE:
            continue
        k_0900 = bisect.bisect_left(m15_timestamps, current_open_ts)
        session_day_index = bisect.bisect_left(trading_days, current_day)

        bias = resolve_direction_at(crts, k_0900)
        if bias.direction is None:
            continue
        daily_bias = bias.direction
        reference = complete_candle_with_close(
            m15_timestamps, m15_candles, current_open_ts - H4_DURATION, H4_DURATION, H4_EXPECTED_COUNT,
        )
        if reference is None:
            continue
        window = ltf_window_indices(m15_candles, current_open_ts, current_open_ts + H4_DURATION)
        if window is None:
            continue
        start_idx, end_idx = window
        sweep_index = first_breach_index(
            m15_candles, start_idx - 1, end_idx,
            high=reference.high if daily_bias == "bearish" else None,
            low=reference.low if daily_bias == "bullish" else None,
        )
        if sweep_index is None:
            continue
        crt_range = CRTRange(
            model="2-candle", high=reference.high, low=reference.low,
            start_index=start_idx - 1, end_index=end_idx, resolution="false_break", resolved_at_index=end_idx,
        )
        signal = confirm_in_ltf_window(m15_candles, [crt_range], window, daily_bias, config.model1)
        if signal is None or signal.status != DetectionStatus.CONFIRMED:
            continue
        bias_at_confirm = resolve_direction_at(crts, signal.confirmation_index)
        if bias_at_confirm.direction != daily_bias:
            continue
        out[current_day.isoformat()] = {
            "daily_bias": daily_bias, "open_price": m15_candles[start_idx].open,
            "reference_high": reference.high, "reference_low": reference.low,
            "window": window, "confirmation_index": signal.confirmation_index,
            "session_day_index": session_day_index, "current_open_ts": current_open_ts,
        }
    return out


def _eligible_zones_raw(
    direction, current_open_ts, session_day_index, trading_days, open_price, reference_high, reference_low,
    h4_fvgs, h4_series, d1_fvgs, d1_series, apply_age_limit, apply_location_filter, collapse_to_newest,
):
    """Same known-by-09:00 + direction base rule as `select_zones`, with
    the age/location/selection restrictions independently toggleable so
    each stage isolates exactly one decision."""
    sources = (("H4", h4_fvgs, h4_series, _h4_close_instant), ("D1", d1_fvgs, d1_series, _d1_close_instant))
    per_timeframe: dict[str, list] = {"H4": [], "D1": []}
    for timeframe, fvgs, origin_series, close_instant in sources:
        for f in fvgs:
            if f.direction != direction:
                continue
            origin_candle = origin_series.candles[f.end_index]
            closed_at = close_instant(origin_candle)
            if not (closed_at < current_open_ts):
                continue
            j = formation_trading_day_index(closed_at, trading_days)
            if j is None:
                continue
            age = session_day_index - j
            if apply_age_limit and not (0 <= age <= MAX_AGE_SESSIONS):
                continue
            if apply_location_filter:
                category = _location_category(direction, f.top, f.bottom, open_price, reference_high, reference_low)
                if category is None:
                    continue
            per_timeframe[timeframe].append((closed_at, f))
    zones = []
    for timeframe, candidates in per_timeframe.items():
        if not candidates:
            continue
        if collapse_to_newest:
            _, f = max(candidates, key=lambda c: c[0])
            zones.append((timeframe, f))
        else:
            zones.extend((timeframe, f) for _, f in candidates)
    return zones


def _any_zone_touched_lenient(zones_raw, m15_candles, window, confirmation_index) -> bool:
    """Stages 1-4 all use the lenient (opens-inside-counts) touch rule --
    the same rule the prior lab's own `first_touch_index` used -- so the
    ONLY delta between stage 4 and stage 5 is S5's strict assumption."""
    pseudo = [
        SelectedZone(tf, f.start_index, f.end_index, None, f.top, f.bottom, f.direction, 0, "", False)
        for tf, f in zones_raw
    ]
    vals = [v for v in (lenient_touch_index(z, m15_candles, window) for z in pseudo) if v is not None]
    return bool(vals) and min(vals) <= confirmation_index


def staged_counts_for_symbol(symbol: str) -> dict:
    ctx = build_common(symbol)
    reached = _reached_check_sessions(ctx)
    h4_fvgs, h4_series = ctx["h4_fvgs"], ctx["h4"]
    d1_fvgs, d1_series = ctx["d1_fvgs"], ctx["d1_series"]
    trading_days = ctx["trading_days"]
    m15_candles = ctx["m15"].candles

    counts = {name: 0 for name, *_ in STAGE_CONFIGS}
    for s in reached.values():
        for stage_name, age_limit, loc_filter, collapse in STAGE_CONFIGS:
            zones_raw = _eligible_zones_raw(
                s["daily_bias"], s["current_open_ts"], s["session_day_index"], trading_days, s["open_price"],
                s["reference_high"], s["reference_low"], h4_fvgs, h4_series, d1_fvgs, d1_series,
                apply_age_limit=age_limit, apply_location_filter=loc_filter, collapse_to_newest=collapse,
            )
            if _any_zone_touched_lenient(zones_raw, m15_candles, s["window"], s["confirmation_index"]):
                counts[stage_name] += 1
    return {"n_reached_check": len(reached), **counts}


def stage1_from_prior_lab() -> dict:
    """Reused verbatim from the prior lab's own saved result -- never
    recomputed -- per S9's explicit instruction."""
    path = FVGF_ROOT / "artifacts" / "fvgf_report.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    funnel = data["variant"]["pooled"]["funnel"]
    n_failed = funnel["n_no_fvg_touch_by_confirmation"]
    n_passed = funnel["n_rr_floor_rejected"] + funnel["n_unfilled_order"] + funnel["n_filled"]
    return {"n_reached_check": n_passed + n_failed, "n_passed_unrestricted": n_passed, "n_failed_unrestricted": n_failed}


def stage5_from_real_run() -> dict:
    """The full primary variant -- this lab's own real run, reused from
    `report.py`'s own funnel, never recomputed here."""
    from fvgsel_stats.report import VARIANT_FUNNEL, load_all_sessions  # noqa: E402
    from fvgsel_stats.report import funnel as compute_funnel  # noqa: E402
    sessions = load_all_sessions("variant")
    f = compute_funnel(sessions, VARIANT_FUNNEL)
    n_failed = f["n_no_fvg_touch_by_confirmation"]
    n_passed = f["n_rr_floor_rejected"] + f["n_unfilled_order"] + f["n_filled"]
    return {"n_reached_check": n_passed + n_failed, "n_passed_full_rule": n_passed, "n_failed_full_rule": n_failed}


def run() -> dict:
    per_symbol = {symbol: staged_counts_for_symbol(symbol) for symbol in SYMBOLS}
    pooled = {name: sum(per_symbol[s][name] for s in SYMBOLS) for name, *_ in STAGE_CONFIGS}
    pooled["n_reached_check"] = sum(per_symbol[s]["n_reached_check"] for s in SYMBOLS)
    stage1 = stage1_from_prior_lab()
    stage5 = stage5_from_real_run()
    return {
        "stage1_unrestricted_historical_zones_reused_from_prior_lab": stage1,
        "stage2_plus_five_session_age_limit": {"n_reached_check": pooled["n_reached_check"], "n_passed": pooled["stage2_age_limit_only"]},
        "stage3_plus_newest_per_timeframe_selection": {"n_reached_check": pooled["n_reached_check"], "n_passed": pooled["stage3_plus_newest_per_timeframe"]},
        "stage4_plus_location_eligibility": {"n_reached_check": pooled["n_reached_check"], "n_passed": pooled["stage4_plus_location_eligibility"]},
        "stage5_plus_fresh_touch_full_primary_variant_reused_from_real_run": stage5,
        "per_symbol_stages_2_3_4": per_symbol,
    }


def main() -> dict:
    result = run()
    artifacts_dir = LAB_ROOT / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    (artifacts_dir / "fvgsel_staged_breakdown.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    return result


if __name__ == "__main__":
    main()
