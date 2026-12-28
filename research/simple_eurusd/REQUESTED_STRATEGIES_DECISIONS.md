# EUR/USD Requested Strategy Families — Pre-registration Decision Memo

**Date compiled**: 2026-12-04 (corrected 2026-12-04)
**Status**: Read-only investigation. No code changed, no data modified, no backtest run.
**Scope**: Three proposed strategy families — EMA12/24+FVG-retest, CRT+EMA-filter,
RSI(7) — evaluated for causal integrity, data feasibility, and design decisions
against the existing codebase and available data files.

---

## 1. Available data — exact coverage and price side

All files are at `D:\Josué\Desktop\data`. They are standard MT5 exports:
tab-delimited `<DATE> <TIME> <OPEN> <HIGH> <LOW> <CLOSE>`. **Price side is
unknown**; the files carry no bid/ask metadata. MT5 exports are conventionally
bid-based, but this cannot be confirmed from the files themselves (see also
`WAVE2_SPEC.md` §"Timezone Reference" which notes the same limitation for timezone).
No ask or tick column is present.

| File | Rows (data, excl. header) | First bar | Last bar |
|------|---------------------------|-----------|----------|
| `EURUSD_D1_200305050000_202611120000.csv` | 7,361 | 2003-05-05 00:00 (inferred UTC) | 2026-11-12 00:00 (inferred UTC) |
| `EURUSD_H4_200305050000_202611122000.csv` | — | 2003-05-05 00:00 (inferred UTC) | 2026-11-12 20:00 (inferred UTC) |
| `EURUSD_M15_200305042100_202611122345.csv` | 587,607 | 2003-05-04 21:00 (inferred UTC) | 2026-11-12 23:45 (inferred UTC) |

**Timezone caveat**: UTC is inferred from bar boundary analysis (Sunday first M15
bar at 21:00 UTC in summer, 22:00 UTC in winter); it is not proven from metadata.
See `WAVE2_SPEC.md` §"Timezone Reference" for the evidence and its limits.

The D1 file contains approximately 1,224 Sunday-dated bars representing partial
Sunday-evening sessions (21:00–23:45 UTC). Any D1 iteration must skip weekday == 6
when looking up "prior completed trading day".

**SHA-256 digests** (sealed in `WAVE2_SPEC.md`):
- D1: `ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300`
- H4: `09f3bf873ca0ba251ffdc26dcf3902da18baf7eb2a508e011447e515891b7b10`
- M15: `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5`

---

## 2. M10 derivability

### From the Desktop M15 data

**Not derivable.** M15 bars are coarser than M10. Downsampling a 15-minute series
to 10-minute bars is not possible — OHLC bars are already aggregated, and intra-bar
price action cannot be recovered from them.

### From the JForex M1 source

A JForex M1 (one-minute, bid-side) file was downloaded on 2026-09-21:

> `D:\Josué\Documents\dukascopy-original-2026-09-21\EURUSD_1 Min_Bid_2022.08.08_2026.08.19.csv`
>
> 1,509,415 rows; SHA-256 `F43EC0BE4CD09F5BE0D0B957C9EC87E8E9544C22760A6ACF9C2BB677BD2832E6`
> (source: `openspec/explore/dukascopy-jforex-download-receipt-2026-09-21.md`)

**This file is currently unavailable** — the directory no longer exists at the
recorded path; the receipt notes it was moved to an external folder.

This is a **different and separate series** from the Desktop M15 data: different
source (Dukascopy JForex vs. MT5), different timezone encoding (EET vs. inferred UTC),
and different coverage window (2022-08-08 to 2026-08-19 only). M10 bars could in
principle be aggregated from this M1 source if it were available and timezone-
converted, but the following limitations apply to any derived M10 series:

1. **Coverage limited to 2022–2026.** Only 4 years versus the M15 data's 23 years.
   Under the existing train/validate/test splits (2003–2015 / 2016–2021 / 2022–2026
   per `WAVE2_SPEC.md`), derived M10 would cover the test period only; train and
   validation periods would be impossible.
