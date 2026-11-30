"""Artificial-only regression of the fixed native-vote arithmetic."""
import copy
import math
import unittest

from rhythm.e5c_committee import (EXPERTS, V3_THRESHOLD, combine_votes,
    evaluate_direction, metrics, native_vote, reliability_weights)


class CommitteeTests(unittest.TestCase):
    def setUp(self):
        self.weights = dict(zip(EXPERTS, (.4, .3, .2, .1)))
        self.votes = dict.fromkeys(EXPERTS, "N")

    def test_v3_preserves_mean_threshold(self):
        # Float64 means on either side remain exact: do not round to tau or
        # introduce tolerance into the historical strict comparison.
        members = [V3_THRESHOLD, V3_THRESHOLD, math.nextafter(V3_THRESHOLD, 0)]
        score, vote = native_vote("V3", members)
        self.assertEqual(score, math.fsum(members) / 3.0)
        self.assertLess(score, V3_THRESHOLD)
        self.assertEqual(vote, "N")
        self.assertEqual(native_vote("V3", [V3_THRESHOLD + 1e-12] * 3)[1], "AFIB")

    def test_argmax_tie_is_normal(self):
        for expert in EXPERTS[1:]:
            self.assertEqual(native_vote(expert, [.5, .5])[1], "N")
            self.assertEqual(native_vote(expert, [.1, .9])[1], "AFIB")

    def test_v3_member_missing_rejected(self):
        with self.assertRaisesRegex(ValueError, "v3_member_scores"):
            native_vote("V3", [.1, .2])

    def test_nonfinite_native_output_rejected(self):
        with self.assertRaises(ValueError):
            native_vote("TCN", [float("nan"), 1.0])

    def test_weighted_not_simple_majority(self):
        self.votes.update(V3="AFIB", C2_42="AFIB")
        result = combine_votes(self.votes, self.weights)
        self.assertEqual(result["predicted_class"], "AFIB")
        self.assertAlmostEqual(result["afib_mass"], .7)
        self.assertTrue(result["disagreement"])

    def test_exact_half_is_inconclusive(self):
        self.votes.update(V3="AFIB", TCN="AFIB")
        self.assertEqual(combine_votes(self.votes, self.weights)["reason"], "exact_tie")

    def test_missing_not_renormalized(self):
        self.votes.update(V3="AFIB", C2_42="AFIB")
        self.votes.pop("TCN")
        result = combine_votes(self.votes, self.weights)
        self.assertEqual(result["reason"], "missing_expert")
        self.assertIsNone(result["predicted_class"])
        self.assertAlmostEqual(result["afib_mass"], .7)

    def test_unknown_expert_rejected(self):
        self.votes["C1_42"] = "AFIB"
        with self.assertRaises(ValueError):
            combine_votes(self.votes, self.weights)

    def test_invalid_weights_rejected(self):
        for bad in (-.1, float("nan"), True, 10):
            with self.subTest(bad=bad):
                weights = {**self.weights, "V3": bad}
                with self.assertRaises(ValueError):
                    combine_votes(self.votes, weights)

    def test_f1_and_sensitivity_both_enter_weights(self):
        truth = ["N", "N", "AFIB", "AFIB"]
        predictions = {e: truth.copy() for e in EXPERTS}
        predictions["TCN"] = ["N", "N", "N", "N"]
        weights, tables, reliability = reliability_weights(truth, predictions)
        self.assertEqual(weights["TCN"], 0)
        self.assertAlmostEqual(weights["V3"], 1 / 3)
        self.assertEqual(reliability["V3"], tables["V3"]["macro_f1"] * tables["V3"]["sensitivity_AFIB"])

    def test_no_afib_adjustment_is_not_estimable(self):
        with self.assertRaisesRegex(ValueError, "not_estimable"):
            reliability_weights(["N"], {e: ["N"] for e in EXPERTS})

    def test_all_zero_reliability_rejected(self):
        with self.assertRaisesRegex(ValueError, "all_reliabilities_zero"):
            reliability_weights(["N", "AFIB"], {e: ["N", "N"] for e in EXPERTS})

    def test_matrix_retains_missing(self):
        actual = metrics(["N", "AFIB", "N", "AFIB"], ["N", "AFIB", None, "N"])
        self.assertEqual(actual["matrix"], [[1, 0, 1], [1, 1, 0]])
        self.assertEqual(actual["coverage"], .75)
        self.assertEqual(actual["sensitivity_AFIB"], .5)
        self.assertEqual(actual["FN"], 1)

    def test_single_class_macro_is_not_estimable(self):
        self.assertIsNone(metrics(["AFIB"], ["AFIB"])["macro_f1"])

    def test_metric_columns_must_match(self):
        with self.assertRaises(ValueError):
            metrics(["N"], [])

    def test_fit_eval_overlap_rejected(self):
        with self.assertRaisesRegex(ValueError, "leakage"):
            evaluate_direction({}, ("one",), ("one",))

    def test_evaluation_truth_never_changes_weights(self):
        rows = [dict(id=str(i), participant="fit" if i < 4 else "eval", truth="N" if i % 2 == 0 else "AFIB")
                for i in range(8)]
        cohort = {"supports": rows, "native_predictions": {e: {r["id"]: r["truth"] for r in rows} for e in EXPERTS}}
        first = evaluate_direction(cohort, ("fit",), ("eval",))
        second_cohort = copy.deepcopy(cohort)
        for r in second_cohort["supports"][4:]:
            r["truth"] = "N" if r["truth"] == "AFIB" else "AFIB"
        second = evaluate_direction(second_cohort, ("fit",), ("eval",))
        self.assertEqual(first["weights"], second["weights"])
        self.assertNotEqual(first["metrics"], second["metrics"])

    def test_arithmetic_certificate_conserves_mass(self):
        self.votes.update(V3="AFIB", FCN_42="AFIB")
        result = combine_votes(self.votes, self.weights)
        self.assertEqual(math.fsum(v["AFIB"] for v in result["contributions"].values()), result["afib_mass"])
        self.assertEqual(math.fsum(v["N"] for v in result["contributions"].values()), result["n_mass"])


if __name__ == "__main__":
    unittest.main()
