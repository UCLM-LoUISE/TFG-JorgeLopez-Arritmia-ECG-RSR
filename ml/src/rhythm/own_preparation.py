"""Deterministic preparation for the new model; no data I/O or fitting.

RAW is immutable. Both adapters produce a 360 Hz derived grid, apply the same
causal second-order Butterworth low-pass (40 Hz), then per-window z-score.
The filter starts at the first derived value's steady state each window.
This explicitly initialized edge is not acquired context or zero-phase
filtering. There is no amplitude lookahead outside the closed window.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
import math
from numbers import Real

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi


PREPARATION_VERSION = "own_nafib_grid360_lowpass40_window_zscore/1.0.0"
ADC_CONTEXT_VERSION = "own_nafib_observed_context/1.0.0"
GRID_HZ = 360
WINDOW_SECONDS = 10
WINDOW_SAMPLES = GRID_HZ * WINDOW_SECONDS
MAX_GAP_SECONDS = 0.015
NORMALIZATION_EPSILON = 1e-8
ADC_SATURATION_FRACTION = 0.01


class PreparationError(ValueError):
    """A non-analyzable window, never silently converted to normal rhythm."""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)


@dataclass(frozen=True)
class PreparedWindow:
    tensor: np.ndarray
    metadata: dict
    tensor_sha256: str


def preparation_spec() -> dict:
    """Fixed prospective recipe, including coefficients and edge conventions."""
    coefficients = butter(2, 40.0, btype="lowpass", fs=GRID_HZ, output="sos")
    return {
        "version": PREPARATION_VERSION, "grid_hz": GRID_HZ,
        "window_seconds": WINDOW_SECONDS, "window_samples": WINDOW_SAMPLES,
        "grid": "start+k/360,k=0..3599,half_open",
        "filter": {"family": "Butterworth", "order": 2,
                   "cutoff_hz": 40.0, "sos": coefficients.tolist(),
                   "mode": "causal_sosfilt_float64",
                   "initial_state": "sosfilt_zi*first_derived_value_reset_each_window",
                   "delay": "frequency_dependent_not_compensated_no_zero_phase",
                   "past_filter_context": 0, "future_context": 0},
        "normalizer": {"method": "per_window_zscore", "ddof": 0,
                       "epsilon": NORMALIZATION_EPSILON,
                       "learned_population_parameters": False},
        "adc_interpolation": "linear_between_real_contiguous_observations",
        "max_gap_seconds": MAX_GAP_SECONDS,
        "right_edge": "hold_last_interior_observation_at_most_15ms",
        "left_edge": "exact_start_or_real_same_identity_contiguous_antecedent",
        "adc_saturation": {"rails": [0, 1023],
                           "rejected_fraction_at_least": ADC_SATURATION_FRACTION},
        "near_constant_std_max": NORMALIZATION_EPSILON,
        "dtype_accumulation": "float64", "dtype_output": "float32",
        "tensor_shape": [3600, 1], "tensor_hash": "SHA256_little_endian_C_float32",
        "cadence_note": "Derived 360Hz does not certify ADC acquisition frequency.",
    }


def preparation_hash() -> str:
    return hashlib.sha256(json.dumps(preparation_spec(), sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _number(value, name: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real) or not math.isfinite(value):
        raise PreparationError("invalid_metadata", name)
    return float(value)


def _identity(source_id, signal_epoch_id, clock_id) -> dict:
    result = dict(source_id=source_id, signal_epoch_id=signal_epoch_id, clock_id=clock_id)
    if any(not isinstance(value, str) or not value.strip() for value in result.values()):
        raise PreparationError("identity_missing")
    return result


def _array(values, name: str, *, finite: bool = True) -> np.ndarray:
    try:
        array = np.asarray(values)
    except (TypeError, ValueError) as error:
        raise PreparationError("invalid_samples", name) from error
    if array.ndim != 1 or array.dtype.kind not in "iuf" or array.size < 1:
        raise PreparationError("invalid_samples", name)
    with np.errstate(over="ignore", invalid="ignore"):
        result = array.astype(np.float64, copy=True)
    if finite and not np.isfinite(result).all():
        raise PreparationError("nonfinite", name)
    return result


def _finish(grid: np.ndarray, metadata: dict) -> PreparedWindow:
    if grid.shape != (WINDOW_SAMPLES,) or not np.isfinite(grid).all():
        raise PreparationError("invalid_derived_grid")
    with np.errstate(over="ignore", invalid="ignore"):
        raw_std = float(np.std(grid, ddof=0))
    if not math.isfinite(raw_std):
        raise PreparationError("nonfinite_statistics")
    if raw_std <= NORMALIZATION_EPSILON:
        raise PreparationError("near_constant")
    sos = np.asarray(preparation_spec()["filter"]["sos"], dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore"):
        filtered, _ = sosfilt(sos, grid, zi=sosfilt_zi(sos) * grid[0])
        mu, sigma = float(np.mean(filtered)), float(np.std(filtered, ddof=0))
    if not math.isfinite(mu) or not math.isfinite(sigma):
        raise PreparationError("nonfinite_statistics")
    if sigma <= NORMALIZATION_EPSILON:
        raise PreparationError("near_constant")
    with np.errstate(over="ignore", invalid="ignore"):
        tensor = np.ascontiguousarray(((filtered - mu) / sigma).astype("<f4")[:, None])
    if not np.isfinite(tensor).all():
        raise PreparationError("nonfinite_tensor")
    digest = hashlib.sha256(tensor.tobytes(order="C")).hexdigest()
    tensor.setflags(write=False)
    return PreparedWindow(tensor, {
        **metadata, "preparation_version": PREPARATION_VERSION,
        "preparation_sha256": preparation_hash(), "raw_preserved": True,
        "derived_grid_hz": GRID_HZ, "derived_sample_count": WINDOW_SAMPLES,
        "normalization_mean": mu, "normalization_std": sigma,
        "filter_state_reset": "first_derived_value_steady_state",
        "output_shape": [WINDOW_SAMPLES, 1], "output_dtype": "float32",
        "tensor_sha256": digest,
    }, digest)


def prepare_mitbih(values, *, channel_name="MLII", unit="mV",
                   sampling_rate_hz=360, window_start_tick=0,
                   grid_origin_tick=0, source_id="mitbih", signal_epoch_id="record",
                   clock_id="native360", data_complete_until_tick=None) -> PreparedWindow:
    """Prepare exactly 3600 physical MLII samples in original record time."""
    identity = _identity(source_id, signal_epoch_id, clock_id)
    start, origin = (_number(window_start_tick, "window_start_tick"),
                     _number(grid_origin_tick, "grid_origin_tick"))
    if (channel_name != "MLII" or unit != "mV" or sampling_rate_hz != 360
            or origin != 0 or start < 0 or start % WINDOW_SAMPLES != 0):
        raise PreparationError("incompatible_reference_profile")
    if (data_complete_until_tick is not None and
            _number(data_complete_until_tick, "frontier") < start + WINDOW_SAMPLES):
        raise PreparationError("window_not_closed")
    original = _array(values, "values")
    if original.size != WINDOW_SAMPLES:
        raise PreparationError("incomplete_native_support")
    return _finish(original, {
        **identity, "adapter": "native_mlii_mv_360", "raw_unit": "mV",
        "raw_channel": "MLII", "raw_sample_count": int(original.size),
        "start_tick": window_start_tick, "end_tick": window_start_tick + WINDOW_SAMPLES,
        "ticks_per_second": 360, "grid_origin_tick": 0,
        "right_hold_points": 0, "right_hold_max_age_ms": 0.0,
        "left_context_used": False,
    })


def prepare_adc(values, time_ticks, source_indices, *, window_start_tick,
                grid_origin_tick, source_id, signal_epoch_id, clock_id,
                data_complete_until_tick, ticks_per_second=1000,
                channel_name="A0", unit="ADC_count", lead="unknown",
                left_context=None, sample_source_ids=None, sample_epoch_ids=None,
                sample_clock_ids=None) -> PreparedWindow:
    """Observe variable-length ADC input first, then prepare its derived grid.

    Any exterior successor's amplitude is ignored, even if nonfinite. Its
    existence alone does not certify closure: a verified frontier is required.
    Per-sample identity arrays are optional for already identity-scoped windows.
    """
    identity = _identity(source_id, signal_epoch_id, clock_id)
    start = _number(window_start_tick, "window_start_tick")
    origin = _number(grid_origin_tick, "grid_origin_tick")
    frequency = _number(ticks_per_second, "ticks_per_second")
    if channel_name != "A0" or unit != "ADC_count" or lead != "unknown" or frequency != 1000:
        raise PreparationError("incompatible_adc_profile")
    duration, max_gap = WINDOW_SECONDS * frequency, MAX_GAP_SECONDS * frequency
    end = start + duration
    if start < origin or not math.isclose((start - origin) % duration, 0.0, abs_tol=1e-9):
        raise PreparationError("window_reanchored")
    if _number(data_complete_until_tick, "frontier") < end:
        raise PreparationError("window_not_closed")
    ticks = _array(time_ticks, "time_ticks")
    indices = _array(source_indices, "source_indices")
    raw = _array(values, "values", finite=False)
    if raw.size != ticks.size or indices.size != ticks.size:
        raise PreparationError("unaligned_samples")
    if (np.any(ticks != np.floor(ticks)) or np.any(indices != np.floor(indices))
            or np.any(indices < 0) or np.any(ticks < 0)
            or np.any(indices > 2**53 - 1) or np.any(ticks > 2**53 - 1)):
        raise PreparationError("invalid_original_ticks_or_indices")
    if np.any(np.diff(ticks) <= 0):
        raise PreparationError("clock_regression_or_duplicate")
    mask = (ticks >= start) & (ticks < end)
    if int(np.count_nonzero(mask)) < 2:
        raise PreparationError("insufficient_data")
    for sequence, expected in ((sample_source_ids, source_id),
                               (sample_epoch_ids, signal_epoch_id),
                               (sample_clock_ids, clock_id)):
        if sequence is not None:
            if len(sequence) != raw.size or any(value != expected for value, keep in zip(sequence, mask) if keep):
                raise PreparationError("source_epoch_clock_changed")
    raw, ticks, indices = raw[mask], ticks[mask], indices[mask]
    if not np.isfinite(raw).all():
        raise PreparationError("nonfinite", "interior ADC")
    if np.any((raw < 0) | (raw > 1023)):
        raise PreparationError("adc_out_of_range")
    rail_fraction = float(np.mean((raw == 0) | (raw == 1023)))
    if rail_fraction >= ADC_SATURATION_FRACTION:
        raise PreparationError("adc_saturated")
    if np.any(np.diff(indices) != 1):
        raise PreparationError("index_gap")
    if np.any(np.diff(ticks) > max_gap):
        raise PreparationError("time_gap")
    count, first_tick, last_tick = raw.size, float(ticks[0]), float(ticks[-1])
    first_index, last_index = int(indices[0]), int(indices[-1])
    context_used = False
    if ticks[0] > start:
        if not isinstance(left_context, Mapping):
            raise PreparationError("left_context_missing")
        expected_context = {"source_id": source_id, "signal_epoch_id": signal_epoch_id,
                            "clock_id": clock_id}
        context_identity = {"source_id": left_context.get("source_id", left_context.get("source_ref")),
                            "signal_epoch_id": left_context.get("signal_epoch_id"),
                            "clock_id": left_context.get("clock_id")}
        if context_identity != expected_context:
            raise PreparationError("left_context_identity_mismatch")
        ctick = _number(left_context.get("time_tick", left_context.get("tick")), "context.tick")
        cindex = _number(left_context.get("source_index", left_context.get("index")), "context.index")
        cvalue = _number(left_context.get("value"), "context.value")
        if (ctick >= start or ctick < 0 or ctick != math.floor(ctick)
                or cindex < 0 or cindex != math.floor(cindex)
                or first_tick - ctick > max_gap or first_index - cindex != 1):
            raise PreparationError("left_context_discontinuous")
        if not 0 < cvalue < 1023:
            raise PreparationError("left_context_invalid_amplitude")
        ticks = np.concatenate(([ctick], ticks))
        raw = np.concatenate(([cvalue], raw))
        context_used = True
    # Compute relative to window origin; no cumulative millisecond rounding.
    relative_ticks = ticks - start
    grid_ticks = np.arange(WINDOW_SAMPLES, dtype=np.float64) * (frequency / GRID_HZ)
    held = grid_ticks > relative_ticks[-1]
    max_age = float(grid_ticks[-1] - relative_ticks[-1]) if np.any(held) else 0.0
    if max_age > max_gap:
        raise PreparationError("right_edge_unsupported")
    derived = np.interp(grid_ticks, relative_ticks, raw)
    return _finish(derived, {
        **identity, "adapter": "observed_adc_true_ticks", "raw_unit": "ADC_count",
        "raw_channel": "A0", "raw_lead": "unknown", "raw_sample_count": int(count),
        "start_tick": window_start_tick, "end_tick": end,
        "ticks_per_second": frequency, "grid_origin_tick": grid_origin_tick,
        "raw_first_tick": first_tick, "raw_last_tick": last_tick,
        "raw_first_index": first_index, "raw_last_index": last_index,
        "observed_reading_cadence_hz": (count - 1) * frequency / (last_tick - first_tick),
        "adc_rail_fraction": rail_fraction, "left_context_used": context_used,
        "right_hold_points": int(np.count_nonzero(held)),
        "right_hold_max_age_ms": max_age * 1000.0 / frequency,
        "interpolation": "linear_real_contiguous_only", "successor_amplitude_used": False,
    })


def prepare_window(window: Mapping) -> PreparedWindow:
    """Adapter boundary for the existing analytical consumer and Replay.

    Reference annotations/expected/eligible never enter the input decision.
    Technical continuity and closed-window status must already be accredited.
    """
    if not isinstance(window, Mapping):
        raise PreparationError("invalid_window")
    quality = window.get("technical_quality")
    if (window.get("availability") != "ready"
            or not isinstance(quality, Mapping) or quality.get("status") != "pass"):
        raise PreparationError("analytical_window_not_ready")
    if window.get("preparation_ref") is not None or window.get("representation_ref") is not None:
        raise PreparationError("raw_input_required")
    if window.get("continuity_events"):
        raise PreparationError("continuity_event")
    identity, timebase, channel = (window.get(key, {}) for key in ("identity", "timebase", "channel"))
    samples = window.get("samples", {})
    if not all(isinstance(value, Mapping) for value in (identity, timebase, channel, samples)):
        raise PreparationError("invalid_window_schema")
    frequency = _number(timebase.get("ticks_per_second"), "ticks_per_second")
    start, end = (_number(window.get(key), key) for key in ("start_tick", "end_tick"))
    if end - start != WINDOW_SECONDS * frequency:
        raise PreparationError("wrong_window_duration")
    frontier = _number(window.get("decision_time"), "decision_time")
    if frontier < end:
        raise PreparationError("window_not_closed")
    source_id = identity.get("source_id")
    epoch, clock = window.get("signal_epoch_id"), timebase.get("clock_id")
    if window.get("source_ref") != source_id or window.get("clock_id") != clock:
        raise PreparationError("identity_mismatch")
    if channel.get("name") == "MLII":
        ticks = _array(samples.get("time_ticks"), "time_ticks")
        indices = _array(samples.get("source_indices"), "source_indices")
        expected = start + np.arange(WINDOW_SAMPLES)
        if (not np.array_equal(ticks, expected) or not np.array_equal(indices, expected)
                or channel.get("lead") != "MLII"
                or timebase.get("uniform_period_ticks") != 1
                or timebase.get("timestamp_origin") != "uniform_source_reconstructed"):
            raise PreparationError("incomplete_native_support")
        return prepare_mitbih(samples.get("values"), channel_name=channel.get("name"),
                              unit=channel.get("unit"), sampling_rate_hz=frequency,
                              window_start_tick=start, grid_origin_tick=timebase.get("grid_origin_tick"),
                              source_id=source_id, signal_epoch_id=epoch, clock_id=clock,
                              data_complete_until_tick=frontier)
    context = window.get("own_preparation_context")
    if timebase.get("timestamp_origin") != "source_observed" or timebase.get("uniform_period_ticks") is not None:
        raise PreparationError("observed_adc_clock_required")
    if context is not None and (not isinstance(context, Mapping)
                                or context.get("profile") != ADC_CONTEXT_VERSION):
        raise PreparationError("incompatible_context_profile")
    antecedent = context.get("antecedent") if context else None
    if antecedent is not None and (not isinstance(antecedent, Mapping)
                                  or antecedent.get("channel_ref") != window.get("channel_ref")):
        raise PreparationError("left_context_channel_mismatch")
    return prepare_adc(samples.get("values"), samples.get("time_ticks"), samples.get("source_indices"),
                       window_start_tick=start, grid_origin_tick=timebase.get("grid_origin_tick"),
                       source_id=source_id, signal_epoch_id=epoch, clock_id=clock,
                       data_complete_until_tick=frontier, ticks_per_second=frequency,
                       channel_name=channel.get("name"), unit=channel.get("unit"),
                       lead=channel.get("lead"), left_context=antecedent)
