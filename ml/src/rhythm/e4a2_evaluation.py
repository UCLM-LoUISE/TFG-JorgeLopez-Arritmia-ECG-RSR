"""E4-A2: pure post-processing of existing 10-second V3 predictions.

No raw reader, model import, inference, training, filesystem access or policy
activation lives in this module. E4-A's frozen metrics are reused unchanged.
The FIFO simulation is explicitly adapted from e4_evaluation.simulate_queue:
its stride guard is parameterized and its frontier contract is now explicit.
No historical globals or functions are patched. Only phase zero is in scope.

evaluate(selection, annotations, predictions) returns the historical by_split /
policies structure plus episode_descriptive_rows and episode_descriptives at
record, group and policy level. Comparisons retain the old criterion solely as
a historical reference. Pareto/delta interpretation belongs to the new report.
"""
from __future__ import annotations

from collections import Counter, deque
import heapq
import math

from . import e4_evaluation as historical


STRIDES = (10, 8, 7, 5, 2, 1)
HISTORICAL_STRIDES = (10, 2, 1)
CONTEXT_SECONDS = 10
QUEUE_WAITING_CAPACITY = 8
CLIENT_TIMEOUT_SECONDS = 8.0
RPC_TIMEOUT_SECONDS = 30.0
CLASSES = ("N", "AFIB")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, name):
    _require(isinstance(value, int) and not isinstance(value, bool), f"{name} must be an integer")
    return value


def _policy(stride_seconds, phase):
    _require(isinstance(stride_seconds, int) and not isinstance(stride_seconds, bool)
             and stride_seconds in STRIDES, "Unsupported E4-A2 stride")
    _require(isinstance(phase, int) and not isinstance(phase, bool) and phase == 0,
             "Only the primary phase-zero analysis is frozen")