2. **EET timezone encoding.** The JForex export timestamps use EET (UTC+2 winter /
   UTC+3 summer). Any session-anchored rule would require a DST-aware conversion
   to align with the inferred-UTC Desktop series.
3. **14,745 zero-volume M1 rows** in EURUSD (per the receipt), requiring an explicit
   gap-filling or exclusion policy before aggregation.

**Conclusion for this study**: M10 is not usable from either Desktop source. If a
complete M1 source with full history (2003–2026) and confirmed UTC metadata were
available, deriving M10 would be technically feasible; that data does not currently
exist in this workspace. All strategies should use M15 as the intraday granularity.

---

## 3. Existing CRT definition

**Primary source**: `detector/primitives/crt_range.py`

```
CRTRange(
    model: "2-candle" | "3-candle" | "multi-inside" | "multi-outside",
    high: float,          # range_high = candles[i].high
    low: float,           # range_low  = candles[i].low
    start_index: int,
    end_index: int,
    resolution: "true_break" | "false_break",
    resolved_at_index: int,
)
```

**Range construction** (`crt_range.py:54–71`): one anchor candle's high/low defines
the range. No session window, no HTF context, no indicator is embedded in the
primitive.

**Resolution logic** (`crt_range.py:74–115`):
- `true_break` — a subsequent candle **closes** strictly above `range_high` or
  strictly below `range_low`.
- `false_break` — a subsequent candle's **wick** exceeds one side of the range
  (`poke_side` is set at `crt_range.py:111`), AND a later candle's **close**
  returns to or past the midpoint `(range_high + range_low) / 2` from the poke side
  (`crt_range.py:99–109`). This is the **Turtle Soup** reversal structure — fake
  breakout followed by mean-reversion close back through the range midpoint.

**Model classification** (`crt_range.py:118–127`):
- `2-candle` — resolution at offset 1 from anchor
- `3-candle` — resolution at offset 2
- `multi-inside` — first poke at offset ≥ 2 (range held multiple bars before poke)
- `multi-outside` — resolution at offset ≥ 3 with early poke

The CRT primitive is timeframe-agnostic. It applies identically to M15 or H4 bars.

**Daily bias in the CRT pipeline**: `detector/primitives/bias.py` provides
structural-only bias evidence — each candle is classified by whether its close
falls `above`, `below`, or `inside` the *prior* candle's high/low (`bias.py:37–44`).
No moving-average bias exists anywhere in the codebase.

---

## 4. Existing FVG definition

**Primary sources**:
- `detector/primitives/fvg.py` (detector pipeline)
- `research/simple_eurusd/wave2.py:142–172` (W3 research rule, D1 FVGs on H4)

### 4.1 Formation geometry (`fvg.py:57–64`)

