"""Synthetic metadata/counts only; no ECG, model, files or permissions."""
from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from operational_evaluation import metrics_from_confusion
from finalist_analysis import aggregate_seeds, aggregate_subject_controls, FOLDS


REFERENCE = "a" * 64
POPULATION = "b" * 64
EPOCHS = "c" * 64


def seed_runs():
    matrices = ([[8, 1, 1], [1, 3, 1]], [[8, 2, 0], [2, 3, 0]], [[9, 1, 0], [0, 4, 1]])
    return [{"candidate_ref": REFERENCE, "population_sha256": POPULATION,
             "attempt_id": "fixture_seed_" + str(seed), "seed": seed,
             "state": "COMPLETED", "source_sha256": str(i + 1) * 64,
             "metrics": {**metrics_from_confusion(matrix), "confusion_matrix": matrix}}
            for i, (seed, matrix) in enumerate(zip((42, 43, 44), matrices))]


def subject_runs():
    # 35 manufactured groups, both classes per evaluation. These identifiers
    # are contract labels only; no real index or source data are opened.
    groups = ["mitdb_subject_" + fold for fold in FOLDS]
    groups += ["fixture_N_" + str(i) for i in range(30)]
    rows = []
    for i, group in enumerate(groups):
        classes = [0, 1] if i < 5 else [0]
        for label in classes:
            rows.append({"window_id": group + "_" + str(label), "target_class": label,
                         "group_id": group, "split": "train" if i % 2 else "validation"})
    expected, runs = {}, []
    for index, fold in enumerate(FOLDS):
        held = {groups[index], *groups[5 + index * 6:11 + index * 6]}
        evaluate = [row for row in rows if row["group_id"] in held]
        training = [row for row in rows if row["group_id"] not in held]
        expected[fold] = {"train_rows": training, "evaluation_rows": evaluate}
        runs.append({"candidate_ref": REFERENCE, "epoch_budget_ref": EPOCHS,
                     "subject_fold_id": fold, "seed": 42, "state": "COMPLETED",
                     "attempt_id": "fixture_fold_" + fold, "source_sha256": "d" * 64,
                     "ids": [row["window_id"] for row in evaluate],
                     "predictions": [row["target_class"] for row in evaluate]})
    return expected, runs


class SeedAggregationTests(unittest.TestCase):
    def aggregate(self, runs):
        return aggregate_seeds(runs, candidate_ref=REFERENCE, population_sha256=POPULATION)

    def test_three_seed_mean_and_sample_dispersion_not_best(self):
        runs = seed_runs()
        result = self.aggregate(list(reversed(runs)))
        values = [run["metrics"]["macro_f1"] for run in runs]
        self.assertEqual(result["status"], "DESCRIPTIVE_COMPLETE")
        self.assertAlmostEqual(result["aggregate"]["macro_f1"]["mean"], sum(values) / 3)
        self.assertNotEqual(result["aggregate"]["macro_f1"]["mean"], max(values))
        self.assertGreater(result["aggregate"]["macro_f1"]["sample_std"], 0)
        self.assertEqual([row["seed"] for row in result["sources"]], [42, 43, 44])
        self.assertFalse(result["selects_seed"])
        self.assertFalse(result["declares_freeze"])

    def test_failed_seed_kept_and_no_complete_subset(self):
        runs = seed_runs()
        runs[1].update(state="FAILED", metrics=None)
        result = self.aggregate(runs)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertIsNone(result["aggregate"])
        self.assertEqual(result["sources"][1]["state"], "FAILED")

    def test_missing_duplicate_wrong_seed_population_candidate_or_attempt_rejected(self):
        variants = [seed_runs()[:2]]
        for key, value in (("seed", 42), ("seed", True), ("seed", 45),
                           ("population_sha256", "e" * 64), ("candidate_ref", "f" * 64),
                           ("attempt_id", "fixture_seed_42")):
            runs = seed_runs()
            runs[1][key] = value
            variants.append(runs)
        for runs in variants:
            with self.subTest(runs=runs), self.assertRaises(ValueError):
                self.aggregate(runs)

    def test_forged_metric_nonfinite_missing_class_or_denominator_rejected(self):
        for mutation in ("forged", "nan", "class", "support"):
            runs = seed_runs()
            report = runs[1]["metrics"]
            if mutation == "forged":
                report["macro_f1"] = 1.0
            elif mutation == "nan":
                report["macro_f1"] = math.nan
            else:
                matrix = [[8, 2, 0], [0, 0, 0]] if mutation == "class" else [[7, 2, 0], [2, 3, 0]]
                runs[1]["metrics"] = {**metrics_from_confusion(matrix), "confusion_matrix": matrix}
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.aggregate(runs)


