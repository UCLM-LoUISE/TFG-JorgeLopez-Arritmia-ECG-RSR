"""Future #139 FCN stability attempts; describing never imports torch or executes.

The engineering delivery grants no finalist, epoch-rule or individual GO.
Only this official, supervised entry point may later start one approved attempt.
There is no smoke, retry, resume, refit, freeze or test execution route.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import traceback

from evaluation_guards import checked_path, digest_json, sha256_file


LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
CAMPAIGN = "ml/reports/rhythm_v1/issue139_campaign_v1"
GLOBAL_CAMPAIGN = Path(LEDGER).parent.as_posix()
SEAL_SCHEMA = "issue139_fcn_attempt_seal/1.0.0"
PAYLOAD_SCHEMA = "issue139_fcn_worker_result/1.0.0"
SHA = re.compile(r"[0-9a-f]{64}")
BASE_RESULT = "ml/reports/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/result.json"
BASE_RESULT_SHA = "30a7eee8092804243df5b4fab1c67fb4c6facb3d4fef3cd4fb5f0fec32fb3dd2"
BASE_ATTEMPT = "issue123_fcn_screening_01"
BASE_IMPLEMENTATION = "2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051"
FIT_FILES = {
    "reports/preparation.json", "reports/curve.json", "reports/fit_telemetry.json",
    "reports/selected_predictions.json", "reports/reload_predictions.json",
    "reports/prebenchmark_summary.json", "reports/costs.json", "reports/cost_observations.json",
    "reports/summary.json", "reports/stdout.log", "reports/stderr.log",
    "models/checkpoint.pt", "models/transform.json", "models/executed_config.json",
}
COST_CONTEXT = {"method_id": "FCN_1D", "backend": "pytorch", "device_type": "cuda",
    "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": True,
    "parameter_count_policy": "COUNTED"}


def policy():
    # The policy module contains metadata/stdlib logic, not model construction.
    import finalist_preregistration
    return finalist_preregistration


def read_json(path):
    def unique(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("Duplicate JSON key.")
            value[key] = item
        return value
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite JSON.")))


def write_json(path, value):
    # Shared create-only, fsync-backed producer; never replace prior evidence.
    import classical_g2_workflow
    classical_g2_workflow.create_json(Path(path), value)


def ignored(root, *paths):
    for path in paths:
        relative = Path(path).relative_to(root).as_posix()
        if Path(path) != Path(path).resolve():
            raise PermissionError("Scientific destinations cannot be aliases.")
        result = subprocess.run(["git", "--no-optional-locks", "-C", str(root),
            "check-ignore", "-q", "--no-index", relative], capture_output=True)
        if result.returncode != 0:
            raise PermissionError("Private scientific path is not ignored: " + relative)


def commit_identity(root):
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args], text=True).strip()
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("Scientific attempts require a clean, committed tree.")
    return git("rev-parse", "HEAD")


def load_metadata(root):
    from fcn_data import load_metadata as load
    return load(root)


def ledger_for(root, contract):
    from attempt_ledger import AttemptLedger, load_historical_consumption
    history = load_historical_consumption(Path(root), contract["historical_ledger_sources"])
    return AttemptLedger(checked_path(root, LEDGER), history)


def validate_live_ledger(root, expected):
    if not isinstance(expected, str) or not SHA.fullmatch(expected):
        raise PermissionError("A current exact ledger snapshot is required.")
    path = checked_path(root, LEDGER)
    if not path.is_file() or sha256_file(path) != expected:
        raise RuntimeError("BLOCKED_LEDGER_CHANGED_BEFORE_DATA")
    return path


def no_active_attempts(ledger):
    latest = {event["attempt_id"]: event["state"] for event in ledger.read()["events"]}
    if any(state in ("RESERVED", "STARTED") for state in latest.values()):
        raise RuntimeError("BLOCKED_OTHER_ACTIVE_ATTEMPT")


class _UnreservedAttempt:
    """Forbid the historical supervisor's reconciliation/relaunch paths."""
    def __init__(self, ledger, attempt):
        self.ledger, self.attempt, self.path = ledger, attempt, ledger.path
        self.reserved_here = self.reservation_called = False

    def read(self):
        data = self.ledger.read()
        if not self.reserved_here and any(e["attempt_id"] == self.attempt for e in data["events"]):
            raise RuntimeError("Existing/consumed #139 ID: no recovery, resume or retry.")
        return data

    def reserve(self, attempt, preregistration):
        if attempt != self.attempt or self.reservation_called:
            raise RuntimeError("Only one reservation of the individually approved ID.")
        self.read()
        self.reservation_called = True
        result = self.ledger.reserve(attempt, preregistration)
        self.reserved_here = True
        return result

    def transition(self, attempt, state, **kwargs):
        if attempt != self.attempt or not self.reserved_here:
            raise RuntimeError("No transition without this invocation's reservation.")
        return self.ledger.transition(attempt, state, **kwargs)


def scopes(root, config, attempt):
    if not isinstance(attempt, str) or not re.fullmatch(r"[a-z0-9_]+", attempt):
        raise PermissionError("A fixed policy attempt ID is required.")
    output = {key: checked_path(root, value + "/" + attempt) for key, value in config["paths"].items()}
    if set(output) != {"reports", "models"}:
        raise ValueError("Exactly reports/models destinations are required.")
    output["campaign"] = checked_path(root, GLOBAL_CAMPAIGN)
    ignored(Path(root), *output.values())
    return output


