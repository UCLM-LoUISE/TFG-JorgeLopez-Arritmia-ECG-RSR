"""Fase B #103: dos RF-G2 sobre train nativo y validation común congelada.

Consume exclusivamente el bundle derivado de Fase A. Nunca reconstruye RAW.
El preflight persiste features y freeze antes de cualquier ajuste; un ledger
exclusivo impide volver a ejecutar el experimento, incluso tras un fallo.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (balanced_accuracy_score, confusion_matrix,
                             f1_score, precision_recall_fscore_support)
from threadpoolctl import threadpool_info, threadpool_limits

from signal_preparation import load_profiles, prepare_fragment, profile_ref

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "ml/configs/rhythm_v1/comparacion_duracion_v1.json"
PHASE_A_ID = "345a1bc1730f6f1f847fae8e99fa1d51778b04358f295a49a608f7a84aed39cd"
PREPARATION_REF = "mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e"
RF_PARAMETERS = {"n_estimators": 200, "min_samples_leaf": 5, "max_features": "sqrt",
                 "random_state": 42, "n_jobs": 4, "class_weight": "balanced"}
CONFIGURATIONS = [{"candidate_id": "rf_g2_5s", "duration_s": 5},
                  {"candidate_id": "rf_g2_10s", "duration_s": 10}]
LABELS = {"(N": 0, "(AFIB": 1}


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":"))


def digest_json(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def checked_path(root: Path, relative: str) -> Path:
    """Nombres relativos sin traversal ni enlaces, antes de abrir archivos."""
    if (not isinstance(relative, str) or not relative or Path(relative).is_absolute()
            or ".." in Path(relative).parts or "\\" in relative):
        raise ValueError("La referencia debe ser relativa, sin traversal.")
    path = Path(root).absolute() / relative
    if path != path.resolve() or not path.is_relative_to(Path(root).resolve()):
        raise ValueError("No se autorizan enlaces simbólicos ni rutas externas.")
    return path


def verify_ref(root: Path, reference: dict) -> Path:
    path = checked_path(root, reference["path"])
    if sha256_file(path) != reference["sha256"]:
        raise ValueError(f"Referencia modificada: {reference['path']}")
    return path


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def write_json(path: Path, value) -> None:
    """Sustitución atómica, con contenido JSON determinista y fsync."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def install_data_guard(root: Path, bundle: Path, artifacts: set[str],
                       feature_dir: Path) -> list[str]:
    """Deniega todo RAW/propio y cualquier derivado fuera del bundle autorizado.

    El hook se instala antes de abrir los índices/arrays. Solo permite lectura
    de los nombres del manifiesto A y E/S de la carpeta de features de B.
    """
    forbidden = [root / "ml/data/raw", root / "ml/data/real"]
    processed = root / "ml/data/processed"
    opened = []

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, Path)):
            return
        value = args[0].decode() if isinstance(args[0], bytes) else args[0]
        path, resolved = Path(value).absolute(), Path(value).resolve()
        if any(path.is_relative_to(p) or resolved.is_relative_to(p) for p in forbidden):
            raise PermissionError("RAW y datos propios reservados: apertura prohibida.")
        if path.is_relative_to(processed) or resolved.is_relative_to(processed):
            if path != resolved:
                raise PermissionError("Los datos derivados no admiten symlinks/traversal.")
            if resolved.is_relative_to(bundle):
                relative = resolved.relative_to(bundle).as_posix()
                mode, flags = args[1:3]
                if (relative not in artifacts or (flags & 3)
                        or (mode and any(c in mode for c in "wax+"))):
                    raise PermissionError("Artefacto A no autorizado o intento de escritura.")
                opened.append(resolved.relative_to(root).as_posix())
            elif not resolved.is_relative_to(feature_dir):
                raise PermissionError("Derivado fuera de las referencias de Fase B.")

    sys.addaudithook(guard)
    return opened


def validate_config(config: dict) -> None:
    if config.get("config_hash") != digest_json({k: v for k, v in config.items() if k != "config_hash"}):
        raise ValueError("Configuración modificada después del freeze.")
    if (config.get("schema_version") != "1.0.0" or config.get("phase") != "B"
            or config.get("labels") != LABELS or config.get("positive_class") != 1
            or config.get("analysis_splits") != ["train", "validation"]
            or config.get("phase_a_scientific_identity") != PHASE_A_ID
            or config.get("model_preprocessing_ref_104") != PREPARATION_REF
            or config.get("stride_equals_duration") is not True
            or config.get("overlap") is not False or config.get("secondary_coverage_s") != 30
            or config.get("extra_models") is not False or config.get("feature_scaling") is not None):
        raise ValueError("Fase B únicamente N/AFIB, train/validation, 5/10 s sin solapamiento.")
    rf = config["rf_protocol_ref"]
    if (rf["parameters"] != RF_PARAMETERS or rf["configurations"] != CONFIGURATIONS
            or rf["maximum_fits"] != 2):
        raise ValueError("Solo están autorizadas las dos configuraciones RF congeladas.")
    gates = config["support_gates"]
    if (gates["minimum_afib_groups"] != {"train": 3, "validation": 2}
            or gates["minimum_windows_per_group"] != 2
            or gates["native_train_totals"] != {"5": 8626, "10": 4165}):
        raise ValueError("Los gates de soporte no se pueden relajar.")
    rule = config["selection_rule"]
    if (rule["macro_f1_tolerance"] != 0.005 or rule["balanced_accuracy_tolerance"] != 0.005
            or rule["order"] != ["macro_f1", "balanced_accuracy", "median_full_latency",
                                  "serialized_model_size", "candidate_id"]):
        raise ValueError("Regla de selección distinta de #92/#95.")
    cost = config["cost_policy"]
    if (cost["clock"] != "perf_counter" or cost["unit"] != "ms" or cost["batch_size"] != 1
            or cost["warmups"] != 10 or cost["measurement_pairs"] != 100
            or cost["repetitions_per_window"] != 1 or cost["CPU_thread_limit"] != 4
            or cost["pair_selection"] != "round_robin_sorted_group_then_original_common_order"
            or len(set(cost["pair_ids"])) != 100
            or cost["pair_ids_sha256"] != digest_json(cost["pair_ids"])):
        raise ValueError("El coste debe estar fijado antes de ambos ajustes.")


