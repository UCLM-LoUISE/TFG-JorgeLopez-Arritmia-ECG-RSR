"""#136: frontera futura por intento; importar o describir no ejecuta ciencia.

Autorización externa inmutable, identidad y snapshot del ledger preceden a
metadata/ECG. El supervisor spawn de #127 conserva fallos y nunca refitea al
recuperar. Los fixtures llaman al bucle CPU; no conceden un GO científico.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import uuid

import numpy as np
import psutil
import torch

import classical_g2_workflow as workflow
from cost_protocol import validate_cost_record
from evaluation_guards import checked_path, digest_json, load_evaluation_contract, sha256_file
from fcn_costs import collect_environment, measure_inference_costs
from fcn_data import load_metadata, load_amplitudes, load_smoke_train
from fcn_experiment import Guard, ignored, ledger_for, peak_rss, read_json, write_bytes, write_json
from fcn_model import (OPTIMIZER_PARAMETERS, RELOAD_ATOL, RELOAD_RTOL, class_weights,
                       configure_determinism, make_optimizer, predict_from_logits,
                       weighted_cross_entropy)
from sequence_models import build_model
from sequence_preregistration import (CONFIG_PATHS, build_preregistration,
                                      family_name, identity_windows,
                                      implementation_identity, load_config,
                                      validate_authorization)
from sequence_training import (checkpoint_bytes, evaluate, infer_batches,
                               load_checkpoint, require_finite_tensors, train_epochs)


LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
CAMPAIGN = "ml/reports/rhythm_v1/issue136_campaign_v1"
# Contrato cooperativo común: los futuros runners deben tomar este mismo lock.
# CAMPAIGN conserva únicamente la identidad/ruta privada de autorizaciones #136.
GLOBAL_CAMPAIGN = Path(LEDGER).parent.as_posix()
SEAL_SCHEMA = "rhythm_sequence_attempt_seal/1.0.0"
PAYLOAD_SCHEMA = "rhythm_sequence_worker_result/1.0.0"
SHA = re.compile(r"[0-9a-f]{64}")
_SMOKE_FILES = {"reports/smoke.json", "models/smoke_artificial.pt", "models/smoke_train.pt"}
_FIT_FILES = {"reports/curve.json", "reports/selected_predictions.json",
              "reports/reload_predictions.json", "reports/summary.json",
              "reports/costs.json", "reports/cost_observations.json",
              "models/checkpoint.pt", "models/executed_config.json"}


def scopes(root, config, kind):
    """Destinos exactos ignorados, sin alias; no acepta directorios de CLI."""
    root = Path(root).absolute()
    attempt = config["attempt_ids"][kind]
    result = {key: checked_path(root, value + "/" + attempt)
              for key, value in config["paths"].items()}
    result["campaign"] = checked_path(root, GLOBAL_CAMPAIGN)
    ignored(root, *result.values())
    return result


def read_authorization(root, relative, config, implementation, kind):
    path = checked_path(root, relative)
    # No autorización pública o ruta de datos/test; nunca se crea desde aquí.
    if not relative.startswith(CAMPAIGN + "/authorizations/") or path.suffix != ".json":
        raise PermissionError("Autorización externa solo en la carpeta privada de campaña.")
    ignored(root, path)
    auth = read_json(path)
    validate_authorization(auth, config, implementation, kind)
    return auth, sha256_file(path)


def validate_live_ledger(root, expected):
    if not isinstance(expected, str) or not SHA.fullmatch(expected):
        raise PermissionError("Snapshot SHA-256 del ledger obligatorio.")
    path = checked_path(root, LEDGER)
    if not path.is_file() or sha256_file(path) != expected:
        raise RuntimeError("BLOCKED_LEDGER_CHANGED_BEFORE_DATA")
    return path


def ensure_no_active_attempts(ledger, attempt_id):
    """Rechaza trabajo ajeno ya reservado; no modifica estados ni recupera.

Se llama bajo el mutex cooperativo global. No vuelve atómico a un runner
externo que no tome ese mutex: esa integración debe verificarse por separado.
"""
    latest = {event["attempt_id"]: event["state"] for event in ledger.read()["events"]}
    if any(identifier != attempt_id and state in ("RESERVED", "STARTED")
           for identifier, state in latest.items()):
        raise RuntimeError("BLOCKED_OTHER_ACTIVE_ATTEMPT; conservar y revisar antes de continuar.")


def _gpu_uuid(value):
    if not isinstance(value, str):
        value = str(value)
    try:
        return "GPU-" + str(uuid.UUID(value.removeprefix("GPU-")))
    except (ValueError, AttributeError) as error:
        raise RuntimeError("UUID GPU no interpretable; ocupación no comprobable.") from error


def _compute_users(gpu_uuid, *, allowed_pid=None):
    """Solo procesos compute de la GPU identificada, sin confundir Xorg/G-only.

