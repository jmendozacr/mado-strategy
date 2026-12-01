# Protocol — Directional H4 Sweep, No Key Level, 09:00 NY Session

**Dated and fixed before any real-data outcome is computed.** New, isolated lab on
`research/loss-pattern-discovery`. Kept read-only with respect to every other lab in this
repository: `detector/`, `audit/2026-11-17-causal-lookahead-audit/`,
`research/raza-h4-fvg-9am-variant/`, `research/raza-9am-intrabar-model1/`,
`research/raza-crt-candle2-9am/`, `research/loss-pattern-discovery/` (the phase-1..11 work) are
all read from, never written to.

## Research question (user's request, verbatim — L1)

> use the last observable daily CRT for direction, wait for the 09:00 New York H4 candle to sweep
> the relevant edge of the 05:00 H4 candle, then look for the existing Model-1 confirmation on M15
> during that same 09:00–13:00 window. Remove the requirement for a nearby higher-timeframe key
> level.

## Amendment (user's request, verbatim — L2)

> Josué wants to know whether a valid 2D or 3D CRT can supply direction for the 09:00 setup on
> sessions where 1D has no active CRT... Run two paired versions of the no-key-level strategy on
> the same instrument-sessions. Version A uses 1D bias only. Version B preserves every directional
> 1D decision and consults 2D and 3D only when 1D is neutral.

## What already exists, and what differs (required reconciliation before any code is written)

Three prior labs on this same branch implement adjacent pieces. None is a valid like-for-like
comparator for the key-level question, for the reason stated under each:

1. **`research/raza-h4-fvg-9am-variant`** (`raza_h4fvg/`) — closest prior art. Its daily-bias
   function (`daily_bias.daily_bias_for_session`) is the function this protocol reuses verbatim
   for Step 1 (see below). Its H4 step (`h4_setup.h4_decision`) **requires the 09:00-13:00 H4
   candle to be fully CLOSED and closed back INSIDE the reference range** before anything is
   evaluated (`close_position == "INSIDE"`), and additionally gates on a known FVG. Its M15
   confirmation window is **13:00-15:00 NY**, not 09:00-13:00. Both differences are sequence
   differences, not just the key-level gate — confirmed by reading `h4_setup.py:57-103` and
   `m15_entry.py:45-51` directly.
2. **The published 9AM D3/C2 baseline** (`research/raza-crt-candle2-9am`, counts
   3,311/1,806/1,427/1,424/3 confirmed/candidates/filled/closed/open) and
   **`detector/causal/htf_trigger.py::find_turtle_soup_triggers`** — direction comes from which
   side of the H4 candle pair got swept (sweep geometry itself), not from an independently
   computed daily bias; and the trigger condition itself requires the H4 candle's own `close` to
   be known (`candle.close <= prev.high` / `candle.close >= prev.low`), i.e. a **completed H4
   candle**, same sequence difference as (1). Its confirmation window (`MODEL_9AM`) is
   09:00-10:30 NY, not 09:00-13:00.
