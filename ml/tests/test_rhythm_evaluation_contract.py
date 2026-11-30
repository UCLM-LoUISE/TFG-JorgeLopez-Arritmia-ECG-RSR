"""Integración #120: contratos versionados y metadata autorizada, sin señales.

Las pruebas con metadata local comprueban identidad/orden y no ejecutan ningún
estimador. Si un clon no dispone de los índices privados de desarrollo, solo
esas comprobaciones se omiten explícitamente; el resto usa archivos pequeños.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))
from attempt_ledger import AttemptLedger, CAPS, load_historical_consumption
from cost_protocol import make_cost_policy, validate_cost_policy, validate_cost_record
from evaluation_guards import (CONTRACT_PATH, digest_json, load_evaluation_contract,
                               load_development_indices, validate_scientific_identity)
from operational_evaluation import metrics_from_confusion
from run_issue120_safe_tests import ReadProtection


class SafeRunnerGuardTests(unittest.TestCase):
    def test_reserved_data_rejected_without_opening_any_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            guard = ReadProtection(root)
            for relative in ("ml/data/raw/fake_test/999.atr", "ml/models/fake.joblib",
                             "ml/data/real/fake_capture.csv", "ml/data/processed/unlisted.json"):
                with self.subTest(relative=relative), self.assertRaises(PermissionError):
                    guard("open", (str(root / relative), "r", os.O_RDONLY))
            self.assertEqual(len(guard.denied), 4)
            self.assertFalse(guard.metadata_opened)

    def test_only_authorized_metadata_is_readonly(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            guard = ReadProtection(root)
            path = next(iter(guard.allowed))
            guard("open", (str(path), "r", os.O_RDONLY))
            self.assertEqual(len(guard.metadata_opened), 1)
            with self.assertRaises(PermissionError):
                guard("open", (str(path), "w", os.O_WRONLY))

    def test_alias_cannot_hide_a_forbidden_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "ml/models/fake.joblib"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"fixture_not_a_model")
            alias = root / "fixture_alias"
            alias.symlink_to(target)
            with self.assertRaises(PermissionError):
                ReadProtection(root)("open", (str(alias), "r", os.O_RDONLY))


class LedgerLifecycleTests(unittest.TestCase):
    """La regresión debe funcionar también después de usar la infraestructura."""

    def test_reading_an_absent_ledger_does_not_create_any_file(self):
        from test_attempt_ledger import fixture_history
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history, _ = fixture_history(root)
            target = root / "future" / "attempts.json"
            ledger = AttemptLedger(target, history)
            self.assertEqual(ledger.budget()["new_reserved_attempts"], 0)
            ledger.read()
            self.assertFalse(target.exists())
            self.assertFalse(target.parent.exists())

    def test_existing_ledger_with_reservation_is_not_a_test_failure(self):
        from test_attempt_ledger import fixture_history, prereg
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history, sources = fixture_history(root)
            target = root / "future" / "attempts.json"
            register = AttemptLedger(target, history)
            register.reserve("fixture_reserved_no_execution", prereg())
            before = target.read_bytes()
            case = LocalDevelopmentMetadataTests(
                "test_read_only_historical_consumption_no_real_ledger_creation")
            case.contract = {"historical_ledger_sources": sources,
                             "historical_budget_snapshot": history,
                             "future_ledger_path": "future/attempts.json"}
            with patch.dict(globals(), ROOT=root):
                case.test_read_only_historical_consumption_no_real_ledger_creation()
            self.assertEqual(target.read_bytes(), before)
            self.assertEqual(register.budget()["new_reserved_attempts"], 1)


class VersionedContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load_evaluation_contract(ROOT)
        cls.historical = json.loads((ROOT / "ml/data/manifests/rhythm_initial_baselines_v1.json").read_text())

    def test_config_and_implementations_have_valid_identity(self):
        self.assertEqual(self.contract["config_hash"], digest_json({
            k: v for k, v in self.contract.items() if k != "config_hash"}))
        validate_scientific_identity(self.contract["evaluation_identity"], self.contract["evaluation_identity"])
        self.assertEqual(self.contract["budget_caps"], CAPS)

    def test_populations_and_gates_are_not_future_results(self):
        expected = {"train": (4165, {"0": 3883, "1": 282}, 27),
                    "validation": (1154, {"0": 1019, "1": 135}, 8)}
        for split, (total, counts, groups) in expected.items():
            actual = self.contract["population"][split]
            self.assertEqual((actual["windows"], actual["by_class"], actual["groups"]),
                             (total, counts, groups))
        self.assertTrue(all(v == 0 for v in self.contract["scientific_consumption_issue120"].values()))
        for template in self.contract["method_templates"].values():
            self.assertEqual(template["state"], "PREREG_TEMPLATE_READY")
            self.assertFalse(template["method_preregistered"])
            self.assertFalse(template["scientific_attempt_reserved"])
            self.assertTrue(all(v is None for v in template["specific_fields"].values()))

    def test_historical_regression_only_from_saved_matrices(self):
        historical = {"dummy": self.historical["dummy"]["metrics"],
                      "rf_g2_10s": self.historical["rf_reuse"]["result"]["metrics"]}
        metrics = ("macro_f1", "balanced_accuracy", "recall_AFIB", "recall_N",
                   "precision_N", "precision_AFIB", "f1_N", "f1_AFIB")
        for name, saved in historical.items():
            with self.subTest(name=name):
                frozen = self.contract["historical_matrix_regression"][name]
                self.assertEqual(frozen["matrix"], saved["confusion_matrix"])
                matrix = [row + [0] for row in saved["confusion_matrix"]]
                calculated = metrics_from_confusion(matrix)
                for key in metrics:
                    self.assertAlmostEqual(calculated[key], saved[key], delta=1e-15)
                self.assertEqual(calculated["total"], 1154)
                self.assertEqual(calculated["coverage"], 1.0)
                self.assertEqual(json.loads(json.dumps(calculated, allow_nan=False)), calculated)

    def test_cost_template_valid_and_not_measured(self):
        validate_cost_policy(self.contract["cost_policy"])
        validate_cost_record(self.contract["cost_record_template"], self.contract["cost_policy"])
        self.assertEqual(self.contract["cost_record_template"]["status"], "TEMPLATE_NOT_EXECUTED")
        self.assertEqual(self.contract["cost_policy"]["selected_window_ids_sha256"],
                         "d74e71e847a920c00fda7e9d1b6985829d465414474dcf871721865aa422da3a")
        self.assertFalse(self.contract["future_ledger_created_in_issue120"])

    def test_future_ledger_compatible_with_historical_filename_guard(self):
        self.assertEqual(self.contract["future_ledger_path"], "ml/reports/rhythm_v1/sprint09/attempts.json")
        self.assertNotIn("ledger", Path(self.contract["future_ledger_path"]).name)

    def test_unknown_config_rejected_before_resolve_or_open(self):
        with patch.object(Path, "resolve", side_effect=AssertionError("resolve invoked")), \
                patch.object(Path, "read_text", side_effect=AssertionError("reader invoked")):
            with self.assertRaises(PermissionError):
                load_evaluation_contract(ROOT, "fake/test/config.json")

    def test_invalid_index_path_rejected_before_data_reader(self):
        changed = deepcopy(self.contract)
        changed["development_index_refs"]["common_validation.jsonl"]["path"] = "fake/test/reference.jsonl"
        # La identidad del contrato se compara antes de abrir sus referencias.
        with patch.object(Path, "read_bytes") as spy:
            with self.assertRaises(ValueError):
                load_development_indices(ROOT, changed)
            # load_evaluation_contract sí hashea fuentes públicas conocidas,
            # con open('rb'); ninguna lectura de índices llega a read_bytes.
            spy.assert_not_called()


class LocalDevelopmentMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load_evaluation_contract(ROOT)
        refs = cls.contract["development_index_refs"]
        if any(not (ROOT / ref["path"]).is_file() for ref in refs.values()):
            raise unittest.SkipTest("Índices locales de desarrollo no disponibles; no se reconstruyen.")
        cls.rows, cls.common = load_development_indices(ROOT, cls.contract)

    def test_identity_order_and_afib_support(self):
        for split, expected in (("train", {"mitdb_subject_201_202": 111, "mitdb_subject_210": 169,
                                           "mitdb_subject_222": 2}),
                                ("validation", {"mitdb_subject_203": 126, "mitdb_subject_217": 9})):
            actual = {}
            for row in self.rows[split]:
                if row["target_class"] == 1:
                    actual[row["group_id"]] = actual.get(row["group_id"], 0) + 1
            self.assertEqual(actual, expected)
        train = self.rows["train"]
        clocks = {r["clock_id"] for r in train if r["record_id"] in ("201", "202")}
        self.assertEqual(clocks, {"mitbih_original/1.0.0/201/epoch_0", "mitbih_original/1.0.0/202/epoch_0"})

    def test_cost_population_exactly_inherits_historical_ids(self):
        historical = json.loads((ROOT / "ml/configs/rhythm_v1/comparacion_duracion_v1.json").read_text())
        generated = make_cost_policy(self.common, self.contract["historical_identities"]["phase_a"],
                                     historical_policy=historical["cost_policy"])
        self.assertEqual(generated, self.contract["cost_policy"])

    def test_read_only_historical_consumption_no_real_ledger_creation(self):
        specs = self.contract["historical_ledger_sources"]
        if any(not (ROOT / spec["path"]).is_file() for spec in specs):
            self.skipTest("Ledgers históricos locales no disponibles.")
        actual = load_historical_consumption(ROOT, specs)
        self.assertEqual(actual, self.contract["historical_budget_snapshot"])
        future = ROOT / self.contract["future_ledger_path"]
        before = future.read_bytes() if future.exists() else None
        ledger = AttemptLedger(future, actual)
        budget_before = ledger.budget()
        ledger.read()
        self.assertEqual(ledger.budget(), budget_before)
        after = future.read_bytes() if future.exists() else None
        self.assertEqual(after, before)
        # Cero reservas es propio de un archivo ausente, no del uso futuro.
        if before is None:
            self.assertEqual(budget_before["prefreeze_scientific"], {"maximum": 36, "used": 3, "remaining": 33})
            self.assertEqual(budget_before["new_reserved_attempts"], 0)


if __name__ == "__main__":
    unittest.main()
