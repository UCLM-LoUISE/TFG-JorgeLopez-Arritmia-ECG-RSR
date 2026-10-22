"""Own PyTorch implementation of the operations specification frozen in #105.

Architecture attributed to Andreotti et al. (CinC 2017, DOI
10.22489/CinC.2017.360-239), historical release db7a0c08a5a7196febf698cd98839768416704fb.
This is a controlled MIT-BIH adaptation, not a reproduction of published scores
or a translation of the GPL reference source. No original weights are used.

The common input remains MLII/mV/360 Hz; window-local z-score belongs to this
method. BatchNorm uses population variance also for its moving statistics, as
specified by the historical Keras/TensorFlow backend. Its training minibatch
statistics must not be confused with the independent per-window preparation.
"""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


WINDOW_SAMPLES = 3600
ARCHITECTURE = {
    "name": "andreotti_resnet_mitbih_10s_v1",
    "window_samples": 3600,
    "input_channels": 1,
    "output_logits": 2,
    "initial_channels": 16,
    "residual_channels": [16] * 5 + [32] * 4 + [48] * 4 + [64] * 3,
    "kernel_size": 16,
    "conv_stride": 1,
    "conv_bias": True,
    "same_padding_left_right": [7, 8],
    "projection_blocks_one_based": [6, 10, 14],
    "pooling_blocks_one_based": [1, 3, 5, 7, 9, 11, 13, 15],
    "pool_size": 2,
    "pool_stride": 2,
    "pool_padding": "valid",
    "dropout": 0.5,
    "batch_norm_epsilon": 0.001,
    "batch_norm_update_weight": 0.01,
    "batch_norm_variance": "population_forward_and_running",
    "initialization": "glorot_uniform_zero_bias",
    "flatten_order": "time_then_channel",
    "flatten_features": 896,
    "trainable_parameters": 834210,
}


def prepare_windows(values):
    """Return (valid values, original-order mask, original-order reasons).

    Arrays are (N,L) or (N,L,1). A wrong L is an unavailable case for each
    window. Ambiguous ranks/channels/dtypes are a malformed batch contract.
    This function neither drops identifiers nor assigns replacement labels;
    callers must retain the mask and reasons against the entire population.
    A zero-length batch is supported. Input memory is never modified.
    """
    array = np.asarray(values)
    if array.ndim == 3 and array.shape[2] == 1:
        array = array[:, :, 0]
    if array.ndim != 2 or array.dtype.kind not in "fiu":
        raise ValueError("Expected a numeric real batch (N,L) or (N,L,1).")
    count = len(array)
    valid = np.zeros(count, dtype=bool)
    reasons = [None] * count
    prepared = []
    for index, source in enumerate(array):
        if source.shape != (WINDOW_SAMPLES,):
            reasons[index] = "invalid_length"
            continue
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            window = source.astype(np.float64, copy=True)
            if not np.isfinite(window).all():
                reasons[index] = "input_nonfinite"
                continue
            mean = np.mean(window, dtype=np.float64)
            centered = window - mean
            sigma = np.sqrt(np.mean(centered * centered, dtype=np.float64))
            if not np.isfinite(sigma):
                reasons[index] = "sigma_nonfinite"
                continue
            if sigma == 0:
                reasons[index] = "sigma_zero"
                continue
            normalized = centered / sigma
            converted = normalized.astype(np.float32)
            if not np.isfinite(normalized).all() or not np.isfinite(converted).all():
                reasons[index] = "normalized_or_cast_output_nonfinite"
                continue
        valid[index] = True
        prepared.append(converted[:, None])
    result = (np.stack(prepared) if prepared else
              np.empty((0, WINDOW_SAMPLES, 1), dtype=np.float32))
    return result, valid, reasons


class PopulationBatchNorm1d(nn.Module):
    """Channelwise affine BN, with explicitly specified population moments.

    For (B,C,L), moments reduce B and L. Running statistics start at (0,1)
    and receive weight 0.01 from the new population moments. Evaluation uses
    only these stored training statistics and never updates them.
    """

    def __init__(self, channels: int):
        super().__init__()
        if type(channels) is not int or channels < 1:
            raise ValueError("channels must be a positive integer.")
        self.channels = channels
        self.eps = 0.001
        self.update_weight = 0.01
        self.weight = nn.Parameter(torch.ones(channels))
        self.bias = nn.Parameter(torch.zeros(channels))
        self.register_buffer("running_mean", torch.zeros(channels))
        self.register_buffer("running_var", torch.ones(channels))

    def forward(self, values):
        if values.ndim != 3 or values.shape[1] != self.channels:
            raise ValueError("BatchNorm expects (B,C,L) with its declared channels.")
        if self.training:
            variance, mean = torch.var_mean(values, dim=(0, 2), correction=0)
            with torch.no_grad():
                self.running_mean.mul_(1 - self.update_weight).add_(
                    mean.detach(), alpha=self.update_weight)
                self.running_var.mul_(1 - self.update_weight).add_(
                    variance.detach(), alpha=self.update_weight)
        else:
            mean, variance = self.running_mean, self.running_var
        scale = torch.rsqrt(variance + self.eps) * self.weight
        return ((values - mean[None, :, None]) * scale[None, :, None]
                + self.bias[None, :, None])