class SubjectAggregationTests(unittest.TestCase):
    def aggregate(self, expected, runs):
        return aggregate_subject_controls(runs, expected_folds=expected,
                                          candidate_ref=REFERENCE, epoch_budget_ref=EPOCHS)

    def test_pool_once_and_remove_only_subject203_not_N_controls(self):
        expected, runs = subject_runs()
        result = self.aggregate(expected, runs)
        self.assertEqual(result["status"], "DESCRIPTIVE_COMPLETE")
        self.assertEqual(result["pooled"]["total"], 40)
        self.assertEqual(result["without_subject_203"]["total"], 38)
        self.assertEqual(result["pooled"]["group_count"], 35)
        self.assertEqual(result["without_subject_203"]["group_count"], 34)
        self.assertEqual(result["pooled"]["macro_f1"], 1)

    def test_unavailable_denominator_preserved_and_group_N_metric_NA(self):
        expected, runs = subject_runs()
        runs[0]["predictions"][0] = "unavailable"
        runs[0]["unavailable_reasons"] = ["fixture_failure"] + [None] * 7
        result = self.aggregate(expected, runs)
        self.assertEqual(result["pooled"]["total"], 40)
        self.assertEqual(result["pooled"]["coverage"], 39 / 40)
        self.assertIsNone(result["pooled"]["by_group"]["fixture_N_0"]["recall_AFIB"])

    def test_failed_or_not_performed_control_retained_no_pooled_subset(self):
        for state in ("FAILED", "INTERRUPTED", "NOT_PERFORMED"):
            expected, runs = subject_runs()
            runs[2]["state"] = state
            result = self.aggregate(expected, runs)
            self.assertEqual(result["status"], "INCOMPLETE")
            self.assertIsNone(result["pooled"])
            self.assertEqual(len(result["sources"]), 5)

    def test_run_identity_seed_epoch_budget_and_fold_mismatch_rejected(self):
        for key, value in (("seed", 43), ("seed", True), ("epoch_budget_ref", "e" * 64),
                           ("subject_fold_id", "203"), ("candidate_ref", "f" * 64)):
            expected, runs = subject_runs()
            runs[0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.aggregate(expected, runs)

    def test_train_eval_group_leak_or_test_split_rejected(self):
        for mutation in ("leak", "test"):
            expected, runs = subject_runs()
            if mutation == "leak":
                expected[FOLDS[0]]["train_rows"].append(expected[FOLDS[0]]["evaluation_rows"][0])
            else:
                expected = deepcopy(expected)
                expected[FOLDS[0]]["evaluation_rows"][0]["split"] = "test"
            with self.subTest(mutation=mutation), self.assertRaises((ValueError, PermissionError)):
                self.aggregate(expected, runs)

    def test_reordered_or_incomplete_predictions_cannot_change_population(self):
        for mutation in ("reverse", "missing"):
            expected, runs = subject_runs()
            if mutation == "reverse":
                runs[0]["ids"].reverse()
            else:
                runs[0]["predictions"].pop()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.aggregate(expected, runs)


if __name__ == "__main__":
    unittest.main()
