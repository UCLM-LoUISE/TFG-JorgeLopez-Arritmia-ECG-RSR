"""E4-C2 operational length adapter with immutable original checkpoint authority.

Only pure immutable E4-C1 preparation/model arithmetic is reused. No pilot
runner, ledger, manifest or private protocol is imported by this runtime.
"""
import json
import math
from pathlib import Path
import sys
import time
import uuid

from .own_worker import BINDING, read_file, sha, strict_json
from .own_worker_v3 import (OwnResidentV3, MODEL_ID, VERSION, SERVICE_REVISION, CAMPAIGN,
                            SELECTED, require, decide_members)
from .own_sessions_v3 import SessionError, canonical, safe_id
from .own_sessions_e4c2 import Sessions
from .own_temporal_e4c2 import (CONTRACT_PATH, read_contract, validate_window, prepare_window,
    profile_binding, validate_profile_binding, PROFILE_KEYS)
from .own_verification_budget_e4c2 import from_environment

TEMPORAL_RUNTIME_REVISION = "own-v3-contexts-e4c2/1.0.0"
RUNTIME_FILES = frozenset((CONTRACT_PATH, "shared/v3TemporalPolicies.json",
    "ml/src/rhythm/own_temporal_v3.py", "ml/src/rhythm/own_temporal_e4c2.py",
    "ml/src/rhythm/own_preparation_e4c2.py", "ml/src/rhythm/own_sessions_e4b.py",
    "ml/src/rhythm/own_sessions_e4c2.py", "ml/src/rhythm/own_worker_e4c2.py",
    "ml/src/rhythm/e4c1_preparation.py", "ml/src/rhythm/e4c1_model.py",
    "ml/src/rhythm/own_verification_budget_e4c2.py"))


def runtime_identity(root, implementation):
    require(isinstance(implementation, dict) and set(implementation) == RUNTIME_FILES,
            "own_v3_temporal_runtime_identity")
    for relative, expected in implementation.items():
        require(isinstance(expected, str) and len(expected) == 64
                and sha(read_file(Path(root).resolve(), relative)) == expected,
                "own_v3_temporal_runtime_changed")
    read_contract(root)
    return sha(canonical(implementation).encode("ascii"))


