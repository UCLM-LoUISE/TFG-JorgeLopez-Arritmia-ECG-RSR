"""Resident E5-C committee: real native models on verified 10 s MIT-BIH supports.

JSONL load/predict protocol. Loading never invokes a model. Reference labels
are rejected; only .hea/.dat are read. No fit, calibrator or archive predictions
are consulted by this worker. E5-D adds a separately admitted physical ADC source
without changing MIT-BIH policy, trained parameters or expert preparations.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

from .e5c_committee import EXPERTS, P, POLICY_ID, V3_THRESHOLD, combine_votes, digest, require

POLICY_PATH = "private/e5c-criterio-expertos/revision-20261110-01/offline/policy.json"
POLICY_SHA256 = "fac5e49f361323417e23952e4e898dfa6ddcf46ab19439f786fdc4055024f487"
BINDING = ("execution_id", "window_id", "source_ref", "signal_epoch_id", "clock_id", "channel_ref",
           "start_tick", "end_tick", "window_policy_ref", "temporal_policy_ref")
STOP_DIRECTORY = "private/e5c-criterio-expertos/sessions"
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "e5c_duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("e5c_nonfinite_json")))


def read_pinned(root, relative, expected=None, maximum=32 * 1024 * 1024):
    """Pin every directory descriptor; reject symlinks, FIFO and in-flight edits."""
    require(isinstance(relative, str) and relative and not relative.startswith("/")
            and "\\" not in relative and not any(p in ("", ".", "..") for p in relative.split("/")),
            "e5c_unsafe_path")
    root = Path(root).absolute()
    require(".." not in root.parts, "e5c_unsafe_root")
    opened, ancestors = [], []
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    try:
        parent = os.open(root.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        opened.append(parent)
        parts = root.parts[1:] + tuple(relative.split("/"))
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            opened.append(child)
            ancestors.append((parent, part, os.fstat(child)))
            parent = child
        before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, "e5c_artifact_type_or_size")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as source:
            require(stamp(before) == stamp(os.fstat(source.fileno())), "e5c_artifact_changed")
            raw = source.read(maximum + 1)
            require(stamp(before) == stamp(os.fstat(source.fileno())) and len(raw) == before.st_size,
                    "e5c_artifact_changed")
        require(stamp(before) == stamp(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)), "e5c_artifact_changed")
        for fd, part, original in ancestors:
            after = os.stat(part, dir_fd=fd, follow_symlinks=False)
            require(stat.S_ISDIR(after.st_mode) and (after.st_dev, after.st_ino) == (original.st_dev, original.st_ino),
                    "e5c_directory_changed")
    finally:
        for fd in reversed(opened):
            os.close(fd)
    require(expected is None or sha(raw) == expected, "e5c_artifact_hash")
    return raw


def reject_targets(value):
    if isinstance(value, dict):
        require(not {"annotations", "expected", "reference", "truth", "target", "target_class"}.intersection(value),
                "e5c_reference_is_not_input")
        for child in value.values():
            reject_targets(child)
    elif isinstance(value, list):
        for child in value:
            if isinstance(child, (dict, list)):
                reject_targets(child)


def validate_window(window):
    from .own_worker import validate_window as existing_validator
    reject_targets(window)
    existing_validator(window)
    require(window.get("contract_version") == "ecg_signal_inference/1.0.0", "e5c_window_contract")
    identity, channel, clock = window["identity"], window["channel"], window["timebase"]
    require(identity.get("source_type") == "annotated_reference", "e5c_only_mitbih_mlii")
    start, end = window["start_tick"], window["end_tick"]
    require(type(start) is int and type(end) is int and start >= 0 and start % 3600 == 0
            and end - start == 3600, "e5c_only_10_10_support")
    require(channel.get("name") == "MLII" and channel.get("unit") == "mV"
            and channel.get("channel_id") == window["channel_ref"] == "MLII"
            and type(channel.get("index")) is int and clock.get("ticks_per_second") == 360
            and clock.get("grid_origin_tick") == 0 and clock.get("uniform_period_ticks") == 1,
            "e5c_physical_profile")
    samples = window["samples"]
    indices = list(range(start, end))
    require(window.get("raw_sample_count") == 3600 and window.get("prepared_sample_count") == 3600
            and len(samples["values"]) == 3600 and samples.get("source_indices") == indices
            and samples.get("time_ticks") == indices, "e5c_original_ticks")
    policy = window.get("window_policy", {})
    require(policy.get("duration_ticks") == 3600 and policy.get("stride_ticks") == 3600,
            "e5c_temporal_policy")
    require(window.get("preparation_ref") is None and window.get("representation_ref") is None,
            "e5c_requires_raw_signal")
    return {key: window[key] for key in BINDING}


def read_native_support(root, window):
    """Decode verified immutable copies, so WFDB cannot follow a substituted path."""
    from .mitbih_library import read_authority, validate_request
    import numpy as np
    import wfdb
    validate_window(window)
    ctx, grant, authority_hash = read_authority(root)
    rid, start, end = window["identity"]["record_id"], window["start_tick"], window["end_tick"]
    request = {"record_id": rid, "channel": window["channel"]["index"],
               "start_tick": start, "count": end - start, "annotations": False}
    record, _ = validate_request(request, grant, ctx["catalog"])
    require(window["identity"].get("group_id") == record["group_id"]
            and window.get("split") == record["split"], "e5c_subject_or_split")
    selected = next(c for c in record["channels"] if c["index"] == request["channel"])
    require(selected["name"] == "MLII" and selected["unit"] == "mV", "e5c_channel_index")
    require(window.get("raw_ref") in (None, "sha256:" + record["source_sha256"]["dat"]), "e5c_raw_reference")
    relative = ctx["catalog"]["raw_relative_path"]
    blobs = {ext: read_pinned(root, f"{relative}/{rid}.{ext}", record["source_sha256"][ext],
                             1950000 if ext == "dat" else 100000) for ext in ("hea", "dat")}
    with tempfile.TemporaryDirectory(prefix="e5c-verified-support-") as directory:
        for ext, blob in blobs.items():
            (Path(directory) / f"{rid}.{ext}").write_bytes(blob)
        base = str(Path(directory) / rid)
        header = wfdb.rdheader(base)
        require(header.fs == 360 and header.sig_len == record["samples_per_channel"]
                and header.n_sig == 2 and header.file_name == [rid + ".dat"] * 2, "e5c_header")
        for ch in record["channels"]:
            i = ch["index"]
            require(header.sig_name[i] == ch["name"] and header.units[i] == ch["unit"]
                    and header.fmt[i] == "212" and header.adc_gain[i] == ch["gain"]
                    and header.baseline[i] == ch["baseline"], "e5c_header_channel")
        values = wfdb.rdrecord(base, sampfrom=start, sampto=end, channels=[selected["index"]],
                               physical=True, return_res=64).p_signal[:, 0]
    require(np.array_equal(values, np.asarray(window["X"], dtype=np.float64))
            and np.isfinite(values).all(), "e5c_physical_amplitudes_mismatch")
    return values, {"record_id": rid, "start_tick": start, "end_tick": end,
        "catalog_sha256": ctx["catalogHash"], "authority_sha256": authority_hash,
        "hea_sha256": record["source_sha256"]["hea"], "dat_sha256": record["source_sha256"]["dat"],
        "raw_sha256": sha(np.asarray(values, dtype="<f8").tobytes()), "annotations_read": False}


def native_prediction(logits, scores):
    """Argmax LOGITS, not rounded softmax; ties in logits retain class N."""
    require(isinstance(logits, list) and len(logits) == 2
            and all(type(v) in (float, int) and math.isfinite(v) for v in logits), "e5c_logits")
    require(isinstance(scores, list) and len(scores) == 2
            and all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 for v in scores), "e5c_scores")
    return "AFIB" if logits[1] > logits[0] else "N"


def save_receipt(root, session_id, operation_id, value):
    """Exclusive private receipt, using pinned parents for both creation and write."""
    require(SAFE_ID.fullmatch(session_id) and SAFE_ID.fullmatch(operation_id), "e5c_receipt_identity")
    root = Path(root).absolute()
    relative = f"{STOP_DIRECTORY}/{session_id}/receipts/{operation_id}.json"
    parents, descriptor = [], None
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    try:
        parent = os.open(root.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        parents.append(parent)
        for part in root.parts[1:]:
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            parents.append(parent)
        for part in relative.split("/")[:-1]:
            try:
                os.mkdir(part, 0o700, dir_fd=parent)
            except FileExistsError:
                pass
            parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            parents.append(parent)
        filename = relative.split("/")[-1]
        descriptor = os.open(filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        with os.fdopen(descriptor, "wb", closefd=False) as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        os.fsync(parent)
    finally:
        if descriptor is not None:
            os.close(descriptor)
        for parent in reversed(parents):
            os.close(parent)
    return {"receipt_ref": relative, "sha256": sha(raw)}


class CommitteeResident:
    def __init__(self, root, policy_path=POLICY_PATH, policy_sha256=POLICY_SHA256, *, native_budget=True):
        self.root = Path(root).absolute()
        require(policy_path == POLICY_PATH and policy_sha256 == POLICY_SHA256, "e5c_unapproved_policy")
        self.policy = strict_json(read_pinned(self.root, policy_path, policy_sha256, 200000))
        require(self.policy["schema"] == "e5c_committee_policy/1" and self.policy["policy_id"] == POLICY_ID
                and self.policy["expert_order"] == list(EXPERTS) and self.policy["fit_participants"] == list(P)
                and self.policy["v3_threshold"] == V3_THRESHOLD and self.policy["calibration"] is None,
                "e5c_policy_contract")
        self.checkpoints = [c for e in self.policy["experts"] for c in e["checkpoints"]]
        require(len(self.checkpoints) == 6 and len({c["sha256"] for c in self.checkpoints}) == 6, "e5c_duplicate_checkpoint")
        self.authority_hashes = {POLICY_PATH: POLICY_SHA256,
            **self.policy["model_metadata_hashes"], **{c["path"]: c["sha256"] for c in self.checkpoints}}
        blobs = {relative: read_pinned(self.root, relative, expected) for relative, expected in self.authority_hashes.items()}
        # No torch import, checkpoint deserialization or model constructor before gates.
        import numpy as np
        import torch
        from .fcn_model import FCN, validate_normalizer
        from .own_model import OwnRhythmNet
        from .own_preparation import preparation_hash
        from .sequence_models import build_model
        from .e5c_budget import from_environment
        started = time.perf_counter()
        self.np, self.torch = np, torch
        self.budget = from_environment() if native_budget else None
        torch.set_num_threads(2)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.set_float32_matmul_precision("highest")
        self.normalizer = strict_json(blobs[self.policy["normalizer_path"]])
        validate_normalizer(self.normalizer)
        tcn_config = strict_json(blobs[self.policy["tcn_config_path"]])
        self.models, self.original_states, self.seen = {}, {}, set()
        for member in self.checkpoints:
            key = member["id"]
            checkpoint = torch.load(io.BytesIO(blobs[member["path"]]), map_location="cpu", weights_only=True)
            if key.startswith(("C1_", "C2_")):
                configuration, seed = key.split("_")
                require(checkpoint.get("schema") == "own_nafib_checkpoint/1.0.0"
                        and checkpoint.get("configuration") == configuration and checkpoint.get("seed") == int(seed)
                        and checkpoint.get("preparation_sha256") == preparation_hash(), "e5c_own_checkpoint_metadata")
                model = OwnRhythmNet(configuration)
            elif key == "FCN_42":
                require(checkpoint.get("normalizer") == self.normalizer and checkpoint.get("epoch") == 14,
                        "e5c_fcn_checkpoint_metadata")
                model = FCN()
            else:
                require(checkpoint.get("family") == "TCN" and checkpoint.get("fixture") is False
                        and checkpoint.get("architecture") == tcn_config["architecture"]
                        and checkpoint.get("config_hash") == tcn_config["config_hash"]
                        and checkpoint.get("window_samples") == 3600, "e5c_tcn_checkpoint_metadata")
                model = build_model(tcn_config)
            state = checkpoint.get("state_dict")
            require(isinstance(state, dict) and all(isinstance(v, torch.Tensor) and torch.isfinite(v).all()
                    and (not v.is_floating_point() or v.dtype == torch.float32) for v in state.values()), "e5c_state_dict")
            model.load_state_dict(state, strict=True)
            model.to(device="cpu", dtype=torch.float32).eval().requires_grad_(False)
            self.models[key] = model
            self.original_states[key] = {k: v.clone() for k, v in model.state_dict().items()}
        self.load_seconds = time.perf_counter() - started

    def prepare(self, values, window, physical_metadata=None):
        from .own_preparation import prepare_mitbih
        from .fcn_model import normalize_windows
        if physical_metadata is None:
            own = prepare_mitbih(values, window_start_tick=window["start_tick"], source_id=window["source_ref"],
                signal_epoch_id=window["signal_epoch_id"], clock_id=window["clock_id"], data_complete_until_tick=window["end_tick"])
        else:
            # Same frozen C1/C2 filter and normalizer, with an honest source
            # receipt instead of pretending the device was native MLII/360 Hz.
            from .own_preparation import _finish
            own = _finish(self.np.asarray(values, dtype=self.np.float64), dict(physical_metadata))
        raw = self.np.asarray(values, dtype=self.np.float64).reshape(1, 3600, 1)
        arrays = {"own": self.np.array(own.tensor[None, ...], copy=True),
                  "FCN_42": normalize_windows(raw, self.normalizer),
                  "TCN": self.np.ascontiguousarray(raw.astype(self.np.float32))}
        metadata = {"own": {"version": own.metadata["preparation_version"], "sha256": own.metadata["preparation_sha256"]},
            "FCN_42": {"version": "train_global_zscore_v1", "sha256": self.policy["model_metadata_hashes"][self.policy["normalizer_path"]]},
            "TCN": {"version": "identity_mV_float32", "sha256": digest({"version": "identity_mV_float32", "samples": 3600})}}
        for key, value in arrays.items():
            require(value.shape == (1, 3600, 1) and value.dtype == self.np.float32 and self.np.isfinite(value).all(), "e5c_prepared_tensor")
            metadata[key]["tensor_sha256"] = sha(value.astype("<f4").tobytes())
        return arrays, metadata

    def check_stop(self, session_id, stop_path):
        expected = str(Path(STOP_DIRECTORY) / session_id / "STOP")
        require(stop_path is None or stop_path == expected, "e5c_stop_path")
        path = self.root
        for component in expected.split("/"):
            path /= component
            require(not path.is_symlink(), "e5c_stop_symlink")
        if path.exists():
            raise InterruptedError("e5c_session_stopped")

    def check_authority(self):
        for relative, expected in self.authority_hashes.items():
            read_pinned(self.root, relative, expected)

    def expert_outputs(self, member_results, preparation):
        experts = []
        for expert in self.policy["experts"]:
            key = expert["id"]
            children = [r for r in member_results if r["id"] in {c["id"] for c in expert["checkpoints"]}]
            complete = len(children) == len(expert["checkpoints"])
            native_score, vote = None, None
            if complete and key == "V3":
                native_score = math.fsum(c["scores"][1] for c in children) / 3.0
                vote = "AFIB" if native_score > V3_THRESHOLD else "N"
            elif complete:
                native_score = children[0]["scores"][1]
                vote = native_prediction(children[0]["logits"], children[0]["scores"])
            adapter = "own" if key in ("V3", "C2_42") else key
            experts.append({"id": key, "family": expert["family"], "checkpoint_sha256s": [c["sha256"] for c in expert["checkpoints"]],
                "preparation_ref": expert["preparation"], "preparation_sha256": sha(expert["preparation"].encode()),
                "tensor_preparation_ref": preparation[adapter]["version"], "tensor_preparation_sha256": preparation[adapter]["sha256"],
                "tensor_sha256": preparation[adapter]["tensor_sha256"], "native_score": native_score,
                "native_logits": children[0]["logits"] if complete and key != "V3" else None,
                "vote": vote, "weight": expert["weight"], "status": "available" if complete else "unavailable", "members": children,
                "contribution_AFIB": None if not complete else expert["weight"] if vote == "AFIB" else 0.0,
                "contribution_N": None if not complete else expert["weight"] if vote == "N" else 0.0,
                "timings": {"model_seconds": math.fsum(c["seconds"] for c in children)}})
        return experts

    def predict(self, window, session_id, request_id, stop_path=None, *, device=False):
        require(isinstance(session_id, str) and SAFE_ID.fullmatch(session_id)
                and isinstance(request_id, str) and SAFE_ID.fullmatch(request_id), "e5c_request_identity")
        require((session_id, request_id) not in self.seen, "e5c_duplicate_request")
        self.check_stop(session_id, stop_path)
        if not device:
            binding = validate_window(window)
        self.check_authority()
        started = time.perf_counter()
        if device:
            from .e5d_device import read_admission, adapt_window
            from .e5d_budget import from_environment
            admission = read_admission(self.root, window)
            raw, source_receipt = adapt_window(window, admission)
            binding = {key: window[key] for key in BINDING}
            policy_id, policy_hash = admission["policy_id"], admission["policy_sha256"]
            if not hasattr(self, "device_budget"):
                self.device_budget = from_environment(self.root)
            budget = self.device_budget
        else:
            raw, source_receipt = read_native_support(self.root, window)
            policy_id, policy_hash, budget = POLICY_ID, POLICY_SHA256, self.budget
        source_seconds = time.perf_counter() - started
        stamp = time.perf_counter()
        arrays, preparation = self.prepare(raw, window, source_receipt) if device else self.prepare(raw, window)
        preparation_seconds = time.perf_counter() - stamp
        self.check_stop(session_id, stop_path)
        operation_id = ("e5d-" if device else "e5c-") + sha((session_id + "\0" + request_id).encode())
        metadata = {"session_id": session_id, "request_id": request_id, "policy_sha256": policy_hash,
                    "record_id": window["identity"].get("record_id"), "start_tick": window["start_tick"], "end_tick": window["end_tick"]}
        if device:
            metadata.update({key: window[key] for key in ("source_ref", "signal_epoch_id", "clock_id", "channel_ref")})
            metadata.update(raw_sha256=source_receipt["raw_sha256"], profile_sha256=source_receipt["profile_sha256"])
        if budget is not None:
            budget.reserve(operation_id, metadata, [c["sha256"] for c in self.checkpoints])
        try:
            reservation = save_receipt(self.root, session_id, operation_id + "-reservation",
                {"schema": "e5d_execution_reservation/1" if device else "e5c_execution_reservation/1", "operation_id": operation_id,
                 "metadata": metadata, "checkpoint_sha256s": [c["sha256"] for c in self.checkpoints],
                 "status": "RESERVED"})
        except Exception:
            if budget is not None:
                budget.finish(operation_id, "FAILED")
            raise
        self.seen.add((session_id, request_id))
        member_results, experts, attempted, status, error = [], [], 0, "FAILED", None
        try:
            for member in self.checkpoints:
                self.check_stop(session_id, stop_path)
                key = member["id"]
                read_pinned(self.root, member["path"], member["sha256"])
                model = self.models[key]
                require(not model.training and all(self.torch.equal(v, model.state_dict()[k])
                    for k, v in self.original_states[key].items()), "e5c_model_state_changed")
                adapter = "own" if key.startswith(("C1_", "C2_")) else key
                tensor = self.torch.from_numpy(arrays[adapter].copy())
                before = tensor.clone()
                if budget is not None:
                    budget.invoking_member(operation_id, member["sha256"])
                attempted += 1
                stamp = time.perf_counter()
                with self.torch.inference_mode():
                    logits = model(tensor)
                    scores = self.torch.softmax(logits, dim=1)
                seconds = time.perf_counter() - stamp
                require(logits.shape == (1, 2) and self.torch.isfinite(logits).all()
                        and self.torch.isfinite(scores).all() and self.torch.equal(before, tensor)
                        and all(self.torch.equal(v, model.state_dict()[k]) for k, v in self.original_states[key].items()), "e5c_output_or_state")
                member_results.append({"id": key, "checkpoint_sha256": member["sha256"],
                    "logits": logits[0].tolist(), "scores": scores[0].tolist(),
                    "tensor_sha256": preparation[adapter]["tensor_sha256"], "seconds": seconds})
            experts = self.expert_outputs(member_results, preparation)
            self.check_stop(session_id, stop_path)
            self.check_authority()
            if device:
                current = read_admission(self.root, window)
                require(current["policy_sha256"] == policy_hash, "e5d_authority_changed")
            decision = combine_votes({e["id"]: e["vote"] for e in experts}, self.policy["weights"])
            status = "COMPLETED"
        except Exception as exception:
            error = str(exception)
            status = "CANCELLED" if isinstance(exception, InterruptedError) else "FAILED"
            experts = self.expert_outputs(member_results, preparation)
            if all(e["status"] == "available" for e in experts):
                # Authority/STOP failure after the last forward invalidates all
                # opinions for publication, while raw outputs remain in receipt.
                for expert in experts:
                    expert.update(status="unavailable", vote=None, native_score=None,
                                  native_logits=None, contribution_AFIB=None, contribution_N=None)
            decision = combine_votes({e["id"]: e["vote"] for e in experts}, self.policy["weights"])
            decision.update(status="unavailable", reason=error, predicted_class=None)
        finally:
            if budget is not None:
                budget.finish(operation_id, status)
        timing = {"source_verification_seconds": source_seconds, "preparation_seconds": preparation_seconds,
                  "model_seconds": math.fsum(c["seconds"] for c in member_results), "total_seconds": time.perf_counter() - started}
        timing["total_ms"] = timing["total_seconds"] * 1000
        receipt = {"schema": "e5d_execution_receipt/1" if device else "e5c_execution_receipt/1", "operation_id": operation_id, "status": status,
            "session_id": session_id, "request_id": request_id, "binding": binding,
            "policy_id": policy_id, "policy_sha256": policy_hash,
            "checkpoint_forwards": attempted, "checkpoint_calls_attempted": attempted, "checkpoint_calls_reserved": 6,
            "budget_protocol_sha256": budget.protocol_sha256 if budget is not None else None,
            "reservation": reservation,
            "member_results": member_results, "source": source_receipt, "experts": experts,
            "result": decision, "timings": timing, "error": error}
        receipt_identity = save_receipt(self.root, session_id, operation_id, receipt)
        return {"status": "COMPLETED" if status == "COMPLETED" else "UNAVAILABLE", "error": error,
            "policy_id": policy_id, "policy_sha256": policy_hash, "session_id": session_id, "request_id": request_id,
            "binding": binding, "experts": experts,
            "result": {k: decision[k] for k in ("status", "reason", "predicted_class", "afib_mass", "n_mass")},
            "opinions": decision["opinions"], "disagreement": decision["disagreement"],
            "execution_receipt": {**receipt_identity, "operation_id": operation_id, "status": status,
                "checkpoint_forwards": attempted,
                "checkpoint_calls_attempted": attempted, "checkpoint_calls_reserved": 6,
                "budget_protocol_sha256": budget.protocol_sha256 if budget is not None else None,
                "member_results": member_results, "source": source_receipt},
            "timings": timing,
            "attribution": "atribución no calculada", "expert_review": "revisión experta pendiente"}


def main():
    resident = None
    for line in sys.stdin:
        try:
            require(len(line) <= 2 * 1024 * 1024, "e5c_request_size")
            request = strict_json(line)
            if request.get("op") == "inspect_device_source":
                from .e5d_device import read_admission
                admitted = read_admission(request["repo_root"], request["source"])
                result = {key: admitted[key] for key in ("binding", "registry_sha256", "profile_sha256", "policy_id", "policy_sha256")}
                result.update(admitted=True, forwards=0)
            elif request.get("op") == "load_device":
                from .e5d_device import read_admission
                from .e5d_budget import from_environment
                admitted = read_admission(request["repo_root"], request["scope"])
                require(request.get("device_policy_sha256") == admitted["policy_sha256"], "e5d_load_policy")
                # Mandatory independent budget, even when the resident native
                # models were already loaded for another source. No warmup.
                device_budget = from_environment(request["repo_root"])
                if resident is None:
                    resident = CommitteeResident(request["repo_root"], request.get("policy_path", POLICY_PATH), request.get("policy_sha256", POLICY_SHA256), native_budget=False)
                require(resident.root == Path(request["repo_root"]).absolute(), "e5d_resident_root")
                resident.device_budget = device_budget
                result = {"loaded": True, "forwards": 0, "policy_id": admitted["policy_id"],
                          "policy_sha256": admitted["policy_sha256"], "members_loaded": 6, "load_seconds": resident.load_seconds}
            elif request.get("op") == "load":
                require(resident is None, "e5c_already_loaded")
                resident = CommitteeResident(request["repo_root"], request.get("policy_path", POLICY_PATH), request.get("policy_sha256", POLICY_SHA256))
                result = {"loaded": True, "forwards": 0, "policy_id": POLICY_ID, "policy_sha256": POLICY_SHA256,
                          "members_loaded": 6, "load_seconds": resident.load_seconds}
            elif request.get("op") == "predict_device":
                require(resident is not None, "e5c_not_prepared")
                result = resident.predict(request["window"], request["session_id"], request["request_id"], request.get("stop_path"), device=True)
            elif request.get("op") == "predict":
                require(resident is not None, "e5c_not_prepared")
                result = resident.predict(request["window"], request["session_id"], request["request_id"], request.get("stop_path"))
            else:
                raise ValueError("e5c_unknown_operation")
            print(json.dumps({"ok": True, "result": result}, ensure_ascii=False, allow_nan=False), flush=True)
        except Exception as exception:
            print(json.dumps({"ok": False, "error": str(exception)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
