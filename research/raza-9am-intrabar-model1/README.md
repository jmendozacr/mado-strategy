# Raza 9AM Intrabar Model-1 — Confirming-Bar Close-Gate Experiment

A new, separate research experiment (see `docs/00-checkpoint-and-scope.md` for its explicit
authorization): among the original 9AM D3/C2 intrabar causal confirmations, does requiring the
CONFIRMING M15 bar's own close to sit strictly inside the 05:00-09:00 NY reference range improve
net R per original opportunity?

**Kept entirely separate** from `research/loss-pattern-discovery/`, `research/raza-crt-candle2-9am/`,
and `research/raza-h4-fvg-9am-variant/` -- its own protocol, its own results, its own test suite,
reusing the production D3/C2 pipeline's own functions (never a new price formula) read-only.

## Status

Protocol pre-registered (`docs/01-protocol.md`). Implementation, run, and report in progress.

## Layout

```
research/raza-9am-intrabar-model1/
  README.md
  docs/
    00-checkpoint-and-scope.md   verified checkpoint + explicit new-scope authorization record
    01-protocol.md              pre-registered population/gate/metric/reconciliation plan
    02-results-report.md        the full results report (once computed)
    03-technical-checkpoint.md  technical checkpoint
  raza_9am_model1/               pipeline.py (Arm A/B signal classification + resolution),
                                 build_and_save.py (per-symbol orchestration),
                                 ledger_reconcile.py (join against the real ledger)
  raza_9am_stats/                report.py (funnel, decomposition, bootstrap CI)
  tests/                         synthetic worked examples + real-data smoke/reconciliation tests
  artifacts/                    gitignored, regenerable JSON
```

## Reproducing

```bash
cd detector && uv sync --extra dev   # once, per worktree
uv run python -m pytest ../research/raza-9am-intrabar-model1/tests

uv run python ../research/raza-9am-intrabar-model1/raza_9am_model1/build_and_save.py EURUSD
uv run python ../research/raza-9am-intrabar-model1/raza_9am_model1/build_and_save.py USDCAD
uv run python ../research/raza-9am-intrabar-model1/raza_9am_model1/build_and_save.py AUDUSD
uv run python ../research/raza-9am-intrabar-model1/raza_9am_stats/report.py

uv run lint-imports   # from detector/
```

## Read-only boundary

Never writes to, or depends on side effects from: `docs/` (the Mado charters), `detector/`,
`scanner/`, `audit/2026-11-17-causal-lookahead-audit/`, `research/loss-pattern-discovery/`,
`research/raza-crt-candle2-9am/`, `research/raza-h4-fvg-9am-variant/`, the original D3/C2 pipeline,
the original historical ledgers, or `audit/trader-algorithm-fidelity/` (untouched, unrelated to
this authorization).
