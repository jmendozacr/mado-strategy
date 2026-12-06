import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pine_crt_ema_model1 import Bar, crt_side, execute_bar, ema_step, h4_start


def bar(open_, high, low, close):
    return Bar(datetime(2020, 1, 1), open_, high, low, close)


class PineModelTests(unittest.TestCase):
    def test_crt_excludes_two_sided_sweep_and_strict_close_edges(self):
        c1 = bar(1.10, 1.12, 1.08, 1.11)
        self.assertEqual(crt_side(c1, bar(1.09, 1.11, 1.07, 1.10)), 1)
        self.assertEqual(crt_side(c1, bar(1.11, 1.13, 1.09, 1.10)), -1)
        self.assertEqual(crt_side(c1, bar(1.10, 1.13, 1.07, 1.10)), 0)
        self.assertEqual(crt_side(c1, bar(1.10, 1.11, 1.07, 1.08)), 0)

    def test_ema_first_close_seed(self):
        self.assertEqual(ema_step(None, 1.1, 9), 1.1)
        self.assertAlmostEqual(ema_step(1.1, 1.2, 9), 1.12)

    def test_m15_maps_to_current_completed_h4_boundary(self):
        self.assertEqual(h4_start(datetime(2020, 1, 1, 7, 45)), datetime(2020, 1, 1, 4))
        self.assertEqual(h4_start(datetime(2020, 1, 1, 8)), datetime(2020, 1, 1, 8))

    def test_limit_can_fill_and_stop_on_same_bar(self):
        # Open nearer the high: open -> high -> low -> close.
        result = execute_bar(bar(1.105, 1.110, 1.090, 1.095), 1, 1.10, 1.095, 1.108)
        self.assertEqual(result[0], 1.10)
        self.assertEqual(result[1], 1.095)

    def test_conservative_path_chooses_stop_when_both_reachable(self):
        candle = bar(1.100, 1.110, 1.090, 1.100)
        self.assertEqual(execute_bar(candle, 1, None, 1.095, 1.105, "stop_first")[1], 1.095)

    def test_gap_through_pending_limit_and_stop_exits_at_open(self):
        self.assertEqual(execute_bar(bar(1.090, 1.100, 1.085, 1.099), 1, 1.100, 1.095, 1.110)[:3],
                         (1.090, 1.090, "stop"))


if __name__ == "__main__":
    unittest.main()
