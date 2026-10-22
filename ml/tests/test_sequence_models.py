"""#136: ingeniería CPU con ventanas fabricadas cortas, sin campaña ni datos ECG."""
from copy import deepcopy
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from fcn_model import (class_weights, configure_determinism, predict_from_logits,
                       weighted_cross_entropy)
from sequence_models import BiLSTM, TCN, build_model


def setUpModule():
    configure_determinism(cuda=False, threads=1)


def fixture_model(family, *, length=24, dropout=0.0):
    if family == "BiLSTM":
        return BiLSTM(window_samples=length, fixture=True, hidden_size=4,
                      num_layers=1, dropout=dropout)
    return TCN(window_samples=length, fixture=True, channels=4, blocks=3,
               kernel_size=3, dropout=dropout)


class ModelContractTests(unittest.TestCase):
    def test_default_parameters_and_receptive_field_without_formal_forward(self):
        # Solo construcción/inspección: NO forward con las 3600 muestras formales.
        self.assertEqual(sum(p.numel() for p in BiLSTM().parameters()), 9090)
        tcn = TCN()
        self.assertEqual(sum(p.numel() for p in tcn.parameters()), 59234)
        self.assertEqual(tcn.receptive_field, 4093)
        self.assertEqual(tcn.dilations, tuple(2**i for i in range(10)))

    def test_production_length_and_fixture_flag_are_explicit(self):
        for cls in (BiLSTM, TCN):
            for kwargs in ({"window_samples": 24}, {"window_samples": True},
                           {"window_samples": 0}, {"window_samples": 2.5},
                           {"fixture": 1}, {"fixture": "yes"}):
                with self.subTest(cls=cls.__name__, kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        cls(**kwargs)

    def test_invalid_architecture_rejected_before_computation(self):
        cases = (
            (BiLSTM, "hidden_size", 0), (BiLSTM, "hidden_size", True),
            (BiLSTM, "num_layers", -1), (BiLSTM, "num_layers", 1.5),
            (TCN, "channels", 0), (TCN, "channels", False),
            (TCN, "blocks", -1), (TCN, "blocks", 2.5),
            (TCN, "kernel_size", 0), (TCN, "kernel_size", True),
        )
        for cls, key, value in cases:
            with self.subTest(cls=cls.__name__, key=key, value=value):
                with self.assertRaises(ValueError):
                    cls(window_samples=24, fixture=True, **{key: value})
        for cls in (BiLSTM, TCN):
            for value in (-0.1, 1.0, float("nan"), float("inf"), True, "0.1"):
                with self.subTest(cls=cls.__name__, dropout=value):
                    with self.assertRaises(ValueError):
                        cls(window_samples=24, fixture=True, dropout=value)

    def test_shapes_float32_finiteness_and_no_input_mutation(self):
        for family in ("BiLSTM", "TCN"):
            model = fixture_model(family).eval()
            for batch in (1, 3):
                with self.subTest(family=family, batch=batch):
                    values = torch.randn(batch, 24, 1)
                    before = values.clone()
                    with torch.inference_mode():
                        logits = model(values)
                    self.assertEqual(tuple(logits.shape), (batch, 2))
                    self.assertEqual(logits.dtype, torch.float32)
                    self.assertEqual(logits.device.type, "cpu")
                    self.assertTrue(torch.isfinite(logits).all())
                    self.assertTrue(torch.equal(before, values))

    def test_rejects_metadata_extra_channels_wrong_shape_dtype_and_empty_batch(self):
        bad_inputs = (torch.zeros(24), torch.zeros(1, 24), torch.zeros(1, 1, 24),
                      torch.zeros(1, 24, 2), torch.zeros(0, 24, 1),
                      torch.zeros(1, 23, 1), torch.zeros(1, 24, 1, dtype=torch.float64),
                      torch.zeros(1, 24, 1, dtype=torch.int64),
                      {"values": [0.], "group_id": "fixture"},
                      np.zeros((1, 24, 1), dtype=np.float32))
        for family in ("BiLSTM", "TCN"):
            model = fixture_model(family)
            for value in bad_inputs:
                with self.subTest(family=family, type=type(value).__name__):
                    with self.assertRaises(ValueError):
                        model(value)

    def test_nonfinite_amplitudes_rejected(self):
        for family in ("BiLSTM", "TCN"):
            model = fixture_model(family)
            for value in (float("nan"), float("inf"), -float("inf")):
                with self.subTest(family=family, value=value):
                    x = torch.zeros(1, 24, 1)
                    x[0, 7, 0] = value
                    with self.assertRaisesRegex(ValueError, "finita"):
                        model(x)

    def test_nonfinite_output_fails_closed(self):
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                model = fixture_model(family).eval()
                with torch.no_grad():
                    model.classifier.bias[0] = float("nan")
                with self.assertRaisesRegex(ValueError, "finita"):
                    model(torch.zeros(1, 24, 1))

    def test_same_seed_same_initial_state_and_all_biases_zero(self):
        for family in ("BiLSTM", "TCN"):
            configure_determinism(seed=42, threads=1, cuda=False)
            first = fixture_model(family)
            configure_determinism(seed=42, threads=1, cuda=False)
            second = fixture_model(family)
            for name, tensor in first.state_dict().items():
                with self.subTest(family=family, parameter=name):
                    self.assertTrue(torch.equal(tensor, second.state_dict()[name]))
                    if "bias" in name:
                        self.assertTrue(torch.equal(tensor, torch.zeros_like(tensor)))
            configure_determinism(seed=43, threads=1, cuda=False)
            third = fixture_model(family)
            self.assertTrue(any(not torch.equal(value, third.state_dict()[name])
                                for name, value in first.state_dict().items()))

    def test_batch_companions_and_previous_calls_do_not_change_eval_results(self):
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                model = fixture_model(family).eval()
                x = torch.randn(1, 24, 1)
                with torch.inference_mode():
                    alone = model(x)
                    together = model(torch.cat((x, torch.randn(2, 24, 1))))[:1]
                    model(torch.full((2, 24, 1), 20.))
                    after = model(x)
                torch.testing.assert_close(alone, together, atol=1e-6, rtol=1e-5)
                torch.testing.assert_close(alone, after, atol=0, rtol=0)

    def test_backward_uses_existing_weighted_loss_and_scores_contract(self):
        weights = class_weights([0, 0, 0, 1])
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                model = fixture_model(family).train()
                x = torch.randn(3, 24, 1, requires_grad=True)
                before = deepcopy(model.state_dict())
                logits = model(x)
                loss = weighted_cross_entropy(logits, torch.tensor([0, 1, 0]), weights)
                loss.backward()
                self.assertTrue(torch.isfinite(loss))
                self.assertTrue(torch.isfinite(x.grad).all())
                self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all()
                                    for p in model.parameters()))
                self.assertTrue(any(torch.count_nonzero(p.grad) > 0 for p in model.parameters()))
                # Backward técnico no ajusta parámetros ni crea un checkpoint de campaña.
                self.assertTrue(all(torch.equal(v, model.state_dict()[k])
                                    for k, v in before.items()))
                classes, scores = predict_from_logits(logits.detach())
                self.assertEqual(tuple(classes.shape), (3,))
                torch.testing.assert_close(scores.sum(dim=1), torch.ones(3))

    def test_cpu_state_dict_roundtrip_and_invalid_checkpoint(self):
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                model = fixture_model(family).eval()
                x = torch.randn(2, 24, 1)
                before = deepcopy(model.state_dict())
                artifact = io.BytesIO()
                torch.save(model.state_dict(), artifact)
                artifact.seek(0)
                restored = fixture_model(family).eval()
                restored.load_state_dict(torch.load(artifact, map_location="cpu", weights_only=True))
                with torch.inference_mode():
                    torch.testing.assert_close(model(x), restored(x), atol=0, rtol=0)
                self.assertTrue(all(torch.equal(v, model.state_dict()[k])
                                    for k, v in before.items()))
                broken = dict(before)
                broken.pop("classifier.weight")
                with self.assertRaises(RuntimeError):
                    restored.load_state_dict(broken, strict=True)
                broken = dict(before, **{"classifier.weight": torch.zeros(2, 99)})
                with self.assertRaises(RuntimeError):
                    restored.load_state_dict(broken, strict=True)
                with self.assertRaises(Exception):
                    torch.load(io.BytesIO(b"not-a-checkpoint"), map_location="cpu", weights_only=True)

    def test_model_construction_and_short_fixtures_never_query_cuda(self):
        with patch("torch.cuda.is_available", side_effect=AssertionError("CUDA forbidden")), \
                patch("torch.cuda.init", side_effect=AssertionError("CUDA forbidden")):
            for family in ("BiLSTM", "TCN"):
                self.assertEqual(tuple(fixture_model(family)(torch.zeros(1, 24, 1)).shape), (1, 2))


