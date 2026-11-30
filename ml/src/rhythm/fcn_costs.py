"""Costes FCN #123 mediante el contrato #120, sin cargar modelos ni reservar fits.

El llamador proporciona ventanas autorizadas, predictor y sincronización CUDA.
Una observación fallida se conserva y detiene las llamadas restantes. Las fases
pueden solaparse, por lo que no se suman para reconstruir la latencia total.
"""
from __future__ import annotations

from copy import deepcopy
import math
from numbers import Integral, Real
import os
from pathlib import Path
import platform
import re
import time

import cost_protocol as cost
from evaluation_guards import checked_path, digest_json, sha256_file


STAGES = ("preparation_wall_seconds", "transfer_wall_seconds", "model_wall_seconds")


def collect_environment(*, libraries, threads, training_batch_size, seed,
                        determinism, device_type, gpu_model=None, gpu_count=0,
                        cuda_runtime_version=None, cuda_driver_version=None):
    """Metadata local, sin NVML, importación de torch ni acceso a la GPU.

El runner aporta el dispositivo que realmente usa. CPU/RAM y versión del driver
proceden de /proc. El identificador de hardware omite hostname, usuario y rutas.
"""
    if device_type not in ("cpu", "cuda"):
        raise ValueError("Backend de costes debe ser cpu o cuda.")
    cpu_info = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    memory = Path("/proc/meminfo").read_text(encoding="utf-8")
    cpu = re.search(r"^model name\s*:\s*(.+)$", cpu_info, re.MULTILINE)
    ram = re.search(r"^MemTotal:\s*(\d+)\s+kB$", memory, re.MULTILINE)
    if cpu is None or ram is None or os.cpu_count() is None:
        raise ValueError("No se ha podido identificar CPU/RAM mediante /proc.")
    cpu_model, ram_bytes = cpu.group(1).strip(), int(ram.group(1)) * 1024
    if device_type == "cuda" and cuda_driver_version is None:
        text = Path("/proc/driver/nvidia/version").read_text(encoding="utf-8")
        match = re.search(r"Kernel Module(?:\s+for\s+\S+)?\s+(\d+(?:\.\d+)+)", text)
        if match is None:
            raise ValueError("Versión del driver NVIDIA no identificable.")
        cuda_driver_version = match.group(1)
    if device_type == "cuda" and (not gpu_model or not cuda_runtime_version
                                   or not cuda_driver_version or gpu_count < 1):
        raise ValueError("Falta metadata del dispositivo CUDA realmente usado.")
    unavailable = cost.not_applicable("La ejecución declarada utiliza CPU.")
    gpu = gpu_model if device_type == "cuda" else unavailable
    return {
        "hardware_id": "hardware_sha256:" + digest_json({
            "cpu": cpu_model, "logical_cpus": os.cpu_count(), "ram_bytes": ram_bytes,
            "gpu": gpu, "machine": platform.machine()}),
        "cpu_model": cpu_model, "logical_cpus": os.cpu_count(), "ram_bytes": ram_bytes,
        "gpu_model": gpu, "gpu_count": gpu_count if device_type == "cuda" else 0,
        "cuda_available": device_type == "cuda",
        "cuda_runtime_version": cuda_runtime_version if device_type == "cuda" else deepcopy(unavailable),
        "cuda_driver_version": cuda_driver_version if device_type == "cuda" else deepcopy(unavailable),
        "python_version": platform.python_version(), "libraries": dict(libraries),
        "threads": threads, "training_batch_size": training_batch_size, "seed": seed,
        "determinism": deepcopy(determinism),
    }


def artifact_inventory(root, artifact_paths):
    """Identifica únicamente archivos explícitos del despliegue de esta FCN."""
    entries, names = [], set()
    for item in artifact_paths:
        if not isinstance(item, dict) or set(item) != {"path", "format", "role"}:
            raise ValueError("Cada artefacto exige path, format y role.")
        name = item["path"]
        path = checked_path(root, name)
        if name != Path(name).as_posix() or name in names:
            raise ValueError("Alias o artefacto duplicado.")
        if item["role"] not in ("model", "recipe", "representation", "implementation", "other"):
            raise ValueError("Rol de artefacto no autorizado.")
        if not isinstance(item["format"], str) or not item["format"].strip():
            raise ValueError("Formato de artefacto no identificado.")
        names.add(name)
        entries.append((item, path))
    return [{**item, "sha256": sha256_file(path),
             "size_bytes": cost.measurement(path.stat().st_size, unit="bytes",
                                             source="explicit_FCN_artifact_inventory")}
            for item, path in entries]