A Fair Value Gap (FVG) requires three consecutive bars. The `direction` label
names the **impulse** that created the gap (the middle bar's movement direction),
not the anticipated fill direction. The zone location is relative to the third
bar's close at the moment of formation.

```python
# fvg.py:60–63 — exact code, no paraphrase:
if candle3.low > candle1.high:
    return "bullish", candle3.low, candle1.high   # top=candle3.low, bottom=candle1.high

if candle3.high < candle1.low:
    return "bearish", candle1.low, candle3.high   # top=candle1.low, bottom=candle3.high
```

**"bullish" FVG** (`candle3.low > candle1.high`):
- Middle candle was a **bullish impulse** — it pushed price up from candle1 to candle3.
- Zone (`[candle1.high, candle3.low]`) is **below candle3** — below current price at
  the moment of formation.
  - **Near edge** = `zone.top = candle3.low` — zone boundary closest to current price (above).
  - **Far edge** = `zone.bottom = candle1.high` — zone boundary deepest below current price.
- Fill expectation: price retraces **down** into the zone.
- Full-fill trigger (`fvg.py:84`): `candle.low ≤ zone.bottom` — wick reaches the **far edge**.

**"bearish" FVG** (`candle3.high < candle1.low`):
- Middle candle was a **bearish impulse** — it pushed price down from candle1 to candle3.
- Zone (`[candle3.high, candle1.low]`) is **above candle3** — above current price at
  the moment of formation.
  - **Near edge** = `zone.bottom = candle3.high` — zone boundary closest to current price (below).
  - **Far edge** = `zone.top = candle1.low` — zone boundary highest above current price.
- Fill expectation: price retraces **up** into the zone.
- Full-fill trigger (`fvg.py:84`): `candle.high ≥ zone.top` — wick reaches the **far edge**.

**Cross-check with W3 spec** (`WAVE2_SPEC.md` line 277–284 and `wave2.py:148,164`):
> *"Bearish FVG (long fill trade): bar i−1 was a large bearish candle leaving an
> unfilled gap zone **above** price. Trade direction: +1 (long)."*

W3's bearish FVG condition (`signal.high < earlier.low`, `wave2.py:148`) matches
fvg.py's `candle3.high < candle1.low` — same geometry, same zone-above-price
relationship. W3 goes long (direction = 1) on a bearish FVG because the gap zone
is above price and the fill trade is a move upward into it.

### 4.2 Minimum size filter

- **Detector** (`fvg.py:30`): `(top - bottom) >= config.min_size_atr * atr(candles, i+2)` — ATR-normalized.
- **W3 research** (`wave2.py:153`): `(top - bottom) * 10000 >= 15` — fixed 15-pip floor.

### 4.3 Fill semantics (`fvg.py:67–117`)

Forward scan starting at index `i+3` (after the FVG is fully formed):
- **Bullish FVG full fill**: a subsequent candle's **low** ≤ `zone.bottom` (far edge) — the wick reached all the way through the zone.
- **Bearish FVG full fill**: a subsequent candle's **high** ≥ `zone.top` (far edge) — the wick reached all the way through the zone.

The trigger is wick-based (not close confirmation). It fires when the wick reaches the **far edge** — this is a full fill, not a near-edge tag. A **near-edge tag** (wick first entering the zone from the near side) is a distinct, more conservative trigger: `low ≤ zone.top` for bullish; `high ≥ zone.bottom` for bearish. `fvg.py` does not implement near-edge tagging.

### 4.4 W3 entry rule vs. a true FVG retest

The W3 rule (`wave2.py:155–169`) is an **anticipatory entry**, not a retest:
- Entry bar is fixed (H4 04:00 UTC of the next day, regardless of whether price
  has approached the zone yet).
- The only skip condition is if the entry bar's **open is already inside the zone**
  (`wave2.py:166`: `bottom <= entry <= top → skip`).
- Price does not need to have touched the zone before this entry fires.

A **true FVG retest** (ICT definition) requires price to have first **entered** the
FVG zone (the near edge was tagged by a wick or the bar opened inside), and the
entry is on that touch or on a confirmed close within the zone. This is a different
execution rule.

**Strategy A references "FVG retest"** — the owner must specify which semantics
are intended. See §7, Owner Decision 1.

---

## 5. Existing indicator implementations

| Indicator | Present? | Location | Type |
|-----------|----------|----------|------|
| EMA (any period) | **No** | — | — |
| RSI (any period) | **No** | — | — |
| Simple MA (SMA) | Yes, one use | `audit_hypotheses.py:284–291` | 200-bar arithmetic mean for regime label only |
| ATR | Yes | `detector/core/atr.py:24–27` | Simple arithmetic mean of 14 true ranges; **not** Wilder-smoothed |

**Convention**: "EMA" (Exponential Moving Average) throughout this memo means the
standard definition: α = 2/(N+1). For example: EMA9 uses α = 2/10 = 0.200;
EMA200 uses α = 2/201 ≈ 0.00995. No owner decision is needed on this — if a
Wilder-based EMA (sometimes called RMA, α = 1/N) were intended, that would need
to be stated explicitly; absent such a request, standard α = 2/(N+1) applies.

**RSI smoothing**: Wilder's original RSI (1978) uses α = 1/N for its internal
smoothing (not the standard EMA α). This is a separate convention specific to RSI,
not an EMA variant. For RSI(7): α = 1/7 ≈ 0.143. This is the declared convention
for the variants in §6. If a different RSI smoothing is desired, that must be
explicitly stated.

**The 200-bar SMA in `audit_hypotheses.py`** is a regime label for post-hoc analysis,
not a signal gate. It is a simple arithmetic mean, not an EMA.

All EMA and RSI code must be written from scratch for these strategies.

---

## 6. Preregisterable variants

All variants share these invariants from the existing Wave 1/2 convention:

- **Next-open entry**: signal observed on a closed bar → entry at the **open** of
  the immediately following bar of the same timeframe (`settle_trade`, `wave2.py:44`).
- **Next-open exit**: similarly, any exit condition (RSI threshold, CRT target) is
  observed on a closed bar → exit at the **open** of the following bar.
- **Max one-day hold (time exit)**: exit at the open of the bar whose timestamp is
  closest to `entry + 24 h` without exceeding it; skip the trade if no such bar
  exists within 24 h (`settle_trade`, `wave2.py:49`).
- **Invalid entry skip**: if the entry bar's open is already through the stop
  (`bar.open < stop` for longs; `bar.open > stop` for shorts), the trade is
  **skipped** — entry is not taken (`wave2.py:51–52`). The adverse gap fill rule
  does not apply at the entry bar itself.
- **Adverse gap fill** (post-entry stop bars only): if a bar *after* entry opens
  through the stop, fill at `min(stop, bar.open)` for longs;
  `max(stop, bar.open)` for shorts (`wave2.py:60`).
- **Overlap guard (per-rule)**: each rule tracks its own `last_exit`; a new entry
  is skipped if `entry_time <= last_exit` for that same rule.
- **Cost scenarios**: 0.0 / 0.9 / 1.3 / 2.0 / 3.0 / 5.0 pips roundtrip
  (matching `WAVE2_SPEC.md` §"Cost Scenarios").
- **All results are exploratory** (the full 2003–2026 history was already inspected;
  see §9).

**EMA warm-up** (standard α = 2/(N+1); initialize first N bars using SMA, then
switch to recursive EMA):

| Indicator | Bars needed before first value | At M15 | At H4 |
|-----------|-------------------------------|--------|-------|
| EMA9 | 9 | ~2.25 h | ~1.5 days |
| EMA21 | 21 | ~5.25 h | ~3.5 days |
| EMA50 | 50 | ~12.5 h | ~8 days |
| EMA200 | 200 | ~50 h (~2 days) | ~33 days |
| RSI(7) Wilder | 7 close changes (8 bars: indices 0–7); **first value at index 7** (0-based); index 8 = first recursive update | ~2 h | ~1.3 days |

The first valid signal for any variant is after the longest warm-up in that
variant's indicator set has elapsed. Record the exact first valid bar index in the
frozen spec before running any backtest.

---

### RSI variants (RSI-C1 through RSI-C4)

The owner specified RSI period 7 only ("nada más"). These four variants capture
all combinations of the stated exit levels. No stop-loss other than the 24-hour
time cap is defined — the RSI exit level is the only target.

**Entry semantics: crossing only** (declared). A new short entry fires only when
RSI crosses downward through 45: prior closed bar RSI > 45 AND current closed bar
RSI ≤ 45. A new long entry fires only when RSI crosses upward through 55: prior
closed bar RSI < 55 AND current closed bar RSI ≥ 55. One entry fires per crossing
event; the overlap guard (one trade at a time per variant) prevents a second entry
while a trade is open.

**Exit semantics** (identical across all four variants):
- RSI exit is observed on a closed bar; exit executed at open of the following bar.
- Time exit: open of bar at entry + 24 h (whichever comes first).

---

#### Variant RSI-C1

Short entry: RSI ≤ 45. Short exit: RSI ≤ 25.
Long entry: RSI ≥ 55. Long exit: RSI ≥ 70.

| Field | Definition |
|-------|------------|
| Indicator | RSI(7), Wilder smoothing (α = 1/7). Seed: SMA(7) for first 7 price-change observations, then recursive Wilder. |
| Short entry signal | Closed M15 bar whose RSI ≤ 45. |
| Short exit (RSI) | First subsequent M15 close with RSI ≤ 25; exit at next-bar open. |
| Long entry signal | Closed M15 bar whose RSI ≥ 55. |
| Long exit (RSI) | First subsequent M15 close with RSI ≥ 70; exit at next-bar open. |
| Time exit | Open of M15 bar at entry + 24 h. |
| Stop | None. Time exit is the only forced exit if the RSI target is not reached. |
| Timeframe | M15 only. |

---

#### Variant RSI-C2

Short entry: RSI ≤ 45. Short exit: RSI ≤ **20** (tighter).
Long entry: RSI ≥ 55. Long exit: RSI ≥ **70** (same as C1).

All fields identical to RSI-C1 except:
- Short exit target: first M15 close with RSI ≤ **20**.

---

#### Variant RSI-C3

Short entry: RSI ≤ 45. Short exit: RSI ≤ **25** (same as C1).
Long entry: RSI ≥ 55. Long exit: RSI ≥ **75** (tighter).

All fields identical to RSI-C1 except:
- Long exit target: first M15 close with RSI ≥ **75**.

---

#### Variant RSI-C4

Short entry: RSI ≤ 45. Short exit: RSI ≤ **20** (tighter).
Long entry: RSI ≥ 55. Long exit: RSI ≥ **75** (tighter).

All fields identical to RSI-C1 except:
- Short exit target: first M15 close with RSI ≤ **20**.
- Long exit target: first M15 close with RSI ≥ **75**.

---

### CRT variants

The owner requested CRT on **both M15 and H4**. Both timeframes are testable as
separate variants with no choice required. Each is paired with both filter types
below.

**All-four EMA filter — two faithful interpretations of "EMA9/21/50/200":**

| Filter type | Long condition at resolution bar's close | Short condition |
|-------------|------------------------------------------|-----------------|
| **Price-side** | close > EMA9 AND close > EMA21 AND close > EMA50 AND close > EMA200 | close < EMA9 AND close < EMA21 AND close < EMA50 AND close < EMA200 |
| **Strict stack** | EMA9 > EMA21 AND EMA21 > EMA50 AND EMA50 > EMA200 | EMA9 < EMA21 AND EMA21 < EMA50 AND EMA50 < EMA200 |

Price-side checks where **price** sits relative to each EMA line. Strict stack
checks only whether the **EMA lines themselves** are ordered (price may be
anywhere). Both faithfully use all four EMAs and produce distinct signal sets.
Both should be preregistered simultaneously to avoid snooping the filter choice.

**CRT signal** — two resolution types, eight variants total (four false_break, four true_break):

| Resolution | Signal condition (`crt_range.py:74–115`) | Trade direction |
|------------|------------------------------------------|-----------------|
| `false_break` | Wick pokes above `range_high`; later close reverses past midpoint → **short** | mean-reversion |
| `false_break` | Wick pokes below `range_low`; later close reverses past midpoint → **long** | mean-reversion |
| `true_break` | Close strictly above `range_high` → **long** | continuation |
| `true_break` | Close strictly below `range_low` → **short** | continuation |

**Stop and target** (common to all four CRT variants):
- Stop: opposite edge of the CRT range + 5-pip buffer.
  Long: `range_low − 0.0005`; Short: `range_high + 0.0005`.
- Target: `entry ± (range_high − range_low)` (1× range width extension).
  Replace with time exit if target is not reached within 24 h.

**Entry**: open of the bar immediately following the resolution bar (next-open convention).

**EMAs**: all computed on the **same timeframe as the CRT** (M15 EMAs for M15 CRT;
H4 EMAs for H4 CRT). EMAs are evaluated at the close of the **resolution bar**.

---

#### Variant CRT-M15-PRICE

CRT on M15; `false_break` resolution; price-side all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | M15 |
| CRT resolution | `false_break` |
| EMA filter | Price-side (close vs. EMA9/21/50/200 on M15) |
| Warm-up | 200 M15 bars for EMA200 (~50 h) |

---

#### Variant CRT-M15-STACK

CRT on M15; `false_break` resolution; strict-stack all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | M15 |
| CRT resolution | `false_break` |
| EMA filter | Strict stack (EMA9 > EMA21 > EMA50 > EMA200 ordering on M15) |
| Warm-up | 200 M15 bars for EMA200 (~50 h) |

---

#### Variant CRT-H4-PRICE

CRT on H4; `false_break` resolution; price-side all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | H4 |
| CRT resolution | `false_break` |
| EMA filter | Price-side (close vs. EMA9/21/50/200 on H4) |
| Warm-up | 200 H4 bars (~33 trading days) |

---

#### Variant CRT-H4-STACK

CRT on H4; strict-stack all-four filter; `false_break` only.

| Field | Value |
|-------|-------|
| CRT timeframe | H4 |
| CRT resolution | `false_break` |
| EMA filter | Strict stack (EMA9 > EMA21 > EMA50 > EMA200 ordering on H4) |
| Warm-up | 200 H4 bars (~33 trading days) |

---

#### Variant CRT-M15-TRUE-PRICE

CRT on M15; `true_break` resolution; price-side all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | M15 |
| CRT resolution | `true_break` (close outside range → continuation) |
| EMA filter | Price-side (close vs. EMA9/21/50/200 on M15) |
| Warm-up | 200 M15 bars for EMA200 (~50 h) |

---

#### Variant CRT-M15-TRUE-STACK

CRT on M15; `true_break` resolution; strict-stack all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | M15 |
| CRT resolution | `true_break` (close outside range → continuation) |
| EMA filter | Strict stack (EMA9 > EMA21 > EMA50 > EMA200 ordering on M15) |
| Warm-up | 200 M15 bars for EMA200 (~50 h) |

---

#### Variant CRT-H4-TRUE-PRICE

CRT on H4; `true_break` resolution; price-side all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | H4 |
| CRT resolution | `true_break` (close outside range → continuation) |
| EMA filter | Price-side (close vs. EMA9/21/50/200 on H4) |
| Warm-up | 200 H4 bars (~33 trading days) |

---

#### Variant CRT-H4-TRUE-STACK

CRT on H4; `true_break` resolution; strict-stack all-four filter.

| Field | Value |
|-------|-------|
| CRT timeframe | H4 |
| CRT resolution | `true_break` (close outside range → continuation) |
| EMA filter | Strict stack (EMA9 > EMA21 > EMA50 > EMA200 ordering on H4) |
| Warm-up | 200 H4 bars (~33 trading days) |

---

## 7. Owner decisions needed

The following are **genuine product intent questions** that cannot be answered
from the existing code or spec context.

---

### Owner Decision 1 — "FVG retest" semantics in Strategy A

Strategy A is described as "EMA12/24 breakout in the daily direction with FVG
retest." The phrase "FVG retest" has two distinct execution interpretations:

| Interpretation | Entry trigger | Relationship to W3 |
|----------------|---------------|---------------------|
| **Pre-zone (W3-style)** | Enter at the open of the bar following the signal, as long as that open is NOT already inside the FVG zone. Price has not needed to touch the zone. Skip if the open is inside. | This is W3's rule (`wave2.py:166`). An anticipatory entry, not a true retest. |
| **True ICT retest** | Wait for a bar's wick or open to first enter the FVG zone (the near edge is tagged). Enter on that bar's next open. | Price must have actually touched the zone boundary first. More conservative; fewer entries. |

The two designs share the same FVG detection logic but differ on when the entry
fires relative to the zone. They produce different trade lists and different
exposure durations.

---

### Owner Decision 2 — "Daily direction" in Strategy A

Strategy A references a "daily direction" to filter the EMA12/24+FVG signal.
"Daily direction" is ambiguous without further specification. Three concrete
interpretations:

| Interpretation | How it is defined | Properties |
|----------------|-------------------|------------|
| **(a) Prior completed D1 candle** | The most recently closed weekday D1 bar's body: `close > open` → bullish; `close < open` → bearish; `close == open` → no trade. Set once per trading day at the opening of the next D1 bar (00:00 UTC). | Simplest. Flips infrequently — only once per day. No indicator required. |
| **(b) D1 EMA alignment** | The relationship of D1 EMA12 to D1 EMA24 on the closed prior D1 bar: `EMA12 > EMA24` → bullish day; `EMA12 < EMA24` → bearish day. | Requires a D1 EMA series. Smoother than a single candle body; changes less often than the candle body. |
| **(c) D1 structure** | A structural definition such as "price is above the prior D1 swing high" or "last completed D1 bar was an up-close above a key level." | Fully subjective; not implementable without an explicit structural rule. Not preregisterable as stated. |

Options (a) and (b) are both implementable with the available D1 data. They produce
different direction assignments on many days. The choice determines what fraction of
M15 signals get filtered and in which direction. **This decision is required before
any Signal A variant can be registered or tested.**

---

## 8. What is fully derivable from code and context

No owner input needed for these decisions:

| Decision | Fixed value | Source |
|----------|-------------|--------|
| FVG: "bullish" = bullish impulse, zone below current price | `fvg.py:60–61` | Code |
| FVG: "bearish" = bearish impulse, zone above current price | `fvg.py:62–63` | Code |
| FVG fill = first wick touch, not close confirmation | `fvg.py:84,109` | Code |
| FVG retest skip condition in W3 | `wave2.py:166` — open inside zone → skip | Code |
| CRT resolution = Turtle Soup (false_break) or true_break | `crt_range.py:74–115` | Code |
| EMA = standard α = 2/(N+1) | Conventional definition; no Wilder variant was requested | Convention |
| RSI smoothing = Wilder's (α = 1/N) | Wilder 1978; declared convention for this spec | Convention |
| RSI period = 7 | Owner specified | Owner |
| RSI has no stop-loss | Owner specified ("nada más" beyond RSI) | Owner |
| Next-open fill for entries and exits | `wave2.py:49`, `settle_trade` | Code |
| Adverse gap fill | `wave2.py:60` | Code |
| Max hold cap = 24 h | `settle_trade` parameter | Code |
| M15 is the finest available intraday timeframe | No M1/M10 available; see §2 | Filesystem |
| All results are exploratory | Full 2003–2026 history was already inspected | `WAVE2_SPEC.md` §"Exploratory Label" |
| Cost scenarios | 0.0 / 0.9 / 1.3 / 2.0 / 3.0 / 5.0 pips roundtrip | `WAVE2_SPEC.md` §"Cost Scenarios" |
| Split boundaries | Train 2003–2015 / Validation 2016–2021 / Test 2022–2026 | `WAVE2_SPEC.md` §"Chronological Splits" |
| Family multiple-testing correction | Bonferroni: α_adj = 0.05 / (number of variants). RSI family (4): α_adj = 0.0125 → 98.75% CI; CRT family (8): α_adj = 0.00625 → 99.375% CI | `WAVE2_SPEC.md` for Wave 2 |

---

## 9. Data-snooping note

The entire 2003–2026 history has been examined during the Wave 1 data audit
and Wave 1/2 rule-design phases. Any backtest over this same history is in-sample
relative to that prior inspection, regardless of how different the new rules look.
All results are exploratory only.

Gate 1 of the promotion criteria (`WAVE2_SPEC.md` §"Exploratory Label") requires
at least 6 months of prospective paper-trading records *after* 2026-11-12 with
verified execution timestamps. This gate applies equally to these new strategy
families. No historical backtest result — including any result over the
2022–2026 "test" period — satisfies Gate 1.

---

## 10. RSI-only pretest protocol (self-contained)

This section is a complete, executable specification for testing RSI-C1 through
RSI-C4 without any other indicator or filter. It reuses all infrastructure from
`wave2.py` and `audit_hypotheses.py`.

### Data

```
File: D:\Josué\Desktop\data\EURUSD_M15_200305042100_202611122345.csv
SHA-256: 3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5
Loaded via: research/simple_eurusd/experiment.py::load_bars (same as Wave 1/2)
Timezone: inferred UTC (not verified)
```

### RSI(7) Wilder implementation

```
rsi_period = 7
seed_bars   = 7      # 7 close changes at indices 1..7 → SMA for initial avg_gain, avg_loss
warm_up     = 7      # first RSI value at index 7 (0-based); index 8 is first Wilder recursive update

For bar j >= 7:
    gain = max(0, close[j] - close[j-1])
    loss = max(0, close[j-1] - close[j])

    if j == 7:          # seed — exactly 7 close changes accumulated (indices 1..7)
        avg_gain = sum(gains[1..7]) / 7
        avg_loss = sum(losses[1..7]) / 7
    else:               # j >= 8: Wilder smoothing
        avg_gain = (avg_gain * 6 + gain) / 7
        avg_loss = (avg_loss * 6 + loss) / 7

    RS  = avg_gain / avg_loss   if avg_loss > 0 else inf
    RSI = 100 - 100 / (1 + RS) if avg_loss > 0 else 100
```

Bars before index 7 (0-indexed) produce no RSI; no signals are generated for them.

### Entry

**Entry semantics: crossing only** (declared). Short entry: prior bar RSI > 45
AND current bar RSI ≤ 45. Long entry: prior bar RSI < 55 AND current bar RSI ≥ 55.

Entry price: **open of the M15 bar immediately following the signal bar**.

### Exit

For each of the four variants, the RSI exit threshold is checked on each
subsequent closed bar:

| Variant | Short exits when | Long exits when |
|---------|-----------------|-----------------|
| RSI-C1 | RSI ≤ 25 | RSI ≥ 70 |
| RSI-C2 | RSI ≤ 20 | RSI ≥ 70 |
| RSI-C3 | RSI ≤ 25 | RSI ≥ 75 |
| RSI-C4 | RSI ≤ 20 | RSI ≥ 75 |

Exit price: **open of the M15 bar immediately following the bar that triggered
the exit RSI condition**.

Time exit: open of the M15 bar at `entry_time + 24 h`, if the RSI exit has not
fired yet. If this bar does not exist in the data, use the last available M15 bar
within 24 h.

No stop-loss.

### Overlap guard

Each of RSI-C1 through RSI-C4 tracks its own `last_exit` timestamp. A new entry
is skipped if `entry_time <= last_exit` for that same variant. No cross-variant
overlap guard.

### Splits and cost scenarios

Same as Wave 2: Train 2003–2015 / Validation 2016–2021 / Test 2022–2026.
Cost scenarios: 0.0 / 0.9 / 1.3 / 2.0 / 3.0 / 5.0 pips roundtrip.
Financing: 0.2 pips per overnight midnight crossing (long); 0.3 pips (short),
matching `audit_hypotheses.py:233`.

### Bootstrap and multiple-testing

Block bootstrap (seed = 20261202, block = 20 trades): 500 resamples for train
and validation; 5000 for test. Report 95% CI for all periods; additionally
report 98.75% CI for the test period on each variant (Bonferroni for 4 variants:
α_adj = 0.05/4 = 0.0125 → 1 − 0.0125/2 = 98.75%).

### Pre-registration requirement

Before running any variant:
1. Record the declared entry semantics (crossing-only, as declared in §6) in a
   frozen spec file.
2. Compute SHA-256 of that spec file and record it before any results are examined.
3. Verify SHA-256 of the M15 source CSV matches the value above.
4. Record the first valid signal bar index (first bar at index ≥ 7 where RSI is
   defined after warm-up is complete).

No result may be examined before all four variants are computed simultaneously.

---

## 11. Summary: remaining owner questions

| # | Question | Blocks which variants |
|---|----------|----------------------|
| **Q1** | **Strategy A complete mechanics** (all three aspects must be declared together before any variant can be registered): (a) exact D1 bias definition — prior D1 candle body, D1 EMA12/24 alignment, or structural rule; (b) EMA12/24 breakout event definition — what constitutes the breakout signal on what timeframe; (c) FVG retest trigger — pre-zone anticipatory open (W3-style) or true ICT retest requiring near-edge tag first. | Strategy A (EMA12/24+FVG) entirely |

The twelve RSI and CRT variants in §6 are fully causal as written. RSI entry
semantics is declared as crossing-only (see §6). All eight CRT variants and all
four RSI variants can be registered immediately — none has an open question.
Strategy A remains blocked on Q1.
