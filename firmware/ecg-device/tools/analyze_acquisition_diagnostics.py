#!/usr/bin/env python3
"""Technical #108 analysis; no default captures, hardware access or diagnosis.

Run with the existing #93 environment and Python -B. Historical ML files remain
unchanged. Only an explicit future manifest enables file input/output.
"""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime
from functools import lru_cache
import importlib.util
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
UINT32_MAX = 2**32 - 1
SCHEMA = "acq108/1"
HISTORICAL_FIFO_CAPACITY = 512
SUPPORTED_FIFO_CAPACITIES = (HISTORICAL_FIFO_CAPACITY, 2560, 4096)
RUN_DURATION_S = 180
DURATION_TOLERANCE_S = 1.0
RUN_ORDER = ("C1", "I1", "I2", "C2", "C3", "I3")
PAIRS = (("C1", "I1"), ("C2", "I2"), ("C3", "I3"))
SERVICES = ("wifi_handler", "ntp_handler", "mqtt_connect_call", "mqtt_loop_call")
PREVIOUS_FIELDS = (
    "attempt_epoch", "publish_attempt_id", "start_ms", "end_ms", "start_us",
    "end_us", "total_us", "batch_prepare_us", "serialization_us",
    "publish_call_us", "publish_called", "publish_ok", "batch_size",
    "first_sample_index", "last_sample_index", "queue_before", "queue_after",
    "discard_before", "discard_after", "discard_delta", "oldest_before_ms",
    "oldest_after_ms", "free_heap_before", "free_heap_after",
    "largest_block_before", "largest_block_after", "fragmentation_before_pct",
    "fragmentation_after_pct", "min_observed_free_heap",
    "actual_reads_during_attempt", "heap_snapshot_us",
)
FUNCTIONAL_BUILD_FIELDS = (
    "source_identity", "board", "cpu_hz", "fifo_capacity", "batch_max",
    "nominal_hz", "publish_interval_ms", "qos", "tls", "functional_flags",
)
CONDITION_FIELDS = (
    "power_source", "usb_host_connection", "network_ap_condition",
    "broker_backend_setup", "subject_pseudonym", "electrode_placement",
    "posture", "movement", "environment",
)


