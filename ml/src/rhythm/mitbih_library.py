"""Read-only, bounded original-WFDB library. No models, ledger or scientific GO.

CLI reads its own private authority; it never trusts an HTTP-supplied grant.
Catalog metadata are public. Real signals/annotations require separate scopes.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = "backend/src/research/mitbihCatalog.json"
CATALOG_SHA = "c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52"
GRANT_PATH = "private/mitbih-library/authorization.json"
RUNTIME_PATHS = ["backend/src/research/libraryAuthority.js", "backend/src/research/mitbihLibrary.js",
                 "ml/src/rhythm/mitbih_library.py", "ml/src/rhythm/mitbih_replay.py", "ml/src/data/audit_mitbih_original.py", "backend/src/research/researchRouter.js"]


def reject(code):
    raise PermissionError(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                reject("INVALID_AUTHORITY")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs, parse_constant=lambda _: reject("INVALID_AUTHORITY"))


def safe_path(root, relative, private=False):
    if not isinstance(relative, str) or relative.startswith("/") or "\\" in relative or any(p in ("", ".", "..") for p in relative.split("/")):
        reject("PATH_REJECTED")
    root = Path(root).absolute()
    target = root / relative
    for current in [*reversed(target.parents), target]:
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or not (stat.S_ISREG(info.st_mode) if current == target else stat.S_ISDIR(info.st_mode)):
            reject("PATH_REJECTED")
        if private and (current == root / "private" or (root / "private") in current.parents):
            if stat.S_IMODE(info.st_mode) != (0o600 if current == target else 0o700) or info.st_uid != os.getuid():
                reject("PERMISSIONS_REJECTED")
    return target


def read_checked(root, relative, maximum, private=False):
    target = safe_path(root, relative, private)
    before = target.stat()
    if before.st_size > maximum:
        reject("FILE_LIMIT")
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            reject("INTEGRITY_CHANGED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(maximum + 1)
        after = os.fstat(fd)
        current = safe_path(root, relative, private).stat()
        if len(data) > maximum or len(data) != before.st_size or (before.st_mtime_ns, before.st_ctime_ns) != (after.st_mtime_ns, after.st_ctime_ns) or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino):
            reject("INTEGRITY_CHANGED")
        return data
    finally:
        os.close(fd)


def context(root):
    data = read_checked(root, CATALOG_PATH, 100000)
    if digest(data) != CATALOG_SHA:
        reject("CATALOG_CHANGED")
    catalog = strict_json(data)
    if digest(read_checked(root, "ml/data/splits/mitbih_original/rhythm_protocol_v1.json", 500000)) != catalog["split_sha256"]:
        reject("SPLIT_CHANGED")
    runtime = digest(":".join(digest(read_checked(root, p, 250000)) for p in RUNTIME_PATHS).encode())
    return {"catalog": catalog, "catalogHash": digest(data), "runtime": runtime}


def exact(value, fields):
    return isinstance(value, dict) and set(value) == set(fields.split())


def validate_grant(g, ctx, now=None):
    if not exact(g, "schema authorization_id author purpose approved revoked issued_at expires_at catalog_sha256 runtime_sha256 records") or g["schema"] != "mitbih_reference_library_view/1.0.0" or g["purpose"] != "development_visualization_only" or g["approved"] is not True or type(g["revoked"]) is not bool or not isinstance(g["author"], str) or not g["author"].strip() or len(g["author"]) > 200 or re.search(r"[\x00-\x1f\x7f]", g["author"]) or not isinstance(g["authorization_id"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", g["authorization_id"]) or g["catalog_sha256"] != ctx["catalogHash"] or g["runtime_sha256"] != ctx["runtime"]:
        reject("INVALID_AUTHORITY")
    if g["revoked"]:
        reject("REVOKED")
    def instant(value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
            reject("INVALID_AUTHORITY")
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    start, end = instant(g["issued_at"]), instant(g["expires_at"])
    current = now or datetime.now(timezone.utc)
    if not 0 < (end - start).total_seconds() <= 86400:
        reject("INVALID_AUTHORITY")
    if current < start:
        reject("NOT_YET_VALID")
    if current >= end:
        reject("EXPIRED")
    if not isinstance(g["records"], list) or not 1 <= len(g["records"]) <= 36:
        reject("INVALID_AUTHORITY")
    records = {r["record_id"]: r for r in ctx["catalog"]["records"]}
    seen = set()
    for row in g["records"]:
        if not exact(row, "record_id split channels start_tick end_tick amplitudes annotations"):
            reject("SCOPE_REJECTED")
        record = records.get(row["record_id"]) if isinstance(row["record_id"], str) else None
        if not record or record["split"] not in ("train", "validation") or row["split"] != record["split"] or row["record_id"] in seen or not isinstance(row["channels"], list) or not 1 <= len(row["channels"]) <= 2 or any(type(c) is not int or c not in [ch["index"] for ch in record["channels"]] for c in row["channels"]) or len(set(row["channels"])) != len(row["channels"]) or type(row["start_tick"]) is not int or type(row["end_tick"]) is not int or not 0 <= row["start_tick"] < row["end_tick"] <= record["samples_per_channel"] or type(row["amplitudes"]) is not bool or type(row["annotations"]) is not bool or not (row["amplitudes"] or row["annotations"]):
            reject("SCOPE_REJECTED")
        seen.add(row["record_id"])
    return g


def validate_request(q, grant, catalog):
    if not exact(q, "record_id channel start_tick count annotations"):
        reject("INVALID_REQUEST")
    record = next((r for r in catalog["records"] if r["record_id"] == q["record_id"]), None)
    row = next((r for r in grant["records"] if r["record_id"] == q["record_id"]), None)
    if not record or record["split"] not in ("train", "validation") or not row or not row["amplitudes"] or type(q["channel"]) is not int or q["channel"] not in row["channels"] or type(q["start_tick"]) is not int or type(q["count"]) is not int or not 1 <= q["count"] <= 7200 or not row["start_tick"] <= q["start_tick"] < q["start_tick"] + q["count"] <= row["end_tick"] or type(q["annotations"]) is not bool or q["annotations"] and not row["annotations"]:
        reject("SCOPE_REJECTED")
    return record, row


def read_authority(root):
    if os.environ.get("ECG_ISOLATED_TEST") == "true":
        reject("ISOLATED_FIXTURE_ONLY")
    ctx = context(root)
    grant = {"schema": "mitbih_local_development_view/1.0.0", "catalog_sha256": ctx["catalogHash"], "expires_at": None,
             "records": [{"record_id": r["record_id"], "split": r["split"], "channels": [c["index"] for c in r["channels"]],
                          "start_tick": 0, "end_tick": r["samples_per_channel"], "amplitudes": True, "annotations": True}
                         for r in ctx["catalog"]["records"] if r["split"] in ("train", "validation")]}
    return ctx, grant, digest((json.dumps(grant, sort_keys=True) + ctx["runtime"]).encode())


def read_page(root, request, catalog, grant):
    # Shared across visual reader and demo worker; immutable named inode, never
    # unlinked while another process might hold it. No scientific state touched.
    import fcntl
    validate_request(request, grant, catalog)
    name = f"/tmp/mitbih-reader-{os.getuid()}-{digest(str(Path(root).absolute()).encode())[:16]}.lock"
    fd = os.open(name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600 or not stat.S_ISREG(info.st_mode):
            reject("READER_LOCK_PERMISSIONS")
        fcntl.flock(fd, fcntl.LOCK_EX)
        return _read_page(root, request, catalog, grant)
    finally:
        os.close(fd)


def _read_page(root, request, catalog, grant):
    """WFDB performs signed fmt212 + physical conversion; no second decoder.

    Hashing reads the requested record's complete original files, bounded to
    1.95 MB DAT. Only the requested signal range/channel is decoded. This is
    range decoding, NOT streaming of only the authorized bytes from disk.
    """
    started = time.perf_counter()
    integrity_seconds = 0.0
    bytes_hashed = 0
    record, scope = validate_request(request, grant, catalog)
    # Heavy imports happen only after guards. Never import torch or any model.
    import numpy as np
    import wfdb
    from rhythm import mitbih_replay as adapter
    from data.audit_mitbih_original import rhythm_episodes
    rid, start, count = request["record_id"], request["start_tick"], request["count"]
    end = start + count
    raw = catalog["raw_relative_path"]
    extensions = ["hea", "dat"] + (["atr"] if request["annotations"] else [])
    def verify():
        nonlocal integrity_seconds, bytes_hashed
        stamp = time.perf_counter()
        for ext in extensions:
            data = read_checked(root, f"{raw}/{rid}.{ext}", 1950000 if ext == "dat" else 100000)
            bytes_hashed += len(data)
            if digest(data) != record["source_sha256"][ext]:
                reject("SOURCE_CHANGED")
        integrity_seconds += time.perf_counter() - stamp
    verify()
    base = str(Path(root) / raw / rid)
    header = wfdb.rdheader(base)
    if header.fs != record["fs_hz"] or header.sig_len != record["samples_per_channel"] or header.n_sig != 2 or header.file_name != [rid + ".dat"] * 2:
        reject("HEADER_CHANGED")
    for ch in record["channels"]:
        i = ch["index"]
        if header.sig_name[i] != ch["name"] or header.fmt[i] != '212' or header.adc_gain[i] != ch["gain"] or header.baseline[i] != ch["baseline"] or header.units[i] != ch["unit"]:
            reject("HEADER_CHANGED")
    selected = record["channels"][request["channel"]]
    values = wfdb.rdrecord(base, sampfrom=start, sampto=end, channels=[selected["index"]], physical=True, return_res=64).p_signal[:, 0]
    values = [float(v) if np.isfinite(v) else None for v in values]
    source = f"mitbih_original/1.0.0/{rid}"
    descriptor = {"identity": {"source_type": "annotated_reference", "source_id": source, "record_id": rid, "group_id": adapter._group(rid)},
                  "signal_epoch_id": source + "/epoch/0", "split": record["split"], "source_end_tick": record["samples_per_channel"],
                  "channel": {"channel_id": selected["name"], "name": selected["name"], "lead": selected["name"], "unit": "mV", "index": selected["index"]},
                  "timebase": {"clock_id": source + "/clock/source-index", "ticks_per_second": 360, "grid_origin_tick": 0, "uniform_period_ticks": 1, "resolution_ticks": 1, "timestamp_origin": "uniform_source_reconstructed"},
                  "nominal_sampling_rate_hz": 360, "raw_ref": "sha256:" + record["source_sha256"]["dat"],
                  "provenance": {"adapter_ref": "mitbih_library_view/1.0.0", "continuity_ref": adapter.ADAPTER_REF, "source_sha256": record["source_sha256"], "catalog_sha256": grant["catalog_sha256"]}}
    indices = list(range(start, end))
    continuity = adapter.assess_continuity(values=values, indices=indices, ticks=indices, source_id=source,
        signal_epoch_id=descriptor["signal_epoch_id"], channel_id=selected["name"], start_of_source=start == 0)
    signal = {**descriptor, "representation": "raw", "processing_ref": None, "samples": {"values": values, "source_indices": indices, "time_ticks": indices.copy()}, "continuity": continuity}
    intervals = None
    if request["annotations"]:
        ann = wfdb.rdann(base, "atr")
        episodes, _ = rhythm_episodes(ann.sample, ann.symbol, ann.aux_note, record["samples_per_channel"])
        intervals = [{"start_tick": max(start, e["start_sample"]), "end_tick": min(end, e["end_sample"]), "label": e["label"]} for e in episodes if e["start_sample"] < end and e["end_sample"] > start]
    verify()  # Detect replacement/mutation during WFDB's own opens before export.
    return {"kind": "library_page", "signal": signal, "annotations": intervals,
            "scope": {"start_tick": scope["start_tick"], "end_tick": scope["end_tick"]},
            "start_tick": start, "end_tick": end, "source_end_tick": record["samples_per_channel"],
            "end_of_page": True, "end_of_scope": end == scope["end_tick"], "end_of_source": end == record["samples_per_channel"],
            "expires_at": grant["expires_at"], "inference_authorized": False, "artificial": False,
            "read_costs": {"wall_seconds": time.perf_counter() - started, "integrity_seconds": integrity_seconds, "bytes_hashed": bytes_hashed}}


def dispatch(request):
    ctx, grant, before = read_authority(ROOT)
    validate_request(request, grant, ctx["catalog"])
    result = read_page(ROOT, request, ctx["catalog"], grant)
    _, _, after = read_authority(ROOT)
    if before != after:
        reject("AUTHORITY_CHANGED")
    return result


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(4097)
        if len(data) > 4096:
            reject("REQUEST_LIMIT")
        print(json.dumps(dispatch(strict_json(data)), allow_nan=False, separators=(",", ":")))
    except Exception:
        print('{"code":"LIBRARY_READ_REJECTED"}')
        sys.exit(1)
