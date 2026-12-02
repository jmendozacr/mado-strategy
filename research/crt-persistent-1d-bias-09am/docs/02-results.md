# Results — Persistent 1D CRT Bias vs. Rolling Daily Bias, 09:00 NY Session

Real-data run: EURUSD/USDCAD/AUDUSD, 2015-01-01 through the end of available history, full M15
series, CRT lifecycle built from each symbol's own first available M15 bar (2003-2008 depending on
symbol — 7-12 years of warm-up before the comparison window opens, S8). Pipeline, taxonomy, and
both arms exactly as pre-registered in `docs/01-protocol.md`. Nothing below changes any S0-S12
rule after the fact.

> **Correction note (post-publication review)**: the first published version of this report
> computed the "unambiguous" subset (Part 2) by excluding only `CRT_DIRECTION_CONFLICT` sessions,
> missing the `state_uncertain` exclusion the protocol (S10) also requires — 71 additional
> sessions. `pcrt_stats/compare_versions.py` is fixed (regression test added), the artifact
> regenerated, and every number below reflects the corrected run. The `state_uncertain`-only fix
> changes the unambiguous-subset point estimate from -54.87R to **-53.65R** (8,594 sessions, not
> 8,665) and tightens its 95% CI to **[-93.59, -12.14]** (previously [-94.66, -12.61]) — the
> substantive conclusion (paired effect negative, CI excludes zero) is unchanged. This note also
> adds the by-outcome breakdowns of the 59 removed and 113 added sessions, and reports the
> classification-change count against both denominators, framed as disagreements between two bias
> definitions rather than errors in either one. Every other number in Part 1 was re-checked against
> its own underlying table and reproduced exactly; none needed correction.

## Arm A reconciliation (required before trusting any Arm B number)

