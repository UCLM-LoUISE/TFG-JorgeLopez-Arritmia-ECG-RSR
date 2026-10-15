"""#123: pruebas CPU artificiales, sin señales ni reservas científicas."""
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from fcn_model import (FCN, EXPECTED_PARAMETERS, class_weights,
                       configure_determinism, fit_normalizer, make_optimizer,
                       normalize_windows, predict_from_logits,
                       validate_normalizer, weighted_cross_entropy)


def setUpModule():
    configure_determinism(cuda=False)


class NormalizationTests(unittest.TestCase):
    def test_manual_global_population_formula_and_json(self):
        train = np.array([[1., 2.], [3., 4.]])
        params = fit_normalizer(train, fixture=True)
        self.assertEqual(params["mu"], 2.5)
        self.assertAlmostEqual(params["sigma"], np.sqrt(1.25), places=14)
        self.assertEqual(params["n"], 4)
        self.assertEqual(params["window_count"], 2)
        decoded = json.loads(json.dumps(params, allow_nan=False))
        got = normalize_windows(train, decoded, fixture=True)
        expected = ((train - 2.5) / np.sqrt(1.25)).astype(np.float32)
        np.testing.assert_array_equal(got, expected)
        self.assertEqual(got.dtype, np.float32)

    def test_validation_does_not_refit_or_mutate_train(self):
        train = np.array([[1., 3.], [2., 8.]])
        original = train.copy()
        params = fit_normalizer(train, fixture=True)
        before = deepcopy(params)
        normalize_windows(np.array([[100., 101.]]), params, fixture=True)
        normalize_windows(np.array([[-500., -400.]]), params, fixture=True)
        self.assertEqual(before, params)
        np.testing.assert_array_equal(train, original)
        self.assertEqual(fit_normalizer(train, fixture=True), before)

    def test_constant_individual_window_remains_available(self):
        params = fit_normalizer(np.array([[0., 0.], [2., 2.]]), fixture=True)
        actual = normalize_windows(np.array([[1., 1.], [3., 3.]]), params, fixture=True)
        np.testing.assert_array_equal(actual, [[0., 0.], [2., 2.]])

    def test_zero_global_variance_rejected(self):
        with self.assertRaisesRegex(ValueError, "varianza"):
            fit_normalizer(np.ones((2, 8)), fixture=True)

    def test_epsilon_is_fixed_floor_not_validation_fit(self):
        x = np.array([[0., 1e-12]])
        params = fit_normalizer(x, fixture=True)
        expected = ((x - 5e-13) / 1e-8).astype(np.float32)
        np.testing.assert_array_equal(normalize_windows(x, params, fixture=True), expected)

    def test_nonfinite_input_and_transform_overflow_rejected(self):
        params = fit_normalizer(np.array([[0., 1.]]), fixture=True)
        for bad in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fit_normalizer(np.array([[0., bad]]), fixture=True)
                with self.assertRaises(ValueError):
                    normalize_windows(np.array([[0., bad]]), params, fixture=True)
        with self.assertRaises(ValueError):
            normalize_windows(np.array([[1e300, -1e300]]), params, fixture=True)

    def test_contract_shapes_length_and_no_metadata_features(self):
        good = np.zeros((2, 3600, 1))
        good[1] = 1
        params = fit_normalizer(good)
        self.assertEqual(normalize_windows(good, params).shape, good.shape)
        for bad in (np.zeros(3600), np.zeros((2, 3599)), np.zeros((2, 3600, 2)),
                    np.empty((0, 3600)), np.array([["id", "group"]])):
            with self.subTest(shape=bad.shape):
                with self.assertRaises(ValueError):
                    fit_normalizer(bad)

    def test_normalizer_schema_and_counts_fail_closed(self):
        params = fit_normalizer(np.array([[0., 1.]]), fixture=True)
        for key, value in (("method", "other"), ("ddof", 1), ("epsilon", 1e-6),
                           ("sigma", 0), ("mu", float("nan")), ("n", 20),
                           ("window_count", True), ("dtype_output", "float64")):
            with self.subTest(field=key):
                broken = dict(params, **{key: value})
                with self.assertRaises(ValueError):
                    validate_normalizer(broken, fixture=True)


class LossPredictionTests(unittest.TestCase):
    def test_weights_manual_only_train_counts(self):
        np.testing.assert_array_equal(class_weights([0, 0, 0, 1]),
                                      np.array([2 / 3, 2], dtype=np.float32))
        for bad in ([0, 0], [1, 1], [0, 2], [0., 1.], [True, False], []):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    class_weights(bad)

    def test_weighted_mean_uses_sum_weights_denominator(self):
        logits = torch.tensor([[2., 0.], [0., 1.], [1., 0.]], requires_grad=True)
        targets = torch.tensor([0, 1, 1], dtype=torch.int64)
        weights = np.array([.5, 2.], dtype=np.float32)
        loss = weighted_cross_entropy(logits, targets, weights)
        log_probs = torch.log_softmax(logits.detach(), dim=1)
        expected = -(0.5 * log_probs[0, 0] + 2 * log_probs[1, 1]
                     + 2 * log_probs[2, 1]) / 4.5
        torch.testing.assert_close(loss.detach(), expected)
        loss.backward()
        self.assertTrue(torch.isfinite(logits.grad).all())

    def test_tie_and_scores_have_explicit_semantics(self):
        labels, scores = predict_from_logits(torch.tensor([[0., 0.], [-100., 100.], [2., 0.]]))
        self.assertEqual(labels.tolist(), [0, 1, 0])
        self.assertEqual(scores[0].tolist(), [.5, .5])
        torch.testing.assert_close(scores.sum(dim=1), torch.ones(3))

    def test_nonfinite_scores_labels_and_weights_rejected(self):
        with self.assertRaises(ValueError):
            predict_from_logits(torch.tensor([[float("nan"), 0.]]))
        with self.assertRaises(ValueError):
            weighted_cross_entropy(torch.zeros(2, 2), torch.tensor([0, -1]), [1, 1])
        with self.assertRaises(ValueError):
            weighted_cross_entropy(torch.zeros(2, 2), torch.tensor([0, 1]), [1, 0])


