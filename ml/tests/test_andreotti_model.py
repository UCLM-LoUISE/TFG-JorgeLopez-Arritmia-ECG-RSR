"""#138 engineering: fabricated vectors only, CPU, batches at most two."""
from copy import deepcopy
import io
import math
from pathlib import Path
import sys
import unittest

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from andreotti_model import (ARCHITECTURE, AndreottiResNet,
                              PopulationBatchNorm1d, _SameConv,
                              build_model, prepare_windows)


def fabricated_batch(batch=1):
    # Formula deliberately unrelated to any ECG: two deterministic ramps.
    ticks = torch.arange(3600, dtype=torch.float32)
    return torch.stack([((ticks % (31 + item)) - 15) / 16
                        for item in range(batch)])[:, :, None]


class PreparationTests(unittest.TestCase):
    def test_float64_population_formula_float32_result_and_input_immutable(self):
        x = np.arange(3600, dtype=np.float64)[None, :] + 2**40
        before = x.copy()
        result, valid, reasons = prepare_windows(x)
        expected = ((x - x.mean(axis=1, keepdims=True)) /
                    x.std(axis=1, ddof=0, keepdims=True)).astype(np.float32)
        np.testing.assert_array_equal(result[:, :, 0], expected)
        np.testing.assert_array_equal(x, before)
        np.testing.assert_array_equal(valid, [True])
        self.assertEqual(reasons, [None])
        self.assertEqual(result.dtype, np.float32)
        self.assertAlmostEqual(float(result.mean()), 0, places=6)
        self.assertAlmostEqual(float(result.std(ddof=0)), 1, places=6)

    def test_preparation_independent_of_other_windows_and_previous_calls(self):
        first = np.arange(3600, dtype=np.float64)
        companion = (np.arange(3600, dtype=np.float64) % 19) * 12345
        alone = prepare_windows(first[None, :])[0]
        together = prepare_windows(np.stack([first, companion]))[0][:1]
        prepare_windows(companion[None, :])
        later = prepare_windows(first[None, :])[0]
        np.testing.assert_array_equal(alone, together)
        np.testing.assert_array_equal(alone, later)

    def test_invalid_windows_preserve_full_population_positions(self):
        x = np.stack([np.arange(3600, dtype=np.float64)] * 5)
        x[1] = 4
        x[2, 15] = np.nan
        x[3, 28] = np.inf
        result, valid, reasons = prepare_windows(x)
        self.assertEqual(result.shape, (2, 3600, 1))
        np.testing.assert_array_equal(valid, [True, False, False, False, True])
        self.assertEqual(reasons, [None, "sigma_zero", "input_nonfinite",
                                   "input_nonfinite", None])
        np.testing.assert_array_equal(result[0], result[1])

    def test_wrong_length_is_unavailable_not_resampled_or_padded(self):
        for length in (0, 3599, 3601):
            result, mask, reasons = prepare_windows(np.zeros((2, length, 1)))
            self.assertEqual(result.shape, (0, 3600, 1))
            np.testing.assert_array_equal(mask, [False, False])
            self.assertEqual(reasons, ["invalid_length"] * 2)

    def test_empty_batch_retains_shape_and_empty_inventory(self):
        result, valid, reasons = prepare_windows(np.empty((0, 3600, 1)))
        self.assertEqual(result.shape, (0, 3600, 1))
        self.assertEqual(valid.shape, (0,))
        self.assertEqual(reasons, [])

    def test_numeric_overflow_records_unavailability_without_imputation(self):
        x = np.empty((1, 3600), dtype=np.float64)
        x[:, ::2] = np.finfo(np.float64).max
        x[:, 1::2] = -np.finfo(np.float64).max
        result, valid, reasons = prepare_windows(x)
        self.assertEqual(result.shape, (0, 3600, 1))
        self.assertFalse(valid[0])
        self.assertEqual(reasons, ["sigma_nonfinite"])

    def test_malformed_batch_contract_rejected(self):
        for x in (np.zeros(3600), np.zeros((1, 3600, 2)),
                  np.zeros((1, 3600), dtype=complex),
                  np.zeros((1, 3600), dtype=bool), np.array([["x"]])):
            with self.subTest(shape=x.shape, dtype=x.dtype):
                with self.assertRaises(ValueError):
                    prepare_windows(x)