class _SameConv(nn.Module):
    """Even kernel SAME: zero extension 7 left and 8 right, stride one."""

    def __init__(self, input_channels: int, output_channels: int):
        super().__init__()
        self.conv = nn.Conv1d(input_channels, output_channels, 16, bias=True)

    def forward(self, values):
        return self.conv(F.pad(values, (7, 8)))


class _ResidualUnit(nn.Module):
    """One operation list and a separately projected/poolable shortcut."""

    def __init__(self, input_channels: int, output_channels: int, *,
                 first: bool, reduce_time: bool):
        super().__init__()
        if first:
            operations = [
                _SameConv(input_channels, output_channels), nn.ReLU(),
                PopulationBatchNorm1d(output_channels), nn.Dropout(0.5),
                _SameConv(output_channels, output_channels),
            ]
        else:
            operations = [
                PopulationBatchNorm1d(input_channels), nn.ReLU(), nn.Dropout(0.5),
                _SameConv(input_channels, output_channels),
                PopulationBatchNorm1d(output_channels), nn.ReLU(), nn.Dropout(0.5),
                _SameConv(output_channels, output_channels),
            ]
        self.path = nn.Sequential(*operations)
        self.shortcut = (nn.Identity() if input_channels == output_channels else
                         nn.Conv1d(input_channels, output_channels, 1, bias=True))
        self.pool = nn.MaxPool1d(2, stride=2) if reduce_time else nn.Identity()

    def forward(self, values):
        return self.pool(self.path(values)) + self.pool(self.shortcut(values))


def _check_input(values):
    if (not isinstance(values, torch.Tensor) or values.ndim != 3
            or values.shape[0] < 1 or tuple(values.shape[1:]) != (3600, 1)
            or values.dtype != torch.float32):
        raise ValueError("Andreotti requires float32 amplitudes (B,3600,1).")
    if not torch.isfinite(values).all():
        raise ValueError("Andreotti input is nonfinite.")


class AndreottiResNet(nn.Module):
    """Frozen 16-block adaptation, from scratch, deciding at window closure."""

    def __init__(self, window_samples: int = WINDOW_SAMPLES):
        super().__init__()
        if type(window_samples) is not int or window_samples != WINDOW_SAMPLES:
            raise ValueError("The frozen Andreotti topology requires 3600 samples.")
        self.window_samples = window_samples
        self.stem = nn.Sequential(_SameConv(1, 16), nn.ReLU(), PopulationBatchNorm1d(16))
        channels = [16] * 5 + [32] * 4 + [48] * 4 + [64] * 3
        units = []
        preceding = 16
        for position, width in enumerate(channels):
            units.append(_ResidualUnit(preceding, width, first=position == 0,
                                       reduce_time=position % 2 == 0))
            preceding = width
        self.blocks = nn.ModuleList(units)
        self.final = nn.Sequential(PopulationBatchNorm1d(64), nn.ReLU())
        self.classifier = nn.Linear(896, 2)
        for layer in self.modules():
            if isinstance(layer, (nn.Conv1d, nn.Linear)):
                nn.init.xavier_uniform_(layer.weight)
                nn.init.zeros_(layer.bias)

    def forward(self, x):
        _check_input(x)
        features = self.stem(x.transpose(1, 2))
        for unit in self.blocks:
            features = unit(features)
        features = self.final(features)
        if tuple(features.shape[1:]) != (64, 14):
            raise ValueError("Unexpected terminal temporal shape.")
        # Historical Flatten is channels-last: time then channel, not C then L.
        flattened = features.transpose(1, 2).contiguous().flatten(start_dim=1)
        logits = self.classifier(flattened)
        if not torch.isfinite(logits).all():
            raise ValueError("Andreotti output is nonfinite.")
        return logits


def build_model(config: Mapping | None = None):
    """Construct only this frozen adaptation, without data/device access."""
    if config is not None:
        if (not isinstance(config, Mapping)
                or config.get("family") != "Andreotti_ResNet"
                or config.get("architecture") != ARCHITECTURE):
            raise ValueError("Andreotti architecture does not match its frozen specification.")
    return AndreottiResNet()
