# EUR/USD 4H CRT + EMA Model #1: frozen-script research result

## Decision

The owner's exact retest model does not show a robust EUR/USD edge in this local OHLC test. At the predeclared 1.3-pip roundtrip cost, the TradingView-style path approximation loses **2,049.8 pips across 1,163 filled trades** (−1.76 pips/trade, −112.73 R). Train, validation, and test are negative. The held-out test's trade-level 95% interval includes zero, so it alone is inconclusive; the full history's interval is [−3.28, −0.24] pips/trade. A conservative stop-first interpretation of ambiguous bars is substantially worse. The exact script also misses a strict ≤24-hour portfolio rule on 59 trades (5.1%).

This is an independently written OHLC emulation, not a TradingView execution or parity claim. The stored transcription is [pine_crt_ema_model1_reference.pine](pine_crt_ema_model1_reference.pine), SHA-256 `97e91f60c106dc72dfc11000fac91e9168d341c5da49f577915616838ef1db86`. The translation and all choices were frozen in [pine_crt_ema_model1_spec.md](pine_crt_ema_model1_spec.md) before viewing P&L.

### Errata and interpretation

- The SHA-256 proves identity of the stored transcription and the file supplied to this worker. It does not independently establish byte identity with the owner's original message.
- The historical CSV OHLC quote side is unknown. No evidence establishes that it is midpoint data.
- The at-or-after-24-hour exit sensitivity is **not** a strict ≤24-hour portfolio implementation: 43 trades exceed 24 hours across market-data gaps.
- Exact TradingView parity is unverified. In 556 of 1,163 primary trades, both stop and target lie within the exit candle's OHLC range; the execution-path choice materially changes the reported P&L and the resulting trade sequence.

## Primary result at 1.3 pips roundtrip

Entries are assigned to disjoint chronological cohorts. No parameter was selected on validation or test.

| Cohort | Entry dates | Trades | Net pips | Net R | Pips/trade | 95% CI, pips/trade | >24h |
|---|---|---:|---:|---:|---:|---:|---:|
| Train | 2003–2014 | 638 | −1,620.9 | −66.82 | −2.541 | [−4.838, −0.243] | 34 |
| Validation | 2015–2020 | 262 | −25.1 | −17.19 | −0.096 | [−2.579, 2.387] | 6 |
| Test | 2021–2026-11-12 | 263 | −403.8 | −28.73 | −1.535 | [−4.355, 1.284] | 19 |
| All | 2003–2026-11-12 | 1,163 | −2,049.8 | −112.73 | −1.763 | [−3.282, −0.243] | 59 |

The trade-level intervals use a normal 1.96 standard-error approximation. They do not correct for serial dependence, changing market regimes, or research selection. The test ends with a historical 2026-11-12 file; it is **not a fresh forward test**.

## Cost and execution sensitivity

| Roundtrip cost, pips | Exact script, TV path net pips | Exact script, pips/trade | At/after 24h variant net pips |
|---:|---:|---:|---:|
| 0 | −537.9 | −0.463 | −570.9 |
| 0.9 | −1,584.6 | −1.363 | −1,625.7 |
| 1.3 | −2,049.8 | −1.763 | −2,094.5 |
| 2 | −2,863.9 | −2.463 | −2,914.9 |
| 3 | −4,026.9 | −3.463 | −4,086.9 |
| 5 | −6,352.9 | −5.463 | −6,430.9 |

The separate **predeclared 24-hour cap sensitivity** exits at the first available M15 open at or after 24 hours. It produces 1,172 trades, −2,094.5 net pips, −111.88 R, and −1.787 pips/trade at 1.3 pips. Its test cohort has 265 trades, −454.2 pips, and [−4.088, 0.660] pips/trade. It is not the owner script. Weekend and market-data gaps still leave 43 capped trades longer than 24 hours because no bar exists at the deadline; a literal portfolio rule would need a separate before-close policy, which was not tested.

For OHLC path ambiguity, the primary run uses TradingView's documented open→high→low→close when the open is nearer the high, and open→low→high→close otherwise. On 556 primary trades, the exit candle's range includes both stop and target. A conservative stop-first re-simulation changes subsequent setups as well as exits: 1,175 trades, **−18,978.2 pips, −669.39 R**, and −16.152 pips/trade at 1.3 pips; test is −3,622.4 pips across 269 trades. This is a stress bound, not a claim that every stop occurred first. TradingView's [broker emulator documentation](https://www.tradingview.com/pine-script-docs/concepts/strategies/) also explains next-tick order activation and the default price-only limit-fill assumption. The [higher-timeframe request documentation](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/) supports the completed `[1]` H4 value with `lookahead_on` at the start of the next H4 period.

## Event counts and stability

The primary path has 10,465 CRT activations, 7,172 setup expiries or invalidations, 1,637 limit submissions, 1,163 fills, 474 unfilled cancellations, 1,091 later bracket exits, and 72 entry-bar bracket exits. No order or position remains at the data end. The fill rate per submitted limit is 71.0%. Source geometry rejection count is zero in this run; that does not weaken the rule. The exact script's median holding duration is 2.75 hours. Of 24 calendar years, 9 have positive net pips at 1.3 pips; 2026 is partial.

| Year | Net pips | Year | Net pips | Year | Net pips |
|---:|---:|---:|---:|---:|---:|
| 2003 | −31.2 | 2011 | −517.0 | 2019 | −74.5 |
| 2004 | 145.5 | 2012 | −269.2 | 2020 | 32.7 |
| 2005 | −327.5 | 2013 | −432.7 | 2021 | −288.3 |
| 2006 | 1.0 | 2014 | −287.4 | 2022 | 175.5 |
| 2007 | −265.5 | 2015 | −11.3 | 2023 | −41.4 |
| 2008 | 287.8 | 2016 | −99.5 | 2024 | −197.2 |
| 2009 | −125.5 | 2017 | 70.6 | 2025 | 32.4 |
| 2010 | 200.8 | 2018 | 56.9 | 2026* | −84.8 |

## Data and reproducibility

The local MT5 files contain 587,607 EUR/USD M15 bars and 37,969 H4 bars from 2003-05-04 through 2026-11-12. All 35,461 H4 periods with a complete set of 16 M15 candles match M15-derived OHLC within 0.000011; 2,508 H4 periods have incomplete M15 coverage. Both series use aligned four-hour wall-clock boundaries in the file, but their timezone and equivalence to a chosen TradingView symbol/session are unknown. One pip is 0.0001. The one-tick stop buffer assumes `syminfo.mintick = 0.00001` from the source price precision; the actual TradingView symbol tick is unverified. Input file hashes and full numerical output are in [pine_crt_ema_model1_results.json](pine_crt_ema_model1_results.json).

Run from repository root:

```sh
python -m unittest research/simple_eurusd/tests/test_pine_crt_ema_model1.py
python research/simple_eurusd/pine_crt_ema_model1.py
```

The CSVs are OHLC with unknown quote side and without bid/ask, actual spread, slippage, liquidity, financing, or limit queue information. The flat roundtrip costs stress some of these omissions but cannot reconstruct quote-side fills. The limit fill model follows TradingView's default touched-price assumption; real orders can fail to fill. A TradingView run on the same symbol, timeframe, and price history is required to assess parity. These are historical research results, not live-trading evidence.
