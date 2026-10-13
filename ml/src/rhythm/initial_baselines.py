"""#109: Dummy una sola vez y reutilización verificable del RF de #103.

La CLI es de solo lectura por defecto. --execute-once es la única puerta de
ajuste científico: conserva preflight y ledger antes de un único Dummy. No
contiene ajustes RF, selección de duración ni acceso al test científico.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from threadpoolctl import threadpool_limits

from compare_duration import (PHASE_A_ID, PREPARATION_REF, RF_PARAMETERS,
                              calculate_metrics, checked_path, digest_json,
                              fit_wall_guard, fragment_for_window,
                              prepared_features, read_jsonl, sha256_file,
                              validate_config as validate_duration_config,
                              validate_population, write_csv, write_json)
from g2_features import FEATURE_ORDER, load_schema, schema_ref
from signal_preparation import load_profiles, profile_ref

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = "ml/configs/rhythm_v1/referencias_iniciales_v1.json"
DEFAULT_CONFIG = ROOT / CONFIG_PATH
SOURCE_PATH = "ml/src/rhythm/initial_baselines.py"
SPLIT_PATH = "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
SPLIT_SHA = "28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c"
FREEZE_SHA = "34e755452f3fa44141ce20ce93efd27a2841b7c9ba952fc6627618b6ce5230f0"
A_MANIFEST = "ml/data/manifests/rhythm_development_build_v1.json"
B_MANIFEST = "ml/data/manifests/rhythm_duration_comparison_v1.json"
A_BUNDLE = "ml/data/processed/rhythm_v1/development_build_v1"
B_FEATURES = "ml/data/processed/rhythm_v1/phase_b_duration_v1"
B_REPORTS = "ml/reports/rhythm_v1/issue103_duration_v1"
EXPERIMENT_ID = "rhythm_initial_baselines_v1"
PHASE_B_ID = "1097d9b28678e3cd49086886adacb38873fce1b26427ae661ec10d3df17ebf65"
EXPECTED_PARAMETERS = {"strategy": "most_frequent", "random_state": 42}
VERSION_NAMES = ("numpy", "pandas", "scipy", "scikit-learn", "joblib", "threadpoolctl", "wfdb")
SOURCE_REFS = ("docs/ml/issue_95_candidatos_entorno_ritmos.md", "docs/ml/issue_105_metodos_publicados_comparacion_propia.md",
               "docs/ml/issue_104_preparacion_perfiles_ecg.md", "docs/ml/issue_103_dataset_desarrollo_ritmos.md",
               SOURCE_PATH, "ml/configs/rhythm_v1/comparacion_duracion_v1.json", "ml/configs/rhythm_v1/g2_features_v1.json",
               "ml/configs/rhythm_v1/preparacion_perfiles_v1.json", "ml/src/rhythm/compare_duration.py",
               "ml/src/rhythm/g2_features.py", "ml/src/rhythm/signal_preparation.py", A_MANIFEST, B_MANIFEST, SPLIT_PATH)
DEVELOPMENT_RECORDS = frozenset("100 103 106 108 109 112 113 115 116 117 118 119 121 122 123 124 200 201 202 203 205 207 208 209 210 212 214 215 217 220 222 223 228 230 233 234".split())
A_ARTIFACT_NAMES = {f"{A_BUNDLE}/signals/{rid}.npy" for rid in DEVELOPMENT_RECORDS} | {
    f"{A_BUNDLE}/{name}" for name in ("common_validation.jsonl", "coverage.json", "coverage_by_group.csv", "intervals.jsonl", "main_index.jsonl", "windows.jsonl")}
B_ARTIFACT_NAMES = {f"{B_FEATURES}/{d}s_{s}_{k}.npy" for d in (5, 10) for s in ("train", "common_validation") for k in ("X", "y")} | {
    f"{B_FEATURES}/window_references.json", "ml/models/rhythm_v1/issue103_duration_v1/rf_g2_5s.joblib", "ml/models/rhythm_v1/issue103_duration_v1/rf_g2_10s.joblib"} | {
    f"{B_REPORTS}/{name}" for name in ("common_predictions.csv", "fit_ledger.json", "frozen_preflight.json", "full_selected_latencies.csv", "rf_g2_10s_result.json", "rf_g2_5s_result.json")}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_ref(root: Path, relative: str) -> dict:
    path = checked_path(root, relative)
    return {"path": relative, "sha256": sha256_file(path)}


def environment() -> dict:
    cpu = next((row.split(":", 1)[1].strip() for row in Path("/proc/cpuinfo").read_text().splitlines()
                if row.startswith("model name")), platform.processor())
    memory = {row.split(":")[0]: int(row.split()[1]) * 1024
              for row in Path("/proc/meminfo").read_text().splitlines()
              if row.startswith(("MemTotal:", "MemAvailable:"))}
    return {"python": platform.python_version(), "libraries": {key: importlib.metadata.version(key) for key in VERSION_NAMES},
            "cpu_model": cpu, "logical_cpus": os.cpu_count(), "RAM_bytes": memory,
            "machine": platform.machine(), "system": platform.system(), "thread_limit": 4}


def create_config(root: Path = ROOT, base_commit: str = "") -> dict:
    """Construye configuración, sin escribir ni ajustar. Hereda #95/#103/#104.

    El llamador la revisa/persiste antes de --execute-once. No se generan
    configuraciones automáticamente al ejecutar la CLI.
    """
    root = Path(root).resolve()
    a, b = load_json(checked_path(root, A_MANIFEST)), load_json(checked_path(root, B_MANIFEST))
    prior = load_json(checked_path(root, "ml/configs/rhythm_v1/comparacion_duracion_v1.json"))
    sources = SOURCE_REFS
    decision_source = checked_path(root, sources[0]).read_text()
    if 'DummyClassifier(strategy="most_frequent")' not in decision_source or "Dummy una sola vez" not in decision_source:
        raise ValueError("BLOCKED_MISSING_FROZEN_RECIPE: no se encuentra el Dummy fijado en #95.")
    config = {"schema_version": "1.0.0", "experiment_id": EXPERIMENT_ID, "issue": 109,
              "base_develop_commit": base_commit, "analysis_splits": ["train", "validation"],
              "label_mapping": {"(N": 0, "(AFIB": 1}, "positive_class": 1,
              "duration_s": 10, "samples_per_window": 3600, "stride_s": 10, "grid_origin_sample": 0,
              "purity": 1.0, "feature_order": list(FEATURE_ORDER), "feature_dtype": "float64",
              "feature_scaling": None, "window_normalization": None, "rr_qrs_used": False,
              "model_preprocessing_ref": PREPARATION_REF, "g2_ref": b["g2_ref"],
              "dummy_parameters": EXPECTED_PARAMETERS.copy(),
              "random_state_role": "inherited_seed42_most_frequent_is_deterministic_seed_not_used_for_prediction",
              "dummy_recipe_authority": "issue95_sections3_9.2_11_plus_issue104_identity_and_issue103_selected10s",
              "scientific_budget_category": "screening", "maximum_dummy_fits": 1, "new_rf_fits": 0,
              "phase_a_scientific_identity": PHASE_A_ID, "phase_b_scientific_identity": b["scientific_identity_sha256"],
              "historical_preflight_identity": FREEZE_SHA,
              "source_refs": {p: file_ref(root, p)["sha256"] for p in sources},
              "phase_a_artifacts": {f"{A_BUNDLE}/{p}": sha for p, sha in a["artifacts"].items()},
              "phase_b_artifacts": b["artifacts"].copy(),
              "population": b["population"], "cost_policy": prior["cost_policy"],
              "expected_environment": {"python": b["environment"]["python"], "libraries": b["environment"]["libraries"]},
              "required_metrics": ["macro_f1", "balanced_accuracy", "precision_N", "recall_N", "f1_N",
                                   "precision_AFIB", "recall_AFIB", "f1_AFIB", "support", "confusion_matrix", "by_group"],
              "resource_guards": prior["resource_guards"],
              "output": {"reports_dir": "ml/reports/rhythm_v1/issue109_initial_baselines_v1",
                         "models_dir": "ml/models/rhythm_v1/issue109_initial_baselines_v1",
                         "manifest": "ml/data/manifests/rhythm_initial_baselines_v1.json"}}
    config["config_hash"] = digest_json(config)
    return config


def validate_config(config: dict) -> None:
    if config.get("config_hash") != digest_json({k: v for k, v in config.items() if k != "config_hash"}):
        raise ValueError("Configuración no coincide con el freeze canónico.")
    required = {"schema_version": "1.0.0", "experiment_id": EXPERIMENT_ID, "issue": 109,
                "analysis_splits": ["train", "validation"], "label_mapping": {"(N": 0, "(AFIB": 1},
                "positive_class": 1, "duration_s": 10, "samples_per_window": 3600,
                "stride_s": 10, "grid_origin_sample": 0, "purity": 1.0,
                "feature_order": list(FEATURE_ORDER), "feature_dtype": "float64",
                "feature_scaling": None, "window_normalization": None, "rr_qrs_used": False,
                "dummy_parameters": EXPECTED_PARAMETERS, "maximum_dummy_fits": 1, "new_rf_fits": 0,
                "scientific_budget_category": "screening", "model_preprocessing_ref": PREPARATION_REF,
                "phase_a_scientific_identity": PHASE_A_ID, "phase_b_scientific_identity": PHASE_B_ID,
                "historical_preflight_identity": FREEZE_SHA}
    if any(config.get(k) != v for k, v in required.items()):
        raise ValueError("Receta distinta de la decisión heredada y presupuesto #109.")
    if (set(config["source_refs"]) != set(SOURCE_REFS) or config["source_refs"].get(SPLIT_PATH) != SPLIT_SHA
            or set(config["phase_a_artifacts"]) != A_ARTIFACT_NAMES or set(config["phase_b_artifacts"]) != B_ARTIFACT_NAMES):
        raise ValueError("Identidad histórica/split incorrectos.")
    cost = config["cost_policy"]
    if (cost.get("batch_size") != 1 or cost.get("warmups") != 10 or cost.get("measurement_pairs") != 100
            or cost.get("repetitions_per_window") != 1 or cost.get("CPU_thread_limit") != 4
            or cost.get("p95_method") != "linear" or cost.get("clock") != "perf_counter"
            or len(set(cost.get("pair_ids", []))) != 100
            or cost.get("pair_ids_sha256") != digest_json(cost["pair_ids"])):
        raise ValueError("Política de coste distinta de #103.")
    expected_output = {"reports_dir": "ml/reports/rhythm_v1/issue109_initial_baselines_v1",
                       "models_dir": "ml/models/rhythm_v1/issue109_initial_baselines_v1",
                       "manifest": "ml/data/manifests/rhythm_initial_baselines_v1.json"}
    if config["output"] != expected_output:
        raise ValueError("Salidas distintas: no se permite otra ejecución silenciosa.")


def make_data_guard(root: Path, allowed_reads: set[str], output_manifest: str):
    """Guarda exacta de aperturas de ml/data, usable con fixtures sin instalar.

    Nunca autoriza un directorio de señales entero. Las referencias se validan
    contra manifest y pertenencia antes de instalarla. No permite symlinks.
    """
    root = Path(root).resolve()
    data = root / "ml/data"
    allowed = {checked_path(root, p) for p in allowed_reads}
    manifest = checked_path(root, output_manifest)
    opened = []

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, Path)):
            return
        raw = os.fsdecode(args[0])
        path, resolved = Path(raw).absolute(), Path(raw).resolve()
        if not path.is_relative_to(data) and not resolved.is_relative_to(data):
            return
        forbidden = (root / "ml/data/raw", root / "ml/data/real")
        if any(path.is_relative_to(p) or resolved.is_relative_to(p) for p in forbidden):
            raise PermissionError("RAW y propios denegados incondicionalmente.")
        if path != resolved:
            raise PermissionError("E/S de datos con symlinks/traversal denegada.")
        mode, flags = args[1:3]
        write = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)) or bool(mode and any(c in mode for c in "wax+"))
        if resolved in (manifest, manifest.with_name(manifest.name + ".tmp")):
            return
        if write or resolved not in allowed:
            raise PermissionError("Test, RAW, propios y derivados no autorizados: apertura denegada.")
        opened.append(resolved.relative_to(root).as_posix())
    return guard, opened


def verify_hashes(root: Path, references: dict) -> None:
    for relative, expected in references.items():
        if sha256_file(checked_path(root, relative)) != expected:
            raise ValueError(f"Referencia modificada: {relative}")


def verify_ledger(data: dict) -> None:
    if (data.get("maximum_fits") != 2 or data.get("fit_attempts_started") != 2
            or data.get("scientific_fits_completed") != 2 or data.get("status") != "complete"
            or data.get("freeze_identity_sha256") != FREEZE_SHA
            or [r.get("candidate_id") for r in data.get("attempts", [])] != ["rf_g2_5s", "rf_g2_10s"]
            or any(r.get("status") != "scientific_fit_completed" for r in data["attempts"])):
        raise ValueError("Ledger #103 incompatible, intentos científicos no demostrados.")


def verify_historical_recipe(config: dict, phase_b: dict, prior_config: dict, schema: dict) -> None:
    """Pinea ciencia a evidencia histórica, no a hashes nuevos autorreferidos.

    #95 añadió la adenda #105 de presupuesto sin cambiar Dummy/RF/receta. Su
    hash documental actual se conserva como procedencia, no se exige el viejo.
    Las otras fuentes científicas deben conservar su identidad original.
    """
    expected_environment = {"python": phase_b["environment"]["python"], "libraries": phase_b["environment"]["libraries"]}
    if config["expected_environment"] != expected_environment or config["g2_ref"] != phase_b["g2_ref"]:
        raise ValueError("Entorno o G2 no coinciden exactamente con el RF histórico.")
    references = [phase_b["config_ref"], prior_config["g2_config_ref"], prior_config["preparation_config_ref"],
                  prior_config["implementation"], schema["implementation"]]
    pinned = {ref["path"]: ref["sha256"] for ref in references}
    pinned.update({path: digest for path, digest in prior_config["protected_sources"].items()
                   if path in config["source_refs"] and path != "docs/ml/issue_95_candidatos_entorno_ritmos.md"})
    if any(config["source_refs"].get(path) != digest for path, digest in pinned.items()):
        raise ValueError("Fuente científica distinta de su identidad histórica #103/#104.")


def metrics_from_rows(rows: list[dict], pairs: list[dict], labels: np.ndarray) -> dict:
    if (len(rows) != len(pairs) or any(row["window_id"] != pair["window_id_10s"]
            or row["group_id"] != pair["group_id"] or int(row["target_class"]) != int(label)
            for row, pair, label in zip(rows, pairs, labels))):
        raise ValueError("Población/orden de predicciones persistidas distinto.")
    return calculate_metrics(labels, np.asarray([int(r["predicted_class"]) for r in rows]), pairs)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def config_reference_path(root: Path, config_path: Path) -> Path:
    """Restringe --config antes de abrir: nunca puede apuntar a ECG/test."""
    root, path = Path(root).resolve(), Path(config_path)
    candidate = path if path.is_absolute() else root / path
    if candidate != root / CONFIG_PATH:
        raise ValueError("Solo se admite la configuración #109 en su ruta exacta, antes de cualquier apertura.")
    return checked_path(root, CONFIG_PATH)


def verify_inputs(root: Path = ROOT, config_path: Path = DEFAULT_CONFIG, install_guard: bool = True) -> dict:
    """Solo lectura: hashes, poblaciones, RF/CSV históricos y versiones.

    Ningún fit ni predict RF. La carga joblib inspecciona únicamente los
    parámetros del artefacto local previamente identificado por hash.
    """
    root = Path(root).resolve()
    config_path = config_reference_path(root, config_path)
    config = load_json(config_path)
    validate_config(config)
    allowed = set(config["source_refs"]) | set(config["phase_a_artifacts"]) | set(config["phase_b_artifacts"])
    allowed.add(f"{A_BUNDLE}/build_manifest.json")
    guard, opened = make_data_guard(root, allowed, config["output"]["manifest"])
    if install_guard:
        sys.addaudithook(guard)
    verify_hashes(root, config["source_refs"])
    a, b = load_json(checked_path(root, A_MANIFEST)), load_json(checked_path(root, B_MANIFEST))
    # Identidades diferentes: Fase A usa pretty JSON + newline, Fase B canónico.
    a_content = {k: v for k, v in a.items() if k != "scientific_identity_sha256"}
    a_digest = hashlib.sha256((json.dumps(a_content, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()).hexdigest()
    if a_digest != PHASE_A_ID or a["scientific_identity_sha256"] != PHASE_A_ID:
        raise ValueError("Identidad de Fase A modificada.")
    if (b["scientific_identity_sha256"] != digest_json({k: v for k, v in b.items() if k != "scientific_identity_sha256"})
            or b["scientific_identity_sha256"] != config["phase_b_scientific_identity"]
            or b["safeguards"]["test_records_opened"] or a["safeguards"]["test_records_opened"]
            or b["selection"]["duration_s"] != 10):
        raise ValueError("Identidad/selección/salvaguardas históricas incompatibles.")
    if ({f"{A_BUNDLE}/{p}": h for p, h in a["artifacts"].items()} != config["phase_a_artifacts"]
            or b["artifacts"] != config["phase_b_artifacts"]):
        raise ValueError("Inventario histórico alterado.")
    verify_hashes(root, config["phase_a_artifacts"])
    verify_hashes(root, config["phase_b_artifacts"])
    if checked_path(root, f"{A_BUNDLE}/build_manifest.json").read_bytes() != checked_path(root, A_MANIFEST).read_bytes():
        raise ValueError("Manifest A local/versionado difieren.")
    if checked_path(root, f"{B_REPORTS}/comparison_result.json").read_bytes() != checked_path(root, B_MANIFEST).read_bytes():
        raise ValueError("Informe B local/versionado difieren.")
    prior_config = load_json(checked_path(root, "ml/configs/rhythm_v1/comparacion_duracion_v1.json"))
    validate_duration_config(prior_config)
    if prior_config["cost_policy"] != config["cost_policy"]:
        raise ValueError("Receta de medición distinta de #103.")
    assignment = load_json(checked_path(root, SPLIT_PATH))  # Identidad/grupos metadata, nunca datos de test.
    permitted_records = set(a["population"]["train"]["records"] + a["population"]["validation"]["records"])
    if any(r["split"] not in ("train", "validation") or r["record_id"] not in permitted_records for r in a["records"]):
        raise ValueError("Bundle contiene registro ajeno a desarrollo.")
    if any(f"{A_BUNDLE}/signals/{rid}.npy" not in config["phase_a_artifacts"] for rid in permitted_records):
        raise ValueError("Señal desarrollo no identificada.")
    main = read_jsonl(checked_path(root, f"{A_BUNDLE}/main_index.jsonl"))
    pairs = read_jsonl(checked_path(root, f"{A_BUNDLE}/common_validation.jsonl"))
    population = validate_population(main, pairs, a, assignment, prior_config)
    if population != b["population"] or population != config["population"]:
        raise ValueError("Cobertura/población distinta de #103.")
    train = [w for w in main if w["duration_s"] == 10 and w["split"] == "train"]
    validation = [w for w in main if w["duration_s"] == 10 and w["split"] == "validation"]
    refs = load_json(checked_path(root, f"{B_FEATURES}/window_references.json"))["10"]
    if (refs["train"] != [w["window_id"] for w in train]
            or refs["common_validation"] != [p["window_id_10s"] for p in pairs]
            or refs["common_validation"] != [w["window_id"] for w in validation]):
        raise ValueError("IDs/orden de train o validation no coinciden.")
    matrices = {name: {kind: np.load(checked_path(root, f"{B_FEATURES}/10s_{name}_{kind}.npy"), allow_pickle=False)
                       for kind in ("X", "y")} for name in ("train", "common_validation")}
    for name, rows in (("train", train), ("common_validation", validation)):
        x, y = matrices[name]["X"], matrices[name]["y"]
        if (x.dtype != np.float64 or x.shape != (len(rows), 6) or not np.isfinite(x).all()
                or y.dtype != np.int64 or not np.array_equal(y, np.asarray([w["target_class"] for w in rows]))):
            raise ValueError("Arrays/población/etiquetas no coinciden.")
    profile = load_profiles(checked_path(root, "ml/configs/rhythm_v1/preparacion_perfiles_v1.json"))["profiles"]["mitbih_predictor"]
    schema = load_schema(checked_path(root, "ml/configs/rhythm_v1/g2_features_v1.json"))
    verify_historical_recipe(config, b, prior_config, schema)
    if profile_ref(profile) != PREPARATION_REF or schema_ref(schema) != config["g2_ref"]:
        raise ValueError("Receta G2/preparación diferente.")
    freeze = load_json(checked_path(root, f"{B_REPORTS}/frozen_preflight.json"))
    if freeze["stable_identity_sha256"] != FREEZE_SHA or digest_json(freeze["stable"]) != FREEZE_SHA:
        raise ValueError("Freeze histórico inválido.")
    old_ledger = load_json(checked_path(root, f"{B_REPORTS}/fit_ledger.json"))
    verify_ledger(old_ledger)
    own_report = checked_path(root, config["output"]["reports_dir"])
    for ledger in (root / "ml/reports/rhythm_v1").rglob("*ledger*.json"):
        if ledger != checked_path(root, f"{B_REPORTS}/fit_ledger.json") and ledger != own_report / "fit_ledger.json":
            raise ValueError("Ledger adicional desconocido: revisar presupuesto antes de fit.")
    env = environment()
    expected_env = config["expected_environment"]
    if (env["python"] != expected_env["python"] or any(env["libraries"][k] != v for k, v in expected_env["libraries"].items())):
        raise ValueError("Versiones científicas distintas: reutilización no aprobada.")
    rf = b["durations"]["10"]
    model = joblib.load(checked_path(root, rf["model_ref"]["path"]))
    if any(model.get_params()[k] != v for k, v in RF_PARAMETERS.items()) or rf["rf_parameters"] != RF_PARAMETERS:
        raise ValueError("RF histórico no coincide con la receta.")
    weights = {str(c): len(train) / (2 * int(np.sum(matrices["train"]["y"] == c))) for c in (0, 1)}
    if weights != rf["class_weight_from_native_train"]:
        raise ValueError("Class_weight histórico distinto de train.")
    rows = [r for r in read_csv(checked_path(root, f"{B_REPORTS}/common_predictions.csv")) if r["candidate_id"] == "rf_g2_10s"]
    metrics = metrics_from_rows(rows, pairs, matrices["common_validation"]["y"])
    if metrics != rf["metrics"]:
        raise ValueError("RF: métricas persistidas no reproducibles.")
    latencies = [r for r in read_csv(checked_path(root, f"{B_REPORTS}/full_selected_latencies.csv")) if r["candidate_id"] == "rf_g2_10s"]
    vals = [float(r["latency_ms"]) for r in latencies]
    if (len(vals) != 100 or [r["pair_window_id_10s"] for r in latencies] != config["cost_policy"]["pair_ids"]
            or float(np.median(vals)) != rf["costs"]["median_full_latency"]
            or float(np.quantile(vals, .95, method="linear")) != rf["costs"]["p95_full_latency"]
            or old_ledger["attempts"][1]["training_wall_seconds"] != rf["training_wall_seconds"]
            or checked_path(root, rf["model_ref"]["path"]).stat().st_size != rf["costs"]["model_only_size"]):
        raise ValueError("Coste RF histórico no reproduce evidencia.")
    receipt = {"REUSED_FROM": "#103", "RF_G2_REUSE": "VALID", "NEW_RF_FIT": "NO", "RF_FIT_COST_109": 0,
               "original_experiment_id": b["experiment_id"], "original_execution_id": "NOT_RECORDED",
               "original_git_commit": "NOT_RECORDED", "original_git_dirty_state": "NOT_RECORDED",
               "original_composite_execution_identity": {"experiment_id": b["experiment_id"], "candidate_id": "rf_g2_10s", "preflight_identity": FREEZE_SHA},
               "original_identity": b["scientific_identity_sha256"], "original_preflight_identity": FREEZE_SHA,
               "original_fit_started_utc": old_ledger["attempts"][1]["started_utc"], "original_fit_completed_utc": old_ledger["attempts"][1]["completed_utc"],
               "model_ref": rf["model_ref"], "config_ref": b["config_ref"], "g2_ref": b["g2_ref"],
               "result": rf, "equivalence": {key: "MATCH" for key in ("dataset", "split", "train_groups", "validation_groups", "window", "stride", "purity", "preparation", "representation", "feature_order", "model", "hyperparameters", "seed", "class_weight", "scientific_versions")}}
    return {"root": root, "config_path": config_path, "config": config, "environment": env,
            "phase_a": a, "phase_b": b, "main": main, "pairs": pairs, "train": train, "validation": validation,
            "matrices": matrices, "profile": profile, "schema": schema, "reuse_receipt": receipt,
            "opened": opened, "config_file_sha256": sha256_file(config_path)}


class SingleFitLedger:
    """No sobrescribe ledger. Marca inicio antes del fit y conserva fallos."""
    def __init__(self, path: Path, execution_id: str, preflight_sha: str):
        self.path = path
        self.data = {"execution_id": execution_id, "preflight_sha256": preflight_sha, "scientific_budget_category": "screening",
                     "maximum_fits": 1, "fit_attempts_started": 0, "scientific_fits_completed": 0, "attempts": [], "status": "reserved"}
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(self.data, sort_keys=True, indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def fit(self, estimator, x, y, max_seconds: int):
        if self.data["fit_attempts_started"] != 0:
            raise RuntimeError("Dummy ya intentado: no reintento automático.")
        attempt = {"candidate_id": "dummy_most_frequent_10s", "status": "fit_started", "started_utc": utc_now()}
        self.data["attempts"].append(attempt)
        self.data["fit_attempts_started"] = 1
        self.data["status"] = "running"
        write_json(self.path, self.data)
        started = time.perf_counter()
        try:
            with fit_wall_guard(max_seconds):
                estimator.fit(x, y)
        except Exception as error:
            attempt.update(status="technical_failure", exception_type=type(error).__name__, training_wall_seconds=time.perf_counter() - started)
            self.data["status"] = "failed_no_automatic_retry"
            write_json(self.path, self.data)
            raise
        attempt.update(status="scientific_fit_completed", training_wall_seconds=time.perf_counter() - started, completed_utc=utc_now())
        self.data["scientific_fits_completed"] = 1
        self.data["status"] = "fit_complete_postfit_pending"
        write_json(self.path, self.data)


def git_snapshot(root: Path) -> dict:
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    status = git("status", "--porcelain=v1", "--untracked-files=all")
    paths = subprocess.check_output(["git", "-C", str(root), "ls-files", "--modified", "--others", "--exclude-standard", "-z"]).split(b"\0")
    hashes = {os.fsdecode(p): sha256_file(checked_path(root, os.fsdecode(p))) for p in paths if p and checked_path(root, os.fsdecode(p)).is_file()}
    return {"HEAD": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"), "dirty": bool(status),
            "status_porcelain": status, "modified_and_untracked_file_hashes": hashes}


def verify_unchanged(state: dict) -> None:
    root, cfg = state["root"], state["config"]
    if sha256_file(state["config_path"]) != state["config_file_sha256"]:
        raise ValueError("Configuración cambió desde verificación.")
    verify_hashes(root, {**cfg["source_refs"], **cfg["phase_a_artifacts"], **cfg["phase_b_artifacts"]})


def measure_dummy_cost(model, state: dict, model_path: Path) -> tuple[dict, list[dict]]:
    """Mismo soporte,100IDs,10warmups y pipeline completo del RF histórico."""
    root, cfg = state["root"], state["config"]
    windows = {w["window_id"]: w for w in state["validation"]}
    fragments, signals = [], {}
    for key in cfg["cost_policy"]["pair_ids"]:
        w = windows[key]
        rid = w["record_id"]
        if rid not in signals:
            signals[rid] = np.load(checked_path(root, f"{A_BUNDLE}/signals/{rid}.npy"), mmap_mode="r", allow_pickle=False)
        values = np.array(signals[rid][w["start_sample"]:w["end_sample"]], dtype=np.float64, copy=True)
        fragments.append((w, fragment_for_window(w, values)))
    def predict(fragment):
        features = prepared_features(fragment, state["profile"], state["schema"])
        return model.predict(features.reshape(1, 6))
    for _, fragment in fragments[:10]:
        predict(fragment)
    rows = []
    for w, fragment in fragments:
        started = time.perf_counter()
        predict(fragment)
        rows.append({"candidate_id": "dummy_most_frequent_10s", "duration_s": 10,
                     "pair_window_id_10s": w["window_id"], "record_id": w["record_id"], "group_id": w["group_id"],
                     "latency_ms": (time.perf_counter() - started) * 1000})
    overhead_paths = ("ml/configs/rhythm_v1/g2_features_v1.json", "ml/configs/rhythm_v1/preparacion_perfiles_v1.json",
                      "ml/src/rhythm/g2_features.py", "ml/src/rhythm/signal_preparation.py")
    overhead = {p: checked_path(root, p).stat().st_size for p in overhead_paths}
    values = [r["latency_ms"] for r in rows]
    costs = {"median_full_latency": float(np.median(values)), "p95_full_latency": float(np.quantile(values, .95, method="linear")),
             "latency_unit": "ms", "measurement_pairs": 100, "batch_size": 1, "warmups": 10, "repetitions_per_window": 1,
             "pair_ids_sha256": cfg["cost_policy"]["pair_ids_sha256"], "model_only_size": model_path.stat().st_size,
             "deployment_common_bytes": overhead, "serialized_model_size": model_path.stat().st_size + sum(overhead.values()),
             "serialized_size_unit": "bytes", "scope": "same_full_preparation_G2_predict_policy_as_RF103",
             "historical_wall_clock_comparison_limitation": "different_run_dates_conditions_not_a_controlled_speedup_test"}
    return costs, rows


def execute_once(state: dict, estimator_factory=DummyClassifier) -> dict:
    """Exactamente un ajuste nuevo. Nunca llama al fit/predict del RF histórico."""
    root, cfg = state["root"], state["config"]
    verify_unchanged(state)
    report_dir, model_dir = [checked_path(root, cfg["output"][k]) for k in ("reports_dir", "models_dir")]
    out_manifest = checked_path(root, cfg["output"]["manifest"])
    if report_dir.exists() or model_dir.exists() or out_manifest.exists():
        raise RuntimeError("Evidencia/ejecución #109 existente: no repetir ni sobrescribir.")
    for parent in (report_dir.parent, model_dir.parent):
        parent.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir()
    model_dir.mkdir()
    execution_id = "issue109_dummy_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    preflight = {"execution_id": execution_id, "issue": 109, "timestamp_utc": utc_now(), "git": git_snapshot(root),
                 "config_hash": cfg["config_hash"], "config_file_sha256": state["config_file_sha256"],
                 "code_sha256": cfg["source_refs"][SOURCE_PATH], "environment": state["environment"],
                 "dataset_identity": PHASE_A_ID, "split_hash": SPLIT_SHA, "feature_order": cfg["feature_order"],
                 "phase_b_identity": cfg["phase_b_scientific_identity"], "population": cfg["population"],
                 "train_group_ids": state["phase_a"]["population"]["train"]["groups"],
                 "validation_group_ids": state["phase_a"]["population"]["validation"]["groups"],
                 "train_window_ids_sha256": digest_json([w["window_id"] for w in state["train"]]),
                 "validation_window_ids_sha256": digest_json([w["window_id"] for w in state["validation"]]),
                 "duration_s": 10, "stride_s": 10, "purity": 1.0, "label_mapping": cfg["label_mapping"],
                 "model_preprocessing_ref": PREPARATION_REF, "g2_ref": cfg["g2_ref"],
                 "dummy_parameters": cfg["dummy_parameters"], "random_state_role": cfg["random_state_role"],
                 "expected_metric_set": cfg["required_metrics"], "cost_policy": cfg["cost_policy"],
                 "output_paths": cfg["output"], "scientific_budget_category": "screening",
                 "scientific_fit_cost_new_dummy": 1, "scientific_fit_cost_reused_rf": 0}
    preflight_path = report_dir / "frozen_preflight.json"
    write_json(preflight_path, preflight)
    ledger = SingleFitLedger(report_dir / "fit_ledger.json", execution_id, sha256_file(preflight_path))
    model = estimator_factory(**cfg["dummy_parameters"])
    try:
        with threadpool_limits(limits=4):
            verify_unchanged(state)
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > cfg["resource_guards"]["maximum_RSS_bytes"]:
                raise RuntimeError("Guarda RSS antes del fit.")
            ledger.fit(model, state["matrices"]["train"]["X"], state["matrices"]["train"]["y"], cfg["resource_guards"]["maximum_fit_wall_seconds"])
            model_path = model_dir / "dummy_most_frequent_10s.joblib"
            joblib.dump(model, model_path, compress=0, protocol=5)
            start = time.perf_counter()
            predictions = model.predict(state["matrices"]["common_validation"]["X"])
            prediction_seconds = time.perf_counter() - start
            reloaded = joblib.load(model_path)
            if not np.array_equal(predictions, reloaded.predict(state["matrices"]["common_validation"]["X"])):
                raise ValueError("Dummy recargado no reproduce predicciones.")
            metrics = calculate_metrics(state["matrices"]["common_validation"]["y"], predictions, state["pairs"])
            rows = [{"candidate_id": "dummy_most_frequent_10s", "record_id": p["record_id"], "group_id": p["group_id"],
                     "window_id": p["window_id_10s"], "end_sample": p["end_sample"],
                     "target_class": int(p["target_class"]), "predicted_class": int(pred)} for p, pred in zip(state["pairs"], predictions)]
            costs, latency_rows = measure_dummy_cost(model, state, model_path)
        verify_unchanged(state)
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        if rss > cfg["resource_guards"]["maximum_RSS_bytes"]:
            raise RuntimeError("Guarda RSS después del fit.")
        write_json(report_dir / "metrics.json", metrics)
        write_csv(report_dir / "validation_predictions.csv", rows)
        write_csv(report_dir / "full_selected_latencies.csv", latency_rows)
        write_json(report_dir / "rf_reuse_receipt.json", state["reuse_receipt"])
        write_json(report_dir / "config_snapshot.json", cfg)
        ledger.data["status"] = "complete"
        write_json(ledger.path, ledger.data)
        artifact_paths = [model_path, preflight_path, ledger.path] + [report_dir / p for p in
                          ("metrics.json", "validation_predictions.csv", "full_selected_latencies.csv", "rf_reuse_receipt.json", "config_snapshot.json")]
        result = {"experiment_id": EXPERIMENT_ID, "execution_id": execution_id, "issue": 109,
                  "config_ref": {"path": state["config_path"].relative_to(root).as_posix(), "sha256": state["config_file_sha256"], "config_hash": cfg["config_hash"]},
                  "dummy": {"parameters": cfg["dummy_parameters"], "metrics": metrics, "costs": costs,
                            "fit_wall_seconds": ledger.data["attempts"][0]["training_wall_seconds"],
                            "batch_prediction_seconds": prediction_seconds, "batch_prediction_rows": len(rows), "process_peak_RSS_bytes": rss,
                            "model_reload_predictions_equal": True, "scientific_fits": 1},
                  "rf_reuse": state["reuse_receipt"], "preflight": preflight,
                  "budget": {"duration_preparation_stride": {"maximum": 6, "previous": 2, "issue109": 0, "remaining": 4},
                             "screening": {"maximum": 9, "previous": 0, "issue109": 1, "remaining": 8},
                             "refinements": {"maximum": 6, "previous": 0, "issue109": 0, "remaining": 6},
                             "seeds": {"maximum": 4, "previous": 0, "issue109": 0, "remaining": 4},
                             "subject_controls": {"maximum": 10, "previous": 0, "issue109": 0, "remaining": 10},
                             "ideal_RR": {"maximum": 1, "previous": 0, "issue109": 0, "remaining": 1}},
                  "safeguards": {"TEST_ACCESSED_FOR_MODEL_SELECTION": "NO", "TEST_METRICS_COMPUTED": "NO", "TEST_REMAINS_RESERVED": "YES",
                                 "NEW_RF_FIT": "NO", "data_files_opened": sorted(set(state["opened"]))},
                  "artifacts": {p.relative_to(root).as_posix(): sha256_file(p) for p in artifact_paths}}
        result["scientific_identity_sha256"] = digest_json(result)
        write_json(report_dir / "initial_baselines_result.json", result)
        if out_manifest.exists():
            raise RuntimeError("Manifest apareció durante ejecución: no sobrescribir.")
        write_json(out_manifest, result)
        return result
    except Exception as error:
        ledger.data["status"] = "postfit_or_technical_failure_no_automatic_retry"
        ledger.data["failure"] = {"exception_type": type(error).__name__, "timestamp_utc": utc_now()}
        write_json(ledger.path, ledger.data)
        raise


def verify_existing_result(state: dict) -> dict | None:
    root, cfg = state["root"], state["config"]
    report = checked_path(root, cfg["output"]["reports_dir"])
    local = report / "initial_baselines_result.json"
    manifest = checked_path(root, cfg["output"]["manifest"])
    if not local.exists():
        if report.exists() or manifest.exists():
            raise RuntimeError("Ejecución parcial/fallida preservada. No repetir automáticamente.")
        return None
    result = load_json(local)
    if (not manifest.is_file() or local.read_bytes() != manifest.read_bytes()
            or result["scientific_identity_sha256"] != digest_json({k: v for k, v in result.items() if k != "scientific_identity_sha256"})
            or result["config_ref"]["config_hash"] != cfg["config_hash"]
            or result["config_ref"]["sha256"] != state["config_file_sha256"]):
        raise ValueError("Resultado/identidad #109 no reproducible.")
    expected_artifacts = {f"{cfg['output']['models_dir']}/dummy_most_frequent_10s.joblib"} | {
        f"{cfg['output']['reports_dir']}/{name}" for name in ("frozen_preflight.json", "fit_ledger.json", "metrics.json",
        "validation_predictions.csv", "full_selected_latencies.csv", "rf_reuse_receipt.json", "config_snapshot.json")}
    if set(result["artifacts"]) != expected_artifacts:
        raise ValueError("Artefactos #109 fuera del conjunto esperado.")
    verify_hashes(root, result["artifacts"])
    ledger = load_json(report / "fit_ledger.json")
    preflight = load_json(report / "frozen_preflight.json")
    if (ledger["fit_attempts_started"] != 1 or ledger["scientific_fits_completed"] != 1 or ledger["status"] != "complete"
            or ledger["execution_id"] != result["execution_id"] or preflight["execution_id"] != result["execution_id"]
            or ledger["preflight_sha256"] != sha256_file(report / "frozen_preflight.json")
            or preflight != result["preflight"] or preflight["config_hash"] != cfg["config_hash"]
            or preflight["config_file_sha256"] != state["config_file_sha256"]
            or preflight["code_sha256"] != cfg["source_refs"][SOURCE_PATH]
            or preflight["population"] != cfg["population"]
            or preflight["dummy_parameters"] != EXPECTED_PARAMETERS
            or load_json(report / "config_snapshot.json") != cfg
            or len(preflight["git"]["HEAD"]) != 40 or type(preflight["git"]["dirty"]) is not bool
            or not preflight["timestamp_utc"] or not isinstance(preflight["git"]["modified_and_untracked_file_hashes"], dict)):
        raise ValueError("Ledger Dummy distinto de un único ajuste completo.")
    rows = read_csv(report / "validation_predictions.csv")
    metrics = metrics_from_rows(rows, state["pairs"], state["matrices"]["common_validation"]["y"])
    if metrics != result["dummy"]["metrics"] or metrics != load_json(report / "metrics.json"):
        raise ValueError("Métricas Dummy no reproducibles.")
    model_path = next(checked_path(root, p) for p in result["artifacts"] if p.endswith(".joblib"))
    model = joblib.load(model_path)
    if any(model.get_params().get(k) != v for k, v in EXPECTED_PARAMETERS.items()):
        raise ValueError("Dummy guardado distinto de preregistro.")
    predicted = model.predict(state["matrices"]["common_validation"]["X"])
    if not np.array_equal(predicted, np.asarray([int(r["predicted_class"]) for r in rows])):
        raise ValueError("Dummy recargado no reproduce predicciones guardadas.")
    costs = result["dummy"]["costs"]
    latency_rows = read_csv(report / "full_selected_latencies.csv")
    latencies = [float(row["latency_ms"]) for row in latency_rows]
    if (len(latencies) != 100 or [r["pair_window_id_10s"] for r in latency_rows] != cfg["cost_policy"]["pair_ids"]
            or not np.isfinite(latencies).all() or min(latencies) < 0
            or costs["median_full_latency"] != float(np.median(latencies))
            or costs["p95_full_latency"] != float(np.quantile(latencies, .95, method="linear"))
            or costs["model_only_size"] != model_path.stat().st_size
            or costs["serialized_model_size"] != model_path.stat().st_size + sum(costs["deployment_common_bytes"].values())
            or any(checked_path(root, p).stat().st_size != size for p, size in costs["deployment_common_bytes"].items())
            or result["dummy"]["fit_wall_seconds"] != ledger["attempts"][0]["training_wall_seconds"]
            or result["dummy"]["scientific_fits"] != 1 or result["dummy"]["batch_prediction_rows"] != len(rows)
            or result["dummy"]["process_peak_RSS_bytes"] > cfg["resource_guards"]["maximum_RSS_bytes"]):
        raise ValueError("Costes/latencias Dummy no reproducibles.")
    if result["rf_reuse"] != state["reuse_receipt"]:
        raise ValueError("Receipt RF no coincide con evidencia histórica.")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="Solo lectura (también modo por defecto).")
    mode.add_argument("--execute-once", action="store_true", help="Autoriza exactamente el único ajuste científico Dummy.")
    args = parser.parse_args()
    state = verify_inputs(ROOT, args.config)
    result = execute_once(state) if args.execute_once else verify_existing_result(state)
    print(json.dumps({"mode": "executed_once" if args.execute_once else "verified_read_only",
                      "RF_G2_REUSE": "VALID", "NEW_RF_FIT": "NO", "dummy_result_present": result is not None,
                      "scientific_identity": result["scientific_identity_sha256"] if result else None}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
