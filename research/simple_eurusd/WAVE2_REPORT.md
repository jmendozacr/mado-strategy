# EUR/USD Wave 2 exploratory laboratory

This run implements the unchanged [frozen rule specification](WAVE2_SPEC.md), SHA-256 `eb233558fdde5bdb972cea8fa2aef206209950115aa0bc9f8c381db36a71f5b5`. All 2003–2026 results are exploratory: the full history was inspected during the data audit and Wave 1 design. The 2022–2026 segment is a chronological test split, but it is not a fresh confirmatory sample. Broker time is inferred UTC, not verified by source metadata.

The complete machine-readable results are in [wave2_results.json](wave2_results.json). They include every rule × cost × period combination, yearly rows for 2003–2026, prior-D1-bar regimes, 95% circular block bootstrap intervals, test-period 98.75% Bonferroni-adjusted intervals, and all Wave 2/Wave 1 temporal overlap and correlation pairs. The source D1, H4, and M15 CSV hashes matched the frozen specification before P&L was computed. The 2026 year is partial through November 12.

## Base scenario: 1.3 pips roundtrip

| Rule | Period | Trades | Net pips | Mean net pips/trade | Profit factor | 95% mean CI | 98.75% test CI |
|---|---|---:|---:|---:|---:|---|---|
| W1 | 2003–2015 | 773 | -1,167.55 | -1.5104 | 0.8939 | [-4.2105, 1.1374] | — |
| W1 | 2016–2021 | 388 | -203.70 | -0.5250 | 0.9389 | [-2.3927, 1.5049] | — |
| W1 | 2022–2026 | 304 | 74.55 | 0.2452 | 1.0288 | [-1.5344, 2.1008] | [-2.0880, 2.6271] |
| W2 | 2003–2015 | 2,328 | -2,900.10 | -1.2457 | 0.9146 | [-2.5832, 0.1506] | — |
| W2 | 2016–2021 | 918 | -1,615.75 | -1.7601 | 0.8315 | [-2.8758, -0.7004] | — |
| W2 | 2022–2026 | 711 | -1,399.75 | -1.9687 | 0.8218 | [-3.4011, -0.6235] | [-3.7977, -0.2154] |
| W3 | 2003–2015 | 383 | -2,951.10 | -7.7052 | 0.4410 | [-9.9129, -5.7856] | — |
| W3 | 2016–2021 | 150 | -835.90 | -5.5727 | 0.5485 | [-9.0010, -2.2780] | — |
| W3 | 2022–2026 | 114 | 288.35 | 2.5294 | 1.2409 | [-4.2456, 9.4206] | [-5.9189, 11.0785] |
| W4 | 2003–2015 | 174 | 60.10 | 0.3454 | 1.0338 | [-6.2793, 5.8305] | — |
| W4 | 2016–2021 | 63 | -152.60 | -2.4222 | 0.7323 | [-5.5921, 0.3794] | — |
| W4 | 2022–2026 | 58 | -300.60 | -5.1828 | 0.5987 | [-13.9931, 4.1190] | [-15.5810, 5.8103] |

At the frozen 0, 0.9, 1.3, 2, 3, and 5-pip costs, test-period mean net pips/trade were:

| Rule | 0 | 0.9 | 1.3 | 2 | 3 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| W1 | 1.5452 | 0.6452 | 0.2452 | -0.4548 | -1.4548 | -3.4548 |
| W2 | -0.6687 | -1.5687 | -1.9687 | -2.6687 | -3.6687 | -5.6687 |
| W3 | 3.8294 | 2.9294 | 2.5294 | 1.8294 | 0.8294 | -1.1706 |
| W4 | -3.8828 | -4.7828 | -5.1828 | -5.8828 | -6.8828 | -8.8828 |

The full JSON gives train and validation sensitivity as well. No parameters were changed after inspecting results. W1's small positive base-scenario test mean disappears at 2 pips. W3's positive test mean follows large negative earlier periods, and its adjusted interval spans zero. The adjusted W2 interval is negative.

