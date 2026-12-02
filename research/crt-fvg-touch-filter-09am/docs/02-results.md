# Results — FVG Touch Filter on the Persistent 1D CRT Strategy, 09:00 NY Session

Real-data run: EURUSD/USDCAD/AUDUSD, 2015-01-01 through the end of available history, same CRT
lifecycle and session pipeline as `research/crt-persistent-1d-bias-09am`'s corrected Arm B
(control), with the S3 FVG-touch gate added for the Variant. Pipeline, taxonomy, and both arms
exactly as pre-registered in `docs/01-protocol.md`. Nothing below changes any S0-S9 rule after
the fact.

## Did the mechanical rule reproduce Josué's own chart reading?

**Yes, exactly, both times** (S2, completed before any design decision was finalized):

- EURUSD daily bullish FVG 1.10349-1.10803 (origin 2016-03-11) — exact match, known before the
  2016-03-14 session.
- EURUSD H4 bearish FVG 1.11242-1.11319 (origin 2019-08-26) — exact match, known before the
  2019-08-27 session.
- Both sessions' own 09:00-13:00 windows never touch their marked zone, matching Josué's own
  review exactly (neither zone's eventual full-fill happens until weeks to months later).

## Control reconciliation

Control = `pcrt.session.evaluate_session_arm_b`, imported unmodified. Pooled: **299 closed
trades, 1 open, net +0.53R** — matches the published reference exactly (same function, same
inputs, same output by construction).

## Headline finding: the filter almost never engages

> **Correction (post-publication review)**: this section originally read "736 sessions reached...
> passed in 733" — an arithmetic slip; `RR_FLOOR_REJECTED + UNFILLED_ORDER + ENTERED` under
> Control is 349+90+300 = **739**, not 736, and the gate passed in 736 (739-3), not 733. Fixed
> below; the substantive finding (near-total pass rate, null paired effect) is unchanged.

**739 sessions reached the point where the FVG gate is evaluated** (Model-1 confirmed, CRT still
live). Of those, the gate **passed in 736 (99.6%)** and failed in only **3 (0.4%)** — one per
instrument is not the pattern; the 3 failures are EURUSD (2), USDCAD (1), AUDUSD (0). **All 3
failures were `zone_untouched`** — zero sessions failed on "no qualifying zone at all" and zero on
"first touch after confirmation." **Every one of the 736 gate-passing sessions reconciled
EXACTLY against Control** on outcome, direction, sweep/confirmation index, RR, and R (S6,
checked, not assumed — 0 mismatches). **The paired comparison is therefore a near-exact null by
construction, not by estimation**: point estimate **0.0R**, 95% CI **[0.0, 0.0]**, in both the
full-population and unambiguous-subset analyses — the 3 excluded sessions were already
`RR_FLOOR_REJECTED` (2) or `UNFILLED_ORDER` (1) under Control, i.e. sessions with **zero realized
R under Control either**, so removing them changes nothing in R terms (`excluded_trades_r`:
0 added, 0 removed, R contribution 0.0 both ways).

### Why: the FVG eligibility pool is enormous and accumulates with no expiry

Per S1.3 (stated explicitly in the protocol, before this was known to matter): this lab follows
the existing `h4_setup.known_fvgs_at` convention of never gating on `fill_status`. Over 2015-2026
(and the pre-2015 warm-up), EURUSD alone accumulates **6,120 H4 FVGs and 1,086 D1 FVGs**, USDCAD
**5,611 H4 / 981 D1**, AUDUSD **6,003 H4 / 975 D1** — thousands of zones per instrument, spanning
the symbol's entire historical trading range, all permanently eligible. Given any one touch of **any** known
zone of the matching direction satisfies the gate (S1, "multiple eligible zones," matching the
existing `any(...)` precedent), and price is virtually always somewhere inside the union of
thousands of accumulated gaps after a decade of history, the requirement is satisfied almost by
default. Consistent with this: of the 736 gate-passing records' own `touch_timeframes`, **698
(94.8%) had both a D1 and an H4 zone touched simultaneously on the same bar**, only 37 had H4
only and 1 had D1 only — not the signature of a selective filter, but of a dense, overlapping
catalog. Likewise, **the touch occurred before the sweep in all 736 cases, never after** (`n_
touch_before_sweep=736`, `n_sweep_before_touch=0`) — the touch is typically satisfied at or near
the window's own first bar (S1.4's "already containing price at 09:00 counts" choice), well
before the sweep itself has to develop. No touch landed on the window's own 13:00 boundary bar
(`n_touch_at_1300_boundary=0`).

