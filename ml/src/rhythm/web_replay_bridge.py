"""#142 managed, bounded transport through the authentic #125 adapter.

Fixture data are arithmetic test values, never clinical ECG. The versioned
recipe regenerates its small bundle in a private temporary directory; no user
needs a /tmp file. Production mode accepts only server-checked development
record/split pairs; no paths, ZIP extraction or reserved-test readers.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from rhythm import mitbih_replay as replay

FIXTURE_NAMESPACE = "issue142-artificial-reference-v1"
FIXTURE_COUNT = 9000
READ_RECORDS = {"100": "train", "203": "validation"}


def validate_development_request(request, *, now=None):
    """Independent fail-closed guard before the authentic adapter opens data."""
    if set(request) != {"mode", "record_id", "split", "start_tick", "count", "authorization"}:
        raise PermissionError("Unsupported development request.")
    grant = request["authorization"]
    required = {"approved", "operation", "build_sha256", "author", "authorization_id",
                "issued_at", "expires_at", "revoked", "records"}
    if not isinstance(grant, dict) or set(grant) != required:
        raise PermissionError("Explicit development Replay authority is missing.")
    try:
        issued = datetime.fromisoformat(grant["issued_at"].replace("Z", "+00:00"))
        expiry = datetime.fromisoformat(grant["expires_at"].replace("Z", "+00:00"))
        current = now or datetime.now(timezone.utc)
        dates_valid = (issued.utcoffset().total_seconds() == 0 and expiry.utcoffset().total_seconds() == 0
                       and issued <= current < expiry and (expiry - issued).total_seconds() == 86400)
    except (ValueError, TypeError, AttributeError):
        dates_valid = False
    rows = grant["records"]
    expected_rows = [{"record_id": rid, "split": split, "start_tick": 0, "end_tick": 7201,
                      "visible_end_tick": 7200, "auxiliary_purpose": "causal_boundary"}
                     for rid, split in READ_RECORDS.items()]
    if (grant["approved"] is not True or grant["revoked"] is not False or not dates_valid
            or grant["operation"] != "replay_development" or grant["build_sha256"] != replay.BUILD_SHA
            or not isinstance(grant["author"], str) or not grant["author"].strip()
            or not isinstance(grant["authorization_id"], str) or not grant["authorization_id"].strip()
            or rows != expected_rows or request["split"] != READ_RECORDS.get(request["record_id"])
            or type(request["start_tick"]) is not int or request["start_tick"] != 0
            or type(request["count"]) is not int or request["count"] != 7201):
        raise PermissionError("Development Replay authority or scope rejected.")
    replay._authorize(request["record_id"], request["split"])
    return grant


def development_reference(request):
    grant = validate_development_request(request)
    adapter = replay.MitBihReplayAdapter(request["record_id"], split=request["split"])
    # Constructor has checked membership, manifest and source profile before
    # any amplitudes. Verify only this record's canonical originals, no variants.
    for name, expected in adapter._record["source_sha256"].items():
        replay._read_pinned(adapter._authority, f"ml/data/raw/mitbih_original/1.0.0/{name}", expected)
    result = collect(adapter, start_tick=0, count=7201)
    # Only intersecting original rhythm intervals are transported; endpoints
    # retain their original clock rather than falsely claiming EOF at 20 s.
    result["annotations"]["intervals"] = [row for row in result["annotations"]["intervals"]
                                         if row["start_tick"] < 7200 and row["end_tick"] > 0]
    result["visible_scope"] = {"start_tick": 0, "end_tick": 7200, "ticks_per_second": 360}
    result["auxiliary_scope"] = {"start_tick": 7200, "end_tick": 7201, "purpose": "causal_boundary"}
    result["manifest"] = {
        "id": f"development-{request['record_id']}", "label": f"MIT-BIH · registro {request['record_id']} · primeros 20 s",
        "dataset": "mitbih_original", "version": "1.0.0", "record_id": request["record_id"],
        "split": request["split"], "artificial": False, "sample_count": 7200, "transport_sample_count": 7201,
        "auxiliary_sample_count": 1, "expires_at": grant["expires_at"],
        "hashes": result["descriptor"]["provenance"]["artifact_hashes"],
        "annotation_notice": "Anotación original MIT-BIH, separada del análisis del modelo.",
        "scope_notice": "Fragmento autorizado: 0–20 s. No es el final del registro.",
        "physical_read": "Verificación de originales y array completo solo del registro solicitado; anotaciones de desarrollo compartidas."
    }
    # Permission may expire during hashing/transport. Node also re-reads its
    # private file after the subprocess and rejects revocation/replacement.
    validate_development_request(request)
    return result


def build_fixture(root):
    root = Path(root)
    base = root / replay.SIGNAL_BASE
    (base / "signals").mkdir(parents=True)
    manifest_path = root / replay.BUILD_MANIFEST
    manifest_path.parent.mkdir(parents=True)
    manifest = {"build_id": "rhythm_development_build_v1", "revision": "1.0.0",
                "identity": {"dataset_id": "mitbih_original", "version": "1.0.0"},
                "records": [], "artifacts": {}, "population": {
                    "train": {"records": ["201", "202"], "groups": ["mitdb_subject_201_202"]},
                    "validation": {"records": [], "groups": []}}}
    annotations = []
    for rid in ("201", "202"):
        record = {"record_id": rid, "group_id": "mitdb_subject_201_202", "split": "train",
                  "fs_hz": 360, "samples_per_channel": FIXTURE_COUNT,
                  "channel": {"name": "MLII", "units": "mV", "index": 0,
                              "adc_gain": 200.0, "baseline": 1024},
                  "source_sha256": {f"{rid}.{ext}": hashlib.sha256(
                      f"ARTIFICIAL-142-{rid}-{ext}".encode()).hexdigest()
                                    for ext in ("hea", "dat", "atr")}}
        manifest["records"].append(record)
        # Exactly representable binary fractions, independent of labels and ids.
        indices = np.arange(FIXTURE_COUNT)
        values = ((indices % 64) / 64 - .5 + np.where((indices // 3600) % 2 == 0, .25, -.25)).astype("<f8")
        signal_path = base / f"signals/{rid}.npy"
        with signal_path.open("wb") as stream:
            np.save(stream, values, allow_pickle=False)
        manifest["artifacts"][f"signals/{rid}.npy"] = hashlib.sha256(signal_path.read_bytes()).hexdigest()
        annotations.append({**record, "episodes": [
            {"start_sample": 0, "end_sample": 3600, "label": "(N"},
            {"start_sample": 3600, "end_sample": 7200, "label": "(AFIB"},
            {"start_sample": 7200, "end_sample": 8100, "label": "(N"},
            {"start_sample": 8100, "end_sample": FIXTURE_COUNT, "label": "(VT"}]})
    annotation_path = base / "intervals.jsonl"
    annotation_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in annotations), encoding="utf-8")
    manifest["artifacts"]["intervals.jsonl"] = hashlib.sha256(annotation_path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    authority = replay._Authority(root, hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                                  FIXTURE_NAMESPACE, frozenset(("201", "202")))
    return authority


def collect(adapter, *, start_tick=0, count=FIXTURE_COUNT):
    """Read bounded pages, never per animation frame; original provenance retained."""
    if type(start_tick) is not int or start_tick < 0 or type(count) is not int or not 1 <= count <= FIXTURE_COUNT:
        raise ValueError("Bounded transport requires integer start and 1..9000 samples.")
    descriptor = adapter.describe()
    if start_tick + count > descriptor["source_end_tick"]:
        raise ValueError("Requested transport exceeds original source support.")
    if start_tick:
        adapter.seek(start_tick)
    remaining, fragments = count, []
    while remaining:
        chunk = adapter.read_chunk(min(remaining, replay.MAX_CHUNK_SAMPLES))
        fragments.append(chunk)
        remaining -= len(chunk["signal"]["samples"]["values"])
    return {"kind": "reference", "descriptor": descriptor,
            "annotations": adapter.read_annotations(), "fragments": fragments}


def artificial_reference(record_id):
    if record_id not in ("201", "202"):
        raise PermissionError("Unknown artificial reference.")
    with tempfile.TemporaryDirectory(prefix="ecg-artificial-reference-") as root:
        authority = build_fixture(root)
        adapter = replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter)
        adapter._initialize(record_id, "train", authority)
        result = collect(adapter)
        result["manifest"] = {
            "id": f"reference-{record_id}",
            "label": "Referencia artificial A · MLII/mV" if record_id == "201" else "Referencia artificial B · reloj independiente",
            "dataset": FIXTURE_NAMESPACE, "version": "1.0.0",
            "artificial": True, "clinical_data": False, "sample_count": FIXTURE_COUNT,
            "generation": "(i % 64)/64 - 0.5 + (floor(i/3600)%2 ? -0.25 : 0.25)",
            "hashes": result["descriptor"]["provenance"]["artifact_hashes"],
            "annotation_notice": "Etiquetas artificiales para alineación; no diagnóstico."}
        return result


def dispatch(request):
    if request.get("mode") == "fixture" and set(request) == {"mode", "record_id"}:
        return artificial_reference(request["record_id"])
    if request.get("mode") == "development":
        return development_reference(request)
    raise PermissionError("Operation not allowed.")


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.read(65537))
        result = dispatch(request)
        print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    except Exception as error:
        # Never print absolute paths, source values or private details.
        print(json.dumps({"error": "replay_bridge_rejected", "type": type(error).__name__}))
        sys.exit(1)
