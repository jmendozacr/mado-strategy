"""S2-S7: reference range, directional H4 sweep (intrabar, no key level),
M15 Model-1 confirmation in the 09:00-13:00 NY window, entry/stop/target/
RR/fill/exit resolution, and the descriptive completed-H4-CRT label.

`evaluate_session` is bias-source-agnostic: it takes an already-resolved
`daily_bias`/`bias_reason` pair as input, so the same function serves both
the standalone experiment (S1-S9, fed by 1D bias alone) and both paired
Version A/B runs of the amendment (S10-S14, fed by whichever bias source
each version resolved) -- one evaluator, never duplicated per version.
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
for _path in (DETECTOR_ROOT, AUDIT_ROOT, RAZA_H4FVG_ROOT):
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

H4_DURATION = timedelta(hours=4)
H4_EXPECTED_COUNT = 16

# S7's taxonomy, pre-registered, applied in this order.
MISSING_DATA = "MISSING_DATA"
NO_DAILY_BIAS = "NO_DAILY_BIAS"
NO_SWEEP_BY_1300 = "NO_SWEEP_BY_1300"
EXPIRED = "EXPIRED"
RR_FLOOR_REJECTED = "RR_FLOOR_REJECTED"
UNFILLED_ORDER = "UNFILLED_ORDER"
ENTERED = "ENTERED"


@dataclass(frozen=True)
class SessionOutcome:
    outcome: str
    daily_bias: str | None = None
    bias_reason: str | None = None
    bias_source: str | None = None
    reference_high: float | None = None
    reference_low: float | None = None
    sweep_index: int | None = None
    confirmation_index: int | None = None
    confirmed_at_1300_boundary: bool | None = None
    completed_h4_crt_label: tuple[str, str] | None = None  # (close_position, sweep_side)
    risk_reward: float | None = None
    r_multiple: float | None = None
    trade_outcome: str | None = None


def evaluate_session(
    m15_series: OHLCSeries,
    current_open_ts: datetime,
    daily_bias: str | None,
    bias_reason: str,
    config: DetectorConfig,
    swings,
    indices,
    bias_source: str | None = None,
) -> SessionOutcome:
    if daily_bias is None:
        outcome = MISSING_DATA if bias_reason == "MISSING_DATA" else NO_DAILY_BIAS
        return SessionOutcome(outcome=outcome, daily_bias=None, bias_reason=bias_reason, bias_source=bias_source)

    m15_candles = m15_series.candles
    m15_timestamps = [c.timestamp for c in m15_candles]

    reference = complete_candle_with_close(
        m15_timestamps, m15_candles, current_open_ts - H4_DURATION, H4_DURATION, H4_EXPECTED_COUNT,
    )
    if reference is None:
        return SessionOutcome(
            outcome=MISSING_DATA, daily_bias=daily_bias, bias_reason=bias_reason, bias_source=bias_source,
        )

    # `current_open_ts` is the 09:00 NY session's own UTC open instant (the
    # caller's convention, matching `raza_h4fvg.orchestrate`); the window is
    # [09:00, 13:00) NY, exclusive end, same convention as every existing
    # `FeederModel`/`ltf_window_indices` window in this codebase.
    window_end_utc = current_open_ts + timedelta(hours=4)
    window = ltf_window_indices(m15_candles, current_open_ts, window_end_utc)
    if window is None:
        return SessionOutcome(
            outcome=MISSING_DATA, daily_bias=daily_bias, bias_reason=bias_reason, bias_source=bias_source,
            reference_high=reference.high, reference_low=reference.low,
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
        return SessionOutcome(
            outcome=NO_SWEEP_BY_1300, daily_bias=daily_bias, bias_reason=bias_reason, bias_source=bias_source,
            reference_high=reference.high, reference_low=reference.low, completed_h4_crt_label=label,
        )

    crt_range = CRTRange(
        model="2-candle", high=reference.high, low=reference.low,
        start_index=start_idx - 1, end_index=end_idx, resolution="false_break", resolved_at_index=end_idx,
    )
    signal = confirm_in_ltf_window(m15_candles, [crt_range], window, daily_bias, config.model1)

    if signal is None or signal.status != DetectionStatus.CONFIRMED:
        return SessionOutcome(
            outcome=EXPIRED, daily_bias=daily_bias, bias_reason=bias_reason, bias_source=bias_source,
            reference_high=reference.high, reference_low=reference.low, sweep_index=sweep_index,
            completed_h4_crt_label=label,
        )

    confirmed_at_boundary = signal.confirmation_index == end_idx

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
    return SessionOutcome(
        outcome=resolution.outcome, daily_bias=daily_bias, bias_reason=bias_reason, bias_source=bias_source,
        reference_high=reference.high, reference_low=reference.low, sweep_index=sweep_index,
        confirmation_index=signal.confirmation_index, confirmed_at_1300_boundary=confirmed_at_boundary,
        completed_h4_crt_label=label, risk_reward=resolution.risk_reward, r_multiple=r_multiple,
        trade_outcome=trade_outcome,
    )
