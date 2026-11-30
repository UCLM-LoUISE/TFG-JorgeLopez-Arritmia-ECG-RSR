"""Technical fixtures only: no physical C/I measurements, hardware or private ECG."""
import copy
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest

import analyze_acquisition_diagnostics as analysis


def previous(attempt=1, epoch=0):
    return [epoch, attempt, 1, 1, 1000, 1100, 100, 10, 30, 40,
            True, True, 3, 0, 2, 3, 0, 0, 0, 0,
            10, None, 4000, 4000, 3000, 3000, 0, 0, 4000, 0, 10]


def diagnostics(attempt=2, epoch=0, report=None):
    return {"schema": "acq108/1", "publish_attempt_id": attempt,
            "attempt_epoch": epoch, "previous": previous(attempt - 1, epoch) if report is None else report,
            "acquisition": [6, 25, 5, 5, 0, 10, 10, 5],
            "services": [[1, 10, 10, 10] for _ in range(4)],
            "attempts": [attempt, (attempt - 1) & analysis.UINT32_MAX, 0, 0]}


def inputs(condition="CONTROL", dt=5, dropped=0, fifo_capacity=512):
    legacy = analysis._legacy93()
    messages, receipts = [], []
    for i in range(2):
        message = {key: 0 for key in legacy.DIAGNOSTICS}
        message.update(type="ecg_batch", device_id="technical-device",
                       session_id="technical-device-session", source="A0", lead="unknown",
                       protocol="mqtt_tls", acquisition_sampling_rate_hz=200,
                       publish_interval_ms=100, queue_capacity=fifo_capacity,
                       free_heap_bytes=4000, oldest_sample_age_ms=10,
                       dropped_samples=dropped if i else 0,
                       samples=[{"sample_index": i * 3 + j + (dropped if i else 0),
                                 "time_ms": (i * 3 + j) * dt, "value": 500 + j}
                                for j in range(3)])
        if condition == "INSTRUMENTED":
            message["acquisition_diagnostics"] = diagnostics(2 + i)
        receipt = {"raw_line_1based": i + 1, "received_at": "2026-10-12T12:00:00.000Z",
                   "topic": "ecg/technical/samples", "device_id": message["device_id"],
                   "device_session_id": message["session_id"],
                   "attempt_epoch": 0 if condition == "INSTRUMENTED" else None,
                   "publish_attempt_id": 2 + i if condition == "INSTRUMENTED" else None}
        messages.append(message)
        receipts.append(receipt)
    metadata = {
        "topic": "ecg/technical/samples", "condition": condition,
        "subject_id": "technical-subject",
        "session_id": "technical-backend-capture",
        "evidence_kind": "technical_fixture", "planned_duration_s": 180,
        "device_restart_before_run": True, "stable_reception_confirmed": True,
        "pre_capture_stabilization_s": 20, "mqtt_buffer_ready": True,
        "structural_anomalies": [],
        "capture": {"status": "finished", "duration_s_actual": 180,
                    "started_at_utc": "2026-10-12T12:00:00.000Z",
                    "finished_at_utc": "2026-10-12T12:03:00.000Z",
                    "total_lines_received": 2, "valid_messages": 6, "invalid_lines": 0},
        "device": {k: messages[0][k] for k in (
            "device_id", "source", "lead", "protocol",
            "acquisition_sampling_rate_hz", "publish_interval_ms")},
        "sample_range": {"first_sample_index": 0, "last_sample_index": 5 + dropped,
                         "first_time_ms": 0, "last_time_ms": 5 * dt},
        "build": {"source_identity": "c" * 64, "board": "d1_mini",
                  "cpu_hz": 160000000, "fifo_capacity": fifo_capacity, "batch_max": 32,
                  "nominal_hz": 200, "publish_interval_ms": 100,
                  "qos": 0, "tls": True, "functional_flags": [],
                  "diagnostics_enabled": condition == "INSTRUMENTED",
                  "artifact_sha256": ("b" if condition == "INSTRUMENTED" else "a") * 64},
        "conditions": {name: "technical fixture only" for name in analysis.CONDITION_FIELDS},
    }
    return messages, receipts, metadata