class BiLSTMArchitectureTests(unittest.TestCase):
    def test_head_uses_final_hidden_from_both_directions_not_last_output(self):
        model = BiLSTM(window_samples=19, fixture=True, hidden_size=3,
                       num_layers=2, dropout=0.).eval()
        self.assertTrue(model.recurrent.bidirectional)
        self.assertTrue(model.recurrent.batch_first)
        self.assertEqual(model.recurrent.input_size, 1)
        x = torch.randn(2, 19, 1)
        with torch.inference_mode():
            output, (hidden, _) = model.recurrent(x)
            expected = model.classifier(torch.cat((hidden[-2], hidden[-1]), dim=1))
            torch.testing.assert_close(model(x), expected, atol=0, rtol=0)
            # La última salida contiene otra posición de la dirección inversa.
            self.assertFalse(torch.equal(output[:, -1, 3:], hidden[-1]))

    def test_dropout_semantics_are_explicit(self):
        one = BiLSTM(window_samples=8, fixture=True, hidden_size=2, dropout=.2)
        two = BiLSTM(window_samples=8, fixture=True, hidden_size=2, num_layers=2, dropout=.2)
        self.assertEqual(one.recurrent.dropout, 0.)
        self.assertEqual(two.recurrent.dropout, .2)
        self.assertEqual(one.dropout.p, .2)


