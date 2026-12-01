# Results — Directional H4 Sweep, No Key Level, 09:00 NY Session

Real-data run: EURUSD/USDCAD/AUDUSD, 2015-01-01 through the end of available history (through
2026-11-12/13 depending on symbol), full M15 series. Pipeline, taxonomy, and both Version A/B
definitions exactly as pre-registered in `docs/01-protocol.md`. Nothing in this document changes
any S1-S14 rule after the fact — numbers below are the first and only computation run.

## Standalone result (S1-S9 == Version A)

### Pooled funnel (3 instruments, 9,288 scheduled 09:00 NY sessions)

| Stage | Count | % of scheduled |
|---|---|---|
| Scheduled sessions | 9,288 | 100% |
| Evaluable (not `MISSING_DATA`) | 9,119 | 98.2% |
| Daily bias resolved (1D, not `NO_DAILY_BIAS`) | 2,921 | 31.4% |
| Directional H4 sweep observed by 13:00 | 1,612 | 17.4% |
| M15 Model-1 confirmed | 641 | 6.9% |
| RR-qualified (>= 2.0) | 319 | 3.4% |
| Filled | 246 | 2.6% |
| Closed | 246 | 2.6% |
| Open (still running at data end) | 0 | — |

`MISSING_DATA`: 169. `NO_DAILY_BIAS`: 6,198 (the rolling 2-candle bias rule is neutral on the
large majority of sessions — see the caveat in the protocol's S1 about this not being a
multi-day-persistent CRT). `NO_SWEEP_BY_1300`: 1,309. `EXPIRED` (swept, never confirmed): 971.
`RR_FLOOR_REJECTED`: 322. `UNFILLED_ORDER`: 73. Confirmations landing exactly on the window's
13:00-close boundary bar: 40 (6.2% of all M15 confirmations) — reported separately per the
protocol, never excluded.

### Net R, win rate, drawdown (pooled, closed trades)

- **246 closed trades**, 0 open.
- **Net R (sum): +43.53**, mean **+0.177R per closed trade**.
- **Net R per evaluable session: +43.53 / 9,119 = +0.0048** (zero assigned to every non-`ENTERED`
  evaluable session, per S8's convention).
- **Win rate: 41.1%** (101/246).
- **Max drawdown: 19.81R** (sequential pooled equity curve, dates in order), final equity +43.53R.

### By instrument (closed trades, net R / mean R / win rate)

| Instrument | Scheduled | Bias resolved | Sweep | Confirmed | RR-qual | Filled/closed | Net R | Mean R | Win rate |
|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 3,096 | 973 | 496 | 198 | 105 | 82 | +18.45 | +0.225 | 40.2% |
| USDCAD | 3,096 | 996 | 575 | 227 | 109 | 87 | +2.07 | +0.024 | 36.8% |
| AUDUSD | 3,096 | 952 | 541 | 216 | 105 | 77 | +23.01 | +0.299 | 46.8% |

The result is not uniform across instruments: USDCAD is close to breakeven (+0.024R/trade),
EURUSD and AUDUSD carry the pooled total.

### By year (closed trades)

| Year | Scheduled | Closed | Net R | Win rate |
|---|---|---|---|---|
| 2015 | 783 | 10 | -5.04 | 20.0% |
| 2016 | 783 | 28 | +4.28 | 39.3% |
| 2017 | 780 | 18 | +10.86 | 50.0% |
| 2018 | 783 | 27 | -5.06 | 29.6% |
| 2019 | 783 | 20 | +2.45 | 45.0% |
| 2020 | 786 | 15 | +7.66 | 53.3% |
| 2021 | 783 | 15 | +5.01 | 46.7% |
| 2022 | 780 | 17 | +8.20 | 52.9% |
| 2023 | 780 | 24 | -16.48 | 12.5% |
| 2024 | 786 | 26 | +17.35 | 57.7% |
| 2025 | 783 | 24 | +5.89 | 45.8% |
| 2026 (partial) | 678 | 22 | +8.40 | 40.9% |

Year-to-year variance is large relative to the pooled total — 2023 alone is -16.48R (12.5% win
rate on 24 trades), and three of twelve years are net negative. **Per S9's pre-declared stop
condition**: 246 closed trades pooled is not negligible, but the by-year split above shows the
pooled positive result is not a stable year-over-year edge — it should be read as a population
large enough to describe, not yet large enough (or stable enough) to assert a reliable forward
edge from.

### Reconciliation references (descriptive only — S-intro item 3, never a causal control)

- **D3/C2 9AM baseline**: 3,311 confirmed / 1,806 candidates / 1,427 filled / 1,424 closed / 3
  open (pooled, published). Different sequence (completed H4 close required, direction from sweep
  geometry not an independent daily bias), different window (09:00-10:30), so not comparable
  trade-for-trade — quoted only to show this experiment's population is of a different, unrelated
  shape.
- **`raza_h4fvg` (H4-FVG-9AM-variant, key-level required, completed-H4-close sequence)**: 25
  closed trades pooled (corrected run), explicitly reported by that lab as too small for a
  statistical conclusion and outlier-dependent. This experiment's standalone population (246
  closed trades) is roughly 10x larger — expected, since both the key-level gate AND the
  wait-for-completed-H4-close requirement are removed here, not just one of them. This size
  difference is exactly why the next section states the key-level effect is not identified by
  this comparison, not evidence that removing the key level alone produced it.

