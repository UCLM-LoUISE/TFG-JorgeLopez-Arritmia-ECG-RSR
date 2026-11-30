"""Artificial, bounded CPU regressions; no model loading or real-data access."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import own_decision_v2 as decision
import own_preparation_v2 as preparation


def fixture_policy(delta=0.0, **override):
    arguments = dict(policy_id="own-nafib-artificial-policy/v2", checkpoint_sha256="a" * 64,
                     preparation_sha256="b" * 64,
                     population={"partition": "artificial", "manifest_sha256": "c" * 64},
                     service_revision="own-nafib-service/2.0.0")
    arguments.update(override)
    return decision.create_policy(delta, **arguments)


def from_counts(tn, fp, fn, tp, unavailable_n=0, unavailable_afib=0):
    return decision.operational_metrics(
        [0] * (tn + fp + unavailable_n) + [1] * (fn + tp + unavailable_afib),
        [0] * tn + [1] * fp + [None] * unavailable_n
        + [0] * fn + [1] * tp + [None] * unavailable_afib)


def policy_window(origin=0, start=None, native=False):
    frequency = 360 if native else 1000
    duration = 10 * frequency
    start = origin if start is None else start
    policy = {"window_policy_id": "fixture/window", "revision": "1.0.0",
              "temporal_policy_ref": preparation.TEMPORAL_POLICY_REF,
              "clock_id": "fixture/clock", "signal_epoch_id": "fixture/epoch",
              "ticks_per_second": frequency, "duration_ticks": duration, "stride_ticks": duration,
              "grid_origin_tick": origin, "first_decision_tick": origin + duration,
              "purpose": "application", "quality_policy_ref": "fixture/quality",
              "context_before_ticks": 0, "context_after_ticks": 0, "warmup_ticks": 0}
    result = {"window_policy": policy, "temporal_policy_ref": preparation.TEMPORAL_POLICY_REF,
              "clock_id": "fixture/clock", "signal_epoch_id": "fixture/epoch",
              "timebase": {"clock_id": "fixture/clock", "ticks_per_second": frequency,
                           "grid_origin_tick": origin},
              "start_tick": start, "end_tick": start + duration, "decision_time": start + duration,
              "technical_quality": {"status": "pass", "policy_ref": "fixture/quality"}}
    rehash(result)
    return result


def rehash(window):
    policy = window["window_policy"]
    content = {key: value for key, value in policy.items() if key not in ("ref", "sha256")}
    digest = hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=False, allow_nan=False).encode()).hexdigest()
    policy.update(sha256=digest, ref=f"{policy['window_policy_id']}/{policy['revision']}/sha256:{digest}")
    window["window_policy_ref"] = policy["ref"]


class PolicyTests(unittest.TestCase):
    def test_policy_canonical_file_and_content_hash_are_explicit(self):
        policy = fixture_policy(-0.12345678912345678)
        artifact = decision.serialize_policy(policy)
        self.assertEqual(decision.validate_policy(json.loads(artifact)), policy)
        self.assertEqual(hashlib.sha256(artifact).hexdigest(), decision.policy_file_sha256(policy))
        self.assertEqual(hashlib.sha256(decision.canonical_policy_content(policy)).hexdigest(), policy["sha256"])
        self.assertNotEqual(policy["sha256"], decision.policy_file_sha256(policy))
        self.assertNotIn(b"\n", artifact)
        self.assertEqual(policy["delta_hex"], policy["delta"].hex())

    def test_order_and_unicode_roundtrip_do_not_change_content_identity(self):
        policy = fixture_policy(population={"texto": "Señal", "n": 3})
        reordered = dict(reversed(list(policy.items())))
        self.assertEqual(decision.serialize_policy(policy), decision.serialize_policy(reordered))
        self.assertIn("Señal".encode(), decision.serialize_policy(policy))

    def test_zero_and_negative_zero_have_same_policy_identity(self):
        self.assertEqual(fixture_policy(0.0), fixture_policy(-0.0))

    def test_all_identity_components_change_policy_hash(self):
        initial = fixture_policy()
        for override in ({"checkpoint_sha256": "d" * 64}, {"preparation_sha256": "e" * 64},
                         {"service_revision": "other/v2"}, {"population": {"partition": "other"}},
                         {"policy_id": "other"}):
            with self.subTest(override=override):
                self.assertNotEqual(initial["sha256"], fixture_policy(**override)["sha256"])

    def test_policy_bindings_reject_other_checkpoint_preparation_service_or_policy(self):
        policy = fixture_policy()
        for argument in ("expected_checkpoint_sha256", "expected_preparation_sha256",
                         "expected_service_revision", "expected_policy_sha256"):
            with self.subTest(argument=argument), self.assertRaises(ValueError):
                decision.validate_policy(policy, **{argument: "wrong"})
        self.assertEqual(decision.validate_policy(policy, expected_checkpoint_sha256="a" * 64,
                         expected_preparation_sha256="b" * 64,
                         expected_service_revision="own-nafib-service/2.0.0",
                         expected_policy_sha256=policy["sha256"]), policy)

    def test_tampered_or_reencoded_threshold_rejected(self):
        for field, value in (("delta", 0.1), ("delta_hex", "0x1p-4"), ("comparison", ">="),
                             ("class_order", ["AFIB", "N"]), ("tie", "AFIB"), ("extra", 1)):
            policy = fixture_policy()
            policy[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                decision.validate_policy(policy)

    def test_nonfinite_bool_and_invalid_metadata_rejected(self):
        for value in (math.nan, math.inf, -math.inf, True, "0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fixture_policy(value)
        for change in ({"checkpoint_sha256": "ABC"}, {"population": {}}, {"service_revision": ""}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                fixture_policy(**change)

    def test_zero_rule_matches_argmax_on_same_finite_logits_including_ties(self):
        rng = random.Random(42)
        policy = fixture_policy()
        pairs = [[0.0, 0.0], [-5.0, -5.0], [1e20, 1e20]]
        pairs += [[rng.uniform(-100, 100), rng.uniform(-100, 100)] for _ in range(1000)]
        for logits in pairs:
            result = decision.decide(logits, policy)
            self.assertEqual(result["class_index"], int(logits[1] > logits[0]))
            self.assertEqual(result["decision_certificate"]["predicted_class"], result["predicted_class"])
            self.assertEqual(result["decision_policy_sha256"], policy["sha256"])

    def test_threshold_tie_is_normal_and_next_binary64_margin_is_afib(self):
        policy = fixture_policy(0.125)
        self.assertEqual(decision.decide([0.0, 0.125], policy)["predicted_class"], "N")
        self.assertEqual(decision.decide([0.0, math.nextafter(0.125, math.inf)], policy)["predicted_class"], "AFIB")

    def test_each_logit_converted_before_subtraction(self):
        class SubtractionTrap(float):
            def __sub__(self, other):
                raise AssertionError("subtraction occurred before conversion")
        self.assertEqual(decision.logit_margin([SubtractionTrap(8), SubtractionTrap(8.25)]), 0.25)

    def test_invalid_logits_and_overflow_never_default_to_normal(self):
        for logits in (None, [], [1], [1, 2, 3], [[1], [2]], [True, 2],
                       [math.nan, 2], [1, math.inf], [-sys.float_info.max, sys.float_info.max]):
            with self.subTest(logits=logits), self.assertRaises(ValueError):
                decision.decide(logits, fixture_policy())


class ThresholdTests(unittest.TestCase):
    def test_candidates_cover_all_partitions_with_ties_and_extremes(self):
        margins = [-3.0, -3.0, 1.0, 1.0, 3.0]
        candidates = decision.threshold_candidates(margins)
        self.assertEqual(len(candidates), len(set(candidates)))
        self.assertIn(0.0, candidates)
        self.assertLess(candidates[0], -3)
        self.assertIn(3.0, candidates)
        self.assertEqual({tuple(value > cut for value in margins) for cut in candidates},
                         {(True, True, True, True, True), (False, False, True, True, True),
                          (False, False, False, False, True), (False, False, False, False, False)})

    def test_adjacent_binary64_subnormals_and_huge_margins_cover_partitions(self):
        for margins in ([1.0, math.nextafter(1, math.inf)], [0.0, math.ulp(0.0)],
                        [1.0e308, 1.5e308], [-1.5e308, -1e308], [-1e308, 1e308]):
            with self.subTest(margins=margins):
                cuts = decision.threshold_candidates(margins)
                self.assertTrue(all(math.isfinite(cut) for cut in cuts))
                self.assertEqual({sum(value <= cut for value in margins) for cut in cuts}, {0, 1, 2})

    def test_unrepresentable_finite_lower_cut_is_explicit_failure(self):
        with self.assertRaisesRegex(ValueError, "unrepresentable"):
            decision.threshold_candidates([-sys.float_info.max])

    def test_selection_uses_macro_then_specificity_then_distance_then_larger_delta(self):
        high_specificity = from_counts(99, 1, 5, 95)
        low_specificity = from_counts(95, 5, 1, 99)
        rows = [{"delta": 4.0, "metrics": high_specificity}, {"delta": 0.0, "metrics": low_specificity}]
        self.assertEqual(decision.select_threshold(rows)["delta"], 4)
        tied = [{"delta": value, "metrics": high_specificity} for value in (-0.2, 0.2, 0.5)]
        self.assertEqual(decision.select_threshold(tied)["delta"], 0.2)
        tied.append({"delta": 0.0, "metrics": high_specificity})
        self.assertEqual(decision.select_threshold(tied)["delta"], 0)
        tied.append({"delta": 20.0, "metrics": from_counts(100, 0, 0, 100)})
        self.assertEqual(decision.select_threshold(tied)["delta"], 20)

    def test_fixed_goals_exact_boundary_counts(self):
        self.assertTrue(decision.meets_goals(from_counts(969, 50, 27, 108)))
        self.assertFalse(decision.meets_goals(from_counts(969, 50, 28, 107)))
        self.assertFalse(decision.meets_goals(from_counts(968, 51, 27, 108)))

    def test_full_sweep_preserves_unavailable_and_does_not_force_winner(self):
        labels = [0, 0, 1, 1]
        result = decision.sweep_thresholds(labels, [[0, -1], None, [0, 1], None])
        self.assertIsNone(result["selected"])
        self.assertGreater(result["candidate_count"], 1)
        for row in result["rows"]:
            self.assertEqual(row["metrics"]["matrix"][0][2], 1)
            self.assertEqual(row["metrics"]["matrix"][1][2], 1)
            self.assertEqual(row["metrics"]["total"], 4)
            self.assertEqual(row["metrics"]["coverage"], 0.5)

    def test_sweep_perfect_separation_and_all_unavailable(self):
        perfect = decision.sweep_thresholds([0, 0, 1, 1], [[0, -2], [0, -1], [0, 1], [0, 2]])
        self.assertEqual(perfect["selected"]["delta"], 0)
        self.assertEqual(perfect["selected"]["metrics"]["macro_f1"], 1)
        missing = decision.sweep_thresholds([0, 1], [None, None])
        self.assertIsNone(missing["selected"])
        self.assertEqual(missing["rows"][0]["metrics"]["matrix"], [[0, 0, 1], [0, 0, 1]])


class MetricsTests(unittest.TestCase):
    def test_operational_abstention_penalties_and_named_specificity(self):
        metrics = from_counts(8, 1, 2, 6, 1, 2)
        self.assertEqual(metrics["matrix"], [[8, 1, 1], [2, 6, 2]])
        self.assertEqual(metrics["recall_afib"], 0.6)
        self.assertEqual(metrics["specificity_operational"], 0.8)
        self.assertAlmostEqual(metrics["specificity_binary_available"], 8 / 9)
        self.assertEqual(metrics["f1_n"], 16 / 20)
        self.assertEqual(metrics["f1_afib"], 12 / 17)
        self.assertEqual(metrics["precision_afib"], 6 / 7)

    def test_undefined_binary_specificity_is_explicit(self):
        metrics = decision.operational_metrics([0, 1], [None, 1])
        self.assertFalse(metrics["specificity_binary_available_defined"])
        self.assertEqual(metrics["specificity_operational"], 0)
        self.assertFalse(decision.meets_goals(metrics))

    def test_invalid_labels_or_population_rejected(self):
        for labels, predictions in (([], []), ([0], []), ([2], [0]), ([True], [1]), ([0], ["N"])):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                decision.operational_metrics(labels, predictions)

    def test_ap_ties_stepwise_definition_and_unavailable_denominator(self):
        summary = decision.precision_recall_summary([1, 0, 1, 1], [2.0, 1.0, 1.0, None])
        # AP_available = (1*1 + 1*(2/3))/2, not trapezoidal integration.
        self.assertAlmostEqual(summary["average_precision_available"], 5 / 6)
        self.assertAlmostEqual(summary["average_precision_operational"], 5 / 9)
        self.assertEqual(len(summary["curve"]), 2)
        self.assertEqual(summary["coverage"], 0.75)
        self.assertEqual(summary["curve"][-1]["recall_operational"], 2 / 3)

    def test_ap_all_absent_and_no_positive_are_explicit(self):
        absent = decision.precision_recall_summary([0, 1], [None, None])
        self.assertFalse(absent["average_precision_available_defined"])
        self.assertTrue(absent["average_precision_operational_defined"])
        self.assertEqual(absent["average_precision_operational"], 0)
        self.assertFalse(decision.precision_recall_summary([0], [1])["average_precision_operational_defined"])

    def test_three_seed_summary_requires_complete_recipe(self):
        metrics = from_counts(100, 0, 0, 100)
        result = decision.stability_summary({42: metrics, 43: metrics, 44: metrics})
        self.assertEqual(result["metrics"]["macro_f1"]["std_sample"], 0)
        varying = {seed: {**metrics, "macro_f1": value}
                   for seed, value in ((42, 0.7), (43, 0.8), (44, 0.9))}
        summary = decision.stability_summary(varying)
        self.assertAlmostEqual(summary["metrics"]["macro_f1"]["std_sample"], 0.1)
        self.assertAlmostEqual(summary["metrics"]["macro_f1"]["mean"], 0.8)
        for runs in ({42: metrics, 43: metrics}, {42: metrics, 43: metrics, 44: None}):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                decision.stability_summary(runs)


class TemporalGuardTests(unittest.TestCase):
    def test_native_and_observed_nonzero_origins_valid(self):
        self.assertEqual(preparation.validate_window_policy(policy_window(native=True))["ticks_per_second"], 360)
        result = preparation.validate_window_policy(policy_window(origin=137, start=10137))
        self.assertEqual(result["grid_origin_tick"], 137)
        self.assertFalse(result["scientific_preparation_changed"])

    def test_rehashed_semantic_mismatch_is_not_authorized_by_valid_digest(self):
        for field, value in (("ticks_per_second", 360), ("grid_origin_tick", 1),
                             ("duration_ticks", 9999), ("stride_ticks", 5000),
                             ("first_decision_tick", 10001), ("clock_id", "other"),
                             ("signal_epoch_id", "other"), ("context_after_ticks", 1)):
            window = policy_window()
            window["window_policy"][field] = value
            rehash(window)
            with self.subTest(field=field), self.assertRaises(preparation.WindowPolicyError):
                preparation.validate_window_policy(window)

    def test_tampered_hash_or_reference_rejected(self):
        for field in ("sha256", "ref"):
            window = policy_window()
            window["window_policy"][field] = "changed"
            with self.assertRaisesRegex(preparation.WindowPolicyError, "integrity"):
                preparation.validate_window_policy(window)

    def test_nonfinite_clock_bool_metadata_or_reanchored_start_rejected(self):
        window = policy_window()
        for field, value in (("ticks_per_second", math.nan), ("grid_origin_tick", True)):
            changed = deepcopy(window)
            changed["window_policy"][field] = value
            with self.assertRaises(preparation.WindowPolicyError):
                preparation.validate_window_policy(changed)
        changed = deepcopy(window)
        changed.update(start_tick=1, end_tick=10001, decision_time=10001)
        with self.assertRaisesRegex(preparation.WindowPolicyError, "grid_mismatch"):
            preparation.validate_window_policy(changed)

    def test_invalid_policy_rejected_before_loading_preparation(self):
        with patch.dict(sys.modules, {"own_preparation": None}):
            with self.assertRaisesRegex(preparation.WindowPolicyError, "missing"):
                preparation.prepare_window({})

    def test_valid_wrapper_tensor_and_metadata_identical_to_v1(self):
        # The only scientific-array import in this file; small artificial arrays.
        import numpy as np
        import own_preparation as v1
        for native, origin in ((True, 0), (False, 137)):
            window = policy_window(origin=origin, native=native)
            ticks = np.arange(3600) if native else origin + np.arange(0, 10000, 5)
            values = np.sin(np.arange(len(ticks)) / 13) if native else 510 + 40 * np.sin(ticks / 83)
            window.update(identity={"source_id": "fixture"}, source_ref="fixture",
                          channel_ref="fixture/channel", channel={"name": "MLII" if native else "A0",
                          "unit": "mV" if native else "ADC_count", "lead": "MLII" if native else "unknown"},
                          availability="ready", continuity_events=[],
                          samples={"values": values.tolist(), "time_ticks": ticks.tolist(),
                                   "source_indices": np.arange(len(ticks)).tolist()})
            window["timebase"].update(uniform_period_ticks=1 if native else None,
                                     timestamp_origin="uniform_source_reconstructed" if native else "source_observed")
            before = deepcopy(window)
            expected, actual = v1.prepare_window(window), preparation.prepare_window(window)
            np.testing.assert_array_equal(expected.tensor, actual.tensor)
            self.assertEqual(expected.metadata, actual.metadata)
            self.assertEqual(expected.tensor_sha256, actual.tensor_sha256)
            self.assertEqual(window, before)


if __name__ == "__main__":
    unittest.main()
