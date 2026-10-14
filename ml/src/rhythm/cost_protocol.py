"""#120: contrato de costes y población prefijada; no ejecuta benchmarks.

Este módulo no carga señales/modelos, importa bibliotecas GPU ni llama a un
predictor. Los valores medidos los aportará el runner futuro. NOT_MEASURED no
equivale a cero. La latencia principal incluye receta, extracción, transferencia
y modelo; sus fases pueden solaparse y no se suman para reconstruir el total.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import PurePosixPath


SCHEMA_VERSION = "rhythm_cost_protocol/1.0.0"
COST_RECORD_SCHEMA_VERSION = "rhythm_cost_record/1.1.0"
NOT_MEASURED = "NOT_MEASURED"
NOT_APPLICABLE = "NOT_APPLICABLE"
SELECTION = "round_robin_sorted_group_then_original_common_order"
TIME_FIELDS = (
    "fit_wall_seconds", "preparation_wall_seconds", "g1_extraction_wall_seconds",
    "g2_extraction_wall_seconds", "transfer_wall_seconds", "model_wall_seconds",
    "full_inference_wall_seconds",
)
RESOURCE_FIELDS = (
    "process_peak_RSS_bytes", "cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes",
    "model_only_size_bytes", "deployment_artifacts_size_bytes",
)
ENVIRONMENT_FIELDS = (
    "hardware_id", "cpu_model", "logical_cpus", "ram_bytes", "gpu_model",
    "gpu_count", "cuda_available", "cuda_runtime_version", "cuda_driver_version",
    "python_version", "libraries", "threads", "training_batch_size", "seed",
    "determinism",
)
EXECUTION_CONTEXT_FIELDS = (
    "method_id", "backend", "device_type", "uses_g1", "uses_g2",
    "uses_host_device_transfer", "parameter_count_policy",
)
PREDICTION_STATES = ("PREDICTION_AVAILABLE", "UNAVAILABLE", "FAILURE", NOT_MEASURED)


def _digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         allow_nan=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value))


def _population_rows(population):
    """Solo metadata explícita: orden, IDs, grupos y split autorizado."""
    if not isinstance(population, (list, tuple)) or not population:
        raise ValueError("La población de coste no puede estar vacía.")
    rows, ids = [], set()
    for row in population:
        if not isinstance(row, dict) or row.get("split") not in ("train", "validation"):
            raise ValueError("Solo se admite desarrollo autorizado, nunca test.")
        identifier = row.get("window_id", row.get("window_id_10s"))
        group = row.get("group_id")
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError("IDs de coste vacíos o duplicados.")
        if not isinstance(group, str) or not group:
            raise ValueError("Grupo de coste ausente.")
        ids.add(identifier)
        rows.append({"window_id": identifier, "group_id": group, "split": row["split"]})
    if len({row["split"] for row in rows}) != 1:
        raise ValueError("Una población de coste no mezcla train y validation.")
    return rows


def _select_rows(rows, maximum):
    by_group = defaultdict(list)
    for row in rows:
        by_group[row["group_id"]].append(row)
    selected = []
    for index in range(max(len(group) for group in by_group.values())):
        for group in sorted(by_group):
            if index < len(by_group[group]) and len(selected) < maximum:
                selected.append(by_group[group][index])
        if len(selected) == maximum:
            break
    return selected


def make_cost_policy(population, population_identity, *, historical_policy=None,
                     maximum_windows=100):
    """Prefija hasta 100 IDs sin etiquetas/resultados, sin medir ni inferir.

    La selección heredada de #103 es round-robin de grupos ordenados, conservando
    el orden original dentro del grupo. Si se aporta su policy histórica, sus
    100 IDs y hash deben coincidir exactamente: no se la reescribe o corrige.
    """
    if type(maximum_windows) is not int or not 1 <= maximum_windows <= 100:
        raise ValueError("La muestra requiere entre 1 y 100 ventanas.")
    if not _sha256(population_identity):
        raise ValueError("La población requiere identidad SHA-256 explícita.")
    rows = _population_rows(population)
    selected = _select_rows(rows, maximum_windows)
    ids = [row["window_id"] for row in selected]
    if historical_policy is not None:
        if (historical_policy.get("pair_selection") != SELECTION
                or historical_policy.get("batch_size") != 1
                or historical_policy.get("warmups") != 10
                or historical_policy.get("pair_ids") != ids
                or historical_policy.get("pair_ids_sha256") != _digest(ids)
                or historical_policy.get("measurement_pairs") != len(ids)):
            raise ValueError("La población/coste no coincide con la política histórica #103.")
    policy = {
        "schema_version": SCHEMA_VERSION,
        "population_identity": population_identity,
        "population_size": len(rows),
        "population_ids_sha256": _digest(rows),
        "population_split": rows[0]["split"],
        "maximum_windows": maximum_windows,
        "selected_window_ids": ids,
        "selected_group_ids": [row["group_id"] for row in selected],
        "selected_window_ids_sha256": _digest(ids),
        "sample_size": len(ids),
        "sampling_algorithm": SELECTION,
        "batch_size": 1,
        "warmups": 10,
        "warmup_policy": "after_fit_before_timing_first_10_selected_in_order_cycle_if_fewer",
        "warmup_window_ids": [ids[index % len(ids)] for index in range(10)],
        "repetitions_per_window": 1,
        "clock": "time.perf_counter",
        "clock_kind": "monotonic_elapsed_wall_time",
        "latency_unit": "seconds",
        "p95_method": "linear",
        "measurement_order": "frozen_selected_window_ids",
        "full_latency_includes": ["preparation", "G1_if_used", "G2_if_used",
                                  "host_device_transfer_if_used", "predictor"],
        "full_latency_excludes": ["fit", "warmups", "acquisition_wait",
                                  "model_loading", "dataset_disk_IO_and_initial_hashing"],
        "gpu_timing_policy": "synchronize_device_before_start_and_after_end_if_CUDA_used",
        "stage_totals_additive": False,
        "historical_policy_reused": historical_policy is not None,
    }
    policy["policy_sha256"] = _digest(policy)
    return policy


def validate_cost_policy(policy, population=None):
    if not isinstance(policy, dict) or policy.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Esquema de costes incompatible.")
    if policy.get("policy_sha256") != _digest({k: v for k, v in policy.items() if k != "policy_sha256"}):
        raise ValueError("Identidad de política de costes modificada.")
    for key in ("population_identity", "population_ids_sha256", "selected_window_ids_sha256"):
        if not _sha256(policy.get(key)):
            raise ValueError("Referencia SHA-256 de coste inválida.")
    ids, groups = policy.get("selected_window_ids"), policy.get("selected_group_ids")
    maximum, size, total = policy.get("maximum_windows"), policy.get("sample_size"), policy.get("population_size")
    if (type(maximum) is not int or not 1 <= maximum <= 100
            or type(size) is not int or type(total) is not int or not 1 <= size <= min(maximum, total)
            or not isinstance(ids, list) or not isinstance(groups, list)
            or len(ids) != size or len(groups) != size
            or any(not isinstance(v, str) or not v for v in ids + groups)
            or len(set(ids)) != size
            or _digest(ids) != policy["selected_window_ids_sha256"]):
        raise ValueError("IDs/tamaño de muestra de coste inválidos.")
    if (policy.get("population_split") not in ("train", "validation")
            or policy.get("batch_size") != 1 or policy.get("warmups") != 10
            or policy.get("repetitions_per_window") != 1
            or policy.get("sampling_algorithm") != SELECTION
            or policy.get("clock") != "time.perf_counter"
            or policy.get("clock_kind") != "monotonic_elapsed_wall_time"
            or policy.get("latency_unit") != "seconds"
            or policy.get("p95_method") != "linear"
            or policy.get("measurement_order") != "frozen_selected_window_ids"
            or policy.get("warmup_policy") != "after_fit_before_timing_first_10_selected_in_order_cycle_if_fewer"
            or policy.get("warmup_window_ids") != [ids[index % len(ids)] for index in range(10)]
            or policy.get("gpu_timing_policy") != "synchronize_device_before_start_and_after_end_if_CUDA_used"
            or policy.get("full_latency_includes") != ["preparation", "G1_if_used", "G2_if_used",
                                                        "host_device_transfer_if_used", "predictor"]
            or policy.get("full_latency_excludes") != ["fit", "warmups", "acquisition_wait",
                                                        "model_loading", "dataset_disk_IO_and_initial_hashing"]
            or type(policy.get("historical_policy_reused")) is not bool
            or policy.get("stage_totals_additive") is not False):
        raise ValueError("Receta de medición de coste incompatible.")
    if population is not None:
        rows = _population_rows(population)
        selected = _select_rows(rows, maximum)
        if (_digest(rows) != policy["population_ids_sha256"] or len(rows) != total
                or rows[0]["split"] != policy["population_split"]
                or [r["window_id"] for r in selected] != ids
                or [r["group_id"] for r in selected] != groups):
            raise ValueError("La población de coste diverge de la prefijada.")
    return True


def measurement(value=None, *, unit, source=None):
    """Crea una observación explícita o un faltante; cero nunca es un faltante."""
    result = {"status": NOT_MEASURED if value is None else "MEASURED",
              "value": value, "unit": unit, "source": source}
    _validate_measurement(result, unit)
    return result


def not_applicable(reason, *, unit=None):
    """Ausencia por diseño, justificada; nunca sustituye una medida faltante.

    Sin unidad representa metadata de entorno no aplicable. Con unidad crea
    una observación sin valor numérico; el contexto del método decide si se
    permite declarar esa etapa/recurso no aplicable.
    """
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("NOT_APPLICABLE requiere una razón explícita.")
    result = {"status": NOT_APPLICABLE, "reason": reason}
    if unit is not None:
        result.update(value=None, unit=unit, source=None)
        _validate_measurement(result, unit)
    return result


def _validate_measurement(item, unit):
    if unit not in ("seconds", "bytes", "count") or not isinstance(item, dict):
        raise ValueError("Observación de coste/unidad incompatible.")
    expected = {"status", "value", "unit", "source"}
    if item.get("status") == NOT_APPLICABLE:
        expected.add("reason")
    if set(item) != expected or item["unit"] != unit:
        raise ValueError("Observación de coste/unidad incompatible.")
    if item["status"] == NOT_APPLICABLE:
        if (item["value"] is not None or item["source"] is not None
                or not isinstance(item["reason"], str) or not item["reason"].strip()):
            raise ValueError("NOT_APPLICABLE requiere razón y valor/origen numéricos ausentes.")
        return
    if item["status"] == NOT_MEASURED:
        if item["value"] is not None or item["source"] is not None:
            raise ValueError("NOT_MEASURED exige valor/origen ausentes, no cero.")
        return
    value = item["value"]
    if (item["status"] != "MEASURED" or isinstance(value, bool)
            or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0
            or not isinstance(item["source"], str) or not item["source"]
            or (unit in ("bytes", "count") and type(value) is not int)):
        raise ValueError("Medida de coste no finita, negativa o sin procedencia.")


def elapsed_seconds(start, end):
    """Resta dos lecturas monotónicas aportadas; los tests usan reloj falso."""
    for value in (start, end):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Lectura monotónica inválida.")
    if end < start:
        raise ValueError("El reloj monotónico no puede retroceder.")
    return end - start


def make_cost_record(policy, *, environment=None, execution_context=None):
    """Plantilla versionable; no consulta hardware ni ejecuta entrenamiento."""
    validate_cost_policy(policy)
    env = {key: NOT_MEASURED for key in ENVIRONMENT_FIELDS}
    if environment is not None:
        if not isinstance(environment, dict) or set(environment) - set(env):
            raise ValueError("Campos de entorno de coste no reconocidos.")
        env.update(deepcopy(environment))
    context = {key: NOT_MEASURED for key in EXECUTION_CONTEXT_FIELDS}
    if execution_context is not None:
        if not isinstance(execution_context, dict) or set(execution_context) - set(context):
            raise ValueError("Campos de contexto de ejecución no reconocidos.")
        context.update(deepcopy(execution_context))
    record = {
        "schema_version": SCHEMA_VERSION,
        "cost_record_schema_version": COST_RECORD_SCHEMA_VERSION,
        "status": "TEMPLATE_NOT_EXECUTED",
        "policy_sha256": policy["policy_sha256"],
        "population_identity": policy["population_identity"],
        "environment": env,
        "execution_context": context,
        "timings": {key: measurement(unit="seconds") for key in TIME_FIELDS},
        "resources": {key: measurement(unit="bytes") for key in RESOURCE_FIELDS},
        "parameters": {key: measurement(unit="count") for key in ("trainable", "total")},
        "latency_batch1": {
            "status": NOT_MEASURED,
            "window_ids": list(policy["selected_window_ids"]),
            "warmups_completed": measurement(unit="count"),
            "samples_seconds": [],
            "median_seconds": measurement(unit="seconds"),
            "p95_seconds": measurement(unit="seconds"),
        },
        "prediction_outcomes": {
            "status": NOT_MEASURED,
            "rows": [{"window_id": identifier, "prediction_status": NOT_MEASURED, "reason": None}
                     for identifier in policy["selected_window_ids"]],
            "counts": {state: policy["sample_size"] if state == NOT_MEASURED else 0
                       for state in PREDICTION_STATES},
            "timing_success_does_not_imply_prediction_available": True,
        },
        "artifact_manifest_status": NOT_MEASURED,
        "artifacts": [],
        "artifact_entry_template": {
            "path": NOT_MEASURED, "sha256": NOT_MEASURED,
            "format": NOT_MEASURED, "role": NOT_MEASURED,
            "size_bytes": measurement(unit="bytes"),
        },
        "resource_sources_required": {
            "process_peak_RSS_bytes": "OS_process_peak_RSS_with_platform_unit_conversion",
            "cuda_peak_allocated_bytes": "CUDA_peak_allocated_since_explicit_reset",
            "cuda_peak_reserved_bytes": "CUDA_peak_reserved_since_explicit_reset",
            "model_only_size_bytes": "persisted_model_file_size",
            "deployment_artifacts_size_bytes": "sum_of_identified_deployment_files_without_duplicates",
        },
        "gpu_resources_missing_policy": "NOT_APPLICABLE_with_reason_if_CPU_NOT_MEASURED_if_used_but_unavailable",
        "cost_scope": "descriptive_not_speedup_claim_across_different_runs",
    }
    validate_cost_record(record, policy)
    return record


def _validate_execution_applicability(record):
    """Relaciona aplicabilidad declarada con costes, sin inferir uso por hardware."""
    context = record.get("execution_context")
    if not isinstance(context, dict) or set(context) != set(EXECUTION_CONTEXT_FIELDS):
        raise ValueError("Falta el contexto explícito de método/backend/aplicabilidad.")
    for key, value in context.items():
        if value == NOT_MEASURED:
            continue
        if key in ("uses_g1", "uses_g2", "uses_host_device_transfer"):
            valid = type(value) is bool
        elif key == "device_type":
            valid = value in ("cpu", "cuda")
        elif key == "parameter_count_policy":
            valid = value in ("COUNTED", NOT_APPLICABLE)
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if not valid:
            raise ValueError("Contexto de método/backend/aplicabilidad inválido.")
    complete = record["status"] == "MEASURED"
    if complete and any(value == NOT_MEASURED for value in context.values()):
        raise ValueError("MEASURED requiere contexto de ejecución completo.")
    env = record["environment"]
    if complete and any(value == NOT_MEASURED for value in env.values()):
        raise ValueError("MEASURED requiere entorno completo; faltantes => PARTIALLY_MEASURED.")
    device = context["device_type"]
    if device == "cuda":
        cuda_fields = ("gpu_model", "gpu_count", "cuda_runtime_version", "cuda_driver_version")
        if (env["cuda_available"] is not True or type(env["gpu_count"]) is not int
                or env["gpu_count"] < 1
                or any(isinstance(env[key], dict) for key in cuda_fields)):
            raise ValueError("Uso CUDA requiere disponibilidad y metadata CUDA/GPU aplicables.")

    def check(section, key, applicable):
        status = record[section][key]["status"]
        if applicable == NOT_MEASURED:
            if status == NOT_APPLICABLE:
                raise ValueError("NOT_APPLICABLE requiere aplicabilidad resuelta por el método.")
            return
        expected = "MEASURED" if applicable else NOT_APPLICABLE
        if status == NOT_MEASURED and not complete:
            return
        if status != expected:
            raise ValueError("Coste aplicable ausente/incompatible: usar PARTIALLY_MEASURED.")

    for key in ("fit_wall_seconds", "preparation_wall_seconds", "model_wall_seconds",
                "full_inference_wall_seconds"):
        check("timings", key, True)
    for key, flag in (("g1_extraction_wall_seconds", "uses_g1"),
                      ("g2_extraction_wall_seconds", "uses_g2"),
                      ("transfer_wall_seconds", "uses_host_device_transfer")):
        check("timings", key, context[flag])
    for key in ("process_peak_RSS_bytes", "model_only_size_bytes", "deployment_artifacts_size_bytes"):
        check("resources", key, True)
    for key in ("cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
        check("resources", key, NOT_MEASURED if device == NOT_MEASURED else device == "cuda")
    parameter_policy = context["parameter_count_policy"]
    for key in ("trainable", "total"):
        check("parameters", key, NOT_MEASURED if parameter_policy == NOT_MEASURED
              else parameter_policy == "COUNTED")


def validate_cost_record(record, policy):
    """Valida plantilla o costes suministrados; nunca mide ni predice."""
    validate_cost_policy(policy)
    if (not isinstance(record, dict) or record.get("schema_version") != SCHEMA_VERSION
            or record.get("cost_record_schema_version") != COST_RECORD_SCHEMA_VERSION
            or record.get("policy_sha256") != policy["policy_sha256"]
            or record.get("population_identity") != policy["population_identity"]
            or record.get("status") not in ("TEMPLATE_NOT_EXECUTED", "PARTIALLY_MEASURED", "MEASURED")):
        raise ValueError("Identidad/estado del registro de costes incompatible.")
    env = record.get("environment", {})
    if set(env) != set(ENVIRONMENT_FIELDS) or any(v is None for v in env.values()):
        raise ValueError("Entorno incompleto: usar NOT_MEASURED para los campos ausentes.")
    try:
        _digest(env)
    except (TypeError, ValueError) as exc:
        raise ValueError("Entorno no serializable o con valores no finitos.") from exc
    integer_fields = {"logical_cpus", "ram_bytes", "gpu_count", "threads", "training_batch_size", "seed"}
    for key, value in env.items():
        if value == NOT_MEASURED:
            continue
        if isinstance(value, dict) and value.get("status") == NOT_APPLICABLE:
            if (key not in ("gpu_model", "cuda_runtime_version", "cuda_driver_version", "training_batch_size")
                    or set(value) != {"status", "reason"}
                    or not isinstance(value["reason"], str) or not value["reason"].strip()):
                raise ValueError("Metadata no aplicable sin razón o en campo común obligatorio.")
            continue
        if key in integer_fields:
            minimum = 0 if key in ("seed", "gpu_count") else 1
            if type(value) is not int or value < minimum:
                raise ValueError("Conteo/recurso/seed del entorno inválido.")
        elif key == "cuda_available":
            if type(value) is not bool:
                raise ValueError("Disponibilidad CUDA requiere booleano o NOT_MEASURED.")
        elif key == "libraries":
            if not isinstance(value, dict) or not value or any(
                    not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
                    or v in (NOT_MEASURED, NOT_APPLICABLE)
                    for k, v in value.items()):
                raise ValueError("Versiones de bibliotecas sin origen explícito.")
        elif key == "determinism":
            if not isinstance(value, dict) or not value or any(
                    not isinstance(k, str) or not k.strip()
                    or (type(v) is not bool and (not isinstance(v, str) or not v.strip()
                                                or v in (NOT_MEASURED, NOT_APPLICABLE)))
                    for k, v in value.items()):
                raise ValueError("Determinismo requiere flags/política explícitos o NOT_MEASURED.")
        elif not isinstance(value, str) or not value.strip() or value == NOT_APPLICABLE:
            raise ValueError("Identificador/versión de entorno inválido.")
    timings, resources = record.get("timings", {}), record.get("resources", {})
    if set(timings) != set(TIME_FIELDS) or set(resources) != set(RESOURCE_FIELDS):
        raise ValueError("Faltan etapas, extracción o recursos del coste completo.")
    for item in timings.values():
        _validate_measurement(item, "seconds")
    for item in resources.values():
        _validate_measurement(item, "bytes")
    parameters = record.get("parameters", {})
    if set(parameters) != {"trainable", "total"}:
        raise ValueError("Falta el número de parámetros total/entrenables.")
    for item in parameters.values():
        _validate_measurement(item, "count")
    if (all(item["status"] == "MEASURED" for item in parameters.values())
            and parameters["trainable"]["value"] > parameters["total"]["value"]):
        raise ValueError("Los parámetros entrenables no pueden superar el total.")
    outcomes = record.get("prediction_outcomes", {})
    outcome_rows = outcomes.get("rows")
    if (not isinstance(outcome_rows, list) or len(outcome_rows) != policy["sample_size"]
            or outcomes.get("timing_success_does_not_imply_prediction_available") is not True):
        raise ValueError("Cada ID de coste conserva su resultado, incluso indisponibilidad/fallo.")
    outcome_counts = {state: 0 for state in PREDICTION_STATES}
    for identifier, row in zip(policy["selected_window_ids"], outcome_rows):
        if (not isinstance(row, dict) or set(row) != {"window_id", "prediction_status", "reason"}
                or row["window_id"] != identifier or row["prediction_status"] not in PREDICTION_STATES):
            raise ValueError("IDs/orden/estado de predicciones de coste incompatibles.")
        state = row["prediction_status"]
        if state in ("UNAVAILABLE", "FAILURE"):
            if not isinstance(row["reason"], str) or not row["reason"].strip():
                raise ValueError("Indisponibilidad/fallo requieren un motivo explícito.")
        elif row["reason"] is not None:
            raise ValueError("Una predicción disponible/no medida no declara motivo de fallo.")
        outcome_counts[state] += 1
    if outcomes.get("counts") != outcome_counts or any(type(v) is not int for v in outcomes["counts"].values()):
        raise ValueError("Los contadores de predicción no reproducen los IDs prefijados.")
    expected_outcome_status = (NOT_MEASURED if outcome_counts[NOT_MEASURED] == policy["sample_size"]
                               else "PARTIALLY_RECORDED" if outcome_counts[NOT_MEASURED]
                               else "RECORDED")
    if outcomes.get("status") != expected_outcome_status:
        raise ValueError("Estado agregado de predicciones incompatible con sus filas.")
    artifacts = record.get("artifacts")
    artifact_status = record.get("artifact_manifest_status")
    template = record.get("artifact_entry_template")
    expected_template = {"path": NOT_MEASURED, "sha256": NOT_MEASURED,
                         "format": NOT_MEASURED, "role": NOT_MEASURED,
                         "size_bytes": measurement(unit="bytes")}
    if template != expected_template or not isinstance(artifacts, list):
        raise ValueError("Falta la plantilla de formato/listado de artefactos.")
    if artifact_status == NOT_MEASURED:
        if artifacts:
            raise ValueError("Un inventario no medido no contiene artefactos.")
    elif artifact_status == "MEASURED":
        if not artifacts:
            raise ValueError("El inventario medido requiere artefactos identificados.")
        seen = set()
        for entry in artifacts:
            if not isinstance(entry, dict) or set(entry) != set(expected_template):
                raise ValueError("Referencia de artefacto incompleta.")
            path = entry["path"]
            if (not isinstance(path, str) or not path or "\\" in path or "\x00" in path
                    or PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts
                    or path == "." or PurePosixPath(path).as_posix() != path
                    or path in seen):
                raise ValueError("Artefacto requiere ruta relativa canónica sin alias/duplicados/traversal.")
            seen.add(path)
            if (not _sha256(entry["sha256"]) or not isinstance(entry["format"], str) or not entry["format"]
                    or entry["role"] not in ("model", "recipe", "representation", "implementation", "other")):
                raise ValueError("Hash, formato o papel del artefacto inválido.")
            _validate_measurement(entry["size_bytes"], "bytes")
            if entry["size_bytes"]["status"] != "MEASURED":
                raise ValueError("Inventario medido requiere tamaños con origen explícito.")
        total_size = sum(entry["size_bytes"]["value"] for entry in artifacts)
        model_entries = [entry for entry in artifacts if entry["role"] == "model"]
        if not model_entries:
            raise ValueError("El inventario debe identificar al menos un archivo de modelo.")
        model_size = sum(entry["size_bytes"]["value"] for entry in model_entries)
        for field, expected in (("model_only_size_bytes", model_size),
                                ("deployment_artifacts_size_bytes", total_size)):
            measured = resources[field]
            if measured["status"] == "MEASURED" and measured["value"] != expected:
                raise ValueError("El tamaño total no reproduce el inventario de artefactos.")
    else:
        raise ValueError("Estado del inventario de artefactos inválido.")
    latency = record.get("latency_batch1", {})
    if latency.get("window_ids") != policy["selected_window_ids"]:
        raise ValueError("IDs/orden de latencias distintos de la muestra prefijada.")
    for key in ("median_seconds", "p95_seconds"):
        _validate_measurement(latency.get(key), "seconds")
    _validate_measurement(latency.get("warmups_completed"), "count")
    samples = latency.get("samples_seconds")
    if not isinstance(samples, list):
        raise ValueError("Las latencias requieren una lista en orden prefijado.")
    observed = [*timings.values(), *resources.values(), *parameters.values(), latency["warmups_completed"],
                latency["median_seconds"], latency["p95_seconds"]]
    if latency.get("status") == NOT_MEASURED:
        if samples or any(latency[k]["status"] != NOT_MEASURED for k in ("warmups_completed", "median_seconds", "p95_seconds")):
            raise ValueError("Latencia no medida no puede contener observaciones.")
    elif latency.get("status") == "MEASURED":
        if (len(samples) != policy["sample_size"]
                or latency["warmups_completed"]["value"] != 10
                or any(latency[k]["status"] != "MEASURED" for k in ("warmups_completed", "median_seconds", "p95_seconds"))):
            raise ValueError("Medición requiere diez calentamientos y todos los IDs prefijados.")
        for sample in samples:
            if sample is None:
                raise ValueError("Una fila de latencia medida no puede estar ausente.")
            _validate_measurement(measurement(sample, unit="seconds", source="supplied_latency_row"), "seconds")
        ordered = sorted(samples)
        middle = (len(ordered) - 1) * .5
        p95 = (len(ordered) - 1) * .95
        def quantile(position):
            lower = math.floor(position)
            upper = math.ceil(position)
            return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])
        for key, expected in (("median_seconds", quantile(middle)), ("p95_seconds", quantile(p95))):
            if not math.isclose(latency[key]["value"], expected, rel_tol=1e-12, abs_tol=1e-15):
                raise ValueError("Resumen de latencia no reproduce las filas suministradas.")
    else:
        raise ValueError("Estado de latencia inválido.")
    any_measured = any(item["status"] == "MEASURED" for item in observed)
    if record["status"] == "TEMPLATE_NOT_EXECUTED" and (any_measured or artifact_status == "MEASURED"
                                                       or outcomes["status"] != NOT_MEASURED):
        raise ValueError("Una plantilla no puede afirmar mediciones realizadas.")
    if record["status"] == "MEASURED" and latency["status"] != "MEASURED":
        raise ValueError("El coste completo requiere la latencia principal medida.")
    if record["status"] == "MEASURED" and artifact_status != "MEASURED":
        raise ValueError("El coste completo requiere un inventario de artefactos medido.")
    if record["status"] == "MEASURED" and outcomes["status"] != "RECORDED":
        raise ValueError("El coste completo conserva todos los estados de predicción por ID.")
    _validate_execution_applicability(record)
    return True