def artifact(output, name):
    part, filename = name.split("/", 1)
    if part not in ("reports", "models") or not filename or "/" in filename or filename in (".", ".."):
        raise PermissionError("Artifact outside the exact attempt.")
    path = output[part] / filename
    if path != path.resolve():
        raise PermissionError("Artifact aliases are forbidden.")
    return path


def read_authorization(root, relative, config, impl, attempt, *, ledger_sha=None):
    if not isinstance(relative, str) or not relative.startswith(CAMPAIGN + "/authorizations/"):
        raise PermissionError("External individual GO required before metadata/probes.")
    path = checked_path(root, relative)
    if path.suffix != ".json":
        raise PermissionError("The external authorization must be strict JSON.")
    ignored(Path(root), path)
    auth = read_json(path)
    # Includes APPROVED finalist scope. A technical engineering acceptance fails.
    policy().validate_authorization_scope(auth, config, impl, attempt, ledger_sha256=ledger_sha)
    return auth, sha256_file(path)


def parent_environment(config, seed, *, allowed_compute_pid=None):
    # Lazy import: --describe has no torch import and no resource/data access.
    from sequence_experiment import parent_environment as observe
    environment, diagnostics = observe(config, allowed_compute_pid=allowed_compute_pid)
    environment = deepcopy(environment)
    environment["training_batch_size"] = 16
    environment["seed"] = seed
    environment["platform"] = platform.platform()
    return environment, diagnostics


def worker_environment(config, seed):
    import psutil
    import torch
    from fcn_model import configure_determinism
    from fcn_costs import collect_environment
    from sequence_experiment import _gpu_uuid, _compute_users
    environment, diagnostics = parent_environment(config, seed, allowed_compute_pid=os.getpid())
    determinism = configure_determinism(seed=seed, threads=4, cuda=True)
    actual = _gpu_uuid(torch.cuda.get_device_properties(0).uuid)
    if actual != diagnostics["gpu_uuid"] or torch.cuda.get_device_name(0) != environment["gpu_model"]:
        raise RuntimeError("CUDA/NVML device identity differs.")
    free, total = torch.cuda.mem_get_info(0)
    ram = psutil.virtual_memory().available
    limits = config["resources"]
    if free < limits["minimum_free_cuda_bytes"] or ram < limits["minimum_available_ram_bytes"]:
        raise RuntimeError("Worker lacks approved resources; no fallback/retry.")
    diagnostics = {**diagnostics, "gpu_free_total_bytes": [free, total], "ram_available_bytes": ram,
        "compute_pids_observed": _compute_users(actual, allowed_pid=os.getpid()),
        "torch_cuda_runtime_api_verified": True}
    environment = collect_environment(libraries=environment["libraries"], threads=4,
        training_batch_size=16, seed=seed, determinism=cost_determinism_metadata(determinism, seed),
        device_type="cuda", gpu_model=environment["gpu_model"], gpu_count=torch.cuda.device_count(),
        cuda_runtime_version=environment["cuda_runtime_version"],
        cuda_driver_version=environment["cuda_driver_version"])
    environment["platform"] = platform.platform()
    return environment, diagnostics


def cost_determinism_metadata(observed, seed):
    """Preserve the observed flags; encode only #120 policy counters as text."""
    counts = {"seed": seed, "threads": 4, "interop_threads": 1}
    if not isinstance(observed, dict) or not counts.keys() <= observed.keys():
        raise ValueError("Missing observed determinism counters.")
    result = {}
    for key, value in observed.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Invalid determinism key.")
        if key in counts:
            if type(value) is not int or value != counts[key]:
                raise ValueError("Observed determinism counter differs: " + key)
            result[key] = str(value)
        elif type(value) is bool or (isinstance(value, str) and value.strip()
                and value not in ("NOT_MEASURED", "NOT_APPLICABLE")):
            result[key] = value
        else:
            raise ValueError("Unrepresentable observed determinism flag.")
    return result


def evaluation_identity(contract, plan, entry):
    """Bind control references to the development index, not validation alone.

    load_metadata has already verified both index files and crosschecked the
    original validation rows. This function records those byte sources while
    the immutable plan and ordered reference rows identify the actual subset.
    Seed repetitions preserve the original validation identity unchanged.
    """
    if not isinstance(entry, dict) or entry.get("kind") not in ("seed", "subject"):
        raise ValueError("A planned seed or subject-control entry is required.")
    if digest_json(entry) != digest_json(policy().entry_for(plan, entry.get("attempt_id"))):
        raise ValueError("Evaluation entry differs from the immutable metadata plan.")
    identity = deepcopy(contract["evaluation_identity"])
    if entry["kind"] == "subject":
        refs = deepcopy(contract.get("development_index_refs"))
        base = "ml/data/processed/rhythm_v1/development_build_v1/"
        if not isinstance(refs, dict) or set(refs) != {"main_index.jsonl", "common_validation.jsonl"}:
            raise ValueError("Both verified development index references are required.")
        for name, ref in refs.items():
            if (not isinstance(ref, dict) or set(ref) != {"path", "sha256"}
                    or ref["path"] != base + name or not isinstance(ref["sha256"], str)
                    or not SHA.fullmatch(ref["sha256"])):
                raise ValueError("Invalid development index byte-source reference.")
        if identity.get("reference_sha256") != refs["common_validation.jsonl"]["sha256"]:
            raise ValueError("Original validation identity differs from its byte source.")
        rows = entry["evaluation_rows"]
        identity.update(split="development_subject_control", subject_fold_id=entry["held_afib_group"],
            reference_sha256=refs["main_index.jsonl"]["sha256"],
            reference_source="main_index.jsonl", reference_sources=refs,
            plan_sha256=plan["sha256"], population_ids_sha256=digest_json([r["window_id"] for r in rows]),
            reference_rows_sha256=digest_json([{k: r[k] for k in ("window_id", "target_class", "group_id")}
                                               for r in rows]))
    return identity


