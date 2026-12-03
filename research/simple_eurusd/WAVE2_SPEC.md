# EURUSD Laboratory Wave 2 — Pre-declared Rule Specification

**Status: Exploratory.**
The entire 2003–2026 sample was inspected during the data audit and Wave 1 design phase.
Any pattern found within that sample is in-sample relative to the full exploratory design
process and does not constitute evidence of generalization. No result from this sample may
be treated as confirmatory.

---

## Timezone Reference

**Inferred timezone: UTC (UTC+0).** This is an inference, not a proven fact; the CSV files
carry no timezone metadata.

**Evidence supporting UTC:**
- Sunday first M15 bar appears at 21:00 in summer months (Apr–Oct) and 22:00 in winter
  months (Nov–Mar, with 2 anomalous Sundays at 23:00). This matches the NY FX market
  re-open at 5 PM EDT (UTC−4 → 21:00 UTC) and 5 PM EST (UTC−5 → 22:00 UTC) exactly.
  Confirmed from data: 794 Sundays at 21:00, 429 at 22:00, 2 at 23:00.
- Friday last M15 bar appears at 20:45 in Apr–Oct (84 bars per Friday) and 21:45 in
  Nov–Mar (88 bars per Friday), matching a 4:45 PM EDT/EST close.
- H4 bars are anchored at 00:00 / 04:00 / 08:00 / 12:00 / 16:00 / 20:00 (confirmed from
  data; first H4 bar of EURUSD is 2003-05-05 00:00:00).

**Caveat:** OHLC timestamps cannot prove timezone without broker source metadata. All
session-based results should be re-verified on a data export with confirmed timezone
metadata. Kill zone boundaries may be off by up to 1 hour if the UTC inference is wrong.

**All times in this document are UTC.** There are no EET (UTC+2/3) times in this spec.

**D1 file contains Sunday bars.** The D1 file has 1,224 Sunday-dated rows
(D1 bar TIME = 00:00:00 for the calendar date Sunday), each covering only the
21:00–23:45 UTC Sunday evening session. Any code that iterates D1 bars and computes
"prior day" using calendar arithmetic must skip Sunday D1 bars to get the most recent
completed trading day. See H2 description below.

---

## Background: Wave 1 Rules

The following rules are already implemented in `research/simple_eurusd/audit_hypotheses.py`.
Wave 2 rules must not rephrase any of them. Descriptions are drawn from
`eurusd-data-audit-report.md` sections 10 and from reading the implementation directly.

| ID | Signal class | Session timing | Direction logic | Hold |
|---|---|---|---|---|
| H1 | Asian range (20:00–00:00 UTC prior day) single-sided breakout | M15, signal fires before 07:00 UTC | **Continuation**: close above Asian high → long; close below Asian low → short | Intraday (same-day cutoff) |
| H2 | First H4 bar of any weekday (00:00 UTC) vs most recent prior completed **weekday** D1 bar's high/low | H4, any weekday 00:00 bar → entry at 04:00 UTC | Reversal: 00:00 bar closes above prior-weekday high → short | Up to end of trading week (Friday last H4) |
| H3 | Sunday 21:00 or 22:00 UTC open level | Descriptive frequency test only | Weekly-open revisit rate; no trade taken | — |
| H4 | M15 bar before 06:00 UTC spikes outside 5-day D1 high/low then closes back inside | M15, fires before 06:00 UTC | Reversal: spike above 5-day high + reversion close → short | Intraday |
| H5 | Sunday open vs Friday last M15 close gap > 10 pips | M15, entry at Sunday second bar (21:15 or 22:15 UTC) | Gap fill: up-gap → short toward Friday close | Up to Wednesday |
| D1-Mom | 20-bar D1 close momentum | D1 next-open | Continuation: 20-bar positive close difference → long | D1 open-to-open |
| D1-Rev | 1-bar D1 close reversal | D1 next-open | Reversal: prior close up → short | D1 open-to-open |

**Notes on H2:**
H2 uses the most recent prior completed **weekday** D1 bar as reference, explicitly skipping
Sunday D1 bars. On Monday, this gives Friday's D1 bar. On Tuesday, this gives Monday's D1 bar.
H2 can fire on any weekday, but its own overlap guard (`entry_time < last_exit`) prevents
re-entry while a prior H2 trade is still open. Because the hold extends up to Friday's end, a
Monday entry effectively suppresses the rest of that week's signals. H2 is NOT
Monday-only by rule; the near-weekly cadence is an emergent property of the hold duration.

