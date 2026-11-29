# Results — Confirming-Bar Close-Gate, 9AM D3/C2 Intrabar Model-1

Protocol: `docs/01-protocol.md` (committed before any outcome below was computed). Source:
`artifacts/raza_9am_model1_{EURUSD,USDCAD,AUDUSD}.json` (`raza_9am_model1/build_and_save.py`),
`artifacts/reconciliation.json` (`raza_9am_model1/run_reconciliation.py`), `artifacts/
raza_9am_model1_report.json` (`raza_9am_stats/report.py`).

## 1. Reconciliation — verified before any Arm B outcome is interpreted

**Population matches the published D3/C2 9AM baseline exactly**: 3,311 confirmed (EURUSD 1,039 +
USDCAD 1,202 + AUDUSD 1,070), 1,806 candidates, 1,427 filled, 1,424 closed, 3 open.

**Boundary cohort matches `research/raza-crt-candle2-9am`'s own thirteen-oclock population
exactly**: 232 confirmed (EURUSD 72 + USDCAD 81 + AUDUSD 79), 119 filled under the unmodified
control — the exact figures the prior audit reported.

**Ledger join: zero mismatches.** All 1,427 of Arm A's own filled signals were checked by
`stable_id` against the real ledger (`trades_d3_c2_2015plus_run2.csv`, filtered to `model=="9am"`,
1,427 rows): every outcome (`win`/`loss`/`open`) and every `r_multiple` matches to within floating-
point rounding (`<1e-4`). Direction and order/fill timing are implied by this match (both pipelines
derive them from the identical `signal_id`/`confirmation_index`/`order_placed_ts`).

**Cross-validation beyond what the protocol required**: the boundary cohort's own Arm-B funnel,
decomposition, and paired point estimate reproduce `raza-crt-candle2-9am/docs/08`'s published
numbers exactly (candidates 140->38, filled 119->28, closed 118->28, `LOSS_AVOIDED` 64 (-71.93R),
`GAIN_FORGONE` 26 (+67.78R), `NO_LONGER_CENSORED` 1, paired point estimate +0.0179) -- even though
this experiment's gate (the confirming M15 bar's own close) and that prior unit's gate (the H4
candle's own final close) are different quantities in general. They coincide exactly for this
cohort by construction (`docs/01-protocol.md`, "Relationship to the thirteen-oclock cohort"), and
the reproduction confirms both independent implementations agree.

**Dedup-interaction check: zero collisions found.** Across all 3,311 confirmed 9AM signals, no two
ever share the same `(anchor_index, direction, entry_price, entry_type)` dedup key -- `fill_pass_c`/
`build_stage6_population`'s dedup step never has more than one candidate per group in this
population, so filtering before dedup cannot have changed any signal's eligibility here. This is a
real, checked finding (not assumed): the mechanism `docs/01-protocol.md` flagged as a risk simply
does not occur in this specific population.

**No `MISSING_OR_INCOMPLETE` reference candles, no `after_13_anomaly` cohort member** -- both
zero across all 3,311 signals.

## 2. Funnel and outcome, primary population (confirmations strictly before 13:00 NY, n=3,079)

| Stage | Arm A (control) | Arm B (variant) |
|---|---|---|
| Confirmed | 3,079 | 3,079 |
| Candidate | 1,666 (54.1%) | 867 (28.2%) |
| Filled | 1,308 (78.5% of candidates) | 631 (72.8% of candidates) |
| Closed | 1,306 | 630 |
| Open (censored) | 2 | 1 |
| **Total net R** | **+50.51** | **+36.75** |
| **Mean R per confirmation** | **+0.0164** | **+0.0119** |
| Mean R per closed trade | +0.0387 | +0.0583 |
| Win rate | 37.7% | 40.0% |

Arm B's gate removes 1,213 of 3,079 confirmations before Stage 6 (everything `OUTSIDE` or
`EXACT_BOUNDARY`): candidates fall by 48%, filled trades by 52%. The surviving trades show a
materially higher per-trade average (+0.058 vs. +0.039) and win rate (40.0% vs. 37.7%), but the
**total R is lower** (+36.75 vs. +50.51) because so much volume is removed -- the familiar
higher-average/fewer-trades tradeoff from `raza-crt-candle2-9am/docs/02`'s own funnel-shape finding
(a different stage, same qualitative pattern).

## 3. By instrument