def _context(environment, execution_context):
    if execution_context is not None:
        return deepcopy(execution_context)
    if type(environment.get("cuda_available")) is not bool:
        raise ValueError("El entorno debe declarar el backend usado.")
    cuda = environment["cuda_available"]
    return {"method_id": "FCN_1D", "backend": "pytorch",
            "device_type": "cuda" if cuda else "cpu", "uses_g1": False,
            "uses_g2": False, "uses_host_device_transfer": cuda,
            "parameter_count_policy": "COUNTED"}


def _empty(identifier, phase):
    return {"window_id": identifier, "phase": phase,
            "prediction_status": cost.NOT_MEASURED, "prediction": None,
            "score": None, "reason": None, "elapsed_seconds": None, "timings": None}


def _observe(identifier, phase, window, predict_one, clock, synchronize):
    observation = _empty(identifier, phase)
    started = None
    try:
        synchronize()
        started = clock()
        try:
            result = predict_one(window)
        finally:
            synchronize()
            observation["elapsed_seconds"] = cost.elapsed_seconds(started, clock())
        if not isinstance(result, tuple) or len(result) != 3:
            raise ValueError("El predictor devuelve (prediction, score, timings).")
        prediction, score, stages = result
        if not isinstance(stages, dict) or set(stages) != set(STAGES):
            raise ValueError("Fases de latencia incompletas o adicionales.")
        for value in stages.values():
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or value < 0:
                raise ValueError("Tiempo de fase no finito o negativo.")
        observation["timings"] = {key: float(value) for key, value in stages.items()}
        if prediction == "unavailable":
            if score is not None:
                raise ValueError("Una predicción unavailable no contiene score.")
            observation.update(prediction_status="UNAVAILABLE", prediction="unavailable",
                               reason="predictor_declared_unavailable")
        elif (not isinstance(prediction, Integral) or isinstance(prediction, bool)
              or prediction not in (0, 1) or not isinstance(score, Real)
              or isinstance(score, bool) or not math.isfinite(score) or not 0 <= score <= 1):
            raise ValueError("Predicción o probabilidad AFIB inválida.")
        else:
            observation.update(prediction_status="PREDICTION_AVAILABLE",
                               prediction=int(prediction), score=float(score))
    except Exception as error:
        observation.update(prediction_status="FAILURE", prediction=None, score=None,
                           reason=f"{type(error).__name__} during FCN cost observation")
    return observation


def _validate_observations(policy, observations, warmup_observations):
    if len(observations) != policy["sample_size"]:
        raise ValueError("Se conservan todos los IDs prefijados incluso sin medición.")
    for rows, ids, phase in ((observations, policy["selected_window_ids"], "measurement"),
                             (warmup_observations, policy["warmup_window_ids"], "warmup")):
        if len(rows) > len(ids):
            raise ValueError("Número de llamadas superior al protocolo de costes.")
        for item, identifier in zip(rows, ids):
            if set(item) != set(_empty(identifier, phase)) or item["window_id"] != identifier or item["phase"] != phase:
                raise ValueError("IDs, orden o campos de observación incompatibles.")
            state = item["prediction_status"]
            if state not in cost.PREDICTION_STATES:
                raise ValueError("Estado de coste no reconocido.")
            if state in ("FAILURE", "UNAVAILABLE") and (not isinstance(item["reason"], str) or not item["reason"].strip()):
                raise ValueError("El fallo o indisponibilidad exige motivo.")
            if state in ("PREDICTION_AVAILABLE", cost.NOT_MEASURED) and item["reason"] is not None:
                raise ValueError("Motivo de fallo incompatible con estado.")
            if item["elapsed_seconds"] is not None:
                cost.measurement(item["elapsed_seconds"], unit="seconds", source="observation")
            if item["timings"] is not None:
                if set(item["timings"]) != set(STAGES):
                    raise ValueError("Fases incompletas o adicionales.")
                for value in item["timings"].values():
                    cost.measurement(value, unit="seconds", source="observation")
            if state == cost.NOT_MEASURED and any(item[key] is not None for key in (
                    "prediction", "score", "elapsed_seconds", "timings")):
                raise ValueError("Una fila no medida no contiene observaciones.")
            if state == "PREDICTION_AVAILABLE":
                if (type(item["prediction"]) is not int or item["prediction"] not in (0, 1)
                        or isinstance(item["score"], bool) or not isinstance(item["score"], Real)
                        or not math.isfinite(item["score"]) or not 0 <= item["score"] <= 1
                        or item["elapsed_seconds"] is None or item["timings"] is None):
                    raise ValueError("Predicción disponible sin resultado/tiempos válidos.")
            if state == "UNAVAILABLE" and (item["prediction"] != "unavailable" or item["score"] is not None):
                raise ValueError("Predicción unavailable incompatible.")
            if state == "FAILURE" and (item["prediction"] is not None or item["score"] is not None):
                raise ValueError("Una llamada fallida no conserva una predicción.")
    if any(row["prediction_status"] != "PREDICTION_AVAILABLE" for row in warmup_observations[:-1]):
        raise ValueError("No se reintenta un calentamiento fallido.")
    if any(row["prediction_status"] == cost.NOT_MEASURED for row in warmup_observations):
        raise ValueError("La lista de calentamientos solo contiene llamadas observadas.")
    warmup_ok = len(warmup_observations) == 10 and all(
        row["prediction_status"] == "PREDICTION_AVAILABLE" for row in warmup_observations)
    if not warmup_ok and any(row["prediction_status"] != cost.NOT_MEASURED for row in observations):
        raise ValueError("No se mide latencia antes de completar diez calentamientos.")
    stopped = False
    for row in observations:
        if stopped and row["prediction_status"] != cost.NOT_MEASURED:
            raise ValueError("No se permiten llamadas después de un fallo o hueco.")
        stopped = stopped or row["prediction_status"] in ("FAILURE", cost.NOT_MEASURED)


