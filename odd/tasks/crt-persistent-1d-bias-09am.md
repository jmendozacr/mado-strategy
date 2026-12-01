# crt-persistent-1d-bias-09am

Branch: `research/loss-pattern-discovery` (worktree: `mado-strategy-research-loss-pattern-discovery`).
New isolated lab: `research/crt-persistent-1d-bias-09am/`, starting from the published
no-key-level experiment at `5e38ba0`. Test runner: `cd detector && uv run python -m pytest
../research/crt-persistent-1d-bias-09am/tests`; import-layering: `cd detector && uv run
lint-imports`.

## Specs

- **S1 (user request, verbatim)**: "Continue the research on `research/loss-pattern-discovery`.
  Start from the published no-key-level experiment at `5e38ba0`. Create a separate research
  directory for this comparison and preserve the previous experiment and production code.
  Research question: Does the existing 09:00 New York strategy better reflect Josué's trading
  decisions when a daily CRT remains active until its target is touched or a daily close
  invalidates it? Compare the existing rolling daily bias against persistent 1D bias. Both arms
  use the same no-key-level H4 sweep and M15 Model-1 setup. Leave 2D/3D fallback, Quarterly
  Theory, SMT and new entry filters outside this experiment." Full brief (the confirmed rule,
  competing-CRT handling, paired-comparison design, pre-registration/reporting requirements)
  carried verbatim into `research/crt-persistent-1d-bias-09am/docs/01-protocol.md` S0-S12.

## Scope decision

Arm A is reproduced by IMPORTING `research/crt-sweep-no-key-level-09am/nkl/session.py`'s
`evaluate_session` and `raza_h4fvg.daily_bias.daily_bias_for_session` unmodified (never copied),
so reproduction is exact by construction, verified against the published 246/+43.53R artifact
rather than assumed. No existing project rule resolves competing/overlapping daily CRTs (checked,
cited in `docs/01-protocol.md` S0) — this task tracks every live CRT explicitly rather than
inventing a "newest wins" selection, per the user's explicit instruction.

## Tasks

- [ ] T1 (S0-S12) — pre-register protocol. Route: inline.
- [ ] T2 (S11) — synthetic unit tests (persistence across neutral day/weekend, overnight target
  touch, wick-vs-close invalidation, exact boundary, target-before-confirmation, overlapping
  CRTs, missing data), fixed before real data. Route: inline.
- [ ] T3 (S1-S8) — implement `pcrt/daily_crt_lifecycle.py` (formation, resolution, liveness query)
  and `pcrt/session.py` (Arm B evaluator with the S6 confirmation-time re-check) until T2 passes.
  Route: inline.
- [ ] T4 — reconcile Arm A reproduction against the published `research/crt-sweep-no-key-level-09am`
  artifacts (246 closed trades, +43.53R) before trusting any Arm B number. Route: inline.
- [ ] T5 — run Arm A/B on real EURUSD/USDCAD/AUDUSD data, full available history. Route: inline.
- [ ] T6 (S9) — classification-change transition matrix, CRT-completes-before-confirmation counts,
  overlap/conflict counts, state_uncertain counts — computed and reported BEFORE any P&L. Route:
  inline.
- [ ] T7 (S9.4, S12) — trace representative dated cases candle-by-candle; render charts. Route:
  inline.
- [ ] T8 (S10) — paired comparison: primary metric + unambiguous-subset metric, date-block
  bootstrap, shared/added/removed/changed trade breakdown, totals by instrument/year. Route:
  inline.
- [ ] T9 — write `docs/02-results.md` with the two closing questions (how often the rolling rule
  classified a still-live CRT as neutral; what the paired evidence says about the trading effect
  of preserving that bias).

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`).
