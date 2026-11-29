# Raza 9AM intrabar Model-1 confirming-bar close-gate experiment

Objective: new, separate experiment in `research/raza-9am-intrabar-model1/` testing whether
requiring the CONFIRMING M15 bar's own close to sit strictly inside the 05:00-09:00 NY reference
range improves net R per original D3/C2 9AM confirmation, vs. the unmodified control. Branch:
`research/loss-pattern-discovery`. Checkpoint: `280c6d5`. Worktree:
`D:\Josué\Documents\proyectos\mado-strategy-research-loss-pattern-discovery`.

## Specs

- **S1** — Control = unmodified D3/C2 9AM pipeline (`run_d1_d2_d3.run_d_c2`, `anchor_source="new"`,
  `windows_9am="new"`, `arm_name="d3_c2"`, same `activation_window_open/close_ts` (11:00 NY
  activation cutoff), same `build_stage6_population`/`fill_pass_c`/`_resolve_exits`). EURUSD/USDCAD/
  AUDUSD, 2015-01-01+.
- **S2** — Variant (Arm B) = same confirmed signals, additionally gated BEFORE
  `build_stage6_population` on: `m15.candles[record.confirmation_index].close` strictly between the
  reference candle's low/high (`1e-9` tolerance, symmetric, same convention as
  `raza-crt-candle2-9am/raza_extract/reference_candle_classification.py`). Boundary (`EXACT_BOUNDARY`)
  rejected in B, reported as its own category. No later bar can rescue a rejected confirmation.
