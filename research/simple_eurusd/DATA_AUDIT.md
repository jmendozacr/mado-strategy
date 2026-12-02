# EUR/USD Data Audit Report
**Data**: `D:\Josué\Desktop\data` — 18 CSVs (6 symbols × D1/H4/M15)
**Scope of this report**: EURUSD only, with cross-symbol notes where relevant.
**Date**: 2026-12-02

This is a repository-local copy of the data audit. The original hypothesis definitions remain below; implementation-status notes point to [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md) for the executed variants and results.

---

## 1. Schema

**Format**: Tab-separated values (TSV). Angle-bracket column headers:

```
<DATE>  <TIME>  <OPEN>  <HIGH>  <LOW>  <CLOSE>
```

- `DATE` format: `YYYY.MM.DD`; `TIME` format: `HH:MM:SS`
- **No volume field** (tick or real)
- **No spread field**
- **No bid/ask separation**

This format matches the tab-separated OHLC export used by MetaTrader 5 and several other charting platforms; the exact export source is not confirmed by the files themselves. Spread and execution cost cannot be derived from this data.

---

## 2. Coverage

| File | Rows (data) | First bar | Last bar |
|------|------------|-----------|----------|
| EURUSD D1 | 7,361 | 2003-05-05 00:00 | 2026-11-12 00:00 |
| EURUSD H4 | 37,969 | 2003-05-05 00:00 | 2026-11-12 20:00 |
| EURUSD M15 | 587,607 | 2003-05-04 21:00 | 2026-11-12 23:45 |

Row counts exclude the header line. Full calendar years: **2004–2025** (22 years). Partial years: 2003 from May, 2026 through November.

**XAUUSD filename anomaly**: `XAUUSD_D1_199909030000_202611120000.csv` claims a 1999 start date in its name but the first actual data row is `2003.05.05`. The other XAUUSD files show the same mismatch. This is a broker export labeling error — there is no 1999–2003 data in these files.

**All six symbols** cover the same 2003–2026 range (AUDUSD, USDCAD start August 2003).

---

## 3. Broker Timestamp — Observed Facts vs. Inference

### Observed (facts from data):

| Observation | Value |
|-------------|-------|
| Sunday first M15 bar hour — Apr–Oct | 21:00 (1,077 of 1,077 Sundays in those months) |
| Sunday first M15 bar hour — Nov, Jan, Feb | 22:00 (all Sundays in those months) |
| Sunday first M15 bar hour — Dec | 22:00 except 2 Sundays at 23:00 |
| March transition Sundays | 70 at 21:00, 32 at 22:00 |
| October transition Sundays | 102 at 21:00, 4 at 22:00 |
| Friday last M15 bar — Apr–Oct | 20:45 (794 Fridays) |
| Friday last M15 bar — Nov–Mar | 21:45 (428 Fridays) |
| March transition | 55 at 20:45, 46 at 21:45 |
| D1 bars TIME field | always `00:00:00` |
| Saturday M15 bars | zero |

### Inference (marked as inference, not proven from data alone):

The NY FX market closes at 5:00 PM Eastern time each Friday and re-opens Sunday around 5:00 PM Eastern. Under US DST:
- **EDT (UTC−4, Apr–Oct)**: 5 PM EDT = 21:00 UTC
- **EST (UTC−5, Nov–Mar)**: 5 PM EST = 22:00 UTC

The observed pattern — first bar at 21:00 during Apr–Oct, 22:00 during Nov–Mar, with clean month-of-DST transitions in March and October — **matches UTC broker time exactly**. The same pattern applied to Friday closes (20:45 EDT, 21:45 EST) confirms this.

**Inference**: The broker timestamp is most likely **UTC (UTC+0)**. The earlier claim of "EET (UTC+2/3)" was incorrect. EET would place the FX Sunday open at 23:00–00:00 broker time, not 21:00–22:00 as observed.

**Caveat**: OHLC timestamps alone cannot prove timezone without broker source metadata. The UTC inference is consistent and parsimonious but cannot rule out a broker that uses a custom offset coincidentally close to UTC, or a data vendor that renormalized to UTC on export.

