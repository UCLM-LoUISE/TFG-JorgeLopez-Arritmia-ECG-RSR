"""#137 pure preregistration/gate tests; all historical evidence below is fabricated.

No real attempt, authorization, signal, checkpoint deserialization or CUDA.
Temporary fixture ledgers exercise the unchanged canonical #120 implementation.
"""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json
import tst_zerveas_preregistration as p
from test_attempt_ledger import fixture_history, prereg


def implementation():
    files = {"fixture.py": "b" * 64}
    return {"files": files, "sha256": digest_json(files)}


def gate_fixture():
    core = {"fabricated_evidence": "NO_REAL_EXECUTION"}
    return {"status": "GATE_PENDING_POLICY_DECISION", "compatible": True,
            "evidence": core, "evidence_sha256": digest_json(core)}


def authorizations(config=None, impl=None, gate=None):
    """In-memory fixture declarations; never written or valid for production code."""
    config, impl, gate = config or p.proposed_config(), impl or implementation(), gate or gate_fixture()
    common = {"issue": 137, "approved": True, "approved_by": "Fixture Operator",
              "config_hash": config["config_hash"], "implementation_hash": impl["sha256"]}
    recipe = {**common, "schema": "rhythm_tst_recipe_acceptance/1.0.0", "decision": "APPROVE_RECIPE"}
    acceptance = {**common, "schema": "rhythm_tst_gate_acceptance/1.0.0",
                  "decision": "ACCEPT_HISTORICAL_GATE", "evidence_sha256": gate["evidence_sha256"]}
    return {**common, "schema": "rhythm_tst_screening_authorization/1.0.0", "decision": "GO",
            "family": p.FAMILY, "kind": "screening", "attempt_id": config["attempt_ids"]["screening"],
            "ledger_sha256": "c" * 64, "development_access": True,
            "cost_measurements_approved": True, "recipe_approval": recipe, "gate_approval": acceptance}


