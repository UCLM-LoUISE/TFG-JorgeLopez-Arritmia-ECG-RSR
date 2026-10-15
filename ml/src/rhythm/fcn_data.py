"""Entradas FCN de #123 desde el desarrollo materializado y verificado.

No reconstruye RAW ni carga anotaciones/modelos históricos. Metadata e índices
autorizan la lectura y mantienen la trazabilidad, pero nunca entran en X.
Importar el módulo no abre archivos ni reserva/ejecuta experimentos.
"""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np

import evaluation_guards as guards
from operational_evaluation import evaluate_windows


BUILD_MANIFEST = "ml/data/manifests/rhythm_development_build_v1.json"
SIGNAL_BASE = "ml/data/processed/rhythm_v1/development_build_v1"
HISTORICAL = {
    "rf_g2": (
        "ml/data/manifests/rhythm_duration_comparison_v1.json",
        "ml/reports/rhythm_v1/issue103_duration_v1/common_predictions.csv",
        "rf_g2_10s",
    ),
    "dummy": (
        "ml/data/manifests/rhythm_initial_baselines_v1.json",
        "ml/reports/rhythm_v1/issue109_initial_baselines_v1/validation_predictions.csv",
        "dummy_most_frequent_10s",
    ),
}


def _strict_json(payload: bytes):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Clave JSON duplicada.")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError(f"JSON no finito: {value}")

    return json.loads(payload.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_constant=nonfinite)


def _read_pinned(root, path, sha256):
    if (not isinstance(sha256, str) or len(sha256) != 64
            or any(c not in "0123456789abcdef" for c in sha256)):
        raise ValueError("Referencia sin SHA-256 válido.")
    payload = guards.checked_path(root, path).read_bytes()
    if hashlib.sha256(payload).hexdigest() != sha256:
        raise ValueError(f"Artefacto histórico modificado: {path}")
    return payload


def load_metadata(root):
    """Devuelve contrato confiable y filas train/validation ordenadas, sin ECG."""
    contract = guards.load_evaluation_contract(root)
    rows, _ = guards.load_development_indices(root, contract)
    for split in ("train", "validation"):
        actual = rows[split]
        expected = contract["population"][split]
        counts = {str(k): v for k, v in Counter(r["target_class"] for r in actual).items()}
        if (len(actual) != expected["windows"] or counts != expected["by_class"]
                or len({r["group_id"] for r in actual}) != expected["groups"]):
            raise ValueError("Cobertura de desarrollo distinta de la población congelada.")
    return contract, rows


def _trusted_rows(root, contract, rows, split):
    # El rechazo del split precede a cualquier apertura, incluida metadata.
    if split not in ("train", "validation"):
        raise PermissionError("Solo se admite desarrollo autorizado.")
    trusted_contract, trusted_rows = load_metadata(root)
    guards.validate_identity(contract, trusted_contract)
    guards.validate_identity({"rows": rows}, {"rows": trusted_rows[split]})
    return trusted_rows[split]


def metadata_identity(rows, contract, split):
    """Identidad del split sin convertir metadata en features ni modificar #120."""
    if split not in ("train", "validation"):
        raise PermissionError("Solo se admite desarrollo autorizado.")
    identity = dict(contract["evaluation_identity"])
    identity["split"] = split
    identity["population_ids_sha256"] = guards.digest_json([r["window_id"] for r in rows])
    identity["reference_rows_sha256"] = guards.digest_json([
        {k: r[k] for k in ("window_id", "target_class", "group_id")} for r in rows
    ])
    if split == "train":
        identity["reference_sha256"] = contract["development_index_refs"]["main_index.jsonl"]["sha256"]
    else:
        guards.validate_identity(identity, contract["evaluation_identity"])
    guards.validate_scientific_identity(identity, identity)
    return identity


def load_amplitudes(root, contract, rows_by_split, split):
    """Copia float64 (N,3600,1), solo amplitudes MLII/mV de ventanas autorizadas.

    Cada registro se abre una vez mediante DevelopmentReader, después de
    contrastar descriptor, split y hash. El vector original nunca se modifica.
    Las ausencias fuera de las ventanas elegibles se conservan en el original.
    """
    if split not in ("train", "validation"):
        raise PermissionError("Solo se admite desarrollo autorizado.")
    rows = _trusted_rows(root, contract, rows_by_split[split], split)
    return _amplitudes_for_rows(root, contract, rows, split)