**This was checked, not just inferred.** A post-hoc sensitivity computation — NOT part of the
pre-registered primary design, reported here because S1.3 explicitly committed to flagging it "if
it visibly matters" — re-tested the 739 gate-reaching sessions (pooled across both arms' slightly
different counts) under a STRICTER eligibility rule: a zone must still be `fill_status=="open"`
(or filled only after the session's own 09:00) to count. Result: **727 of 739 (98.4%) still had at
least one eligible zone** (EURUSD 227/234, USDCAD 264/269, AUDUSD 236/236). **Tightening the
fill-status rule barely moves the needle** — the near-universal eligibility is not primarily an
artifact of ignoring `fill_status`; it is inherent to "touching any known zone, regardless of its
age or distance from current price action," which the user's own scope explicitly excludes
refining ("Keep... distance optimization outside this comparison"). A genuinely selective version
of this filter would need a recency or proximity constraint this protocol was explicitly told not
to add.

## Funnel (pooled, 9,288 scheduled sessions)

| Stage | Control | Variant |
|---|---|---|
| `MISSING_DATA` | 21 | 21 |
| `NO_ACTIVE_CRT` + `CRT_DIRECTION_CONFLICT` | 5,977 | 5,977 |
| `NO_SWEEP_BY_1300` | 1,429 | 1,429 |
| `EXPIRED` | 1,119 | 1,119 |
| `CRT_RESOLVED_BEFORE_CONFIRMATION` | 3 | 3 |
| `NO_FVG_TOUCH_BY_CONFIRMATION` (no qualifying zone / zone untouched / touch-after-confirm) | n/a | 0 / 3 / 0 |
| `RR_FLOOR_REJECTED` | 349 | 347 |
| `UNFILLED_ORDER` | 90 | 89 |
| Filled (closed + open) | 300 | 300 |

By instrument, identical between arms in every column: EURUSD 98 closed/1 open/+0.19R/36.7% win;
USDCAD 106 closed/0 open/-3.96R/34.0% win; AUDUSD 95 closed/0 open/+4.30R/37.9% win. Pooled:
**299 closed, 1 open, net +0.53R closed, win rate 36.1%, max drawdown 21.83R** — every single
figure identical to Control, by construction (S6).

## Paired comparison (S7)

- **Reconciliation**: 736 gate-passing sessions checked field-by-field against Control — **0
  mismatches.**
- **Excluded-trade R**: 0 sessions added by the filter, 0 removed with nonzero R — the 3 filtered
  sessions all had R = 0 under Control already.
- **Primary metric, full population** (9,267 common evaluable sessions, 3,096 dates): point
  estimate **0.0R**, 95% CI **[0.0, 0.0]**.
- **Primary metric, unambiguous subset** (8,594 sessions, excluding `CRT_DIRECTION_CONFLICT` and
  `state_uncertain`, 3,084 dates): point estimate **0.0R**, 95% CI **[0.0, 0.0]**.
- Win rate is identical between arms (36.1% both) — consistent with the brief's own warning that a
  win-rate change alone would not answer whether the filter helped; here there is not even a
  win-rate change to potentially over-read.

## Dated cases (charted)

- **Retained** (gate passed): EURUSD, 2015-01-15 (`charts/retained_setup.png`) — the FVG touch and
  the H4 sweep both land within minutes of 09:00 (touch marked first, sweep immediately after),
  confirmation hours later at ~16:30 NY.
- **Rejected** (`zone_untouched`): EURUSD, 2022-07-11 (`charts/rejected_setup.png`) — sweep and
  confirmation both occur normally; no FVG-touch marker appears because, in this specific
  instance, no known zone of the matching direction was ever touched in the window — one of only
  3 such sessions in the entire 11-year, 3-instrument sample.

## Conclusion

**Did the rule reproduce Josué's own chart reading?** Yes, exactly, on both reviewed replays.

**Did it improve historical performance?** **The question is not answered by this run — the
filter essentially never activates.** With the gate passing 736 of 739 reachable sessions (99.6%)
and every passing session reconciling exactly against Control, net R, win rate, and drawdown are
**identical** between Control and Variant down to the fourth decimal. The 95% paired confidence
interval is `[0.0, 0.0]` because there is, in this specific operationalization, essentially no
variation to estimate. This is not evidence that an FVG-touch requirement is neutral in any
economically interesting sense — it is evidence that "touch of ANY known, no-expiry, no-distance-
limit D1 or H4 FVG" is not a selective enough condition to test the hypothesis at all, given how
densely FVGs accumulate over a decade of M15 data.

**Largest remaining limitation**: the FVG eligibility rule, built exactly as specified (reusing
the existing project convention and explicitly excluding any distance/recency refinement per the
user's own scope), produces a catalog so large (thousands of zones per instrument) that the touch
condition is satisfied in the overwhelming majority of cases regardless of real market structure.
A checked sensitivity variant (requiring the zone to still be unfilled as of 09:00) only reduces
eligibility from 99.6% to 98.4% of reachable sessions — confirming the lack of discrimination is
not primarily about `fill_status`, but about the absence of any recency or proximity constraint on
which zones count. Testing the actual economic hypothesis Josué raised — whether a REAL, nearby,
still-relevant FVG touch adds value — would require either a recency window or a proximity
constraint on top of the rules reused here; this experiment was explicitly scoped not to add one,
and so does not resolve that question. It establishes, cleanly, that THIS specific rule does
nothing — not whether a more selective version of the same idea would.
