import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from research.simple_eurusd.experiment import Costs, Bar, load_bars, trades, summarize


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.bars = [
            Bar(datetime(2020, 1, day), price, price, price, price)
            for day, price in enumerate((1.1000, 1.1010, 1.1020, 1.1030, 1.1040, 1.1050), 1)
        ]

    def test_loader_rejects_nonchronological_and_invalid_candles(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bars.csv"
            path.write_text(
                "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\n"
                "2020.01.02\t00:00:00\t1.10\t1.11\t1.09\t1.10\n"
                "2020.01.01\t00:00:00\t1.10\t1.11\t1.09\t1.10\n"
            )
            with self.assertRaises(ValueError):
                load_bars(path)
            path.write_text(
                "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\n"
                "2020.01.01\t00:00:00\t1.10\t1.09\t1.08\t1.10\n"
            )
            with self.assertRaises(ValueError):
                load_bars(path)

    def test_signal_uses_only_completed_bars_and_next_open(self):
        costs = Costs(spread=0.8, slippage=0.1, long_financing=0.2, short_financing=0.3)
        got = trades(self.bars, "momentum", 2, costs)
        self.assertEqual(got[0].entry, datetime(2020, 1, 4))
        self.assertEqual(got[0].exit, datetime(2020, 1, 5))
        self.assertEqual(got[0].direction, 1)
        self.assertAlmostEqual(got[0].gross_pips, 10)
        self.assertAlmostEqual(got[0].net_pips, 8.8)
        changed = self.bars.copy()
        changed[4] = Bar(changed[4].time, changed[4].open, 2, changed[4].low, 2)
        self.assertEqual(got[0], trades(changed, "momentum", 2, costs)[0])

    def test_reversal_is_distinct_and_splits_use_entry_dates(self):
        costs = Costs(0, 0, 0, 0)
        momentum = trades(self.bars, "momentum", 2, costs)
        reversal = trades(self.bars, "reversal", 1, costs)
        self.assertEqual(momentum[0].direction, 1)
        self.assertEqual(reversal[0].direction, -1)
        self.assertLess(reversal[0].gross_pips, 0)
        self.assertEqual(len(momentum), 2)
        self.assertEqual([t.entry.day for t in momentum], [4, 5])
        self.assertEqual(summarize(momentum, datetime(2020, 1, 5), datetime(2020, 1, 6))["trades"], 1)
        self.assertEqual(summarize(momentum, datetime(2020, 1, 4), datetime(2020, 1, 4, 12))["trades"], 0)

    def test_financing_scales_with_calendar_days(self):
        bars = self.bars.copy()
        bars[4] = Bar(datetime(2020, 1, 6), 1.1040, 1.1040, 1.1040, 1.1040)
        bars[5] = Bar(datetime(2020, 1, 7), 1.1050, 1.1050, 1.1050, 1.1050)
        got = trades(bars, "momentum", 2, Costs(0, 0, 1, 2))
        self.assertAlmostEqual(got[0].net_pips, 8)


if __name__ == "__main__":
    unittest.main()
