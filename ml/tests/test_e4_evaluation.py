"""Artificial-only E4 scoring and scheduler fixtures; no signals or forwards."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "rhythm"))
from e4_evaluation import (compare_policies, distribution, episode_metrics, evaluate,
                           planned_windows, simulate_queue, state_at, temporal_metrics,
                           window_reference)


def selection(start=0, end=40, split="validation", record="fixture", group="person"):
    return {"record_id": record, "group_id": group, "split": split,
            "start_tick": round(start * 360), "end_tick": round(end * 360), "ticks_per_second": 360}


def prediction(end, label="N", duration=.1, status="COMPLETED", frontier=None, record="fixture"):
    return {"record_id": record, "group_id": "person", "split": "validation",
            "start_tick": round((end - 10) * 360), "end_tick": round(end * 360),
            "ticks_per_second": 360, "status": status, "predicted_class": label,
            "score": .9 if label == "AFIB" else .1,
            "causalfrontier_tick": round((end if frontier is None else frontier) * 360),
            "timing": {"total_seconds": duration, "preparation_seconds": duration * .1,
                       "member_inference_seconds": [duration * .3] * 3}}


def annotation(start, end, label):
    return {"start_tick": round(start * 360), "end_tick": round(end * 360), "label": label}


def event(available, end, label, cause="DELIVERED"):
    return {"availability_seconds_simulated": available, "start_tick": round((end - 10) * 360),
            "end_tick": round(end * 360), "prediction": label, "cause": cause}


class GridTests(unittest.TestCase):
    def test_full_zero_grid_and_end_exclusive(self):
        chosen = selection(end=40.5)
        self.assertEqual(len(planned_windows(chosen, 10)), 4)
        self.assertEqual(len(planned_windows(chosen, 2)), 16)
        self.assertEqual(len(planned_windows(chosen, 1)), 31)
        self.assertEqual(planned_windows(chosen, 10)[-1], (10800, 14400))
        self.assertEqual(planned_windows(selection(end=9.9), 1), [])

    def test_nonaligned_start_does_not_move_grid(self):
        self.assertEqual(planned_windows(selection(start=.5, end=13), 1),
                         [(360, 3960), (720, 4320), (1080, 4680)])
        self.assertEqual(planned_windows(selection(start=.5, end=13), 2), [(720, 4320)])

    def test_two_and_ten_are_subsets_of_one(self):
        dense = set(planned_windows(selection(start=1.2, end=44.4), 1))
        for stride in (2, 10):
            self.assertLessEqual(set(planned_windows(selection(start=1.2, end=44.4), stride)), dense)

    def test_mixed_preserves_nod_afl_and_unknown(self):
        rows = [annotation(0, 2, "N"), annotation(2, 4, "NOD"), annotation(5, 6, "AFL")]
        reference = window_reference(0, 3600, rows)
        self.assertEqual(reference["label"], "MIXED")
        self.assertEqual(reference["fractions_by_label"], {"N": .2, "NOD": .2, "AFL": .1, "UNKNOWN": .5})


class SchedulerTests(unittest.TestCase):
    def test_queue_wait_is_not_client_timeout_before_dispatch(self):
        result = simulate_queue([prediction(10 + index, duration=2) for index in range(8)], 1)
        self.assertIsNone(result["terminal"])
        self.assertEqual(result["status_counts"], {"DELIVERED": 8})
        self.assertEqual(result["jobs"][-1]["wait_seconds_simulated"], 7)
        self.assertEqual(result["jobs"][-1]["availability_seconds_simulated"], 26)

    def test_queue_capacity_eight_waiting_and_drops_are_visible(self):
        result = simulate_queue([prediction(10 + index / 10, duration=7) for index in range(12)], 1)
        self.assertEqual(result["max_waiting"], 8)
        self.assertEqual(result["status_counts"]["DROPPED_QUEUE_FULL"], 3)
        self.assertEqual(sum(row["cause"] == "DROPPED_QUEUE_FULL" for row in result["events"]), 3)

    def test_timeout_invalidates_session_queued_and_future_jobs(self):
        result = simulate_queue([prediction(10, duration=12), prediction(11), prediction(30)], 1)
        self.assertEqual(result["terminal"], {"at_seconds_simulated": 18, "reason": "CLIENT_TIMEOUT"})
        self.assertEqual([row["status"] for row in result["jobs"]], ["CLIENT_TIMEOUT", "CANCELLED", "SESSION_TERMINATED"])
        self.assertEqual(len(result["ignored_late_outputs"]), 1)
        self.assertIsNone(state_at(result["events"], 24, 1))

    def test_rpc_deadline_independently_exercised(self):
        result = simulate_queue([prediction(10, duration=40)], 1, client_timeout=50)
        self.assertEqual(result["terminal"]["reason"], "RPC_TIMEOUT")
        self.assertEqual(result["terminal"]["at_seconds_simulated"], 40)

    def test_stop_and_worker_loss_reject_late_outputs(self):
        for argument, expected in (("stop_at_seconds", "STOP"), ("worker_loss_at_seconds", "WORKER_LOSS")):
            result = simulate_queue([prediction(10, "AFIB", 2), prediction(11)], 1, **{argument: 11.5})
            self.assertEqual(result["terminal"]["reason"], expected)
            self.assertFalse(any(row["prediction"] == "AFIB" for row in result["events"]))
            self.assertTrue(result["ignored_late_outputs"][0]["ignored"])

    def test_frontier_and_measured_service_are_both_respected(self):
        result = simulate_queue([prediction(10, frontier=10.25, duration=.5)], 1)
        self.assertEqual(result["jobs"][0]["availability_seconds_simulated"], 10.75)
        with self.assertRaises(ValueError):
            simulate_queue([prediction(10, frontier=9.5)], 1)
        with self.assertRaises(ValueError):
            simulate_queue([prediction(10, duration=float("nan"))], 1)

    def test_failure_clears_previously_positive_state(self):
        result = simulate_queue([prediction(10, "AFIB"), prediction(11, status="UNAVAILABLE")], 1)
        self.assertEqual(state_at(result["events"], 10.5, 1), "AFIB")
        self.assertIsNone(state_at(result["events"], 11.5, 1))


class TemporalAndEpisodeTests(unittest.TestCase):
    def test_no_backdating_and_finite_expiry(self):
        events = [event(10.2, 10, "AFIB")]
        self.assertIsNone(state_at(events, 10, 1))
        self.assertEqual(state_at(events, 11, 1), "AFIB")
        self.assertIsNone(state_at(events, 19.2, 1))

    def test_common_denominator_and_grouped_false_runs(self):
        chosen = selection(end=30)
        rows = [annotation(0, 30, "N")]
        events = [event(10, 10, "AFIB"), event(11, 11, "AFIB"), event(13, 13, "N"), event(15, 15, "AFIB")]
        result = temporal_metrics(chosen, rows, events, 1)
        self.assertEqual(result["sample_count"], 30)
        self.assertEqual(result["n_samples"], 30)
        self.assertEqual(result["false_alert_runs_on_n"], 2)
        self.assertEqual(result["positive_on_n_samples"], 12)
        self.assertEqual(result["unavailable_samples"], 16)
        self.assertEqual(result["class_oscillations"], 2)

    def test_episode_detection_after_causal_availability_not_window_start(self):
        rows = [annotation(0, 15, "N"), annotation(15, 35, "AFIB"), annotation(35, 50, "N")]
        events = [event(10.1, 10, "N"), event(20.2, 20, "AFIB"), event(40.1, 40, "N")]
        result = episode_metrics(selection(end=50), rows, events, 10)[0]
        self.assertAlmostEqual(result["delay_seconds_simulated"], 5.2)
        self.assertEqual(result["nominal_window_delay_seconds"], 5)
        self.assertTrue(result["onset_observed"])
        self.assertAlmostEqual(result["recovery_delay_seconds_simulated"], 5.1)

    def test_preexisting_positive_is_not_zero_delay_or_new_detection(self):
        rows = [annotation(0, 15, "N"), annotation(15, 30, "AFIB"), annotation(30, 40, "N")]
        events = [event(10, 10, "AFIB"), event(20, 20, "AFIB"), event(30, 30, "AFIB")]
        result = episode_metrics(selection(), rows, events, 10)[0]
        self.assertTrue(result["preexisting_positive"])
        self.assertTrue(result["missed_new_detection"])
        self.assertIsNone(result["delay_seconds_simulated"])

    def test_missed_and_late_short_episode_retained(self):
        rows = [annotation(0, 15, "N"), annotation(15, 18, "AFIB"), annotation(18, 40, "N")]
        events = [event(10, 10, "N"), event(20.1, 20, "AFIB")]
        result = episode_metrics(selection(), rows, events, 10)[0]
        self.assertTrue(result["late_new_detection"])
        self.assertTrue(result["missed_new_detection"])
        self.assertTrue(result["shorter_than_context"])
        self.assertIsNone(result["delay_seconds_simulated"])

    def test_initial_and_censored_nod_not_recovery(self):
        rows = [annotation(0, 20, "AFIB"), annotation(20, 22, "NOD"), annotation(22, 50, "AFIB")]
        result = episode_metrics(selection(start=5, end=40), rows, [event(15, 15, "AFIB")], 10)
        self.assertTrue(result[0]["initial_present"])
        self.assertFalse(result[0]["recovery_applicable"])
        self.assertEqual(result[0]["following_reference"], "NOD")
        self.assertTrue(result[1]["range_end_censored"])
        self.assertTrue(result[1]["onset_observed"])

    def test_continuing_normal_false_negative_is_not_new_recovery(self):
        rows = [annotation(0, 15, "N"), annotation(15, 25, "AFIB"), annotation(25, 40, "N")]
        events = [event(10, 10, "N"), event(20, 20, "N"), event(30, 30, "N")]
        result = episode_metrics(selection(), rows, events, 10)[0]
        self.assertTrue(result["recovery_preexisting_n"])
        self.assertIsNone(result["recovery_delay_seconds_simulated"])
        self.assertTrue(result["recovery_missed"])

    def test_final_output_can_be_late_but_temporal_state_stops_at_range_end(self):
        rows = [annotation(0, 15, "N"), annotation(15, 20, "AFIB")]
        events = [event(20.1, 20, "AFIB")]
        self.assertEqual(temporal_metrics(selection(end=20), rows, events, 10)["available_samples"], 0)
        episode = episode_metrics(selection(end=20), rows, events, 10)[0]
        self.assertTrue(episode["late_new_detection"])
        self.assertTrue(episode["range_end_censored"])


class EvaluationTests(unittest.TestCase):
    def test_native_mitbih_labels_and_clipped_episode_metadata(self):
        chosen = selection(start=10, end=50)
        reference = [dict(annotation(10, 50, "(AFIB"), original_start_tick=5 * 360,
                          original_end_tick=60 * 360, left_censored=True, right_censored=True)]
        result = evaluate([chosen], {"fixture": reference}, [prediction(second, "AFIB") for second in range(20, 51)])
        policy = result["by_split"]["validation"]["policies"]["10"]
        self.assertEqual(policy["windows"]["reference_support"], {"AFIB": 4})
        episode = policy["episode_rows"][0]
        self.assertEqual(episode["reference_start_tick"], 5 * 360)
        self.assertEqual(episode["reference_end_tick"], 60 * 360)
        self.assertTrue(episode["initial_present"])
        self.assertTrue(episode["range_end_censored"])
        self.assertFalse(episode["onset_observed"])

    def test_unknown_prefix_is_not_observed_onset(self):
        reference = [annotation(0, .04, None), annotation(.04, 40, "(AFIB")]
        result = evaluate([selection()], {"fixture": reference}, [prediction(10, "AFIB")])
        episode = result["by_split"]["validation"]["policies"]["10"]["episode_rows"][0]
        self.assertFalse(episode["onset_observed"])
        self.assertEqual(episode["preceding_reference"], "UNKNOWN")

    def test_comparison_exposes_gained_lost_and_matched_episodes(self):
        def policy(delays):
            return {"episode_rows": [{"episode_id": key, "onset_observed": True,
                                       "delay_seconds_simulated": value} for key, value in delays.items()],
                    "temporal": {"n_samples": 100, "available_samples": 100,
                                 "false_alert_runs_on_n": 0, "positive_on_n_samples": 0},
                    "windows": {"effective_eligible_coverage": 1},
                    "episodes": {"missed_new": sum(value is None for value in delays.values())},
                    "runtime": {"queue_max_waiting_simulated": 0, "simulated_terminal_sessions": 0,
                                "simulated_job_status_counts": {}}}
        result = compare_policies(policy({"a": 12, "b": None, "c": 7}),
                                  policy({"a": 5, "b": 8, "c": None}))
        self.assertEqual(result["gained_episode_ids"], ["b"])
        self.assertEqual(result["lost_episode_ids"], ["c"])
        self.assertEqual(result["matched_onset_episodes"][0]["reduction_seconds"], 7)
        self.assertEqual(result["decision"], "keep_10s_reference")

    def test_mixed_windows_excluded_from_binary_but_retained(self):
        rows = [annotation(0, 15, "N"), annotation(15, 35, "AFIB"), annotation(35, 40, "NOD")]
        predictions = [prediction(second, "AFIB" if second >= 20 else "N") for second in range(10, 41)]
        result = evaluate([selection()], {"fixture": rows}, predictions)
        policy = result["by_split"]["validation"]["policies"]["10"]
        self.assertEqual(policy["windows"]["confusion"], [[1, 0], [0, 1]])
        self.assertEqual(policy["windows"]["reference_support"]["MIXED"], 2)
        self.assertEqual(policy["windows"]["macro_f1"], 1)
        self.assertEqual(policy["temporal"]["sample_count"], 40)
        for other in ("1", "2"):
            self.assertEqual(result["by_split"]["validation"]["policies"][other]["temporal"]["sample_count"], 40)

    def test_missing_prediction_is_unavailable_not_normal(self):
        result = evaluate([selection(end=20)], {"fixture": [annotation(0, 20, "AFIB")]}, [])
        policy = result["by_split"]["validation"]["policies"]["10"]
        self.assertEqual(policy["windows"]["unavailable"], 2)
        self.assertEqual(policy["windows"]["confusion"], [[0, 0], [0, 0]])
        self.assertEqual(policy["temporal"]["afib_unavailable_samples"], 20)
        self.assertEqual(policy["temporal"]["afib_negative_samples"], 0)

    def test_train_diagnostics_cannot_select_policy(self):
        rows = [prediction(second) for second in range(10, 41)]
        for row in rows:
            row["split"] = "train"
        result = evaluate([selection(split="train")], {"fixture": [annotation(0, 40, "N")]}, rows)
        self.assertEqual(result["by_split"]["train"]["comparisons"]["1"]["decision"], "diagnostic_only_no_policy_selection")

    def test_duplicate_or_wrong_source_metadata_rejected(self):
        for field, changed in (("split", "train"), ("group_id", "wrong"), ("ticks_per_second", 1000)):
            row = prediction(10)
            row[field] = changed
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluate([selection()], {}, [row])
        with self.assertRaises(ValueError):
            evaluate([selection()], {}, [prediction(10), prediction(10)])
        with self.assertRaises(ValueError):
            evaluate([selection(split="test")], {}, [])

    def test_future_outputs_do_not_change_earlier_temporal_state(self):
        rows = [annotation(0, 40, "N")]
        baseline = [event(10.1, 10, "N"), event(20.1, 20, "N")]
        mutated = copy.deepcopy(baseline)
        mutated[1]["prediction"] = "AFIB"
        first = temporal_metrics(selection(), rows, baseline, 10)["samples"]
        second = temporal_metrics(selection(), rows, mutated, 10)["samples"]
        self.assertEqual([row for row in first if row["second"] <= 20], [row for row in second if row["second"] <= 20])

    def test_quantile_zero_and_singleton(self):
        self.assertIsNone(distribution([])["p50"])
        self.assertEqual(distribution([2])["p95"], 2)
        self.assertEqual(distribution([0, 10])["p95"], 9.5)


if __name__ == "__main__":
    unittest.main()
