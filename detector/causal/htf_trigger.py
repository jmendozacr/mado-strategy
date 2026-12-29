"""HTF-first Turtle Soup + Key Level trigger (odd/tasks/htf-turtle-soup-trigger.md
S1-S10): one per feeder-candle model (1AM, 5AM, 9AM/NY -- S7-S9). The broker's
H4 series is a fixed-UTC grid (00/04/08/12/16/20 UTC) that never literally
opens a candle at any of these models' own NY-local hour -- verified for
each model (not assumed): 9PM/1AM/5AM/9AM NY all fall inside the 00:00/04:00/
08:00/12:00 UTC candles respectively, in BOTH DST states, so each model's
"trigger candle" and "previous candle" are simply array-adjacent
(`htf_candles[i-1]`, `htf_candles[i]`) on the existing grid, rather than
building a new NY-anchored synthetic 4H aggregation.

A genuine same-candle Turtle Soup (wick beyond the previous candle's high/low,
close back inside it) is NOT expressible via `primitives.crt_range`/`_resolve`
-- verified before building: `_resolve`'s `"false_break"` can never fire at
`resolved_offset == 1` (its false_break check only looks at a `poke_side` set
on a PRIOR iteration), so a single candle that both pokes and closes back is
classified `None` (unresolved), not `false_break`. This module checks the
candle pair directly instead, then feeds a hand-built `CRTRange` (bounds =
the previous candle's own high/low) into the existing, UNCHANGED key-level
crediting functions (`_key_level_credit_map`/`_purge_reaction`) so that part
of the logic is reused verbatim, not reimplemented.

S1's "mientras estoy tocando un key level" is part of the trigger condition,
not optional: a candle that Turtle-Soups the previous one but touches no
registered Key Level is not reported as a trigger at all.
"""

from bisect import bisect_left
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from alignment.htf_ltf import AlignedSignal, _key_level_credit_map, _purge_reaction
from core.candle import Candle, OHLCSeries
from core.config import CRTRangeConfig, Model1Config
from core.key_level import KeyLevel
from core.results import DetectionStatus
from entries.model1 import Direction, Model1Signal, _track_anchor
from primitives.crt_range import CRTRange, detect_crt_ranges, first_breach_index

_UTC = ZoneInfo("UTC")
_NY = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class FeederModel:
    """One feeder-candle model's own trigger hour and confirmation window
    (S7-S9) -- both verified per-model against the charters and the actual
    UTC grid, never assumed to generalize from one model to another."""

    name: str
    trigger_utc_hour: int
    window_start_hour_ny: int
    window_duration: timedelta


MODEL_1AM = FeederModel(
    "1am", trigger_utc_hour=4,
    window_start_hour_ny=2, window_duration=timedelta(hours=2),  # S8: charter-8's own beginner-safe 02:00-04:00 window
)
MODEL_5AM = FeederModel(
    "5am", trigger_utc_hour=8,
    window_start_hour_ny=6, window_duration=timedelta(hours=2, minutes=30),  # S9: charter-10's 06:00-07:00 + 07:00-08:30
)
MODEL_9AM = FeederModel(
    "9am", trigger_utc_hour=12,
    window_start_hour_ny=9, window_duration=timedelta(hours=1, minutes=30),  # S4: charter-11's 09:00-10:00 + 09:30-10:30
)


@dataclass(frozen=True)
class HTFTrigger:
    candle_index: int
    direction: Direction
    key_level: KeyLevel
    key_level_reaction: Literal["reject_close_inside", "continuation"]


def find_turtle_soup_triggers(
    htf_candles: tuple[Candle, ...], key_levels: list[KeyLevel], model: FeederModel
) -> list[HTFTrigger]:
    """One entry per qualifying `model.trigger_utc_hour` candle: a same-candle
    Turtle Soup of the immediately preceding candle, AND a credited Key Level
    touch on that same candle (S1, S2). Both directions are checked
    independently (an outside-bar candle that sweeps both sides can produce
    two triggers, mirroring this project's existing outside-bar handling in
    `composite.order_flow`) -- no retry/lookback beyond this one candle pair
    (S3): a candle that merely closes beyond the previous candle's range (a
    continuation, not a rejection) never triggers, and nothing here looks
    further back or forward to compensate.
    """
    triggers: list[HTFTrigger] = []
    for i in range(1, len(htf_candles)):
        candle = htf_candles[i]
        if candle.timestamp.hour != model.trigger_utc_hour or candle.timestamp.minute != 0:
            continue
        prev = htf_candles[i - 1]

        for direction, swept in (
            ("bearish", candle.high > prev.high and candle.close <= prev.high),
            ("bullish", candle.low < prev.low and candle.close >= prev.low),
        ):
            if not swept:
                continue
            crt_range = CRTRange(
                model="2-candle", high=prev.high, low=prev.low,
                start_index=i - 1, end_index=i, resolution="false_break", resolved_at_index=i,
            )
            key_level = _key_level_credit_map(htf_candles, {i: crt_range}, key_levels).get(i)
            if key_level is None:
                continue
            reaction = _purge_reaction(candle, crt_range)
            triggers.append(
                HTFTrigger(candle_index=i, direction=direction, key_level=key_level, key_level_reaction=reaction)
            )
    return triggers


