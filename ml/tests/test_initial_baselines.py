"""#109: fixtures de política, métricas, guarda y contador de intentos.

No cargan señales/modelos reales ni ejecutan Dummy científico. Los estimadores
de prueba son objetos falsos que permiten observar exactamente las llamadas.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import initial_baselines as baseline


class FakeEstimator:
    def __init__(self, fails=False):
        self.calls = 0
        self.fails = fails

    def fit(self, x, y):
        self.calls += 1
        if self.fails:
            raise ArithmeticError("Fallo técnico deliberado de fixture.")
        return self


def synthetic_config():
    content = {"schema_version": "1.0.0", "experiment_id": baseline.EXPERIMENT_ID, "issue": 109,
               "analysis_splits": ["train", "validation"], "label_mapping": {"(N": 0, "(AFIB": 1},
               "positive_class": 1, "duration_s": 10, "samples_per_window": 3600, "stride_s": 10,
               "grid_origin_sample": 0, "purity": 1.0, "feature_order": list(baseline.FEATURE_ORDER),
               "feature_dtype": "float64", "feature_scaling": None, "window_normalization": None,
               "rr_qrs_used": False, "dummy_parameters": baseline.EXPECTED_PARAMETERS.copy(),
               "maximum_dummy_fits": 1, "new_rf_fits": 0, "scientific_budget_category": "screening",
               "model_preprocessing_ref": baseline.PREPARATION_REF, "phase_a_scientific_identity": baseline.PHASE_A_ID,
               "phase_b_scientific_identity": baseline.PHASE_B_ID,
               "historical_preflight_identity": baseline.FREEZE_SHA,
               "source_refs": {p: baseline.SPLIT_SHA if p == baseline.SPLIT_PATH else "fixture_hash" for p in baseline.SOURCE_REFS},
               "phase_a_artifacts": {p: "fixture_hash" for p in baseline.A_ARTIFACT_NAMES},
               "phase_b_artifacts": {p: "fixture_hash" for p in baseline.B_ARTIFACT_NAMES},
               "cost_policy": {"batch_size": 1, "warmups": 10, "measurement_pairs": 100,
                               "repetitions_per_window": 1, "CPU_thread_limit": 4, "p95_method": "linear", "clock": "perf_counter",
                               "pair_ids": [str(i) for i in range(100)], "pair_ids_sha256": baseline.digest_json([str(i) for i in range(100)])},
               "output": {"reports_dir": "ml/reports/rhythm_v1/issue109_initial_baselines_v1",
                          "models_dir": "ml/models/rhythm_v1/issue109_initial_baselines_v1",
                          "manifest": "ml/data/manifests/rhythm_initial_baselines_v1.json"}}
    content["config_hash"] = baseline.digest_json(content)
    return content


class ConfigPolicyTests(unittest.TestCase):
    def test_inherited_recipe_accepted(self):
        baseline.validate_config(synthetic_config())

    def test_content_changed_without_new_hash_rejected(self):
        config = synthetic_config()
        config["duration_s"] = 5
        with self.assertRaisesRegex(ValueError, "canónico"):
            baseline.validate_config(config)

    def test_rehashed_methodological_changes_rejected(self):
        changes = {"analysis_splits": ["train", "validation", "test"], "duration_s": 5,
                   "stride_s": 5, "purity": .95, "positive_class": 0, "new_rf_fits": 1,
                   "scientific_budget_category": "duration", "maximum_dummy_fits": 2,
                   "feature_order": list(reversed(baseline.FEATURE_ORDER)), "feature_scaling": "standard",
                   "dummy_parameters": {"strategy": "prior", "random_state": 42},
                   "window_normalization": "zscore", "rr_qrs_used": True}
        for key, value in changes.items():
            with self.subTest(key=key):
                config = synthetic_config()
                config[key] = value
                config["config_hash"] = baseline.digest_json({k: v for k, v in config.items() if k != "config_hash"})
                with self.assertRaisesRegex(ValueError, "heredada"):
                    baseline.validate_config(config)

    def test_another_output_identity_not_accepted_as_retry(self):
        config = synthetic_config()
        config["output"]["reports_dir"] += "_retry"
        config["config_hash"] = baseline.digest_json({k: v for k, v in config.items() if k != "config_hash"})
        with self.assertRaisesRegex(ValueError, "Salidas"):
            baseline.validate_config(config)

    def test_missing_historical_artifact_is_rejected(self):
        config = synthetic_config()
        config["phase_b_artifacts"].pop(next(iter(config["phase_b_artifacts"])))
        config["config_hash"] = baseline.digest_json({k: v for k, v in config.items() if k != "config_hash"})
        with self.assertRaisesRegex(ValueError, "histórica"):
            baseline.validate_config(config)

    def test_injected_scientific_reference_rejected_before_io(self):
        config = synthetic_config()
        config["source_refs"]["ml/data/raw/test/999.atr"] = "fixture"
        config["config_hash"] = baseline.digest_json({k: v for k, v in config.items() if k != "config_hash"})
        with self.assertRaisesRegex(ValueError, "histórica"):
            baseline.validate_config(config)

    def test_refrozen_cost_changes_rejected(self):
        config = synthetic_config()
        config["cost_policy"]["warmups"] = 0
        config["config_hash"] = baseline.digest_json({k: v for k, v in config.items() if k != "config_hash"})
        with self.assertRaisesRegex(ValueError, "coste"):
            baseline.validate_config(config)


class HistoricalRecipeTests(unittest.TestCase):
    def fixtures(self):
        environment = {"python": "fixture_python", "libraries": {"numpy": "fixture_numpy", "scikit-learn": "fixture_sklearn"}}
        phase_b = {"environment": deepcopy(environment), "g2_ref": "historical_g2", "config_ref": {"path": "config", "sha256": "original_config"}}
        prior = {"g2_config_ref": {"path": "schema", "sha256": "original_schema"},
                 "preparation_config_ref": {"path": "prep", "sha256": "original_prep"},
                 "implementation": {"path": "compare", "sha256": "original_compare"},
                 "protected_sources": {"prep_impl": "original_prep_impl", "docs/ml/issue_95_candidatos_entorno_ritmos.md": "old95"}}
        schema = {"implementation": {"path": "g2_impl", "sha256": "original_g2_impl"}}
        config = {"expected_environment": deepcopy(environment), "g2_ref": "historical_g2",
                  "source_refs": {"config": "original_config", "schema": "original_schema", "prep": "original_prep",
                                  "compare": "original_compare", "prep_impl": "original_prep_impl", "g2_impl": "original_g2_impl",
                                  "docs/ml/issue_95_candidatos_entorno_ritmos.md": "new95_addendum105"}}
        return config, phase_b, prior, schema

    def test_original_recipe_with_authorized95_addendum_accepted(self):
        baseline.verify_historical_recipe(*self.fixtures())

    def test_omitted_or_changed_environment_version_rejected(self):
        config, phase_b, prior, schema = self.fixtures()
        config["expected_environment"]["libraries"].pop("numpy")
        with self.assertRaisesRegex(ValueError, "exactamente"):
            baseline.verify_historical_recipe(config, phase_b, prior, schema)
        config, phase_b, prior, schema = self.fixtures()
        config["expected_environment"]["python"] = "changed"
        with self.assertRaises(ValueError):
            baseline.verify_historical_recipe(config, phase_b, prior, schema)

    def test_selfdeclared_new_g2_or_rehashed_science_rejected(self):
        config, phase_b, prior, schema = self.fixtures()
        config["g2_ref"] = "new_g2"
        with self.assertRaises(ValueError):
            baseline.verify_historical_recipe(config, phase_b, prior, schema)
        for path in ("config", "schema", "prep", "compare", "prep_impl", "g2_impl"):
            with self.subTest(path=path):
                config, phase_b, prior, schema = self.fixtures()
                config["source_refs"][path] = "selfsigned_new_hash"
                with self.assertRaisesRegex(ValueError, "histórica"):
                    baseline.verify_historical_recipe(config, phase_b, prior, schema)


class DataGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.allowed = "ml/data/processed/dev/train.npy"
        self.target = self.root / self.allowed
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(b"fixture")
        self.manifest = "ml/data/manifests/rhythm_initial_baselines_v1.json"
        self.guard, self.opened = baseline.make_data_guard(self.root, {self.allowed}, self.manifest)

    def test_exact_development_read_allowed_and_recorded(self):
        self.guard("open", (str(self.target), "r", os.O_RDONLY))
        self.assertEqual(self.opened, [self.allowed])

    def test_malicious_config_path_rejected_before_any_load(self):
        for path in ("ml/data/raw/test/999.atr", "ml/data/processed/test.npy", "../config.json"):
            with self.subTest(path=path), patch.object(baseline, "load_json") as loader:
                with self.assertRaisesRegex(ValueError, "ruta exacta"):
                    baseline.verify_inputs(self.root, self.root / path)
                loader.assert_not_called()

    def test_configuration_symlink_rejected_before_load(self):
        path = self.root / baseline.CONFIG_PATH
        path.parent.mkdir(parents=True)
        path.symlink_to(self.target)
        with patch.object(baseline, "load_json") as loader:
            with self.assertRaises(ValueError):
                baseline.verify_inputs(self.root, path)
            loader.assert_not_called()

    def test_data_write_raw_test_and_other_derived_denied(self):
        for relative in (self.allowed, "ml/data/raw/train/100.dat", "ml/data/raw/test/999.atr",
                         "ml/data/real/raw/session.jsonl", "ml/data/processed/dev/test.npy",
                         "ml/data/splits/another.json"):
            with self.subTest(relative=relative):
                flags = os.O_WRONLY if relative == self.allowed else os.O_RDONLY
                mode = "w" if relative == self.allowed else "r"
                with self.assertRaises(PermissionError):
                    self.guard("open", (str(self.root / relative), mode, flags))

    def test_raw_and_private_denied_even_in_allowlist(self):
        paths = {"ml/data/raw/train/100.hea", "ml/data/real/raw/fixture.jsonl"}
        guard, _ = baseline.make_data_guard(self.root, paths, self.manifest)
        for relative in paths:
            with self.assertRaisesRegex(PermissionError, "incondicionalmente"):
                guard("open", (str(self.root / relative), "r", os.O_RDONLY))

    def test_data_symlink_denied_even_pointing_to_authorized_file(self):
        alias = self.target.with_name("alias.npy")
        alias.symlink_to(self.target)
        with self.assertRaises(PermissionError):
            self.guard("open", (str(alias), "r", os.O_RDONLY))

    def test_external_symlink_into_data_denied(self):
        alias = self.root / "alias.npy"
        alias.symlink_to(self.target)
        with self.assertRaises(PermissionError):
            self.guard("open", (str(alias), "r", os.O_RDONLY))

    def test_only_specific_new_manifest_may_be_written(self):
        self.guard("open", (str(self.root / self.manifest), "w", os.O_WRONLY | os.O_CREAT))
        with self.assertRaises(PermissionError):
            self.guard("open", (str(self.root / "ml/data/manifests/other.json"), "w", os.O_WRONLY | os.O_CREAT))

    def test_path_outside_data_does_not_get_recorded(self):
        self.guard("open", (str(self.root / "ml/configs/config.json"), "r", os.O_RDONLY))
        self.assertEqual(self.opened, [])


class LedgerTests(unittest.TestCase):
    def test_fake_estimator_called_exactly_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            ledger = baseline.SingleFitLedger(path, "synthetic_run", "synthetic_preflight")
            estimator = FakeEstimator()
            ledger.fit(estimator, np.zeros((4, 6)), np.array([0, 0, 0, 1]), 10)
            self.assertEqual(estimator.calls, 1)
            data = json.loads(path.read_text())
            self.assertEqual(data["fit_attempts_started"], 1)
            self.assertEqual(data["scientific_fits_completed"], 1)
            with self.assertRaises(RuntimeError):
                ledger.fit(estimator, None, None, 10)
            self.assertEqual(estimator.calls, 1)
            with self.assertRaises(FileExistsError):
                baseline.SingleFitLedger(path, "another", "another")

    def test_failed_attempt_persisted_and_cannot_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            ledger = baseline.SingleFitLedger(path, "synthetic", "preflight")
            estimator = FakeEstimator(fails=True)
            with self.assertRaises(ArithmeticError):
                ledger.fit(estimator, None, None, 10)
            data = json.loads(path.read_text())
            self.assertEqual(data["fit_attempts_started"], 1)
            self.assertEqual(data["scientific_fits_completed"], 0)
            self.assertEqual(data["status"], "failed_no_automatic_retry")
            self.assertEqual(data["attempts"][0]["exception_type"], "ArithmeticError")
            with self.assertRaises(RuntimeError):
                ledger.fit(FakeEstimator(), None, None, 10)
            self.assertEqual(json.loads(path.read_text()), data)

    def test_historical_rf_two_fit_ledger_required(self):
        valid = {"maximum_fits": 2, "fit_attempts_started": 2, "scientific_fits_completed": 2,
                 "status": "complete", "freeze_identity_sha256": baseline.FREEZE_SHA,
                 "attempts": [{"candidate_id": candidate, "status": "scientific_fit_completed"}
                              for candidate in ("rf_g2_5s", "rf_g2_10s")]}
        baseline.verify_ledger(valid)
        for key, value in (("fit_attempts_started", 3), ("scientific_fits_completed", 1), ("status", "failed")):
            data = deepcopy(valid)
            data[key] = value
            with self.assertRaises(ValueError):
                baseline.verify_ledger(data)


class MetricsAndIdentityTests(unittest.TestCase):
    def population(self):
        pairs = [{"window_id_10s": f"w{i}", "group_id": f"g{i//2}"} for i in range(4)]
        labels = np.array([0, 0, 1, 1])
        rows = [{"window_id": p["window_id_10s"], "group_id": p["group_id"], "target_class": str(y), "predicted_class": "0"}
                for p, y in zip(pairs, labels)]
        return pairs, labels, rows

    def test_majority_reference_confusion_and_monoclass_subject_semantics(self):
        pairs, labels, rows = self.population()
        metrics = baseline.metrics_from_rows(rows, pairs, labels)
        self.assertEqual(metrics["confusion_matrix"], [[2, 0], [2, 0]])
        self.assertEqual(metrics["macro_f1"], 1/3)
        self.assertEqual(metrics["balanced_accuracy"], .5)
        self.assertEqual(metrics["recall_AFIB"], 0)
        self.assertIsNone(metrics["by_group"]["g0"]["recall_AFIB"])
        self.assertIsNone(metrics["by_group"]["g1"]["recall_N"])

    def test_changed_order_group_label_or_window_is_rejected(self):
        pairs, labels, rows = self.population()
        for key, value in (("window_id", "different"), ("group_id", "different"), ("target_class", "1")):
            altered = deepcopy(rows)
            altered[0][key] = value
            with self.assertRaisesRegex(ValueError, "Población"):
                baseline.metrics_from_rows(altered, pairs, labels)
        with self.assertRaises(ValueError):
            baseline.metrics_from_rows(list(reversed(rows)), pairs, labels)

    def test_invalid_prediction_class_or_missing_row_rejected(self):
        pairs, labels, rows = self.population()
        altered = deepcopy(rows)
        altered[0]["predicted_class"] = "2"
        with self.assertRaises(ValueError):
            baseline.metrics_from_rows(altered, pairs, labels)
        with self.assertRaises(ValueError):
            baseline.metrics_from_rows(rows[:-1], pairs, labels)

    def test_file_identity_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "fixture.json"
            path.write_text('{"a":1}\n')
            references = {"fixture.json": baseline.sha256_file(path)}
            baseline.verify_hashes(root, references)
            path.write_text('{"a":2}\n')
            with self.assertRaisesRegex(ValueError, "modificada"):
                baseline.verify_hashes(root, references)


if __name__ == "__main__":
    unittest.main()
