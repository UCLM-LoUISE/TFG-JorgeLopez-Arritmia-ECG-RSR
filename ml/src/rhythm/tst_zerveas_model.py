"""Topología supervisada TST de #126, sin E/S, seeds ni acceso CUDA al importar.

Implementación propia del esquema de Zerveas et al., KDD 2021,
doi:10.1145/3447548.3467401. Referencia conceptual: clases
TSTransformerEncoderClassiregressor, TransformerBatchNormEncoderLayer y
LearnablePositionalEncoding de github.com/gzerveas/mvts_transformer,
src/models/ts_transformer.py (MIT), commit
823935f1657d04503cd412e1f30d58a20f37e0f5, consultado el 16/10/2026.
No importa ni copia su implementación.

Dimensiones y configuración ECG son adaptaciones de #126. La capa lectora
debe demostrar MLII/mV/360 Hz: un tensor no certifica unidades ni procedencia.
El runner fija determinismo, backend SDPA y presupuesto antes del smoke.
"""
from __future__ import annotations

from copy import deepcopy
import math

import torch
from torch import nn


WINDOW_SAMPLES = 3600
EXPECTED_PARAMETERS = 758274
D_MODEL = 64
HEADS = 4
D_FF = 128
LAYERS = 2
DROPOUT = 0.10


def architecture_spec() -> dict:
    """Especificación nueva en cada llamada, sin leer configuración ni datos."""
    return {
        "length": WINDOW_SAMPLES, "channels": 1, "dtype": "float32",
        "d_model": D_MODEL, "projection_bias": True,
        "projection_scale": math.sqrt(D_MODEL),
        "positions": {
            "kind": "learnable", "shape": [1, WINDOW_SAMPLES, D_MODEL],
            "initialization": "uniform", "low": -0.02, "high": 0.02,
            "dropout": DROPOUT,
        },
        "layers": LAYERS, "heads": HEADS, "head_dim": D_MODEL // HEADS,
        "encoder_initialization": "deepcopy_of_one_initialized_block",
        "d_ff": D_FF, "activation": "gelu",
        "attention": {
            "batch_first": True, "dropout": DROPOUT, "need_weights": False,
            "attn_mask": None, "key_padding_mask": None, "is_causal": False,
        },
        "batch_norm": {
            "axis": "B,D,L", "eps": 1e-5, "momentum": 0.1,
            "affine": True, "track_running_stats": True,
        },
        "residual_dropout": DROPOUT, "ffn_dropout": DROPOUT,
        "post_encoder": ["GELU", "Dropout(0.1)", "Flatten(B,L,D)", "Linear"],
        "post_encoder_dropout": DROPOUT,
        "flatten_features": WINDOW_SAMPLES * D_MODEL, "output_logits": 2,
        "expected_trainable_parameters": EXPECTED_PARAMETERS,
        "normalization": "identity_no_amplitude_transform",
    }


