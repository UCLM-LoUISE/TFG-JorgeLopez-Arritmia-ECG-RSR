"""E4-C2 RAW support adapter; no pilot runner, ledger or source-file dependency.

ADC arithmetic below is copied from immutable e4c1_preparation, except for the
operational support guard admitting the first complete 5 s. The immutable pure
_finish supplies exactly the paired pilot filter/normalization. Metadata has
its own operational identity and never claims pilot warm-up.
"""
from collections.abc import Mapping
import hashlib
import json
import math

import numpy as np

from . import own_preparation as historical
from . import e4c1_preparation as numerical

GRID_HZ = historical.GRID_HZ
PreparationError = historical.PreparationError
ADAPTER_REVISION = "own-v3-context-adapter-e4c2/1.0.0"


def profile_metadata(length_seconds):
    numerical._length(length_seconds)
    if length_seconds == 10:
        version, digest = historical.PREPARATION_VERSION, historical.preparation_hash()
    else:
        version = f"own_v3_grid360_lowpass40_support_zscore_{length_seconds}s/1.0.0"
        spec = {"adapter_revision": ADAPTER_REVISION, "context_seconds": length_seconds,
            "historical_preparation_sha256": historical.preparation_hash(),
            "recipe": "derived360Hz_lowpass40_order2_support_zscore"}
        digest = hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"profile_preparation_ref": version, "profile_preparation_sha256": digest,
        "profile_representation_ref": f"own_sequence/derived360Hz/{length_seconds * GRID_HZ}/float32",
        "adapter_revision": ADAPTER_REVISION}


def operational_support(length_seconds, window_end_tick, ticks_per_second, grid_origin_tick):
    length = numerical._length(length_seconds)
    end = numerical._integer(window_end_tick, "window_end_tick")
    frequency = numerical._integer(ticks_per_second, "ticks_per_second")
    origin = numerical._integer(grid_origin_tick, "grid_origin_tick")
    if (frequency <= 0 or origin < 0 or end < origin + length * frequency
            or (end - origin) % (5 * frequency)):
        raise PreparationError("own_e4c2_decision_grid")
    return end - length * frequency, end


def _finish(grid, metadata, length_seconds):
    result = numerical._finish(grid, metadata, length_seconds)
    identity = profile_metadata(length_seconds)
    result.metadata.update(identity)
    result.metadata.update(preparation_version=identity["profile_preparation_ref"],
        preparation_sha256=identity["profile_preparation_sha256"],
        operational_initial_support=True, numerical_recipe="immutable_e4c1_support_recipe")
    return result


def prepare_short_window(window, length_seconds):
    """RAW input only, with its real source clock and exact half-open support."""
    if window.get("preparation_ref") is not None or window.get("representation_ref") is not None:
        raise PreparationError("raw_input_required")
    identity, timebase, channel, samples = (window.get(key, {}) for key in ("identity", "timebase", "channel", "samples"))
    if not all(isinstance(value, Mapping) for value in (identity, timebase, channel, samples)):
        raise PreparationError("invalid_window_schema")
    start, end = window["start_tick"], window["end_tick"]
    frequency, origin = timebase["ticks_per_second"], timebase["grid_origin_tick"]
    if operational_support(length_seconds, end, frequency, origin) != (start, end):
        raise PreparationError("wrong_window_duration")
    source_id, epoch, clock = identity["source_id"], window["signal_epoch_id"], timebase["clock_id"]
    if channel.get("name") == "MLII":
        ticks = historical._array(samples.get("time_ticks"), "time_ticks")
        indices = historical._array(samples.get("source_indices"), "source_indices")
        expected = start + np.arange(length_seconds * GRID_HZ)
        if (not np.array_equal(ticks, expected) or not np.array_equal(indices, expected)
                or channel.get("lead") != "MLII" or channel.get("unit") != "mV"
                or timebase.get("uniform_period_ticks") != 1
                or timebase.get("timestamp_origin") != "uniform_source_reconstructed"):
            raise PreparationError("incomplete_native_support")
        return _finish(historical._array(samples.get("values"), "values"), {
            "source_id": source_id, "signal_epoch_id": epoch, "clock_id": clock,
            "adapter": "native_mlii_mv_360", "raw_unit": "mV", "raw_channel": "MLII",
            "raw_sample_count": len(expected), "start_tick": start, "end_tick": end,
            "ticks_per_second": frequency, "grid_origin_tick": origin,
            "right_hold_points": 0, "right_hold_max_age_ms": 0.0, "left_context_used": False,
        }, length_seconds)
    context = window.get("own_preparation_context")
    if timebase.get("timestamp_origin") != "source_observed" or timebase.get("uniform_period_ticks") is not None:
        raise PreparationError("observed_adc_clock_required")
    if context is not None and (not isinstance(context, Mapping) or context.get("profile") != historical.ADC_CONTEXT_VERSION):
        raise PreparationError("incompatible_context_profile")
    antecedent = context.get("antecedent") if context else None
    if antecedent is not None and (not isinstance(antecedent, Mapping) or antecedent.get("channel_ref") != window["channel_ref"]):
        raise PreparationError("left_context_channel_mismatch")
    return prepare_adc(samples.get("values"), samples.get("time_ticks"), samples.get("source_indices"),
        length_seconds=length_seconds, window_end_tick=end, grid_origin_tick=origin,
        source_id=source_id, signal_epoch_id=epoch, clock_id=clock, data_complete_until_tick=window["decision_time"],
        ticks_per_second=frequency, channel_name=channel.get("name"), unit=channel.get("unit"),
        lead=channel.get("lead"), left_context=antecedent)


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
    start, end = operational_support(length_seconds, window_end_tick, frequency, grid_origin_tick)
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