def planned_windows(selection, stride_seconds, phase=0):
    """Original starts k*stride*ticks_per_second; half-open end=start+10s.

    Neither a selected crop nor an annotated onset resets the original clock.
    For historical 10/2/1 strides this equals the old end-multiple convention.
    """
    _policy(stride_seconds, phase)
    rate = _integer(selection.get("ticks_per_second", 360), "ticks_per_second")
    start = _integer(selection["start_tick"], "start_tick")
    end = _integer(selection["end_tick"], "end_tick")
    _require(rate > 0 and 0 <= start < end, "Invalid selection range or clock")
    step, context = stride_seconds * rate, CONTEXT_SECONDS * rate
    first_start = ((start + step - 1) // step) * step
    return [(tick, tick + context) for tick in range(first_start, end - context + 1, step)]


def validated_frontier(row, *, require_native_equal=True):
    """Validate both saved frontier names; never silently substitute a default.

    Existing campaign rows must equal the native end. A deliberately explicit
    non-native fixture may test a later observed frontier, never an earlier one.
    A planned MISSING support has no measured frontier and is handled separately
    by the simulator as an unavailable scheduled opportunity.
    """
    end = _integer(row["end_tick"], "end_tick")
    _require("required_frontier_tick" in row and "observed_frontier_tick" in row,
             "Saved prediction lacks the explicit required/observed frontier")
    required = _integer(row["required_frontier_tick"], "required_frontier_tick")
    observed = _integer(row["observed_frontier_tick"], "observed_frontier_tick")
    _require(end <= required <= observed, "Causal frontier contradicts the complete support")
    if require_native_equal:
        _require(required == observed == end, "Native E4-A frontier must equal end_tick")
    return observed


def simulate_queue(predictions, stride_seconds, *, phase=0,
                   require_native_equal=True, queue_capacity=QUEUE_WAITING_CAPACITY,
                   client_timeout=CLIENT_TIMEOUT_SECONDS, rpc_timeout=RPC_TIMEOUT_SECONDS,
                   stop_at_seconds=None, worker_loss_at_seconds=None):
    """FIFO 1x reconstruction using saved offline durations, not a new run.

    Adapted from the frozen E4-A event order and terminal semantics. Deadline
    begins at dispatch; a timeout invalidates the session, including pending
    supports. A MISSING opportunity clears state at its scheduled causal end;
    its zero scheduling delay is a convention, not measured zero inference.
    """
    _policy(stride_seconds, phase)
    _require(queue_capacity >= 0, "Invalid queue capacity")
    client_timeout = historical._finite(client_timeout, "client timeout")
    rpc_timeout = historical._finite(rpc_timeout, "RPC timeout")
    jobs = []
    for row in predictions:
        rate = _integer(row.get("ticks_per_second", 360), "ticks_per_second")
        _require(rate > 0, "Invalid clock")
        missing = row.get("status") == "MISSING"
        if missing:
            _require(row.get("predicted_class") is None and not row.get("timing"),
                     "MISSING cannot carry a prediction or fabricated timing")
            frontier, duration = row["end_tick"], 0.0
        else:
            frontier = validated_frontier(row, require_native_equal=require_native_equal)
            _require("total_seconds" in row.get("timing", {}), "Saved output lacks measured service duration")
            duration = historical._finite(row["timing"]["total_seconds"], "saved offline service time")
        jobs.append({"record_id": row["record_id"], "start_tick": row["start_tick"],
                     "end_tick": row["end_tick"], "arrival_seconds": frontier / rate,
                     "nominal_end_seconds": row["end_tick"] / rate,
                     "service_seconds_measured_offline": None if missing else duration,
                     "service_seconds_reused_for_simulation": duration,
                     "prediction": historical._prediction_class(row), "input_status": row.get("status"),
                     "status": "FUTURE", "dispatch_seconds": None,
                     "availability_seconds_simulated": None, "wait_seconds_simulated": None})
    jobs.sort(key=lambda item: (item["arrival_seconds"], item["end_tick"]))
    events, output_events, pending = [], [], deque()
    for index, job in enumerate(jobs):
        heapq.heappush(events, (job["arrival_seconds"], 2, "arrival", index))
    if stop_at_seconds is not None:
        heapq.heappush(events, (historical._finite(stop_at_seconds, "STOP time"), -1, "stop", -1))
    if worker_loss_at_seconds is not None:
        heapq.heappush(events, (historical._finite(worker_loss_at_seconds, "loss time"), -1, "loss", -1))
    active, terminal, max_waiting = None, None, 0
    late_outputs = []

    def emit(index, now, prediction, cause):
        job = jobs[index]
        output_events.append({"availability_seconds_simulated": now,
                              "prediction": prediction, "cause": cause,
                              "start_tick": job["start_tick"], "end_tick": job["end_tick"],
                              "record_id": job["record_id"], "job_index": index})

    def dispatch(index, now):
        nonlocal active
        active = index
        job = jobs[index]
        job["status"] = "RUNNING"
        job["dispatch_seconds"] = now
        job["wait_seconds_simulated"] = now - job["arrival_seconds"]
        heapq.heappush(events, (now + job["service_seconds_reused_for_simulation"], 0, "complete", index))
        heapq.heappush(events, (now + client_timeout, -1, "timeout", index))
        heapq.heappush(events, (now + rpc_timeout, -1, "rpc", index))

    def terminate(now, reason, trigger):
        nonlocal terminal
        terminal = {"at_seconds_simulated": now, "reason": reason}
        if active is not None:
            jobs[active]["status"] = reason if active == trigger else "CANCELLED"
        while pending:
            jobs[pending.popleft()]["status"] = "CANCELLED"
        output_events.append({"availability_seconds_simulated": now, "prediction": None,
                              "cause": reason, "start_tick": None, "end_tick": None,
                              "record_id": jobs[0]["record_id"] if jobs else None, "job_index": None})

    while events:
        now, _, kind, index = heapq.heappop(events)
        if kind == "arrival":
            if terminal:
                jobs[index]["status"] = "SESSION_TERMINATED"
            elif active is None:
                dispatch(index, now)
            elif len(pending) >= queue_capacity:
                jobs[index]["status"] = "DROPPED_QUEUE_FULL"
                jobs[index]["availability_seconds_simulated"] = now
                emit(index, now, None, "DROPPED_QUEUE_FULL")
            else:
                jobs[index]["status"] = "QUEUED"
                pending.append(index)
                max_waiting = max(max_waiting, len(pending))
        elif kind == "complete":
            if terminal:
                if index == active:
                    late_outputs.append({"job_index": index, "at_seconds_simulated": now,
                                         "ignored": True, "reason": terminal["reason"]})
                    active = None
                continue
            if index != active:
                continue
            job = jobs[index]
            job["status"] = "DELIVERED" if job["prediction"] is not None else "UNAVAILABLE"
            job["availability_seconds_simulated"] = now
            emit(index, now, job["prediction"], job["status"])
            active = None
            if pending:
                dispatch(pending.popleft(), now)
        elif not terminal and kind in ("stop", "loss"):
            terminate(now, "STOP" if kind == "stop" else "WORKER_LOSS", active)
        elif not terminal and active == index and kind in ("timeout", "rpc"):
            terminate(now, "CLIENT_TIMEOUT" if kind == "timeout" else "RPC_TIMEOUT", index)
    output_events.sort(key=lambda row: row["availability_seconds_simulated"])
    return {"timing_basis": "simulated source-clock 1x using historical offline service; zero new measurements",
            "jobs": jobs, "events": output_events, "max_waiting": max_waiting,
            "max_active": int(any(job["dispatch_seconds"] is not None for job in jobs)),
            "terminal": terminal, "ignored_late_outputs": late_outputs,
            "status_counts": dict(Counter(job["status"] for job in jobs)),
            "wait_seconds_simulated": historical.distribution(job["wait_seconds_simulated"] for job in jobs
                                                               if job["wait_seconds_simulated"] is not None)}


def describe_episodes(episode_rows, temporal, events):
    """Add descriptive coverage without relabelling historical reactivations.

    'Any valid response' requires AFIB output availability inside the observed
    episode and overlapping input support, regardless of the previous state.
    A held AFIB state before onset may cover an episode with no new response;
    therefore response presence and temporal state coverage are separate.
    Episodes shorter than the one-second sample grid may have zero sample
    points: their coverage fraction is None, never automatically zero/normal.
    """
    rows = []
    for episode in episode_rows:
        start, end, rate = episode["observed_start_tick"], episode["observed_end_tick"], episode["ticks_per_second"]
        relevant = [event for event in events if event["prediction"] == "AFIB"
                    and event["start_tick"] is not None and event["end_tick"] is not None
                    and event["start_tick"] < end and event["end_tick"] > start
                    and start / rate <= event["availability_seconds_simulated"] < end / rate]
        first = relevant[0] if relevant else None
        samples = [sample for sample in temporal["samples"] if start <= sample["second"] * rate < end]
        states = Counter(sample["prediction"] for sample in samples)
        runs = []
        for sample in samples:
            if (runs and runs[-1]["state"] == sample["prediction"]
                    and runs[-1]["end_second_exclusive"] == sample["second"]):
                runs[-1]["end_second_exclusive"] = sample["second"] + 1
                runs[-1]["sample_count"] += 1
            else:
                runs.append({"start_second": sample["second"], "end_second_exclusive": sample["second"] + 1,
                             "sample_count": 1, "state": sample["prediction"]})
        total = sum(states.values())
        cohort = episode["onset_observed"] and not episode["preexisting_positive"]
        first_delay = first["availability_seconds_simulated"] - start / rate if first else None
        rows.append({"episode_id": episode["episode_id"], "record_id": episode["record_id"],
                     "group_id": episode["group_id"], "split": episode["split"],
                     "observed_start_tick": start, "observed_end_tick": end, "ticks_per_second": rate,
                     "duration_observed_seconds": episode["duration_observed_seconds"],
                     "onset_observed": episode["onset_observed"], "initial_present": episode["initial_present"],
                     "range_end_censored": episode["range_end_censored"],
                     "preexisting_positive": episode["preexisting_positive"],
                     "any_valid_afib_response": bool(relevant), "valid_afib_response_count": len(relevant),
                     "first_valid_afib_availability_seconds_simulated": first["availability_seconds_simulated"] if first else None,
                     "first_valid_afib_delay_seconds_simulated": first_delay,
                     "historical_new_activation": episode["detected_new_during_episode"],
                     "historical_new_activation_delay_seconds_simulated": episode["delay_seconds_simulated"],
                     "without_prior_positive_observed_onset_cohort": cohort,
                     "delay_no_prior_positive_seconds_simulated": first_delay if cohort else None,
                     "sample_count": total, "afib_positive_samples": states["AFIB"],
                     "n_samples": states["N"], "unavailable_samples": states[None],
                     "first_sample_second": samples[0]["second"] if samples else None,
                     "last_sample_second": samples[-1]["second"] if samples else None,
                     "contiguous_state_runs": runs,
                     "state_runs_basis": "Consecutive integer-second sample points inside the observed half-open episode; run end is last sample + 1, not an exact temporal integration or anatomical boundary.",
                     "afib_temporal_coverage": historical._ratio(states["AFIB"], total),
                     "n_temporal_fraction": historical._ratio(states["N"], total),
                     "unavailable_temporal_fraction": historical._ratio(states[None], total)})
    return rows


def descriptive_summary(rows):
    cohort = [row for row in rows if row["without_prior_positive_observed_onset_cohort"]]
    total = sum(row["sample_count"] for row in rows)
    positive = sum(row["afib_positive_samples"] for row in rows)
    return {"episode_count": len(rows),
            "any_valid_afib_response_count": sum(row["any_valid_afib_response"] for row in rows),
            "without_any_valid_afib_response_count": sum(not row["any_valid_afib_response"] for row in rows),
            "preexisting_positive_count": sum(row["preexisting_positive"] for row in rows),
            "historical_new_activation_count": sum(row["historical_new_activation"] for row in rows),
            "initial_or_unknown_onset_count": sum(not row["onset_observed"] for row in rows),
            "no_prior_positive_observed_onset_cohort_count": len(cohort),
            "no_prior_positive_detected_count": sum(row["any_valid_afib_response"] for row in cohort),
            "no_prior_positive_missed_count": sum(not row["any_valid_afib_response"] for row in cohort),
            "delay_no_prior_positive_seconds_simulated": historical.distribution(
                row["delay_no_prior_positive_seconds_simulated"] for row in cohort
                if row["delay_no_prior_positive_seconds_simulated"] is not None),
            "episode_grid_samples": total, "afib_positive_samples": positive,
            "n_samples": sum(row["n_samples"] for row in rows),
            "unavailable_samples": sum(row["unavailable_samples"] for row in rows),
            "afib_temporal_coverage": historical._ratio(positive, total),
            "zero_grid_sample_episodes": sum(row["sample_count"] == 0 for row in rows),
            "interpretation": "Descriptive response/state coverage; historical new activations are not episode sensitivity."}


def _identity(selected, original):
    for field in ("group_id", "split", "ticks_per_second", "channel", "source_ref", "signal_epoch_id", "clock_id", "epoch", "source_id"):
        if field in selected:
            _require(field in original and selected[field] == original[field], f"Prediction identity mismatch: {field}")
    _require(original.get("repeat", False) is False, "Technical repeats are not independent supports")


def evaluate(selection, annotations, predictions, strides=STRIDES, phase=0, *, require_native_equal=True):
    """No-side-effect evaluation of supplied saved rows; never reads any file.

    Parent verification must authenticate model/preparation/policy/output hashes
    before invoking this function. This layer verifies supports, source metadata,
    duplicate/repeat rejection and strict saved frontiers. Missing planned rows
    remain MISSING, contribute unavailable coverage and are never interpolated.
    """
    strides = tuple(strides)
    _require(bool(strides) and len(set(strides)) == len(strides), "Empty or duplicate stride set")
    for stride in strides:
        _policy(stride, phase)
    indexed = {}
    for row in predictions:
        key = (str(row["record_id"]), _integer(row["start_tick"], "start_tick"), _integer(row["end_tick"], "end_tick"))
        _require(key not in indexed, f"Duplicate saved support: {key}")
        _require(row.get("status") != "MISSING", "MISSING is generated from absence, not an existing output")
        _require(row.get("repeat", False) is False, "Technical repetition cannot enter evaluation")
        validated_frontier(row, require_native_equal=require_native_equal)
        indexed[key] = row
    by_split, seen_ranges = {}, set()
    for selected in selection:
        _require(selected["split"] in ("train", "validation"), "Only inherited MIT-BIH development selections are authorized")
        range_key = (str(selected["record_id"]), selected["start_tick"], selected["end_tick"])
        _require(range_key not in seen_ranges, "Duplicate selected range")
        seen_ranges.add(range_key)
        reference = historical._annotation_rows(annotations.get(str(selected["record_id"]), []))
        split = by_split.setdefault(selected["split"], {"policies": {str(stride): {"records": []} for stride in strides}})
        for stride in strides:
            rows = []
            supports = planned_windows(selected, stride, phase)
            for start, end in supports:
                original = indexed.get((str(selected["record_id"]), start, end))
                if original is not None:
                    _identity(selected, original)
                row = dict(original) if original is not None else {"status": "MISSING", "predicted_class": None}
                row.update({"record_id": str(selected["record_id"]), "group_id": selected["group_id"],
                            "split": selected["split"], "start_tick": start, "end_tick": end,
                            "ticks_per_second": selected.get("ticks_per_second", 360)})
                row["reference"] = historical.window_reference(start, end, reference)
                rows.append(row)
            queue = simulate_queue(rows, stride, phase=phase, require_native_equal=require_native_equal)
            episodes = historical.episode_metrics(selected, reference, queue["events"], stride)
            temporal = historical.temporal_metrics(selected, reference, queue["events"], stride)
            descriptions = describe_episodes(episodes, temporal, queue["events"])
            last_end = supports[-1][1] if supports else None
            record = {"record_id": str(selected["record_id"]), "group_id": selected["group_id"],
                      "selection": dict(selected), "windows": historical._window_summary(rows), "window_rows": rows,
                      "temporal": temporal, "episode_rows": episodes, "episodes": historical._episode_summary(episodes),
                      "queue": queue, "episode_descriptive_rows": descriptions,
                      "episode_descriptives": descriptive_summary(descriptions),
                      "last_full_end_tick": last_end,
                      "terminal_tail_seconds": (selected["end_tick"] - last_end) / selected.get("ticks_per_second", 360) if last_end is not None else None}
            split["policies"][str(stride)]["records"].append(record)
    for split_name, split in by_split.items():
        for stride, policy in split["policies"].items():
            records = policy["records"]
            episodes = [row for record in records for row in record["episode_rows"]]
            descriptions = [row for record in records for row in record["episode_descriptive_rows"]]
            policy.update({"stride_seconds": int(stride), "context_seconds": CONTEXT_SECONDS, "phase_seconds": phase,
                           "record_count": len(records), "group_count": len({row["group_id"] for row in records}),
                           "windows": historical._window_summary([row for record in records for row in record["window_rows"]]),
                           "temporal": historical._temporal_summary(records), "episodes": historical._episode_summary(episodes),
                           "episode_rows": episodes, "runtime": historical._runtime_summary(records), "groups": {},
                           "episode_descriptive_rows": descriptions, "episode_descriptives": descriptive_summary(descriptions)})
            for group_id in sorted({row["group_id"] for row in records}):
                group_records = [row for row in records if row["group_id"] == group_id]
                group_descriptions = [row for record in group_records for row in record["episode_descriptive_rows"]]
                policy["groups"][group_id] = {"record_ids": [row["record_id"] for row in group_records],
                                              "windows": historical._window_summary([row for record in group_records for row in record["window_rows"]]),
                                              "temporal": historical._temporal_summary(group_records),
                                              "episodes": historical._episode_summary([row for record in group_records for row in record["episode_rows"]]),
                                              "episode_descriptive_rows": group_descriptions,
                                              "episode_descriptives": descriptive_summary(group_descriptions)}
        split["comparisons"] = {}
        if "10" in split["policies"]:
            for stride in ("2", "1"):
                if stride in split["policies"]:
                    comparison = historical.compare_policies(split["policies"]["10"], split["policies"][stride])
                    if split_name != "validation":
                        comparison["decision"] = "diagnostic_only_no_policy_selection"
                    split["comparisons"][stride] = comparison
    return {"schema_version": "e4a2-cadence-evaluation/1.0",
            "analysis_type": "Exploratory post-E4-A reuse of already known validation predictions",
            "timing_basis": "historical offline service reused; queue/availability/delays simulated; no new measurements",
            "model_forwards": 0, "context_seconds": CONTEXT_SECONDS, "strides_seconds": list(strides), "phase_seconds": phase,
            "grid_definition": "start=k*stride*ticks_per_second; end=start+10*ticks_per_second; original clock",
            "temporal_grid_seconds": 1, "state_expiry_seconds": "stride + 8 after availability",
            "historical_field_notes": {"abstained": "Legacy field counts UNAVAILABLE; here may represent technical failure, not confidence abstention.",
                                       "comparisons": "Original conservative criterion for historical 10/2/1 only; does not select E4-A2 compromise.",
                                       "runtime_measured": "Field names retained for parity; observations were measured in E4-A, not here."},
            "range_end_rule": "Score state only before selected end; retain late last-window completions separately.",
            "by_split": by_split}


def assert_historical_parity(new, old, *, atol=1e-9, rtol=1e-12):
    """Assert scored historical values, without comparing added A2 descriptors.

    Integer/categorical values match exactly; only non-integer numerical timing
    values receive the explicitly supplied absolute/relative tolerances. No
    changed score or missing support is reconciled by this comparison.
    """
    checked = 0
    def compare(left, right, path):
        nonlocal checked
        if isinstance(right, dict):
            _require(isinstance(left, dict), f"Parity object differs: {path}")
            for key, value in right.items():
                _require(key in left, f"Parity key missing: {path}.{key}")
                compare(left[key], value, f"{path}.{key}")
        elif isinstance(right, list):
            _require(isinstance(left, list) and len(left) == len(right), f"Parity list differs: {path}")
            for index, value in enumerate(right):
                compare(left[index], value, f"{path}[{index}]")
        elif isinstance(right, float):
            _require(isinstance(left, (int, float)) and not isinstance(left, bool)
                     and math.isclose(left, right, abs_tol=atol, rel_tol=rtol),
                     f"Parity floating value differs: {path}")
            checked += 1
        else:
            _require(type(left) is type(right) and left == right, f"Parity exact value differs: {path}")
            checked += 1
    for split_name, previous in old["by_split"].items():
        current = new["by_split"][split_name]
        for stride in map(str, HISTORICAL_STRIDES):
            for field in ("windows", "temporal", "episodes", "episode_rows", "runtime", "groups"):
                compare(current["policies"][stride][field], previous["policies"][stride][field], f"{split_name}.{stride}.{field}")
            new_records = current["policies"][stride]["records"]
            old_records = previous["policies"][stride]["records"]
            _require(len(new_records) == len(old_records), f"Parity record count differs: {split_name}.{stride}")
            for index, old_record in enumerate(old_records):
                new_record = new_records[index]
                path = f"{split_name}.{stride}.records[{index}]"
                for field in ("record_id", "group_id", "selection", "windows", "window_rows",
                              "temporal", "episode_rows", "episodes"):
                    compare(new_record[field], old_record[field], f"{path}.{field}")
                # Only the explanatory timing text changes. Jobs, exact supports,
                # state events, ordering, terminal statuses and waits must match.
                old_queue = {key: value for key, value in old_record["queue"].items() if key != "timing_basis"}
                compare(new_record["queue"], old_queue, f"{path}.queue")
        compare(current["comparisons"], previous["comparisons"], f"{split_name}.comparisons")
    return {"status": "PASS", "checked_scalar_values": checked, "atol": atol, "rtol": rtol,
            "historical_strides": list(HISTORICAL_STRIDES), "new_model_forwards": 0}
