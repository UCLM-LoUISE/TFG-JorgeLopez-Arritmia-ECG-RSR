"""Offline E4-C1 pilot; no operational service, training, or historical journal.

freeze seals exact jobs/code/sources/conditions before any trained forward.
run verifies the seal, executes four original/experimental 10 s parity pairs
FIRST, and only then permits the listed 5/7/10 s transfers. No warm-up forward.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import time

from .e4c1_pilot import (PilotLedger, audit_sources, select_pilot, predictor_input,
                         read_mitbih_support, file_sha256, object_sha256,
                         execute_prepared, operation_identity, require)

BASE = "1f13488b1c78d4a25aa4728831827fb34dd92798"
ADC_CSV = "private/e4b-cadencia-5-10/e4b_issue108_original_prefix.csv"
ADC_SHA = "49090a1c223fb829ea20bdb78fb0290b3862906f8b84c4191807a5c432d50c25"
SELECTED = "ml/models/rhythm_v1/own_nafib_20261030_v3_local/selected.json"
POLICY = "ml/models/rhythm_v1/own_nafib_20261030_v3_local/decision-policy.json"


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def utc():
    return datetime.now(timezone.utc).isoformat()


def experiment_directory(root, directory):
    root, directory = Path(root).resolve(), Path(directory).resolve()
    require(directory.is_relative_to(root / "private/e4c1-longitudes"), "e4c1_private_directory_only")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def conditions():
    import numpy, scipy, torch, wfdb
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), platform.machine())
    return {"device": "cpu", "dtype": "float32", "batch": 1,
            "threads": 4, "interop_threads": 1, "deterministic_algorithms": True,
            "hardware": {"cpu_model": cpu, "machine": platform.machine(), "logical_cpus": os.cpu_count()},
            "software": {"python": platform.python_version(), "torch": torch.__version__,
                         "numpy": numpy.__version__, "scipy": scipy.__version__, "wfdb": wfdb.__version__},
            "rss_limit_bytes": 2500 * 1024**2}


def adc_description(root):
    require(file_sha256(root / ADC_CSV) == ADC_SHA, "e4c1_original_adc_prefix_changed")
    with (root / ADC_CSV).open() as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 5544 and int(rows[0]["time_ms"]) == 402058
            and int(rows[-1]["time_ms"]) == 432062, "e4c1_adc_original_clock")
    source = "local-csv-text:sha256:" + ADC_SHA
    return {"source_kind": "adc", "record_id": "archived_issue108_prefix",
            "group_id": "issue108_subject01", "split": "device_unlabelled",
            "source_ref": source, "signal_epoch_id": source + ":observed-segment:1",
            "clock_id": source + ":source-millis", "channel": 0, "channel_name": "A0", "unit": "ADC_count",
            "ticks_per_second": 1000, "grid_origin_tick": 402058,
            "source_range_start_tick": 402058, "source_range_end_tick": 432063,
            "source_sha256": {"csv": ADC_SHA}, "raw_sha256": ADC_SHA,
            "csv_path": ADC_CSV, "observed_frontier_tick": 432062,
            "labels_available": False}


def build_jobs(inventory, pilot, adc):
    jobs = []
    # Predeclared first validation record, ends 10/15 s; no model scores used.
    native = inventory["selection"][0]
    for source, ends in ((native, (3600, 5400)), (adc, (422058, 427058))):
        for end in ends:
            for route in ("original", "experimental"):
                frequency = source["ticks_per_second"]
                job = {**source, "start_tick": end - 10 * frequency, "end_tick": end,
                       "length_seconds": 10, "route": route, "job_kind": "parity",
                       "source_range_start_tick": source.get("source_range_start_tick", source.get("start_tick")),
                       "source_range_end_tick": source.get("source_range_end_tick", source.get("end_tick"))}
                job["job_id"] = f"parity:{source['source_kind']}:{end}:{route}"
                job["instant_id"] = f"parity:{source['source_kind']}:{end}"
                jobs.append(job)
    jobs.extend(pilot["jobs"])
    for end in (422058, 427058):
        for length in (5, 7, 10):
            jobs.append({**adc, "job_id": f"adc:{end}:{length}", "instant_id": f"adc:{end}",
                         "job_kind": "pilot_adc", "route": "experimental", "length_seconds": length,
                         "start_tick": end - length * 1000, "end_tick": end,
                         "reference": {"label": None, "disposition": "unlabelled"},
                         "common_reference": None, "selection_reason": "fixed_first_20_and_25_seconds_archived_origin"})
    for job in jobs:
        predictor_input(job)
    require(len({j["job_id"] for j in jobs}) == len(jobs) == 254, "e4c1_exact_pilot_size")
    return jobs


def freeze(root, directory):
    root = Path(root).resolve()
    directory = experiment_directory(root, directory)
    require(not (directory / "protocol.json").exists(), "e4c1_protocol_already_sealed")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip() == BASE
            and subprocess.check_output(["git", "branch", "--show-current"], cwd=root, text=True).strip()
            == "experiment/contextos-multiescala-e4c", "e4c1_git_base_or_branch_changed")
    preflight_path = directory / "preflight.json"
    preflight = json.loads(preflight_path.read_text())
    require(preflight.get("all_pass") is True and preflight.get("trained_forwards") == 0,
            "e4c1_preflight_required")
    protected = json.loads((root / "private/e4c1-longitudes/base-audit.json").read_text())["protected_sha256"]
    require(all(file_sha256(root / p) == h for p, h in protected.items()), "e4c1_protected_changed")
    inventory = audit_sources(root)
    pilot = select_pilot(inventory)
    adc = adc_description(root)
    jobs = build_jobs(inventory, pilot, adc)
    paths = sorted([str(p.relative_to(root)) for parent in (root / "ml/src/rhythm", root / "ml/tests")
                    for p in parent.glob("*e4c1*.py")])
    code = {p: file_sha256(root / p) for p in paths}
    require(preflight.get("code_sha256") == code, "e4c1_preflight_code_changed")
    files = {**inventory["files"], ADC_CSV: ADC_SHA, SELECTED: file_sha256(root / SELECTED),
             POLICY: file_sha256(root / POLICY),
             "docs/ml/e4c1_longitudes_protocolo.md": file_sha256(root / "docs/ml/e4c1_longitudes_protocolo.md")}
    manifest = json.loads((root / SELECTED).read_text())
    for member in manifest["members"]:
        files[member["checkpoint_path"]] = file_sha256(root / member["checkpoint_path"])
        require(files[member["checkpoint_path"]] == member["checkpoint_sha256"], "e4c1_checkpoint_changed")
    policy = json.loads((root / POLICY).read_text())
    from .own_worker_v3 import validate_policy
    validate_policy(policy, manifest["ensemble_sha256"], manifest["preparation"]["sha256"])
    from .e4c1_preparation import preparation_spec, preparation_hash
    protocol = {"schema": "e4c1_length_transfer_protocol/1.0.0", "frozen_utc": utc(),
                "base_commit": BASE, "branch": "experiment/contextos-multiescala-e4c",
                "question": "transfer unchanged ten-second-trained C1 weights to physical supports",
                "lengths_seconds": [5, 7, 10], "stride_seconds": 5,
                "common_ends": True, "first_paired_decision_wait_seconds": 10,
                "selected_before_prediction": True, "sample_enriched_by_annotations": True,
                "inventory": inventory, "mitbih_pilot": pilot, "adc": adc, "jobs": jobs,
                "code_sha256": code, "protected_sha256": protected, "files_sha256": files,
                "preflight_sha256": file_sha256(preflight_path), "conditions": conditions(),
                "members": manifest["members"], "selected_manifest_sha256": files[SELECTED],
                "decision_policy": policy, "preparation_specs": {str(l): preparation_spec(l) for l in (5, 7, 10)},
                "preparation_sha256": {str(l): preparation_hash(l) for l in (5, 7, 10)},
                "parity": {"pairs": 4, "tensor": "exact", "class": "exact", "scores_atol": 1e-7,
                           "scores_rtol": 1e-6, "unexplained_discrepancy": "stop_before_any_short_length_forward"},
                "budget": {"planned_ensembles": len(jobs), "planned_members": 3 * len(jobs),
                           "ensemble_limit": len(jobs), "member_limit": 3 * len(jobs),
                           "user_ceiling_ensembles": 300, "user_ceiling_members": 900,
                           "automatic_retry": False, "warmup_trained_forwards": 0},
                "metrics": "frozen prose protocol + annotation-only paired cohort; missing/failures retained",
                "timing": "perf_counter same process; forward+softmax only, ledger/read/prepare separate; total_seconds includes per-job seal/read/prepare/operation until result publication, excludes final JSONL fsync; model loading separate; no clinical/transport delay",
                "test_reserved_opened": False, "training": False, "operational_app_modified": False}
    write_new(directory / "protocol.json", protocol)
    digest = file_sha256(directory / "protocol.json")
    write_new(directory / "freeze-receipt.json", {"utc": utc(), "protocol_sha256": digest,
              "trained_forwards_before_freeze": 0, "ensembles_before_freeze": 0,
              "budget": protocol["budget"], "preflight_sha256": protocol["preflight_sha256"]})
    return {"protocol_sha256": digest, "budget": protocol["budget"], "mitbih_counts": pilot["counts"]}


def verify_seal(root, directory):
    protocol = json.loads((directory / "protocol.json").read_text())
    receipt = json.loads((directory / "freeze-receipt.json").read_text())
    digest = file_sha256(directory / "protocol.json")
    require(receipt["protocol_sha256"] == digest, "e4c1_protocol_changed")
    require(file_sha256(directory / "preflight.json") == protocol["preflight_sha256"], "e4c1_preflight_changed")
    for section in ("code_sha256", "protected_sha256", "files_sha256"):
        require(all(file_sha256(root / p) == h for p, h in protocol[section].items()), "e4c1_seal_changed:" + section)
    require(conditions() == protocol["conditions"], "e4c1_conditions_changed")
    return protocol, digest


def raw_input(root, protocol, job):
    clean = predictor_input(job)
    if clean["source_kind"] == "mitbih":
        values = read_mitbih_support(root, protocol["inventory"], clean)
        ticks = list(range(clean["start_tick"], clean["end_tick"]))
        return {"values": values, "time_ticks": ticks, "source_indices": ticks.copy(), "left_context": None}
    require(clean["raw_sha256"] == protocol["adc"]["raw_sha256"] and
            all(clean[k] == protocol["adc"][k] for k in
                ("source_ref", "signal_epoch_id", "clock_id", "ticks_per_second", "grid_origin_tick", "source_sha256")),
            "e4c1_adc_identity_changed")
    require(file_sha256(root / protocol["adc"]["csv_path"]) == clean["raw_sha256"], "e4c1_adc_changed")
    with (root / protocol["adc"]["csv_path"]).open() as stream:
        rows = list(csv.DictReader(stream))
    selected = [row for row in rows if clean["start_tick"] <= int(row["time_ms"]) < clean["end_tick"]]
    before = [row for row in rows if int(row["time_ms"]) < clean["start_tick"]]
    require(int(rows[-1]["time_ms"]) >= clean["end_tick"], "e4c1_adc_not_closed")
    context = None
    if before:
        row = before[-1]
        context = {"value": float(row["value"]), "tick": int(row["time_ms"]), "index": int(row["sample_index"]),
                   "source_ref": clean["source_ref"], "signal_epoch_id": clean["signal_epoch_id"],
                   "clock_id": clean["clock_id"], "channel_ref": "A0"}
    return {"values": [float(row["value"]) for row in selected],
            "time_ticks": [int(row["time_ms"]) for row in selected],
            "source_indices": [int(row["sample_index"]) for row in selected], "left_context": context}


def original_envelope(job, raw):
    """A real RAW ten-second envelope for the unchanged historical/E4-B guard."""
    from .own_temporal_v3 import read_contract
    tps, origin, start, end = (job[k] for k in ("ticks_per_second", "grid_origin_tick", "start_tick", "end_tick"))
    stride = 10 if (start - origin) % (10 * tps) == 0 else 5
    ref = next(p["ref"] for p in read_contract()["policies"] if p["stride_seconds"] == stride)
    policy = {"window_policy_id": "e4c1_original_route_raw_support", "revision": "1.0.0",
              "temporal_policy_ref": ref, "clock_id": job["clock_id"], "signal_epoch_id": job["signal_epoch_id"],
              "ticks_per_second": tps, "duration_ticks": 10 * tps, "stride_ticks": stride * tps,
              "grid_origin_tick": origin, "first_decision_tick": origin + 10 * tps,
              "purpose": "development_duration_comparison", "quality_policy_ref": "e4c1_original_raw_quality",
              "context_before_ticks": 0, "context_after_ticks": 0, "warmup_ticks": 0}
    digest = object_sha256(policy)
    ref_policy = policy["window_policy_id"] + "/1.0.0/sha256:" + digest
    native = job["source_kind"] == "mitbih"
    return {"execution_id": "e4c1-offline-parity", "window_id": job["job_id"],
            "source_ref": job["source_ref"], "signal_epoch_id": job["signal_epoch_id"], "clock_id": job["clock_id"],
            "channel_ref": job["channel_name"], "start_tick": start, "end_tick": end, "decision_time": end,
            "window_policy_ref": ref_policy, "temporal_policy_ref": ref,
            "window_policy": {**policy, "sha256": digest, "ref": ref_policy},
            "identity": {"source_type": "annotated_reference" if native else "capture_replay",
                         "source_id": job["source_ref"], "record_id": job["record_id"] if native else None},
            "timebase": {"clock_id": job["clock_id"], "ticks_per_second": tps, "grid_origin_tick": origin,
                         "uniform_period_ticks": 1 if native else None,
                         "timestamp_origin": "uniform_source_reconstructed" if native else "source_observed"},
            "channel": {"channel_id": job["channel_name"], "name": job["channel_name"],
                        "unit": job["unit"], "lead": "MLII" if native else "unknown"},
            "availability": "ready", "technical_quality": {"status": "pass", "policy_ref": policy["quality_policy_ref"]},
            "continuity_events": [], "preparation_ref": None, "representation_ref": None,
            "samples": {k: raw[k] for k in ("values", "time_ticks", "source_indices")}, "X": raw["values"].copy(),
            "own_preparation_context": {"profile": "own_nafib_observed_context/1.0.0", "antecedent": raw["left_context"]}}


def prepare_job(job, raw):
    clean = predictor_input(job)
    if clean["route"] == "original":
        from .own_temporal_v3 import prepare_window
        return prepare_window(original_envelope(clean, raw))
    from .e4c1_preparation import prepare_mitbih, prepare_adc
    args = {"length_seconds": clean["length_seconds"], "window_end_tick": clean["end_tick"],
            "grid_origin_tick": clean["grid_origin_tick"], "source_id": clean["source_ref"],
            "signal_epoch_id": clean["signal_epoch_id"], "clock_id": clean["clock_id"],
            "data_complete_until_tick": clean["end_tick"]}
    if clean["source_kind"] == "mitbih":
        return prepare_mitbih(raw["values"], **args)
    return prepare_adc(raw["values"], raw["time_ticks"], raw["source_indices"],
                       left_context=raw["left_context"], **args)


class FrozenMembers:
    def __init__(self, root, protocol):
        import torch
        from .own_model import OwnRhythmNet
        from .e4c1_model import ExperimentalC1LengthNet
        self.torch, self.protocol = torch, protocol
        torch.set_num_threads(4)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        manifest = json.loads((root / SELECTED).read_text())
        self.models = {"original": [], "experimental": []}
        self.states = []
        for member in protocol["members"]:
            blob = (root / member["checkpoint_path"]).read_bytes()
            require(hashlib.sha256(blob).hexdigest() == member["checkpoint_sha256"], "e4c1_checkpoint_changed")
            checkpoint = torch.load(io.BytesIO(blob), map_location="cpu", weights_only=True)
            require(checkpoint.get("schema") == "own_nafib_checkpoint/1.0.0"
                    and all(checkpoint.get(k) == member[k] for k in ("configuration", "seed", "epoch"))
                    and checkpoint.get("preparation_sha256") == manifest["preparation"]["sha256"]
                    and all(checkpoint.get(k) == manifest["checkpoint_origin"][k]
                            for k in ("campaign_id", "config_sha256", "implementation")), "e4c1_checkpoint_metadata")
            state = checkpoint["state_dict"]
            require(all(isinstance(v, torch.Tensor) and torch.isfinite(v).all()
                        and (not v.is_floating_point() or v.dtype == torch.float32) for v in state.values()), "e4c1_checkpoint_state")
            for route, cls in (("original", lambda: OwnRhythmNet("C1")), ("experimental", ExperimentalC1LengthNet)):
                model = cls().to(device="cpu", dtype=torch.float32)
                model.load_state_dict(state, strict=True)
                model.eval().requires_grad_(False)
                self.models[route].append(model)
            self.states.append({key: value.clone() for key, value in state.items()})

    def predict(self, route, index, prepared):
        torch, model = self.torch, self.models[route][index]
        require(torch.get_num_threads() == 4 and torch.get_num_interop_threads() == 1
                and torch.are_deterministic_algorithms_enabled(), "e4c1_execution_conditions_changed")
        require(all(torch.equal(v, self.states[index][k]) for k, v in model.state_dict().items())
                and not model.training and all(not p.requires_grad for p in model.parameters()), "e4c1_model_state_changed")
        import numpy as np
        tensor = torch.from_numpy(np.array(prepared.tensor, dtype=np.float32, copy=True)[None, ...])
        before = tensor.clone()
        began = time.perf_counter()
        with torch.inference_mode():
            logits = model(tensor)
            scores = torch.softmax(logits, dim=1)
        elapsed = time.perf_counter() - began
        require(torch.equal(before, tensor) and all(torch.equal(v, self.states[index][k])
                    for k, v in model.state_dict().items()), "e4c1_state_or_input_mutated")
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 < self.protocol["conditions"]["rss_limit_bytes"], "e4c1_rss_limit")
        member = self.protocol["members"][index]
        return {**member, "logits": logits[0].tolist(), "scores": scores[0].tolist(),
                "forward_seconds": elapsed, "forward_timing_definition": "model plus softmax; no ledger/preparation/read",
                "state_and_batchnorm_unchanged": True}


class ParityError(ValueError):
    def __init__(self, report):
        self.parity_report = report
        super().__init__("e4c1_parity_failed")


def parity_pair(original, experimental, protocol):
    import numpy as np
    if original["status"] != "COMPLETED" or experimental["status"] != "COMPLETED":
        raise ParityError({"instant_id": original["instant_id"], "passed": False,
                           "original_status": original["status"], "experimental_status": experimental["status"]})
    a, b = [m["scores"] for m in original["members"]], [m["scores"] for m in experimental["members"]]
    report = {"instant_id": original["instant_id"], "tensor_exact": original["tensor_sha256"] == experimental["tensor_sha256"],
              "class_exact": original["predicted_class"] == experimental["predicted_class"],
              "scores_exact": a == b, "logits_exact": [m["logits"] for m in original["members"]] == [m["logits"] for m in experimental["members"]],
              "max_member_score_abs_difference": float(np.max(np.abs(np.asarray(a) - b))),
              "scores_within_frozen_tolerance": bool(np.allclose(a, b, atol=protocol["parity"]["scores_atol"], rtol=protocol["parity"]["scores_rtol"]))}
    report["passed"] = report["tensor_exact"] and report["class_exact"] and report["scores_within_frozen_tolerance"]
    if not report["passed"]:
        raise ParityError(report)
    return report


def validate_cached_rows(results, jobs, ledger, protocol_sha256):
    """An editable JSONL is not a cache authority: compare it to durable rows."""
    allowed = {job["job_id"]: job for job in jobs}
    require(len(results) == len({row["job_id"] for row in results}), "e4c1_duplicate_result")
    output = {}
    for row in results:
        require(row["job_id"] in allowed and row.get("protocol_sha256") == protocol_sha256,
                "e4c1_result_outside_frozen_manifest")
        stored = ledger.connection.execute("SELECT status,result_json FROM operations WHERE id=?",
                                            (row.get("operation_id"),)).fetchone()
        require(stored is not None and stored[0] in ("COMPLETED", "FAILED"), "e4c1_result_not_durable")
        durable = json.loads(stored[1])
        require(all(row.get(key) == value for key, value in durable.items())
                and all(row.get(key) == value for key, value in allowed[row["job_id"]].items()),
                "e4c1_cached_result_changed")
        output[row["job_id"]] = row
    return output


def preparation_failure(ledger, job, runtime, error):
    """Retain an unclassifiable support and its attempted budget, zero members."""
    reason = type(error).__name__ + ":" + str(error)
    identity = {"protocol_sha256": ledger.protocol_sha256, "support": predictor_input(job),
                "tensor_sha256": None, "preparation_failure": reason, "runtime": runtime}
    reservation = ledger.reserve(identity)
    require(not reservation["reused"], "e4c1_failure_cache_not_automatic")
    result = {**job, "status": "UNAVAILABLE", "operation_id": reservation["operation_id"],
              "reason": reason, "reused": False, "tensor_sha256": None,
              "members": [], "member_scores": None, "ensemble_score": None, "predicted_class": None,
              "inference_seconds": None, "operation_wall_seconds": 0.0,
              "protocol_sha256": ledger.protocol_sha256, "preparation_identity": runtime["preparation_sha256"]}
    ledger.finish(reservation["operation_id"], result, failed=True)
    return result


def run(root, directory):
    root = Path(root).resolve()
    directory = experiment_directory(root, directory)
    protocol, digest = verify_seal(root, directory)
    ledger = PilotLedger(directory / "ledger.sqlite3", digest,
                         ensemble_limit=protocol["budget"]["ensemble_limit"], member_limit=protocol["budget"]["member_limit"])
    path = directory / "results.jsonl"
    parity_reports = []
    code_hash = object_sha256(protocol["code_sha256"])
    started = time.perf_counter()
    job = None
    try:
        results = validate_cached_rows([json.loads(line) for line in path.read_text().splitlines()],
                                      protocol["jobs"], ledger, digest) if path.exists() else {}
        if (directory / "execution-summary.json").exists():
            require(set(results) == {j["job_id"] for j in protocol["jobs"]}, "e4c1_completed_run_missing_results")
            saved = json.loads((directory / "execution-summary.json").read_text())
            require(saved["protocol_sha256"] == digest and saved["ledger"] == ledger.summary(), "e4c1_summary_ledger_changed")
            return {**saved, "reused_closed_execution": True}
        load_started = time.perf_counter()
        models = FrozenMembers(root, protocol)  # Strict loading only, no forward.
        model_loading_seconds = time.perf_counter() - load_started
        for job in protocol["jobs"]:
            if job["job_kind"] != "parity":
                require(len(parity_reports) == 4, "e4c1_real_parity_gate_not_complete")
            if job["job_id"] not in results:
                job_started = time.perf_counter()
                verify_seal(root, directory)
                began = time.perf_counter()
                raw = raw_input(root, protocol, job)
                read_seconds = time.perf_counter() - began
                runtime = {"code_sha256": code_hash, "checkpoints": protocol["members"],
                           "decision_policy_sha256": protocol["decision_policy"]["sha256"],
                           "tau_hex": protocol["decision_policy"]["tau_hex"],
                           "preparation_sha256": (protocol["decision_policy"]["preparation_sha256"] if job["route"] == "original"
                                                   else protocol["preparation_sha256"][str(job["length_seconds"])]),
                           "hardware": protocol["conditions"], "dtype": "float32", "threads": 4}
                from .own_preparation import PreparationError
                began = time.perf_counter()
                try:
                    prepared = prepare_job(job, raw)
                except PreparationError as error:
                    preparation_seconds = time.perf_counter() - began
                    result = preparation_failure(ledger, job, runtime, error)
                else:
                    preparation_seconds = time.perf_counter() - began
                    require(prepared.metadata["preparation_sha256"] == runtime["preparation_sha256"], "e4c1_preparation_identity_changed")
                    result = execute_prepared(ledger, job, prepared, runtime,
                        lambda index, tensor: models.predict(job["route"], index, tensor), tau=protocol["decision_policy"]["tau"])
                if result["status"] == "COMPLETED":
                    from .own_worker_v3 import decide_members
                    decision = decide_members(result["members"], protocol["decision_policy"])
                    require(decision["predicted_class"] == result["predicted_class"]
                            and decision["ensemble_score"] == result["ensemble_score"], "e4c1_decision_parity")
                    result["decision_certificate"] = decision["decision_certificate"]
                result.update(read_seconds=read_seconds, preparation_seconds=preparation_seconds,
                              total_seconds=time.perf_counter() - job_started,
                              measured_rss_peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                              preparation_identity=runtime["preparation_sha256"], trained_context_seconds=10,
                              transfer_outside_training_length=job["length_seconds"] != 10)
                with path.open("a") as stream:
                    stream.write(json.dumps(result, allow_nan=False) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                results[job["job_id"]] = result
                print(json.dumps({"job_id": job["job_id"], "status": result["status"], **ledger.summary()}), flush=True)
            if job["job_kind"] == "parity" and job["route"] == "experimental":
                original = results[job["job_id"].rsplit(":", 1)[0] + ":original"]
                parity_reports.append(parity_pair(original, results[job["job_id"]], protocol))
        summary = {"schema": "e4c1_execution/1.0.0", "utc": utc(), "protocol_sha256": digest,
                   "parity": parity_reports, "ledger": ledger.summary(), "results": len(results),
                   "wall_seconds": time.perf_counter() - started,
                   "model_loading_seconds": model_loading_seconds,
                   "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                   "trained_warmup_forwards": 0, "model_state_and_bn_unchanged": True,
                   "reserved_test_access": False}
        write_new(directory / "execution-summary.json", summary)
        verify_seal(root, directory)
        return summary
    except BaseException as error:
        write_new(directory / f"execution-incident-{time.time_ns()}.json",
                  {"utc": utc(), "protocol_sha256": digest, "job_id": job.get("job_id") if job else None,
                   "reason": type(error).__name__ + ":" + str(error), "ledger": ledger.summary(),
                   "parity_report": getattr(error, "parity_report", None),
                   "completed_parity_reports": parity_reports, "automatic_retry": False})
        raise
    finally:
        ledger.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps((freeze if args.action == "freeze" else run)(args.root, args.directory), indent=2), flush=True)


if __name__ == "__main__":
    main()
