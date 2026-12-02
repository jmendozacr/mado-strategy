"""S3-S5: the Variant session evaluator. Mirrors `research/crt-persistent-
1d-bias-09am/pcrt/session.py::evaluate_session_arm_b`'s structure (same
primitives, imported directly from `detector`/`raza_h4fvg`, nothing here
imports or edits `pcrt/` itself) with ONE addition: the FVG-touch gate
(S3), inserted between the CRT-liveness re-check and `resolve_candidate`.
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

import causal_intrabar as ci  # noqa: E402
from causal.htf_trigger import confirm_in_ltf_window, ltf_window_indices  # noqa: E402
from core.candle import OHLCSeries  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from core.results import DetectionStatus  # noqa: E402
from primitives.crt_range import CRTRange, first_breach_index  # noqa: E402

from raza_h4fvg.candidate_and_fill import resolve_candidate  # noqa: E402
from raza_h4fvg.candles import classify_sweep_and_close, complete_candle_with_close  # noqa: E402

from pcrt.daily_crt_lifecycle import DailyCRT, resolve_direction_at  # noqa: E402

from fvgf.zones import DAILY_DURATION, KnownZone, first_touch_index, known_zones_at  # noqa: E402

H4_DURATION = timedelta(hours=4)
H4_EXPECTED_COUNT = 16

MISSING_DATA = "MISSING_DATA"
NO_ACTIVE_CRT = "NO_ACTIVE_CRT"
CRT_DIRECTION_CONFLICT = "CRT_DIRECTION_CONFLICT"
NO_SWEEP_BY_1300 = "NO_SWEEP_BY_1300"
EXPIRED = "EXPIRED"
CRT_RESOLVED_BEFORE_CONFIRMATION = "CRT_RESOLVED_BEFORE_CONFIRMATION"
NO_FVG_TOUCH_BY_CONFIRMATION = "NO_FVG_TOUCH_BY_CONFIRMATION"
RR_FLOOR_REJECTED = "RR_FLOOR_REJECTED"
UNFILLED_ORDER = "UNFILLED_ORDER"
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
    n_known_zones: int = 0
    touch_index: int | None = None
    touch_timeframes: tuple[str, ...] = ()
    touch_at_1300_boundary: bool | None = None
    touch_before_sweep: bool | None = None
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

    # S3: the FVG-touch gate -- the only addition over the control.
    h4_known = known_zones_at(h4_fvgs, h4_series, current_open_ts, daily_bias, "H4", ci.H4_DURATION)
    d1_known = known_zones_at(d1_fvgs, d1_series, current_open_ts, daily_bias, "D1", DAILY_DURATION)
    known: list[KnownZone] = h4_known + d1_known
    touch_index, touch_timeframes = first_touch_index(known, m15_candles, window)

    if touch_index is None or touch_index > signal.confirmation_index:
        reason = "no_qualifying_zone" if not known else (
            "zone_untouched" if touch_index is None else "touch_after_confirmation"
        )
        return VariantSessionOutcome(
            outcome=NO_FVG_TOUCH_BY_CONFIRMATION, daily_bias=daily_bias, bias_reason=bias.reason,
            n_live_same_direction=bias.n_live_same_direction, live_crt_ids=bias.live_crt_ids,
            state_uncertain=bias.state_uncertain, reference_high=reference.high, reference_low=reference.low,
            sweep_index=sweep_index, confirmation_index=signal.confirmation_index, completed_h4_crt_label=label,
            n_known_zones=len(known), touch_index=touch_index, fvg_no_touch_reason=reason,
        )

    confirmed_at_boundary = signal.confirmation_index == end_idx
    touch_at_boundary = touch_index == end_idx
    touch_before_sweep = touch_index <= sweep_index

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
        n_known_zones=len(known), touch_index=touch_index, touch_timeframes=touch_timeframes,
        touch_at_1300_boundary=touch_at_boundary, touch_before_sweep=touch_before_sweep,
        risk_reward=resolution.risk_reward, r_multiple=r_multiple, trade_outcome=trade_outcome,
    )
