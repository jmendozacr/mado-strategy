# Daily Q3 plus NY AM Q3 SSMT: exploratory result

**Verdict: reject the frozen intersection rule as a portfolio candidate on present evidence.** It generated only three trades from 2003–2026, one in each chronological split and none under XAMD. The Daily-Q3-only comparator was negative at the 1.3-pip baseline in train, validation, and test. This is a result for the exact [frozen specification](Q3_SSMT_SPEC.md), SHA-256 `49b1c96991ee288c52c2682d2578eb33d584db1eaed13ae665c3d072b5d37ca1`; no rule or parameter was changed after P&L inspection. XAMD Q3 is treated as a **manipulation** move counter to Q1 expansion, not as distribution.

## Data and clock checks

| Input | SHA-256 | Rows |
|---|---|---:|
| `EURUSD_M15_200305042100_202611122345.csv` | `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5` | 587,607 |
| `GBPUSD_M15_200305042100_202611132145.csv` | `4c6f510fe477b0fbccfcec3fb90de47d82e4ac0de88f01bc018f9236bad40d98` | 587,650 |

There are 587,516 exactly aligned timestamps; 91 EURUSD and 134 GBPUSD timestamps have no counterpart and are excluded. OHLC validity, unique timestamps, and increasing order were checked. EURUSD Sunday first bars occur at 21:00 UTC on 794 dates, 22:00 on 429, and 23:00 on 2. This supports, but cannot prove, the UTC clock inference; the files have no timezone metadata. New York DST conversion therefore remains an execution-critical assumption. The source files are local; the JSON stores their hashes, not their raw candles.

## Baseline results: 1.3 pip roundtrip assumption

| Rule | Profile | Split | Trades | Net pips | Net R | Mean pips/trade | 95% mean interval |
|---|---|---|---:|---:|---:|---:|---|
| Intersection | AMDX | Train | 1 | 101.0 | 2.9619 | 101.0 | unavailable |
| Intersection | AMDX | Validation | 1 | -14.2 | -1.1008 | -14.2 | unavailable |
| Intersection | AMDX | Test | 1 | 2.9 | 0.1115 | 2.9 | unavailable |
| Intersection | XAMD | All splits | 0 | 0 | 0 | — | unavailable |
| Daily Q3 only | AMDX | Train | 64 | -43.0 | -5.3820 | -0.6719 | [-4.9703, 3.5063] |
| Daily Q3 only | AMDX | Validation | 23 | -45.3 | -0.1038 | -1.9696 | [-6.5435, 2.9304] |
| Daily Q3 only | AMDX | Test | 35 | -37.2 | -2.3866 | -1.0629 | [-5.1686, 2.6714] |
| Daily Q3 only | XAMD | Train | 15 | 6.6 | 0.6183 | 0.4400 | [-4.7600, 5.4600] |
| Daily Q3 only | XAMD | Validation | 5 | -47.3 | -5.8410 | -9.4600 | [-11.3200, -7.8600] |
| Daily Q3 only | XAMD | Test | 3 | 16.5 | 0.3909 | 5.5000 | [-7.1000, 29.9000] |

The pooled Daily-Q3-only totals are **79 / -36.4 pips / -4.7637 R** in train, **28 / -92.6 pips / -5.9448 R** in validation, and **38 / -20.7 pips / -1.9958 R** in test. Its test 95% mean interval is [-4.2789, 3.6105] pips/trade; the four-look Bonferroni-adjusted 98.75% interval is [-5.2000, 4.3000]. AMDX's adjusted test interval is [-6.3286, 3.8971]; XAMD's is [-7.1000, 29.9000] with only three test trades. An interval cannot be estimated meaningfully for the intersection's single trade per split. The deterministic circular block bootstrap samples consecutive trade days in blocks of up to 20, reduced for small samples. These intervals are descriptive because the whole history informed earlier research and the four profile/rule looks are related.

## Cost sensitivity and stability

Test net pips at fixed roundtrip costs of 0 / 0.9 / 1.3 / 2 / 3 / 5 pips:

| Rule and profile | 0 | 0.9 | 1.3 | 2 | 3 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Intersection AMDX | 4.2 | 3.3 | 2.9 | 2.2 | 1.2 | -0.8 |
| Intersection XAMD | — | — | — | — | — | — |
| Daily Q3 only AMDX | 8.3 | -23.2 | -37.2 | -61.7 | -96.7 | -166.7 |
| Daily Q3 only XAMD | 20.4 | 17.7 | 16.5 | 14.4 | 11.4 | 5.4 |
| Daily Q3 only pooled | 28.7 | -5.5 | -20.7 | -47.3 | -85.3 | -161.3 |

At baseline, the intersection's sole yearly trades were 2011 +101.0, 2019 -14.2, and 2026 +2.9 pips. There is no year-to-year repeatability. The comparator's AMDX test years were 2022 -60.4 (10 trades), 2023 +33.2 (7), 2024 +20.9 (4), 2025 -59.3 (10), and 2026 +28.4 (4). Its XAMD test trades were 2024 -7.1 (1) and 2026 +23.6 (2). The JSON contains every earlier year. Under the prior-Q1-range regime definition, comparator AMDX test high-range days produced +27.7 pips on 19 trades and low-range days -64.9 on 16. XAMD is high-range by its profile definition, so the low-range regime has no XAMD observations. Results are not stable across years, regimes, or costs.

All three intersection trades also appear on comparator trade days: 3 same-day overlaps out of 3 intersection days and 145 comparator days. This is event overlap, not a correlation or independent portfolio benefit. Exit causes across both rules were 90 stops, 26 targets, 31 time exits and 1 adverse gap stop. Same-rule overlaps are prevented by the runner. Maximum planned hold is same-day before 17:00 New York, so the modeled financing charge is zero.

## Reproduce

From the repository root, with Python 3.12 and pandas 3.0.6:

```powershell
python -m unittest research.simple_eurusd.tests.test_q3_ssmt -v
python -m research.simple_eurusd.q3_ssmt --data-dir 'D:\Josué\Desktop\data' --output 'research\simple_eurusd\q3_ssmt_results.json'
```

The complete [machine-readable result](q3_ssmt_results.json) includes each trade, split, year, prior-range regime, all six cost scenarios, skip counts, and intervals. The 2026 data ends in November. The next M15 open is timestamped at the prior bar's close boundary; the simulation treats signal evaluation and that open as causally ordered, but real processing latency is unknown. Historical OHLC mid/side semantics, variable spread, bid/ask fills, true latency, swap schedule, and source timezone are unverified. An M15 bar cannot establish any 22.5-minute microstructure claim. The chronological test is disjoint but not a new untouched sample; no profitability guarantee or live-trading authorization follows.
