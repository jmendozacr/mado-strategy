# Josué's Two Selected FVG Zones on the Persistent 1D CRT Strategy

A new, isolated lab on `research/loss-pattern-discovery`, starting from the corrected FVG touch
filter experiment at `10ebe95`. Implements Josué's own stated selection rule (most recent
qualifying D1 FVG, most recent qualifying H4 FVG, at most two zones per session, five-session age
limit, direction/location eligibility, no distance buffer) instead of the prior lab's "any known
zone, no expiry" rule, which was found to be nearly vacuous (736/739 reachable sessions passed).
See `docs/01-protocol.md` for the full pre-registered rule, including the two chart-selection
fidelity checks against Josué's own reviewed replays.

## Status

Complete. See `docs/02-results.md` for the full report.

**Headline**: both of Josué's two reviewed zones were reproduced exactly by the mechanical rule
(S8), after catching and fixing a real D1 close-timestamp bug via that same check. Requiring a
fresh touch of one of the two selected zones removed 250 of Control's 300 filled trades
(+12.88R it would otherwise have kept) and added none, keeping only 50 trades that performed
markedly worse on their own (-12.34R net, 30% win rate) — concentrated almost entirely in EURUSD
(17 kept trades, 1 win). Paired point estimate: **-12.88R** (95% bootstrap CI [-65.36R, +37.65R],
does not exclude zero). The five-session age limit, not location eligibility or zone selection,
is by far the biggest driver of this rule's selectivity (99.6% -> 43.0% pass rate on its own).

## Layout

```
research/crt-fvg-selected-zones-09am/
  README.md
  docs/
    01-protocol.md         pre-registered protocol
    02-results.md          (added once real-data outcomes are computed)
  fvgsel/                  zones.py (age limit, location eligibility, newest-per-timeframe
                           selection, opening-inside-a-zone touch state machine),
                           session.py (control + selected-zone gate), orchestrate.py,
                           build_and_save.py
  fvgsel_stats/            report.py, compare_versions.py, staged_breakdown.py, charts.py
  charts/                  retained/rejected setup + the two chart-selection validation charts
  tests/                   synthetic worked examples (S11), fixed before real data
  artifacts/               gitignored, regenerable JSON
```

## Reproducing

```bash
cd detector && uv sync --extra dev
uv run python -m pytest ../research/crt-fvg-selected-zones-09am/tests

uv run python ../research/crt-fvg-selected-zones-09am/fvgsel/build_and_save.py EURUSD
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel/build_and_save.py USDCAD
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel/build_and_save.py AUDUSD
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel_stats/report.py
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel_stats/compare_versions.py
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel_stats/staged_breakdown.py
uv run python ../research/crt-fvg-selected-zones-09am/fvgsel_stats/charts.py

uv run lint-imports   # from detector/
```

## Read-only boundary

Never writes to, or depends on side effects from: `detector/`, `audit/`,
`research/crt-fvg-touch-filter-09am/` (prior baseline, reused via its own saved artifacts, never
re-run), `research/crt-persistent-1d-bias-09am/` (control reused by import),
`research/crt-sweep-no-key-level-09am/`, `research/raza-h4-fvg-9am-variant/`,
`research/loss-pattern-discovery/` (phases 1-11), `research/raza-crt-candle2-9am/`,
`research/raza-9am-intrabar-model1/`.
