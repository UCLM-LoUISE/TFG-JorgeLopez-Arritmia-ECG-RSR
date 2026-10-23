"""#137: proposed scientific recipe, historical provenance and external approvals.

No torch import, CUDA probe, data reader, authorization creation or ledger writer.
Content-bound operator declarations are not cryptographic signatures. Accepting
historical technical coverage and granting one scientific GO are separate acts.
"""
from __future__ import annotations

import ast
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re

from attempt_ledger import AttemptLedger, load_historical_consumption
from evaluation_guards import (CONTRACT_PATH, PREPARATION_REF, SPLIT_SHA,
                               assert_ids, checked_path, digest_json, sha256_file)


CONFIG_PATH = "ml/configs/rhythm_v1/tst_zerveas_screening_v1.json"
HISTORICAL_CONFIG = "ml/configs/rhythm_v1/tst_zerveas_supervised_v1.json"
HISTORICAL_MODEL = "ml/src/rhythm/tst_zerveas_model.py"
HISTORICAL_REPORTS = "ml/reports/rhythm_v1/issue126_tst_resource_smoke_v1"
LIVE_LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
FAMILY = "TST_Zerveas"
CONTRACT_HASH = "87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c"
HISTORICAL_CONFIG_HASH = "f78457ef4e14827df4f744b1eea027a1052c4b531b6b86904b3c60a7cab19dfc"
HISTORICAL_IMPLEMENTATION_HASH = "58bede99ab39a7dd9b04ae7a56c5239c622c346fd8581658565f895012073852"
HISTORICAL_IMPLEMENTATION = {
    HISTORICAL_CONFIG: "1f0d9383ab989ce258c2ff0f62bfe336dcabfc91bd7cfe26cd6b510cc71a8ecb",
    HISTORICAL_MODEL: "7fa8a24c0e13120ab87361d5d75d65348a67548b1d3b8efe5747f184f3fc7c86",
    "ml/src/rhythm/tst_zerveas_smoke.py": "0a30d99bfffa564ea4ac25d078fe34e8496a3f0b2f66264ebdffee8f8a6d0245",
}
HISTORICAL_ANCHORS = {
    "preregistration.json": "a9a8738050770b270f792d554e6148fa09d3fb859a58b3c4a0a35f4cff3c3614",
    "result.json": "9bbe4273d4bd78478f4b3044f3c196082d668f99056ee9a9eb9b10b246250f68",
    "checkpoint.pt": "1424ef3e4c622625e06d2296f247f758e376f42af63f62081e1831a222587ce6",
    "ledger_before.json": "4758f21060713e6da749c9073194de49795719440d972646be8be5e0e668b420",
}
HISTORICAL_LEDGER_AFTER = "b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5"
LOCK_PATH = "ml/requirements-ritmos.lock.txt"
LOCK_SHA256 = "f19c222afa03b19f4665934e50af3524fdf00af0af100921c29c7691164630dd"
SOURCE_VERSIONS = {"python_version": "3.12.3", "cuda_runtime_version": "12.8",
                   "libraries": {"torch": "2.10.0+cu128", "numpy": "2.4.4", "psutil": "7.2.2"}}
SHA = re.compile(r"[0-9a-f]{64}")