def validate_population(main: list[dict], pairs: list[dict], manifest: dict,
                        assignment: dict, config: dict) -> dict:
    """Valida exclusivamente pertenencia; no consume soporte histórico de test."""
    partitions = assignment["partitions"]
    if assignment["selection"] != {"channel": "MLII", "fs_hz": 360, "labels": ["(N", "(AFIB"], "units": "mV"}:
        raise ValueError("Selección del split distinta de v1.")
    if assignment["assignment"]["seed"] != "42":
        raise ValueError("Semilla del split alterada.")
    records, group_membership = {}, {}
    seen_records, seen_groups = set(), set()
    for split in ("train", "validation", "test"):
        ids, groups = partitions[split]["records"], partitions[split]["groups"]
        if (len(set(ids)) != len(ids) or len(set(groups)) != len(groups)
                or seen_records.intersection(ids) or seen_groups.intersection(groups)):
            raise ValueError("Splits duplicados o compartidos.")
        seen_records.update(ids)
        seen_groups.update(groups)
        records[split] = set(ids)
        group_membership[split] = set(groups)
    expected_records = {r["record_id"]: r for r in manifest["records"]}
    allowed = records["train"] | records["validation"]
    if set(expected_records) != allowed:
        raise ValueError("Bundle con registros fuera de desarrollo o ausencias.")
    for split in ("train", "validation"):
        population = manifest["population"][split]
        if set(population["records"]) != records[split] or set(population["groups"]) != group_membership[split]:
            raise ValueError("Población de Fase A distinta del split persistido.")
    if (not {"201", "202"} <= records["train"]
            or any(expected_records[r]["group_id"] != "mitdb_subject_201_202" for r in ("201", "202"))):
        raise ValueError("201/202 deben compartir grupo train con relojes separados.")
    lookup = {}
    for w in main:
        rid, split, duration = w["record_id"], w["split"], w["duration_s"]
        if rid not in allowed or split not in ("train", "validation") or rid not in records[split]:
            raise ValueError("Índice reservado/test, desconocido o split incompatible.")
        record = expected_records[rid]
        start, end = w["start_sample"], w["end_sample"]
        if (duration not in (5, 10) or type(start) is not int or type(end) is not int
                or start < 0 or end - start != duration * 360 or start % (duration * 360)
                or end > record["samples_per_channel"] or w["observed_end_sample"] != end
                or w["group_id"] != record["group_id"]
                or w["group_id"] not in group_membership[split]
                or w["clock_id"] != f"mitbih_original/1.0.0/{rid}/epoch_0"
                or w["fs_hz"] != 360 or w["channel_name"] != "MLII" or w["units"] != "mV"
                or w["start_s"] != start / 360 or w["end_s"] != end / 360
                or w["source_ref"] != {"dataset_id": "mitbih_original", "version": "1.0.0", "record_id": rid}
                or w["eligible"] is not True or w["complete"] is not True
                or w["technical_quality"]["status"] != "pass" or w["technical_quality"]["flags"]
                or w["exclusion_flags"] or w["preparation_ref"] is not None
                or w["pure_label"] not in LABELS or w["target_class"] != LABELS[w["pure_label"]]
                or w["reference_purity"] != 1.0 or w["purpose"] != "benchmark_native"):
            raise ValueError("Ventana principal incompatible con el bundle histórico.")
        if w["window_id"] in lookup:
            raise ValueError("Identificador de ventana duplicado.")
        lookup[w["window_id"]] = w
    counts = Counter((w["duration_s"], w["split"], w["target_class"]) for w in main)
    expected = {(5, "train", 0): 8042, (5, "train", 1): 584,
                (5, "validation", 0): 2079, (5, "validation", 1): 303,
                (10, "train", 0): 3883, (10, "train", 1): 282,
                (10, "validation", 0): 1019, (10, "validation", 1): 135}
    if dict(counts) != expected:
        raise ValueError("Poblaciones nativas alteradas.")
    afib = []
    for duration in (5, 10):
        for split in ("train", "validation"):
            group_counts = Counter(w["group_id"] for w in main
                                   if w["duration_s"] == duration and w["split"] == split and w["target_class"] == 1)
            expected_groups = {"mitdb_subject_201_202", "mitdb_subject_210", "mitdb_subject_222"} if split == "train" else {"mitdb_subject_203", "mitdb_subject_217"}
            if set(group_counts) != expected_groups or any(n < 2 for n in group_counts.values()):
                raise ValueError("Gate AFIB fallido: detener sin alterar sujetos/calidad.")
            afib.append({"duration_s": duration, "split": split, "eligible_by_group": dict(sorted(group_counts.items())), "pass": True})
    if pairs != sorted(pairs, key=lambda p: (p["record_id"], p["end_sample"])):
        raise ValueError("Orden de pares comunes alterado.")
    seen = set()
    for p in pairs:
        key = p["record_id"], p["end_sample"]
        if key in seen or p["split"] != "validation" or p["record_id"] not in records["validation"]:
            raise ValueError("Pareja duplicada o ajena a validation.")
        seen.add(key)
        for duration in (5, 10):
            w = lookup.get(p[f"window_id_{duration}s"])
            if (w is None or w["record_id"] != p["record_id"] or w["group_id"] != p["group_id"]
                    or w["split"] != "validation" or w["duration_s"] != duration
                    or w["target_class"] != p["target_class"] or w["end_sample"] != p["end_sample"]
                    or w["start_sample"] != p[f"start_sample_{duration}s"]
                    or w["start_sample"] != p["end_sample"] - 360 * duration):
                raise ValueError("Referencias de parejas comunes incoherentes.")
        if p["end_sample"] % 3600 or p["decision_time_s"] != p["end_sample"] / 360:
            raise ValueError("Instante común fuera de la rejilla histórica.")
    by_class = Counter(str(p["target_class"]) for p in pairs)
    by_group = {g: {str(c): sum(p["group_id"] == g and p["target_class"] == c for p in pairs)
                    for c in (0, 1)} for g in sorted({p["group_id"] for p in pairs})}
    if (len(pairs) != 1154 or dict(by_class) != {"0": 1019, "1": 135} or len(by_group) != 8
            or by_group != manifest["coverage_summary"]["common_validation"]["by_group_class"]):
        raise ValueError("Población común histórica alterada.")
    selected = []
    grouped = {g: [p for p in pairs if p["group_id"] == g] for g in sorted(by_group)}
    index = 0
    while len(selected) < 100:
        for group in grouped.values():
            if index < len(group) and len(selected) < 100:
                selected.append(group[index]["window_id_10s"])
        index += 1
    if selected != config["cost_policy"]["pair_ids"]:
        raise ValueError("La muestra de latencia debe estar predeclarada e independiente de resultados.")
    return {"native": [{"duration_s": d, "split": s, "by_class": {str(c): counts[d, s, c] for c in (0, 1)},
                         "total": sum(counts[d, s, c] for c in (0, 1))}
                        for d in (5, 10) for s in ("train", "validation")],
            "afib_gate": afib, "common_validation": {"pairs": len(pairs), "by_class": dict(by_class),
                "by_group_class": by_group, "groups": len(by_group),
                "afib_dominant_group": "mitdb_subject_203", "afib_dominant_share_pct": 126 / 135 * 100}}


