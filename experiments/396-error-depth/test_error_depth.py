"""Unit tests for the 396 join keys and rank/bootstrapped statistics (synthetic, CPU-only).

Run: python3 -m unittest experiments.396-error-depth.test_error_depth  (or discover below)
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

import numpy as np

SPEC = importlib.util.spec_from_file_location(
    'read396', Path(__file__).resolve().parent / 'read.py')
read = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(read)


class TestJoin(unittest.TestCase):
    def test_sample_normalised(self):
        self.assertEqual(read.norm_sample(3), '3')
        self.assertEqual(read.norm_sample('10'), '10')
        self.assertEqual(read.key319({'bank': 'b', 'theorem': 't', 'sample': 3}), ('b', 't', '3'))
        self.assertEqual(read.key386('b', 't', 3), ('b', 't', '3'))

    def test_population_digest_order_matters(self):
        rows = [dict(bank='b', theorem='t1', sample=0), dict(bank='b', theorem='t2', sample=1)]
        self.assertNotEqual(read.population_digest(rows), read.population_digest(list(reversed(rows))))


class TestLaterCoverage(unittest.TestCase):
    def test_rank_split_halves(self):
        low, high = read.rank_split([3, 1, 4, 2], key=lambda x: x)
        self.assertEqual((low, high), ([1, 2], [3, 4]))
        low, high = read.rank_split([5, 4, 3, 2, 1], key=lambda x: x)
        self.assertEqual((low, high), ([1, 2], [3, 4, 5]))

    def test_npz_boundary_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.npz'
            np.savez(p, h=np.zeros((3, 1, 1), dtype=np.float32),
                     pos=np.array([110, 120]), prompt_tokens=np.array(100))
            self.assertEqual(read.npz_positions(p), [10, 20])
            self.assertTrue(read.npz_has_boundary(p, 20))
            self.assertFalse(read.npz_has_boundary(p, 30))
            self.assertIsNone(read.npz_positions(Path(tmp) / 'missing.npz'))


class TestStats(unittest.TestCase):
    def test_spearman_extremes(self):
        self.assertAlmostEqual(read.spearman([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertAlmostEqual(read.spearman([1, 2, 3], [3, 2, 1]), -1.0)

    def test_auroc_extremes(self):
        self.assertAlmostEqual(read.auroc([2, 3, 0, 1], [1, 1, 0, 0]), 1.0)
        self.assertAlmostEqual(read.auroc([0, 1, 2, 3], [1, 1, 0, 0]), 0.0)

    def test_wilson_contains_point(self):
        p, lo, hi = read.wilson(0, 10)
        self.assertEqual(p, 0.0)
        self.assertGreaterEqual(hi, 0.0)
        self.assertLessEqual(lo, 0.5)

    def test_mean_ci(self):
        mc = read.mean_ci([('a', 2.0), ('b', 4.0)])
        self.assertAlmostEqual(mc['mean'], 3.0)
        self.assertEqual(mc['n'], 2)

    def test_diff_ci_sign(self):
        dc = read.diff_ci([('a', 5.0), ('b', 5.0)], [('a', 1.0), ('b', 1.0)])
        self.assertGreater(dc['diff'], 0)

    def test_auroc_ci_on_tiny(self):
        out = read.auroc_ci([('a', 0.9, 1), ('b', 0.1, 0)])
        self.assertEqual(out['n_pos'], 1)
        self.assertEqual(out['auroc'], 1.0)


if __name__ == '__main__':
    unittest.main()