def confirmation_window_utc(trigger_candle: Candle, model: FeederModel) -> tuple[datetime, datetime]:
    """`model`'s own confirmation window, DST-aware, on the trigger candle's
    own NY calendar day -- returned as naive UTC wall-clock timestamps (the
    same convention `Candle.timestamp` already uses throughout this codebase).

    The NY calendar day is read from the candle's MIDPOINT, not its opening
    timestamp -- verified necessary, not a defensive guess: the 1AM model's
    trigger candle opens at 04:00 UTC, which in EST (UTC-5) is 23:00 NY on
    the PREVIOUS calendar day, even though the candle's own span still
    covers the actual 01:00 NY moment on the day this trigger conceptually
    belongs to. The 9AM/5AM models never cross this boundary (their candles
    open comfortably after local midnight in both DST states), but the fix
    is general rather than special-cased per model.
    """
    midpoint = trigger_candle.timestamp + timedelta(hours=2)
    ny_day = midpoint.replace(tzinfo=_UTC).astimezone(_NY).date()
    window_start_ny = datetime(ny_day.year, ny_day.month, ny_day.day, model.window_start_hour_ny, tzinfo=_NY)
    window_end_ny = window_start_ny + model.window_duration
    return (
        window_start_ny.astimezone(_UTC).replace(tzinfo=None),
        window_end_ny.astimezone(_UTC).replace(tzinfo=None),
    )


def ltf_window_indices(
    ltf_candles: tuple[Candle, ...], window_start_utc: datetime, window_end_utc: datetime
) -> tuple[int, int] | None:
    """The `[start, end]` LTF candle index range (inclusive both ends)
    falling inside `[window_start_utc, window_end_utc)`. `None` if no LTF
    candle falls inside the window at all. Requires `ltf_candles` in
    ascending timestamp order."""
    start_index = bisect_left(ltf_candles, window_start_utc, key=lambda candle: candle.timestamp)
    end_index = bisect_left(ltf_candles, window_end_utc, key=lambda candle: candle.timestamp) - 1
    if start_index > end_index:
        return None
    return (start_index, end_index)


def _first_breaches(
    ltf_candles: tuple[Candle, ...], ltf_ranges: list[CRTRange], direction: Direction
) -> list[tuple[int, CRTRange]]:
    """Each range's first breach on `direction`'s purge side, ordered by
    (breach index, range start). A first breach at index `i` depends only on
    candles up to `i`, so looking it up for a window ending at or after `i`
    gives the same answer as scanning history truncated at that window."""
    last_index = len(ltf_candles) - 1
    breaches: list[tuple[int, CRTRange]] = []
    for ltf_range in ltf_ranges:
        resolved_at = min(ltf_range.resolved_at_index, last_index)
        breach_index = (
            first_breach_index(ltf_candles, ltf_range.start_index, resolved_at, high=ltf_range.high)
            if direction == "bearish"
            else first_breach_index(ltf_candles, ltf_range.start_index, resolved_at, low=ltf_range.low)
        )
        if breach_index is not None:
            breaches.append((breach_index, ltf_range))
    breaches.sort(key=lambda pair: (pair[0], pair[1].start_index))
    return breaches


def confirm_in_ltf_window(
    ltf_candles: tuple[Candle, ...],
    ltf_ranges: list[CRTRange],
    window: tuple[int, int],
    direction: Direction,
    config: Model1Config,
) -> Model1Signal | None:
    """S1's "buscamos la confirmación en 15m con lo que tenemos": the
    existing Model-1 anchor/confirm/retest machinery, reused as-is, applied
    only to the earliest LTF anchor (across all `ltf_ranges`) that falls
    inside `window` and matches `direction` -- picking the winner is a
    smaller version of `causal.signals.causal_purge_engulf_signals`'
    R-strict dedup (earliest anchor wins, tie-break lowest `start_index`),
    not a new rule.

    The retry-on-invalidation stepping mirrors `causal.retry_chain.
    chained_purge_engulf_signal`, but its stop condition is different (S3):
    there is no HTF range left to re-check for a `true_break` here -- the
    HTF event already resolved, once, as the trigger itself. Instead, every
    `_track_anchor` call is run against `ltf_candles` TRUNCATED to `window`'s
    own end -- so nothing past the window can ever be seen, confirmed, or
    retried into, by construction (no separate bounds check needed: a chain
    that reaches the window's last candle finds an empty scan range on its
    next retry and naturally returns `None`).
    """
    truncated = ltf_candles[: window[1] + 1]
    breaches = _first_breaches(truncated, ltf_ranges, direction)
    return _confirm_from_breaches(truncated, breaches, window, direction, config)


