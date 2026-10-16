"""#126: comprobaciones CPU con amplitudes artificiales, sin datos ni ledger."""
from contextlib import ExitStack
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import torch
from torch import nn
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from tst_zerveas_model import (D_MODEL, EXPECTED_PARAMETERS, TSTZerveas,
                               architecture_spec)


def setUpModule():
    global _previous_threads
    _previous_threads = torch.get_num_threads()
    torch.set_num_threads(1)


def tearDownModule():
    torch.set_num_threads(_previous_threads)


class TSTModelTests(unittest.TestCase):
    def setUp(self):
        self.random_state = torch.random.get_rng_state()
        torch.random.default_generator.manual_seed(42)
        self.patches = ExitStack()
        for name in ("_lazy_init", "init", "is_available", "manual_seed_all"):
            self.patches.enter_context(patch.object(
                torch.cuda, name, side_effect=AssertionError("CPU fixtures only"),
            ))
        self.addCleanup(self.patches.close)
        self.addCleanup(torch.random.set_rng_state, self.random_state)

    @staticmethod
    def values(batch=2, length=12):
        return torch.linspace(-0.5, 0.5, batch * length).reshape(batch, length, 1)

    def test_production_parameters_are_758274_without_full_forward(self):
        model = TSTZerveas()
        actual = model.topology()
        self.assertEqual(model.parameter_counts(), {"total": 758274, "trainable": 758274})
        self.assertEqual(EXPECTED_PARAMETERS, 758274)
        self.assertEqual(actual["parameter_groups"], {
            "projection": 128, "positions": 230400,
            "encoder_blocks": [33472, 33472], "classifier": 460802,
        })
        self.assertEqual(actual["input_shape"], ["B", 3600, 1])
        self.assertEqual(actual["positions_shape"], [1, 3600, 64])
        self.assertEqual(actual["flatten_shape"], ["B", 230400])
        self.assertEqual(actual["logits_shape"], ["B", 2])
        self.assertTrue(all(p.device.type == "cpu" for p in model.parameters()))
        self.assertTrue(all(p.dtype == torch.float32 for p in model.parameters()))
        self.assertGreater(sum(b.numel() for b in model.buffers()), 0)
        model.classifier.weight.requires_grad_(False)
        self.assertEqual(model.parameter_counts()["trainable"], 758274 - 460800)

    def test_topology_has_no_layernorm_pooling_convolution_or_softmax(self):
        model = TSTZerveas.for_cpu_fixture()
        forbidden = (nn.LayerNorm, nn.Conv1d, nn.AvgPool1d, nn.MaxPool1d,
                     nn.AdaptiveAvgPool1d, nn.Softmax)
        self.assertFalse(any(isinstance(m, forbidden) for m in model.modules()))
        self.assertEqual(len(model.encoder), 2)
        self.assertEqual(sum(isinstance(m, nn.BatchNorm1d) for m in model.modules()), 4)
        self.assertEqual(sum(isinstance(m, nn.MultiheadAttention) for m in model.modules()), 2)
        for layer in model.encoder:
            self.assertEqual(layer.attention.embed_dim, 64)
            self.assertEqual(layer.attention.num_heads, 4)
            self.assertEqual(layer.attention.head_dim, 16)
            self.assertEqual(layer.attention.dropout, .1)
            self.assertTrue(layer.attention.batch_first)
            self.assertFalse(layer.attention.add_zero_attn)
            self.assertIsNone(layer.attention.bias_k)
            self.assertIsNone(layer.attention.bias_v)
            self.assertEqual(layer.feed_forward[0].out_features, 128)
            self.assertIsInstance(layer.feed_forward[1], nn.GELU)
            self.assertEqual(layer.feed_forward[2].p, .1)
            self.assertEqual(layer.feed_forward[3].out_features, 64)
            self.assertEqual(layer.attention_dropout.p, .1)
            self.assertEqual(layer.feed_forward_dropout.p, .1)

    def test_encoder_blocks_start_equal_but_have_independent_parameters(self):
        model = TSTZerveas.for_cpu_fixture()
        for left, right in zip(model.encoder[0].parameters(), model.encoder[1].parameters()):
            self.assertTrue(torch.equal(left, right))
            self.assertNotEqual(left.data_ptr(), right.data_ptr())
        with torch.no_grad():
            model.encoder[0].norm_attention.weight.add_(1)
        self.assertFalse(torch.equal(model.encoder[0].norm_attention.weight,
                                     model.encoder[1].norm_attention.weight))

    def test_position_initialization_and_fixture_is_explicit(self):
        model = TSTZerveas.for_cpu_fixture(length=11)
        self.assertEqual(model.positions.shape, (1, 11, 64))
        self.assertTrue(model.positions.requires_grad)
        self.assertTrue(torch.all(model.positions >= -.02))
        self.assertTrue(torch.all(model.positions <= .02))
        self.assertGreater(torch.std(model.positions).item(), 0)
        self.assertEqual(model.position_dropout.p, .1)
        self.assertEqual(model.topology()["profile"], "CPU_SHORT_FIXTURE")
        for invalid in (True, 0, 1, -1, 65, 3600, 12.0, "12"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                TSTZerveas.for_cpu_fixture(length=invalid)
        with self.assertRaises(TypeError):
            TSTZerveas(length=12)
        with self.assertRaisesRegex(ValueError, "CPU"):
            model(torch.empty(1, 11, 1, device="meta"))

    def test_projection_scaled_before_learned_position_addition(self):
        model = TSTZerveas.for_cpu_fixture().eval()
        with torch.no_grad():
            model.projection.weight.fill_(.25)
            model.projection.bias.fill_(.125)
            model.positions.copy_(torch.arange(12 * 64).reshape(1, 12, 64) / 10000)
        captured = []
        handle = model.position_dropout.register_forward_pre_hook(
            lambda module, args: captured.append(args[0].detach().clone()))
        try:
            x = self.values()
            with torch.inference_mode():
                model(x)
            expected = (x * .25 + .125).expand(-1, -1, D_MODEL) * 8 + model.positions
            torch.testing.assert_close(captured[0], expected)
        finally:
            handle.remove()

    def test_attention_receives_every_token_with_no_mask_or_causality(self):
        model = TSTZerveas.for_cpu_fixture(length=13).eval()
        with ExitStack() as stack:
            calls = [stack.enter_context(patch.object(layer.attention, "forward",
                                                     wraps=layer.attention.forward))
                     for layer in model.encoder]
            with torch.inference_mode():
                logits = model(self.values(length=13))
            self.assertEqual(logits.shape, (2, 2))
            for spy in calls:
                self.assertEqual(spy.call_count, 1)
                query, key, value = spy.call_args.args
                self.assertEqual(query.shape, (2, 13, 64))
                self.assertIs(query, key)
                self.assertIs(key, value)
                self.assertEqual(spy.call_args.kwargs, {
                    "need_weights": False, "attn_mask": None,
                    "key_padding_mask": None, "is_causal": False,
                })

    def test_math_only_eval_uses_sdpa_when_mha_fastpath_disabled(self):
        from torch.nn.attention import SDPBackend, sdpa_kernel
        model = TSTZerveas.for_cpu_fixture().eval()
        previous = torch.backends.mha.get_fastpath_enabled()
        try:
            torch.backends.mha.set_fastpath_enabled(False)
            with sdpa_kernel(SDPBackend.MATH), patch.object(
                    F, "scaled_dot_product_attention", wraps=F.scaled_dot_product_attention,
            ) as sdpa:
                self.assertTrue(torch.backends.cuda.math_sdp_enabled())
                self.assertFalse(torch.backends.cuda.flash_sdp_enabled())
                self.assertFalse(torch.backends.cuda.mem_efficient_sdp_enabled())
                self.assertFalse(torch.backends.cuda.cudnn_sdp_enabled())
                with torch.inference_mode():
                    model(self.values())
                self.assertEqual(sdpa.call_count, 2)
        finally:
            torch.backends.mha.set_fastpath_enabled(previous)

    def test_bn_normalizes_channels_over_batch_and_time(self):
        model = TSTZerveas.for_cpu_fixture(length=11).train()
        captures = {}
        handles = []
        layers = [m for m in model.modules() if isinstance(m, nn.BatchNorm1d)]
        for i, layer in enumerate(layers):
            handles.append(layer.register_forward_pre_hook(
                lambda module, args, i=i: captures.__setitem__((i, "in"), args[0].detach().clone())))
            handles.append(layer.register_forward_hook(
                lambda module, args, out, i=i: captures.__setitem__((i, "out"), out.detach().clone())))
        try:
            model(self.values(length=11))
            for i, layer in enumerate(layers):
                x = captures[(i, "in")]
                self.assertEqual(x.shape, (2, 64, 11))
                mean = x.mean(dim=(0, 2))
                variance = x.var(dim=(0, 2), unbiased=False)
                expected = (x - mean[None, :, None]) / torch.sqrt(variance[None, :, None] + 1e-5)
                torch.testing.assert_close(captures[(i, "out")], expected, atol=2e-5, rtol=2e-5)
                torch.testing.assert_close(layer.running_mean, .1 * mean)
                torch.testing.assert_close(layer.running_var, .9 + .1 * x.var(dim=(0, 2), unbiased=True))
                self.assertEqual(layer.num_batches_tracked.item(), 1)
                self.assertEqual(layer.eps, 1e-5)
                self.assertEqual(layer.momentum, .1)
                self.assertTrue(layer.affine)
                self.assertTrue(layer.track_running_stats)
        finally:
            for handle in handles:
                handle.remove()

    def test_post_encoder_gelu_dropout_and_temporal_flatten_order(self):
        model = TSTZerveas.for_cpu_fixture().eval()
        self.assertIsInstance(model.post_encoder[0], nn.GELU)
        self.assertIsInstance(model.post_encoder[1], nn.Dropout)
        self.assertEqual(model.post_encoder[1].p, .1)
        captures = {}
        encoder_hook = model.encoder.register_forward_hook(
            lambda module, args, out: captures.__setitem__("encoded", out.detach().clone()))
        head_hook = model.classifier.register_forward_pre_hook(
            lambda module, args: captures.__setitem__("head", args[0].detach().clone()))
        try:
            with torch.inference_mode():
                model(self.values())
            expected = F.gelu(captures["encoded"]).reshape(2, 12 * 64)
            torch.testing.assert_close(captures["head"], expected)
            self.assertEqual(captures["head"].shape, (2, 768))
        finally:
            encoder_hook.remove()
            head_hook.remove()

    def test_train_updates_bn_and_eval_is_stable_without_dropout(self):
        model = TSTZerveas.for_cpu_fixture().train()
        x = self.values()
        model(x)
        after_train = {key: value.clone() for key, value in model.named_buffers()}
        model.eval()
        with torch.inference_mode():
            first, second = model(x), model(x)
        self.assertTrue(torch.equal(first, second))
        for key, value in model.named_buffers():
            self.assertTrue(torch.equal(value, after_train[key]))
        self.assertTrue(all(not module.training for module in model.modules()))

    def test_invalid_shape_dtype_metadata_rejected_before_projection(self):
        model = TSTZerveas.for_cpu_fixture()
        invalid = [torch.zeros(1, 11, 1), torch.zeros(1, 12, 2), torch.zeros(1, 1, 12),
                   torch.empty(0, 12, 1), torch.zeros(12, 1),
                   torch.zeros(1, 12, 1, dtype=torch.float64),
                   torch.zeros(1, 12, 1, dtype=torch.int64),
                   {"values": self.values(), "label": 1}, self.values().tolist()]
        with patch.object(model.projection, "forward", wraps=model.projection.forward) as spy:
            for x in invalid:
                with self.subTest(kind=type(x)), self.assertRaises(ValueError):
                    model(x)
            self.assertEqual(spy.call_count, 0)

    def test_production_rejects_short_fixture_and_padding_lengths(self):
        model = TSTZerveas()
        with patch.object(model.projection, "forward", wraps=model.projection.forward) as spy:
            for length in (12, 3599, 3601):
                with self.subTest(length=length), self.assertRaises(ValueError):
                    model(torch.zeros(1, length, 1))
            self.assertEqual(spy.call_count, 0)

    def test_nonfinite_amplitudes_rejected_before_projection(self):
        model = TSTZerveas.for_cpu_fixture()
        with patch.object(model.projection, "forward", wraps=model.projection.forward) as spy:
            for bad in (float("nan"), float("inf"), -float("inf")):
                x = self.values()
                x[0, 5, 0] = bad
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "amplitudes no finitas"):
                    model(x)
            self.assertEqual(spy.call_count, 0)

    def test_binary_outputs_are_unscaled_logits(self):
        model = TSTZerveas.for_cpu_fixture().eval()
        with torch.no_grad():
            model.classifier.weight.zero_()
            model.classifier.bias.copy_(torch.tensor([3., -2.]))
            result = model(self.values())
        self.assertTrue(torch.equal(result, torch.tensor([[3., -2.], [3., -2.]])))

    def test_nonfinite_output_is_rejected(self):
        model = TSTZerveas.for_cpu_fixture().eval()
        with torch.no_grad():
            model.classifier.bias.fill_(float("inf"))
            with self.assertRaisesRegex(ValueError, "logits no finitos"):
                model(self.values())

    def test_short_fixture_backward_and_adamw_have_finite_parameters(self):
        model = TSTZerveas.for_cpu_fixture().train()
        x = self.values().requires_grad_()
        target = torch.tensor([0, 1], dtype=torch.int64)  # Etiquetas artificiales fuera de X.
        optimizer = torch.optim.AdamW(model.parameters(), lr=.001, betas=(.9, .999),
                                      eps=1e-8, weight_decay=0, foreach=False, fused=False)
        before = model.classifier.weight.detach().clone()
        optimizer.zero_grad(set_to_none=True)
        loss = nn.CrossEntropyLoss()(model(x), target)
        self.assertTrue(torch.isfinite(loss))
        loss.backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all()
                            for p in model.parameters()))
        self.assertTrue(torch.isfinite(x.grad).all())
        self.assertTrue(torch.all(x.grad.abs().sum(dim=2) > 0))
        # AdamW consulta disponibilidad incluso con parámetros CPU. La respuesta
        # se simula sin ejecutar la consulta CUDA real ni inicializar el driver.
        with patch.object(torch.cuda, "is_available", return_value=False):
            optimizer.step()
        self.assertTrue(all(torch.isfinite(p).all() for p in model.parameters()))
        self.assertFalse(torch.equal(before, model.classifier.weight))
        self.assertGreater(len(optimizer.state), 0)

    def test_seed42_repeats_short_fixture_initialization_and_training_forward(self):
        torch.random.default_generator.manual_seed(42)
        first = TSTZerveas.for_cpu_fixture().train()
        result_first = first(self.values()).detach()
        torch.random.default_generator.manual_seed(42)
        second = TSTZerveas.for_cpu_fixture().train()
        result_second = second(self.values()).detach()
        self.assertTrue(torch.equal(result_first, result_second))
        self.assertTrue(all(torch.equal(value, second.state_dict()[key])
                            for key, value in first.state_dict().items()))

    def test_all_parameters_and_bn_buffers_survive_safe_reload(self):
        model = TSTZerveas.for_cpu_fixture().train()
        model(self.values())
        checkpoint = io.BytesIO()
        torch.save(model.state_dict(), checkpoint)
        checkpoint.seek(0)
        recovered = torch.load(checkpoint, map_location="cpu", weights_only=True)
        fresh = TSTZerveas.for_cpu_fixture()
        fresh.load_state_dict(recovered, strict=True)
        model.eval()
        fresh.eval()
        with torch.inference_mode():
            before, after = model(self.values()), fresh(self.values())
        self.assertTrue(torch.equal(before, after))
        self.assertEqual(torch.max(torch.abs(before - after)).item(), 0.)
        self.assertTrue(torch.equal(before.argmax(1), after.argmax(1)))
        keys = set(recovered)
        self.assertEqual(sum(key.endswith("running_mean") for key in keys), 4)
        self.assertEqual(sum(key.endswith("running_var") for key in keys), 4)
        self.assertEqual(sum(key.endswith("num_batches_tracked") for key in keys), 4)
        self.assertTrue(all(torch.equal(value, fresh.state_dict()[key])
                            for key, value in model.state_dict().items()))

    def test_temporal_order_changes_representation(self):
        model = TSTZerveas.for_cpu_fixture().eval()
        captured = []
        handle = model.classifier.register_forward_pre_hook(
            lambda module, args: captured.append(args[0].detach().clone()))
        try:
            x = self.values()
            with torch.inference_mode():
                before, after = model(x), model(torch.flip(x, dims=(1,)))
            self.assertFalse(torch.allclose(captured[0], captured[1]))
            self.assertFalse(torch.allclose(before, after))
        finally:
            handle.remove()

    def test_specification_returns_independent_json_values(self):
        before = architecture_spec()
        serialized = json.dumps(before, allow_nan=False, sort_keys=True)
        altered = architecture_spec()
        altered["positions"]["shape"][1] = 12
        self.assertEqual(serialized, json.dumps(architecture_spec(), allow_nan=False, sort_keys=True))
        self.assertEqual(before["projection_scale"], 8.)
        self.assertEqual(before["expected_trainable_parameters"], 758274)

    def test_import_and_spec_do_not_access_data_cuda_or_random_state(self):
        source = str(Path(__file__).resolve().parents[1] / "src/rhythm")
        script = r'''
import sys
from unittest.mock import patch
import torch
state = torch.random.get_rng_state().clone()
def deny(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = str(args[0]).replace("\\", "/")
        if any(marker in path for marker in ("/ml/data/", "/ml/reports/", "/ml/models/")):
            raise AssertionError("Forbidden source read")
sys.addaudithook(deny)
sys.path.insert(0, sys.argv[1])
with patch.object(torch.cuda, "_lazy_init", side_effect=AssertionError("CUDA")), \
     patch.object(torch.cuda, "is_available", side_effect=AssertionError("CUDA")), \
     patch.object(torch.cuda, "manual_seed_all", side_effect=AssertionError("CUDA")):
    from tst_zerveas_model import architecture_spec
    assert architecture_spec()["length"] == 3600
assert torch.equal(state, torch.random.get_rng_state())
print("IMPORT_READS_AND_CUDA=ZERO")
'''
        result = subprocess.run([sys.executable, "-B", "-c", script, source],
                                capture_output=True, text=True, check=False, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("IMPORT_READS_AND_CUDA=ZERO", result.stdout)


if __name__ == "__main__":
    unittest.main()
