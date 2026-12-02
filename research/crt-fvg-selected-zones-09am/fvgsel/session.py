"""S6: the Variant session evaluator. Mirrors `research/crt-fvg-touch-
filter-09am/fvgf/session.py`'s control structure (same primitives,
imported directly, nothing in `pcrt/`/`fvgf/` touched) with the gate
replaced by S2-S5's selected-zone rule instead of "any known zone."
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
RAZA_H4FVG_ROOT = REPO_ROOT / "research" / "raza-h4-fvg-9am-variant"
PCRT_ROOT = REPO_ROOT / "research" / "crt-persistent-1d-bias-09am"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT, PCRT_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from causal.htf_trigger import confirm_in_ltf_window, ltf_window_indices  # noqa: E402
from core.candle import OHLCSeries  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from core.results import DetectionStatus  # noqa: E402
from primitives.crt_range import CRTRange, first_breach_index  # noqa: E402

from raza_h4fvg.candidate_and_fill import resolve_candidate  # noqa: E402
from raza_h4fvg.candles import classify_sweep_and_close, complete_candle_with_close  # noqa: E402

from pcrt.daily_crt_lifecycle import DailyCRT, resolve_direction_at  # noqa: E402

from fvgsel.zones import SelectedZone, classify_touch_order, select_zones, session_touch  # noqa: E402

H4_DURATION = timedelta(hours=4)
H4_EXPECTED_COUNT = 16

MISSING_DATA = "MISSING_DATA"
NO_SWEEP_BY_1300 = "NO_SWEEP_BY_1300"
EXPIRED = "EXPIRED"
CRT_RESOLVED_BEFORE_CONFIRMATION = "CRT_RESOLVED_BEFORE_CONFIRMATION"
NO_FVG_TOUCH_BY_CONFIRMATION = "NO_FVG_TOUCH_BY_CONFIRMATION"
ENTERED = "ENTERED"


@dataclass(frozen=True)
class VariantSessionOutcome:
    outcome: str
    daily_bias: str | None = None
    bias_reason: str | None = None
    n_live_same_direction: int = 0
    live_crt_ids: tuple[int, ...] = ()
    state_uncertain: bool = False
    reference_high: float | None = None
    reference_low: float | None = None
    sweep_index: int | None = None
    confirmation_index: int | None = None
    confirmed_at_1300_boundary: bool | None = None
    completed_h4_crt_label: tuple[str, str] | None = None
    n_selected_zones: int = 0
    selected_timeframes: tuple[str, ...] = ()
    opened_inside_timeframes: tuple[str, ...] = ()
    already_filled_timeframes: tuple[str, ...] = ()
    touch_index: int | None = None
    touch_timeframes: tuple[str, ...] = ()
    touch_at_1300_boundary: bool | None = None
    touch_order: str | None = None  # "touch_before_sweep" / "sweep_before_touch" / "same_bar_unresolved"
    lenient_touch_index: int | None = None
    fvg_no_touch_reason: str | None = None  # "no_qualifying_zone" / "zone_untouched" / "touch_after_confirmation"
    risk_reward: float | None = None
    r_multiple: float | None = None
    trade_outcome: str | None = None


def evaluate_session_variant(
    m15_series: OHLCSeries,
    current_open_ts: datetime,
    crts: list[DailyCRT],
    k_0900: int,
    config: DetectorConfig,
    swings,
    indices,
    session_day_index: int,
    trading_days,
    h4_fvgs, h4_series: OHLCSeries,
    d1_fvgs, d1_series: OHLCSeries,
) -> VariantSessionOutcome:
    bias = resolve_direction_at(crts, k_0900)
    if bias.direction is None:
        return VariantSessionOutcome(
            outcome=bias.reason, daily_bias=None, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain,
        )
    daily_bias = bias.direction

    m15_candles = m15_series.candles
    m15_timestamps = [c.timestamp for c in m15_candles]

    reference = complete_candle_with_close(
        m15_timestamps, m15_candles, current_open_ts - H4_DURATION, H4_DURATION, H4_EXPECTED_COUNT,
    )
    if reference is None:
        return VariantSessionOutcome(
            outcome=MISSING_DATA, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain,
        )

    window_end_utc = current_open_ts + timedelta(hours=4)
    window = ltf_window_indices(m15_candles, current_open_ts, window_end_utc)
    if window is None:
        return VariantSessionOutcome(
            outcome=MISSING_DATA, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
        )
    start_idx, end_idx = window

    current = complete_candle_with_close(m15_timestamps, m15_candles, current_open_ts, H4_DURATION, H4_EXPECTED_COUNT)
    label = (
        classify_sweep_and_close(reference.high, reference.low, current.high, current.low, current.close)
        if current is not None else None
    )

    sweep_index = first_breach_index(
        m15_candles, start_idx - 1, end_idx,
        high=reference.high if daily_bias == "bearish" else None,
        low=reference.low if daily_bias == "bullish" else None,
    )
    if sweep_index is None:
        return VariantSessionOutcome(
            outcome=NO_SWEEP_BY_1300, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
            completed_h4_crt_label=label,
        )

    crt_range = CRTRange(
        model="2-candle", high=reference.high, low=reference.low,
        start_index=start_idx - 1, end_index=end_idx, resolution="false_break", resolved_at_index=end_idx,
    )
    signal = confirm_in_ltf_window(m15_candles, [crt_range], window, daily_bias, config.model1)

    if signal is None or signal.status != DetectionStatus.CONFIRMED:
        return VariantSessionOutcome(
            outcome=EXPIRED, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
            sweep_index=sweep_index, completed_h4_crt_label=label,
        )

    bias_at_confirm = resolve_direction_at(crts, signal.confirmation_index)
    if bias_at_confirm.direction != daily_bias:
        return VariantSessionOutcome(
            outcome=CRT_RESOLVED_BEFORE_CONFIRMATION, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
            sweep_index=sweep_index, confirmation_index=signal.confirmation_index, completed_h4_crt_label=label,
        )

    # S2-S5: select Josue's own two zones, frozen at 09:00, then the touch gate.
    open_price = m15_candles[start_idx].open
    zones: list[SelectedZone] = select_zones(
        daily_bias, current_open_ts, session_day_index, trading_days, open_price,
        reference.high, reference.low, h4_fvgs, h4_series, d1_fvgs, d1_series,
    )
    touch_index, touch_timeframes, lenient_touch = session_touch(zones, m15_candles, window)
    opened_inside = tuple(sorted(
        z.timeframe for z in zones
        if m15_candles[start_idx].high >= z.bottom and m15_candles[start_idx].low <= z.top
    ))
    already_filled = tuple(sorted(z.timeframe for z in zones if z.already_filled_before_0900))

    if touch_index is None or touch_index > signal.confirmation_index:
        reason = "no_qualifying_zone" if not zones else (
            "zone_untouched" if touch_index is None else "touch_after_confirmation"
        )
        return VariantSessionOutcome(
            outcome=NO_FVG_TOUCH_BY_CONFIRMATION, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
            sweep_index=sweep_index, confirmation_index=signal.confirmation_index, completed_h4_crt_label=label,
            n_selected_zones=len(zones), selected_timeframes=tuple(sorted(z.timeframe for z in zones)),
            opened_inside_timeframes=opened_inside, already_filled_timeframes=already_filled,
            touch_index=touch_index, lenient_touch_index=lenient_touch, fvg_no_touch_reason=reason,
        )

    touch_order = classify_touch_order(touch_index, sweep_index)

    confirmed_at_boundary = signal.confirmation_index == end_idx
    touch_at_boundary = touch_index == end_idx

    resolution = resolve_candidate(
        signal, m15_series, config, swings, indices, reference.high, reference.low,
        current_open_ts, m15_timestamps,
    )
    trade_outcome = resolution.trade.outcome if resolution.outcome == ENTERED else None
    r_multiple = (
        resolution.trade.r_multiple
        if resolution.outcome == ENTERED and resolution.trade.outcome != "open"
        else None
    )
    return VariantSessionOutcome(
        outcome=resolution.outcome, daily_bias=daily_bias, bias_reason=bias.reason,
        n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
        state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
        sweep_index=sweep_index, confirmation_index=signal.confirmation_index,
        confirmed_at_1300_boundary=confirmed_at_boundary, completed_h4_crt_label=label,
        n_selected_zones=len(zones), selected_timeframes=tuple(sorted(z.timeframe for z in zones)),
        opened_inside_timeframes=opened_inside, already_filled_timeframes=already_filled,
        touch_index=touch_index, touch_timeframes=touch_timeframes, touch_at_1300_boundary=touch_at_boundary,
        touch_order=touch_order, lenient_touch_index=lenient_touch,
        risk_reward=resolution.risk_reward, r_multiple=r_multiple, trade_outcome=trade_outcome,
    )