Arm A was reproduced by literally importing `research/crt-sweep-no-key-level-09am/nkl/session.py`'s
`evaluate_session` and `raza_h4fvg.daily_bias.daily_bias_for_session`, never copied. Every one of
the 9,288 scheduled sessions, across all three instruments, was diffed field-by-field against the
published artifact (`research/crt-sweep-no-key-level-09am`'s own saved run): **every substantive
field matched exactly** (outcome, daily_bias, bias_reason, reference_high/low, sweep_index,
confirmation_index, confirmed_at_1300_boundary, completed_h4_crt_label, risk_reward, r_multiple,
trade_outcome). The only difference found was a cosmetic bookkeeping label
(`bias_source`, never consumed by any outcome computation) — fixed in the source for
field-parity, not worth re-running the 40-minute job over. **Pooled total: 246 closed trades,
net +43.53R — matches the published number exactly.** Arm A's own numbers below are therefore the
published ones, recomputed independently and confirmed identical, not merely re-quoted.

## Part 1 — what changed at 09:00, before any P&L (S9)

### Classification transition matrix (Arm A -> Arm B), pooled

| Arm A \ Arm B | bullish | bearish | neutral |
|---|---|---|---|
| **bullish** | 960 | 65 | 370 |
| **bearish** | 76 | 1,038 | 412 |
| **neutral** | 529 | 591 | 5,074 |

9,115 sessions compared (173 excluded — `MISSING_DATA` under either arm, counted separately, never
folded into "neutral"). **2,043 sessions (22.4%) changed classification.** By instrument, the
pattern is consistent (EURUSD 697/3,045 = 22.9%; USDCAD 654/3,030 = 21.6%; AUDUSD 692/3,040 =
22.8%).

**The two bias definitions disagree** (neutral -> bullish + neutral -> bearish) on **1,120
sessions** — reported against two denominators, since both are meaningful and neither alone is
"the" rate: **12.3% of all 9,115 compared sessions**, or **18.1% of the 6,194 sessions the rolling
rule itself read as neutral** (529 + 591 + 5,074 = 6,194, the neutral row total). This is not a
claim that the rolling rule is "wrong" on these sessions — it is a disagreement between a rule
that forgets a neutral reading overnight and one that keeps watching an earlier formation; Part 2
is what tests whether that disagreement is worth anything. Conversely, Arm B read neutral on 782
sessions where Arm A was directional (370 + 412) — almost entirely because an OLDER, opposing-
direction CRT was still alive and the two conflicted (S4), not because persistence itself produced
fewer signals.

### CRTs that completed between 09:00 and a potential confirmation (S6 firing)

**3 sessions, total**, pooled across 11+ years and three instruments — genuinely rare: EURUSD
2024-05-10, USDCAD 2018-01-17, AUDUSD 2018-11-28. On the exact same sessions, Arm A's own rolling
read was `NO_DAILY_BIAS` once and `RR_FLOOR_REJECTED` twice — none of these three sessions would
have produced a materially different Arm A outcome anyway. The mechanism is real (S11's own
synthetic test proves it fires correctly) but empirically rare: in this sample, intraday target
completion essentially never arrives at the exact moment a Model-1 confirmation would otherwise
authorize a trade.

### Overlapping and conflicting CRTs (S4)

- **Same-direction overlap**: 507 sessions had 2 or more independently-formed live CRTs agreeing on
  direction (distribution: 1 CRT on 2,804 sessions, 2 on 455, 3 on 49, 4 on 3). These never change
  the traded direction (S4) and are not excluded from anything.
- **Opposing-direction conflict**: **606 sessions (6.5% of all scheduled sessions)** — EURUSD 201,
  USDCAD 213, AUDUSD 192, roughly even across 2015-2026 (34-79 per year, no trend). These are
  excluded from Arm B's tradeable population and from the "unambiguous" comparison (Part 2), never
  resolved by a "newest wins" guess.
- **State-uncertain sessions** (a data gap occurred during some live CRT's own tracking window):
  115 sessions, flagged, included in the funnel but never silently treated as resolved either way.

### Representative dated cases (S9.4, charted in `charts/`)

- **Persistence enables a setup Arm A missed** — EURUSD, 2015-10-14. Arm A: `NO_DAILY_BIAS`
  (`DOUBLE_SWEEP` — the rolling 2-candle pair that day was ambiguous). Arm B: a bearish CRT formed
  2015-10-09/10-12 (target 1.12671, protected level 1.13968) was still live, supplied a bearish
  bias, found a confirmed Model-1 setup, and entered — a real trade Arm A could never have taken.
  It lost (-1.12R). See `charts/persistence_enables_setup.png`: price is already testing the
  protected level by 09:00 and closes above it only on a LATER day (hence still live for this
  session — "a later daily close cannot retroactively remove a morning decision," S3).
- **Intraday target touch prevents confirmation** — EURUSD, 2024-05-10. Arm A: `NO_DAILY_BIAS`
  (`NOT_INSIDE`). Arm B: a bullish CRT (target 1.07873, protected 1.07350) was live at 09:00, the
  H4 sweep and Model-1 anchor fired, but the target was touched before Model-1's own confirmation
  bar closed — `CRT_RESOLVED_BEFORE_CONFIRMATION`, no trade. See
  `charts/intraday_touch_prevents_confirmation.png`: the sharp spike right after 09:00 reaches the
  target line before the confirming candle completes.
- **Conflicts where the choice would change the trade**: checked explicitly (not assumed) for
  every one of the 606 conflict sessions — **72 (11.9% of conflicts) would have traded under one
  candidate direction and not the other** (EURUSD 18, USDCAD 29, AUDUSD 25). Five are charted
  (`charts/conflict_changes_trade_0.png` through `_4.png`; one per instrument plus two more — all
  72 are not charted individually, but every dated case is in
  `artifacts/pcrt_representative_cases.json`). This protocol never resolves any of them — they are
  reported, not traded, under Arm B.

## Part 2 — the paired comparison (S10)

### Standalone totals, for context

| | Arm A (rolling) | Arm B (persistent) |
|---|---|---|
| Closed trades | 246 | 299 (+1 open) |
| Net R (closed) | **+43.53** | **+0.53** |
| Mean R/closed trade | +0.177 | +0.0018 |
| Win rate (closed) | 41.1% | 36.1% |
| Max drawdown | 19.81R | 21.83R |

By instrument (closed / net R / win rate): EURUSD 82/+18.45/40.2% (A) vs. 98+1open/+0.19/36.7% (B);
USDCAD 87/+2.07/36.8% (A) vs. 106/-3.96/34.0% (B); AUDUSD 77/+23.01/46.8% (A) vs. 95/+4.30/37.9% (B).

By year (net R, A / B): 2015 -5.04/-3.43; 2016 +4.28/-4.45; 2017 +10.86/-0.91; 2018 -5.06/-5.26;
2019 +2.45/-3.15; 2020 +7.66/+13.73; 2021 +5.01/-6.11; 2022 +8.20/+5.89; 2023 -16.48/-14.16; 2024
+17.35/+10.47; 2025 +5.89/+3.50; 2026 (partial) +8.40/+4.40. Arm B is flat-to-negative in 7 of 12
years where Arm A was positive.

### Shared / added / removed / changed (why the totals differ)

| Group | Sessions | Arm A R | Arm B R | Contribution to (B-A) |
|---|---|---|---|---|
| Shared (both enter, same direction) | 187 | +21.90 | +21.90 | 0.00 |
| Added (only B enters) | 113 | 0.00 | -21.37 | **-21.37** |
| Removed (only A enters) | 59 | +21.62 | 0.00 | **-21.62** |
| Changed (both enter, different direction) | 0 | — | — | 0.00 |
| Neither enters | 8,929 | 0.00 | 0.00 | 0.00 |

Shared sessions contribute zero difference by construction (identical downstream pipeline once
direction agrees). **The entire -42.99R gap is split almost evenly between two effects**: the 113
NEW sessions persistence admits are, net, losing trades (-21.37R); and the 59 sessions persistence
BLOCKS (via `CRT_DIRECTION_CONFLICT` or `CRT_RESOLVED_BEFORE_CONFIRMATION`) would have been, net,
winning trades under the rolling rule (+21.62R foregone). Persistence does not merely fail to add
value — it actively removes value the rolling rule was already capturing, while adding more value-
losing trades than value-gaining ones.

#### Why Arm A loses 59 trades, broken down by what Arm B read instead

| Arm B's reason for not entering | Sessions | Arm A's R on these sessions |
|---|---|---|
| `CRT_DIRECTION_CONFLICT` (an opposing CRT was also live) | 23 | -11.88 |
| `NO_ACTIVE_CRT` (no CRT covered this session at all) | 29 | +20.73 |
| `NO_SWEEP_BY_1300` (a CRT was live, but no H4 sweep observed) | 7 | +12.77 |
| `CRT_RESOLVED_BEFORE_CONFIRMATION` (S6 fired) | 0 | — |

Sums to 59 sessions and +21.62R, matching the table above. **None of the 59 removed trades was lost
to the pre-confirmation target-touch check (S6)** — that mechanism is real (3 hits pooled, Part 1)
but never happens to coincide with a session Arm A would have won. The 59 losses to Arm A come
entirely from direction conflicts and from sessions where persistence's own CRT state (no CRT, or
a CRT present but unswept) simply disagrees with the rolling read.

#### The 113 added trades, broken down by what Arm A read instead

| Arm A's outcome on the same session | Sessions | Arm B's R on these sessions |
|---|---|---|
| `NO_DAILY_BIAS` | 99 | -19.48 |
| `NO_SWEEP_BY_1300` | 12 | +0.42 (1 still open) |
| `EXPIRED` | 1 | -1.09 |
| `MISSING_DATA` | 1 | -1.22 |

Sums to 113 sessions and -21.37R. The large majority (99/113) are sessions the rolling rule read as
genuinely neutral — persistence's directional read there is the entire reason these new trades
exist, and on net they lose. One added session occurred when Arm A's own rolling pair was
`MISSING_DATA` (its 1D daily-candle pair couldn't be reconstructed) while Arm B's H4 reference
candle was independently available — a real, if rare, asymmetry between the two bias mechanisms'
own data requirements, not a bug.

### Primary metric: Arm B minus Arm A, paired, date-block bootstrap

- **Full population** (9,271 common evaluable instrument-sessions, 3,096 distinct dates): point
  estimate **-42.99R**, 95% CI **[-86.55, -0.65]** — excludes zero.
- **Unambiguous subset** — the protocol (S10) excludes BOTH `CRT_DIRECTION_CONFLICT` sessions (606)
  AND `state_uncertain` sessions (115 total) from both the numerator and denominator. Of the 115
  `state_uncertain` sessions, 27 were already `CRT_DIRECTION_CONFLICT` and 17 were already excluded
  from the common-evaluable population entirely (`MISSING_DATA` under both arms), leaving **71**
  additionally excluded here. Net: **8,594 sessions** (9,271 - 677), 3,084 distinct dates. Point
  estimate **-53.65R**, 95% CI **[-93.59, -12.14]** (date-block bootstrap, 5,000 resamples, same
  method and seed as the full population) — per-session, **-0.00624R**. Excludes zero more
  decisively than the full population.

Both intervals lie entirely below zero. Removing the ambiguous (conflicting and state-uncertain)
sessions makes the negative result STRONGER, not weaker — those sessions were, if anything,
diluting a worse signal, not driving it.

## Conclusions

**How often do the two bias definitions disagree on a neutral-vs-directional read?** **12.3% of
all 9,115 compared sessions (1,120), or 18.1% of the 6,194 sessions the rolling rule itself called
neutral.** The rolling 2-candle check reads `NO_DAILY_BIAS` on these sessions while a persistent
CRT, formed on an earlier day, is still live and directional under the confirmed persistence rule.
This is a disagreement between two bias definitions, not a claim that the rolling rule is in error
— Part 2 is what tests whether honoring the persistent reading is actually worth anything.

**What does the paired evidence say about the trading effect of preserving that bias?** It is
**negative, and reasonably well identified** — not a "can't tell" result. Both the full-population
and the stricter unambiguous-subset paired comparisons (the latter additionally excluding
`state_uncertain` sessions, corrected above) put the 95% confidence interval for Version B minus
Version A entirely below zero (full: [-86.55, -0.65]R; unambiguous: [-93.59, -12.14]R). The
mechanism is traceable, not just a net number: persistence adds 113 new sessions that net -21.37R
(99 of them sessions the rolling rule read as genuinely neutral), and simultaneously blocks 59
sessions the rolling rule would have won for +21.62R net (23 to direction conflicts, 29 to no CRT
being live at all, 7 to a live CRT never getting swept — none to the pre-confirmation target-touch
check, which fired only 3 times in the whole sample). Net R falls from +43.53R to +0.53R, win rate
falls from 41.1% to 36.1%, and max drawdown rises from 19.81R to 21.83R. On this sample, keeping a
daily CRT active until its target is touched or a qualifying daily close invalidates it does
**not** better reflect a profitable 09:00 decision rule than the existing rolling bias — it makes
the rule worse, with the 95% interval excluding zero in both the full-population and the stricter
unambiguous-subset analyses.