class BatchNormalizationTests(unittest.TestCase):
    def test_population_forward_and_running_variance_not_bessel_corrected(self):
        layer = PopulationBatchNorm1d(2).train()
        x = torch.tensor([[[0., 2., 4.], [1., 3., 9.]],
                          [[2., 4., 6.], [3., 5., 7.]]])
        values = x.numpy().astype(np.float64)
        mean = values.mean(axis=(0, 2))
        variance = values.var(axis=(0, 2), ddof=0)
        expected = ((values - mean[None, :, None]) /
                    np.sqrt(variance[None, :, None] + .001))
        result = layer(x)
        np.testing.assert_allclose(result.detach().numpy(), expected, atol=2e-7)
        np.testing.assert_allclose(layer.running_mean.numpy(), .01 * mean, atol=1e-8)
        np.testing.assert_allclose(layer.running_var.numpy(), .99 + .01 * variance,
                                   atol=1e-7)
        self.assertFalse(np.allclose(layer.running_var.numpy(),
                                    .99 + .01 * values.var(axis=(0, 2), ddof=1)))

    def test_evaluation_uses_training_statistics_without_update(self):
        layer = PopulationBatchNorm1d(1)
        layer(torch.tensor([[[0., 2.]]]))
        layer.eval()
        before = deepcopy(layer.state_dict())
        x = torch.tensor([[[8., 9.]]])
        expected = (x - before["running_mean"][None, :, None]) / torch.sqrt(
            before["running_var"][None, :, None] + .001)
        torch.testing.assert_close(layer(x), expected, atol=1e-6, rtol=1e-6)
        for key, value in before.items():
            self.assertTrue(torch.equal(value, layer.state_dict()[key]))


