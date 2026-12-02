# Exploratory EUR/USD audit hypotheses

This comparison implements the H1–H5 definitions in the repository-local [DATA_AUDIT.md](DATA_AUDIT.md) alongside the two existing D1 baselines. It also retains the earlier one-day H2 result as `H2_daily`. **It is exploratory:** the hypotheses were influenced by inspection of the full 2003–2026 sample, and the D1 baseline results were already known. The 2022–2026 slice is chronologically held out by the script but is **not** an untouched discovery test. No rule was tuned after seeing this run.

## Reproduce

Run from this repository root on this machine with Python 3.12 (standard library only):

```powershell
python -m unittest discover -s research/simple_eurusd/tests -v
python -m research.simple_eurusd.audit_hypotheses --data-dir 'D:\Josué\Desktop\data' --output research\simple_eurusd\audit_results.json
```

The external CSVs are read only. Input sizes are D1 7,361, H4 37,969, and M15 587,607 rows. SHA-256: D1 `ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300`; H4 `09f3bf873ca0ba251ffdc26dcf3902da18baf7eb2a508e011447e515891b7b10`; M15 `3cbc6b894edfdee9bcd6f036a378efd46c86d5c79400e62480d74ef607f6dcb5`.

The output [audit_results.json](audit_results.json) contains all three cost scenarios, every year from 2003 through 2026, and the regime breakdown for each rule. The years 2003 and 2026 are partial. Trade periods are train 2003–2015, validation 2016–2021, and test 2022–2026. Signals can use observations before a period boundary, but only trades whose entry and exit are within the same period count. Annual rows similarly exclude trades crossing a year boundary.

## Execution rules

| Rule | Signal and entry | Stop, target, time exit |
|---|---|---|
| H1 | First 00:00–07:00 M15 close more than 5 pips beyond the previous 20:00–00:00 Asian range, provided the opposite side has not broken; enter next M15 open. | Signal-bar extreme, target one Asian range from entry; skip stop farther than twice that range. Search until the day's final M15 bar, then exit at the next available open. |
| H2 | First 00:00 H4 close beyond the previous **weekday** D1 range; reverse at the 04:00 H4 open. Monday uses Friday's D1 bar. | Signal-bar extreme plus 5 pips, opposite prior-weekday extreme; search through Friday's final H4 bar, then exit at the next available H4 open. Skip new signals while the position is open. |
| H2_daily | Same signal and next-open entry as H2. | Earlier exploratory variant: search only through the signal day's last H4 bar, then exit next open. |
| H3 | First Sunday 21:00/22:00 M15 open, compared with the completed Sunday session close. | Count whether Monday–Thursday bars revisit the open from the relevant side. Frequency only; no trade or P&L. |
| H4 | First 00:00–06:00 M15 sweep of a previous-five-D1-bar extreme with close back inside; enter next M15 open. | Signal-bar extreme plus 5 pips, opposite five-bar extreme; search through the day's last M15 bar, then exit next open. |
| H5 | Friday final M15 close to first Sunday 21:00/22:00 open gap greater than 10 pips; fade at the **second** Sunday M15 open. | First Sunday bar extreme plus 5 pips, Friday close; skip if the first Sunday bar already reached the target. Search through Wednesday's last bar, then exit next open. |

H4's audit wording originally said enter at the signal close; this run uses the next bar open to avoid execution at the same price used to confirm the signal. Its five prior D1 bars **include Sunday bars** under the literal rule. Stop and target must both be on the correct side of the actual entry open, or the trade is skipped. All touched levels use OHLC high/low, with the **stop winning whenever stop and target are both touched in one bar**. An adverse gap through a stop fills at the worse opening price; a favorable gap through a target fills at the target. H2's stop/target orders remain active through the next open after Friday's final H4 bar: a gap through the stop fills at that worse open. H1, H4, and H5 use next-open time exits after their final eligible bar, **an explicit deviation from last-close wording in the source report**. These next opens can be after a weekend or holiday. H1's audit measurement described closes; this run uses high/low to make stop/target execution explicit and conservative.

Costs are fixed **round-trip** deductions of 0.9, 1.3, or 2.0 pips, plus assumed financing of 0.2 pip long or 0.3 pip short for each midnight crossed. The input has no spread, swaps, bid/ask, tick path, volume, or fill data; these are scenarios, not measured historical costs. The broker timestamp is treated as UTC based on the data audit's inference, not confirmed metadata. H3 excludes Sundays starting at 23:00 and weeks where Sunday closes exactly at its open.

## Period results at 1.3 pip round-trip cost

Net pips include financing. The interval is a simple 95% circular block bootstrap interval for **mean net pips per trade**, using 500 resamples of 20 consecutive trades and a fixed seed. The six primary rules also receive a 99.17% two-sided interval on the test period at 1.3 pip cost, using 5,000 resamples; this is the nominal Bonferroni confidence level for six comparisons. Neither interval corrects for full-sample hypothesis selection or unmodeled execution costs.