class TCNArchitectureTests(unittest.TestCase):
    def test_length_dilations_and_no_time_or_batch_normalization(self):
        model = TCN(window_samples=31, fixture=True, channels=3, blocks=4, dropout=0.)
        self.assertEqual(model.dilations, (1, 2, 4, 8))
        self.assertEqual(model.receptive_field, 61)
        x = torch.randn(2, 31, 1)
        self.assertEqual(tuple(model.temporal_features(x).shape), (2, 3, 31))
        for layer in model.modules():
            self.assertFalse(isinstance(layer, (torch.nn.BatchNorm1d, torch.nn.LayerNorm,
                                                torch.nn.InstanceNorm1d)))
        for index, block in enumerate(model.features):
            self.assertEqual(block.conv1.padding, (0,))
            self.assertEqual(block.conv2.padding, (0,))
            self.assertEqual(block.conv1.dilation, (2**index,))
            self.assertEqual(block.conv2.dilation, (2**index,))

    def test_future_perturbations_do_not_change_prefix_in_train_or_eval(self):
        model = TCN(window_samples=40, fixture=True, channels=2, blocks=3, dropout=0.)
        # Pesos positivos evitan una prueba vacía causada por ReLU inactiva.
        with torch.no_grad():
            for parameter in model.parameters():
                parameter.fill_(.1)
        x = torch.ones(1, 40, 1)
        changed = x.clone()
        changed[:, 21:] = 50.
        for mode in (True, False):
            with self.subTest(train=mode):
                model.train(mode)
                initial = model.temporal_features(x)
                perturbed = model.temporal_features(changed)
                torch.testing.assert_close(initial[:, :, :21], perturbed[:, :, :21], atol=0, rtol=0)
                self.assertFalse(torch.equal(initial[:, :, 21:], perturbed[:, :, 21:]))

    def test_receptive_field_exact_support_in_positive_fixture(self):
        model = TCN(window_samples=40, fixture=True, channels=1, blocks=3, dropout=0.)
        with torch.no_grad():
            for name, parameter in model.named_parameters():
                parameter.fill_(0. if "bias" in name else 1.)
        x = torch.ones(1, 40, 1, requires_grad=True)
        model.temporal_features(x)[0, 0, 35].backward()
        used = torch.nonzero(x.grad[0, :, 0]).flatten().tolist()
        self.assertEqual(model.receptive_field, 29)
        self.assertEqual(used, list(range(7, 36)))

    def test_head_is_mean_over_full_window(self):
        model = fixture_model("TCN").eval()
        x = torch.randn(2, 24, 1)
        with torch.inference_mode():
            expected = model.classifier(model.temporal_features(x).mean(dim=2))
            torch.testing.assert_close(model(x), expected, atol=0, rtol=0)


class FactoryTests(unittest.TestCase):
    def test_family_specific_factory_and_config_not_mutated(self):
        for family, architecture in (
                ("BiLSTM", {"hidden_size": 3, "num_layers": 1, "dropout": 0.}),
                ("TCN", {"channels": 3, "blocks": 2, "kernel_size": 3, "dropout": 0.})):
            config = {"family": family, "architecture": architecture, "training": {"seed": 42}}
            before = deepcopy(config)
            model = build_model(config, fixture=True, window_samples=16)
            self.assertEqual(tuple(model(torch.zeros(1, 16, 1)).shape), (1, 2))
            self.assertEqual(config, before)

    def test_factory_rejects_unknown_family_architecture_or_fixture_override(self):
        for bad in (None, {}, {"family": "RF", "architecture": {}},
                    {"family": "TCN", "architecture": []},
                    {"family": "TCN", "architecture": {"group_id": "fixture"}},
                    {"family": "BiLSTM", "architecture": {"fixture": True}},
                    {"family": "BiLSTM", "architecture": {"window_samples": 16}}):
            with self.subTest(config=bad):
                with self.assertRaises(ValueError):
                    build_model(bad, fixture=True, window_samples=16)
        with self.assertRaises(ValueError):
            build_model({"family": "TCN", "architecture": {}}, window_samples=16)


