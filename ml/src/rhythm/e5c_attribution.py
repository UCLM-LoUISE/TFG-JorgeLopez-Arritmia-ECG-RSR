"""Bounded, explicit integrated-gradients pilot, not a clinical explanation.

Works on the exact prepared tensor. Zero is a prepared-domain baseline, not a
healthy ECG. The caller authenticates the checkpoint/window and accounts every
forward through before_forward; nothing runs automatically in the web service.
"""
import hashlib
import math
import numpy as np
import torch


def _validate_input(values, baseline):
    if (not isinstance(values, torch.Tensor) or values.dtype != torch.float32
            or values.ndim != 3 or values.shape[0] != 1
            or not torch.isfinite(values).all() or baseline.shape != values.shape
            or baseline.dtype != values.dtype or baseline.device != values.device
            or not torch.isfinite(baseline).all()):
        raise ValueError('e5c_attribution_input')


def integrated_gradients(model, values, *, intervals=16, baseline=None,
                         before_forward, target_class=1):
    """Trapezoidal path integral; exactly intervals+1 forwards/backwards.

    Endpoint scores come from these same calls. No hidden completeness forward,
    model loading, stochastic smoothing or ensemble execution is performed.
    """
    if type(intervals) is not int or not 1 <= intervals <= 128:
        raise ValueError('e5c_attribution_intervals')
    if target_class not in (0, 1) or isinstance(target_class, bool):
        raise ValueError('e5c_attribution_target')
    baseline = torch.zeros_like(values) if baseline is None else baseline
    _validate_input(values, baseline)
    if model.training:
        raise ValueError('e5c_attribution_requires_eval')
    values, baseline = values.detach(), baseline.detach()
    baseline_array = baseline.cpu().numpy().astype('<f4', copy=False)
    baseline_metadata = {
        'baseline': ('zero_prepared_tensor' if not np.count_nonzero(baseline_array)
                     else 'custom_prepared_tensor'),
        'baseline_dtype': 'float32',
        'baseline_shape': list(baseline.shape),
        'baseline_sha256': hashlib.sha256(baseline_array.tobytes(order='C')).hexdigest(),
        'baseline_hash_encoding': 'little-endian float32, C-order tensor bytes',
    }
    gradients = torch.zeros_like(values, dtype=torch.float64)
    scores = []
    for index in range(intervals + 1):
        point = (baseline + (values - baseline) * (index / intervals)).detach().requires_grad_(True)
        before_forward()
        logits = model(point)
        if tuple(logits.shape) != (1, 2) or not torch.isfinite(logits).all():
            raise ValueError('e5c_attribution_output')
        score = torch.softmax(logits, dim=1)[0, target_class]
        gradient = torch.autograd.grad(score, point, retain_graph=False, create_graph=False)[0]
        if not torch.isfinite(gradient).all():
            raise ValueError('e5c_attribution_gradient')
        gradients += gradient.detach().double() * (0.5 if index in (0, intervals) else 1.0)
        scores.append(float(score.detach().cpu()))
    attribution = ((values - baseline).double() * gradients / intervals).detach().cpu().numpy()[0, :, 0]
    delta = scores[-1] - scores[0]
    total = float(np.sum(attribution, dtype=np.float64))
    return {'method': 'integrated_gradients_trapezoid', 'intervals': intervals,
            'target': f'softmax_class_{target_class}', **baseline_metadata,
            'baseline_score': scores[0], 'input_score': scores[-1],
            'score_difference': delta, 'attribution_sum': total,
            'completeness_error': total - delta, 'forward_calls': intervals + 1,
            'backward_calls': intervals + 1, 'attribution': attribution.tolist()}


def compare_attributions(first, second):
    a, b = np.asarray(first, dtype=np.float64), np.asarray(second, dtype=np.float64)
    if a.shape != b.shape or a.ndim != 1 or not len(a) or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('e5c_attribution_comparison')
    norm = float(np.linalg.norm(a) * np.linalg.norm(b))
    cosine = float(np.dot(a, b) / norm) if norm > 0 else None
    centered_a, centered_b = a - a.mean(), b - b.mean()
    denom = float(np.linalg.norm(centered_a) * np.linalg.norm(centered_b))
    correlation = float(np.dot(centered_a, centered_b) / denom) if denom > 0 else None
    return {'cosine_similarity': cosine, 'pearson_correlation': correlation,
            'absolute_l1_difference': float(np.abs(a-b).sum())}


def completeness_passes(result):
    """Frozen engineering gate, not a clinical validity threshold."""
    error = result['completeness_error']
    delta = result['score_difference']
    return (math.isfinite(error) and math.isfinite(delta)
            and abs(error) <= 0.01 + 0.05 * abs(delta))