def _events(ledger, attempt):
    return [event for event in ledger.read()["events"] if event["attempt_id"] == attempt]


def seed_evidence(root, config, impl, plan, ledger):
    """Verify three existing completed deliveries; no inference/checkpoint load.

    Merely finding three epochs, or an approval with three invented hashes, does
    not establish a fixed control budget. A failed/censored seed blocks controls.
    """
    baseline_path = checked_path(root, BASE_RESULT)
    if sha256_file(baseline_path) != BASE_RESULT_SHA:
        raise RuntimeError("Frozen seed-42 baseline evidence changed.")
    baseline = read_json(baseline_path)
    events = _events(ledger, BASE_ATTEMPT)
    if (not events or events[-1]["state"] != "COMPLETED"
            or baseline.get("state") != "ISSUE123_COMPLETED_LOCAL"
            or baseline.get("attempt_id") != BASE_ATTEMPT
            or baseline.get("selected_epoch") != 14 or baseline.get("reload_state") != "PASS"
            or baseline.get("buffers_unchanged") is not True
            or baseline.get("cost_status") != "MEASURED"
            or baseline.get("implementation", {}).get("sha256") != BASE_IMPLEMENTATION):
        raise RuntimeError("Seed 42 is not the completed equivalent frozen FCN baseline.")
    for relative, expected in baseline["artifacts"].items():
        if sha256_file(checked_path(root, relative)) != expected:
            raise RuntimeError("A frozen seed-42 artifact changed.")
    evidence = {"42": {"attempt_id": BASE_ATTEMPT, "seed": 42, "state": "COMPLETED",
        "best_epoch": 14, "recipe_identity": config["recipe_identity"],
        "population_sha256": plan["base_population_sha256"], "implementation_hash": BASE_IMPLEMENTATION,
        "evidence_sha256": digest_json({"result": BASE_RESULT_SHA, "artifacts": baseline["artifacts"]})}}
    for entry in plan["seed_repetitions"]:
        attempt = entry["attempt_id"]
        events = _events(ledger, attempt)
        if [event["state"] for event in events] != ["RESERVED", "STARTED", "COMPLETED"]:
            raise RuntimeError("All seeds 42/43/44 must be terminal, complete and valid before controls.")
        output = scopes(root, config, attempt)
        result = read_json(output["reports"] / "result.json")
        worker_result = read_json(output["reports"] / "worker_result.json")
        supervisor = read_json(output["reports"] / "supervisor.json")
        seal = read_json(output["reports"] / "attempt_seal.json")
        result_sha = sha256_file(output["reports"] / "result.json")
        if (result.get("state") != "COMPLETED" or events[-1].get("result", {}).get("result_sha256") != result_sha
                or result.get("worker_result_sha256") != sha256_file(output["reports"] / "worker_result.json")
                or result.get("supervisor_sha256") != sha256_file(output["reports"] / "supervisor.json")
                or supervisor.get("state") != "COMPLETED" or worker_result.get("status") != "COMPLETED"
                or events[0].get("preregistration") != seal.get("preregistration")):
            raise RuntimeError("Seed delivery is not linked to the canonical terminal ledger.")
        validate_result(root, output, seal, sha256_file(output["reports"] / "attempt_seal.json"),
                        worker_result["payload"])
        summary = read_json(output["reports"] / "summary.json")
        evidence[str(entry["seed"])] = {"attempt_id": attempt, "seed": entry["seed"], "state": "COMPLETED",
            "best_epoch": summary["best_epoch"], "recipe_identity": config["recipe_identity"],
            "population_sha256": plan["base_population_sha256"], "implementation_hash": impl["sha256"],
            "evidence_sha256": digest_json({"result": result_sha, "artifacts": worker_result["payload"]["artifacts"]})}
    return evidence


def _epoch_budget(root, config, impl, plan, entry, ledger):
    if entry["kind"] == "seed":
        return None
    return policy().derive_epoch_budget(seed_evidence(root, config, impl, plan, ledger), config, impl)


def _select_arrays(arrays, original_rows, requested):
    """Only select after authorized loading of ORIGINAL partitions; never retag."""
    import numpy as np
    lookup = {}
    for split in ("train", "validation"):
        if len(arrays[split]) != len(original_rows[split]):
            raise ValueError("Original source amplitudes/metadata differ.")
        for index, row in enumerate(original_rows[split]):
            identifier = row["window_id"]
            if identifier in lookup:
                raise ValueError("Duplicate original window ID.")
            lookup[identifier] = (split, index, row)
    indices = []
    for row in requested:
        split, index, reference = lookup[row["window_id"]]
        if row != reference:
            raise PermissionError("Fold rows cannot retag original partitions or alter references.")
        indices.append((split, index))
    if not indices:
        raise ValueError("Empty effective training/evaluation population.")
    return np.stack([arrays[split][index] for split, index in indices])


