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

- [ ] T1 (S0-S11) — pre-register protocol. Route: inline.
- [ ] T2 (S11) — synthetic unit tests (age cutoff inclusive/exclusive, data-gap-safe age counting,
  location eligibility + the three descriptive categories, newest-per-timeframe selection,
  opening-inside-a-zone exit+re-entry, the other-zone escape, order recording, no-rescue), fixed
  before real data. Route: inline.
- [ ] T3 — implement `fvgsel/zones.py` (age, location, selection, touch state machine) and
  `fvgsel/session.py` (control + gate) until T2 passes. Route: inline.
- [ ] T4 — reconcile Control (299/1/+0.53R) and the prior lab's own 739/736/3 baseline before
  computing anything new. Route: inline.
- [ ] T5 — run Variant on real EURUSD/USDCAD/AUDUSD data, full available history. Route: inline.
- [ ] T6 (S8) — chart-selection validation against the two reviewed EURUSD replays (forced
  direction), with charts. Route: inline.
- [ ] T7 (S9) — staged descriptive breakdown (unrestricted -> age limit -> newest-per-timeframe ->
  location -> fresh-touch). Route: inline.
- [ ] T8 (S10) — paired comparison (primary metric, date-block bootstrap), excluded-filled-trade R
  reported separately from zero-R rejections, totals by instrument/year. Route: inline.
- [ ] T9 — dated charts (retained + rejected setup). Route: inline.
- [ ] T10 — write `docs/02-results.md` with the two closing questions (did the mechanical rule
  select the zones Josué would have marked; what happened to the trades when only those zones
  counted).

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`).
