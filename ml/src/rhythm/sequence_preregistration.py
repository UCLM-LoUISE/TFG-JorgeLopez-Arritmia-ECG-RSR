"""#136: propuestas de receta, identidades y autorización por intento.

No accede a ECG, modelos, ledger o CUDA. Crear una propuesta no la aprueba.
La autorización futura referencia exactamente la propuesta y su implementación.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import platform
import re

import numpy as np

from evaluation_guards import (SPLIT_SHA, PREPARATION_REF, checked_path,
                               digest_json, sha256_file, assert_ids)


CONTRACT_HASH = "87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c"
CONFIG_PATHS = {
    "BiLSTM": "ml/configs/rhythm_v1/bilstm_inicial_v1.json",
    "TCN": "ml/configs/rhythm_v1/tcn_inicial_v1.json",
}
ARCHITECTURES = {
    "BiLSTM": {"hidden_size": 32, "num_layers": 1, "dropout": 0.0},
    "TCN": {"channels": 32, "blocks": 10, "kernel_size": 3, "dropout": 0.1},
}
INPUT = {"window_samples": 3600, "channels": 1, "dtype": "float32",
         "source_unit": "mV", "sampling_rate_hz": 360,
         "preparation": "identity", "split_sha256": SPLIT_SHA}
TRAINING = {"seed": 42, "batch_size": 16, "max_epochs": 60, "patience": 8,
            "optimizer": "Adam", "learning_rate": 0.001,
            "class_balance": "train_balanced_weights",
            "checkpoint_metric": "validation_macro_f1", "tie_policy": "first_maximum"}
RESOURCES = {"minimum_available_ram_bytes": 4 * 1024**3,
             "minimum_free_cuda_bytes": 4 * 1024**3,
             "maximum_wall_seconds": 7200,
             "maximum_process_rss_bytes": 10 * 1024**3,
             "cpu_threads": 4, "device": "cuda:0"}
IMPLEMENTATION_FILES = tuple(CONFIG_PATHS.values()) + tuple(
    "ml/src/rhythm/" + name + ".py" for name in (
        "sequence_models", "sequence_preregistration", "sequence_training",
        "sequence_experiment", "fcn_model", "fcn_data", "fcn_experiment",
        "fcn_costs", "classical_g2_workflow", "evaluation_guards",
        "operational_evaluation", "attempt_ledger", "cost_protocol"))
AUTH_KEYS = {"schema", "issue", "approved", "approved_by", "family", "kind",
             "attempt_id", "config_hash", "implementation_hash", "ledger_sha256",
             "development_access", "cost_measurements_approved"}


def family_name(value):
    if not isinstance(value, str) or value not in ("BiLSTM", "TCN", "bilstm", "tcn"):
        raise ValueError("Solo BiLSTM o TCN de #136.")
    return {"bilstm": "BiLSTM", "tcn": "TCN"}.get(value, value)


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def config_digest(config):
    return digest_json({key: value for key, value in config.items() if key != "config_hash"})


def proposed_config(family):
    """Receta única propuesta; esta función pura no crea archivos ni permisos."""
    family = family_name(family)
    short = family.lower()
    result = {
        "schema": "rhythm_sequence_candidate/1.0.0", "issue": 136,
        "status": "PROPOSED_PENDING_OPERATOR", "family": family,
        "configuration_id": short + "_identity_v1",
        "architecture": deepcopy(ARCHITECTURES[family]),
        "input": deepcopy(INPUT), "training": deepcopy(TRAINING),
        "resources": deepcopy(RESOURCES),
        "attempt_ids": {kind: f"issue136_{short}_{kind}_01"
                        for kind in ("smoke", "screening")},
        "paths": {kind: f"ml/{prefix}/rhythm_v1/issue136_{short}_v1"
                  for kind, prefix in (("reports", "reports"), ("models", "models"))},
    }
    result["config_hash"] = config_digest(result)
    return result


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError("Configuración objeto obligatoria.")
    family = family_name(config.get("family"))
    expected = proposed_config(family)
    if digest_json(config) != digest_json(expected):
        raise ValueError("Receta distinta de la propuesta identificada; requiere revisión previa.")
    if config.get("config_hash") != config_digest(config):
        raise ValueError("Hash canónico de configuración incompatible.")


def _strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Clave JSON duplicada.")
        result[key] = value
    return result


def load_config(root, family):
    path = checked_path(root, CONFIG_PATHS[family_name(family)])
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_strict_object,
                        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    validate_config(config)
    return config


def implementation_identity(root):
    """Hashes de fuentes/runtime exactos; sin leer datos o inventar un sello."""
    files = {name: sha256_file(checked_path(root, name)) for name in IMPLEMENTATION_FILES}
    return {"files": files, "sha256": digest_json(files)}


def validate_authorization(auth, config, impl, kind):
    """Fail-closed: un permiso no concede otro intento o familia, ni retries."""
    validate_config(config)
    if kind not in ("smoke", "screening"):
        raise PermissionError("Tipo de intento ajeno a #136.")
    if not isinstance(auth, dict) or set(auth) != AUTH_KEYS:
        raise PermissionError("Autorización por intento ausente/incompleta.")
    if (auth["schema"] != "rhythm_sequence_authorization/1.0.0"
            or type(auth["issue"]) is not int or auth["issue"] != 136
            or auth["approved"] is not True or auth["development_access"] is not True
            or auth["family"] != config["family"] or auth["kind"] != kind
            or auth["attempt_id"] != config["attempt_ids"][kind]
            or not _sha(auth["config_hash"]) or auth["config_hash"] != config["config_hash"]
            or not isinstance(impl, dict) or not _sha(impl.get("sha256"))
            or not _sha(auth["implementation_hash"])
            or auth["implementation_hash"] != impl["sha256"]
            or not _sha(auth["ledger_sha256"])
            or type(auth["cost_measurements_approved"]) is not bool
            or (kind == "screening" and auth["cost_measurements_approved"] is not True)):
        raise PermissionError("GO no corresponde a intento/configuración/código/acceso/costes.")
    operator = auth["approved_by"]
    if (not isinstance(operator, str) or not operator or operator != operator.strip()
            or any(ord(c) < 32 for c in operator)):
        raise PermissionError("Falta identidad declarada del operador.")


def identity_windows(values, *, fixture=False, window_samples=3600):
    """Solo conversión float32; sin normalización aprendida ni imputación."""
    if (type(fixture) is not bool or type(window_samples) is not int
            or window_samples < 1 or (not fixture and window_samples != 3600)):
        raise ValueError("Longitud de producción fija o fixture CPU explícito.")
    x = np.asarray(values)
    if (x.dtype.kind not in "fi" or x.ndim != 3 or x.shape[0] < 1
            or x.shape[1:] != (window_samples, 1) or not np.isfinite(x).all()):
        raise ValueError("Solo amplitudes finitas (B,L,1); metadata fuera de X.")
    with np.errstate(over="ignore", invalid="ignore"):
        result = np.ascontiguousarray(x, dtype=np.float32)
    if not np.isfinite(result).all():
        raise ValueError("Conversión float32 no finita; no se reescala para ocultarla.")
    return result


def build_preregistration(config, contract, rows, impl, environment, kind):
    """Construcción pura tras validar autorización y metadata en el orquestador."""
    validate_config(config)
    if kind not in ("smoke", "screening"):
        raise ValueError("Solo smoke inicial o screening.")
    if (not isinstance(contract, dict) or contract.get("config_hash") != CONTRACT_HASH
            or contract.get("evaluation_identity", {}).get("split_sha256") != SPLIT_SHA
            or contract.get("evaluation_identity", {}).get("preparation_ref") != PREPARATION_REF):
        raise ValueError("Contrato/split/preparación #120 incompatibles.")
    if not isinstance(impl, dict) or not _sha(impl.get("sha256")):
        raise ValueError("Falta identidad de implementación.")
    if not isinstance(rows, dict) or set(rows) != {"train", "validation"}:
        raise PermissionError("Solo metadata separada de desarrollo.")
    all_ids, groups = {}, {}
    for split in ("train", "validation"):
        part = rows[split]
        if not isinstance(part, list) or not part:
            raise ValueError("Población vacía.")
        if any(not isinstance(r, dict) or type(r.get("target_class")) is not int
               or r["target_class"] not in (0, 1)
               or not isinstance(r.get("group_id"), str) or not r["group_id"].strip()
               for r in part):
            raise ValueError("Metadata de población inválida.")
        all_ids[split] = assert_ids([r.get("window_id") for r in part])
        groups[split] = {r["group_id"] for r in part}
    if set(all_ids["train"]) & set(all_ids["validation"]) or groups["train"] & groups["validation"]:
        raise ValueError("Fuga entre grupos/IDs de train y validation.")
    if {r["target_class"] for r in rows["train"]} != {0, 1}:
        raise ValueError("Train requiere ambas clases para el balance.")
    population = {split: [{"window_id": r["window_id"],
                           "target_class": r["target_class"],
                           "group_id": r["group_id"], "split": split}
                          for r in rows[split]]
                  for split in ("train", "validation")}
    if (not isinstance(environment, dict) or environment.get("cuda_available") is not True
            or not isinstance(environment.get("libraries"), dict) or not environment["libraries"]
            or not environment.get("gpu_model") or not environment.get("python_version")):
        raise ValueError("Entorno CUDA explícito requerido, sin fallback CPU científico.")
    result = {
        "category": "technical_smoke" if kind == "smoke" else "screening",
        "family": config["family"], "configuration_id": config["configuration_id"],
        "representation": "identity_amplitudes_3600x1", "seed": 42,
        "protocol_ref": "issue136_sequence_candidates_v1", "split_sha256": SPLIT_SHA,
        "recipe_ref": PREPARATION_REF, "configuration_sha256": config["config_hash"],
        "population_sha256": digest_json(population), "code_sha256": impl["sha256"],
        "parameters": deepcopy(config),
        "environment": {"python_version": environment["python_version"],
                        "platform": platform.platform(), "libraries": deepcopy(environment["libraries"]),
                        "dependencies_sha256": digest_json(environment["libraries"])},
        "resources": {"compute_backend": "cuda", "gpu_device": environment["gpu_model"],
                      "cpu_threads": 4, "maximum_wall_seconds": 7200,
                      "maximum_process_rss_bytes": 10 * 1024**3},
    }
    if kind == "smoke":
        result["smoke_kind"] = "initial"
    return result
