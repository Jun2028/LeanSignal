"""Unit tests for the 397 frontier and stopping arithmetic (synthetic cases only)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.analysis.disproof_price import (  # noqa: E402
    break_even_cost, break_even_yield, cost_per_certified,
    exchangeable_stopping, frontier_row, mix_price, stopping_eval,
    zero_goal_probability)


def _prices():
    return {
        'negation_false': dict(tokens=100.0, gpu_min=1.0, lean_cpu_s=5.0),
        'negation_true': dict(tokens=200.0, gpu_min=2.0, lean_cpu_s=6.0),
        'resample_false': dict(tokens=150.0, gpu_min=1.5, lean_cpu_s=7.0),
        'resample_true': dict(tokens=120.0, gpu_min=1.2, lean_cpu_s=8.0)}


class Breakeven(unittest.TestCase):
    def test_yield_edges(self):
        self.assertIsNone(break_even_yield(0.0, 0.0))
        self.assertEqual(break_even_yield(0.1, 0.0), 0.0)
        self.assertEqual(break_even_yield(0.0, 0.1), 1.0)
        self.assertAlmostEqual(break_even_yield(8 / 60, 1 / 188),
                               0.038363171355498715, places=12)

    def test_cost_reduces_to_yield_for_equal_prices(self):
        self.assertAlmostEqual(
            break_even_cost(10.0, 10.0, 10.0, 10.0, 8 / 60, 1 / 188),
            break_even_yield(8 / 60, 1 / 188), places=12)

    def test_cost_edges(self):
        self.assertIsNone(break_even_cost(1.0, 1.0, 1.0, 1.0, 0.0, 0.0))
        self.assertEqual(break_even_cost(1.0, 1.0, 1.0, 1.0, 0.1, 0.0), 0.0)
        self.assertEqual(break_even_cost(1.0, 1.0, 1.0, 1.0, 0.0, 0.1), 1.0)

    def test_measured_price_breakevens(self):
        tokens = break_even_cost(13335.452083333334, 17898.772916666665,
                                 14737.881355932202, 12339.7255, 8 / 60, 1 / 188)
        lean = break_even_cost(7.03295689166667, 4.938484024999999,
                               6.623430968220338, 6.067991352500003, 8 / 60, 1 / 188)
        self.assertAlmostEqual(tokens, 0.053469374264209446, places=9)
        self.assertAlmostEqual(lean, 0.03176749093370444, places=9)


class Cost(unittest.TestCase):
    def test_prevalence_edges(self):
        self.assertEqual(mix_price(0.0, 10.0, 20.0), 20.0)
        self.assertEqual(mix_price(1.0, 10.0, 20.0), 10.0)
        self.assertIsNone(cost_per_certified(8, 100.0, 0.0))
        self.assertAlmostEqual(cost_per_certified(8, 100.0, 0.25), 3200.0)

    def test_frontier_at_p_zero_and_one(self):
        prices = _prices()
        at_zero = frontier_row(1, 0.1, 0.05, prices, 0.0)
        self.assertEqual(at_zero['yield_negation'], 0.0)
        self.assertIsNone(at_zero['cost_per_certified_negation']['tokens'])
        self.assertIsNotNone(at_zero['cost_per_certified_resample']['tokens'])
        at_one = frontier_row(16, 0.16, 0.05, prices, 1.0)
        self.assertEqual(at_one['yield_resample'], 0.0)
        self.assertIsNone(at_one['cost_per_certified_resample']['tokens'])
        self.assertIsNotNone(at_one['cost_per_certified_negation']['tokens'])

    def test_frontier_k16_resample_unavailable(self):
        row = frontier_row(16, 10 / 60, None, _prices(), 0.5)
        self.assertIsNone(row['q'])
        self.assertIsNone(row['breakeven_yield'])
        self.assertIsNone(row['cost_per_certified_resample']['tokens'])
        self.assertIsNotNone(row['cost_per_certified_negation']['tokens'])


class Stopping(unittest.TestCase):
    STATUSES = {
        'late': ['type', 'syntax', 'goals', 'type', 'verified'],
        'never': ['type', 'type', 'type', 'type', 'type'],
        'early': ['verified', 'type', 'type', 'type', 'type']}

    def test_probe_zero_stops_everything(self):
        ev = stopping_eval(self.STATUSES, 5, 0)
        self.assertEqual((ev['stopped'], ev['saved_checks'], ev['recall_lost']), (3, 15, 2))

    def test_probe_at_budget_saves_nothing(self):
        ev = stopping_eval(self.STATUSES, 5, 5)
        self.assertEqual((ev['stopped'], ev['saved_checks'], ev['recall_lost']), (1, 0, 0))
        self.assertEqual(ev['recall_retained'], 2)

    def test_probe_three(self):
        ev = stopping_eval(self.STATUSES, 5, 3)
        self.assertEqual((ev['stopped'], ev['saved_checks'], ev['recall_lost']), (1, 2, 0))

    def test_probe_above_budget_raises(self):
        with self.assertRaises(ValueError):
            stopping_eval(self.STATUSES, 5, 6)

    def test_exchangeable_probabilities(self):
        self.assertAlmostEqual(zero_goal_probability(1, 16, 3), 455 / 560)
        self.assertEqual(zero_goal_probability(0, 16, 3), 1.0)
        self.assertEqual(zero_goal_probability(16, 16, 3), 0.0)
        ex = exchangeable_stopping([1, 0], [True, False], 16, 3)
        self.assertAlmostEqual(ex['expected_recall_lost'], 455 / 560)
        self.assertAlmostEqual(ex['expected_stopped'], 455 / 560 + 1.0)


if __name__ == '__main__':
    unittest.main()
