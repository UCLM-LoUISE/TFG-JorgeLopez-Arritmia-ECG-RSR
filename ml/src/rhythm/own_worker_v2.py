"""Own-model service v2: immutable weights/preparation, explicit decision policy.

No dataset access or fitting. The existing v1 worker remains executable and
unchanged. Durable evaluation reservations are consumed before every forward;
this worker can neither initialize nor reset the campaign budget.
"""
from collections.abc import Mapping
import io
import json
from pathlib import Path
import sys
import time
import uuid

from .own_worker import BINDING, read_file, sha, strict_json, validate_window as validate_source_window
from .own_decision_v2 import decide, validate_policy
from .own_preparation_v2 import validate_window_policy, prepare_window, WindowPolicyError


CAMPAIGN = "own-nafib-20261030-v2"
MODEL_ID = "own-nafib-multiscale-v2"
VERSION = "20261030-v2"
SERVICE_REVISION = "own-nafib-service/2.0.0"
PROTOCOL = "ml/configs/rhythm_v1/own_nafib_20261030_v2.json"
SELECTED = "ml/models/rhythm_v1/own_nafib_20261030_v2/selected.json"
MODEL_DIRECTORY = "ml/models/rhythm_v1/own_nafib_20261030_v2"
STOP = "ml/reports/rhythm_v1/own_nafib_20261030_v2/STOP"
BUDGET_DIRECTORY = "private/modelo-propio-v2-20261030/evaluation-budget"
PREREGISTRATION = "private/modelo-propio-v2-20261030/decision-preregistration.json"
STAGES = frozenset(("validation_service", "archived_device", "browser"))
SCIENTIFIC_FILES = ("ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py")
REQUIRED_IMPLEMENTATION = frozenset((*SCIENTIFIC_FILES, "ml/src/rhythm/own_worker.py",
    "ml/src/rhythm/own_preparation_v2.py", "ml/src/rhythm/own_decision_v2.py",
    "ml/src/rhythm/own_worker_v2.py", "ml/src/rhythm/own_budget_v2.py"))
V1_CHECKPOINT = "ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed42/checkpoint.pt"
V1_PROTOCOL = "ml/configs/rhythm_v1/own_nafib_20261030_v1.json"
_ALLOWED_CHECKPOINTS = {V1_CHECKPOINT: "own-nafib-20261030-v1",
    f"{MODEL_DIRECTORY}/R1_seed42/checkpoint.pt": CAMPAIGN,
    f"{MODEL_DIRECTORY}/R2_seed42/checkpoint.pt": CAMPAIGN}


def _require(condition, code, error=ValueError):
    if not condition:
        raise error(code)


def _check_stop(root):
    for relative in (STOP, f"{BUDGET_DIRECTORY}/STOP"):
        path = root / relative
        if path.exists() or path.is_symlink():
            raise PermissionError("own_v2_campaign_stopped")


def _hash(value):
    return isinstance(value, str) and len(value) == 64 and all(ch in "0123456789abcdef" for ch in value)


def _validate_origin(manifest, protocol, root):
    origin = manifest.get("checkpoint_origin")
    _require(isinstance(origin, dict), "own_v2_checkpoint_origin")
    required = {"campaign_id", "configuration", "seed", "epoch", "config_sha256", "implementation"}
    _require(required.issubset(origin), "own_v2_checkpoint_origin")
    path = manifest.get("checkpoint_path")
    _require(path in _ALLOWED_CHECKPOINTS and origin["campaign_id"] == _ALLOWED_CHECKPOINTS[path],
             "own_v2_checkpoint_path", PermissionError)
    _require(origin["configuration"] == "C1" and type(origin["seed"]) is int and origin["seed"] == 42
             and type(origin["epoch"]) is int and origin["epoch"] == manifest["checkpoint_epoch"]
             and _hash(origin["config_sha256"]), "own_v2_checkpoint_origin")
    _require(isinstance(origin["implementation"], dict)
             and all(origin["implementation"].get(name) == manifest["implementation"].get(name)
                     for name in SCIENTIFIC_FILES), "own_v2_scientific_implementation")
    if path == V1_CHECKPOINT:
        _require(manifest["checkpoint_sha256"] == protocol["baseline"].get("checkpoint_sha256")
                 and origin["epoch"] == protocol["baseline"].get("checkpoint_epoch")
                 and origin["config_sha256"] == sha(read_file(root, V1_PROTOCOL)),
                 "own_v2_original_baseline_mismatch")


