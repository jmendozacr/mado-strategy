import unittest

from research.simple_eurusd.q3_ssmt import classify, divergence, interval, settle


class Q3RulesTest(unittest.TestCase):
    def test_amdx_sweep_is_fixed_before_q3(self):
        self.assertEqual(classify((1.0, 1.1, 1.2, 0.9), (1.1, 1.15, 1.3, 1.0), [0.2] * 20), ("AMDX", -1))
        self.assertIsNone(classify((1.0, 1.1, 1.2, 0.9), (1.1, 1.15, 1.3, 0.8), [0.2] * 20))

    def test_xamd_opposes_prior_expansion(self):
        self.assertEqual(classify((1.0, 1.3, 1.3, 1.0), (1.1, 1.2, 1.15, 1.05), [0.2] * 20), ("XAMD", -1))

    def test_divergence_requires_aligned_return_close(self):
        ref_e, ref_g = (1.1, 1.15, 1.2, 1.0), (1.3, 1.35, 1.4, 1.2)
        self.assertTrue(divergence((1.2, 1.18, 1.21, 1.1), (1.3, 1.35, 1.39, 1.2), ref_e, ref_g, -1))
        self.assertFalse(divergence((1.2, 1.2, 1.21, 1.1), (1.3, 1.35, 1.39, 1.2), ref_e, ref_g, -1))
        self.assertFalse(divergence((1.2, 1.18, 1.21, 1.1), (1.3, 1.35, 1.41, 1.2), ref_e, ref_g, -1))

    def test_stop_first_and_adverse_gap(self):
        bars = [(1.0, 1.04, 0.98, 1.0)]
        self.assertEqual(settle(1, 1.0, 0.99, 1.03, bars, 1.02)[0], 0.99)
        self.assertEqual(settle(1, 1.0, 0.99, 1.03, [(0.985, 1.0, 0.98, 0.99)], 1.02)[0], 0.985)

    def test_small_sample_interval_reflects_uncertainty(self):
        lower, upper = interval([-10.0, 0.0, 10.0])
        self.assertLess(lower, 0)
        self.assertGreater(upper, 0)


if __name__ == "__main__":
    unittest.main()