# Literal specification pinned by the bytes above; no filesystem/model on import.
ARCHITECTURE = {
    "activation": "gelu", "channels": 1, "d_ff": 128, "d_model": 64,
    "dtype": "float32", "encoder_initialization": "deepcopy_of_one_initialized_block",
    "expected_trainable_parameters": 758274, "ffn_dropout": 0.1,
    "flatten_features": 230400, "head_dim": 16, "heads": 4, "layers": 2,
    "length": 3600, "normalization": "identity_no_amplitude_transform",
    "output_logits": 2, "projection_bias": True, "projection_scale": 8.0,
    "residual_dropout": 0.1, "post_encoder_dropout": 0.1,
    "post_encoder": ["GELU", "Dropout(0.1)", "Flatten(B,L,D)", "Linear"],
    "attention": {"attn_mask": None, "batch_first": True, "dropout": 0.1,
                  "is_causal": False, "key_padding_mask": None, "need_weights": False},
    "batch_norm": {"affine": True, "axis": "B,D,L", "eps": 1e-5,
                   "momentum": 0.1, "track_running_stats": True},
    "positions": {"dropout": 0.1, "high": 0.02, "initialization": "uniform",
                  "kind": "learnable", "low": -0.02, "shape": [1, 3600, 64]},
}
TRAINING = {
    "seed": 42, "batch_size": 1, "optimizer": "AdamW", "learning_rate": 0.001,
    "betas": [0.9, 0.999], "epsilon": 1e-8, "weight_decay": 0.0,
    "foreach": False, "fused": False, "zero_grad_set_to_none": True,
    "max_epochs": 60, "patience": 8, "loss": "CrossEntropyLoss",
    "loss_reduction": "sample_mean_weighted",
    "class_balance": "effective_train_balanced_weights", "shuffle": True,
    "drop_last": False, "scheduler": None, "gradient_clipping": None,
    "checkpoint_metric": "validation_macro_f1", "tie_policy": "first_strict_maximum",
    "num_workers": 0,
}
DETERMINISM = {
    "algorithms": True, "warn_only": False, "amp": False, "tf32": False,
    "cudnn_benchmark": False, "cudnn_deterministic": True,
    "cublas_workspace_config": ":4096:8", "matmul_precision": "highest",
    "mha_fastpath": False, "sdpa": "MATH_ONLY",
}
RESOURCES = {
    "minimum_available_ram_bytes": 4 * 1024**3, "cpu_threads": 4,
    "minimum_free_cuda_bytes": 4 * 1024**3,
    "maximum_wall_seconds": 7200, "maximum_process_rss_bytes": 10 * 1024**3,
    "device": "cuda:0",
}


def config_digest(config):
    return digest_json({key: value for key, value in config.items() if key != "config_hash"})


def proposed_config():
    """One explicit candidate, never an approval or a search space."""
    frozen = {
        "architecture": "#126 configuration architecture; byte-pinned historical source",
        "input": "#92/#103/#104: MLII/mV/360Hz/10s and external identity",
        "seed": "#95 section 9.2; seed 42",
        "stopping": "#95 section 9.2: maximum 60, patience 8, first strict maximum",
        "software_versions": "#126 sealed Python/library/CUDA runtime profile, retained by #137; driver is checked live, not fixed to the repaired historical driver",
        "resources": "S10-03: 4 threads/RAM>=4GiB/RSS<=10GiB/7200s; #135 section 11.3: free VRAM>=4GiB",
    }
    pending = {
        "optimizer": "Same numerical AdamW profile as #126, proposed for science; not inherited approval",
        "batch_size": "1, preserving historical tensor footprint; prolonged training NOT_VERIFIED",
        "loss_balance": "Mean of per-example CE times train-only inverse-frequency weight; divide by sample count, not weight sum, so batch 1 does not cancel the weights",
        "minibatch_order": "Seeded shuffle, no dropped rows, no parallel loading workers",
        "precision_initialization": "Historical FP32/Math/strict flags and fresh seed-42 initialization",
        "scheduler_clipping": "No scheduler, no gradient clipping, no automatic fallback",
        "reload": "Strict model/BN reload for inference, no training resume; classes exact and AFIB scores atol=1e-6, rtol=0",
    }
    config = {
        "schema": "rhythm_tst_screening_candidate/1.0.0", "issue": 137,
        "status": "PROPOSED_PENDING_OPERATOR", "family": FAMILY,
        "configuration_id": "tst_zerveas_mitbih_10s_screening_v1",
        "architecture": deepcopy(ARCHITECTURE), "training": deepcopy(TRAINING),
        "determinism": deepcopy(DETERMINISM), "resources": deepcopy(RESOURCES),
        "source_versions": deepcopy(SOURCE_VERSIONS),
        "input": {"window_samples": 3600, "channels": 1, "dtype": "float32",
                  "source_unit": "mV", "sampling_rate_hz": 360,
                  "preparation": "identity", "split_sha256": SPLIT_SHA,
                  "metadata_inside_x": False},
        "historical": {"attempt_id": "issue126_tst_smoke_01",
                       "configuration_hash": HISTORICAL_CONFIG_HASH,
                       "implementation_hash": HISTORICAL_IMPLEMENTATION_HASH,
                       "checkpoint_initialization": "FORBIDDEN_TECHNICAL_ONLY"},
        "decisions": {
            "frozen": {key: {"status": "FROZEN_BY_SOURCE", "source": value}
                       for key, value in frozen.items()},
            "pending": {key: {"status": "DECISION_PENDING_APPROVAL", "rationale": value}
                        for key, value in pending.items()},
        },
        "approval_policy": {"recipe": "EXTERNAL_CONTENT_BOUND_ACCEPTANCE_REQUIRED",
                            "gate": "GATE_PENDING_POLICY_DECISION",
                            "execution": "INDIVIDUAL_GO_REQUIRED"},
        "invalid_windows": {
            "train": "record_exclusions_and_train_effective_support_or_STOP",
            "validation": "unavailable_with_reason_preserve_full_denominators",
            "reader_integrity_failure": "STOP_NOT_A_SILENT_EXCLUSION",
            "support_gate": {"afib_groups_train": 3, "afib_groups_validation": 2,
                             "minimum_afib_windows_per_group": 2}},
        "population": {"train": {"windows": 4165, "N": 3883, "AFIB": 282, "groups": 27},
                       "validation": {"windows": 1154, "N": 1019, "AFIB": 135, "groups": 8}},
        "reload_tolerance": {"atol": 1e-6, "rtol": 0.0, "classes_exact": True},
        "costs": {"protocol": "#120", "warmups": 10, "fixed_ids": 100, "batch_size": 1},
        "budget": {"screenings": 1, "new_smokes": 0, "retries": 0,
                   "refinements": 0, "qrs": 0},
        "attempt_ids": {"screening": "issue137_tst_screening_01"},
        "paths": {"reports": "ml/reports/rhythm_v1/issue137_tst_zerveas_v1",
                  "models": "ml/models/rhythm_v1/issue137_tst_zerveas_v1"},
    }
    config["config_hash"] = config_digest(config)
    return config


