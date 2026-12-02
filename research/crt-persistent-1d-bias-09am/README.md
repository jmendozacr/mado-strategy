# Persistent 1D CRT Bias vs. Rolling Daily Bias

A new, isolated lab on `research/loss-pattern-discovery`, starting from the published
no-key-level experiment at `5e38ba0`. Compares the existing rolling daily-bias rule (Arm A,
reproduced from `research/crt-sweep-no-key-level-09am` unmodified) against a persistent 1D CRT
that stays active until its target is touched or a completed daily close invalidates it (Arm B).
See `docs/01-protocol.md` for the full pre-registered rule, including the competing-CRT handling
(no "newest wins" invented) and the confirmation-time re-check.

## Status

Complete. `docs/01-protocol.md` (pre-registered before any outcome), `docs/02-results.md`
(real-data results).

Headline: Arm A reconciled exactly against the published no-key-level artifact (246 closed
trades, +43.53R, every substantive field byte-identical). The two bias definitions disagree on
12.3% of all compared sessions (18.1% of the rolling rule's own neutral sessions). But the paired
trading-effect evidence is negative, not inconclusive: net R falls from +43.53R (Arm A) to +0.53R
(Arm B), and both the full-population and unambiguous-subset 95% paired-bootstrap confidence
intervals for B-A (-42.99R and -53.65R respectively) lie entirely below zero.

## Layout

```
research/crt-persistent-1d-bias-09am/
  README.md
  docs/
    01-protocol.md         pre-registered protocol
    02-results.md          (added once real-data outcomes are computed)
  pcrt/                    daily_crt_lifecycle.py (S1-S3), session.py (S4-S7, Arm B evaluator
                           with the S6 re-check), orchestrate.py, build_and_save.py
  pcrt_stats/              report.py, compare_versions.py
  charts/                  gitignored, regenerable PNGs (S12)
  tests/                   synthetic worked examples (S11), fixed before real data
  artifacts/               gitignored, regenerable JSON
```

## Reproducing

```bash
cd detector && uv sync --extra dev   # once, per worktree
uv run python -m pytest ../research/crt-persistent-1d-bias-09am/tests

uv run python ../research/crt-persistent-1d-bias-09am/pcrt/build_and_save.py EURUSD
uv run python ../research/crt-persistent-1d-bias-09am/pcrt/build_and_save.py USDCAD
uv run python ../research/crt-persistent-1d-bias-09am/pcrt/build_and_save.py AUDUSD
uv run python ../research/crt-persistent-1d-bias-09am/pcrt_stats/report.py
uv run python ../research/crt-persistent-1d-bias-09am/pcrt_stats/compare_versions.py

uv run lint-imports   # from detector/
```

## Read-only boundary

Never writes to, or depends on side effects from: `detector/`, `audit/`,
`research/crt-sweep-no-key-level-09am/` (Arm A is reproduced by IMPORTING its
`nkl/session.py::evaluate_session` and `raza_h4fvg.daily_bias.daily_bias_for_session`, never by
copying or editing them), `research/raza-h4-fvg-9am-variant/`, `research/loss-pattern-discovery/`
(phases 1-11), `research/raza-crt-candle2-9am/`, `research/raza-9am-intrabar-model1/`.
