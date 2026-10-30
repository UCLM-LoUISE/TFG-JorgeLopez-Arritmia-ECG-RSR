"""Local resident worker for the prospective own-model campaign, never C142.

No dataset reads and no historical weights. Input is the original analytical
window; reference annotations are not accepted or passed to the predictor.
"""
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid

CAMPAIGN = "own-nafib-20261030-v1"
MODEL_ID = "own-nafib-multiscale-v1"
VERSION = "20261030-v1"
PROTOCOL = "ml/configs/rhythm_v1/own_nafib_20261030_v1.json"
STOP = "ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP"
DEVELOPMENT = set("100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234 108 116 118 203 209 212 217 233".split())
VALIDATION = set("108 116 118 203 209 212 217 233".split())
BINDING = ("execution_id", "window_id", "source_ref", "signal_epoch_id", "clock_id", "channel_ref", "start_tick", "end_tick", "window_policy_ref", "temporal_policy_ref")


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("own_duplicate_json_key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("own_nonfinite_json")))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_file(root, relative, maximum=2 * 1024 * 1024):
    if not isinstance(relative, str) or not relative or "\0" in relative:
        raise ValueError("own_artifact_path")
    filename = root / relative
    if filename.is_absolute() and not filename.is_relative_to(root):
        raise ValueError("own_artifact_path")
    if ".." in filename.parts:
        raise ValueError("own_artifact_path")
    cursor = root
    for part in filename.relative_to(root).parts:
        cursor /= part
        if cursor.is_symlink():
            raise ValueError("own_artifact_symlink")
    if not filename.is_file() or filename.stat().st_size > maximum:
        raise ValueError("own_artifact_size")
    return filename.read_bytes()


def validate_manifest(root, filename, digest):
    if (root / STOP).exists():
        raise PermissionError("own_campaign_stopped")
    raw = read_file(root, filename, 65536)
    if sha(raw) != digest:
        raise ValueError("own_manifest_changed")
    m = strict_json(raw)
    if (m.get("schema") != "own_nafib_selected/1.0.0" or m.get("campaign_id") != CAMPAIGN
            or m.get("model_id") != MODEL_ID or m.get("model_version") != VERSION
            or m.get("configuration") not in ("C1", "C2") or m.get("seed") != 42
            or m.get("authorized") is not True or m.get("experimental") is not True
            or m.get("scientific_freeze") != "FREEZE_BLOCKED" or m.get("academic_D02") != "PENDING_ACADEMIC_SCOPE_RESOLUTION"
            or m.get("clinical_validated") is not False or m.get("test_executed") is not False
            or m.get("device_efficacy") != "NOT_EVALUABLE"
            or m.get("source_profiles") != ["mitbih_mlii", "device_adc"]
            or type(m.get("checkpoint_epoch")) is not int or m["checkpoint_epoch"] < 1
            or m.get("checkpoint_path") != f"ml/models/rhythm_v1/own_nafib_20261030_v1/{m.get('configuration')}_seed42/checkpoint.pt"):
        raise PermissionError("own_manifest_invalid")
    if m.get("protocol_path") != PROTOCOL:
        raise PermissionError("own_protocol_identity")
    protocol_bytes = read_file(root, PROTOCOL)
    protocol = strict_json(protocol_bytes)
    if (sha(protocol_bytes) != m.get("protocol_sha256") or protocol.get("schema") != "own_nafib_campaign/1.0.0"
            or protocol.get("campaign_id") != CAMPAIGN or protocol.get("model_id") != MODEL_ID
            or protocol.get("model_version") != VERSION or protocol.get("data", {}).get("test_access") is not False
            or protocol.get("data", {}).get("partitions") != ["train", "validation"]
            or protocol.get("selection", {}).get("representative_seed") != 42
            or protocol.get("budget", {}).get("max_fits") != 11
            or protocol.get("preparation", {}).get("name") != m.get("preparation", {}).get("version")):
        raise PermissionError("own_protocol_changed")
    required = {"ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py", "ml/src/rhythm/own_worker.py"}
    if not required.issubset(m.get("implementation", {})):
        raise PermissionError("own_implementation_missing")
    for path, digest in m["implementation"].items():
        if sha(read_file(root, path)) != digest:
            raise PermissionError("own_implementation_changed")
    weights = read_file(root, m["checkpoint_path"], 32 * 1024 * 1024)
    if sha(weights) != m.get("checkpoint_sha256"):
        raise PermissionError("own_checkpoint_changed")
    return m, weights


def validate_window(window):
    """Independent source exclusion/identity checks before preparation or forward."""
    if not isinstance(window, dict) or any(k not in window for k in BINDING):
        raise ValueError("own_window_identity")
    if "annotations" in window or "expected" in window:
        raise ValueError("own_target_not_input")
    identity, channel, clock = window.get("identity", {}), window.get("channel", {}), window.get("timebase", {})
    if (identity.get("source_id") != window["source_ref"] or clock.get("clock_id") != window["clock_id"]
            or channel.get("channel_id") != window["channel_ref"] or window.get("decision_time") != window["end_tick"]):
        raise ValueError("own_window_identity")
    if window.get("availability") != "ready" or window.get("technical_quality", {}).get("status") != "pass" or window.get("continuity_events"):
        raise ValueError("own_window_unavailable")
    if identity.get("source_type") == "annotated_reference":
        rid = identity.get("record_id")
        if rid not in DEVELOPMENT:
            raise PermissionError("own_reserved_or_excluded_record")
        source = f"mitbih_original/1.0.0/{rid}"
        if (window["source_ref"] != source or window["signal_epoch_id"] != source + "/epoch/0"
                or window["clock_id"] != source + "/clock/source-index" or channel.get("name") != "MLII"
                or window.get("split", "validation" if rid in VALIDATION else "train") != ("validation" if rid in VALIDATION else "train")):
            raise ValueError("own_reference_identity")
    elif identity.get("source_type") not in ("capture_replay", "live"):
        raise PermissionError("own_source_profile")
    elif channel.get("name") != "A0" or channel.get("unit") != "ADC_count":
        raise ValueError("own_capture_identity")
    values = window.get("samples", {}).get("values")
    if (not isinstance(values, list) or not 2 <= len(values) <= 12000 or values != window.get("X")
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in values)):
        raise ValueError("own_raw_projection_mismatch")


