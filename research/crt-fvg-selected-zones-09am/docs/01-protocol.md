# Protocol — Josué's Two Selected FVG Zones on the Persistent 1D CRT Strategy, 09:00 NY Session

**Dated and fixed before any real-data outcome is computed.** New, isolated lab on
`research/loss-pattern-discovery`, starting from the published (and corrected) FVG touch filter
experiment at `10ebe95` (`research/crt-fvg-touch-filter-09am/`). That lab's files,
`research/crt-persistent-1d-bias-09am/`, `research/crt-sweep-no-key-level-09am/`,
`research/raza-h4-fvg-9am-variant/`, and all production `detector/` code are read-only here.

## Research question (user's request, verbatim)

> Does requiring a touch of one of the two FVGs selected before the 09:00 candle opens change
> which trades the persistent daily CRT strategy takes, and what is the paired effect on net R?

Unlike the prior lab (which gated on a touch of ANY historically-known zone, found to be nearly
vacuous — 736 of 739 reachable sessions passed), this lab implements Josué's own stated selection
rule: **exactly the most recent qualifying D1 FVG and the most recent qualifying H4 FVG,
independently, at most two zones total per instrument-session.**

## S0 — Correction carried forward, not re-litigated

The prior lab's report (`research/crt-fvg-touch-filter-09am/docs/02-results.md`) is corrected
(`10ebe95`): **739 sessions reached the FVG-gate-evaluation point, 736 passed, 3 failed** (not
736/733 as first published). Two of the three failures had already failed the RR floor under
Control and one order never filled — i.e. zero of the three failures would have changed Control's
own realized R even if the gate had never existed. This lab's own reconciliation (S7) re-derives
these same totals as its own starting point, independently, before computing anything new.

## S1 — Candle construction and observability (reused verbatim)

Same D1 (17:00-NY-close, `fvgf.zones.build_daily_ohlc_series`-equivalent) and H4 (production
UTC-grid) series as the prior lab; same `detector/primitives/fvg.py::detect_fvgs` formation rule;
same "known once the formation-closing (3rd) candle's own close instant has passed"
observability rule (`causal_intrabar.available_at`). The 05:00-09:00 H4 reference candle is
available at the 09:00 decision (its own close IS 09:00); a still-forming daily candle (the
current, not-yet-closed 17:00-NY day) is never available, exactly as every other daily-candle
read in this research line already enforces.

## S2 — Age limit: five TRADING SESSIONS, inclusive, measured from formation close

"Trading sessions" means positions in the FIXED, schedule-only trading-day index
(`raza_h4fvg.trading_calendar.is_scheduled_9am_session`'s own Mon-Fri calendar, i.e.
`nkl.bias_htf.trading_days_covered`'s returned list) — **never** a data-availability-conditioned
index, so a scheduled day with a missing daily candle (a genuine data gap) still occupies its own
place in the count and does not silently compress the age of an older zone. For a zone whose
formation-closing candle's own close instant falls on scheduled trading day `j` (D1: the daily
candle's own calendar day; H4: the NY calendar date of the H4 candle's own close instant), and a
session on trading day `i` (`i >= j`), **age = i - j**. **Eligible iff `0 <= age <= 5`** (the
cutoff is inclusive: age 5 qualifies, age 6 does not).

**Worked examples** (Monday 2024-06-10, a real trading day, trading-day index `i`):

- `i-1` = Friday 2024-06-07, `i-2` = Thursday 2024-06-06, `i-3` = Wednesday 2024-06-05,
  `i-4` = Tuesday 2024-06-04, **`i-5` = Monday 2024-06-03** — a zone whose formation candle
  closed on 2024-06-03 has **age exactly 5 — eligible** (8 calendar days earlier, the weekend
  stretching the gap, which is exactly why the count is in trading sessions, not calendar days).
- **`i-6` = Friday 2024-05-31** — age 6, **not eligible**, "just outside the limit."
- `i-0` = today (2024-06-10 itself) — age 0, eligible (freshest possible; an H4 FVG whose own
  3rd candle happens to close in the early NY morning hours before 09:00 counts here).

## S3 — Direction and price-location eligibility (geometry frozen before the run, no buffer)

Direction comes from the persistent 1D CRT (`pcrt.daily_crt_lifecycle.resolve_direction_at`,
reused unmodified) exactly as in both prior labs. Let `open_0900` be the 09:00 window's own first
M15 bar's `open` price, and `reference` the 05:00-09:00 H4 candle.

- **Bearish** (anticipated excursion UP, toward/through `reference.high`): a bearish FVG is
  location-eligible iff **`zone.top > open_0900`** — some part of the zone lies above where price
  starts the session, in the direction of the anticipated move. No further distance requirement.
  Descriptive categories (relative to `reference.high` only, mutually exclusive, covering every
  eligible zone): **"between open and edge"** (`zone.top <= reference.high`), **"straddling the
  edge"** (`zone.bottom < reference.high < zone.top`), **"beyond the edge"**
  (`zone.bottom >= reference.high`).