**Practical implication**: "Kill zone" hours in broker time differ by 2–3 hours from EET-based assumptions. Using EET session boundaries on this data will misplace the London and NY kill zones.

| Kill Zone | Real time (UTC) | In this data (broker ≈ UTC) |
|-----------|----------------|----------------------------|
| Asian | 20:00–00:00 UTC (Sydney/Tokyo) | 20:00–00:00 |
| London | 07:00–10:00 UTC (08:00–11:00 BST summer) | 07:00–10:00 |
| New York | 12:00–15:00 UTC (13:00–15:00 EDT) | 12:00–15:00 |

---

## 4. Data Quality

### OHLC integrity

| Check | D1 | H4 | M15 |
|-------|----|----|-----|
| H < L (invalid candle) | 0 | 0 | 0 |
| H < O (high below open) | 0 | 0 | 0 |
| H < C (high below close) | 0 | 0 | 0 |
| L > O (low above open) | 0 | 0 | 0 |
| L > C (low above close) | 0 | 0 | 0 |
| Duplicate timestamps | 0 | 0 | 0 |
| Negative or zero prices | 0 | 0 | 0 |
| Zero-range bars (H == L) | 0 | 0 | **61** |

**Zero-range M15 bars**: All 61 inspected. They fall into three distinct groups:

| Group | Count | Description |
|-------|-------|-------------|
| Christmas / Boxing Day (Dec 24–26) | 13 | Weekday bars during the holiday market closure. Dates include 2016-12-26, 2020-12-24, 2023-12-24–26, 2024-12-24–25, 2025-12-24–25. |
| Sunday weekly-open session (21:00–23:45 UTC) | 13 | First bars of the FX trading week; some coincide with Christmas/New Year weekends (e.g., 2022-12-25, 2023-01-01). |
| New Year's Eve/Day non-Sunday | 1 | 2013-12-31 22:00 (Tuesday). |
| Regular weekday at 21:00–22:30 UTC (no holiday) | **34** | **Not holidays.** On Mon–Thu across 2019–2024; e.g., 2019-10-07 21:15 (Monday), 2022-04-06 21:00 (Wednesday), 2023-07-06 21:15–21:30 (Thursday). Concentrated in 2021 (5), 2022 (10), 2023 (17), plus isolated events in 2019 and 2024. |

The 34 non-holiday bars all occur at the NY→Asian session handoff (21:00–22:30 UTC). Context bars immediately before and after have normal 1–3 pip ranges; these are genuine zero-movement ticks the broker aggregated into flat 15-min bars, not data corruption. They occur on arbitrary weekday dates with no detectable calendar pattern other than the time of day. Any indicator or range filter that uses a "prior bar's range" should treat H==L as a potential data artifact at that time window.

**High-range bars (H−L > 3% of price)**:

| TF | Count | Context |
|----|-------|---------|
| D1 | 21 | All during 2008–2016 (GFC, EUR sovereign debt, ECB QE shock Dec 2015, Brexit Jun 2016) |
| H4 | 4 | Same events: 2009-03-18 (FOMC QE1 +3.0%), 2015-12-03 (ECB), 2016-03-10 (ECB), 2016-06-24 (Brexit) |
| M15 | 0 | No single 15-min bar exceeded 3% |

All are legitimate macro-event volatility, not spike artifacts. No data cleaning is required.

### Cross-timeframe coherence

Verified for all 7,361 D1 dates: D1 HIGH ≥ max(all constituent H4 and M15 bar highs) in 100% of cases. D1 LOW ≤ min(all constituent lows) in 100% of cases. Zero coherence violations.

**Note on D1 Sunday bars**: The D1 file contains 1,224 Sunday bars (confirmed by day-of-week count: Mon–Thu 1,228 each; Fri 1,225; Sun 1,224; Sat 0). Each Sunday D1 bar covers only the 3-hour Sunday evening session (21:00–23:45 UTC) and matches the M15 aggregation for that date exactly. Its mean range is 24.5 pips versus 100.5 pips for weekday D1 bars. Code that iterates D1 bars and applies calendar-day arithmetic (e.g., `today - 1 day`) must account for Sunday bars to avoid using them as "prior full trading day" references.

