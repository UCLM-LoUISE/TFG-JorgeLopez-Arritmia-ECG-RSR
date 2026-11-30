"""Independent 5/7/10-second physical-support preparation for E4-C1 only.

The numerical recipe is copied transparently from frozen ``own_preparation``:
native samples or observed-clock linear ADC interpolation, causal Butterworth
40 Hz order 2 initialized from the first derived value, then per-window z-score.
Only physical support/length is parameterized. No global constants are changed,
no ten-second normalized tensor is cropped, and no acquired input is padded.
The new preparation identity differs even at ten seconds; tensor parity is a
separate executable requirement. Source authorization belongs to the pilot
manifest/reader; this module performs no file, annotation or checkpoint I/O.
"""
from __future__ import annotations

from collections.abc import Mapping
import copy
import hashlib
import json
import math
from numbers import Integral

import numpy as np
from scipy.signal import sosfilt, sosfilt_zi

from . import own_preparation as historical


PREPARATION_VERSION = "e4c1_grid360_lowpass40_support_zscore/1.0.0"
LENGTHS_SECONDS = (5, 7, 10)
DECISION_STRIDE_SECONDS = 5
GRID_HZ = historical.GRID_HZ
PreparationError = historical.PreparationError
PreparedWindow = historical.PreparedWindow


def _length(length_seconds):
    if (isinstance(length_seconds, (bool, np.bool_))
            or not isinstance(length_seconds, Integral)
            or length_seconds not in LENGTHS_SECONDS):
        raise PreparationError("e4c1_length_not_authorized")
    return int(length_seconds)


def _integer(value, name):
    result = historical._number(value, name)
    if result != math.floor(result) or abs(result) > 2**53 - 1:
        raise PreparationError("e4c1_noninteger_time", name)
    return int(result)


def support(length_seconds, window_end_tick, ticks_per_second, grid_origin_tick=0):
    """Half-open support on a shared 5 s decision grid after 10 s warm-up.

    Waiting for the largest support is specific to the paired pilot. It is not
    the initial availability of a hypothetical independent five-second system.
    """
    length = _length(length_seconds)
    end = _integer(window_end_tick, "window_end_tick")
    frequency = _integer(ticks_per_second, "ticks_per_second")
    origin = _integer(grid_origin_tick, "grid_origin_tick")
    if (frequency <= 0 or origin < 0 or end < origin + 10 * frequency
            or (end - origin) % (DECISION_STRIDE_SECONDS * frequency)):
        raise PreparationError("e4c1_common_decision_grid")
    return end - length * frequency, end


def preparation_spec(length_seconds):
    length = _length(length_seconds)
    count = GRID_HZ * length
    result = copy.deepcopy(historical.preparation_spec())
    result.update(version=PREPARATION_VERSION, window_seconds=length,
        window_samples=count, grid=f"start+k/360,k=0..{count - 1},half_open",
        tensor_shape=[count, 1], decision_stride_seconds=DECISION_STRIDE_SECONDS,
        comparison="paired_common_ends_after_ten_second_warmup",
        historical_preparation_sha256=historical.preparation_hash(),
        trained_context_seconds=10,
        outside_training_length=length != 10)
    return result