def validate_config(config):
    if not isinstance(config, dict) or digest_json(config) != digest_json(proposed_config()):
        raise ValueError("#137 candidate differs; rehashing does not approve a scientific change.")


def _read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key.")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Non-finite JSON.")))


def _pinned_json(root, relative, expected):
    path = checked_path(root, relative)
    if sha256_file(path) != expected:
        raise ValueError("Historical evidence or authority changed: " + relative)
    return _read_json(path)


def load_config(root):
    if sha256_file(checked_path(root, LOCK_PATH)) != LOCK_SHA256:
        raise ValueError("Frozen dependency lock differs from the historical technical profile.")
    for relative in (HISTORICAL_CONFIG, HISTORICAL_MODEL):
        if sha256_file(checked_path(root, relative)) != HISTORICAL_IMPLEMENTATION[relative]:
            raise ValueError("Frozen #126 architecture/configuration changed.")
    historical = _read_json(checked_path(root, HISTORICAL_CONFIG))
    if historical.get("architecture") != ARCHITECTURE:
        raise ValueError("#137 literal topology does not match pinned #126.")
    config = _read_json(checked_path(root, CONFIG_PATH))
    validate_config(config)
    return config


get_config = load_config


def implementation_identity(root):
    """Hash transitive local runtime sources, configs and dependency lock only.

    No import execution, test/document bytes, scientific arrays or self-hash.
    The file manifest changes when a local runtime import or source changes.
    """
    root = Path(root)
    pending = ["tst_zerveas_preregistration", "tst_zerveas_training",
               "tst_zerveas_experiment", "tst_zerveas_model"]
    files = {}
    while pending:
        name = pending.pop()
        relative = "ml/src/rhythm/" + name + ".py"
        if relative in files:
            continue
        path = checked_path(root, relative)
        files[relative] = sha256_file(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = ([node.module] if isinstance(node, ast.ImportFrom) and node.module
                     else [item.name for item in node.names] if isinstance(node, ast.Import) else [])
            for module in names:
                local = module.split(".")[0]
                if (root / "ml/src/rhythm" / (local + ".py")).is_file():
                    pending.append(local)
    for relative in (CONFIG_PATH, HISTORICAL_CONFIG, CONTRACT_PATH, LOCK_PATH):
        files[relative] = sha256_file(checked_path(root, relative))
    files = dict(sorted(files.items()))
    return {"files": files, "sha256": digest_json(files)}


def _snapshot_sha(value):
    import hashlib
    return hashlib.sha256((json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     indent=2, allow_nan=False) + "\n").encode("utf-8")).hexdigest()