Consulta todas las filas y filtra por UUID; así GPU0 físico no se confunde con
otro dispositivo. Un inventario fallido o ambiguo bloquea, nunca equivale a vacío.
"""
    query = subprocess.run(
        ["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=15)
    if query.returncode != 0 or query.stderr.strip():
        raise RuntimeError("BLOCKED_GPU_COMPUTE_OCCUPATION_UNVERIFIABLE")
    observed, seen = [], set()
    for row in csv.reader(io.StringIO(query.stdout)):
        if len(row) != 2:
            raise RuntimeError("Inventario compute NVIDIA no interpretable.")
        device, token = _gpu_uuid(row[0].strip()), row[1].strip()
        if not token.isdigit() or int(token) < 1 or (device, int(token)) in seen:
            raise RuntimeError("PID compute NVIDIA inválido o duplicado.")
        seen.add((device, int(token)))
        if device == gpu_uuid:
            observed.append(int(token))
    foreign = set(observed) - ({allowed_pid} if allowed_pid is not None else set())
    if foreign:
        raise RuntimeError("BLOCKED_GPU_COMPUTE_BUSY; no se detienen procesos ajenos.")
    return sorted(observed)


def parent_environment(config, *, allowed_compute_pid=None):
    """Inventario sin contexto CUDA padre: NVML/procesos/RAM, no forward.

