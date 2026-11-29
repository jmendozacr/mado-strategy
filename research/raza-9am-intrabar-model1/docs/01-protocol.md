# Protocol — Confirming-Bar Close-Inside-Reference Gate, 9AM D3/C2 Intrabar Model-1

**Dated and fixed before any subgroup outcome (R, win/loss) is inspected.** Restates the user's own
trading question and brief as exact, reproducible rules, resolving every ambiguity as a stated
research convention.

## Research question

The completed 05:00-09:00 New York H4 candle establishes the reference high/low. During the
09:00-13:00 NY H4 candle, price sweeps a reference extreme and subsequently confirms Mado Model-1
on M15. **Does requiring the CONFIRMING M15 candle itself to close back inside the 05:00-09:00
reference range improve net R per original opportunity?**

## Control and reuse (read-only, byte-for-byte unmodified)

The original 9AM D3/C2 intrabar strategy is the control (Arm A) and the SOURCE of every signal
either arm ever considers:

- `audit/2026-11-17-causal-lookahead-audit/run_d1_d2_d3.py::run_d_c2`, called with
  `anchor_source="new"`, `windows_9am="new"`, `arm_name="d3_c2"` -- the same pinning Phase 8-10 and
  `research/raza-crt-candle2-9am` both already verified. This produces the NY-anchored feeder grid's
  credited triggers, confirmed/unconfirmed, each with its own `stable_id`
  (`f"{symbol}|d3_c2|9am|{current_open_ts.isoformat()}|{direction}"`,
  `run_c1_c2.stable_trigger_id`, reused unmodified).
- `causal_anchor_v2.activation_window_open_ts`/`close_ts` (11:00 NY activation deadline) and
  `new_9am_window_fns` (Model-1 search window `[true 09:00 NY, true 13:00 NY]`) -- both reused
  unmodified, both already caller-injected into `run_d_c2` exactly as the published baseline uses
  them. No activation or confirmation window is changed by this experiment.
- `detector/backtest/population.py::build_stage6_population` (RR floor `>= 2.0`, dedup, kill-zone
  gate -- `kill_zone_gated=False` for all three symbols per `SYMBOL_CONFIG`), `causal_intrabar.
  fill_pass_c` (fill eligibility floored strictly after `confirmation_index`), `detector/backtest/
  simulate.py::_resolve_exits` (SL/TP/cost/partial resolution) -- the SAME three function calls,
  in the SAME order, Phase 8-10 and `raza-crt-candle2-9am` both already verified equivalent to the
  real pipeline.
- Costs/RR/sizing: `SYMBOL_CONFIG` (`detector/experimental/htf_trigger_1am_9am_backtest.py`) --
  `min_risk_reward=2.0`, `min_stop_distance_price=0.0006`, `breakeven_after_partial=True`,
  `max_fill_wait=20`, `partial_fraction=0.5`, per-symbol `trading_cost_price`. Unchanged.