def benchmark(root, config, impl, contract, original_rows, output, model, normalizer,
              validation, fit_summary, environment, guard):
    """Technical cost sample #120, not held-out control evaluation or selection."""
    import numpy as np
    import torch
    from fcn_costs import measure_inference_costs, build_cost_record
    from fcn_model import normalize_windows
    from fcn_experiment import peak_rss
    env = cost_environment(environment)

    def one(raw):
        guard.check()
        begin = time.perf_counter()
        prepared = normalize_windows(np.asarray(raw)[None, ...], normalizer)
        preparation = time.perf_counter() - begin
        torch.cuda.synchronize()
        begin = time.perf_counter()
        tensor = torch.from_numpy(prepared).to("cuda:0")
        torch.cuda.synchronize()
        transfer = time.perf_counter() - begin
        begin = time.perf_counter()
        with torch.inference_mode():
            logits = model(tensor)
            probability = torch.softmax(logits, dim=1)
        torch.cuda.synchronize()
        inference = time.perf_counter() - begin
        begin = time.perf_counter()
        prediction = int(torch.argmax(logits, dim=1).cpu().item())
        score = float(probability[0, 1].cpu())
        torch.cuda.synchronize()
        transfer += time.perf_counter() - begin
        guard.check()
        return prediction, score, {"preparation_wall_seconds": preparation,
            "transfer_wall_seconds": transfer, "model_wall_seconds": inference}

    artifacts = benchmark_artifacts(root, impl, output)
    counts = {"total": sum(p.numel() for p in model.parameters()),
              "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad)}
    costs, observations = measure_inference_costs(policy=contract["cost_policy"],
        validation_rows=original_rows["validation"], windows=validation, predict_one=one,
        environment=env, artifact_paths=artifacts, root=root, fit_wall_seconds=fit_summary["fit_wall_seconds"],
        peak_rss_bytes=peak_rss(), peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(), parameter_counts=counts,
        synchronize=torch.cuda.synchronize, execution_context=deepcopy(COST_CONTEXT))
    costs = build_cost_record(policy=contract["cost_policy"], observations=observations["measurements"],
        warmup_observations=observations["warmups"], environment=costs["environment"], artifacts=costs["artifacts"],
        fit_wall_seconds=fit_summary["fit_wall_seconds"], peak_rss_bytes=peak_rss(),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(), parameter_counts=counts,
        execution_context=costs["execution_context"])
    validate_cost_evidence(costs, observations, contract["cost_policy"], fit_summary["fit_wall_seconds"])
    write_json(output["reports"] / "costs.json", costs)
    write_json(output["reports"] / "cost_observations.json", observations)
    return costs


def cost_environment(environment):
    # platform belongs to preregistration, not the closed #120 cost schema.
    return {key: deepcopy(value) for key, value in environment.items() if key != "platform"}


def validate_cost_environment(environment, contract):
    """Pure template validation, performed before reservation and before data."""
    from cost_protocol import make_cost_record
    make_cost_record(contract["cost_policy"], environment=cost_environment(environment),
                     execution_context=deepcopy(COST_CONTEXT))


def benchmark_artifacts(root, impl, output):
    artifacts = [{"path": (output["models"] / name).relative_to(root).as_posix(), "format": fmt, "role": role}
        for name, fmt, role in (("checkpoint.pt", "torch_state_dict", "model"),
            ("transform.json", "json", "representation"), ("executed_config.json", "json", "recipe"))]
    artifacts.extend({"path": path, "format": "python" if path.endswith(".py") else
        "json" if path.endswith(".json") else "text", "role": "implementation" if path.endswith(".py") else "other"}
        for path in impl["files"])
    return artifacts


def validate_cost_evidence(costs, observations, cost_policy, fit_seconds):
    from fcn_costs import build_cost_record
    from cost_protocol import validate_cost_record
    if not isinstance(observations, dict) or set(observations) != {"warmups", "measurements"}:
        raise ValueError("Incomplete preserved cost observations.")
    validate_cost_record(costs, cost_policy)
    resources = costs["resources"]
    rebuilt = build_cost_record(policy=cost_policy, observations=observations["measurements"],
        warmup_observations=observations["warmups"], environment=costs["environment"], artifacts=costs["artifacts"],
        fit_wall_seconds=fit_seconds, peak_rss_bytes=resources["process_peak_RSS_bytes"]["value"],
        peak_cuda_allocated_bytes=resources["cuda_peak_allocated_bytes"]["value"],
        peak_cuda_reserved_bytes=resources["cuda_peak_reserved_bytes"]["value"],
        parameter_counts={k: v["value"] for k, v in costs["parameters"].items()},
        execution_context=costs["execution_context"])
    if costs != rebuilt or costs["status"] != "MEASURED" or costs["execution_context"]["method_id"] != "FCN_1D":
        raise ValueError("Costs incomplete or inconsistent with the retained observations.")


def _reset_cuda_peak_memory_stats():
    """External device boundary; protected CPU fixtures replace only this call."""
    import torch
    torch.cuda.reset_peak_memory_stats()


def _scientific_worker(root, config, impl, contract, original_rows, plan, entry, output,
                       epoch_budget, environment, diagnostics):
    import torch
    from fcn_data import load_amplitudes
    from fcn_experiment import Guard
    import fcn_stability_training as training
    guard = Guard(config["resources"]["maximum_wall_seconds"], config["resources"]["maximum_process_rss_bytes"])
    begin = time.perf_counter()
    arrays = {split: load_amplitudes(root, contract, original_rows, split) for split in ("train", "validation")}
    loading = time.perf_counter() - begin
    train = _select_arrays(arrays, original_rows, entry["train_rows"])
    identity = evaluation_identity(contract, plan, entry)
    _reset_cuda_peak_memory_stats()
    write_json(output["models"] / "executed_config.json", {"candidate": config, "entry": entry,
        "epoch_budget": epoch_budget, "implementation_hash": impl["sha256"]})
    common = {"seed": entry["seed"], "config_hash": config["config_hash"],
              "implementation_hash": impl["sha256"], "guard": guard}
    if entry["kind"] == "seed":
        evaluation = _select_arrays(arrays, original_rows, entry["evaluation_rows"])
        summary = training.train_seed(train, entry["train_rows"], evaluation, entry["evaluation_rows"],
                                       identity, output, **common)
    else:
        # The training API has no held-out argument; not even an array is supplied.
        summary = training.train_control(train, entry["train_rows"], identity, output,
                                         epochs=epoch_budget["value"], **common)
        evaluation = _select_arrays(arrays, original_rows, entry["evaluation_rows"])
    early = read_json(output["reports"] / "fit_telemetry.json")
    if early["fit_wall_seconds"] != summary["fit_wall_seconds"] or early["status"] != "COMPLETED":
        raise ValueError("Durable completed fit telemetry must precede reload/costs.")
    model, normalizer, final = training.finalize(evaluation, entry["evaluation_rows"], identity, output,
        kind=entry["kind"], **common)
    before = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    pre = {"schema": "issue139_fcn_summary/1.0.0", "attempt_id": entry["attempt_id"],
        "kind": entry["kind"], "seed": entry["seed"], "config_hash": config["config_hash"],
        "implementation_hash": impl["sha256"], "plan_sha256": plan["sha256"],
        "population_sha256": entry["population_sha256"], "epoch_budget": epoch_budget,
        "epochs": summary["epochs"], "best_epoch": summary["best_epoch"],
        "stop_reason": summary["stop_reason"], "fit_wall_seconds": summary["fit_wall_seconds"],
        "phase_times": summary["phase_times"], "metrics": final["metrics"],
        "loading_data_seconds": loading, "fit_time_boundary": summary["fit_time_boundary"],
        "fit_telemetry_sha256": sha256_file(output["reports"] / "fit_telemetry.json"),
        "reload_status": final["reload_status"], "cost_status": "NOT_MEASURED",
        "cost_population_scope": "original_100_issue120_validation_ids_technical_timing_only_not_control_evaluation",
        "cost_scope_warning": "cost_sample_may_overlap_fold_training_never_used_for_selection",
        "worker_diagnostics": diagnostics, "test_access": "NONE", "freeze_approved": False}
    write_json(output["reports"] / "prebenchmark_summary.json", pre)
    costs = benchmark(root, config, impl, contract, original_rows, output, model, normalizer,
                      arrays["validation"], summary, environment, guard)
    if any(not torch.equal(value, model.state_dict()[key].detach().cpu()) for key, value in before.items()):
        raise ValueError("Benchmark changed parameters/BatchNorm state.")
    guard.check()
    write_json(output["reports"] / "summary.json", {**pre, "cost_status": costs["status"]})


def _evaluate(rows, saved, identity):
    from operational_evaluation import evaluate_windows
    ids = [row["window_id"] for row in rows]
    if saved.get("ids") != ids:
        raise ValueError("Selected/reloaded predictions differ from the authorized held-out population.")
    return evaluate_windows(authorized_ids=ids, window_ids=ids, predicted_ids=ids,
        y_true=[r["target_class"] for r in rows], group_ids=[r["group_id"] for r in rows],
        y_pred=saved["predictions"], scores=saved["scores"], unavailable_reasons=saved["reasons"],
        score_metadata={"kind": "probability", "calibrated": False, "source": "FCN_softmax_AFIB"},
        identity=identity, expected_identity=identity)


def validate_result(root, output, seal, seal_sha, payload, *, fixture=False):
    """Validate retained evidence; production callers never accept fixture fits.

    The explicit Python-only fixture flag permits the protected CPU integration
    tests to validate truthfully labelled artificial producers. It is absent
    from the CLI, authorization and production worker/supervisor calls.
    """
    if type(fixture) is not bool:
        raise ValueError("Explicit boolean evidence scope required.")
    exact = {"schema": PAYLOAD_SCHEMA, "family": "FCN_1D", "kind": seal["entry"]["kind"],
             "attempt_id": seal["entry"]["attempt_id"], "seal_sha256": seal_sha}
    if not isinstance(payload, dict) or set(payload) != set(exact) | {"artifacts"} or any(payload[k] != v for k, v in exact.items()):
        raise ValueError("Worker payload identity differs.")
    if not isinstance(payload["artifacts"], dict) or set(payload["artifacts"]) != FIT_FILES:
        raise ValueError("An exact complete #139 artifact inventory is required.")
    for name, expected in payload["artifacts"].items():
        if not isinstance(expected, str) or not SHA.fullmatch(expected) or sha256_file(artifact(output, name)) != expected:
            raise ValueError("Artifact hash mismatch: " + name)
    config, impl = policy().load_config(root), policy().implementation_identity(root)
    contract, rows = load_metadata(root)
    plan = policy().build_plan(rows, config)
    entry = policy().entry_for(plan, exact["attempt_id"])
    if seal["config"] != config or seal["implementation"] != impl or seal["entry"] != entry or seal["plan_sha256"] != plan["sha256"]:
        raise ValueError("Current approved recipe/runtime/population differs from immutable seal.")
    policy().validate_authorization(seal["authorization"], config, impl, plan, exact["attempt_id"],
        ledger_sha256=seal["authorization"]["ledger_sha256"], commit=seal["commit"], epoch_budget=seal["epoch_budget"])
    identity = evaluation_identity(contract, plan, entry)
    selected = read_json(output["reports"] / "selected_predictions.json")
    reload = read_json(output["reports"] / "reload_predictions.json")
    metrics = _evaluate(entry["evaluation_rows"], selected, identity)
    reloaded_metrics = _evaluate(entry["evaluation_rows"], reload, identity)
    if (selected.get("metrics") != metrics
            or {k: v for k, v in reloaded_metrics.items() if k != "scores"}
            != {k: v for k, v in metrics.items() if k != "scores"}):
        raise ValueError("Persisted selected/reload metrics differ from trusted references.")
    validate_reload_evidence(selected, reload)
    early = read_json(output["reports"] / "fit_telemetry.json")
    preparation = read_json(output["reports"] / "preparation.json")
    curve = read_json(output["reports"] / "curve.json")
    pre = read_json(output["reports"] / "prebenchmark_summary.json")
    summary = read_json(output["reports"] / "summary.json")
    validate_fit_evidence(config, impl, plan, entry, seal["epoch_budget"], output,
                          preparation, curve, early, pre, summary, metrics, fixture=fixture)
    validate_cost_evidence(read_json(output["reports"] / "costs.json"),
        read_json(output["reports"] / "cost_observations.json"), contract["cost_policy"], early["fit_wall_seconds"])


def validate_reload_evidence(selected, reload):
    if (reload.get("classes_exact") is not True or reload["predictions"] != selected["predictions"]
            or reload["reasons"] != selected["reasons"] or reload.get("tolerance") != {"atol": 1e-6, "rtol": 1e-5}):
        raise ValueError("Reload class/availability/tolerance mismatch.")
    difference = 0.
    for before, after in zip(selected["scores"], reload["scores"]):
        if before is None or after is None:
            if before is not None or after is not None:
                raise ValueError("Reload availability mismatch.")
        # Match numpy.allclose(selected, reloaded): atol + rtol*abs(reloaded).
        # math.isclose uses max(atol, rtol*max(...)) and is a different contract.
        elif not abs(before - after) <= 1e-6 + 1e-5 * abs(after):
            raise ValueError("Reload score mismatch; no refit.")
        else:
            difference = max(difference, abs(before - after))
    if difference != reload.get("maximum_score_absolute_difference"):
        raise ValueError("Reload maximum difference is inconsistent.")


def validate_fit_evidence(config, impl, plan, entry, epoch_budget, output, preparation,
                          curve, early, pre, summary, metrics, *, fixture=False):
    if type(fixture) is not bool:
        raise ValueError("Explicit boolean evidence scope required.")
    if (early.get("status") != "COMPLETED" or early.get("fixture") is not fixture
            or early.get("kind") != entry["kind"] or early.get("seed") != entry["seed"]
            or early.get("config_hash") != config["config_hash"] or early.get("implementation_hash") != impl["sha256"]
            or early.get("train_rows_sha256") != digest_json(entry["train_rows"])
            or early.get("effective_train_windows") != len(entry["train_rows"])
            or early.get("cost_status") != "NOT_MEASURED" or early.get("reload_status") != "NOT_VERIFIED"
            or early.get("resume_permitted") is not False or not isinstance(curve, list) or not curve):
        raise ValueError("Completed fit telemetry identity/support/state differs.")
    if (early.get("preparation_sha256") != sha256_file(output["reports"] / "preparation.json")
            or preparation.get("train_rows_sha256") != digest_json(entry["train_rows"])
            or preparation.get("train_windows") != len(entry["train_rows"])
            or preparation.get("fixture") is not fixture or preparation.get("external_preparation") != "identity"
            or early.get("checkpoint_sha256") != sha256_file(output["models"] / "checkpoint.pt")
            or preparation.get("normalizer_sha256") != digest_json(read_json(output["models"] / "transform.json"))):
        raise ValueError("Train-only normalization/preparation provenance differs.")
    counts = {str(k): sum(r["target_class"] == k for r in entry["train_rows"]) for k in (0, 1)}
    if preparation.get("train_class_counts") != counts or any(n <= 0 for n in counts.values()):
        raise ValueError("Both effective training classes must remain present.")
    if [row.get("epoch") for row in curve] != list(range(1, len(curve) + 1)) or len(curve) > 60:
        raise ValueError("Invalid contiguous fit curve.")
    if entry["kind"] == "seed":
        from operational_evaluation import metrics_from_confusion
        best, best_epoch, bad = None, None, 0
        for row in curve:
            value = metrics_from_confusion(row["validation_confusion"])["macro_f1"]
            if value != row["validation_macro_f1"]:
                raise ValueError("Curve selection metric differs from retained confusion.")
            improved = best is None or value > best
            if improved:
                best, best_epoch, bad = value, row["epoch"], 0
            else:
                bad += 1
            if row["improved"] != improved or row["patience_counter"] != bad or (bad >= 8 and row["epoch"] != len(curve)):
                raise ValueError("First strict maximum/patience policy changed.")
        if not ((bad == 8 and early["stop_reason"] == "patience_8") or
                (len(curve) == 60 and early["stop_reason"] == "max_epochs")):
            raise ValueError("Scientific seed did not end through its approved stopping rule.")
        if early["best_epoch"] != best_epoch or early["best_macro_f1"] != best or metrics["macro_f1"] != best:
            raise ValueError("Selected seed checkpoint differs from its first maximum.")
    else:
        if (not epoch_budget or len(curve) != epoch_budget["value"] or early["epochs"] != epoch_budget["value"]
                or early["best_epoch"] != epoch_budget["value"] or early["best_macro_f1"] is not None
                or early.get("fixed_epochs") != epoch_budget["value"] or early.get("stop_reason") != "fixed_epochs"
                or any(row.get("checkpoint_policy") != "final_fixed_epoch_no_heldout_selection"
                    or any(key.startswith("validation_") for key in row) for row in curve)):
            raise ValueError("Subject controls must train exactly the approved fixed budget without held-out selection.")
    if early["epochs"] != len(curve) or not isinstance(early["fit_wall_seconds"], (int, float)) or not math.isfinite(early["fit_wall_seconds"]) or early["fit_wall_seconds"] <= 0:
        raise ValueError("Fit duration/epoch evidence invalid.")
    for report in (pre, summary):
        if (report.get("attempt_id") != entry["attempt_id"] or report.get("kind") != entry["kind"]
                or report.get("seed") != entry["seed"] or report.get("metrics") != metrics
                or report.get("fit_wall_seconds") != early["fit_wall_seconds"]
                or report.get("fit_telemetry_sha256") != sha256_file(output["reports"] / "fit_telemetry.json")
                or report.get("epoch_budget") != epoch_budget or report.get("freeze_approved") is not False
                or report.get("test_access") != "NONE" or report.get("reload_status") != "VERIFIED"):
            raise ValueError("Final summary differs from preserved training/reload/population evidence.")
    if pre.get("cost_status") != "NOT_MEASURED" or summary.get("cost_status") != "MEASURED":
        raise ValueError("Cost completion must remain separate from the earlier snapshot.")
    executed = read_json(output["models"] / "executed_config.json")
    if executed != {"candidate": config, "entry": entry, "epoch_budget": epoch_budget, "implementation_hash": impl["sha256"]}:
        raise ValueError("Executed recipe/population differs from the approved entry.")


def execute(root, authorization, ledger_sha256, attempt):
    """One future GO, one reservation, one supervised worker; never resume."""
    import classical_g2_workflow as workflow
    root = Path(root).absolute()
    p = policy()
    config, impl = p.load_config(root), p.implementation_identity(root)
    auth, auth_sha = read_authorization(root, authorization, config, impl, attempt, ledger_sha=ledger_sha256)
    commit = commit_identity(root)
    validate_live_ledger(root, ledger_sha256)
    contract, rows = load_metadata(root)
    if contract.get("future_ledger_path") != LEDGER:
        raise PermissionError("Only the canonical common ledger is permitted.")
    plan = p.build_plan(rows, config)
    entry = p.entry_for(plan, attempt)
    ledger = ledger_for(root, contract)
    once = _UnreservedAttempt(ledger, attempt)
    once.read()
    no_active_attempts(ledger)
    epoch_budget = _epoch_budget(root, config, impl, plan, entry, ledger)
    p.validate_authorization(auth, config, impl, plan, attempt, ledger_sha256=ledger_sha256,
                             commit=commit, epoch_budget=epoch_budget)
    output = scopes(root, config, attempt)
    if any(output[key].exists() or output[key].is_symlink() for key in ("reports", "models")):
        raise RuntimeError("Prior attempt destination: inspect manually; no overwrite/recovery.")
    environment, diagnostics = parent_environment(config, entry["seed"])
    validate_cost_environment(environment, contract)
    prereg = p.build_preregistration(config, plan, impl, environment, attempt,
        epoch_budget=epoch_budget, scope_approval=auth["scope_approval"])
    seal = {"schema": SEAL_SCHEMA, "attempt_id": attempt, "config": config, "implementation": impl,
        "entry": entry, "plan_sha256": plan["sha256"], "epoch_budget": epoch_budget, "commit": commit,
        "authorization": auth, "authorization_sha256": auth_sha, "preregistration": prereg,
        "parent_environment": environment, "parent_diagnostics": diagnostics}
    for key in ("reports", "models"):
        output[key].mkdir(parents=True, exist_ok=False)
    write_json(output["reports"] / "attempt_seal.json", seal)
    seal_sha = sha256_file(output["reports"] / "attempt_seal.json")

    def before_reserve():
        validate_live_ledger(root, ledger_sha256)
        no_active_attempts(ledger)
        if commit_identity(root) != commit or p.load_config(root) != config or p.implementation_identity(root) != impl:
            raise RuntimeError("Committed recipe/runtime changed before reservation.")
        if read_authorization(root, authorization, config, impl, attempt, ledger_sha=ledger_sha256) != (auth, auth_sha):
            raise PermissionError("GO changed before reservation.")
        current_contract, current_rows = load_metadata(root)
        if current_contract != contract or p.build_plan(current_rows, config) != plan:
            raise RuntimeError("Development population changed before reservation.")
        if _epoch_budget(root, config, impl, plan, entry, ledger) != epoch_budget:
            raise RuntimeError("Completed seed evidence/fixed control budget changed.")
        current, observed = parent_environment(config, entry["seed"])
        validate_cost_environment(current, contract)
        if current != environment or observed["gpu_uuid"] != diagnostics["gpu_uuid"]:
            raise RuntimeError("Environment/GPU identity changed before reservation.")
        if sha256_file(output["reports"] / "attempt_seal.json") != seal_sha:
            raise RuntimeError("Immutable attempt seal changed.")
    return workflow.run_attempt(once, output["campaign"], output["reports"], attempt, prereg,
        worker, (str(root), authorization, attempt, seal_sha),
        lambda _directory, payload: validate_result(root, output, seal, seal_sha, payload),
        limits=config["resources"], expected_ledger_sha=ledger_sha256, prerequisite=before_reserve)


def worker(directory, root, authorization, attempt, expected_seal_sha):
    root = Path(root)
    p = policy()
    config, impl = p.load_config(root), p.implementation_identity(root)
    auth, auth_sha = read_authorization(root, authorization, config, impl, attempt)
    output = scopes(root, config, attempt)
    path = output["reports"] / "attempt_seal.json"
    seal = read_json(path)
    if (Path(directory) != output["reports"] or sha256_file(path) != expected_seal_sha
            or seal.get("schema") != SEAL_SCHEMA or seal.get("attempt_id") != attempt
            or seal.get("config") != config or seal.get("implementation") != impl
            or seal.get("authorization") != auth or seal.get("authorization_sha256") != auth_sha
            or commit_identity(root) != seal.get("commit")):
        raise PermissionError("Worker differs from immutable GO, commit, recipe or seal.")
    contract, rows = load_metadata(root)
    plan = p.build_plan(rows, config)
    entry = p.entry_for(plan, attempt)
    ledger = ledger_for(root, contract)
    events = _events(ledger, attempt)
    if ([e["state"] for e in events] != ["RESERVED", "STARTED"]
            or events[0]["preregistration"] != seal["preregistration"]
            or plan["sha256"] != seal["plan_sha256"] or entry != seal["entry"]):
        raise PermissionError("Worker requires exactly one STARTED reservation of its verified population.")
    epoch_budget = _epoch_budget(root, config, impl, plan, entry, ledger)
    p.validate_authorization(auth, config, impl, plan, attempt, ledger_sha256=auth["ledger_sha256"],
                             commit=seal["commit"], epoch_budget=epoch_budget)
    environment, diagnostics = worker_environment(config, entry["seed"])
    validate_cost_environment(environment, contract)
    if (diagnostics["gpu_uuid"] != seal["parent_diagnostics"]["gpu_uuid"]
            or p.build_preregistration(config, plan, impl, environment, attempt,
                epoch_budget=epoch_budget, scope_approval=auth["scope_approval"]) != seal["preregistration"]
            or read_authorization(root, authorization, config, impl, attempt) != (auth, auth_sha)):
        raise PermissionError("Worker resources/GO/preregistration changed before amplitudes.")
    # Logs are create-only, flushed and closed before hashing the final payload.
    with (output["reports"] / "stdout.log").open("x", encoding="utf-8") as stdout:
        with (output["reports"] / "stderr.log").open("x", encoding="utf-8") as stderr:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                try:
                    _scientific_worker(root, config, impl, contract, rows, plan, entry, output,
                                       epoch_budget, environment, diagnostics)
                except BaseException:
                    traceback.print_exc()
                    raise
                finally:
                    stdout.flush()
                    stderr.flush()
                    os.fsync(stdout.fileno())
                    os.fsync(stderr.fileno())
    return {"schema": PAYLOAD_SCHEMA, "family": "FCN_1D", "kind": entry["kind"],
        "attempt_id": attempt, "seal_sha256": expected_seal_sha,
        "artifacts": {name: sha256_file(artifact(output, name)) for name in sorted(FIT_FILES)}}


def describe(root):
    p = policy()
    config = p.load_config(root)
    return {"schema": "issue139_fcn_static_description/1.0.0", "config": config,
        "implementation": p.implementation_identity(root), "candidate_scope": "PROVISIONAL",
        "scientific_execution": "BLOCKED_BEFORE_RESERVATION", "scientific_fits": "NOT_PERFORMED_BY_DESCRIPTION",
        "epoch_rule": "PENDING_EXPLICIT_RULE_APPROVAL_AND_ALL_THREE_COMPLETED_SEEDS",
        "freeze": config["freeze_status"], "ledger": "NOT_READ_BY_DESCRIPTION", "cuda": "NOT_INITIALIZED"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--describe", action="store_true")
    action.add_argument("--execute", action="store_true")
    parser.add_argument("--authorization")
    parser.add_argument("--ledger-sha256")
    parser.add_argument("--attempt-id")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[3]
    if args.execute:
        if not args.authorization or not args.ledger_sha256 or not args.attempt_id:
            parser.error("Explicit finalist acceptance, individual GO, attempt ID and current ledger SHA required.")
        result = execute(root, args.authorization, args.ledger_sha256, args.attempt_id)
        print(json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False))
        return 0 if result.get("state") == "COMPLETED" else 1
    if args.authorization or args.ledger_sha256 or args.attempt_id:
        parser.error("A static description accepts no execution arguments.")
    print(json.dumps(describe(root), sort_keys=True, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
