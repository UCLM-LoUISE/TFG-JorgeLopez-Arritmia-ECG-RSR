"""#137: future TST screening, disabled without three explicit author decisions.

Import/describe never probe CUDA, read ECG, create approvals or reserve attempts.
Historical #126 evidence is a provenance gate, never scientific initialization.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import platform
import time

import numpy as np
import psutil
import torch

import classical_g2_workflow as workflow
from cost_protocol import validate_cost_record, ENVIRONMENT_FIELDS
from evaluation_guards import checked_path, digest_json, load_evaluation_contract, sha256_file
from fcn_costs import collect_environment, measure_inference_costs, build_cost_record
from fcn_data import load_metadata, load_amplitudes
from fcn_experiment import Guard, ignored, ledger_for, peak_rss, read_json, write_json
from sequence_experiment import (parent_environment as sequence_parent_environment,
    _gpu_uuid, _compute_users, validate_live_ledger, ensure_no_active_attempts)
from tst_zerveas_model import TSTZerveas
from tst_zerveas_smoke import configure_determinism, math_only
from tst_zerveas_preregistration import (CONFIG_PATH, FAMILY, SHA, load_config,
    implementation_identity, gate_evidence, validate_authorization,
    validate_authorization_scope, build_preregistration)
import tst_zerveas_training as training

LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
CAMPAIGN = "ml/reports/rhythm_v1/issue137_campaign_v1"
GLOBAL_CAMPAIGN = Path(LEDGER).parent.as_posix()
SEAL_SCHEMA = "rhythm_tst_seal/1.0.0"
PAYLOAD_SCHEMA = "rhythm_tst_worker_result/1.0.0"
FIT_FILES = {"reports/preparation.json", "reports/curve.json", "reports/fit_telemetry.json",
    "reports/selected_predictions.json", "reports/reload_predictions.json",
    "reports/prebenchmark_summary.json", "reports/costs.json", "reports/cost_observations.json",
    "reports/summary.json", "models/checkpoint.pt", "models/executed_config.json"}


def scopes(root, config):
    attempt = config["attempt_ids"]["screening"]
    output = {key: checked_path(root, value + "/" + attempt)
              for key, value in config["paths"].items()}
    output["campaign"] = checked_path(root, GLOBAL_CAMPAIGN)
    ignored(Path(root), *output.values())
    return output


def artifact(output, name):
    part, filename = name.split("/", 1)
    if part not in ("reports", "models") or "/" in filename or filename in ("", ".", ".."):
        raise PermissionError("Artifact outside the authorized TST attempt.")
    path = output[part] / filename
    if path != path.resolve():
        raise PermissionError("Artifact aliases and symlinks are forbidden.")
    return path


def read_authorization(root, relative, config, impl, gate=None, ledger_sha=None):
    if (not isinstance(relative, str)
            or not relative.startswith(CAMPAIGN + "/authorizations/")):
        raise PermissionError("External individual TST GO required before private gate/data access.")
    path = checked_path(root, relative)
    if path.suffix != ".json":
        raise PermissionError("Individual authorization must be strict JSON.")
    ignored(Path(root), path)
    auth = read_json(path)
    if not isinstance(auth, dict) or auth.get("decision") != "GO" or auth.get("approved") is not True:
        raise PermissionError("No approved GO; no gate probe, metadata or reservation.")
    validate_authorization_scope(auth, config, impl, ledger_sha256=ledger_sha)
    gate = gate_evidence(root) if gate is None else gate
    validate_authorization(auth, config, impl, gate, ledger_sha256=ledger_sha)
    return auth, sha256_file(path)


class _UnreservedAttempt:
    """Block the supervisor's recovery path and any second reservation."""

    def __init__(self, ledger, attempt):
        self.ledger, self.attempt, self.path = ledger, attempt, ledger.path
        self.reserved_here = self.reservation_called = False

    def read(self):
        data = self.ledger.read()
        if not self.reserved_here and any(e["attempt_id"] == self.attempt for e in data["events"]):
            raise RuntimeError("Consumed/existing TST ID: no recovery, resume or retry.")
        return data

    def reserve(self, attempt, preregistration):
        if attempt != self.attempt or self.reservation_called:
            raise RuntimeError("Only the single approved TST reservation is allowed.")
        self.read()
        self.reservation_called = True
        result = self.ledger.reserve(attempt, preregistration)
        self.reserved_here = True
        return result

    def transition(self, attempt, state, **kwargs):
        if attempt != self.attempt or not self.reserved_here:
            raise RuntimeError("No transition without this invocation's reservation.")
        return self.ledger.transition(attempt, state, **kwargs)


