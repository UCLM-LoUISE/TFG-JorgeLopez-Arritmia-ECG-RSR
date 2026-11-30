"""#120: fixtures de conteos y etiquetas sin señal, modelo ni E/S científica."""
from copy import deepcopy
import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from operational_evaluation import evaluate_windows, metrics_from_confusion
from evaluation_guards import digest_json


def fixture():
    identity = {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
                "population": "fabricated_fixture_v1", "protocol": "fixture_only"}
    return {"authorized_ids": ["w0", "w1", "w2", "w3", "w4", "w5"],
            "window_ids": ["w0", "w1", "w2", "w3", "w4", "w5"],
            "predicted_ids": ["w0", "w1", "w2", "w3", "w4", "w5"],
            "y_true": [0, 0, 0, 1, 1, 1], "group_ids": ["gN"] * 3 + ["gAFIB"] * 3,
            "y_pred": [0, 1, "unavailable", 0, 1, "unavailable"],
            "unavailable_reasons": [None, None, "qrs_unavailable", None, None, "qrs_unavailable"],
            "identity": identity, "expected_identity": deepcopy(identity)}


def anchored_fixture():
    inputs = fixture()
    identity = inputs["identity"]
    identity["population_ids_sha256"] = digest_json(inputs["authorized_ids"])
    identity["reference_rows_sha256"] = digest_json([
        {"window_id": identifier, "target_class": label, "group_id": group}
        for identifier, label, group in zip(inputs["authorized_ids"], inputs["y_true"], inputs["group_ids"])])
    inputs["expected_identity"] = deepcopy(identity)
    return inputs


class ConfusionArithmeticTests(unittest.TestCase):
    def test_dummy_historical_matrix_only(self):
        result = metrics_from_confusion([[1019, 0, 0], [135, 0, 0]])
        self.assertAlmostEqual(result["macro_f1"], .4689369535204786, delta=1e-15)
        self.assertEqual(result["balanced_accuracy"], .5)
        self.assertEqual(result["recall_AFIB"], 0)
        self.assertEqual(result["coverage"], 1)
        self.assertEqual(result["precision_AFIB"], 0)
        self.assertFalse(result["by_class"]["1"]["precision_defined"])
        self.assertEqual(result["by_class"]["1"]["predicted"], 0)

    def test_rf_historical_matrix_only(self):
        result = metrics_from_confusion([[974, 45, 0], [134, 1, 0]])
        self.assertAlmostEqual(result["macro_f1"], .463446817684753, delta=1e-15)
        self.assertAlmostEqual(result["balanced_accuracy"], .48162323265365464, delta=1e-15)
        self.assertEqual(result["recall_AFIB"], 1 / 135)
        self.assertEqual(result["total"], 1154)
        self.assertEqual(result["support"], {"0": 1019, "1": 135})

    def test_abstention_is_fn_without_artificial_fp(self):
        result = metrics_from_confusion([[1, 1, 1], [1, 1, 1]])
        self.assertEqual(result["macro_f1"], .4)
        self.assertEqual(result["balanced_accuracy"], 1 / 3)
        self.assertEqual(result["specificity_AFIB"], 1 / 3)
        self.assertEqual(result["coverage"], 2 / 3)
        self.assertEqual(result["by_class"]["1"]["TP"], 1)
        self.assertEqual(result["by_class"]["1"]["FP"], 1)
        self.assertEqual(result["by_class"]["1"]["FN"], 2)
        self.assertEqual(result["by_class"]["1"]["TN"], 1)

    def test_negative_abstention_is_not_a_true_negative(self):
        result = metrics_from_confusion([[1, 0, 9], [0, 1, 0]])
        self.assertEqual(result["specificity_AFIB"], .1)
        self.assertEqual(result["by_class"]["1"]["TN"], 1)
        self.assertEqual(result["by_class"]["1"]["FP"], 0)
        self.assertEqual(result["by_class"]["1"]["unavailable_other_class"], 9)
        self.assertEqual(result["by_class"]["0"]["f1"], 2 / 11)

    def test_zero_coverage_keeps_complete_denominators(self):
        result = metrics_from_confusion([[0, 0, 1019], [0, 0, 135]])
        self.assertEqual(result["total"], 1154)
        for name in ("coverage", "macro_f1", "balanced_accuracy", "recall_AFIB", "specificity_AFIB"):
            self.assertEqual(result[name], 0)
        self.assertEqual(result["precision_N"], 0)
        self.assertEqual(result["precision_AFIB"], 0)
        self.assertFalse(result["by_class"]["0"]["precision_defined"])
        self.assertFalse(result["by_class"]["1"]["precision_defined"])

    def test_missing_class_support_is_na_not_zero_in_macro(self):
        result = metrics_from_confusion([[2, 1, 1], [0, 0, 0]])
        self.assertIsNone(result["recall_AFIB"])
        self.assertIsNone(result["f1_AFIB"])
        self.assertIsNone(result["macro_f1"])
        self.assertIsNone(result["balanced_accuracy"])
        self.assertEqual(result["precision_AFIB"], 0)
        self.assertEqual(result["recall_N"], .5)

    def test_precision_zero_division_does_not_hide_absent_true_class_support(self):
        result = metrics_from_confusion([[1, 0, 0], [0, 0, 0]])
        self.assertIsNone(result["precision_AFIB"])
        self.assertFalse(result["by_class"]["1"]["precision_defined"])
        self.assertIsNone(result["recall_AFIB"])
        self.assertIsNone(result["f1_AFIB"])

    def test_invalid_matrix_shape_count_empty_and_nonfinite_rejected(self):
        invalid = ([[1, 0], [0, 1]], [], [[0, 0, 0], [0, 0, 0]],
                   [[-1, 0, 0], [0, 1, 0]], [[1.0, 0, 0], [0, 1, 0]],
                   [[True, 0, 0], [0, 1, 0]], [[math.nan, 0, 0], [0, 1, 0]],
                   [[math.inf, 0, 0], [0, 1, 0]], [[1, 0, 0]], None)
        for matrix in invalid:
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                metrics_from_confusion(matrix)


