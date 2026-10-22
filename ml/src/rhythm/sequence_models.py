"""#136: propuestas BiLSTM/TCN, sin E/S, normalización ni campañas.

Los parámetros de estos constructores requieren aprobación del preregistro.
BiLSTM utiliza ambas direcciones interiores de la ventana completa. Las
convoluciones TCN son causales; su promedio temporal clasifica al cierre.
No se comparten estados recurrentes entre ventanas o llamadas.
"""
from __future__ import annotations

from collections.abc import Mapping
import math

import torch
from torch import nn
from torch.nn import functional as F


WINDOW_SAMPLES = 3600


def _positive_int(value, name: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} debe ser un entero positivo.")
    return value


def _dropout(value) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0 <= value < 1):
        raise ValueError("dropout debe ser finito y estar en [0,1).")
    return float(value)


def _window(window_samples, fixture) -> int:
    if type(fixture) is not bool:
        raise ValueError("fixture debe ser booleano explícito.")
    _positive_int(window_samples, "window_samples")
    if not fixture and window_samples != WINDOW_SAMPLES:
        raise ValueError("Producción exige exactamente 3600 muestras.")
    return window_samples


def _input(x, window_samples: int) -> None:
    if (not isinstance(x, torch.Tensor) or x.ndim != 3
            or x.shape[0] < 1 or tuple(x.shape[1:]) != (window_samples, 1)
            or x.dtype != torch.float32):
        raise ValueError("Se espera un tensor float32 (B,L,1) de amplitudes.")
    if not torch.isfinite(x).all():
        raise ValueError("Entrada de amplitudes no finita.")


def _finite_logits(logits: torch.Tensor) -> torch.Tensor:
    if not torch.isfinite(logits).all():
        raise ValueError("Salida del modelo no finita.")
    return logits


def _initialize(module: nn.Module) -> None:
    """Xavier uniforme por tensor de pesos; TODOS los sesgos, incluido forget, 0."""
    for layer in module.modules():
        if isinstance(layer, (nn.Linear, nn.Conv1d)):
            nn.init.xavier_uniform_(layer.weight)
            if layer.bias is not None:
                nn.init.zeros_(layer.bias)
        elif isinstance(layer, nn.LSTM):
            for name, parameter in layer.named_parameters(recurse=False):
                if name.startswith("weight_"):
                    nn.init.xavier_uniform_(parameter)
                elif name.startswith("bias_"):
                    nn.init.zeros_(parameter)


