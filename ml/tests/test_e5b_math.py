"""E5-B artificial fixtures only; never read ECG archives or trained models."""
import inspect
import json
import math
import unittest
from unittest.mock import patch
import warnings

from ml.src.rhythm.e5b_math import (
    CALIBRATOR_PARAMETERS, CLIP, aggregate_families, apply_calibrator,
    brier_calibration, classify, combine, complementarity, consensus,
    fit_calibrator, metrics, proportional_weights, ranking_key,
    select_candidate, transform_score, validate_weights, weight_candidates,
)


class CalibrationTests(unittest.TestCase):
    def test_bounded_logit_clipping_and_midpoint(self):
        self.assertEqual(transform_score(.5, "afib_score"), 0)
        self.assertEqual(transform_score(0, "afib_score"), math.log(CLIP / (1 - CLIP)))
        upper = 1 - CLIP
        self.assertEqual(transform_score(1, "afib_score"), math.log(upper / (1 - upper)))

    def test_margin_keeps_sign_and_is_not_a_logit(self):
        self.assertEqual(transform_score(-7, "margin"), -7)
        self.assertEqual(transform_score(3, "margin"), 3)

    def test_wrong_score_kind_rejected(self):
        for kind in ("label_only", "probability", "logits", None):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                fit_calibrator([0, 1], ["N", "AFIB"], kind)

    def test_invalid_native_scores_are_unavailable(self):
        for value in (None, True, "0.4", math.nan, math.inf, -math.inf):
            for kind in ("afib_score", "margin"):
                with self.subTest(value=value, kind=kind):
                    self.assertIsNone(transform_score(value, kind))
        self.assertIsNone(transform_score(-.1, "afib_score"))
        self.assertIsNone(transform_score(1.1, "afib_score"))

    def test_exact_parameters_and_serialized_replay_match_sklearn(self):
        from sklearn.linear_model import LogisticRegression
        native, labels = [.03, .1, .3, .6, .8, .95], ["N"] * 3 + ["AFIB"] * 3
        fitted = fit_calibrator(native, labels, "afib_score")
        self.assertEqual(fitted["status"], "completed")
        self.assertEqual(fitted["parameters"], CALIBRATOR_PARAMETERS)
        self.assertFalse(fitted["negative_slope"])
        restored = json.loads(json.dumps(fitted, allow_nan=False))
        self.assertEqual(apply_calibrator(fitted, native), apply_calibrator(restored, native))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)
            expected = LogisticRegression(**CALIBRATOR_PARAMETERS).fit(
                [[transform_score(value, "afib_score")] for value in native], [0] * 3 + [1] * 3)
        for observed, wanted in zip(apply_calibrator(restored, native), expected.predict_proba(
                [[transform_score(value, "afib_score")] for value in native])[:, 1]):
            self.assertAlmostEqual(observed, wanted, places=14)

    def test_margin_calibrator_and_negative_slope_are_explicit(self):
        fitted = fit_calibrator([-4, -3, -2, 2, 3, 4], ["AFIB"] * 3 + ["N"] * 3, "margin")
        self.assertEqual(fitted["status"], "completed")
        self.assertTrue(fitted["negative_slope"])
        self.assertIsNone(fitted["clip"])
        self.assertGreater(apply_calibrator(fitted, [-4])[0], apply_calibrator(fitted, [4])[0])

    def test_missing_class_does_not_fit_or_invent_output(self):
        with patch("sklearn.linear_model.LogisticRegression.fit") as fit:
            result = fit_calibrator([.1, .9], ["N", "N"], "afib_score")
        fit.assert_not_called()
        self.assertEqual(result["reason"], "missing_fit_class")
        self.assertEqual(apply_calibrator(result, [.1, .9]), [None, None])

    def test_missing_or_invalid_fit_scores_do_not_shrink_population(self):
        for values in ([.1, None], [.1, math.nan], [.1, 5], [.1, True]):
            with self.subTest(values=values), patch("sklearn.linear_model.LogisticRegression.fit") as fit:
                result = fit_calibrator(values, ["N", "AFIB"], "afib_score")
                fit.assert_not_called()
                self.assertEqual(result["status"], "not_estimable")
                self.assertEqual(result["n"], 2)

    def test_empty_mismatched_and_foreign_reference_are_explicit(self):
        for scores, labels, reason in (([], [], "empty_or_mismatched_fit_population"),
                                      ([.1], ["N", "AFIB"], "empty_or_mismatched_fit_population"),
                                      ([.1, .9], ["N", "AFL"], "incompatible_reference_class")):
            self.assertEqual(fit_calibrator(scores, labels, "afib_score")["reason"], reason)

    def test_nonconvergence_never_retries_or_uses_coefficients(self):
        from sklearn.exceptions import ConvergenceWarning

        def fail(model, *_):
            model.n_iter_ = [100]
            warnings.warn("Artificial convergence failure", ConvergenceWarning)

        with patch("sklearn.linear_model.LogisticRegression.fit", autospec=True, side_effect=fail) as fit:
            result = fit_calibrator([.1, .9], ["N", "AFIB"], "afib_score")
        self.assertEqual(fit.call_count, 1)
        self.assertEqual(result["reason"], "calibration_not_converged")
        self.assertEqual(result["n_iter"], 100)
        self.assertIsNone(result["coef"])
        self.assertEqual(apply_calibrator(result, [.9]), [None])

    def test_fit_error_has_durable_explicit_reason(self):
        with patch("sklearn.linear_model.LogisticRegression.fit", side_effect=ValueError("artificial")):
            result = fit_calibrator([.1, .9], ["N", "AFIB"], "afib_score")
        self.assertEqual(result["status"], "not_estimable")
        self.assertEqual(result["error_type"], "ValueError")

    def test_replay_rejects_changed_contract(self):
        fitted = fit_calibrator([.1, .9], ["N", "AFIB"], "afib_score")
        for key, value in (("schema", "unknown"), ("classes", ["AFIB", "N"]),
                           ("clip", .01), ("coef", math.nan), ("parameters", {}),
                           ("status", "in_progress"), ("kind", "label_only")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                apply_calibrator(dict(fitted, **{key: value}), [.5])

    def test_replay_invalid_values_remain_none_and_json_has_no_nan(self):
        fitted = fit_calibrator([.1, .9], ["N", "AFIB"], "afib_score")
        self.assertEqual(apply_calibrator(fitted, [None, math.nan, math.inf, -.1]), [None] * 4)
        json.dumps(fitted, allow_nan=False)


class AggregationTests(unittest.TestCase):
    def test_weight_validation_and_no_silent_normalization(self):
        self.assertEqual(validate_weights([0, 1]), [0, 1])
        for weights in ([], [.3, .3], [-1, 2], [math.nan, 1], [math.inf, 1], [True, 0], [.8, .3]):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                combine([.2, .8], weights)

    def test_missing_invalid_required_expert_including_zero_weight(self):
        for missing in (None, math.nan, math.inf, -1, 1.1, True):
            with self.subTest(missing=missing):
                self.assertIsNone(combine([.9, missing], [1, 0]))

    def test_weighted_sum_is_fsum_and_strict_threshold(self):
        self.assertEqual(combine([.1, .3, .8], [.2, .3, .5]), math.fsum([.1 * .2, .3 * .3, .8 * .5]))
        self.assertEqual(classify(.5), "N")
        self.assertEqual(classify(math.nextafter(.5, math.inf)), "AFIB")
        self.assertEqual(classify(math.nextafter(.5, -math.inf)), "N")
        tau = .21533401574318606
        self.assertEqual(classify(tau, tau), "N")
        self.assertIsNone(classify(None))

    def test_prediction_functions_cannot_receive_reference(self):
        for function in (combine, classify, apply_calibrator, consensus, aggregate_families):
            self.assertNotIn("labels", inspect.signature(function).parameters)
            self.assertNotIn("y_true", inspect.signature(function).parameters)
            self.assertNotIn("reference", inspect.signature(function).parameters)

    def test_hierarchy_mean_and_effective_weights_reproduce_decision(self):
        leaves = {"C1_42": .2, "C1_43": .4, "C1_44": .6, "TCN": .9}
        families = {"C1": ["C1_42", "C1_43", "C1_44"], "TCN": ["TCN"]}
        result = aggregate_families(leaves, families, [.6, .4])
        self.assertEqual(result["family_count"], 2)
        self.assertEqual(result["leaf_count"], 4)
        self.assertAlmostEqual(result["family_scores"]["C1"], .4)
        self.assertEqual(list(result["effective_weights"]), list(leaves))
        self.assertAlmostEqual(result["score"], combine(leaves.values(), result["effective_weights"].values()))
        self.assertEqual(result["effective_weights"]["TCN"], .4)

    def test_hierarchy_rejects_duplicate_extra_missing_or_empty_leaves(self):
        for leaves, families in (({"a": .2}, {"A": ["a"], "B": ["a"]}),
                                 ({"a": .2, "b": .3}, {"A": ["a"]}),
                                 ({"a": .2}, {"A": ["a", "b"]}),
                                 ({}, {"A": []})):
            with self.subTest(families=families), self.assertRaises(ValueError):
                aggregate_families(leaves, families)

    def test_hierarchy_missing_required_member_is_unavailable(self):
        result = aggregate_families({"a": .2, "b": None, "c": .7}, {"A": ["a", "b"], "B": ["c"]}, [0, 1])
        self.assertIsNone(result["family_scores"]["A"])
        self.assertIsNone(result["score"])

    def test_uniform_proportional_formula_and_unestimable_cases(self):
        self.assertEqual(proportional_weights([{"macro_f1": .2}, {"macro_f1": .8}]), [.2, .8])
        for values in ([], [0, 0], [None, .8], [math.nan, .8], [1.1, .8]):
            self.assertIsNone(proportional_weights(values))

    def test_consensus_unanimous_majority_tie_and_not_estimable(self):
        for scores, state, majority in (([.1, .3], "unanimous", "N"),
                                       ([.6, .9], "unanimous", "AFIB"),
                                       ([.1, .2, .7], "majority", "N"),
                                       ([.1, .8, .7], "majority", "AFIB"),
                                       ([.1, .9], "tie", None),
                                       ([None, .9], "not_estimable", None)):
            result = consensus(scores, [1 / len(scores)] * len(scores))
            self.assertEqual(result["state"], state)
            self.assertEqual(result["majority"], majority)

    def test_majority_and_weighted_decision_are_distinct(self):
        result = consensus([.7, .8, .9, .1], [.05, .05, .1, .8])
        self.assertEqual(result["vote_counts"], {"N": 1, "AFIB": 3})
        self.assertEqual(result["majority"], "AFIB")
        self.assertEqual(result["prediction"], "N")
        self.assertTrue(result["majority_disagrees_with_ensemble"])
        self.assertAlmostEqual(result["weight_mass"]["AFIB"], .2)
        self.assertEqual(result["vote_proportion"]["AFIB"], .75)

    def test_missing_zero_weight_prevents_false_unanimity(self):
        result = consensus([.1, None], [1, 0])
        self.assertEqual(result["state"], "not_estimable")
        self.assertIsNone(result["prediction"])
        self.assertEqual(result["required"], 2)


class SelectionTests(unittest.TestCase):
    def test_A_grid_exact_eleven_and_V3_lexicographic_preference(self):
        grid = weight_candidates(2, [.7, .3], "A")
        self.assertEqual(len(grid), 11)
        self.assertEqual(grid[0]["weights"], [1, 0])
        self.assertEqual(grid[-1]["weights"], [0, 1])
        for candidate in grid:
            candidate["metrics"] = metrics(["N", "AFIB"], ["N", "AFIB"])
        self.assertEqual(select_candidate(grid)["id"], "A:00")

    def test_finite_bounds_and_deterministic_aliases(self):
        for size, level in ((7, "B"), (13, "C_flat"), (7, "C_hierarchical")):
            first = weight_candidates(size, [1 / size] * size, level)
            self.assertEqual(first, weight_candidates(size, [1 / size] * size, level))
            self.assertEqual(len(first), 9 * size + 2)
            self.assertEqual(first[1]["status"], "duplicate")
            self.assertEqual(first[1]["duplicate_of"], "U")
            valid = [row for row in first if row["status"] == "valid"]
            self.assertEqual(len(valid), len({tuple(row["weights"]) for row in valid}))
            self.assertLessEqual(len(valid), 9 * size + 2)

    def test_missing_proportional_and_zero_remaining_mass_recorded(self):
        unavailable = weight_candidates(7, None, "B")
        self.assertEqual(len(unavailable), 65)
        self.assertTrue(any(row["reason"] == "proportional_not_estimable" for row in unavailable))
        concentrated = weight_candidates(7, [1, 0, 0, 0, 0, 0, 0], "B")
        row = next(row for row in concentrated if row["id"] == "leave_zero:P:0")
        self.assertEqual(row["status"], "invalid")
        self.assertEqual(row["reason"], "zero_remaining_mass")

    def test_hierarchical_runner_alias_has_identical_candidates(self):
        proportional = [.1, .1, .1, .1, .1, .1, .4]
        self.assertEqual(weight_candidates(7, proportional, "C_hier"),
                         weight_candidates(7, proportional, "C_hierarchical"))

    def test_unknown_grid_or_wrong_level_size_rejected(self):
        for count, level in ((1, "B"), (3, "A"), (2, "adaptive")):
            with self.subTest(count=count, level=level), self.assertRaises(ValueError):
                weight_candidates(count, None, level)

    def test_ranking_uses_counts_not_rounded_macro_text(self):
        labels = ["N", "N", "AFIB", "AFIB"]
        better = {"weights": [.5, .5], "metrics": metrics(labels, ["N", "N", "AFIB", "AFIB"])}
        worse = {"weights": [1, 0], "metrics": metrics(labels, ["N", "AFIB", "AFIB", "AFIB"])}
        better["metrics"]["macro_f1"] = 0
        worse["metrics"]["macro_f1"] = 1
        self.assertIs(select_candidate([worse, better]), better)
        self.assertGreater(ranking_key(better), ranking_key(worse))

    def test_ties_prefer_lower_FN_then_sparsity_then_manifest_order(self):
        truth = ["N"] * 2 + ["AFIB"] * 2
        fp = {"weights": [.5, .5], "metrics": metrics(truth, ["N", "AFIB", "AFIB", "AFIB"])}
        fn = {"weights": [.5, .5], "metrics": metrics(truth, ["N", "N", "N", "AFIB"])}
        self.assertEqual(fp["metrics"]["macro_f1_exact"], fn["metrics"]["macro_f1_exact"])
        self.assertIs(select_candidate([fn, fp]), fp)
        sparse = dict(fp, weights=[0, 1])
        preferred = dict(fp, weights=[1, 0])
        self.assertIs(select_candidate([fp, sparse]), sparse)
        self.assertIs(select_candidate([fp, sparse, preferred]), preferred)

    def test_nonestimable_candidates_do_not_produce_winner(self):
        self.assertIsNone(select_candidate([]))
        self.assertIsNone(select_candidate([{"weights": [1, 0], "metrics": metrics(["N"], ["N"])}]))

    def test_missing_fit_output_cannot_select_apparently_valid_grid_candidate(self):
        for predictions in ([None, None], ["N", None]):
            result = metrics(["N", "AFIB"], predictions)
            self.assertIsNone(select_candidate([{"weights": [1, 0], "metrics": result}]))


class MetricsTests(unittest.TestCase):
    def test_counts_and_unavailability_keep_original_denominator(self):
        result = metrics(["N", "N", "N", "AFIB", "AFIB", "AFIB"],
                         ["N", "AFIB", None, "N", "AFIB", None])
        self.assertEqual(result["matrix"], [[1, 1, 1], [1, 1, 1]])
        self.assertEqual(result["macro_f1_exact"], [2, 5])
        self.assertEqual(result["coverage"], 4 / 6)
        self.assertEqual(result["sensitivity_AFIB"], 1 / 3)
        self.assertEqual(result["specificity"], 1 / 3)
        self.assertEqual(result["precision_AFIB"], .5)

    def test_monoclass_macro_not_estimable_but_counts_retained(self):
        result = metrics(["AFIB", "AFIB"], ["AFIB", "N"])
        self.assertIsNone(result["macro_f1"])
        self.assertIsNone(result["f1_N"])
        self.assertEqual(result["TP"], 1)
        self.assertEqual(result["FN"], 1)
        self.assertEqual(result["sensitivity_AFIB"], .5)

    def test_wrong_class_or_different_population_rejected(self):
        for truth, predictions in ((["N"], []), (["AFL"], ["N"]), (["N"], ["other"])):
            with self.assertRaises(ValueError):
                metrics(truth, predictions)

    def test_empty_population_retains_no_score(self):
        result = metrics([], [])
        self.assertEqual(result["n"], 0)
        self.assertIsNone(result["coverage"])
        self.assertIsNone(result["macro_f1"])

    def test_complementarity_counts_corrected_new_and_missing(self):
        result = complementarity(["N"] * 5 + ["AFIB"],
                                 ["N", "AFIB", "N", "AFIB", None, "AFIB"],
                                 ["N", "N", "AFIB", "AFIB", "N", None])
        for name in ("both_correct", "baseline_error_corrected", "new_candidate_error", "both_wrong", "baseline_unavailable", "candidate_unavailable"):
            self.assertEqual(result[name], 1)

    def test_brier_bins_and_missing_denominator_are_explicit(self):
        result = brier_calibration(["N", "AFIB", "N", "AFIB"], [0, 1, .5, None])
        self.assertEqual(result["n"], 4)
        self.assertEqual(result["available"], 3)
        self.assertEqual(result["unavailable"], 1)
        self.assertEqual(result["brier"], .25 / 3)
        self.assertEqual(result["bins"][0]["n"], 1)
        self.assertEqual(result["bins"][9]["n"], 1)
        self.assertIsNone(result["bins"][1]["mean_score"])


if __name__ == "__main__":
    unittest.main()
