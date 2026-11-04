"""Artificial comparison tests; no model or source file access."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.e4a2_tradeoffs import build_tradeoffs, difference, dominates
from rhythm.e4a2_evaluation import evaluate
from test_e4a2_evaluation import annotation, prediction, selection


class TradeoffTests(unittest.TestCase):
    def test_native_units_and_percentage_points_are_not_relative_percent(self):
        change = difference(.91, .92)
        self.assertAlmostEqual(change["absolute_difference"], -.01)
        self.assertAlmostEqual(change["relative_change_percent"], -1.08695652173913)
        self.assertIsNone(difference(1, 0)["relative_change_percent"])
        self.assertIsNone(difference(None, 1)["absolute_difference"])

    def test_missing_response_is_not_hidden_in_latency_order(self):
        directions = {"quality": "max"}
        self.assertFalse(dominates({"quality": 1}, {"quality": 1}, [1, None], [2, 5], directions))
        self.assertTrue(dominates({"quality": 1}, {"quality": 1}, [1, 4], [2, None], directions))
        self.assertFalse(dominates({"quality": 1}, {"quality": 1}, [None], [None], directions))

    def test_a_faster_policy_does_not_dominate_at_any_cost(self):
        directions = {"error": "min", "cost": "min"}
        self.assertFalse(dominates({"error": 2, "cost": 4}, {"error": 1, "cost": 3}, [1], [5], directions))
        self.assertFalse(dominates({"error": None, "cost": 1}, {"error": 1, "cost": 3}, [1], [5], directions))
        self.assertTrue(dominates({"error": 1, "cost": 2}, {"error": 1, "cost": 3}, [4], [5], directions))

    def test_identical_denominator_required(self):
        with self.assertRaises(ValueError):
            dominates({}, {}, [], [1], {})

    def test_common_cohort_and_episode_exclusions_are_explicit(self):
        chosen = selection(end=80)
        annotations = {"fixture": [annotation(0, 20, "N"), annotation(20, 45, "AFIB"),
                                    annotation(45, 60, "N"), annotation(60, 80, "AFIB")]}
        saved = [prediction(end, "AFIB" if end >= 30 else "N") for end in range(10, 81)]
        result = evaluate([chosen], annotations, saved)
        trade = build_tradeoffs(result["by_split"]["validation"])
        self.assertEqual(len(trade["pareto"]["common_no_prior_onset_episode_ids"]), 1)
        self.assertEqual(len(trade["pareto"]["excluded_episode_ids"]), 1)
        for item in trade["policies"].values():
            self.assertEqual(len(item["cohort_delays"]["episode_ids"]), 1)
        self.assertTrue(trade["pareto"]["non_dominated"])
        self.assertEqual(trade["policies"]["10"]["metrics"]["macro_f1"]["absolute_difference"], 0)

    def test_changed_episode_inventory_is_rejected(self):
        chosen = selection(end=40)
        result = evaluate([chosen], {"fixture": [annotation(0, 20, "N"), annotation(20, 40, "AFIB")]},
                          [prediction(end, "N") for end in range(10, 41)])
        changed = copy.deepcopy(result["by_split"]["validation"])
        changed["policies"]["8"]["episode_descriptive_rows"] = []
        with self.assertRaises(ValueError):
            build_tradeoffs(changed)


if __name__ == "__main__":
    unittest.main()
