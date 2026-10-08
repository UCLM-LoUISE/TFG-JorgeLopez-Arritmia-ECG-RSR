"""G2 v1 congelado antes del primer RF de #103: seis estadísticas ECG.

Consume solo valores de una ventana completa preparada por #104, en mV.
No lee ECG, etiquetas, RR, QRS ni muestras exteriores a esa ventana.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Mapping

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "ml/configs/rhythm_v1/g2_features_v1.json"
IMPLEMENTATION_PATH = "ml/src/rhythm/g2_features.py"
FEATURE_ORDER = ("std", "median", "iqr", "rms", "robust_range", "mean_abs_diff")
MODEL_PREPROCESSING_REF = (
    "mitbih_mlii_identity_v1/1.0.0/"
    "sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e"
)

_SCHEMA_CONTRACT = {
    "schema_id": "g2_simple_ecg_v1",
    "schema_version": "1.0.0",
    "version": "1.0.0",
    "feature_order": list(FEATURE_ORDER),
    "calculation_dtype": "float64",
    "output_dtype": "float64",
    "unit": "mV",
    "feature_units": {name: "mV" for name in FEATURE_ORDER},
    "definitions": {
        "std": {"formula": "np.std(x, ddof=0)", "ddof": 0},
        "median": {"formula": "np.median(x)"},
        "iqr": {"formula": "q75 - q25", "q25": 0.25, "q75": 0.75,
                "quantile_method": "linear"},
        "rms": {"formula": "sqrt(mean(x**2))"},
        "robust_range": {"formula": "q95 - q05", "q05": 0.05, "q95": 0.95,
                         "quantile_method": "linear"},
        "mean_abs_diff": {"formula": "mean(abs(diff(x)))", "difference_order": 1},
    },
    "input": {
        "ndim": 1,
        "minimum_samples": 2,
        "numeric_type": "real",
        "finite_only": True,
        "complete_prepared_window": True,
        "unit": "mV",
        "model_preprocessing_ref": MODEL_PREPROCESSING_REF,
    },
    "semantics": {
        "window_normalization": None,
        "feature_standardization": None,
        "rr_features": False,
        "qrs_detection": False,
        "uses_labels": False,
        "outside_window_samples": 0,
        "stateful": False,
        "fit_artifact_ref": None,
        "numeric_overflow_policy": "reject_without_repair",
    },
    "freeze": {
        "protocol_path": "docs/ml/issue_103_dataset_desarrollo_ritmos.md",
        "reason": "definition_fixed_before_first_duration_rf_fit",
    },
    "hash_recipe": "sha256_canonical_json_utf8_excluding_only_config_hash",
}


def schema_hash(schema: Mapping) -> str:
    """SHA-256 de JSON canónico, incluyendo el hash de la implementación."""
    if not isinstance(schema, Mapping):
        raise ValueError("G2 requiere un objeto de configuración.")
    content = {key: value for key, value in schema.items() if key != "config_hash"}
    try:
        encoded = json.dumps(content, sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError("El esquema G2 no es JSON canónico finito.") from error
    return hashlib.sha256(encoded).hexdigest()


def _validate_schema(schema: Mapping) -> None:
    if not isinstance(schema, Mapping) or schema.get("config_hash") != schema_hash(schema):
        raise ValueError("G2 modificado: config_hash no coincide.")
    expected_keys = set(_SCHEMA_CONTRACT) | {"implementation", "config_hash"}
    if (set(schema) != expected_keys
            or any(schema.get(key) != value for key, value in _SCHEMA_CONTRACT.items())):
        raise ValueError("El esquema no corresponde a la definición G2 v1 congelada.")
    implementation = {
        "path": IMPLEMENTATION_PATH,
        "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    if schema.get("implementation") != implementation:
        raise ValueError("Implementación distinta de la identificada por G2.")


def load_schema(path: Path = DEFAULT_CONFIG) -> dict:
    """Lee y verifica esquema, fórmulas e identidad; nunca abre señales ECG."""
    schema = json.loads(Path(path).read_text(encoding="utf-8"))
    _validate_schema(schema)
    return schema


def schema_ref(schema: Mapping) -> str:
    """Referencia versionada que valida contenido e implementación."""
    _validate_schema(schema)
    return f"{schema['schema_id']}/{schema['version']}/sha256:{schema['config_hash']}"


def extract_g2(values, schema: Mapping | None = None) -> np.ndarray:
    """Devuelve (6,) float64 en orden fijo, sin normalización ni estado.

    Rechaza ventanas cortas, no reales, no finitas y desbordamientos; nunca
    elimina, imputa ni reordena muestras. La aptitud clínica y las unidades
    de la ventana se comprueban aguas arriba de esta extracción numérica.
    """
    _validate_schema(load_schema() if schema is None else schema)
    if np.ma.isMaskedArray(values):
        raise ValueError("G2 no admite muestras enmascaradas.")
    try:
        array = np.asarray(values)
        if (array.ndim != 1 or array.size < 2
                or not np.issubdtype(array.dtype, np.number)
                or np.issubdtype(array.dtype, np.complexfloating)):
            raise ValueError("G2 requiere una ventana real 1D de al menos dos muestras.")
        x = np.asarray(array, dtype=np.float64)
    except (TypeError, OverflowError) as error:
        raise ValueError("G2 requiere muestras reales convertibles a float64.") from error
    if not np.all(np.isfinite(x)):
        raise ValueError("G2 no admite valores no finitos.")
    try:
        with np.errstate(over="raise", invalid="raise"):
            q05, q25, q75, q95 = np.quantile(x, [0.05, 0.25, 0.75, 0.95], method="linear")
            features = np.array([
                np.std(x, ddof=0),
                np.median(x),
                q75 - q25,
                np.sqrt(np.mean(x ** 2)),
                q95 - q05,
                np.mean(np.abs(np.diff(x))),
            ], dtype=np.float64)
    except FloatingPointError as error:
        raise ValueError("G2 no admite desbordamientos numéricos.") from error
    if not np.all(np.isfinite(features)):
        raise ValueError("G2 no produjo estadísticas finitas.")
    return features
