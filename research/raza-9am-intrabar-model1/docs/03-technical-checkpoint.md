# Technical Checkpoint

## Checkpoint

- Starting SHA: `280c6d5` (branch `research/loss-pattern-discovery`, clean at start).

## Files created

- `docs/00-checkpoint-and-scope.md`, `docs/01-protocol.md`, `docs/02-results-report.md`, this file.
- `raza_9am_model1/pipeline.py` -- close-position classification (confirming M15 bar vs. the
  05:00-09:00 NY reference range, `1e-9` tolerance), primary-vs-boundary cohort split, the
  dedup-interaction check, and the per-symbol Arm A/B run (reuses `run_d1_d2_d3.run_d_c2`,
  `backtest.population.build_stage6_population`, `causal_intrabar.fill_pass_c`, `backtest.
  simulate._resolve_exits` byte-for-byte unmodified).
- `raza_9am_model1/build_and_save.py` -- per-symbol orchestration, full 2015+ history.
- `raza_9am_model1/ledger_reconcile.py` -- population/boundary-cohort/ledger-join reconciliation.
- `raza_9am_model1/run_reconciliation.py` -- runs the reconciliation requirement, saves
  `artifacts/reconciliation.json`.
- `raza_9am_stats/report.py` -- funnel, decomposition, block-bootstrap CI.
- `tests/` -- 32 tests (synthetic unit tests for classification/dedup-interaction/decomposition/
  reconciliation logic, plus 2 real-data smoke tests).

## Verified, not assumed

- The published 9AM D3/C2 baseline counts (3,311/1,806/1,427/1,424/3) reproduce EXACTLY from this
  experiment's own independent call sequence into the real pipeline.
- `research/raza-crt-candle2-9am`'s own 232-confirmed/119-filled thirteen-oclock population
  reproduces EXACTLY as this experiment's boundary cohort -- confirmed directly, not assumed from
  the fact that both gates reduce to the same close value for that cohort.
- Zero mismatches joining Arm A's 1,427 filled signals against the real ledger
  (`trades_d3_c2_2015plus_run2.csv`) by `stable_id`, on outcome and `r_multiple`.
- The dedup-interaction risk the protocol flagged (filtering before `build_stage6_population`'s own
  dedup step changing which signal becomes eligible) was checked directly across all 3,311
  confirmed signals and found to occur zero times in this population -- no two confirmed 9AM
  signals ever share a `(anchor_index, direction, entry_price, entry_type)` dedup key.
- `order_placed_ts` never exceeds `h4_close_available_ts` (13:00 NY) for any of the 3,311 confirmed
  signals -- the `after_13_anomaly` cohort is empty, consistent with the 9AM confirmation window's
  own construction (`new_9am_window_fns` ends exactly at true 13:00 NY).
- No `MISSING_OR_INCOMPLETE` reference candle occurs across the full population -- the 05:00-09:00
  NY reference candle is always complete by the time a 9AM trigger can activate.

## Counts (full 2015+ history, 3 pairs)

3,311 confirmed; primary population 3,079, boundary cohort 232. Primary: Arm A total R +50.51
(1,306 closed, 37.7% win rate), Arm B total R +36.75 (630 closed, 40.0% win rate). Paired diff
(B-A): -0.0045R/confirmation, 95% CI [-0.031, +0.023] (n=3,077 pairs, 2,075 date-blocks). Boundary:
Arm A +18.99 (118 closed), Arm B +23.14 (28 closed); paired diff +0.0179R/confirmation, 95% CI
[-0.156, +0.170] (n=231, 218 date-blocks).

## Tests

32 tests, all passing: `test_pipeline_classification.py` (9), `test_dedup_interaction.py` (4),
`test_report.py` (9), `test_ledger_reconcile.py` (7), `test_pipeline_real_data.py` (2, real-data
smoke tests, EURUSD 2015 H1 -- taxonomy invariants + the Arm-A/Arm-B candidate-superset relationship
modulo dedup rescues). `lint-imports` (run from `detector/`): 11/11 contracts kept, 0 broken.

## Reproduction commands

See `README.md`.

## Limitations (stated, not hidden)

- **Both the primary and boundary-cohort paired-difference CIs cross zero** -- neither supports a
  confident directional claim; the primary population's point estimate and every descriptive total
  (total R, by-instrument, decomposition sums) agree in sign (negative for B) but the uncertainty
  is wide relative to that point estimate.
- 2015-2026 remains previously examined by this lab's own phases and by `research/raza-crt-
  candle2-9am`'s own prior units -- this is an exploratory historical comparison, not an
  out-of-sample validation.
- No RR/SL/TP/cost parameter search was performed -- every baseline parameter is reused unchanged
  from the real D3/C2 config.
- No detector/scanner change, no live order submission, no adoption recommendation.
- The `UNAFFECTED` decomposition category includes one signal still open in BOTH arms (a minor,
  logged interpretive gap in the pre-declared taxonomy -- see `docs/02-results-report.md` Section
  5's own note); it does not affect the primary paired-difference sum, which excludes it like every
  other open-involving pair.

## Commits

See the top-level reply for exact SHAs.

## Final recommendation

Given the small, zero-crossing effect for the primary population and the inconclusive boundary-
cohort result (consistent with the prior unit's own finding), any further investment in this
specific gate should first ask whether a less restrictive close-proximity rule (e.g. a tolerance
band rather than a strict inside/outside test) or a different reference range is worth testing --
but that is a scope decision for review, not something this report recommends unilaterally.