def csv_rows(messages, metadata):
    return [{**{k: message[k] for k in (
        "device_id", "source", "lead", "protocol",
        "acquisition_sampling_rate_hz", "publish_interval_ms")},
        **sample, "time_s": round(sample["time_ms"] / 1000, 3),
        "session_id": metadata["session_id"], "subject_id": metadata["subject_id"],
        "topic": metadata["topic"]}
        for message in messages for sample in message["samples"]]


def fixture_run(condition="CONTROL", dt=5, dropped=0):
    return analysis.analyze_run(*inputs(condition, dt, dropped))


def fixture_pairs(instrumented_dt=6, instrumented_dropped=0, fifo_capacity=512):
    result = []
    origin = datetime(2026, 10, 12, 12, tzinfo=timezone.utc)
    for i, run_id in enumerate(analysis.RUN_ORDER):
        condition = "CONTROL" if run_id.startswith("C") else "INSTRUMENTED"
        messages, receipts, metadata = inputs(
            condition, instrumented_dt if condition == "INSTRUMENTED" else 5,
            instrumented_dropped if condition == "INSTRUMENTED" else 0, fifo_capacity)
        metadata["run_id"] = run_id
        metadata["session_id"] = f"technical-backend-capture-{run_id}"
        start = origin + timedelta(seconds=i * 240)
        metadata["capture"]["started_at_utc"] = start.isoformat()
        metadata["capture"]["finished_at_utc"] = (start + timedelta(seconds=180)).isoformat()
        for receipt in receipts:
            receipt["received_at"] = start.isoformat()
        result.append(analysis.analyze_run(messages, receipts, metadata))
    return result