---

## 5. Gap Analysis

### D1 gaps

No gap exceeds 3 calendar days. The largest observed: 3-day gaps on `2003-08-11`, `2016-01-03`, `2018-01-01`, `2021-01-03`, `2024-01-01` — all New Year's market closures falling on a Monday or the subsequent long weekend. Expected and benign.

### H4 gaps

1,242 gaps > 8h. Top causes by duration:

| Gap | Date (before bar) | Cause |
|-----|-------------------|-------|
| 72h | 2016-01-03, 2018-01-01, 2021-01-03, 2024-01-01 | New Year's on Monday |
| 64h | 2015-12-27, 2020-12-27 | Christmas Monday + Boxing Day |
| 52–48h | 2003-08 | Early data with long weekends |

Normal weekly weekends account for most of the remaining 1,230+ H4 gaps (Fri 20:00/21:00 → Mon 00:00 ≈ 48–52h gap every week).

### M15 gaps

1,249 gaps > 60 min. Largest: 4,335 min (3.0 days) on `2016-01-03`, `2018-01-01`, `2021-01-03`, `2024-01-01` — same New Year's closures. Normal weekly gaps account for the majority.

**No unexplained gaps in any timeframe.** All large gaps are accounted for by FX market closures.

---

## 6. Session Volatility Profile

Measured as mean M15 bar range (H−L in pips = ×10,000), using the corrected broker-UTC session assignments:

| Session (UTC) | Mean M15 range | % bars > 10 pips |
|---------------|---------------|-----------------|
| Asian (20:00–00:00) | 6.3 pips | 16.2% |
| London (07:00–10:00) | — (not recomputed post-correction) | — |
| New York (12:00–15:00) | — | — |

> **Note**: The session volatility stats in the original pass used incorrectly labeled brackets (02:00–06:00 and 07:00–11:00 as "London" and "NY"). The statistical measurements are correct for those hour ranges; the labels were wrong. The highest-volatility 4-hour window in broker time falls at 07:00–11:00, which under UTC corresponds to London open + early overlap — consistent with market structure. A re-run with corrected UTC kill zone hours (07:00–10:00 London, 12:00–15:00 NY) would give the definitive breakdown.

**Crude liquidity sweep frequency (Asian range, London window):**
Using 02:00–05:30 UTC as a London pre-session proxy:
- 98.2% of trading days: this window sweeps the prior Asian H or L
- 92.8% of sweep days are **single-sided** (one extreme taken, not both)
- 5.4% of days: both extremes swept
- 1.8% of days: neither swept

This is a crude observation; session boundaries used here were 20:00–24:00 (Asian) and 02:00–06:00 (London proxy). With corrected UTC boundaries the percentages may shift modestly.

---

## 7. Weekend Gap Statistics

Computed from 1,222 valid Friday-close → Sunday-open pairs (M15 last Friday bar vs. M15 first Sunday bar):

| Metric | Value |
|--------|-------|
| Mean gap | −2.4 pips (slight negative bias) |
| Standard deviation | 22.7 pips |
| Gaps > 5 pips (abs) | 58.5% of weekends |
| Gaps > 10 pips (abs) | 34.9% of weekends |
| Gaps > 20 pips (abs) | 17.4% of weekends |

One-third of weekends produce a gap exceeding 10 pips. Any strategy that holds a position through a weekend must account for this. The gap cannot be hedged from OHLC data alone — stop orders placed over the weekend may execute at gap prices with no fill data available from these files.

---

## 8. Representativeness

**22 full calendar years** with regime diversity:

| Epoch | Approx. D1 days | H−L range |
|-------|-----------------|-----------|
| GFC build-up (2007–Sep 2008) | 534 | 24.7% |
| GFC acute (Sep 2008–mid 2009) | 248 | 20.6% |
| EUR sovereign debt (2010–2012) | 939 | 25.8% |
| EUR QE / USD rally (2014–2015) | 471 | 30.9% |
| COVID crash (Feb–May 2020) | 103 | 8.1% |
| USD super-cycle (Nov 2021–Oct 2022) | 313 | 21.8% |
| Post-2023 normalization | 1,210 | 18.7% |

