"""Arms A (control, unmodified D3/C2) and B (variant: confirming-M15-bar
close strictly inside the 05:00-09:00 NY reference range), both built on
top of the real, unmodified 9AM D3/C2 pipeline -- `run_d1_d2_d3.run_d_c2`,
`backtest.population.build_stage6_population`, `causal_intrabar.
fill_pass_c`, `backtest.simulate._resolve_exits`. Protocol:
`docs/01-protocol.md`.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent.parent
DETECTOR_ROOT = REPO_ROOT / "detector"
AUDIT_ROOT = REPO_ROOT / "audit" / "2026-11-17-causal-lookahead-audit"
LPD_ROOT = REPO_ROOT / "research" / "loss-pattern-discovery"
for _path in (DETECTOR_ROOT, AUDIT_ROOT, LPD_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import causal_intrabar as ci  # noqa: E402
from backtest.levels import entry_price as _entry_price  # noqa: E402
from backtest.population import build_stage6_population  # noqa: E402
from backtest.simulate import _resolve_exits  # noqa: E402
from causal_lib import build_key_levels  # noqa: E402
from core.config import DetectorConfig  # noqa: E402
from experimental.htf_trigger_1am_9am_backtest import SYMBOL_CONFIG  # noqa: E402
from primitives.swing import detect_swings  # noqa: E402
from run_d1_d2_d3 import run_d_c2  # noqa: E402

from extract.funnel_reconstruction import _load_symbol_data  # noqa: E402
from extract.model1_rejection_diagnostics import _window_open_ts_from_stable_id  # noqa: E402

_NY = ZoneInfo("America/New_York")
_UTC = ZoneInfo("UTC")
_TOL = 1e-9
ARM_NAME = "d3_c2"
SYMBOLS = ("EURUSD", "USDCAD", "AUDUSD")
START_DATE = datetime(2015, 1, 1)


def classify_confirming_close(confirming_close: float, reference_low: float, reference_high: float) -> str:
    """INSIDE / OUTSIDE / EXACT_BOUNDARY, `1e-9` tolerance, symmetric on
    both bounds -- same convention as `raza-crt-candle2-9am/raza_extract/
    reference_candle_classification.py::classify_one`."""
    if abs(confirming_close - reference_low) <= _TOL or abs(confirming_close - reference_high) <= _TOL:
        return "EXACT_BOUNDARY"
    if reference_low < confirming_close < reference_high:
        return "INSIDE"
    return "OUTSIDE"


def reference_open_ts_for(current_open_ts: datetime) -> datetime:
    """05:00 NY, the SAME NY calendar day as `current_open_ts`
    (`causal_intrabar.REFERENCE_IS_PREVIOUS_DAY["9am"] is False`)."""
    day = current_open_ts.replace(tzinfo=_UTC).astimezone(_NY).date()
    return ci.ny_anchored_open_utc(day, 5)


@dataclass(frozen=True)
class SignalClassification:
    stable_id: str
    symbol: str
    direction: str
    current_open_ts: datetime
    order_placed_ts: datetime
    h4_close_available_ts: datetime
    cohort: str  # "primary" / "boundary" / "after_13_anomaly"
    confirming_close: float | None
    reference_low: float | None
    reference_high: float | None
    close_position: str  # INSIDE / OUTSIDE / EXACT_BOUNDARY / MISSING_OR_INCOMPLETE


def classify_signal(symbol: str, record, stable_id: str, m15_timestamps, m15_candles) -> SignalClassification:
    current_open_ts = _window_open_ts_from_stable_id(stable_id)
    h4_close_available_ts = current_open_ts + ci.H4_DURATION
    order_placed_ts = record.order_placed_ts

    if order_placed_ts < h4_close_available_ts:
        cohort = "primary"
    elif order_placed_ts == h4_close_available_ts:
        cohort = "boundary"
    else:
        cohort = "after_13_anomaly"

    reference = ci.complete_feeder_candle_ny(
        m15_timestamps, m15_candles, reference_open_ts_for(current_open_ts),
    )
    confirming_close = m15_candles[record.confirmation_index].close

    if reference is None:
        close_position, ref_low, ref_high = "MISSING_OR_INCOMPLETE", None, None
    else:
        ref_low, ref_high = reference.low, reference.high
        close_position = classify_confirming_close(confirming_close, ref_low, ref_high)

    return SignalClassification(
        stable_id=stable_id, symbol=symbol, direction=record.direction,
        current_open_ts=current_open_ts, order_placed_ts=order_placed_ts,
        h4_close_available_ts=h4_close_available_ts, cohort=cohort,
        confirming_close=confirming_close, reference_low=ref_low, reference_high=ref_high,
        close_position=close_position,
    )


def dedup_key_for(record, m15_candles) -> tuple:
    """Same key `backtest.population._dedup` groups candidates by
    (`anchor_index`, `direction`, `entry_price`, `entry_type`) -- computed
    here via the public `backtest.levels.entry_price`, without touching
    `_dedup`/`_population_cuts` directly, since every D3/C2 confirmed
    signal is known to reach dedup unfiltered (see `docs/01-protocol.md`,
    "Dedup-interaction check")."""
    signal = record.aligned.ltf_signal
    anchor = m15_candles[signal.anchor_index]
    ep = _entry_price(anchor, signal.direction, signal.entry_type)
    return (signal.anchor_index, signal.direction, ep, signal.entry_type)


def dedup_interaction_check(confirmed: list[tuple], classifications: dict[str, SignalClassification], m15_candles) -> dict:
    """For every dedup-key collision group (>=2 confirmed signals sharing
    one key) among ALL confirmed signals (Arm A's own input), compares the
    lowest-`origin_index` winner against the winner among only the
    Arm-B-accepted (`close_position == "INSIDE"`) members of that same
    group -- quantifying whether removing signals before dedup ever
    changes which signal becomes eligible."""
    by_key: dict[tuple, list[tuple[int, str, str]]] = defaultdict(list)
    for record, sid in confirmed:
        signal = record.aligned.ltf_signal
        by_key[dedup_key_for(record, m15_candles)].append((signal.origin_index, signal.signal_id, sid))

    n_groups = n_agree = n_different_winner = n_group_disappeared = 0
    examples = []
    for key, members in by_key.items():
        if len(members) < 2:
            continue
        n_groups += 1
        winner_a = min(members, key=lambda m: m[0])
        members_b = [m for m in members if classifications[m[2]].close_position == "INSIDE"]
        if not members_b:
            n_group_disappeared += 1
            continue
        winner_b = min(members_b, key=lambda m: m[0])
        if winner_b[1] == winner_a[1]:
            n_agree += 1
        else:
            n_different_winner += 1
            examples.append({
                "dedup_key": key, "winner_a_stable_id": winner_a[2], "winner_b_stable_id": winner_b[2],
            })
    return {
        "n_groups_with_collision": n_groups, "n_agree": n_agree,
        "n_different_winner": n_different_winner, "n_group_disappeared": n_group_disappeared,
        "examples": examples,
    }


def run_arm(aligned_signals, m15, config, swings, order_placed_by_sig, confirmation_idx_by_sig, m15_timestamps):
    population = build_stage6_population(aligned_signals, m15, config, swings=swings)
    filled, never_filled, skipped = ci.fill_pass_c(
        population.candidates, m15.candles, m15_timestamps, config.backtest.max_fill_wait,
        order_placed_by_sig, confirmation_idx_by_sig,
    )
    trades = _resolve_exits(
        filled, m15.candles, config.backtest.trading_cost_price, config.backtest.partial_fraction,
        breakeven_after_partial=config.backtest.breakeven_after_partial,
    )
    return population, filled, trades


def _outcome_dict(sid: str, candidate_sids: set, filled_sids: set, trades_by_sid: dict) -> dict:
    trade = trades_by_sid.get(sid)
    return {
        "candidate": sid in candidate_sids, "filled": sid in filled_sids,
        "outcome": trade.outcome if trade else None,
        "r_multiple": trade.r_multiple if trade else None,
    }


def run_symbol(symbol: str, start_date=START_DATE, end_date=None) -> dict:
    h4, m15, daily = _load_symbol_data(symbol)
    config = DetectorConfig(backtest=SYMBOL_CONFIG[symbol])
    m15_timestamps = [c.timestamp for c in m15.candles]
    swings = detect_swings(m15, config.swing)
    key_levels = build_key_levels(h4, daily, config.fvg)

    records_with_ids, counters = run_d_c2(
        symbol, h4, m15, daily, config, m15_timestamps, None, None, key_levels,
        "new", "new", ARM_NAME, start_date=start_date, end_date=end_date,
    )
    confirmed = [(r, sid) for r, sid in records_with_ids if r.model_name == "9am" and r.aligned is not None]

    classifications = {
        sid: classify_signal(symbol, r, sid, m15_timestamps, m15.candles) for r, sid in confirmed
    }
    signal_id_by_sid = {sid: r.aligned.ltf_signal.signal_id for r, sid in confirmed}
    stable_by_sig = {sig_id: sid for sid, sig_id in signal_id_by_sid.items()}
    order_placed_by_sig = {signal_id_by_sid[sid]: classifications[sid].order_placed_ts for sid in classifications}
    confirmation_idx_by_sig = {r.aligned.ltf_signal.signal_id: r.confirmation_index for r, sid in confirmed}

    aligned_signals_a = [r.aligned for r, _sid in confirmed]
    aligned_signals_b = [r.aligned for r, sid in confirmed if classifications[sid].close_position == "INSIDE"]

    pop_a, filled_a, trades_a = run_arm(
        aligned_signals_a, m15, config, swings, order_placed_by_sig, confirmation_idx_by_sig, m15_timestamps,
    )
    pop_b, filled_b, trades_b = run_arm(
        aligned_signals_b, m15, config, swings, order_placed_by_sig, confirmation_idx_by_sig, m15_timestamps,
    )

    candidate_sids_a = {stable_by_sig[c.signal_id] for c in pop_a.candidates}
    candidate_sids_b = {stable_by_sig[c.signal_id] for c in pop_b.candidates}
    filled_sids_a = {stable_by_sig[c.signal_id] for c, _fill_idx in filled_a}
    filled_sids_b = {stable_by_sig[c.signal_id] for c, _fill_idx in filled_b}
    trades_a_by_sid = {stable_by_sig[t.signal_id]: t for t in trades_a}
    trades_b_by_sid = {stable_by_sig[t.signal_id]: t for t in trades_b}

    dedup_check = dedup_interaction_check(confirmed, classifications, m15.candles)

    signals = {}
    for sid, cls in classifications.items():
        signals[sid] = {
            "direction": cls.direction,
            "current_open_ts": cls.current_open_ts,
            "order_placed_ts": cls.order_placed_ts,
            "h4_close_available_ts": cls.h4_close_available_ts,
            "cohort": cls.cohort,
            "close_position": cls.close_position,
            "confirming_close": cls.confirming_close,
            "reference_low": cls.reference_low,
            "reference_high": cls.reference_high,
            "signal_id": signal_id_by_sid[sid],
            "arm_a": _outcome_dict(sid, candidate_sids_a, filled_sids_a, trades_a_by_sid),
            "arm_b": _outcome_dict(sid, candidate_sids_b, filled_sids_b, trades_b_by_sid),
        }

    return {
        "symbol": symbol,
        "n_confirmed": len(confirmed),
        "signals": signals,
        "dedup_check": dedup_check,
        "counters": {model_name: c.to_dict() for model_name, c in counters.items()},
    }
