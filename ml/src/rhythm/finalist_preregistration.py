"""Pure metadata/authority boundary for the proposed #139 FCN scenario A.

Importing this module performs no I/O and imports no scientific framework.
Proposals, human acceptance, an individual GO and reservation remain separate.
The unchanged ledger's finalist snapshot is invariant across seeds and folds.
"""
from __future__ import annotations

import ast
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import statistics


CONFIG_PATH = "ml/configs/rhythm_v1/fcn_stability_scenario_a_v1.json"
HISTORICAL_CONFIG = "ml/configs/rhythm_v1/fcn_inicial_v1.json"
CONTRACT_PATH = "ml/configs/rhythm_v1/evaluacion_preregistro_v1.json"
LIVE_LEDGER = "ml/reports/rhythm_v1/sprint09/attempts.json"
LOCK_PATH = "ml/requirements-ritmos.lock.txt"
FAMILY = "FCN_1D"
SHA = re.compile(r"[0-9a-f]{64}")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
SPLIT_SHA = "28459b8816b6fd50f7a2c4d0860001f6488f4273b93f7c99b9f814311807af6c"
PREPARATION_REF = "mitbih_mlii_identity_v1/1.0.0/sha256:46785b2f414c9c9403fd3bddf559a496b80d4aeeb5ad1e3e61957780232cda5e"
COST_POLICY_SHA = "6396dec79cb040a98f298c1ea7243dc264b1a34cc8df59b24e1de22c431cf7da"
COST_IDS_SHA = "d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a"
ORIGINAL_IMPLEMENTATION_SHA = "2a79c58d66af0b3f0f8cd1f71b112a24ad7434e67cd4ce57b19ce0d99c69a051"
BASE_POPULATION_SHA = "a6995d9d938558f3aaea04eb589f42acbcf98a67cd3d946bd51966133d1d2dab"
BASE_IDS_SHA256 = {
    "train": "8cf245d89a6f483c1f00aaf04cf859cc4f11dea6370d661f2c2a9fe04d08a13f",
    "validation": "bf110fcc7728f1fd068e60e257415dc73e1c722cb3c00739975de15ba764aa6f",
}
FROZEN_SOURCES = {
    HISTORICAL_CONFIG: "e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241",
    CONTRACT_PATH: "6dc2b26ee3b493f11329ce1aac896ef1be480cd79310fdcb657f3d4466982146",
    LOCK_PATH: "f19c222afa03b19f4665934e50af3524fdf00af0af100921c29c7691164630dd",
    "ml/src/rhythm/fcn_model.py": "42c0079b50f8df9c5b168aebee223f7131dd7049435c4c05ac69cf95a41cdb8a",
    "ml/src/rhythm/fcn_data.py": "8ff377e978e0a32149504a9e0ba6b4173336cb472b41aa07ccd9f9d5fee1f1f4",
    "ml/src/rhythm/fcn_experiment.py": "cf7e0f59a693426fc1d0e5982a7643d9e7135cbb1e2382878e08fbd93d32f47e",
    "ml/src/rhythm/fcn_costs.py": "a1128f54a1444a6dec145d1ee68109cfcb3a62941ea7aab14c063fee894bb347",
    "ml/src/rhythm/evaluation_guards.py": "b60fd7142dccfb8a99cdf90865c4b5eba26970f7b77f80ffd04c26252f99c4c6",
    "ml/src/rhythm/operational_evaluation.py": "f7a4463c7ed14dbb41fddfc356d6b653f137f81a603ecdee77dc96e3cc0d08a5",
    "ml/src/rhythm/attempt_ledger.py": "e46ded12b0bf50814f580122a23fae6d31fe5c11d87fd1a18141844b08c1974d",
    "ml/src/rhythm/cost_protocol.py": "1c15ad96865545c328ea42880826ec2c43d06073217c9159c8af44ad7a49aeee",
    "ml/src/rhythm/classical_g2_workflow.py": "6de4a790263b46254e9ac8be7a49618e9625eb7a250473d63e627e0d1bbff88c",
}
RESOURCES = {"cpu_threads": 4, "device": "cuda:0", "minimum_available_ram_bytes": 4 * 1024**3,
             "minimum_free_cuda_bytes": 4 * 1024**3, "maximum_process_rss_bytes": 10 * 1024**3,
             "maximum_wall_seconds": 7200}