**D1 return distribution**: mean +0.001%/day, std 0.52%/day, skew +0.12, excess kurtosis +3.05. Slightly fat-tailed but near-symmetric. Max single-day loss: −2.67%; max gain: +3.49%.

---

## 9. Missing Fields — Hard Constraints

| Missing field | Impact on backtesting |
|--------------|----------------------|
| Spread / bid-ask | Cannot measure execution cost from data. Must assume 0.8–2.0 pip round-trip and test sensitivity. |
| Volume (tick or real) | Cannot filter low-liquidity bars, cannot build VWAP levels, cannot distinguish institutional vs. retail sessions. |
| Intrabar tick path | Unknown whether H or L was reached first within a bar. Strategies with stops inside the bar's range are subject to unresolvable ambiguity. |
| Swap/carry | Cannot compute cost of overnight positions from OHLC. |

**Minimum assumption for any cost-honest backtest**: 1.0 pip round-trip spread (conservative retail estimate for EURUSD under normal liquidity). Spreads during acute crisis periods (e.g., Oct 2008–Mar 2009, Mar 2020) are known to widen significantly; the exact magnitude cannot be derived from these files. Results computed on those periods at assumed normal-liquidity costs will be optimistically biased.

---

## 10. Strategy Hypotheses

Five hypotheses derived from CRT (Candle Range Theory) methodology. Each is stated as an exact entry/exit rule using measurable OHLC constructs only.

---

### H1 — London Pre-Session Single-Side Sweep Continuation

**Premise**: After the Asian session (20:00–00:00 UTC) establishes a range, a single-sided breakout in the following window (00:00–07:00 UTC, pre-London) is a directional signal.

**Entry rule**:
1. Compute Asian range: `A_high = max(H) for bars with dt in [prev_day 20:00, current_day 00:00)`; `A_low = min(L)` same window. Use only fully closed bars.
2. Signal: First M15 bar in [00:00, 07:00 UTC) whose **close** exceeds `A_high + 5 pips` → long signal. Whose close is below `A_low − 5 pips` → short signal.
3. Additional condition: at the moment of signal, the other extreme must NOT yet have been violated (i.e., for a long signal, no prior bar in [00:00, signal_bar] has a low below `A_low − 5 pips`).

**Entry**: Open of the bar following the signal bar.

**Stop**: Signal-bar extreme (bar low for long; bar high for short).

**Target**: `entry_price + Asian_range` for longs; `entry_price − Asian_range` for shorts (1:1 R:R measured from entry, not from the Asian extreme).

> **Correction from prior version**: The original target was defined as `A_high + Asian_range`, measured from the Asian extreme rather than the entry price. When the signal bar makes a large breakout (e.g., closes 30 pips above `A_high` on a 20-pip Asian range), the entry can be above the original target level, making the trade structurally invalid. Using `entry_price + Asian_range` as the target ensures the target is always ahead of entry. Any trade where `stop_distance > 2 × Asian_range` (indicating a very large entry gap relative to the structure) should be skipped.

**Time limit**: 23:45 UTC of the signal day. If neither stop nor target has been hit by the last M15 bar of the calendar day, close at that bar's close.

> **Implementation note**: The exploratory run in `audit_hypotheses.py` exits at the open of the first M15 bar after the day's last bar (next-open variant) rather than at the last bar's close. The two differ when that successor bar gaps. Both are causally valid; a re-run is needed to quantify the difference.

**Skip conditions**:
- `stop_distance > 2 × Asian_range` (see correction note above).
- Entry bar opens on the wrong side of the stop (gap at entry invalidates the signal-bar stop reference): skip if `entry_price ≤ stop_price` for longs, or `entry_price ≥ stop_price` for shorts.
- Target direction is structurally guaranteed (`target = entry ± Asian_range`), so no target-side skip is needed.

