"""Frozen E4-A scoring of already computed outputs; never reads signals/models.

All availability, queue and episode-delay values below are SIMULATIONS on the
original signal clock using individually measured offline service durations.
They are not browser latency or independent clinical validation. Annotations
are consumed only here, after inference. Temporal metrics use the same integer
second sample points for all policies, including warm-up and missing outputs.
"""
from __future__ import annotations

from collections import Counter, deque
import heapq
import math
import statistics


STRIDES = (10, 2, 1)
CONTEXT_SECONDS = 10
QUEUE_WAITING_CAPACITY = 8
CLIENT_TIMEOUT_SECONDS = 8.0
RPC_TIMEOUT_SECONDS = 30.0
CLASSES = ("N", "AFIB")


def _finite(value, name):
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative")
    return value


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def distribution(values):
    """Linear-interpolation quantiles; zero samples are explicitly unavailable."""
    values = sorted(float(value) for value in values)
    if not values:
        return {"n": 0, "p50": None, "p95": None, "max": None, "sum": 0.0}
    def quantile(probability):
        position = (len(values) - 1) * probability
        lower = math.floor(position)
        upper = math.ceil(position)
        return values[lower] + (values[upper] - values[lower]) * (position - lower)
    return {"n": len(values), "p50": quantile(.5), "p95": quantile(.95),
            "max": values[-1], "sum": sum(values)}


