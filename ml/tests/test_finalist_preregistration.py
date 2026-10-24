"""#139 pure acceptance/planning tests using fabricated metadata exclusively.

No amplitudes, real ledger, models, CUDA, scientific GO files or reservation.
The original population hashes are patched only inside the fixture context.
"""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import finalist_preregistration as p
from attempt_ledger import _validate_preregistration


def implementation():
    files = {"fixture.py": "a" * 64}
    return {"files": files, "sha256": p.digest_json(files)}


def fabricated_rows():
    """Exact shapes/support, deliberately fictitious identifiers and timestamps."""
    result = {"train": [], "validation": []}
    for split, records in (("train", p.ORIGINAL_TRAIN_RECORDS),
                           ("validation", p.ORIGINAL_VALIDATION_RECORDS)):
        for record in records:
            counts = ([65, 57] if record == "201" else [114, 54] if record == "202"
                      else p.GROUP_COUNTS[record])
            group = "mitdb_subject_" + ("201_202" if record in ("201", "202") else record)
            classes = [0] * counts[0] + [1] * counts[1]
            for number, target in enumerate(classes):
                result[split].append({
                    "window_id": hashlib.sha256(f"FABRICATED|{record}|{number}".encode()).hexdigest(),
                    "record_id": record, "group_id": group, "split": split,
                    "clock_id": f"mitbih_original/1.0.0/{record}/epoch_0",
                    "target_class": target, "start_sample": number * 3600,
                    "end_sample": (number + 1) * 3600, "duration_s": 10,
                    "fs_hz": 360, "channel_name": "MLII", "units": "mV",
                    "complete": True, "eligible": True, "reference_purity": 1.0,
                    "pure_label": "(N" if target == 0 else "(AFIB"})
    return result


