"""FCN N/AFIB de #123: modelo y transformación, sin E/S ni ejecuciones.

Topología inspirada en Wang, Yan y Oates, IJCNN 2017, §II-B,
doi:10.1109/IJCNN.2017.7966039. La adaptación PyTorch, balanceo y
convenciones numéricas se preregistran en #123, no reproducen su benchmark.
"""
from __future__ import annotations

from collections.abc import Mapping
import math
import os
import random

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


WINDOW_SAMPLES = 3600
NORMALIZER_EPSILON = 1e-8
EXPECTED_PARAMETERS = 264962
RELOAD_ATOL = 1e-6
RELOAD_RTOL = 1e-5

OPTIMIZER_PARAMETERS = {
    "lr": 0.001, "betas": (0.9, 0.999), "eps": 1e-8,
    "weight_decay": 0.0, "amsgrad": False, "foreach": False,
    "maximize": False, "capturable": False, "differentiable": False,
    "fused": False, "decoupled_weight_decay": False,
}


def configure_determinism(seed: int = 42, threads: int = 4,
                          cuda: bool = False) -> dict:
    """Configura el proceso explícitamente. Importar este módulo no lo hace.

    ``cuda=False`` no consulta ni inicializa CUDA. Los fixtures son CPU.
    La campaña CUDA debe llamar antes de crear tensores/modelos en GPU.
    """
    if (isinstance(seed, bool) or not isinstance(seed, int)
            or not 0 <= seed < 2**32):
        raise ValueError("La semilla debe ser un entero uint32.")
    if isinstance(threads, bool) or not isinstance(threads, int) or threads < 1:
        raise ValueError("El número de threads debe ser positivo.")
    if not isinstance(cuda, bool):
        raise ValueError("cuda debe ser booleano.")
    if cuda:
        workspace = os.environ.get("CUBLAS_WORKSPACE_CONFIG")
        if workspace not in (None, ":4096:8"):
            raise ValueError("CUBLAS_WORKSPACE_CONFIG incompatible con el preregistro.")
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA no disponible, sin fallback automático a CPU.")
    random.seed(seed)
    np.random.seed(seed)
    torch.random.default_generator.manual_seed(seed)
    if cuda:
        torch.cuda.manual_seed_all(seed)
    torch.set_num_threads(threads)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    return {
        "seed": seed, "threads": threads, "interop_threads": 1,
        "deterministic_algorithms": True, "cudnn_benchmark": False,
        "cudnn_deterministic": True, "tf32": False, "precision": "float32",
        "amp": False, "cuda": cuda,
        "cublas_workspace_config": ":4096:8" if cuda else None,
    }


def _windows(values, *, fixture: bool) -> np.ndarray:
    if not isinstance(fixture, bool):
        raise ValueError("fixture debe ser booleano.")
    array = np.asarray(values)
    if array.dtype.kind not in "fi":
        raise ValueError("Las ventanas deben contener exclusivamente amplitudes numéricas.")
    if (array.ndim not in (2, 3) or array.shape[0] < 1
            or array.shape[1] < 1 or (array.ndim == 3 and array.shape[2] != 1)):
        raise ValueError("Se esperan ventanas (B,L) o (B,L,1), sin features adicionales.")
    if not fixture and array.shape[1] != WINDOW_SAMPLES:
        raise ValueError("La FCN de producción exige exactamente 3600 muestras.")
    if not np.isfinite(array).all():
        raise ValueError("Entrada con amplitudes no finitas.")
    return array


