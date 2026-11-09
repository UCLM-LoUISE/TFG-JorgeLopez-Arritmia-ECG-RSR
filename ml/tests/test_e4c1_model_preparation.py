"""E4-C1 artificial fixtures/random C1 networks only; no trained forwards/I/O."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm.own_model import OwnRhythmNet, WINDOW_SAMPLES
from rhythm import own_preparation as historical
from rhythm.own_temporal_v3 import prepare_window as prepare_e4b
from rhythm.e4c1_model import ExperimentalC1LengthNet, model_spec
from rhythm import e4c1_preparation as preparation
from test_own_temporal_e4b import cadence_window


def native_values(count):
    ticks = np.arange(count, dtype=np.float64)
    return np.sin(ticks * 0.019) + 0.2 * np.cos(ticks * 0.127) + ticks * 0.0001


def adc_fixture(length=10, end=20000, phase=0):
    start = end - length * 1000
    ticks = np.arange(start + phase, end, 5, dtype=np.int64)
    values = 500 + 40 * np.sin(ticks * 0.005) + 4 * np.cos(ticks * 0.017)
    indices = np.arange(1000, 1000 + len(ticks), dtype=np.int64)
    options = dict(length_seconds=length, window_end_tick=end, grid_origin_tick=0,
        source_id="artificial-adc", signal_epoch_id="epoch-1", clock_id="observed-ms",
        data_complete_until_tick=end)
    if phase:
        options["left_context"] = dict(source_id="artificial-adc", signal_epoch_id="epoch-1",
            clock_id="observed-ms", time_tick=int(ticks[0] - 5), source_index=999, value=501)
    return values, ticks, indices, options


class ExperimentalModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_threads = torch.get_num_threads()
        torch.set_num_threads(4)

    @classmethod
    def tearDownClass(cls):
        torch.set_num_threads(cls.original_threads)

    def setUp(self):
        torch.manual_seed(809)
        self.historical = OwnRhythmNet("C1").eval()
        self.experimental = ExperimentalC1LengthNet()
        self.experimental.load_state_dict(self.historical.state_dict(), strict=True)

    def test_state_keys_shapes_modules_and_parameter_count_are_identical(self):
        self.assertEqual(list(self.experimental.state_dict()), list(self.historical.state_dict()))
        # The root class is deliberately a separately named experimental adapter;
        # all actual numerical child modules must match the historical model.
        self.assertEqual([(name, type(module)) for name, module in self.experimental.named_modules() if name],
                         [(name, type(module)) for name, module in self.historical.named_modules() if name])
        self.assertEqual(sum(p.numel() for p in self.experimental.parameters()), 54634)
        for name, value in self.experimental.state_dict().items():
            self.assertTrue(torch.equal(value, self.historical.state_dict()[name]), name)

    def test_strict_loader_rejects_missing_or_extra_state(self):
        state = dict(self.historical.state_dict())
        del state["classifier.bias"]
        with self.assertRaises(RuntimeError):
            self.experimental.load_state_dict(state, strict=True)
        state = {**self.historical.state_dict(), "invented": torch.zeros(1)}
        with self.assertRaises(RuntimeError):
            self.experimental.load_state_dict(state, strict=True)

    def test_ten_second_every_layer_and_logits_are_exact(self):
        captured = [{}, {}]
        hooks = []
        for side, network in enumerate((self.historical, self.experimental)):
            for name, module in network.named_modules():
                if name:
                    def capture(_, __, output, side=side, name=name):
                        captured[side][name] = output.detach().clone()
                    hooks.append(module.register_forward_hook(capture))
        tensor = torch.from_numpy(native_values(3600).astype("float32")).reshape(1, 3600, 1)
        try:
            with torch.no_grad():
                expected = self.historical(tensor)
                actual = self.experimental(tensor)
        finally:
            for hook in hooks:
                hook.remove()
        self.assertEqual(set(captured[0]), set(captured[1]))
        for name in captured[0]:
            self.assertTrue(torch.equal(captured[0][name], captured[1][name]), name)
        self.assertTrue(torch.equal(expected, actual))
        expected_score = float(torch.softmax(expected, dim=1)[0, 1])
        actual_score = float(torch.softmax(actual, dim=1)[0, 1])
        self.assertEqual(expected_score, actual_score)
        self.assertEqual(expected_score > 0.21533401574318606,
                         actual_score > 0.21533401574318606)

    def test_shifted_e4b_tensors_logits_scores_and_decisions_are_exact(self):
        for start in (1800, 5400):
            window = cadence_window(start=start)
            previous = prepare_e4b(window)
            current = preparation.prepare_mitbih(window["samples"]["values"],
                length_seconds=10, window_end_tick=window["end_tick"],
                data_complete_until_tick=window["decision_time"])
            self.assertEqual(current.tensor_sha256, previous.tensor_sha256)
            tensor = torch.from_numpy(current.tensor.copy()).unsqueeze(0)
            with torch.no_grad():
                old = self.historical(tensor)
                new = self.experimental(tensor)
            self.assertTrue(torch.equal(old, new))
            self.assertTrue(torch.equal(torch.softmax(old, 1), torch.softmax(new, 1)))
            self.assertEqual(bool(torch.softmax(old, 1)[0, 1] > 0.21533401574318606),
                             bool(torch.softmax(new, 1)[0, 1] > 0.21533401574318606))

    def test_all_three_lengths_preserve_weights_bn_buffers_and_no_grad(self):
        before = {key: value.clone() for key, value in self.experimental.state_dict().items()}
        for length in (1800, 2520, 3600):
            result = self.experimental(torch.randn(1, length, 1, requires_grad=True))
            self.assertEqual(tuple(result.shape), (1, 2))
            self.assertFalse(result.requires_grad)
            for name, value in self.experimental.state_dict().items():
                self.assertTrue(torch.equal(before[name], value), name)
        self.assertTrue(all(not p.requires_grad for p in self.experimental.parameters()))

    def test_unauthorized_lengths_and_invalid_tensors_are_rejected(self):
        for count in (1, 1799, 1801, 2519, 2521, 3599, 3601):
            with self.subTest(count=count), self.assertRaises(ValueError):
                self.experimental(torch.zeros(1, count, 1))
        for tensor in (torch.zeros(0, 1800, 1), torch.zeros(1, 1800, 2),
                       torch.zeros(1, 1800, 1, dtype=torch.float64),
                       torch.full((1, 1800, 1), float("nan"))):
            with self.assertRaises(ValueError):
                self.experimental(tensor)

    def test_train_mode_and_parameter_dtype_change_are_rejected(self):
        self.experimental.train()
        with self.assertRaises(ValueError):
            self.experimental(torch.zeros(1, 1800, 1))
        self.experimental.eval().double()
        with self.assertRaises(ValueError):
            self.experimental(torch.zeros(1, 1800, 1))

    def test_original_model_guard_and_operation_counts_are_unchanged(self):
        self.assertEqual(WINDOW_SAMPLES, 3600)
        for count in (1800, 2520):
            with self.assertRaises(ValueError):
                self.historical(torch.zeros(1, count, 1))
        specification = model_spec()
        self.assertEqual(specification["macs_by_length"]["10"],
                         self.historical.spec["macs_per_window"])
        self.assertEqual(specification["macs_by_length"]["5"] - 48,
                         (specification["macs_by_length"]["10"] - 48) // 2)


class ExperimentalPreparationTests(unittest.TestCase):
    def test_common_ends_half_open_support_and_derived_sizes(self):
        for length, start in ((5, 5400), (7, 4680), (10, 3600)):
            result = preparation.prepare_mitbih(native_values(length * 360),
                length_seconds=length, window_end_tick=7200)
            self.assertEqual((result.metadata["start_tick"], result.metadata["end_tick"]), (start, 7200))
            self.assertEqual(result.tensor.shape, (length * 360, 1))
            self.assertEqual(result.metadata["derived_sample_count"], length * 360)
            self.assertFalse(result.tensor.flags.writeable)

    def test_lengths_decision_grid_and_frontier_are_guarded(self):
        for length in (0, 4, 6, 8, 11, True, 5.0):
            with self.subTest(length=length), self.assertRaises(historical.PreparationError):
                preparation.prepare_mitbih(native_values(1800), length_seconds=length, window_end_tick=7200)
        for end in (1799, 1800, 3599, 3601, 7199, 7200.5, True):
            with self.subTest(end=end), self.assertRaises(historical.PreparationError):
                preparation.prepare_mitbih(native_values(1800), length_seconds=5, window_end_tick=end)
        with self.assertRaises(historical.PreparationError):
            preparation.prepare_mitbih(native_values(1800), length_seconds=5,
                window_end_tick=7200, data_complete_until_tick=7199)

    def test_native_ten_second_exact_historical_tensor_at_common_grid(self):
        raw = native_values(3600)
        for start in (0, 3600, 7200):
            old = historical.prepare_mitbih(raw, window_start_tick=start)
            new = preparation.prepare_mitbih(raw, length_seconds=10, window_end_tick=start + 3600)
            self.assertEqual(new.tensor.tobytes(), old.tensor.tobytes())
            self.assertEqual(new.tensor_sha256, old.tensor_sha256)
            self.assertEqual(new.metadata["normalization_mean"], old.metadata["normalization_mean"])
            self.assertEqual(new.metadata["normalization_std"], old.metadata["normalization_std"])

    def test_new_preparation_identity_even_for_ten_seconds(self):
        digests = {preparation.preparation_hash(length) for length in (5, 7, 10)}
        self.assertEqual(len(digests), 3)
        self.assertNotIn(historical.preparation_hash(), digests)
        for length in (5, 7, 10):
            spec = preparation.preparation_spec(length)
            self.assertEqual(spec["filter"], historical.preparation_spec()["filter"])
            self.assertEqual(spec["normalizer"], historical.preparation_spec()["normalizer"])

    def test_short_support_is_normalized_independently_not_cropped(self):
        long_raw = native_values(3600)
        long_raw[:1800] += 200
        long_result = preparation.prepare_mitbih(long_raw, length_seconds=10, window_end_tick=7200)
        short_result = preparation.prepare_mitbih(long_raw[1800:], length_seconds=5, window_end_tick=7200)
        self.assertFalse(np.array_equal(long_result.tensor[1800:], short_result.tensor))
        changed_prefix = long_raw.copy()
        changed_prefix[:1800] -= 10000
        unchanged_short = preparation.prepare_mitbih(changed_prefix[1800:], length_seconds=5, window_end_tick=7200)
        self.assertEqual(unchanged_short.tensor_sha256, short_result.tensor_sha256)

    def test_native_raw_is_immutable_and_no_repeat_pad_or_future_accepted(self):
        raw = native_values(1800)
        before = raw.copy()
        preparation.prepare_mitbih(raw, length_seconds=5, window_end_tick=7200)
        self.assertTrue(np.array_equal(raw, before))
        for wrong in (raw[:-1], np.concatenate((raw, [1])), np.tile(raw, 2)):
            with self.assertRaises(historical.PreparationError):
                preparation.prepare_mitbih(wrong, length_seconds=5, window_end_tick=7200)

    def test_native_nonfinite_constant_and_wrong_profiles_rejected(self):
        for raw in (np.zeros(1800), np.full(1800, float("nan")), np.full(1800, float("inf"))):
            with self.assertRaises(historical.PreparationError):
                preparation.prepare_mitbih(raw, length_seconds=5, window_end_tick=7200)
        for changed in ({"sampling_rate_hz": 180}, {"channel_name": "V1"}, {"unit": "ADC_count"}, {"grid_origin_tick": 1}):
            with self.assertRaises(historical.PreparationError):
                preparation.prepare_mitbih(native_values(1800), length_seconds=5, window_end_tick=7200, **changed)

    def test_predictor_preparation_has_no_label_argument(self):
        for name in ("annotations", "expected", "reference", "FC", "rr_intervals"):
            with self.subTest(name=name), self.assertRaises(TypeError):
                preparation.prepare_mitbih(native_values(1800), length_seconds=5,
                    window_end_tick=7200, **{name: "AFIB"})

    def test_adc_three_lengths_use_original_clock_and_true_sample_count(self):
        for length in (5, 7, 10):
            values, ticks, indices, options = adc_fixture(length)
            result = preparation.prepare_adc(values, ticks, indices, **options)
            self.assertEqual(result.tensor.shape, (length * 360, 1))
            self.assertEqual(result.metadata["raw_sample_count"], length * 200)
            self.assertEqual(result.metadata["start_tick"], 20000 - length * 1000)
            self.assertEqual(result.metadata["end_tick"], 20000)
            self.assertEqual(result.metadata["ticks_per_second"], 1000)
            self.assertFalse(result.metadata["successor_amplitude_used"])

    def test_adc_ten_second_exact_historical_tensor_including_shifted_support(self):
        for end in (10000, 15000, 20000):
            values, ticks, indices, options = adc_fixture(10, end)
            current = preparation.prepare_adc(values, ticks, indices, **options)
            historical_options = {key: value for key, value in options.items()
                                  if key not in ("length_seconds", "window_end_tick")}
            historical_options.update(window_start_tick=end - 10000, grid_origin_tick=end - 10000)
            original = historical.prepare_adc(values, ticks, indices, **historical_options)
            self.assertEqual(current.tensor.tobytes(), original.tensor.tobytes())
            self.assertEqual(current.tensor_sha256, original.tensor_sha256)

    def test_adc_shifted_e4b_original_clock_parity(self):
        window = cadence_window(True, 5000)
        original = prepare_e4b(window)
        samples = window["samples"]
        current = preparation.prepare_adc(samples["values"], samples["time_ticks"], samples["source_indices"],
            length_seconds=10, window_end_tick=window["end_tick"], grid_origin_tick=0,
            source_id=window["source_ref"], signal_epoch_id=window["signal_epoch_id"],
            clock_id=window["clock_id"], data_complete_until_tick=window["decision_time"])
        self.assertEqual(current.tensor_sha256, original.tensor_sha256)

    def test_adc_real_antecedent_rule_and_raw_immutability(self):
        values, ticks, indices, options = adc_fixture(7, phase=2)
        before = (values.copy(), ticks.copy(), indices.copy(), deepcopy(options))
        result = preparation.prepare_adc(values, ticks, indices, **options)
        self.assertTrue(result.metadata["left_context_used"])
        for original, actual in zip(before[:3], (values, ticks, indices)):
            self.assertTrue(np.array_equal(original, actual))
        self.assertEqual(before[3], options)
        del options["left_context"]
        with self.assertRaises(historical.PreparationError):
            preparation.prepare_adc(values, ticks, indices, **options)

    def test_adc_no_future_or_pre_support_amplitude_influence(self):
        values, ticks, indices, options = adc_fixture(5)
        original = preparation.prepare_adc(values, ticks, indices, **options)
        values = np.concatenate(([float("nan")], values, [float("inf")]))
        ticks = np.concatenate(([ticks[0] - 5], ticks, [options["window_end_tick"]]))
        indices = np.concatenate(([indices[0] - 1], indices, [indices[-1] + 1]))
        result = preparation.prepare_adc(values, ticks, indices, **options)
        self.assertEqual(result.tensor_sha256, original.tensor_sha256)

    def test_adc_nonfinite_gap_bad_index_saturation_and_frontier_fail_closed(self):
        mutations = [lambda v, t, i, o: v.__setitem__(10, np.nan),
                     lambda v, t, i, o: t.__setitem__(10, t[9]),
                     lambda v, t, i, o: i.__setitem__(10, i[10] + 1),
                     lambda v, t, i, o: v.__setitem__(slice(0, 10), 0),
                     lambda v, t, i, o: o.update(data_complete_until_tick=o["window_end_tick"] - 1)]
        for mutate in mutations:
            values, ticks, indices, options = adc_fixture(5)
            mutate(values, ticks, indices, options)
            with self.assertRaises(historical.PreparationError):
                preparation.prepare_adc(values, ticks, indices, **options)
        values, ticks, indices, options = adc_fixture(5)
        keep = np.ones(len(values), dtype=bool)
        keep[5:10] = False
        with self.assertRaises(historical.PreparationError):
            preparation.prepare_adc(values[keep], ticks[keep], np.arange(np.count_nonzero(keep)), **options)

    def test_adc_context_identity_and_per_sample_identity_are_guarded(self):
        values, ticks, indices, options = adc_fixture(5, phase=2)
        for field in ("source_id", "signal_epoch_id", "clock_id"):
            changed = deepcopy(options)
            changed["left_context"][field] = "other"
            with self.assertRaises(historical.PreparationError):
                preparation.prepare_adc(values, ticks, indices, **changed)
        options["sample_source_ids"] = ["other"] * len(values)
        with self.assertRaises(historical.PreparationError):
            preparation.prepare_adc(values, ticks, indices, **options)


if __name__ == "__main__":
    unittest.main()