No acredita operación numérica Torch/CUDA. El worker valida las API y el
dispositivo; el forward/backward formal pertenece al smoke autorizado.
Los errores de ocupación o permisos bloquean; no se mata ningún proceso.
"""
    limits = config["resources"]
    workflow.resource_preflight(limits)
    query = subprocess.run(
        ["nvidia-smi", "--query-gpu=index,name,driver_version,memory.total,memory.free,uuid",
         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15)
    if query.returncode != 0 or query.stderr.strip():
        raise RuntimeError("BLOCKED_NVML_BEFORE_RESERVATION")
    devices = list(csv.reader(io.StringIO(query.stdout)))
    if not devices or any(len(row) != 6 for row in devices):
        raise RuntimeError("Inventario NVIDIA incompleto.")
    zero = [row for row in devices if row[0].strip() == "0"]
    if len(zero) != 1:
        raise RuntimeError("No se identifica exactamente CUDA:0.")
    row = [value.strip() for value in zero[0]]
    gpu_uuid = _gpu_uuid(row[5])
    if os.environ.get("CUDA_VISIBLE_DEVICES") not in (None, "0", gpu_uuid):
        raise RuntimeError("BLOCKED_CUDA_VISIBLE_DEVICES_MAPPING_BEFORE_RESERVATION")
    try:
        total, free = (int(value) * 1024**2 for value in row[3:5])
    except ValueError as error:
        raise RuntimeError("Inventario de memoria GPU no numérico.") from error
    if free < limits["minimum_free_cuda_bytes"] or free > total:
        raise RuntimeError("BLOCKED_VRAM_BEFORE_RESERVATION")
    compute = _compute_users(gpu_uuid, allowed_pid=allowed_compute_pid)
    if not torch.version.cuda:
        raise RuntimeError("PyTorch sin build CUDA; no hay fallback CPU científico.")
    env = collect_environment(
        libraries={"torch": torch.__version__, "numpy": np.__version__, "psutil": psutil.__version__},
        threads=4, training_batch_size=16, seed=42,
        determinism={"algorithms": True, "tf32": False, "amp": False,
                     "cross_platform_bitwise_guarantee": False},
        device_type="cuda", gpu_model=row[1], gpu_count=len(devices),
        cuda_runtime_version=torch.version.cuda, cuda_driver_version=row[2])
    return env, {"boundary": "PARENT_INVENTORY_WITHOUT_TORCH_CUDA_INITIALIZATION",
                 "torch_cuda_operation_verified": False,
                 "torch_cuda_runtime_api_verified": False,
                 "ram_available_bytes": psutil.virtual_memory().available,
                 "gpu_free_total_bytes": [free, total],
                 "gpu_uuid": gpu_uuid, "compute_pids_observed": compute,
                 "display_only_processes": "NOT_A_COMPUTE_CAMPAIGN; VRAM_LIMIT_STILL_APPLIES"}


def _seal_path(output):
    return output["reports"] / "attempt_seal.json"


def _validated_seal(root, output, config, impl, kind, auth, auth_sha):
    path = _seal_path(output)
    seal = read_json(path)
    if (set(seal) != {"schema", "family", "kind", "attempt_id", "config", "implementation",
                      "authorization", "authorization_sha256", "preregistration",
                      "parent_environment", "parent_diagnostics"}
            or seal["schema"] != SEAL_SCHEMA or seal["family"] != config["family"]
            or seal["kind"] != kind or seal["attempt_id"] != config["attempt_ids"][kind]
            or seal["config"] != config or seal["implementation"] != impl
            or seal["authorization"] != auth or seal["authorization_sha256"] != auth_sha):
        raise ValueError("Sello de intento/configuración/código/autorización incompatible.")
    return seal, sha256_file(path)


def _artifact_path(output, name):
    part, filename = name.split("/", 1)
    if part not in ("reports", "models") or "/" in filename or not filename:
        raise PermissionError("Artefacto ajeno al intento.")
    path = output[part] / filename
    if path != path.resolve():
        raise PermissionError("Artefacto con alias.")
    return path


def validate_result(root, output, seal, seal_sha, payload):
    """Solo JSON/hashes y aritmética persistida: no deserializa ni predice."""
    kind = seal["kind"]
    expected = _SMOKE_FILES if kind == "smoke" else _FIT_FILES
    if (not isinstance(payload, dict)
            or set(payload) != {"schema", "family", "kind", "attempt_id", "seal_sha256", "artifacts"}
            or payload["schema"] != PAYLOAD_SCHEMA or payload["family"] != seal["family"]
            or payload["kind"] != kind or payload["attempt_id"] != seal["attempt_id"]
            or payload["seal_sha256"] != seal_sha
            or not isinstance(payload["artifacts"], dict) or set(payload["artifacts"]) != expected):
        raise ValueError("Resultado no corresponde al intento o inventario exacto.")
    for name, digest in payload["artifacts"].items():
        if not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise ValueError("Hash de artefacto inválido.")
        if sha256_file(_artifact_path(output, name)) != digest:
            raise ValueError("Artefacto persistido alterado: " + name)
    if kind == "smoke":
        smoke = read_json(output["reports"] / "smoke.json")
        if (smoke.get("status") != "PASS" or smoke.get("family") != seal["family"]
                or smoke.get("cases") != ["artificial", "fixed_train_minibatch"]
                or smoke.get("optimizer_steps") != 2 or smoke.get("reload_classes_exact") is not True):
            raise ValueError("Smoke no acredita las dos comprobaciones prefijadas.")
    else:
        summary = read_json(output["reports"] / "summary.json")
        saved = read_json(output["reports"] / "selected_predictions.json")
        reload = read_json(output["reports"] / "reload_predictions.json")
        contract, rows = load_metadata(root)
        metrics = evaluate(rows["validation"], saved["predictions"], saved["scores"],
                           contract["evaluation_identity"], seal["family"])
        # Reutilizar #120 valida también longitud, escalaridad, tipo y finitud;
        # allclose por sí solo admitiría broadcasting de un score a N ventanas.
        evaluate(rows["validation"], reload["predictions"], reload["scores"],
                 contract["evaluation_identity"], seal["family"])
        if (saved["ids"] != [row["window_id"] for row in rows["validation"]]
                or saved["metrics"] != metrics or summary.get("metrics") != metrics
                or reload["ids"] != saved["ids"] or reload["predictions"] != saved["predictions"]
                or reload.get("classes_exact") is not True
                or reload.get("tolerance") != {"atol": RELOAD_ATOL, "rtol": RELOAD_RTOL}
                or not np.allclose(reload["scores"], saved["scores"], atol=RELOAD_ATOL, rtol=RELOAD_RTOL)):
            raise ValueError("Resultados o recarga distintos de la evidencia persistida.")
        costs = read_json(output["reports"] / "costs.json")
        validate_cost_record(costs, contract["cost_policy"])
        if costs["status"] != "MEASURED" or summary.get("historical_comparison") != "NOT_PERFORMED_BY_RUNNER":
            raise ValueError("Costes incompletos o alcance histórico falsamente declarado.")


def _prerequisite(root, config, impl, output):
    """Un screening exige el smoke de la MISMA receta/código/población."""
    smoke_output = scopes(root, config, "smoke")
    seal_path = _seal_path(smoke_output)
    if not seal_path.is_file():
        raise RuntimeError("BLOCKED_MATCHING_SMOKE_REQUIRED")
    smoke_seal = read_json(seal_path)
    if (smoke_seal.get("family") != config["family"] or smoke_seal.get("config") != config
            or smoke_seal.get("implementation") != impl
            or smoke_seal.get("kind") != "smoke"):
        raise RuntimeError("BLOCKED_SMOKE_OF_DIFFERENT_RECIPE_OR_CODE")
    # La misma infraestructura valida la finalización, telemetría y su ledger.
    contract = load_evaluation_contract(root)
    ledger = ledger_for(root, contract)
    event = workflow.attempt_state(ledger, config["attempt_ids"]["smoke"])
    if event is None or event["state"] != "COMPLETED":
        raise RuntimeError("BLOCKED_MATCHING_SMOKE_NOT_COMPLETED")
    seal_sha = sha256_file(seal_path)
    result = workflow.reconcile(ledger, smoke_output["reports"], config["attempt_ids"]["smoke"],
        lambda _directory, payload: validate_result(root, smoke_output, smoke_seal, seal_sha, payload))
    if result["state"] != "COMPLETED":
        raise RuntimeError("BLOCKED_MATCHING_SMOKE_NOT_COMPLETED")


def execute(root, family, kind, authorization, ledger_sha256, *, recover=False):
    """Única frontera de campaña futura; nunca fabrica una autorización."""
    root = Path(root).absolute()
    if kind not in ("smoke", "screening") or type(recover) is not bool:
        raise ValueError("Intento de #136 desconocido.")
    config = load_config(root, family)
    impl = implementation_identity(root)
    auth, auth_sha = read_authorization(root, authorization, config, impl, kind)
    if ledger_sha256 != auth["ledger_sha256"]:
        raise PermissionError("Snapshot CLI distinto del GO; STOP antes de metadata.")
    output = scopes(root, config, kind)
    if recover:
        # Únicamente recupera evidencia existente; no exige que el ledger siga
        # en su snapshot previo a reserva, ni permite lanzar worker alguno.
        seal, seal_sha = _validated_seal(root, output, config, impl, kind, auth, auth_sha)
        contract = load_evaluation_contract(root)
        ledger = ledger_for(root, contract)
        with workflow.campaign_lock(output["campaign"]):
            ensure_no_active_attempts(ledger, config["attempt_ids"][kind])
            return workflow.reconcile(ledger, output["reports"], config["attempt_ids"][kind],
                lambda _directory, payload: validate_result(root, output, seal, seal_sha, payload))
    validate_live_ledger(root, ledger_sha256)
    trusted_contract = load_evaluation_contract(root)
    if trusted_contract.get("future_ledger_path") != LEDGER:
        raise PermissionError("Ledger ajeno al contrato #120.")
    contract, rows = load_metadata(root)
    if contract != trusted_contract:
        raise ValueError("Contrato distinto entre fronteras de lectura.")
    environment, diagnostics = parent_environment(config)
    prereg = build_preregistration(config, contract, rows, impl, environment, kind)
    ledger = ledger_for(root, contract)
    if workflow.attempt_state(ledger, config["attempt_ids"][kind]) is not None:
        raise RuntimeError("Intento ya consumido: usar --recover; nunca volver a ejecutar.")
    for name in (_SMOKE_FILES if kind == "smoke" else _FIT_FILES):
        artifact = _artifact_path(output, name)
        if artifact.exists() or artifact.is_symlink():
            raise RuntimeError("BLOCKED_SCIENTIFIC_ARTIFACT_WITHOUT_RESERVATION: " + name)
    seal = {"schema": SEAL_SCHEMA, "family": config["family"], "kind": kind,
            "attempt_id": config["attempt_ids"][kind], "config": config,
            "implementation": impl, "authorization": auth, "authorization_sha256": auth_sha,
            "preregistration": prereg, "parent_environment": environment,
            "parent_diagnostics": diagnostics}
    for part in ("reports", "models"):
        output[part].mkdir(parents=True, exist_ok=True)
    if _seal_path(output).exists():
        old, _ = _validated_seal(root, output, config, impl, kind, auth, auth_sha)
        if old["preregistration"] != prereg:
            raise ValueError("Preregistro de un preflight anterior distinto; no se sustituye.")
        seal = old
    else:
        workflow.create_json(_seal_path(output), seal)
    seal_sha = sha256_file(_seal_path(output))

    def before_reserve():
        validate_live_ledger(root, ledger_sha256)
        ensure_no_active_attempts(ledger, config["attempt_ids"][kind])
        if implementation_identity(root) != impl or load_config(root, family) != config:
            raise RuntimeError("Código/configuración modificados antes de reservar.")
        fresh, fresh_sha = read_authorization(root, authorization, config, impl, kind)
        if fresh != auth or fresh_sha != auth_sha:
            raise PermissionError("GO modificado después de preflight.")
        parent_environment(config)
        if kind == "screening":
            _prerequisite(root, config, impl, output)

    return workflow.run_attempt(
        ledger, output["campaign"], output["reports"], config["attempt_ids"][kind], prereg,
        worker, (str(root), family, kind, authorization, seal_sha),
        lambda _directory, payload: validate_result(root, output, seal, seal_sha, payload),
        limits=config["resources"], expected_ledger_sha=ledger_sha256,
        prerequisite=before_reserve)


def cost_determinism_metadata(observed):
    """Representa los metadatos observados para #120 sin alterar sus valores.

    Los tres contadores de la receta se expresan como políticas textuales;
    los campos numéricos superiores del entorno conservan su tipo original.
    No consulta CUDA, configura determinismo ni modifica el diccionario fuente.
    """
    counts = {"seed": 42, "threads": 4, "interop_threads": 1}
    if not isinstance(observed, dict) or not counts.keys() <= observed.keys():
        raise ValueError("Faltan los contadores de determinismo observados.")
    result = {}
    for key, value in observed.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Clave de determinismo observada inválida.")
        if key in counts:
            if type(value) is not int or value != counts[key]:
                raise ValueError("Conteo de determinismo incompatible: " + key)
            result[key] = str(value)
        elif type(value) is bool or (isinstance(value, str) and value.strip()
                                    and value not in ("NOT_MEASURED", "NOT_APPLICABLE")):
            result[key] = value
        else:
            raise ValueError("Flag/política de determinismo incompatible: " + key)
    return result


def _worker_environment(config):
    # No se reutiliza el fuser histórico de #123: también incluye procesos
    # gráficos. La guarda compute-only es específica de esta nueva ingeniería.
    env, diagnostics = parent_environment(config, allowed_compute_pid=os.getpid())
    determinism = configure_determinism(seed=42, threads=4, cuda=True)
    actual_uuid = _gpu_uuid(torch.cuda.get_device_properties(0).uuid)
    visible_count = torch.cuda.device_count()
    if (actual_uuid != diagnostics["gpu_uuid"]
            or torch.cuda.get_device_name(0) != env["gpu_model"]
            or visible_count < 1):
        raise RuntimeError("BLOCKED_TORCH_NVML_DEVICE_MAPPING")
    diagnostics = {**diagnostics, "boundary": "WORKER_TORCH_CUDA_AND_RESOURCE_RECHECK",
                   "torch_cuda_operation_verified": False,
                   "torch_cuda_runtime_api_verified": True,
                   "gpu_free_total_bytes": list(torch.cuda.mem_get_info(0)),
                   "ram_available_bytes": psutil.virtual_memory().available,
                   "compute_pids_observed": _compute_users(actual_uuid, allowed_pid=os.getpid())}
    limits = config["resources"]
    if (diagnostics["ram_available_bytes"] < limits["minimum_available_ram_bytes"]
            or diagnostics["gpu_free_total_bytes"][0] < limits["minimum_free_cuda_bytes"]):
        raise RuntimeError("BLOCKED_WORKER_RAM_OR_VRAM; reserva consumida, sin retry.")
    # Identidad comparable de hardware, sin alias local de FCN.
    environment = collect_environment(
        libraries=env["libraries"], threads=4, training_batch_size=16, seed=42,
        determinism=cost_determinism_metadata(determinism),
        device_type="cuda", gpu_model=env["gpu_model"],
        gpu_count=visible_count, cuda_runtime_version=env["cuda_runtime_version"])
    return environment, diagnostics


def family_cost_provenance(record, family):
    """Adapta solo procedencia textual heredada; no altera mediciones/estados.