def fragment_for_window(window: dict, values: np.ndarray) -> dict:
    start, end = window["start_sample"], window["end_sample"]
    if values.ndim != 1 or len(values) != end - start or not np.isfinite(values).all():
        raise ValueError("Ventana elegible incompleta/no finita antes de G2.")
    indices = np.arange(start, end, dtype=np.int64)
    rid = window["record_id"]
    return {"contract_version": "ecg_signal_inference/1.0.0", "representation": "raw",
            "processing_ref": None, "identity": {"source_id": f"mitbih_original/1.0.0/{rid}", "record_id": rid},
            "signal_epoch_id": "epoch_0", "raw_ref": f"ml/data/processed/rhythm_v1/development_build_v1/signals/{rid}.npy",
            "channel": {"name": "MLII", "lead": "MLII", "unit": "mV", "calibration_ref": f"mitbih_original/1.0.0/{rid}/wfdb_dac"},
            "timebase": {"clock_id": window["clock_id"], "ticks_per_second": 360,
                         "timestamp_origin": "uniform_source_reconstructed", "uniform_period_ticks": 1,
                         "resolution_ticks": 1, "grid_origin_tick": 0},
            "nominal_sampling_rate_hz": 360, "provenance": {"dataset_id": "mitbih_original", "dataset_version": "1.0.0"},
            "continuity": {"policy_ref": "reference_uniform_v1", "status": "continuous", "events": []},
            "samples": {"values": values, "time_ticks": indices, "source_indices": indices}}


def prepared_features(fragment: dict, profile: dict, schema: dict) -> np.ndarray:
    from g2_features import extract_g2
    prepared = prepare_fragment(fragment, profile)
    if prepared.model_preprocessing_ref != PREPARATION_REF:
        raise ValueError("La preparación aplicada no corresponde a #104.")
    return extract_g2(prepared.signal["samples"]["values"], schema)


