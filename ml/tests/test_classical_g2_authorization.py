"""#127 B0: autorización ficticia inmutable; ninguna reserva ni E/S científica."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.classical_g2_authorization import validate_phase_b_authorization


class PhaseBAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.configs = {"svm": {"cli_family": "svm", "config_hash": "a" * 64},
                        "lightgbm": {"cli_family": "lightgbm", "config_hash": "b" * 64}}
        self.impl = {"manifest_hash": "c" * 64}
        self.methods = {"svm": {"config_hash": "a" * 64, "method_hash": "d" * 64},
                        "lightgbm": {"config_hash": "b" * 64, "method_hash": "e" * 64}}
        self.auth = {
            "issue": 127, "phase": "B", "approved": True,
            "approved_by": "FICTIONAL_SOFTWARE_FIXTURE_OPERATOR",
            "implementation_manifest_hash": self.impl["manifest_hash"],
            "config_hashes": {family: config["config_hash"] for family, config in self.configs.items()},
            "attempt_ids": [f"issue127_{family}_{kind}_01" for family in self.configs for kind in ("smoke", "fit")],
            "integral_cost_measurement_approved": True,
            "integral_cost_method_hashes": {family: item["method_hash"] for family, item in self.methods.items()}}

    def validate(self, auth=None, family="svm", kind="fit", *, config=None, impl=None, expected_methods=None):
        return validate_phase_b_authorization(
            self.auth if auth is None else auth, family, kind,
            self.configs.get(family, {}) if config is None else config,
            self.impl if impl is None else impl,
            expected_methods=self.methods if expected_methods is None else expected_methods)

    @staticmethod
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                         allow_nan=False).encode()).hexdigest()

    def subset(self, family):
        auth = deepcopy(self.auth)
        auth["config_hashes"] = {family: auth["config_hashes"][family]}
        auth["integral_cost_method_hashes"] = {family: auth["integral_cost_method_hashes"][family]}
        auth["attempt_ids"] = [identifier for identifier in auth["attempt_ids"]
                               if identifier.startswith(f"issue127_{family}_")]
        return auth

    def test_two_methods_share_one_unchanged_authorization_for_all_four_attempts(self):
        before = deepcopy(self.auth)
        before_hash = self.digest(self.auth)
        with patch("builtins.open", side_effect=AssertionError("unexpected I/O")), \
                patch.object(Path, "open", side_effect=AssertionError("unexpected Path I/O")):
            for family in ("svm", "lightgbm"):
                for kind in ("smoke", "fit"):
                    with self.subTest(family=family, kind=kind):
                        validated = self.validate(family=family, kind=kind)
                        self.assertEqual(validated, before)
                        self.assertIsNot(validated, self.auth)
                        self.assertEqual(self.digest(self.auth), before_hash)
        self.assertEqual(self.auth, before)

    def test_one_family_never_authorizes_the_other(self):
        for family, other in (("svm", "lightgbm"), ("lightgbm", "svm")):
            auth = self.subset(family)
            self.assertEqual(self.validate(auth, family), auth)
            with self.subTest(family=family), self.assertRaises(PermissionError):
                self.validate(auth, other)

    def test_legacy_scalar_and_mixed_scalar_mapping_are_rejected(self):
        for keep_mapping in (False, True):
            auth = deepcopy(self.auth)
            auth["integral_cost_method_hash"] = auth["integral_cost_method_hashes"]["svm"]
            if not keep_mapping:
                del auth["integral_cost_method_hashes"]
            with self.subTest(keep_mapping=keep_mapping), self.assertRaises(PermissionError):
                self.validate(auth)

    def test_exact_root_keys_and_types_fail_closed(self):
        for field in self.auth:
            auth = deepcopy(self.auth)
            del auth[field]
            with self.subTest(missing=field), self.assertRaises(PermissionError):
                self.validate(auth)
        for value in (None, [], "authorization", 1, True):
            with self.subTest(root=value), self.assertRaises(PermissionError):
                validate_phase_b_authorization(value, "svm", "fit", self.configs["svm"],
                                               self.impl, expected_methods=self.methods)
        for field, value in (("issue", 127.0), ("issue", True), ("phase", "A"),
                             ("approved", 1), ("approved", False), ("approved_by", ""),
                             ("approved_by", "  "), ("approved_by", True), ("approved_by", None),
                             ("approved_by", " operator "),
                             ("integral_cost_measurement_approved", 1),
                             ("integral_cost_measurement_approved", False), ("unknown_scope", "all")):
            auth = deepcopy(self.auth); auth[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(PermissionError):
                self.validate(auth)

    def test_methods_and_configs_are_verified_for_both_families_not_only_requested_one(self):
        for family in self.configs:
            for field in ("config_hashes", "integral_cost_method_hashes"):
                auth = deepcopy(self.auth)
                auth[field][family] = "f" * 64
                with self.subTest(family=family, field=field), self.assertRaises(PermissionError):
                    self.validate(auth, "svm")
        auth = deepcopy(self.auth)
        auth["integral_cost_method_hashes"] = dict(reversed(list(auth["integral_cost_method_hashes"].items())))
        self.assertEqual(self.validate(auth), auth)  # JSON object order is not a family identity.
        auth["integral_cost_method_hashes"]["svm"], auth["integral_cost_method_hashes"]["lightgbm"] = \
            auth["integral_cost_method_hashes"]["lightgbm"], auth["integral_cost_method_hashes"]["svm"]
        with self.assertRaises(PermissionError):
            self.validate(auth)

    def test_family_maps_and_attempt_allowlist_have_exactly_the_same_scope(self):
        for field in ("config_hashes", "integral_cost_method_hashes"):
            for action in ("missing", "unknown", "wrong_type"):
                auth = deepcopy(self.auth)
                if action == "missing": del auth[field]["lightgbm"]
                elif action == "unknown": auth[field]["another_model"] = "f" * 64
                else: auth[field] = ["svm", "lightgbm"]
                with self.subTest(field=field, action=action), self.assertRaises(PermissionError):
                    self.validate(auth)
        auth = self.subset("svm")
        auth["attempt_ids"].append("issue127_lightgbm_fit_01")
        with self.assertRaises(PermissionError):
            self.validate(auth)

    def test_ids_are_exact_unique_unexpanded_and_requested_attempt_is_present(self):
        original = self.auth["attempt_ids"]
        for attempts in (None, "issue127_svm_fit_01", [], [True], original + [original[0]],
                         original + ["issue127_svm_fit_02"], original + ["issue127_*"],
                         original + ["issue127_svm_refit_01"], original + ["issue128_svm_fit_01"],
                         [identifier for identifier in original if identifier != "issue127_svm_fit_01"]):
            auth = deepcopy(self.auth); auth["attempt_ids"] = attempts
            with self.subTest(attempts=attempts), self.assertRaises(PermissionError):
                self.validate(auth)

    def test_selected_attempt_subset_does_not_silently_grant_smoke_or_fit(self):
        auth = self.subset("svm")
        auth["attempt_ids"] = ["issue127_svm_fit_01"]
        self.assertEqual(self.validate(auth), auth)
        with self.assertRaises(PermissionError):
            self.validate(auth, kind="smoke")
        auth["attempt_ids"] = ["issue127_svm_smoke_01"]
        self.assertEqual(self.validate(auth, kind="smoke"), auth)
        with self.assertRaises(PermissionError):
            self.validate(auth, kind="fit")

    def test_sha256_values_have_strict_types_length_and_lowercase_hex(self):
        for bad in (None, True, 7, "", "a" * 63, "a" * 65, "A" * 64, "x" * 64, ["a" * 64]):
            for field in ("implementation_manifest_hash", "config_hashes", "integral_cost_method_hashes"):
                auth = deepcopy(self.auth)
                if field == "implementation_manifest_hash": auth[field] = bad
                else: auth[field]["svm"] = bad
                with self.subTest(field=field, bad=bad), self.assertRaises(PermissionError):
                    self.validate(auth)

    def test_request_config_and_manifest_mismatches_do_not_authorize(self):
        for family, kind in (("unknown", "fit"), ("svm", "refit"), (True, "fit"),
                             ("svm", None), ([], "fit")):
            with self.subTest(family=family, kind=kind), self.assertRaises(PermissionError):
                validate_phase_b_authorization(self.auth, family, kind, self.configs["svm"],
                                               self.impl, expected_methods=self.methods)
        for config in ({}, None, [], {"cli_family": "svm", "config_hash": "f" * 64},
                       {"cli_family": "lightgbm", "config_hash": "a" * 64}):
            with self.subTest(config=config), self.assertRaises(PermissionError):
                validate_phase_b_authorization(self.auth, "svm", "fit", config,
                                               self.impl, expected_methods=self.methods)
        for impl in ({}, None, [], {"manifest_hash": "f" * 64}):
            with self.subTest(impl=impl), self.assertRaises(PermissionError):
                validate_phase_b_authorization(self.auth, "svm", "fit", self.configs["svm"],
                                               impl, expected_methods=self.methods)

    def test_expected_methods_are_an_external_validated_authority(self):
        for methods in (None, {}, [], {"unknown": self.methods["svm"]},
                        {"svm": "d" * 64}, {"svm": {"config_hash": "a" * 64}},
                        {"svm": {"config_hash": "a" * 64, "method_hash": True}},
                        {"svm": {**self.methods["svm"], "unknown": "all"}}):
            with self.subTest(methods=methods), self.assertRaises(PermissionError):
                validate_phase_b_authorization(self.auth, "svm", "fit", self.configs["svm"],
                                               self.impl, expected_methods=methods)
        # A registry for both families does not widen a one-family approval.
        auth = self.subset("svm")
        self.assertEqual(self.validate(auth, expected_methods=self.methods), auth)
        self.assertEqual(self.validate(auth, expected_methods={"svm": self.methods["svm"]}), auth)

    def test_returned_copy_cannot_mutate_the_operator_record(self):
        before = deepcopy(self.auth)
        validated = self.validate()
        validated["attempt_ids"].append("not_approved")
        validated["config_hashes"]["svm"] = "f" * 64
        validated["integral_cost_method_hashes"].clear()
        self.assertEqual(self.auth, before)


if __name__ == "__main__":
    unittest.main()
