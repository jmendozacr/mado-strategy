# FVG Touch Filter on the Persistent 1D CRT Strategy

A new, isolated lab on `research/loss-pattern-discovery`, starting from the corrected persistent-
CRT experiment at `4ad1530`. Tests whether requiring price to touch a pre-marked daily or H4 fair
value gap, known by 09:00, before a Model-1 entry can be authorized improves the 09:00 strategy
when the persistent daily CRT already supplies direction. See `docs/01-protocol.md` for the full
pre-registered rule, including the two fidelity checks against Josué's own reviewed replays (both
exact matches) and every operational choice the existing FVG implementation leaves open.

## Status

Complete. `docs/01-protocol.md` (pre-registered before any outcome), `docs/02-results.md`
(real-data results).

Headline: both of Josué's reviewed replays reproduced exactly. The paired performance question is
NOT answered by this run — the FVG-touch gate passes 99.6% of reachable sessions (736/739,
corrected — an earlier arithmetic slip read 733/736)
because the no-expiry, any-known-zone, no-distance-limit eligibility rule (reused verbatim,
distance optimization explicitly out of scope) accumulates thousands of zones per instrument over
a decade. Net R, win rate, and drawdown are identical between Control and Variant; 95% paired CI
is [0.0, 0.0]. Largest remaining limitation: this establishes that THIS specific rule does
nothing, not whether a more selective (recency/proximity-constrained) version would help.

## Layout

```
research/crt-fvg-touch-filter-09am/
  README.md
  docs/
    01-protocol.md         pre-registered protocol + fidelity checks
    02-results.md          (added once real-data outcomes are computed)
  fvgf/                    zones.py (D1/H4 FVG construction + known-by-09:00 + touch scan),
                           session.py (control + FVG-gate evaluator), orchestrate.py,
                           build_and_save.py
  fvgf_stats/              report.py, compare_versions.py, charts.py
  charts/                  retained/rejected setup charts
  tests/                   synthetic worked examples (S8), fixed before real data
  artifacts/               gitignored, regenerable JSON
```

## Reproducing

```bash
cd detector && uv sync --extra dev
uv run python -m pytest ../research/crt-fvg-touch-filter-09am/tests

uv run python ../research/crt-fvg-touch-filter-09am/fvgf/build_and_save.py EURUSD
uv run python ../research/crt-fvg-touch-filter-09am/fvgf/build_and_save.py USDCAD
uv run python ../research/crt-fvg-touch-filter-09am/fvgf/build_and_save.py AUDUSD
uv run python ../research/crt-fvg-touch-filter-09am/fvgf_stats/report.py
uv run python ../research/crt-fvg-touch-filter-09am/fvgf_stats/compare_versions.py
uv run python ../research/crt-fvg-touch-filter-09am/fvgf_stats/charts.py

uv run lint-imports   # from detector/
```

## Read-only boundary

Never writes to, or depends on side effects from: `detector/`, `audit/`,
`research/crt-persistent-1d-bias-09am/` (control reused by import), `research/crt-sweep-
no-key-level-09am/`, `research/raza-h4-fvg-9am-variant/`, `research/loss-pattern-discovery/`
(phases 1-11), `research/raza-crt-candle2-9am/`, `research/raza-9am-intrabar-model1/`.