def environment_snapshot() -> dict:
    cpu_model = platform.processor()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        cpu_model = next((line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                          if line.startswith("model name")), cpu_model)
    libraries = {name: importlib.metadata.version(name) for name in ("numpy", "scikit-learn", "scipy", "joblib", "threadpoolctl", "wfdb")}
    pools = [{k: p[k] for k in ("user_api", "internal_api", "num_threads", "prefix", "version", "architecture") if k in p}
             for p in threadpool_info()]
    return {"python": platform.python_version(), "libraries": libraries, "machine": platform.machine(),
            "system": platform.system(), "cpu_model": cpu_model, "logical_cpus": os.cpu_count(),
            "thread_limit": 4, "rf_n_jobs": 4, "threadpools": pools}


def preflight(config_path: Path = DEFAULT_CONFIG, root: Path = ROOT) -> dict:
    """Comprueba y congela todos los gates/features sin crear un modelo ni fit."""
    from g2_features import load_schema, schema_ref
    root = Path(root).resolve()
    config_path = checked_path(root, Path(config_path).absolute().relative_to(root).as_posix())
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_config(config)
    paths = {k: checked_path(root, v) for k, v in config["output"].items()}
    for key, prefix in (("features_dir", "ml/data/processed/rhythm_v1/"), ("report_dir", "ml/reports/rhythm_v1/"),
                        ("models_dir", "ml/models/rhythm_v1/"), ("versioned_manifest", "ml/data/manifests/")):
        if not config["output"][key].startswith(prefix):
            raise ValueError("Salida fuera de la política local del repositorio.")
    if (paths["report_dir"] / "fit_ledger.json").exists():
        raise RuntimeError("Ledger existente: no repetir ajustes científicos.")
    for relative, expected in config["protected_sources"].items():
        if sha256_file(checked_path(root, relative)) != expected:
            raise ValueError(f"Fuente protegida modificada: {relative}")
    verify_ref(root, config["scope_closure_102"])
    verify_ref(root, {"path": config["rf_protocol_ref"]["source_path"], "sha256": config["rf_protocol_ref"]["source_sha256"]})
    for ref in config["selection_rule"]["source_refs"]:
        verify_ref(root, ref)
    verify_ref(root, config["implementation"])
    preparation_path = verify_ref(root, config["preparation_config_ref"])
    profile = load_profiles(preparation_path)["profiles"][config["preparation_config_ref"]["profile_key"]]
    if profile_ref(profile) != PREPARATION_REF:
        raise ValueError("Gate #104: referencia de preparación diferente.")
    schema_path = verify_ref(root, config["g2_config_ref"])
    schema = load_schema(schema_path)
    if schema_ref(schema) != config["g2_ref"]:
        raise ValueError("G2 no corresponde al freeze predeclarado.")
    phase_a = config["phase_a_ref"]
    manifest_path = verify_ref(root, {"path": phase_a["manifest_path"], "sha256": phase_a["manifest_sha256"]})
    construction_path = verify_ref(root, {"path": phase_a["construction_path"], "sha256": phase_a["construction_sha256"]})
    manifest = json.loads(manifest_path.read_text())
    construction = json.loads(construction_path.read_text())
    content = {k: v for k, v in manifest.items() if k != "scientific_identity_sha256"}
    historical_json = json.dumps(content, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if (hashlib.sha256(historical_json.encode()).hexdigest() != PHASE_A_ID
            or manifest["scientific_identity_sha256"] != PHASE_A_ID or manifest["phase"] != "A"
            or manifest["policy"]["preparation_ref"] is not None or construction["preparation_ref"] is not None
            or manifest["policy"]["main_dataset_labels"] != LABELS or manifest["safeguards"]["test_records_opened"]):
        raise ValueError("Fase A histórica modificada.")
    bundle = checked_path(root, phase_a["bundle_path"])
    if paths["features_dir"] == bundle or paths["features_dir"].is_relative_to(bundle):
        raise ValueError("Fase B no puede escribir en el bundle histórico.")
    allowed_artifacts = set(manifest["artifacts"]) | {"build_manifest.json"}
    for relative in allowed_artifacts:
        checked_path(bundle, relative)
    opened = install_data_guard(root, bundle, allowed_artifacts, paths["features_dir"])
    if (bundle / "build_manifest.json").read_bytes() != manifest_path.read_bytes():
        raise ValueError("Los manifiestos versionado/local no coinciden.")
    for relative, expected in manifest["artifacts"].items():
        if sha256_file(checked_path(bundle, relative)) != expected:
            raise ValueError(f"Artefacto A alterado: {relative}")
    common_path = verify_ref(root, config["common_validation_ref"])
    if common_path != bundle / "common_validation.jsonl":
        raise ValueError("Población común fuera del bundle A.")
    assignment = json.loads(checked_path(root, "ml/data/splits/mitbih_original/rhythm_protocol_v1.json").read_text())
    main, pairs = read_jsonl(bundle / "main_index.jsonl"), read_jsonl(common_path)
    population = validate_population(main, pairs, manifest, assignment, config)
    lookup = {w["window_id"]: w for w in main}
    signals = {}
    for record in manifest["records"]:
        rid = record["record_id"]
        relative = f"signals/{rid}.npy"
        if relative not in manifest["artifacts"]:
            raise ValueError("Array sin identidad en Fase A.")
        values = np.load(checked_path(bundle, relative), mmap_mode="r", allow_pickle=False)
        if (values.shape != (record["samples_per_channel"],) or values.dtype.str != "<f8"
                or record["fs_hz"] != 360 or record["channel"]["name"] != "MLII"
                or record["channel"]["units"] != "mV"):
            raise ValueError("Array físico distinto de la metadata autorizada.")
        signals[rid] = values
    for directory in (paths["features_dir"], paths["report_dir"], paths["models_dir"]):
        directory.mkdir(parents=True, exist_ok=True)
    matrices, feature_refs = {}, {}
    with threadpool_limits(limits=4):
        env = environment_snapshot()
        for duration in (5, 10):
            train = [w for w in main if w["duration_s"] == duration and w["split"] == "train"]
            validation = [lookup[p[f"window_id_{duration}s"]] for p in pairs]
            matrices[str(duration)] = {}
            for name, windows in (("train", train), ("common_validation", validation)):
                features = np.asarray([prepared_features(fragment_for_window(w, signals[w["record_id"]][w["start_sample"]:w["end_sample"]]), profile, schema)
                                       for w in windows], dtype=np.float64)
                labels = np.asarray([w["target_class"] for w in windows], dtype=np.int64)
                if features.shape != (len(windows), 6) or not np.isfinite(features).all():
                    raise ValueError("Extracción G2 inválida: detener antes de cualquier fit.")
                matrices[str(duration)][name] = {"X": features, "y": labels, "windows": windows}
                for suffix, array in (("X", features), ("y", labels)):
                    path = paths["features_dir"] / f"{duration}s_{name}_{suffix}.npy"
                    np.save(path, array, allow_pickle=False)
                    feature_refs[path.relative_to(root).as_posix()] = sha256_file(path)
    refs_path = paths["features_dir"] / "window_references.json"
    write_json(refs_path, {d: {s: [w["window_id"] for w in population_rows["windows"]]
                             for s, population_rows in populations.items()} for d, populations in matrices.items()})
    feature_refs[refs_path.relative_to(root).as_posix()] = sha256_file(refs_path)
    stable = {"experiment_id": config["experiment_id"], "config_hash": config["config_hash"],
              "config_file_sha256": sha256_file(config_path), "implementation": config["implementation"],
              "phase_a_scientific_identity": PHASE_A_ID, "scope_closure_102": config["scope_closure_102"],
              "model_preprocessing_ref_104": PREPARATION_REF, "g2_ref": config["g2_ref"],
              "rf_protocol_ref": config["rf_protocol_ref"], "common_validation_ref": config["common_validation_ref"],
              "selection_rule": config["selection_rule"], "cost_policy": config["cost_policy"],
              "environment": env, "population": population, "feature_artifacts": feature_refs}
    freeze_path = paths["report_dir"] / "frozen_preflight.json"
    if freeze_path.exists():
        frozen = json.loads(freeze_path.read_text())
        if frozen["stable_identity_sha256"] != digest_json(stable) or frozen["stable"] != stable:
            raise ValueError("El preflight difiere del freeze anterior: no entrenar.")
    else:
        frozen = {"frozen_before_first_fit_utc": datetime.now(timezone.utc).isoformat(),
                  "stable_identity_sha256": digest_json(stable), "stable": stable}
        write_json(freeze_path, frozen)
    return {"config": config, "paths": paths, "config_path": config_path, "root": root,
            "manifest": manifest, "pairs": pairs, "lookup": lookup, "profile": profile,
            "schema": schema, "signals": signals, "matrices": matrices,
            "freeze": frozen, "feature_refs": feature_refs, "opened": opened}


def calculate_metrics(expected, predicted, pairs: list[dict]) -> dict:
    expected, predicted = np.asarray(expected), np.asarray(predicted)
    if (expected.shape != predicted.shape or expected.shape != (len(pairs),)
            or set(np.unique(expected)) != {0, 1} or not set(np.unique(predicted)) <= {0, 1}):
        raise ValueError("Predicciones incompatibles con los pares comunes.")
    precision, recall, f1, support = precision_recall_fscore_support(expected, predicted, labels=[0, 1], zero_division=0)
    matrix = confusion_matrix(expected, predicted, labels=[0, 1])
    normalized = np.divide(matrix, matrix.sum(axis=1, keepdims=True),
                           out=np.zeros((2, 2), dtype=np.float64),
                           where=matrix.sum(axis=1, keepdims=True) != 0)
    groups = {}
    for group in sorted({p["group_id"] for p in pairs}):
        mask = np.asarray([p["group_id"] == group for p in pairs])
        group_matrix = confusion_matrix(expected[mask], predicted[mask], labels=[0, 1])
        group_support = group_matrix.sum(axis=1)
        sensitivity = float(group_matrix[1, 1] / group_support[1]) if group_support[1] else None
        specificity = float(group_matrix[0, 0] / group_support[0]) if group_support[0] else None
        groups[group] = {"pairs": int(mask.sum()), "by_class": {str(c): int(group_support[c]) for c in (0, 1)},
                         "confusion_matrix": group_matrix.tolist(), "recall_AFIB": sensitivity,
                         "sensitivity_AFIB": sensitivity, "recall_N": specificity, "specificity_N": specificity,
                         "balanced_accuracy": (sensitivity + specificity) / 2 if all(group_support) else None}
    return {"positive_class": 1, "class_order": [0, 1], "pairs": len(pairs),
            "macro_f1": float(f1_score(expected, predicted, labels=[0, 1], average="macro", zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(expected, predicted)),
            "precision_N": float(precision[0]), "recall_N": float(recall[0]), "f1_N": float(f1[0]),
            "precision_AFIB": float(precision[1]), "recall_AFIB": float(recall[1]), "sensitivity_AFIB": float(recall[1]),
            "f1_AFIB": float(f1[1]), "specificity_N": float(recall[0]),
            "support": {str(c): int(support[c]) for c in (0, 1)}, "confusion_matrix": matrix.tolist(),
            "confusion_matrix_normalized_true": normalized.tolist(), "by_group": groups}


def select_duration(results: list[dict], rule: dict) -> dict:
    """Tolerancia absoluta en F1 y BA; costes menores e ID ascendente después."""
    if (len(results) != 2 or {(r["candidate_id"], r["duration_s"]) for r in results}
            != {("rf_g2_5s", 5), ("rf_g2_10s", 10)}):
        raise ValueError("La selección requiere los dos candidatos autorizados.")
    if any(not np.isfinite(r[container][metric]) for r in results
           for container, metrics in (("metrics", ("macro_f1", "balanced_accuracy")),
                                      ("costs", ("median_full_latency", "serialized_model_size"))) for metric in metrics):
        raise ValueError("La selección requiere métricas y costes finitos.")
    retained, steps = list(results), []
    for metric, tolerance in (("macro_f1", rule["macro_f1_tolerance"]), ("balanced_accuracy", rule["balanced_accuracy_tolerance"])):
        maximum = max(r["metrics"][metric] for r in retained)
        retained = [r for r in retained if r["metrics"][metric] >= maximum - tolerance]
        steps.append({"criterion": metric, "maximum": maximum, "tolerance": tolerance,
                      "minimum_retained": maximum - tolerance,
                      "retained_candidates": [r["candidate_id"] for r in retained], "decisive": len(retained) == 1})
        if len(retained) == 1:
            winner = retained[0]
            return {"candidate_id": winner["candidate_id"], "duration_s": winner["duration_s"], "criterion": metric, "steps": steps}
    for metric in ("median_full_latency", "serialized_model_size"):
        minimum = min(r["costs"][metric] for r in retained)
        retained = [r for r in retained if r["costs"][metric] == minimum]
        steps.append({"criterion": metric, "minimum": minimum,
                      "retained_candidates": [r["candidate_id"] for r in retained], "decisive": len(retained) == 1})
        if len(retained) == 1:
            winner = retained[0]
            return {"candidate_id": winner["candidate_id"], "duration_s": winner["duration_s"], "criterion": metric, "steps": steps}
    winner = min(retained, key=lambda r: r["candidate_id"])
    steps.append({"criterion": "candidate_id", "decisive": True})
    return {"candidate_id": winner["candidate_id"], "duration_s": winner["duration_s"], "criterion": "candidate_id", "steps": steps}


@contextmanager
def fit_wall_guard(maximum_seconds: int):
    """Deadline de fit predeclarado en Linux, sin cambiar el experimento."""
    if type(maximum_seconds) is not int or maximum_seconds <= 0:
        raise ValueError("Límite temporal de fit inválido.")
    previous_handler = signal.getsignal(signal.SIGALRM)
    def expired(signum, frame):
        raise TimeoutError("Fit excedió el límite predeclarado de tiempo.")
    signal.signal(signal.SIGALRM, expired)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, maximum_seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, *previous_timer)
        signal.signal(signal.SIGALRM, previous_handler)


class FitLedger:
    """Reserva exclusiva en disco y marca el intento antes de invocar fit."""

    def __init__(self, path: Path, freeze_id: str):
        self.path = path
        self.data = {"freeze_identity_sha256": freeze_id, "maximum_fits": 2, "fit_attempts_started": 0,
                     "scientific_fits_completed": 0, "attempts": [], "status": "reserved"}
        try:
            with path.open("x", encoding="utf-8") as stream:
                stream.write(canonical_json(self.data) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError as error:
            raise RuntimeError("Ledger existente: no repetir los dos ajustes.") from error

    def fit(self, model, candidate: dict, features, labels, maximum_seconds=7200):
        index = self.data["fit_attempts_started"]
        if index >= 2 or candidate != CONFIGURATIONS[index]:
            raise RuntimeError("Tercer ajuste o configuración no autorizada.")
        attempt = {**candidate, "status": "fit_started", "started_utc": datetime.now(timezone.utc).isoformat()}
        self.data["attempts"].append(attempt)
        self.data["fit_attempts_started"] += 1
        self.data["status"] = "running"
        write_json(self.path, self.data)
        started = time.perf_counter()
        try:
            with fit_wall_guard(maximum_seconds):
                model.fit(features, labels)
        except Exception as error:
            attempt["status"] = "technical_failure"
            attempt["exception_type"] = type(error).__name__
            attempt["training_wall_seconds"] = time.perf_counter() - started
            self.data["status"] = "failed_no_automatic_retry"
            write_json(self.path, self.data)
            raise
        attempt["status"] = "scientific_fit_completed"
        attempt["training_wall_seconds"] = time.perf_counter() - started
        attempt["completed_utc"] = datetime.now(timezone.utc).isoformat()
        self.data["scientific_fits_completed"] += 1
        write_json(self.path, self.data)
        return model


def measure_cost(model, duration: int, state: dict, model_path: Path) -> tuple[dict, list[dict]]:
    config, root = state["config"], state["root"]
    pair_lookup = {p["window_id_10s"]: p for p in state["pairs"]}
    selected = [pair_lookup[key] for key in config["cost_policy"]["pair_ids"]]
    fragments = []
    for p in selected:
        w = state["lookup"][p[f"window_id_{duration}s"]]
        # Materializar fuera del reloj: E/S del mmap no forma parte de inferencia.
        values = np.array(state["signals"][w["record_id"]][w["start_sample"]:w["end_sample"]], dtype=np.float64, copy=True)
        fragments.append(fragment_for_window(w, values))
    def infer(fragment):
        features = prepared_features(fragment, state["profile"], state["schema"])
        return model.predict(features.reshape(1, 6))
    for fragment in fragments[:config["cost_policy"]["warmups"]]:
        infer(fragment)
    rows = []
    for p, fragment in zip(selected, fragments):
        start = time.perf_counter()
        infer(fragment)
        latency = (time.perf_counter() - start) * 1000
        rows.append({"candidate_id": f"rf_g2_{duration}s", "duration_s": duration,
                     "pair_window_id_10s": p["window_id_10s"], "record_id": p["record_id"],
                     "group_id": p["group_id"], "latency_ms": latency})
    overhead_paths = [config["g2_config_ref"]["path"], config["preparation_config_ref"]["path"],
                      state["schema"]["implementation"]["path"], state["profile"]["implementation"]["path"]]
    overhead = {p: checked_path(root, p).stat().st_size for p in overhead_paths}
    model_bytes = model_path.stat().st_size
    costs = {"median_full_latency": float(np.median([r["latency_ms"] for r in rows])),
             "p95_full_latency": float(np.quantile([r["latency_ms"] for r in rows], 0.95, method="linear")),
             "latency_unit": "ms", "measurement_pairs": len(rows), "batch_size": 1,
             "warmups": 10, "repetitions_per_window": 1, "pair_ids_sha256": config["cost_policy"]["pair_ids_sha256"],
             "model_only_size": model_bytes, "deployment_common_bytes": overhead,
             "serialized_model_size": model_bytes + sum(overhead.values()), "serialized_size_unit": "bytes"}
    return costs, rows


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def execute(state: dict, estimator_factory=RandomForestClassifier) -> dict:
    """Único camino científico: exactamente los dos fits, sin ajuste adicional."""
    config, paths, root = state["config"], state["paths"], state["root"]
    # Ninguna fuente puede cambiar entre extracción/freeze y el primer fit.
    if sha256_file(state["config_path"]) != state["freeze"]["stable"]["config_file_sha256"]:
        raise ValueError("Configuración cambió desde el preflight.")
    for relative, expected in {**config["protected_sources"], **state["feature_refs"]}.items():
        if sha256_file(checked_path(root, relative)) != expected:
            raise ValueError("Referencia/feature modificada antes de fit.")
    verify_ref(root, config["implementation"])
    verify_ref(root, config["g2_config_ref"])
    verify_ref(root, state["schema"]["implementation"])
    verify_ref(root, state["profile"]["implementation"])
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > config["resource_guards"]["maximum_RSS_bytes"]:
        raise RuntimeError("Límite de memoria superado antes de fit.")
    ledger = FitLedger(paths["report_dir"] / "fit_ledger.json", state["freeze"]["stable_identity_sha256"])
    results, latency_rows, prediction_rows, artifacts = [], [], [], dict(state["feature_refs"])
    common_y = state["matrices"]["5"]["common_validation"]["y"]
    if not np.array_equal(common_y, state["matrices"]["10"]["common_validation"]["y"]):
        raise ValueError("Etiquetas comunes diferentes entre duraciones.")
    with threadpool_limits(limits=4):
        for candidate in config["rf_protocol_ref"]["configurations"]:
            duration = candidate["duration_s"]
            matrices = state["matrices"][str(duration)]
            model = estimator_factory(**config["rf_protocol_ref"]["parameters"])
            ledger.fit(model, candidate, matrices["train"]["X"], matrices["train"]["y"],
                       config["resource_guards"]["maximum_fit_wall_seconds"])
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > config["resource_guards"]["maximum_RSS_bytes"]:
                raise RuntimeError("Límite predeclarado de memoria superado.")
            model_path = paths["models_dir"] / f"{candidate['candidate_id']}.joblib"
            joblib.dump(model, model_path, compress=0, protocol=5)
            serialized_hash = sha256_file(model_path)
            predicted = model.predict(matrices["common_validation"]["X"])
            reloaded = joblib.load(model_path)
            if (sha256_file(model_path) != serialized_hash
                    or not np.array_equal(predicted, reloaded.predict(matrices["common_validation"]["X"]))):
                raise ValueError("El modelo recargado no reproduce las predicciones comunes.")
            metrics = calculate_metrics(common_y, predicted, state["pairs"])
            costs, measurements = measure_cost(model, duration, state, model_path)
            latency_rows.extend(measurements)
            for pair, prediction in zip(state["pairs"], predicted):
                prediction_rows.append({"candidate_id": candidate["candidate_id"], "duration_s": duration,
                    "record_id": pair["record_id"], "group_id": pair["group_id"], "end_sample": pair["end_sample"],
                    "window_id": pair[f"window_id_{duration}s"], "pair_window_id_10s": pair["window_id_10s"],
                    "target_class": pair["target_class"], "predicted_class": int(prediction)})
            path_ref = model_path.relative_to(root).as_posix()
            artifacts[path_ref] = sha256_file(model_path)
            weights = {str(c): len(matrices["train"]["y"]) / (2 * int(np.sum(matrices["train"]["y"] == c))) for c in (0, 1)}
            result = {**candidate, "metrics": metrics, "costs": costs, "model_ref": {"path": path_ref, "sha256": artifacts[path_ref]},
                      "class_weight_from_native_train": weights, "rf_parameters": config["rf_protocol_ref"]["parameters"],
                      "training_wall_seconds": ledger.data["attempts"][-1]["training_wall_seconds"],
                      "model_reload_predictions_equal": True}
            results.append(result)
            result_path = paths["report_dir"] / f"{candidate['candidate_id']}_result.json"
            write_json(result_path, result)
            artifacts[result_path.relative_to(root).as_posix()] = sha256_file(result_path)
    for name, rows in (("full_selected_latencies.csv", latency_rows), ("common_predictions.csv", prediction_rows)):
        path = paths["report_dir"] / name
        write_csv(path, rows)
        artifacts[path.relative_to(root).as_posix()] = sha256_file(path)
    ledger.data["status"] = "complete"
    write_json(ledger.path, ledger.data)
    for name in ("fit_ledger.json", "frozen_preflight.json"):
        path = paths["report_dir"] / name
        artifacts[path.relative_to(root).as_posix()] = sha256_file(path)
    report = {"experiment_id": config["experiment_id"], "version": config["version"], "phase": "B",
              "phase_b_protocol_identity_sha256": config["config_hash"],
              "config_ref": {"path": state["config_path"].relative_to(root).as_posix(), "sha256": sha256_file(state["config_path"]), "config_hash": config["config_hash"]},
              "phase_a_scientific_identity": PHASE_A_ID, "scope_closure_102": config["scope_closure_102"],
              "model_preprocessing_ref_104": PREPARATION_REF, "g2_ref": config["g2_ref"],
              "rf_protocol_ref": config["rf_protocol_ref"], "common_validation_ref": config["common_validation_ref"],
              "freeze_ref": {"path": (paths["report_dir"] / "frozen_preflight.json").relative_to(root).as_posix(),
                             "stable_identity_sha256": state["freeze"]["stable_identity_sha256"]},
              "environment": state["freeze"]["stable"]["environment"], "population": state["freeze"]["stable"]["population"],
              "durations": {str(r["duration_s"]): r for r in results}, "selection_rule": config["selection_rule"],
              "selection": select_duration(results, config["selection_rule"]), "cost_policy": config["cost_policy"],
              "budget": {"maximum_duration_fits": 2, "fit_attempts_started": ledger.data["fit_attempts_started"],
                         "duration_fits_consumed": ledger.data["scientific_fits_completed"]},
              "safeguards": {"raw_files_opened": [], "test_records_opened": [], "test_features_constructed": False,
                             "test_inferred": False, "split_regenerated": False, "mapping_changed": False,
                             "rf_30s": False, "overlap_L_over_2": False,
                             "derived_files_opened": sorted(set(state["opened"]))},
              "artifacts": artifacts}
    report["scientific_identity_sha256"] = digest_json(report)
    write_json(paths["report_dir"] / "comparison_result.json", report)
    write_json(paths["versioned_manifest"], report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    state = preflight(args.config)
    print("Gates #102/#104/AFIB y G2 verificados; freeze", state["freeze"]["stable_identity_sha256"])
    print("Regla predeclarada:", canonical_json(state["config"]["selection_rule"]))
    if args.preflight_only:
        print("Preflight persistido antes de fit; RF duración = 0/2.")
        return 0
    report = execute(state)
    print("RF duración = 2/2. Selección:", canonical_json(report["selection"]))
    print("Identidad Fase B:", report["scientific_identity_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
