"""Artificial CPU regressions only; no WFDB, checkpoints or trained forwards."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from scipy.signal import sosfilt, sosfilt_zi

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from own_preparation import (ADC_CONTEXT_VERSION, PreparationError, prepare_adc,
                             prepare_mitbih, prepare_window, preparation_hash,
                             preparation_spec)


def native_signal():
    time = np.arange(3600, dtype=np.float64) / 360
    return np.sin(2 * np.pi * 1.3 * time) + 0.2 * np.cos(2 * np.pi * 31 * time)


def adc_fixture(start=0, first_index=1001):
    ticks = np.arange(start, start + 10000, 5)
    values = 510.0 + 43 * np.sin(ticks / 83.0) + 7 * np.cos(ticks / 23.0)
    indices = np.arange(first_index, first_index + ticks.size)
    metadata = dict(window_start_tick=start, grid_origin_tick=0,
                    source_id="fixture:A0", signal_epoch_id="epoch-A",
                    clock_id="clock-A", data_complete_until_tick=start + 10000)
    return values, ticks, indices, metadata


def consumer_fixture():
    values, ticks, indices, metadata = adc_fixture()
    return {
        "identity": {"source_id": metadata["source_id"]},
        "source_ref": metadata["source_id"], "signal_epoch_id": "epoch-A",
        "channel_ref": "fixture:A0:channel",
        "channel": {"name": "A0", "unit": "ADC_count", "lead": "unknown"},
        "clock_id": "clock-A",
        "timebase": {"clock_id": "clock-A", "ticks_per_second": 1000,
                     "grid_origin_tick": 0, "uniform_period_ticks": None,
                     "timestamp_origin": "source_observed"},
        "start_tick": 0, "end_tick": 10000, "decision_time": 10000,
        "availability": "ready", "technical_quality": {"status": "pass"},
        "continuity_events": [],
        "samples": {"values": values.tolist(), "time_ticks": ticks.tolist(),
                    "source_indices": indices.tolist()},
        "own_preparation_context": {"profile": ADC_CONTEXT_VERSION, "antecedent": None},
    }


class PreparationTests(unittest.TestCase):
    def assert_rejected(self, code, function, *args, **kwargs):
        with self.assertRaises(PreparationError) as context:
            function(*args, **kwargs)
        self.assertEqual(context.exception.code, code)

    def test_native_recipe_formula_raw_unchanged_and_hash(self):
        values = native_signal()
        before = values.copy()
        result = prepare_mitbih(values)
        sos = np.asarray(preparation_spec()["filter"]["sos"])
        filtered, _ = sosfilt(sos, values, zi=sosfilt_zi(sos) * values[0])
        manual = ((filtered - filtered.mean()) / filtered.std()).astype("<f4")[:, None]
        np.testing.assert_array_equal(result.tensor, manual)
        np.testing.assert_array_equal(values, before)
        self.assertEqual(result.tensor.shape, (3600, 1))
        self.assertEqual(result.tensor.dtype, np.float32)
        self.assertFalse(result.tensor.flags.writeable)
        self.assertEqual(result.tensor_sha256, hashlib.sha256(manual.tobytes()).hexdigest())
        self.assertEqual(result.metadata["preparation_sha256"], preparation_hash())
        json.dumps(result.metadata, allow_nan=False)

    def test_gain_and_offset_normalized_without_population_fit(self):
        base = prepare_mitbih(native_signal()).tensor
        changed = prepare_mitbih(native_signal() * 17 + 523).tensor
        np.testing.assert_allclose(base, changed, rtol=0, atol=1e-6)

    def test_native_contract_origin_channel_unit_length(self):
        for kwargs in ({"channel_name": "V1"}, {"unit": "ADC_count"},
                       {"sampling_rate_hz": 200}, {"grid_origin_tick": 100},
                       {"window_start_tick": 100}):
            with self.subTest(kwargs=kwargs):
                self.assert_rejected("incompatible_reference_profile", prepare_mitbih,
                                     native_signal(), **kwargs)
        self.assert_rejected("incomplete_native_support", prepare_mitbih, native_signal()[:-1])

    def test_nonfinite_and_near_constant_never_become_class_zero(self):
        for bad in (float("nan"), float("inf"), -float("inf")):
            values = native_signal()
            values[100] = bad
            self.assert_rejected("nonfinite", prepare_mitbih, values)
        for values in (np.ones(3600), np.ones(3600) + native_signal() * 1e-12):
            self.assert_rejected("near_constant", prepare_mitbih, values)
        self.assert_rejected("nonfinite_statistics", prepare_mitbih, native_signal() * 1e300)

    def test_adc_variable_count_true_clock_nonzero_index(self):
        values, ticks, indices, meta = adc_fixture()
        keep = np.arange(0, len(ticks), 2)
        # ADC observed at 100Hz, never assumed sample_index/200 or 3600 native values.
        result = prepare_adc(values[keep], ticks[keep], np.arange(500, 1500), **meta)
        self.assertEqual(result.metadata["raw_sample_count"], 1000)
        self.assertEqual(result.metadata["observed_reading_cadence_hz"], 100)
        self.assertEqual(result.metadata["raw_first_index"], 500)
        self.assertGreater(result.metadata["right_hold_points"], 0)

    def test_adc_requires_accredited_closure_and_stable_anchor(self):
        values, ticks, indices, meta = adc_fixture()
        meta["data_complete_until_tick"] = 9999
        self.assert_rejected("window_not_closed", prepare_adc, values, ticks, indices, **meta)
        meta["data_complete_until_tick"] = 10001
        meta["window_start_tick"] = 1
        self.assert_rejected("window_reanchored", prepare_adc, values, ticks, indices, **meta)

    def test_adc_has_different_origin_rule_from_reference(self):
        values, ticks, indices, meta = adc_fixture()
        ticks = ticks + 1234
        meta.update(window_start_tick=1234, grid_origin_tick=1234, data_complete_until_tick=11234)
        actual = prepare_adc(values, ticks, indices, **meta)
        self.assertEqual(actual.metadata["grid_origin_tick"], 1234)

    def test_successor_amplitude_never_enters_tensor(self):
        values, ticks, indices, meta = adc_fixture()
        expected = prepare_adc(values, ticks, indices, **meta)
        for value in (-1e30, 9999.0, float("nan"), float("inf")):
            result = prepare_adc(np.append(values, value), np.append(ticks, 10000),
                                 np.append(indices, indices[-1] + 1), **meta)
            self.assertEqual(result.tensor_sha256, expected.tensor_sha256)
            self.assertEqual(result.metadata, expected.metadata)

    def test_left_support_required_and_real_identity_continuity(self):
        values, ticks, indices, meta = adc_fixture(10000)
        ticks += 2
        self.assert_rejected("left_context_missing", prepare_adc, values, ticks, indices, **meta)
        context = {"value": 500, "tick": 9997, "index": 1000,
                   "source_ref": "fixture:A0", "signal_epoch_id": "epoch-A", "clock_id": "clock-A"}
        result = prepare_adc(values, ticks, indices, **meta, left_context=context)
        self.assertTrue(result.metadata["left_context_used"])
        for key, value, code in (("signal_epoch_id", "old", "left_context_identity_mismatch"),
                                 ("source_ref", "other", "left_context_identity_mismatch"),
                                 ("clock_id", "other", "left_context_identity_mismatch"),
                                 ("tick", 9980, "left_context_discontinuous"),
                                 ("index", 999, "left_context_discontinuous")):
            with self.subTest(key=key):
                self.assert_rejected(code, prepare_adc, values, ticks, indices,
                                     **meta, left_context={**context, key: value})

    def test_right_hold_is_bounded_and_identified(self):
        values, ticks, indices, meta = adc_fixture()
        expected = prepare_adc(values, ticks, indices, **meta)
        self.assertEqual(expected.metadata["right_hold_points"], 1)
        self.assertAlmostEqual(expected.metadata["right_hold_max_age_ms"], 2.2222222222)
        self.assert_rejected("right_edge_unsupported", prepare_adc,
                             values[:-3], ticks[:-3], indices[:-3], **meta)

    def test_internal_gaps_duplicates_and_index_losses_rejected(self):
        values, ticks, indices, meta = adc_fixture()
        gap = np.ones(len(values), dtype=bool)
        gap[100:104] = False
        self.assert_rejected("time_gap", prepare_adc, values[gap], ticks[gap],
                             np.arange(np.count_nonzero(gap)), **meta)
        indices[100:] += 1
        self.assert_rejected("index_gap", prepare_adc, values, ticks, indices, **meta)
        indices[100:] -= 1
        ticks[100] = ticks[99]
        self.assert_rejected("clock_regression_or_duplicate", prepare_adc, values, ticks, indices, **meta)

    def test_gap_limit_is_15ms_not_adjusted_by_prediction(self):
        ticks = np.arange(0, 10000, 15)
        values = 510 + 40 * np.sin(ticks / 80)
        _, _, _, meta = adc_fixture()
        self.assertEqual(prepare_adc(values, ticks, np.arange(len(ticks)), **meta).tensor.shape, (3600, 1))
        ticks[100:] += 1
        self.assert_rejected("time_gap", prepare_adc, values, ticks, np.arange(len(ticks)), **meta)

    def test_adc_nonfinite_out_of_range_saturation_and_constant(self):
        values, ticks, indices, meta = adc_fixture()
        for value, code in ((float("nan"), "nonfinite"), (-1, "adc_out_of_range"),
                            (1024, "adc_out_of_range")):
            altered = values.copy()
            altered[100] = value
            self.assert_rejected(code, prepare_adc, altered, ticks, indices, **meta)
        saturated = values.copy()
        saturated[:20] = 1023
        self.assert_rejected("adc_saturated", prepare_adc, saturated, ticks, indices, **meta)
        self.assert_rejected("near_constant", prepare_adc, np.full_like(values, 510), ticks, indices, **meta)

    def test_source_epoch_clock_changes_reject_without_repair(self):
        values, ticks, indices, meta = adc_fixture()
        for field, identity in (("sample_source_ids", "fixture:A0"),
                                ("sample_epoch_ids", "epoch-A"), ("sample_clock_ids", "clock-A")):
            sequence = [identity] * len(values)
            sequence[100] = "changed"
            self.assert_rejected("source_epoch_clock_changed", prepare_adc,
                                 values, ticks, indices, **meta, **{field: sequence})

    def test_partition_invariance_and_no_cross_window_filter_state(self):
        values, ticks, indices, meta = adc_fixture()
        expected = prepare_adc(values, ticks, indices, **meta)
        for batch_size in (1, 10, 32, 8192):
            chunks = [slice(i, i + batch_size) for i in range(0, len(values), batch_size)]
            result = prepare_adc(*(np.concatenate([arr[part] for part in chunks])
                                   for arr in (values, ticks, indices)), **meta)
            self.assertEqual(result.tensor_sha256, expected.tensor_sha256)
            self.assertEqual(result.metadata, expected.metadata)
        prepare_mitbih(native_signal() * 1000 + 0.5)
        self.assertEqual(prepare_adc(values, ticks, indices, **meta).tensor_sha256, expected.tensor_sha256)

    def test_consumer_bridge_matches_offline_without_labels(self):
        window = consumer_fixture()
        before = deepcopy(window)
        expected = prepare_adc(*adc_fixture()[:3], **adc_fixture()[3])
        for reference in (None, {"eligible": False, "label": "mixed"},
                          {"eligible": True, "label": "AFIB"}, {"label": "other"}):
            window["expected"] = reference
            result = prepare_window(window)
            self.assertEqual(result.tensor_sha256, expected.tensor_sha256)
        window.pop("expected")
        self.assertEqual(window, before)

    def test_bridge_rejects_notready_and_unclosed_or_different_identity(self):
        for key, value, code in (("availability", "not_ready", "analytical_window_not_ready"),
                                 ("decision_time", 9999, "window_not_closed"),
                                 ("source_ref", "other", "identity_mismatch"),
                                 ("clock_id", "old", "identity_mismatch"),
                                 ("continuity_events", [{"kind": "gap"}], "continuity_event")):
            window = consumer_fixture()
            window[key] = value
            self.assert_rejected(code, prepare_window, window)

    def test_bridge_rejects_processed_view_and_fabricated_clock(self):
        window = consumer_fixture()
        window["preparation_ref"] = "visual-filter"
        self.assert_rejected("raw_input_required", prepare_window, window)
        window["preparation_ref"] = None
        window["timebase"]["timestamp_origin"] = "MQTT_arrival"
        self.assert_rejected("observed_adc_clock_required", prepare_window, window)

    def test_bad_metadata_and_unsafe_numeric_indices_fail_explicitly(self):
        window = consumer_fixture()
        window["technical_quality"] = None
        self.assert_rejected("analytical_window_not_ready", prepare_window, window)
        values, ticks, indices, meta = adc_fixture()
        indices = indices.astype(np.float64) + 2**53
        self.assert_rejected("invalid_original_ticks_or_indices", prepare_adc, values, ticks, indices, **meta)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import torch
        from own_model import OwnRhythmNet, architecture_spec
        cls.torch = torch
        cls.network_type = OwnRhythmNet
        cls.architecture_spec = staticmethod(architecture_spec)
        torch.set_num_threads(1)

    def test_receptive_fields_capacity_and_dilation_only_ablation(self):
        first, second = self.architecture_spec("C1"), self.architecture_spec("C2")
        self.assertEqual(first["receptive_field_samples"], 161)
        self.assertEqual(second["receptive_field_samples"], 4177)
        self.assertEqual(first["parameters"], second["parameters"])
        for field in ("configuration", "dilations", "receptive_field_samples"):
            first.pop(field)
            second.pop(field)
        self.assertEqual(first, second)

    def test_initialized_cpu_logits_not_constant_and_checkpoint_reload(self):
        torch = self.torch
        for configuration in ("C1", "C2"):
            with self.subTest(configuration=configuration):
                torch.manual_seed(42)
                model = self.network_type(configuration).eval()
                x = torch.from_numpy(np.stack([native_signal(), native_signal() * 0.2])[:, :, None].astype(np.float32))
                with torch.no_grad():
                    logits = model(x)
                self.assertEqual(tuple(logits.shape), (2, 2))
                self.assertTrue(torch.isfinite(logits).all())
                self.assertFalse(torch.equal(logits[0], logits[1]))
                self.assertEqual(sum(p.numel() for p in model.parameters()), 54634)
                buffer = io.BytesIO()
                torch.save(model.state_dict(), buffer)
                buffer.seek(0)
                reloaded = self.network_type(configuration).eval()
                reloaded.load_state_dict(torch.load(buffer, weights_only=True, map_location="cpu"), strict=True)
                with torch.no_grad():
                    torch.testing.assert_close(reloaded(x), logits, atol=0, rtol=0)

    def test_shape_dtype_and_nonfinite_rejected(self):
        torch = self.torch
        model = self.network_type("C1").eval()
        for invalid in (torch.zeros(1, 3599, 1), torch.zeros(1, 3600, 2),
                        torch.zeros(1, 3600, 1, dtype=torch.float64),
                        torch.full((1, 3600, 1), float("nan"))):
            with self.assertRaises(ValueError):
                model(invalid)


if __name__ == "__main__":
    unittest.main()