## Why the key-level effect is not identified (restated from the protocol)

No existing comparator (`raza_h4fvg`, D3/C2) holds the sequence constant while varying only the
key-level requirement. Both require the H4 candle to close back inside before anything is
evaluated, and both use a different (narrower, later) M15 confirmation window. The 246-vs-25
population difference above is consistent with either "removing the key level matters" or
"searching intrabar from 09:00 instead of waiting for a 13:00 close matters" or both — this
experiment's design cannot separate them, and does not claim to.

## Paired comparison: 2D/3D bias fallback (S10-S14)

### S14 — identity-preservation check (verified, not assumed)

Every session where 1D bias was directional (2,943 of 9,288 scheduled sessions, pooled) produced
a **byte-identical** Version A / Version B record — **0 violations**. Version B's construction
(S12: 2D/3D are never even computed when 1D is directional) holds exactly as designed.

### Sessions Version B admits that Version A does not

1D was `NO_DAILY_BIAS` or `MISSING_DATA` on 6,367 of 9,288 sessions (pooled). Of those, Version B
additionally resolved a bias from 2D/3D on:

| Source | Sessions admitted | Outcome counts (ENTERED / EXPIRED / NO_SWEEP / RR-rejected / unfilled / missing) | Total R contribution |
|---|---|---|---|
| 2D only | 1,092 | 108 / 333 / 492 / 131 / 25 / 3 | **-15.39** |
| 3D only | 1,192 | 91 / 412 / 518 / 139 / 30 / 2 | **+9.82** |
| 2D & 3D agree | 585 | 44 / 171 / 289 / 63 / 16 / 2 | **+14.20** |
| **Total added** | **2,869** | 243 ENTERED total | **+8.64** |

Conflicts (2D and 3D resolve, disagree): **267** sessions (EURUSD 83 / USDCAD 78 / AUDUSD 106) —
recorded as `HTF_BIAS_CONFLICT`, never traded under Version B. Missing 1D data (never promoted to
a 2D/3D attempt): **169** sessions (EURUSD 49 / USDCAD 65 / AUDUSD 55).

**Descriptive only, never acted on** (S12 explicitly leaves "should a higher timeframe override an
active 1D bias" out of scope): of the 2,943 sessions where 1D WAS directional, 2D's own reading
would have disagreed in 583 of them, and 3D's in 570 — both are purely descriptive counts, since
Version B never computes 2D/3D at all when 1D is directional.

### Version B's own standalone totals (for context, not part of S13's primary metric)

Version B: 487 closed trades (vs. 246 for Version A), net R **+52.17** (vs. +43.53), mean R per
closed trade **+0.107** (vs. +0.177 — more trades, lower average quality, consistent with
admitting more marginal 2D/3D-sourced sessions), win rate **39.0%** (vs. 41.1%), max drawdown
20.40R (vs. 19.81R).

### S13 — primary paired metric: Version B minus Version A

Over **9,119 common evaluable instrument-sessions** (every session where either version produced
a non-missing-data bias read):

- **Point estimate, total net R (B - A): +8.64R.**
- **95% paired bootstrap CI (date-block resampling, 5,000 resamples, seed 20261201,
  preserving cross-instrument date dependence): [-39.28, +57.39].**

The interval straddles zero by a wide margin — on this sample, **the 2D/3D fallback's effect on
total R is not distinguishable from zero**. The 2,869 added sessions contribute the entire
observed +8.64R (every 1D-directional session is identical by construction, S14), but that
contribution's own sign is unstable under date-block resampling: the three sources split
-15.39 / +9.82 / +14.20, netting to a small positive total that the bootstrap interval does not
support as reliably positive.

## Conclusions

**How did the no-key-level strategy perform, standalone?** Over the full 2015+ EURUSD/USDCAD/
AUDUSD history, the directional-H4-sweep / no-key-level / 09:00-13:00 Model-1 recipe produced 246
closed trades (2.6% of scheduled sessions), net +43.53R, +0.177R per closed trade, 41.1% win rate,
19.81R max drawdown. The result is carried by EURUSD and AUDUSD (USDCAD is near breakeven) and is
not stable year-over-year (2023 alone cost -16.48R at a 12.5% win rate). This reads as a
describable, moderate-size population with a positive pooled average — not yet a result stable or
large enough to assert as a reliable forward edge.

**What can this experiment establish about the contribution of the key-level rule itself?**
**Nothing causal.** No reproducible comparator in this codebase holds the rest of the sequence
constant while varying only the key-level requirement — the two candidates that exist
(`raza_h4fvg`, D3/C2) also change the sweep-detection timing (completed H4 close vs. intrabar) and
the confirmation window, so the ~10x larger population observed here (246 vs. `raza_h4fvg`'s 25
closed trades) cannot be attributed to the key-level removal specifically, as opposed to the
sequence change. Establishing that would require a genuine Arm-A/Arm-B pair — the same intrabar
sweep and 09:00-13:00 window, with and without a key-level gate — which does not yet exist and was
explicitly not built here per the pre-registered fallback rule. What this experiment DOES
establish, with a real paired design: expanding the bias source to 2D/3D when 1D is neutral adds
a large, well-characterized population (2,869 sessions, 243 of them trading) at a point estimate
of +8.64R, but the paired bootstrap cannot distinguish that total from zero — the 2D/3D expansion
is not shown to help or hurt on this sample.
