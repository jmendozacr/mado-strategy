import unittest

from research.simple_eurusd.q3_ssmt_v2 import delayed_entry, premium_filter


class V2CorrectionTest(unittest.TestCase):
    def test_source_aligned_true_open_bias(self):
        self.assertTrue(premium_filter(1, 1.0990, 1.1000, 1.1010))
        self.assertTrue(premium_filter(-1, 1.1020, 1.1000, 1.1010))
        self.assertFalse(premium_filter(1, 1.1020, 1.1000, 1.1010))
        self.assertFalse(premium_filter(-1, 1.1000, 1.1000))

    def test_entry_is_strictly_after_completed_bar(self):
        available = {9 * 60 + 15, 9 * 60 + 30}
        self.assertEqual(delayed_entry(9 * 60, available, 10 * 60 + 30), 9 * 60 + 30)
        self.assertIsNone(delayed_entry(9 * 60, {9 * 60 + 30}, 10 * 60 + 30))
        self.assertIsNone(delayed_entry(10 * 60 + 15, {10 * 60 + 30, 10 * 60 + 45}, 10 * 60 + 30))


if __name__ == "__main__":
    unittest.main()