| Rule | Train trades / net pips | Validation trades / net pips | Test trades / net pips | Test mean-pip interval | Test max drawdown pips |
|---|---:|---:|---:|---:|---:|
| H1 | 2,331 / -6,239.1 | 1,096 / -2,304.8 | 930 / -1,621.3 | [-2.4557, -0.9077] | 1,671.9 |
| H2 weekly | 510 / +1,862.8 | 218 / +642.3 | 202 / +5.3 | [-4.9248, +5.9183] | 476.3 |
| H2 daily variant | 521 / +1,876.0 | 223 / +270.9 | 208 / -116.6 | [-4.2952, +3.3587] | 610.1 |
| H4 | 395 / +1,375.4 | 198 / -158.8 | 182 / +341.8 | [-1.1703, +5.1516] | 213.1 |
| H5 | 256 / -165.5 | 80 / -265.6 | 74 / +286.9 | [+1.5095, +6.5784] | 69.7 |
| D1 momentum 20 | 3,940 / -7,129.3 | 1,875 / -5,915.8 | 1,521 / -833.6 | [-2.7320, +1.5720] | 2,048.1 |
| D1 reversal 1 | 3,956 / +1,991.4 | 1,871 / -1,559.9 | 1,516 / -4,037.8 | [-4.9025, -0.3374] | 4,303.2 |

Test net pips at the optimistic/base/conservative round-trip costs (0.9 / 1.3 / 2.0 pips): H1 **-1,249.3 / -1,621.3 / -2,272.3**; H2 weekly **+86.1 / +5.3 / -136.1**; H2 daily variant **-33.4 / -116.6 / -262.2**; H4 **+414.6 / +341.8 / +214.4**; H5 **+316.5 / +286.9 / +235.1**; D1 momentum **-225.2 / -833.6 / -1,898.3**; D1 reversal **-3,431.4 / -4,037.8 / -5,099.0**.

The test-period **99.17% adjusted mean-pip intervals** at 1.3 pip cost are H1 **[-2.6628, -0.5949]**, H2 weekly **[-6.2426, +8.5896]**, H4 **[-2.2335, +6.2297]**, H5 **[+0.8338, +7.5216]**, D1 momentum **[-3.5349, +2.3345]**, and D1 reversal **[-5.7160, +0.4367]**. H5's adjusted interval excludes zero under this resampling scheme, but its negative earlier periods, full-sample selection, and unknown Sunday-open spreads prevent a definitive significance claim.

H3 revisited its Sunday open in **1,140 of 1,221 weeks (93.37%)**, with a Wilson 95% interval of **91.83%–94.63%**. Counts by train/validation/test are **612/658**, **291/311**, and **237/252**. This is a path frequency, not a net trading return.

## Stability checks

The JSON's `yearly_base` and `regime_base` sections provide counts, gross and net pips, win rates, stop/target/time exits, financing, and max drawdown. The 200-bar D1 SMA slope assigns up when above +0.0003/day, down when below -0.0003/day, and range otherwise, using only completed D1 bars before entry. The first 200 bars are `warmup`.

| Rule | 2022 | 2023 | 2024 | 2025 | 2026 | Up / Range / Down net pips across all years |
|---|---:|---:|---:|---:|---:|---:|
| H1 | -529.3 | -477.1 | -399.4 | 0.0 | -215.5 | -3,035.7 / -4,088.8 / -2,415.5 |
| H2 weekly | -323.7 | +377.0 | -315.6 | +104.2 | +163.4 | +985.1 / +415.8 / +894.2 |
| H2 daily variant | -67.2 | +163.2 | -221.9 | -229.9 | +239.2 | +474.9 / +44.7 / +1,104.9 |
| H4 | +278.1 | +129.8 | -17.4 | -51.0 | +2.3 | +251.0 / +168.1 / +782.4 |
| H5 | +16.4 | +6.2 | +34.5 | +70.5 | +159.3 | +164.9 / +94.8 / -432.4 |
| D1 momentum | +119.9 | -519.3 | -911.8 | -170.8 | +594.8 | -3,268.7 / -8,814.7 / -2,583.6 |
| D1 reversal | -1,249.9 | -1,437.7 | -104.8 | -601.7 | -512.8 | +4,382.8 / -7,150.2 / -1,518.4 |

H5's positive test interval is conditional on the explored rule and follows negative train and validation periods. H4's positive test net pips come with an interval that includes zero and only one test-period target exit; most exits are stops or time exits. H2 weekly is nearly flat at base cost and negative at 2.0 pips. None establishes future profitability. The cost assumptions may still understate Sunday-open and crisis spreads, and stop-first OHLC bars cannot reveal actual fill sequences.