def cost_determinism_metadata(observed):
    """Pure metadata adapter; #120 accepts flags/policies, not numeric counters."""
    result = {}
    if not isinstance(observed, dict):
        raise ValueError("Determinism must be an observed mapping.")
    for key, value in observed.items():
        if key in ("seed", "threads", "interop_threads"):
            expected = {"seed": 42, "threads": 4, "interop_threads": 1}[key]
            if type(value) is not int or value != expected:
                raise ValueError("Unexpected determinism counter.")
            result[key] = str(value)
        elif type(value) is bool or isinstance(value, str) and value.strip():
            result[key] = value
        else:
            raise ValueError("Invalid determinism metadata.")
    return result


def parent_environment(config, *, allowed_compute_pid=None):
    # Reuse the proven NVML/RAM/UUID guard, not #136's batch-16 recipe metadata.
    environment, diagnostics = sequence_parent_environment(config, allowed_compute_pid=allowed_compute_pid)
    environment = deepcopy(environment)
    environment["training_batch_size"] = config["training"]["batch_size"]
    environment["determinism"] = deepcopy(config["determinism"])
    environment["platform"] = platform.platform()
    return environment, diagnostics


def worker_environment(config):
    environment, diagnostics = parent_environment(config, allowed_compute_pid=os.getpid())
    configure_determinism(cuda=True)  # Fresh process: CUBLAS policy before CUDA initialization.
    actual = _gpu_uuid(torch.cuda.get_device_properties(0).uuid)
    if actual != diagnostics["gpu_uuid"] or torch.cuda.get_device_name(0) != environment["gpu_model"]:
        raise RuntimeError("CUDA/NVML UUID or model mismatch.")
    free, total = torch.cuda.mem_get_info(0)
    limits = config["resources"]
    ram = psutil.virtual_memory().available
    if free < limits["minimum_free_cuda_bytes"] or ram < limits["minimum_available_ram_bytes"]:
        raise RuntimeError("Reserved TST worker lacks RAM/VRAM; no fallback or retry.")
    diagnostics = {**diagnostics, "gpu_free_total_bytes": [free, total],
        "ram_available_bytes": ram, "torch_cuda_runtime_api_verified": True,
        "compute_pids_observed": _compute_users(actual, allowed_pid=os.getpid())}
    environment = collect_environment(libraries=environment["libraries"], threads=4,
        training_batch_size=config["training"]["batch_size"], seed=42,
        determinism=cost_determinism_metadata(config["determinism"]), device_type="cuda",
        gpu_model=environment["gpu_model"], gpu_count=torch.cuda.device_count(),
        cuda_runtime_version=environment["cuda_runtime_version"])
    environment["platform"] = platform.platform()
    return environment, diagnostics