- **S3** — Same signal IDs in both arms (Arm B's input is a strict subset of Arm A's). Primary
  population = confirmations with `order_placed_ts` (== `model1_available_ts`) strictly before
  13:00 NY. Boundary cohort = exactly at 13:00 NY (reported separately; expected to reconcile
  against `raza-crt-candle2-9am/docs/07-08`'s own 232-confirmed/119-filled finding, since for that
  cohort the confirming bar IS the H4 candle's own last bar).
- **S4** — Preserve original sweep-direction treatment (no sweep_side filter), causal-only
  information (reference candle + confirming bar close, both already known at confirmation).
- **S5** — Primary metric: paired net R per original eligible confirmation (B - A), identical
  denominator, 0 for rejected/skipped/unfilled, open trades censored and reported separately.
- **S6** — Verify A reproduces the published D3/C2 9AM baseline (3,311 confirmed / 1,806 candidates
  / 1,427 filled / 1,424 closed / 3 open) before interpreting B; reconcile by stable_id/order/fill
  times/outcomes against `audit/2026-11-17-causal-lookahead-audit/trades_d3_c2_2015plus_run2.csv`
  (filtered to `model=="9am"`). Check whether B's pre-dedup filtering changes which signal wins a
  dedup-key collision in A vs B.
- **S7** — Report: funnel/net-R/win-rate per arm; paired decomposition (losses avoided, gains
  forgone) in counts and R; by-instrument breakdown; 95% CI on the primary paired difference via
  block bootstrap, blocks = whole NY trading dates pooled across all 3 instruments (reuse
  `research/loss-pattern-discovery/stats/bootstrap.py::block_bootstrap_paired_diff_ci` unmodified,
  custom block key = NY date only). Boundary cohort kept separate from the headline result. Two
  price/time traces (one both-arms-accepted, one A-only), selected by a rule fixed before
  inspecting returns.
- **S8** — Keep amendment/implementation/tests/report inside `research/raza-9am-intrabar-model1/`;
  preserve published baselines/production detector/scanner/charters/human pilot untouched; run
  tests + lint-imports; commit + push to `origin/research/loss-pattern-discovery`.

## Tasks

- [x] T1 — route: inline. Verify checkout (clean, pinned at `280c6d5`), confirm target dir absent.
  DONE, see L1.
- [x] T2 — route: delegated (Mapping trigger: pipeline tracing exceeded inline budget). Map the
  D3/C2 9AM pipeline (signal IDs, confirmation-bar semantics, window cutoffs, candidate/fill/trade
  chain, ledger shape, published-baseline provenance). DONE, see L1/L2 — found
  `raza-crt-candle2-9am` sibling experiment already answers the 232/119 citation directly.
- [x] T3 — route: inline. Write protocol doc, commit alone. DONE, commit `626d818`.
- [x] T4 — route: inline. Failing tests first. DONE, see L2 (30 synthetic tests green immediately;
  2 real-data smoke tests found a real bug on first run, see L2).
- [x] T5 — route: inline. Implement pipeline, make tests pass, run full suite + lint-imports. DONE,
  see L2. 32 passed, 11/11 contracts kept. Commit `3f95818`.
- [x] T6 — route: inline. Full-history run, 3 symbols. DONE, see L3.
- [x] T7 — route: inline. Reconciliation against published D3/C2 baseline + real ledger. DONE, see
  L3. Found and fixed a key-shape bug in my own ad-hoc verification script before trusting the
  ledger join (see L3) -- both pipeline-level counts matched before that fix, only the ledger join
  itself was affected.
- [x] T8 — route: inline. Report (funnel, decomposition, bootstrap CI, traces), commit, push. DONE,
  see L3/L4.

## Log

- **L1** (2026-11-29) — User's original request verbatim: see conversation turn requesting a new,
  separate experiment `research/raza-9am-intrabar-model1/` testing a confirming-M15-bar-close gate
  against the D3/C2 9AM control, checkpoint `280c6d5`.
  - Verified worktree: clean, `HEAD == origin == 280c6d5`. Target directory absent.
  - Delegated a read-only explorer to map the D3/C2 9AM pipeline (signal IDs, confirmation-bar
    semantics, 11:00/13:00 NY cutoffs, candidate/fill/trade chain, ledger shape). Found: published
    baseline (3,311/1,806/1,427/1,424/3) is NOT reproducible from `run_d1_d2_d3.py`'s own committed
    CSVs alone (per-model split requires `funnel_reconstruction.py`'s separate reconstruction, since
    `process_arm` pools 1am+9am before writing); confirmed present in
    `research/raza-crt-candle2-9am/artifacts/raza_9am_funnel_and_outcome_report.json` and
    `docs/02-results-and-report.md:32`.
  - Independently read `research/raza-crt-candle2-9am/docs/{01,02,05,06,07,08}` and
    `raza_extract/reference_candle_classification.py` directly: this sibling experiment's own
    "thirteen-oclock" unit (`docs/07`/`docs/08`) is EXACTLY this task's own boundary cohort
    (232 confirmed pooled = 72 EURUSD + 81 USDCAD + 79 AUDUSD, 119 filled) — for a confirmation
    resolving exactly at 13:00 NY, the confirming M15 bar IS the current H4 candle's own last bar,
    so "confirming-bar close" and "H4 candle's own final close" (what `docs/07/08` gates on) are the
    identical value. This task's own primary population (confirmations strictly BEFORE 13:00) is the
    genuinely new question: the H4 candle isn't closed yet at confirmation time for those, but the
    confirming bar's OWN close already is — resolving the causality gap `docs/05`'s correction
    identified ("a prospective rule... requires one only for the ~92% that resolve strictly before
    13:00").
  - Read `run_d1_d2_d3.py` (`run_d_c2`, exact signature), `causal_anchor_v2.py` (`new_9am_window_fns`
    = [09:00, 13:00] NY exactly; `activation_window_open/close_ts` = 11:00 NY activation cutoff,
    injected by the caller), `backtest/population.py` (`build_stage6_population`, `_dedup` keys on
    `(anchor_index, direction, entry_price, entry_type)`, lowest `origin_index` wins), `backtest/
    candidate.py`, `extract/from_causal_lookahead_audit.py` (ledger extractor,
    `trades_d3_c2_2015plus_run2.csv`, columns incl. `stable_id`/`model`/`order_placed_ts`/
    `entry_timestamp_broker`/`outcome`/`r_multiple`), `extract/model1_rejection_diagnostics.py`
    (`run_d_c2_instrumented`, `_window_open_ts_from_stable_id`), `detector/backtest/simulate.py`
    (`Trade`, `_fill_sides`), `detector/entries/model1.py` (`Model1Signal.signal_id` format),
    `detector/alignment/htf_ltf.py` (`AlignedSignal`), `detector/backtest/levels.py` (`entry_price`
    public, needed for the dedup-interaction check without touching private population internals).
  - Confirmed every D3/C2-confirmed 9AM signal has `aligned="aligned"` (hardcoded) and a non-None
    `key_level` by construction, and `status==CONFIRMED` implies `retest_index is not None` and
    `confirmation_type=="purge_engulf"` always (never `"fvg_fill"`) — so `_population_cuts` never
    excludes a D3/C2 confirmed signal; every one of the 3,311 reaches dedup directly, simplifying
    the dedup-interaction check to comparing `(anchor_index, direction, entry_price, entry_type)`
    (computed via the public `backtest.levels.entry_price`) group winners between Arm A's full input
    and Arm B's filtered input, with no private-function imports needed.
  - Confirmed reusable bootstrap primitive: `research/loss-pattern-discovery/stats/
    bootstrap.py::block_bootstrap_paired_diff_ci` already does exactly "resample whole blocks of
    matched (A, B) pairs" — reuse unmodified, passing a custom `block=(ny_date_iso,)` key (not the
    module's own per-instrument `block_key`) to match the user's explicit "whole NY trading dates
    with all three instruments together" blocking requirement (same convention
    `raza-crt-candle2-9am/docs/07` already used for its own analogous 13:00 cohort).
  - Next: T3 (protocol doc).

- **L2** (2026-11-29) — Committed the protocol alone (`626d818`). Scaffolded the experiment
  directory and wrote `pipeline.py` (close-position classification, cohort split, dedup-interaction
  check, Arm A/B run), `ledger_reconcile.py`, `report.py`, and 32 tests. 30 synthetic tests passed
  immediately; the 2 real-data smoke tests failed on first run: `run_c1_c2.load_symbol_data`'s own
  `DATA_DIR` is relative to where that file physically lives on disk (this worktree's checked-out
  `audit/` copy, which has no `data/` next to it -- gitignored, only present in the main worktree).
  Switched to `extract.funnel_reconstruction._load_symbol_data` (the established, cross-worktree-
  aware loader every sibling experiment already uses for exactly this reason). Reran: both smoke
  tests green. Full suite 32 passed, `lint-imports` 11/11 kept. Committed (`3f95818`).

- **L3** (2026-11-29) — Ran the full 2015+ history for EURUSD/USDCAD/AUDUSD (faster than expected,
  no OOM workaround needed beyond the existing one-process-per-symbol pattern). Headline counts
  matched the published baseline on the FIRST run, before any fix: 3,311 confirmed total (1,039 +
  1,202 + 1,070), 232 boundary cohort (72 + 81 + 79), zero dedup collisions, zero
  `MISSING_OR_INCOMPLETE`/`after_13_anomaly` records. Ran an ad-hoc verification script for the
  ledger join and got 100% "missing_from_ledger" -- traced to my own script passing
  `(symbol, stable_id)`-tuple keys into `reconcile_ledger_join`, which expects plain `stable_id`
  keys (matching its own unit tests); `stable_id` already embeds the symbol and is globally unique
  on its own, so flattening the keys was the correct fix, not a change to `reconcile_ledger_join`
  itself. Wrote `run_reconciliation.py` with the fix: population matches exactly, boundary cohort
  matches exactly, ledger join 1,427 checked / 0 mismatches. Ran `raza_9am_stats/report.py`:
  boundary-cohort funnel/decomposition/point-estimate reproduce `raza-crt-candle2-9am/docs/08`'s
  own published numbers exactly (independent cross-validation of both pipelines). Primary
  population: Arm B total R +36.75 vs. Arm A +50.51 (n=3,079 confirmed), paired diff
  -0.0045R/confirmation, 95% CI [-0.031, +0.023] (crosses zero). Computed the two price/time traces
  (EURUSD, first chronologically per category) via a scratch script. Wrote
  `docs/02-results-report.md`, `docs/03-technical-checkpoint.md`, updated `README.md`.

- **L4** (2026-11-29) — Final verification (tests + lint-imports), commit, push. See top-level
  reply for exact SHAs.
