"""Bounded #142 inputs: manufactured CPU fixtures and independent offline reads.

Importing this module opens no signal, checkpoint or permission. ``manufacture``
creates unmistakably artificial zero weights without fitting or forwarding.
``offline`` validates all authority first, reads the original adapter input and
prepares its tensor numerically; it never constructs/deserializes a model.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time

import numpy as np

from rhythm import mitbih_replay as replay
from rhythm import web_replay_bridge as bridge
from rhythm.web_fcn_worker import PROFILE, POLICY, safe_path, strict_json, validate_configuration

NAMESPACE = "issue142-artificial-equivalence-v1"
RECORDS = {"100": "train", "203": "validation"}
SAMPLES = 9000
RECIPE = {"seed": 42, "fixture_only": True}
GENERATION = "binary-ramp-64-plus-window-offset/1.0.0"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(root, relative, value):
    target = safe_path(root, relative, exists=False)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, allow_nan=False).encode()
    with target.open("xb") as stream:
        target.chmod(0o600)
        stream.write(data)
    return digest(data)


def normalizer():
    # Manufactured constants, NOT statistics learned from any dataset.
    return {"method": "train_global_zscore_v1", "mu": 0, "sigma": 1, "n": 3600,
            "window_count": 1, "window_samples": 3600, "ddof": 0, "epsilon": 1e-8,
            "dtype_accumulation": "float64", "dtype_output": "float32"}


def prepare_tensor(values, transform):
    """Exact #123 NumPy formula, kept torch-free for pre-forward input auditing.

    Parity with fcn_model.normalize_windows is tested against nontrivial frozen
    transforms. No statistic is fitted and no extra field enters the tensor.
    """
    if not isinstance(transform, dict) or set(transform) != set(normalizer()):
        raise ValueError("normalizer_schema")
    if (transform["method"] != "train_global_zscore_v1" or type(transform["ddof"]) is not int
            or transform["ddof"] != 0 or transform["epsilon"] != 1e-8
            or transform["dtype_accumulation"] != "float64" or transform["dtype_output"] != "float32"
            or any(type(transform[k]) not in (float, int) or not np.isfinite(transform[k]) for k in ("mu", "sigma"))
            or transform["sigma"] <= 0
            or any(type(transform[k]) is not int or transform[k] < 1 for k in ("n", "window_count", "window_samples"))
            or transform["window_samples"] != 3600
            or transform["n"] != transform["window_count"] * transform["window_samples"]):
        raise ValueError("normalizer_contract")
    if (not isinstance(values, list) or len(values) != 3600
            or any(type(v) not in (float, int) or not np.isfinite(v) for v in values)):
        raise ValueError("invalid_input_amplitudes")
    raw = np.asarray(values, dtype="<f8").reshape(1, 3600, 1)
    with np.errstate(over="ignore", invalid="ignore"):
        prepared = ((raw.astype(np.float64, copy=False) - transform["mu"])
                    / max(transform["sigma"], transform["epsilon"])).astype(np.float32)
    if not np.isfinite(prepared).all():
        raise ValueError("nonfinite_prepared_tensor")
    return np.ascontiguousarray(prepared)


def build_fixture(root, directory):
    bundle_root = Path(root) / directory / "bundle"
    bundle_root.mkdir(mode=0o700)
    manifest = {"build_id": "rhythm_development_build_v1", "revision": "1.0.0",
                "identity": {"dataset_id": "mitbih_original", "version": "1.0.0"},
                "records": [], "artifacts": {}, "population": {
                    "train": {"records": ["100"], "groups": ["mitdb_subject_100"]},
                    "validation": {"records": ["203"], "groups": ["mitdb_subject_203"]}}}
    annotations = []
    for rid, split in RECORDS.items():
        record = {"record_id": rid, "group_id": f"mitdb_subject_{rid}", "split": split,
                  "fs_hz": 360, "samples_per_channel": SAMPLES,
                  "channel": {"name": "MLII", "units": "mV", "index": 0, "adc_gain": 200.0, "baseline": 1024},
                  "source_sha256": {f"{rid}.{ext}": digest(f"ARTIFICIAL-EQUIVALENCE-{rid}-{ext}".encode())
                                    for ext in ("hea", "dat", "atr")}}
        manifest["records"].append(record)
        ticks = np.arange(SAMPLES)
        values = ((ticks % 64) / 64 - .5 + np.where((ticks // 3600) % 2 == 0, .25, -.25)).astype("<f8")
        buffer = io.BytesIO()
        np.save(buffer, values, allow_pickle=False)
        manifest["artifacts"][f"signals/{rid}.npy"] = write_new(bundle_root, f"{replay.SIGNAL_BASE}/signals/{rid}.npy", buffer.getvalue())
        annotations.append({**record, "episodes": [
            {"start_sample": 0, "end_sample": 3600, "label": "(N"},
            {"start_sample": 3600, "end_sample": SAMPLES, "label": "(AFIB"}]})
    raw_annotations = "".join(json.dumps(row, sort_keys=True) + "\n" for row in annotations).encode()
    manifest["artifacts"]["intervals.jsonl"] = write_new(bundle_root, f"{replay.SIGNAL_BASE}/intervals.jsonl", raw_annotations)
    pin = write_new(bundle_root, replay.BUILD_MANIFEST, manifest)
    return {"root": f"{directory}/bundle", "manifest_sha256": pin,
            "namespace": NAMESPACE, "records": list(RECORDS), "generation": GENERATION}


def fixture_adapter(root, bundle, rid):
    if (not isinstance(bundle, dict) or bundle.get("namespace") != NAMESPACE
            or bundle.get("records") != list(RECORDS) or bundle.get("generation") != GENERATION
            or rid not in RECORDS):
        raise PermissionError("fixture_bundle_scope")
    location = safe_path(root, bundle["root"], exists=False)
    if not location.is_dir() or not str(location.relative_to(Path(root).resolve())).startswith("private/issue142/artificial-"):
        raise PermissionError("fixture_bundle_root")
    authority = replay._Authority(location, bundle["manifest_sha256"], NAMESPACE, frozenset(RECORDS))
    adapter = replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter)
    adapter._initialize(rid, RECORDS[rid], authority)
    return adapter


def payload_for(adapter, rid):
    payload = bridge.collect(adapter, start_tick=0, count=7201)
    payload["visible_scope"] = {"start_tick": 0, "end_tick": 7200, "ticks_per_second": 360}
    payload["auxiliary_scope"] = {"start_tick": 7200, "end_tick": 7201, "purpose": "causal_boundary"}
    payload["manifest"] = {"id": f"equivalence-{rid}", "label": f"Equivalencia artificial · {rid}",
                           "dataset": NAMESPACE, "version": "1.0.0", "record_id": rid, "split": RECORDS[rid],
                           "artificial": True, "clinical_data": False, "sample_count": 7200,
                           "transport_sample_count": 7201, "auxiliary_sample_count": 1,
                           "generation": GENERATION, "hashes": payload["descriptor"]["provenance"]["artifact_hashes"],
                           "annotation_notice": "Etiquetas fabricadas para comprobar alineación; sin significado clínico.",
                           "scope_notice": "Comprobación artificial: 0–20 s."}
    return payload


def collect_inputs(adapter, rid, transform):
    """Independent adapter reads, never a browser payload or saved web X."""
    descriptor = adapter.describe()
    arrays = {name: [] for name in ("values", "time_ticks", "source_indices")}
    remaining = 7201
    while remaining:
        delivery = adapter.read_chunk(min(remaining, replay.MAX_CHUNK_SAMPLES))
        samples = delivery["signal"]["samples"]
        size = len(samples["values"])
        if not size or size > remaining:
            raise ValueError("offline_source_support")
        for name in arrays:
            arrays[name].extend(samples[name])
        remaining -= size
    if arrays["time_ticks"] != list(range(7201)) or arrays["source_indices"] != list(range(7201)):
        raise ValueError("offline_source_clock")
    source = descriptor["identity"]["source_id"]
    windows = []
    for start in (0, 3600):
        values = arrays["values"][start:start + 3600]
        prepared = prepare_tensor(values, transform)
        ticks = arrays["time_ticks"][start:start + 3600]
        indices = arrays["source_indices"][start:start + 3600]
        windows.append({"record_id": rid, "split": RECORDS[rid], "source_ref": source,
                        "clock_id": descriptor["timebase"]["clock_id"], "signal_epoch_id": descriptor["signal_epoch_id"],
                        "start_tick": start, "end_tick": start + 3600, "X": values,
                        "time_ticks": ticks, "source_indices": indices,
                        "x_sha256": digest(np.asarray(values, dtype="<f8").tobytes()),
                        "tensor_sha256": digest(prepared.astype("<f4", copy=False).tobytes()),
                        "time_ticks_sha256": digest(np.asarray(ticks, dtype="<i8").tobytes()),
                        "source_indices_sha256": digest(np.asarray(indices, dtype="<i8").tobytes()),
                        "shape": [1, 3600, 1], "dtype": "float64", "tensor_dtype": "float32", "profile": PROFILE})
    return windows


def manufacture(root, directory):
    if not isinstance(directory, str) or not re.fullmatch(
            r"private/issue142/(?:artificial-equivalence-v1|artificial-[0-9a-f]{8}-[0-9a-f-]{27})", directory):
        raise PermissionError("artificial_directory_required")
    target = safe_path(root, directory, exists=False)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    target.mkdir(mode=0o700)  # Exclusive: partial/prior campaign is never reset.
    import torch
    from rhythm.fcn_model import FCN
    torch.set_num_threads(4)
    state = FCN().state_dict()
    for name, value in state.items():
        value.zero_()
        if name.endswith("running_var"):
            value.fill_(1)
    transform = normalizer()
    buffer = io.BytesIO()
    torch.save({"state_dict": state, "normalizer": transform, "class_weights": [1, 1], "epoch": 14}, buffer)
    blobs = {"checkpoint": buffer.getvalue(), "transform": json.dumps(transform).encode(),
             "executed_config": json.dumps({"design": RECIPE, "batch": 16}).encode()}
    paths = {key: f"{directory}/{key}.{'pt' if key == 'checkpoint' else 'json'}" for key in blobs}
    pins = {key: write_new(root, paths[key], data) for key, data in blobs.items()}
    recipe_path = f"{directory}/recipe.json"
    bundle = build_fixture(root, directory)
    manifest = {"schema": "issue142_fcn_operational/1.0.0", "kind": "fixture", "approved": True,
                "model_id": "manufactured-fcn", "model_version": NAMESPACE,
                "profile": PROFILE, "temporal_policy_ref": POLICY, "checkpoint_epoch": 14,
                "paths": paths, "hashes": pins, "recipe_path": recipe_path,
                "recipe_sha256": write_new(root, recipe_path, RECIPE), "fixture_bundle": bundle,
                "provenance": {"artificial": True, "clinical_data": False, "weights": "all_zero_except_batchnorm_running_var_one",
                               "normalizer": "manufactured_mu_zero_sigma_one_not_fitted", "training": "NOT_PERFORMED"}}
    sources = [{"record_id": rid, "split": split, "payload": payload_for(fixture_adapter(root, bundle, rid), rid)}
               for rid, split in RECORDS.items()]
    windows = [window for rid in RECORDS for window in collect_inputs(fixture_adapter(root, bundle, rid), rid, transform)]
    return {"manifest": manifest, "sources": sources, "windows": windows,
            "provenance": {"artificial": True, "clinical_data": False, "model_forwards": 0, "training": "NOT_PERFORMED"}}


def offline(root, config_path, *, fixture_only=False):
    begin = time.perf_counter()
    config, manifest, grant, blobs, _ = validate_configuration(root, config_path, fixture_only=fixture_only)
    transform = strict_json(blobs["transform"])
    authorization_seconds = time.perf_counter() - begin
    read_start = time.perf_counter()
    windows = []
    for rid, split in RECORDS.items():
        if fixture_only:
            adapter = fixture_adapter(root, manifest.get("fixture_bundle"), rid)
        else:
            # The existing fixed read grant is checked, never created or renewed.
            read_path = safe_path(root, "private/issue142/replay_development_authorization.json")
            if read_path.stat().st_mode & 0o077:
                raise PermissionError("private_read_grant_required")
            read_grant = strict_json(read_path.read_bytes())
            request = {"mode": "development", "record_id": rid, "split": split,
                       "start_tick": 0, "count": 7201, "authorization": read_grant}
            bridge.validate_development_request(request)
            adapter = replay.MitBihReplayAdapter(rid, split=split)
            for name, pin in adapter._record["source_sha256"].items():
                replay._read_pinned(adapter._authority, f"ml/data/raw/mitbih_original/1.0.0/{name}", pin)
        rows = collect_inputs(adapter, rid, transform)
        if not fixture_only:
            if strict_json(read_path.read_bytes()) != read_grant:
                raise PermissionError("read_authority_changed")
            bridge.validate_development_request(request)
        for row in rows:
            bound = next((item for item in grant["windows"] if item["record_id"] == rid and item["start_tick"] == row["start_tick"]), None)
            if bound is None or any(row[k] != bound[k] for k in (
                    "record_id", "split", "source_ref", "clock_id", "signal_epoch_id", "start_tick", "end_tick", "x_sha256", "tensor_sha256")):
                raise PermissionError("offline_preregistered_input_mismatch")
            row["window_id"] = bound["window_id"]
            row["normalizer_sha256"] = manifest["hashes"]["transform"]
            windows.append(row)
    current = validate_configuration(root, config_path, fixture_only=fixture_only)
    if current[:3] != (config, manifest, grant):
        raise PermissionError("offline_authority_changed")
    return {"windows": windows, "provenance": {"route": "offline", "reader": replay.ADAPTER_REF,
            "artificial": fixture_only, "clinical_data": not fixture_only, "model_forwards": 0,
            "input_origin": "independent_authorized_adapter_reads_no_browser_payload"},
            "timing": {"authorization_io_seconds": authorization_seconds,
                       "input_read_and_preparation_seconds": time.perf_counter() - read_start}}


def dispatch(request, *, root=None):
    root = Path(root or Path(__file__).resolve().parents[3]).resolve(strict=True)
    if request.get("mode") == "manufacture" and set(request) == {"mode", "directory"}:
        return manufacture(root, request["directory"])
    if request.get("mode") == "offline" and set(request) == {"mode", "config_path", "fixture_only"}:
        if type(request["fixture_only"]) is not bool:
            raise PermissionError("fixture_flag_type")
        return offline(root, request["config_path"], fixture_only=request["fixture_only"])
    raise PermissionError("input_operation_not_allowed")


if __name__ == "__main__":
    try:
        request = strict_json(sys.stdin.read(65537))
        print(json.dumps(dispatch(request), allow_nan=False, separators=(",", ":")))
    except Exception as error:
        # Never print paths, source values or sensitive exception reprs.
        code = str(error) if str(error).replace("_", "").isalnum() else type(error).__name__
        print(json.dumps({"error": "fcn_inputs_rejected", "reason": code}))
        sys.exit(1)
