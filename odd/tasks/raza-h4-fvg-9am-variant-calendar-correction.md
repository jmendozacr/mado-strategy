# Raza H4 FVG + Mado Model-1 9AM variant — calendar correction

Objective: correct two calendar errors in `research/raza-h4-fvg-9am-variant/` (session-denominator includes weekends; daily-candle selection subtracts fixed calendar days instead of trading days, forcing every Monday/Tuesday into `NO_DAILY_BIAS`/`MISSING_DATA`), rerun the same pre-registered variant, reconcile against the published baseline, report. Branch: `research/loss-pattern-discovery`. Baseline: `7e60f96`. Worktree: `D:\Josué\Documents\proyectos\mado-strategy-research-loss-pattern-discovery`.

## Specs

- **S1** — Verify the reviewer's counts against the original artifacts before treating them as true: 13,002 total, 10,638 `NO_DAILY_BIAS`, 3,714 weekend records, 5,683 `MISSING_DATA`, all 1,857 Mondays + all 1,857 Tuesdays among them.
- **S2** — Commit a protocol amendment (before touching corrected trade outcomes) defining: scheduled 09:00 NY session, the 17:00-NY-close daily candle, weekend/holiday/DST/incomplete-history handling, the calendar source/coverage, explicit quantified unresolved-calendar-date handling.
- **S3** — Failing tests first: ordinary Monday (candles close Fri/Thu 17:00 NY), ordinary Tuesday (Mon/Fri 17:00 NY), Sat/Sun produce zero scheduled sessions, a DST-transition weekend preserves correct local close/UTC offset, a genuine missing M15 bar stays detectable.
- **S4** — Fix both calendar errors only; keep H4 sweep/FVG/close-inside, fresh post-13:00 M15 Model-1, 15:00 deadline, invalidation, RR floor, sizing, fills, exits, costs unchanged. No forward-carrying of bias.
- **S5** — Rerun EURUSD/USDCAD/AUDUSD full history. Before/after table: calendar dates, scheduled sessions, evaluable sessions, calendar uncertainties, missing-data exclusions, valid no-bias sessions, qualifying H4 setups, executions. Net R per qualifying setup and per instrument-year, explicit denominators.
- **S6** — Reconcile union of (instrument, NY session date) both runs; first divergent stage per changed date; trade-by-trade comparison for trades in both runs. Account for all 12 original trades including EURUSD 2015-10-28 +11.68R; sensitivity with/without it if it survives.
- **S7** — Report: how much scarcity was calendar-driven; largest remaining attrition stage among evaluable sessions; apply the original small-sample rule to the corrected population.
- **S8** — Keep amendment/implementation/tests/report inside `research/raza-h4-fvg-9am-variant/`; preserve `7e60f96` as reference; run tests + lint-imports; commit + push to `origin/research/loss-pattern-discovery`.

## Tasks

- [x] T1 — route: inline. Locate checkout (existing worktree, clean, pinned at `7e60f96`), verify baseline, back up gitignored baseline artifacts, verify S1's counts directly. DONE, see L1.
- [x] T2 — route: inline. Write protocol amendment doc, commit alone (S2). DONE, commit `21a1e7a`.
- [x] T3 — route: inline. Failing tests for S3 (calendar module + daily_bias + orchestrate weekend skip). DONE, see L2. RED confirmed: 7 failed, 30 passed.
- [x] T4 — route: inline. Implement calendar fix (S4), make tests pass, run full suite + lint-imports. DONE, see L2/L3. GREEN: 39 passed, 11/11 contracts kept. Commit `495c2a8`.
- [x] T5 — route: inline. Rerun 3 symbols, regenerate report. DONE, see L3. Found and fixed a self-inflicted bug first (module named `calendar.py` shadowed stdlib `calendar`, broke all 3 reruns) before trusting results.
- [x] T6 — route: inline. Reconciliation script + before/after tables (S5/S6). DONE, see L3. Zero unexplained differences.
- [x] T7 — route: inline. Final report doc (S7), commit, push. DONE, see L3. Commit `7661d06`; push pending.

## Log