**Worst-case intrabar path**: When a single M15 bar's range covers both the stop and the target level, record the stop as hit first (consistent with the test plan's intrabar path assumption: for longs, assume LOW before HIGH; for shorts, assume HIGH before LOW).

**Hypothesis**: positive win rate and positive expectancy on a cost-adjusted basis (1.0 pip round-trip) over the OOS period.

**Leakage controls**: Asian range defined entirely from bars closed before the signal window. No use of future bars to identify the "other extreme not violated" condition. R:R is fixed ex-ante at 1:1 from entry.

---

### H2 — H4 Prior-Day Liquidity Sweep and Reversal

**Premise**: When the first H4 bar of the trading day (UTC 00:00–04:00) closes above the prior full-session day's high or below its low, price tends to reverse toward the opposite extreme.

**Entry rule**:
1. `PD_high` and `PD_low` come from the **most recent D1 bar whose date is Monday–Friday** (DOW 0–4). This explicitly skips Sunday D1 bars.

   > **Correction from prior version**: This dataset's D1 file contains a Sunday bar for each week (timestamped `Sunday 00:00:00`), representing the 3-hour Sunday evening session (21:00–23:45 UTC). Its mean range is 24.5 pips versus 100.5 pips for weekday bars. Using calendar-day−1 on a Monday would select Sunday's D1 bar, giving a narrow reference range that would almost always be exceeded and produce false signals. The rule must look back to the prior completed trading day: for Monday, that is Friday.

2. Signal: H4 bar `[00:00, 04:00)` closes above `PD_high` → short. Closes below `PD_low` → long. The signal is determined at bar close (04:00 UTC).
3. Entry: Next H4 bar open (04:00 UTC) — this is the open of the bar immediately following the signal bar.
4. Stop: Signal H4 bar's extreme (high for short; low for long) + 5 pips buffer.
5. Target: Opposite prior-day extreme (`PD_low` for shorts; `PD_high` for longs), where "prior day" is the same Mon–Fri D1 bar used for the signal.

**Time limit**: Last H4 bar of the trading week (Friday 20:00 UTC in DST-on months; Friday 21:00 UTC in DST-off months). Close at that bar's close if neither stop nor target has been hit.

> **Implementation status**: `audit_hypotheses.py` now tests the weekly H2 signal through Friday's final H4 bar, then exits at the next available H4 open. This is a causal next-open time-exit variant of the original Friday-last-bar-close hypothesis above, with stop and target orders active through the next open. The earlier one-day exit is preserved separately as `H2_daily`; both variants and their different trade counts and P&L appear in [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md). The original Friday-last-bar-close exit has not been tested directly.

**Skip conditions**:
- Entry bar gaps beyond the stop: skip if `entry_price ≥ stop_price` for shorts, or `entry_price ≤ stop_price` for longs.
- Target direction: for shorts `target = PD_low < PD_high`, and entry = next H4 open after a close above `PD_high`, so `target < PD_high ≤ signal_close ≤ entry` holds in the typical case. For longs the symmetric argument applies. After a gap, verify `target < entry` for shorts and `target > entry` for longs; skip if the inequality fails.

**Worst-case intrabar path**: When a single H4 bar covers both stop and target, record the stop as hit first.

**Hypothesis**: positive win rate and positive expectancy after 1.5 pip round-trip cost, in-sample and out-of-sample.

**Leakage controls**: Prior-day levels use only the most recent closed Mon–Fri D1 bar. The signal bar closes at 04:00 and entry is at the 04:00 open of the next bar — no same-bar-open execution.

---

### H3 — Weekly Open Mean Reversion (frequency test, no P&L)

**Premise**: The Sunday 21:00 (or 22:00) UTC opening price acts as a weekly magnet — price revisits it during the same trading week.

**Definition**: `Weekly_open = M15 bar open for Sunday 21:00:00 (or 22:00:00 UTC, depending on DST)`.