def preparation_hash(length_seconds):
    return hashlib.sha256(json.dumps(preparation_spec(length_seconds), sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _finish(grid, metadata, length_seconds):
    """Historical arithmetic/order with a support-specific size and identity."""
    length = _length(length_seconds)
    count = GRID_HZ * length
    if grid.shape != (count,) or not np.isfinite(grid).all():
        raise PreparationError("invalid_derived_grid")
    with np.errstate(over="ignore", invalid="ignore"):
        raw_std = float(np.std(grid, ddof=0))
    if not math.isfinite(raw_std):
        raise PreparationError("nonfinite_statistics")
    if raw_std <= historical.NORMALIZATION_EPSILON:
        raise PreparationError("near_constant")
    sos = np.asarray(historical.preparation_spec()["filter"]["sos"], dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore"):
        filtered, _ = sosfilt(sos, grid, zi=sosfilt_zi(sos) * grid[0])
        mu, sigma = float(np.mean(filtered)), float(np.std(filtered, ddof=0))
    if not math.isfinite(mu) or not math.isfinite(sigma):
        raise PreparationError("nonfinite_statistics")
    if sigma <= historical.NORMALIZATION_EPSILON:
        raise PreparationError("near_constant")
    with np.errstate(over="ignore", invalid="ignore"):
        tensor = np.ascontiguousarray(((filtered - mu) / sigma).astype("<f4")[:, None])
    if not np.isfinite(tensor).all():
        raise PreparationError("nonfinite_tensor")
    digest = hashlib.sha256(tensor.tobytes(order="C")).hexdigest()
    tensor.setflags(write=False)
    return PreparedWindow(tensor, {
        **metadata, "preparation_version": PREPARATION_VERSION,
        "preparation_sha256": preparation_hash(length), "raw_preserved": True,
        "derived_grid_hz": GRID_HZ, "derived_sample_count": count,
        "context_seconds": length, "decision_stride_seconds": DECISION_STRIDE_SECONDS,
        "trained_context_seconds": 10, "outside_training_length": length != 10,
        "normalization_mean": mu, "normalization_std": sigma,
        "filter_state_reset": "first_derived_value_steady_state",
        "output_shape": [count, 1], "output_dtype": "float32", "tensor_sha256": digest,
        "historical_preparation_sha256": historical.preparation_hash(),
    }, digest)


def prepare_mitbih(values, *, length_seconds, window_end_tick, grid_origin_tick=0,
                   source_id="mitbih", signal_epoch_id="record", clock_id="native360",
                   data_complete_until_tick=None, channel_name="MLII", unit="mV",
                   sampling_rate_hz=360):
    """Prepare exactly L*360 original MLII samples, already sliced to support.

    The reader must supply original indices [end-L*360,end). Neither labels nor
    full-record arrays enter this boundary. The paired pilot binds those indices
    in its frozen source manifest and records the resulting support/tensor hash.
    """
    identity = historical._identity(source_id, signal_epoch_id, clock_id)
    if (channel_name != "MLII" or unit != "mV" or sampling_rate_hz != 360
            or isinstance(sampling_rate_hz, bool) or grid_origin_tick != 0):
        raise PreparationError("incompatible_reference_profile")
    start, end = support(length_seconds, window_end_tick, 360, grid_origin_tick)
    if (data_complete_until_tick is not None
            and historical._number(data_complete_until_tick, "frontier") < end):
        raise PreparationError("window_not_closed")
    original = historical._array(values, "values")
    if original.size != GRID_HZ * length_seconds:
        raise PreparationError("incomplete_native_support")
    return _finish(original, {
        **identity, "adapter": "native_mlii_mv_360", "raw_unit": "mV",
        "raw_channel": "MLII", "raw_sample_count": int(original.size),
        "start_tick": start, "end_tick": end, "ticks_per_second": 360,
        "grid_origin_tick": 0, "right_hold_points": 0,
        "right_hold_max_age_ms": 0.0, "left_context_used": False,
    }, length_seconds)


def prepare_adc(values, time_ticks, source_indices, *, length_seconds, window_end_tick,
                grid_origin_tick, source_id, signal_epoch_id, clock_id,
                data_complete_until_tick, ticks_per_second=1000,
                channel_name="A0", unit="ADC_count", lead="unknown",
                left_context=None, sample_source_ids=None, sample_epoch_ids=None,
                sample_clock_ids=None):
    """Original-clock ADC with the same continuity, interpolation and edges.

    Interior is [t-L,t); any supplied successor amplitude is ignored, not used
    for interpolation or closure. A real same-identity contiguous antecedent is
    permitted only when the first interior observation lies after the left edge.
    """
    identity = historical._identity(source_id, signal_epoch_id, clock_id)
    frequency = historical._number(ticks_per_second, "ticks_per_second")
    if channel_name != "A0" or unit != "ADC_count" or lead != "unknown" or frequency != 1000:
        raise PreparationError("incompatible_adc_profile")
    start, end = support(length_seconds, window_end_tick, frequency, grid_origin_tick)
    max_gap = historical.MAX_GAP_SECONDS * frequency
    if historical._number(data_complete_until_tick, "frontier") < end:
        raise PreparationError("window_not_closed")
    ticks = historical._array(time_ticks, "time_ticks")
    indices = historical._array(source_indices, "source_indices")
    raw = historical._array(values, "values", finite=False)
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
    if rail_fraction >= historical.ADC_SATURATION_FRACTION:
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
        ctick = historical._number(left_context.get("time_tick", left_context.get("tick")), "context.tick")
        cindex = historical._number(left_context.get("source_index", left_context.get("index")), "context.index")
        cvalue = historical._number(left_context.get("value"), "context.value")
        if (ctick >= start or ctick < 0 or ctick != math.floor(ctick)
                or cindex < 0 or cindex != math.floor(cindex)
                or first_tick - ctick > max_gap or first_index - cindex != 1):
            raise PreparationError("left_context_discontinuous")
        if not 0 < cvalue < 1023:
            raise PreparationError("left_context_invalid_amplitude")
        ticks = np.concatenate(([ctick], ticks))
        raw = np.concatenate(([cvalue], raw))
        context_used = True
    relative_ticks = ticks - start
    grid_ticks = np.arange(GRID_HZ * length_seconds, dtype=np.float64) * (frequency / GRID_HZ)
    held = grid_ticks > relative_ticks[-1]
    max_age = float(grid_ticks[-1] - relative_ticks[-1]) if np.any(held) else 0.0
    if max_age > max_gap:
        raise PreparationError("right_edge_unsupported")
    derived = np.interp(grid_ticks, relative_ticks, raw)
    return _finish(derived, {
        **identity, "adapter": "observed_adc_true_ticks", "raw_unit": "ADC_count",
        "raw_channel": "A0", "raw_lead": "unknown", "raw_sample_count": int(count),
        "start_tick": start, "end_tick": end, "ticks_per_second": frequency,
        "grid_origin_tick": grid_origin_tick,
        "raw_first_tick": first_tick, "raw_last_tick": last_tick,
        "raw_first_index": first_index, "raw_last_index": last_index,
        "observed_reading_cadence_hz": (count - 1) * frequency / (last_tick - first_tick),
        "adc_rail_fraction": rail_fraction, "left_context_used": context_used,
        "right_hold_points": int(np.count_nonzero(held)),
        "right_hold_max_age_ms": max_age * 1000.0 / frequency,
        "interpolation": "linear_real_contiguous_only", "successor_amplitude_used": False,
    }, length_seconds)