## Stability and overlap

Every rule had more than three consecutive loss years at base cost: W1 4, W2 11, W3 18, W4 6. The prior-D1 200-day MA regime means and all 24 yearly rows per rule are in the JSON. Across all three splits, the trade counts are W1 1,465, W2 3,957, W3 647, and W4 295. Observed maximum holds were 3, 8, 12, and 16 hours respectively; each rule had zero same-rule overlaps and zero wrong-side stop or target trades. One W1 stop was filled adversely through a later bar's open.

The highest Wave 2 pair overlap rate was W1–W2 at 0.1863 (273 concurrent pairs, Pearson r = 0.2800, two-sided p = 0.000003). Among Wave 1 comparisons, W3–H1 had 162 concurrent pairs (rate 0.2504, r = 0.0365, p = 0.645019), and W2–H2 had 187 (rate 0.2011, r = 0.0352, p = 0.632027). All pairs, including `n < 30` underpowered flags, are in the JSON. Correlations are descriptive because pair selection shares the already-inspected history.

The synthetic equal-pip aggregation of H1, H2, H4, H5, and W1–W4 produced **-17,344.65 net pips** and **17,701.45 pips maximum drawdown** at base cost. It is a diagnostic only: equal pips do not represent an allocation, margin model, or simultaneous-position risk budget.

## Reproduce and limits

From the repository root on this machine:

```powershell
python -m unittest research.simple_eurusd.tests.test_wave2 research.simple_eurusd.tests.test_audit_hypotheses -v
python -m research.simple_eurusd.wave2 --data-dir 'D:\Josué\Desktop\data' --output 'research\simple_eurusd\wave2_results.json'
```

The engine assumes a stop takes priority when stop and target are both inside one OHLC bar. A stop gap fills at the adverse open; target fills at the target. A signal is observed only after its bar closes, and entry uses the next bar's open. The exact intrabar stop or target time is unknown; overlap uses the triggering bar's timestamp, so reported concurrency can be understated. A trade with its entry already beyond its stop is skipped to preserve a valid stop side. This makes the spec's phrase “entry-bar open gapped through stop” incompatible with the stop-side requirement; the reported adverse-gap count covers later bars only.

### Frozen-spec interpretations and audit errata

W1 had **zero** valid breakout signals whose 14:00 entry open was at or beyond the predeclared stop (zero long, zero short). A stop cannot fill before entry; an entry open beyond the stop would be rejected as an invalid side, not booked as an adverse fill. The one reported adverse W1 fill occurred on a later bar that opened through an active stop. This audit clarification changes no trade or result.

W3/W4 name literal adjacent D1 indexes (`i−2`, `i−1`, `i+1`) and also say prior-day lookbacks should skip Sunday D1 bars. The explicit three-consecutive-bar geometry governs this implementation: Sunday *signal* bars are skipped, but 277 of 647 executed W3 trades use a Sunday `i−2` bar, and one of 295 executed W4 trades has a Sunday parent. Sunday rows cover only a partial session, so those observations limit interpretation. Skipping Sunday reference bars would define a different three-bar pattern and requires a new frozen specification and a separate labeled run.

W4 scans for the **first** qualifying H4 breakout. If that first signal is blocked by an existing W4 trade, the scan ends rather than taking a later breakout; there were **zero** such blocked-first cases in these CSVs (296 first breakouts, 295 executed trades). This is consistent with the frozen first-breakout rule and changes no result.

The frozen prose calls W4's maximum hold 20 hours from a hypothetical 00:00 entry, but its earliest permitted entry is 04:00 after a 00:00 signal. The rule's actual same-day maximum is **16 hours**, matching the observed maximum. The frozen file remains byte-for-byte unchanged; this paragraph records the factual correction.

No bid/ask or tick data was available. W1 is an M15 short-hold proxy; sub-M15 scalping was not tested. Broker timezone, event-calendar exclusions, financing assumptions, and executable spreads remain unverified. No live trading decision follows from these results.