**Test (pure frequency)**:
1. For each week, record `Weekly_open`.
2. During Mon 00:00 – Thu 23:45 UTC, check whether any M15 bar's HIGH ≥ `Weekly_open` (if Sunday closed below) OR any M15 bar's LOW ≤ `Weekly_open` (if Sunday closed above).
3. Count weeks where the level is revisited before Friday open.

**Hypothesis**: Measure the actual revisit frequency with 95% bootstrap CI. The test is whether the CI excludes 50% (a level that would indicate no tendency stronger than chance), not whether it exceeds a pre-set threshold.

**This is a descriptive frequency test only** — no P&L involved. If the frequency exceeds 60% with tight bootstrap CI, it establishes a basis for mean-reversion entry near the weekly open.

**Leakage controls**: Weekly open is the first bar's open, not any derived or look-ahead value. The DST-aware selection (21:00 vs 22:00) must be computed from the month of occurrence, not from future data.

---

### H4 — Daily Turtle Soup (Sweep of 5-Day Lookback Extreme with Reversal Close)

**Premise**: CRT's Turtle Soup mechanism: price sweeps a prior extreme then closes back inside, signaling a reversal.

**Entry rule**:
1. `Lookback_high = max(D1.HIGH) for the 5 D1 bars prior to today (closed, not including today)`. `Lookback_low = min(D1.LOW)` same window. The five-bar window is taken literally from the D1 file and therefore includes Sunday D1 bars when they fall within the lookback. A weekday-only variant (skipping Sunday bars to cover exactly five full trading sessions, as H2 does for its reference bar) has not been tested and may produce different signal counts.


2. Signal on M15 intraday: a M15 bar in [00:00, 06:00 UTC) has its HIGH > `Lookback_high` (sweep of prior high) AND the M15 bar's CLOSE is below `Lookback_high` (close back inside). That bar is the signal bar. → Short. Symmetric for low sweeps → Long.
3. Entry: Open of the M15 bar immediately following the signal bar.
4. Stop: Signal bar HIGH + 5 pips (for short); signal bar LOW − 5 pips (for long).
5. Target: `Lookback_low` (the opposite 5-day extreme).
6. Time limit: 23:45 UTC of the signal day. If neither stop nor target has been hit, close at the last M15 bar of the day.

> **Implementation note**: `audit_hypotheses.py` exits at the open of the first M15 bar after the day's last bar (next-open variant). This is the same deviation noted for H1; it is causally valid and differs only when a gap follows the final bar of the day.

**Skip conditions**:
- Entry bar gaps beyond the stop: skip if `entry_price ≥ stop_price` for shorts, or `entry_price ≤ stop_price` for longs.
- Target direction: for a short (signal bar swept `Lookback_high` and closed back below), entry is at or below `Lookback_high` and `target = Lookback_low < Lookback_high ≤ entry` holds in the typical case. For a long (signal swept `Lookback_low`), `target = Lookback_high > Lookback_low ≥ entry`. After a gap, verify `target < entry` for shorts and `target > entry` for longs; skip if the inequality fails.

**Worst-case intrabar path**: When a single M15 bar covers both stop and target, record the stop as hit first.

**Hypothesis**: Positive win rate and positive expectancy after cost, in-sample and out-of-sample. The key question is whether the signal-bar reversal close predicts the daily direction at a rate meaningfully above 50%.

**Leakage controls**: The 5-day lookback uses only fully closed D1 bars (yesterday and earlier). The signal is confirmed on a closed M15 bar within the first 6 UTC hours — no use of same-day D1 close to define the signal.

---

### H5 — Weekend Gap Fill

**Premise**: Weekend price gaps (Friday close → Sunday open) tend to fill during the following week.