AFIB_GROUPS = ["mitdb_subject_" + s for s in ("201_202", "203", "210", "217", "222")]
GROUP_COUNTS = {
    "100": [179, 0], "103": [179, 0], "106": [119, 0], "108": [179, 0],
    "109": [179, 0], "112": [179, 0], "113": [179, 0], "115": [179, 0],
    "116": [179, 0], "117": [179, 0], "118": [179, 0], "119": [93, 0],
    "121": [179, 0], "122": [179, 0], "123": [179, 0], "124": [166, 0],
    "200": [48, 0], "201_202": [179, 111], "203": [0, 126], "205": [174, 0],
    "207": [129, 0], "208": [121, 0], "209": [161, 0], "210": [0, 169],
    "212": [179, 0], "214": [162, 0], "215": [176, 0], "217": [0, 9],
    "220": [173, 0], "222": [70, 2], "223": [129, 0], "228": [123, 0],
    "230": [56, 0], "233": [142, 0], "234": [175, 0],
}
ORIGINAL_TRAIN_RECORDS = "100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234".split()
ORIGINAL_VALIDATION_RECORDS = "108 116 118 203 209 212 217 233".split()


def digest_json(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        allow_nan=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def config_digest(config):
    return digest_json({k: v for k, v in config.items() if k != "config_hash"})


def _sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def _named(value):
    return (isinstance(value, str) and value == value.strip() and bool(value)
        and not any(ord(c) < 32 for c in value)
        and value.upper() not in {"PENDING", "TBD", "UNKNOWN", "AUTO", "CODEX"})


def _checked(root, relative):
    if (not isinstance(relative, str) or not relative or "\\" in relative
            or Path(relative).is_absolute() or ".." in Path(relative).parts):
        raise PermissionError("Only exact relative paths are permitted.")
    root = Path(root).absolute()
    p = root / relative
    if root != root.resolve() or p != p.resolve() or not p.is_relative_to(root):
        raise PermissionError("Path aliases and symlinks are forbidden.")
    return p


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError("Duplicate JSON key.")
            obj[k] = v
        return obj
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
        parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite JSON.")))


def proposed_config():
    """The scope/epoch rule are proposals; this function never emits an approval."""
    estimator = {
        "architecture_source": "FCN_Wang_#123_byte_pinned", "batch_size": 16,
        "normalization": "train_global_zscore_float64_ddof0_epsilon1e-8_to_float32",
        "normalizer_scope": "effective_training_only_no_reuse_from_seed42_or_other_folds",
        "optimizer": {"name": "Adam", "lr": .001, "betas": [.9, .999], "eps": 1e-8,
                      "weight_decay": 0, "amsgrad": False, "foreach": False, "fused": False},
        "loss": "sum(weight_y*CE)/sum(weight_y)", "balance": "n_effective_train/(2*n_class)",
        "max_epochs": 60, "patience": 8, "shuffle": "numpy_default_rng_run_seed_each_epoch",
        "selection": "first_strict_maximum_operational_macro_f1_validation",
        "precision": "float32", "amp": False, "tf32": False,
        "scheduler": False, "clipping": False, "drop_last": False,
        "threads": 4, "interop_threads": 1, "workers": 0,
        "decision": "argmax_logits_tie_N", "scores": "softmax_AFIB_uncalibrated",
        "reload_atol": 1e-6, "reload_rtol": 1e-5,
    }
    config = {
        "schema": "rhythm_finalist_scenario_a/1.0.0", "issue": 139, "scenario": "A",
        "status": "PROPOSAL_PENDING_AUTHOR_APPROVAL", "family": FAMILY,
        "configuration_id": "fcn_wang_nafib_v1",
        "scenario_id": "issue139_fcn_stability_scenario_a_v1",
        "finalist_status": "FCN_PROVISIONAL_NOT_SELECTED",
        "freeze_status": "FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION",
        "historical_config": {"path": HISTORICAL_CONFIG, "sha256": FROZEN_SOURCES[HISTORICAL_CONFIG],
            "scope": "#123_prohibitions_apply_to_its_original_attempt_not_new_permission",
            "seed42_attempt": "issue123_fcn_screening_01", "seed42_best_epoch": 14,
            "seed42_implementation_sha256": ORIGINAL_IMPLEMENTATION_SHA},
        "frozen_source_refs": deepcopy(FROZEN_SOURCES), "estimator": estimator,
        "recipe_identity": digest_json(estimator),
        "training": {"batch_size": 16, "max_epochs": 60, "patience": 8,
                     "seed_repetitions": [43, 44], "subject_seed": 42},
        "input": {"channel_name": "MLII", "unit": "mV", "fs_hz": 360,
                  "duration_s": 10, "window_samples": 3600, "channels": 1,
                  "external_preparation": "identity", "metadata_inside_X": False},
        "split_sha256": SPLIT_SHA, "preparation_ref": PREPARATION_REF,
        "original_population": {"train": {"windows": 4165, "N": 3883, "AFIB": 282,
            "groups": 27, "window_ids_sha256": BASE_IDS_SHA256["train"]},
            "validation": {"windows": 1154, "N": 1019, "AFIB": 135,
            "groups": 8, "window_ids_sha256": BASE_IDS_SHA256["validation"]}},
        "base_population_sha256": BASE_POPULATION_SHA,
        "controls": {"afib_groups": deepcopy(AFIB_GROUPS), "normal_groups_per_fold": 6,
            "normal_assignment": "SHA256_UTF8_42_pipe_full_group_id_ascending_then_position_modulo5",
            "training_groups": 28, "evaluation_groups": 7,
            "group_support": {"mitdb_subject_" + k: v[:] for k, v in GROUP_COUNTS.items()},
            "holdout_use": "evaluation_only_no_early_stopping_or_checkpoint_selection",
            "epoch_rule": {"name": "median_best_epoch_42_43_44", "status": "PENDING_AUTHOR_APPROVAL",
                "needs": "three_completed_equivalent_seed_evidences_then_separate_fixed_budget_acceptance"}},
        "attempt_ids": {"seed_repetitions": {str(s): f"issue139_fcn_seed{s}_01" for s in (43, 44)},
            "subject_controls": {g.split("mitdb_subject_")[1]: "issue139_fcn_subject_" + g.split("mitdb_subject_")[1] + "_01" for g in AFIB_GROUPS}},
        "resources": deepcopy(RESOURCES),
        "costs": {"policy_sha256": COST_POLICY_SHA, "window_ids_sha256": COST_IDS_SHA,
            "warmups": 10, "measurements": 100, "batch_size": 1,
            "population": "original_#120_validation_fixed_IDs_not_holdout_metrics",
            "control_overlap": "may_include_fold_training_only_technical_postfit_cost_no_learning_or_selection"},
        "budget": {"fits": 7, "finalist_seed_repetitions": 2, "subject_controls": 5,
                   "refinements": 0, "new_smokes": 0, "retries": 0, "qrs": 0,
                   "postfreeze_refits": 0},
        "approval_policy": {"scope": "EXTERNAL_FINALIST_AND_SCENARIO_ACCEPTANCE_REQUIRED",
            "execution": "SEPARATE_INDIVIDUAL_GO_PER_ATTEMPT", "controls": "SEPARATE_FIXED_EPOCH_APPROVAL_REQUIRED"},
        "paths": {"reports": "ml/reports/rhythm_v1/issue139_fcn_stability_v1",
                  "models": "ml/models/rhythm_v1/issue139_fcn_stability_v1"},
        "prohibited": ["test", "freeze", "automatic_retry", "resume", "new_smoke", "refinement",
                       "QRS", "change_threshold", "choose_best_seed", "holdout_early_stopping"],
    }
    config["config_hash"] = config_digest(config)
    return config


def validate_config(config):
    if (not isinstance(config, dict) or config_digest(config) != config.get("config_hash")
            or digest_json(config) != digest_json(proposed_config())):
        raise ValueError("The exact proposed scenario A is required; rehashing is not approval.")


def load_config(root):
    for name, expected in FROZEN_SOURCES.items():
        if sha256_file(_checked(root, name)) != expected:
            raise ValueError("Frozen historical source changed: " + name)
    result = read_json(_checked(root, CONFIG_PATH))
    validate_config(result)
    return result


def implementation_identity(root):
    """AST-only transitive local runtime identity, without importing any model."""
    pending = ["finalist_preregistration", "finalist_analysis", "fcn_stability_training", "fcn_stability_experiment",
               "fcn_model", "fcn_data", "fcn_experiment", "fcn_costs",
               "attempt_ledger", "cost_protocol", "operational_evaluation", "classical_g2_workflow"]
    files = {}
    while pending:
        name = pending.pop()
        relative = "ml/src/rhythm/" + name + ".py"
        if relative in files:
            continue
        p = _checked(root, relative)
        files[relative] = sha256_file(p)
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = ([node.module] if isinstance(node, ast.ImportFrom) and node.module else
                     [a.name for a in node.names] if isinstance(node, ast.Import) else [])
            for module in names:
                local = module.split(".")[0]
                if (Path(root) / "ml/src/rhythm" / (local + ".py")).is_file():
                    pending.append(local)
    for relative in (CONFIG_PATH, *FROZEN_SOURCES):
        files[relative] = sha256_file(_checked(root, relative))
    files = dict(sorted(files.items()))
    return {"files": files, "sha256": digest_json(files)}


def _implementation(impl):
    if (not isinstance(impl, dict) or set(impl) != {"files", "sha256"}
            or not isinstance(impl["files"], dict) or not impl["files"]
            or any(not _named(k) or not _sha(v) for k, v in impl["files"].items())
            or digest_json(impl["files"]) != impl["sha256"]):
        raise ValueError("Content-bound runtime inventory required.")


def _references(rows):
    return [{k: r[k] for k in ("window_id", "target_class", "group_id")} for r in rows]


def population_sha256(train, evaluation):
    return digest_json({"train": _references(train), "validation": _references(evaluation)})


def _support(rows):
    counts = Counter(r["target_class"] for r in rows)
    afib = Counter(r["group_id"] for r in rows if r["target_class"] == 1)
    if set(counts) != {0, 1} or not afib or any(n < 2 for n in afib.values()):
        raise ValueError("Both classes and at least two eligible windows per AFIB group required.")
    return {"windows": len(rows), "N": counts[0], "AFIB": counts[1],
            "groups": len({r["group_id"] for r in rows}),
            "records": len({r["record_id"] for r in rows}),
            "afib_windows_by_group": dict(sorted(afib.items()))}


def build_plan(rows, config):
    """Exact metadata only; never a reader or permission to use amplitudes."""
    validate_config(config)
    if not isinstance(rows, dict) or set(rows) != {"train", "validation"}:
        raise PermissionError("Only original development metadata may enter the plan.")
    all_rows = []
    for split in ("train", "validation"):
        part = rows[split]
        if not isinstance(part, list) or not part:
            raise ValueError("Nonempty metadata lists required.")
        expected_records = ORIGINAL_TRAIN_RECORDS if split == "train" else ORIGINAL_VALIDATION_RECORDS
        for row in part:
            if not isinstance(row, dict):
                raise ValueError("Metadata row required.")
            rid = row.get("record_id")
            gid = "mitdb_subject_201_202" if rid in ("201", "202") else "mitdb_subject_" + str(rid)
            if (rid not in expected_records or row.get("split") != split or row.get("group_id") != gid
                    or not _sha(row.get("window_id")) or type(row.get("target_class")) is not int
                    or row["target_class"] not in (0, 1)
                    or row.get("clock_id") != f"mitbih_original/1.0.0/{rid}/epoch_0"):
                raise ValueError("Frozen source record, split, group, clock or reference changed.")
            start, end = row.get("start_sample"), row.get("end_sample")
            if (type(start) is not int or type(end) is not int or start < 0
                    or start % 3600 or end - start != 3600):
                raise ValueError("Native nonoverlapping 3600-sample source windows required.")
            exact = {"duration_s": 10, "fs_hz": 360, "channel_name": "MLII", "units": "mV",
                     "complete": True, "eligible": True, "reference_purity": 1.0}
            if any(type(row.get(k)) is not type(v) or row[k] != v for k, v in exact.items()):
                raise ValueError("Frozen window identity/eligibility changed.")
            if row.get("pure_label") != ("(N" if row["target_class"] == 0 else "(AFIB"):
                raise ValueError("N/AFIB reference mapping changed.")
        support = _support(part)
        expected = config["original_population"][split]
        ids = [r["window_id"] for r in part]
        if (len(set(ids)) != len(ids) or digest_json(ids) != expected["window_ids_sha256"]
                or any(support[k] != expected[k] for k in ("windows", "N", "AFIB", "groups"))
                or {r["record_id"] for r in part} != set(expected_records)):
            raise ValueError("Original ordered population differs from its frozen identity.")
        all_rows.extend(part)
    for key in ("window_id", "record_id", "group_id"):
        if {r[key] for r in rows["train"]} & {r[key] for r in rows["validation"]}:
            raise ValueError("Original development partitions overlap.")
    if population_sha256(rows["train"], rows["validation"]) != config["base_population_sha256"]:
        raise ValueError("Original class/group/order references changed.")
    groups = sorted({r["group_id"] for r in all_rows})
    actual = {g: [sum(r["group_id"] == g and r["target_class"] == k for r in all_rows)
                  for k in (0, 1)] for g in groups}
    if actual != config["controls"]["group_support"]:
        raise ValueError("Persisted post-eligibility group support changed.")
    normal = sorted(set(groups) - set(AFIB_GROUPS),
                    key=lambda g: hashlib.sha256(("42|" + g).encode("utf-8")).hexdigest())
    if len(groups) != 35 or len(normal) != 30:
        raise ValueError("Exactly 35 development groups and 30 N controls required.")
    result = {"schema": "rhythm_finalist_plan/1.0.0", "config_hash": config["config_hash"],
              "base_population_sha256": config["base_population_sha256"],
              "seed_repetitions": [], "subject_controls": []}
    for seed in (43, 44):
        result["seed_repetitions"].append({"attempt_id": config["attempt_ids"]["seed_repetitions"][str(seed)],
            "kind": "seed", "category": "finalist_seed_repetitions", "seed": seed,
            "train_rows": deepcopy(rows["train"]), "evaluation_rows": deepcopy(rows["validation"]),
            "population_sha256": config["base_population_sha256"]})
    seen = []
    for fold, held in enumerate(AFIB_GROUPS):
        evaluation_groups = [held, *normal[fold::5]]
        training_groups = [g for g in groups if g not in evaluation_groups]
        training = [r for r in all_rows if r["group_id"] in training_groups]
        evaluation = [r for r in all_rows if r["group_id"] in evaluation_groups]
        if (len(training_groups) != 28 or len(evaluation_groups) != 7
                or set(training_groups) & set(evaluation_groups)):
            raise ValueError("Invalid leave-one-AFIB-subject-out membership.")
        support = {"train": _support(training), "evaluation": _support(evaluation)}
        if (len(support["train"]["afib_windows_by_group"]) != 4
                or set(support["evaluation"]["afib_windows_by_group"]) != {held}):
            raise ValueError("AFIB fold support differs from #92.")
        result["subject_controls"].append({
            "attempt_id": config["attempt_ids"]["subject_controls"][held.removeprefix("mitdb_subject_")],
            "kind": "subject", "category": "subject_controls", "seed": 42, "fold": fold + 1,
            "held_afib_group": held, "train_groups": training_groups,
            "evaluation_groups": evaluation_groups, "train_rows": deepcopy(training),
            "evaluation_rows": deepcopy(evaluation), "support": support,
            "population_sha256": population_sha256(training, evaluation)})
        seen.extend(evaluation_groups)
    if len(seen) != len(set(seen)) or set(seen) != set(groups):
        raise ValueError("The five evaluations must cover every development group once.")
    result["sha256"] = digest_json(result)
    return result


def entry_for(plan, attempt_id):
    if (not isinstance(plan, dict) or plan.get("schema") != "rhythm_finalist_plan/1.0.0"
            or plan.get("sha256") != digest_json({k: v for k, v in plan.items() if k != "sha256"})):
        raise ValueError("Immutable complete metadata plan required.")
    found = [r for k in ("seed_repetitions", "subject_controls") for r in plan[k]
             if r["attempt_id"] == attempt_id]
    if len(found) != 1:
        raise PermissionError("Attempt is outside the exact seven proposed IDs.")
    return deepcopy(found[0])


def derive_epoch_budget(evidence, config, impl):
    """Pure proposal derived from three externally verified, completed seed results."""
    validate_config(config)
    _implementation(impl)
    if not isinstance(evidence, dict) or set(evidence) != {"42", "43", "44"}:
        raise ValueError("All three equivalent seed results are required; no partial median.")
    expected_keys = {"attempt_id", "seed", "state", "best_epoch", "recipe_identity",
                     "population_sha256", "implementation_hash", "evidence_sha256"}
    for key, record in evidence.items():
        seed = int(key)
        aid = (config["historical_config"]["seed42_attempt"] if seed == 42 else
               config["attempt_ids"]["seed_repetitions"][key])
        runtime = ORIGINAL_IMPLEMENTATION_SHA if seed == 42 else impl["sha256"]
        if (not isinstance(record, dict) or set(record) != expected_keys
                or type(record["seed"]) is not int or record["seed"] != seed
                or record["attempt_id"] != aid or record["state"] != "COMPLETED"
                or type(record["best_epoch"]) is not int or not 1 <= record["best_epoch"] <= 60
                or seed == 42 and record["best_epoch"] != 14
                or record["recipe_identity"] != config["recipe_identity"]
                or record["population_sha256"] != config["base_population_sha256"]
                or record["implementation_hash"] != runtime or not _sha(record["evidence_sha256"])):
            raise ValueError("Seed result is not a completed equivalent content-bound evidence.")
    return {"unit": "epochs", "value": int(statistics.median(r["best_epoch"] for r in evidence.values())),
            "source_ref": digest_json(evidence), "rule": "median_best_epoch_42_43_44",
            "evidence": deepcopy(evidence)}


def _approval(value, exact):
    if (not isinstance(value, dict) or set(value) != set(exact) | {"approved_by"}
            or not _named(value.get("approved_by"))
            or any(type(value.get(k)) is not type(v) or digest_json(value[k]) != digest_json(v)
                   for k, v in exact.items())):
        raise PermissionError("Separate named content-bound author acceptance is required.")


def validate_scope_approval(approval, config, impl, commit=None):
    validate_config(config)
    _implementation(impl)
    if not isinstance(approval, dict) or not isinstance(approval.get("commit"), str) or not COMMIT_SHA.fullmatch(approval["commit"]):
        raise PermissionError("The scope acceptance must identify an exact commit.")
    if commit is not None and approval["commit"] != commit:
        raise PermissionError("Scope acceptance commit changed.")
    _approval(approval, {"schema": "rhythm_finalist_scope_acceptance/1.0.0", "issue": 139,
        "scenario": "A", "family": FAMILY, "decision": "APPROVE_SCENARIO_A_AND_FCN_FINALIST", "approved": True,
        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"], "commit": approval["commit"]})


def validate_authorization_scope(auth, config, impl, attempt_id, ledger_sha256=None):
    """Pure fail-closed validation before any metadata, resource or evidence I/O."""
    validate_config(config)
    _implementation(impl)
    kinds = {aid: "seed" for aid in config["attempt_ids"]["seed_repetitions"].values()}
    kinds.update({aid: "subject" for aid in config["attempt_ids"]["subject_controls"].values()})
    if attempt_id not in kinds or not isinstance(auth, dict):
        raise PermissionError("Individual authorization for a proposed attempt required.")
    exact = {"schema": "rhythm_finalist_authorization/1.0.0", "issue": 139, "scenario": "A",
        "family": FAMILY, "kind": kinds[attempt_id], "decision": "GO", "approved": True,
        "attempt_id": attempt_id, "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
        "development_access": True, "cost_measurements_approved": True,
        "cost_policy_sha256": COST_POLICY_SHA, "cost_window_ids_sha256": COST_IDS_SHA,
        "resources": config["resources"]}
    extra = {"approved_by", "commit", "ledger_sha256", "population_sha256", "scope_approval", "epoch_approval"}
    if (set(auth) != set(exact) | extra or not _named(auth.get("approved_by"))
            or any(type(auth.get(k)) is not type(v) or digest_json(auth[k]) != digest_json(v)
                   for k, v in exact.items())
            or not isinstance(auth.get("commit"), str) or not COMMIT_SHA.fullmatch(auth["commit"])
            or not _sha(auth.get("population_sha256")) or not _sha(auth.get("ledger_sha256"))
            or ledger_sha256 is not None and auth["ledger_sha256"] != ledger_sha256):
        raise PermissionError("GO scope, identity, population, cost policy, resources or ledger changed.")
    validate_scope_approval(auth["scope_approval"], config, impl, auth["commit"])
    if kinds[attempt_id] == "seed":
        if auth["epoch_approval"] is not None:
            raise PermissionError("Seed repeats use original early stopping, not a fixed fold budget.")
    else:
        acceptance = auth["epoch_approval"]
        if not isinstance(acceptance, dict) or not isinstance(acceptance.get("budget"), dict):
            raise PermissionError("Controls require a separately approved complete fixed budget.")
        budget = acceptance["budget"]
        if set(budget) != {"unit", "value", "source_ref", "rule", "evidence"}:
            raise PermissionError("Exact full epoch rule and seed evidence required.")
        try:
            derived = derive_epoch_budget(budget["evidence"], config, impl)
        except (ValueError, TypeError, KeyError) as error:
            raise PermissionError("Incomplete seed evidence cannot authorize a control.") from error
        if digest_json(budget) != digest_json(derived):
            raise PermissionError("Fixed control budget differs from the proposed median rule.")
        _approval(acceptance, {"schema": "rhythm_finalist_epoch_acceptance/1.0.0", "issue": 139,
            "decision": "APPROVE_FIXED_CONTROL_EPOCHS", "approved": True,
            "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
            "commit": auth["commit"], "budget": derived})


def validate_authorization(auth, config, impl, plan, attempt_id, *, ledger_sha256=None,
                           commit=None, epoch_budget=None):
    validate_authorization_scope(auth, config, impl, attempt_id, ledger_sha256)
    entry = entry_for(plan, attempt_id)
    if plan["config_hash"] != config["config_hash"] or entry["population_sha256"] != auth["population_sha256"]:
        raise PermissionError("GO population differs from the exact metadata plan.")
    if commit is not None and auth["commit"] != commit:
        raise PermissionError("GO commit differs from the checked working tree.")
    if entry["kind"] == "subject" and (epoch_budget is None or auth["epoch_approval"]["budget"] != epoch_budget):
        raise PermissionError("The approved epoch budget lacks freshly verified seed evidence.")
    return entry


def finalist_snapshot(config, plan):
    validate_config(config)
    if plan.get("config_hash") != config["config_hash"]:
        raise ValueError("The finalist snapshot must use the accepted metadata plan.")
    return {"family": FAMILY, "configuration_id": config["configuration_id"],
        "representation": "amplitudes_3600x1_train_global_zscore",
        "protocol_ref": "issue139_fcn_stability_scenario_a_v1", "split_sha256": SPLIT_SHA,
        "recipe_ref": PREPARATION_REF, "parameters": deepcopy(config["estimator"]),
        "population_sha256": config["base_population_sha256"], "rr_source": "not_applicable"}


def build_preregistration(config, plan, impl, environment, attempt_id, *, epoch_budget=None,
                          scope_approval=None):
    validate_config(config)
    _implementation(impl)
    entry = entry_for(plan, attempt_id)
    if scope_approval is None:
        raise PermissionError("A proposed finalist does not authorize a ledger preregistration.")
    validate_scope_approval(scope_approval, config, impl)
    if (not isinstance(environment, dict) or environment.get("cuda_available") is not True
            or type(environment.get("threads")) is not int or environment["threads"] != 4
            or type(environment.get("training_batch_size")) is not int or environment["training_batch_size"] != 16
            or not isinstance(environment.get("libraries"), dict) or not environment["libraries"]
            or not _named(environment.get("platform")) or not _named(environment.get("python_version"))
            or not _named(environment.get("gpu_model"))):
        raise ValueError("Explicit compatible CUDA environment required.")
    snapshot = finalist_snapshot(config, plan)
    result = {"category": entry["category"], **{k: deepcopy(v) for k, v in snapshot.items() if k != "population_sha256"},
        "seed": entry["seed"], "population_sha256": entry["population_sha256"],
        "configuration_sha256": digest_json({"config_hash": config["config_hash"], "attempt_id": attempt_id,
            "seed": entry["seed"], "population_sha256": entry["population_sha256"], "epoch_budget": epoch_budget}),
        "code_sha256": impl["sha256"], "finalist_ref": digest_json(scope_approval),
        "finalist_configuration": snapshot, "finalist_configuration_sha256": digest_json(snapshot),
        "environment": {"python_version": environment["python_version"], "platform": environment["platform"],
            "libraries": deepcopy(environment["libraries"]), "dependencies_sha256": digest_json(environment["libraries"])},
        "resources": {"compute_backend": "cuda", "gpu_device": environment["gpu_model"], "cpu_threads": 4,
            "maximum_wall_seconds": 7200, "maximum_process_rss_bytes": 10 * 1024**3}}
    if entry["kind"] == "subject":
        if not isinstance(epoch_budget, dict) or epoch_budget != derive_epoch_budget(epoch_budget.get("evidence"), config, impl):
            raise PermissionError("Complete fixed epoch evidence required before any subject control.")
        result["subject_fold_id"] = entry["held_afib_group"].removeprefix("mitdb_subject_")
        result["execution_budget"] = {k: epoch_budget[k] for k in ("unit", "value", "source_ref")}
    elif epoch_budget is not None:
        raise PermissionError("Seed repetitions preserve the original stopping procedure.")
    # Exercise the unchanged shared schema before a caller can reserve anything.
    # This historical validator is pure; it neither opens nor modifies a ledger.
    from attempt_ledger import _validate_preregistration
    _validate_preregistration(result)
    return result