- **L1** (2026-11-28) — User's original request verbatim: see conversation turn requesting continuation of `research/raza-h4-fvg-9am-variant/` calendar correction on `research/loss-pattern-discovery`, baseline `7e60f96`.
  - Found existing worktree at `D:\Josué\Documents\proyectos\mado-strategy-research-loss-pattern-discovery`, branch `research/loss-pattern-discovery`, clean, `HEAD == origin == 7e60f96`. No stash/uncommitted work specific to it.
  - Verified `orchestrate.py::run_symbol` enumerates every calendar day (incl. weekends) as a session; `daily_bias.py::daily_bias_for_session` subtracts fixed 2/3 *calendar* days from `session_date`, landing on Sat/Sun for every Monday/Tuesday session date.
  - Verified reviewer's counts directly against `artifacts/h4fvg_sessions_*.json`: total 13,002, `NO_DAILY_BIAS` 10,638, weekend records 3,714, `MISSING_DATA` 5,683 (of which exactly 1,857 Mondays + 1,857 Tuesdays) — all confirmed exact matches.
  - No formal FX holiday calendar exists in the repo. `audit/trader-algorithm-fidelity/engine.py::is_forex_weekend_ny` documents the project's standing convention (Fri 17:00 NY → Sun 17:00 NY closure, "no charter defines this boundary") but that area is explicitly scoped read-only/untouched by this experiment's own `00-checkpoint-and-scope.md`. Decision: reimplement the same convention locally in a new `raza_h4fvg/calendar.py`, cited as precedent, rather than import across that boundary.
  - Confirmed by hand-trace: corrected candle-stepping arithmetic is a no-op for Wed/Thu/Fri session dates (identical to the buggy fixed-offset arithmetic), and only changes Mon/Tue. EURUSD 2015-10-28 (the +11.68R trade) is a Wednesday — expected to reproduce unchanged.
  - Backed up the gitignored baseline artifacts to `artifacts/baseline_7e60f96/` before any rerun.
  - Next: T2 (protocol amendment).

- **L2** (2026-11-28) — Committed the protocol amendment alone (`21a1e7a`). Wrote `raza_h4fvg/calendar.py` (scheduled-session + trading-day-stepping helpers) and failing tests (`test_calendar.py`, extended `test_daily_bias.py`/`test_orchestrate.py`) against the UNFIXED implementation: confirmed RED, 7 failed / 30 passed, exactly the predicted failures (Monday/Tuesday forced to `MISSING_DATA`; a real Saturday appearing in the session denominator). Fixed `daily_bias.py`/`orchestrate.py`, added `raza_h4fvg_stats/reconcile.py`: GREEN, 39 passed, `lint-imports` 11/11 kept. Committed (`495c2a8`).

- **L3** (2026-11-28) — Ran the full 2015+ rerun for EURUSD/USDCAD/AUDUSD: all 3 processes crashed with `AttributeError: module 'calendar' has no attribute 'day_abbr'` — naming the new module `calendar.py` shadowed the stdlib `calendar` module, because running `build_and_save.py` directly puts its own script directory (`raza_h4fvg/`) first on `sys.path`. Renamed to `trading_calendar.py` (`git mv` + reference updates), reverified GREEN (39 passed, 11/11 contracts), reran successfully: EURUSD 7/USDCAD 10/AUDUSD 8 entered (25 total, up from 12). Ran `raza_h4fvg_stats/reconcile.py`: **zero unexplained differences** over the full `(instrument, date)` union — 3,714 weekend records removed, 3,653 Monday/Tuesday sessions corrected, 5,635 unchanged, 0 unexplained. Fixed a dead `scheduled_only` parameter in `reconcile.py` (never read) while there, added `funnel_by_instrument`/`entered_trades` helpers. Verified all 12 original trades reproduce exactly (including EURUSD 2015-10-28 +11.68R), 13 new trades all on Monday/Tuesday. Ran the worked real-Monday/Tuesday example (EURUSD 2017-03-06/07) for `docs/06`. Wrote `docs/06-corrected-results-report.md`, updated `README.md`. Final suite: 39 passed, 11/11 contracts kept. Committed (`7661d06`). Next: push to `origin/research/loss-pattern-discovery`.
