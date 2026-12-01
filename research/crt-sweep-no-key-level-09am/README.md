# Directional H4 Sweep, No Key Level, 09:00 NY Session

A new, isolated lab on `research/loss-pattern-discovery`: does removing the key-level requirement
from the 9AM recipe, and replacing "wait for the H4 candle to close back inside" with "start
looking for Model-1 confirmation as soon as the 09:00 H4 candle sweeps the 05:00 candle's relevant
edge, intrabar," change anything? See `docs/01-protocol.md` for the full pre-registered decision
sequence, including why this does **not** attempt a key-level Arm-A/Arm-B comparison (no existing
comparator holds the sequence constant), and the paired 2D/3D daily-bias-fallback amendment it
also runs.

## Status

Protocol pre-registered, `docs/01-protocol.md`, before any outcome is computed.

## Layout

```
research/crt-sweep-no-key-level-09am/
  README.md
  docs/
    01-protocol.md         pre-registered protocol (main experiment + 2D/3D amendment)
    02-results.md          (added once real-data outcomes are computed)
  nkl/                     daily_bias_1d (reused from raza_h4fvg), bias_htf (2D/3D, S10-S12),
                           h4_sweep.py (S2-S5), session.py (S6-S7 orchestration per session),
                           orchestrate.py, build_and_save.py
  nkl_stats/               report.py (funnel, net R, S8), compare_versions.py (S13-S14 paired bootstrap)
  tests/                   synthetic worked examples (fixed before real data), real-data smoke tests
  artifacts/               gitignored, regenerable JSON
```

## Reproducing

```bash
cd detector && uv sync --extra dev   # once, per worktree
uv run python -m pytest ../research/crt-sweep-no-key-level-09am/tests

uv run python ../research/crt-sweep-no-key-level-09am/nkl/build_and_save.py EURUSD
uv run python ../research/crt-sweep-no-key-level-09am/nkl/build_and_save.py USDCAD
uv run python ../research/crt-sweep-no-key-level-09am/nkl/build_and_save.py AUDUSD
uv run python ../research/crt-sweep-no-key-level-09am/nkl_stats/report.py
uv run python ../research/crt-sweep-no-key-level-09am/nkl_stats/compare_versions.py

uv run lint-imports   # from detector/
```

## Read-only boundary

Never writes to, or depends on side effects from: `docs/` (the Mado charters), `detector/`,
`scanner/`, `audit/`, `research/loss-pattern-discovery/` (phases 1-11), `research/raza-crt-candle2-9am/`,
`research/raza-9am-intrabar-model1/`, `research/raza-h4-fvg-9am-variant/`. Imports pure functions
from `raza_h4fvg` and `causal_intrabar`/`causal_anchor_v2`/`detector` read-only, never re-runs or
mutates any of their own side-effecting scripts or artifacts.
