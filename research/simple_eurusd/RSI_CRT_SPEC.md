# EUR/USD RSI(7) + CRT Strategy Families — Frozen Specification

**Specification date**: 2026-12-04
**Status**: Pre-registration — no backtest results examined before this document was written.
**Branch**: jmendozacr/eurusd-backtest
**Variants**: 4 RSI + 8 CRT = 12 total

This document freezes the complete, executable specification for 12 exploratory
variants across two independent rule families. All results produced from this spec
are labelled **exploratory**: the full 2003–2026 history was already inspected
during prior Wave 1 and Wave 2 design phases. No historical backtest result over
this data satisfies Gate 1 of the promotion criteria (requires ≥ 6 months of
prospective paper-trade records after 2026-11-12 with verified execution timestamps).

**SHA-256 of this file**: record externally before examining results (self-referential hashes do not converge; hash the final committed file and record it in the implementation script's `SPEC_SHA256` constant, following the `wave2.py` convention)

---

## 1. Source data

All files at `D:\Josué\Desktop\data`. MT5 export format: tab-delimited
`<DATE> <TIME> <OPEN> <HIGH> <LOW> <CLOSE>`. Price side unknown (conventionally
bid; not confirmed by metadata). Timezone inferred UTC from bar-boundary analysis;
not proven from file metadata.

| File | SHA-256 |
|------|---------|
| `EURUSD_D1_200305050000_202611120000.csv` | `ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300` |
| `EURUSD_H4_200305050000_202611122000.csv` | `09f3bf873ca0ba251ffdc26dcf3902da18baf7eb2a508e011447e515891b7b10` |
| `EURUSD_M15_200305042100_202611122345.csv` | `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5` |

Verify these digests before running any variant.

---

## 2. Shared execution conventions

These conventions apply to all 12 variants and must not be changed without
issuing a new frozen spec.

- **Next-open entry**: signal observed on a closed bar → entry at the open of the
  immediately following bar of the same timeframe.
- **Next-open exit**: any exit condition observed on a closed bar → exit at the open
  of the following bar.
- **Max hold (time exit)**: exit at the open of the first bar whose timestamp is
  strictly after `entry_time` and within `(0, 24 h]` of `entry_time`. Skip the
  trade if no such bar exists in the data. A bar whose open timestamp equals
  `entry_time` exactly is not a valid time-exit bar.
- **Invalid entry skip**: if the entry bar's open is already through the stop level
  (`open < stop` for longs; `open > stop` for shorts), the trade is skipped entirely.
  Reference: `wave2.py:51–52`.
- **Adverse gap fill** (post-entry stop bars only): if a bar *after* entry opens
  through the stop, fill at `min(stop, bar.open)` for longs; `max(stop, bar.open)`
  for shorts. Reference: `wave2.py:60`.
- **Overlap guard**: each variant tracks its own `last_exit` timestamp; a new entry
  is skipped if `entry_time <= last_exit` for that same variant. No cross-variant
  overlap guard.
- **Financing**: 0.2 pips per overnight midnight crossing (long); 0.3 pips (short),
  per `audit_hypotheses.py:233`.

---

## 3. Wilder RSI(7) implementation (corrected)

```
rsi_period = 7
# 7 close changes at indices 1..7 → SMA for initial avg_gain, avg_loss
# first RSI value at index 7 (0-based); index 8 is first Wilder recursive update

For bar j >= 7:
    gain = max(0, close[j] - close[j-1])
    loss = max(0, close[j-1] - close[j])

    if j == 7:          # seed — exactly 7 close changes accumulated (indices 1..7)
        avg_gain = sum(gains[1..7]) / 7
        avg_loss = sum(losses[1..7]) / 7
    else:               # j >= 8: Wilder smoothing (alpha = 1/7)
        avg_gain = (avg_gain * 6 + gain) / 7
        avg_loss = (avg_loss * 6 + loss) / 7

    RS  = avg_gain / avg_loss   if avg_loss > 0 else inf
    RSI = 100 - 100 / (1 + RS) if avg_loss > 0 else 100
```

**Zero-denominator cases** (declared; do not default to 100 for a flat series):

| avg_gain | avg_loss | RSI |
|----------|----------|-----|
| 0 | 0 | **50** (flat series; no directional bias) |
| > 0 | 0 | **100** |
| 0 | > 0 | **0** |

Bars before index 7 (0-indexed) produce no RSI; no signals are generated for them.
RSI smoothing: Wilder's original definition, α = 1/7 ≈ 0.143. This is the declared
convention for this spec; it is not asserted to be universal.

Seed detail: `avg_gain` = arithmetic mean of the 7 gain values at indices 1..7
(where `gain[j] = max(0, close[j] - close[j-1])`); `avg_loss` = arithmetic mean of
the 7 loss values. The price change at index 7 is included in the seed average —
it is NOT reserved for a first recursive update.

---

## 4. RSI family (4 variants)

### 4.1 Shared RSI rules

- **Indicator**: RSI(7) Wilder as defined in §3.
- **Timeframe**: M15 only.
- **Entry semantics: crossing only** (declared). Short entry: prior closed bar
  RSI > 45 AND current closed bar RSI ≤ 45. Long entry: prior closed bar RSI < 55
  AND current closed bar RSI ≥ 55. One entry per crossing event.
- **Entry price**: open of the M15 bar immediately following the signal bar.
- **Exit semantics**: RSI exit condition checked on each subsequent closed bar;
  exit at open of the following bar.
- **Time exit**: open of the first M15 bar strictly after entry and within
  (0, 24 h] of `entry_time` (whichever fires first). Skip trade if no valid
  successor bar exists.
- **Stop-loss**: none. The RSI exit level and the 24 h time cap are the only
  forced exits.
- **Warm-up**: first valid signal requires index ≥ 8 (index 7 produces the seed RSI
  value with no prior bar RSI for the crossing check; index 8 is the first bar where
  a crossing can be detected).

### 4.2 Variant definitions

| Variant | Short entry | Short exit | Long entry | Long exit |
|---------|-------------|------------|------------|-----------|
| **RSI-C1** | RSI crosses ≤ 45 | RSI ≤ 25 (first bar) | RSI crosses ≥ 55 | RSI ≥ 70 (first bar) |
| **RSI-C2** | RSI crosses ≤ 45 | RSI ≤ 20 (first bar) | RSI crosses ≥ 55 | RSI ≥ 70 (first bar) |
| **RSI-C3** | RSI crosses ≤ 45 | RSI ≤ 25 (first bar) | RSI crosses ≥ 55 | RSI ≥ 75 (first bar) |
| **RSI-C4** | RSI crosses ≤ 45 | RSI ≤ 20 (first bar) | RSI crosses ≥ 55 | RSI ≥ 75 (first bar) |

"First bar" means the first closed M15 bar after entry that meets the exit RSI
condition; exit is at the open of the bar following that signal bar.

---

## 5. CRT family (8 variants)

### 5.1 CRT primitive

Source: `detector/primitives/crt_range.py`. The CRT primitive is timeframe-agnostic.

**Range**: single anchor candle's high/low defines the range.

**Resolution types**:

| Type | Condition | Trade direction |
|------|-----------|-----------------|
| `false_break` | Wick pokes above `range_high`; later close reverses past midpoint | Poke above → **short**; poke below → **long** |
| `true_break` | Close strictly outside range | Close above `range_high` → **long**; close below `range_low` → **short** |

### 5.2 EMA filter — two faithful all-four interpretations

EMA convention: standard α = 2/(N+1). Initialize with SMA(N) on first N bars,
then switch to recursive EMA. All EMAs computed on the same timeframe as the CRT.
Evaluated at the close of the resolution bar.

| Filter type | Long condition | Short condition |
|-------------|----------------|-----------------|
| **Price-side** | close > EMA9 AND close > EMA21 AND close > EMA50 AND close > EMA200 | close < EMA9 AND close < EMA21 AND close < EMA50 AND close < EMA200 |
| **Strict stack** | EMA9 > EMA21 AND EMA21 > EMA50 AND EMA50 > EMA200 | EMA9 < EMA21 AND EMA21 < EMA50 AND EMA50 < EMA200 |

### 5.3 Shared CRT execution rules

- **Stop**: opposite edge of CRT range + 5-pip buffer.
  Long: `range_low − 0.0005`; Short: `range_high + 0.0005`.
- **Target**: `entry ± (range_high − range_low)` (1× range extension).
- **Entry**: open of the bar immediately following the resolution bar.
- **Exit detection (intrabar, via OHLC high/low)**: stop and target are detected
  using each subsequent bar's high and low, not its close. If both stop and target
  are touched within the same bar, **stop takes priority**. Reference:
  `wave2.py:57–63` checks stop before target on each candle.
- **Adverse gap fill** (see §2): if a bar after entry opens through the stop,
  fill at `min(stop, bar.open)` for longs; `max(stop, bar.open)` for shorts.
- **Time exit**: open of the first bar strictly after entry and within (0, 24 h]
  of `entry_time`, if stop/target not reached first. Skip if no such bar exists.
- **Warm-up**: 200 bars of same timeframe for EMA200 (the longest EMA). M15: ~50 h;
  H4: ~33 trading days.

### 5.4 Variant definitions

| Variant | Timeframe | Resolution | Filter | Warm-up |
|---------|-----------|------------|--------|---------|
| **CRT-M15-PRICE** | M15 | `false_break` | Price-side | 200 M15 bars |
| **CRT-M15-STACK** | M15 | `false_break` | Strict stack | 200 M15 bars |
| **CRT-H4-PRICE** | H4 | `false_break` | Price-side | 200 H4 bars |
| **CRT-H4-STACK** | H4 | `false_break` | Strict stack | 200 H4 bars |
| **CRT-M15-TRUE-PRICE** | M15 | `true_break` | Price-side | 200 M15 bars |
| **CRT-M15-TRUE-STACK** | M15 | `true_break` | Strict stack | 200 M15 bars |
| **CRT-H4-TRUE-PRICE** | H4 | `true_break` | Price-side | 200 H4 bars |
| **CRT-H4-TRUE-STACK** | H4 | `true_break` | Strict stack | 200 H4 bars |

---

## 6. Chronological splits

Same boundaries as Wave 2 (`WAVE2_SPEC.md`):

| Period | Date range |
|--------|------------|
| Train | 2003-05-05 — 2015-12-31 |
| Validation | 2016-01-01 — 2021-12-31 |
| Test | 2022-01-01 — 2026-11-12 |

---

## 7. Cost scenarios

Roundtrip pip cost (spread + slippage): 0.0 / 0.9 / 1.3 / 2.0 / 3.0 / 5.0 pips.
Report net pips and pip mean for each scenario.

---

## 8. Bootstrap and multiple-testing

Block bootstrap: circular, block = 20 trades, seed = 20261202.
Resamples: 500 for train and validation; 5000 for test.
Report 95% CI for all periods.

**Bonferroni family correction** (applied within each family, not across families):

| Family | Variants | α_adj | Report CI |
|--------|----------|-------|-----------|
| RSI | 4 | 0.0125 | 98.75% |
| CRT | 8 | 0.00625 | 99.375% |

The per-family correction does not adjust significance thresholds across families.
A positive test result in the RSI family does not cross-adjust CRT family p-values,
and vice versa. No promotion claim should imply that combined success across both
families provides stronger family-level evidence than each family achieves
independently under its own Bonferroni correction.

---

## 9. Pre-registration requirements

Before running any variant:

1. Verify SHA-256 of each source file against §1 values.
2. Compute SHA-256 of this spec file; record it **externally** (e.g., in the
   implementation script's `SPEC_SHA256` constant, following `wave2.py`'s
   convention). Do **not** edit this spec file after hashing — self-referential
   hashes do not converge, so the hash must live outside the hashed file.
3. Record the first valid signal bar index for each variant (first bar index where
   all indicators have completed warm-up).
4. Commit this spec file to the repository and record its SHA-256 in the
   implementation script before examining any result.

No result may be examined before all variants in a family are computed simultaneously.
No parameter may be changed after any result is examined.
