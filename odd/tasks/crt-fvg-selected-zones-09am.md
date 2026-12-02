# crt-fvg-selected-zones-09am

Branch: `research/loss-pattern-discovery` (worktree: `mado-strategy-research-loss-pattern-discovery`).
New isolated lab: `research/crt-fvg-selected-zones-09am/`, starting from the corrected FVG touch
filter experiment at `10ebe95`. Test runner: `cd detector && uv run python -m pytest
../research/crt-fvg-selected-zones-09am/tests`; import-layering: `cd detector && uv run
lint-imports`.

## Specs

- **S1 (user request, verbatim)**: "does requiring a touch of one of the two FVGs selected before
  the 09:00 candle opens change which trades the persistent daily CRT strategy takes, and what is
  the paired effect on net R?" Full brief (zone-selection rule: most recent qualifying D1 + most
  recent qualifying H4, max two zones, five-session age limit, direction/location eligibility
  frozen before the run, opening-inside-a-zone research assumption, chart-selection validation
  against Josué's two reviewed replays, staged breakdown, paired comparison requirements) carried
  verbatim into `docs/01-protocol.md` S0-S11.

## Required correction (completed first, before this lab's own design)

The prior lab's published 733/736 wording was wrong: `RR_FLOOR_REJECTED + UNFILLED_ORDER +
ENTERED` under Control is 349+90+300 = **739**, not 736 — the gate passed in 736, not 733. Fixed
directly in `research/crt-fvg-touch-filter-09am/docs/02-results.md`/`README.md` and
`odd/tasks/crt-fvg-touch-filter-09am.md` (commit `10ebe95`), verified against the saved session
artifacts before editing, before any work on this new lab began.

## Scope decision

Control reused by IMPORTING `research/crt-persistent-1d-bias-09am/pcrt/session.py`'s
`evaluate_session_arm_b`, never copied. The prior lab's own 739/736/3 baseline is re-derived from
its own saved artifacts (never re-run) as this lab's own starting reconciliation point.

## Tasks

- [x] T1 (S0-S11) — pre-register protocol. Route: inline. Commit `4eaf930`.
- [x] T2 (S11) — synthetic unit tests (age cutoff inclusive/exclusive, data-gap-safe age counting,
  location eligibility + the three descriptive categories, newest-per-timeframe selection,
  opening-inside-a-zone exit+re-entry, the other-zone escape, order recording, no-rescue), fixed
  before real data. Route: inline. 15 tests, all passing.
- [x] T3 — implement `fvgsel/zones.py` (age, location, selection, touch state machine) and
  `fvgsel/session.py` (control + gate) until T2 passes. Route: inline. Real D1 close-timestamp
  bug found and fixed via T6's own check, commit `c0d3840`.
- [x] T4 — reconcile Control (299/1/+0.53R) and the prior lab's own 739/736/3 baseline before
  computing anything new. Route: inline. Both reconciled exactly against real data.
- [x] T5 — run Variant on real EURUSD/USDCAD/AUDUSD data, full available history. Route: inline.
  Reaches the same 739-session population; 139 pass, 600 fail; 0 reconciliation mismatches
  against Control on the 139 passing sessions.
- [x] T6 (S8) — chart-selection validation against the two reviewed EURUSD replays (forced
  direction), with charts. Route: inline. Both replays matched exactly (after the T3 bugfix).
- [x] T7 (S9) — staged descriptive breakdown (unrestricted -> age limit -> newest-per-timeframe ->
  location -> fresh-touch). Route: inline. Age limit is by far the biggest driver (99.6% -> 43.0%);
  one pre-registered S9 expectation (newest-per-timeframe "changes nothing") was empirically wrong
  by 62 sessions, corrected in `docs/02-results.md` rather than re-litigated here.
- [x] T8 (S10) — paired comparison (primary metric, date-block bootstrap), excluded-filled-trade R
  reported separately from zero-R rejections, totals by instrument/year. Route: inline. Point
  estimate -12.88R total R difference, 95% CI [-65.36R, +37.65R]; 250 excluded filled trades worth
  +12.88R, 350 zero-R rejections, 0 added trades.
- [x] T9 — dated charts (retained + rejected setup). Route: inline.
- [x] T10 — write `docs/02-results.md` with the two closing questions (did the mechanical rule
  select the zones Josué would have marked; what happened to the trades when only those zones
  counted). Both answered: yes exactly (both replays); the gate removed value without adding any.

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`).
- **L2**: all tasks complete. Full report at `docs/02-results.md`. Test suite (15 tests) and
  `lint-imports` (11 contracts) both green before the closing commit.
