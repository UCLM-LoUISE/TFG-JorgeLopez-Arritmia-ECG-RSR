"""Operational four-profile contract, separate from immutable pilot contracts."""
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path

from . import own_preparation_v2 as historical
from . import own_temporal_v3 as cadence
from .own_preparation_e4c2 import ADAPTER_REVISION, profile_metadata

CONTRACT_PATH = "shared/v3ContextProfiles.json"
GUARD_VERSION = "own_v3_context_guard_e4c2/1.0.0"
PROFILE_KEYS = frozenset(("context_seconds", "stride_seconds", "alignment_rule",
    "profile_preparation_ref", "profile_preparation_sha256", "profile_representation_ref", "adapter_revision"))
require = cadence.require


def read_contract(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    contract = json.loads((root / CONTRACT_PATH).read_bytes())
    require(set(contract) == {"schema", "default_ref", "adapter_revision", "policies"}
        and contract["schema"] == "own_v3_context_contract/1.0.0"
        and contract["adapter_revision"] == ADAPTER_REVISION
        and contract["default_ref"] == historical.TEMPORAL_POLICY_REF, "own_e4c2_contract")
    policies = contract["policies"]
    require(isinstance(policies, list) and len(policies) == 4, "own_e4c2_contract")
    old = cadence.read_contract(root)["policies"]
    for index, (policy, pair) in enumerate(zip(policies, ((10, 10), (10, 5), (7, 5), (5, 5)))):
        require(isinstance(policy, dict) and set(policy) == {"ref", "context_seconds", "stride_seconds",
            "revision", "grid_origin_rule", "alignment_rule"}
            and type(policy["context_seconds"]) is int and type(policy["stride_seconds"]) is int
            and (policy["context_seconds"], policy["stride_seconds"]) == pair
            and policy["revision"] == "1.0.0"
            and policy["grid_origin_rule"] == "reference_zero_device_original_clock"
            and policy["alignment_rule"] == "end_original_grid", "own_e4c2_contract")
        if index < 2:
            require({key: value for key, value in policy.items() if key != "alignment_rule"} == old[index],
                "own_e4c2_historical_contract_changed")
        else:
            content = {key: value for key, value in policy.items() if key != "ref"}
            digest = hashlib.sha256(cadence._canonical(content).encode()).hexdigest()
            require(policy["ref"] == f"rhythm_context_{pair[0]}s_stride5s_endgrid/1.0.0/sha256:{digest}",
                "own_e4c2_contract_hash")
    return contract


def resolve_policy(reference, root=None):
    policy = next((item for item in read_contract(root)["policies"] if item["ref"] == reference), None)
    require(policy is not None, "own_e4c2_profile_unsupported")
    return dict(policy)


def profile_binding(reference):
    policy = resolve_policy(reference)
    return {key: policy[key] for key in ("context_seconds", "stride_seconds", "alignment_rule")} | profile_metadata(policy["context_seconds"])


def validate_profile_binding(value, *, mandatory=False):
    policy = resolve_policy(value.get("temporal_policy_ref"))
    present = PROFILE_KEYS.intersection(value)
    if mandatory or present or policy["context_seconds"] != 10:
        require(present == PROFILE_KEYS and all(value[key] == expected for key, expected in
            profile_binding(policy["ref"]).items()), "own_e4c2_profile_binding")
        require(type(value["context_seconds"]) is int and type(value["stride_seconds"]) is int,
            "own_e4c2_profile_binding")
    return policy


def first_end(start, frequency, origin, reference):
    policy = resolve_policy(reference)
    require(all(historical._integer(value) for value in (start, frequency, origin))
        and frequency > 0 and 0 <= origin <= start, "own_e4c2_temporal_scope")
    duration, stride = policy["context_seconds"] * int(frequency), policy["stride_seconds"] * int(frequency)
    end = int(origin) + ((int(start) + duration - int(origin) + stride - 1) // stride) * stride
    require(historical._integer(end), "own_e4c2_temporal_overflow")
    return end


def eligible_windows(start, end, frequency, origin, reference, root=None):
    policy = resolve_policy(reference, root)
    require(historical._integer(end) and start < end, "own_e4c2_temporal_scope")
    first = first_end(start, frequency, origin, reference)
    return max(0, (int(end) - first) // (policy["stride_seconds"] * int(frequency)) + 1)


def validate_window(window):
    from .own_worker import validate_window as validate_source
    validate_source(window)
    policy = validate_profile_binding(window)
    if policy["context_seconds"] == 10:
        return cadence.validate_window(window)
    raw, clock = window.get("window_policy"), window.get("timebase")
    require(isinstance(raw, Mapping) and isinstance(clock, Mapping), "own_e4c2_window_schema")
    content = {key: value for key, value in raw.items() if key not in ("sha256", "ref")}
    require(historical._FIELDS <= set(content) <= historical._FIELDS | {"context_policy"}, "own_e4c2_policy_schema")
    for key, value in content.items():
        if key in historical._NUMERIC:
            require(historical._integer(value), "own_e4c2_noninteger_time")
            content[key] = int(value)
        else:
            require(isinstance(value, str) and bool(value.strip()), "own_e4c2_policy_metadata")
    digest = hashlib.sha256(cadence._canonical(content).encode()).hexdigest()
    reference = f"{content['window_policy_id']}/{content['revision']}/sha256:{digest}"
    require(raw.get("sha256") == digest and raw.get("ref") == window.get("window_policy_ref") == reference,
        "own_e4c2_policy_integrity")
    frequency, origin = content["ticks_per_second"], content["grid_origin_tick"]
    start, end, decision = (window.get(key) for key in ("start_tick", "end_tick", "decision_time"))
    require(all(historical._integer(value) for value in (start, end, decision, origin, frequency))
        and frequency > 0 and origin >= 0 and start >= origin, "own_e4c2_window_time")
    duration, stride = policy["context_seconds"] * frequency, policy["stride_seconds"] * frequency
    require(content["temporal_policy_ref"] == window["temporal_policy_ref"]
        and content["duration_ticks"] == duration and content["stride_ticks"] == stride
        and content["first_decision_tick"] == first_end(origin, frequency, origin, policy["ref"])
        and (end - origin) % stride == 0 and end == start + duration and decision == end,
        "own_e4c2_window_grid")
    require(content["clock_id"] == clock.get("clock_id") == window["clock_id"]
        and content["signal_epoch_id"] == window["signal_epoch_id"]
        and all(historical._integer(clock.get(key)) and clock[key] == content[key]
            for key in ("ticks_per_second", "grid_origin_tick")), "own_e4c2_window_clock")
    require(all(content[key] == 0 for key in ("context_before_ticks", "context_after_ticks", "warmup_ticks"))
        and content["purpose"] in ("application", "benchmark_native", "development_duration_comparison")
        and window["technical_quality"].get("policy_ref") == content["quality_policy_ref"]
        and content.get("context_policy", "raw_collection_without_external_context_or_stateful_preparation")
            == "raw_collection_without_external_context_or_stateful_preparation", "own_e4c2_window_context")
    native = window["identity"]["source_type"] == "annotated_reference"
    require((frequency == 360 and origin == 0) if native else frequency == 1000,
        "own_e4c2_source_clock")
    return {"version": GUARD_VERSION, "policy_sha256": digest, "clock_id": content["clock_id"],
        "ticks_per_second": frequency, "grid_origin_tick": origin, "context_seconds": policy["context_seconds"],
        "stride_seconds": policy["stride_seconds"], "alignment_rule": policy["alignment_rule"]}


def prepare_window(window):
    validate_window(window)
    policy = resolve_policy(window["temporal_policy_ref"])
    if policy["context_seconds"] == 10:
        return cadence.prepare_window(window)
    from .own_preparation_e4c2 import prepare_short_window
    return prepare_short_window(window, policy["context_seconds"])
