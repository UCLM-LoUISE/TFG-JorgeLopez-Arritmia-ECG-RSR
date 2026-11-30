"""Artificial no-array/no-forward tests of the threshold analysis orchestration."""
from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_analysis_v2 import analyze_reports, distribution, validate_reports
from rhythm.own_decision_v2 import operational_metrics


def fixture():
    expected = [{"window_id": f"artificial-{i}", "record_id": "A" if i < 4 else "B",
                 "group_id": "A" if i < 4 else "B", "start_sample": i * 3600,
                 "end_sample": (i + 1) * 3600, "target_class": int(i % 2 == 1)} for i in range(8)]
    reports = {}
    for seed in (42, 43, 44):
        rows = []
        for row in expected:
            margin = 0.5 if row["target_class"] else -0.5
            score = 1 / (1 + math.exp(-margin))
            rows.append({"window_id": row["window_id"], "record_id": row["record_id"],
                         "group_id": row["group_id"], "start_tick": row["start_sample"],
                         "end_tick": row["end_sample"], "target_class": row["target_class"],
                         "availability": "available", "tensor_sha256": "e" * 64,
                         "logits": [0.0, margin], "scores": [1 - score, score],
                         "predicted_class": row["target_class"]})
        reports[seed] = {"schema": "own_nafib_v2_baseline_cpu/1.0.0", "seed": seed,
                         "checkpoint_sha256": str(seed % 10) * 64, "rows": rows,
                         "test_executed": False, "all_tensors_equal_training": True,
                         "device": "cpu", "batch": 1, "threads": 4, "precision": "float32",
                         "metrics": operational_metrics([row["target_class"] for row in rows],
                                                        [row["predicted_class"] for row in rows])}
    return reports, expected


class AnalysisTests(unittest.TestCase):
    def test_same_selected_cut_for_all_three_seeds_and_all_groups(self):
        reports, expected = fixture()
        original = deepcopy(reports)
        result = analyze_reports(reports, expected)
        self.assertTrue(result["goals_met"])
        self.assertEqual(result["selected_delta"], 0)
        for seed in (42, 43, 44):
            self.assertEqual(result["by_seed"][seed]["selected_policy"]["delta"], 0)
            self.assertEqual(result["by_seed"][seed]["selected_policy"]["metrics"]["macro_f1"], 1)
            self.assertEqual(set(result["by_seed"][seed]["selected_policy"]["by_group"]), {"A", "B"})
        self.assertEqual(result["selected_policy_stability"]["metrics"]["macro_f1"]["std_sample"], 0)
        self.assertEqual(reports, original)
        self.assertEqual(result["forwards"], 0)

    def test_missing_seed_changed_labels_order_or_tensors_stop_analysis(self):
        reports, expected = fixture()
        changed = deepcopy(reports)
        del changed[44]
        with self.assertRaises(ValueError):
            validate_reports(changed, expected)
        for mutation in (lambda r: r[43]["rows"].reverse(),
                         lambda r: r[43]["rows"][0].update(target_class=1),
                         lambda r: r[43]["rows"][0].update(tensor_sha256="f" * 64)):
            changed = deepcopy(reports)
            mutation(changed)
            with self.assertRaises(ValueError):
                validate_reports(changed, expected)

    def test_impossible_goals_keep_compromises_explicitly_unselected(self):
        reports, expected = fixture()
        for report in reports.values():
            for row in report["rows"]:
                row.update(logits=[0.0, 0.0], scores=[0.5, 0.5], predicted_class=0)
            report["metrics"] = operational_metrics([row["target_class"] for row in report["rows"]], [0] * 8)
        result = analyze_reports(reports, expected)
        self.assertFalse(result["goals_met"])
        self.assertIsNone(result["selected_delta"])
        self.assertIsNone(result["selected_policy_stability"])
        self.assertFalse(result["unselected_compromises"]["selection_authorized_by_compromise"])
        self.assertTrue(all(result["by_seed"][seed]["selected_policy"] is None for seed in (42, 43, 44)))

    def test_unavailable_remains_in_population_and_distribution_counts(self):
        reports, expected = fixture()
        for report in reports.values():
            report["rows"][1].update(availability="unavailable", logits=None, scores=None,
                                     predicted_class=None, reason="fixture_failed")
            report["metrics"] = operational_metrics([row["target_class"] for row in report["rows"]],
                                                     [row["predicted_class"] for row in report["rows"]])
        result = analyze_reports(reports, expected)
        self.assertEqual(result["by_seed"][42]["delta_zero"]["metrics"]["total"], 8)
        self.assertEqual(result["by_seed"][42]["delta_zero"]["metrics"]["unavailable_afib"], 1)
        self.assertEqual(result["distributions"][42]["class:1"]["margin"]["count"], 3)
        self.assertLess(result["precision_recall"][42]["all"]["average_precision_operational"], 1)

    def test_distribution_empty_and_interpolated_quantiles_are_explicit(self):
        self.assertEqual(distribution([])["count"], 0)
        self.assertIsNone(distribution([])["median"])
        self.assertEqual(distribution([0, 10])["median"], 5)
        self.assertEqual(distribution([0, 10])["q25"], 2.5)


if __name__ == "__main__":
    unittest.main()
