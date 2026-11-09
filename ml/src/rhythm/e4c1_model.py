"""Isolated E4-C1 transfer adapter; importing never opens trained checkpoints.

The inherited C1 constructor creates exactly the historical modules, parameters
and buffers. Only the input-length guard differs in ``forward``. The historical
model and all operational validators retain their 3,600-sample requirement.
These weights were trained on ten seconds: shape compatibility is not efficacy.
"""
from __future__ import annotations

import copy

import torch

from .own_model import OwnRhythmNet, architecture_spec


MODEL_VERSION = "e4c1_c1_length_transfer/1.0.0"
LENGTHS_SECONDS = (5, 7, 10)
ALLOWED_SAMPLES = (1800, 2520, 3600)


def model_spec() -> dict:
    historical = architecture_spec("C1")
    conv_macs_per_sample = (historical["macs_per_window"] - 48) // 3600
    return {
        "version": MODEL_VERSION,
        "historical_architecture": copy.deepcopy(historical),
        "configuration": "C1", "trained_context_seconds": 10,
        "allowed_samples": list(ALLOWED_SAMPLES),
        "lengths_seconds": list(LENGTHS_SECONDS),
        "derived_grid_hz": 360, "device": "cpu", "dtype": "float32",
        "mode": "eval_no_grad", "strict_state_dict": True,
        "operations_changed": False,
        "macs_by_length": {str(length): conv_macs_per_sample * count + 48
                           for length, count in zip(LENGTHS_SECONDS, ALLOWED_SAMPLES)},
        "macs_note": "Analytical dense Conv1D/Linear MACs; not measured time or peak memory.",
        "interpretation": "Experimental transfer of ten-second-trained weights; no training or calibration.",
    }


class ExperimentalC1LengthNet(OwnRhythmNet):
    """C1 with unchanged state keys/operations and a separate three-length guard.

    ``load_state_dict(state, strict=True)`` is the inherited strict loader. The
    runner owns checkpoint identity checks and reserves trained invocations
    before calling this adapter. This class performs no checkpoint or data I/O.
    """

    def __init__(self):
        super().__init__("C1")
        self.experimental_spec = model_spec()
        self.to(device="cpu", dtype=torch.float32)
        self.eval()
        self.requires_grad_(False)

    @torch.no_grad()
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if (not isinstance(x, torch.Tensor) or x.dtype != torch.float32
                or x.device.type != "cpu" or x.ndim != 3 or x.shape[0] < 1
                or x.shape[1] not in ALLOWED_SAMPLES or x.shape[2] != 1
                or not torch.isfinite(x).all()):
            raise ValueError("Expected finite CPU float32 amplitudes (B,1800|2520|3600,1).")
        if any(module.training for module in self.modules()):
            raise ValueError("Experimental transfer is evaluation-only; BatchNorm must remain frozen.")
        if any(parameter.device.type != "cpu" or parameter.dtype != torch.float32
               for parameter in self.parameters()):
            raise ValueError("Experimental transfer requires CPU float32 model parameters.")
        # Same modules, operations and order as OwnRhythmNet.forward. The
        # convolution padding is historical numeric padding, not acquired ECG.
        original = x.transpose(1, 2)
        merged = torch.cat([branch(original) for branch in self.branches], dim=1)
        features = self.temporal(self.projection(merged))
        return self.classifier(features.mean(dim=2))
