# Checkpoint and Scope Authorization

## Checkpoint

- Checkout: `D:\Josué\Documents\proyectos\mado-strategy-research-loss-pattern-discovery`
- Branch: `research/loss-pattern-discovery`
- `HEAD`: `280c6d5` ("chore(odd): update calendar-correction task tracker to done")
- Working tree: clean at the time this experiment started.

## Scope authorization

Explicitly authorized as a new, separate research experiment, read-only against every existing
pipeline it reuses: the original D3/C2 9AM intrabar causal pipeline
(`audit/2026-11-17-causal-lookahead-audit/`), its sibling reconstruction tooling
(`research/loss-pattern-discovery/extract/`), and the related `research/raza-crt-candle2-9am/`
experiment (read for precedent and citation only, never imported as a code dependency, same
boundary that experiment itself observes toward its own siblings).

## What stays unchanged from the rest of this boundary

- `detector/`, `scanner/`, `docs/` (the Mado charters), `audit/2026-11-17-causal-lookahead-audit/`,
  `research/loss-pattern-discovery/`, `research/raza-crt-candle2-9am/`, and
  `research/raza-h4-fvg-9am-variant/` remain read-only.
- `audit/trader-algorithm-fidelity/` (the paused 30-session human pilot) remains untouched and
  uninspected -- unrelated to, and unaffected by, this authorization.
- The published D3/C2 baseline, its ledger (`trades_d3_c2_2015plus_run2.csv`), and every other
  original historical artifact remain read-only, used only as the control and as the reconciliation
  reference.
- No AI/ML training, no GUI, no live order submission, no detector/scanner change -- backtest-only,
  same as every prior unit in this lab.

## What IS newly authorized for this experiment only

- A new, read-only classification of each original 9AM D3/C2 confirmed signal: does its own
  confirming M15 bar's close sit strictly inside the 05:00-09:00 NY reference range.
- A new variant arm (B) built by applying that classification as a pre-Stage-6 filter to the
  SAME, otherwise-unmodified `build_stage6_population` -> `fill_pass_c` -> `_resolve_exits` chain
  Phase 8-10 already verified -- no new entry/stop/target/RR/cost rule.
- A new reconciliation against the published D3/C2 9AM baseline and the real ledger, and a new
  paired-comparison report (funnel, decomposition, bootstrap CI, two price/time traces).