- **Bullish** (mirror, excursion DOWN toward/through `reference.low`): eligible iff
  **`zone.bottom < open_0900`**; categories by `reference.low`: "between" (`zone.bottom >=
  reference.low`), "straddling" (`zone.bottom < reference.low < zone.top`), "beyond"
  (`zone.top <= reference.low`).

**No minimum distance or pip buffer is applied anywhere in this test** — Josué did not specify
one, and this protocol does not invent one; a zone immediately adjacent to `open_0900` and a zone
far beyond the swept edge are equally eligible by this rule, distinguished only descriptively.

## S4 — Selection: newest qualifying zone per timeframe, frozen at 09:00

Among zones surviving S1 (known)/S2 (age<=5)/S3 (direction+location), select **independently, per
timeframe**, the one with the latest formation-close timestamp (tie-break: higher `end_index`,
which cannot actually tie given `detect_fvgs`' own strictly-increasing index construction). Up to
**one D1 zone and one H4 zone, two total**; if a timeframe has zero qualifying zones, that slot is
empty (one zone total, or zero — the session cannot pass the filter with zero). **Both zone IDs
and bounds are frozen at the moment of selection (09:00) — never re-selected or substituted later
in the same session**, even if a newer zone would have qualified by, say, 10:00. This lab reuses
the prior lab's own "no fill-status gating" convention UNCHANGED (S1.3's choice, carried forward
deliberately, per the user's own instruction, so a new mitigation rule does not silently answer a
different question) — **but reports, for every selected zone, whether it was already
`fill_status=="filled"` strictly before 09:00** (descriptive, S7), distinguishing that from
"filled only later" or "never filled."

## S5 — The touch condition, including the "opening inside a zone" case

**Research assumption, stated explicitly (not forced by any existing convention)**: starting the
09:00-13:00 window already positioned inside a selected zone does **not**, by itself, count as a
touch of that zone. A later **observable exit, then re-entry**, counts; so does a fresh touch of
the **other** selected zone (D1 and H4 are independent — one being "already inside" never blocks
the other from registering a touch normally). Mechanically, per selected zone `z`:

- If the window's own first bar (09:00) already overlaps `z` (wick-inclusive): scan forward for
  the first bar that no longer overlaps (`bar.high < z.bottom or bar.low > z.top`) — an "exit" —
  then continue scanning for the first SUBSEQUENT bar that overlaps again — that bar is `z`'s own
  valid touch index. No exit, or exit with no re-entry inside the window: `z` contributes no
  touch.