def gate_evidence(root):
    """Read-only structural/hash audit, explicitly not checkpoint deserialization.

    Provenance identity excludes the live ledger suffix/resources. Later valid
    events cannot invalidate the historical proof or silently grant acceptance.
    """
    root = Path(root)
    if sha256_file(checked_path(root, LOCK_PATH)) != LOCK_SHA256:
        raise ValueError("Dependency lock differs from #126 historical technical coverage.")
    for relative, expected in HISTORICAL_IMPLEMENTATION.items():
        if sha256_file(checked_path(root, relative)) != expected:
            raise ValueError("Historical sealed implementation changed: " + relative)
    paths = {name: HISTORICAL_REPORTS + "/" + name for name in HISTORICAL_ANCHORS}
    for name, relative in paths.items():
        if sha256_file(checked_path(root, relative)) != HISTORICAL_ANCHORS[name]:
            raise ValueError("Historical smoke evidence hash mismatch: " + name)
    sealed = _read_json(checked_path(root, paths["preregistration.json"]))
    result = _read_json(checked_path(root, paths["result.json"]))
    before = _read_json(checked_path(root, paths["ledger_before.json"]))
    contract = _read_json(checked_path(root, CONTRACT_PATH))
    if (contract.get("config_hash") != CONTRACT_HASH
            or config_digest(contract) != CONTRACT_HASH):
        raise ValueError("#120 contract identity mismatch.")
    history = load_historical_consumption(root, contract["historical_ledger_sources"])
    ledger_path = checked_path(root, LIVE_LEDGER)
    live_sha = sha256_file(ledger_path)
    current = AttemptLedger(ledger_path, history).read()
    prefix_length = len(before["events"])
    selected = [event for event in current["events"]
                if event["attempt_id"] == "issue126_tst_smoke_01"]
    if (prefix_length != 9 or current["events"][:prefix_length] != before["events"]
            or {k: v for k, v in current.items() if k != "events"}
            != {k: v for k, v in before.items() if k != "events"}
            or [event["state"] for event in selected] != ["RESERVED", "STARTED", "COMPLETED"]
            or current["events"][9:12] != selected
            or selected[0].get("preregistration") != sealed.get("entry")
            or selected[-1].get("result", {}).get("result_sha256") != HISTORICAL_ANCHORS["result.json"]
            or _snapshot_sha({**current, "events": current["events"][:12]}) != HISTORICAL_LEDGER_AFTER):
        raise ValueError("Historical smoke ledger provenance mismatch.")
    if (sealed.get("implementation") != HISTORICAL_IMPLEMENTATION
            or digest_json(sealed["implementation"]) != HISTORICAL_IMPLEMENTATION_HASH
            or sealed.get("config", {}).get("architecture") != ARCHITECTURE
            or sealed.get("config", {}).get("config_hash") != HISTORICAL_CONFIG_HASH
            or sealed.get("requirements_sha256") != LOCK_SHA256
            or result.get("status") != "SMOKE_PASS" or result.get("technical_only") is not True
            or result.get("effective_minibatches") != 1
            or result.get("preregistration_sha256") != HISTORICAL_ANCHORS["preregistration.json"]
            or result.get("checkpoint", {}).get("sha256") != HISTORICAL_ANCHORS["checkpoint.pt"]):
        raise ValueError("Technical result/configuration/provenance mismatch.")
    if sha256_file(ledger_path) != live_sha:
        raise ValueError("Ledger changed during historical evidence inspection.")
    core = {
        "attempt_id": "issue126_tst_smoke_01", "ledger_prefix_sha256": HISTORICAL_LEDGER_AFTER,
        "configuration_hash": HISTORICAL_CONFIG_HASH,
        "implementation_hash": HISTORICAL_IMPLEMENTATION_HASH,
        "artifact_hashes": deepcopy(HISTORICAL_ANCHORS),
        "architecture": deepcopy(ARCHITECTURE), "determinism": deepcopy(DETERMINISM),
        "source_versions": deepcopy(SOURCE_VERSIONS), "requirements_sha256": LOCK_SHA256,
        "covered": ["artificial_B1_L3600_FP32", "forward_loss_backward_AdamW_update",
                    "finite_parameters_gradients_buffers_optimizer", "strict_technical_reload",
                    "historical_MATH_ONLY_and_determinism", "identity_no_external_scaling"],
        "not_covered": ["real_training_reader", "prolonged_fit_memory_and_time",
                        "scientific_recipe_acceptance", "epoch_validation_selection",
                        "operational_metrics", "integral_cost_measurements"],
        "checkpoint_inspection": "BYTES_HASH_ONLY_NO_DESERIALIZATION",
    }
    return {"status": "GATE_PENDING_POLICY_DECISION", "compatible": True,
            "evidence_sha256": digest_json(core), "evidence": core,
            "observed_ledger_sha256": live_sha, "observed_event_count": len(current["events"]),
            "scientific_execution": "BLOCKED_BEFORE_RESERVATION"}