| | EURUSD | USDCAD | AUDUSD |
|---|---|---|---|
| Arm A total R (n closed) | -2.97 (459) | +32.40 (443) | +21.09 (404) |
| Arm B total R (n closed) | -4.02 (227) | +22.67 (201) | +18.10 (202) |
| Arm B - Arm A total R | **-1.05** | **-9.73** | **-2.99** |

**The direction is consistent across all three instruments: Arm B's total R is lower than Arm A's
in every pair**, though the margin varies substantially (USDCAD loses the most R from the gate,
EURUSD the least). No instrument shows the gate improving total R.

## 4. Primary metric: paired net R per original confirmation (B - A)

Non-censored pairs only (2 signals excluded: 1 open in both arms, 1 open in A only -- see
decomposition below), n=3,077 pairs, 2,075 whole-NY-trading-date blocks (pooled across all three
instruments):

**Point estimate: -0.00447R per confirmation. 95% block-bootstrap CI (2,000 resamples, seed
20261129): [-0.0309, +0.0228].**

The interval comfortably spans zero and is roughly 13x wider than the point estimate's own
magnitude -- the paired difference is not distinguishable from noise at this sample size, even
though the point estimate and the total-R/by-instrument findings above all point the same
direction (slightly negative for B).

## 5. Decomposition (primary population)