**Notes on H1:**
H1 enters **in the direction of the breakout** (continuation), not against it. The
single-sided sweep gate (the other extreme must not have been violated at signal time) is
a filter, not a reversal trigger.

---

## Wave 2 Rules

All entry times use the **next-open** causal convention: a signal based on a closed bar
generates an entry at the open of the immediately following bar of the same timeframe.

### W1 — London-NY Overlap Zone Opening Range Breakout [M15 SHORT-HOLD PROXY]

**Why structurally distinct from Wave 1:**
H1 uses the overnight-session (20:00–00:00 UTC prior day) range, fires before 07:00 UTC,
and enters in the breakout direction of that overnight range. W1 defines a fresh 45-minute
opening range within the 13:00–17:00 UTC window and enters on a range breakout within
that same session. Different reference window (overnight session vs. midday 45-minute
range), different timing (before 07:00 UTC vs. after 14:00 UTC), and unrelated price levels.

**Session proxy note:** 13:00 UTC is used here as a fixed UTC proxy for the start of the
London-NY overlap zone (which runs approximately 12:00–17:00 UTC). It is NOT the NY stock
market open (NYSE opens at 13:30 UTC during US summer (EDT, UTC−4) or 14:30 UTC during
US winter (EST, UTC−5), both = 9:30 AM ET). It is NOT DST-adjusted to
America/New_York; it is a fixed UTC anchor. The choice of 13:00 UTC is a pre-declared
design parameter, not a verified session boundary.

#### Signal (fully known before entry)

1. Identify the first three M15 bars of the session proxy on the trade day: bars whose
   `time` field equals 13:00, 13:15, and 13:30 UTC.
2. Compute:
   - `OR_High` = max(high of the three bars)
   - `OR_Low`  = min(low of the three bars)
   - `OR_width_pips` = `(OR_High − OR_Low) × 10 000`
3. **Skip** if `OR_width_pips < 5`.
4. The signal fires when the **fourth bar** (opens at 13:45 UTC) **closes**:
   - strictly above `OR_High + 0.0001` → long breakout signal
   - strictly below `OR_Low  − 0.0001` → short breakout signal
   - otherwise → no trade today

#### Entry

Open of the **fifth bar** = 14:00 UTC.

Direction: `+1` (long) or `−1` (short).

#### Stop

- Long:  `OR_Low  − 0.0005`
- Short: `OR_High + 0.0005`

Rationale: the OR is the implied support/resistance boundary; a 5-pip buffer absorbs
minor adverse spikes. Using the opposite OR edge as stop means the full OR width is the
risk unit (before the 5-pip buffer), giving a known risk denominator.

#### Target

`entry + direction × 1.5 × OR_width_pips × 0.0001`

Rationale: a 1.5× extension of the confirmed range is a fixed, pre-declared multiplier.
No empirical claim about typical NY session extensions is made here; the multiplier is a
design choice, not a derived statistic.

**Cost sensitivity note:** The minimum viable target, reached when OR_width = 5 pips
(the minimum) and the multiplier = 1.5×, is 7.5 pips gross. At the 1.3-pip base roundtrip
cost, 7.5-pip targets imply a cost-to-gross ratio of 17%. At the 3-pip scenario, the ratio
rises to 40%; at 5 pips, 67%. W1 is therefore highly cost-sensitive at small OR widths.
The 3-pip and 5-pip cost scenarios are essential for assessing whether W1 survives realistic
execution costs. No claim is made that the gross target is "larger than" some cost multiple;
the cost scenarios in the evaluation protocol bound this uncertainty directly.

#### Time Exit

`last_index` = M15 bar at 16:45 UTC.
Exit price = open of M15 bar at 17:00 UTC.

Maximum duration: 3 hours (14:00 UTC to 17:00 UTC).

#### Duration Constraint

If the M15 bar at 17:00 UTC is missing for the trade day (e.g., early-close holiday), use
the last available M15 bar of the day as `last_index + 1` and exit at that bar's open.
In all cases, skip any trade whose planned exit timestamp exceeds entry timestamp by more
than 24 hours.

#### Invalid-Trade Skips

