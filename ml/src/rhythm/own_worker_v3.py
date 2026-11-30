"""Resident local academic v3: three immutable C1 members, one exact decision.

No fitting, data loading, historical-ledger mutation or partial ensemble. Each
member attempt is durably reserved immediately before invocation. Model loading
does not start a session or classify a window.
"""
import io
import json
import math
from pathlib import Path
import sys
import time
import uuid

from .own_worker import BINDING, read_file, sha, strict_json, validate_window as validate_source_window
from .own_preparation_v2 import validate_window_policy, prepare_window
from .own_ensemble_v3 import combine_scores
from .own_sessions_v3 import Sessions, SessionError, canonical, safe_id, DIRECTORY as SESSION_DIRECTORY

CAMPAIGN = "own-nafib-v3-local-20261030"
MODEL_ID = "own-nafib-c1-mean3-v3"
VERSION = "20261030-v3-local"
SERVICE_REVISION = "own-nafib-service/3.0.0"
MODEL_DIRECTORY = "ml/models/rhythm_v1/own_nafib_20261030_v3_local"
SELECTED = MODEL_DIRECTORY + "/selected.json"
POLICY = MODEL_DIRECTORY + "/decision-policy.json"
STOP = MODEL_DIRECTORY + "/STOP"
SCIENTIFIC_PROTOCOL = "ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json"
ANALYSIS = "private/modelo-propio-fp-v3-20261030/ensemble-analysis"
PREREGISTRATION = "private/modelo-propio-fp-v3-20261030/preregistration.json"
V1_PROTOCOL = "ml/configs/rhythm_v1/own_nafib_20261030_v1.json"
V1_PREREGISTRATION = "ml/reports/rhythm_v1/own_nafib_20261030_v1/preregistration.json"
SEEDS = (42, 43, 44)
EPOCHS = (6, 5, 13)
TAU = 0.21533401574318606
FORMULA = "math.fsum([float(s42), float(s43), float(s44)]) / 3.0"
MEMBER_KEYS = ("configuration", "seed", "epoch", "checkpoint_path", "checkpoint_sha256")
SCIENTIFIC_FILES = ("ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py")
REQUIRED_IMPLEMENTATION = frozenset((*SCIENTIFIC_FILES, "ml/src/rhythm/own_preparation_v2.py",
    "ml/src/rhythm/own_worker.py", "ml/src/rhythm/own_ensemble_v3.py", "ml/src/rhythm/own_decision_v2.py",
    "ml/src/rhythm/own_worker_v3.py", "ml/src/rhythm/own_sessions_v3.py", "ml/src/rhythm/own_export_v3.py"))


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(value):
    return sha(canonical(value).encode("ascii"))


def check_stop(root):
    for relative in (STOP, SESSION_DIRECTORY + "/STOP"):
        path = Path(root) / relative
        if path.exists() or path.is_symlink():
            raise PermissionError("own_v3_runtime_stopped")


def ensemble_digest(manifest):
    return digest({key: manifest[key] for key in
                   ("model_id", "model_version", "service_revision", "members", "preparation")})


def make_policy(ensemble_sha256, preparation_sha256):
    policy = {"schema": "own_nafib_runtime_policy/3.0.0",
        "policy_id": "own-nafib-c1-mean3-v3/local-academic/20261030", "service_revision": SERVICE_REVISION,
        "ensemble_sha256": ensemble_sha256, "preparation_sha256": preparation_sha256,
        "class_order": ["N", "AFIB"], "member_seeds": list(SEEDS), "formula": FORMULA,
        "tau": TAU, "tau_hex": TAU.hex(), "comparison": ">", "tie": "N"}
    return {**policy, "sha256": digest(policy)}


def validate_policy(policy, ensemble_sha256, preparation_sha256):
    require(policy == make_policy(ensemble_sha256, preparation_sha256), "own_v3_policy_invalid")
    return policy


def decide_members(members, policy):
    """The only runtime decision; inputs are actual CPU member outputs."""
    validate_policy(policy, policy.get("ensemble_sha256"), policy.get("preparation_sha256"))
    require(isinstance(members, list) and len(members) == 3, "own_v3_missing_member")
    for member, seed in zip(members, SEEDS):
        require(member.get("seed") == seed and type(member["seed"]) is int, "own_v3_member_order")
        logits, scores = member.get("logits"), member.get("scores")
        require(isinstance(logits, list) and len(logits) == 2 and all(type(x) in (int, float)
                and math.isfinite(x) for x in logits), "own_v3_nonfinite_logits")
        require(isinstance(scores, list) and len(scores) == 2 and all(type(x) in (int, float)
                and math.isfinite(x) and 0 <= x <= 1 for x in scores)
                and abs(math.fsum(scores) - 1) <= 2e-6, "own_v3_invalid_scores")
    score = combine_scores([member["scores"][1] for member in members])
    require(score is not None, "own_v3_missing_member")
    return decide_score(score, policy)


