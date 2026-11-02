"""Service v2 temporal guard wrapping the immutable scientific preparation v1.

No filtering, normalization, sampling, continuity or edge rule changes here.
Importing this guard does not import NumPy, SciPy, Torch, or any model weights.
"""
from collections.abc import Mapping
import hashlib
import json
import math
from numbers import Real


WINDOW_GUARD_VERSION = "window_policy_timebase_guard/2.0.0"
TEMPORAL_POLICY_REF = "rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731"
_FIELDS = {
    "window_policy_id", "revision", "temporal_policy_ref", "clock_id",
    "signal_epoch_id", "ticks_per_second", "duration_ticks", "stride_ticks",
    "grid_origin_tick", "first_decision_tick", "purpose", "quality_policy_ref",
    "context_before_ticks", "context_after_ticks", "warmup_ticks",
}
_NUMERIC = {
    "ticks_per_second", "duration_ticks", "stride_ticks", "grid_origin_tick",
    "first_decision_tick", "context_before_ticks", "context_after_ticks", "warmup_ticks",
}


class WindowPolicyError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _integer(value):
    return (not isinstance(value, bool) and isinstance(value, Real)
            and math.isfinite(value) and int(value) == value and abs(value) <= 2**53 - 1)


def _require(condition, code):
    if not condition:
        raise WindowPolicyError(code)


def validate_window_policy(window):
    """Validate content identity AND semantic agreement before preparation.

    Policy numeric fields are safe integers in the current #141 contract;
    converting integral JSON floats to integers reproduces the existing JS
    ``canonicalJson`` representation. This is separate from decision-policy
    serialization, which is owned exclusively by Python.
    """
    _require(isinstance(window, Mapping), "v2_window_schema")
    policy, timebase = window.get("window_policy"), window.get("timebase")
    _require(isinstance(policy, Mapping) and isinstance(timebase, Mapping), "v2_policy_timebase_missing")
    content = {key: value for key, value in policy.items() if key not in ("sha256", "ref")}
    _require(_FIELDS <= set(content) <= _FIELDS | {"context_policy"}, "v2_policy_schema")
    for key, value in content.items():
        if key in _NUMERIC:
            _require(_integer(value), "v2_policy_noninteger_time")
            content[key] = int(value)
        else:
            _require(isinstance(value, str) and bool(value.strip()), "v2_policy_metadata")
    canonical = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    reference = f"{content['window_policy_id']}/{content['revision']}/sha256:{digest}"
    _require(policy.get("sha256") == digest and policy.get("ref") == reference
             and window.get("window_policy_ref") == reference, "v2_policy_integrity")
    _require(content["temporal_policy_ref"] == TEMPORAL_POLICY_REF
             and window.get("temporal_policy_ref") == TEMPORAL_POLICY_REF, "v2_temporal_policy_identity")
    _require(content["clock_id"] == timebase.get("clock_id") == window.get("clock_id")
             and content["signal_epoch_id"] == window.get("signal_epoch_id"), "v2_policy_clock_identity")
    for key in ("ticks_per_second", "grid_origin_tick"):
        _require(_integer(timebase.get(key)) and content[key] == timebase[key], "v2_policy_timebase_mismatch")
    frequency, origin = content["ticks_per_second"], content["grid_origin_tick"]
    duration = frequency * 10
    _require(frequency > 0 and origin >= 0 and _integer(duration)
             and content["duration_ticks"] == content["stride_ticks"] == duration
             and content["first_decision_tick"] == origin + duration, "v2_policy_grid_mismatch")
    start, end, decision = (window.get(key) for key in ("start_tick", "end_tick", "decision_time"))
    _require(all(_integer(value) for value in (start, end, decision)), "v2_window_noninteger_time")
    _require(start >= origin and (start - origin) % duration == 0
             and end == start + duration and decision == end, "v2_window_grid_mismatch")
    _require(all(content[key] == 0 for key in ("context_before_ticks", "context_after_ticks", "warmup_ticks")),
             "v2_policy_external_context")
    _require(content["purpose"] in ("application", "benchmark_native", "development_duration_comparison"),
             "v2_policy_purpose")
    quality = window.get("technical_quality")
    _require(isinstance(quality, Mapping) and quality.get("policy_ref") == content["quality_policy_ref"],
             "v2_policy_quality_identity")
    if "context_policy" in content:
        _require(content["context_policy"] == "raw_collection_without_external_context_or_stateful_preparation",
                 "v2_policy_context_identity")
    return {"version": WINDOW_GUARD_VERSION, "policy_sha256": digest,
            "clock_id": content["clock_id"], "ticks_per_second": frequency,
            "grid_origin_tick": origin, "scientific_preparation_changed": False}


def prepare_window(window):
    """Return the unchanged v1 PreparedWindow after validating temporal binding."""
    validate_window_policy(window)
    try:
        from .own_preparation import prepare_window as prepare_v1
    except ImportError:  # Existing direct-module CLI/test loading convention.
        from own_preparation import prepare_window as prepare_v1
    return prepare_v1(window)
