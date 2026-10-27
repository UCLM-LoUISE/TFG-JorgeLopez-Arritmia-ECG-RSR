"""Private resident CPU FCN worker for #142; importing performs no I/O or torch import.

Only the local Node executor supplies configuration paths and consumed reservation
keys. Neither catalog/health queries nor model loading perform a forward. All
metadata remains outside FCN.forward's sole amplitude tensor argument.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
from pathlib import Path
import sys
import time
from datetime import datetime, timezone

SCHEMA = "issue142_fcn_operational/1.0.0"
POLICY = "rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731"
REAL_HASHES = {"checkpoint": "ec14c35675bf5ebd5200d21bdc93820a1e3b1f28b2a557a86f867bdd431cfff5",
               "transform": "57fb8b4f120fe290ddb1f3198dd875ed2960c7d9862780c2d8cb2c2b710fb4d4",
               "executed_config": "860668abf62374acaf857366ee8658decdb2193c390f9841cdb7e61a0de91ef2"}
REAL_RECIPE_HASH = "e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241"
RUNTIME_FILES = ("ml/src/rhythm/fcn_model.py", "ml/src/rhythm/web_fcn_worker.py",
                 "backend/src/research/fcnExecutor.js", "backend/src/research/artifactRegistry.js",
                 "backend/src/research/equivalenceCoordinator.js", "backend/src/research/researchService.js",
                 "ml/src/rhythm/web_fcn_inputs.py", "ml/src/rhythm/web_replay_bridge.py")
PROFILE = {"channel": "MLII", "unit": "mV", "fs_hz": 360, "shape": [1, 3600, 1], "class_order": ["N", "AFIB"]}
BINDING = ("window_id", "record_id", "split", "source_ref", "clock_id", "signal_epoch_id", "start_tick", "end_tick", "x_sha256", "tensor_sha256")
SCIENTIFIC_AUTHORITY = "scientific_freeze/1.0.0"
TECHNICAL_AUTHORITY = "engineering_equivalence/1.0.0"
TECHNICAL_CAMPAIGN = "issue142-real-c142-fcn42-epoch14-v1"
SUBJECT_PATHS = {"academic_manifest": "docs/ml/issue_139_finalistas_estabilidad_freeze.md",
                 "temporal_policy": "docs/architecture/temporal_policy_10s_nonoverlap_v1.md"}
TECHNICAL_LIMITS = {"device": "cpu", "precision": "float32", "batch": 1, "threads": 4,
                    "max_forwards": 8, "routes": ["offline", "web"], "tolerances": {"atol": 0, "rtol": 0}}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate_json_key")
            out[key] = value
        return out
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def safe_path(root, value, *, exists=True):
    root = Path(root).resolve(strict=True)
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve(strict=exists)
    if not resolved.is_relative_to(root) or resolved == root:
        raise PermissionError("path_outside_allowed_root")
    # Reject symlink components even when their resolved destination is internal.
    relative = path.absolute().relative_to(root)
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise PermissionError("symlink_not_allowed")
    return resolved


def read_pinned(root, path, digest, *, private=False, maximum=16 * 1024 * 1024):
    target = safe_path(root, path)
    stat = target.stat()
    if not target.is_file() or stat.st_size > maximum or (private and stat.st_mode & 0o077):
        raise PermissionError("private_file_required")
    data = target.read_bytes()
    if sha(data) != digest:
        raise ValueError("artifact_hash_mismatch")
    return data


def _authority_profile(manifest):
    profile = manifest.get("authority_profile", SCIENTIFIC_AUTHORITY)
    if profile not in (SCIENTIFIC_AUTHORITY, TECHNICAL_AUTHORITY):
        raise PermissionError("authority_profile_invalid")
    return profile


def _subject(root, key, document_sha256):
    document = read_pinned(root, SUBJECT_PATHS[key], document_sha256, maximum=4 * 1024 * 1024).decode()
    candidates = []
    for block in re.findall(r"```json\s*\n(.*?)\n```", document, re.S):
        value = strict_json(block)
        if ((key == "academic_manifest" and value.get("issue") == 139 and value.get("proposed_schema_label") == "rhythm_freeze_draft/1.0.0")
                or (key == "temporal_policy" and value.get("temporal_policy_id") == "rhythm_nonoverlap_10s")):
            candidates.append((block, value))
    if len(candidates) != 1:
        raise ValueError("scientific_subject_not_identified")
    block, subject = candidates[0]
    canonical = json.dumps(subject, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return subject, sha((canonical if key == "temporal_policy" else block).encode())


def _selected_artifact(subject, manifest):
    selected = subject.get("limited_author_decisions", {})
    artifact = subject.get("artifact", {}).get("selected_checkpoint", {})
    transform = subject.get("preparation", {}).get("normalizer", {})
    recipe = subject.get("recipe", {})
    if (subject.get("scenario") != "A" or selected.get("selected_attempt") != "issue123_fcn_screening_01"
            or selected.get("selected_seed") != 42 or selected.get("selected_checkpoint_epoch") != 14
            or selected.get("refit") != "NO_REFIT_THIS_VERSION"
            or artifact.get("path") != manifest["paths"]["checkpoint"] or artifact.get("sha256") != REAL_HASHES["checkpoint"]
            or transform.get("path") != manifest["paths"]["transform"] or transform.get("sha256") != REAL_HASHES["transform"]
            or recipe.get("executed_config", {}).get("path") != manifest["paths"]["executed_config"]
            or recipe.get("executed_config", {}).get("sha256") != REAL_HASHES["executed_config"]
            or recipe.get("source_config", {}).get("sha256") != REAL_RECIPE_HASH
            or recipe.get("seed") != 42 or recipe.get("checkpoint_epoch") != 14):
        raise ValueError("academic_operational_mapping_mismatch")


def _same_json(left, right):
    """JSON equality with booleans distinct from numeric values, as in Node."""
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_same_json(left[k], right[k]) for k in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_same_json(a, b) for a, b in zip(left, right))
    if type(left) is bool or type(right) is bool:
        return type(left) is type(right) and left == right
    return left == right


def _utc_timestamp(value):
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value) is None:
        raise PermissionError("technical_scope_invalid")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PermissionError("technical_scope_invalid") from exc


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate_authority_scope(root, manifest, grant, now=None):
    """Validate separate technical admission; it is never an inference GO or freeze."""
    if _authority_profile(manifest) == SCIENTIFIC_AUTHORITY:
        return validate_scientific_approvals(root, manifest)
    if any(key in manifest for key in ("approvals", "academic_resolution", "academic_dependency_applicable", "freeze_decision")):
        raise PermissionError("technical_scope_invalid")
    ref = manifest.get("technical_scope", {})
    scope = strict_json(read_pinned(root, ref.get("path", ""), ref.get("sha256", ""), private=True))
    expected = {"schema": "issue142_engineering_equivalence_scope/1.0.0", "approved": True,
                "revoked": False, "execution_authorized": False, "allows_scientific_promotion": False,
                "decision": "APPROVE_TECHNICAL_SCOPE_SEPARATION", "purpose": "BOUNDED_SOFTWARE_EQUIVALENCE_ONLY",
                "campaign_id": TECHNICAL_CAMPAIGN, "model_id": "fcn-wang-seed42",
                "model_version": "issue123_fcn_screening_01", "seed": 42, "checkpoint_epoch": 14,
                "refit": "NO_REFIT_THIS_VERSION", "academic_scope_status": "PENDING_ACADEMIC_SCOPE_RESOLUTION",
                "scientific_freeze_status": "FREEZE_BLOCKED", "rf_g1g2_status": "NOT_PERFORMED/BLOCKED",
                "incremental_rr_status": "PENDING", "limits": TECHNICAL_LIMITS}
    if (not isinstance(scope, dict) or not all(_same_json(scope.get(k), v) for k, v in expected.items())
            or not _nonempty(scope.get("author"))
            or any(k in scope for k in ("freeze_decision", "academic_resolution", "academic_dependency_applicable", "promotion_approved"))
            or grant.get("authorization_id") != TECHNICAL_CAMPAIGN
            or any(not _same_json(manifest.get(k), scope[k]) for k in ("model_id", "model_version", "checkpoint_epoch"))):
        raise PermissionError("technical_scope_invalid")
    now = datetime.now(timezone.utc) if now is None else now
    created, expires = _utc_timestamp(grant.get("created_at")), _utc_timestamp(grant.get("expires_at"))
    expected_grant = {"schema": "issue142_bounded_inference/1.0.0", "approved": True, "revoked": False,
                      "operation": "bounded_fcn_equivalence", "model_id": "fcn-wang-seed42",
                      "model_version": "issue123_fcn_screening_01", "max_forwards": 8,
                      "routes": ["offline", "web"], "tolerances": {"atol": 0, "rtol": 0}}
    if (not all(_same_json(grant.get(k), v) for k, v in expected_grant.items()) or not _nonempty(grant.get("author"))
            or now.tzinfo is None or not created <= now < expires or (expires - created).total_seconds() > 86400
            or _utc_timestamp(scope.get("decided_at")) > created):
        raise PermissionError("technical_scope_invalid")
    d01_ref = scope.get("d01_ref", {})
    d01 = strict_json(read_pinned(root, d01_ref.get("path", ""), d01_ref.get("sha256", ""), private=True))
    if (d01.get("schema") != "issue142_documentary_author_decision_record/1.0.0"
            or d01.get("decision_id") != "H142-D01-MANIFEST-POLICY"
            or d01.get("decision") != "ACCEPTED_FOR_ISSUE142_EXPERIMENTAL_INTEGRATION_ONLY"
            or not _nonempty(d01.get("author")) or d01.get("D02") != "PENDING_ACADEMIC_SCOPE_RESOLUTION"
            or d01.get("operational_authority_created") is not False):
        raise PermissionError("technical_scope_subject_mismatch")
    subjects = scope.get("subjects")
    if not isinstance(subjects, dict) or set(subjects) != set(SUBJECT_PATHS):
        raise PermissionError("technical_scope_subject_mismatch")
    for key, subject_path in SUBJECT_PATHS.items():
        entry = subjects[key]
        if (not isinstance(entry, dict) or set(entry) != {"path", "document_sha256", "object_sha256", "object_hash_algorithm"}
                or not _same_json(entry, {k: d01.get("verified_subjects", {}).get(key, {}).get(k) for k in entry})
                or entry.get("path") != subject_path
                or entry.get("document_sha256") != manifest.get("approved_subjects", {}).get(key)):
            raise PermissionError("technical_scope_subject_mismatch")
        subject, object_sha = _subject(root, key, entry["document_sha256"])
        algorithm = "sha256_canonical_issue120" if key == "temporal_policy" else "sha256_utf8_json_block"
        if entry["object_sha256"] != object_sha or entry["object_hash_algorithm"] != algorithm:
            raise PermissionError("technical_scope_subject_mismatch")
        if key == "temporal_policy":
            if object_sha != POLICY.rsplit(":", 1)[1]:
                raise PermissionError("technical_scope_subject_mismatch")
        else:
            _selected_artifact(subject, manifest)
    windows = scope.get("windows")
    grant_windows = grant.get("windows")
    if (not isinstance(windows, list) or len(windows) != 4
            or any(not isinstance(row, dict) or set(row) != set(BINDING) for row in windows)
            or not isinstance(grant_windows, list) or len(grant_windows) != 4
            or any(not isinstance(row, dict) for row in grant_windows)
            or not _same_json(windows, [{k: row.get(k) for k in BINDING} for row in grant_windows])):
        raise PermissionError("technical_scope_preregistration_mismatch")
    seen, window_ids = set(), set()
    for row in windows:
        pair = (row.get("record_id"), row.get("split"), row.get("start_tick"), row.get("end_tick"))
        if (type(row.get("start_tick")) is not int or type(row.get("end_tick")) is not int
                or pair not in {(r, s, a, a + 3600) for r, s in (("100", "train"), ("203", "validation")) for a in (0, 3600)}
                or pair in seen or row.get("window_id") in window_ids
                or any(not _nonempty(row.get(k)) for k in ("window_id", "source_ref", "clock_id", "signal_epoch_id"))
                or any(not isinstance(row.get(k), str) or re.fullmatch(r"[0-9a-f]{64}", row[k]) is None for k in ("x_sha256", "tensor_sha256"))):
            raise PermissionError("technical_scope_preregistration_mismatch")
        seen.add(pair)
        window_ids.add(row["window_id"])
    pre_ref = scope.get("preregistration_ref", {})
    proposal = strict_json(read_pinned(root, pre_ref.get("path", ""), pre_ref.get("sha256", ""), private=True))
    expected_proposal = {"schema": "issue142_preregistration_proposal/1.0.0", "status": "PREPARED_NOT_APPROVED", "approved": False,
                         "profile": {**PROFILE, "dtype": "float32"}, "device": "cpu", "threads": 4, "batch": 1,
                         "routes": ["offline", "web"], "tolerances": {"atol": 0, "rtol": 0}, "max_total_campaign_forwards": 8}
    model = proposal.get("model", {})
    expected_model = {"selected_attempt": "issue123_fcn_screening_01", "seed": 42, "checkpoint_epoch": 14,
                      "refit": "NO_REFIT_THIS_VERSION", "recipe_sha256": REAL_RECIPE_HASH}
    if (not all(_same_json(proposal.get(k), v) for k, v in expected_proposal.items())
            or not all(_same_json(model.get(k), v) for k, v in expected_model.items())
            or any(model.get("artifact_hashes", {}).get(manifest["paths"][k]) != v for k, v in REAL_HASHES.items())
            or not isinstance(proposal.get("windows"), list) or any(not isinstance(row, dict) for row in proposal["windows"])
            or not _same_json(windows, [{k: row.get(k) for k in BINDING} for row in proposal["windows"]])):
        raise PermissionError("technical_scope_preregistration_mismatch")


def validate_scientific_approvals(root, manifest):
    """Map separate prospective acceptance records to the actual #139/#94 objects.

    Academic object hash covers the literal UTF-8 JSON block (without fences),
    distinct from file bytes and from the canonical temporal policy hash.
    No acceptance record is created here; hashes identify content, not consent.
    """
    if _authority_profile(manifest) != SCIENTIFIC_AUTHORITY:
        raise PermissionError("authority_profile_invalid")
    subjects = {}
    for key, expected_path in SUBJECT_PATHS.items():
        ref = manifest.get("approvals", {}).get(key, {})
        approval = strict_json(read_pinned(root, ref.get("path", ""), ref.get("sha256", ""), private=True))
        if (approval.get("schema") != "issue142_scientific_acceptance/1.0.0" or approval.get("approved") is not True
                or not approval.get("author") or not approval.get("approved_at")
                or approval.get("subject_path") != expected_path
                or approval.get("decision") != {"academic_manifest": "ACCEPT_COMPLETE_MANIFEST", "temporal_policy": "ACCEPT_TEMPORAL_POLICY"}[key]
                or approval.get("subject_sha256") != manifest.get("approved_subjects", {}).get(key)):
            raise PermissionError("scientific_approval_missing")
        subject, object_sha = _subject(root, key, approval["subject_sha256"])
        if key == "temporal_policy":
            if (object_sha != POLICY.rsplit(":", 1)[1]
                    or approval.get("subject_object_sha256") != POLICY.rsplit(":", 1)[1]
                    or approval.get("subject_object_hash_algorithm") != "sha256_canonical_issue120"):
                raise ValueError("temporal_subject_mismatch")
        else:
            if (approval.get("subject_object_sha256") != object_sha
                    or approval.get("subject_object_hash_algorithm") != "sha256_utf8_json_block"
                    or approval.get("freeze_decision") != "APPROVED"):
                raise ValueError("academic_subject_mismatch")
            _selected_artifact(subject, manifest)
            subjects["academic_object_sha256"] = object_sha
    ref = manifest.get("academic_resolution", {})
    resolution = strict_json(read_pinned(root, ref.get("path", ""), ref.get("sha256", ""), private=True))
    if (resolution.get("schema") != "issue142_academic_applicability/1.0.0" or not resolution.get("author")
            or not resolution.get("decided_at") or not resolution.get("rationale")
            or resolution.get("academic_object_sha256") != subjects["academic_object_sha256"]
            or resolution.get("decision") not in ("NOT_APPLICABLE", "REQUIREMENT_SATISFIED")
            or not isinstance(resolution.get("evidence"), list) or not resolution["evidence"]):
        raise PermissionError("academic_dependency_not_resolved")
    for evidence in resolution["evidence"]:
        read_pinned(root, evidence.get("path", ""), evidence.get("sha256", ""), maximum=4 * 1024 * 1024)


def validate_configuration(root, config_path, *, fixture_only=False):
    """Validate every authority before any torch import or checkpoint deserialization."""
    config_file = safe_path(root, config_path)
    if config_file.stat().st_mode & 0o077 or config_file.stat().st_size > 65536:
        raise PermissionError("private_config_required")
    config = strict_json(config_file.read_bytes())
    if config.get("schema") != "issue142_fcn_executor_config/1.0.0":
        raise ValueError("executor_config_schema")
    manifest = strict_json(read_pinned(root, config["manifest_path"], config["manifest_sha256"], private=True))
    grant = strict_json(read_pinned(root, config["authorization_path"], config["authorization_sha256"], private=True))
    if manifest.get("schema") != SCHEMA or manifest.get("approved") is not True or manifest.get("profile") != PROFILE:
        raise PermissionError("manifest_or_profile_not_approved")
    if manifest.get("temporal_policy_ref") != POLICY or manifest.get("checkpoint_epoch") != 14:
        raise ValueError("recipe_identity_mismatch")
    kind = manifest.get("kind")
    if kind not in ("fixture", "real") or fixture_only != (kind == "fixture"):
        raise PermissionError("fixture_real_boundary")
    if kind == "real":
        if (manifest.get("model_id") != "fcn-wang-seed42"
                or manifest.get("model_version") != "issue123_fcn_screening_01"
                or manifest.get("hashes") != REAL_HASHES):
            raise PermissionError("historical_selection_mismatch")
        base = "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/"
        if manifest.get("paths") != {"checkpoint": base + "checkpoint.pt", "transform": base + "transform.json", "executed_config": base + "executed_config.json"}:
            raise PermissionError("historical_paths_mismatch")
        if manifest.get("recipe_sha256") != REAL_RECIPE_HASH or set(manifest.get("runtime_sources", {})) != set(RUNTIME_FILES):
            raise PermissionError("frozen_recipe_or_runtime_missing")
        for source in RUNTIME_FILES:
            read_pinned(root, source, manifest["runtime_sources"][source])
        validate_authority_scope(root, manifest, grant)
    now = datetime.now(timezone.utc)
    def date(value):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if (grant.get("schema") != "issue142_bounded_inference/1.0.0" or grant.get("approved") is not True or grant.get("revoked") is True
            or grant.get("operation") != "bounded_fcn_equivalence" or not grant.get("author")
            or not isinstance(grant.get("authorization_id"), str) or not grant["authorization_id"]
            or grant.get("manifest_sha256") != config["manifest_sha256"]
            or grant.get("model_id") != manifest["model_id"] or grant.get("model_version") != manifest["model_version"]
            or grant.get("max_forwards") != 8 or grant.get("routes") != ["offline", "web"]
            or grant.get("tolerances") != {"atol": 0, "rtol": 0}
            or date(grant["created_at"]) > now or date(grant["expires_at"]) <= now
            or (date(grant["expires_at"]) - date(grant["created_at"])).total_seconds() > 86400):
        raise PermissionError("inference_authorization_invalid")
    windows = grant.get("windows")
    if not isinstance(windows, list) or len(windows) != 4:
        raise ValueError("four_fixed_windows_required")
    seen, window_ids = set(), set()
    for window in windows:
        pair = (window.get("record_id"), window.get("split"), window.get("start_tick"), window.get("end_tick"))
        if (type(window.get("start_tick")) is not int or type(window.get("end_tick")) is not int
                or pair not in {(r, s, a, a + 3600) for r, s in (("100", "train"), ("203", "validation")) for a in (0, 3600)}
                or pair in seen or window.get("window_id") in window_ids or any(window.get(k) is None for k in BINDING)):
            raise PermissionError("window_scope_invalid")
        if any(not isinstance(window[k], str) or not window[k] for k in ("window_id", "source_ref", "clock_id", "signal_epoch_id")):
            raise ValueError("window_identity_missing")
        if any(not isinstance(window[k], str) or len(window[k]) != 64 or any(c not in "0123456789abcdef" for c in window[k]) for k in ("x_sha256", "tensor_sha256")):
            raise ValueError("window_hash_invalid")
        seen.add(pair)
        window_ids.add(window["window_id"])
    state_dir = safe_path(root, config["state_dir"], exists=False)
    if kind == "real" and state_dir != Path(root).resolve() / "ml/reports/rhythm_v1/issue142_private" / ("fcn-operations-" + sha(grant["authorization_id"].encode())):
        raise PermissionError("state_root_invalid")
    blobs = {name: read_pinned(root, manifest["paths"][name], manifest["hashes"][name]) for name in REAL_HASHES}
    recipe_path = "ml/configs/rhythm_v1/fcn_inicial_v1.json" if kind == "real" else manifest["recipe_path"]
    recipe = strict_json(read_pinned(root, recipe_path, manifest["recipe_sha256"]))
    executed = strict_json(blobs["executed_config"])
    if executed.get("design") != recipe or executed.get("batch") not in (16, 8, 4) or recipe.get("seed") != 42:
        raise ValueError("executed_recipe_mismatch")
    return config, manifest, grant, blobs, state_dir


class ResidentFcn:
    def __init__(self, root, config_path, *, fixture_only=False):
        self.root, self.config_path, self.fixture_only = root, config_path, fixture_only
        start = time.perf_counter()
        self.config, self.manifest, self.grant, blobs, self.state_dir = validate_configuration(root, config_path, fixture_only=fixture_only)
        self.io_seconds = time.perf_counter() - start
        # No importing torch, CUDA probing or deserialization before all gates.
        import numpy as np
        import torch
        from rhythm.fcn_model import FCN, normalize_windows, predict_from_logits, validate_normalizer
        self.np, self.torch = np, torch
        self.normalize_windows, self.predict_from_logits = normalize_windows, predict_from_logits
        torch.set_num_threads(4)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.set_float32_matmul_precision("highest")
        self.normalizer = strict_json(blobs["transform"])
        validate_normalizer(self.normalizer)
        start = time.perf_counter()
        checkpoint = torch.load(io.BytesIO(blobs["checkpoint"]), map_location="cpu", weights_only=True)
        if (not isinstance(checkpoint, dict) or set(checkpoint) != {"state_dict", "normalizer", "class_weights", "epoch"}
                or checkpoint["normalizer"] != self.normalizer or checkpoint["epoch"] != self.manifest["checkpoint_epoch"]):
            raise ValueError("checkpoint_metadata_mismatch")
        if (not isinstance(checkpoint["class_weights"], list) or len(checkpoint["class_weights"]) != 2
                or any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in checkpoint["class_weights"])
                or not isinstance(checkpoint["state_dict"], dict)
                or any(not isinstance(t, torch.Tensor) or (t.is_floating_point() and t.dtype != torch.float32)
                       for t in checkpoint["state_dict"].values())):
            raise ValueError("checkpoint_tensor_metadata_mismatch")
        self.model = FCN()
        self.model.load_state_dict(checkpoint["state_dict"], strict=True)
        self.model.to(device="cpu", dtype=torch.float32).eval()
        self.model.requires_grad_(False)
        if any(not torch.isfinite(t).all().item() for t in self.model.state_dict().values()):
            raise ValueError("checkpoint_nonfinite")
        self.state = {k: v.clone() for k, v in self.model.state_dict().items()}
        self.load_seconds = time.perf_counter() - start
        self.seen = set()

    def predict(self, request):
        # Revalidate current disk authority and artifact hashes before every call;
        # expired or revoked grants cannot authorize a resident model or cache hit.
        config, manifest, grant, _, state_dir = validate_configuration(self.root, self.config_path, fixture_only=self.fixture_only)
        if config != self.config or manifest != self.manifest or grant != self.grant:
            raise PermissionError("authority_changed")
        key, token = request.get("key"), request.get("token")
        if (not isinstance(key, str) or len(key) != 64 or any(c not in "0123456789abcdef" for c in key)
                or key in self.seen or request.get("route") not in grant["routes"]):
            raise PermissionError("invalid_or_repeated_consumption_key")
        ledger = strict_json(read_pinned(self.root, state_dir / "state.json", request["state_sha256"], private=True))
        reservation = ledger.get("operations", {}).get(key)
        if (ledger.get("authorization_sha256") != config["authorization_sha256"] or ledger.get("stopped") is not False
                or len(ledger["operations"]) > 8 or not reservation or reservation.get("status") != "RESERVED"
                or reservation.get("token") != token or reservation.get("route") != request["route"]
                or reservation.get("binding") != request.get("binding")):
            raise PermissionError("persistent_reservation_required")
        binding = request["binding"]
        if not any(all(binding.get(k) == row[k] for k in BINDING) for row in grant["windows"]):
            raise PermissionError("window_scope_mismatch")
        values = request.get("X")
        if (not isinstance(values, list) or len(values) != 3600
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in values)):
            raise ValueError("invalid_amplitude_tensor")
        raw = self.np.asarray(values, dtype="<f8").reshape(1, 3600, 1)
        if sha(raw.tobytes(order="C")) != binding["x_sha256"]:
            raise ValueError("input_hash_mismatch")
        start = time.perf_counter()
        tensor_array = self.normalize_windows(raw, self.normalizer)
        tensor_hash = sha(tensor_array.astype("<f4", copy=False).tobytes(order="C"))
        if tensor_hash != binding["tensor_sha256"]:
            raise ValueError("prepared_tensor_hash_mismatch")
        tensor = self.torch.from_numpy(tensor_array)
        preparation_seconds = time.perf_counter() - start
        # Separate irreversible claim prevents direct RPC replay, even in another
        # worker after process restart. Claims remain after errors or cancellation.
        if (state_dir / "STOP_REQUESTED.json").exists():
            raise PermissionError("fcn_campaign_stopped")
        claim = state_dir / f"forward-{key}.claim"
        fd = os.open(claim, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(token)
            stream.flush()
            os.fsync(stream.fileno())
        self.seen.add(key)
        start = time.perf_counter()
        with self.torch.inference_mode():
            logits = self.model(tensor)  # sole predictor input; no sidecar metadata
            classes, scores = self.predict_from_logits(logits)
        inference_seconds = time.perf_counter() - start
        if any(not self.torch.equal(self.state[k], v) for k, v in self.model.state_dict().items()):
            raise ValueError("model_state_changed")
        output = scores.tolist()[0]
        if len(output) != 2 or any(not math.isfinite(v) or v < 0 or v > 1 for v in output):
            raise ValueError("invalid_model_output")
        return {"status": "COMPLETED", "model_id": manifest["model_id"], "model_version": manifest["model_version"],
                "checkpoint_sha256": manifest["hashes"]["checkpoint"], "class_order": ["N", "AFIB"],
                "predicted_class": ["N", "AFIB"][int(classes[0])], "scores": output, "logits": logits.tolist()[0], "binding": binding,
                "tensor_sha256": tensor_hash, "route": request["route"], "device": "cpu", "precision": "float32",
                "threads": 4, "batch": 1, "batchnorm_unchanged": True,
                "timing": {"preparation_seconds": preparation_seconds, "resident_inference_seconds": inference_seconds},
                "clinical_confidence": False}


def main():
    resident = None
    for line in sys.stdin:
        try:
            if len(line) > 512000:
                raise ValueError("worker_request_too_large")
            message = strict_json(line)
            operation = message.get("op")
            if operation == "load" and resident is None:
                resident = ResidentFcn(message["repo_root"], message["config_path"], fixture_only=message.get("fixture_only", False))
                result = {"loaded": True, "forwards": 0, "io_seconds": resident.io_seconds, "load_seconds": resident.load_seconds}
            elif operation == "predict" and resident is not None:
                result = resident.predict(message)
            elif operation == "close":
                break
            else:
                raise ValueError("worker_operation_invalid")
            print(json.dumps({"ok": True, "result": result}, allow_nan=False), flush=True)
        except Exception as error:
            # No private paths, amplitude values or arbitrary repr in IPC errors.
            code = str(error) if str(error).replace("_", "").isalnum() else type(error).__name__
            print(json.dumps({"ok": False, "error": code}), flush=True)
            if resident is not None:
                break  # an execution error is terminal; no automatic retry


if __name__ == "__main__":
    main()
