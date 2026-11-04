"""Artificial E4-A2 fixtures only: no raw files, checkpoints or forwards."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import e4_evaluation as original
from rhythm import e4a2_evaluation as extension


def selection(start=0, end=40, record="fixture", group="person", split="validation"):
    return {"record_id": record, "group_id": group, "split": split,
            "start_tick": round(start * 360), "end_tick": round(end * 360), "ticks_per_second": 360}


def prediction(end, label="N", duration=.1, status="COMPLETED", record="fixture",
               group="person", split="validation"):
    return {"record_id": record, "group_id": group, "split": split,
            "start_tick": round((end - 10) * 360), "end_tick": round(end * 360),
            "required_frontier_tick": round(end * 360), "observed_frontier_tick": round(end * 360),
            "ticks_per_second": 360, "status": status, "predicted_class": label,
            "score": .9 if label == "AFIB" else .1 if label == "N" else None,
            "timing": {"total_seconds": duration, "preparation_seconds": duration * .1,
                       "member_inference_seconds": [duration * .3] * 3}}


def annotation(start, end, label, **extra):
    return {"start_tick": round(start * 360), "end_tick": round(end * 360), "label": label, **extra}


def event(available, end, label):
    return {"availability_seconds_simulated": available, "start_tick": round((end - 10) * 360),
            "end_tick": round(end * 360), "prediction": label, "cause": "DELIVERED"}


def descriptions(chosen, annotations, events, stride=10):
    annotations = original._annotation_rows(annotations)
    episodes = original.episode_metrics(chosen, annotations, events, stride)
    temporal = original.temporal_metrics(chosen, annotations, events, stride)
    return extension.describe_episodes(episodes, temporal, events)


class GridTests(unittest.TestCase):
    def test_seven_and_eight_are_start_aligned(self):
        self.assertEqual(extension.planned_windows(selection(end=32), 7),
                         [(0, 3600), (2520, 6120), (5040, 8640), (7560, 11160)])
        self.assertEqual(extension.planned_windows(selection(end=32), 8),
                         [(0, 3600), (2880, 6480), (5760, 9360)])

    def test_crop_does_not_reset_original_phase(self):
        self.assertEqual(extension.planned_windows(selection(start=3.25, end=30), 7),
                         [(2520, 6120), (5040, 8640)])
        self.assertEqual(extension.planned_windows(selection(start=3.25, end=30), 8),
                         [(2880, 6480), (5760, 9360)])

    def test_original_grids_match_exactly(self):
        for start, end in ((0, 40), (.5, 41.5), (9.25, 38.4), (1000.7, 1027.2)):
            for stride in (10, 2, 1):
                self.assertEqual(extension.planned_windows(selection(start, end), stride),
                                 original.planned_windows(selection(start, end), stride))

    def test_all_policies_are_subsets_of_dense_supports(self):
        chosen = selection(start=.7, end=53.8)
        dense = set(extension.planned_windows(chosen, 1))
        for stride in extension.STRIDES:
            self.assertLessEqual(set(extension.planned_windows(chosen, stride)), dense)

    def test_terminal_incomplete_support_is_not_padded(self):
        self.assertEqual(extension.planned_windows(selection(end=9.99), 1), [])
        self.assertEqual(extension.planned_windows(selection(end=24), 7)[-1], (5040, 8640))
        self.assertEqual(len(extension.planned_windows(selection(end=23.99), 7)), 2)

    def test_unfrozen_phase_and_bad_stride_are_refused(self):
        for stride, phase in ((7, 1), (7, True), (7, 0.0), (7.0, 0), (True, 0), (3, 0)):
            with self.subTest(stride=stride, phase=phase), self.assertRaises(ValueError):
                extension.planned_windows(selection(), stride, phase)


class FrontierAndQueueTests(unittest.TestCase):
    def test_both_frontier_fields_are_mandatory(self):
        for field in ("required_frontier_tick", "observed_frontier_tick"):
            row = prediction(10)
            del row[field]
            row["causalfrontier_tick"] = 3600
            with self.assertRaisesRegex(ValueError, "explicit required/observed"):
                extension.simulate_queue([row], 7)

    def test_native_equal_and_explicit_non_native_later_frontier(self):
        row = prediction(10, duration=.5)
        row["observed_frontier_tick"] = 3960
        with self.assertRaisesRegex(ValueError, "Native E4-A"):
            extension.simulate_queue([row], 7)
        queue = extension.simulate_queue([row], 7, require_native_equal=False)
        self.assertEqual(queue["jobs"][0]["availability_seconds_simulated"], 11.5)
        self.assertIsNone(original.state_at(queue["events"], 11.49, 7))

    def test_future_and_contradictory_frontiers_refused(self):
        for required, observed in ((3599, 3600), (3600, 3599), (3601, 3600), (3600.0, 3600)):
            row = prediction(10)
            row.update(required_frontier_tick=required, observed_frontier_tick=observed)
            with self.subTest(required=required, observed=observed), self.assertRaises(ValueError):
                extension.simulate_queue([row], 8, require_native_equal=False)

    def test_unavailable_clears_state_without_becoming_normal(self):
        rows = [prediction(10, "AFIB"), prediction(17, None, status="UNAVAILABLE")]
        queue = extension.simulate_queue(rows, 7)
        self.assertEqual(original.state_at(queue["events"], 17, 7), "AFIB")
        self.assertIsNone(original.state_at(queue["events"], 17.2, 7))
        self.assertEqual(queue["jobs"][1]["status"], "UNAVAILABLE")

    def test_missing_is_unmeasured_opportunity_not_fabricated_inference(self):
        rows = [prediction(10, "AFIB"), {"record_id": "fixture", "start_tick": 2520,
                "end_tick": 6120, "ticks_per_second": 360, "status": "MISSING", "predicted_class": None}]
        queue = extension.simulate_queue(rows, 7)
        self.assertIsNone(queue["jobs"][1]["service_seconds_measured_offline"])
        self.assertEqual(queue["jobs"][1]["service_seconds_reused_for_simulation"], 0)
        self.assertIsNone(original.state_at(queue["events"], 17, 7))
        rows[-1]["timing"] = {"total_seconds": .1}
        with self.assertRaisesRegex(ValueError, "fabricated timing"):
            extension.simulate_queue(rows, 7)

    def test_deadline_begins_at_dispatch_and_terminal_rejects_late_output(self):
        queue = extension.simulate_queue([prediction(10 + index, duration=2) for index in range(8)], 1)
        self.assertIsNone(queue["terminal"])
        self.assertEqual(queue["jobs"][-1]["wait_seconds_simulated"], 7)
        queue = extension.simulate_queue([prediction(10, "AFIB", duration=12), prediction(17), prediction(30)], 7)
        self.assertEqual(queue["terminal"], {"reason": "CLIENT_TIMEOUT", "at_seconds_simulated": 18})
        self.assertEqual([row["status"] for row in queue["jobs"]],
                         ["CLIENT_TIMEOUT", "CANCELLED", "SESSION_TERMINATED"])
        self.assertTrue(queue["ignored_late_outputs"][0]["ignored"])

    def test_queue_drop_rpc_stop_and_worker_loss_remain_explicit(self):
        queue = extension.simulate_queue([prediction(10 + i / 10, duration=7) for i in range(12)], 1)
        self.assertEqual(queue["max_waiting"], 8)
        self.assertEqual(queue["status_counts"]["DROPPED_QUEUE_FULL"], 3)
        queue = extension.simulate_queue([prediction(10, duration=40)], 8, client_timeout=50)
        self.assertEqual(queue["terminal"]["reason"], "RPC_TIMEOUT")
        for argument, reason in (("stop_at_seconds", "STOP"), ("worker_loss_at_seconds", "WORKER_LOSS")):
            queue = extension.simulate_queue([prediction(10, "AFIB", 2)], 8, **{argument: 11})
            self.assertEqual(queue["terminal"]["reason"], reason)
            self.assertFalse(any(row["prediction"] == "AFIB" for row in queue["events"]))

    def test_negative_nonfinite_or_missing_timing_refused(self):
        for duration in (-1, float("nan"), float("inf")):
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                extension.simulate_queue([prediction(10, duration=duration)], 5)
        row = prediction(10)
        del row["timing"]
        with self.assertRaisesRegex(ValueError, "service duration"):
            extension.simulate_queue([row], 5)


class EpisodeDescriptionTests(unittest.TestCase):
    def test_continuing_prior_positive_is_not_missed_coverage_or_zero_delay(self):
        anns = [annotation(0, 15, "N"), annotation(15, 30, "AFIB"), annotation(30, 40, "N")]
        row = descriptions(selection(), anns, [event(10.1, 10, "AFIB"), event(20.1, 20, "AFIB")])[0]
        self.assertTrue(row["preexisting_positive"])
        self.assertTrue(row["any_valid_afib_response"])
        self.assertFalse(row["historical_new_activation"])
        self.assertFalse(row["without_prior_positive_observed_onset_cohort"])
        self.assertAlmostEqual(row["first_valid_afib_delay_seconds_simulated"], 5.1)
        self.assertIsNone(row["delay_no_prior_positive_seconds_simulated"])
        self.assertEqual(row["afib_temporal_coverage"], 1)

    def test_held_prior_state_and_response_presence_are_distinct(self):
        anns = [annotation(0, 15, "N"), annotation(15, 18, "AFIB"), annotation(18, 40, "N")]
        row = descriptions(selection(), anns, [event(10.1, 10, "AFIB")])[0]
        self.assertTrue(row["preexisting_positive"])
        self.assertFalse(row["any_valid_afib_response"])
        self.assertEqual(row["afib_temporal_coverage"], 1)
        self.assertIsNone(row["first_valid_afib_delay_seconds_simulated"])

    def test_reactivation_and_first_response_remain_different(self):
        anns = [annotation(0, 15, "N"), annotation(15, 35, "AFIB"), annotation(35, 40, "N")]
        events = [event(10.1, 10, "AFIB"), event(17.1, 17, "AFIB"),
                  event(20.1, 20, "N"), event(24.1, 24, "AFIB")]
        row = descriptions(selection(), anns, events, stride=7)[0]
        self.assertTrue(row["historical_new_activation"])
        self.assertTrue(row["preexisting_positive"])
        self.assertAlmostEqual(row["first_valid_afib_delay_seconds_simulated"], 2.1)
        self.assertAlmostEqual(row["historical_new_activation_delay_seconds_simulated"], 9.1)

    def test_common_cohort_inputs_include_misses_without_finite_penalty(self):
        anns = [annotation(0, 15, "N"), annotation(15, 18, "AFIB"), annotation(18, 40, "N")]
        row = descriptions(selection(), anns, [event(10.1, 10, "N"), event(20.1, 20, "AFIB")])[0]
        self.assertTrue(row["without_prior_positive_observed_onset_cohort"])
        self.assertFalse(row["any_valid_afib_response"])
        self.assertIsNone(row["delay_no_prior_positive_seconds_simulated"])
        self.assertEqual(row["duration_observed_seconds"], 3)
        self.assertEqual(row["n_samples"], 3)
        summary = extension.descriptive_summary([row])
        self.assertEqual(summary["no_prior_positive_missed_count"], 1)
        self.assertEqual(summary["no_prior_positive_detected_count"], 0)

    def test_valid_response_must_overlap_and_be_available_inside_episode(self):
        anns = [annotation(0, 15, "N"), annotation(15, 18, "AFIB"), annotation(18, 40, "N")]
        events = [event(15, 15, "AFIB"), event(18, 18, "AFIB"), event(25, 25, "AFIB")]
        # First support ends at onset: no overlap. Second arrives exactly at end.
        row = descriptions(selection(), anns, events)[0]
        self.assertFalse(row["any_valid_afib_response"])

    def test_initial_unknown_and_censored_are_not_observed_onset_cohort(self):
        anns = [annotation(0, 5, None), annotation(5, 20, "(AFIB"), annotation(20, 22, "(NOD"),
                annotation(22, 50, "(AFIB")]
        rows = descriptions(selection(end=40), anns, [event(10.1, 10, "AFIB")])
        self.assertFalse(rows[0]["onset_observed"])
        self.assertFalse(rows[0]["without_prior_positive_observed_onset_cohort"])
        self.assertTrue(rows[1]["range_end_censored"])
        clipped = [annotation(10, 20, "AFIB", original_start_tick=0, original_end_tick=7200,
                              left_censored=True)]
        row = descriptions(selection(start=10, end=20), clipped, [event(20, 20, "AFIB")])[0]
        self.assertTrue(row["initial_present"])

    def test_subsecond_episode_with_no_grid_points_has_null_coverage(self):
        anns = [annotation(0, 15.2, "N"), annotation(15.2, 15.8, "AFIB"), annotation(15.8, 40, "N")]
        row = descriptions(selection(), anns, [event(10.1, 10, "N")])[0]
        self.assertEqual(row["sample_count"], 0)
        self.assertIsNone(row["afib_temporal_coverage"])
        self.assertEqual(extension.descriptive_summary([row])["zero_grid_sample_episodes"], 1)

    def test_future_mutation_cannot_change_finished_episode(self):
        anns = [annotation(0, 15, "N"), annotation(15, 25, "AFIB"), annotation(25, 50, "N")]
        early = [event(10.1, 10, "N"), event(17.1, 17, "AFIB")]
        a = descriptions(selection(end=50), anns, early + [event(30.1, 30, "N")], 7)
        b = descriptions(selection(end=50), anns, early + [event(30.1, 30, "AFIB")], 7)
        self.assertEqual(a, b)

    def test_state_runs_locate_negative_and_missing_sample_points(self):
        anns = [annotation(0, 15.2, "N"), annotation(15.2, 23.4, "AFIB"), annotation(23.4, 40, "N")]
        events = [event(10.1, 10, "N"), event(17.1, 17, "AFIB"),
                  event(20.1, 20, None), event(22.1, 22, "N")]
        row = descriptions(selection(), anns, events, 7)[0]
        self.assertEqual(row["first_sample_second"], 16)
        self.assertEqual(row["last_sample_second"], 23)
        self.assertEqual(row["contiguous_state_runs"], [
            {"start_second": 16, "end_second_exclusive": 18, "sample_count": 2, "state": "N"},
            {"start_second": 18, "end_second_exclusive": 21, "sample_count": 3, "state": "AFIB"},
            {"start_second": 21, "end_second_exclusive": 23, "sample_count": 2, "state": None},
            {"start_second": 23, "end_second_exclusive": 24, "sample_count": 1, "state": "N"},
        ])
        self.assertEqual(sum(run["sample_count"] for run in row["contiguous_state_runs"]), row["sample_count"])
        self.assertIn("not an exact temporal integration", row["state_runs_basis"])


class EvaluationTests(unittest.TestCase):
    def fixture(self):
        chosen = selection(end=55)
        anns = {"fixture": [annotation(0, 15, "(N"), annotation(15, 35, "(AFIB"),
                            annotation(35, 40, "(NOD"), annotation(40, 45, "(AFL"),
                            annotation(45, 50, None), annotation(50, 55, "(N")]}
        rows = [prediction(end, "AFIB" if 18 <= end <= 35 else "N", duration=.1 + end / 10000)
                for end in range(10, 56)]
        rows[11].update(status="UNAVAILABLE", predicted_class=None, score=None)
        return chosen, anns, rows

    def test_exact_historical_parity_including_failures_and_other_labels(self):
        chosen, anns, rows = self.fixture()
        before = copy.deepcopy((chosen, anns, rows))
        historic = original.evaluate([chosen], anns, rows)
        result = extension.evaluate([chosen], anns, rows)
        parity = extension.assert_historical_parity(result, historic)
        self.assertEqual(parity["status"], "PASS")
        self.assertGreater(parity["checked_scalar_values"], 100)
        self.assertEqual(result["model_forwards"], 0)
        self.assertEqual(tuple(result["by_split"]["validation"]["policies"]), ("10", "8", "7", "5", "2", "1"))
        self.assertEqual((chosen, anns, rows), before)

    def test_parity_rejects_metric_change(self):
        chosen, anns, rows = self.fixture()
        historic = original.evaluate([chosen], anns, rows)
        result = extension.evaluate([chosen], anns, rows)
        result["by_split"]["validation"]["policies"]["10"]["windows"]["confusion"][0][0] += 1
        with self.assertRaisesRegex(ValueError, "Parity exact value"):
            extension.assert_historical_parity(result, historic)

    def test_parity_detects_record_and_queue_changes_despite_unchanged_aggregates(self):
        chosen, anns, rows = self.fixture()
        historic = original.evaluate([chosen], anns, rows)
        result = extension.evaluate([chosen], anns, rows)
        mutations = [
            lambda record: record["window_rows"][0].update(start_tick=1),
            lambda record: record["window_rows"][0]["reference"].update(label="AFIB"),
            lambda record: record["selection"].update(start_tick=1),
            lambda record: record["temporal"]["samples"][0].update(prediction="AFIB"),
            lambda record: record["queue"]["events"][0].update(prediction="AFIB"),
            lambda record: record["queue"]["jobs"][0].update(status="UNAVAILABLE"),
            lambda record: record["queue"]["jobs"][0].update(wait_seconds_simulated=.01),
            lambda record: record["queue"].update(max_waiting=1),
        ]
        for mutate in mutations:
            changed = copy.deepcopy(result)
            mutate(changed["by_split"]["validation"]["policies"]["10"]["records"][0])
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                extension.assert_historical_parity(changed, historic)

    def test_parity_preserves_integer_and_boolean_types(self):
        chosen, anns, rows = self.fixture()
        historic = original.evaluate([chosen], anns, rows)
        result = extension.evaluate([chosen], anns, rows)
        for mutate in (
                lambda record: record["queue"].update(max_waiting=False),
                lambda record: record["queue"].update(max_active=1.0),
                lambda record: record["episode_rows"][0].update(onset_observed=1)):
            changed = copy.deepcopy(result)
            mutate(changed["by_split"]["validation"]["policies"]["10"]["records"][0])
            with self.subTest(mutation=mutate), self.assertRaisesRegex(ValueError, "Parity exact value"):
                extension.assert_historical_parity(changed, historic)

    def test_missing_and_technical_failure_stay_separate_from_confusion(self):
        chosen = selection(end=24)
        anns = {"fixture": [annotation(0, 24, "AFIB")]}
        rows = [prediction(10, "AFIB"), prediction(24, None, status="UNAVAILABLE")]
        policy = extension.evaluate([chosen], anns, rows, strides=(7,))["by_split"]["validation"]["policies"]["7"]
        self.assertEqual(policy["windows"]["status_counts"], {"COMPLETED": 1, "MISSING": 1, "UNAVAILABLE": 1})
        self.assertEqual(policy["windows"]["confusion"], [[0, 0], [0, 1]])
        self.assertEqual(policy["windows"]["unavailable"], 2)
        self.assertEqual(policy["runtime"]["service_seconds_measured"]["n"], 2)
        self.assertGreater(policy["temporal"]["afib_unavailable_samples"], 0)
        self.assertEqual(policy["temporal"]["afib_negative_samples"], 0)

    def test_duplicate_and_technical_repeat_refused(self):
        row = prediction(10)
        for rows in ([row, dict(row)], [{**row, "repeat": True}]):
            with self.assertRaises(ValueError):
                extension.evaluate([selection()], {}, rows)
        with self.assertRaisesRegex(ValueError, "MISSING is generated"):
            extension.evaluate([selection()], {}, [{**row, "status": "MISSING"}])

    def test_identity_channel_epoch_and_clock_cannot_silently_change(self):
        for field in ("group_id", "split", "channel", "source_ref", "signal_epoch_id", "clock_id", "epoch", "source_id"):
            chosen = selection()
            row = prediction(10)
            if field == "split":
                row[field] = "train"
            elif field == "group_id":
                row[field] = "other"
            else:
                chosen[field], row[field] = "expected", "other"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "identity mismatch"):
                extension.evaluate([chosen], {}, [row])

    def test_reserved_device_duplicate_selection_and_duplicate_policy_refused(self):
        for split in ("test", "device", "excluded"):
            with self.assertRaises(ValueError):
                extension.evaluate([selection(split=split)], {}, [])
        with self.assertRaises(ValueError):
            extension.evaluate([selection(), selection()], {}, [])
        with self.assertRaises(ValueError):
            extension.evaluate([selection()], {}, [], strides=(7, 7))

    def test_terminal_tail_and_warmup_remain_unavailable(self):
        chosen = selection(end=29.5)
        rows = [prediction(10), prediction(17), prediction(24)]
        record = extension.evaluate([chosen], {"fixture": [annotation(0, 30, "N")]}, rows,
                                    strides=(7,))["by_split"]["validation"]["policies"]["7"]["records"][0]
        self.assertEqual(record["last_full_end_tick"], 24 * 360)
        self.assertEqual(record["terminal_tail_seconds"], 5.5)
        self.assertTrue(all(row["prediction"] is None for row in record["temporal"]["samples"][:11]))

    def test_train_separate_and_shared_participant_counted_once(self):
        selections = [selection(end=20, record=record, group=group, split=split)
                      for record, group, split in (("201", "201-202", "train"),
                                                    ("202", "201-202", "train"),
                                                    ("fixture", "validation-group", "validation"))]
        anns = {row["record_id"]: [annotation(0, 20, "N")] for row in selections}
        rows = [prediction(end, record=row["record_id"], group=row["group_id"], split=row["split"])
                for row in selections for end in range(10, 21)]
        result = extension.evaluate(selections, anns, rows)
        train = result["by_split"]["train"]
        self.assertEqual(train["policies"]["7"]["record_count"], 2)
        self.assertEqual(train["policies"]["7"]["group_count"], 1)
        self.assertEqual(train["comparisons"]["1"]["decision"], "diagnostic_only_no_policy_selection")
        self.assertEqual(result["by_split"]["validation"]["policies"]["7"]["record_count"], 1)


if __name__ == "__main__":
    unittest.main()