class WindowEvaluationTests(unittest.TestCase):
    def test_identity_population_groups_and_available_reason_counts(self):
        result = evaluate_windows(**fixture())
        self.assertEqual(result["confusion_matrix"], [[1, 1, 1], [1, 1, 1]])
        self.assertEqual(result["group_count"], 2)
        self.assertEqual(result["groups_with_true_class"], {"0": ["gN"], "1": ["gAFIB"]})
        self.assertEqual(result["unavailable_by_reason"], {"qrs_unavailable": 2})
        self.assertEqual(result["by_group"]["gN"]["support"], {"0": 3, "1": 0})
        self.assertIsNone(result["by_group"]["gN"]["recall_AFIB"])
        self.assertIsNone(result["by_group"]["gAFIB"]["specificity_AFIB"])
        self.assertIsNone(result["by_group"]["gAFIB"]["balanced_accuracy"])
        json.dumps(result, allow_nan=False)

    def test_available_only_is_explicit_secondary_and_keeps_population(self):
        inputs = fixture()
        inputs["secondary_available"] = True
        result = evaluate_windows(**inputs)
        self.assertEqual(result["total"], 6)
        self.assertEqual(result["macro_f1"], .4)
        secondary = result["secondary_available"]
        self.assertEqual(secondary["scope"], "SECONDARY_CONDITIONAL_ON_AVAILABLE")
        self.assertEqual(secondary["window_ids"], ["w0", "w1", "w3", "w4"])
        self.assertEqual(secondary["confusion_matrix"], [[1, 1, 0], [1, 1, 0]])
        self.assertEqual(secondary["macro_f1"], .5)

    def test_full_coverage_and_no_secondary_unless_requested(self):
        inputs = fixture()
        inputs["y_pred"] = inputs["y_true"].copy()
        inputs["unavailable_reasons"] = None
        result = evaluate_windows(**inputs)
        self.assertEqual(result["coverage"], 1)
        self.assertEqual(result["macro_f1"], 1)
        self.assertEqual(result["balanced_accuracy"], 1)
        self.assertNotIn("secondary_available", result)

    def test_secondary_zero_available_is_na_primary_is_zero(self):
        inputs = fixture()
        inputs.update(y_pred=["unavailable"] * 6, unavailable_reasons=["failed"] * 6,
                      secondary_available=True)
        result = evaluate_windows(**inputs)
        self.assertEqual(result["macro_f1"], 0)
        self.assertEqual(result["secondary_available"]["status"], "NO_AVAILABLE_WINDOWS")
        self.assertIsNone(result["secondary_available"]["macro_f1"])
        self.assertEqual(result["secondary_available"]["window_ids"], [])

    def test_order_mismatch_duplicate_missing_extra_or_unknown_ids_rejected(self):
        for name in ("authorized_ids", "window_ids", "predicted_ids"):
            for values in (["w1", "w0", "w2", "w3", "w4", "w5"], ["w0"] * 6,
                           ["w0"], [], ["other", "w1", "w2", "w3", "w4", "w5"],
                           ["w0", "w1", "w2", "w3", "w4", "w5", "w6"]):
                with self.subTest(name=name, values=values), self.assertRaises(ValueError):
                    inputs = fixture()
                    inputs[name] = values
                    evaluate_windows(**inputs)

    def test_empty_nonstrings_or_whitespace_ids_rejected(self):
        for bad in ("", " w0", "w0 ", None, 0, True):
            inputs = fixture()
            inputs["window_ids"][0] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate_windows(**inputs)

    def test_labels_and_predictions_do_not_coerce_missing_bool_float_or_text_to_n(self):
        for name in ("y_true", "y_pred"):
            for bad in (None, False, True, 0.0, "0", "N", "AFIB", -1, 2, math.nan, math.inf):
                inputs = fixture()
                inputs[name][0] = bad
                with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                    evaluate_windows(**inputs)
        inputs = fixture()
        inputs["y_true"][0] = "unavailable"
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)

    def test_incompatible_lengths_groups_states_reasons_scores_rejected(self):
        for name in ("y_true", "y_pred", "group_ids", "unavailable_reasons", "states"):
            inputs = fixture()
            inputs[name] = [None]
            with self.subTest(name=name), self.assertRaises(ValueError):
                evaluate_windows(**inputs)

    def test_nontextual_missing_groups_and_scalar_containers_rejected(self):
        for bad in (None, "", " g", "g ", 1):
            inputs = fixture()
            inputs["group_ids"][0] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate_windows(**inputs)
        for name in ("authorized_ids", "window_ids", "predicted_ids", "group_ids", "y_true", "y_pred", "states", "unavailable_reasons"):
            for bad in ("123456", {str(i): 0 for i in range(6)}):
                inputs = fixture()
                inputs[name] = bad
                with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                    evaluate_windows(**inputs)

    def test_unavailable_requires_nonempty_reason(self):
        for reason in (None, "", " ", 7):
            inputs = fixture()
            inputs["unavailable_reasons"][2] = reason
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                evaluate_windows(**inputs)

    def test_available_prediction_cannot_have_unavailable_state_or_reason(self):
        inputs = fixture()
        inputs["unavailable_reasons"][0] = "failure"
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)
        inputs = fixture()
        inputs["states"] = ["unavailable"] * 6
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)

    def test_states_match_predictions_exactly(self):
        inputs = fixture()
        inputs["states"] = ["available", "available", "unavailable"] * 2
        evaluate_windows(**inputs)
        inputs["states"][2] = "available"
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)

    def test_identity_change_task_population_order_or_nonfinite_rejected(self):
        for key, value in (("task_id", "heartbeat_N_S_V_F_Q"), ("population", "other"),
                           ("split", "test"), ("protocol", "changed"), ("extra", 0)):
            inputs = fixture()
            inputs["identity"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate_windows(**inputs)
        for bad in ({}, None, {"bad": math.nan}, {"bad": math.inf}):
            inputs = fixture()
            inputs["identity"] = bad
            inputs["expected_identity"] = deepcopy(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate_windows(**inputs)

    def test_identity_comparison_does_not_coerce_bool_into_int(self):
        inputs = fixture()
        inputs["expected_identity"]["positive_class"] = 1
        inputs["identity"]["positive_class"] = True
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)

    def test_anchored_reference_population_is_accepted(self):
        inputs = anchored_fixture()
        result = evaluate_windows(**inputs)
        self.assertEqual(result["identity"], inputs["expected_identity"])
        self.assertEqual(result["window_ids_sha256"], inputs["identity"]["population_ids_sha256"])

    def test_joint_ids_change_cannot_keep_old_population_identity(self):
        inputs = anchored_fixture()
        for name in ("authorized_ids", "window_ids", "predicted_ids"):
            inputs[name][0] = "another_window"
        with self.assertRaisesRegex(ValueError, "firma de población"):
            evaluate_windows(**inputs)

    def test_changed_labels_or_groups_cannot_keep_old_reference_identity(self):
        for name, value in (("y_true", 1), ("group_ids", "another_group")):
            inputs = anchored_fixture()
            inputs[name][0] = value
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "firma de referencia"):
                evaluate_windows(**inputs)

    def test_scores_optional_unavailable_values_and_no_calibration_inference(self):
        inputs = fixture()
        inputs["scores"] = [-3.0, 2.0, None, -.1, .9, None]
        inputs["score_metadata"] = {"kind": "decision_function", "calibrated": False, "source": "fixture_only"}
        result = evaluate_windows(**inputs)
        self.assertFalse(result["score_metadata"]["calibrated"])
        self.assertEqual(result["scores"], inputs["scores"])
        self.assertEqual(result["confusion_matrix"], [[1, 1, 1], [1, 1, 1]])

    def test_score_absence_nonfinite_shape_and_undeclared_calibration_rejected(self):
        metadata = {"kind": "probability", "calibrated": False, "source": "fixture_only"}
        for scores in ([0, .5], [None] * 6, [math.nan] * 6, [math.inf] * 6,
                       [1.1] * 6, [True] * 6, [[.5, .5]] * 6, "123456"):
            inputs = fixture()
            inputs.update(scores=scores, score_metadata=metadata)
            with self.subTest(scores=scores), self.assertRaises(ValueError):
                evaluate_windows(**inputs)
        inputs = fixture()
        inputs["scores"] = [0] * 6
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)
        inputs["score_metadata"] = {"kind": "logit", "calibrated": True, "source": "fixture_only"}
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)
        inputs = fixture()
        inputs["score_metadata"] = metadata
        with self.assertRaises(ValueError):
            evaluate_windows(**inputs)

    def test_unavailable_score_must_be_null_instead_of_fabricated_confidence(self):
        inputs = fixture()
        inputs["scores"] = [.1, .8, .7, .1, .8, None]
        inputs["score_metadata"] = {"kind": "probability", "calibrated": False, "source": "fixture_only"}
        with self.assertRaisesRegex(ValueError, "unavailable"):
            evaluate_windows(**inputs)

    def test_input_not_mutated_and_serialization_reproducible(self):
        inputs = fixture()
        snapshot = deepcopy(inputs)
        result = evaluate_windows(**inputs)
        self.assertEqual(inputs, snapshot)
        reread = json.loads(json.dumps(result, ensure_ascii=False, allow_nan=False))
        self.assertEqual(result, reread)
        self.assertEqual(evaluate_windows(**inputs), result)
        result["identity"]["task_id"] = "mutated_output"
        self.assertEqual(inputs, snapshot)


if __name__ == "__main__":
    unittest.main()
