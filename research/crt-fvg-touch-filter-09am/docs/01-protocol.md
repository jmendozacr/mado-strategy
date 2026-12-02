# Protocol — FVG Touch Filter on the Persistent 1D CRT Strategy, 09:00 NY Session

**Dated and fixed before any real-data outcome is computed.** New, isolated lab on
`research/loss-pattern-discovery`, starting from the corrected persistent-CRT experiment at
`4ad1530` (`research/crt-persistent-1d-bias-09am/`). That lab's files, `research/crt-sweep-
no-key-level-09am/`, `research/raza-h4-fvg-9am-variant/`, and all production `detector/` code are
read-only here.

## Research question (user's request, verbatim)

> Test the incremental effect of an FVG touch... whether requiring a touch of a premarked daily or
> H4 fair value gap improves the 09:00 strategy when the daily CRT already supplies direction...
> Control: the corrected persistent Arm B from Task 1... Variant: the identical strategy plus one
> requirement. During the 09:00–13:00 New York H4 candle, price must touch a qualifying FVG marked
> by 09:00 before a Model-1 entry can be authorized. A bearish setup looks for a rally into a
> bearish FVG and a sweep of the 05:00 H4 high. A bullish setup mirrors this at a bullish FVG and
> the 05:00 low. The daily CRT must still be live at authorization.

## Control reconciliation

Control = `research/crt-persistent-1d-bias-09am`'s corrected Arm B (`4ad1530`), reused by
**importing** `pcrt.session.evaluate_session_arm_b`, `pcrt.daily_crt_lifecycle`, and
`pcrt.orchestrate`'s per-symbol lifecycle-building code, never copied. Its own published
standalone reference: **299 closed trades, 1 open, net +0.53R closed** (`docs/02-results.md`,
corrected). Before interpreting any Variant number, S6 below reconciles every session identity,
direction, order, outcome, and R against this control, exactly as Task 1 reconciled Arm A against
the no-key-level lab.

## S0 — The existing FVG implementation, cited exactly (no new rule invented)

`detector/primitives/fvg.py::detect_fvgs(series, config)`, reused **verbatim**, on two different
`OHLCSeries` (S1):

- **Three-candle formation** (`_formed_gap`, reads ONLY candles `i` and `i+2`'s high/low — the
  middle candle `i+1` is never inspected): bullish if `candle[i+2].low > candle[i].high` (gap =
  `[candle[i].high, candle[i+2].low]`); bearish if `candle[i+2].high < candle[i].low` (gap =
  `[candle[i+2].high, candle[i].low]`).
- **Minimum size filter**: `(top - bottom) < config.min_size_atr * atr(candles, i+2)` is excluded
  — `FVGConfig.min_size_atr = 0.1` (the project's own default, unchanged here), ATR(14) measured at
  the gap's own completion candle (`i+2`).
- **Zone edges**: exactly `top`/`bottom` as computed above — no buffer, no rounding.
- **`end_index = i + 2`** — the candle that completes the gap. **First observability**: an FVG is
  "known" once `end_index`'s own candle closes — `causal_intrabar.available_at(origin_candle,
  duration) < instant`, the SAME function and convention `raza_h4fvg.h4_setup.known_fvgs_at`
  already uses for H4 FVGs (reused here, never reimplemented, for H4; generalized to the daily
  duration for D1, S1).
- **Prior touches / mitigation / invalidation**: `FVG.fill_status` ("open"/"filled") and
  `fill_index` track whether a LATER candle's wick fully traverses the ENTIRE zone (bullish fills
  when some later `low <= bottom`; bearish when some later `high >= top`) — this is full
  mitigation, not first touch, and **no existing caller gates on it**:
  `raza_h4fvg.h4_setup.known_fvgs_at`'s own docstring states this explicitly ("Fill status is NOT
  checked... this protocol follows that same convention, not a new one"). **This protocol follows
  the same established convention** — `fill_status` is never used to exclude a zone from
  eligibility (S1 states the alternative and why it was not chosen).
- **Multiple eligible zones**: nothing in `detect_fvgs` or `known_fvgs_at` pre-selects a single
  "best" zone — `known_fvgs_at`'s own caller (`h4_decision`) checks membership via `any(...)` over
  every known zone of the matching direction. This protocol uses the exact same pattern (S2):
  touching ANY one of the known, matching-direction zones satisfies the gate — the zone is never
  chosen after seeing which one price reaches, since eligibility is fixed at 09:00, before any
  window bar is read.

## S1 — What Josué could have marked at 09:00 (frozen before outcomes)

**Two timeframes, both reused verbatim via `detect_fvgs`, never a new gap formula per
timeframe:**

- **H4**: the project's own production, UTC-fixed-grid H4 series (`_load_symbol_data`'s own `h4`)
  — the SAME series `raza_h4fvg.orchestrate` already calls `detect_fvgs` on. Verified (not
  assumed) in `causal/htf_trigger.py`'s own docstring: the 00/04/08/12/16/20 UTC grid's candles
  contain the 1AM/5AM/9AM NY hours in both DST states — this is "the project's verified... H4
  anchor," not a new one invented for this lab.
- **D1**: no existing daily FVG precedent exists in this repo (the committed `daily` OHLCSeries is
  UTC-midnight-anchored, documented elsewhere in this research line as wrong for NY-anchored daily
  use). This lab builds a new 17:00-NY-close daily `OHLCSeries` — the SAME construction
  (`complete_candle_with_close`-equivalent, one bucket per scheduled trading day, 96 M15 bars)
  already used throughout this research line for `daily_bias_for_session` and the persistent-CRT
  lifecycle (`nkl.bias_htf`/`pcrt.daily_crt_lifecycle`) — never a different daily-candle rule for
  FVGs than for bias/CRT formation.

**Eligibility, frozen as of 09:00, using only candles completed by then:**

1. A zone is a candidate only if its own `end_index` candle (H4 or D1, as above) closed strictly
   before the session's own 09:00 NY instant (`causal_intrabar.available_at`, S0).
2. Direction must match the session's own daily-CRT bias (bearish CRT -> bearish FVG only; bullish
   -> bullish only) — mirrors the H4-sweep side already being direction-filtered in Arm B.
3. `fill_status` is **not** checked (S0) — an already-fully-filled zone remains eligible. **Stated
   operational choice, not forced agreement with a stricter reading**: the alternative (exclude
   zones already `filled` as of 09:00, using `fill_index`'s own timestamp against the 09:00
   instant, since `fill_status` is a final/global field not time-indexed) would read "a gap that
   already closed is no longer a live imbalance." This protocol follows the EXISTING project
   convention instead (no fill-status gating) for consistency with `h4_setup.known_fvgs_at`'s own
   established precedent on the same kind of zone — not because the stricter reading is wrong.
   Both S0.2's fidelity-check zones remain unfilled as of their own session dates either way (the
   fidelity check does not distinguish these two readings), so this choice does not change S2's
   validation, only real zones encountered elsewhere in the real run that this report will flag if
   it visibly matters.
4. **A zone already containing price at the window's own first M15 bar (09:00) counts as touched
   immediately** — the project's own general overlap convention
   (`core.candle.first_overlap_index`: boundary-inclusive, no freshness requirement) has no
   concept of "must newly enter," and this protocol does not invent one. **Stated operational
   choice**: the alternative (require price to have been OUTSIDE the zone on the bar immediately
   before 09:00, then enter during the window) is a real, different reading Josué could mean; not
   chosen here because no existing convention supports it and the two fidelity-check zones (S2) do
   not distinguish the two readings either (price was not inside either zone at 09:00 on the
   relevant session dates).
5. **An auditable record is kept per zone**: `timeframe` (`"D1"`/`"H4"`), `start_index`/
   `end_index` (into that timeframe's own series), `origin_closed_at` (the instant it became
   known), `top`/`bottom`, `direction` — sufficient to reconstruct exactly which zone(s) a session
   drew from, never a bare boolean.

## S2 — Fidelity checks against Josué's own reviewed replays (completed before design finalized)

Both run against the mechanical rule above, **before** any performance number was computed:

- **EURUSD, daily bullish FVG, 1.10349–1.10803** — `detect_fvgs` on the constructed 17:00-NY daily
  series finds `FVG(start_index=3324, end_index=3326, top=1.10803, bottom=1.10349,
  direction="bullish")`, origin candle closing **2016-03-11 17:00 NY** (22:00 UTC) — known well
  before 09:00 NY on 2016-03-14, the session Josué reviewed. **Exact match** (both edges to 5
  decimal places).
- **EURUSD, H4 bearish FVG, 1.11242–1.11319** — `detect_fvgs` on the production H4 series finds
  `FVG(start_index=26332, end_index=26334, top=1.11319, bottom=1.11242, direction="bearish")`,
  origin candle `2019-08-26 08:00 UTC` (closing 12:00 UTC) — known before 09:00 NY on 2019-08-27.
  **Exact match.**
- **Both sessions finished without touching the marked zone, per Josué's own review** — consistent
  with this protocol's mechanics: both zones' own `fill_index` (full mitigation) lands weeks to
  months AFTER the reviewed session date, so no M15 bar inside either session's 09:00-13:00 window
  could have touched (let alone filled) the zone — reproducing "finished without touching" exactly.
- **Additional zones the mechanical rule would also accept, disclosed**: on 2019-08-27, 2,131
  bearish H4 FVGs were technically "known by 09:00" under the no-expiry convention (S1.3) — e.g.
  another bearish zone at 1.11342–1.10161 (origin 2015-06-28) with a MUCH wider span overlapping
  the same price region. **This does not change either reviewed decision** (neither session's
  09:00-13:00 price action touches ANY known bearish zone, per the "finished without touching"
  review — checked directly, not assumed), so no chart is required by this protocol's own rule
  (S9.4's "if those change either decision" condition is not met for these two dates). The large
  known-zone count itself is reported as a real, disclosed property of the no-expiry convention —
  relevant context for reading the real-run funnel (S5), not a defect in the fidelity check.

## S3 — The gated sequence (precise, before any outcome)

The variant is a filter inserted into the control's own Model-1 decision — same structure as the
control's own S6 (CRT-liveness re-check), never a parallel reimplementation of the control's
sweep/confirm machinery:

1. S1-S2 (control, unmodified): 1D persistent bias at 09:00 -> H4 reference candle -> directional
   intrabar sweep -> `confirm_in_ltf_window` -> Model-1 `CONFIRMED` at `confirmation_index = k`.
2. **CRT-liveness re-check** (control's own S6, unmodified): the supporting CRT must still be live
   at `k` — if not, `CRT_RESOLVED_BEFORE_CONFIRMATION` as before, this protocol's filter is never
   reached.
3. **FVG-touch re-check (new)**: scan the SAME 09:00-13:00 window, bar by bar from the window's own
   start, for the first bar `j` whose range overlaps ANY eligible zone (S1) of the matching
   direction — `touch_index = j` (or `None`). The gate requires `touch_index is not None and
   touch_index <= k` — **same-bar counts** (a touch is wick-based/"immediate," the same convention
   already established for the CRT target-touch and the H4 sweep elsewhere in this research line:
   a touch on the exact confirmation bar is "already occurred" by the time confirmation is known,
   since confirmation requires that bar's own close while a wick touch does not). If
   `touch_index is None` or `touch_index > k`: **`NO_FVG_TOUCH_BY_CONFIRMATION`** — pass on this
   candidate. **Never restarted**: this protocol does not re-run Model-1's own anchor search after
   a later touch — a later touch produces a DIFFERENT candidate confirmation only if the control's
   own retry-on-invalidation chain (`_track_anchor`, unmodified) would have found one anyway; this
   filter adds no new retry logic of its own.
4. **Order recorded, never gated**: whether the H4 sweep (`sweep_index`) or the FVG touch
   (`touch_index`) happened first is recorded on every session that reaches this step, reported
   descriptively (S5) — the brief requires both to have occurred by `k`, not a specific order
   between them.
5. **13:00 boundary**: the touch scan uses the identical window-index convention as the sweep scan
   and `confirm_in_ltf_window` (`[start_idx, end_idx]`, exclusive of 13:00 itself) — a touch on the
   window's own last bar is tagged `touch_at_1300_boundary=True`, reported, never excluded.
6. **The daily CRT must still be live at authorization**: already enforced by step 2 — no separate
   check is added, since "authorization" and "the confirmation instant `k`" are the same event in
   this pipeline.

## S4 — Everything else held fixed

Persistent 1D activation/target-completion/invalidation/conflict handling (`pcrt.daily_crt_
lifecycle`, unmodified), M15 Model-1 confirmation (`causal.htf_trigger.confirm_in_ltf_window`,
unmodified), entry price, stop, target (reference H4 candle's opposite edge — unchanged, the
daily CRT's own target still governs only the CRT's lifecycle, never the trade's take-profit),
RR floor (2.0), costs, fills, exits (`raza_h4fvg.candidate_and_fill.resolve_candidate`,
unmodified) — reused verbatim from the control. **Primary FVG rule**: a qualifying touch on
EITHER D1 or H4 (logical OR) authorizes the gate. The touch's own source(s) are labelled
descriptively: `D1_only` / `H4_only` / `both` (both timeframes had an eligible zone touched by the
same gating bar). 2D/3D bias fallback, Quarter Sequence, SMT, order blocks, and any zone-distance
optimization are explicitly out of scope — never added, never silently reachable.

## S5 — Outcome taxonomy and funnel (S7's own taxonomy, with ONE insertion)

Identical to the control's (`MISSING_DATA` / `NO_ACTIVE_CRT` / `CRT_DIRECTION_CONFLICT` /
`NO_SWEEP_BY_1300` / `EXPIRED` / `CRT_RESOLVED_BEFORE_CONFIRMATION` / `RR_FLOOR_REJECTED` /
`UNFILLED_ORDER` / `ENTERED`), with **`NO_FVG_TOUCH_BY_CONFIRMATION`** inserted between the
CRT-liveness re-check and the RR floor (S3.3). Funnel order: directional CRT -> H4 sweep observed
-> Model-1 confirmed -> CRT still live at confirmation -> **FVG touch by confirmation** -> RR floor
-> fill -> close. Distinguished explicitly, never merged: **no qualifying zone at 09:00** (zero
eligible zones of the matching direction existed, S1) vs. **zone present but untouched** (one or
more eligible zones existed, none was ever touched in the window) vs. **first touch after
confirmation** (`touch_index > k` — the zone was touched, just too late to authorize this
candidate).

## S6 — Control reconciliation (required before interpreting the comparison)

Every session where the filter's own gate is satisfied (touch occurred at or before confirmation)
must reproduce the control's session **exactly** — same `ENTERED`/non-`ENTERED` outcome, same
direction, same entry/stop/target/R, since nothing about entry mechanics differs once the gate
passes. Checked explicitly, not assumed: any retained (gate-passing) session whose outcome, R, or
fill differs from the control is flagged and explained before any P&L is interpreted (S7's own
"reconcile every retained trade" requirement) — by this filter's own design (a pure pass/fail gate
inserted after Model-1 confirms, changing nothing about the confirmed signal itself), zero such
discrepancies are expected; any found are reported as an actual finding, not forced into agreement.

## S7 — What is measured

1. **Funnel** (S5's stages), by instrument and year, same evaluable-session and zero-fill
   conventions as every prior report in this research line.
2. **Reconciliation** (S6) of every retained trade against the control.
3. **Primary metric**: paired net R difference, Variant minus Control, per common evaluable
   instrument-session — same date-block bootstrap method (5,000 resamples) as both prior
   experiments in this research line.
4. Sample sizes, total R, net R of excluded (filtered-out) trades specifically, mean R per closed
   trade, win rate, max drawdown, open trades, by instrument and year. The predeclared treatment
   of `state_uncertain` sessions (excluded from the "unambiguous" view, same as the control's own
   S10 correction) is carried forward unchanged.
5. Win-rate changes alone are explicitly NOT treated as answering whether the filter helped — the
   paired R metric (3) is the one this protocol commits to before outcomes.

## S8 — Pre-registered synthetic tests (fixed before real data)

1. A bearish FVG known by 09:00, touched before confirmation, confirmation after the touch, same
   direction, CRT live throughout -> `ENTERED` (control's own entry reproduced exactly).
2. No eligible zone exists at all (matching direction) by 09:00 -> `NO_FVG_TOUCH_BY_CONFIRMATION`,
   tagged "no qualifying zone."
3. An eligible zone exists, never touched in the window -> same outcome, tagged "zone present but
   untouched."
4. An eligible zone touched only AFTER the confirmation bar -> same outcome, tagged "first touch
   after confirmation" — confirms the filter does not retroactively authorize or retry.
5. Touch on the exact same bar as confirmation -> gate PASSES (same-bar convention, S3.3).
6. D1-only, H4-only, and both-timeframes-touched cases each correctly labelled.
7. A session where the CRT itself resolves before confirmation (control's own S6) short-circuits
   before this filter is ever evaluated — never double-reported.
8. `touch_at_1300_boundary` tagged correctly on a touch landing on the window's last bar.

## S9 — Charts

One retained (gate-passing, `ENTERED`) setup and one rejected (`NO_FVG_TOUCH_BY_CONFIRMATION`)
setup, if both exist in the real run, with the 09:00 zone, sweep time, touch time, and
confirmation time all marked — same rendering approach (matplotlib, Agg backend) as the prior two
labs. Separately states whether the mechanical rule reproduced Josué's own two reviewed replays
(S2 — yes, both exact) and whether the filter improved historical performance (S7's own paired
result, computed after, never before, this protocol is committed).

## Pre-declared stop condition

Same discipline as both prior experiments: if the retained (`ENTERED`) population, pooled, is too
small for its own R statistics to be meaningful, the report states that directly.