El helper de costes #123 permanece congelado. Un texto desconocido requiere
revisión, en vez de atribuir silenciosamente a FCN una ejecución de #136.
"""
    family = family_name(family)
    replacements = {
        "reserved_FCN_fit_wall": "reserved_" + family + "_fit_wall",
        "FCN_parameter_inventory": family + "_parameter_inventory",
        "explicit_FCN_artifact_inventory": "explicit_" + family + "_artifact_inventory",
        "La FCN recibe solo amplitudes.": family + " recibe solo amplitudes.",
    }
    result = deepcopy(record)

    def visit(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in ("source", "reason") and isinstance(item, str) and "FCN" in item:
                    if item in replacements:
                        value[key] = replacements[item]
                    elif (key == "reason"
                          and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]* during FCN cost observation", item)):
                        value[key] = item.replace(" during FCN cost observation",
                                                  " during " + family + " cost observation")
                    else:
                        raise ValueError("Procedencia FCN heredada desconocida: requiere revisión.")
                else:
                    visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(result)
    return result


def _smoke(root, config, impl, contract, rows, output, guard):
    x_train = load_smoke_train(root, contract, rows, 16)
    all_train_weights = class_weights(np.asarray([row["target_class"] for row in rows["train"]]))
    synthetic = np.sin(np.arange(16 * 3600, dtype=np.float32).reshape(16, 3600, 1) / 17)
    cases = (("artificial", synthetic, np.arange(16) % 2, class_weights(np.arange(16) % 2)),
             ("train", x_train, np.asarray([r["target_class"] for r in rows["train"][:16]]), all_train_weights))
    checks = []
    for name, values, labels, weights in cases:
        configure_determinism(seed=42, threads=4, cuda=True)
        model = build_model(config).to("cuda:0")
        optimizer = make_optimizer(model)
        tensor = torch.from_numpy(identity_windows(values)).to("cuda:0")
        model.train()
        guard.check()
        optimizer.zero_grad(set_to_none=True)
        loss = weighted_cross_entropy(model(tensor), torch.as_tensor(labels, dtype=torch.int64, device="cuda:0"), weights)
        if not torch.isfinite(loss):
            raise FloatingPointError("Pérdida no finita en smoke.")
        loss.backward()
        require_finite_tensors((p.grad for p in model.parameters() if p.grad is not None),
                               "Gradientes no finitos en smoke.")
        optimizer.step()
        before = infer_batches(model, values, 16, "cuda:0", guard)
        rows_sha = digest_json(rows["train"]) if name == "train" else digest_json({"fixture": "artificial_sine_16"})
        path = output["models"] / ("smoke_" + name + ".pt")
        write_bytes(path, checkpoint_bytes(model, config, impl, weights, 1, rows_sha))
        restored, _ = load_checkpoint(path, config, impl, expected_epoch=1, expected_weights=weights,
                                      train_rows_sha256=rows_sha)
        restored = restored.to("cuda:0")
        after = infer_batches(restored, values, 16, "cuda:0", guard)
        if before[0] != after[0] or not np.allclose(before[1], after[1], atol=RELOAD_ATOL, rtol=RELOAD_RTOL):
            raise ValueError("Recarga de smoke no reproduce resultados.")
        checks.append({"case": name, "weighted_loss": float(loss.detach().cpu()),
                       "class_weights": weights.tolist(), "reload_classes_exact": True})
        del model, optimizer, restored, tensor
        guard.check()
    write_json(output["reports"] / "smoke.json", {
        "status": "PASS", "family": config["family"],
        "cases": ["artificial", "fixed_train_minibatch"], "optimizer_steps": 2,
        "reload_classes_exact": True, "checks": checks,
        "evaluation": "TECHNICAL_ONLY_NOT_A_SCIENTIFIC_PERFORMANCE_ESTIMATE"})


def _screening(root, config, impl, contract, rows, output, guard, environment, diagnostics):
    start = time.perf_counter()
    x = load_amplitudes(root, contract, rows, "train")
    validation = load_amplitudes(root, contract, rows, "validation")
    loading_seconds = time.perf_counter() - start
    configure_determinism(seed=42, threads=4, cuda=True)
    torch.cuda.reset_peak_memory_stats()
    model = build_model(config).to("cuda:0")
    optimizer = make_optimizer(model)
    if optimizer.defaults["lr"] != config["training"]["learning_rate"]:
        raise ValueError("Adam del helper no coincide con la propuesta.")
    train_rows_sha = digest_json(rows["train"])
    torch.cuda.synchronize()
    start = time.perf_counter()
    summary = train_epochs(model, optimizer, x, [r["target_class"] for r in rows["train"]],
        validation, rows["validation"], config, impl, contract["evaluation_identity"], output["reports"],
        device="cuda:0", guard=guard, train_rows_sha256=train_rows_sha,
        checkpoint_directory=output["models"])
    torch.cuda.synchronize()
    fit_seconds = time.perf_counter() - start
    del model, optimizer
    model, _ = load_checkpoint(output["models"] / "checkpoint.pt", config, impl,
                               expected_epoch=summary["best_epoch"], expected_weights=summary["class_weights"],
                               train_rows_sha256=train_rows_sha)
    model = model.to("cuda:0")
    before_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    saved = read_json(output["reports"] / "selected_predictions.json")
    predictions, scores = infer_batches(model, validation, 16, "cuda:0", guard)
    if predictions != saved["predictions"] or not np.allclose(scores, saved["scores"], atol=RELOAD_ATOL, rtol=RELOAD_RTOL):
        raise ValueError("Recarga no reproduce el checkpoint seleccionado; no refit.")
    metrics = evaluate(rows["validation"], predictions, scores, contract["evaluation_identity"], config["family"])
    write_json(output["reports"] / "reload_predictions.json", {
        "ids": saved["ids"], "predictions": predictions, "scores": scores,
        "classes_exact": True, "tolerance": {"atol": RELOAD_ATOL, "rtol": RELOAD_RTOL},
        "maximum_score_absolute_difference": float(np.max(np.abs(np.asarray(scores) - saved["scores"])))})
    write_json(output["models"] / "executed_config.json", config)

    def one(window):
        guard.check()
        begin = time.perf_counter()
        prepared = identity_windows(window[np.newaxis, ...])
        preparation = time.perf_counter() - begin
        torch.cuda.synchronize()
        begin = time.perf_counter()
        tensor = torch.from_numpy(prepared).to("cuda:0")
        torch.cuda.synchronize()
        transfer = time.perf_counter() - begin
        begin = time.perf_counter()
        with torch.inference_mode():
            predicted, probability = predict_from_logits(model(tensor))
        torch.cuda.synchronize()
        inference = time.perf_counter() - begin
        begin = time.perf_counter()
        result = int(predicted.cpu().item()), float(probability[0, 1].cpu())
        torch.cuda.synchronize()
        transfer += time.perf_counter() - begin
        guard.check()
        return *result, {"preparation_wall_seconds": preparation,
                         "transfer_wall_seconds": transfer, "model_wall_seconds": inference}

    artifacts = [{"path": (output["models"] / name).relative_to(root).as_posix(),
                  "format": fmt, "role": role}
                 for name, fmt, role in (("checkpoint.pt", "torch_state_dict", "model"),
                                         ("executed_config.json", "json", "recipe"))]
    artifacts += [{"path": CONFIG_PATHS[config["family"]], "format": "json", "role": "recipe"}]
    artifacts += [{"path": name, "format": "python", "role": "implementation"}
                  for name in impl["files"] if name.endswith(".py")]
    costs, observations = measure_inference_costs(
        policy=contract["cost_policy"], validation_rows=rows["validation"], windows=validation,
        predict_one=one, environment=environment, artifact_paths=artifacts, root=root,
        fit_wall_seconds=fit_seconds, peak_rss_bytes=peak_rss(),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
        parameter_counts={"total": sum(p.numel() for p in model.parameters()),
                          "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad)},
        synchronize=torch.cuda.synchronize,
        execution_context={"method_id": config["family"], "backend": "pytorch", "device_type": "cuda",
                           "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": True,
                           "parameter_count_policy": "COUNTED"})
    costs = family_cost_provenance(costs, config["family"])
    validate_cost_record(costs, contract["cost_policy"])
    write_json(output["reports"] / "costs.json", costs)
    write_json(output["reports"] / "cost_observations.json", observations)
    if costs["status"] != "MEASURED":
        raise RuntimeError("Costes parciales preservados: no repetir entrenamiento.")
    if any(not torch.equal(value, model.state_dict()[key].detach().cpu()) for key, value in before_state.items()):
        raise ValueError("La inferencia ha modificado parámetros o buffers.")
    write_json(output["reports"] / "summary.json", {**summary, "metrics": metrics,
        "fit_wall_seconds": fit_seconds, "loading_data_seconds": loading_seconds,
        "preparation": "identity_float32_no_external_normalization", "cost_status": costs["status"],
        "historical_comparison": "NOT_PERFORMED_BY_RUNNER", "worker_diagnostics": diagnostics,
        "test_access": "NONE", "new_rf_fit": False, "scientific_issue_closed": False})


def worker(directory, root, family, kind, authorization, expected_seal_sha):
    """Top-level picklable: solo spawn tras reserva; ninguna ruta CPU fallback."""
    root = Path(root)
    config, impl = load_config(root, family), implementation_identity(root)
    auth, auth_sha = read_authorization(root, authorization, config, impl, kind)
    output = scopes(root, config, kind)
    if Path(directory) != output["reports"]:
        raise PermissionError("Directorio worker distinto del intento.")
    seal, seal_sha = _validated_seal(root, output, config, impl, kind, auth, auth_sha)
    if seal_sha != expected_seal_sha:
        raise ValueError("Sello modificado antes de worker.")
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    events = [e for e in ledger.read()["events"] if e["attempt_id"] == seal["attempt_id"]]
    if (not events or events[-1]["state"] != "STARTED"
            or len([e for e in events if e["state"] == "RESERVED"]) != 1
            or events[0]["preregistration"] != seal["preregistration"]):
        raise PermissionError("Worker sin reserva STARTED y preregistro idénticos.")
    environment, diagnostics = _worker_environment(config)
    if (environment["gpu_model"] != seal["parent_environment"]["gpu_model"]
            or environment["libraries"] != seal["parent_environment"]["libraries"]
            or build_preregistration(config, contract, rows, impl, environment, kind)
               != seal["preregistration"]):
        raise ValueError("Entorno o población distintos del preregistro sellado.")
    guard = Guard(seconds=config["resources"]["maximum_wall_seconds"],
                  rss=config["resources"]["maximum_process_rss_bytes"])
    # Última revalidación antes de abrir amplitudes; no repara cambios ni
    # sustituye una receta entre la reserva y el cálculo del worker.
    fresh_auth, fresh_auth_sha = read_authorization(root, authorization, config, impl, kind)
    if (implementation_identity(root) != impl or load_config(root, family) != config
            or fresh_auth != auth or fresh_auth_sha != auth_sha):
        raise RuntimeError("BLOCKED_WORKER_IDENTITY_CHANGED_BEFORE_AMPLITUDES")
    if kind == "smoke":
        _smoke(root, config, impl, contract, rows, output, guard)
        names = _SMOKE_FILES
    else:
        _screening(root, config, impl, contract, rows, output, guard, environment, diagnostics)
        names = _FIT_FILES
    guard.check()
    return {"schema": PAYLOAD_SCHEMA, "family": config["family"], "kind": kind,
            "attempt_id": seal["attempt_id"], "seal_sha256": seal_sha,
            "artifacts": {name: sha256_file(_artifact_path(output, name)) for name in sorted(names)}}


def describe(root, family):
    config = load_config(root, family)
    return {"state": "ENGINEERING_ONLY_PENDING_ATTEMPT_SPECIFIC_GO", "config": config,
            "implementation": implementation_identity(root), "scientific_attempts_executed": 0,
            "authorization_created": False, "test_access": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=("bilstm", "tcn"), required=True)
    parser.add_argument("--kind", choices=("smoke", "screening"))
    parser.add_argument("--authorization")
    parser.add_argument("--ledger-sha256")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--describe", action="store_true")
    action.add_argument("--execute", action="store_true")
    action.add_argument("--recover", action="store_true")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[3]
    if args.execute or args.recover:
        if not all((args.kind, args.authorization, args.ledger_sha256)):
            parser.error("--execute/--recover requieren kind, autorización externa y ledger-sha256.")
        result = execute(root, args.family, args.kind, args.authorization,
                         args.ledger_sha256, recover=args.recover)
    else:
        if any((args.kind, args.authorization, args.ledger_sha256)):
            parser.error("La descripción no acepta argumentos de campaña.")
        result = describe(root, args.family)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
    if args.execute or args.recover:
        return 0 if isinstance(result, dict) and result.get("state") == "COMPLETED" else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