class OwnResidentE4C2(OwnResidentV3):
    def __init__(self, root, manifest_path=SELECTED, manifest_sha256=None, route="web", *, runtime_implementation):
        self.verification_budget = from_environment()
        self.runtime_implementation = dict(runtime_implementation)
        self.temporal_runtime_sha256 = runtime_identity(root, self.runtime_implementation)
        super().__init__(root, manifest_path, manifest_sha256, route)
        self.prepare = prepare_window
        self.sessions = Sessions(self.root, self.sessions.identity)
        # Strictly copy the already verified/loaded states once. No checkpoint
        # reload or forward occurs. Historical model guards remain unmodified.
        from .e4c1_model import ExperimentalC1LengthNet
        adapted_started = time.perf_counter()
        for index, original_model in enumerate(self.models):
            adapted = ExperimentalC1LengthNet()
            adapted.load_state_dict(original_model.state_dict(), strict=True)
            adapted.eval().requires_grad_(False)
            require(all(self.torch.equal(self.original[index][key], value)
                for key, value in adapted.state_dict().items()), "own_e4c2_adapter_state_changed")
            self.models[index] = adapted
        self.adapter_load_seconds = time.perf_counter() - adapted_started
        self.load_seconds += self.adapter_load_seconds
        self.resident_tensor_bytes = sum(value.nelement() * value.element_size()
            for model in self.models for value in model.state_dict().values())
        self.snapshot_tensor_bytes = sum(value.nelement() * value.element_size()
            for state in self.original for value in state.values())

    def runtime_metadata(self):
        return {"temporal_runtime_revision": TEMPORAL_RUNTIME_REVISION,
                "temporal_runtime_sha256": self.temporal_runtime_sha256,
                "temporal_contract_sha256": self.runtime_implementation[CONTRACT_PATH]}

    def check_authority(self):
        super().check_authority()
        require(runtime_identity(self.root, self.runtime_implementation) == self.temporal_runtime_sha256,
                "own_v3_temporal_runtime_changed")

    def start_session(self, session_id, scope):
        # All new E4-C2 sessions confirm the complete descriptor, including
        # historical 10-second profiles. Old journals remain readable only.
        validate_profile_binding(scope, mandatory=True)
        return super().start_session(session_id, scope)

    def predict(self, window, session_id, request_id):
        # This orchestration preserves V3's reservation order and terminal
        # accounting; only the temporal guard and session binding differ.
        safe_id(session_id); safe_id(request_id)
        common = {"model_id": MODEL_ID, "model_version": VERSION, "service_revision": SERVICE_REVISION,
            "campaign_id": CAMPAIGN, "manifest_sha256": self.manifest_sha256,
            "ensemble_sha256": self.manifest["ensemble_sha256"], "decision_policy_id": self.policy["policy_id"],
            "decision_policy_sha256": self.policy["sha256"], "session_id": session_id,
            "preparation_ref": self.manifest["preparation"]["version"],
            "preparation_sha256": self.manifest["preparation"]["sha256"],
            "class_order": ["N", "AFIB"], "request_id": request_id, "route": self.route,
            **self.runtime_metadata()}
        operation_id, begun, attempted, active_seed = uuid.uuid4().hex, False, 0, None
        terminal = False
        verification_reserved = False
        if isinstance(window, dict):
            common["binding"] = {key: window.get(key) for key in BINDING}
            common["temporal_policy_ref"] = window.get("temporal_policy_ref")
        try:
            # Even a stopped/expired short session returns its requested
            # profile identity with UNAVAILABLE, so the API preserves the
            # actual rejection instead of mistaking it for another length.
            profile = profile_binding(window.get("temporal_policy_ref"))
            common.update(profile)
            common.update(preparation_ref=profile["profile_preparation_ref"],
                representation_ref=profile["profile_representation_ref"])
            with self.sessions.execution_lock():
                require(session_id in self.active_sessions, "own_v3_session_not_started_in_runtime")
                self.check_authority(); self.sessions.check(session_id); validate_window(window)
                require(len(self.models) == len(self.original) == len(self.manifest["members"]) == 3,
                    "own_v3_missing_member")
                self.sessions.validate_window_scope(session_id, window)
                binding = {key: window[key] for key in BINDING} | {key: window[key] for key in PROFILE_KEYS if key in window}
                common.update(binding=binding, operation_id=operation_id)
                start = time.perf_counter(); prepared = self.prepare(window)
                preparation_seconds = time.perf_counter() - start
                values = self.np.array(prepared.tensor, dtype=self.np.float32, copy=True)
                require(values.shape == (profile["context_seconds"] * 360, 1) and self.np.isfinite(values).all(), "own_v3_prepared_shape")
                tensor = self.torch.from_numpy(values[None, ...]); original_tensor = tensor.clone()
                self.sessions.begin(session_id, request_id, operation_id, window, binding); begun = True
                if self.verification_budget:
                    self.verification_budget.reserve(operation_id, {"session_id": session_id,
                        "request_id": request_id, "binding": binding, **profile,
                        "tensor_sha256": prepared.tensor_sha256, "tensor_shape": list(tensor.shape)})
                    verification_reserved = True
                members, durations = [], []
                for index, (model, member) in enumerate(zip(self.models, self.manifest["members"])):
                    self.check_authority(); self.sessions.check(session_id)
                    require(not model.training and all(not parameter.requires_grad for parameter in model.parameters()),
                            "own_v3_model_mode_changed")
                    require(all(self.torch.equal(self.original[index][key], value)
                        for key, value in model.state_dict().items()), "own_v3_model_state_changed")
                    self.sessions.reserve_member(session_id, operation_id, member["seed"],
                        {"checkpoint_sha256": member["checkpoint_sha256"], "tensor_sha256": prepared.tensor_sha256,
                         "route": self.route, **profile, "tensor_shape": list(tensor.shape), **self.runtime_metadata()})
                    active_seed = member["seed"]; attempted += 1
                    if self.verification_budget:
                        self.verification_budget.invoking_member(operation_id)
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
                if self.verification_budget:
                    self.verification_budget.finish(operation_id, "COMPLETED")
                    verification_reserved = False
                self.sessions.check(session_id)
                return {**common, **decision, "status": "COMPLETED", "members": members, "member_forwards": attempted,
                    "preparation": prepared.metadata, "tensor_sha256": prepared.tensor_sha256, "tensor_shape": list(tensor.shape),
                    "device": "cpu", "precision": "float32", "batch": 1, "threads": 4,
                    "model_state_unchanged": True, "clinical_confidence": False,
                    "session": self.sessions.state(session_id),
                    "timing": {"preparation_seconds": preparation_seconds, "member_inference_seconds": durations,
                        "resident_inference_seconds": math.fsum(durations), "combination_seconds": combination_seconds}}
        except Exception as error:
            reason = getattr(error, "code", None) or str(error)
            if not isinstance(reason, str) or not reason.replace("_", "").isalnum() or len(reason) > 160:
                reason = "own_v3_operation_failed"
            cancelled = isinstance(error, SessionError) and any(word in error.code for word in ("stopped", "expired", "not_active"))
            if verification_reserved:
                try:
                    self.verification_budget.finish(operation_id, "CANCELLED" if cancelled else "FAILED")
                except Exception:
                    reason += "_verification_terminal_unavailable"
            if begun and not terminal:
                try:
                    if active_seed is not None:
                        self.sessions.finish_member(session_id, operation_id, active_seed,
                            "CANCELLED" if cancelled else "FAILED", {"reason": reason})
                    self.sessions.finish(session_id, operation_id, "CANCELLED" if cancelled else "FAILED", reason)
                except Exception:
                    reason += "_journal_terminal_unavailable"
            try:
                common["session"] = self.sessions.state(session_id)
            except Exception:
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
                resident = OwnResidentE4C2(request["repo_root"], request["manifest_path"], request["manifest_sha256"],
                    runtime_implementation=request["runtime_implementation"])
                result = {"loaded": True, "forwards": 0, "members_loaded": 3,
                    "load_seconds": resident.load_seconds, "adapter_load_seconds": resident.adapter_load_seconds,
                    "resident_tensor_bytes": resident.resident_tensor_bytes,
                    "snapshot_tensor_bytes": resident.snapshot_tensor_bytes,
                    "model_id": MODEL_ID, **resident.runtime_metadata()}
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
