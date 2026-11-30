"""E4-C3 causal publication analysis from archived decisions, without a predictor.

A decision exists at its support END. Ideal availability is simulated offline;
processing durations are never added to these clocks. All intervals are [a,b).
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Any, Iterable

POST_EPISODE_HORIZON_SECONDS = 10
PROFILES = ((10, 10), (10, 5), (7, 5), (5, 5))


def _bounds(record: dict) -> tuple[int, int, int]:
    start = int(record.get("start_tick", 0))
    end = int(record["end_tick"])
    fs = int(record.get("ticks_per_second", record.get("fs", 0)))
    if fs <= 0 or start != 0 or end <= start:
        raise ValueError("Expected positive original-clock record starting at zero")
    return start, end, fs


def canonical_rhythm(label: Any) -> str | None:
    """Only original RHYTHM annotation strings map to the binary reference.

    Plain N is not accepted: it may be a beat morphology annotation.
    """
    if label == "(N":
        return "N"
    if label == "(AFIB":
        return "AFIB"
    return None


def reference_intervals(record: dict) -> list[dict]:
    """Validate disjoint reference intervals; explicitly retain unknown gaps."""
    start, end, _ = _bounds(record)
    items = sorted(record.get("rhythm_intervals", []), key=lambda x: x["start_tick"])
    result: list[dict] = []
    cursor = start
    for item in items:
        a, b = int(item["start_tick"]), int(item["end_tick"])
        if a < cursor or b <= a or b > end:
            raise ValueError("Overlapping, empty or out-of-record rhythm interval")
        if a > cursor:
            result.append({"start_tick": cursor, "end_tick": a, "label": None})
        result.append({"start_tick": a, "end_tick": b, "label": item.get("label")})
        cursor = b
    if cursor < end:
        result.append({"start_tick": cursor, "end_tick": end, "label": None})
    merged: list[dict] = []
    for item in result:
        if merged and merged[-1]["end_tick"] == item["start_tick"] and merged[-1]["label"] == item["label"]:
            merged[-1]["end_tick"] = item["end_tick"]
        else:
            merged.append(dict(item))
    return merged


def scheduled_ends(record: dict, length_seconds: int, stride_seconds: int) -> list[int]:
    _, end, fs = _bounds(record)
    if (length_seconds, stride_seconds) not in PROFILES:
        raise ValueError("Unsupported preregistered temporal profile")
    first = 5 * fs if length_seconds == 5 else 10 * fs
    return list(range(first, end + 1, stride_seconds * fs))


def state_trace(record: dict, decisions: Iterable[dict], length_seconds: int,
                stride_seconds: int = 5) -> dict:
    """Publish each scheduled output until next scheduled close or EOF.

    Missing/failed outputs introduce unavailable, even if a previous output was
    AFIB. A 10/10 profile is derived by selecting cached 10-second supports.
    Input rows contain ``analysis_prediction`` (N/AFIB/None), never a fallback N.
    """
    start, eof, fs = _bounds(record)
    ends = scheduled_ends(record, length_seconds, stride_seconds)
    scheduled = set(ends)
    rows: dict[int, dict] = {}
    for row in decisions:
        if int(row["length_seconds"]) != length_seconds:
            continue
        close = int(row["end_tick"])
        if stride_seconds == 10 and close % (10 * fs):
            continue
        if close not in scheduled:
            raise ValueError("Decision end outside the preregistered schedule")
        if close in rows:
            raise ValueError("Duplicate temporal decision")
        if int(row["start_tick"]) != close - length_seconds * fs:
            raise ValueError("Wrong temporal support duration")
        pred = row.get("analysis_prediction")
        if pred not in ("N", "AFIB", None):
            raise ValueError("Unexpected published state")
        rows[close] = row
    intervals: list[dict] = []
    if not ends:
        intervals.append({"start_tick": start, "end_tick": eof,
                          "state": None, "reason": "warmup"})
    elif ends[0] > start:
        intervals.append({"start_tick": start, "end_tick": ends[0],
                          "state": None, "reason": "warmup"})
    events = []
    previous = None
    for i, close in enumerate(ends):
        row = rows.get(close)
        state = row.get("analysis_prediction") if row else None
        reason = "published" if state is not None else (
            row.get("analysis_unavailable_reason", "unavailable") if row else "missing_scheduled_operation")
        event = {"tick": close, "state": state, "previous_state": previous,
                 "new_afib_activation": state == "AFIB" and previous in ("N", None),
                 "job_id": row.get("job_id") if row else None,
                 "reason": reason}
        events.append(event)
        next_close = ends[i + 1] if i + 1 < len(ends) else close + stride_seconds * fs
        stop = min(next_close, eof)
        if stop > close:
            intervals.append({"start_tick": close, "end_tick": stop,
                              "state": state, "reason": reason, "decision_tick": close})
        previous = state
    if sum(x["end_tick"] - x["start_tick"] for x in intervals) != eof - start:
        raise AssertionError("State trace must cover exactly the record, including unavailability")
    return {"events": events, "intervals": intervals,
            "first_decision_tick": ends[0] if ends else None,
            "last_decision_tick": ends[-1] if ends else None,
            "scheduled_decisions": len(ends),
            "available_decisions": sum(x["state"] is not None for x in events),
            "missing_or_unavailable_decisions": sum(x["state"] is None for x in events),
            "warmup_seconds": (min(ends[0], eof) - start) / fs if ends else (eof-start)/fs,
            "tail_after_last_close_seconds": (eof - ends[-1]) / fs if ends else 0.0,
            "derivation": "cached_10_5_matching_ends_no_new_forward" if stride_seconds == 10 else "planned_complete_supports"}


def _state_before(intervals: list[dict], tick: int) -> str | None:
    for item in intervals:
        if item["start_tick"] < tick <= item["end_tick"]:
            return item["state"]
    return None


def _reference_at(intervals: list[dict], tick: int) -> Any:
    for item in intervals:
        if item["start_tick"] <= tick < item["end_tick"]:
            return item["label"]
    return None


def _reference_before(intervals: list[dict], tick: int) -> Any:
    for item in intervals:
        if item["start_tick"] < tick <= item["end_tick"]:
            return item["label"]
    return None


def _distribution(values: Iterable[float]) -> dict:
    data = sorted(float(x) for x in values)
    if not data:
        return {"n": 0, "minimum": None, "median": None, "p95": None, "maximum": None}
    def quantile(p: float) -> float:
        at = (len(data)-1)*p
        left, right = math.floor(at), math.ceil(at)
        return data[left]*(right-at)+data[right]*(at-left) if left != right else data[left]
    return {"n": len(data), "minimum": data[0], "median": quantile(.5),
            "p95": quantile(.95), "maximum": data[-1]}


def analyse_record(record: dict, decisions: Iterable[dict], length_seconds: int,
                   stride_seconds: int = 5) -> dict:
    start, eof, fs = _bounds(record)
    refs = reference_intervals(record)
    trace = state_trace(record, decisions, length_seconds, stride_seconds)
    states, events = trace["intervals"], trace["events"]
    afib_refs = [r for r in refs if r["label"] == "(AFIB"]
    episodes = []
    for i, ep in enumerate(afib_refs):
        a, b = ep["start_tick"], ep["end_tick"]
        within = [e for e in events if a <= e["tick"] < b]
        replies = [e for e in within if e["state"] == "AFIB"]
        activations = [e for e in within if e["new_afib_activation"]]
        prior = _state_before(states, a)
        next_onset = afib_refs[i+1]["start_tick"] if i+1 < len(afib_refs) else eof
        horizon_end = min(b + POST_EPISODE_HORIZON_SECONDS*fs, next_onset, eof)
        after = [e for e in events if b <= e["tick"] < horizon_end and e["state"] == "AFIB"]
        any_state = any(s["state"] == "AFIB" and min(b,s["end_tick"]) > max(a,s["start_tick"]) for s in states)
        first = replies[0]["tick"] if replies else None
        first_activation = activations[0]["tick"] if activations else None
        previous_reference = _reference_before(refs, a)
        episodes.append({
            "record_id": record["record_id"], "group_id": record["group_id"],
            "start_tick": a, "end_tick": b, "duration_seconds": (b-a)/fs,
            "start_seconds": a/fs, "end_seconds": b/fs,
            "left_censored_by_record": a == start, "right_censored_by_record": b == eof,
            "onset_preceded_by_unknown_reference": a > start and previous_reference is None,
            "onset_observed": a > start and previous_reference is not None,
            "previous_reference": previous_reference,
            "prior_published_state": prior, "already_afib_before_onset": prior == "AFIB",
            "any_published_afib_state_during": any_state,
            "afib_responses_during": len(replies), "any_afib_response_during": bool(replies),
            "first_afib_response_tick": first,
            "first_response_delay_seconds": (first-a)/fs if first is not None else None,
            "new_activations_during": len(activations), "any_new_activation_during": bool(activations),
            "first_new_activation_tick": first_activation,
            "first_new_activation_delay_seconds": (first_activation-a)/fs if first_activation is not None else None,
            "without_afib_response_during": not bool(replies),
            "post_episode_observation_start_tick": b, "post_episode_observation_end_tick": horizon_end,
            "post_episode_horizon_seconds": POST_EPISODE_HORIZON_SECONDS,
            "post_episode_horizon_clipped": horizon_end < b+POST_EPISODE_HORIZON_SECONDS*fs,
            "first_post_episode_afib_response_tick": after[0]["tick"] if after else None,
            "first_post_episode_response_after_end_seconds": (after[0]["tick"]-b)/fs if after else None,
            "response_only_after_episode_in_fixed_horizon": not replies and bool(after),
        })
    n_refs = [r for r in refs if r["label"] == "(N"]
    n_ticks = sum(r["end_tick"]-r["start_tick"] for r in n_refs)
    unavailable_ticks = afib_ticks = available_ticks = 0
    runs: list[dict] = []
    carry_entries = []
    for ref in n_refs:
        a, b = ref["start_tick"], ref["end_tick"]
        local_runs: list[dict] = []
        for state in states:
            left, right = max(a,state["start_tick"]), min(b,state["end_tick"])
            if right <= left:
                continue
            if state["state"] is None:
                unavailable_ticks += right-left
            else:
                available_ticks += right-left
            if state["state"] != "AFIB":
                continue
            afib_ticks += right-left
            if local_runs and local_runs[-1]["end_tick"] == left:
                local_runs[-1]["end_tick"] = right
            else:
                local_runs.append({"start_tick": left, "end_tick": right})
        for run in local_runs:
            left, right = run["start_tick"], run["end_tick"]
            activation = next((e for e in events if e["tick"] == left and e["new_afib_activation"]), None)
            prior_state = _state_before(states,left)
            previous_reference = _reference_before(refs,left)
            carried = left == a and prior_state == "AFIB" and activation is None
            run.update({"duration_seconds": (right-left)/fs, "previous_state": prior_state,
                        "reference_before_start": previous_reference,
                        "carried_at_N_entry": carried,
                        "entry_kind": "carried_at_N_entry" if carried else "new_activation",
                        "right_censored_by_N_end": right == b,
                        "right_censored_by_record": right == eof})
            if carried:
                carry_entries.append({"tick": left, "previous_reference": previous_reference})
            runs.append(run)
    false_activations = []
    for event in events:
        t = event["tick"]
        if not event["new_afib_activation"] or _reference_at(refs,t) != "(N":
            continue
        previous_reference = _reference_before(refs,t)
        if previous_reference == "(N":
            entry = "within_N"
        elif t == start:
            entry = "record_start"
        elif previous_reference == "(AFIB":
            entry = "entry_from_AFIB"
        elif previous_reference is None:
            entry = "entry_from_unknown"
        else:
            entry = "entry_from_other_rhythm"
        false_activations.append({"tick": t, "previous_state": event["previous_state"],
                                  "reference_before": previous_reference, "entry_kind": entry})
    assert n_ticks == available_ticks+unavailable_ticks
    n_hours = n_ticks/fs/3600
    return {
        "schema": "e4c3_temporal_record/1.0.0", "record_id": record["record_id"],
        "group_id": record["group_id"], "split": record["split"],
        "length_seconds": length_seconds, "stride_seconds": stride_seconds,
        "ticks_per_second": fs, "start_tick": start, "end_tick": eof,
        "availability": "ideal_at_support_close_simulated_offline_no_processing_transport_or_browser",
        "trace": trace, "afib_episodes": episodes,
        "episode_summary": {
            "total": len(episodes), "with_response_during": sum(e["any_afib_response_during"] for e in episodes),
            "without_response_during": sum(e["without_afib_response_during"] for e in episodes),
            "already_afib_before_onset": sum(e["already_afib_before_onset"] for e in episodes),
            "with_new_activation_during": sum(e["any_new_activation_during"] for e in episodes),
            "response_only_after_episode": sum(e["response_only_after_episode_in_fixed_horizon"] for e in episodes),
            "left_record_censored": sum(e["left_censored_by_record"] for e in episodes),
            "right_record_censored": sum(e["right_censored_by_record"] for e in episodes),
            "first_response_delays_responding_only": _distribution(e["first_response_delay_seconds"] for e in episodes if e["first_response_delay_seconds"] is not None),
            "first_activation_delays_activated_only": _distribution(e["first_new_activation_delay_seconds"] for e in episodes if e["first_new_activation_delay_seconds"] is not None),
        },
        "normal_reference": {
            "N_ticks": n_ticks, "N_seconds": n_ticks/fs, "N_hours": n_hours,
            "available_seconds": available_ticks/fs, "unavailable_seconds": unavailable_ticks/fs,
            "published_AFIB_seconds": afib_ticks/fs,
            "AFIB_fraction_of_all_N_time": afib_ticks/n_ticks if n_ticks else None,
            "new_false_activations": len(false_activations),
            "new_false_activations_per_N_hour": len(false_activations)/n_hours if n_hours else None,
            "activations_by_previous_state": dict(Counter(e["previous_state"] or "unavailable" for e in false_activations)),
            "activations_by_reference_entry": dict(Counter(e["entry_kind"] for e in false_activations)),
            "activation_events": false_activations,
            "carried_AFIB_entries": carry_entries, "false_runs": runs,
            "false_run_count": len(runs), "false_runs_per_N_hour": len(runs)/n_hours if n_hours else None,
            "false_run_duration_seconds": _distribution(r["duration_seconds"] for r in runs),
        },
    }


def analyse_validation(records: Iterable[dict], rows: Iterable[dict]) -> dict:
    """Keep independent record clocks, even for records sharing a participant."""
    records = [r for r in records if r["split"] == "validation"]
    rows = list(rows)
    profiles = {}
    for length, stride in PROFILES:
        by_record = [analyse_record(record, [r for r in rows if r["record_id"] == record["record_id"]], length, stride)
                     for record in records]
        episodes = [e for record in by_record for e in record["afib_episodes"]]
        n_hours = sum(r["normal_reference"]["N_hours"] for r in by_record)
        count = sum(r["normal_reference"]["new_false_activations"] for r in by_record)
        profiles[f"{length}/{stride}"] = {
            "by_record": by_record,
            "pooled": {
                "records": len(by_record), "participants": len(set(r["group_id"] for r in by_record)),
                "episodes": len(episodes),
                "episodes_with_response": sum(e["any_afib_response_during"] for e in episodes),
                "episodes_without_response": sum(e["without_afib_response_during"] for e in episodes),
                "episodes_with_new_activation": sum(e["any_new_activation_during"] for e in episodes),
                "episodes_prior_AFIB": sum(e["already_afib_before_onset"] for e in episodes),
                "episodes_only_post_response": sum(e["response_only_after_episode_in_fixed_horizon"] for e in episodes),
                "first_response_delays_responding_only": _distribution(e["first_response_delay_seconds"] for e in episodes if e["first_response_delay_seconds"] is not None),
                "N_hours": n_hours, "new_false_activations": count,
                "new_false_activations_per_N_hour": count/n_hours if n_hours else None,
                "AFIB_state_on_N_seconds": sum(r["normal_reference"]["published_AFIB_seconds"] for r in by_record),
                "unavailable_on_N_seconds": sum(r["normal_reference"]["unavailable_seconds"] for r in by_record),
                "false_run_duration_seconds": _distribution(run["duration_seconds"] for r in by_record for run in r["normal_reference"]["false_runs"]),
            },
        }
    return {"schema": "e4c3_temporal_validation/1.0.0",
            "availability": "ideal_at_support_close_simulation_not_clinical_latency",
            "post_episode_horizon_seconds": POST_EPISODE_HORIZON_SECONDS,
            "profiles": profiles}