class AcquisitionDiagnosticsTest(unittest.TestCase):
    def test_historical_run_without_build_defaults_to_original_fifo_limit(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        del metadata["build"]
        self.assertTrue(analysis.analyze_run(messages, receipts, metadata)["valid"])
        messages[0]["queue_capacity"] = 4096
        self.assertIn("line_1:capacity_or_batch_changed",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])

    def test_compact_fifo_requires_matching_build_batches_and_declared_protocol(self):
        messages, receipts, metadata = inputs("INSTRUMENTED", fifo_capacity=4096)
        previous_attempt = messages[0]["acquisition_diagnostics"]["previous"]
        previous_attempt[15:17] = [600, 597]  # 3 muestras publicadas durante el intento.
        self.assertTrue(analysis.analyze_run(messages, receipts, metadata)["valid"])
        messages[1]["queue_capacity"] = 512
        self.assertIn("line_2:capacity_or_batch_changed",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])

        runs = fixture_pairs(fifo_capacity=4096)
        self.assertIsNone(analysis.compare_pairs(runs)["criteria_pass"])
        protocol = {"duration_s": 180, "duration_tolerance_s": 1.0,
                    "order": list(analysis.RUN_ORDER), "pairs": [list(p) for p in analysis.PAIRS],
                    "fifo_capacity": 4096}
        self.assertTrue(analysis.compare_pairs(runs, protocol)["criteria_pass"])

    def test_reuses_historical_lower_percentiles(self):
        self.assertEqual(analysis._legacy93().stats([1, 2, 3, 100])["p95"], 3)

    def test_control_temporal_conventions_and_input_immutability(self):
        data = inputs()
        before = copy.deepcopy(data)
        report = analysis.analyze_run(*data)
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual(report["temporal"]["received_rate_hz"], 5 * 1000 / 25)
        self.assertEqual(report["temporal"]["dt_ms"]["p95"], 5)
        self.assertEqual(data, before)

    def test_index_gap_is_not_nominal_lost_adc_count(self):
        report = fixture_run(dropped=2)
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual(report["temporal"]["missing_indices"], 2)
        self.assertIn("not all capture losses", report["discard_scope"])

    def test_instrumented_phase_distributions_and_tail_are_explicit(self):
        report = fixture_run("INSTRUMENTED")
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual(report["diagnostics"]["phase_us"]["serialization_us"]["p95"], 30)
        self.assertEqual(report["diagnostics"]["received_ids_without_completion_report"], [[0, 3]])
        self.assertEqual(report["diagnostics"]["completion_ids_not_received_in_capture"], [[0, 1]])

    def test_receipts_require_current_not_previous_attempt_identity(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        receipts[0]["publish_attempt_id"] = 1
        report = analysis.analyze_run(messages, receipts, metadata)
        self.assertFalse(report["valid"])
        self.assertIn("line_1:receipt_attempt_id_mismatch", report["issues"])

    def test_missing_receipts_and_malformed_messages_are_not_ignored(self):
        messages, receipts, metadata = inputs()
        messages[0] = None
        report = analysis.analyze_run(messages, receipts[1:], metadata)
        self.assertFalse(report["valid"])
        self.assertIn("receipt_count_disagrees_with_raw_lines", report["issues"])

    def test_backend_duration_evidence_must_agree(self):
        messages, receipts, metadata = inputs()
        metadata["capture"]["duration_s_actual"] = 179
        self.assertIn("backend_capture_duration_or_utc_evidence_incoherent",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])

    def test_signal_restart_or_rollover_is_not_silently_repaired(self):
        messages, receipts, metadata = inputs()
        messages[1]["samples"][0]["time_ms"] = 0
        report = analysis.analyze_run(messages, receipts, metadata)
        self.assertFalse(report["valid"])
        self.assertIn("signal_clock_or_index_requires_separate_epoch", report["issues"])

    def test_uint32_micros_and_discard_rollover(self):
        report = previous()
        report[4], report[5], report[6] = analysis.UINT32_MAX - 49, 50, 100
        report[17], report[18], report[19], report[29] = analysis.UINT32_MAX - 1, 1, 3, 3
        errors = []
        parsed = analysis._previous(report, (0, 2), errors)
        self.assertEqual(errors, [])
        self.assertTrue(parsed["micros_rollover"])
        self.assertTrue(parsed["discard_rollover"])

    def test_attempt_id_epoch_carry_and_missing_ids(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        messages[0]["acquisition_diagnostics"] = diagnostics(analysis.UINT32_MAX)
        messages[1]["acquisition_diagnostics"] = diagnostics(
            0, 1, previous(analysis.UINT32_MAX, 0))
        for receipt, epoch, attempt in zip(receipts, (0, 1), (analysis.UINT32_MAX, 0)):
            receipt.update(attempt_epoch=epoch, publish_attempt_id=attempt)
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["diagnostics"]["missing_ids_between_received_attempts"], 0)

    def test_failed_call_and_not_called_result_are_distinct(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        messages[0]["acquisition_diagnostics"]["previous"][11] = False
        messages[0]["acquisition_diagnostics"]["previous"][16] = 3
        second = messages[1]["acquisition_diagnostics"]["previous"]
        second[10], second[11], second[9] = False, None, 0
        second[12], second[13], second[14] = 0, None, None
        second[16] = 3
        messages[0]["acquisition_diagnostics"]["attempts"] = [2, 0, 1, 0]
        messages[1]["acquisition_diagnostics"]["attempts"] = [3, 0, 1, 1]
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["diagnostics"]["reported_local_results"],
                         {"ok": 0, "failed": 1, "not_called": 1})

    def test_completion_cache_rejects_stale_report_without_confusing_received_gaps(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        messages[1]["acquisition_diagnostics"]["previous"] = previous()
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertFalse(result["valid"])
        self.assertIn("line_2:previous_id_is_not_immediately_before_carrier", result["issues"])
        # Carrier 3 was not received: cache belongs to completed attempt 3,
        # not the previous *received* carrier 2. Such coverage remains valid.
        messages[1]["acquisition_diagnostics"] = diagnostics(4)
        receipts[1]["publish_attempt_id"] = 4
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["diagnostics"]["missing_ids_between_received_attempts"], 1)

    def test_phase_and_counter_inconsistencies_are_reported(self):
        for position, value, error in [
            (6, 99, "attempt_duration_disagrees_with_modular_ticks"),
            (7, 101, "phase_sum_exceeds_attempt_duration"),
            (19, 1, "discard_delta_disagrees_with_modular_counters"),
            (11, None, "publish_result_does_not_match_call_availability"),
        ]:
            report = previous()
            report[position] = value
            errors = []
            analysis._previous(report, (0, 2), errors)
            self.assertIn(error, errors)

    def test_unavailable_memory_is_null_and_services_are_sampled(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        for message in messages:
            report = message["acquisition_diagnostics"]["previous"]
            report[22:29] = [None] * 7
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertIsNone(result["diagnostics"]["previous_reports"][0]["free_heap_before"])
        self.assertEqual(result["diagnostics"]["service_snapshots"]["wifi_handler"]["observed_last_call_us"]["n"], 1)

    def test_service_counter_rollover_retains_the_latest_snapshot(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        messages[0]["acquisition_diagnostics"]["services"][0] = [analysis.UINT32_MAX, 10, 10, analysis.UINT32_MAX]
        messages[1]["acquisition_diagnostics"]["services"][0] = [0, 8, 10, 7]
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["diagnostics"]["service_snapshots"]["wifi_handler"]["latest"], [0, 8, 10, 7])
        self.assertEqual(result["diagnostics"]["service_counter_rollovers_observed"],
                         [{"service": "wifi_handler", "raw_line_1based": 2}])

    def test_memory_snapshot_summary_is_order_invariant_and_distinguishes_null_zero(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        first = messages[0]["acquisition_diagnostics"]["previous"]
        last = messages[1]["acquisition_diagnostics"]["previous"]
        first[22:29] = [3500, 3400, 2000, None, 0, None, 3000]
        last[22:29] = [3200, None, 1500, None, 10, None, 2800]
        original = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(original["valid"], original["issues"])
        memory = original["diagnostics"]["memory_snapshots"]
        self.assertEqual(memory["free_heap_before"]["available_n"], 2)
        self.assertEqual(memory["free_heap_before"]["stats"]["min"], 3200)
        self.assertEqual(memory["largest_block_before"]["stats"]["min"], 1500)
        self.assertEqual(memory["min_observed_free_heap"]["stats"]["min"], 2800)
        self.assertEqual(memory["fragmentation_before_pct"]["stats"]["min"], 0)
        self.assertEqual(memory["free_heap_after"]["available_n"], 1)
        self.assertEqual(memory["largest_block_after"], {"available_n": 0, "stats": None})
        self.assertEqual(memory["fragmentation_after_pct"], {"available_n": 0, "stats": None})
        first[22:29], last[22:29] = last[22:29], first[22:29]
        permuted = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(permuted["valid"], permuted["issues"])
        self.assertEqual(permuted["diagnostics"]["memory_snapshots"], memory)

    def test_attempt_counter_pending_and_completion_consistency(self):
        messages, receipts, metadata = inputs("INSTRUMENTED")
        messages[1]["acquisition_diagnostics"]["attempts"] = [3, 1, 1, 0]
        self.assertIn("consecutive_attempt_counter_deltas_disagree_with_completion",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])
        messages[1]["acquisition_diagnostics"]["attempts"] = [3, 0, 0, 0]
        self.assertIn("line_2:attempt_counters_disagree_with_pending_carrier",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])

    def test_placeholders_and_non_hash_build_identity_prevent_acceptance(self):
        for section, field, value in [
            ("conditions", "power_source", "<power source>"),
            ("conditions", "posture", "PENDIENTE"),
            ("build", "source_identity", "unverified"),
            ("build", "artifact_sha256", "pending"),
        ]:
            runs = fixture_pairs()
            for run in runs:
                run["metadata"][section][field] = value
            self.assertEqual(analysis.compare_pairs(runs)["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_three_pairs_one_ms_boundary_and_no_physical_pass_for_fixtures(self):
        report = analysis.compare_pairs(fixture_pairs())
        self.assertTrue(report["criteria_pass"], report["issues"])
        self.assertEqual(report["gate_status"], "PENDING_PHYSICAL_VALIDATION")

    def test_required_operations_are_explicit_and_exact_for_every_run(self):
        variants = [(name, value) for name in (
            "device_restart_before_run", "stable_reception_confirmed", "mqtt_buffer_ready")
            for value in (None, False, "true", 1)]
        variants += [("pre_capture_stabilization_s", value)
                     for value in (None, 5, 19.999, "20", True)]
        for name, value in variants:
            with self.subTest(field=name, value=value):
                runs = fixture_pairs()
                if value is None:
                    del runs[2]["metadata"][name]
                else:
                    runs[2]["metadata"][name] = value
                report = analysis.compare_pairs(runs)
                self.assertIsNone(report["criteria_pass"])
                self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_structural_anomalies_never_disappear_behind_good_p95_and_discards(self):
        for anomalies in (None, "none", False, ["device_reset"], ["watchdog"],
                          ["fatal_error"], ["capture_truncated"],
                          ["mqtt_buffer_allocation_failed"], ["storage_write_failed"]):
            with self.subTest(anomalies=anomalies):
                runs = fixture_pairs()
                if anomalies is None:
                    del runs[0]["metadata"]["structural_anomalies"]
                else:
                    runs[0]["metadata"]["structural_anomalies"] = anomalies
                report = analysis.compare_pairs(runs)
                self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
                self.assertIn("structural_anomalies_present_or_not_recorded", report["issues"])

    def test_all_six_conditions_and_functional_sources_match_not_only_each_pair(self):
        for section, field, different in (
            ("conditions", "power_source", "changed pair 2 supply"),
            ("conditions", "subject_pseudonym", "other technical subject"),
            ("build", "source_identity", "d" * 64),
            ("build", "functional_flags", ["-DDIFFERENT_POLICY=1"]),
        ):
            runs = fixture_pairs()
            for run in runs:
                if run["metadata"]["run_id"] in ("C2", "I2"):
                    run["metadata"][section][field] = different
            report = analysis.compare_pairs(runs)
            self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
            self.assertIn(f"global_{section}_mismatch:{field}", report["issues"])
        # Operator notes describe inevitable events and are not categorial
        # controlled-condition values. Recording them does not change a pair.
        runs = fixture_pairs()
        for i, run in enumerate(runs):
            run["metadata"]["unexpected_events"] = f"technical annotation {i}"
        self.assertTrue(analysis.compare_pairs(runs)["criteria_pass"])

    def test_global_hardware_subject_and_unique_capture_identity(self):
        for changed_key, error in (("device", "global_device_identity_mismatch"),
                                   ("subject_id", "global_backend_subject_identity_mismatch")):
            runs = fixture_pairs()
            if changed_key == "device":
                runs[2]["metadata"]["device"]["device_id"] = "other-technical-device"
            else:
                runs[2]["metadata"]["subject_id"] = "other-technical-subject"
            report = analysis.compare_pairs(runs)
            self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
            self.assertIn(error, report["issues"])
        runs = fixture_pairs()
        runs[2]["metadata"]["session_id"] = runs[0]["metadata"]["session_id"]
        report = analysis.compare_pairs(runs)
        self.assertIn("capture_identity_reused_across_runs", report["issues"])
        self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
        # New capture IDs are required; a device's literal fixed session ID
        # is allowed to repeat after restart, and is not the capture identity.
        runs = fixture_pairs()
        self.assertTrue(analysis.compare_pairs(runs)["criteria_pass"])

    def test_frozen_build_publication_interval_and_condition_types(self):
        for section, field, value in (("build", "publish_interval_ms", 50),
                                      ("conditions", "posture", {})):
            runs = fixture_pairs()
            for run in runs:
                run["metadata"][section][field] = value
            report = analysis.compare_pairs(runs)
            self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_order_duplicates_extra_runs_and_smoke_cannot_complete_the_gate(self):
        variants = []
        runs = fixture_pairs()
        variants.append(runs + [copy.deepcopy(runs[0])])
        extra = copy.deepcopy(runs[0])
        extra["metadata"]["run_id"] = "SMOKE_CONTROL"
        variants.append(runs + [extra])
        changed = copy.deepcopy(runs)
        changed[0]["metadata"]["capture"], changed[1]["metadata"]["capture"] = (
            changed[1]["metadata"]["capture"], changed[0]["metadata"]["capture"])
        variants.append(changed)
        changed = copy.deepcopy(runs)
        for run in changed:
            run["metadata"]["evidence_kind"] = "pre_physical_smoke"
        variants.append(changed)
        for changed in variants:
            report = analysis.compare_pairs(changed)
            self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_backend_context_and_device_identity_are_not_assumed_from_numbers(self):
        for field in ("device_id", "session_id"):
            for value in (None, "", "<UNKNOWN>"):
                messages, receipts, metadata = inputs()
                for message, receipt in zip(messages, receipts):
                    message[field] = value
                    receipt["device_id" if field == "device_id" else "device_session_id"] = value
                result = analysis.analyze_run(messages, receipts, metadata)
                self.assertFalse(result["valid"])
        for field in ("device_id", "source", "lead", "protocol",
                      "acquisition_sampling_rate_hz", "publish_interval_ms"):
            messages, receipts, metadata = inputs()
            metadata["device"][field] = "wrong context"
            result = analysis.analyze_run(messages, receipts, metadata)
            self.assertIn("capture_metadata_device_context_disagrees", result["issues"])
        messages, receipts, metadata = inputs()
        metadata["capture"]["invalid_lines"] = 1
        self.assertFalse(analysis.analyze_run(messages, receipts, metadata)["valid"])

    def test_csv_context_mutations_fail_even_when_source_numbers_are_identical(self):
        messages, _, metadata = inputs()
        rows = csv_rows(messages, metadata)
        self.assertTrue(analysis._verify_csv(rows, messages, metadata))
        for field in ("device_id", "source", "lead", "protocol", "topic", "subject_id", "session_id",
                      "acquisition_sampling_rate_hz", "publish_interval_ms", "time_s"):
            changed = copy.deepcopy(rows)
            changed[2][field] = "wrong"
            with self.subTest(field=field):
                self.assertFalse(analysis._verify_csv(changed, messages, metadata))
        relabeled = copy.deepcopy(messages)
        relabeled[0]["samples"][0]["lead"] = "MLII"
        changed = copy.deepcopy(rows)
        changed[0]["lead"] = "MLII"
        self.assertFalse(analysis._verify_csv(changed, relabeled, metadata))

    def test_previous_null_is_only_initial_attempt_not_missing_structure(self):
        for omitted in (True, False):
            messages, receipts, metadata = inputs("INSTRUMENTED")
            if omitted:
                del messages[0]["acquisition_diagnostics"]["previous"]
            else:
                messages[0]["acquisition_diagnostics"]["previous"] = None
            self.assertFalse(analysis.analyze_run(messages, receipts, metadata)["valid"])
        messages, receipts, metadata = inputs("INSTRUMENTED")
        first = messages[0]["acquisition_diagnostics"]
        first.update(publish_attempt_id=1, previous=None, attempts=[1, 0, 0, 0])
        second = messages[1]["acquisition_diagnostics"]
        second.update(publish_attempt_id=2, previous=previous(), attempts=[2, 1, 0, 0])
        receipts[0]["publish_attempt_id"], receipts[1]["publish_attempt_id"] = 1, 2
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])

    def test_undefined_dt_and_malformed_device_context_are_explicit_not_crashes(self):
        messages, receipts, metadata = inputs()
        messages, receipts = messages[:1], receipts[:1]
        messages[0]["samples"] = messages[0]["samples"][:1]
        metadata["capture"].update(total_lines_received=1, valid_messages=1)
        metadata["sample_range"].update(last_sample_index=0, last_time_ms=0)
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertFalse(result["valid"])
        self.assertIsNone(result["temporal"])
        self.assertIn("inter_sample_intervals_unavailable_for_gate", result["issues"])
        # Two distinct observations define the interval. This is a mathematical
        # precondition, not a new physical coverage or gap threshold.
        messages, receipts, metadata = inputs()
        messages, receipts = messages[:1], receipts[:1]
        messages[0]["samples"] = messages[0]["samples"][:2]
        metadata["capture"].update(total_lines_received=1, valid_messages=2)
        metadata["sample_range"].update(last_sample_index=1, last_time_ms=5)
        result = analysis.analyze_run(messages, receipts, metadata)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["temporal"]["dt_ms"]["p95"], 5)
        for value in (None, [], "invalid"):
            runs = fixture_pairs()
            runs[0]["metadata"]["device"] = value
            self.assertEqual(analysis.compare_pairs(runs)["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
        for value in (None, float("nan"), float("inf")):
            runs = fixture_pairs()
            runs[0]["temporal"]["dt_ms"]["p95"] = value
            self.assertEqual(analysis.compare_pairs(runs)["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_dt_worsening_and_discard_increase_each_fail_technical_criterion(self):
        for runs in (fixture_pairs(instrumented_dt=7), fixture_pairs(instrumented_dropped=1)):
            report = analysis.compare_pairs(runs)
            self.assertFalse(report["criteria_pass"])
            self.assertEqual(report["gate_status"], "PENDING_PHYSICAL_VALIDATION")

    def test_missing_pairs_conditions_builds_and_duration_prevent_acceptance(self):
        variants = []
        runs = fixture_pairs()
        variants.append(runs[:-1])
        for section, field, value in [
            ("conditions", "power_source", "different"),
            ("build", "fifo_capacity", 1024),
            ("capture", "duration_s_actual", 181.1),
        ]:
            changed = copy.deepcopy(runs)
            changed[1]["metadata"][section][field] = value
            variants.append(changed)
        changed = copy.deepcopy(runs)
        changed[0]["metadata"]["capture"]["duration_s_actual"] = 179.0
        changed[1]["metadata"]["capture"]["duration_s_actual"] = 180.5
        variants.append(changed)
        for variant in variants:
            report = analysis.compare_pairs(variant)
            self.assertIsNone(report["criteria_pass"])
            self.assertEqual(report["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")

    def test_phase_reports_before_carrier_and_capacity_boundaries(self):
        for report, error in [(previous(2), "previous_id_is_not_immediately_before_carrier"),
                              (previous(), "batch_or_queue_exceeds_frozen_capacity")]:
            if error.startswith("batch"):
                report[15] = 513
            errors = []
            analysis._previous(report, (0, 2), errors)
            self.assertIn(error, errors)

    def test_csv_validation_preserves_order_and_handles_malformed_raw(self):
        messages, _, metadata = inputs()
        rows = csv_rows(messages, metadata)
        self.assertTrue(analysis._verify_csv(rows, messages, metadata))
        self.assertFalse(analysis._verify_csv(list(reversed(rows)), messages, metadata))
        self.assertFalse(analysis._verify_csv(rows, [None], metadata))
        self.assertFalse(analysis._verify_csv(rows, [{"samples": None}], metadata))

    def test_fifo_conservation_with_arrivals_discards_and_publish_outcomes(self):
        for called, ok in ((True, True), (True, False), (False, None)):
            report = previous()
            report[10], report[11] = called, ok
            if not called:
                report[9] = 0
                report[12], report[13], report[14] = 0, None, None
            # Add five real reads, two discarded: three retained. Only success
            # removes the original selected batch, leaving three or six.
            report[29], report[18], report[19] = 5, 2, 2
            report[16] = 3 + 5 - 2 - (3 if ok is True else 0)
            errors = []
            analysis._previous(report, (0, 2), errors)
            self.assertEqual(errors, [])
            report[16] += 1
            analysis._previous(report, (0, 2), errors)
            self.assertIn("fifo_conservation_disagrees_with_attempt_counters", errors)

    def test_publish_call_presence_matches_serialized_batch_support(self):
        no_call = previous()
        no_call[10], no_call[11], no_call[9], no_call[16] = False, None, 0, 3
        errors = []
        analysis._previous(no_call, (0, 2), errors)
        self.assertIn("publish_call_disagrees_with_serialized_batch_support", errors)
        no_call[12], no_call[13], no_call[14] = 0, None, None
        errors = []
        analysis._previous(no_call, (0, 2), errors)
        self.assertEqual(errors, [])
        empty_call = copy.deepcopy(no_call)
        empty_call[10], empty_call[11] = True, False
        errors = []
        analysis._previous(empty_call, (0, 2), errors)
        self.assertIn("publish_call_disagrees_with_serialized_batch_support", errors)

    def test_batch_index_bounds_allow_gaps_and_uint32_rollover(self):
        for first, last in ((100, 109), (analysis.UINT32_MAX - 1, 0)):
            report = previous()
            report[13], report[14] = first, last
            errors = []
            analysis._previous(report, (0, 2), errors)
            self.assertEqual(errors, [])
        for first, last, error in (
            (None, 2, "nonempty_batch_missing_sample_index_bounds"),
            (0, None, "nonempty_batch_missing_sample_index_bounds"),
            (100, 101, "batch_index_span_smaller_than_sample_count"),
        ):
            report = previous()
            report[13], report[14] = first, last
            errors = []
            analysis._previous(report, (0, 2), errors)
            self.assertIn(error, errors)
        empty = previous()
        empty[12], empty[13], empty[14], empty[16] = 0, None, None, 3
        empty[10], empty[11], empty[9] = False, None, 0
        errors = []
        analysis._previous(empty, (0, 2), errors)
        self.assertEqual(errors, [])
        empty[13] = 0
        analysis._previous(empty, (0, 2), errors)
        self.assertIn("empty_batch_has_sample_index_bounds", errors)

    def test_receipt_utc_window_order_duplicates_and_time_translation(self):
        messages, receipts, metadata = inputs()
        # Equal UTC values and exact capture endpoints are valid.
        self.assertTrue(analysis.analyze_run(messages, receipts, metadata)["valid"])
        receipts[1]["received_at"] = metadata["capture"]["finished_at_utc"]
        self.assertTrue(analysis.analyze_run(messages, receipts, metadata)["valid"])
        original = analysis.analyze_run(messages, receipts, metadata)
        shifted = copy.deepcopy((messages, receipts, metadata))
        offset = timedelta(days=1, seconds=7)
        for receipt in shifted[1]:
            receipt["received_at"] = (datetime.fromisoformat(
                receipt["received_at"].replace("Z", "+00:00")) + offset).isoformat()
        for key in ("started_at_utc", "finished_at_utc"):
            shifted[2]["capture"][key] = (datetime.fromisoformat(
                shifted[2]["capture"][key].replace("Z", "+00:00")) + offset).isoformat()
        translated = analysis.analyze_run(*shifted)
        self.assertTrue(translated["valid"])
        self.assertEqual(translated["temporal"], original["temporal"])
        for value, error in (
            ("2026-10-12T11:59:59.999Z", "receipt_utc_outside_capture_interval"),
            ("2026-10-12T12:03:00.001Z", "receipt_utc_outside_capture_interval"),
        ):
            broken = copy.deepcopy(receipts)
            broken[1]["received_at"] = value
            self.assertIn(f"line_2:{error}",
                          analysis.analyze_run(messages, broken, metadata)["issues"])
        receipts[0]["received_at"] = "2026-10-12T12:00:01.000Z"
        receipts[1]["received_at"] = "2026-10-12T12:00:00.000Z"
        self.assertIn("line_2:receipt_utc_decreased",
                      analysis.analyze_run(messages, receipts, metadata)["issues"])

    def test_cli_explicit_temporary_inputs_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="acq108-technical-") as directory:
            root = Path(directory)
            manifest = {"protocol": {"duration_s": 180, "duration_tolerance_s": 1.0,
                                     "order": list(analysis.RUN_ORDER), "pairs": [list(p) for p in analysis.PAIRS]},
                        "runs": []}
            messages, receipts, metadata = inputs()
            (root / "raw.txt").write_text("\n".join(json.dumps(m) for m in messages) + "\n")
            (root / "receipts.jsonl").write_text("\n".join(json.dumps(r) for r in receipts) + "\n")
            (root / "capture.json").write_text(json.dumps(metadata))
            with (root / "samples.csv").open("w", newline="") as stream:
                rows = csv_rows(messages, metadata)
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            manifest["runs"].append({"raw_path": "raw.txt", "receipts_path": "receipts.jsonl",
                                     "capture_metadata_path": "capture.json",
                                     "csv_path": "samples.csv",
                                     "run_metadata": {"run_id": "TECHNICAL_ONLY"}})
            (root / "manifest.json").write_text(json.dumps(manifest))
            arguments = ["--manifest", str(root / "manifest.json"), "--output", str(root / "report.json")]
            analysis.main(arguments)
            output = json.loads((root / "report.json").read_text())
            self.assertEqual(output["comparison"]["gate_status"], "INSUFFICIENT_PHYSICAL_DATA")
            with self.assertRaises(FileExistsError):
                analysis.main(arguments)
            with self.assertRaises(ValueError):
                analysis._input_path(str(analysis.ROOT / "ml/data/raw/mitdb/record.txt"), root)
            self.assertTrue(output["runs"][0]["input_integrity"]["csv_matches_raw"])
            self.assertEqual(set(output["runs"][0]["input_integrity"]["sha256"]),
                             {"raw", "receipts", "capture_metadata", "csv"})
            (root / "samples.csv").write_text((root / "samples.csv").read_text().replace("500", "900"))
            arguments[-1] = str(root / "mismatch.json")
            analysis.main(arguments)
            mismatch = json.loads((root / "mismatch.json").read_text())
            self.assertFalse(mismatch["runs"][0]["valid"])
            self.assertIn("csv_and_raw_or_capture_identity_disagree", mismatch["runs"][0]["issues"])
            # No run annotation may replace backend evidence, including
            # capture identity, device context or free-form backend notes.
            for field in ("capture", "sample_range", "files", "topic", "session_id",
                          "subject_id", "device", "notes"):
                manifest["runs"][0]["run_metadata"] = {field: "replacement"}
                (root / "manifest.json").write_text(json.dumps(manifest))
                arguments[-1] = str(root / f"protected-{field}.json")
                with self.subTest(field=field), self.assertRaisesRegex(
                        ValueError, "must not overwrite backend capture evidence"):
                    analysis.main(arguments)


if __name__ == "__main__":
    unittest.main()
