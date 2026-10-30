"""Prospective N/AFIB multiscale residual model; no data or weight I/O.

Standard Conv1D/BatchNorm/ReLU/residual operations are composed explicitly.
C1/C2 differ only in temporal dilation; this does not isolate multiscale's
effect. Convolutions see the interior of the completed 10-second window.
There is no inference claim at its beginning, nor anatomical R detection.
"""
from __future__ import annotations

import torch
from torch import nn


MODEL_VERSION = "own_multiscale_nafib/1.0.0"
WINDOW_SAMPLES = 3600
CLASS_ORDER = ("N", "AFIB")
EXPECTED_PARAMETERS = 54634


def architecture_spec(configuration: str = "C2") -> dict:
    """Serializable fixed architecture and analytical operation count.

    MACs count dense Conv1D and Linear multiplies/accumulates at the padded
    output lengths, excluding BN, activation, dropout and averaging. FLOPs
    are 2*MACs under that convention, not a measured runtime/memory claim.
    """
    if configuration not in ("C1", "C2"):
        raise ValueError("Only preregistered configurations C1 and C2 exist.")
    dilations = [1] * 9 if configuration == "C1" else [2**i for i in range(9)]
    macs = (8 * (17 + 45 + 89) + 24 * 24 + 18 * 24 * 24 * 5) * 3600 + 24 * 2
    return {
        "model_version": MODEL_VERSION, "configuration": configuration,
        "input_shape": [None, 3600, 1], "input_dtype": "float32",
        "branch_kernels": [17, 45, 89], "branch_channels": 8,
        "projection_channels": 24, "blocks": 9,
        "convolutions_per_block": 2, "block_kernel": 5,
        "dilations": dilations, "padding": "symmetric_zero_within_window",
        "activation": "ReLU", "normalization": "BatchNorm1d",
        "batchnorm_epsilon": 1e-5, "batchnorm_momentum": 0.1,
        "convolution_bias": False, "dropout_probability": 0.1,
        "pooling": "global_temporal_mean", "output": "two_logits",
        "class_order": list(CLASS_ORDER), "tie_break": "N_argmax_first",
        "initialization": "xavier_uniform_conv_linear_zero_linear_bias",
        "receptive_field_samples": 89 + 8 * sum(dilations),
        "parameters": EXPECTED_PARAMETERS, "macs_per_window": macs,
        "flops_conv_linear_per_window": 2 * macs,
        "parameter_bytes_float32": EXPECTED_PARAMETERS * 4,
        "largest_feature_tensor_bytes_per_sample_float32": 24 * 3600 * 4,
        "memory_note": "Feature size is not total/peak training memory; measure runtime separately.",
    }


def _conv_norm_relu(in_channels: int, out_channels: int, kernel: int,
                    dilation: int = 1) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv1d(in_channels, out_channels, kernel, stride=1,
                  padding=dilation * (kernel - 1) // 2,
                  dilation=dilation, bias=False),
        nn.BatchNorm1d(out_channels, eps=1e-5, momentum=0.1),
        nn.ReLU(inplace=False),
    )


class _ResidualBlock(nn.Module):
    def __init__(self, dilation: int):
        super().__init__()
        self.first = _conv_norm_relu(24, 24, 5, dilation)
        self.second = nn.Sequential(
            nn.Conv1d(24, 24, 5, padding=2 * dilation,
                      dilation=dilation, bias=False),
            nn.BatchNorm1d(24, eps=1e-5, momentum=0.1),
        )
        self.dropout = nn.Dropout(p=0.1)
        self.activation = nn.ReLU(inplace=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.activation(x + self.dropout(self.second(self.first(x))))


class OwnRhythmNet(nn.Module):
    """A new initialized network, never an automatically loaded checkpoint."""

    def __init__(self, configuration: str = "C2"):
        super().__init__()
        self.spec = architecture_spec(configuration)
        self.configuration = configuration
        self.branches = nn.ModuleList(_conv_norm_relu(1, 8, kernel)
                                      for kernel in self.spec["branch_kernels"])
        self.projection = _conv_norm_relu(24, 24, 1)
        self.temporal = nn.Sequential(*(_ResidualBlock(dilation)
                                        for dilation in self.spec["dilations"]))
        self.classifier = nn.Linear(24, 2)
        for module in self.modules():
            if isinstance(module, (nn.Conv1d, nn.Linear)):
                nn.init.xavier_uniform_(module.weight)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.BatchNorm1d):
                nn.init.ones_(module.weight)
                nn.init.zeros_(module.bias)
                module.reset_running_stats()
        if sum(parameter.numel() for parameter in self.parameters()) != EXPECTED_PARAMETERS:
            raise RuntimeError("Architecture differs from its registered parameter count.")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if (not isinstance(x, torch.Tensor) or x.dtype != torch.float32
                or x.ndim != 3 or x.shape[0] < 1
                or tuple(x.shape[1:]) != (WINDOW_SAMPLES, 1)
                or not torch.isfinite(x).all()):
            raise ValueError("Expected finite float32 amplitudes (B,3600,1).")
        original = x.transpose(1, 2)
        merged = torch.cat([branch(original) for branch in self.branches], dim=1)
        features = self.temporal(self.projection(merged))
        return self.classifier(features.mean(dim=2))