def scope(config, impl):
    """In-memory fictional declaration, never written or valid for real runtime."""
    return {"schema": "rhythm_finalist_scope_acceptance/1.0.0", "issue": 139,
        "scenario": "A", "family": p.FAMILY, "decision": "APPROVE_SCENARIO_A_AND_FCN_FINALIST",
        "approved": True, "approved_by": "Fixture Operator", "commit": "1" * 40,
        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"]}


def seed_evidence(config, impl):
    return {str(seed): {"attempt_id": ("issue123_fcn_screening_01" if seed == 42 else
            config["attempt_ids"]["seed_repetitions"][str(seed)]), "seed": seed,
        "state": "COMPLETED", "best_epoch": {42: 14, 43: 11, 44: 17}[seed],
        "recipe_identity": config["recipe_identity"],
        "population_sha256": config["base_population_sha256"],
        "implementation_hash": p.ORIGINAL_IMPLEMENTATION_SHA if seed == 42 else impl["sha256"],
        "evidence_sha256": str(seed % 10) * 64} for seed in (42, 43, 44)}


def authorization(config, impl, entry, budget=None):
    acceptance = scope(config, impl)
    epoch = None if entry["kind"] == "seed" else {
        "schema": "rhythm_finalist_epoch_acceptance/1.0.0", "issue": 139,
        "decision": "APPROVE_FIXED_CONTROL_EPOCHS", "approved": True,
        "approved_by": "Fixture Operator", "commit": acceptance["commit"],
        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
        "budget": deepcopy(budget)}
    return {"schema": "rhythm_finalist_authorization/1.0.0", "issue": 139,
        "scenario": "A", "family": p.FAMILY, "kind": entry["kind"], "decision": "GO",
        "approved": True, "approved_by": "Fixture Operator", "attempt_id": entry["attempt_id"],
        "config_hash": config["config_hash"], "implementation_hash": impl["sha256"],
        "development_access": True, "cost_measurements_approved": True,
        "cost_policy_sha256": p.COST_POLICY_SHA, "cost_window_ids_sha256": p.COST_IDS_SHA,
        "resources": deepcopy(config["resources"]), "commit": acceptance["commit"],
        "ledger_sha256": "c" * 64, "population_sha256": entry["population_sha256"],
        "scope_approval": acceptance, "epoch_approval": epoch}


def environment():
    return {"cuda_available": True, "threads": 4, "training_batch_size": 16,
        "python_version": "3.12.3", "platform": "Linux-fixture-only",
        "libraries": {"python": "3.12.3", "torch": "2.10.0+cu128"},
        "gpu_model": "Fabricated GPU"}


class ConfigurationTests(unittest.TestCase):
    def test_persisted_config_is_only_a_proposal_with_separate_scope_and_ids(self):
        root = Path(__file__).resolve().parents[2]
        config = p.load_config(root)
        self.assertEqual(config, p.proposed_config())
        self.assertEqual(config["configuration_id"], "fcn_wang_nafib_v1")
        self.assertEqual(config["scenario_id"], "issue139_fcn_stability_scenario_a_v1")
        self.assertEqual(config["status"], "PROPOSAL_PENDING_AUTHOR_APPROVAL")
        self.assertEqual(config["finalist_status"], "FCN_PROVISIONAL_NOT_SELECTED")
        self.assertEqual(config["freeze_status"], "FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION")
        self.assertEqual(config["controls"]["epoch_rule"]["status"], "PENDING_AUTHOR_APPROVAL")
        self.assertEqual(config["budget"]["fits"], 7)
        self.assertEqual(len(config["attempt_ids"]["subject_controls"]), 5)
        self.assertEqual(len(config["attempt_ids"]["seed_repetitions"]), 2)

    def test_factory_copies_nested_values(self):
        config = p.proposed_config()
        config["estimator"]["optimizer"]["lr"] = 1
        config["controls"]["group_support"]["mitdb_subject_222"][1] = 100
        self.assertEqual(p.proposed_config()["estimator"]["optimizer"]["lr"], .001)
        self.assertEqual(p.proposed_config()["controls"]["group_support"]["mitdb_subject_222"], [70, 2])

    def test_scientific_and_budget_changes_are_not_legitimized_by_rehash(self):
        for section, field, value in (("estimator", "batch_size", 8),
                ("estimator", "patience", 9), ("training", "seed_repetitions", [43]),
                ("resources", "cpu_threads", 5), ("resources", "maximum_wall_seconds", 7201),
                ("budget", "fits", 8), ("costs", "warmups", 0)):
            config = p.proposed_config()
            config[section][field] = value
            config["config_hash"] = p.config_digest(config)
            with self.subTest(field=field), self.assertRaises(ValueError):
                p.validate_config(config)

    def test_strict_json_rejects_duplicate_keys_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            for text in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
                path.write_text(text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    p.read_json(path)

    def test_exact_paths_reject_traversal_absolute_and_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../fixture", "/tmp/fixture", "a\\b"):
                with self.subTest(name=name), self.assertRaises(PermissionError):
                    p._checked(tmp, name)
            target = Path(tmp) / "target"
            target.write_text("fixture")
            (Path(tmp) / "alias").symlink_to(target)
            with self.assertRaises(PermissionError):
                p._checked(tmp, "alias")

    def test_frozen_source_mismatch_stops_before_new_config_is_read(self):
        with patch.object(p, "sha256_file", return_value="0" * 64), \
                patch.object(p, "read_json", side_effect=AssertionError("forbidden later read")):
            with self.assertRaises(ValueError):
                p.load_config(Path(__file__).resolve().parents[2])

    def test_imports_and_identity_walk_do_not_import_scientific_framework(self):
        import ast
        source = Path(p.__file__).read_text()
        names = {node.module for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)}
        names.update(alias.name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Import)
                     for alias in node.names)
        self.assertFalse(names & {"torch", "numpy", "wfdb", "fcn_stability_training"})

    def test_runtime_identity_walks_transitive_sources_without_executing_them(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p, "FROZEN_SOURCES", {}):
            root = Path(tmp)
            code = root / "ml/src/rhythm"
            code.mkdir(parents=True)
            modules = ("finalist_preregistration", "finalist_analysis", "fcn_stability_training",
                "fcn_stability_experiment", "fcn_model", "fcn_data", "fcn_experiment", "fcn_costs",
                "attempt_ledger", "cost_protocol", "operational_evaluation", "classical_g2_workflow")
            for name in modules:
                (code / (name + ".py")).write_text("raise AssertionError('never execute fixture source')\n")
            (code / "finalist_analysis.py").write_text("import fixture_dependency\nimport torch\n")
            dependency = code / "fixture_dependency.py"
            dependency.write_text("VALUE = 1\n")
            config_path = root / p.CONFIG_PATH
            config_path.parent.mkdir(parents=True)
            config_path.write_text('{"fixture":true}\n')
            first = p.implementation_identity(root)
            self.assertIn("ml/src/rhythm/finalist_analysis.py", first["files"])
            self.assertIn("ml/src/rhythm/fixture_dependency.py", first["files"])
            self.assertEqual(first["sha256"], p.digest_json(first["files"]))
            dependency.write_text("VALUE = 2\n")
            self.assertNotEqual(first["sha256"], p.implementation_identity(root)["sha256"])


class FixturePlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.rows = fabricated_rows()
        ids = {split: p.digest_json([r["window_id"] for r in rows]) for split, rows in cls.rows.items()}
        cls.stack.enter_context(patch.object(p, "BASE_IDS_SHA256", ids))
        cls.stack.enter_context(patch.object(p, "BASE_POPULATION_SHA",
            p.population_sha256(cls.rows["train"], cls.rows["validation"])))
        cls.config = p.proposed_config()
        cls.plan = p.build_plan(cls.rows, cls.config)
        cls.impl = implementation()

    @classmethod
    def tearDownClass(cls):
        cls.stack.close()

    def test_seed_repetitions_use_exact_original_order_and_both_partitions(self):
        self.assertEqual([e["seed"] for e in self.plan["seed_repetitions"]], [43, 44])
        for entry in self.plan["seed_repetitions"]:
            self.assertEqual(entry["train_rows"], self.rows["train"])
            self.assertEqual(entry["evaluation_rows"], self.rows["validation"])
            self.assertEqual(entry["population_sha256"], self.config["base_population_sha256"])

    def test_all_five_subject_controls_have_exact_support_and_six_normal_groups(self):
        expected = {"201_202": (1182, 111, 3720, 306), "203": (874, 126, 4028, 291),
            "210": (817, 169, 4085, 248), "217": (1013, 9, 3889, 408), "222": (1016, 2, 3886, 415)}
        actual_normal = {
            "201_202": {"124", "112", "208", "122", "121", "118"},
            "203": {"214", "103", "106", "119", "115", "233"},
            "210": {"230", "200", "113", "117", "215", "108"},
            "217": {"228", "100", "109", "123", "205", "212"},
            "222": {"223", "207", "234", "220", "209", "116"}}
        seen = []
        for entry in self.plan["subject_controls"]:
            short = entry["held_afib_group"].removeprefix("mitdb_subject_")
            train, held = entry["support"]["train"], entry["support"]["evaluation"]
            self.assertEqual((held["N"], held["AFIB"], train["N"], train["AFIB"]), expected[short])
            self.assertEqual((train["groups"], held["groups"]), (28, 7))
            normals = {g.removeprefix("mitdb_subject_") for g in entry["evaluation_groups"]
                       if g != entry["held_afib_group"]}
            self.assertEqual(normals, actual_normal[short])
            self.assertEqual(len(train["afib_windows_by_group"]), 4)
            self.assertFalse(set(entry["train_groups"]) & set(entry["evaluation_groups"]))
            self.assertFalse({r["window_id"] for r in entry["train_rows"]} &
                             {r["window_id"] for r in entry["evaluation_rows"]})
            seen.extend(r["window_id"] for r in entry["evaluation_rows"])
        self.assertEqual(len(seen), 5319)
        self.assertEqual(len(set(seen)), 5319)

    def test_same_subject_records_are_held_together_but_keep_original_clocks(self):
        held = self.plan["subject_controls"][0]
        source = [r for r in held["evaluation_rows"] if r["group_id"] == "mitdb_subject_201_202"]
        self.assertEqual({r["record_id"] for r in source}, {"201", "202"})
        self.assertEqual(len({r["clock_id"] for r in source}), 2)
        self.assertFalse(any(r["record_id"] in {"201", "202"} for r in held["train_rows"]))
        self.assertEqual({r["record_id"] for r in source if r["start_sample"] == 0}, {"201", "202"})

    def test_metadata_mutations_and_test_partition_fail_closed(self):
        mutations = {"eligible": False, "complete": 1, "duration_s": 10.0,
            "fs_hz": 250, "clock_id": "shared_clock", "group_id": "mitdb_subject_202",
            "target_class": False, "pure_label": "(AFIB", "end_sample": 3601,
            "window_id": "f" * 64, "record_id": "102", "split": "test"}
        for key, value in mutations.items():
            rows = deepcopy(self.rows)
            rows["train"][0][key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, PermissionError)):
                p.build_plan(rows, self.config)
        with self.assertRaises(PermissionError):
            p.build_plan({**self.rows, "test": []}, self.config)

    def test_source_order_and_hashes_are_part_of_population_identity(self):
        rows = deepcopy(self.rows)
        rows["train"][0], rows["train"][1] = rows["train"][1], rows["train"][0]
        with self.assertRaises(ValueError):
            p.build_plan(rows, self.config)

    def test_plan_is_content_bound_and_does_not_mutate_sources(self):
        before = p.digest_json(self.rows)
        clone = p.entry_for(self.plan, "issue139_fcn_seed43_01")
        clone["train_rows"][0]["target_class"] = 1
        self.assertEqual(before, p.digest_json(self.rows))
        self.assertEqual(self.plan["seed_repetitions"][0]["train_rows"][0]["target_class"], 0)
        altered = deepcopy(self.plan)
        altered["seed_repetitions"][0]["seed"] = 45
        with self.assertRaises(ValueError):
            p.entry_for(altered, "issue139_fcn_seed43_01")
        with self.assertRaises(PermissionError):
            p.entry_for(self.plan, "issue139_fcn_seed43_02")

    def test_scope_acceptance_is_separate_from_go_and_never_implicit(self):
        entry = self.plan["seed_repetitions"][0]
        accept = scope(self.config, self.impl)
        p.validate_scope_approval(accept, self.config, self.impl)
        with self.assertRaises(PermissionError):
            p.validate_authorization_scope(accept, self.config, self.impl, entry["attempt_id"])
        with self.assertRaises(PermissionError):
            p.build_preregistration(self.config, self.plan, self.impl, environment(), entry["attempt_id"])

    def test_complete_seed_go_binds_current_commit_population_ledger_and_costs(self):
        entry = self.plan["seed_repetitions"][0]
        auth = authorization(self.config, self.impl, entry)
        checked = p.validate_authorization(auth, self.config, self.impl, self.plan, entry["attempt_id"],
            ledger_sha256="c" * 64, commit="1" * 40)
        self.assertEqual(checked, entry)
        self.assertIsNone(auth["epoch_approval"])

    def test_authorization_rejects_widening_or_changed_content(self):
        entry = self.plan["seed_repetitions"][0]
        mutations = {"issue": True, "decision": "ADAPT", "approved": 1, "kind": "smoke",
            "family": "TCN", "scenario": "B", "development_access": False,
            "cost_measurements_approved": False, "cost_policy_sha256": "d" * 64,
            "cost_window_ids_sha256": "d" * 64, "approved_by": "PENDING",
            "ledger_sha256": "d" * 64, "implementation_hash": "d" * 64,
            "config_hash": "d" * 64, "commit": "2" * 40,
            "population_sha256": "d" * 64, "scope_approval": None, "epoch_approval": {}}
        for key, value in mutations.items():
            auth = authorization(self.config, self.impl, entry)
            auth[key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, PermissionError)):
                p.validate_authorization(auth, self.config, self.impl, self.plan, entry["attempt_id"],
                    ledger_sha256="c" * 64, commit="1" * 40)
        auth = authorization(self.config, self.impl, entry)
        auth["allow_test"] = True
        with self.assertRaises(PermissionError):
            p.validate_authorization_scope(auth, self.config, self.impl, entry["attempt_id"])

    def test_nested_resources_are_type_strict_and_content_bound(self):
        entry = self.plan["seed_repetitions"][0]
        for key, value in (("cpu_threads", 4.0), ("maximum_wall_seconds", 7201),
                ("minimum_free_cuda_bytes", 0), ("device", "cuda:1")):
            auth = authorization(self.config, self.impl, entry)
            auth["resources"][key] = value
            with self.subTest(key=key), self.assertRaises(PermissionError):
                p.validate_authorization_scope(auth, self.config, self.impl, entry["attempt_id"])

    def test_epoch_rule_requires_three_completed_equivalent_seeds_without_partial_median(self):
        evidence = seed_evidence(self.config, self.impl)
        budget = p.derive_epoch_budget(evidence, self.config, self.impl)
        self.assertEqual((budget["unit"], budget["value"], budget["source_ref"]),
            ("epochs", 14, p.digest_json(evidence)))
        for key, value in (("state", "FAILED"), ("best_epoch", True), ("best_epoch", 61),
                ("implementation_hash", "d" * 64), ("population_sha256", "d" * 64),
                ("attempt_id", "another_attempt"), ("recipe_identity", "d" * 64),
                ("evidence_sha256", None)):
            changed = deepcopy(evidence)
            changed["43"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                p.derive_epoch_budget(changed, self.config, self.impl)
        with self.assertRaises(ValueError):
            p.derive_epoch_budget({k: v for k, v in evidence.items() if k != "44"}, self.config, self.impl)

    def test_original_seed_is_pinned_to_its_historical_identity_and_epoch(self):
        for key, value in (("best_epoch", 15), ("implementation_hash", self.impl["sha256"])):
            evidence = seed_evidence(self.config, self.impl)
            evidence["42"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.derive_epoch_budget(evidence, self.config, self.impl)

    def test_controls_require_separate_epoch_acceptance_and_fresh_verified_evidence(self):
        entry = self.plan["subject_controls"][0]
        budget = p.derive_epoch_budget(seed_evidence(self.config, self.impl), self.config, self.impl)
        auth = authorization(self.config, self.impl, entry, budget)
        p.validate_authorization(auth, self.config, self.impl, self.plan, entry["attempt_id"], epoch_budget=budget)
        with self.assertRaises(PermissionError):
            p.validate_authorization(auth, self.config, self.impl, self.plan, entry["attempt_id"])
        for value in (None, {"approved": True}):
            changed = deepcopy(auth)
            changed["epoch_approval"] = value
            with self.subTest(value=value), self.assertRaises(PermissionError):
                p.validate_authorization_scope(changed, self.config, self.impl, entry["attempt_id"])
        changed = deepcopy(auth)
        changed["epoch_approval"]["budget"]["value"] = 15
        with self.assertRaises(PermissionError):
            p.validate_authorization_scope(changed, self.config, self.impl, entry["attempt_id"])

    def test_shared_ledger_schema_accepts_all_seven_invariant_snapshots(self):
        budget = p.derive_epoch_budget(seed_evidence(self.config, self.impl), self.config, self.impl)
        snapshot_hashes = set()
        for entry in self.plan["seed_repetitions"] + self.plan["subject_controls"]:
            prereg = p.build_preregistration(self.config, self.plan, self.impl, environment(), entry["attempt_id"],
                scope_approval=scope(self.config, self.impl), epoch_budget=budget if entry["kind"] == "subject" else None)
            _validate_preregistration(prereg)
            snapshot_hashes.add(prereg["finalist_configuration_sha256"])
            self.assertEqual(prereg["population_sha256"], entry["population_sha256"])
            self.assertEqual(prereg["configuration_id"], "fcn_wang_nafib_v1")
            if entry["kind"] == "subject":
                self.assertEqual(prereg["execution_budget"], {k: budget[k] for k in ("unit", "value", "source_ref")})
        self.assertEqual(len(snapshot_hashes), 1)

    def test_invalid_environment_is_rejected_before_a_preregistration_can_escape(self):
        entry = self.plan["seed_repetitions"][0]
        for key, value in (("cuda_available", False), ("threads", 4.0), ("training_batch_size", 8),
                ("python_version", "PENDING"), ("gpu_model", "UNKNOWN"), ("libraries", {"torch": "TBD"})):
            env = environment()
            env[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.build_preregistration(self.config, self.plan, self.impl, env, entry["attempt_id"],
                    scope_approval=scope(self.config, self.impl))


if __name__ == "__main__":
    unittest.main()
