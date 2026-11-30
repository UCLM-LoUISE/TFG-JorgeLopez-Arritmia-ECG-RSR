"""V3's optional temporal contract; the scientific preparation stays immutable.

The historical ten-second guard remains the default and is called unchanged.
Only a separately identified, fully validated 10/5 contract can use the shifted
grid. This module performs no data loading, model loading or inference.
"""
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path

from . import own_preparation_v2 as historical

CONTRACT_PATH = "shared/v3TemporalPolicies.json"
GUARD_VERSION = "own_v3_optional_cadence_guard/1.0.0"


def require(condition, code):
    if not condition:
        raise historical.WindowPolicyError(code)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def read_contract(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    content = (root / CONTRACT_PATH).read_bytes()
    contract = json.loads(content)
    require(set(contract) == {"schema", "default_ref", "policies"}
            and contract["schema"] == "own_v3_temporal_contract/1.0.0"
            and contract["default_ref"] == historical.TEMPORAL_POLICY_REF,
            "own_v3_temporal_contract")
    policies = contract["policies"]
    require(isinstance(policies, list) and len(policies) == 2, "own_v3_temporal_contract")
    for policy, stride in zip(policies, (10, 5)):
        require(isinstance(policy, dict) and set(policy) == {"ref", "context_seconds", "stride_seconds", "revision", "grid_origin_rule"}
                and type(policy["context_seconds"]) is int and policy["context_seconds"] == 10
                and type(policy["stride_seconds"]) is int and policy["stride_seconds"] == stride
                and policy["revision"] == "1.0.0"
                and policy["grid_origin_rule"] == "reference_zero_device_original_clock",
                "own_v3_temporal_contract")
    require(policies[0]["ref"] == historical.TEMPORAL_POLICY_REF, "own_v3_temporal_contract")
    digest = hashlib.sha256(_canonical({key: value for key, value in policies[1].items() if key != "ref"}).encode()).hexdigest()
    require(policies[1]["ref"] == "rhythm_overlap_10s_stride5s/1.0.0/sha256:" + digest,
            "own_v3_temporal_contract")
    return contract


def resolve_policy(reference, root=None):
    policy = next((item for item in read_contract(root)["policies"] if item["ref"] == reference), None)
    require(policy is not None, "own_v3_temporal_policy_unsupported")
    return dict(policy)


def eligible_windows(start, end, frequency, origin, reference, root=None):
    policy = resolve_policy(reference, root)
    require(all(historical._integer(value) for value in (start, end, frequency, origin))
            and frequency > 0 and 0 <= origin <= start < end, "own_v3_temporal_scope")
    duration, stride = 10 * int(frequency), policy["stride_seconds"] * int(frequency)
    first = int(origin) + ((int(start) - int(origin) + stride - 1) // stride) * stride
    return max(0, (int(end) - duration - first) // stride + 1)


def validate_window_policy(window):
    require(isinstance(window, Mapping), "own_v3_temporal_window")
    reference = window.get("temporal_policy_ref")
    policy = resolve_policy(reference)
    if policy["stride_seconds"] == 10:
        return historical.validate_window_policy(window)
    raw, timebase = window.get("window_policy"), window.get("timebase")
    require(isinstance(raw, Mapping) and isinstance(timebase, Mapping), "own_v3_temporal_window")
    content = {key: value for key, value in raw.items() if key not in ("ref", "sha256")}
    require(historical._FIELDS <= set(content) <= historical._FIELDS | {"context_policy"}, "own_v3_temporal_schema")
    for key in historical._NUMERIC:
        require(historical._integer(content.get(key)), "own_v3_temporal_integer")
        content[key] = int(content[key])
    digest = hashlib.sha256(_canonical(content).encode()).hexdigest()
    ref = f"{content['window_policy_id']}/{content['revision']}/sha256:{digest}"
    require(raw.get("sha256") == digest and raw.get("ref") == window.get("window_policy_ref") == ref,
            "own_v3_temporal_integrity")
    frequency, origin = content["ticks_per_second"], content["grid_origin_tick"]
    start, end, decision = (window.get(key) for key in ("start_tick", "end_tick", "decision_time"))
    require(all(historical._integer(value) for value in (start, end, decision))
            and frequency > 0 and origin >= 0 and start >= origin
            and content["temporal_policy_ref"] == reference
            and content["duration_ticks"] == 10 * frequency
            and content["stride_ticks"] == 5 * frequency
            and content["first_decision_tick"] == origin + 10 * frequency
            and (start - origin) % (5 * frequency) == 0
            and end == start + 10 * frequency and decision == end,
            "own_v3_temporal_grid")
    require(timebase.get("grid_origin_tick") == origin and timebase.get("ticks_per_second") == frequency,
            "own_v3_temporal_timebase")
    # Reuse all historical schema, clock, quality, purpose and external-context
    # checks on a private guard projection. No signal or original tick changes.
    guarded = dict(window)
    guarded["timebase"] = {**timebase, "grid_origin_tick": start}
    adapted = {**content, "temporal_policy_ref": historical.TEMPORAL_POLICY_REF,
               "stride_ticks": 10 * frequency, "grid_origin_tick": start,
               "first_decision_tick": start + 10 * frequency}
    guard_hash = hashlib.sha256(_canonical(adapted).encode()).hexdigest()
    guard_ref = f"{adapted['window_policy_id']}/{adapted['revision']}/sha256:{guard_hash}"
    guarded.update(temporal_policy_ref=historical.TEMPORAL_POLICY_REF, window_policy_ref=guard_ref,
                   window_policy={**adapted, "sha256": guard_hash, "ref": guard_ref})
    historical.validate_window_policy(guarded)
    if window.get("identity", {}).get("source_type") == "annotated_reference":
        require(origin == 0 and frequency == 360, "own_v3_temporal_reference_grid")
    else:
        require(frequency == 1000, "own_v3_temporal_observed_grid")
    return {"version": GUARD_VERSION, "policy_sha256": digest, "clock_id": content["clock_id"],
            "ticks_per_second": frequency, "grid_origin_tick": origin,
            "scientific_preparation_changed": False}


def validate_window(window):
    from .own_worker import validate_window as validate_source
    validate_source(window)
    return validate_window_policy(window)


def prepare_window(window):
    policy = resolve_policy(window.get("temporal_policy_ref") if isinstance(window, Mapping) else None)
    if policy["stride_seconds"] == 10:
        return historical.prepare_window(window)
    validate_window(window)
    from . import own_preparation as numerical
    import numpy as np
    start, end = window["start_tick"], window["end_tick"]
    timebase, channel, samples = window["timebase"], window["channel"], window["samples"]
    origin = timebase["grid_origin_tick"]
    if channel.get("name") == "MLII":
        ticks = numerical._array(samples.get("time_ticks"), "time_ticks")
        indices = numerical._array(samples.get("source_indices"), "source_indices")
        expected = start + np.arange(numerical.WINDOW_SAMPLES)
        require(np.array_equal(ticks, expected) and np.array_equal(indices, expected)
                and channel.get("unit") == "mV" and channel.get("lead") == "MLII"
                and timebase.get("uniform_period_ticks") == 1
                and timebase.get("timestamp_origin") == "uniform_source_reconstructed",
                "own_v3_temporal_native_support")
        raw = numerical._array(samples.get("values"), "values")
        result = numerical._finish(raw, {
            "source_id": window["source_ref"], "signal_epoch_id": window["signal_epoch_id"],
            "clock_id": window["clock_id"], "adapter": "native_mlii_mv_360", "raw_unit": "mV",
            "raw_channel": "MLII", "raw_sample_count": int(raw.size), "start_tick": start,
            "end_tick": end, "ticks_per_second": 360, "grid_origin_tick": 0,
            "right_hold_points": 0, "right_hold_max_age_ms": 0.0, "left_context_used": False})
    else:
        # Origin is used by the immutable ADC routine only for its historical
        # alignment guard and metadata. The new guard above establishes the
        # original 5 s grid; numeric ticks, amplitudes, antecedent, frontier,
        # interpolation, filtering and normalization are passed unchanged.
        guarded = {**window, "timebase": {**timebase, "grid_origin_tick": start}}
        result = numerical.prepare_window(guarded)
        result.metadata["grid_origin_tick"] = origin
    result.metadata.update(temporal_guard_version=GUARD_VERSION,
        temporal_policy_ref=policy["ref"], context_seconds=10, stride_seconds=5)
    return result