class _BatchNormEncoder(nn.Module):
    """Dos residuales post-normalizados, estadísticas BN sobre batch y tiempo."""

    def __init__(self):
        super().__init__()
        factory = {"device": "cpu", "dtype": torch.float32}
        self.attention = nn.MultiheadAttention(
            D_MODEL, HEADS, dropout=DROPOUT, bias=True,
            add_bias_kv=False, add_zero_attn=False, batch_first=True, **factory,
        )
        self.attention_dropout = nn.Dropout(DROPOUT)
        self.norm_attention = nn.BatchNorm1d(
            D_MODEL, eps=1e-5, momentum=0.1, affine=True,
            track_running_stats=True, **factory,
        )
        self.feed_forward = nn.Sequential(
            nn.Linear(D_MODEL, D_FF, bias=True, **factory),
            nn.GELU(), nn.Dropout(DROPOUT),
            nn.Linear(D_FF, D_MODEL, bias=True, **factory),
        )
        self.feed_forward_dropout = nn.Dropout(DROPOUT)
        self.norm_feed_forward = nn.BatchNorm1d(
            D_MODEL, eps=1e-5, momentum=0.1, affine=True,
            track_running_stats=True, **factory,
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        attended, _ = self.attention(
            x, x, x, need_weights=False, attn_mask=None,
            key_padding_mask=None, is_causal=False,
        )
        x = x + self.attention_dropout(attended)
        x = self.norm_attention(x.transpose(1, 2)).transpose(1, 2)
        x = x + self.feed_forward_dropout(self.feed_forward(x))
        return self.norm_feed_forward(x.transpose(1, 2)).transpose(1, 2)


class TSTZerveas(nn.Module):
    """Una amplitud por paso, 3600 tokens completos y dos logits sin softmax.

    El constructor de producción no admite dimensiones alternativas. Los tests
    cortos utilizan exclusivamente ``for_cpu_fixture`` y no pueden ejecutar
    su forward en GPU. No se aceptan máscaras, IDs ni etiquetas dentro de X.
    La forma batch_first difiere de upstream, sin cambiar el eje temporal.
    """

    def __init__(self):
        super().__init__()
        self._build(WINDOW_SAMPLES, cpu_fixture=False)
        if self.parameter_counts() != {
            "total": EXPECTED_PARAMETERS, "trainable": EXPECTED_PARAMETERS,
        }:
            raise RuntimeError("El conteo TST difiere de la topología preregistrada.")

    @classmethod
    def for_cpu_fixture(cls, *, length: int = 12) -> TSTZerveas:
        """Configuración aislada, artificial y corta para pruebas de ingeniería."""
        if type(length) is not int or not 2 <= length <= 64:
            raise ValueError("El fixture CPU exige longitud entera entre 2 y 64.")
        model = cls.__new__(cls)
        nn.Module.__init__(model)
        model._build(length, cpu_fixture=True)
        return model

    def _build(self, length: int, *, cpu_fixture: bool) -> None:
        self.window_samples = length
        self.cpu_fixture = cpu_fixture
        factory = {"device": "cpu", "dtype": torch.float32}
        self.projection = nn.Linear(1, D_MODEL, bias=True, **factory)
        self.positions = nn.Parameter(torch.empty(1, length, D_MODEL, **factory))
        nn.init.uniform_(self.positions, -0.02, 0.02)
        self.position_dropout = nn.Dropout(DROPOUT)
        block = _BatchNormEncoder()
        self.encoder = nn.Sequential(*[deepcopy(block) for _ in range(LAYERS)])
        self.post_encoder = nn.Sequential(nn.GELU(), nn.Dropout(DROPOUT))
        self.flatten = nn.Flatten(start_dim=1)
        self.classifier = nn.Linear(length * D_MODEL, 2, bias=True, **factory)

    def parameter_counts(self) -> dict:
        """Parámetros efectivos, excluidos buffers BN."""
        return {
            "total": sum(parameter.numel() for parameter in self.parameters()),
            "trainable": sum(parameter.numel() for parameter in self.parameters()
                             if parameter.requires_grad),
        }

    def topology(self) -> dict:
        """Dimensiones y propiedades del módulo real, sin forward ni E/S."""
        return {
            "profile": "CPU_SHORT_FIXTURE" if self.cpu_fixture else "PRODUCTION",
            "input_shape": ["B", self.window_samples, self.projection.in_features],
            "projected_shape": ["B", self.window_samples, self.projection.out_features],
            "positions_shape": list(self.positions.shape),
            "encoder_output_shape": ["B", self.window_samples, D_MODEL],
            "flatten_shape": ["B", self.classifier.in_features],
            "logits_shape": ["B", self.classifier.out_features],
            "parameters": self.parameter_counts(),
            "parameter_groups": {
                "projection": sum(p.numel() for p in self.projection.parameters()),
                "positions": self.positions.numel(),
                "encoder_blocks": [sum(p.numel() for p in block.parameters())
                                   for block in self.encoder],
                "classifier": sum(p.numel() for p in self.classifier.parameters()),
            },
            "batch_norm": [
                {"channels": layer.num_features, "eps": layer.eps,
                 "momentum": layer.momentum, "affine": layer.affine,
                 "track_running_stats": layer.track_running_stats}
                for layer in self.modules() if isinstance(layer, nn.BatchNorm1d)
            ],
        }

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if (not isinstance(x, torch.Tensor) or x.ndim != 3 or x.shape[0] < 1
                or x.shape[1:] != (self.window_samples, 1)
                or x.dtype != torch.float32):
            raise ValueError("TST exige amplitudes float32 (B,L,1), sin metadata.")
        if self.cpu_fixture and x.device.type != "cpu":
            raise ValueError("El fixture corto está restringido a CPU.")
        if not torch.isfinite(x).all():
            raise ValueError("TST rechaza amplitudes no finitas antes de proyección.")
        temporal = self.projection(x) * math.sqrt(D_MODEL)
        temporal = self.position_dropout(temporal + self.positions)
        temporal = self.post_encoder(self.encoder(temporal))
        logits = self.classifier(self.flatten(temporal))
        if (logits.shape != (x.shape[0], 2) or logits.dtype != torch.float32
                or not torch.isfinite(logits).all()):
            raise ValueError("TST produjo logits no finitos o incompatibles.")
        return logits