class AndreottiTopologyTests(unittest.TestCase):
    def test_parameter_count_topology_and_exact_operation_order(self):
        model = AndreottiResNet()
        self.assertEqual(sum(p.numel() for p in model.parameters()), 834210)
        convolutions = [m for m in model.modules() if isinstance(m, nn.Conv1d)]
        self.assertEqual(sum(m.kernel_size == (16,) for m in convolutions), 33)
        self.assertEqual(sum(m.kernel_size == (1,) for m in convolutions), 3)
        self.assertEqual(sum(isinstance(m, PopulationBatchNorm1d)
                             for m in model.modules()), 33)
        self.assertEqual([i + 1 for i, block in enumerate(model.blocks)
                          if isinstance(block.shortcut, nn.Conv1d)], [6, 10, 14])
        self.assertEqual([i + 1 for i, block in enumerate(model.blocks)
                          if isinstance(block.pool, nn.MaxPool1d)],
                         [1, 3, 5, 7, 9, 11, 13, 15])
        self.assertEqual([type(m).__name__ for m in model.stem],
                         ["_SameConv", "ReLU", "PopulationBatchNorm1d"])
        self.assertEqual([type(m).__name__ for m in model.blocks[0].path],
                         ["_SameConv", "ReLU", "PopulationBatchNorm1d", "Dropout", "_SameConv"])
        self.assertEqual([type(m).__name__ for m in model.blocks[1].path],
                         ["PopulationBatchNorm1d", "ReLU", "Dropout", "_SameConv",
                          "PopulationBatchNorm1d", "ReLU", "Dropout", "_SameConv"])
        self.assertTrue(all(m.p == .5 for m in model.modules() if isinstance(m, nn.Dropout)))

    def test_same_padding_asymmetric_impulse_matches_independent_sum(self):
        layer = _SameConv(1, 1)
        with torch.no_grad():
            layer.conv.weight.fill_(1)
            layer.conv.bias.zero_()
        source = np.arange(19, dtype=np.float32)
        expected = [sum(source[max(0, i - 7):min(len(source), i + 9)])
                    for i in range(len(source))]
        result = layer(torch.tensor(source)[None, None, :])
        np.testing.assert_array_equal(result.detach().numpy()[0, 0], expected)

    def test_shapes_intermediate_lengths_channels_and_flatten_order(self):
        model = AndreottiResNet().eval()
        actual = []
        captured = {}
        handles = [block.register_forward_hook(
            lambda module, args, result: actual.append(tuple(result.shape[1:])))
                   for block in model.blocks]
        handles.append(model.final.register_forward_hook(
            lambda module, args, result: captured.update(final=result.detach().clone())))
        handles.append(model.classifier.register_forward_pre_hook(
            lambda module, args: captured.update(flat=args[0].detach().clone())))
        x = fabricated_batch(2)
        before = x.clone()
        with torch.inference_mode():
            result = model(x)
        for handle in handles:
            handle.remove()
        self.assertEqual(actual, [(16, 1800), (16, 1800), (16, 900), (16, 900),
                                  (16, 450), (32, 450), (32, 225), (32, 225),
                                  (32, 112), (48, 112), (48, 56), (48, 56),
                                  (48, 28), (64, 28), (64, 14), (64, 14)])
        self.assertEqual(result.shape, (2, 2))
        self.assertEqual(result.dtype, torch.float32)
        self.assertTrue(torch.equal(x, before))
        torch.testing.assert_close(captured["flat"], captured["final"].transpose(1, 2).reshape(2, 896),
                                   rtol=0, atol=0)

    def test_construction_seed_glorot_bounds_zero_bias_and_initial_bn_state(self):
        torch.random.default_generator.manual_seed(42)
        first = AndreottiResNet()
        torch.random.default_generator.manual_seed(42)
        second = AndreottiResNet()
        for key, value in first.state_dict().items():
            self.assertTrue(torch.equal(value, second.state_dict()[key]))
        for layer in first.modules():
            if isinstance(layer, (nn.Conv1d, nn.Linear)):
                fan_in, fan_out = nn.init._calculate_fan_in_and_fan_out(layer.weight)
                limit = math.sqrt(6 / (fan_in + fan_out))
                self.assertLessEqual(float(layer.weight.detach().abs().max()), limit)
                self.assertTrue(torch.equal(layer.bias, torch.zeros_like(layer.bias)))
            if isinstance(layer, PopulationBatchNorm1d):
                self.assertTrue(torch.equal(layer.weight, torch.ones_like(layer.weight)))
                self.assertTrue(torch.equal(layer.running_var, torch.ones_like(layer.running_var)))
                self.assertTrue(torch.equal(layer.running_mean, torch.zeros_like(layer.running_mean)))

    def test_full_window_artificial_backward_is_finite_cpu_only(self):
        torch.random.default_generator.manual_seed(42)
        model = AndreottiResNet().train()
        x = fabricated_batch(2).requires_grad_()
        logits = model(x)
        loss = nn.functional.cross_entropy(logits, torch.tensor([0, 1]),
                                            weight=torch.tensor([.75, 1.5]))
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertTrue(torch.isfinite(x.grad).all())
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all()
                            for p in model.parameters()))
        self.assertTrue(all(p.device.type == "cpu" for p in model.parameters()))

    def test_eval_independence_and_state_dict_serialization(self):
        model = AndreottiResNet().eval()
        x = fabricated_batch(2)
        with torch.inference_mode():
            alone = model(x[:1])
            together = model(x)[:1]
            model(x.flip(1))
            after = model(x[:1])
        torch.testing.assert_close(alone, together, atol=2e-5, rtol=2e-5)
        torch.testing.assert_close(alone, after, atol=0, rtol=0)
        buffer = io.BytesIO()
        torch.save(model.state_dict(), buffer)
        buffer.seek(0)
        restored = AndreottiResNet().eval()
        restored.load_state_dict(torch.load(buffer, map_location="cpu", weights_only=True), strict=True)
        with torch.inference_mode():
            torch.testing.assert_close(alone, restored(x[:1]), atol=0, rtol=0)
        broken = deepcopy(restored.state_dict())
        broken.pop("classifier.weight")
        with self.assertRaises(RuntimeError):
            restored.load_state_dict(broken, strict=True)

    def test_invalid_inputs_and_nonfinite_output_rejected(self):
        model = AndreottiResNet().eval()
        for value in (torch.zeros(1, 3599, 1), torch.zeros(1, 3600, 2),
                      torch.zeros(0, 3600, 1), torch.zeros(1, 3600, 1, dtype=torch.float64),
                      np.zeros((1, 3600, 1)), torch.full((1, 3600, 1), float("nan"))):
            with self.assertRaises(ValueError):
                model(value)
        with torch.no_grad():
            model.classifier.bias[0] = float("nan")
            with self.assertRaisesRegex(ValueError, "output is nonfinite"):
                model(fabricated_batch())

    def test_foreign_architecture_and_length_are_not_silently_accepted(self):
        config = {"family": "Andreotti_ResNet", "architecture": deepcopy(ARCHITECTURE)}
        self.assertIsInstance(build_model(config), AndreottiResNet)
        bad = deepcopy(config)
        bad["architecture"]["dropout"] = .1
        for candidate in (bad, {"family": "TCN", "architecture": ARCHITECTURE}, {}, []):
            with self.assertRaises(ValueError):
                build_model(candidate)
        for length in (True, 3600., 3599, 9000):
            with self.assertRaises(ValueError):
                AndreottiResNet(window_samples=length)