3. **Conclusion (per the user's own pre-registered branching rule)**: no existing artifact runs
   the requested sequence (intrabar sweep observed before the H4 candle closes, confirmation
   window extending to 13:00) with a key-level gate otherwise held constant. **This protocol
   therefore does not attempt an Arm-A/Arm-B key-level paired comparison.** It runs the requested
   no-key-level strategy standalone (S1-S9 below) and reports the D3/C2 and `raza_h4fvg` numbers
   only as descriptive reconciliation references, never as a causal control for the key-level
   effect — the incremental effect of removing the key-level requirement is **not identified** by
   this experiment, because no held-constant comparator exists. This is stated once here and
   repeated in the conclusion; no later section revisits it as if it were still open.

The 2D/3D bias question (amendment) is a **different** comparison: Version A and Version B below
share the identical H4-sweep/M15-confirmation/execution pipeline and differ only in which function
supplies the direction. That comparison **is** validly paired (S10-S14).

## Reused, unmodified (never reimplemented — cited by exact symbol)

- `raza_h4fvg.daily_bias.daily_bias_for_session` — Step 1 (1D bias only; see S1 for the
  persistence caveat).
- `raza_h4fvg.trading_calendar.is_scheduled_9am_session` / `previous_trading_day` /
  `daily_candle_close_dates` — session scheduling and trading-day stepping (the corrected
  calendar; Amendment-1-fixed, `495c2a8`).
- `raza_h4fvg.candles.complete_candle_with_close` / `classify_sweep_and_close` — building the
  05:00-09:00 H4 reference candle and (for the descriptive label only) the 09:00-13:00 candle's
  own close-position/sweep-side.
- `audit/2026-11-17-causal-lookahead-audit/causal_intrabar.ny_anchored_open_utc` — NY-anchored UTC
  instants.
- `detector/primitives/crt_range.first_breach_index` — the intrabar wick-breach primitive (one
  side only, per call).
- `detector/causal/htf_trigger.confirm_in_ltf_window` — the existing Model-1
  anchor/confirm/retest/retry machinery, reused by handing it a hand-built `CRTRange` (same
  technique `find_turtle_soup_triggers` and `find_1am_9am_aligned_signals` already use to reuse
  this function without reimplementing it).
- `raza_h4fvg.candidate_and_fill.resolve_candidate` — entry price/type, stop, target (opposite
  reference edge), RR floor (2.0, per-symbol `SYMBOL_CONFIG`), fill search, exit resolution,
  trading cost — reused verbatim, unmodified, for every arm and version in this lab.
- `detector.experimental.htf_trigger_1am_9am_backtest.SYMBOL_CONFIG` — per-symbol calibrated
  `BacktestConfig` (EURUSD/USDCAD/AUDUSD; `min_risk_reward=2.0` uniformly, per-symbol cost/
  min-stop-distance; `kill_zone_gated` irrelevant here since this lab evaluates one session at a
  time via `resolve_candidate`, never through `backtest.population.build_stage6_population`,
  exactly like `raza_h4fvg.orchestrate` already does).

## S1 — Daily CRT bias (1D), at 09:00 NY

Reuse `daily_bias_for_session` verbatim. **Explicit caveat, verified by reading the function, not
assumed**: this rule is a *rolling adjacent-pair* check — every session compares only the single
most-recently-completed daily candle (`C_today`, 17:00 NY close) against the single candle before
it (`C_yesterday`). It is **not** a persistent CRT that stays open across many days until actually
swept (`detect_crt_ranges`'s `max_lookback` model) — a day that resolves `NO_SWEEP`/`BOTH`/
`OUTSIDE`/`EXACT_BOUNDARY` produces no bias for *that* session, and the NEXT session's check slides
the window forward one candle (re-pairs against a new "yesterday"), it does not keep watching the
original unswept range. This matters for the amendment (S10): "1D has no active CRT" in this
protocol means exactly "`daily_bias_for_session` returned `bias=None` for that session" — stated
this way because that is the only sense in which this codebase's "1D CRT" concept is operationally
defined today, not because it models multi-day persistence.

- **Bullish**: yesterday's `LOW_ONLY` swept by today + today closes `INSIDE` yesterday's range.
- **Bearish**: yesterday's `HIGH_ONLY` swept by today + today closes `INSIDE`.
- **No bias** (`reason` distinguishes these, never collapsed): `NO_SWEEP`, `DOUBLE_SWEEP`,
  `NOT_INSIDE` (close outside or on the exact boundary) — these are genuine "no bias" readings,
  evaluable sessions with a determinate daily-candle pair, just not directional.
- **Missing data** (`reason="MISSING_DATA"`): either daily candle could not be reconstructed from
  the M15 series at full completeness (96/96 bars) — reported as its own funnel stage, never
  folded into "no bias."
- **No FVG/key-level dependency**: confirmed — `daily_bias.py` imports only
  `trading_calendar`/`candles`/`causal_intrabar`, nothing from `core.key_level`/`primitives.fvg`.

## S2 — Reference range: the 05:00-09:00 H4 candle

`complete_candle_with_close(m15_timestamps, m15_candles, current_open_ts - 4h, 4h, 16)`. Missing
(incomplete M15 coverage) → `MISSING_DATA`, reported separately from "no sweep observed." The
05:00 range edge is the only structural anchor this protocol uses for the sweep check — no FVG, old
high/low, rejection block, order block, breaker block, or any other separately marked zone is
computed or consulted anywhere in this pipeline.

## S3 — Directional H4 sweep ("directional H4 sweep" / "intrabar CRT candidate")

Only entered when S1 resolved a bias (bullish or bearish). With bullish bias: scan M15 candles
with `09:00 <= open_ts_ny < 13:00` (same exclusive-end window convention as every existing
`FeederModel`/`ltf_window_indices` window in this codebase) for the first candle whose `low <
reference.low` (strict; an exact touch, `low == reference.low`, is **not** a sweep — same
convention as `first_breach_index`'s plain `<`/`>`, no additional tolerance layered on since
`first_breach_index` itself defines this project's sweep-primitive contract). With bearish bias:
first candle whose `high > reference.high`. **Only the bias-aligned side is ever checked** — the
opposite side is never inspected for a sweep, so "double sweep" (both sides breached) cannot occur
as a gate in this design; it is recorded descriptively only (S8).

No breach found before the window ends (13:00) → `NO_SWEEP_BY_1300` — a bias-qualifying,
data-complete session that produces no candidate, distinct from `NO_DAILY_BIAS` and
`MISSING_DATA`.

## S4 — M15 Model-1 confirmation, 09:00-13:00 NY

Mechanism: hand-build a `CRTRange(model="2-candle", high=reference.high, low=reference.low,
start_index=window_start_idx-1, end_index=window_end_idx, resolution="false_break",
resolved_at_index=window_end_idx)` and call `causal.htf_trigger.confirm_in_ltf_window(m15_candles,
[crt_range], window, direction, model1_config)` **unmodified**. This reuses, byte-for-byte, the
same anchor-detection (`first_breach_index` against the hand-built range), truncation-to-window,
and `_track_anchor` engulf/retest/retry-on-invalidation logic every other recipe in this codebase
already relies on — no new Model-1 logic is written.

- **Same-bar sweep + confirmation**: structurally impossible by construction. `confirm_in_ltf_window`
  always starts its confirmation scan at `anchor_index + 1` (verified by reading `_track_anchor`'s
  call site) — the sweep bar itself is never also eligible as the confirming bar. No "OHLC cannot
  establish event order" case exists for this reason: sweep and confirmation are always two
  *different*, sequential M15 candles, never requiring intra-bar ordering.
- **Equal highs/lows**: an exact touch of `reference.low`/`reference.high` is not a sweep (S3);
  once a genuine (strict) sweep anchor is found, Model-1's own engulf/retest geometry (unmodified)
  governs everything downstream — no new equal-high/low rule is introduced here.
- **Double sweep**: moot by construction (S3) — only the bias-aligned side is ever checked, so
  this pipeline never has to arbitrate two triggers from one candle. The OTHER side's status is
  recorded descriptively (S8) but never consulted by the entry logic.
- **Confirmations exactly at the window boundary**: the window's last candle opens at 12:45 NY
  and closes at 13:00 NY. A confirmation whose `confirmation_index` is that last candle is tagged
  `confirmed_at_1300_boundary=True` and reported as its own line in the funnel, per the user's
  explicit request to report this case separately — it is not excluded, just distinguished.
- `_track_anchor` returning `PENDING`/`None`/exhausting the window with no confirmation →
  `EXPIRED`.

## S5 — The "completed H4 CRT" label (descriptive only, never gating)

After 13:00, independently compute `classify_sweep_and_close(reference.high, reference.low,
current.high, current.low, current.close)` on the full 09:00-13:00 H4 candle (Raza's own
convention). This produces a `close_position`/`sweep_side` pair, reported alongside every session
record as `completed_h4_crt_label`, purely descriptive. **It is never used to admit, reject, or
reorder any candidate** — S3/S4 already decided, using only information available strictly before
13:00 (and, for most of the window, strictly before the H4 candle's own close), whether a
candidate exists. This directly satisfies the user's instruction that Raza's completed-H4-CRT
close-back-inside reading may be labelled after the fact but never used to select an earlier
order. Likewise, no separate requirement is added for the *confirming M15 bar itself* to close
inside the 05:00 range — Model-1's own geometry (reused unmodified) is the only closing-price rule
applied to that bar.

## S6 — Entry, stop, target, RR floor, fill, exit, cost (all unmodified)

`raza_h4fvg.candidate_and_fill.resolve_candidate(signal, m15_series, config, swings, indices,
reference.high, reference.low, current_open_ts, m15_timestamps)`, called exactly as `raza_h4fvg`
calls it — same target construction (reference candle's opposite edge), same RR floor (2.0),
same fill search (`two_heap_sweep`/`_fill_sides`, truncated strictly before 15:00 NY — this lab
keeps the existing fill-cutoff convention unchanged, not a new rule invented here), same exit
resolution (`_resolve_exits`, full series, no cutoff), same per-symbol cost
(`config.backtest.trading_cost_price`). One filled trade per instrument per session, satisfied by
construction (fixed direction, single anchor-chain search, single window).

## S7 — Outcome taxonomy (pre-registered, mutually exclusive, applied in this order)

`MISSING_DATA` (S1 or S2 data incomplete) → `NO_DAILY_BIAS` (S1 resolved, no direction) →
`NO_SWEEP_BY_1300` (S3 never breaches) → `EXPIRED` (S4 never confirms, or confirms but see below) →
for every CONFIRMED anchor: `RR_FLOOR_REJECTED` / `UNFILLED_ORDER` / `ENTERED` (S6's own
taxonomy, unmodified). `confirmed_at_1300_boundary` and `completed_h4_crt_label` are reported as
orthogonal tags on top of this taxonomy, never as separate branches of it.

## S8 — What is measured, standalone (S1-S7's result)

Full funnel (scheduled sessions → evaluable → daily bias → directional sweep → M15 confirmation →
RR-qualified → filled → closed), by instrument and by year, open trades reported separately. Net
R per evaluable instrument-session (0 for every non-`ENTERED` outcome, as the user specifies for
the *paired* metric in S13 — reported here too, standalone, for comparability). Fill count, net R,
mean R per closed trade, win rate, drawdown under the existing portfolio convention
(`raza_h4fvg_stats.report`'s own aggregation, reused for consistency, not reinvented). D3/C2 and
`raza_h4fvg` totals are quoted as reconciliation references only (S-intro item 3) — no incremental
attribution is computed against them.

## S9 — Pre-declared stop condition

If the qualifying-candidate count, pooled across EURUSD/USDCAD/AUDUSD, is too small for the
`ENTERED` subgroup's own R statistics to be meaningful, the report states that directly (same
discipline as `raza_h4fvg`'s own pre-declared stop condition), rather than asserting a conclusion
from an underpowered sample.

---

# Amendment — 2D/3D CRT bias fallback (user's request, verbatim quoted above as L2)

## S10 — Fixed candle construction (frozen before any outcome is inspected)

**Grouping anchor**: a FIXED, non-adaptive trading-day index. Build the complete, ordered list of
NY trading days covered by a symbol's daily-candle series (17:00 NY close convention, S1), indexed
`0, 1, 2, ...` from the first trading day in that symbol's own available history (this symbol's
own data start, not a cross-symbol or calendar-date anchor). **2D candles** = consecutive
non-overlapping pairs of trading days by this index (`(0,1), (2,3), (4,5), ...`); **3D candles** =
consecutive non-overlapping triples (`(0,1,2), (3,4,5), ...`). This anchor is fixed once, from the
symbol's own first available trading day, and never re-derived or shifted based on the session
being evaluated — the same global grouping applies to every session in that symbol's history.
A 2D/3D group's own high/low/close is `max(highs)`/`min(lows)`/`last candle's close` over its
member daily candles, built the same way `complete_candle_with_close` builds any other span, just
over whole daily candles instead of M15 bars.

**Verification against an external charting convention**: none is available to this session (no
reference chart or export was supplied) — **this result is therefore labelled specific to this
declared fixed-trading-day-index construction**, per the user's own instruction, and is not a
claim about how any particular charting platform would group 2D/3D candles.

**First-observability rule**: a 2D/3D candle becomes observable at 09:00 NY on the session date
only once its OWN close (the 17:00-NY close of its last member trading day) is strictly before
that 09:00 instant — same "strictly completed, no look-ahead" rule S1 already applies to 1D.

**Weekends/missing sessions**: the trading-day index is built only over `is_scheduled_9am_session`
days (Monday-Friday, S1's own corrected calendar) — a weekend is never a member of any group, and
a data gap on a scheduled weekday makes that day's own daily candle `MISSING_DATA` (S1's existing
category), which in turn makes any 2D/3D group containing it `MISSING_DATA` too (a group needs
every member candle complete to compute a high/low/close).

**Activation/persistence/invalidation — identical logic across all three timeframes**: 2D and 3D
bias is computed with the EXACT SAME rule as S1 (`classify_sweep_and_close` of the current group
against the immediately preceding group of the same timeframe, `INSIDE` close + single-sided
sweep required), applied to 2D-grouped and 3D-grouped candles respectively instead of daily
candles — never a different persistence model per timeframe. This is a direct, mechanical
generalization of `daily_bias_for_session`'s own rule (not a new rule invented for the amendment).

## S11 — Version A (control): 1D bias only

Identical to S1. A `NO_DAILY_BIAS`/`MISSING_DATA` session is **not** evaluable under Version A —
same funnel as the standalone run (S7-S8).

## S12 — Version B: 1D, then 2D/3D fallback only when 1D is neutral

- 1D resolves bullish/bearish → use it. (2D/3D are not even computed for this session under
  Version B — this guarantees, by construction, that every session where 1D is directional
  produces an IDENTICAL signal/order/outcome under both versions; S14 verifies this as a
  precondition, not just an expectation.)
- 1D resolves `MISSING_DATA` → session stays `MISSING_DATA` under Version B too (never silently
  promoted to a 2D/3D attempt — missing 1D data usually means missing M15 coverage, which 2D/3D
  construction depends on identically).
- 1D resolves `NO_DAILY_BIAS` (a genuine neutral reading, not missing data) → compute 2D and 3D
  bias for that session:
  - Only 2D resolves → use 2D's direction.
  - Only 3D resolves → use 3D's direction.
  - Both resolve, same direction → use that direction (tag `source="2d_3d_agreement"`).
  - Both resolve, opposite directions → **conflict**, session recorded as
    `HTF_BIAS_CONFLICT`, not traded under Version B.
  - Neither resolves → session stays `NO_DAILY_BIAS` under Version B (no bias from any timeframe).
- **Disagreement with an ACTIVE 1D bias is never computed or acted on here** — per the user's
  explicit instruction, whether a higher timeframe should override an active 1D signal is a
  separate question, out of scope for this amendment. (1D-directional sessions never reach the
  2D/3D check at all, by the first bullet — there is structurally no case in Version B where a
  2D/3D reading is computed alongside an active 1D bias, so nothing here could even attempt an
  override.)

## S13 — Primary comparison metric

Version B minus Version A, net R per common evaluable instrument-session — "common evaluable"
meaning every instrument-session where EITHER version produces a non-missing-data bias read (so
the denominator includes sessions newly admitted by Version B). Zero realized R assigned to any
evaluable session with no `ENTERED` trade under that version (S8's convention, shared with the
standalone metric). An `ENTERED` trade still open at the end of the available data contributes its
running (unrealized) R to this metric but is additionally reported in its own open-trades line,
never silently dropped and never miscounted as closed.

## S14 — Verification and breakdown

Before computing any comparative statistic: assert, over every session where Version A is
directional, that Version A and Version B produce byte-identical signal/order/outcome records
(this follows from S12's construction but is checked, not assumed). Report the additional sessions
Version B admits (1D-neutral, 2D/3D-resolved), split into `2d_only` / `3d_only` / `2d_3d_agreement`,
each with its own path from sweep → confirmation → fill (same funnel shape as S8). Report
`HTF_BIAS_CONFLICT` and `MISSING_DATA` counts separately, by instrument and year. A paired
uncertainty interval for B-minus-A (S13) is computed by a block/circular bootstrap over
calendar dates (resampling whole dates, not individual instrument-sessions, to preserve
cross-instrument date dependence — the same three instruments can all react to the same calendar
day's news), reporting the added trades' own contribution to total R separately from the
retained-trades' contribution.