**Entry rule**:
1. `Gap = M15[Sunday, bar 1].OPEN − M15[Friday, last bar].CLOSE` (pips × 10,000). Computed after Sunday's first bar opens — this observation is not available until the market re-opens.
2. Qualify: `abs(Gap) > 10 pips`. Of 1,222 valid weekend pairs, 427 qualify (34.9%): 175 up-gaps, 252 down-gaps.
3. Direction: `Gap > 0` → short (target Friday close); `Gap < 0` → long.
4. Entry: Open of the **second M15 bar on Sunday** (21:15 or 22:15 UTC, depending on DST).

   > **Correction from prior version**: Entry cannot be at the first bar's open because the gap qualification requires observing that open first. Placing a pending stop order before market open based solely on `Friday_close ± 10 pips` is a valid alternative, but it conflates the entry trigger (gap > 10) with a blind pre-open order. The cleaner definition: after observing the first bar's open (and confirming `abs(gap) > 10`), enter at the second bar's open. First-bar gap erosion is small: for up-gaps, the mean gap narrows 0.5 pips during the first bar (from 27.2 to 26.6 pips), and only 1.7% of up-gaps fully reverse within the first bar. For down-gaps, the mean gap narrows 4.8 pips (from −29.2 to −24.4 pips), and 1.2% fully reverse. Second-bar entry is therefore feasible without material gap loss in the large majority of cases.

5. Stop: `M15[Sunday, bar 1].HIGH + 5 pips` for shorts; `M15[Sunday, bar 1].LOW − 5 pips` for longs. Using bar 1's extremes preserves a close, observed stop reference.
6. Target: `M15[Friday, last bar].CLOSE`.
7. Time limit: Wednesday 23:45 UTC. Skip if target is already hit by entry bar.

> **Implementation note**: `audit_hypotheses.py` exits at the open of the first M15 bar after Wednesday's last bar (next-open variant), which may be Thursday's first bar or later after a gap. Same deviation as H1/H4.

> **Implementation status**: The exploratory H5 test now includes a six-rule-adjusted 99.17% two-sided block-bootstrap interval for test-period mean net pips at 1.3 pip round-trip cost. See [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md) for the interval, negative earlier-period results, and selection and execution caveats.

**Skip conditions**:
- Target already hit by entry bar (stated above).
- Stop on the wrong side of entry after the first bar's movement: skip if `entry_price ≥ stop_price` for shorts (`M15[bar1].HIGH + 5 pips ≤ bar2.open`), or `entry_price ≤ stop_price` for longs.
- Gap has fully closed or reversed before the second bar: skip if `target ≥ entry_price` for shorts, or `target ≤ entry_price` for longs (the gap fill target is no longer ahead of entry).

**Worst-case intrabar path**: When a single M15 bar covers both stop and target, record the stop as hit first.

**Hypothesis**: positive win rate and positive expectancy after cost, in-sample and out-of-sample.

**Leakage controls**: Gap defined from two fully completed bars (Friday last bar, Sunday first bar). Entry and stop are both set after Sunday bar 1 closes. No intra-week data is used to define the signal.

---

## 11. Walk-Forward Test Plan

The following is the audit's proposed plan. The executed exploratory comparison uses the split, costs, and interval procedure documented in [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md); it does not claim to satisfy every proposed gate below.

### Sample split

```
In-Sample  (IS):  2003-05-05 → 2015-12-31  (~12.6 years, ~3,300 D1 bars)
Out-of-Sample (OOS): 2016-01-01 → 2026-11-12  (~10.9 years, ~2,800 D1 bars)
```

No parameters may be tuned using OOS data at any stage. The OOS period contains Brexit (Jun 2016), COVID (Mar 2020), USD super-cycle (2022), and post-tightening normalization (2023–2026) — four structurally distinct sub-regimes.

**Within IS**: 3-fold rolling walk-forward cross-validation:

| Fold | Train | Validate |
|------|-------|----------|
| 1 | 2003–2008 | 2009–2010 |
| 2 | 2003–2011 | 2012–2013 |
| 3 | 2003–2013 | 2014–2015 |

Parameters set on IS Fold 3 carry over to OOS without re-optimization.

---

### Transaction cost model

No spread data exists. Apply three scenarios and report all three:

| Scenario | Assumed round-trip | Usage |
|----------|-------------------|-------|
| Conservative | 2.0 pips | GFC-era or holiday periods; primary rejection gate |
| Baseline | 1.3 pips | Normal retail broker, modern era |
| Optimistic | 0.9 pips | ECN broker, tight-spread window |