def _named(value):
    return (isinstance(value, str) and value == value.strip() and bool(value)
            and not any(ord(char) < 32 for char in value)
            and value.upper() not in {"PENDING", "TBD", "UNKNOWN", "CODEX", "AUTO"})


def _implementation(impl):
    if (not isinstance(impl, dict) or not isinstance(impl.get("files"), dict)
            or not impl["files"] or not isinstance(impl.get("sha256"), str)
            or not SHA.fullmatch(impl["sha256"])
            or any(not isinstance(value, str) or not SHA.fullmatch(value)
                   for value in impl["files"].values())
            or digest_json(impl["files"]) != impl["sha256"]):
        raise ValueError("A content-bound runtime file manifest is required.")


def _approval(approval, exact):
    keys = set(exact) | {"approved_by"}
    if (not isinstance(approval, dict) or set(approval) != keys
            or any(type(approval[key]) is not type(value) or approval[key] != value
                   for key, value in exact.items())
            or not _named(approval.get("approved_by"))):
        raise PermissionError("Separate named, content-bound external acceptance is required.")


def validate_recipe_approval(approval, config, impl):
    validate_config(config)
    _implementation(impl)
    _approval(approval, {"schema": "rhythm_tst_recipe_acceptance/1.0.0", "issue": 137,
                        "decision": "APPROVE_RECIPE", "approved": True,
                        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"]})


def validate_gate_approval(approval, config, impl, gate):
    validate_config(config)
    _implementation(impl)
    if (not isinstance(gate, dict) or gate.get("compatible") is not True
            or gate.get("status") != "GATE_PENDING_POLICY_DECISION"
            or not isinstance(gate.get("evidence_sha256"), str)
            or not SHA.fullmatch(gate["evidence_sha256"])
            or digest_json(gate.get("evidence")) != gate["evidence_sha256"]):
        raise PermissionError("Intact historical evidence is necessary, not sufficient, for acceptance.")
    _approval(approval, {"schema": "rhythm_tst_gate_acceptance/1.0.0", "issue": 137,
                        "decision": "ACCEPT_HISTORICAL_GATE", "approved": True,
                        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
                        "evidence_sha256": gate["evidence_sha256"]})


def validate_authorization_scope(auth, config, impl, ledger_sha256=None):
    """Reject absent/malformed GO and acceptances before reading private gate files."""
    validate_config(config)
    _implementation(impl)
    if not isinstance(auth, dict):
        raise PermissionError("Individual external screening GO is absent.")
    exact = {"schema": "rhythm_tst_screening_authorization/1.0.0", "issue": 137,
             "family": FAMILY, "kind": "screening", "decision": "GO", "approved": True,
             "attempt_id": config["attempt_ids"]["screening"],
             "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
             "development_access": True, "cost_measurements_approved": True}
    keys = set(exact) | {"approved_by", "ledger_sha256", "recipe_approval", "gate_approval"}
    if (set(auth) != keys or any(type(auth[key]) is not type(value) or auth[key] != value
                                 for key, value in exact.items())
            or not _named(auth.get("approved_by")) or not isinstance(auth.get("ledger_sha256"), str)
            or not SHA.fullmatch(auth["ledger_sha256"])
            or ledger_sha256 is not None and auth["ledger_sha256"] != ledger_sha256):
        raise PermissionError("GO scope, identity, ledger snapshot or named operator mismatch.")
    validate_recipe_approval(auth["recipe_approval"], config, impl)
    acceptance = auth["gate_approval"]
    expected = {"schema": "rhythm_tst_gate_acceptance/1.0.0", "issue": 137,
                "decision": "ACCEPT_HISTORICAL_GATE", "approved": True,
                "config_hash": config["config_hash"], "implementation_hash": impl["sha256"]}
    if (not isinstance(acceptance, dict)
            or not isinstance(acceptance.get("evidence_sha256"), str)
            or not SHA.fullmatch(acceptance["evidence_sha256"])):
        raise PermissionError("Explicit external gate acceptance is absent or malformed.")
    _approval(acceptance, {**expected, "evidence_sha256": acceptance["evidence_sha256"]})


def validate_authorization(auth, config, impl, gate, ledger_sha256=None):
    validate_authorization_scope(auth, config, impl, ledger_sha256)
    validate_gate_approval(auth["gate_approval"], config, impl, gate)


def _validate_population(config, contract, rows):
    if not isinstance(rows, dict) or set(rows) != {"train", "validation"}:
        raise ValueError("Only development train/validation metadata are permitted.")
    population, ids, groups = {}, {}, {}
    for split in ("train", "validation"):
        part = rows[split]
        if (not isinstance(part, list) or not part or any(not isinstance(row, dict)
                or type(row.get("target_class")) is not int or row["target_class"] not in (0, 1)
                or not isinstance(row.get("group_id"), str) or not row["group_id"].strip()
                for row in part)):
            raise ValueError("Invalid development reference metadata.")
        ids[split] = assert_ids([row.get("window_id") for row in part])
        groups[split] = {row["group_id"] for row in part}
        expected = config["population"][split]
        counts = Counter(row["target_class"] for row in part)
        if (len(part) != expected["windows"] or counts != {0: expected["N"], 1: expected["AFIB"]}
                or len(groups[split]) != expected["groups"]
                or digest_json(ids[split]) != contract["population"][split]["window_ids_sha256"]):
            raise ValueError("Population/counts/order differs from trusted development.")
        population[split] = [{key: row[key] for key in ("window_id", "target_class", "group_id")}
                             for row in part]
    if set(ids["train"]) & set(ids["validation"]) or groups["train"] & groups["validation"]:
        raise ValueError("Overlapping subject groups or window IDs.")
    return population


def build_preregistration(config, contract, rows, impl, environment, kind="screening"):
    """Construct candidate metadata in memory, without approval/reservation side effects."""
    validate_config(config)
    _implementation(impl)
    identity = contract.get("evaluation_identity", {}) if isinstance(contract, dict) else {}
    if (kind != "screening" or not isinstance(contract, dict)
            or contract.get("config_hash") != CONTRACT_HASH
            or identity.get("split_sha256") != SPLIT_SHA
            or identity.get("preparation_ref") != PREPARATION_REF):
        raise ValueError("#137 only permits the separate screening under frozen #120.")
    population = _validate_population(config, contract, rows)
    if (not isinstance(environment, dict) or environment.get("cuda_available") is not True
            or not _named(environment.get("gpu_model"))
            or not _named(environment.get("python_version"))
            or not _named(environment.get("platform"))
            or not isinstance(environment.get("libraries"), dict) or not environment["libraries"]):
        raise ValueError("Explicit verified CUDA environment is required; there is no CPU fallback.")
    libraries = environment["libraries"]
    if any(not _named(name) or not _named(version) for name, version in libraries.items()):
        raise ValueError("Dependency versions must be explicit.")
    if (environment["python_version"] != SOURCE_VERSIONS["python_version"]
            or environment.get("cuda_runtime_version") != SOURCE_VERSIONS["cuda_runtime_version"]
            or libraries != SOURCE_VERSIONS["libraries"]):
        raise ValueError("Python/library/CUDA runtime versions differ from historical technical coverage.")
    return {
        "category": "screening", "family": FAMILY, "configuration_id": config["configuration_id"],
        "representation": "raw_sequence_3600x1", "seed": 42,
        "protocol_ref": "issue137_tst_zerveas_screening_v1", "split_sha256": SPLIT_SHA,
        "recipe_ref": PREPARATION_REF, "configuration_sha256": config["config_hash"],
        "population_sha256": digest_json(population), "code_sha256": impl["sha256"],
        "parameters": deepcopy(config),
        "environment": {"python_version": environment["python_version"],
                        "platform": environment["platform"], "libraries": deepcopy(libraries),
                        "dependencies_sha256": digest_json(libraries)},
        "resources": {"compute_backend": "cuda", "gpu_device": environment["gpu_model"],
                      "cpu_threads": 4, "maximum_wall_seconds": 7200,
                      "maximum_process_rss_bytes": 10 * 1024**3},
    }