- `OR_width_pips < 5` → skip.
- 14:00 UTC M15 bar missing for that day → skip.
- 17:00 UTC exit bar missing and no earlier bar available → skip.
- Planned exit more than 24 hours after entry → skip.

#### Overlap (per-rule)

Track `last_exit` for W1 trades. Skip a new W1 entry if `entry_time ≤ last_exit`.

#### Adverse Gap Fill

If the stop level is gapped through (bar opens through stop), fill at the worse of stop
and candle open:
- Long stop gap: `min(stop, bar.open)`
- Short stop gap: `max(stop, bar.open)`

This matches the existing `settle()` convention in `audit_hypotheses.py:46–48`.

---

### W2 — London Session Commitment → NY Open Continuation (LCR-NY)

**Why structurally distinct from Wave 1:**
H2 uses the **prior completed weekday D1 bar's** high/low as reference and enters as a
**reversal** (H4 bar closes above prior-day high → short). W2 uses the same-day intraday
displacement from the midnight open (measuring how far London moved from the day's start)
and enters as a **continuation** in the direction of that displacement. Different reference
price (prior-day extreme vs. same-day session displacement), different direction logic
(reversal vs. continuation), and different entry timing (W2 enters after London's first
H4 bar closes, while H2's signal bar IS the midnight H4 bar).

#### Signal

On any weekday (Monday–Friday), after the H4 bar whose `time` = 08:00 UTC closes
(this bar covers 08:00–11:59 UTC = approximately London open + first session), compute:

```
london_net_pips = (close of 08:00 UTC H4 bar − open of 00:00 UTC H4 bar, same day) × 10 000
```

The reference is the intraday midnight open (00:00 UTC H4 bar's open), measuring the
net same-day displacement from midnight through the end of the first London H4 bar.

Signal fires when `|london_net_pips| ≥ 15`.

Direction: `+1` if `london_net_pips > 0`, `−1` if negative.

**Session-label note:** The 00:00–04:00 UTC window is the late-Asian/pre-European session;
08:00–11:59 UTC spans the European morning through early London overlap. The labels
"Asian" and "London" are informal session approximations under the UTC inference; actual
session boundaries depend on the confirmed timezone.

**Rationale for 15-pip threshold:** A 15-pip net move from midnight open is a
pre-declared minimum commitment filter. The data audit reported a crude sweep frequency
(98.2% of days, London proxy sweeps Asian range; 92.8% single-sided) but that measurement
used uncorrected session brackets (audit report §6, caveat noted). The 15-pip threshold
is a design parameter independent of those statistics.

#### Entry

Open of the H4 bar at **12:00 UTC** (the bar immediately following the signal bar).

#### Stop

`entry − direction × 0.5 × |london_net_pips| × 0.0001`

Risk = half the confirmed London move, proportional to the signal's own magnitude.
Minimum stop distance: `|london_net_pips| ≥ 15` → stop ≥ 7.5 pips.

#### Target

`entry + direction × 1.5 × |london_net_pips| × 0.0001`

Risk:reward = 1:3 by construction. Minimum target distance: ≥ 22.5 pips.

#### Time Exit

`last_index` = H4 bar at 16:00 UTC.
Exit price = open of H4 bar at **20:00 UTC**.

Maximum duration: 8 hours (12:00 UTC to 20:00 UTC open). The 20:00 UTC H4 bar's open
falls within the trading session on all weekdays including Friday (Friday last M15 bar
is at 20:45 UTC in Apr–Oct and 21:45 UTC in Nov–Mar).

#### Duration Constraint

Skip any trade whose planned exit timestamp (20:00 UTC H4 bar's open) is more than 24
hours after entry. If the 20:00 UTC H4 bar is missing for the trade day, use the last
available H4 bar of that day as `last_index + 1` exit bar. If no such bar exists, skip.

#### Invalid-Trade Skips

- `|london_net_pips| < 15` → skip.
- 12:00 UTC H4 bar missing → skip.
- 00:00 UTC H4 bar missing for the same day (no midnight open reference) → skip.
- Planned exit more than 24 hours after entry → skip.

#### Overlap (per-rule)

Track `last_exit` for W2 trades. Skip a new W2 entry if `entry_time ≤ last_exit`.

#### Adverse Gap Fill

Same convention: `min(stop, bar.open)` for long stops; `max(stop, bar.open)` for short.

---

### W3 — D1 Three-Bar Fair Value Gap Fill (FVG-D1)

**Why structurally distinct from Wave 1:**
H5 uses a gap between sessions (Sunday open vs. Friday last M15 close), entering on the
second Sunday bar. W3 uses an imbalance between three consecutive **D1** bars — a
different data structure (3-bar D1 zone, not a session-gap measurement), a different
entry timing (early-European session next day, not Sunday), and a different target (the
imbalance zone's midpoint, not Friday's close).

#### Signal

After D1 bar `i` closes (this information is fully available at the open of D1[i+1],
i.e., 00:00 UTC of the next calendar day), inspect the three-bar formation. The D1 file
contains Sunday bars; skip bars where `D1[i].time.weekday() == 6` (Sunday D1 bars) as
signal-bar candidates, since they represent only 3-hour sessions and their FVG geometry
is unreliable.

**Bearish FVG (long fill trade):**
```
D1[i].high < D1[i−2].low
```
Bar i−1 was a large bearish candle leaving an unfilled gap zone above price.
Gap zone: `[D1[i].high, D1[i−2].low]`
FVG midpoint: `(D1[i].high + D1[i−2].low) / 2`
Trade direction: `+1` (long — expect price to revisit the gap zone above).

**Bullish FVG (short fill trade):**
```
D1[i].low > D1[i−2].high
```
Bar i−1 was a large bullish candle leaving an unfilled gap zone below price.
Gap zone: `[D1[i−2].high, D1[i].low]`
FVG midpoint: `(D1[i−2].high + D1[i].low) / 2`
Trade direction: `−1` (short — expect price to revisit the gap zone below).

#### Minimum Gap Size

`gap_width_pips = |gap_top − gap_bottom| × 10 000 ≥ 15 pips`

Skip if narrower.

#### Entry

Open of the **H4 bar at 04:00 UTC of day i+1** (early-European session, one H4 bar after
the midnight open of day i+1). This is **not** London open; London open is approximately
07:00–08:00 UTC. The 04:00 UTC bar covers 04:00–07:59 UTC.

D1[i] is fully known before D1[i+1] opens, so this entry is causal.

#### Validity Check at Entry

If the 04:00 UTC H4 bar's open is already inside the FVG zone
(`gap_bottom ≤ bar.open ≤ gap_top`), skip — the gap is being filled from inside, not
from an edge entry. Also skip if the minimum target distance (see below) is not met.

#### Stop

Fixed 15 pips against the trade:
- Long:  `entry − 0.0015`
- Short: `entry + 0.0015`

#### Target

FVG midpoint as above. Minimum viable target: target must be at least 10 pips from
entry. If the midpoint is within 10 pips of entry, skip the trade.

#### Time Exit

`last_index` = H4 bar at 12:00 UTC of day i+1.
Exit price = open of H4 bar at **16:00 UTC**.

Maximum duration: 12 hours (04:00 UTC to 16:00 UTC).

#### Duration Constraint

Skip any trade whose planned exit timestamp (16:00 UTC H4 bar's open) is more than 24
hours after entry. If the 16:00 UTC H4 bar is missing for day i+1, use the last available
H4 bar of that day; if none, skip.

#### Invalid-Trade Skips

- Signal bar `D1[i]` is a Sunday D1 bar → skip.
- Gap width < 15 pips → skip.
- Entry bar's open is inside the FVG zone → skip.
- Target within 10 pips of entry → skip.
- 04:00 UTC H4 bar missing for day i+1 → skip.
- Both bearish and bullish FVG fire simultaneously (ambiguous signal) → skip.
- Planned exit more than 24 hours after entry → skip.

#### Overlap (per-rule)

Track `last_exit` for W3 trades. Skip a new W3 entry if `entry_time ≤ last_exit`.

#### Adverse Gap Fill

Same convention: `min(stop, bar.open)` / `max(stop, bar.open)` for gap-through events.

---

### W4 — D1 Inside Bar → H4 Compression Breakout (IB-BRK)

**Why structurally distinct from Wave 1:**
H4 (Wave 1) uses a 5-day D1 lookback high/low false break (Turtle Soup: spike outside
the range then close back inside) on M15 bars before 06:00 UTC, targeting the opposite
5-day extreme (reversal). W4 uses a D1 inside bar (compression within one parent bar)
detected on the prior day, then trades the first H4 breakout of that inside bar's range
on the following day, targeting the parent bar's same-side extreme (continuation).
Different signal type (inside bar vs. 5-day false break), timeframe (H4 signal vs. M15),
direction logic (continuation vs. reversal), and reference range (1-bar parent vs. 5 bars).

#### Signal

After D1 bar `i` closes, classify it as an **inside bar** if:
```
D1[i].high < D1[i−1].high  AND  D1[i].low > D1[i−1].low
```

Skip signal if `D1[i].time.weekday() == 6` (Sunday D1 bar).

Minimum inside bar width: `(D1[i].high − D1[i].low) × 10 000 ≥ 10 pips`.

The parent bar is `D1[i−1]`.

#### Breakout Detection on Day i+1

Scan H4 bars of day i+1 in time order through and including the **12:00 UTC bar only**:
00:00, 04:00, 08:00, 12:00 UTC. Scanning stops at 12:00 UTC to prevent entries at the
20:00 UTC H4 bar, which would have no same-day H4 exit (the next H4 bar would be the
following trading day, potentially crossing a weekend).

Take the **first** H4 bar in that set that closes:
- strictly above `D1[i].high + 0.0001` → long breakout signal bar
- strictly below `D1[i].low  − 0.0001` → short breakout signal bar

If no bar in the 00:00–12:00 UTC set meets this condition, no trade is generated for this
inside bar.

#### Entry

Open of the **H4 bar immediately following the signal bar**.
- Signal at 00:00 UTC → entry at 04:00 UTC
- Signal at 04:00 UTC → entry at 08:00 UTC
- Signal at 08:00 UTC → entry at 12:00 UTC
- Signal at 12:00 UTC → entry at 16:00 UTC

Direction: `+1` (long) or `−1` (short).

#### Stop

- Long:  `D1[i].low  − 0.0005` (5 pips below the inside bar's floor)
- Short: `D1[i].high + 0.0005` (5 pips above the inside bar's ceiling)

Rationale: the inside bar's opposite edge is the natural invalidation level.

#### Target

Parent bar extreme in the breakout direction:
- Long:  `D1[i−1].high`
- Short: `D1[i−1].low`

Minimum viable target: `entry + direction × 0.0010` (10 pips). If the parent bar extreme
is within 10 pips of entry, substitute `entry + direction × 0.0010`.

#### Time Exit

`last_index` = H4 bar at 16:00 UTC of day i+1.
Exit price = open of H4 bar at **20:00 UTC** of day i+1.

The 20:00 UTC H4 bar's open falls within the trading session on all weekdays including
Friday (confirmed: Friday last M15 bar is 20:45 UTC in Apr–Oct, 21:45 UTC in Nov–Mar;
the 20:00 UTC H4 bar opens within that window).

Maximum duration: 20 hours (from a 00:00 UTC entry to 20:00 UTC exit open).

#### Duration Constraint

Skip any trade whose planned exit timestamp (20:00 UTC H4 bar's open of day i+1) is
more than 24 hours after entry. Apply this constraint to guard against edge cases:

- If day i+1 is a **Friday** and the signal fires on the **12:00 UTC bar** (entry at
  16:00 UTC), the planned exit is 20:00 UTC Friday — 4 hours, within constraint. ✓
- The constraint will catch any case where the 20:00 UTC bar is missing and the next
  available bar is on the following Monday (weekend gap ≈ 52h). In that case, skip.

If the 20:00 UTC H4 bar is missing for day i+1 (early-close holiday), use the last
available H4 bar of that day as `last_index`; exit at its open. If that exit is more
than 24 hours after entry, skip.

#### Invalid-Trade Skips

- Signal bar `D1[i]` is a Sunday D1 bar → skip.
- Inside bar width < 10 pips → skip.
- No H4 bar in the 00:00–12:00 UTC set on day i+1 breaks the inside bar range → no trade.
- Entry bar does not exist in the data → skip.
- Computed stop is on the wrong side of entry → skip.
- Planned exit more than 24 hours after entry → skip.

#### Overlap (per-rule)

Track `last_exit` for W4 trades. Skip a new W4 entry if `entry_time ≤ last_exit`.

#### Adverse Gap Fill

Same convention: `min(stop, bar.open)` / `max(stop, bar.open)` for gap-through events.

---

## Cross-Rule Overlap Policy

**Execution filter (per-rule only):** Each rule independently tracks its own open trade
using a `last_exit` timestamp. A rule skips a new signal if `entry_time ≤ last_exit` for
that same rule. There are no cross-rule execution filters; W1–W4 may be open simultaneously.

**Post-hoc analysis (cross-rule):** Cross-rule temporal overlap and return correlation are
computed as a post-hoc analysis in the Portfolio Overlap and Correlation section of the
evaluation protocol. This is not an execution filter.

---

## Pre-declared Evaluation Protocol

All evaluation parameters below are fixed before any backtest is run. Parameters must
not be altered after examining candidate results.

### Cost Scenarios (roundtrip, pips)

| Label | Roundtrip pips |
|---|---|
| Zero cost | 0.0 |
| Tight | 0.9 |
| Base | 1.3 |
| Realistic | 2.0 |
| Wide | 3.0 |
| Stressed | 5.0 |

Rationale for including 3.0 and 5.0 pips: W1's minimum gross target is 7.5 pips (when
OR_width = 5 pips), making W1 cost-sensitive. For W1, the cost-to-gross-target ratio is
17% at 1.3 pips, 40% at 3 pips, and 67% at 5 pips. Including all six scenarios bounds
the uncertainty around execution quality, since no spread data exists in the source CSVs.

### Chronological Splits

Reuse Wave 1 splits:

| Period | Calendar years |
|---|---|
| Train | 2003–2015 |
| Validation | 2016–2021 |
| Test (held-out) | 2022–2026 |

All three periods are evaluated simultaneously before examining any results. No
re-splitting or period selection after results are known.

### Per-Trade Metrics

Report for every rule × cost scenario × period combination:
- `trades` (count)
- `first_entry` / `last_exit` (dates)
- `gross_pips`
- `roundtrip_pips` (the scenario cost)
- `financing_pips` (0.2 pips/midnight for long; 0.3 pips/midnight for short, matching
  Wave 1 convention in `audit_hypotheses.py:233`)
- `net_pips = gross − roundtrip − financing`
- `mean_net_pips`
- `win_rate`
- `profit_factor`
- `max_drawdown_pips` (sequential equity curve)
- `exits` (counts by reason: stop / target / time)
- `gap_adversely_filled` (count of trades where entry-bar open gapped through stop)

### Uncertainty Quantification

Block bootstrap (same method as Wave 1):
- Circular block bootstrap, block size = 20 trades, seed = 20261202.
- 500 resamples for train and validation periods.
- 5000 resamples for the test period.
- Report 95% CI on `mean_net_pips` for all periods.

**Bonferroni correction for Wave 2 family:** 4 rules × 2 tails → `α_adj = 0.05 / 4`.
Report the matching **98.75% CI** on `mean_net_pips` for the test period mean for each
rule (in addition to the 95% CI).

### Yearly Stability

For each rule, report `mean_net_pips` at base cost (1.3 pip roundtrip) for each calendar
year 2003–2026. Flag (descriptive warning, not disqualification) any rule with:
- More than 3 consecutive calendar-year losses.
- A single-year loss exceeding 2× the train-period max drawdown divided by the number
  of train years.

### Regime Breakdown

Report mean net pips per regime label (up / down / range) for each rule using the
existing 200-day MA slope classifier defined in `audit_hypotheses.py:284–291` (slope >
+0.0003 → up; slope < −0.0003 → down; else range). Regime is assigned from the D1 bar
preceding the trade's entry date, matching Wave 1.

### Portfolio Overlap and Correlation

For every pair `(Wi, Hj)` and `(Wi, Wk)`:

1. **Temporal overlap rate:** Count calendar days where both rules have an open trade
   simultaneously; divide by min(trade count of each rule).
2. **Concurrent return correlation:** For trades that overlap temporally, compute the
   pairwise Pearson *r* of net-pip returns (at base cost) aligned to entry date.
   Report *r*, *n*, and a two-sided t-test p-value. Flag pairs where `n < 30` as
   underpowered.
3. **Additive portfolio drawdown:** Combine all Wave 1 (H1, H2, H4, H5) and all Wave 2
   (W1–W4) trades into a single synthetic equal-weight portfolio in chronological order
   (no look-ahead re-weighting). Report portfolio `net_pips` and `max_drawdown_pips` at
   base cost. This assumes equal position sizing and does not account for simultaneously
   open trades (which would require a margin/sizing model).

---

## Exploratory Label and Promotion Criteria

**All results from the 2003–2026 backtest are exploratory.** Because the entire sample
was examined during the data audit (data quality, timezone structure, session statistics)
and during Wave 1 design (H1–H5 rule construction and fitting), any pattern found
in-sample may reflect overfitting to historical data rather than a persistent edge.

A rule may only be promoted from exploratory to provisional after satisfying all three
conditions:

1. **Fresh forward evidence:** At least 6 months of live paper-trading records after
   2026-11-12 (the last bar in the current dataset) with verified execution timestamps.

2. **Event calendar filter verification:** The current spec does not exclude scheduled
   high-impact events (FOMC, ECB rate decisions, NFP). Before promotion, run the same
   backtest with an event calendar filter (skip trades entering within ±12 hours of a
   tier-1 event) and confirm the edge is not driven by gap-around-news fills.

3. **Tick/bid-ask validation for W1:** W1's minimum gross target is 7.5 pips (OR_width
   minimum 5 pips × 1.5 multiplier). Tick-level or bid/ask spread data is required to
   validate spread assumptions for M15 intraday execution. Without such data, W1's net
   result at 1.3 pips is an optimistic lower bound; the realistic cost likely falls in
   the 2.0–3.0-pip scenario range. Sub-M15 scalping cannot be validated on this dataset
   at all — no bid/ask or tick data is present.

---

## Implementation Notes

- **UTC timezone (inferred):** All times reference the inferred UTC broker clock. The
  UTC inference is consistent and parsimonious but cannot be proven from OHLC data alone.
  Sunday first M15 bar: 21:00 UTC (Apr–Oct), 22:00 UTC (Nov–Mar), 23:00 UTC (rare).
  Friday last M15 bar: 20:45 UTC (Apr–Oct, 84 bars per Friday), 21:45 UTC (Nov–Mar, 88 bars
  per Friday). H4 bar anchors: 00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC, confirmed
  from data.

- **H4 bar anchor verification:** "The H4 bar at 08:00 UTC" means the bar whose `<TIME>`
  field = `08:00:00`. Verified against the actual data: first H4 bar is 2003-05-05 00:00:00,
  second is 2003-05-05 04:00:00, etc.

- **D1 Sunday bars:** The D1 file contains Sunday-dated bars (1,224 of them). Their time
  field is 00:00:00 for the Sunday calendar date, but they represent only the 21:00–23:45
  UTC Sunday evening session. W3 and W4 signal logic must skip Sunday D1 bars as candidates.
  Any D1 "prior bar" look-back must similarly skip Sunday D1 bars to get the most recent
  full trading day, as the H2 implementation does.

- **D1 bar adjacency:** In a continuous OHLC series, bar i closes at the same conceptual
  timestamp as bar i+1 opens. Because the D1 file contains Sunday bars, the bar immediately
  following Friday D1[i] is Sunday D1[i+1] (not Monday). Code that uses D1[i+1] as the
  entry-day reference (W3, W4) will naturally iterate to Sunday-dated bars; the H4 entry
  bar look-up must use the actual calendar date of D1[i+1] to find the correct H4 bars.

- **W3 FVG validity check at entry:** Use the 04:00 UTC H4 bar's open price, not the
  prior D1 bar's close. Overnight news can place the 04:00 open inside the FVG zone.

- **Overlap logic:** Each rule tracks its own `last_exit` timestamp. Skip a new entry if
  `entry_time ≤ last_exit` for the same rule. Cross-rule overlap is a post-hoc analysis
  only (see Portfolio Overlap and Correlation section).

- **Data files:**
  - D1:  `EURUSD_D1_200305050000_202611120000.csv`
    SHA-256: `ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300`
  - H4:  `EURUSD_H4_200305050000_202611122000.csv`
    SHA-256: `09f3bf873ca0ba251ffdc26dcf3902da18baf7eb2a508e011447e515891b7b10`
  - M15: `EURUSD_M15_200305042100_202611122345.csv`
    SHA-256: `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5`

- **Financing convention:** 0.2 pips per overnight midnight (00:00 UTC) crossing for long;
  0.3 pips for short — matching Wave 1 convention in `audit_hypotheses.py:233`.