**Reject any hypothesis whose positive expectancy disappears under the conservative scenario.**

**Intrabar path assumption** (required because tick data is unavailable): For any entry or stop within a single M15 bar, assume worst-case fill — for longs, assume LOW was reached before HIGH within the bar; for shorts, assume HIGH before LOW. This introduces a pessimistic bias that partially offsets the OHLC-only optimistic bias.

---

### Robustness checks (all five hypotheses)

1. **Threshold sensitivity**: Vary the core numeric threshold (e.g., the 5-pip buffer, the 10-pip gap qualifier) by ±20%. If the win rate direction flips (edge disappears or inverts) within this range, reject the hypothesis as parameter-sensitive.

2. **Regime stratification**: Compute win rate separately for three market states, defined by D1 200-bar SMA slope:
   - Uptrend: slope > +0.0003/day
   - Downtrend: slope < −0.0003/day
   - Ranging: within those bounds
   Report whether the edge is regime-universal or only appears in one state.

3. **Bootstrap confidence intervals**: 1,000 block-bootstrap resamples (block size = 20 trading days to preserve autocorrelation structure). Report 95% CI on win rate and expectancy per hypothesis.

4. **Multiple comparison correction**: 5 hypotheses tested on the same dataset. Apply Bonferroni correction: use `α = 0.01` → reject only hypotheses with `p < 0.002`. Alternatively, apply Benjamini–Hochberg FDR at 5%.

5. **Temporal stability**: Plot rolling 6-month win rate over time. If the win rate trends monotonically downward from IS to OOS, classify as overfit even if OOS average is positive.

6. **Walk-forward degradation test**: For H1, H2, H4 (momentum hypotheses), compare IS Fold 3 win rate to each OOS year's win rate. If the edge degrades by > 10 percentage points by 2026, flag as regime-dependent.

---

### Minimum evidence criteria to retain a hypothesis

| Criterion | Requirement |
|-----------|-------------|
| OOS win rate | > 50% (necessary but not sufficient) |
| OOS expectancy (baseline 1.3 pip cost) | positive |
| OOS expectancy (conservative 2.0 pip cost) | positive; negative here fails regardless of win rate |
| Bootstrap 95% CI on expectancy (lower bound) | > 0 |
| Win rate sign consistent across ≥ 3 of 5 walk-forward windows | yes |
| OOS maximum R drawdown | report; no hard threshold set a priori |

A hypothesis fails if: (a) it passes IS but fails all OOS walk-forward windows; (b) expectancy turns negative under the baseline cost assumption; (c) the 95% CI on expectancy includes zero in OOS. Maximum drawdown and consecutive-loss thresholds are reported as risk characteristics, not pass/fail gates, since they depend on position-sizing choices not specified here.

---

## 12. Data Limitations Summary

The following limitations must be disclosed in any report or publication using this data:

| Limitation | Consequence |
|-----------|-------------|
| No spread/volume data | Execution cost must be assumed, introducing model uncertainty. Results are cost-model conditional, not cost-measured. |
| No tick data | Intrabar path is unknown. Strategies with stops inside the bar's range have unresolvable fill ambiguity. Worst-case path assumption biases results pessimistically. |
| Broker timezone inferred, not confirmed | Kill zone boundary calculations may be off by 1 hour if the UTC inference is wrong. All session-based results should be re-verified on a data export with confirmed timezone metadata. |
| Six-symbol snapshot only | No other FX pairs; no index futures (ES, NQ) for correlation context; no macro event calendar. |
| XAUUSD filename vs. actual range mismatch | XAUUSD data starts 2003, not 1999. Any analysis assuming 1999 gold data is invalid. |
| Structural regime changes in IS data | Pre-2015 data includes zero-rate / QE-onset regimes. IS-trained parameters may underfit the 2022–2026 tightening cycle. |
| GFC period transaction costs underestimated | Spreads during acute crisis periods are known to widen significantly (exact magnitudes not in these files). D1 and H4 spike events from 2008–2009 are "correct" OHLC but were likely not tradeable at assumed normal-liquidity costs. |