class ModelTests(unittest.TestCase):
    def test_production_shapes_and_parameter_count(self):
        model = FCN().eval()
        with torch.inference_mode():
            output = model(torch.zeros(1, 3600, 1))
        self.assertEqual(tuple(output.shape), (1, 2))
        self.assertEqual(sum(p.numel() for p in model.parameters()), EXPECTED_PARAMETERS)
        self.assertEqual(sum(p.numel() for p in model.parameters() if p.requires_grad), 264962)
        with self.assertRaises(ValueError):
            FCN(window_samples=32)
        for bad in (torch.zeros(1, 1, 3600), torch.zeros(1, 3600, 2),
                    torch.zeros(1, 3600, 1, dtype=torch.float64)):
            with self.assertRaises(ValueError):
                model(bad)

    def test_padding_keeps_length_and_conv_receptive_field(self):
        model = FCN(window_samples=32, fixture=True).eval()
        convs = [m for m in model.features if isinstance(m, torch.nn.Conv1d)]
        self.assertEqual([m.kernel_size for m in convs], [(8,), (5,), (3,)])
        self.assertEqual(1 + sum(m.kernel_size[0] - 1 for m in convs), 14)
        # Desactiva BN/ReLU para medir el soporte lineal exacto en un fixture.
        layers = []
        for layer in model.features:
            if isinstance(layer, torch.nn.Conv1d):
                with torch.no_grad():
                    layer.weight.fill_(1.)
                    layer.bias.zero_()
                layers.append(layer)
            elif isinstance(layer, torch.nn.ConstantPad1d):
                layers.append(layer)
        inputs = torch.zeros(1, 1, 32, requires_grad=True)
        features = torch.nn.Sequential(*layers)(inputs)
        self.assertEqual(features.shape[-1], 32)
        features[0, 0, 16].backward()
        used = torch.nonzero(inputs.grad[0, 0]).flatten().tolist()
        self.assertEqual(used, list(range(10, 24)))

    def test_backward_and_adam_parameters_are_finite(self):
        model = FCN(window_samples=32, fixture=True).train()
        optimizer = make_optimizer(model)
        self.assertEqual(optimizer.defaults["lr"], .001)
        self.assertEqual(optimizer.defaults["betas"], (.9, .999))
        self.assertFalse(optimizer.defaults["foreach"])
        self.assertFalse(optimizer.defaults["fused"])
        self.assertFalse(optimizer.defaults["decoupled_weight_decay"])
        before = deepcopy(model.state_dict())
        loss = weighted_cross_entropy(model(torch.randn(2, 32, 1)),
                                      torch.tensor([0, 1]), [1, 1])
        loss.backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all()
                            for p in model.parameters()))
        optimizer.step()
        self.assertTrue(any(not torch.equal(before[k], v) for k, v in model.state_dict().items()))

    def test_eval_does_not_mutate_bn_weights_or_optimizer(self):
        model = FCN(window_samples=32, fixture=True)
        optimizer = make_optimizer(model)
        model.train()
        loss = weighted_cross_entropy(model(torch.randn(2, 32, 1)),
                                      torch.tensor([0, 1]), [1, 1])
        loss.backward()
        optimizer.step()
        model.eval()
        before = deepcopy(model.state_dict())
        optimizer_before = deepcopy(optimizer.state_dict())
        with torch.inference_mode():
            model(torch.randn(3, 32, 1))
        for name, tensor in model.state_dict().items():
            torch.testing.assert_close(tensor, before[name], rtol=0, atol=0)
        for parameter, state in optimizer.state_dict()["state"].items():
            for name, value in state.items():
                torch.testing.assert_close(value, optimizer_before["state"][parameter][name], rtol=0, atol=0)
        model.train()
        self.assertTrue(all(m.training for m in model.modules()))

    def test_checkpoint_copy_and_serialization_preserve_buffers_and_predictions(self):
        model = FCN(window_samples=32, fixture=True)
        model(torch.randn(2, 32, 1))
        selected = deepcopy(model.state_dict())
        model.eval()
        inputs = torch.randn(2, 32, 1)
        with torch.inference_mode():
            expected = model(inputs).clone()
        with torch.no_grad():
            next(model.parameters()).add_(10.)
        storage = io.BytesIO()
        torch.save(selected, storage)
        storage.seek(0)
        restored = FCN(window_samples=32, fixture=True)
        restored.load_state_dict(torch.load(storage, map_location="cpu", weights_only=True), strict=True)
        restored.eval()
        with torch.inference_mode():
            actual = restored(inputs)
        torch.testing.assert_close(actual, expected, atol=0, rtol=0)
        for name, value in restored.state_dict().items():
            torch.testing.assert_close(value, selected[name], atol=0, rtol=0)

    def test_cpu_determinism_never_probes_cuda(self):
        with patch("torch.cuda.is_available", side_effect=AssertionError("CUDA probe")), \
                patch("torch.cuda.manual_seed_all", side_effect=AssertionError("CUDA seed")):
            configure_determinism(cuda=False)
            first = FCN(window_samples=16, fixture=True).state_dict()
            configure_determinism(cuda=False)
            second = FCN(window_samples=16, fixture=True).state_dict()
        for key in first:
            torch.testing.assert_close(first[key], second[key], atol=0, rtol=0)


if __name__ == "__main__":
    unittest.main()