def decide_score(score, policy):
    """Apply the single strict comparison, including its exact tie rule."""
    validate_policy(policy, policy.get("ensemble_sha256"), policy.get("preparation_sha256"))
    require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1,
            "own_v3_invalid_ensemble_score")
    predicted = "AFIB" if score > policy["tau"] else "N"
    return {"ensemble_score": score, "scores": [1.0 - score, score], "predicted_class": predicted,
        "scores_kind": "complement_and_mean_of_member_AFIB_softmax",
        "decision_certificate": {"rule": "math_fsum_cpu_afib_scores_mean3_strict_gt",
            "member_seeds": list(SEEDS), "score": score, "tau": policy["tau"], "tie": "N",
            "predicted_class": predicted}}


def scientific_metadata(root):
    """Validate the preserved adverse result; read metadata, never predictions/weights."""
    root = Path(root).resolve()
    config_bytes = read_file(root, SCIENTIFIC_PROTOCOL)
    config = strict_json(config_bytes)
    require(config.get("schema") == "own_nafib_mean3_campaign/3.0.0"
        and config.get("campaign_id") == "own-nafib-c1-mean3-fp-v3"
        and config.get("formula") == FORMULA and config.get("class_order") == ["N", "AFIB"]
        and config.get("population", {}).get("test_access") is False,
        "own_v3_scientific_protocol")
    failed = root / ANALYSIS / "FAILED.json"
    require(not failed.exists() and not failed.is_symlink(), "own_v3_analysis_failed")
    completed = strict_json(read_file(root, ANALYSIS + "/COMPLETED.json"))
    artifacts_bytes = read_file(root, ANALYSIS + "/artifacts.json")
    artifacts = strict_json(artifacts_bytes)
    summary_bytes = read_file(root, ANALYSIS + "/summary.json")
    summary = strict_json(summary_bytes)
    prereg_hash = sha(read_file(root, PREREGISTRATION))
    require(completed.get("status") == "COMPLETED"
        and completed.get("artifacts_sha256") == sha(artifacts_bytes)
        and completed.get("preregistration_sha256") == prereg_hash
        and summary.get("preregistration_sha256") == prereg_hash
        and artifacts.get("preregistration_sha256") == prereg_hash
        and artifacts.get("artifacts", {}).get("summary.json") == sha(summary_bytes)
        and artifacts.get("inputs", {}).get("config") == {"path": SCIENTIFIC_PROTOCOL, "sha256": sha(config_bytes)},
        "own_v3_analysis_integrity")
    require(summary.get("status") == "FP_TARGET_NOT_MET" and summary.get("selected_policy") is None
        and summary.get("test_executed") is False and summary.get("report_tau") == TAU
        and summary.get("selected_cut", {}).get("tau_hex") == TAU.hex()
        and all(summary["selected_cut"]["metrics"].get(k) == v for k, v in
                {"tn": 991, "fp": 28, "fn": 11, "tp": 124, "total": 1154}.items()),
        "own_v3_scientific_result_changed")
    members = config.get("members")
    require(isinstance(members, list) and len(members) == 3, "own_v3_members_missing")
    result_members = []
    for member, seed, epoch in zip(members, SEEDS, EPOCHS):
        require(member.get("configuration") == "C1" and member.get("seed") == seed
            and member.get("epoch") == epoch and member.get("checkpoint_path") ==
            f"ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed{seed}/checkpoint.pt", "own_v3_member_origin")
        metadata_bytes = read_file(root, member["selection_metadata"])
        metadata = strict_json(metadata_bytes)
        require(sha(metadata_bytes) == member["selection_metadata_sha256"]
            and metadata.get("seed") == seed and metadata.get("configuration") == "C1"
            and metadata.get("checkpoint_epoch") == epoch
            and metadata.get("checkpoint_sha256") == member["checkpoint_sha256"], "own_v3_member_metadata")
        result_members.append({key: member[key] for key in MEMBER_KEYS})
    old = strict_json(read_file(root, V1_PREREGISTRATION))
    origin = {"campaign_id": "own-nafib-20261030-v1", "config_sha256": sha(read_file(root, V1_PROTOCOL)),
              "implementation": {key: old["implementation"][key] for key in SCIENTIFIC_FILES}}
    require(old.get("campaign_id") == origin["campaign_id"] and old.get("config_sha256") == origin["config_sha256"],
            "own_v3_original_preregistration")
    return config, result_members, origin, {"candidate_id": config["campaign_id"],
        "protocol_path": SCIENTIFIC_PROTOCOL, "protocol_sha256": sha(config_bytes),
        "analysis_path": ANALYSIS + "/summary.json", "analysis_sha256": sha(summary_bytes),
        "preregistration_path": PREREGISTRATION, "preregistration_sha256": prereg_hash,
        "status": "FP_TARGET_NOT_MET", "selected_policy": None}