def fit_normalizer(train_numpy, *, fixture: bool = False) -> dict:
    """Ajusta DOS escalares solo con las amplitudes de train suministradas.

    El llamador verifica split/identidad y reserva el fit antes de invocarla.
    ``n`` cuenta amplitudes, no ventanas ni sujetos independientes.
    """
    values = _windows(train_numpy, fixture=fixture).astype(np.float64, copy=False)
    with np.errstate(over="ignore", invalid="ignore"):
        mu = float(np.mean(values, dtype=np.float64))
        sigma = float(np.std(values, ddof=0, dtype=np.float64))
    if not math.isfinite(mu) or not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("Normalizador train no finito o con varianza global nula.")
    return {
        "method": "train_global_zscore_v1", "mu": mu, "sigma": sigma,
        "n": int(values.size), "window_count": int(values.shape[0]),
        "window_samples": int(values.shape[1]), "ddof": 0,
        "epsilon": NORMALIZER_EPSILON,
        "dtype_accumulation": "float64", "dtype_output": "float32",
    }


def validate_normalizer(normalizer: Mapping, *, fixture: bool = False) -> None:
    """Rechaza una receta o estadísticos serializados incompatibles."""
    expected_keys = {
        "method", "mu", "sigma", "n", "window_count", "window_samples",
        "ddof", "epsilon", "dtype_accumulation", "dtype_output",
    }
    if not isinstance(normalizer, Mapping) or set(normalizer) != expected_keys:
        raise ValueError("Schema de normalizador inesperado.")
    if (normalizer["method"] != "train_global_zscore_v1"
            or type(normalizer["ddof"]) is not int or normalizer["ddof"] != 0
            or normalizer["epsilon"] != NORMALIZER_EPSILON
            or normalizer["dtype_accumulation"] != "float64"
            or normalizer["dtype_output"] != "float32"):
        raise ValueError("Receta del normalizador incompatible.")
    for field in ("mu", "sigma"):
        value = normalizer[field]
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value)):
            raise ValueError("Estadísticos del normalizador inválidos.")
    if normalizer["sigma"] <= 0:
        raise ValueError("Sigma debe ser positivo.")
    for field in ("n", "window_count", "window_samples"):
        if type(normalizer[field]) is not int or normalizer[field] < 1:
            raise ValueError("Conteos del normalizador inválidos.")
    if normalizer["n"] != normalizer["window_count"] * normalizer["window_samples"]:
        raise ValueError("Conteos del normalizador incoherentes.")
    if not fixture and normalizer["window_samples"] != WINDOW_SAMPLES:
        raise ValueError("Normalizador ajeno a ventanas de 3600 muestras.")


def normalize_windows(x, normalizer: Mapping, *, fixture: bool = False) -> np.ndarray:
    """Transformación pura, mismo rango/orden y shape, sin reestimar parámetros."""
    validate_normalizer(normalizer, fixture=fixture)
    values = _windows(x, fixture=fixture)
    if values.shape[1] != normalizer["window_samples"]:
        raise ValueError("Longitud de ventana incompatible con el normalizador.")
    with np.errstate(over="ignore", invalid="ignore"):
        values64 = values.astype(np.float64, copy=False)
        scaled = ((values64 - normalizer["mu"])
                  / max(normalizer["sigma"], normalizer["epsilon"]))
        result = scaled.astype(np.float32)
    if not np.isfinite(result).all():
        raise ValueError("Normalización o conversión float32 no finita.")
    return np.ascontiguousarray(result)


def class_weights(y_train) -> np.ndarray:
    """w_c=N/(2*n_c), sin remuestreo ni información de validation."""
    labels = np.asarray(y_train)
    if (labels.ndim != 1 or not labels.size or labels.dtype.kind not in "iu"
            or not np.isin(labels, (0, 1)).all()):
        raise ValueError("Se requieren etiquetas enteras N=0/AFIB=1 de train.")
    counts = np.bincount(labels.astype(np.int64), minlength=2)
    if (counts == 0).any():
        raise ValueError("El balanceo requiere ambas clases de train.")
    return (labels.size / (2.0 * counts)).astype(np.float32)


