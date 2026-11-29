# Raza H4 FVG Setup + Mado Model-1 M15 Entry — 9AM Session Variant

A new, explicitly authorized research variant (see `docs/00-checkpoint-and-scope.md` for why this
departs from every prior unit's "no new strategy construction" boundary): after a 9AM NY H4 candle
sweeps one side of the preceding H4 range into a known fair-value gap and closes back inside, does
a fresh M15 Model-1 setup (searched only from 13:00 NY onward, direction fixed by a daily-bias
filter) offer an executable entry toward the opposite side?

**Kept entirely separate** from `research/loss-pattern-discovery/` and
`research/raza-crt-candle2-9am/` -- its own protocol, its own results, its own test suite, reusing
the production D3/C2 pipeline's own functions (never a new price formula) read-only.

## Status

Analysis complete, **corrected** (Protocol Amendment 1, `docs/05-...`): review found the original
run's session denominator counted weekend NY calendar dates, and its daily-candle-pair selection
subtracted fixed calendar days instead of stepping to trading-day candles, forcing every Monday
and Tuesday into `MISSING_DATA` -> `NO_DAILY_BIAS`. See `docs/06-corrected-results-report.md` for
the corrected funnel, reconciliation (zero unexplained differences from the baseline), and report.
`docs/02-results.md` remains the original, uncorrected report, preserved for reference alongside
commit `7e60f96`. **Headline finding is qualitatively unchanged**: the sequence remains extremely
restrictive (the daily-bias/H4-close rules, not the calendar, drive the remaining scarcity), the
corrected sample (25 trades, up from 12) is still too small for a statistical conclusion, and the
pooled result still depends entirely on one outlier trade.

## Layout

```
research/raza-h4-fvg-9am-variant/
  README.md
  docs/
    00-checkpoint-and-scope.md   verified checkpoint + explicit new-scope authorization record
    01-protocol.md               pre-registered decision sequence + outcome taxonomy
    02-results.md                the ORIGINAL results report (uncorrected, preserved for reference)
    03-technical-checkpoint.md   the ORIGINAL technical checkpoint
    04-commit-record.md          the ORIGINAL commit record
    05-calendar-correction-protocol-amendment.md   Amendment 1: the two calendar fixes, pre-registered
    06-corrected-results-report.md                 the CORRECTED results report + reconciliation
  raza_h4fvg/                   candles.py (generic bucket/sweep-close reconstruction),
                                 trading_calendar.py (Amendment 1: scheduled-session + daily-candle
                                 trading-day stepping), daily_bias.py, h4_setup.py, m15_entry.py,
                                 candidate_and_fill.py, orchestrate.py, build_and_save.py
  raza_h4fvg_stats/             report.py (funnel, net R, D3/C2 comparison),
                                 reconcile.py (Amendment 1: before/after funnel + per-date reconciliation)
  tests/                        39 tests (synthetic worked examples + real-data smoke tests)
  artifacts/                    gitignored, regenerable JSON; artifacts/baseline_7e60f96/ preserves
                                 the original (pre-correction) run so both are reproducible
```

## Reproducing

```bash
cd detector && uv sync --extra dev   # once, per worktree
uv run python -m pytest ../research/raza-h4-fvg-9am-variant/tests   # 39 tests

uv run python ../research/raza-h4-fvg-9am-variant/raza_h4fvg/build_and_save.py EURUSD
uv run python ../research/raza-h4-fvg-9am-variant/raza_h4fvg/build_and_save.py USDCAD
uv run python ../research/raza-h4-fvg-9am-variant/raza_h4fvg/build_and_save.py AUDUSD
uv run python ../research/raza-h4-fvg-9am-variant/raza_h4fvg_stats/report.py
uv run python ../research/raza-h4-fvg-9am-variant/raza_h4fvg_stats/reconcile.py   # vs artifacts/baseline_7e60f96/

uv run lint-imports   # from detector/
```

To reproduce the ORIGINAL (uncorrected) run instead: check out commit `7e60f96`, or read the
preserved artifacts directly from `artifacts/baseline_7e60f96/`.

## Read-only boundary

Never writes to, or depends on side effects from: `docs/` (the Mado charters), `detector/`,
`scanner/`, `research/loss-pattern-discovery/`, `research/raza-crt-candle2-9am/`, the original
D3/C2 pipeline, the original historical ledgers, or `audit/trader-algorithm-fidelity/` (untouched,
unrelated to this authorization).