def validate_manifest(root, filename, expected_hash, *, weights=True):
    root = Path(root).resolve(); check_stop(root)
    require(filename == SELECTED, "own_v3_manifest_path")
    raw = read_file(root, filename, 131072)
    require(sha(raw) == expected_hash, "own_v3_manifest_changed")
    m = strict_json(raw)
    require(isinstance(m, dict) and m.get("schema") == "own_nafib_selected/3.0.0"
        and m.get("campaign_id") == CAMPAIGN and m.get("model_id") == MODEL_ID
        and m.get("model_version") == VERSION and m.get("service_revision") == SERVICE_REVISION
        and m.get("authorized") is True and m.get("experimental") is True
        and m.get("clinical_validated") is False and m.get("test_executed") is False
        and m.get("device_efficacy") == "NOT_EVALUABLE" and m.get("scientific_freeze") == "FREEZE_BLOCKED"
        and m.get("academic_D02") == "PENDING_ACADEMIC_SCOPE_RESOLUTION"
        and m.get("source_profiles") == ["mitbih_mlii", "device_adc"], "own_v3_manifest_identity")
    config, members, origin, scientific = scientific_metadata(root)
    require(m.get("members") == members and m.get("preparation") == config["preparation"]
        and m.get("checkpoint_origin") == origin and m.get("scientific_origin") == scientific,
        "own_v3_provenance_changed")
    require(m.get("ensemble_sha256") == ensemble_digest(m), "own_v3_ensemble_changed")
    implementation = m.get("implementation")
    require(isinstance(implementation, dict) and REQUIRED_IMPLEMENTATION.issubset(implementation),
            "own_v3_implementation_missing")
    for relative, expected in implementation.items():
        require(relative.startswith("ml/src/rhythm/") and relative.endswith(".py")
                and sha(read_file(root, relative)) == expected, "own_v3_implementation_changed")
    require(all(implementation[key] == origin["implementation"][key] for key in SCIENTIFIC_FILES),
            "own_v3_scientific_implementation_changed")
    meta = m.get("decision_policy")
    require(isinstance(meta, dict) and set(meta) == {"path", "id", "sha256", "artifact_sha256"}
            and meta["path"] == POLICY, "own_v3_policy_path")
    policy_bytes = read_file(root, POLICY, 16384)
    require(sha(policy_bytes) == meta["artifact_sha256"], "own_v3_policy_artifact_changed")
    policy = validate_policy(strict_json(policy_bytes), m["ensemble_sha256"], m["preparation"]["sha256"])
    require(meta["id"] == policy["policy_id"] and meta["sha256"] == policy["sha256"], "own_v3_policy_identity")
    blobs = []
    if weights:
        for member in members:
            blob = read_file(root, member["checkpoint_path"], 32 * 1024 * 1024)
            require(sha(blob) == member["checkpoint_sha256"], "own_v3_checkpoint_changed")
            blobs.append(blob)
    check_stop(root)
    return m, policy, blobs


def validate_window(window):
    validate_source_window(window)
    validate_window_policy(window)