def build_cost_record(*, policy, observations, warmup_observations, environment,
                      artifacts, fit_wall_seconds, peak_rss_bytes,
                      peak_cuda_allocated_bytes, peak_cuda_reserved_bytes,
                      parameter_counts, execution_context=None):
    """Construye/valida el contrato #120 exclusivamente desde evidencia recibida."""
    cost.validate_cost_policy(policy)
    _validate_observations(policy, observations, warmup_observations)
    context = _context(environment, execution_context)
    record = cost.make_cost_record(policy, environment=environment, execution_context=context)
    record["status"] = "PARTIALLY_MEASURED"
    m = lambda value, unit, source: cost.measurement(value, unit=unit, source=source if value is not None else None)
    record["timings"]["fit_wall_seconds"] = m(fit_wall_seconds, "seconds", "reserved_FCN_fit_wall")
    complete_warmups = len(warmup_observations) == 10 and all(
        row["prediction_status"] == "PREDICTION_AVAILABLE" for row in warmup_observations)
    complete_latency = complete_warmups and all(row["elapsed_seconds"] is not None for row in observations)
    for stage in STAGES:
        values = [row["timings"][stage] if row["timings"] is not None else None for row in observations]
        total = sum(values) if complete_warmups and all(value is not None for value in values) else None
        record["timings"][stage] = m(total, "seconds", "sum_of_frozen_cost_observation_stages")
    record["timings"]["full_inference_wall_seconds"] = m(
        sum(row["elapsed_seconds"] for row in observations) if complete_latency else None,
        "seconds", "sum_of_independently_measured_full_latencies")
    for stage in ("g1_extraction_wall_seconds", "g2_extraction_wall_seconds"):
        record["timings"][stage] = cost.not_applicable("La FCN recibe solo amplitudes.", unit="seconds")
    if not context["uses_host_device_transfer"]:
        record["timings"]["transfer_wall_seconds"] = cost.not_applicable(
            "Ejecución CPU sin transferencia host-dispositivo.", unit="seconds")
    record["resources"]["process_peak_RSS_bytes"] = m(peak_rss_bytes, "bytes", "OS_process_peak_RSS_bytes")
    for key, value in (("cuda_peak_allocated_bytes", peak_cuda_allocated_bytes),
                       ("cuda_peak_reserved_bytes", peak_cuda_reserved_bytes)):
        record["resources"][key] = (m(value, "bytes", "CUDA_peak_since_explicit_reset")
                                     if context["device_type"] == "cuda" else
                                     cost.not_applicable("Ejecución CPU.", unit="bytes"))
    if set(parameter_counts) != {"total", "trainable"}:
        raise ValueError("Recuento requiere total y trainable exclusivamente.")
    record["parameters"] = {key: m(value, "count", "FCN_parameter_inventory")
                            for key, value in parameter_counts.items()}
    record["artifacts"] = deepcopy(artifacts)
    if artifacts:
        record["artifact_manifest_status"] = "MEASURED"
        record["resources"]["model_only_size_bytes"] = m(
            sum(item["size_bytes"]["value"] for item in artifacts if item["role"] == "model"),
            "bytes", "explicit_FCN_artifact_inventory")
        record["resources"]["deployment_artifacts_size_bytes"] = m(
            sum(item["size_bytes"]["value"] for item in artifacts), "bytes", "explicit_FCN_artifact_inventory")
    outcomes = record["prediction_outcomes"]
    outcomes["rows"] = [{key: row[key] for key in ("window_id", "prediction_status", "reason")}
                        for row in observations]
    outcomes["counts"] = {state: sum(row["prediction_status"] == state for row in observations)
                          for state in cost.PREDICTION_STATES}
    missing = outcomes["counts"][cost.NOT_MEASURED]
    outcomes["status"] = (cost.NOT_MEASURED if missing == len(observations)
                           else "PARTIALLY_RECORDED" if missing else "RECORDED")
    if complete_latency:
        samples = [row["elapsed_seconds"] for row in observations]
        ordered = sorted(samples)
        def quantile(q):
            position = (len(ordered) - 1) * q
            low, high = math.floor(position), math.ceil(position)
            return ordered[low] + (position - low) * (ordered[high] - ordered[low])
        record["latency_batch1"].update(
            status="MEASURED", warmups_completed=m(10, "count", "completed_warmup_observations"),
            samples_seconds=samples, median_seconds=m(quantile(.5), "seconds", "linear_quantile_of_observations"),
            p95_seconds=m(quantile(.95), "seconds", "linear_quantile_of_observations"))
    cost.validate_cost_record(record, policy)
    # No se convierte un fallo en entrega completa aunque su llamada tenga tiempo.
    if outcomes["counts"]["PREDICTION_AVAILABLE"] == len(observations) and complete_latency:
        candidate = deepcopy(record)
        candidate["status"] = "MEASURED"
        try:
            cost.validate_cost_record(candidate, policy)
        except ValueError:
            pass  # Faltantes explícitos conservan PARTIALLY_MEASURED.
        else:
            record = candidate
    return record