class ConfigurationAndAcceptanceTests(unittest.TestCase):
    def test_persisted_proposal_is_explicit_and_separate_from_technical(self):
        root = Path(__file__).resolve().parents[2]
        config = p.load_config(root)
        self.assertEqual(config, p.proposed_config())
        self.assertNotEqual(config["config_hash"], p.HISTORICAL_CONFIG_HASH)
        self.assertEqual(config["status"], "PROPOSED_PENDING_OPERATOR")
        self.assertEqual(config["approval_policy"]["gate"], "GATE_PENDING_POLICY_DECISION")
        self.assertEqual(config["attempt_ids"], {"screening": "issue137_tst_screening_01"})

    def test_each_new_scientific_choice_remains_pending(self):
        config = p.proposed_config()
        self.assertTrue(config["decisions"]["pending"])
        self.assertTrue(all(x["status"] == "DECISION_PENDING_APPROVAL"
                            for x in config["decisions"]["pending"].values()))
        self.assertEqual(config["training"]["batch_size"], 1)
        self.assertEqual(config["training"]["optimizer"], "AdamW")
        self.assertEqual(config["training"]["loss_reduction"], "sample_mean_weighted")
        self.assertEqual(config["budget"], {"screenings": 1, "new_smokes": 0,
                                           "retries": 0, "refinements": 0, "qrs": 0})

    def test_mutation_cannot_be_approved_by_rehashing_config(self):
        for section, field, changed in (("training", "seed", 43), ("training", "batch_size", 2),
                ("input", "preparation", "zscore"), ("architecture", "length", 1800),
                ("resources", "maximum_wall_seconds", 7201)):
            value = p.proposed_config()
            value[section][field] = changed
            value["config_hash"] = p.config_digest(value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                p.validate_config(value)

    def test_factory_returns_independent_objects(self):
        first = p.proposed_config()
        first["training"]["betas"][0] = 0.0
        first["architecture"]["positions"]["shape"][1] = 1
        self.assertEqual(p.proposed_config()["training"]["betas"][0], 0.9)
        self.assertEqual(p.proposed_config()["architecture"]["length"], 3600)

    def test_missing_go_fails_without_recipe_or_gate_io(self):
        with patch.object(p, "gate_evidence", side_effect=AssertionError("no IO")):
            with self.assertRaises(PermissionError):
                p.validate_authorization(None, p.proposed_config(), implementation(), gate_fixture())

    def test_recipe_acceptance_is_not_itself_scientific_go(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        auth = authorizations(config, impl, gate)
        p.validate_recipe_approval(auth["recipe_approval"], config, impl)
        p.validate_gate_approval(auth["gate_approval"], config, impl, gate)
        with self.assertRaises(PermissionError):
            p.validate_authorization(auth["recipe_approval"], config, impl, gate)

    def test_complete_fixture_declarations_bind_exact_current_content(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        auth = authorizations(config, impl, gate)
        p.validate_authorization(auth, config, impl, gate, "c" * 64)
        self.assertEqual(config["status"], "PROPOSED_PENDING_OPERATOR")
        self.assertEqual(gate["status"], "GATE_PENDING_POLICY_DECISION")

    def test_scope_ledger_operator_and_new_smoke_cannot_be_smuggled_into_go(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        mutations = {"kind": "smoke", "decision": "GO_LATER", "issue": True,
                     "approved": 1, "attempt_id": "another_id", "implementation_hash": "a" * 64,
                     "ledger_sha256": "d" * 64, "cost_measurements_approved": False,
                     "development_access": False, "approved_by": "PENDING"}
        for key, value in mutations.items():
            auth = authorizations(config, impl, gate)
            auth[key] = value
            with self.subTest(key=key), self.assertRaises(PermissionError):
                p.validate_authorization(auth, config, impl, gate, "c" * 64)
        auth = authorizations(config, impl, gate)
        auth["retry"] = True
        with self.assertRaises(PermissionError):
            p.validate_authorization(auth, config, impl, gate)

    def test_recipe_and_gate_acceptances_are_independently_required(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        for field in ("recipe_approval", "gate_approval"):
            auth = authorizations(config, impl, gate)
            auth[field] = None
            with self.subTest(field=field), self.assertRaises(PermissionError):
                p.validate_authorization(auth, config, impl, gate)

    def test_go_scope_rejects_absent_gate_acceptance_before_any_gate_inspection(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        auth = authorizations(config, impl, gate)
        del auth["gate_approval"]
        with patch.object(p, "gate_evidence", side_effect=AssertionError("No private inspection")):
            with self.assertRaises(PermissionError):
                p.validate_authorization_scope(auth, config, impl)

    def test_changed_dependency_lock_blocks_before_candidate_configuration_read(self):
        with patch.object(p, "sha256_file", return_value="a" * 64), \
                patch.object(p, "_read_json", side_effect=AssertionError("No configuration read")):
            with self.assertRaisesRegex(ValueError, "dependency lock"):
                p.load_config(Path(__file__).resolve().parents[2])

    def test_gate_content_cannot_be_replaced_after_its_acceptance(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        auth = authorizations(config, impl, gate)
        gate["evidence"]["fabricated_evidence"] = "changed"
        with self.assertRaises(PermissionError):
            p.validate_authorization(auth, config, impl, gate)

    def test_rebound_runtime_requires_new_acceptances(self):
        config, impl, gate = p.proposed_config(), implementation(), gate_fixture()
        auth = authorizations(config, impl, gate)
        changed = {"files": {"fixture.py": "d" * 64}}
        changed["sha256"] = digest_json(changed["files"])
        with self.assertRaises(PermissionError):
            p.validate_authorization(auth, config, changed, gate)

    def test_runtime_identity_covers_transitive_production_dependencies(self):
        root = Path(__file__).resolve().parents[2]
        identity = p.implementation_identity(root)
        self.assertEqual(identity["sha256"], digest_json(identity["files"]))
        for path in (p.CONFIG_PATH, p.HISTORICAL_CONFIG, p.HISTORICAL_MODEL,
                     "ml/src/rhythm/attempt_ledger.py", "ml/src/rhythm/cost_protocol.py",
                     "ml/src/rhythm/classical_g2_workflow.py"):
            self.assertIn(path, identity["files"])
        self.assertFalse(any("/tests/" in name or name.endswith(".md") for name in identity["files"]))


class HistoricalGateFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        history, specs = fixture_history(self.root)
        self.path = self.root / p.LIVE_LEDGER
        self.ledger = AttemptLedger(self.path, history)
        for family in ("RF", "SVM_RBF", "LightGBM"):
            aid = "fixture_" + family
            self.ledger.reserve(aid, prereg(family=family))
            self.ledger.transition(aid, "STARTED")
            self.ledger.transition(aid, "COMPLETED")
        self.evidence = self.root / p.HISTORICAL_REPORTS
        self.evidence.mkdir(parents=True)
        lock = self.root / p.LOCK_PATH
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("fabricated dependency fixture\n", encoding="utf-8")
        self.stack.enter_context(patch.object(p, "LOCK_SHA256", p.sha256_file(lock)))
        self.evidence.joinpath("ledger_before.json").write_bytes(self.path.read_bytes())
        self.impl = {}
        for relative in p.HISTORICAL_IMPLEMENTATION:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fabricated authority, not production\n", encoding="utf-8")
            self.impl[relative] = p.sha256_file(path)
        entry = prereg(category="technical_smoke", family=p.FAMILY, smoke_kind="initial")
        sealed = {"implementation": self.impl,
                  "config": {"architecture": p.ARCHITECTURE, "config_hash": p.HISTORICAL_CONFIG_HASH},
                  "entry": entry, "requirements_sha256": p.LOCK_SHA256}
        self.write("preregistration.json", sealed)
        self.evidence.joinpath("checkpoint.pt").write_bytes(b"FAKE_CHECKPOINT_NEVER_DESERIALIZE")
        result = {"status": "SMOKE_PASS", "technical_only": True, "effective_minibatches": 1,
                  "preregistration_sha256": self.sha("preregistration.json"),
                  "checkpoint": {"sha256": self.sha("checkpoint.pt")}}
        self.write("result.json", result)
        self.ledger.reserve("issue126_tst_smoke_01", entry)
        self.ledger.transition("issue126_tst_smoke_01", "STARTED")
        self.ledger.transition("issue126_tst_smoke_01", "COMPLETED",
                               result={"result_sha256": self.sha("result.json")})
        contract = {"historical_ledger_sources": specs}
        contract["config_hash"] = p.config_digest(contract)
        path = self.root / p.CONTRACT_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(contract), encoding="utf-8")
        self.stack.enter_context(patch.object(p, "CONTRACT_HASH", contract["config_hash"]))
        self.stack.enter_context(patch.object(p, "HISTORICAL_IMPLEMENTATION", self.impl))
        self.stack.enter_context(patch.object(p, "HISTORICAL_IMPLEMENTATION_HASH", digest_json(self.impl)))
        self.stack.enter_context(patch.object(p, "HISTORICAL_ANCHORS",
                                 {name: self.sha(name) for name in p.HISTORICAL_ANCHORS}))
        self.stack.enter_context(patch.object(p, "HISTORICAL_LEDGER_AFTER", p.sha256_file(self.path)))

    def write(self, name, value):
        self.evidence.joinpath(name).write_text(json.dumps(value), encoding="utf-8")

    def sha(self, name):
        return p.sha256_file(self.evidence / name)

    def inventory(self):
        return {str(path.relative_to(self.root)): p.sha256_file(path)
                for path in self.root.rglob("*") if path.is_file()}

    def test_intact_gate_proof_is_pending_policy_not_automatic_pass(self):
        before = self.inventory()
        gate = p.gate_evidence(self.root)
        self.assertEqual(gate["status"], "GATE_PENDING_POLICY_DECISION")
        self.assertTrue(gate["compatible"])
        self.assertEqual(gate["scientific_execution"], "BLOCKED_BEFORE_RESERVATION")
        self.assertEqual(gate["evidence_sha256"], digest_json(gate["evidence"]))
        self.assertEqual(gate["evidence"]["checkpoint_inspection"], "BYTES_HASH_ONLY_NO_DESERIALIZATION")
        self.assertEqual(before, self.inventory())

    def test_later_legitimate_events_do_not_change_historical_coverage_identity(self):
        first = p.gate_evidence(self.root)
        self.ledger.reserve("fixture_later_fcn", prereg(family="FCN_1D"))
        second = p.gate_evidence(self.root)
        self.assertEqual(first["evidence_sha256"], second["evidence_sha256"])
        self.assertNotEqual(first["observed_ledger_sha256"], second["observed_ledger_sha256"])

    def test_changed_checkpoint_bytes_are_rejected_without_deserialization(self):
        self.evidence.joinpath("checkpoint.pt").write_bytes(b"changed fixture bytes")
        with self.assertRaisesRegex(ValueError, "checkpoint.pt"):
            p.gate_evidence(self.root)

    def test_changed_historical_runtime_is_rejected(self):
        (self.root / p.HISTORICAL_MODEL).write_text("changed fixture source", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "implementation changed"):
            p.gate_evidence(self.root)

    def test_changed_dependency_lock_invalidates_historical_coverage(self):
        (self.root / p.LOCK_PATH).write_text("changed fixture dependency", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Dependency lock"):
            p.gate_evidence(self.root)

    def test_changed_result_is_rejected(self):
        self.write("result.json", {"status": "SMOKE_PASS", "technical_only": True})
        with self.assertRaisesRegex(ValueError, "result.json"):
            p.gate_evidence(self.root)

    def test_ledger_chain_corruption_is_rejected(self):
        value = json.loads(self.path.read_text())
        value["events"][0]["sha256"] = "0" * 64
        self.path.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Cadena"):
            p.gate_evidence(self.root)

    def test_missing_evidence_is_not_silently_replaced(self):
        self.evidence.joinpath("preregistration.json").unlink()
        with self.assertRaises(FileNotFoundError):
            p.gate_evidence(self.root)

    def test_external_symlink_evidence_is_rejected_before_read(self):
        target = self.evidence / "checkpoint.pt"
        target.unlink()
        target.symlink_to("/etc/hosts")
        with self.assertRaises(PermissionError):
            p.gate_evidence(self.root)


class PreregistrationPopulationTests(unittest.TestCase):
    def fixtures(self):
        config = p.proposed_config()
        rows = {}
        for split in ("train", "validation"):
            expected = config["population"][split]
            rows[split] = [{"window_id": f"fixture_{split}_{index}",
                            "target_class": int(index >= expected["N"]),
                            "group_id": f"fixture_{split}_group_{index % expected['groups']}"}
                           for index in range(expected["windows"])]
        contract = {"config_hash": p.CONTRACT_HASH,
                    "evaluation_identity": {"split_sha256": p.SPLIT_SHA, "preparation_ref": p.PREPARATION_REF},
                    "population": {key: {"window_ids_sha256": digest_json([row["window_id"] for row in value])}
                                   for key, value in rows.items()}}
        env = {"cuda_available": True, "gpu_model": "FABRICATED_NOT_PROBED",
               "platform": "fixture_linux", **deepcopy(p.SOURCE_VERSIONS)}
        return config, contract, rows, implementation(), env

    def test_candidate_preregistration_has_no_smoke_and_keeps_metadata_out_of_x(self):
        config, contract, rows, impl, env = self.fixtures()
        before = deepcopy(rows)
        output = p.build_preregistration(config, contract, rows, impl, env)
        self.assertEqual(output["category"], "screening")
        self.assertEqual(output["representation"], "raw_sequence_3600x1")
        self.assertNotIn("smoke_kind", output)
        self.assertEqual(rows, before)
        self.assertEqual(output["code_sha256"], impl["sha256"])

    def test_extra_test_partition_rejected(self):
        config, contract, rows, impl, env = self.fixtures()
        rows["test"] = []
        with self.assertRaises(ValueError):
            p.build_preregistration(config, contract, rows, impl, env)

    def test_subject_overlap_rejected_even_if_counts_are_unchanged(self):
        config, contract, rows, impl, env = self.fixtures()
        old = rows["validation"][0]["group_id"]
        for row in rows["validation"]:
            if row["group_id"] == old:
                row["group_id"] = rows["train"][0]["group_id"]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            p.build_preregistration(config, contract, rows, impl, env)

    def test_changed_labels_or_order_do_not_preserve_population_identity(self):
        for change in ("label", "order", "duplicate"):
            config, contract, rows, impl, env = self.fixtures()
            if change == "label":
                rows["train"][0]["target_class"] = 1
            elif change == "order":
                rows["train"][:2] = rows["train"][1::-1]
            else:
                rows["train"][1]["window_id"] = rows["train"][0]["window_id"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.build_preregistration(config, contract, rows, impl, env)

    def test_cpu_or_new_smoke_cannot_be_enabled_by_kind_argument(self):
        config, contract, rows, impl, env = self.fixtures()
        with self.assertRaises(ValueError):
            p.build_preregistration(config, contract, rows, impl, env, kind="smoke")
        env["cuda_available"] = False
        with self.assertRaises(ValueError):
            p.build_preregistration(config, contract, rows, impl, env)

    def test_dependency_or_runtime_version_change_requires_new_policy_decision(self):
        for key in ("python_version", "cuda_runtime_version", "torch", "numpy", "psutil"):
            config, contract, rows, impl, env = self.fixtures()
            if key in ("python_version", "cuda_runtime_version"):
                env[key] = "999.0"
            else:
                env["libraries"][key] = "999.0"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "versions differ"):
                p.build_preregistration(config, contract, rows, impl, env)

    def test_canonical_ledger_allows_only_one_scientific_screening(self):
        config, contract, rows, impl, env = self.fixtures()
        proposal = p.build_preregistration(config, contract, rows, impl, env)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            history, _ = fixture_history(root)
            ledger = AttemptLedger(root / "fixture_137_attempts.json", history)
            ledger.reserve(config["attempt_ids"]["screening"], proposal)
            ledger.transition(config["attempt_ids"]["screening"], "FAILED", reason="fixture infrastructure error")
            with self.assertRaises(ValueError):
                ledger.reserve("fixture_unapproved_second_fit", proposal)
            self.assertEqual(ledger.budget()["categories"]["technical_smoke"]["used"], 0)


if __name__ == "__main__":
    unittest.main()
