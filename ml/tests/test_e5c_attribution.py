"""Artificial differentiable toy functions only; zero trained executions."""
import hashlib
import unittest
import numpy as np
import torch
from rhythm.e5c_attribution import integrated_gradients, compare_attributions, completeness_passes


class LinearLogits(torch.nn.Module):
    def forward(self, x):
        value = x[:, :, 0].mean(dim=1)
        return torch.stack((torch.zeros_like(value), value), dim=1)


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.model = LinearLogits().eval()
        self.values = torch.tensor([[[.1], [.2], [.3], [.4]]], dtype=torch.float32)
        self.calls = 0

    def count(self):
        self.calls += 1

    def test_exact_forward_count_endpoints_and_completeness(self):
        result = integrated_gradients(self.model, self.values, before_forward=self.count)
        self.assertEqual((self.calls, result['forward_calls'], result['backward_calls']), (17,17,17))
        self.assertEqual(result['baseline_score'], .5)
        self.assertEqual(result['baseline'], 'zero_prepared_tensor')
        self.assertEqual(result['baseline_dtype'], 'float32')
        self.assertEqual(result['baseline_shape'], [1, 4, 1])
        self.assertEqual(result['baseline_sha256'], hashlib.sha256(bytes(16)).hexdigest())
        self.assertTrue(completeness_passes(result))
        self.assertAlmostEqual(sum(result['attribution']), result['score_difference'], places=5)

    def test_target_orientation_reverses_attribution(self):
        a = integrated_gradients(self.model, self.values, before_forward=self.count)
        b = integrated_gradients(self.model, self.values, target_class=0, before_forward=self.count)
        np.testing.assert_allclose(a['attribution'], -np.array(b['attribution']), atol=1e-8)

    def test_zero_difference_is_not_fabricated_signal_importance(self):
        result = integrated_gradients(self.model, self.values, baseline=self.values, before_forward=self.count)
        self.assertEqual(result['attribution'], [0.] * 4)
        self.assertEqual(result['score_difference'], 0.)
        self.assertEqual(result['baseline'], 'custom_prepared_tensor')
        self.assertEqual(result['baseline_dtype'], 'float32')
        self.assertEqual(result['baseline_shape'], [1, 4, 1])
        self.assertEqual(result['baseline_sha256'], hashlib.sha256(
            np.asarray([.1, .2, .3, .4], dtype='<f4').tobytes()).hexdigest())
        self.assertIsNone(compare_attributions(result['attribution'], result['attribution'])['cosine_similarity'])

    def test_explicit_zero_baseline_is_identified_by_contents(self):
        default = integrated_gradients(self.model, self.values, before_forward=self.count)
        explicit = integrated_gradients(self.model, self.values,
                                        baseline=torch.zeros_like(self.values),
                                        before_forward=self.count)
        self.assertEqual(explicit, default)

    def test_budget_callback_can_stop_before_model_execution(self):
        def no_budget():
            raise RuntimeError('budget exhausted')
        with self.assertRaisesRegex(RuntimeError, 'budget exhausted'):
            integrated_gradients(self.model, self.values, before_forward=no_budget)

    def test_invalid_tensor_or_training_mode_rejected_before_calls(self):
        for values in (self.values.double(), self.values.repeat(2,1,1), self.values * float('nan')):
            with self.assertRaises(ValueError):
                integrated_gradients(self.model, values, before_forward=self.count)
        with self.assertRaises(ValueError):
            integrated_gradients(self.model.train(), self.values, before_forward=self.count)
        self.assertEqual(self.calls, 0)

    def test_refinement_comparison_and_bad_completeness(self):
        a = integrated_gradients(self.model, self.values, intervals=16, before_forward=self.count)
        b = integrated_gradients(self.model, self.values, intervals=32, before_forward=self.count)
        self.assertGreater(compare_attributions(a['attribution'], b['attribution'])['cosine_similarity'], .999)
        self.assertFalse(completeness_passes({**a, 'completeness_error': .2}))
        with self.assertRaises(ValueError):
            compare_attributions([1, 2], [1])

    def test_repeated_calls_are_deterministic_and_do_not_accumulate_parameter_gradients(self):
        first = integrated_gradients(self.model, self.values, before_forward=self.count)
        second = integrated_gradients(self.model, self.values, before_forward=self.count)
        self.assertEqual(first, second)
        self.assertTrue(all(p.grad is None for p in self.model.parameters()))


if __name__ == '__main__':
    unittest.main()