def validate_manifest(root, filename, digest):
    """Authority, exact artifact identity, policy binding, and immutable origins."""
    root = Path(root).resolve()
    _check_stop(root)
    _require(filename == SELECTED and _hash(digest), "own_v2_selected_path", PermissionError)
    raw = read_file(root, filename, 131072)
    _require(sha(raw) == digest, "own_v2_manifest_changed")
    m = strict_json(raw)
    _require(isinstance(m, dict), "own_v2_manifest_schema")
    _require(m.get("schema") == "own_nafib_selected/2.0.0" and m.get("campaign_id") == CAMPAIGN
             and m.get("model_id") == MODEL_ID and m.get("model_version") == VERSION
             and m.get("service_revision") == SERVICE_REVISION and m.get("configuration") == "C1"
             and type(m.get("seed")) is int and m["seed"] == 42
             and type(m.get("checkpoint_epoch")) is int and m["checkpoint_epoch"] >= 1
             and m.get("authorized") is True and m.get("experimental") is True
             and m.get("scientific_freeze") == "FREEZE_BLOCKED"
             and m.get("academic_D02") == "PENDING_ACADEMIC_SCOPE_RESOLUTION"
             and m.get("clinical_validated") is False and m.get("test_executed") is False
             and m.get("device_efficacy") == "NOT_EVALUABLE"
             and m.get("source_profiles") == ["mitbih_mlii", "device_adc"],
             "own_v2_manifest_invalid", PermissionError)
    _require(m.get("protocol_path") == PROTOCOL, "own_v2_protocol_identity")
    protocol_bytes = read_file(root, PROTOCOL)
    protocol = strict_json(protocol_bytes)
    _require(sha(protocol_bytes) == m.get("protocol_sha256")
             and protocol.get("schema") == "own_nafib_campaign/2.0.0"
             and protocol.get("campaign_id") == CAMPAIGN and protocol.get("model_id") == MODEL_ID
             and protocol.get("model_version") == VERSION and protocol.get("service_revision") == SERVICE_REVISION
             and protocol.get("data", {}).get("partitions") == ["train", "validation"]
             and protocol.get("data", {}).get("test_access") is False
             and protocol.get("data", {}).get("class_order") == ["N", "AFIB"]
             and protocol.get("baseline", {}).get("representative_seed") == 42
             and protocol.get("budget", {}).get("max_fits") == 6,
             "own_v2_protocol_changed")
    prep = m.get("preparation")
    _require(isinstance(prep, dict) and prep == {"version": protocol.get("preparation", {}).get("name"),
             "sha256": protocol.get("preparation", {}).get("sha256")} and _hash(prep.get("sha256")),
             "own_v2_preparation_identity")
    implementation = m.get("implementation")
    _require(isinstance(implementation, dict) and REQUIRED_IMPLEMENTATION.issubset(implementation),
             "own_v2_implementation_missing")
    for path, expected in implementation.items():
        _require(isinstance(path, str) and path.startswith("ml/src/rhythm/") and path.endswith(".py")
                 and _hash(expected) and sha(read_file(root, path)) == expected,
                 "own_v2_implementation_changed")
    _validate_origin(m, protocol, root)
    policy_meta = m.get("decision_policy")
    _require(isinstance(policy_meta, dict) and set(policy_meta) == {"path", "id", "sha256", "artifact_sha256"},
             "own_v2_policy_metadata")
    policy_path = policy_meta["path"]
    _require(isinstance(policy_path, str) and policy_path.startswith(MODEL_DIRECTORY + "/")
             and policy_path.endswith(".json"), "own_v2_policy_path")
    policy_bytes = read_file(root, policy_path, 65536)
    _require(sha(policy_bytes) == policy_meta["artifact_sha256"], "own_v2_policy_artifact_changed")
    policy = validate_policy(strict_json(policy_bytes), expected_checkpoint_sha256=m.get("checkpoint_sha256"),
                             expected_preparation_sha256=prep["sha256"], expected_service_revision=SERVICE_REVISION,
                             expected_policy_sha256=policy_meta["sha256"])
    _require(policy["policy_id"] == policy_meta["id"], "own_v2_policy_identity")
    _require(m.get("preregistration_path") == PREREGISTRATION and _hash(m.get("preregistration_sha256")),
             "own_v2_preregistration_identity")
    _require(sha(read_file(root, PREREGISTRATION)) == m["preregistration_sha256"], "own_v2_preregistration_changed")
    weights = read_file(root, m["checkpoint_path"], 32 * 1024 * 1024)
    _require(sha(weights) == m.get("checkpoint_sha256"), "own_v2_checkpoint_changed")
    _check_stop(root)
    return m, weights, policy, protocol