def _confirm_from_breaches(
    ltf_candles: tuple[Candle, ...],
    breaches: list[tuple[int, CRTRange]],
    window: tuple[int, int],
    direction: Direction,
    config: Model1Config,
) -> Model1Signal | None:
    """`confirm_in_ltf_window` over precomputed `_first_breaches`, so many
    windows can share one scan of the LTF history."""
    start_idx, end_idx = window
    position = bisect_left(breaches, start_idx, key=lambda pair: pair[0])
    if position == len(breaches) or breaches[position][0] > end_idx:
        return None
    current_anchor, winning_range = breaches[position]
    truncated = ltf_candles[: end_idx + 1]
    purge_target = winning_range.high if direction == "bearish" else winning_range.low
    origin_index = winning_range.start_index

    while True:
        result = _track_anchor(truncated, current_anchor, direction, purge_target, "purge_engulf", config, origin_index)
        if result is None or result.status != DetectionStatus.INVALIDATED:
            return result
        current_anchor = result.confirmation_index


def find_1am_9am_aligned_signals(
    htf_candles: tuple[Candle, ...],
    ltf_series: OHLCSeries,
    key_levels: list[KeyLevel],
    crt_config: CRTRangeConfig,
    model1_config: Model1Config,
    models: tuple[FeederModel, ...] = (MODEL_1AM, MODEL_9AM),
) -> list[tuple[AlignedSignal, str]]:
    """odd/tasks/scanner-1am-9am-diversified.md T1: the production home for
    the exact composition this session's scratchpad analysis reconstructed
    ad hoc for the backtest -- `find_turtle_soup_triggers` ->
    `confirmation_window_utc`/`ltf_window_indices` -> `_confirm_from_breaches`
    -> a hand-built `CRTRange` (the same 2-candle range `find_turtle_soup_
    triggers` itself resolved against) wrapped into an `AlignedSignal`, one
    per confirmed trigger. `key_levels` is supplied by the caller (mirrors
    `causal.generate.generate_causal_aligned_signals`'s own division of
    labor: THIS module never builds FVG/Order-Block key levels itself).

    `models` defaults to 1AM+9AM, not all three feeder models -- 5AM was
    tested this session and explicitly declined by the user ("No, no me
    convence"), so it is never silently included by a bare default.

    Returns `(AlignedSignal, model.name)` pairs, not bare `AlignedSignal`s:
    a caller (the live scanner, in particular) needs to know which feeder
    model produced each signal -- `AlignedSignal` itself carries no model
    field, and inventing one there would widen a type every other caller
    of `AlignedSignal` depends on, for a need only this entry point has.
    """
    ltf_ranges = detect_crt_ranges(ltf_series, crt_config)
    breaches: dict[Direction, list[tuple[int, CRTRange]]] = {
        "bullish": _first_breaches(ltf_series.candles, ltf_ranges, "bullish"),
        "bearish": _first_breaches(ltf_series.candles, ltf_ranges, "bearish"),
    }
    results: list[tuple[AlignedSignal, str]] = []
    for model in models:
        for trig in find_turtle_soup_triggers(htf_candles, key_levels, model):
            trigger_candle = htf_candles[trig.candle_index]
            window_start, window_end = confirmation_window_utc(trigger_candle, model)
            window = ltf_window_indices(ltf_series.candles, window_start, window_end)
            if window is None:
                continue
            signal = _confirm_from_breaches(
                ltf_series.candles, breaches[trig.direction], window, trig.direction, model1_config
            )
            if signal is None:
                continue
            prev_candle = htf_candles[trig.candle_index - 1]
            htf_context = CRTRange(
                model="2-candle", high=prev_candle.high, low=prev_candle.low,
                start_index=trig.candle_index - 1, end_index=trig.candle_index,
                resolution="false_break", resolved_at_index=trig.candle_index,
            )
            aligned = AlignedSignal(
                ltf_signal=signal, htf_context=htf_context, aligned="aligned",
                key_level=trig.key_level, key_level_reaction=trig.key_level_reaction,
            )
            results.append((aligned, model.name))
    return results