class OwnResidentV3:
    def __init__(self, root, manifest_path=SELECTED, manifest_sha256=None, route="web"):
        require(route in ("web", "offline"), "own_v3_route")
        self.root = Path(root).resolve()
        self.manifest_path, self.manifest_sha256, self.route = manifest_path, manifest_sha256, route
        started = time.perf_counter()
        self.manifest, self.policy, blobs = validate_manifest(self.root, manifest_path, manifest_sha256)
        import numpy as np
        import torch
        from .own_model import OwnRhythmNet
        from .own_preparation import PREPARATION_VERSION, preparation_hash
        self.np, self.torch, self.prepare = np, torch, prepare_window
        torch.set_num_threads(4)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        require(self.manifest["preparation"] == {"version": PREPARATION_VERSION, "sha256": preparation_hash()},
                "own_v3_preparation_runtime_changed")
        self.models, self.original = [], []
        origin = self.manifest["checkpoint_origin"]
        for member, blob in zip(self.manifest["members"], blobs):
            check_stop(self.root)
            checkpoint = torch.load(io.BytesIO(blob), map_location="cpu", weights_only=True)
            require(checkpoint.get("schema") == "own_nafib_checkpoint/1.0.0"
                and all(checkpoint.get(key) == origin[key] for key in ("campaign_id", "config_sha256", "implementation"))
                and all(checkpoint.get(key) == member[key] for key in ("configuration", "seed", "epoch"))
                and checkpoint.get("preparation_sha256") == self.manifest["preparation"]["sha256"],
                "own_v3_checkpoint_metadata")
            state = checkpoint.get("state_dict")
            require(isinstance(state, dict) and all(isinstance(x, torch.Tensor)
                and (not x.is_floating_point() or x.dtype == torch.float32)
                and torch.isfinite(x).all() for x in state.values()), "own_v3_checkpoint_dtype_or_finiteness")
            model = OwnRhythmNet("C1").to(device="cpu", dtype=torch.float32)
            model.load_state_dict(state, strict=True); model.eval().requires_grad_(False)
            self.models.append(model)
            self.original.append({key: value.clone() for key, value in model.state_dict().items()})
        self.check_authority()
        self.sessions = Sessions(self.root, {"model_id": MODEL_ID, "model_version": VERSION,
            "service_revision": SERVICE_REVISION, "manifest_sha256": manifest_sha256,
            "ensemble_sha256": self.manifest["ensemble_sha256"], "decision_policy_sha256": self.policy["sha256"]})
        self.active_sessions = set()
        self.load_seconds = time.perf_counter() - started

    def check_authority(self):
        current, policy, _ = validate_manifest(self.root, self.manifest_path, self.manifest_sha256)
        require(current == self.manifest and policy == self.policy, "own_v3_authority_changed")

    def start_session(self, session_id, scope):
        self.check_authority()
        state = self.sessions.create(session_id, scope)
        self.active_sessions.add(session_id)
        return state

    def stop_session(self, session_id):
        state = self.sessions.stop(session_id)
        self.active_sessions.discard(session_id)
        return state

    def predict(self, window, session_id, request_id):
        safe_id(session_id); safe_id(request_id)
        common = {"model_id": MODEL_ID, "model_version": VERSION, "service_revision": SERVICE_REVISION,
            "campaign_id": CAMPAIGN, "manifest_sha256": self.manifest_sha256,
            "ensemble_sha256": self.manifest["ensemble_sha256"], "decision_policy_id": self.policy["policy_id"],
            "decision_policy_sha256": self.policy["sha256"], "session_id": session_id,
            "preparation_ref": self.manifest["preparation"]["version"],
            "preparation_sha256": self.manifest["preparation"]["sha256"],
            "class_order": ["N", "AFIB"],
            "request_id": request_id, "route": self.route}
        operation_id, begun, attempted, active_seed = uuid.uuid4().hex, False, 0, None
        terminal = False
        if isinstance(window, dict):
            common["binding"] = {key: window.get(key) for key in BINDING}
        try:
            with self.sessions.execution_lock():
                require(session_id in self.active_sessions, "own_v3_session_not_started_in_runtime")
                self.check_authority(); self.sessions.check(session_id); validate_window(window)
                binding = {key: window[key] for key in BINDING}
                common.update(binding=binding, operation_id=operation_id)
                start = time.perf_counter(); prepared = self.prepare(window)
                preparation_seconds = time.perf_counter() - start
                values = self.np.array(prepared.tensor, dtype=self.np.float32, copy=True)
                require(values.shape == (3600, 1) and self.np.isfinite(values).all(), "own_v3_prepared_shape")
                tensor = self.torch.from_numpy(values[None, ...]); original_tensor = tensor.clone()
                self.sessions.begin(session_id, request_id, operation_id, window, binding); begun = True
                members, durations = [], []
                for index, (model, member) in enumerate(zip(self.models, self.manifest["members"])):
                    self.check_authority(); self.sessions.check(session_id)
                    require(not model.training and all(not parameter.requires_grad for parameter in model.parameters()),
                            "own_v3_model_mode_changed")
                    require(all(self.torch.equal(self.original[index][key], value)
                        for key, value in model.state_dict().items()), "own_v3_model_state_changed")
                    self.sessions.reserve_member(session_id, operation_id, member["seed"],
                        {"checkpoint_sha256": member["checkpoint_sha256"], "tensor_sha256": prepared.tensor_sha256,
                         "route": self.route})
                    active_seed = member["seed"]; attempted += 1
                    start = time.perf_counter()
                    with self.torch.inference_mode():
                        logits = model(tensor)
                        scores = self.torch.softmax(logits, dim=1)
                    elapsed = time.perf_counter() - start
                    require(logits.shape == (1, 2) and scores.shape == (1, 2)
                        and self.torch.isfinite(logits).all() and self.torch.isfinite(scores).all(), "own_v3_member_output_invalid")
                    require(self.torch.equal(tensor, original_tensor) and all(self.torch.equal(self.original[index][key], value)
                        for key, value in model.state_dict().items()), "own_v3_model_or_tensor_changed")
                    result = {key: member[key] for key in ("configuration", "seed", "epoch", "checkpoint_sha256")}
                    result.update(tensor_sha256=prepared.tensor_sha256, logits=logits[0].tolist(), scores=scores[0].tolist())
                    self.sessions.finish_member(session_id, operation_id, active_seed, "COMPLETED", result)
                    active_seed = None
                    self.check_authority(); self.sessions.check(session_id)
                    members.append(result); durations.append(elapsed)
                start = time.perf_counter(); decision = decide_members(members, self.policy)
                combination_seconds = time.perf_counter() - start
                self.check_authority(); self.sessions.check(session_id)
                self.sessions.finish(session_id, operation_id, "COMPLETED")
                terminal = True
                self.sessions.check(session_id)  # STOP after completion still suppresses publication.
                return {**common, **decision, "status": "COMPLETED", "members": members, "member_forwards": attempted,
                    "preparation_ref": self.manifest["preparation"]["version"],
                    "preparation_sha256": self.manifest["preparation"]["sha256"], "preparation": prepared.metadata,
                    "tensor_sha256": prepared.tensor_sha256, "device": "cpu", "precision": "float32",
                    "batch": 1, "threads": 4, "model_state_unchanged": True, "clinical_confidence": False,
                    "session": self.sessions.state(session_id),
                    "timing": {"preparation_seconds": preparation_seconds, "member_inference_seconds": durations,
                        "resident_inference_seconds": math.fsum(durations), "combination_seconds": combination_seconds}}
        except Exception as error:
            reason = getattr(error, "code", None) or str(error)
            if not isinstance(reason, str) or not reason.replace("_", "").isalnum() or len(reason) > 160:
                reason = "own_v3_operation_failed"
            cancelled = isinstance(error, SessionError) and any(word in error.code for word in ("stopped", "expired", "not_active"))
            if begun and not terminal:
                try:
                    if active_seed is not None:
                        self.sessions.finish_member(session_id, operation_id, active_seed,
                            "CANCELLED" if cancelled else "FAILED", {"reason": reason})
                    self.sessions.finish(session_id, operation_id, "CANCELLED" if cancelled else "FAILED", reason)
                except Exception:
                    # Never erase/reset a reservation if the journal itself fails.
                    reason += "_journal_terminal_unavailable"
            try:
                common["session"] = self.sessions.state(session_id)
            except Exception:
                # A missing/corrupt journal must not hide the original failure.
                pass
            return {**common, "status": "UNAVAILABLE", "reason": reason,
                    "member_forwards": attempted, "forward_executed": attempted > 0}


def main():
    resident = None
    for line in sys.stdin:
        try:
            require(len(line) <= 4 * 1024 * 1024, "own_v3_request_too_large")
            request = strict_json(line)
            op = request.get("op")
            if op == "load":
                require(resident is None, "own_v3_already_loaded")
                resident = OwnResidentV3(request["repo_root"], request["manifest_path"], request["manifest_sha256"])
                result = {"loaded": True, "forwards": 0, "members_loaded": 3,
                          "load_seconds": resident.load_seconds, "model_id": MODEL_ID}
            elif op == "close":
                break
            else:
                require(resident is not None, "own_v3_not_loaded")
                if op == "start_session":
                    result = resident.start_session(request["session_id"], request["scope"])
                elif op == "stop_session":
                    result = resident.stop_session(request["session_id"])
                elif op == "predict":
                    result = resident.predict(request["window"], request["session_id"], request["request_id"])
                else:
                    raise ValueError("own_v3_unknown_operation")
            print(json.dumps({"ok": True, "result": result}, allow_nan=False), flush=True)
        except Exception as error:
            reason = getattr(error, "code", None) or str(error)
            if not reason.startswith("own_"):
                reason = "own_v3_worker_failure"
            print(json.dumps({"ok": False, "error": reason}, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