class FCN(nn.Module):
    """FCN Conv/BN/ReLU + promedio temporal + dos logits, sin normalizar X.

    El padding SAME no introduce muestras de otros intervalos. En el interior
    la pila convolucional utiliza i-6...i+7: 14 muestras, 13 intervalos entre
    extremos. GAP usa la ventana completa. BN en modo train usa N y L.
    """

    def __init__(self, *, window_samples: int = WINDOW_SAMPLES,
                 fixture: bool = False):
        super().__init__()
        if (not isinstance(fixture, bool) or type(window_samples) is not int
                or window_samples < 1
                or (not fixture and window_samples != WINDOW_SAMPLES)):
            raise ValueError("Longitud ajena al contrato o fixture no explícito.")
        self.window_samples = window_samples
        layers = []
        previous = 1
        for channels, kernel, padding in ((128, 8, (3, 4)), (256, 5, (2, 2)),
                                           (128, 3, (1, 1))):
            layers.extend([
                nn.ConstantPad1d(padding, 0.0),
                nn.Conv1d(previous, channels, kernel, stride=1, padding=0,
                          dilation=1, groups=1, bias=True),
                nn.BatchNorm1d(channels, eps=1e-5, momentum=0.1,
                               affine=True, track_running_stats=True),
                nn.ReLU(inplace=False),
            ])
            previous = channels
        self.features = nn.Sequential(*layers)
        self.classifier = nn.Linear(128, 2, bias=True)
        for layer in self.modules():
            if isinstance(layer, (nn.Conv1d, nn.Linear)):
                nn.init.xavier_uniform_(layer.weight)
                nn.init.zeros_(layer.bias)
            elif isinstance(layer, nn.BatchNorm1d):
                nn.init.ones_(layer.weight)
                nn.init.zeros_(layer.bias)
                layer.reset_running_stats()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if (not isinstance(x, torch.Tensor) or x.ndim != 3
                or x.shape[0] < 1 or x.shape[1:] != (self.window_samples, 1)
                or x.dtype != torch.float32):
            raise ValueError("Se espera un tensor float32 (B,L,1) de amplitudes.")
        if not torch.isfinite(x).all():
            raise ValueError("Entrada FCN no finita.")
        temporal = self.features(x.permute(0, 2, 1))
        return self.classifier(temporal.mean(dim=2))


def make_optimizer(model: nn.Module) -> torch.optim.Adam:
    """Crea Adam nuevo. No realiza pasos ni conserva estado del smoke."""
    return torch.optim.Adam(model.parameters(), **OPTIMIZER_PARAMETERS)


def weighted_cross_entropy(logits: torch.Tensor, targets: torch.Tensor,
                           weights) -> torch.Tensor:
    """sum(w_y * CE)/sum(w_y), reducción mean ponderada de PyTorch."""
    if (not isinstance(logits, torch.Tensor) or logits.ndim != 2
            or logits.shape[0] < 1 or logits.shape[1] != 2
            or logits.dtype != torch.float32 or not torch.isfinite(logits).all()):
        raise ValueError("Logits binarios float32 no finitos o incompatibles.")
    if (not isinstance(targets, torch.Tensor) or targets.dtype != torch.int64
            or targets.shape != (logits.shape[0],)
            or targets.device != logits.device
            or not torch.all((targets == 0) | (targets == 1))):
        raise ValueError("Etiquetas int64 binarias no alineadas con logits.")
    weights_tensor = torch.as_tensor(weights, dtype=torch.float32, device=logits.device)
    if (weights_tensor.shape != (2,) or not torch.isfinite(weights_tensor).all()
            or not torch.all(weights_tensor > 0)):
        raise ValueError("Pesos de clase inválidos.")
    return F.cross_entropy(logits, targets, weight=weights_tensor,
                           reduction="mean", label_smoothing=0.0)


def predict_from_logits(logits: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Clases argmax (empate a N) y scores softmax, sin calibrar ni umbral nuevo."""
    if (not isinstance(logits, torch.Tensor) or logits.ndim != 2
            or logits.shape[0] < 1 or logits.shape[1] != 2
            or logits.dtype != torch.float32 or not torch.isfinite(logits).all()):
        raise ValueError("Logits binarios float32 no finitos o incompatibles.")
    scores = torch.softmax(logits, dim=1)
    return torch.argmax(logits, dim=1), scores
