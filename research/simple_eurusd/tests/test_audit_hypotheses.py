import unittest
from datetime import datetime

from research.simple_eurusd.experiment import Bar
from research.simple_eurusd.audit_hypotheses import (
    Trade, h1_trades, h2_trades, h3_frequency, h4_trades, h5_trades,
    metrics, report, settle,
)


def bar(day, hour, minute, open_, high, low, close):
    return Bar(datetime(2024, 1, day, hour, minute), open_, high, low, close)


class AuditHypothesisTests(unittest.TestCase):
    def test_stop_first_and_gap_through_stop(self):
        bars = [bar(8, 1, 0, 1.1000, 1.1020, 1.0980, 1.1010),
                bar(8, 1, 15, 1.0970, 1.1030, 1.0960, 1.1020)]
        trade = settle(bars, 0, 1, 1.0990, 1.1010, 1, "H1")
        self.assertEqual(trade.reason, "stop")
        self.assertAlmostEqual(trade.gross_pips, -10)
        gap = settle(bars, 1, 1, 1.0990, 1.1050, 1, "H1")
        self.assertIsNone(gap)

    def test_h1_signal_enters_next_open_with_known_asian_range(self):
        bars = [bar(7, 20, 0, 1.1000, 1.1010, 1.0990, 1.1000),
                bar(8, 0, 0, 1.1000, 1.1020, 1.0995, 1.1016),
                bar(8, 0, 15, 1.1017, 1.1020, 1.1010, 1.1018),
                bar(8, 0, 30, 1.1018, 1.1040, 1.1015, 1.1030),
                bar(8, 0, 45, 1.1030, 1.1030, 1.1020, 1.1025)]
        got = h1_trades(bars)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].entry, bars[2].time)
        self.assertAlmostEqual(got[0].entry_price, 1.1017)
        self.assertEqual(got[0].reason, "target")
        changed = bars + [bar(8, 1, 0, 1.1500, 1.1600, 1.1400, 1.1500)]
        self.assertEqual(got[0], h1_trades(changed)[0])

    def test_cost_and_financing_are_deducted_once(self):
        bars = [bar(8, 0, 0, 1.1000, 1.1000, 1.1000, 1.1000),
                bar(9, 0, 0, 1.1010, 1.1010, 1.1010, 1.1010)]
        trade = settle(bars, 0, 1, 1.0990, 1.1020, 0, "H1")
        self.assertEqual(trade.reason, "time")
        self.assertAlmostEqual(metrics([trade], 1.3)["net_pips"], 8.5)
        self.assertAlmostEqual(metrics([trade], 2.0)["net_pips"], 7.8)

    def test_h2_skips_sunday_reference_and_enters_at_0400(self):
        daily = [bar(5, 0, 0, 1.1000, 1.1100, 1.0900, 1.1000),
                 bar(7, 0, 0, 1.1000, 1.1010, 1.0990, 1.1000)]
        h4 = [bar(8, 0, 0, 1.1100, 1.1120, 1.1090, 1.1110),
              bar(8, 4, 0, 1.1110, 1.1115, 1.1080, 1.1090),
              bar(8, 8, 0, 1.1090, 1.1100, 1.0890, 1.0900)]
        got = h2_trades(daily, h4, cutoff="daily")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].entry, h4[1].time)
        self.assertAlmostEqual(got[0].exit_price, 1.0900)

    def test_h2_weekly_time_exit_and_no_overlapping_signals(self):
        daily = [bar(5, 0, 0, 1.1000, 1.1100, 1.0900, 1.1000),
                 bar(8, 0, 0, 1.1100, 1.1110, 1.1090, 1.1100)]
        h4 = [bar(8, 0, 0, 1.1110, 1.1140, 1.1100, 1.1120),
              bar(8, 4, 0, 1.1120, 1.1125, 1.1110, 1.1120),
              bar(9, 0, 0, 1.1120, 1.1130, 1.1110, 1.1120),
              bar(9, 4, 0, 1.1120, 1.1125, 1.1110, 1.1120),
              bar(12, 20, 0, 1.1120, 1.1125, 1.1110, 1.1120),
              bar(14, 20, 0, 1.1120, 1.1125, 1.1110, 1.1120)]
        weekly = h2_trades(daily, h4, cutoff="weekly")
        daily_variant = h2_trades(daily, h4, cutoff="daily")
        self.assertEqual(len(weekly), 1)
        self.assertEqual(weekly[0].exit, h4[-1].time)
        self.assertEqual(weekly[0].reason, "time")
        self.assertEqual(len(daily_variant), 2)
        self.assertAlmostEqual(metrics(weekly, 1.3)["financing_pips"], 1.8)

    def test_adverse_gap_fills_at_worse_open(self):
        bars = [bar(8, 4, 0, 1.1000, 1.1005, 1.0995, 1.1000),
                bar(14, 20, 0, 1.0800, 1.0805, 1.0795, 1.0800)]
        trade = settle(bars, 0, 1, 1.0900, 1.1200, 1, "H2")
        self.assertEqual(trade.reason, "stop")
        self.assertAlmostEqual(trade.exit_price, 1.0800)
        cutoff_trade = settle(bars, 0, 1, 1.0900, 1.1200, 0, "H2", standing_orders_at_cutoff=True)
        self.assertEqual(cutoff_trade.reason, "stop")
        self.assertAlmostEqual(cutoff_trade.exit_price, 1.0800)
        self.assertEqual(settle(bars, 0, 1, 1.0900, 1.1200, 0, "H2_daily").reason, "time")

    def test_h4_uses_prior_five_bars_and_next_open(self):
        daily = [bar(day, 0, 0, 1.1000, 1.1100, 1.0900, 1.1000)
                 for day in range(1, 6)]
        bars = [bar(6, 0, 0, 1.1100, 1.1110, 1.1090, 1.1095),
                bar(6, 0, 15, 1.1094, 1.1100, 1.1080, 1.1090),
                bar(6, 0, 30, 1.1090, 1.1090, 1.0890, 1.0900)]
        got = h4_trades(daily, bars)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].entry, bars[1].time)

    def test_h5_skips_target_hit_before_entry(self):
        bars = [bar(5, 20, 45, 1.1000, 1.1010, 1.0990, 1.1000),
                bar(7, 22, 0, 1.1020, 1.1021, 1.0995, 1.1005),
                bar(7, 22, 15, 1.1005, 1.1010, 1.0990, 1.1000)]
        self.assertEqual(h5_trades(bars), [])

    def test_h5_uses_second_sunday_open_and_wednesday_cutoff(self):
        bars = [bar(5, 20, 45, 1.1000, 1.1010, 1.0990, 1.1000),
                bar(7, 22, 0, 1.1020, 1.1025, 1.1015, 1.1020),
                bar(7, 22, 15, 1.1020, 1.1021, 1.1010, 1.1015),
                bar(10, 23, 45, 1.1010, 1.1015, 1.1005, 1.1010),
                bar(11, 0, 0, 1.1010, 1.1012, 1.1008, 1.1010)]
        got = h5_trades(bars)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].entry, bars[2].time)
        self.assertEqual(got[0].reason, "time")
        self.assertEqual(got[0].exit, bars[4].time)

    def test_h3_counts_only_monday_to_thursday_revisit(self):
        bars = [bar(7, 22, 0, 1.1000, 1.1000, 1.0990, 1.0990),
                bar(8, 0, 0, 1.0990, 1.1001, 1.0980, 1.0995)]
        got = h3_frequency(bars)
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0][1])

    def test_report_excludes_trade_crossing_period_boundary(self):
        trades = [
            Trade("H1", datetime(2015, 12, 31), datetime(2016, 1, 1), 1, 1.10, 1.11, "time", 100),
            Trade("H1", datetime(2016, 1, 2), datetime(2016, 1, 2, 1), 1, 1.10, 1.11, "target", 100),
        ]
        result = report({"H1": trades}, [], [bar(5, 0, 0, 1.10, 1.11, 1.09, 1.10)])
        self.assertEqual(result["H1"]["1.3"]["train"]["trades"], 0)
        self.assertEqual(result["H1"]["1.3"]["validation"]["trades"], 1)

    def test_six_rule_adjusted_interval_is_reported_for_test(self):
        sample = [Trade("H5", datetime(2022, 1, 2), datetime(2022, 1, 2, 1), 1,
                        1.10, 1.11, "target", 10) for _ in range(30)]
        result = report({name: sample for name in ("H1", "H2", "H4", "H5", "D1_momentum_20", "D1_reversal_1")}, [], [])
        self.assertEqual(result["H5"]["1.3"]["test"]["mean_net_pips_block_bootstrap_99_17pct"], [8.7, 8.7])


if __name__ == "__main__":
    unittest.main()
