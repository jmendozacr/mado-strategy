import unittest
from datetime import datetime, timedelta

from research.simple_eurusd.experiment import Bar
from research.simple_eurusd.wave2 import w1_trades, w2_trades, w3_trades, w4_trades, settle_trade, overlap_pair, metrics


def bar(day, hour, minute=0, opening=1.1000, high=None, low=None, close=None):
    close = opening if close is None else close
    return Bar(datetime.fromisoformat(day) + timedelta(hours=hour, minutes=minute), opening,
               max(opening, close) if high is None else high,
               min(opening, close) if low is None else low, close)


class Wave2Rules(unittest.TestCase):
    def test_settlement_stop_first_and_adverse_gap(self):
        bars = [bar("2024-01-02", 14, opening=1.1000, high=1.1020, low=1.0980),
                bar("2024-01-02", 15)]
        trade = settle_trade(bars, 0, 1, 1.0990, 1.1010, 1, "W1")
        self.assertEqual((trade.reason, trade.exit_price), ("stop", 1.0990))
        bars = [bar("2024-01-02", 14, opening=1.1000, high=1.1002, low=1.0999),
                bar("2024-01-02", 15, opening=1.0980, high=1.1000, low=1.0970),
                bar("2024-01-02", 16)]
        trade = settle_trade(bars, 0, 1, 1.0990, 1.1010, 2, "W1")
        self.assertEqual((trade.exit_price, trade.gap_adversely_filled), (1.0980, True))
        invalid = settle_trade(bars, 1, 1, 1.0990, 1.1010, 2, "W1")
        self.assertIsNone(invalid)

    def test_w1_next_open_and_time_exit(self):
        bars = [bar("2024-01-02", 13, m, 1.1000, 1.1006, 1.0998, 1.1000)
                for m in (0, 15, 30)]
        bars += [bar("2024-01-02", 13, 45, 1.1000, 1.1009, 1.1000, 1.1008)]
        bars += [bar("2024-01-02", 14, opening=1.1008, high=1.1009, low=1.1007),
                 bar("2024-01-02", 16, 45, 1.1008), bar("2024-01-02", 17, opening=1.1009)]
        trade, = w1_trades(bars)
        self.assertEqual((trade.entry.hour, trade.exit.hour, trade.reason), (14, 17, "time"))
        self.assertLess(trade.stop, trade.entry_price)
        self.assertGreater(trade.target, trade.entry_price)

    def test_w1_missing_1700_exits_at_last_earlier_open(self):
        bars = [bar("2024-01-02", 13, m, 1.1000, 1.1006, 1.0998, 1.1000)
                for m in (0, 15, 30)]
        bars += [bar("2024-01-02", 13, 45, 1.1000, 1.1009, 1.1000, 1.1008),
                 bar("2024-01-02", 14, opening=1.1008),
                 bar("2024-01-02", 16, 45, opening=1.1008),
                 bar("2024-01-02", 17, 15, opening=1.1008)]
        trade, = w1_trades(bars)
        self.assertEqual((trade.exit.hour, trade.exit.minute), (16, 45))

    def test_w2_uses_midnight_open_and_12_open(self):
        bars = [bar("2024-01-02", 0, opening=1.1000),
                bar("2024-01-02", 8, opening=1.1000, high=1.1020, low=1.0999, close=1.1020),
                bar("2024-01-02", 12, opening=1.1020),
                bar("2024-01-02", 16, opening=1.1020),
                bar("2024-01-02", 20, opening=1.1021)]
        trade, = w2_trades(bars)
        self.assertEqual((trade.entry.hour, trade.exit.hour), (12, 20))
        self.assertAlmostEqual(trade.stop, 1.1010)
        self.assertAlmostEqual(trade.target, 1.1050)

    def test_w3_skips_sunday_and_inside_zone(self):
        daily = [bar("2024-01-04", 0, 0, 1.1050, 1.1060, 1.1040),
                 bar("2024-01-05", 0, 0, 1.1020, 1.1030, 1.1010),
                 bar("2024-01-07", 0, 0, 1.1000, 1.1010, 1.0990),
                 bar("2024-01-08", 0)]
        h4 = [bar("2024-01-08", h, opening=1.1000) for h in (0, 4, 8, 12, 16)]
        self.assertEqual(w3_trades(daily, h4), [])
        daily[2] = bar("2024-01-06", 0, 0, 1.1000, 1.1010, 1.0990)
        daily[3] = bar("2024-01-07", 0)
        h4 = [bar("2024-01-07", h, opening=1.1025) for h in (0, 4, 8, 12, 16)]
        self.assertEqual(w3_trades(daily, h4), [])

    def test_w4_first_breakout_and_wrong_side_stop_skip(self):
        daily = [bar("2024-01-01", 0, 0, 1.1000, 1.1060, 1.0940),
                 bar("2024-01-02", 0, 0, 1.1000, 1.1030, 1.0970),
                 bar("2024-01-03", 0)]
        h4 = [bar("2024-01-03", 0, opening=1.1000, high=1.1040, low=1.1000, close=1.1035)]
        h4 += [bar("2024-01-03", h, opening=1.1035) for h in (4, 8, 12, 16, 20)]
        trade, = w4_trades(daily, h4)
        self.assertEqual((trade.entry.hour, trade.exit.hour), (4, 20))
        h4[1] = bar("2024-01-03", 4, opening=1.0960)
        self.assertEqual(w4_trades(daily, h4), [])

    def test_overlap_uses_intervals_not_merely_same_day(self):
        from research.simple_eurusd.wave2 import WaveTrade
        a = WaveTrade("W1", datetime(2024, 1, 2, 14), datetime(2024, 1, 2, 15), 1,
                      1.1, 1.101, "time", 10, 1.09, 1.12, False)
        b = WaveTrade("W2", datetime(2024, 1, 2, 16), datetime(2024, 1, 2, 20), 1,
                      1.1, 1.101, "time", 10, 1.09, 1.12, False)
        self.assertEqual(overlap_pair([a], [b])["overlap_days"], 0)

    def test_metrics_apply_roundtrip_once_and_adjusted_interval(self):
        from research.simple_eurusd.wave2 import WaveTrade
        trade = WaveTrade("W1", datetime(2024, 1, 2, 14), datetime(2024, 1, 2, 17), 1,
                          1.1000, 1.1010, "target", 10, 1.0990, 1.1010, False)
        row = metrics([trade], 1.3, 5000)
        self.assertEqual((row["net_pips"], row["financing_pips"], row["profit_factor"]),
                         (8.7, 0, None))
        self.assertEqual(row["mean_net_pips_block_bootstrap_98_75pct"], [8.7, 8.7])


if __name__ == "__main__":
    unittest.main()