@lru_cache(maxsize=1)
def _legacy93():
    """Import definitions only: never invoke the historical loader or main."""
    path = ROOT / "ml/src/data/characterize_ecg_captures.py"
    spec = importlib.util.spec_from_file_location("acq108_legacy93", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _u32(value):
    return type(value) is int and 0 <= value <= UINT32_MAX


def _id(value):
    if not isinstance(value, dict):
        return None
    epoch, attempt = value.get("attempt_epoch"), value.get("publish_attempt_id")
    return (epoch, attempt) if _u32(epoch) and _u32(attempt) else None


def _ordinal(key):
    return key[0] * 2**32 + key[1]


def _utc(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset().total_seconds() == 0
    except (ValueError, OverflowError):
        return False


def _present(value):
    if value is None:
        return False
    if isinstance(value, str):
        text = value.strip()
        return bool(text) and not (("<" in text and ">" in text) or re.search(
            r"(?i)\b(pending|pendiente|por definir|por rellenar|tbd|todo|unknown|not recorded)\b", text))
    return True


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _capture_times(metadata):
    capture = _mapping(metadata.get("capture"))
    start, end = capture.get("started_at_utc"), capture.get("finished_at_utc")
    if not _utc(start) or not _utc(end):
        return None
    return (datetime.fromisoformat(start.replace("Z", "+00:00")),
            datetime.fromisoformat(end.replace("Z", "+00:00")))


def _previous(array, carrier, issues, fifo_capacity=HISTORICAL_FIFO_CAPACITY):
    if not isinstance(array, list) or len(array) != 31:
        issues.append("previous_must_have_31_fields")
        return None
    record = dict(zip(PREVIOUS_FIELDS, array))
    optional = set(range(13, 15)) | set(range(20, 29))
    for position, value in enumerate(array):
        if position == 10:
            if type(value) is not bool:
                issues.append("previous_result_is_not_boolean")
        elif position == 11:
            if value is not None and type(value) is not bool:
                issues.append("previous_result_is_not_boolean_or_null")
        elif not (position in optional and value is None) and not _u32(value):
            issues.append("previous_field_is_not_uint32_or_allowed_null")
    if issues:
        return None
    key = _id(record)
    if _ordinal(key) != _ordinal(carrier) - 1:
        issues.append("previous_id_is_not_immediately_before_carrier")
    if record["total_us"] != (record["end_us"] - record["start_us"]) & UINT32_MAX:
        issues.append("attempt_duration_disagrees_with_modular_ticks")
    phases = ("batch_prepare_us", "serialization_us", "publish_call_us", "heap_snapshot_us")
    if sum(record[k] for k in phases) > record["total_us"]:
        issues.append("phase_sum_exceeds_attempt_duration")
    if record["discard_delta"] != (record["discard_after"] - record["discard_before"]) & UINT32_MAX:
        issues.append("discard_delta_disagrees_with_modular_counters")
    if record["discard_delta"] > record["actual_reads_during_attempt"]:
        issues.append("discards_exceed_recorded_reads_during_attempt")
    if record["publish_ok"] and not record["publish_called"]:
        issues.append("publish_ok_without_publish_call")
    if (record["publish_called"] and type(record["publish_ok"]) is not bool) or (
            not record["publish_called"] and record["publish_ok"] is not None):
        issues.append("publish_result_does_not_match_call_availability")
    if not record["publish_called"] and record["publish_call_us"]:
        issues.append("publish_duration_without_publish_call")
    # serializeBatch sets count only after a complete JSON payload. A zero
    # serialized batch cannot reach publish; truncation resets count to zero.
    if record["publish_called"] != (record["batch_size"] > 0):
        issues.append("publish_call_disagrees_with_serialized_batch_support")
    if record["batch_size"] > 32 or max(record["queue_before"], record["queue_after"]) > fifo_capacity:
        issues.append("batch_or_queue_exceeds_frozen_capacity")
    # Same tracker begin/end scope, one producer, drop-newest; only an accepted
    # publication removes the selected batch. No equality to nominal ADC slots.
    removed = record["batch_size"] if record["publish_ok"] is True else 0
    expected_queue = (record["queue_before"] + record["actual_reads_during_attempt"]
                      - record["discard_delta"] - removed)
    if record["queue_after"] != expected_queue:
        issues.append("fifo_conservation_disagrees_with_attempt_counters")
    first, last = record["first_sample_index"], record["last_sample_index"]
    if record["batch_size"]:
        if first is None or last is None:
            issues.append("nonempty_batch_missing_sample_index_bounds")
        elif ((last - first) & UINT32_MAX) < record["batch_size"] - 1:
            issues.append("batch_index_span_smaller_than_sample_count")
    elif first is not None or last is not None:
        issues.append("empty_batch_has_sample_index_bounds")
    for name in ("fragmentation_before_pct", "fragmentation_after_pct"):
        if record[name] is not None and record[name] > 100:
            issues.append("fragmentation_outside_percentage_range")
    record["micros_rollover"] = record["end_us"] < record["start_us"]
    record["discard_rollover"] = record["discard_after"] < record["discard_before"]
    return record


def _telemetry(messages, fifo_capacity):
    legacy = _legacy93()
    issues, current, reports, acquisition, totals = [], [], {}, [], []
    service_calls = {name: {} for name in SERVICES}
    service_latest, service_epochs, service_rollovers = {}, dict.fromkeys(SERVICES, 0), []
    counter_reports = []
    for line, message in enumerate(messages, 1):
        diag = message.get("acquisition_diagnostics") if isinstance(message, dict) else None
        if diag is None:
            continue
        if not isinstance(diag, dict) or diag.get("schema") != SCHEMA or _id(diag) is None:
            issues.append(f"line_{line}:invalid_diagnostics_schema_or_carrier_id")
            continue
        key = _id(diag)
        if current and _ordinal(key) <= _ordinal(current[-1]):
            issues.append(f"line_{line}:carrier_id_not_increasing")
        current.append(key)
        for name, length in (("acquisition", 8), ("attempts", 4)):
            values = diag.get(name)
            nullable = {1, 2} if name == "acquisition" else set()
            if (not isinstance(values, list) or len(values) != length or
                    any(not _u32(v) and not (i in nullable and v is None)
                        for i, v in enumerate(values))):
                issues.append(f"line_{line}:invalid_{name}_snapshot")
            else:
                (acquisition if name == "acquisition" else totals).append(copy.deepcopy(values))
                if name == "attempts" and (values[0] - sum(values[1:])) & UINT32_MAX != 1:
                    issues.append(f"line_{line}:attempt_counters_disagree_with_pending_carrier")
        services = diag.get("services")
        if (not isinstance(services, list) or len(services) != 4 or
                any(not isinstance(row, list) or len(row) != 4 or
                    any(not _u32(v) for v in row) for row in services)):
            issues.append(f"line_{line}:invalid_services_snapshot")
        else:
            for name, row in zip(SERVICES, services):
                old = service_latest.get(name)
                if old is not None and row[0] < old[0]:
                    service_epochs[name] += 1
                    service_rollovers.append({"service": name, "raw_line_1based": line})
                service_latest[name] = copy.deepcopy(row)
                if row[0] or any(row[1:]):
                    service_calls[name][(service_epochs[name], row[0])] = copy.deepcopy(row)
        reported = None
        if "previous" not in diag:
            issues.append(f"line_{line}:missing_previous_completion_field")
        elif diag["previous"] is None and key != (0, 1):
            issues.append(f"line_{line}:missing_completed_attempt_before_carrier")
        elif diag["previous"] is not None:
            errors = []
            report = _previous(diag["previous"], key, errors, fifo_capacity)
            issues.extend(f"line_{line}:{error}" for error in errors)
            if report is not None and not errors:
                previous_key = _id(report)
                if previous_key in reports and reports[previous_key] != report:
                    issues.append(f"line_{line}:conflicting_completion_report")
                reports[previous_key] = report
                reported = report
        if isinstance(diag.get("attempts"), list) and len(diag["attempts"]) == 4 and all(_u32(v) for v in diag["attempts"]):
            counter_reports.append((key, diag["attempts"], reported))
    counter_deltas = []
    for (left_id, left, _), (right_id, right, previous) in zip(counter_reports, counter_reports[1:]):
        delta = [(b - a) & UINT32_MAX for a, b in zip(left, right)]
        counter_deltas.append(delta)
        if _ordinal(right_id) == _ordinal(left_id) + 1 and previous is not None and _id(previous) == left_id:
            result = (0 if previous["publish_ok"] is True else
                      1 if previous["publish_called"] else 2)
            expected = [1, 0, 0, 0]
            expected[result + 1] = 1
            if delta != expected:
                issues.append("consecutive_attempt_counter_deltas_disagree_with_completion")
    records = list(reports.values())
    received = set(current)
    completed = set(reports)
    gaps = sum(max(0, _ordinal(b) - _ordinal(a) - 1) for a, b in zip(current, current[1:]))
    phase_names = ("total_us", "batch_prepare_us", "serialization_us", "publish_call_us", "heap_snapshot_us")
    return {
        "issues": issues,
        "received_attempt_ids": [list(k) for k in current],
        "distinct_completion_reports": len(records),
        "previous_reports": records,
        "missing_ids_between_received_attempts": gaps,
        "received_ids_without_completion_report": [list(k) for k in sorted(received - completed)],
        "completion_ids_not_received_in_capture": [list(k) for k in sorted(completed - received)],
        "phase_us": {name: legacy.stats([r[name] for r in records]) for name in phase_names},
        "memory_snapshots": {
            name: {"available_n": sum(r[name] is not None for r in records),
                   "stats": legacy.stats([r[name] for r in records if r[name] is not None])}
            for name in ("free_heap_before", "free_heap_after", "largest_block_before",
                         "largest_block_after", "fragmentation_before_pct",
                         "fragmentation_after_pct", "min_observed_free_heap")
        },
        "reported_local_results": {
            "ok": sum(r["publish_ok"] is True for r in records),
            "failed": sum(r["publish_called"] and not r["publish_ok"] for r in records),
            "not_called": sum(not r["publish_called"] for r in records),
        },
        "attempt_counter_snapshots": totals,
        "attempt_counter_observed_deltas": counter_deltas,
        "acquisition_snapshots": acquisition,
        "service_snapshots": {
            name: {"observed_last_call_us": legacy.stats([r[1] for r in calls.values()]),
                   "latest": service_latest.get(name)}
            for name, calls in service_calls.items()
        },
        "service_counter_rollovers_observed": service_rollovers,
        "limitations": [
            "Completion cache is partial: gaps/tail do not prove failed publishes.",
            "Attempt durations require less than one full micros uint32 cycle.",
            "Service distributions cover observed last calls, not all calls.",
            "Heap minima cover observed snapshots, not transient minima.",
            "Nominal elapsed slots are not demonstrably lost ADC samples.",
            "Local QoS0 result and backend receipt are distinct evidence.",
        ],
    }


def analyze_run(messages, receipts, metadata):
    """Analyze explicit in-memory inputs without modifying them or reading ECG."""
    legacy = _legacy93()
    issues, batches = [], []
    fifo_capacity = _mapping(metadata.get("build")).get("fifo_capacity", HISTORICAL_FIFO_CAPACITY)
    if type(fifo_capacity) is not int or fifo_capacity not in SUPPORTED_FIFO_CAPACITIES:
        issues.append("unsupported_build_fifo_capacity")
        fifo_capacity = 0
    for line, message in enumerate(messages, 1):
        if not isinstance(message, dict) or message.get("type") != "ecg_batch":
            issues.append(f"line_{line}:invalid_or_non_batch_message")
            continue
        samples = message.get("samples")
        if not isinstance(samples, list) or not samples:
            issues.append(f"line_{line}:empty_or_invalid_samples")
            continue
        if (message.get("source") != "A0" or message.get("lead") != "unknown" or
                message.get("protocol") != "mqtt_tls" or
                message.get("publish_interval_ms") != 100 or
                message.get("acquisition_sampling_rate_hz") != 200):
            issues.append(f"line_{line}:not_the_frozen_adc_profile")
        if any(not isinstance(message.get(k), str) or not _present(message[k])
               for k in ("device_id", "session_id")):
            issues.append(f"line_{line}:missing_device_or_device_session_identity")
        if message.get("queue_capacity") != fifo_capacity or len(samples) > 32:
            issues.append(f"line_{line}:capacity_or_batch_changed")
        if any(not _u32(message.get(k)) for k in legacy.DIAGNOSTICS):
            issues.append(f"line_{line}:missing_legacy_diagnostics")
        if any(not isinstance(sample, dict) or
               any(not _u32(sample.get(k)) for k in ("sample_index", "time_ms", "value")) or
               sample["value"] > 1023 for sample in samples):
            issues.append(f"line_{line}:invalid_adc_sample")
        batches.append(message)
    if len(receipts) != len(messages):
        issues.append("receipt_count_disagrees_with_raw_lines")
    capture_times = _capture_times(metadata)
    previous_receipt_utc = None
    for line, receipt in enumerate(receipts, 1):
        message = messages[line - 1] if line <= len(messages) else None
        if (not isinstance(receipt, dict) or type(receipt.get("raw_line_1based")) is not int or
                receipt.get("raw_line_1based") != line):
            issues.append(f"line_{line}:invalid_receipt_line_identity")
            continue
        if not _utc(receipt.get("received_at")) or not _present(receipt.get("topic")):
            issues.append(f"line_{line}:missing_trusted_backend_receipt")
        if _utc(receipt.get("received_at")):
            received_utc = datetime.fromisoformat(receipt["received_at"].replace("Z", "+00:00"))
            if capture_times is not None and not capture_times[0] <= received_utc <= capture_times[1]:
                issues.append(f"line_{line}:receipt_utc_outside_capture_interval")
            if previous_receipt_utc is not None and received_utc < previous_receipt_utc:
                issues.append(f"line_{line}:receipt_utc_decreased")
            previous_receipt_utc = received_utc
        diag = message.get("acquisition_diagnostics") if isinstance(message, dict) else None
        expected = _id(diag) if isinstance(diag, dict) and diag.get("schema") == SCHEMA else None
        actual = _id(receipt)
        if actual != expected or (expected is None and
                (receipt.get("publish_attempt_id") is not None or receipt.get("attempt_epoch") is not None)):
            issues.append(f"line_{line}:receipt_attempt_id_mismatch")
        if isinstance(message, dict):
            if receipt.get("device_id") != message.get("device_id") or receipt.get("device_session_id") != message.get("session_id"):
                issues.append(f"line_{line}:receipt_device_identity_mismatch")
        if metadata.get("topic") is not None and receipt.get("topic") != metadata["topic"]:
            issues.append(f"line_{line}:receipt_topic_mismatch")
    telemetry = _telemetry(messages, fifo_capacity)
    issues.extend(telemetry["issues"])
    summary = None
    if not issues and batches:
        samples = [sample for batch in batches for sample in batch["samples"]]
        t, ix, y = (legacy.np.asarray([s[k] for s in samples]) for k in ("time_ms", "sample_index", "value"))
        if len({tuple(batch.get(k) for k in ("device_id", "session_id", "source", "lead",
                                             "protocol", "publish_interval_ms",
                                             "acquisition_sampling_rate_hz")) for batch in batches}) != 1:
            issues.append("device_context_changed")
        elif any(b["dropped_samples"] < a["dropped_samples"] for a, b in zip(batches, batches[1:])):
            issues.append("discard_counter_decreased_restart_or_rollover")
        elif len(t) < 2:
            issues.append("inter_sample_intervals_unavailable_for_gate")
        else:
            try:
                runs = legacy.continuous_runs(t, ix)
                summary = legacy.temporal_summary(batches, t, ix, y, runs)
            except ValueError:
                issues.append("signal_clock_or_index_requires_separate_epoch")
        capture = metadata.get("capture", {})
        expected_range = {"first_sample_index": int(ix[0]), "last_sample_index": int(ix[-1]),
                          "first_time_ms": int(t[0]), "last_time_ms": int(t[-1])}
        if capture.get("total_lines_received") != len(messages) or capture.get("valid_messages") != len(samples):
            issues.append("capture_metadata_counts_disagree")
        if metadata.get("sample_range") != expected_range:
            issues.append("capture_metadata_sample_range_disagrees")
        device = metadata.get("device")
        if not isinstance(device, dict) or any(
                device.get(k) != batches[0].get(k) for k in (
                    "device_id", "protocol", "source", "lead",
                    "acquisition_sampling_rate_hz", "publish_interval_ms")):
            issues.append("capture_metadata_device_context_disagrees")
        if not isinstance(metadata.get("subject_id"), str) or not _present(metadata["subject_id"]):
            issues.append("capture_metadata_subject_identity_missing")
        if not isinstance(metadata.get("session_id"), str) or not _present(metadata["session_id"]):
            issues.append("capture_metadata_session_identity_missing")
        invalid_lines = metadata.get("capture", {}).get("invalid_lines")
        if type(invalid_lines) is not int or invalid_lines != 0:
            issues.append("capture_metadata_reports_invalid_or_unrecorded_line_status")
        if capture.get("status") != "finished":
            issues.append("capture_not_finished")
    condition = metadata.get("condition")
    present = sum(isinstance(m, dict) and m.get("acquisition_diagnostics") is not None for m in messages)
    if condition == "INSTRUMENTED" and present != len(messages):
        issues.append("instrumented_capture_missing_diagnostics")
    if condition == "CONTROL" and present:
        issues.append("control_capture_contains_instrumentation")
    times = _capture_times(metadata)
    actual = metadata.get("capture", {}).get("duration_s_actual")
    if (times is None or type(actual) not in (int, float) or not math.isfinite(actual) or
            actual < 0 or round((times[1] - times[0]).total_seconds(), 3) != actual):
        issues.append("backend_capture_duration_or_utc_evidence_incoherent")
    return {"metadata": copy.deepcopy(metadata), "valid": not issues and summary is not None,
            "issues": sorted(set(issues)), "temporal": summary, "diagnostics": telemetry,
            "counter_interpretation": {
                "missing_indices": summary["missing_indices"] if summary else None,
                "snapshot_discard_delta": summary["dropped_delta"] if summary else None,
                "counts_agree": summary["missing_indices"] == summary["dropped_delta"] if summary else None,
                "limitation": "Different observation boundaries; disagreement is reported, never forced away.",
            },
            "discard_scope": "Difference between first/last received snapshots; not all capture losses.",
            "physical_diagnosis": "NOT_PERFORMED_BY_THIS_ANALYZER"}


def compare_pairs(runs, protocol=None):
    """Predeclared paired technical gate; synthetic fixtures never pass physically."""
    protocol = protocol or {"duration_s": RUN_DURATION_S, "duration_tolerance_s": DURATION_TOLERANCE_S,
                            "order": list(RUN_ORDER), "pairs": [list(p) for p in PAIRS]}
    issues, comparisons = [], []
    # Manifiestos de la campaña #108 anteriores al cambio de FIFO.
    fifo_capacity = protocol.get("fifo_capacity", HISTORICAL_FIFO_CAPACITY)
    if type(fifo_capacity) is not int or fifo_capacity not in SUPPORTED_FIFO_CAPACITIES:
        issues.append("protocol_fifo_capacity_unsupported")
    if (protocol.get("duration_s") != 180 or protocol.get("duration_tolerance_s") != 1.0 or
            protocol.get("order") != list(RUN_ORDER) or protocol.get("pairs") != [list(p) for p in PAIRS]):
        issues.append("protocol_differs_from_frozen_180s_order_pairs_or_tolerance")
    by_id = {}
    for run in runs:
        key = run.get("metadata", {}).get("run_id")
        if key in by_id:
            issues.append("duplicate_run_id")
        by_id[key] = run
    if set(by_id) == set(RUN_ORDER):
        intervals = [_capture_times(by_id[key]["metadata"]) for key in RUN_ORDER]
        if any(t is None for t in intervals) or any(
                left[1] > right[0] for left, right in zip(intervals, intervals[1:])
                if left is not None and right is not None):
            issues.append("actual_capture_order_differs_from_frozen_nonoverlapping_order")
        baseline = by_id[RUN_ORDER[0]]["metadata"]
        capture_ids = set()
        for key in RUN_ORDER:
            meta = by_id[key]["metadata"]
            capture_id = (meta.get("subject_id"), meta.get("session_id"))
            if capture_id in capture_ids:
                issues.append("capture_identity_reused_across_runs")
            capture_ids.add(capture_id)
            if meta.get("subject_id") != baseline.get("subject_id"):
                issues.append("global_backend_subject_identity_mismatch")
            if not isinstance(meta.get("device"), dict):
                issues.append("invalid_backend_device_context")
            if _mapping(meta.get("device")).get("device_id") != _mapping(baseline.get("device")).get("device_id"):
                issues.append("global_device_identity_mismatch")
            for section, fields in (("conditions", CONDITION_FIELDS),
                                    ("build", FUNCTIONAL_BUILD_FIELDS)):
                values = meta.get(section, {})
                reference = baseline.get(section, {})
                if not isinstance(values, dict) or not isinstance(reference, dict):
                    issues.append(f"invalid_{section}_object")
                    continue
                for name in fields:
                    if values.get(name) != reference.get(name):
                        issues.append(f"global_{section}_mismatch:{name}")
    for control_id, instrumented_id in PAIRS:
        if control_id not in by_id or instrumented_id not in by_id:
            issues.append("at_least_three_complete_pairs_required")
            continue
        control, instrumented = by_id[control_id], by_id[instrumented_id]
        cm, im = control["metadata"], instrumented["metadata"]
        pair_issues = []
        if not control.get("valid") or not instrumented.get("valid"):
            pair_issues.append("invalid_or_missing_run_measurements")
        for run in (control, instrumented):
            temporal = _mapping(run.get("temporal"))
            p95 = _mapping(temporal.get("dt_ms")).get("p95")
            dropped = temporal.get("dropped_delta")
            if (type(p95) not in (int, float) or not math.isfinite(p95) or p95 <= 0 or
                    type(dropped) not in (int, float) or not math.isfinite(dropped) or dropped < 0):
                pair_issues.append("gate_intervals_or_discard_measurements_undefined")
        if cm.get("condition") != "CONTROL" or im.get("condition") != "INSTRUMENTED":
            pair_issues.append("pair_condition_mismatch")
        for meta in (cm, im):
            for name in ("device_restart_before_run", "stable_reception_confirmed", "mqtt_buffer_ready"):
                if meta.get(name) is not True:
                    pair_issues.append(f"required_operation_not_confirmed:{name}")
            stabilization = meta.get("pre_capture_stabilization_s")
            if type(stabilization) not in (int, float) or stabilization != 20:
                pair_issues.append("pre_capture_stabilization_not_frozen_20s")
            anomalies = meta.get("structural_anomalies")
            if not isinstance(anomalies, list) or anomalies:
                pair_issues.append("structural_anomalies_present_or_not_recorded")
            if meta.get("planned_duration_s") != 180:
                pair_issues.append("planned_duration_not_180s")
            duration = meta.get("capture", {}).get("duration_s_actual")
            if type(duration) not in (int, float) or not 179 <= duration <= 181:
                pair_issues.append("actual_backend_duration_outside_operational_tolerance")
        cd = cm.get("capture", {}).get("duration_s_actual")
        iduration = im.get("capture", {}).get("duration_s_actual")
        if type(cd) in (int, float) and type(iduration) in (int, float) and abs(iduration - cd) > 1.0:
            pair_issues.append("paired_backend_durations_not_comparable")
        cb, ib = cm.get("build", {}), im.get("build", {})
        if not isinstance(cb, dict) or not isinstance(ib, dict):
            issues.append("invalid_build_object")
            comparisons.append({"pair": [control_id, instrumented_id], "criteria_pass": None,
                                "issues": ["invalid_build_object"]})
            continue
        for name in FUNCTIONAL_BUILD_FIELDS:
            if name not in cb or name not in ib or cb[name] != ib[name] or cb[name] is None:
                pair_issues.append(f"functional_build_mismatch_or_missing:{name}")
        for build, enabled in ((cb, False), (ib, True)):
            fixed = {"board": "d1_mini", "cpu_hz": 160000000, "fifo_capacity": fifo_capacity,
                     "batch_max": 32, "nominal_hz": 200, "publish_interval_ms": 100,
                     "qos": 0, "tls": True}
            if any(type(build.get(k)) is not type(v) or build.get(k) != v
                   for k, v in fixed.items()) or build.get("diagnostics_enabled") is not enabled:
                pair_issues.append("build_does_not_match_frozen_functional_settings")
            if not _sha(build.get("source_identity")) or not _sha(build.get("artifact_sha256")):
                pair_issues.append("missing_build_provenance")
        cc, ic = cm.get("conditions", {}), im.get("conditions", {})
        if not isinstance(cc, dict) or not isinstance(ic, dict):
            issues.append("invalid_conditions_object")
            comparisons.append({"pair": [control_id, instrumented_id], "criteria_pass": None,
                                "issues": ["invalid_conditions_object"]})
            continue
        for name in CONDITION_FIELDS:
            if not isinstance(cc.get(name), str) or not _present(cc.get(name)) or cc.get(name) != ic.get(name):
                pair_issues.append(f"physical_condition_missing_or_not_comparable:{name}")
        for run, meta in ((control, cm), (instrumented, im)):
            if meta.get("evidence_kind") == "physical" and not run.get("input_integrity", {}).get("csv_matches_raw"):
                pair_issues.append("physical_csv_integrity_not_verified")
        if pair_issues:
            issues.extend(pair_issues)
            comparisons.append({"pair": [control_id, instrumented_id], "criteria_pass": None,
                                "issues": sorted(set(pair_issues))})
            continue
        delta = instrumented["temporal"]["dt_ms"]["p95"] - control["temporal"]["dt_ms"]["p95"]
        discard_delta = instrumented["temporal"]["dropped_delta"] - control["temporal"]["dropped_delta"]
        comparisons.append({"pair": [control_id, instrumented_id], "p95_dt_difference_ms": delta,
                            "discard_difference": discard_delta, "criteria_pass": delta <= 1 and discard_delta <= 0,
                            "issues": []})
    if set(by_id) != set(RUN_ORDER):
        issues.append("run_ids_do_not_match_frozen_six_run_protocol")
    kinds = {run.get("metadata", {}).get("evidence_kind") for run in runs}
    criteria = None if issues else all(p["criteria_pass"] for p in comparisons)
    if issues or kinds not in ({"physical"}, {"technical_fixture"}):
        gate = "INSUFFICIENT_PHYSICAL_DATA"
    elif kinds == {"technical_fixture"}:
        gate = "PENDING_PHYSICAL_VALIDATION"
    else:
        gate = "PASS" if criteria else "FAIL"
    return {"gate_status": gate, "criteria_pass": criteria, "pairs": comparisons,
            "issues": sorted(set(issues)), "diagnosis": "NOT_PERFORMED",
            "scope": "Instrumental effect only; no clinical or causal conclusion."}


def _input_path(value, base):
    path = (base / value).resolve()
    forbidden = (ROOT / "ml/data/raw", ROOT / "ml/data/processed")
    if path.suffix.lower() not in (".json", ".jsonl", ".txt", ".csv") or any(path.is_relative_to(p) for p in forbidden):
        raise ValueError("Only explicit capture JSON/JSONL/TXT inputs; no MIT-BIH dataset paths.")
    return path


def _verify_csv(rows, messages, metadata):
    """Check actual CaptureStore source/context columns, preserving RAW clocks."""
    if any(not isinstance(message, dict) or not isinstance(message.get("samples"), list)
           for message in messages):
        return False
    samples = [(message, sample) for message in messages for sample in message["samples"]]
    if len(rows) != len(samples) or not _present(metadata.get("session_id")):
        return False
    for row, (message, sample) in zip(rows, samples):
        if not isinstance(sample, dict):
            return False
        try:
            if any(float(row[k]) != sample[k] for k in ("sample_index", "time_ms", "value")):
                return False
            if row["session_id"] != metadata["session_id"]:
                return False
            if row["subject_id"] != metadata["subject_id"] or row["topic"] != metadata["topic"]:
                return False
            for key in ("device_id", "source", "lead", "protocol"):
                # The current emitter has no per-sample context overrides. A
                # conflicting sample field cannot silently relabel a RAW lot.
                if sample.get(key, message.get(key)) != message.get(key) or row[key] != message[key]:
                    return False
            for key in ("acquisition_sampling_rate_hz", "publish_interval_ms"):
                if sample.get(key, message.get(key)) != message.get(key) or float(row[key]) != message[key]:
                    return False
            if float(row["time_s"]) != round(sample["time_ms"] / 1000, 3):
                return False
        except (KeyError, ValueError, TypeError):
            return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Output must be a new private path outside the repository (or /tmp).")
    if output.exists():
        raise FileExistsError(output)
    manifest_path = _input_path(str(args.manifest), Path.cwd())
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = []
    for entry in manifest["runs"]:
        # Paths are always explicit; no defaults, glob, historical sessions or loader.
        raw = _input_path(entry["raw_path"], manifest_path.parent)
        receipts = _input_path(entry["receipts_path"], manifest_path.parent)
        capture = _input_path(entry["capture_metadata_path"], manifest_path.parent)
        csv_path = _input_path(entry["csv_path"], manifest_path.parent)
        messages = []
        for line in raw.read_text(encoding="utf-8").splitlines():
            try:
                messages.append(json.loads(line))
            except json.JSONDecodeError:
                messages.append(None)
        receipt_rows = [json.loads(line) for line in receipts.read_text(encoding="utf-8").splitlines()]
        metadata = json.loads(capture.read_text(encoding="utf-8"))
        if set(entry["run_metadata"]) & (set(metadata) | {"capture", "sample_range", "files", "topic",
                                                        "subject_id", "session_id", "device", "notes"}):
            raise ValueError("Run manifest must not overwrite backend capture evidence.")
        metadata.update(entry["run_metadata"])
        result = analyze_run(messages, receipt_rows, metadata)
        with csv_path.open(newline="", encoding="utf-8") as stream:
            matches = _verify_csv(list(csv.DictReader(stream)), messages, metadata)
        result["input_integrity"] = {
            "csv_matches_raw": matches,
            "sha256": {name: _legacy93().sha256(path) for name, path in (
                ("raw", raw), ("receipts", receipts), ("capture_metadata", capture), ("csv", csv_path))},
        }
        if not matches:
            result["valid"] = False
            result["issues"].append("csv_and_raw_or_capture_identity_disagree")
        results.append(result)
    report = {"analysis": "acq108/1", "runs": results, "comparison": compare_pairs(results, manifest["protocol"])}
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