class OwnResident:
    def __init__(self, root, manifest_path, manifest_sha256):
        self.root = Path(root).resolve()
        self.manifest_path, self.manifest_sha256 = manifest_path, manifest_sha256
        self.manifest, weights = validate_manifest(self.root, manifest_path, manifest_sha256)
        import numpy as np
        import torch
        from rhythm.own_model import OwnRhythmNet
        from rhythm.own_preparation import prepare_window, PreparationError, PREPARATION_VERSION, preparation_hash
        self.np, self.torch, self.prepare, self.PreparationError = np, torch, prepare_window, PreparationError
        torch.set_num_threads(4)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        checkpoint = torch.load(io.BytesIO(weights), map_location="cpu", weights_only=True)
        m = self.manifest
        if m.get("preparation") != {"version": PREPARATION_VERSION, "sha256": preparation_hash()}:
            raise ValueError("own_preparation_identity")
        if (checkpoint.get("schema") != "own_nafib_checkpoint/1.0.0" or checkpoint.get("configuration") != m["configuration"]
                or checkpoint.get("seed") != 42 or checkpoint.get("epoch") != m["checkpoint_epoch"]
                or checkpoint.get("preparation_sha256") != m["preparation"]["sha256"]
                or checkpoint.get("config_sha256") != m["protocol_sha256"] or checkpoint.get("campaign_id") != CAMPAIGN
                or any(checkpoint.get("implementation", {}).get(name) != m["implementation"][name]
                       for name in ("ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py"))):
            raise ValueError("own_checkpoint_metadata")
        if (not isinstance(checkpoint.get("state_dict"), dict)
                or any(not isinstance(value, torch.Tensor) or value.is_floating_point() and value.dtype != torch.float32
                       for value in checkpoint["state_dict"].values())):
            raise ValueError("own_checkpoint_dtype")
        self.model = OwnRhythmNet(configuration=m["configuration"])
        self.model.load_state_dict(checkpoint["state_dict"], strict=True)
        self.model.to(device="cpu", dtype=torch.float32).eval().requires_grad_(False)
        self.original_state = {key: value.clone() for key, value in self.model.state_dict().items()}
        if any(not torch.isfinite(value).all() for value in self.original_state.values()):
            raise ValueError("own_checkpoint_nonfinite")
        self.directory = self.root / "private/own-nafib-20261030/inference"
        # No symlink can redirect this journal to a historical campaign.
        cursor = self.root
        for part in self.directory.relative_to(self.root).parts:
            cursor /= part
            if cursor.is_symlink():
                raise ValueError("own_journal_symlink")
            cursor.mkdir(exist_ok=True, mode=0o700)

    def journal(self, record):
        filename = self.directory / "operations.jsonl"
        fd = os.open(filename, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a") as stream:
            stream.write(json.dumps(record, allow_nan=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def predict(self, window):
        m, _ = validate_manifest(self.root, self.manifest_path, self.manifest_sha256)
        if m != self.manifest:
            raise PermissionError("own_authority_changed")
        validate_window(window)
        start = time.perf_counter()
        try:
            prepared = self.prepare(window)
        except self.PreparationError as error:
            return {"status": "UNAVAILABLE", "reason": error.code, "forward_executed": False}
        preparation_seconds = time.perf_counter() - start
        values = self.np.array(prepared.tensor, dtype=self.np.float32, copy=True)
        if values.shape != (3600, 1) or not self.np.isfinite(values).all():
            raise ValueError("own_prepared_shape")
        operation_id = uuid.uuid4().hex
        # Concurrent workers serialize forwards; durable reservation precedes
        # execution, so crashes remain recorded, never silently refunded.
        lock = os.open(self.directory / "worker.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            binding = {key: window[key] for key in BINDING}
            evidence = {"operation_id": operation_id, "campaign_id": CAMPAIGN,
                        "manifest_sha256": self.manifest_sha256, "checkpoint_sha256": m["checkpoint_sha256"],
                        "tensor_sha256": prepared.tensor_sha256, "window_sha256": sha(json.dumps(binding, sort_keys=True).encode())}
            self.journal({**evidence, "status": "RESERVED"})
            try:
                if (self.root / STOP).exists():
                    raise PermissionError("own_campaign_stopped")
                start = time.perf_counter()
                with self.torch.inference_mode():
                    logits = self.model(self.torch.from_numpy(values[None, ...]))
                    scores = self.torch.softmax(logits, dim=1)
                inference_seconds = time.perf_counter() - start
                if (self.root / STOP).exists():
                    raise PermissionError("own_campaign_stopped")
                if logits.shape != (1, 2) or not self.torch.isfinite(logits).all() or not self.torch.isfinite(scores).all():
                    raise ValueError("own_output_invalid")
                if any(not self.torch.equal(self.original_state[key], value) for key, value in self.model.state_dict().items()):
                    raise ValueError("own_model_state_changed")
                prediction = "AFIB" if logits[0, 1] > logits[0, 0] else "N"
                if (self.root / STOP).exists():
                    raise PermissionError("own_campaign_stopped")
                self.journal({**evidence, "status": "COMPLETED", "predicted_class": prediction})
            except BaseException:
                self.journal({**evidence, "status": "FAILED"})
                raise
        finally:
            os.close(lock)
        return {**evidence, "status": "COMPLETED", "model_id": MODEL_ID, "model_version": VERSION,
                "predicted_class": prediction, "scores": scores[0].tolist(), "logits": logits[0].tolist(),
                "class_order": ["N", "AFIB"], "binding": binding, "preparation_ref": m["preparation"]["version"],
                "preparation_sha256": m["preparation"]["sha256"], "preparation": prepared.metadata,
                "device": "cpu", "precision": "float32", "batch": 1, "threads": 4, "route": "web",
                "model_state_unchanged": True, "clinical_confidence": False,
                "timing": {"preparation_seconds": preparation_seconds, "resident_inference_seconds": inference_seconds}}


def main():
    resident = None
    for line in sys.stdin:
        try:
            if len(line) > 4 * 1024 * 1024:
                raise ValueError("own_request_too_large")
            message = strict_json(line)
            if message.get("op") == "load" and resident is None:
                resident = OwnResident(message["repo_root"], message["manifest_path"], message["manifest_sha256"])
                result = {"loaded": True, "forwards": 0}
            elif message.get("op") == "predict" and resident is not None:
                result = resident.predict(message["window"])
            else:
                raise ValueError("own_operation_invalid")
            print(json.dumps({"ok": True, "result": result}, allow_nan=False), flush=True)
        except Exception as error:
            code = str(error)
            if not code.replace("_", "").isalnum():
                code = type(error).__name__
            print(json.dumps({"ok": False, "error": code}), flush=True)


if __name__ == "__main__":
    main()