class FinitenessReductionTests(unittest.TestCase):
    def test_state_finiteness_materializes_one_boolean_per_group(self):
        from sequence_training import _finite_state

        original_bool = torch.Tensor.__bool__
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                model = fixture_model(family)
                materialized = []

                def observe(value):
                    materialized.append(tuple(value.shape))
                    return original_bool(value)

                with patch.object(torch.Tensor, "__bool__", new=observe):
                    _finite_state(model)
                self.assertEqual(materialized, [()])

    def test_finite_generator_is_consumed_once_with_one_boolean(self):
        from sequence_training import require_finite_tensors

        observed, materialized = [], []
        tensors = (torch.zeros(2), torch.ones(3), torch.empty(0))
        original_bool = torch.Tensor.__bool__

        def values():
            for index, value in enumerate(tensors):
                observed.append(index)
                yield value

        def observe(value):
            materialized.append(tuple(value.shape))
            return original_bool(value)

        with patch.object(torch.Tensor, "__bool__", new=observe):
            self.assertIsNone(require_finite_tensors(values(), "fixture nonfinite"))
        self.assertEqual(observed, [0, 1, 2])
        self.assertEqual(materialized, [()])

    def test_nan_inf_in_first_or_last_tensor_fail_with_one_boolean(self):
        from sequence_training import require_finite_tensors

        original_bool = torch.Tensor.__bool__
        for index in (0, 2):
            for value in (float("nan"), float("inf"), -float("inf")):
                with self.subTest(index=index, value=value):
                    tensors = [torch.ones(2) for _ in range(3)]
                    tensors[index][0] = value
                    materialized = []

                    def observe(tensor):
                        materialized.append(tuple(tensor.shape))
                        return original_bool(tensor)

                    with patch.object(torch.Tensor, "__bool__", new=observe):
                        with self.assertRaisesRegex(FloatingPointError, "fixture nonfinite"):
                            require_finite_tensors(iter(tensors), "fixture nonfinite")
                    self.assertEqual(materialized, [()])

    def test_empty_generators_and_invalid_types_do_not_materialize_tensors(self):
        from sequence_training import require_finite_tensors

        with patch.object(torch.Tensor, "__bool__", side_effect=AssertionError("unexpected bool")):
            self.assertIsNone(require_finite_tensors(iter(()), "fixture nonfinite"))
            for tensors in ((None,), (torch.ones(1), 0.)):
                with self.subTest(tensors=tensors), self.assertRaises(TypeError):
                    require_finite_tensors(iter(tensors), "fixture nonfinite")

    def _short_training(self, model, optimizer, directory):
        from sequence_preregistration import proposed_config
        from sequence_training import train_epochs

        x = np.linspace(-1, 1, 4 * 8, dtype=np.float32).reshape(4, 8, 1)
        rows = [{"window_id": f"fixture_{index}", "target_class": index % 2,
                 "group_id": f"fixture_group_{index % 2}"} for index in range(4)]
        return train_epochs(
            model, optimizer, x, np.array([0, 1, 0, 1]), x, rows,
            proposed_config("BiLSTM"), {"sha256": "a" * 64, "files": {}},
            {"task_id": "fixture_only"}, directory, device="cpu",
            guard=SimpleNamespace(check=lambda: None), train_rows_sha256="b" * 64,
            fixture=True, maximum_epochs=1,
        )

    def test_nonfinite_gradient_stops_before_optimizer_step(self):
        model = BiLSTM(window_samples=8, fixture=True)
        optimizer = torch.optim.SGD(model.parameters(), lr=.01)
        handle = next(model.parameters()).register_hook(lambda grad: torch.full_like(grad, float("nan")))
        try:
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(optimizer, "step", wraps=optimizer.step) as step:
                    with self.assertRaisesRegex(FloatingPointError, "Gradientes no finitos"):
                        self._short_training(model, optimizer, directory)
                    step.assert_not_called()
                self.assertEqual(list(Path(directory).iterdir()), [])
        finally:
            handle.remove()

    def test_nonfinite_state_stops_after_exactly_one_optimizer_step(self):
        model = BiLSTM(window_samples=8, fixture=True)
        optimizer = torch.optim.SGD(model.parameters(), lr=.01)

        def invalid_update():
            with torch.no_grad():
                tuple(model.parameters())[-1].fill_(float("inf"))

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(optimizer, "step", side_effect=invalid_update) as step:
                with self.assertRaisesRegex(FloatingPointError, "Parámetros o buffers"):
                    self._short_training(model, optimizer, directory)
                step.assert_called_once_with()
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