| Category | n | Sum of Arm-A R | Mean |
|---|---|---|---|
| `BOTH_ZERO` (neither arm ever executes) | 1,771 | -- | -- |
| `UNAFFECTED` (identical outcome in both arms) | 631 | -- | -- |
| `LOSS_AVOIDED` (A closed at a loss; B's gate rejected it) | **435** | **-484.95R** | -1.115R |
| `GAIN_FORGONE` (A closed at a win; B's gate rejected it) | **241** | **+498.71R** | +2.069R |
| `NO_LONGER_CENSORED` (A open, B not open) | 1 | -- | -- |

**Note on `UNAFFECTED` (631, one more than Arm B's own 630 closed trades)**: 630 are matched
closed-trade pairs with byte-identical R in both arms (confirmed by the dedup-interaction check's
own zero-collision finding); the 631st is a single signal that is still OPEN in BOTH arms --
labeled `UNAFFECTED` for lack of a more precise pre-declared category (neither arm has resolved it
either way), and it is excluded from the paired-difference sum exactly like every other
open-involving pair, per protocol. Logged here explicitly as a minor interpretive gap in the
pre-declared taxonomy, not a miscount.

**The total-R difference (+36.75 - 50.51 = -13.76R) is the net of 435 avoided losses (-484.95R)
against 241 forgone gains (+498.71R)** -- unlike the boundary cohort (where avoided losses and
forgone gains nearly offset, +4.15R net), here the forgone-gains pool is slightly LARGER than the
avoided-losses pool in R terms (+498.71 vs. -484.95), so the net effect of the gate is negative
even though it rejects more losing trades by count (435) than winning trades (241) -- the rejected
winners are, on average, larger (+2.07R mean) than the rejected losers are negative (-1.12R mean).

## 6. Boundary cohort (confirmations exactly at 13:00 NY, n=232) — reported separately

Reproduces `raza-crt-candle2-9am/docs/08` exactly (Section 1 above). Summary: candidates 140->38,
filled 119->28, closed 118->28, total R +18.99->+23.14, mean R/closed +0.161->+0.826, win rate
35.6%->57.1%. Decomposition: `LOSS_AVOIDED` 64 (-71.93R), `GAIN_FORGONE` 26 (+67.78R),
`NO_LONGER_CENSORED` 1. Paired point estimate **+0.0179R per confirmation**, 95% CI
**[-0.156, +0.170]** (2,000 resamples, this experiment's own seed -- bounds differ trivially from
the prior unit's own published `[-0.154, +0.171]` due to a different RNG seed, point estimate
matches exactly). **Kept separate from the headline primary-population result throughout, per
protocol**: this cohort's own close-inside label is knowable at the SAME instant as the original
order-placement decision (an informationally different situation from the primary population,
where the confirming bar's own close is knowable strictly BEFORE that decision).

## 7. Two price-and-time traces (EURUSD, first chronologically in each category, selected before
## inspecting returns)

**Example 1 — accepted by BOTH arms** (`EURUSD|d3_c2|9am|2015-01-07T14:00:00|bullish`):

| Event | UTC | NY (EST, UTC-5) | Price |
|---|---|---|---|
| Reference range (05:00-09:00 NY) | -- | -- | low 1.18189, high 1.18761 |
| Credited sweep (`activation_instant_ts`) | 2015-01-07 14:15 | 09:15 | -- |
| Anchor bar | 2015-01-07 14:30 | 09:30 | O 1.18165 H 1.18225 L 1.18084 C 1.18124 |
| **Confirming bar** | **2015-01-07 15:00** | **10:00** | O 1.18193 H 1.18298 L 1.1816 **C 1.18254** |
| Order placed (`model1_available_ts`) | 2015-01-07 15:15 | 10:15 | entry 1.18225 (wick) |
| Earliest possible fill | 2015-01-07 15:15 | 10:15 | O 1.18253 H 1.1831 L 1.18211 |

Confirming close (1.18254) sits strictly inside [1.18189, 1.18761] -> `INSIDE` -> both arms accept.
Outcome: filled, closed at a loss (`r_multiple -1.071`) in both arms identically.

**Example 2 — accepted ONLY by Arm A** (`EURUSD|d3_c2|9am|2015-01-15T14:00:00|bullish`):

| Event | UTC | NY (EST, UTC-5) | Price |
|---|---|---|---|
| Reference range (05:00-09:00 NY) | -- | -- | low 1.16665, high 1.17738 |
| Credited sweep (`activation_instant_ts`) | 2015-01-15 14:30 | 09:30 | -- |
| Anchor bar | 2015-01-15 16:00 | 11:00 | O 1.15857 H 1.16097 L 1.15678 C 1.15799 |
| **Confirming bar** | **2015-01-15 16:30** | **11:30** | O 1.15893 H 1.15961 L 1.15845 **C 1.15924** |
| Order placed (`model1_available_ts`) | 2015-01-15 16:45 | 11:45 | entry 1.16097 (wick) |
| Earliest possible fill | 2015-01-15 16:45 | 11:45 | O 1.15923 H 1.16078 L 1.15866 |

Confirming close (1.15924) is BELOW the reference low (1.16665) -> `OUTSIDE` -> Arm B rejects this
confirmation outright (never a candidate); Arm A accepts it, fills, and closes at a loss
(`r_multiple -1.026`). This is the central mechanism the brief asked to verify visually: the price
swept the reference low, Model-1 confirmed on an M15 bar whose own close had NOT yet recovered back
into the reference range -- exactly the situation Arm B's gate is designed to reject.

## 8. Conclusion

**Does the historical evidence favor A, favor B, or leave the comparison unresolved?** For the
primary population (confirmations strictly before 13:00 NY -- the genuinely new question this
experiment studies), **the evidence leaves the comparison unresolved, leaning slightly toward A**:
the point estimate of the paired difference is small and negative (-0.0045R per confirmation), its
95% CI comfortably spans zero ([-0.031, +0.023], about 13x the point estimate's own magnitude), but
every descriptive view that does not quantify uncertainty (total R, by-instrument breakdown, the
decomposition's own R totals) points the same direction: Arm B's gate would have cost roughly
**-13.76R in total** over the sample, by rejecting 1,213 of 3,079 confirmations (435 of which would
have lost and 241 of which would have won, with the forgone winners' average size slightly larger
than the avoided losers'). **The magnitude in R is small relative to this strategy's own scale**
(12 years, 3 pairs, ~1,300 trades) and **B gives up 1,213 of the original 3,079 opportunities
(39.4%)** to reach that result. Given the wide, zero-crossing CI, this sample does not support a
confident directional claim either way -- it supports only that if there is a real effect, it is
small, and the point estimate and every descriptive total agree it is more likely negative than
positive for this specific population.

**The boundary cohort (confirmations exactly at 13:00 NY) tells a qualitatively different,
independently-reproduced story** (Section 6): there, the SAME-shaped gate shows a small positive
paired point estimate with an even wider, also zero-crossing CI -- consistent with
`raza-crt-candle2-9am/docs/08`'s own prior conclusion that this narrow cohort's own comparison is
inconclusive.

**Treated as exploratory, not confirmatory**, per the protocol's own stop condition: 2015-2026 has
been repeatedly examined by this lab's prior phases, both cohorts' CIs cross zero, and no adoption,
wider-window, or detector/scanner recommendation is made. The published D3/C2 baseline, the real
ledger, the production detector/scanner, the Mado charters, and the paused human pilot are all
unchanged.
