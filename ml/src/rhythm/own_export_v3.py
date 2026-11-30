"""Create a new local academic operational package; never alter scientific v3.

Metadata-only export: no Torch, weights, signal arrays or archived predictions.
The caller's Prompt05 authority is prospective. Historical FP_TARGET_NOT_MET
and selected_policy=null are preserved, not promoted to scientific approval.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from .own_worker import read_file, sha
from .own_worker_v3 import (CAMPAIGN, MODEL_ID, VERSION, SERVICE_REVISION, MODEL_DIRECTORY,
    SELECTED, POLICY, REQUIRED_IMPLEMENTATION, scientific_metadata, ensemble_digest,
    make_policy, validate_manifest, check_stop)
from .own_sessions_v3 import canonical


def _exclusive(path, content):
    """Publish complete bytes atomically without replacing any existing file."""
    path = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".v3-export-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        os.unlink(temporary)


def export(root):
    root = Path(root).resolve(); check_stop(root)
    config, members, origin, scientific = scientific_metadata(root)
    implementation = {path: sha(read_file(root, path)) for path in sorted(REQUIRED_IMPLEMENTATION)}
    manifest = {"schema": "own_nafib_selected/3.0.0", "model_id": MODEL_ID, "model_version": VERSION,
        "service_revision": SERVICE_REVISION, "campaign_id": CAMPAIGN, "members": members,
        "preparation": config["preparation"], "scientific_origin": scientific, "checkpoint_origin": origin,
        "authorized": True, "experimental": True, "clinical_validated": False, "test_executed": False,
        "device_efficacy": "NOT_EVALUABLE", "scientific_freeze": "FREEZE_BLOCKED",
        "academic_D02": "PENDING_ACADEMIC_SCOPE_RESOLUTION", "source_profiles": ["mitbih_mlii", "device_adc"],
        "implementation": implementation,
        "operational_scope": "Prospective Prompt05 local academic integration and explicit sessions; no clinical or scientific promotion"}
    manifest["ensemble_sha256"] = ensemble_digest(manifest)
    policy = make_policy(manifest["ensemble_sha256"], manifest["preparation"]["sha256"])
    policy_bytes = (canonical(policy) + "\n").encode("ascii")
    manifest["decision_policy"] = {"path": POLICY, "id": policy["policy_id"],
        "sha256": policy["sha256"], "artifact_sha256": sha(policy_bytes)}
    manifest_bytes = (canonical(manifest) + "\n").encode("ascii")
    # Exclusive directory is an enduring attempt marker: no resetting/replacing.
    parent = root
    for part in Path(MODEL_DIRECTORY).parts[:-1]:
        parent /= part
        if parent.is_symlink():
            raise ValueError("own_v3_export_symlink")
        parent.mkdir(exist_ok=True)
    destination = root / MODEL_DIRECTORY
    destination.mkdir(mode=0o700, exist_ok=False)
    _exclusive(destination / "decision-policy.json", policy_bytes)
    _exclusive(destination / "selected.json", manifest_bytes)
    # Check all bindings without reading trained weights. The resident verifies
    # actual weight bytes and checkpoint metadata before acknowledging load.
    validate_manifest(root, SELECTED, sha(manifest_bytes), weights=False)
    return {"manifest_path": SELECTED, "manifest_sha256": sha(manifest_bytes),
        "ensemble_sha256": manifest["ensemble_sha256"], "decision_policy": manifest["decision_policy"],
        "weights_loaded": False, "new_forwards": 0, "historical_status": "FP_TARGET_NOT_MET"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    print(json.dumps(export(args.root), indent=2))


if __name__ == "__main__":
    main()
