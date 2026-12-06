# Item 5 audit: Q3/SSMT True Open correction

**Verdict: reject the source-aligned V2 intersection as a portfolio candidate on this evidence; retain V1 as a separate momentum-side variant, not as a canonical True Open test.** V2 is **post hoc exploratory**: the V1 results were visible before V2 was specified. No V2 result is preregistered or confirmatory. The unchanged V1 [specification](Q3_SSMT_SPEC.md), [runner](q3_ssmt.py), [results](q3_ssmt_results.json), and [report](Q3_SSMT_REPORT.md) remain available. V1's frozen spec SHA-256 is `49b1c96991ee288c52c2682d2578eb33d584db1eaed13ae665c3d072b5d37ca1` and its result-file SHA-256 is `57417bd12b7966018a7bea3ec54e3437e7bb7169ad2d1697f2e15ad991dae0a2`.

## Source and code audit

| Issue | Evidence | Consequence |
|---|---|---|
| NY-AM True Open | Both [Quarter Sequence](https://quartersequence.com/the-study/true-opens/) and the cited [TradingFinder TradingView script](https://id.tradingview.com/script/whdcPsVG-Quarterly-Theory-ICT-02-TradingFinder-True-Open-Session-90-Min/) define the 06:00–12:00 NY-AM session's Q2 open at **07:30 ET**. | V1 selected the 06:00 Q1 open, so its session filter used the wrong price line. V2 uses the aligned 07:30 M15 open. |
| Side of True Open | [Quarter Sequence's premium/discount rule](https://quartersequence.com/the-study/true-opens/) reads **above as premium/short bias**, **below as discount/long bias**. V1's long-above/short-below test is the reverse. The cited [TradingView script](https://id.tradingview.com/script/whdcPsVG-Quarterly-Theory-ICT-02-TradingFinder-True-Open-Session-90-Min/) defines the Q2 anchor but does not prescribe that premium/discount side; a related [TradingFinder product guide](https://tradingfinder.com/products/indicators/mt5/quarterly-theory-ict-02-free-download/) describes above-open buyer control and below-open bearish momentum. | V1 is an operational **momentum-side confirmation variant**, not the Quarter Sequence premium/discount interpretation. V2 tests the latter. The two sources do not establish one universal directional use of the line. |
| Completed-bar fill | V1 says the entry open is strictly after the signal bar has closed, but its code uses `signal_start + 15 minutes`, the exact close-boundary timestamp. | V2 requires the first aligned M15 open with timestamp strictly later than that boundary: `signal_start + 30 minutes`. All 283 V2 fills were checked to have this relation. This is a conservative bar-based latency proxy, not measured execution latency. |
| First event | V1 prose allows only the first qualifying SSMT event per direction and quarter, while its daily implementation can treat a persistent running sweep as eligible on a later bar when the True Open filter changes. | V2 evaluates only the first Daily-Q3 event for its comparator and the first NY-AM Q3 event for its intersection. A failed filter does not become a later trade on the same running sweep. |

The [V2 spec](Q3_SSMT_V2_SPEC.md) was written before V2 P&L and has SHA-256 `06e3ad9fa1aa77b52e10654341a6f474dac67c0169dbfcb5c47bd4dea7e52824`. V2 retains the fixed AMDX/XAMD profile proxy, EURUSD/GBPUSD quarter-to-quarter SSMT geometry, stop and 3R target, same-day time exit, disjoint chronological splits, cost grid, and deterministic uncertainty method. It is still a deliberately narrow two-cycle M15 proxy. The source's full three-cycle chain, higher-timeframe price array, qCISD/PSP trigger, and 22.5-minute Micro evidence are outside this experiment.

## V2 results at 1.3 pips roundtrip

| Rule | Profile | Train: trades / net pips / net R | Validation: trades / net pips / net R | Test: trades / net pips / net R |
|---|---|---|---|---|
| Daily Q3 + NY-AM Q3 | AMDX | 13 / +28.9 / -6.1110 | 7 / -10.6 / -5.8509 | 6 / -57.6 / -6.9887 |
| Daily Q3 + NY-AM Q3 | XAMD | 2 / -35.8 / -2.1703 | 0 / — / — | 0 / — / — |
| Daily Q3 + NY-AM Q3 | Pooled | 15 / -6.9 / -8.2813 | 7 / -10.6 / -5.8509 | 6 / -57.6 / -6.9887 |
| Daily Q3 only | AMDX | 123 / -228.9 / -41.9806 | 60 / -197.1 / -24.0331 | 57 / -149.7 / -20.0617 |
| Daily Q3 only | XAMD | 10 / -25.8 / -6.3378 | 3 / -46.6 / -3.1451 | 2 / +33.8 / +0.3676 |
| Daily Q3 only | Pooled | 133 / -254.7 / -48.3184 | 63 / -243.7 / -27.1781 | 59 / -115.9 / -19.6941 |

The V2 AMDX intersection's six test trades averaged **-9.6 pips/trade**, with a descriptive 95% circular-block interval of [-11.2, -8.3167] and four-look-adjusted 98.75% interval of [-11.2667, -8.0667]. There were no XAMD intersection test trades. The pooled Daily-Q3-only test mean was **-1.9644 pips/trade**, with 95% interval [-5.3254, 1.1729] and adjusted interval [-6.0305, 1.8]. Small cells make these resampling intervals fragile; the test segment was already inspected in prior research and has no confirmatory status.

Test-period net pips at the planned cost grid **0 / 0.9 / 1.3 / 2 / 3 / 5**:

| Rule / profile | 0 | 0.9 | 1.3 | 2 | 3 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Intersection AMDX and pooled | -49.8 | -55.2 | -57.6 | -61.8 | -67.8 | -79.8 |
| Intersection XAMD | — | — | — | — | — | — |
| Daily Q3 only AMDX | -75.6 | -126.9 | -149.7 | -189.6 | -246.6 | -360.6 |
| Daily Q3 only XAMD | +36.4 | +34.6 | +33.8 | +32.4 | +30.4 | +26.4 |
| Daily Q3 only pooled | -39.2 | -92.3 | -115.9 | -157.2 | -216.2 | -334.2 |

The complete [V2 JSON](q3_ssmt_v2_results.json) contains all 36 rule/profile/split cells across six costs, net R, mean pips, yearly rows, prior-Q1-range regimes, bootstrap intervals, trade records, and skip counts. V2's intersection test AMDX yearly rows are 2022 **2 / -20.6**, 2023 **1 / -2.4**, 2024 **1 / -14.4**, and 2025 **2 / -20.2** trades/net pips; every represented test year is negative. Test high-range days were 2 / -13.5 and low-range days 4 / -44.1. XAMD by definition selects Q1 ranges above the trailing median, so its low-range regime is empty. V2 had 21 same-day overlaps between its intersection and comparator; it had **zero same-day overlaps with V1's three intersection trades**. The former V1 three-trade finding therefore does not survive the source-aligned correction; V2 has 28 different intersection trades, split 15/7/6, and is negative in all three pooled splits. The V2 Daily-Q3-only comparator has 255 trades, split 133/63/59, also negative in all three pooled splits.

## Reproducibility and limits

| Local input | SHA-256 | Rows |
|---|---|---:|
| EURUSD M15 | `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5` | 587,607 |
| GBPUSD M15 | `4c6f510fe477b0fbccfcec3fb90de47d82e4ac0de88f01bc018f9236bad40d98` | 587,650 |

The 587,516 exact common M15 timestamps are unchanged from V1. The output SHA-256 is `472d95005df6daf8de28ac73d9d3baea306dde035f7e01859a78e99187c235e1`; a second run reproduced it byte for byte. From the repository root:

```powershell
python -m unittest research.simple_eurusd.tests.test_q3_ssmt research.simple_eurusd.tests.test_q3_ssmt_v2 -v
python -m research.simple_eurusd.q3_ssmt_v2 --data-dir 'D:\Josué\Desktop\data' --output 'research\simple_eurusd\q3_ssmt_v2_results.json'
```

The source files have no clock metadata. UTC is inferred from FX Sunday reopen times, then converted to New York time with DST; a wrong source clock would move every session boundary. Historical bid/ask, spread variability, slippage, order latency, and broker financing are unobserved. The fixed 16:45 New York exit avoids overnight financing under the modeled schedule. The 2026 sample is partial through November. These results do not guarantee future profitability and authorize no live trading.
