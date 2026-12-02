# Simple EUR/USD daily experiment

For the exploratory H1–H5 comparison and the corrected weekly H2 rule, see [AUDIT_EXPERIMENT.md](AUDIT_EXPERIMENT.md). The source hypotheses and data checks are in the local [DATA_AUDIT.md](DATA_AUDIT.md), and the full generated output is [audit_results.json](audit_results.json).

This is a reproducible local research baseline, not a trading system. The input stays at `D:\Josué\Desktop\data\EURUSD_D1_200305050000_202611120000.csv`; only the script, tests, and derived results are in this repository. The file has 7,361 tab-separated MT5 OHLC candles from 2003-05-05 through 2026-11-12, with unique increasing timestamps and valid OHLC ranges. Its SHA-256 is `ac13961b6bdcee5f0d80531be3cbe25268a0d7f0f8dd75f062fbbfb1aa313300`.

## Reproduce on this machine

From the repository root in PowerShell, using Python 3.12 and only the standard library:

```powershell
python -m unittest research.simple_eurusd.tests.test_experiment -v
python -m research.simple_eurusd.experiment --data 'D:\Josué\Desktop\data\EURUSD_D1_200305050000_202611120000.csv'
```

The second command prints JSON. To regenerate the committed UTF-8 `results.json` without PowerShell's UTF-16 redirection:

```powershell
python -c "import subprocess,sys,pathlib; p=r'D:\Josué\Desktop\data\EURUSD_D1_200305050000_202611120000.csv'; output=subprocess.check_output([sys.executable,'-m','research.simple_eurusd.experiment','--data',p]); pathlib.Path(r'research\simple_eurusd\results.json').write_bytes(output)"
```

## Design and assumptions

Two fixed hypotheses use completed daily closes: 20-candle momentum follows the sign of the latest close minus the close 20 candles earlier; one-candle reversal takes the opposite sign of the latest close change. A zero signal stays flat. The order enters at the **next candle's open** and exits at the following candle's open. At most one position per hypothesis is open at a time. The strategy looks back across split boundaries only for already observed prices; each trade's entry and exit both belong to one chronological period. No parameters are selected using validation or test results.

The split by entry date is train before 2017-01-01, validation from 2017-01-01 through 2021-12-31, and test from 2022-01-01 onward. Pips use a fixed 0.0001 EUR/USD pip. Base cost per trade is **0.8 pip full spread + 0.1 pip slippage per side + 0.2 pip per calendar day long or 0.3 pip per calendar day short financing**. CLI flags configure each assumption. Zero-cost and doubled-cost runs test sensitivity. These are scenario assumptions, not observed historical broker quotes or swap rates. Weekend gaps incur financing by elapsed calendar days. No position sizing, compounding, account currency conversion, or capital-based return is modeled.

## Results

All figures below are net pips under base costs; `results.json` also contains gross pips, win rate, profit factor, drawdown in pips, and zero/doubled-cost scenarios for each period. Drawdown is computed from the cumulative net-pip sequence within each period, starting at zero.

| Hypothesis | Period (first entry to last exit) | Trades | Net pips | Mean pips/trade | Profit factor | Max drawdown pips |
|---|---|---:|---:|---:|---:|---:|
| Momentum 20 | 2003-05-29 to 2017-01-01 | 4,253 | -8,774.5 | -2.0631 | 0.9259 | 10,041.2 |
| Momentum 20 | 2017-01-01 to 2021-12-31 | 1,563 | -2,589.6 | -1.6568 | 0.9001 | 3,407.0 |
| Momentum 20 | 2022-01-02 to 2026-11-12 | 1,521 | -377.3 | -0.2481 | 0.9854 | 1,930.2 |
| Reversal 1 | 2003-05-07 to 2017-01-01 | 4,268 | 3,688.9 | 0.8643 | 1.0327 | 5,710.2 |
| Reversal 1 | 2017-01-01 to 2021-12-31 | 1,560 | -1,449.3 | -0.9290 | 0.9428 | 4,040.5 |
| Reversal 1 | 2022-01-02 to 2026-11-12 | 1,516 | -3,583.0 | -2.3635 | 0.8692 | 3,912.3 |

On the test period, momentum's +1,588.3 gross pips become -377.3 net pips at base costs and -2,342.9 at double costs. Reversal is -1,626.3 gross, -3,583.0 net at base costs, and -5,539.7 at double costs. Neither hypothesis produces positive out-of-sample net pips in this experiment.

The daily candle timestamps have no documented timezone or broker roll convention. Daily opens are assumed executable reference prices; actual bid/ask, variable spread, gaps, financing schedules, fill limits, and market impact are unknown. The two fixed rules and one data source provide limited evidence; these results do not imply future profitability.