def planned_windows(selection, stride_seconds):
    """Full half-open windows on the original zero-anchored integer tick grid."""
    if stride_seconds not in STRIDES:
        raise ValueError("E4 only authorizes strides 10, 2 and 1 seconds")
    rate = int(selection.get("ticks_per_second", 360))
    start, end = int(selection["start_tick"]), int(selection["end_tick"])
    if rate <= 0 or start < 0 or end <= start:
        raise ValueError("Invalid selection range or clock")
    context, stride = CONTEXT_SECONDS * rate, stride_seconds * rate
    first_end = ((start + context + stride - 1) // stride) * stride
    return [(tick - context, tick) for tick in range(first_end, end + 1, stride)]


def _annotation_rows(annotations):
    rows = sorted((dict(row) for row in annotations), key=lambda row: row["start_tick"])
    previous_end = -1
    for row in rows:
        row["start_tick"], row["end_tick"] = int(row["start_tick"]), int(row["end_tick"])
        if row["start_tick"] < previous_end or row["end_tick"] <= row["start_tick"]:
            raise ValueError("Reference intervals must be nonoverlapping and nonempty")
        row["original_label"] = row.get("label")
        label = str(row["original_label"]).lstrip("(") if row["original_label"] is not None else "UNKNOWN"
        row["label"] = "UNKNOWN" if not label or label.upper() in ("UNKNOWN", "NONE") else label
        previous_end = row["end_tick"]
    return rows


def window_reference(start_tick, end_tick, annotations):
    durations = Counter()
    for row in annotations:
        amount = min(end_tick, row["end_tick"]) - max(start_tick, row["start_tick"])
        if amount > 0:
            durations[row["label"]] += amount
    unknown = end_tick - start_tick - sum(durations.values())
    if unknown < 0:
        raise ValueError("Reference intervals overlap")
    durations["UNKNOWN"] += unknown
    durations = {key: value for key, value in sorted(durations.items()) if value}
    label = next(iter(durations)) if len(durations) == 1 else "MIXED"
    return {"label": label, "duration_ticks_by_label": durations,
            "fractions_by_label": {key: value / (end_tick - start_tick)
                                   for key, value in durations.items()}}


def _prediction_class(row):
    value = row.get("predicted_class")
    return value if row.get("status") == "COMPLETED" and value in CLASSES else None


def simulate_queue(predictions, stride_seconds, *, queue_capacity=QUEUE_WAITING_CAPACITY,
                   client_timeout=CLIENT_TIMEOUT_SECONDS, rpc_timeout=RPC_TIMEOUT_SECONDS,
                   stop_at_seconds=None, worker_loss_at_seconds=None):
    """Single worker, bounded FIFO, source-speed 1x; no actual sleeping/inference.

    Frontend deadline starts when a window is popped for dispatch, not at queue
    entry. Timeout/STOP/worker loss invalidates the whole simulated session;
    queued and later windows are unavailable. An in-flight late completion is
    retained as an ignored event. Future data frontier is never backdated.
    """
    if stride_seconds not in STRIDES or queue_capacity < 0:
        raise ValueError("Invalid simulation policy")
    client_timeout = _finite(client_timeout, "client timeout")
    rpc_timeout = _finite(rpc_timeout, "RPC timeout")
    jobs = []
    for row in predictions:
        rate = int(row.get("ticks_per_second", 360))
        frontier = int(row.get("causalfrontier_tick", row.get("causal_frontier_tick", row["end_tick"])))
        if rate <= 0 or frontier < int(row["end_tick"]):
            raise ValueError("Causal frontier cannot precede the complete window")
        duration = _finite(row.get("timing", {}).get("total_seconds", 0), "service time")
        jobs.append({"record_id": row["record_id"], "start_tick": int(row["start_tick"]),
                     "end_tick": int(row["end_tick"]), "arrival_seconds": frontier / rate,
                     "nominal_end_seconds": int(row["end_tick"]) / rate,
                     "service_seconds_measured_offline": duration,
                     "prediction": _prediction_class(row), "input_status": row.get("status"),
                     "status": "FUTURE", "dispatch_seconds": None,
                     "availability_seconds_simulated": None, "wait_seconds_simulated": None})
    jobs.sort(key=lambda item: (item["arrival_seconds"], item["end_tick"]))
    events, output_events, pending = [], [], deque()
    for index, job in enumerate(jobs):
        heapq.heappush(events, (job["arrival_seconds"], 2, "arrival", index))
    if stop_at_seconds is not None:
        heapq.heappush(events, (_finite(stop_at_seconds, "STOP time"), -1, "stop", -1))
    if worker_loss_at_seconds is not None:
        heapq.heappush(events, (_finite(worker_loss_at_seconds, "loss time"), -1, "loss", -1))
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
        heapq.heappush(events, (now + job["service_seconds_measured_offline"], 0, "complete", index))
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
    return {"timing_basis": "simulated source-clock 1x using measured offline service",
            "jobs": jobs, "events": output_events, "max_waiting": max_waiting,
            "max_active": int(any(job["dispatch_seconds"] is not None for job in jobs)),
            "terminal": terminal, "ignored_late_outputs": late_outputs,
            "status_counts": dict(Counter(job["status"] for job in jobs)),
            "wait_seconds_simulated": distribution(job["wait_seconds_simulated"] for job in jobs
                                                     if job["wait_seconds_simulated"] is not None)}


def state_at(events, time_seconds, stride_seconds, *, strictly_before=False):
    event = None
    for candidate in events:
        instant = candidate["availability_seconds_simulated"]
        if instant > time_seconds or (strictly_before and instant == time_seconds):
            break
        event = candidate
    if event is None or time_seconds >= event["availability_seconds_simulated"] + stride_seconds + CLIENT_TIMEOUT_SECONDS:
        return None
    return event["prediction"]


def _label_at(annotations, tick):
    for row in annotations:
        if row["start_tick"] <= tick < row["end_tick"]:
            return row["label"]
    return "UNKNOWN"


def temporal_metrics(selection, annotations, events, stride_seconds):
    rate = int(selection.get("ticks_per_second", 360))
    first_second = math.ceil(selection["start_tick"] / rate)
    last_second = math.ceil(selection["end_tick"] / rate)
    supports, coverage, positives = Counter(), Counter(), Counter()
    false_runs, oscillations, unavailable_runs = 0, 0, 0
    previous, previous_false, previous_missing = None, False, False
    samples = []
    for second in range(first_second, last_second):
        reference = _label_at(annotations, second * rate)
        prediction = state_at(events, second, stride_seconds)
        supports[reference] += 1
        coverage[reference] += int(prediction is not None)
        positives[reference] += int(prediction == "AFIB")
        false_positive = reference == "N" and prediction == "AFIB"
        missing = prediction is None
        false_runs += int(false_positive and not previous_false)
        unavailable_runs += int(missing and not previous_missing)
        oscillations += int(previous in CLASSES and prediction in CLASSES and prediction != previous)
        samples.append({"second": second, "reference": reference, "prediction": prediction})
        previous, previous_false, previous_missing = prediction, false_positive, missing
    return {"basis": "integer original-second sample points in selected half-open range",
            "sample_count": sum(supports.values()), "reference_samples": dict(supports),
            "available_samples_by_reference": dict(coverage),
            "positive_samples_by_reference": dict(positives),
            "available_samples": sum(coverage.values()), "unavailable_samples": sum(supports.values()) - sum(coverage.values()),
            "coverage": _ratio(sum(coverage.values()), sum(supports.values())),
            "positive_on_n_samples": positives["N"], "n_samples": supports["N"],
            "positive_burden_n": _ratio(positives["N"], supports["N"]),
            "false_alert_runs_on_n": false_runs,
            "false_alert_runs_per_hour_n": _ratio(false_runs * 3600, supports["N"]),
            "afib_samples": supports["AFIB"],
            "afib_negative_samples": coverage["AFIB"] - positives["AFIB"],
            "afib_unavailable_samples": supports["AFIB"] - coverage["AFIB"],
            "afib_uncovered_or_negative_samples": supports["AFIB"] - positives["AFIB"],
            "class_oscillations": oscillations, "unavailable_runs": unavailable_runs,
            "samples": samples}


def episode_metrics(selection, annotations, events, stride_seconds):
    rate = int(selection.get("ticks_per_second", 360))
    range_start, range_end = selection["start_tick"], selection["end_tick"]
    episodes = []
    for row in annotations:
        if row["label"] != "AFIB" or row["end_tick"] <= range_start or row["start_tick"] >= range_end:
            continue
        start, end = max(row["start_tick"], range_start), min(row["end_tick"], range_end)
        original_start = int(row.get("original_start_tick", row["start_tick"]))
        original_end = int(row.get("original_end_tick", row["end_tick"]))
        start_seconds, end_seconds = start / rate, end / rate
        initial = original_start <= range_start or row.get("left_censored", False)
        right_censored = original_end >= range_end or row.get("right_censored", False)
        prior = _label_at(annotations, original_start - 1) if original_start > 0 else "UNKNOWN"
        onset_observed = not initial and prior != "UNKNOWN"
        preexisting = state_at(events, start_seconds, stride_seconds, strictly_before=True) == "AFIB"
        candidates, late = [], []
        for index, event in enumerate(events):
            availability = event["availability_seconds_simulated"]
            if event["prediction"] != "AFIB" or event["start_tick"] is None:
                continue
            if event["start_tick"] >= row["end_tick"] or event["end_tick"] <= row["start_tick"]:
                continue
            # A continuing positive state is not a new detection after onset.
            is_new = state_at(events[:index], availability, stride_seconds) != "AFIB"
            if start_seconds <= availability < end_seconds and is_new:
                candidates.append(event)
            elif end_seconds <= availability <= end_seconds + CONTEXT_SECONDS and is_new:
                late.append(event)
        detected = candidates[0] if candidates else None
        following = _label_at(annotations, row["end_tick"])
        recovery = None
        recovery_preexisting_n = state_at(events, end_seconds, stride_seconds, strictly_before=True) == "N"
        if not right_censored and following == "N":
            next_end = range_end
            for following_row in annotations:
                if following_row["start_tick"] <= row["end_tick"] < following_row["end_tick"]:
                    next_end = min(next_end, following_row["end_tick"])
                    break
            recovery = next((event for index, event in enumerate(events)
                             if event["prediction"] == "N" and event["start_tick"] is not None
                             and event["end_tick"] > row["end_tick"]
                             and state_at(events[:index], event["availability_seconds_simulated"], stride_seconds) != "N"
                             and row["end_tick"] / rate <= event["availability_seconds_simulated"] < next_end / rate), None)
        result = {"episode_id": f"{selection['record_id']}:{original_start}:{original_end}",
                  "record_id": selection["record_id"], "group_id": selection["group_id"],
                  "split": selection["split"], "reference_start_tick": original_start,
                  "reference_end_tick": original_end, "observed_start_tick": start,
                  "observed_end_tick": end, "ticks_per_second": rate,
                  "duration_observed_seconds": (end - start) / rate,
                  "initial_present": initial, "onset_observed": onset_observed,
                  "preceding_reference": prior, "following_reference": following,
                  "range_end_censored": right_censored,
                  "shorter_than_context": end - start < CONTEXT_SECONDS * rate,
                  "preexisting_positive": preexisting, "detected_new_during_episode": bool(detected),
                  "missed_new_detection": not bool(detected),
                  "late_new_detection": bool(late) and not bool(detected),
                  "first_availability_seconds_simulated": detected["availability_seconds_simulated"] if detected else None,
                  "delay_seconds_simulated": detected["availability_seconds_simulated"] - start_seconds if detected else None,
                  "nominal_window_delay_seconds": detected["end_tick"] / rate - start_seconds if detected else None,
                  "late_delay_seconds_simulated": late[0]["availability_seconds_simulated"] - start_seconds if late and not detected else None,
                  "recovery_applicable": not right_censored and following == "N",
                  "recovery_preexisting_n": recovery_preexisting_n,
                  "recovery_delay_seconds_simulated": recovery["availability_seconds_simulated"] - row["end_tick"] / rate if recovery else None,
                  "recovery_missed": following == "N" and not right_censored and recovery is None}
        episodes.append(result)
    return episodes


def confusion_metrics(rows):
    matrix = [[0, 0], [0, 0]]
    for row in rows:
        label, prediction = row["reference"]["label"], _prediction_class(row)
        if label in CLASSES and prediction in CLASSES:
            matrix[CLASSES.index(label)][CLASSES.index(prediction)] += 1
    tn, fp = matrix[0]
    fn, tp = matrix[1]
    total = tn + fp + fn + tp
    f1_n = _ratio(2 * tn, 2 * tn + fp + fn)
    f1_afib = _ratio(2 * tp, 2 * tp + fp + fn)
    return {"class_order": list(CLASSES), "confusion": matrix, "n_scored": total,
            "macro_f1": ((f1_n or 0) + (f1_afib or 0)) / 2 if total else None,
            "f1_n": f1_n, "f1_afib": f1_afib, "afib_precision": _ratio(tp, tp + fp),
            "afib_recall": _ratio(tp, tp + fn), "specificity": _ratio(tn, tn + fp),
            "accuracy": _ratio(tn + tp, total)}


def _window_summary(rows):
    eligible = [row for row in rows if row["reference"]["label"] in CLASSES]
    classified = [row for row in rows if _prediction_class(row) is not None]
    return {"planned_full": len(rows), "classified": len(classified),
            "unavailable": len(rows) - len(classified),
            "failed": sum(row.get("status") in ("FAILED", "ERROR") for row in rows),
            "abstained": sum(row.get("status") == "UNAVAILABLE" for row in rows),
            "missing": sum(row.get("status") == "MISSING" for row in rows),
            "pending": sum(row.get("status") in ("PENDING", "RUNNING", "RESERVED") for row in rows),
            "status_counts": dict(Counter(row.get("status", "MISSING") for row in rows)),
            "reference_support": dict(Counter(row["reference"]["label"] for row in rows)),
            "eligible_pure_n_afib": len(eligible),
            "eligible_classified": sum(_prediction_class(row) is not None for row in eligible),
            "effective_eligible_coverage": _ratio(sum(_prediction_class(row) is not None for row in eligible), len(eligible)),
            **confusion_metrics(rows)}


def _episode_summary(rows):
    observed = [row for row in rows if row["onset_observed"]]
    return {"total": len(rows), "onset_observed": len(observed),
            "initial_or_unknown_onset": len(rows) - len(observed),
            "range_end_censored": sum(row["range_end_censored"] for row in rows),
            "preexisting_positive": sum(row["preexisting_positive"] for row in rows),
            "detected_new": sum(row["detected_new_during_episode"] for row in rows),
            "missed_new": sum(row["missed_new_detection"] for row in rows),
            "missed_observed_onset": sum(row["missed_new_detection"] for row in observed),
            "late": sum(row["late_new_detection"] for row in rows),
            "onset_delay_seconds_simulated": distribution(row["delay_seconds_simulated"] for row in observed
                                                          if row["delay_seconds_simulated"] is not None),
            "afib_group_count": len({row["group_id"] for row in rows})}


def _temporal_summary(records):
    supports, available, positives = Counter(), Counter(), Counter()
    numeric = Counter()
    for record in records:
        row = record["temporal"]
        supports.update(row["reference_samples"])
        available.update(row["available_samples_by_reference"])
        positives.update(row["positive_samples_by_reference"])
        for field in ("sample_count", "available_samples", "unavailable_samples", "false_alert_runs_on_n",
                      "class_oscillations", "unavailable_runs", "afib_negative_samples", "afib_unavailable_samples"):
            numeric[field] += row[field]
    return {**dict(numeric), "reference_samples": dict(supports),
            "available_samples_by_reference": dict(available), "positive_samples_by_reference": dict(positives),
            "coverage": _ratio(numeric["available_samples"], numeric["sample_count"]),
            "n_samples": supports["N"], "positive_on_n_samples": positives["N"],
            "positive_burden_n": _ratio(positives["N"], supports["N"]),
            "false_alert_runs_per_hour_n": _ratio(numeric["false_alert_runs_on_n"] * 3600, supports["N"]),
            "afib_samples": supports["AFIB"],
            "afib_uncovered_or_negative_samples": supports["AFIB"] - positives["AFIB"]}


def _runtime_summary(records):
    rows = [row for record in records for row in record["window_rows"]]
    measured = [row for row in rows if row.get("timing", {}).get("total_seconds") is not None]
    statuses = Counter()
    for record in records:
        statuses.update(record["queue"]["status_counts"])
    return {"service_basis": "measured offline once per unique window; reused across policies",
            "service_seconds_measured": distribution(row["timing"]["total_seconds"] for row in measured),
            "preparation_seconds_measured": distribution(row["timing"]["preparation_seconds"] for row in measured
                                                         if "preparation_seconds" in row["timing"]),
            "member_seconds_measured": distribution(duration for row in measured
                                                    for duration in row["timing"].get("member_inference_seconds", [])),
            "queue_wait_seconds_simulated": distribution(job["wait_seconds_simulated"] for record in records
                                                         for job in record["queue"]["jobs"] if job["wait_seconds_simulated"] is not None),
            "queue_max_waiting_simulated": max((record["queue"]["max_waiting"] for record in records), default=0),
            "simulated_job_status_counts": dict(statuses),
            "simulated_terminal_sessions": sum(record["queue"]["terminal"] is not None for record in records),
            "simulated_ignored_late_outputs": sum(len(record["queue"]["ignored_late_outputs"]) for record in records)}


def compare_policies(reference, candidate):
    left = {row["episode_id"]: row for row in reference["episode_rows"] if row["onset_observed"]}
    right = {row["episode_id"]: row for row in candidate["episode_rows"] if row["onset_observed"]}
    matched, gained, lost = [], [], []
    for identifier in sorted(set(left) & set(right)):
        before, after = left[identifier], right[identifier]
        a, b = before["delay_seconds_simulated"], after["delay_seconds_simulated"]
        if a is not None and b is not None:
            matched.append({"episode_id": identifier, "reference_seconds": a, "candidate_seconds": b,
                            "reduction_seconds": a - b})
        elif a is None and b is not None:
            gained.append(identifier)
        elif a is not None and b is None:
            lost.append(identifier)
    # Missing N or onset cohorts cannot establish a favorable candidate.
    complete_cohorts = bool(matched) and reference["temporal"]["n_samples"] > 0 and candidate["temporal"]["n_samples"] > 0
    deterioration = []
    if candidate["temporal"]["available_samples"] < reference["temporal"]["available_samples"]:
        deterioration.append("temporal_coverage")
    old_coverage = reference["windows"]["effective_eligible_coverage"]
    new_coverage = candidate["windows"]["effective_eligible_coverage"]
    if old_coverage is not None and (new_coverage is None or new_coverage < old_coverage):
        deterioration.append("eligible_window_coverage")
    if candidate["episodes"]["missed_new"] > reference["episodes"]["missed_new"] or lost:
        deterioration.append("missed_or_lost_episodes")
    if candidate["temporal"]["false_alert_runs_on_n"] > reference["temporal"]["false_alert_runs_on_n"]:
        deterioration.append("false_alert_runs_on_n")
    if candidate["temporal"]["positive_on_n_samples"] > reference["temporal"]["positive_on_n_samples"]:
        deterioration.append("positive_burden_n")
    cost_fit = (candidate["runtime"]["queue_max_waiting_simulated"] <= QUEUE_WAITING_CAPACITY
                and candidate["runtime"]["simulated_terminal_sessions"] == 0
                and not candidate["runtime"]["simulated_job_status_counts"].get("DROPPED_QUEUE_FULL", 0))
    reductions = [row["reduction_seconds"] for row in matched]
    improved = bool(reductions) and statistics.median(reductions) > 0 and all(value >= 0 for value in reductions)
    favorable = complete_cohorts and improved and not deterioration and cost_fit
    return {"matched_onset_episodes": matched, "gained_episode_ids": gained, "lost_episode_ids": lost,
            "matched_delay_reduction_seconds_simulated": distribution(reductions),
            "deterioration": deterioration, "cost_fit_in_simulation": cost_fit,
            "decision": "candidate_for_E4B_review_only" if favorable else "keep_10s_reference" if deterioration or not cost_fit else "inconclusive_keep_10s_reference",
            "independent_validation": False,
            "limitation": "Reused development data; few AFIB participants; no application policy is changed."}


def evaluate(selection, annotations, predictions):
    """Evaluate all policies without training, raw reads, network or app changes."""
    indexed = {}
    for row in predictions:
        key = (str(row["record_id"]), int(row["start_tick"]), int(row["end_tick"]))
        if key in indexed:
            raise ValueError(f"Duplicate unique-window prediction: {key}")
        indexed[key] = row
    by_split = {}
    seen_ranges = set()
    for selected in selection:
        if selected["split"] not in ("train", "validation", "device"):
            raise ValueError("E4 evaluator refuses reserved or excluded splits")
        range_key = (str(selected["record_id"]), selected["start_tick"], selected["end_tick"])
        if range_key in seen_ranges:
            raise ValueError("Duplicate selected range")
        seen_ranges.add(range_key)
        reference = _annotation_rows(annotations.get(str(selected["record_id"]), []))
        split = by_split.setdefault(selected["split"], {"policies": {str(stride): {"records": []} for stride in STRIDES}})
        for stride in STRIDES:
            rows = []
            for start, end in planned_windows(selected, stride):
                original = indexed.get((str(selected["record_id"]), start, end))
                if original is not None:
                    for field in ("group_id", "split", "ticks_per_second", "channel", "epoch", "source_id"):
                        if field in selected and field in original and selected[field] != original[field]:
                            raise ValueError(f"Prediction provenance mismatch: {field}")
                row = dict(original) if original is not None else {"status": "MISSING", "predicted_class": None}
                row.update({"record_id": str(selected["record_id"]), "group_id": selected["group_id"],
                            "split": selected["split"], "start_tick": start, "end_tick": end,
                            "ticks_per_second": selected.get("ticks_per_second", 360)})
                row["reference"] = window_reference(start, end, reference)
                rows.append(row)
            queue = simulate_queue(rows, stride)
            episodes = episode_metrics(selected, reference, queue["events"], stride)
            record = {"record_id": str(selected["record_id"]), "group_id": selected["group_id"],
                      "selection": dict(selected), "windows": _window_summary(rows), "window_rows": rows,
                      "temporal": temporal_metrics(selected, reference, queue["events"], stride),
                      "episode_rows": episodes, "episodes": _episode_summary(episodes), "queue": queue}
            split["policies"][str(stride)]["records"].append(record)
    for split_name, split in by_split.items():
        for stride, policy in split["policies"].items():
            records = policy["records"]
            episodes = [row for record in records for row in record["episode_rows"]]
            policy.update({"stride_seconds": int(stride), "context_seconds": CONTEXT_SECONDS,
                           "record_count": len(records), "group_count": len({row["group_id"] for row in records}),
                           "windows": _window_summary([row for record in records for row in record["window_rows"]]),
                           "temporal": _temporal_summary(records), "episodes": _episode_summary(episodes),
                           "episode_rows": episodes, "runtime": _runtime_summary(records), "groups": {}})
            for group_id in sorted({row["group_id"] for row in records}):
                group_records = [row for row in records if row["group_id"] == group_id]
                policy["groups"][group_id] = {"record_ids": [row["record_id"] for row in group_records],
                                              "windows": _window_summary([row for record in group_records for row in record["window_rows"]]),
                                              "temporal": _temporal_summary(group_records),
                                              "episodes": _episode_summary([row for record in group_records for row in record["episode_rows"]])}
        split["comparisons"] = {stride: compare_policies(split["policies"]["10"], split["policies"][stride]) for stride in ("2", "1")}
        if split_name != "validation":
            for comparison in split["comparisons"].values():
                comparison["decision"] = "diagnostic_only_no_policy_selection"
    return {"schema_version": "e4-cadence-evaluation/1.0", "timing_basis": "offline measured service + simulated causal source-clock availability",
            "context_seconds": CONTEXT_SECONDS, "strides_seconds": list(STRIDES),
            "temporal_grid_seconds": 1, "state_expiry_seconds": "stride + 8 after availability",
            "range_end_rule": "Score state only before selected end; retain late last-window completions separately.",
            "by_split": by_split}
