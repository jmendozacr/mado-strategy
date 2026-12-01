# Protocol — Persistent 1D CRT Bias vs. Rolling Daily Bias, 09:00 NY Session

**Dated and fixed before any real-data outcome is computed.** New, isolated lab on
`research/loss-pattern-discovery`, starting from the published no-key-level experiment at
`5e38ba0` (`research/crt-sweep-no-key-level-09am/`). That lab's files and the production
`detector/` code are read-only here — this lab replaces only the daily-bias source, in a new
directory, never editing either.

## Research question (user's request, verbatim)

> Does the existing 09:00 New York strategy better reflect Josué's trading decisions when a daily
> CRT remains active until its target is touched or a daily close invalidates it? Compare the
> existing rolling daily bias against persistent 1D bias. Both arms use the same no-key-level H4
> sweep and M15 Model-1 setup. Leave 2D/3D fallback, Quarterly Theory, SMT and new entry filters
> outside this experiment.

## The confirmed rule (user's verbatim formulation, bearish case)

> For a bearish daily CRT, C1 defines the range. C2 sweeps the high of C1 and closes back inside
> under the existing daily formation rule. The bearish CRT first becomes active when C2 closes.
> From that instant:
> - The target is the low of C1. The first subsequent touch, including an exact wick touch,
>   completes the CRT immediately. Monitor this throughout the available trading day, including
>   overnight and during the 09:00 session.
> - The protected level is the high of C2, including its wick. Only a completed daily candle
>   closing strictly above that high invalidates the CRT. An intraday breach or a daily close
>   exactly at the high leaves it active if the target is still pending.
> - A neutral daily candle, elapsed days and a weekend do not by themselves terminate the CRT.
>   Keep its original C1 target and C2 invalidation level.
> - Apply the bullish mirror as an explicit research assumption: C1 high is the target, and a
>   daily close strictly below C2 low invalidates. **Stated here, as the user required: Josué
>   directly confirmed the bearish formulation; the bullish mirror is this research's own
>   explicit assumption, not independently confirmed.**

