# crt-fvg-touch-filter-09am

Branch: `research/loss-pattern-discovery` (worktree: `mado-strategy-research-loss-pattern-discovery`).
New isolated lab: `research/crt-fvg-touch-filter-09am/`, starting from the corrected
persistent-CRT experiment at `4ad1530`. Test runner: `cd detector && uv run python -m pytest
../research/crt-fvg-touch-filter-09am/tests`; import-layering: `cd detector && uv run
lint-imports`.

## Specs

- **S1 (user request, verbatim, Task 2 of the combined brief)**: "Test the incremental effect of an
  FVG touch... whether requiring a touch of a premarked daily or H4 fair value gap improves the
  09:00 strategy when the daily CRT already supplies direction... Control: the corrected
  persistent Arm B from Task 1... Variant: the identical strategy plus one requirement..." Full
  brief (FVG implementation citation requirement, the two reviewed fidelity replays, the gated
  sequence, what stays fixed, funnel/reconciliation/paired-comparison requirements) carried
  verbatim into `research/crt-fvg-touch-filter-09am/docs/01-protocol.md` S0-S9.

## Scope decision

Control reused by IMPORTING `research/crt-persistent-1d-bias-09am/pcrt/session.py`'s
`evaluate_session_arm_b` and `pcrt/daily_crt_lifecycle.py`, never copied — reconciled against its
own published 299 closed/1 open/+0.53R reference before interpreting any Variant number. FVG
detection reuses `detector/primitives/fvg.py::detect_fvgs` verbatim on two series: the project's
production H4 (same series `raza_h4fvg.orchestrate` already uses) and a newly-built 17:00-NY-close
daily `OHLCSeries` (no existing daily-FVG precedent in this repo; built the same way this research
line already builds daily candles for bias/CRT formation).

## Fidelity checks (completed before any design decision was finalized)

Both of Josué's reviewed replays reproduced EXACTLY by the mechanical rule: EURUSD daily bullish
FVG 1.10349-1.10803 (origin 2016-03-11, known before the 2016-03-14 session) and EURUSD H4 bearish
FVG 1.11242-1.11319 (origin 2019-08-26, known before the 2019-08-27 session). Neither session's
window ever touches its zone, matching Josué's own review. See `docs/01-protocol.md` S2 for full
detail, including the disclosed large known-zone count under the no-expiry convention (does not
change either reviewed decision).

## Tasks

- [ ] T1 (S0-S9) — pre-register protocol, including the fidelity checks. Route: inline.
- [ ] T2 (S8) — synthetic unit tests (gate pass, no zone, zone untouched, touch-after-confirmation,
  same-bar touch, D1/H4/both labelling, CRT-resolved short-circuit, 13:00 boundary), fixed before
  real data. Route: inline.
- [ ] T3 — implement `fvgf/zones.py` (D1/H4 construction, known-by-09:00, touch scan) and
  `fvgf/session.py` (control + FVG gate) until T2 passes. Route: inline.
- [ ] T4 — reconcile every retained trade against the control before trusting any Variant number.
  Route: inline.
- [ ] T5 — run Control/Variant on real EURUSD/USDCAD/AUDUSD data, full available history. Route:
  inline.
- [ ] T6 — funnel (no-zone / zone-untouched / touch-after-confirmation distinguished), paired
  comparison (primary metric, date-block bootstrap), totals by instrument/year. Route: inline.
- [ ] T7 — dated charts (retained + rejected setup, if both exist). Route: inline.
- [ ] T8 — write `docs/02-results.md`: whether the rule reproduced Josué's chart reading (yes,
  both exact) and whether it improved historical performance (the paired result).

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`).