def load_smoke_train(root, contract, rows_by_split, batch):
    """Primer lote train prefijado, después de verificar toda su metadata.

    El llamador no puede proporcionar una selección de ventanas. Solo se
    admiten los tamaños técnicos predeclarados 16, 8 y 4, en su orden original.
    Esta función no abre señales de validation ni materializa otras ventanas.
    Los archivos completos de los registros necesarios se leen para su hash.
    """
    if type(batch) is not int or batch not in (16, 8, 4):
        raise ValueError("Batch smoke fuera de la secuencia predeclarada 16/8/4.")
    rows = _trusted_rows(root, contract, rows_by_split["train"], "train")
    if len(rows) < batch:
        raise ValueError("El smoke requiere un lote completo del train autorizado.")
    return _amplitudes_for_rows(root, contract, rows[:batch], "train")


def _amplitudes_for_rows(root, contract, rows, split):
    """Decodificación común, privada: recibe filas ya verificadas aguas arriba."""
    manifest = _strict_json(_read_pinned(root, BUILD_MANIFEST, contract["source_refs"][BUILD_MANIFEST]))
    records = manifest["records"]
    by_record = {r["record_id"]: r for r in records}
    if len(by_record) != len(records):
        raise ValueError("Registros duplicados en el manifiesto.")
    partitions = contract["development_partitions"]
    guards.validate_development_windows(rows, split=split, partitions=partitions)
    selected = sorted({r["record_id"] for r in rows})
    descriptors = {}
    for rid in selected:
        record = by_record[rid]
        group = "mitdb_subject_201_202" if rid in ("201", "202") else f"mitdb_subject_{rid}"
        if (record["split"] != split or record["group_id"] != group
                or record["fs_hz"] != 360 or record["channel"]["name"] != "MLII"
                or record["channel"]["units"] != "mV"
                or type(record["samples_per_channel"]) is not int
                or record["samples_per_channel"] < 3600):
            raise ValueError("Descriptor de señal incompatible con el desarrollo.")
        relative = f"signals/{rid}.npy"
        descriptors[f"{SIGNAL_BASE}/{relative}"] = {
            "sha256": manifest["artifacts"][relative], "split": split, "record_ids": [rid],
        }
    identity = metadata_identity(rows, contract, split)
    reader = guards.DevelopmentReader(
        root, artifacts=descriptors, allowed_records=partitions[split]["records"],
        identity=identity, expected_identity=identity,
    )
    result = np.empty((len(rows), 3600, 1), dtype=np.float64)
    for rid in selected:
        payload = reader.read_bytes(f"{SIGNAL_BASE}/signals/{rid}.npy", split=split)
        signal = np.load(io.BytesIO(payload), allow_pickle=False)
        if (not isinstance(signal, np.ndarray) or signal.ndim != 1
                or signal.dtype.str != "<f8"
                or len(signal) != by_record[rid]["samples_per_channel"]):
            raise ValueError("Array materializado con forma/dtype/longitud incompatibles.")
        signal.flags.writeable = False
        for position, row in enumerate(rows):
            if row["record_id"] != rid:
                continue
            start, end = row["start_sample"], row["end_sample"]
            if not (0 <= start < end <= len(signal)):
                raise ValueError("Límites fuera del registro individual.")
            window = signal[start:end]
            if window.shape != (3600,) or not np.isfinite(window).all():
                raise ValueError("Ventana materializada incompleta/no finita.")
            result[position, :, 0] = window
    return result


def historical_baselines(root, contract, validation_rows):
    """Reevalúa únicamente CSV históricos firmados, nunca carga modelos."""
    rows = _trusted_rows(root, contract, validation_rows, "validation")
    ids = [r["window_id"] for r in rows]
    result = {}
    for name, (manifest_path, prediction_path, candidate) in HISTORICAL.items():
        manifest = _strict_json(_read_pinned(root, manifest_path, contract["source_refs"][manifest_path]))
        sha256 = manifest["artifacts"][prediction_path]
        payload = _read_pinned(root, prediction_path, sha256)
        predictions = [r for r in csv.DictReader(io.StringIO(payload.decode("utf-8"), newline=""))
                       if r["candidate_id"] == candidate]
        guards.assert_alignment(ids, historical_ids=[r["window_id"] for r in predictions])
        for row, predicted in zip(rows, predictions):
            if (predicted["record_id"] != row["record_id"]
                    or predicted["group_id"] != row["group_id"]
                    or int(predicted["end_sample"]) != row["end_sample"]
                    or int(predicted["target_class"]) != row["target_class"]):
                raise ValueError("Metadata histórica desalineada con la población actual.")
        values = [int(r["predicted_class"]) for r in predictions]
        metrics = evaluate_windows(
            authorized_ids=ids, window_ids=ids, predicted_ids=ids,
            y_true=[r["target_class"] for r in rows], group_ids=[r["group_id"] for r in rows],
            y_pred=values, identity=contract["evaluation_identity"],
            expected_identity=contract["evaluation_identity"],
        )
        result[name] = {"candidate_id": candidate, "source_ref": {"path": prediction_path, "sha256": sha256},
                        "predictions": values, "metrics": metrics}
    return result