Formation (the "existing daily formation rule") is identical, geometrically, to the rolling rule
already reused verbatim throughout this research line: `raza_h4fvg.candles.classify_sweep_and_close`
applied to the same two most-recently-completed 17:00-NY daily candles
(`raza_h4fvg.daily_bias.daily_bias_for_session`'s own `(close_today, close_yesterday)` pair) —
`HIGH_ONLY` sweep + `INSIDE` close -> bearish formation; `LOW_ONLY` sweep + `INSIDE` close ->
bullish. **The only thing this protocol changes is what happens to that reading AFTER it forms**:
the rolling rule (Arm A) uses it for exactly one session then forgets it; the persistent rule
(Arm B) keeps it live, as its own tracked object, until target-touch or close-invalidation.

## S0 — Competing-CRT precedent check (completed before design, cited here)

Searched `docs/charter-*.md` and project memory for an existing rule on which CRT to follow when
an older one is still active and a newer one forms: **none exists**. The only structurally similar
precedent in the codebase is `detector/causal/htf.py::select_htf_context` ("the H-A rule":
largest-`purge_index` selection among overlapping HTF ranges) — for a different purpose (intraday
HTF-context selection in the 1AM/9AM causal path), and independently documented
(`CLAUDE.md`) as producing a silently wrong result on dense history (starves ~78% of true
signals). **Not used as precedent.** Per the user's explicit instruction, this protocol tracks
every live CRT's own identity, direction and levels (S4) rather than inventing a selection rule.

## S1 — Formation and the `DailyCRT` object

For every adjacent pair of completed daily candles (C1 = the older, C2 = the newer, same
17:00-NY-close construction as the rolling rule), a `DailyCRT` is created if and only if formation
fires (S0's geometric rule). Each `DailyCRT` is permanent, independent state — created once, never
mutated except to record its own resolution (S2):

- `direction`: `"bullish"` / `"bearish"`.
- `c1_date`, `c2_date`: the two trading days.
- `activation_index`: the M15 bar index of the first bar at or after C2's own 17:00 NY close.
- `target`: C1's low (bearish) / C1's high (bullish).
- `protected_level`: C2's own high, wick-inclusive (bearish) / C2's own low, wick-inclusive
  (bullish) — this is the SAME extreme that was swept to form the CRT, recorded once, never
  recomputed.

A new `DailyCRT` is created on EVERY qualifying adjacent pair, regardless of whatever other CRTs
are already live — multiplicity is expected and tracked (S4), never suppressed.

## S2 — Resolution (target-touch vs. close-invalidation, whichever occurs first)

Starting from `activation_index`, scanned forward day by day (each day's own M15 bars, then that
day's own daily close):

- **Target-touch, wick-inclusive, checked continuously (every M15 bar, including overnight and
  the 09:00-13:00 session itself)**: the first bar `j >= activation_index` with `low <= target`
  (bearish) or `high >= target` (bullish) resolves the CRT as `COMPLETED` at `resolved_at_index =
  j`. Checked BEFORE that day's own close-invalidation check, so a same-day touch pre-empts that
  day's own close from ever being evaluated for invalidation (moot once completed).
- **Close-invalidation, checked once per subsequent completed daily candle**: if target was not
  touched during a day, that day's own daily candle close is checked: `close > protected_level`
  (bearish, strict) or `close < protected_level` (bullish, strict) resolves the CRT as
  `INVALIDATED` at `resolved_at_index` = the M15 index of that day's own 17:00 NY close bar. An
  intraday wick breach of the protected level, or a daily close exactly AT the protected level,
  never invalidates (S0's own stated boundary convention, `1e-9` tolerance matching every other
  sweep check in this research line).
- **Neither event**: the CRT is `LIVE_AT_DATA_END` — explicitly reported as a distinct outcome
  from both resolutions, not silently treated as "never formed." A long-lived (multi-month or
  multi-year) unresolved CRT is a real, reportable possibility in a trending market, not an error.
- **Missing daily data** on a day being checked for invalidation: that day's invalidation check is
  skipped (never inferred), and every `DailyCRT` whose resolution window crosses that day is
  flagged `tracking_gap=True`. Any session whose live-CRT set includes a `tracking_gap=True`
  entry is flagged `state_uncertain=True` in the funnel (S9) — reported, never silently resolved
  either way.

## S3 — Liveness query, by M15 bar index (the single rule governing every check in this protocol)

A `DailyCRT` is **live at bar index K** iff `activation_index <= K` and (`resolved_at_index is
None` or `K < resolved_at_index`). This one rule (never a second, divergent one) governs BOTH:

1. **The 09:00 session-direction check** (S5): `K = K_0900`, the M15 index of the session's own
   09:00 NY bar.
2. **The confirmation-time re-check** (S6): `K = signal.confirmation_index`.

Consequences, stated once because they follow mechanically from this one rule, never as separate
special cases: a target touch at the SAME bar as a would-be Model-1 confirmation pre-empts it
(`resolved_at_index == confirmation_index` fails `K < resolved_at_index`) — this is the "target
touched within a completed bar, Model-1 known only at that bar's close" case the brief names
explicitly: by this rule the CRT is already resolved at the decision, so the confirmation is never
authorized under it. An intraday protected-level wick breach with the target still pending changes
nothing (invalidation is never continuous, S2) — the CRT stays live through 09:00 and beyond. A
later daily close (always later in bar-index terms than any 09:00-13:00 session bar, since 17:00
NY close is always after 13:00 NY the same day) can never retroactively invalidate a confirmation
that already happened earlier that same session — the re-check (S6) happens once, at the
confirmation bar, and is never revisited afterward (S6's own "once validly placed" rule).

## S4 — Resolving competing CRTs explicitly (never a "newest wins" rule)

At any bar index K, the set of CRTs live at K (S3) may contain zero, one, or several entries, of
either direction, with independent `target`/`protected_level` values. **Direction alone** decides
the session (the per-trade pipeline never consumes a CRT's specific price levels — S7 keeps the
existing H4-reference-candle take-profit rule untouched):

- **Zero live CRTs**: no bias, reason `NO_ACTIVE_CRT`.
- **One or more, all the same direction**: that direction, reason `OK`, `source="persistent_1d"`,
  with `n_live_same_direction` recorded (how many independently-formed CRTs currently agree) — a
  same-direction overlap NEVER changes which direction the session trades, so it is counted and
  reported (S9) but never excluded from the comparison.
- **At least one of each direction**: `CRT_DIRECTION_CONFLICT` — no bias assigned under Arm B,
  excluded from Arm B's tradeable population and from the primary "unambiguous" paired metric
  (S10), reported on its own line (count, by instrument/year) exactly like a missing-data session,
  never defaulted to either direction and never resolved by whichever choice happens to help the
  P&L. If a conflict session's two (or more) candidate directions would, if resolved either way,
  CHANGE the resulting trade (as opposed to both producing e.g. `NO_SWEEP_BY_1300` regardless of
  direction), that specific session is isolated and charted (S12) for Josué's own review — the
  chart is descriptive, never used to pick a resolution.

## S5 — Arm B session evaluation (S2-S5 of the no-key-level protocol, reused structurally, direction replaced)

Same H4 reference candle (05:00-09:00), same directional intrabar sweep check
(`primitives.crt_range.first_breach_index`), same 09:00-13:00 M15 Model-1 confirmation
(`causal.htf_trigger.confirm_in_ltf_window` with a hand-built `CRTRange`), same outcome taxonomy
(`MISSING_DATA`/`NO_SWEEP_BY_1300`/`EXPIRED`/`RR_FLOOR_REJECTED`/`UNFILLED_ORDER`/`ENTERED`) as
`research/crt-sweep-no-key-level-09am/nkl/session.py`. The ONLY input that differs from Arm A is
the `(daily_bias, bias_reason)` pair fed in — Arm B's comes from S4 instead of
`raza_h4fvg.daily_bias.daily_bias_for_session`. `NO_ACTIVE_CRT` plays the same taxonomy role
`NO_DAILY_BIAS` plays in Arm A.

## S6 — The confirmation-time re-check (new in this protocol, not present in Arm A)

After `confirm_in_ltf_window` returns a `CONFIRMED` signal (same mechanism as S5), and BEFORE
calling `resolve_candidate`: re-run S4's direction resolution at `K = signal.confirmation_index`
instead of `K_0900`. If the resulting direction still includes the session's own trading
direction (i.e., at least one live CRT of that direction remains live at the confirmation bar),
the signal is authorized and proceeds to S7 unchanged. If not (every CRT that supplied the
session's direction at 09:00 has since completed or been invalidated, S3), the signal is
discarded with its own outcome, `CRT_RESOLVED_BEFORE_CONFIRMATION` — distinct from `EXPIRED`
(which means Model-1 itself never confirmed), since here Model-1 DID confirm, just under a CRT
that no longer supports it. The acceptance case given in the brief (bearish CRT live at 09:00,
target touched at 09:30, Model-1 confirms at 10:00) is this exact outcome, and is one of the
synthetic pre-registered tests (S11).

## S7 — Everything else held fixed (per the user's explicit instruction)

Same instruments, dates (2015-01-01 onward, same standing scope decision), daily formation
criteria, NY calendar (`raza_h4fvg.trading_calendar`), H4 reference, sweep primitive, Model-1,
order timing, entry price, stop, **take-profit (the existing H4-reference-candle opposite-edge
rule — the daily C1 target is used ONLY to decide the CRT's own lifecycle in S2-S4, never fed into
the trade's own target)**, RR floor (2.0), costs, and exit handling — all reused unmodified from
`research/crt-sweep-no-key-level-09am/nkl/session.py` and
`research/raza-h4-fvg-9am-variant/raza_h4fvg/candidate_and_fill.py`. Once an order is validly
placed (S6 passes), its lifecycle proceeds exactly as Arm A's.

## S8 — Pre-sample warm-up and data-gap disclosure

The `DailyCRT` lifecycle (S1-S2) is built from each symbol's OWN first available M15 bar, not from
2015-01-01 — giving 7-12 years of warm-up (symbol-dependent) before the comparison window opens,
so that by 2015-01-01 the live-CRT set already reflects genuine history rather than an
artificially-empty starting state. There is therefore no "unresolved initial state" at the
comparison's own start (it is well-defined: whatever is still live from the full available history
by then). The only state uncertainty that can occur is S2's `tracking_gap` (a missing daily
candle partway through), surfaced per S2/S9, never silently assumed resolved either way.

## S9 — What is measured, before any P&L

Pre-registered, computed BEFORE any net-R figure, per the user's explicit ordering:

1. **Classification changes at 09:00**, instrument-session counted once each: neutral (Arm A) ->
   bullish/bearish (Arm B); directional (Arm A) -> neutral (Arm B, i.e. `NO_ACTIVE_CRT` or
   `CRT_DIRECTION_CONFLICT`); one direction -> the opposite direction. Reported as a transition
   matrix (3x3: bullish/bearish/neutral x bullish/bearish/neutral), pooled and by instrument.
2. **CRTs completing between 09:00 and a potential confirmation** (S6 fired): count, by
   instrument/year, with the outcome each such session got instead (what it WOULD have been under
   Arm A, side by side).
3. **Overlap counts** (S4): sessions with >=2 live CRTs of the same direction (count,
   `n_live_same_direction` distribution); sessions with `CRT_DIRECTION_CONFLICT` (count, by
   instrument/year); sessions flagged `state_uncertain` (S2/S8, count).
4. **Representative dated cases**, traced candle-by-candle: at least one where persistence enables
   a setup Arm A would have missed (CRT still live on a day the rolling rule reads `NO_DAILY_BIAS`
   or the opposite direction), and at least one where an intraday target touch prevents a
   confirmation Arm A's rolling rule would have allowed (S6 firing) — both charted (S12).

Only after 1-4 above does this protocol report trade-level results (S10).

## S10 — Paired comparison (primary metric and full breakdown)

- **Primary metric**: paired net R difference (Arm B minus Arm A) **per common evaluable
  instrument-session** — "common evaluable" = every session where either arm produces a
  non-`MISSING_DATA` read. Zero realized R assigned to any evaluable session with no `ENTERED`
  trade under that arm (same convention as the no-key-level protocol's S8/S13). A date-block
  bootstrap (resampling whole NY calendar dates, pooling every symbol sharing that date, same
  method as `research/crt-sweep-no-key-level-09am/nkl_stats/compare_versions.py`) supplies the
  95% uncertainty interval.
- **The unambiguous comparison** (S4): the same primary metric, restricted to sessions where Arm
  B's bias is NOT `CRT_DIRECTION_CONFLICT` — reported side by side with the full-population
  metric, never substituted for it.
- Trades **shared** (both arms enter, same session), **added** (only Arm B enters),
  **removed** (only Arm A enters), and **changed** (both enter, but direction or outcome differs,
  e.g. S6 converting what Arm A executed into Arm B's `CRT_RESOLVED_BEFORE_CONFIRMATION`) — each
  group's own R contribution to the total difference, not just a net number.
- Total net R, closed vs. open trades reported separately (open trades contribute their running R
  to the primary metric but are never counted as closed), mean R per closed trade, win rate,
  max drawdown (same sequential pooled-equity convention as the no-key-level report), each pooled
  and by instrument/year.
- Sessions flagged `state_uncertain` (S2/S8) or `CRT_DIRECTION_CONFLICT` (S4) are excluded from
  the unambiguous metric and reported on their own line — never silently folded into either arm's
  numbers.

## S11 — Pre-registered synthetic tests (fixed before real data, before any outcome)

Each a worked example on hand-built candles, implemented BEFORE the real-data run:

1. Formation + persistence across a neutral day (CRT stays live through a day whose own adjacent
   pair reads `NO_SWEEP`/`NOT_INSIDE`).
2. Formation + persistence across a weekend (no special-cased weekend logic — falls out of S2's
   day-by-day scan skipping unscheduled days the same way `trading_days_covered` already does).
3. Overnight target touch (a bar well before 09:00 completes the CRT; confirmed absent from the
   live set at the NEXT session's 09:00 check).
4. Wick-only protected-level breach does NOT invalidate; a daily CLOSE strictly beyond it DOES.
5. Exact-boundary daily close (close == protected_level, and close == target) leaves the CRT live
   / does NOT count as a touch respectively (S2's `1e-9`-tolerance convention).
6. **Target completed before confirmation** (the brief's own acceptance case): bearish CRT live at
   09:00, target touched intrasession before the Model-1 anchor's confirmation bar ->
   `CRT_RESOLVED_BEFORE_CONFIRMATION`, never `ENTERED`.
7. Overlapping CRTs: two live same-direction CRTs (session trades normally, `n_live_same_direction
   == 2`); one bullish + one bearish live simultaneously (`CRT_DIRECTION_CONFLICT`, no trade).
8. Missing daily data during a CRT's resolution window (`tracking_gap=True` propagates;
   `state_uncertain` set on affected sessions).

## S12 — Charts

Matplotlib candle plots (OHLC bars, no external chart library dependency beyond what `detector/`
already uses), saved under this lab's own `charts/` (gitignored, regenerable), for: the two S9.4
representative cases, and every S4 "choice between live CRTs would change the trade" case found
in the real run (zero is an acceptable, reportable outcome if none occur). Each chart marks C1/C2,
the target and protected levels, and the 09:00/13:00 session boundaries.

## Pre-declared stop condition

Same discipline as the no-key-level protocol's S9: if the `ENTERED`/`CRT_RESOLVED_BEFORE_
CONFIRMATION` subgroup, pooled, is too small for its own statistics to be meaningful, the report
states that directly rather than asserting a conclusion from an underpowered sample.
