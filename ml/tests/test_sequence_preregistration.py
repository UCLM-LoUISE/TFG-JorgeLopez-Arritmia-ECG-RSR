"""Contratos #136 con propuestas públicas y metadata fabricada; cero ECG real."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import sequence_preregistration as prereg
from attempt_ledger import AttemptLedger
from test_attempt_ledger import fixture_history


def authorization(config, kind="smoke"):
    return {"schema": "rhythm_sequence_authorization/1.0.0", "issue": 136,
            "approved": True, "approved_by": "fixture_operator_not_real_GO",
            "family": config["family"], "kind": kind,
            "attempt_id": config["attempt_ids"][kind], "config_hash": config["config_hash"],
            "implementation_hash": "a" * 64, "ledger_sha256": "b" * 64,
            "development_access": True, "cost_measurements_approved": kind == "screening"}


def inputs():
    contract = {"config_hash": prereg.CONTRACT_HASH,
                "evaluation_identity": {"split_sha256": prereg.SPLIT_SHA,
                                        "preparation_ref": prereg.PREPARATION_REF}}
    rows = {"train": [{"window_id": "fixture_t0", "target_class": 0, "group_id": "t0"},
                      {"window_id": "fixture_t1", "target_class": 1, "group_id": "t1"}],
            "validation": [{"window_id": "fixture_v0", "target_class": 0, "group_id": "v0"},
                           {"window_id": "fixture_v1", "target_class": 1, "group_id": "v1"}]}
    env = {"cuda_available": True, "gpu_model": "DECLARED_FIXTURE_NO_CUDA_QUERIES",
           "libraries": {"fictional": "1.0"}, "python_version": "3.12.3"}
    return contract, rows, {"sha256": "a" * 64}, env


class ProposalTests(unittest.TestCase):
    def test_persisted_proposals_equal_reviewable_defaults_and_hashes(self):
        root = Path(__file__).resolve().parents[2]
        for family in prereg.CONFIG_PATHS:
            with self.subTest(family=family):
                config = prereg.load_config(root, family)
                self.assertEqual(config, prereg.proposed_config(family))
                self.assertEqual(config["status"], "PROPOSED_PENDING_OPERATOR")
                self.assertEqual(config["config_hash"], prereg.config_digest(config))

    def test_no_shared_mutable_parameters_between_families_or_calls(self):
        a = prereg.proposed_config("BiLSTM")
        a["training"]["seed"] = 99
        self.assertEqual(prereg.proposed_config("BiLSTM")["training"]["seed"], 42)
        self.assertEqual(prereg.proposed_config("TCN")["training"]["seed"], 42)

    def test_rehashing_modified_science_does_not_turn_it_into_allowed_base(self):
        for section, key, value in (("input", "preparation", "zscore"),
                                    ("input", "window_samples", 1800),
                                    ("training", "batch_size", 8),
                                    ("resources", "maximum_wall_seconds", 7201),
                                    ("architecture", "hidden_size", True)):
            config = prereg.proposed_config("BiLSTM")
            config[section][key] = value
            config["config_hash"] = prereg.config_digest(config)
            with self.subTest(key=key), self.assertRaises(ValueError):
                prereg.validate_config(config)

    def test_unknown_family_rejected_before_any_file_access(self):
        with patch.object(Path, "read_text", side_effect=AssertionError("read forbidden")):
            with self.assertRaises(ValueError):
                prereg.load_config("/fixture", "../../test")

    def test_duplicate_json_and_alias_path_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / prereg.CONFIG_PATHS["BiLSTM"]
            config_path.parent.mkdir(parents=True)
            config_path.write_text('{"family":"BiLSTM","family":"TCN"}')
            with self.assertRaises(ValueError):
                prereg.load_config(root, "BiLSTM")
            outside = root / "fixture.json"
            outside.write_text(json.dumps(prereg.proposed_config("BiLSTM")))
            config_path.unlink()
            config_path.symlink_to(outside)
            with self.assertRaises(PermissionError):
                prereg.load_config(root, "BiLSTM")


class AuthorizationTests(unittest.TestCase):
    def test_each_family_and_attempt_require_separate_permission(self):
        for family in prereg.CONFIG_PATHS:
            config = prereg.proposed_config(family)
            for kind in ("smoke", "screening"):
                auth = authorization(config, kind)
                before = deepcopy(auth)
                prereg.validate_authorization(auth, config, {"sha256": "a" * 64}, kind)
                self.assertEqual(auth, before)
                other = "screening" if kind == "smoke" else "smoke"
                with self.assertRaises(PermissionError):
                    prereg.validate_authorization(auth, config, {"sha256": "a" * 64}, other)

    def test_fail_closed_missing_wrong_or_extra_authority(self):
        config = prereg.proposed_config("BiLSTM")
        auth = authorization(config, "screening")
        mutations = {"approved": False, "issue": True, "family": "TCN", "kind": "smoke",
                     "attempt_id": "issue136_tcn_screening_01", "config_hash": "c" * 64,
                     "implementation_hash": "d" * 64, "ledger_sha256": None,
                     "development_access": False, "cost_measurements_approved": False,
                     "approved_by": " operator\n"}
        for key, value in mutations.items():
            changed = deepcopy(auth)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(PermissionError):
                prereg.validate_authorization(changed, config, {"sha256": "a" * 64}, "screening")
        for changed in ({}, None, {**auth, "test_access": True}):
            with self.assertRaises(PermissionError):
                prereg.validate_authorization(changed, config, {"sha256": "a" * 64}, "screening")


class InputAndLedgerTests(unittest.TestCase):
    def test_identity_conversion_preserves_values_without_learning(self):
        a = np.array([[[1.], [3.], [7.]]], dtype=np.float64)
        original = a.copy()
        x = prereg.identity_windows(a, fixture=True, window_samples=3)
        self.assertEqual(x.dtype, np.float32)
        np.testing.assert_array_equal(x, original)
        np.testing.assert_array_equal(a, original)
        b = prereg.identity_windows(a + 100, fixture=True, window_samples=3)
        np.testing.assert_array_equal(b - x, np.full(x.shape, 100))

    def test_invalid_input_does_not_impute_or_rescale(self):
        for a in (np.array([[[np.nan]]]), np.array([[[np.inf]]]),
                  np.array([[[1e300]]]), np.ones((1, 1, 2)), np.ones((1, 1)),
                  np.array([[["metadata"]]])):
            with self.assertRaises(ValueError):
                prereg.identity_windows(a, fixture=True, window_samples=1)
        with self.assertRaises(ValueError):
            prereg.identity_windows(np.ones((1, 3, 1)), window_samples=3)

    def test_preregistrations_reuse_real_ledger_api_on_temporary_history_only(self):
        contract, rows, impl, env = inputs()
        for family in prereg.CONFIG_PATHS:
            config = prereg.proposed_config(family)
            with tempfile.TemporaryDirectory() as tmp:
                history, _ = fixture_history(tmp)
                ledger = AttemptLedger(Path(tmp) / "fixture_attempts.json", history)
                for kind in ("smoke", "screening"):
                    entry = prereg.build_preregistration(config, contract, rows, impl, env, kind)
                    attempt = config["attempt_ids"][kind]
                    ledger.reserve(attempt, entry)
                    ledger.transition(attempt, "STARTED")
                    ledger.transition(attempt, "COMPLETED", result={"fixture": True})
                self.assertEqual(ledger.budget()["categories"]["technical_smoke"]["used"], 1)
                self.assertEqual(ledger.budget()["categories"]["screening"]["used"], 2)
                self.assertEqual(ledger.budget()["prefreeze_scientific"]["used"], 4)
                with self.assertRaises(ValueError):
                    ledger.reserve(config["attempt_ids"]["screening"], entry)

    def test_leakage_bad_contract_and_test_scope_rejected(self):
        contract, rows, impl, env = inputs()
        config = prereg.proposed_config("BiLSTM")
        bad = deepcopy(rows)
        bad["validation"][0]["group_id"] = "t0"
        with self.assertRaises(ValueError):
            prereg.build_preregistration(config, contract, bad, impl, env, "screening")
        with self.assertRaises(PermissionError):
            prereg.build_preregistration(config, contract, {**rows, "test": []}, impl, env, "screening")
        with self.assertRaises(ValueError):
            prereg.build_preregistration(config, {**contract, "config_hash": "f" * 64}, rows, impl, env, "screening")
        with self.assertRaises(ValueError):
            prereg.build_preregistration(config, contract, rows, impl, {**env, "cuda_available": False}, "screening")

    def test_population_identity_binds_labels_and_groups_not_only_ids(self):
        contract, rows, impl, env = inputs()
        config = prereg.proposed_config("BiLSTM")
        base = prereg.build_preregistration(config, contract, rows, impl, env, "screening")
        for key, value in (("target_class", 1), ("group_id", "another_fixture_group")):
            changed = deepcopy(rows)
            changed["validation"][0][key] = value
            other = prereg.build_preregistration(config, contract, changed, impl, env, "screening")
            self.assertNotEqual(base["population_sha256"], other["population_sha256"])


if __name__ == "__main__":
    unittest.main()