class BiLSTM(nn.Module):
    """Dos logits desde los h_n finales de ambas direcciones de la última capa.

    LSTM recibe solo x, sin h_0/c_0 externos: PyTorch crea ceros en cada llamada.
    El dropout se aplica entre capas LSTM (si hay más de una) y al head.
    No se aplica normalización adicional de entrada ni softmax dentro del modelo.
    """

    def __init__(self, *, window_samples: int = WINDOW_SAMPLES,
                 fixture: bool = False, hidden_size: int = 32,
                 num_layers: int = 1, dropout: float = 0.0):
        super().__init__()
        self.window_samples = _window(window_samples, fixture)
        self.hidden_size = _positive_int(hidden_size, "hidden_size")
        self.num_layers = _positive_int(num_layers, "num_layers")
        self.dropout_probability = _dropout(dropout)
        self.recurrent = nn.LSTM(
            input_size=1, hidden_size=hidden_size, num_layers=num_layers,
            bidirectional=True, batch_first=True, bias=True,
            dropout=self.dropout_probability if num_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(self.dropout_probability)
        self.classifier = nn.Linear(2 * hidden_size, 2, bias=True)
        _initialize(self)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        _input(x, self.window_samples)
        _, (hidden, _) = self.recurrent(x)
        # h_n ordena [capa0→, capa0←, ..., última→, última←].
        summary = torch.cat((hidden[-2], hidden[-1]), dim=1)
        return _finite_logits(self.classifier(self.dropout(summary)))


class _CausalBlock(nn.Module):
    """Dos Conv1D sin normalizar el eje temporal o el batch."""

    def __init__(self, in_channels: int, channels: int, kernel_size: int,
                 dilation: int, dropout: float):
        super().__init__()
        self.left_padding = (kernel_size - 1) * dilation
        self.conv1 = nn.Conv1d(in_channels, channels, kernel_size,
                               dilation=dilation, padding=0, bias=True)
        self.conv2 = nn.Conv1d(channels, channels, kernel_size,
                               dilation=dilation, padding=0, bias=True)
        self.residual = (nn.Identity() if in_channels == channels else
                         nn.Conv1d(in_channels, channels, 1, bias=True))
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        values = self.conv1(F.pad(x, (self.left_padding, 0)))
        values = self.dropout(F.relu(values))
        values = self.conv2(F.pad(values, (self.left_padding, 0)))
        values = self.dropout(F.relu(values))
        return F.relu(values + self.residual(x))


class TCN(nn.Module):
    """Pila causal dilatada; promedio de toda la ventana y head de dos logits.

    Cada bloque i tiene dos convoluciones, dilation=2**i y padding solo
    izquierdo. R=1+2*(k-1)*(2**blocks-1) es soporte arquitectónico máximo,
    no duración fisiológica ni garantía de dependencia numérica de cada peso.
    No hay BatchNorm/estadísticos que incorporen posiciones futuras en train.
    """

    def __init__(self, *, window_samples: int = WINDOW_SAMPLES,
                 fixture: bool = False, channels: int = 32, blocks: int = 10,
                 kernel_size: int = 3, dropout: float = 0.1):
        super().__init__()
        self.window_samples = _window(window_samples, fixture)
        self.channels = _positive_int(channels, "channels")
        self.blocks = _positive_int(blocks, "blocks")
        self.kernel_size = _positive_int(kernel_size, "kernel_size")
        self.dropout_probability = _dropout(dropout)
        self.dilations = tuple(2**index for index in range(blocks))
        self.receptive_field = 1 + 2 * (kernel_size - 1) * (2**blocks - 1)
        self.features = nn.Sequential(*[
            _CausalBlock(1 if index == 0 else channels, channels, kernel_size,
                         dilation, self.dropout_probability)
            for index, dilation in enumerate(self.dilations)
        ])
        self.classifier = nn.Linear(channels, 2, bias=True)
        _initialize(self)

    def temporal_features(self, x: torch.Tensor) -> torch.Tensor:
        """Salida (B,C,L); expone el soporte causal, no una predicción anticipada."""
        _input(x, self.window_samples)
        values = self.features(x.permute(0, 2, 1))
        if not torch.isfinite(values).all():
            raise ValueError("Representación temporal no finita.")
        return values

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        values = self.temporal_features(x)
        return _finite_logits(self.classifier(values.mean(dim=2)))


def build_model(config: Mapping, *, fixture: bool = False,
                window_samples: int | None = None) -> nn.Module:
    """Construye una receta explícita sin acceso a datos, ledger o dispositivos.

    architecture contiene únicamente argumentos arquitectónicos conocidos.
    Los demás campos de la configuración científica pertenecen al runner.
    """
    if not isinstance(config, Mapping) or not isinstance(config.get("architecture"), Mapping):
        raise ValueError("Configuración sin architecture válida.")
    family = config.get("family")
    classes = {"BiLSTM": BiLSTM, "TCN": TCN}
    allowed = {
        "BiLSTM": {"hidden_size", "num_layers", "dropout"},
        "TCN": {"channels", "blocks", "kernel_size", "dropout"},
    }
    if not isinstance(family, str) or family not in classes:
        raise ValueError("Familia desconocida: solo BiLSTM o TCN.")
    architecture = dict(config["architecture"])
    if set(architecture) - allowed[family]:
        raise ValueError("Parámetros de arquitectura desconocidos.")
    resolved_window = WINDOW_SAMPLES if window_samples is None else window_samples
    return classes[family](window_samples=resolved_window, fixture=fixture, **architecture)