def measure_inference_costs(*, policy, validation_rows, windows, predict_one,
                            environment, artifact_paths, root, fit_wall_seconds,
                            peak_rss_bytes, peak_cuda_allocated_bytes,
                            peak_cuda_reserved_bytes, parameter_counts,
                            clock=time.perf_counter, synchronize=None,
                            execution_context=None):
    """Diez calentamientos y una llamada por ID prefijado, sin reintentos.

``predict_one(window)`` devuelve ``(prediction, AFIB_probability, stages)``.
``stages`` contiene exactamente STAGES en segundos. El wrapper sincroniza
antes/después y mide independientemente la latencia total. Devuelve
``(cost_record, {"warmups": [...], "measurements": [...]})``.
"""
    cost.validate_cost_policy(policy, validation_rows)
    if len(windows) != len(validation_rows):
        raise ValueError("Ventanas y metadata de validation desalineadas.")
    context = _context(environment, execution_context)
    cost.make_cost_record(policy, environment=environment, execution_context=context)
    if context["device_type"] == "cuda" and synchronize is None:
        raise ValueError("La medición CUDA requiere sincronización explícita.")
    synchronize = synchronize or (lambda: None)
    positions = {row.get("window_id", row.get("window_id_10s")): index
                 for index, row in enumerate(validation_rows)}
    artifacts = artifact_inventory(root, artifact_paths)
    observations = [_empty(identifier, "measurement") for identifier in policy["selected_window_ids"]]
    # Rechaza metadata, tamaños o parámetros inválidos antes de llamar al modelo.
    build_cost_record(policy=policy, observations=observations, warmup_observations=[],
        environment=environment, artifacts=artifacts, fit_wall_seconds=fit_wall_seconds,
        peak_rss_bytes=peak_rss_bytes, peak_cuda_allocated_bytes=peak_cuda_allocated_bytes,
        peak_cuda_reserved_bytes=peak_cuda_reserved_bytes, parameter_counts=parameter_counts,
        execution_context=context)
    warmups = []
    for identifier in policy["warmup_window_ids"]:
        row = _observe(identifier, "warmup", windows[positions[identifier]], predict_one, clock, synchronize)
        warmups.append(row)
        if row["prediction_status"] != "PREDICTION_AVAILABLE":
            break
    if len(warmups) == 10 and all(row["prediction_status"] == "PREDICTION_AVAILABLE" for row in warmups):
        for index, identifier in enumerate(policy["selected_window_ids"]):
            row = _observe(identifier, "measurement", windows[positions[identifier]], predict_one, clock, synchronize)
            observations[index] = row
            if row["prediction_status"] == "FAILURE":
                break
    record = build_cost_record(policy=policy, observations=observations,
        warmup_observations=warmups, environment=environment, artifacts=artifacts,
        fit_wall_seconds=fit_wall_seconds, peak_rss_bytes=peak_rss_bytes,
        peak_cuda_allocated_bytes=peak_cuda_allocated_bytes,
        peak_cuda_reserved_bytes=peak_cuda_reserved_bytes, parameter_counts=parameter_counts,
        execution_context=context)
    return record, {"warmups": warmups, "measurements": observations}