def cost_provenance(record):
    """Adapt only inherited textual attribution; preserve measurements/contracts."""
    result = deepcopy(record)
    replacements = {"reserved_FCN_fit_wall": "reserved_TST_fit_wall",
        "FCN_parameter_inventory": "TST_parameter_inventory",
        "explicit_FCN_artifact_inventory": "explicit_TST_artifact_inventory",
        "La FCN recibe solo amplitudes.": "TST recibe solo amplitudes."}
    def visit(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in ("source", "reason") and isinstance(item, str) and "FCN" in item:
                    if item in replacements:
                        value[key] = replacements[item]
                    elif item.endswith(" during FCN cost observation"):
                        value[key] = item.replace(" during FCN cost observation", " during TST cost observation")
                    else:
                        raise ValueError("Unknown inherited FCN attribution.")
                else:
                    visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
    visit(result)
    return result


def validate_cost_evidence(costs, observations, policy, fit_seconds):
    if not isinstance(observations, dict) or set(observations) != {"warmups", "measurements"}:
        raise ValueError("Incomplete cost observations.")
    validate_cost_record(costs, policy)
    if costs["execution_context"]["method_id"] != FAMILY:
        raise ValueError("Costs belong to another family.")
    resources = costs["resources"]
    rebuilt = build_cost_record(policy=policy, observations=observations["measurements"],
        warmup_observations=observations["warmups"], environment=costs["environment"],
        artifacts=costs["artifacts"], fit_wall_seconds=fit_seconds,
        peak_rss_bytes=resources["process_peak_RSS_bytes"]["value"],
        peak_cuda_allocated_bytes=resources["cuda_peak_allocated_bytes"]["value"],
        peak_cuda_reserved_bytes=resources["cuda_peak_reserved_bytes"]["value"],
        parameter_counts={key: value["value"] for key, value in costs["parameters"].items()},
        execution_context=costs["execution_context"])
    if costs["status"] != "MEASURED" or costs != cost_provenance(rebuilt):
        raise ValueError("Cost record is incomplete or differs from retained observations.")


def cost_environment(environment):
    """#120 whitelist: preregistration platform is not a cost-environment field."""
    if not isinstance(environment, dict) or set(environment) - (set(ENVIRONMENT_FIELDS) | {"platform"}):
        raise ValueError("Unknown environment metadata, do not silently discard it.")
    return {key: deepcopy(value) for key, value in environment.items() if key in ENVIRONMENT_FIELDS}


def benchmark(root, config, impl, contract, rows, output, model, validation, summary, environment, guard):
    def one(raw):
        guard.check()
        begin = time.perf_counter()
        x, valid, reasons = training.prepare_windows(np.asarray(raw)[np.newaxis, ...])
        preparation = time.perf_counter() - begin
        if not valid[0]:
            return "unavailable", None, {"preparation_wall_seconds": preparation,
                "transfer_wall_seconds": 0., "model_wall_seconds": 0.}
        torch.cuda.synchronize()
        begin = time.perf_counter()
        tensor = torch.from_numpy(x).to("cuda:0")
        torch.cuda.synchronize()
        transfer = time.perf_counter() - begin
        begin = time.perf_counter()
        with torch.inference_mode():
            logits = model(tensor)
            probability = torch.softmax(logits, dim=1)
        torch.cuda.synchronize()
        inference = time.perf_counter() - begin
        begin = time.perf_counter()
        predicted = int(torch.argmax(logits, dim=1).cpu().item())
        score = float(probability[0, 1].cpu())
        torch.cuda.synchronize()
        transfer += time.perf_counter() - begin
        guard.check()
        return predicted, score, {"preparation_wall_seconds": preparation,
            "transfer_wall_seconds": transfer, "model_wall_seconds": inference}
    artifacts = [{"path": (output["models"] / name).relative_to(root).as_posix(),
                  "format": fmt, "role": role} for name, fmt, role in
                 (("checkpoint.pt", "torch_state_dict", "model"), ("executed_config.json", "json", "recipe"))]
    artifacts += [{"path": name, "format": "python" if name.endswith(".py") else
                  "json" if name.endswith(".json") else "text",
                   "role": "implementation" if name.endswith(".py") else
                   "recipe" if name == CONFIG_PATH else "other"}
                  for name in impl["files"]]
    costs, observations = measure_inference_costs(policy=contract["cost_policy"],
        validation_rows=rows["validation"], windows=validation, predict_one=one,
        environment=cost_environment(environment), artifact_paths=artifacts, root=root,
        fit_wall_seconds=summary["fit_wall_seconds"], peak_rss_bytes=peak_rss(),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
        parameter_counts={"total": sum(p.numel() for p in model.parameters()),
                          "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad)},
        synchronize=torch.cuda.synchronize, execution_context={"method_id": FAMILY,
            "backend": "pytorch", "device_type": "cuda", "uses_g1": False, "uses_g2": False,
            "uses_host_device_transfer": True, "parameter_count_policy": "COUNTED"})
    # These high-water marks now include the same benchmark observations.
    # RSS starts with the worker; CUDA starts at the explicit reset before the
    # model is built. Neither counter represents inference-only memory.
    costs = build_cost_record(policy=contract["cost_policy"],
        observations=observations["measurements"], warmup_observations=observations["warmups"],
        environment=costs["environment"], artifacts=costs["artifacts"],
        fit_wall_seconds=summary["fit_wall_seconds"], peak_rss_bytes=peak_rss(),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
        parameter_counts={key: value["value"] for key, value in costs["parameters"].items()},
        execution_context=costs["execution_context"])
    costs = cost_provenance(costs)
    write_json(output["reports"] / "costs.json", costs)
    write_json(output["reports"] / "cost_observations.json", observations)
    validate_cost_evidence(costs, observations, contract["cost_policy"], summary["fit_wall_seconds"])
    return costs


def _screening(root, config, impl, contract, rows, output, guard, environment, diagnostics):
    begin = time.perf_counter()
    train = load_amplitudes(root, contract, rows, "train")
    validation = load_amplitudes(root, contract, rows, "validation")
    loading = time.perf_counter() - begin
    torch.cuda.reset_peak_memory_stats()
    model = TSTZerveas().to("cuda:0")
    optimizer = training.make_optimizer(model, config)
    train_sha = digest_json(rows["train"])
    write_json(output["models"] / "executed_config.json", config)
    summary = training.train_epochs(model, optimizer, train,
        [r["target_class"] for r in rows["train"]], validation, rows["validation"],
        config, impl, contract["evaluation_identity"], output["reports"], device="cuda:0",
        guard=guard, train_rows=rows["train"], train_rows_sha256=train_sha,
        checkpoint_directory=output["models"])
    # The trainer must have persisted these measures before any reload or benchmark.
    early = read_json(output["reports"] / "fit_telemetry.json")
    if early["fit_wall_seconds"] != summary["fit_wall_seconds"]:
        raise ValueError("Fit telemetry was not preserved before the benchmark.")
    del model, optimizer
    model, _ = training.load_checkpoint(output["models"] / "checkpoint.pt", config, impl,
        expected_epoch=summary["best_epoch"], expected_weights=summary["class_weights"],
        train_rows_sha256=train_sha, effective_train_rows_sha256=summary["effective_train_rows_sha256"],
        preparation_sha256=summary["preparation_sha256"])
    model = model.to("cuda:0")
    model.eval()
    before = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    saved = read_json(output["reports"] / "selected_predictions.json")
    prediction, scores, reasons = training.infer_batches(model, validation,
        config["training"]["batch_size"], "cuda:0", guard)
    difference = training.compare_reload(prediction, scores, reasons, saved)
    metrics = training.evaluate(rows["validation"], saved["predictions"], saved["scores"],
        contract["evaluation_identity"], reasons=saved["reasons"])
    if metrics != saved["metrics"]:
        raise ValueError("Selected predictions and metrics disagree.")
    write_json(output["reports"] / "reload_predictions.json", {"ids": saved["ids"],
        "predictions": prediction, "scores": scores, "reasons": reasons, "classes_exact": True,
        "maximum_score_absolute_difference": difference,
        "tolerance": {"atol": training.RELOAD_ATOL, "rtol": training.RELOAD_RTOL}})
    pre = {**summary, "metrics": metrics, "loading_data_seconds": loading,
        "fit_telemetry_sha256": sha256_file(output["reports"] / "fit_telemetry.json"),
        "worker_diagnostics": diagnostics, "cost_status": "NOT_MEASURED",
        "historical_comparison": "NOT_PERFORMED_BY_RUNNER", "test_access": "NONE"}
    write_json(output["reports"] / "prebenchmark_summary.json", pre)
    costs = benchmark(root, config, impl, contract, rows, output, model, validation, summary, environment, guard)
    if any(not torch.equal(value, model.state_dict()[key].detach().cpu()) for key, value in before.items()):
        raise ValueError("Inference changed model or BatchNorm state.")
    write_json(output["reports"] / "summary.json", {**pre, "cost_status": costs["status"],
        "scientific_issue_closed": False})


def validate_result(root, output, seal, seal_sha, payload):
    exact = {"schema": PAYLOAD_SCHEMA, "family": FAMILY, "kind": "screening",
             "attempt_id": seal["attempt_id"], "seal_sha256": seal_sha}
    if (not isinstance(payload, dict) or set(payload) != set(exact) | {"artifacts"}
            or any(payload[k] != v for k, v in exact.items())
            or not isinstance(payload["artifacts"], dict) or set(payload["artifacts"]) != FIT_FILES):
        raise ValueError("Incomplete TST worker artifact manifest.")
    for name, sha in payload["artifacts"].items():
        if not isinstance(sha, str) or not SHA.fullmatch(sha) or sha256_file(artifact(output, name)) != sha:
            raise ValueError("Artifact hash mismatch: " + name)
    contract, rows = load_metadata(root)
    config, impl = seal["config"], seal["implementation"]
    validate_authorization(seal["authorization"], config, impl, seal["gate"],
                           ledger_sha256=seal["authorization"]["ledger_sha256"])
    saved = read_json(output["reports"] / "selected_predictions.json")
    reload = read_json(output["reports"] / "reload_predictions.json")
    early = read_json(output["reports"] / "fit_telemetry.json")
    pre = read_json(output["reports"] / "prebenchmark_summary.json")
    summary = read_json(output["reports"] / "summary.json")
    preparation = read_json(output["reports"] / "preparation.json")
    if saved["ids"] != [r["window_id"] for r in rows["validation"]] or reload["ids"] != saved["ids"]:
        raise ValueError("Operational validation population changed.")
    metrics = training.evaluate(rows["validation"], saved["predictions"], saved["scores"],
        contract["evaluation_identity"], reasons=saved["reasons"])
    training.compare_reload(reload["predictions"], reload["scores"], reload["reasons"], saved)
    if saved["metrics"] != metrics or reload.get("classes_exact") is not True:
        raise ValueError("Persisted predictions/reload or metrics disagree.")
    validate_fit_evidence(output, seal, rows, saved, metrics, early, pre, summary, preparation)
    validate_cost_evidence(read_json(output["reports"] / "costs.json"),
        read_json(output["reports"] / "cost_observations.json"), contract["cost_policy"], early["fit_wall_seconds"])


def validate_fit_evidence(output, seal, rows, saved, metrics, early, pre, summary, preparation):
    """Rebuild persisted accounting and selection from metadata, not model calls."""
    config, impl = seal["config"], seal["implementation"]
    fixed = {"schema": training.PREPARATION_SCHEMA, "family": FAMILY, "fixture": False,
        "method": "identity_float32_no_external_normalization",
        "training_policy": "record_exclusions_fit_valid_effective_train_only",
        "validation_policy": "all_original_ids_unavailable_with_reason"}
    if (not isinstance(preparation, dict)
            or set(preparation) != set(fixed) | {"partitions", "effective_train_class_weights"}
            or any(type(preparation.get(k)) is not type(v) or preparation[k] != v for k, v in fixed.items())
            or not isinstance(preparation["partitions"], dict)
            or set(preparation["partitions"]) != {"train", "validation"}):
        raise ValueError("Scientific identity preparation differs from the recipe.")
    effective = {}
    for split in ("train", "validation"):
        part = preparation["partitions"][split]
        if not isinstance(part, dict):
            raise ValueError("Preparation partition must be an object.")
        mask, reasons = part.get("valid_mask"), part.get("reasons")
        original = rows[split]
        if (not isinstance(mask, list) or len(mask) != len(original)
                or any(type(value) is not bool for value in mask)
                or not isinstance(reasons, list) or len(reasons) != len(mask)
                or any(reason is not None if valid else reason != "invalid_data"
                       for valid, reason in zip(mask, reasons))):
            raise ValueError("Preparation mask/reasons lose the original population.")
        effective[split] = [row for row, valid in zip(original, mask) if valid]
        support = training.validate_effective_support(original, np.asarray(mask, dtype=np.bool_), split)
        expected = {"original_rows_sha256": digest_json(original), "original_windows": len(original),
            "original_window_ids": [row["window_id"] for row in original],
            "effective_rows_sha256": digest_json(effective[split]),
            "effective_windows": len(effective[split]),
            "effective_by_class": {str(label): sum(row["target_class"] == label for row in effective[split])
                                   for label in (0, 1)},
            "valid_mask": mask, "reasons": reasons, "effective_support": support,
            "excluded": [{"window_id": row["window_id"], "group_id": row["group_id"],
                          "target_class": row["target_class"], "reason": reason}
                         for row, valid, reason in zip(original, mask, reasons) if not valid]}
        if digest_json(part) != digest_json(expected):
            raise ValueError("Persisted preparation counts/support/exclusions are inconsistent.")
    if ({row["window_id"] for row in rows["train"]} & {row["window_id"] for row in rows["validation"]}
            or {row["group_id"] for row in rows["train"]} & {row["group_id"] for row in rows["validation"]}):
        raise ValueError("Train/validation overlap.")
    weights = training.class_weights(np.asarray([row["target_class"] for row in effective["train"]])).tolist()
    if (preparation["effective_train_class_weights"] != weights
            or saved["reasons"] != preparation["partitions"]["validation"]["reasons"]
            or [value != "unavailable" for value in saved["predictions"]]
               != preparation["partitions"]["validation"]["valid_mask"]):
        raise ValueError("Train-only weights or validation availability changed.")
    fixed_fit = {"schema": training.FIT_SCHEMA, "family": FAMILY,
        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
        "train_rows_sha256": digest_json(rows["train"]),
        "effective_train_rows_sha256": digest_json(effective["train"]),
        "preparation_sha256": sha256_file(output["reports"] / "preparation.json"),
        "status": "COMPLETED", "stage": "fit_finished_before_reload_and_costs", "fixture": False,
        "cost_status": "NOT_MEASURED", "reload_status": "NOT_VERIFIED", "resume_permitted": False,
        "class_weights": weights}
    if (not isinstance(early, dict)
            or any(type(early.get(k)) is not type(v) or early[k] != v for k, v in fixed_fit.items())):
        raise ValueError("Early fit telemetry differs from its identity/state/population.")
    nonnegative = lambda value: type(value) in (int, float) and np.isfinite(value) and value >= 0
    phases = early.get("phase_times")
    if (not nonnegative(early.get("fit_wall_seconds")) or not isinstance(phases, dict)
            or set(phases) != {"training_seconds", "validation_seconds", "selection_seconds"}
            or any(not nonnegative(value) for value in phases.values())
            or sum(phases.values()) > early["fit_wall_seconds"] + 1e-6):
        raise ValueError("Fit phase times are missing or inconsistent.")
    curve = read_json(output["reports"] / "curve.json")
    if not isinstance(curve, list) or not 1 <= len(curve) <= config["training"]["max_epochs"]:
        raise ValueError("Persisted epoch count is outside the recipe.")
    selector = training.EarlyStopping(config["training"]["patience"])
    counts = [sum(row["target_class"] == label for row in rows["validation"]) for label in (0, 1)]
    stop = False
    for epoch, point in enumerate(curve, 1):
        matrix = point.get("validation_confusion") if isinstance(point, dict) else None
        if (not isinstance(point, dict) or type(point.get("epoch")) is not int or point["epoch"] != epoch
                or not nonnegative(point.get("train_weighted_loss"))
                or not nonnegative(point.get("validation_macro_f1")) or point["validation_macro_f1"] > 1
                or not isinstance(matrix, list) or len(matrix) != 2
                or any(not isinstance(row, list) or len(row) != 3
                       or any(type(value) is not int or value < 0 for value in row)
                       or sum(row) != counts[index] for index, row in enumerate(matrix))):
            raise ValueError("Curve epochs/metrics/denominators are inconsistent.")
        from operational_evaluation import metrics_from_confusion
        if metrics_from_confusion(matrix)["macro_f1"] != point["validation_macro_f1"]:
            raise ValueError("Curve score does not reproduce its confusion matrix.")
        improved, stop = selector.update(epoch, point["validation_macro_f1"])
        if (type(point.get("improved")) is not bool or point["improved"] != improved
                or type(point.get("patience_counter")) is not int or point["patience_counter"] != selector.bad
                or stop and epoch != len(curve)):
            raise ValueError("Curve violates first maximum or patience.")
    reason = "patience_8" if stop else "max_epochs"
    if (not stop and len(curve) != config["training"]["max_epochs"]
            or early.get("reason") != reason or early.get("completed_epochs") != len(curve)
            or early.get("current_epoch") != len(curve)
            or early.get("best_epoch") != selector.best_epoch or early.get("best_macro_f1") != selector.best
            or metrics["macro_f1"] != selector.best
            or curve[selector.best_epoch - 1]["validation_confusion"] != metrics["confusion_matrix"]):
        raise ValueError("Selected result or stopping reason disagrees with the curve.")
    common = {"best_epoch": selector.best_epoch, "best_macro_f1": selector.best, "epochs": len(curve),
        "stop_reason": reason, "phase_times": phases, "class_weights": weights,
        "fit_wall_seconds": early["fit_wall_seconds"],
        "effective_train_rows_sha256": fixed_fit["effective_train_rows_sha256"],
        "preparation_sha256": fixed_fit["preparation_sha256"], "metrics": metrics,
        "fit_telemetry_sha256": sha256_file(output["reports"] / "fit_telemetry.json"),
        "test_access": "NONE", "historical_comparison": "NOT_PERFORMED_BY_RUNNER"}
    for report in (pre, summary):
        if (not isinstance(report, dict) or any(report.get(k) != v for k, v in common.items())
                or not nonnegative(report.get("loading_data_seconds"))):
            raise ValueError("Summary changed the previously persisted fit evidence.")
    if (pre.get("cost_status") != "NOT_MEASURED" or summary.get("cost_status") != "MEASURED"
            or summary.get("scientific_issue_closed") is not False
            or read_json(output["models"] / "executed_config.json") != config):
        raise ValueError("Cost/issue status or executed configuration is inconsistent.")


def execute(root, authorization, ledger_sha256):
    """Future execution boundary: no smoke, recovery, automatic retry or fallback."""
    root = Path(root).absolute()
    config, impl = load_config(root), implementation_identity(root)
    auth, auth_sha = read_authorization(root, authorization, config, impl, ledger_sha=ledger_sha256)
    gate = gate_evidence(root)
    validate_live_ledger(root, ledger_sha256)
    trusted = load_evaluation_contract(root)
    if trusted.get("future_ledger_path") != LEDGER:
        raise PermissionError("Only the canonical shared ledger is permitted.")
    contract, rows = load_metadata(root)
    if contract != trusted:
        raise ValueError("Evaluation contract changed.")
    ledger = ledger_for(root, contract)
    attempt = config["attempt_ids"]["screening"]
    once = _UnreservedAttempt(ledger, attempt)
    once.read()
    ensure_no_active_attempts(ledger, attempt)
    output = scopes(root, config)
    if any(output[k].exists() or output[k].is_symlink() for k in ("reports", "models")):
        raise RuntimeError("Existing attempt destination requires manual inspection; no overwrite or recovery.")
    environment, diagnostics = parent_environment(config)
    prereg = build_preregistration(config, contract, rows, impl, environment)
    seal = {"schema": SEAL_SCHEMA, "family": FAMILY, "kind": "screening", "attempt_id": attempt,
        "config": config, "implementation": impl, "gate": gate,
        "authorization": auth, "authorization_sha256": auth_sha, "preregistration": prereg,
        "parent_environment": environment, "parent_diagnostics": diagnostics}
    for part in ("reports", "models"):
        output[part].mkdir(parents=True, exist_ok=False)
    workflow.create_json(output["reports"] / "attempt_seal.json", seal)
    seal_sha = sha256_file(output["reports"] / "attempt_seal.json")
    def before_reserve():
        validate_live_ledger(root, ledger_sha256)
        ensure_no_active_attempts(ledger, attempt)
        if implementation_identity(root) != impl or load_config(root) != config or gate_evidence(root) != gate:
            raise RuntimeError("Recipe, code or historical gate changed before reservation.")
        if read_authorization(root, authorization, config, impl, gate, ledger_sha256) != (auth, auth_sha):
            raise PermissionError("Authorization changed before reservation.")
        current, observed = parent_environment(config)
        if current != environment or observed["gpu_uuid"] != diagnostics["gpu_uuid"]:
            raise RuntimeError("Environment or GPU identity changed before reservation.")
        if sha256_file(output["reports"] / "attempt_seal.json") != seal_sha:
            raise RuntimeError("Attempt seal changed.")
    return workflow.run_attempt(once, output["campaign"], output["reports"], attempt, prereg,
        worker, (str(root), authorization, seal_sha),
        lambda _directory, payload: validate_result(root, output, seal, seal_sha, payload),
        limits=config["resources"], expected_ledger_sha=ledger_sha256, prerequisite=before_reserve)


def worker(directory, root, authorization, expected_seal_sha):
    root = Path(root)
    config, impl = load_config(root), implementation_identity(root)
    # Validate the external scope before consulting private historical evidence.
    auth, auth_sha = read_authorization(root, authorization, config, impl)
    gate = gate_evidence(root)
    output = scopes(root, config)
    path = output["reports"] / "attempt_seal.json"
    seal = read_json(path)
    if (Path(directory) != output["reports"] or sha256_file(path) != expected_seal_sha
            or seal.get("schema") != SEAL_SCHEMA or seal.get("kind") != "screening"
            or seal.get("family") != FAMILY or seal.get("config") != config
            or seal.get("attempt_id") != config["attempt_ids"]["screening"]
            or seal.get("implementation") != impl
            or seal.get("gate", {}).get("evidence_sha256") != gate["evidence_sha256"]
            or seal.get("gate", {}).get("evidence") != gate["evidence"]
            or seal.get("authorization") != auth or seal.get("authorization_sha256") != auth_sha):
        raise PermissionError("Worker identity differs from immutable authorization/seal.")
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    events = [e for e in ledger.read()["events"] if e["attempt_id"] == seal["attempt_id"]]
    if ([e["state"] for e in events] != ["RESERVED", "STARTED"]
            or events[0]["preregistration"] != seal["preregistration"]):
        raise PermissionError("Worker requires exactly one STARTED reservation.")
    environment, diagnostics = worker_environment(config)
    if (diagnostics["gpu_uuid"] != seal["parent_diagnostics"]["gpu_uuid"]
            or build_preregistration(config, contract, rows, impl, environment) != seal["preregistration"]):
        raise RuntimeError("Worker environment/population differs from preregistration.")
    if (load_config(root) != config or implementation_identity(root) != impl
            or read_authorization(root, authorization, config, impl, gate) != (auth, auth_sha)):
        raise PermissionError("Authority changed before ECG access.")
    guard = Guard(config["resources"]["maximum_wall_seconds"], config["resources"]["maximum_process_rss_bytes"])
    with math_only():
        _screening(root, config, impl, contract, rows, output, guard, environment, diagnostics)
    guard.check()
    return {"schema": PAYLOAD_SCHEMA, "family": FAMILY, "kind": "screening",
        "attempt_id": seal["attempt_id"], "seal_sha256": expected_seal_sha,
        "artifacts": {name: sha256_file(artifact(output, name)) for name in sorted(FIT_FILES)}}


def describe(root):
    return {"state": "STATIC_DESCRIPTION_NOT_AUTHORIZATION_OR_ATTEMPT_COUNT",
        "phase_a": "IMPLEMENTED_PENDING_REVIEW", "phase_b": "BLOCKED_BEFORE_RESERVATION",
        "gate": "GATE_PENDING_POLICY_DECISION", "config": load_config(root),
        "implementation": implementation_identity(root), "science_fit": "NOT_PERFORMED"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--describe", action="store_true")
    actions.add_argument("--execute", action="store_true")
    parser.add_argument("--authorization")
    parser.add_argument("--ledger-sha256")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[3]
    if args.execute:
        if not args.authorization or not args.ledger_sha256:
            parser.error("External recipe/gate acceptance, individual GO and ledger SHA required.")
        result = execute(root, args.authorization, args.ledger_sha256)
    else:
        if args.authorization or args.ledger_sha256:
            parser.error("Static description accepts no execution arguments.")
        result = describe(root)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))
    return (0 if result.get("state") == "COMPLETED" else 1) if args.execute else 0


if __name__ == "__main__":
    raise SystemExit(main())
