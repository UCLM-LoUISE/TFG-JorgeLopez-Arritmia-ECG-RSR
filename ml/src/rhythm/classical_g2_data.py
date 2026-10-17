"""#127: metadata y lector G2 de desarrollo; ningún acceso a arrays por defecto.

Las identidades proceden del contrato #120 y del manifiesto #103 verificados.
La autorización de lectura futura es una guarda de aplicación, no un sandbox.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import csv
import hashlib
import io
import json
import math

import numpy as np

try:
    from . import evaluation_guards as guards
    from . import cost_protocol as costs
    from . import g2_features
    from .operational_evaluation import evaluate_windows
except ImportError:
    import evaluation_guards as guards
    import cost_protocol as costs
    import g2_features
    from operational_evaluation import evaluate_windows


MANIFEST_PATH = "ml/data/manifests/rhythm_duration_comparison_v1.json"
FEATURE_BASE = "ml/data/processed/rhythm_v1/phase_b_duration_v1"
REFERENCES_PATH = f"{FEATURE_BASE}/window_references.json"
G2_CONFIG_PATH = "ml/configs/rhythm_v1/g2_features_v1.json"
G2_REF = "g2_simple_ecg_v1/1.0.0/sha256:4b7f23370891be7ddf07db8aa3fbe090b1251b87be25543b9d7c983db63f96ee"
SPLIT_NAMES = {"train": "train", "validation": "common_validation"}
ARRAY_PATHS = frozenset(f"{FEATURE_BASE}/10s_{name}_{kind}.npy"
                        for name in SPLIT_NAMES.values() for kind in ("X", "y"))
HISTORICAL_EVALUATION_PATHS = {
    "Dummy": {
        "predictions": "ml/reports/rhythm_v1/issue109_initial_baselines_v1/validation_predictions.csv",
        "metrics": "ml/reports/rhythm_v1/issue109_initial_baselines_v1/metrics.json"},
    "RF-G2": {
        "predictions": "ml/reports/rhythm_v1/issue103_duration_v1/common_predictions.csv",
        "metrics": "ml/reports/rhythm_v1/issue103_duration_v1/rf_g2_10s_result.json"},
    "FCN": {
        "predictions": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/selected_predictions.json",
        "metrics": "ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/result.json"}}


def _json_payload(payload):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Clave JSON duplicada.")
            result[key] = value
        return result
    def reject(value):
        raise ValueError(f"JSON no finito: {value}")
    return json.loads(payload.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=reject)


def _read_metadata(root, relative, expected_hash):
    # No admite rutas proporcionadas por un manifiesto sin contrastar.
    if relative not in (MANIFEST_PATH, REFERENCES_PATH):
        raise PermissionError("Metadata fuera de la allowlist G2.")
    payload = guards.checked_path(root, relative).read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_hash:
        raise ValueError("Metadata G2 alterada respecto a su autoridad.")
    return _json_payload(payload)


def load_metadata(root):
    """Contrasta únicamente JSON/JSONL autorizados; no abre matrices .npy.

    Devuelve filas en orden histórico, descriptores exactos y selección de
    smoke propuesta (primeras 16 N y primeras 16 AFIB de train). Esta selección
    es metadata preparatoria; no ejecuta ni reserva un smoke.
    """
    contract = guards.load_evaluation_contract(root)
    indices, common = guards.load_development_indices(root, contract)
    manifest = _read_metadata(root, MANIFEST_PATH, contract["source_refs"][MANIFEST_PATH])
    schema = g2_features.load_schema(guards.checked_path(root, G2_CONFIG_PATH))
    if (g2_features.schema_ref(schema) != G2_REF or manifest.get("g2_ref") != G2_REF
            or manifest.get("model_preprocessing_ref_104") != guards.PREPARATION_REF):
        raise ValueError("Representación G2 o preparación distinta de la congelada.")
    artifacts = manifest.get("artifacts", {})
    required = ARRAY_PATHS | {REFERENCES_PATH}
    if not required <= set(artifacts):
        raise ValueError("El manifiesto #103 no identifica todos los artefactos G2.")
    # Nombres fijos: no recorrer ni abrir el resto de artefactos del manifiesto.
    refs = _read_metadata(root, REFERENCES_PATH, artifacts[REFERENCES_PATH]).get("10", {})
    if set(refs) != set(SPLIT_NAMES.values()):
        raise ValueError("Referencias 10 s incompletas o ajenas al desarrollo.")
    descriptors, identities = {}, {}
    for split, name in SPLIT_NAMES.items():
        rows = indices[split]
        ids = [row["window_id"] for row in rows]
        guards.assert_alignment(ids, phase_b_ids=refs[name])
        counts = Counter(str(row["target_class"]) for row in rows)
        population = contract["population"][split]
        if (len(rows) != population["windows"] or dict(counts) != population["by_class"]
                or len({r["group_id"] for r in rows}) != population["groups"]
                or guards.digest_json(ids) != population["window_ids_sha256"]):
            raise ValueError("Población G2 distinta del contrato #120.")
        identity = deepcopy(contract["evaluation_identity"])
        identity.update(split=split, population_ids_sha256=guards.digest_json(ids))
        if split == "train":
            identity.update(reference_sha256=contract["development_index_refs"]["main_index.jsonl"]["sha256"],
                            reference_rows_sha256=guards.digest_json(rows))
        identities[split] = identity
        descriptors[split] = {
            f"{FEATURE_BASE}/10s_{name}_{kind}.npy": {
                "sha256": artifacts[f"{FEATURE_BASE}/10s_{name}_{kind}.npy"],
                "split": split, "record_ids": sorted({r["record_id"] for r in rows})}
            for kind in ("X", "y")}
        # Valida descriptor/identidad ahora, sin abrir ningún array.
        guards.DevelopmentReader(root, artifacts=descriptors[split],
                                 allowed_records=contract["development_partitions"][split]["records"],
                                 identity=identity, expected_identity=identity)
    smoke_selected = {r["window_id"] for label in (0, 1)
                      for r in [r for r in indices["train"] if r["target_class"] == label][:16]}
    smoke_ids = [r["window_id"] for r in indices["train"] if r["window_id"] in smoke_selected]
    if len(smoke_ids) != 32:
        raise ValueError("No existe el sublote train prefijado de 16 N y 16 AFIB.")
    return {"contract": contract, "manifest": manifest, "indices": indices,
            "common": common, "reference_ids": refs, "descriptors": descriptors,
            "identities": identities, "feature_names": list(g2_features.FEATURE_ORDER),
            "smoke_train_ids": smoke_ids, "smoke_train_ids_sha256": guards.digest_json(smoke_ids)}


def read_g2(root, *, split, authorized=False):
    """Fase B futura: bytes autenticados antes de np.load sin pickle.

    No recibe rutas, columnas, máscaras ni poblaciones alternativas. La CLI
    de fase A no concede ``authorized``; los tests usan fixtures temporales.
    """
    if authorized is not True:
        raise PermissionError("La lectura G2 real requiere autorización de fase B.")
    if split not in SPLIT_NAMES:
        raise PermissionError("Solo train/validation autorizados, rechazo anterior a E/S.")
    metadata = load_metadata(root)
    rows = metadata["indices"][split]
    expected_identity = deepcopy(metadata["contract"]["evaluation_identity"])
    expected_identity.update(split=split, population_ids_sha256=metadata["contract"]["population"][split]["window_ids_sha256"])
    if split == "train":
        expected_identity.update(
            reference_sha256=metadata["contract"]["development_index_refs"]["main_index.jsonl"]["sha256"],
            reference_rows_sha256=guards.digest_json(rows))
    guards.validate_scientific_identity(metadata["identities"][split], expected_identity)
    descriptors = metadata["descriptors"][split]
    expected_paths = {f"{FEATURE_BASE}/10s_{SPLIT_NAMES[split]}_{kind}.npy" for kind in ("X", "y")}
    if set(descriptors) != expected_paths:
        raise PermissionError("Rutas G2 diferentes de las cuatro oficiales.")
    reader = guards.DevelopmentReader(
        root, artifacts=descriptors,
        allowed_records=metadata["contract"]["development_partitions"][split]["records"],
        identity=metadata["identities"][split], expected_identity=expected_identity)
    arrays = {}
    for kind in ("X", "y"):
        relative = f"{FEATURE_BASE}/10s_{SPLIT_NAMES[split]}_{kind}.npy"
        payload = reader.read_bytes(relative, split=split)
        arrays[kind] = np.load(io.BytesIO(payload), allow_pickle=False)
    X, y = arrays["X"], arrays["y"]
    ids = [row["window_id"] for row in rows]
    guards.assert_alignment(ids, references=metadata["reference_ids"][SPLIT_NAMES[split]])
    guards.validate_feature_input(X, feature_names=metadata["feature_names"],
                                  allowed_feature_names=g2_features.FEATURE_ORDER,
                                  window_ids=ids, authorized_ids=ids)
    if (X.dtype != np.float64 or X.shape != (len(rows), 6)
            or y.dtype != np.int64 or y.shape != (len(rows),)
            or not np.array_equal(y, np.asarray([r["target_class"] for r in rows], dtype=np.int64))
            or set(y.tolist()) != {0, 1}):
        raise ValueError("Dtype, forma, clases u orden G2/y incompatibles.")
    X.setflags(write=False)
    y.setflags(write=False)
    return X, y, rows


def validate_persisted_fit(metrics, predictions, metadata, family):
    """Recalcula un fit persistido sin E/S, deserialización ni inferencia.

    El llamador confiable debe obtener ``metadata`` mediante ``load_metadata``;
    nunca puede construir la autoridad desde el informe que está comprobando.
    Los hashes acreditan coherencia con esa autoridad, no autenticidad frente
    a quien pueda sustituir también la autoridad y todas las evidencias.
    """
    if family not in ("svm", "lightgbm"):
        raise ValueError("Familia clásica desconocida.")
    if (not isinstance(metrics, dict) or not isinstance(predictions, dict)
            or set(predictions) != {"window_ids", "labels", "scores", "score_metadata"}):
        raise ValueError("Informe/predicciones persistidos incompletos o con campos ajenos.")
    try:
        rows = metadata["indices"]["validation"]
        contract = metadata["contract"]
        identity = contract["evaluation_identity"]
        population = contract["population"]["validation"]
    except (KeyError, TypeError) as error:
        raise ValueError("Falta la autoridad de desarrollo para validation.") from error
    if (not isinstance(rows, list) or len(rows) != 1154
            or any(not isinstance(row, dict) or row.get("split") != "validation"
                   or type(row.get("target_class")) is not int
                   or row["target_class"] not in (0, 1) for row in rows)):
        raise ValueError("Se requieren las 1.154 referencias validation autorizadas N=0/AFIB=1.")
    try:
        ids = [row["window_id"] for row in rows]
        labels = [row["target_class"] for row in rows]
        groups = [row["group_id"] for row in rows]
    except KeyError as error:
        raise ValueError("Referencias validation sin IDs, etiquetas o grupos.") from error
    guards.assert_alignment(ids, persisted_ids=predictions["window_ids"])
    if (not isinstance(identity, dict) or identity.get("split") != "validation"
            or not isinstance(population, dict)):
        raise ValueError("Identidad/población ajena a validation autorizada.")
    guards.validate_scientific_identity(identity, identity)
    references = [{"window_id": identifier, "target_class": label, "group_id": group}
                  for identifier, label, group in zip(ids, labels, groups)]
    if (identity["population_ids_sha256"] != guards.digest_json(ids)
            or identity["reference_rows_sha256"] != guards.digest_json(references)):
        raise ValueError("La identidad no acredita IDs, etiquetas y grupos autorizados.")
    counts = dict(Counter(str(label) for label in labels))
    if (type(population.get("windows")) is not int or population["windows"] != 1154
            or set(counts) != {"0", "1"}
            or guards.canonical_json(population.get("by_class")) != guards.canonical_json(counts)
            or type(population.get("groups")) is not int
            or population["groups"] != len(set(groups))
            or population.get("window_ids_sha256") != guards.digest_json(ids)):
        raise ValueError("Población persistida distinta de la autoridad #120.")
    score_metadata = ({"kind": "decision_function", "calibrated": False,
                       "source": "SVC.decision_function_AFIB"} if family == "svm" else
                      {"kind": "probability", "calibrated": False,
                       "source": "LGBMClassifier.predict_proba_AFIB"})
    if guards.canonical_json(predictions["score_metadata"]) != guards.canonical_json(score_metadata):
        raise ValueError("Semántica/orientación de score diferente de la familia autorizada.")
    for field in ("window_ids", "labels", "scores"):
        if not isinstance(predictions[field], list):
            raise ValueError("Predicciones persistidas requieren listas JSON alineadas.")
    if (len(predictions["labels"]) != len(ids)
            or any(type(label) is not int or label not in (0, 1) for label in predictions["labels"])):
        raise ValueError("Las predicciones persistidas deben ser clases N=0 y AFIB=1.")
    try:
        report = evaluate_windows(
            authorized_ids=ids, window_ids=ids, y_true=labels, group_ids=groups,
            predicted_ids=predictions["window_ids"], y_pred=predictions["labels"],
            identity=identity, expected_identity=identity, scores=predictions["scores"],
            score_metadata=score_metadata)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Predicciones/scores incompatibles con la evaluación operacional #120.") from error
    # SVC binario invierte el margen de libsvm; el empate cero vota classes_[1].
    # LGBMClassifier usa argmax([1-p,p]): el empate p=0.5 corresponde a N.
    expected_labels = [int(score >= 0) if family == "svm" else int(score > 0.5)
                       for score in report["scores"]]
    if predictions["labels"] != expected_labels:
        raise ValueError("Clases incompatibles con la orientación y el umbral fijo de los scores AFIB.")
    try:
        identical = guards.canonical_json(metrics) == guards.canonical_json(report)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Métricas persistidas no serializables como JSON finito.") from error
    if not identical:
        raise ValueError("Métricas persistidas distintas de la recomputación operacional #120.")
    return report


def make_classical_cost_template(metadata, family):
    """Política #120 prefijada y plantilla CPU sin costes inventados.

    Una futura medición solo sobre G2 precomputado no acredita la latencia
    preparación+extracción+modelo. Los campos ausentes deben seguir como
    NOT_MEASURED y el informe parcial, hasta medir el recorrido completo.
    """
    if family not in ("svm", "lightgbm"):
        raise ValueError("Familia clásica desconocida.")
    old = metadata["contract"]["cost_policy"]
    history = {"pair_selection": old["sampling_algorithm"], "batch_size": old["batch_size"],
               "warmups": old["warmups"], "pair_ids": old["selected_window_ids"],
               "pair_ids_sha256": old["selected_window_ids_sha256"], "measurement_pairs": old["sample_size"]}
    policy = costs.make_cost_policy(metadata["indices"]["validation"], old["population_identity"],
                                    historical_policy=history)
    if policy != old or policy["sample_size"] != 100:
        raise ValueError("Política de coste distinta de los 100 IDs históricos.")
    record = costs.make_cost_record(policy, execution_context={
        "method_id": f"issue127_{family}_g2", "backend": "sklearn" if family == "svm" else "lightgbm",
        "device_type": "cpu", "uses_g1": False, "uses_g2": True,
        "uses_host_device_transfer": False, "parameter_count_policy": "NOT_APPLICABLE"},
        environment={"gpu_model": costs.not_applicable("Método CPU"),
                     "cuda_runtime_version": costs.not_applicable("Método CPU"),
                     "cuda_driver_version": costs.not_applicable("Método CPU"), "threads": 4,
                     "training_batch_size": costs.not_applicable("Estimador clásico sin minibatches"), "seed": 42})
    for key in ("g1_extraction_wall_seconds", "transfer_wall_seconds"):
        record["timings"][key] = costs.not_applicable("G2 CPU sin G1 ni transferencia GPU", unit="seconds")
    for key in ("cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
        record["resources"][key] = costs.not_applicable("Método CPU", unit="bytes")
    for key in ("trainable", "total"):
        record["parameters"][key] = costs.not_applicable("Conteo de parámetros no comparable en estos estimadores", unit="count")
    costs.validate_cost_record(record, policy)
    return policy, record


def normalize_historical_evaluation(method, *, prediction_payload, metrics_payload,
                                   metadata, expected_source_hashes,
                                   historical_identity_sha256):
    """Adapta predicciones ya persistidas a #120, sin E/S ni modelos.

    El llamador verifica los manifiestos originales y aporta sus hashes y
    la identidad científica externa; no se deducen del resultado a validar.
    CSV 2x2 solo se amplía tras acreditar una clase binaria para cada ID,
    etiqueta, grupo, registro e instante de la población común autorizada.
    El resultado derivado no sustituye ni modifica la evidencia histórica.
    Los hashes prueban coherencia con la autoridad suministrada, no firma.
    """
    if method not in HISTORICAL_EVALUATION_PATHS:
        raise ValueError("Referencia histórica desconocida.")
    paths = HISTORICAL_EVALUATION_PATHS[method]
    if (not isinstance(expected_source_hashes, dict)
            or set(expected_source_hashes) != set(paths.values())
            or not isinstance(historical_identity_sha256, str)
            or len(historical_identity_sha256) != 64
            or any(c not in "0123456789abcdef" for c in historical_identity_sha256)):
        raise ValueError("Faltan hashes externos y procedencia científica histórica.")
    for key, payload in (("predictions", prediction_payload), ("metrics", metrics_payload)):
        if (not isinstance(payload, bytes)
                or hashlib.sha256(payload).hexdigest() != expected_source_hashes[paths[key]]):
            raise ValueError("El hash histórico no coincide con su autoridad externa.")
    try:
        rows = metadata["indices"]["validation"]
        identity = metadata["contract"]["evaluation_identity"]
        population = metadata["contract"]["population"]["validation"]
        ids = [row["window_id"] for row in rows]
        labels = [row["target_class"] for row in rows]
        groups = [row["group_id"] for row in rows]
        references = [{key: row[key] for key in ("window_id", "target_class", "group_id")}
                      for row in rows]
    except (KeyError, TypeError) as error:
        raise ValueError("Falta autoridad de validation #120.") from error
    guards.assert_alignment(ids)
    guards.validate_scientific_identity(identity, identity)
    if (identity.get("split") != "validation"
            or any(row.get("split") != "validation" or type(label) is not int or label not in (0, 1)
                   for row, label in zip(rows, labels))
            or identity["population_ids_sha256"] != guards.digest_json(ids)
            or identity["reference_rows_sha256"] != guards.digest_json(references)
            or population.get("window_ids_sha256") != guards.digest_json(ids)
            or type(population.get("windows")) is not int or population["windows"] != len(rows)
            or type(population.get("groups")) is not int or population["groups"] != len(set(groups))
            or guards.canonical_json(population.get("by_class")) != guards.canonical_json(
                dict(Counter(str(label) for label in labels)))):
        raise ValueError("Población histórica distinta de validation autorizada.")
    original = _json_payload(metrics_payload)
    if not isinstance(original, dict):
        raise ValueError("El informe histórico debe ser un objeto JSON.")
    original_metrics = original.get("metrics", original)
    if not isinstance(original_metrics, dict):
        raise ValueError("Las métricas históricas deben ser un objeto JSON.")
    scores = score_metadata = None
    if method == "FCN":
        predicted = _json_payload(prediction_payload)
        if (not isinstance(predicted, dict)
                or set(predicted) != {"ids", "predictions", "scores", "metrics"}
                or guards.canonical_json(predicted["metrics"]) != guards.canonical_json(original_metrics)):
            raise ValueError("Las dos evaluaciones históricas FCN no coinciden.")
        predicted_ids, predicted_labels = predicted["ids"], predicted["predictions"]
        scores, score_metadata = predicted["scores"], original_metrics.get("score_metadata")
        if score_metadata != {"kind": "probability", "calibrated": False, "source": "FCN_softmax_AFIB"}:
            raise ValueError("Scores FCN históricos sin semántica autorizada.")
        guards.validate_scientific_identity(original_metrics.get("identity"), identity)
    else:
        reader = csv.DictReader(io.StringIO(prediction_payload.decode("utf-8"), newline=""))
        columns = {"candidate_id", "record_id", "group_id", "window_id", "end_sample",
                   "target_class", "predicted_class"}
        if method == "RF-G2":
            columns |= {"duration_s", "pair_window_id_10s"}
        if (reader.fieldnames is None or len(reader.fieldnames) != len(columns)
                or set(reader.fieldnames) != columns):
            raise ValueError("Schema CSV histórico desconocido o duplicado.")
        entries = list(reader)
        allowed = {"dummy_most_frequent_10s"} if method == "Dummy" else {"rf_g2_5s", "rf_g2_10s"}
        if any(None in row or set(row) != columns or row["candidate_id"] not in allowed for row in entries):
            raise ValueError("CSV histórico con candidato, columnas o filas inesperados.")
        selected = "dummy_most_frequent_10s" if method == "Dummy" else "rf_g2_10s"
        entries = [row for row in entries if row["candidate_id"] == selected]
        if method == "RF-G2" and (original.get("candidate_id") != selected
                                      or type(original.get("duration_s")) is not int
                                      or original["duration_s"] != 10):
            raise ValueError("El informe RF no corresponde a diez segundos.")
        predicted_ids = [row["window_id"] for row in entries]
        guards.assert_alignment(ids, historical_csv_ids=predicted_ids)
        predicted_labels = []
        for entry, row in zip(entries, rows):
            if (any(entry[key] != str(row[key]) for key in ("record_id", "group_id", "end_sample", "target_class"))
                    or entry["predicted_class"] not in ("0", "1")
                    or method == "RF-G2" and (entry["duration_s"] != "10"
                                                or entry["pair_window_id_10s"] != row["window_id"])):
                raise ValueError("CSV histórico sin identidad, clase o cobertura completa acreditada.")
            predicted_labels.append(int(entry["predicted_class"]))
    if (not isinstance(predicted_labels, list)
            or any(type(value) is not int or value not in (0, 1) for value in predicted_labels)):
        raise ValueError("Las predicciones históricas deben conservar clases binarias explícitas.")
    report = evaluate_windows(
        authorized_ids=ids, window_ids=ids, predicted_ids=predicted_ids,
        y_true=labels, group_ids=groups, y_pred=predicted_labels,
        identity=identity, expected_identity=identity, scores=scores, score_metadata=score_metadata)
    if method == "FCN":
        if guards.canonical_json(report) != guards.canonical_json(original_metrics):
            raise ValueError("Evaluación FCN distinta de la recomputación de sus predicciones persistidas.")
    else:
        def equal(observed, expected):
            if isinstance(expected, float):
                return (type(observed) in (int, float) and math.isfinite(observed)
                        and math.isclose(observed, expected, rel_tol=0, abs_tol=1e-15))
            return guards.canonical_json(observed) == guards.canonical_json(expected)

        def validate_legacy(legacy, operational, grouped=False):
            # El nombre legacy specificity_N denota recall_N. En #120 ese
            # mismo cociente se nombra specificity_AFIB (AFIB positiva).
            expected = {"pairs": operational["total"],
                        "confusion_matrix": [r[:2] for r in operational["confusion_matrix"]],
                        "balanced_accuracy": operational["balanced_accuracy"],
                        "recall_AFIB": operational["recall_AFIB"], "recall_N": operational["recall_N"],
                        "sensitivity_AFIB": operational["sensitivity_AFIB"],
                        "specificity_N": operational["specificity_AFIB"]}
            if grouped:
                expected["by_class"] = operational["support"]
            else:
                expected.update({key: operational[key] for key in (
                    "macro_f1", "support", "positive_class", "precision_AFIB", "precision_N", "f1_AFIB", "f1_N")})
                expected["class_order"] = [0, 1]
                expected["confusion_matrix_normalized_true"] = [
                    [count / sum(row) if sum(row) else 0.0 for count in row[:2]]
                    for row in operational["confusion_matrix"]]
            if (not isinstance(legacy, dict)
                    or any(key not in legacy or not equal(legacy[key], value) for key, value in expected.items())):
                raise ValueError("Métricas históricas incompatibles con predicciones, soporte o grupos.")
        validate_legacy(original_metrics, report)
        if set(original_metrics.get("by_group", {})) != set(report["by_group"]):
            raise ValueError("Grupos históricos ausentes o añadidos.")
        for group, group_report in report["by_group"].items():
            validate_legacy(original_metrics["by_group"][group], group_report, True)
    return {"method": method, "report": report, "report_sha256": guards.digest_json(report),
            "source_refs": deepcopy(expected_source_hashes),
            "historical_identity_sha256": historical_identity_sha256,
            "historical_identity_kind": "frozen_implementation" if method == "FCN" else "scientific_experiment",
            "normalization": "RECOMPUTED_FROM_PERSISTED_PREDICTIONS_ONLY",
            "legacy_2x2_expanded_with_proven_zero_unavailable": method != "FCN",
            "new_predictions": False, "historical_retraining": False}


def compare_persisted_evaluations(current_report, historical_reports, *, current_method,
                                 expected_identity, authorized_rows, expected_report_hashes):
    """Interfaz sin E/S ni predictor para resúmenes operacionales ya auditados.

    El llamador de fase B debe aportar salidas normalizadas de evaluate_windows
    y hashes esperados procedentes del inventario verificado. Los resúmenes
    antiguos 2x2 de Dummy/RF requieren una adaptación explícita auditada antes
    de llamar aquí; no se infieren identidades ni se inventa detalle por grupo.
    Se copian métricas persistidas, sin recalcular predicciones ni hacer ranking.
    """
    historical_only = current_report is None and current_method is None
    if (not historical_only and (current_method not in ("svm", "lightgbm")
                                or not isinstance(current_report, dict)) or not historical_reports
            or not set(historical_reports) <= {"Dummy", "RF-G2", "FCN"}):
        raise ValueError("Métodos comparables desconocidos o históricos ausentes.")
    reports = ({**historical_reports} if historical_only else {"CURRENT": current_report, **historical_reports})
    if set(expected_report_hashes) != set(reports):
        raise ValueError("Falta identidad externa de algún informe persistido.")
    ids = [r["window_id"] for r in authorized_rows]
    guards.assert_alignment(ids)
    if any(type(r["target_class"]) is not int or r["target_class"] not in (0, 1)
           or r.get("split") != "validation" for r in authorized_rows):
        raise ValueError("Comparación limitada a validation autorizada.")
    reference_rows = [{k: r[k] for k in ("window_id", "target_class", "group_id")} for r in authorized_rows]
    if (expected_identity.get("split") != "validation"
            or expected_identity.get("population_ids_sha256") != guards.digest_json(ids)
            or expected_identity.get("reference_rows_sha256") != guards.digest_json(reference_rows)):
        raise ValueError("La identidad esperada no acredita IDs, etiquetas y grupos autorizados.")
    groups = sorted({r["group_id"] for r in authorized_rows})
    selected = ("macro_f1", "balanced_accuracy", "recall_AFIB", "specificity_AFIB", "coverage")
    table = []
    for name, report in reports.items():
        if guards.digest_json(report) != expected_report_hashes[name]:
            raise ValueError("Informe persistido alterado respecto al inventario autorizado.")
        guards.validate_scientific_identity(report["identity"], expected_identity)
        if report.get("identity_sha256") != guards.digest_json(expected_identity):
            raise ValueError("Identidad de evaluación incompatible.")
        guards.assert_alignment(ids, persisted_ids=report["window_ids"])
        if (report.get("scope") != "PRIMARY_OPERATIONAL" or report.get("group_count") != len(groups)
                or set(report.get("by_group", {})) != set(groups)
                or report.get("window_ids_sha256") != guards.digest_json(ids)):
            raise ValueError("Protocolo, grupos u orden distintos de la población común.")
        def validate_slice(part, rows):
            expected_ids = [r["window_id"] for r in rows]
            guards.assert_alignment(expected_ids, persisted_ids=part["window_ids"])
            support = {str(c): sum(r["target_class"] == c for r in rows) for c in (0, 1)}
            matrix = part.get("confusion_matrix")
            if (part.get("total") != len(rows) or part.get("support") != support
                    or not isinstance(matrix, list) or len(matrix) != 2
                    or any(not isinstance(row, list) or len(row) != 3 for row in matrix)
                    or any(type(n) is not int or n < 0 for row in matrix for n in row)
                    or [sum(row) for row in matrix] != [support["0"], support["1"]]
                    or part.get("window_ids_sha256") != guards.digest_json(expected_ids)):
                raise ValueError("Denominadores/soporte/confusión incompatibles.")
            return {key: deepcopy(part[key]) for key in (
                *selected, "confusion_matrix", "support", "total", "available", "unavailable", "by_class")}
        overall = validate_slice(report, authorized_rows)
        per_group = {group: validate_slice(report["by_group"][group],
                                          [r for r in authorized_rows if r["group_id"] == group])
                     for group in groups}
        if any(sum(per_group[g]["confusion_matrix"][r][c] for g in groups)
               != overall["confusion_matrix"][r][c] for r in range(2) for c in range(3)):
            raise ValueError("La confusión agregada no conserva los resultados por grupo.")
        table.append({"method": current_method if name == "CURRENT" else name,
                      "persisted_report_sha256": expected_report_hashes[name],
                      "metrics": overall, "by_group": per_group,
                      "score_metadata": deepcopy(report.get("score_metadata"))})
    return {"scope": "DESCRIPTIVE_COMMON_DEVELOPMENT", "window_ids_sha256": guards.digest_json(ids),
            "rows": table, "new_predictions": False, "historical_retraining": False,
            "superiority_claim": False}