- Data: `run_c1_c2.load_symbol_data(symbol)` (the pipeline's own canonical loader), EURUSD/USDCAD/
  AUDUSD, 2015-01-01+ (`START_DATE`, the standing scope decision every prior unit in this lab uses).

**Explicitly out of scope, per the brief**: `research/raza-h4-fvg-9am-variant/`'s daily-bias filter,
mandatory H4 FVG requirement, and post-13:00 entry window belong to a different strategy and are
never used by either arm here. No RR/SL/TP/cost change. No 1AM model. No wider confirmation window.

## Population and unit of observation

**One confirmed signal (`stable_id`) = one unit of observation.** The population is every 9AM D3/C2
credited trigger whose `record.aligned is not None` (i.e. Model-1 actually confirmed) --
**target: 3,311 confirmed signals pooled** (reconciled against the published baseline before any
outcome below is trusted; see "Reconciliation requirement"). Both arms are evaluated on the SAME
3,311-signal population; a trigger that never confirmed is not part of either arm's denominator
(it never reached the decision this protocol studies).

## The confirming bar and its close (causally available at confirmation, by construction)

`record.confirmation_index` names the M15 bar whose own close completed Model-1's retest sequence
(`entries.model1._track_anchor`'s `_closes_beyond_open` check) -- this is the SAME bar
`model1_available_ts`/`order_placed_ts` are timestamped from (`available_at(candle, 15min)`), and
it is NEVER the anchor bar or the retest-touch bar (those precede it; `fill_pass_c`'s own assertion
guarantees the first-fillable bar is strictly AFTER it, so it is never the fill bar either).
**"The confirming M15 bar's own close" = `m15.candles[record.confirmation_index].close`.** This
value is already fully known at the exact instant Model-1 confirms -- no look-ahead, for ANY
confirmation time, unlike the current (09:00-13:00) H4 candle's OWN final close (only knowable at
13:00 NY, which is why `raza-crt-candle2-9am/docs/05-07` restricted an analogous gate to the narrow
cohort where confirmation happens to resolve exactly at 13:00 -- see "Relationship to the
thirteen-oclock cohort" below).

## The reference candle

The completed 05:00-09:00 NY H4 candle, reconstructed via `causal_intrabar.complete_feeder_candle_ny`
(reused unmodified) at `ny_anchored_open_utc(current_open_ts's own NY day, 5)` -- the SAME NY
calendar day as the current candle for the 9AM model (`REFERENCE_IS_PREVIOUS_DAY["9am"] is
False`). Gives `reference.low`/`reference.high`. This candle is fully closed hours before the
earliest possible 09:00 NY activation -- always available, for every signal, with no causality
question.

## Close-position classification (Arm B's gate)

For each confirmed signal, classify the confirming bar's own close against `[reference.low,
reference.high]`, `1e-9` tolerance, symmetric on both bounds -- the SAME convention `raza-crt-
candle2-9am/raza_extract/reference_candle_classification.py::classify_one` already uses for an
analogous close-vs-reference-range check:

- **`INSIDE`**: `reference.low < confirming_close < reference.high`, strictly.
- **`EXACT_BOUNDARY`**: `abs(confirming_close - reference.low) <= 1e-9` or
  `abs(confirming_close - reference.high) <= 1e-9`.
- **`OUTSIDE`**: beyond either bound by more than the tolerance.
- **`MISSING_OR_INCOMPLETE`**: the reference candle's own M15 bucket fails
  `validate_complete_feeder_bucket`'s completeness check -- reported as its own category, excluded
  from the close-position comparison, never silently dropped from the population count. (Expected
  to be rare/zero: the reference candle is always deep in history by the time a 9AM trigger can
  even activate.)

**Arm B accepts a confirmation if and only if `close_position == "INSIDE"`.** `EXACT_BOUNDARY` and
`MISSING_OR_INCOMPLETE` are both REJECTED in B, reported as their own categories, never merged into
`INSIDE` or silently treated as acceptance. **No later bar can rescue a rejected confirmation** --
the gate is evaluated once, at the confirming bar itself, never re-checked against any subsequent
candle. Sweep side (single vs. double) and direction are never filtered on by this gate -- every
signal's own credited direction (already fixed by the real D3/C2 pipeline) is preserved unchanged
in both arms; this experiment adds no new direction rule.

## Primary population vs. the 13:00 boundary cohort

Classify each confirmed signal by its own `order_placed_ts` (== `model1_available_ts`) against
`h4_close_available_ts = current_open_ts + 4h` (13:00 NY in UTC, the instant the current H4 candle's
own close becomes final):

- **Primary population**: `order_placed_ts < h4_close_available_ts`, strictly before 13:00 NY.
- **Boundary cohort**: `order_placed_ts == h4_close_available_ts`, exactly at 13:00 NY (the M15 bar
  opening at 12:45 NY, known at 13:00). Reported separately throughout, never pooled into the
  headline primary-population result.
- `order_placed_ts > h4_close_available_ts` is not expected to occur for the 9AM model (the
  confirmation window itself ends at true 13:00 NY by construction, `new_9am_window_fns`) -- treated
  as a data-integrity check, not a third cohort; any occurrence is reported as an anomaly, not
  silently dropped.

### Relationship to the thirteen-oclock cohort (reconciliation anchor)

For the boundary cohort specifically, the confirming M15 bar IS the current H4 candle's own last
bar (12:45-13:00 NY) -- so "confirming-bar close" (this experiment's gate) and "the current H4
candle's own final close" (`research/raza-crt-candle2-9am/docs/07-08`'s own gate) are the IDENTICAL
price. **The boundary cohort is therefore expected to reconcile exactly against that prior unit's
own published population: 232 confirmed signals pooled (72 EURUSD + 81 USDCAD + 79 AUDUSD), of
which 119 filled under the unmodified control.** This is a reconciliation target, verified in
Section 6 below, before any boundary-cohort outcome from THIS experiment is reported as new.

## Both arms, same denominator, same downstream pipeline

- **Arm A (control)**: `aligned_signals_A` = every confirmed signal's own `AlignedSignal`
  (`record.aligned`), unfiltered.
- **Arm B (variant)**: `aligned_signals_B` = the subset of `aligned_signals_A` whose own confirming
  bar satisfies `close_position == "INSIDE"`.

Both lists are passed through the IDENTICAL `build_stage6_population` -> `fill_pass_c` ->
`_resolve_exits` call sequence, with the SAME config, SAME `order_placed_ts`/`confirmation_index`
maps (keyed by `signal_id`, built once from the full confirmed population, reused for both arms --
never recomputed per arm). **Because Arm B's input is always a strict subset of Arm A's, every
`signal_id` Arm B ever resolves is also present in Arm A's own resolution with the SAME inputs --
"the same confirmed signal IDs in both arms" holds by construction, not by post-hoc matching.**

## Dedup-interaction check (pre-declared, computed before any outcome)

`build_stage6_population`'s own dedup step groups candidates by `(anchor_index, direction,
entry_price, entry_type)` and keeps only the lowest-`origin_index` survivor per group. Because Arm
B removes signals from the input BEFORE this grouping happens, a signal that LOSES a dedup
collision in Arm A (because a lower-`origin_index` sibling wins) could, in principle, WIN that same
collision in Arm B if its sibling was itself rejected by the close gate -- i.e. filtering before
dedup could change which signal becomes eligible, not just remove signals outright. For every 9AM
D3/C2 confirmed signal, `confirmation_type` is always `"purge_engulf"` (never `"fvg_fill"`) and
`retest_index`/`key_level` are always populated (status is always `CONFIRMED`), so every one of the
3,311 confirmed signals reaches the dedup stage directly (`_population_cuts` excludes none of
them) -- the dedup-key tuple is computed for all 3,311 via the public `backtest.levels.entry_price`
function, and the chosen survivor per key is compared between Arm A's full population and Arm B's
filtered population. Reported as counts: groups whose A-winner and B-winner agree, groups where a
DIFFERENT signal wins in B, and groups that disappear entirely in B (every member rejected by the
close gate).

## Primary metric

**Paired net R per original eligible confirmation, variant minus control (B - A), identical
denominator (the full confirmed primary population)**:

- A signal that never becomes a candidate, never fills, or fails Arm B's gate contributes **R = 0**
  to that arm's sum -- never an invented value.
- A signal that fills and CLOSES contributes its own real `r_multiple` from `_resolve_exits`.
- A signal that fills but is STILL OPEN at the data's end is **censored**: excluded from the
  primary net-R sum in BOTH arms, its count reported separately per arm, and any asymmetry (one arm
  censoring a signal the other does not) stated explicitly, never averaged away. **Paired censoring
  rule, stated before computing returns**: a pair contributes to the primary paired-difference
  statistic only when NEITHER arm's own outcome for that signal is an open/censored trade; a signal
  censored in exactly one arm is excluded from the paired sum/CI and reported in its own
  `NEWLY_CENSORED`/`NO_LONGER_CENSORED` decomposition category instead.

Reported alongside, never substituted for the primary metric: total net R per arm, net R per CLOSED
trade, and win rate per arm -- pooled and by instrument.

## Decomposition (pre-declared, computed after the primary metric)

Per confirmed signal, in the primary population (boundary cohort decomposed separately, same
categories): `UNAFFECTED` (both arms reach the identical resolved outcome -- always true when
`close_position == "INSIDE"` and nothing else differs downstream), `BOTH_ZERO` (neither arm ever
executes), `LOSS_AVOIDED` (A closed at a loss; B's gate rejected it or it never filled in B),
`GAIN_FORGONE` (A closed at a win; B's gate rejected it), `NEWLY_CENSORED`/`NO_LONGER_CENSORED` (an
open-trade censoring status differs between arms). Reported as counts and as the sum/mean of the
AFFECTED R values, never folded into the primary mean-R number itself.

## Uncertainty

95% CI on the primary paired difference (B - A, non-censored primary-population pairs only), block
bootstrap, 2,000 resamples, seed `20261129`, reusing `research/loss-pattern-discovery/stats/
bootstrap.py::block_bootstrap_paired_diff_ci` unmodified. **Blocks are whole NY trading dates,
pooled across all three instruments together** (every signal whose own current-candle NY calendar
date matches, regardless of pair, is one block) -- per the brief's own explicit instruction, the
same blocking convention `raza-crt-candle2-9am/docs/07` used for its own analogous 13:00-cohort
comparison (a DIFFERENT blocking unit than that lab's other, per-instrument-week convention,
`stats/bootstrap.py::block_key` -- not used here).

## Reconciliation requirement (verified before Arm B is interpreted)

1. **Population**: the 3,311 confirmed signals (primary + boundary pooled) must reconcile exactly
   against the published 9AM D3/C2 baseline (3,311 confirmed, 1,806 candidates, 1,427 filled, 1,424
   closed, 3 open).
2. **Boundary cohort**: must reconcile exactly against `raza-crt-candle2-9am/docs/07-08`'s own
   232-confirmed/119-filled population (same `stable_id`s, same outcomes).
3. **Ledger join**: every Arm-A EXECUTED signal (primary + boundary) must match the real ledger
   (`audit/2026-11-17-causal-lookahead-audit/trades_d3_c2_2015plus_run2.csv`, filtered
   `model=="9am"`) exactly by `stable_id` -- direction, order-placed time, fill time, entry/stop/
   target, outcome, `r_multiple`. Any discrepancy is investigated and explained before any Arm-B
   number is reported, never silently accepted.

## Chart-example / trace selection (stated before any outcome is inspected)

Two price-and-time traces, EURUSD specifically (longest, most complete history, same convention as
`raza-crt-candle2-9am/docs/01`): the FIRST confirmed signal, chronologically by `activation_instant_
ts`, within (a) accepted by BOTH arms (`close_position == "INSIDE"`) and (b) accepted ONLY by Arm A
(`close_position in {"OUTSIDE", "EXACT_BOUNDARY"}`) -- a rule fixed by chronology and category
membership alone, independent of the signal's own R-outcome or win/loss. Each trace shows: the
05:00-09:00 NY reference range, the credited sweep's own `activation_instant_ts`, the confirming M15
bar's own timestamp and close, and the earliest possible fill (`first_fillable_index`).

## Pre-declared stop condition

If the number of CLOSED trades under either arm, in the primary population, pooled across all
three pairs, is small enough that the bootstrap CI spans a range many times the point estimate's
own magnitude (no fixed numeric threshold -- judged plainly, the same discipline
`raza-crt-candle2-9am/docs/07`'s own analogous unit used), the report states that directly rather
than asserting a direction. Treated as exploratory, not confirmatory: 2015-2026 has been repeatedly
examined by this lab's own prior phases.

## What this experiment does not do

No RR/SL/TP/cost change, no 1AM model, no daily-bias filter, no H4 FVG requirement, no post-13:00
entry window, no detector/scanner change, no adoption recommendation -- all explicitly out of
scope, left for review per this lab's own standing closing instruction.
