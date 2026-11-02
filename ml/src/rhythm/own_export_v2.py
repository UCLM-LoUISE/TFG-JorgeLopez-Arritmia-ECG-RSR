"""Seal the threshold-only v2 deployment from completed development evidence.

No weight file, signal array, model or heavy numerical library is loaded. The
checkpoint hash is carried from the verified full CPU baseline and preserved v1
metadata; the serving worker independently hashes its bytes before loading it.
Policy is written first, selected.json last. Neither artifact can be replaced.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import uuid

from .own_budget_v2 import DurableBudget
from .own_decision_v2 import (logit_margin, meets_goals, operational_metrics,
                             select_threshold, serialize_policy, threshold_candidates,
                             validate_policy)
from .own_worker import read_file, strict_json
from .own_worker_v2 import (BUDGET_DIRECTORY, CAMPAIGN, MODEL_DIRECTORY, MODEL_ID,
                           PREREGISTRATION, PROTOCOL, REQUIRED_IMPLEMENTATION,
                           SCIENTIFIC_FILES, SELECTED, SERVICE_REVISION, STOP,
                           V1_CHECKPOINT, V1_PROTOCOL, VERSION)


EVIDENCE = "private/modelo-propio-v2-20261030"
ANALYSIS = EVIDENCE + "/decision-analysis"
V1_REPORTS = "ml/reports/rhythm_v1/own_nafib_20261030_v1"
V1_SELECTED = "ml/models/rhythm_v1/own_nafib_20261030_v1/selected.json"


def _require(condition, code):
    if not condition:
        raise ValueError(code)


def _bytes(root, relative, maximum=32 * 1024 * 1024):
    # This exporter has no reason to open arrays or trained weight bytes.
    _require(Path(relative).suffix in {".json", ".py", ".md"}, "export_metadata_only")
    return read_file(root, relative, maximum)


def _sha(root, relative):
    return hashlib.sha256(_bytes(root, relative)).hexdigest()


def _read(root, relative):
    return strict_json(_bytes(root, relative))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _stop(root):
    for relative in (STOP, BUDGET_DIRECTORY + "/STOP"):
        path = root / relative
        if path.exists() or path.is_symlink():
            raise PermissionError("own_v2_export_stopped")


def validate_baseline_proof(report, expected_rows, state, seed, checkpoint_hash):
    """All 1,154 rows and durable reservations, not a one-window smoke test."""
    rows = report.get("rows")
    _require(report.get("schema") == "own_nafib_v2_baseline_cpu/1.0.0"
             and report.get("seed") == seed and report.get("checkpoint_sha256") == checkpoint_hash
             and report.get("actual_forwards") == 1154 and report.get("all_tensors_equal_training") is True
             and report.get("allclose_failures") == [] and report.get("class_disagreements") == []
             and report.get("device") == "cpu" and report.get("precision") == "float32"
             and report.get("batch") == 1 and report.get("threads") == 4
             and report.get("new_fits") == 0 and report.get("test_executed") is False
             and isinstance(rows, list) and len(rows) == len(expected_rows) == 1154,
             "export_incomplete_baseline")
    if seed == 42:
        _require(report.get("exact_original_worker") is True, "export_original_worker_missing")
    _require(len({row["window_id"] for row in expected_rows}) == 1154, "export_duplicate_window")
    for index, (row, expected) in enumerate(zip(rows, expected_rows)):
        for key, source in (("window_id", "window_id"), ("record_id", "record_id"),
                            ("group_id", "group_id"), ("start_tick", "start_sample"),
                            ("end_tick", "end_sample"), ("target_class", "target_class")):
            _require(row.get(key) == expected[source], "export_baseline_population_changed")
        _require(row.get("availability") == "available"
                 and row.get("predicted_class") == int(logit_margin(row.get("logits")) > 0),
                 "export_baseline_decision_changed")
        scores = row.get("scores")
        _require(isinstance(scores, list) and len(scores) == 2
                 and all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in scores)
                 and abs(sum(scores) - 1) <= 2e-6, "export_baseline_scores_invalid")
        reservation = state["reservations"].get(f"baseline_cpu/seed{seed}/{index}", {})
        _require(reservation.get("status") == "COMPLETED" and reservation.get("stage") == "baseline_cpu"
                 and reservation.get("metadata") == {"seed": seed, "window_id": row["window_id"],
                                                       "checkpoint_sha256": checkpoint_hash}
                 and reservation.get("details", {}).get("tensor_sha256") == row.get("tensor_sha256")
                 and isinstance(row.get("tensor_sha256"), str) and len(row["tensor_sha256"]) == 64,
                 "export_baseline_budget_proof_missing")
    metrics = operational_metrics([row["target_class"] for row in rows],
                                  [row["predicted_class"] for row in rows])
    _require(report.get("metrics") == metrics and report.get("gpu_metrics") == metrics
             and metrics["n_total"] == 1019 and metrics["afib_total"] == 135
             and metrics["coverage"] == 1, "export_baseline_metrics_changed")


def validate_selection(summary, analysis, sweep, baseline, config, prereg_hash, baseline_hash):
    """Validate saved selection without running another threshold search."""
    _require(summary.get("schema") == "own_nafib_decision_selection/2.0.0"
             and summary.get("representative_seed") == analysis.get("representative_seed") == 42
             and summary.get("goals_met") is True and analysis.get("goals_met") is True
             and summary.get("selected_policy") is not None
             and summary.get("preregistration_sha256") == prereg_hash
             and summary.get("baseline_sha256") == baseline_hash
             and summary.get("new_fits") == analysis.get("new_fits") == 0
             and summary.get("forwards") == analysis.get("forwards") == 0
             and summary.get("test_executed") is analysis.get("test_executed") is False,
             "export_no_feasible_threshold_only_selection")
    _require(analysis.get("sweep") == sweep, "export_sweep_artifacts_differ")
    selected = select_threshold(sweep["rows"])
    _require(selected is not None and selected == sweep.get("selected")
             and selected["delta"] == summary.get("selected_delta") == analysis.get("selected_delta"),
             "export_not_global_seed42_selection")
    margins = [logit_margin(row["logits"]) for row in baseline["rows"]]
    _require([row["delta"] for row in sweep["rows"]] == threshold_candidates(margins),
             "export_incomplete_saved_threshold_partitions")
    policy = validate_policy(summary["selected_policy"],
        expected_checkpoint_sha256=baseline["checkpoint_sha256"],
        expected_preparation_sha256=config["preparation"]["sha256"],
        expected_service_revision=SERVICE_REVISION)
    _require(policy["delta"] == selected["delta"], "export_policy_delta_changed")
    population = policy["population"]
    ids_hash = hashlib.sha256(json.dumps([row["window_id"] for row in baseline["rows"]],
                                       separators=(",", ":")).encode()).hexdigest()
    _require(population == {"partition": "validation", "windows": 1154, "afib": 135,
                            "ordered_window_ids_sha256": ids_hash, "baseline_cpu_sha256": baseline_hash,
                            "selection_seed": 42, "independent_evaluation": False},
             "export_policy_population_changed")
    metrics = operational_metrics([row["target_class"] for row in baseline["rows"]],
                                  [int(margin > policy["delta"]) for margin in margins])
    _require(meets_goals(metrics) and metrics == selected["metrics"] == summary.get("representative_metrics")
             == analysis["by_seed"]["42"]["selected_policy"]["metrics"], "export_selected_goals_not_reproduced")
    return policy


def _prepare(root, state, prereg, prereg_hash, config):
    for relative, digest in prereg["implementation"].items():
        _require(_sha(root, relative) == digest, "export_preregistered_implementation_changed")
    _require(_sha(root, EVIDENCE + "/frozen-v1-manifest.json") == prereg["frozen_v1_manifest_sha256"],
             "export_frozen_v1_manifest_changed")
    frozen = _read(root, EVIDENCE + "/frozen-v1-manifest.json")
    _require(frozen["commit"] == config["base_commit"] == prereg["base_commit"], "export_v1_base_changed")
    old = _read(root, V1_SELECTED)
    old_prereg = _read(root, V1_REPORTS + "/preregistration.json")
    _require(_sha(root, V1_SELECTED) == frozen["files"][V1_SELECTED]
             and old["schema"] == "own_nafib_selected/1.0.0" and old["campaign_id"] == "own-nafib-20261030-v1"
             and old["configuration"] == "C1" and old["seed"] == 42 and old["checkpoint_path"] == V1_CHECKPOINT
             and old["checkpoint_sha256"] == config["baseline"]["checkpoint_sha256"]
             == frozen["files"][V1_CHECKPOINT]
             and old["checkpoint_epoch"] == config["baseline"]["checkpoint_epoch"]
             and old["protocol_path"] == V1_PROTOCOL
             and old["protocol_sha256"] == old_prereg["config_sha256"] == _sha(root, V1_PROTOCOL)
             and old["preregistration_sha256"] == _sha(root, V1_REPORTS + "/preregistration.json")
             and old["preparation"] == {"version": config["preparation"]["name"],
                                       "sha256": config["preparation"]["sha256"]}, "export_v1_origin_changed")
    scientific = {path: old_prereg["implementation"][path] for path in SCIENTIFIC_FILES}
    for path, digest in scientific.items():
        _require(digest == old["implementation"][path] == frozen["files"][path] == _sha(root, path),
                 "export_frozen_scientific_implementation_changed")
    seal = _read(root, EVIDENCE + "/analysis-script-sha.json")
    _require(seal["path"] == "ml/src/rhythm/own_analysis_v2.py"
             and seal["sha256"] == _sha(root, seal["path"])
             and seal["preregistration_sha256"] == prereg_hash, "export_analysis_script_changed")
    summary = _read(root, ANALYSIS + "/summary.json")
    analysis = _read(root, ANALYSIS + "/analysis.json")
    sweep = _read(root, ANALYSIS + "/threshold-sweep.json")
    _require(analysis["provenance"]["preregistration_sha256"] == prereg_hash
             and analysis["provenance"]["analysis_script_sha256"] == seal["sha256"],
             "export_analysis_provenance_changed")
    reports = {}
    for seed in (42, 43, 44):
        baseline_path = EVIDENCE + f"/baseline-cpu-seed{seed}.json"
        prediction_path = V1_REPORTS + f"/C1_seed{seed}/predictions.json"
        gpu = _read(root, prediction_path)
        _require(_sha(root, prediction_path) == prereg["inputs"][prediction_path]
                 and hashlib.sha256(_canonical(gpu["rows"]).encode()).hexdigest()
                 == prereg["population"]["validation"]["rows_sha256"], "export_original_population_changed")
        reports[seed] = _read(root, baseline_path)
        digest = _sha(root, baseline_path)
        _require(analysis["provenance"]["baseline_inputs"][str(seed)]
                 == {"path": baseline_path, "sha256": digest}
                 and reports[seed]["gpu_predictions_sha256"] == prereg["inputs"][prediction_path],
                 "export_baseline_artifact_changed")
        result = _read(root, V1_REPORTS + f"/C1_seed{seed}/result.json")
        _require(result["status"] == "COMPLETED" and result["configuration"] == "C1"
                 and result["seed"] == seed and result["test_executed"] is False
                 and result["checkpoint_sha256"] == frozen["files"][V1_CHECKPOINT.replace("seed42", f"seed{seed}")],
                 "export_original_checkpoint_metadata_changed")
        validate_baseline_proof(reports[seed], gpu["rows"], state, seed, result["checkpoint_sha256"])
    _require(state["consumed_by_stage"]["baseline_cpu"] == 3462
             and not any(item["status"] == "RUNNING" for item in state["reservations"].values()),
             "export_baseline_incomplete_or_campaign_active")
    policy = validate_selection(summary, analysis, sweep, reports[42], config, prereg_hash,
                                _sha(root, EVIDENCE + "/baseline-cpu-seed42.json"))
    policy_bytes = serialize_policy(policy)
    _require(_bytes(root, ANALYSIS + "/decision-policy.json") == policy_bytes, "export_selected_policy_file_changed")
    manifest = dict(old)
    manifest.update(schema="own_nafib_selected/2.0.0", campaign_id=CAMPAIGN,
        model_id=MODEL_ID, model_version=VERSION, service_revision=SERVICE_REVISION,
        protocol_path=PROTOCOL, protocol_sha256=_sha(root, PROTOCOL),
        preregistration_path=PREREGISTRATION, preregistration_sha256=prereg_hash,
        authorization_sha256=prereg["authorization_sha256"], selection_sha256=_sha(root, ANALYSIS + "/summary.json"),
        implementation={path: _sha(root, path) for path in sorted(REQUIRED_IMPLEMENTATION)},
        checkpoint_origin={"campaign_id": old["campaign_id"], "configuration": "C1", "seed": 42,
                           "epoch": old["checkpoint_epoch"], "config_sha256": old["protocol_sha256"],
                           "implementation": scientific},
        decision_policy={"path": MODEL_DIRECTORY + "/decision-policy.json", "id": policy["policy_id"],
                         "sha256": policy["sha256"], "artifact_sha256": hashlib.sha256(policy_bytes).hexdigest()},
        authorized=True, experimental=True, clinical_validated=False, test_executed=False,
        device_efficacy="NOT_EVALUABLE", scientific_freeze="FREEZE_BLOCKED",
        academic_D02="PENDING_ACADEMIC_SCOPE_RESOLUTION", source_profiles=["mitbih_mlii", "device_adc"],
        export_kind="frozen_v1_weights_new_global_decision_policy",
        source_v1_manifest_sha256=_sha(root, V1_SELECTED),
        development_evidence={"analysis_sha256": _sha(root, ANALYSIS + "/analysis.json"),
                              "baseline_cpu_seed42_sha256": _sha(root, EVIDENCE + "/baseline-cpu-seed42.json"),
                              "budget_state_sha256": _sha(root, BUDGET_DIRECTORY + "/state.json"),
                              "independent_evaluation": False, "new_fits": 0})
    return manifest, policy_bytes


def _exclusive(path, payload):
    temporary = path.parent / (".export-" + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
        temporary.unlink()
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()


def export(root):
    original = Path(root).absolute()
    _require(original == original.resolve(), "export_root_alias_forbidden")
    root = original
    _stop(root)
    prereg, config = _read(root, PREREGISTRATION), _read(root, PROTOCOL)
    prereg_hash = _sha(root, PREREGISTRATION)
    _require(prereg["campaign_id"] == config["campaign_id"] == CAMPAIGN
             and config["model_id"] == MODEL_ID and config["model_version"] == VERSION
             and config["service_revision"] == SERVICE_REVISION
             and prereg["budget"] == config["budget"] and prereg["procedure"] == config["decision_search"]
             and config["data"]["test_access"] is False
             and config["data"]["partitions"] == ["train", "validation"], "export_protocol_identity")
    budget = DurableBudget(root / BUDGET_DIRECTORY,
        {"campaign_id": CAMPAIGN, "preregistration_sha256": prereg_hash, "purpose": "evaluation"},
        config["budget"]["evaluation_stages"], config["budget"]["max_evaluation_forwards"])
    # The same lock as reserve/finish excludes new forwards during export.
    with budget._locked() as fd:
        state = budget._read(fd)
        manifest, policy_bytes = _prepare(root, state, prereg, prereg_hash, config)
        directory = root / MODEL_DIRECTORY
        cursor = root
        for part in Path(MODEL_DIRECTORY).parts:
            cursor /= part
            _require(not cursor.is_symlink(), "export_directory_symlink")
            cursor.mkdir(exist_ok=True, mode=0o700)
        for name in ("selected.json", "decision-policy.json"):
            _require(not (directory / name).exists() and not (directory / name).is_symlink(),
                     "export_artifact_already_exists")
        _stop(root)
        _exclusive(directory / "decision-policy.json", policy_bytes)
        _stop(root)
        _exclusive(directory / "selected.json", (_canonical(manifest) + "\n").encode())
        _stop(root)
    return {"path": SELECTED, "sha256": _sha(root, SELECTED),
            "decision_policy_sha256": manifest["decision_policy"]["sha256"],
            "checkpoint_sha256": manifest["checkpoint_sha256"], "new_fits": 0, "forwards": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    print(json.dumps(export(parser.parse_args().root), allow_nan=False))