- Otherwise: the first bar (from the window's start) that overlaps `z` is its own valid touch
  index directly (same mechanics as the prior lab).

The session's own `touch_index` is the EARLIER of the two selected zones' own valid touch indices
(whichever exists; `None` if neither zone is ever validly touched). **Every session where this
assumption could change the outcome is reported** (S7): computed ALSO under the simpler
alternative ("already inside at 09:00 counts as an immediate touch") as a non-gating diagnostic
field, and the count of sessions where the gate's own pass/fail differs between the two
conventions is reported explicitly — never silently assumed to be zero.

**M15 ordering ambiguity**: per the prior labs' own established convention, a touch is wick-based
("immediate," known throughout the bar) while Model-1 confirmation requires the bar's own close —
a touch landing on the exact confirmation bar counts as already occurred (same-bar convention,
unchanged from the prior lab). **Order recorded, never gated**: for every gate-passing session,
whether the touch preceded the sweep, followed it, or landed on the exact same M15 bar as the
sweep (`touch_index == sweep_index`, "unresolved order within one bar" — OHLC alone cannot say
which happened first) is recorded as one of three mutually exclusive categories.

## S6 — The gated sequence and everything held fixed

Identical structure to the prior lab's S3 (filters the control's own Model-1 decision): H4
sweep observed, Model-1 confirmed, CRT still live at confirmation (S6's own re-check, unmodified)
— **then** this lab's own zone-selection (S2-S4) and touch check (S5), both of which must have
occurred (sweep AND touch) by the confirmation bar. **A later touch never rescues an earlier
confirmation** — if `touch_index is None or touch_index > confirmation_index`, the candidate is
rejected, never retried with a different anchor. The 13:00 window-boundary convention is
unchanged (exclusive end, last bar tagged if a touch lands there). Bias, conflict handling, M15
confirmation, entry, order timing, stop, target, RR floor, costs, fills, and exits are reused
verbatim from the control (`pcrt.session.evaluate_session_arm_b` / `raza_h4fvg.candidate_and_
fill.resolve_candidate`) — nothing here changes any of them. Mado's alternative session profiles
(1AM/5AM) and timing windows are explicitly out of scope, reserved for a separate experiment —
never silently reachable here.

## S7 — Control reconciliation and the prior lab's own baseline, reconciled first

Before computing anything new:

1. Control = `pcrt.session.evaluate_session_arm_b`, imported unmodified. Reconciled against its
   own published reference: **299 closed, 1 open, net +0.53R closed.**
2. The prior (unrestricted) FVG result is independently re-derived from its own saved artifacts,
   not re-run: **739 reached the gate, 736 passed, 3 failed** (S0) — stated here as the figure
   this lab's own staged breakdown (S9) builds on top of, never re-asserted without re-checking.
3. Every session where THIS lab's gate passes must reproduce Control exactly on outcome,
   direction, sweep/confirmation index, RR, and R (same check as the prior lab, S6) — checked, not
   assumed.

## S8 — Chart-selection validation against Josué's two reviewed replays

For EURUSD 2016-03-14 (daily bullish FVG 1.10349-1.10803) and 2019-08-27 (H4 bearish FVG
1.11242-1.11319): run S2-S4's zone-SELECTION logic **using Josué's own stated direction
(bullish / bearish respectively) even where the production control pipeline would stop earlier**
(the first replay previously stopped at `NO_ACTIVE_CRT`, the second at `NO_SWEEP_BY_1300` — both
recorded again here, separately, never overwritten by the forced-direction check). Report:

- Which zone(s) (up to one D1, one H4) the mechanical rule actually selects at 09:00 on each date.
- Whether Josué's own marked zone is **one of the (at most two) zones actually selected** — not
  merely present somewhere in the historical catalog (the prior lab's own finding that the
  catalog contains thousands of candidates makes mere presence uninformative; selection is the
  real test).
- If a NEWER zone of the same timeframe and direction displaced Josué's own marked zone, both are
  shown and the displacement is explained — preserved as a finding either way, never forced into
  agreement.
- A frozen-at-09:00 chart for each date: the 05:00-09:00 range, every zone the variant actually
  selected (not every zone in the catalog), each one's formation time, age, bounds, and selection
  reason.

## S9 — What is measured (staged breakdown, one pre-registered primary variant)

**One primary variant is pre-registered**: the full rule (age <= 5, location-eligible, newest per
timeframe, fresh-touch per S5) — this is what S10's paired comparison measures. The staged
breakdown below is explicitly **descriptive**, computed to show which decision drives the
filter's selectivity, never itself a second registered comparison:

1. Unrestricted historical zones (the prior lab's own gate: any known zone, any age) — reused
   from its own saved result, not recomputed.
2. + five-session age limit only (no newest-per-timeframe selection yet, no location filter) —
   how many of the 739 reachable sessions still have at least one eligible zone.
3. + newest-qualifying-zone-per-timeframe selection (still no location filter) — collapsing to at
   most two zones changes nothing about whether a SESSION has a touch opportunity (any zone that
   satisfies the touch condition still does, selection only changes WHICH zone's bounds are used
   for the touch check), but is reported because selecting a specific zone is what S8's chart
   validation depends on.
4. + location eligibility (S3) applied before selection — the full primary rule, minus S5's
   fresh-touch assumption.
5. + S5's fresh-touch handling (the complete, pre-registered primary variant).

Also reported, from the real run (never estimated): among the 739 originally-reaching sessions,
how many have zero, one, or two selected zones; how many open the window already inside a
selected zone; and how many sessions' eventual touch source is D1 only, H4 only, both, or neither.

## S10 — Paired comparison

Same primary metric as both prior experiments: **net R per common evaluable instrument-session,
Variant minus Control**, date-block bootstrap (5,000 resamples, same seed convention). Reported
separately: trades EXCLUDED by this filter that were genuinely **filled** under Control (their
own Control R, since these are real foregone value, distinct from) sessions the prior unrestricted
filter already rejected with zero Control R. Total R, closed/open trades, mean R per closed
trade, win rate, max drawdown, by instrument and year. The `state_uncertain`/`CRT_DIRECTION_
CONFLICT` "unambiguous subset" convention (Task 1's own correction) is carried forward unchanged.

## S11 — Pre-registered synthetic tests (fixed before real data)

1. Age exactly 5 sessions — eligible; age 6 — not (S2's own worked examples, reproduced as unit
   tests, not just prose).
2. A missing scheduled trading day (data gap) does not compress an older zone's age (S2's own
   explicit warning, tested directly).
3. Price-location: a zone entirely on the wrong side of `open_0900` (irrelevant to the
   anticipated excursion) is excluded regardless of direction match.
4. Each of the three descriptive location categories (between/straddling/beyond) correctly
   labelled, never miscategorized.
5. Newest-per-timeframe selection: two qualifying D1 zones at different ages -> the younger one
   is selected; the older is never substituted back in later.
6. Opening-inside-a-zone: a session where the window opens already inside the only selected zone,
   with a later exit+re-entry -> that re-entry is the valid touch; without a re-entry -> no touch
   from that zone.
7. The "other zone" escape: D1 zone already-inside-at-open (no re-entry in time), H4 zone touched
   normally -> the H4 touch still authorizes the gate.
8. Order recording: touch strictly before sweep, strictly after, and on the exact same bar (all
   three labelled correctly).
9. A later touch never rescues an earlier confirmation (same acceptance case as the persistent-CRT
   lab's own S11 test 6, re-applied to this lab's own gate).

## Pre-declared stop condition

Same discipline as all three prior experiments in this research line: if the gate-passing
population is too small for its own statistics to be meaningful, the report states that directly.