def validate_window(window):
    """Preserve v1 source/test/annotation rules; add policy-to-clock coherence."""
    validate_source_window(window)
    validate_window_policy(window)


class OwnResidentV2:
    def __init__(self, root, manifest_path, manifest_sha256, stage="validation_service"):
        _require(stage in STAGES, "own_v2_stage_forbidden", PermissionError)
        self.root = Path(root).resolve()
        self.manifest_path, self.manifest_sha256 = manifest_path, manifest_sha256
        self.stage = stage
        self.manifest, weights, self.policy, self.protocol = validate_manifest(self.root, manifest_path, manifest_sha256)
        from .own_budget_v2 import DurableBudget
        self.directory = self.root / BUDGET_DIRECTORY
        identity = {"campaign_id": CAMPAIGN, "preregistration_sha256": self.manifest["preregistration_sha256"],
                    "purpose": "evaluation"}
        self.budget = DurableBudget(self.directory, identity,
            self.protocol["budget"]["evaluation_stages"], self.protocol["budget"]["max_evaluation_forwards"])
        self.budget.state()  # Existing ledger mandatory: never initialize/reset it.
        import numpy as np
        import torch
        from .own_model import OwnRhythmNet
        from .own_preparation import PREPARATION_VERSION, PreparationError, preparation_hash
        self.np, self.torch, self.PreparationError = np, torch, PreparationError
        self.prepare = prepare_window
        torch.set_num_threads(4)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        _require(self.manifest["preparation"] == {"version": PREPARATION_VERSION, "sha256": preparation_hash()},
                 "own_v2_preparation_runtime_identity")
        _check_stop(self.root)
        checkpoint = torch.load(io.BytesIO(weights), map_location="cpu", weights_only=True)
        origin = self.manifest["checkpoint_origin"]
        _require(checkpoint.get("schema") in ("own_nafib_checkpoint/1.0.0", "own_nafib_checkpoint/2.0.0")
                 and all(checkpoint.get(key) == origin[key] for key in
                         ("campaign_id", "configuration", "seed", "epoch", "config_sha256", "implementation"))
                 and checkpoint.get("preparation_sha256") == self.manifest["preparation"]["sha256"],
                 "own_v2_checkpoint_metadata")
        state = checkpoint.get("state_dict")
        _require(isinstance(state, dict) and all(isinstance(value, torch.Tensor)
                 and (not value.is_floating_point() or value.dtype == torch.float32) for value in state.values()),
                 "own_v2_checkpoint_dtype")
        self.model = OwnRhythmNet(configuration="C1")
        self.model.load_state_dict(state, strict=True)
        self.model.to(device="cpu", dtype=torch.float32).eval().requires_grad_(False)
        self.original_state = {key: value.clone() for key, value in self.model.state_dict().items()}
        _require(all(torch.isfinite(value).all() for value in self.original_state.values()), "own_v2_checkpoint_nonfinite")
        self.check_authority()  # Loading can be revoked while Torch reads/constructs.

    def check_authority(self):
        current, _, policy, protocol = validate_manifest(self.root, self.manifest_path, self.manifest_sha256)
        _require(current == self.manifest and policy == self.policy and protocol == self.protocol,
                 "own_v2_authority_changed", PermissionError)
        self.budget.state()

    def _effective_stage(self, window):
        adc = window["identity"]["source_type"] in ("capture_replay", "live")
        if self.stage == "archived_device":
            _require(adc, "own_v2_archived_stage_requires_adc", PermissionError)
        return "archived_device" if self.stage == "validation_service" and adc else self.stage

    def predict(self, window):
        self.check_authority()
        validate_window(window)
        stage = self._effective_stage(window)
        start = time.perf_counter()
        try:
            prepared = self.prepare(window)
        except (self.PreparationError, WindowPolicyError) as error:
            return {"status": "UNAVAILABLE", "reason": error.code, "forward_executed": False,
                    "model_id": MODEL_ID, "model_version": VERSION,
                    "decision_policy_id": self.policy["policy_id"], "decision_policy_sha256": self.policy["sha256"],
                    "service_revision": SERVICE_REVISION}
        preparation_seconds = time.perf_counter() - start
        values = self.np.array(prepared.tensor, dtype=self.np.float32, copy=True)
        _require(values.shape == (3600, 1) and self.np.isfinite(values).all(), "own_v2_prepared_shape")
        binding = {key: window[key] for key in BINDING}
        operation_id = uuid.uuid4().hex
        evidence = {"operation_id": operation_id, "campaign_id": CAMPAIGN,
                    "manifest_sha256": self.manifest_sha256, "checkpoint_sha256": self.manifest["checkpoint_sha256"],
                    "tensor_sha256": prepared.tensor_sha256,
                    "window_sha256": sha(json.dumps(binding, sort_keys=True, allow_nan=False).encode()),
                    "decision_policy_id": self.policy["policy_id"], "decision_policy_sha256": self.policy["sha256"],
                    "preparation_sha256": self.manifest["preparation"]["sha256"],
                    "service_revision": SERVICE_REVISION, "budget_stage": stage}
        self.check_authority()
        self.budget.reserve(stage, operation_id, metadata={**evidence, "binding": binding})
        try:
            self.check_authority()
            start = time.perf_counter()
            with self.torch.inference_mode():
                logits = self.model(self.torch.from_numpy(values[None, ...]))
                scores = self.torch.softmax(logits, dim=1)
            inference_seconds = time.perf_counter() - start
            self.check_authority()
            _require(logits.shape == (1, 2) and scores.shape == (1, 2)
                     and self.torch.isfinite(logits).all() and self.torch.isfinite(scores).all(), "own_v2_output_invalid")
            _require(all(self.torch.equal(self.original_state[key], value)
                         for key, value in self.model.state_dict().items()), "own_v2_model_state_changed")
            result = decide(logits[0].tolist(), self.policy)
            self.check_authority()
            self.budget.finish(operation_id, "COMPLETED", details={"predicted_class": result["predicted_class"],
                "decision_policy_sha256": result["decision_policy_sha256"]})
            terminal = self.budget.state()["reservations"][operation_id]
            _require(terminal.get("status", terminal.get("state")) == "COMPLETED", "own_v2_completion_revoked", PermissionError)
            _check_stop(self.root)
        except BaseException:
            state = self.budget.state()["reservations"][operation_id]
            if state.get("status", state.get("state")) == "RUNNING":
                self.budget.finish(operation_id, "STOPPED" if (self.root / STOP).exists() else "FAILED",
                                   details={"failure": "forward_or_authority_failed"})
            raise
        return {**evidence, **result, "status": "COMPLETED", "forward_executed": True,
                "model_id": MODEL_ID, "model_version": VERSION, "scores": scores[0].tolist(),
                "logits": logits[0].tolist(), "class_order": ["N", "AFIB"], "binding": binding,
                "preparation_ref": self.manifest["preparation"]["version"], "preparation": prepared.metadata,
                "device": "cpu", "precision": "float32", "batch": 1, "threads": 4, "route": "web",
                "model_state_unchanged": True, "clinical_confidence": False,
                "timing": {"preparation_seconds": preparation_seconds, "resident_inference_seconds": inference_seconds}}


def main():
    resident = None
    for line in sys.stdin:
        try:
            _require(len(line) <= 4 * 1024 * 1024, "own_v2_request_too_large")
            message = strict_json(line)
            _require(isinstance(message, dict), "own_v2_request_invalid")
            if message.get("op") == "load" and resident is None:
                pending = OwnResidentV2(message["repo_root"], message["manifest_path"], message["manifest_sha256"],
                                        message.get("stage", "validation_service"))
                pending.check_authority()
                resident = pending
                result = {"loaded": True, "forwards": 0, "service_revision": SERVICE_REVISION,
                          "decision_policy_id": resident.policy["policy_id"], "decision_policy_sha256": resident.policy["sha256"]}
            elif message.get("op") == "predict" and resident is not None:
                result = resident.predict(message["window"])
            elif message.get("op") == "close":
                resident = None
                result = {"closed": True}
            else:
                raise ValueError("own_v2_operation_invalid")
            print(json.dumps({"ok": True, "result": result}, allow_nan=False), flush=True)
        except Exception as error:
            code = str(error)
            if not code.replace("_", "").isalnum():
                code = type(error).__name__
            print(json.dumps({"ok": False, "error": code}), flush=True)


if __name__ == "__main__":
    main()
