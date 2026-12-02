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

- [x] T1 (S0-S12) — pre-register protocol. Route: inline. **DONE** (`6e88d9b`).
- [x] T2 (S11) — synthetic unit tests (persistence across neutral day/weekend, overnight target
  touch, wick-vs-close invalidation, exact boundary, target-before-confirmation, overlapping
  CRTs, missing data), fixed before real data. Route: inline. **DONE** — 22 tests (`6474b67`).
- [x] T3 (S1-S8) — implement `pcrt/daily_crt_lifecycle.py` (formation, resolution, liveness query)
  and `pcrt/session.py` (Arm B evaluator with the S6 confirmation-time re-check) until T2 passes.
  Route: inline. **DONE** (`6474b67`).
- [x] T4 — reconcile Arm A reproduction against the published `research/crt-sweep-no-key-level-09am`
  artifacts (246 closed trades, +43.53R) before trusting any Arm B number. Route: inline.
  **DONE** — every substantive field matched exactly across all 9,288 sessions; pooled 246/+43.53R
  reproduced exactly; only a cosmetic bookkeeping label differed (fixed, `80cb279`).
- [x] T5 — run Arm A/B on real EURUSD/USDCAD/AUDUSD data, full available history. Route: inline.
  **DONE** — background runs, all 3 symbols.
- [x] T6 (S9) — classification-change transition matrix, CRT-completes-before-confirmation counts,
  overlap/conflict counts, state_uncertain counts — computed and reported BEFORE any P&L. Route:
  inline. **DONE** — 22.4% of sessions change classification; 3 CRT-completes-before-confirmation
  hits (rare); 606 opposing-direction conflicts (6.5%), 507 same-direction overlaps.
- [x] T7 (S9.4, S12) — trace representative dated cases candle-by-candle; render charts. Route:
  inline. **DONE** — both required cases found and charted; 72/606 conflicts would change the
  trade, 5 sampled and charted (`80cb279`).
- [x] T8 (S10) — paired comparison: primary metric + unambiguous-subset metric, date-block
  bootstrap, shared/added/removed/changed trade breakdown, totals by instrument/year. Route:
  inline. **DONE** — point estimate B-A = -42.99R (full population), -53.65R (unambiguous
  subset, corrected T10); both 95% CIs exclude zero.
- [x] T9 — write `docs/02-results.md` with the two closing questions. Route: inline. **DONE**
  (corrected, T10).
- [x] T10 (post-publication correction) — `common_evaluable_sessions`'s unambiguous subset
  excluded only `CRT_DIRECTION_CONFLICT`, missing the `state_uncertain` exclusion S10 also
  requires. Fixed (regression test added), artifact regenerated, report corrected: unambiguous
  subset is 8,594 sessions (was 8,665), point estimate -53.65R (was -54.87R), 95% CI
  [-93.59, -12.14] (was [-94.66, -12.61]) — substantive conclusion unchanged. Added by-outcome
  breakdowns of the 59 removed and 113 added sessions; reported the classification-change count
  against both denominators (12.3% of 9,115 / 18.1% of 6,194), reframed as a disagreement between
  bias definitions rather than an error. Every other number re-checked against its own table and
  reproduced exactly. Route: inline. **DONE** (`7a11f93`).

**Closed.** Persisting the 1D CRT bias disagrees with the rolling rule's neutral/directional read
on 12.3% of compared sessions (18.1% of the rolling rule's own neutral sessions), but the paired
trading-effect evidence is negative and reasonably well identified: both the full-population and
unambiguous-subset 95% CIs for B-A lie entirely below zero. Net R falls from +43.53R to +0.53R,
win rate from 41.1% to 36.1%, drawdown rises from 19.81R to 21.83R — driven by 113 new
net-losing sessions (-21.37R) and 59 blocked net-winning sessions (-21.62R foregone).

## Log

- **L1** (verbatim, user's original request): see S1 above (full text reproduced in
  `docs/01-protocol.md`).
