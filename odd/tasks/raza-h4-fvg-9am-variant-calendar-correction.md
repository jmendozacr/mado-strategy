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
- [ ] T2 — route: inline. Write protocol amendment doc, commit alone (S2).
- [ ] T3 — route: inline. Failing tests for S3 (calendar module + daily_bias + orchestrate weekend skip).
- [ ] T4 — route: inline. Implement calendar fix (S4), make tests pass, run full suite + lint-imports.
- [ ] T5 — route: inline (rerun is 3 single-process full-history runs, same pattern as the original; not delegated — no independent-unit reason fires). Rerun 3 symbols, regenerate report.
- [ ] T6 — route: inline. Reconciliation script + before/after tables (S5/S6).
- [ ] T7 — route: inline. Final report doc (S7), commit, push.

## Log

- **L1** (2026-11-28) — User's original request verbatim: see conversation turn requesting continuation of `research/raza-h4-fvg-9am-variant/` calendar correction on `research/loss-pattern-discovery`, baseline `7e60f96`.
  - Found existing worktree at `D:\Josué\Documents\proyectos\mado-strategy-research-loss-pattern-discovery`, branch `research/loss-pattern-discovery`, clean, `HEAD == origin == 7e60f96`. No stash/uncommitted work specific to it.
  - Verified `orchestrate.py::run_symbol` enumerates every calendar day (incl. weekends) as a session; `daily_bias.py::daily_bias_for_session` subtracts fixed 2/3 *calendar* days from `session_date`, landing on Sat/Sun for every Monday/Tuesday session date.
  - Verified reviewer's counts directly against `artifacts/h4fvg_sessions_*.json`: total 13,002, `NO_DAILY_BIAS` 10,638, weekend records 3,714, `MISSING_DATA` 5,683 (of which exactly 1,857 Mondays + 1,857 Tuesdays) — all confirmed exact matches.
  - No formal FX holiday calendar exists in the repo. `audit/trader-algorithm-fidelity/engine.py::is_forex_weekend_ny` documents the project's standing convention (Fri 17:00 NY → Sun 17:00 NY closure, "no charter defines this boundary") but that area is explicitly scoped read-only/untouched by this experiment's own `00-checkpoint-and-scope.md`. Decision: reimplement the same convention locally in a new `raza_h4fvg/calendar.py`, cited as precedent, rather than import across that boundary.
  - Confirmed by hand-trace: corrected candle-stepping arithmetic is a no-op for Wed/Thu/Fri session dates (identical to the buggy fixed-offset arithmetic), and only changes Mon/Tue. EURUSD 2015-10-28 (the +11.68R trade) is a Wednesday — expected to reproduce unchanged.
  - Backed up the gitignored baseline artifacts to `artifacts/baseline_7e60f96/` before any rerun.
  - Next: T2 (protocol amendment).
