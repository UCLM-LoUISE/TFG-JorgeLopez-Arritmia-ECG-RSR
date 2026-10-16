"""H4: auditoría longitudinal con historias inventadas en TemporaryDirectory.

No abre evidencia científica real ni ejecuta CUDA/forward. Los casos de cadena
usan el validador real de #120; solo se simula el checkpoint técnico, cuya carga
segura CPU ya se prueba en test_tst_zerveas_smoke.CheckpointValidationTests.
"""
from contextlib import ExitStack
from copy import deepcopy
import builtins
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import tst_zerveas_history_verify as historical
import tst_zerveas_smoke as smoke
import test_tst_zerveas_smoke as fixture_tests
from attempt_ledger import AttemptLedger
from test_attempt_ledger import prereg


class HistoricalFixture(fixture_tests.LedgerCase):
    def setUp(self):
        super().setUp()
        self.directory = self.root / smoke.REPORTS
        self.directory.mkdir(parents=True)
        self.contract["config_hash"] = self.config["contract_sha256"]
        for name in smoke.IMPLEMENTATION:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == smoke.CONFIG:
                smoke.write_json(path, self.config)
            else:
                path.write_bytes(b"# fabricated implementation metadata; never imported\n")
        lock = self.root / "ml/requirements-ritmos.lock.txt"
        lock.write_text("fixture-package==0.0\n", encoding="utf-8")
        self.implementation = smoke.implementation(self.root)
        smoke.write_json(self.directory / "ledger_before.json", self.ledger.read())
        self.before_count = len(self.ledger.read()["events"])
        libraries = {name: "fixture" for name in ("torch", "numpy", "psutil")}
        self.entry = prereg(
            "technical_smoke", "TST_Zerveas", "tst_zerveas_supervised_v1", smoke_kind="initial",
            configuration_sha256=self.config["config_hash"], fixture=deepcopy(smoke.FIXTURE),
            recipe_ref=smoke.PREPARATION_REF, population_sha256=smoke.digest_json(smoke.FIXTURE),
            representation="raw_sequence_3600x1", parameters=self.config["architecture"],
            code_sha256=smoke.digest_json(self.implementation),
            protocol_ref="rhythm_evaluation_preregistration_v1/1.0.0/" + self.config["contract_sha256"],
            environment={"python_version": "3.12.3", "platform": "fabricated CPU test metadata",
                         "libraries": libraries, "dependencies_sha256": smoke.digest_json(libraries)},
            resources={"compute_backend": "cuda", "cpu_threads": 4, "maximum_wall_seconds": 900,
                       "maximum_process_rss_bytes": 10 * 1024**3, "gpu_device": "fixture GPU"})
        self.ledger.reserve(self.attempt_id, self.entry)
        self.ledger.transition(self.attempt_id, "STARTED")
        result = self.result()
        seal_path = self.directory / "preregistration.json"
        sealed = smoke.read_json(seal_path)
        sealed.update(contract_sha256=self.contract["config_hash"], requirements_sha256=smoke.sha(lock),
                      ledger_before_sha256=smoke.sha(self.directory / "ledger_before.json"))
        smoke.write_json(seal_path, sealed, replace=True)
        result["preregistration_sha256"] = smoke.sha(seal_path)
        smoke.write_json(self.directory / "result.json", result, replace=True)
        self.ledger.transition(self.attempt_id, "COMPLETED",
                               result={"result_sha256": smoke.sha(self.directory / "result.json")})
        self.anchors = {name: smoke.sha(self.directory / filename) for name, filename in (
            ("preregistration", "preregistration.json"), ("result", "result.json"),
            ("checkpoint", "checkpoint.pt"), ("ledger_before", "ledger_before.json"))}
        self.anchors["ledger_after"] = smoke.sha(self.path)
        backup = self.root / "private_fixture_backup"
        backup.mkdir()
        (backup / "unchanged.txt").write_text("fictional backup must remain intact\n", encoding="utf-8")
        # El preflight comprueba también existencia de autoridades delegadas.
        # Son placeholders ficticios: load_evaluation_contract se sustituye solo
        # por el contrato del fixture; nunca se leen autoridades científicas reales.
        for relative in historical.AUTHORIZED_PATHS:
            path = self.root / relative
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}\n", encoding="utf-8")

    def snapshot(self):
        return {path.relative_to(self.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in self.root.rglob("*") if path.is_file() and not path.is_symlink()}

    def verify_fixture(self):
        """Guardas observables para todas las rutas PASS/FAIL de esta suite."""
        from tst_zerveas_model import TSTZerveas
        before = self.snapshot()
        original_builtin, original_io, original_os = builtins.open, io.open, os.open
        def readonly_open(original):
            def guarded(file, mode="r", *args, **kwargs):
                if isinstance(mode, str) and any(flag in mode for flag in ("w", "a", "x", "+")):
                    raise AssertionError("historical verifier attempted a write")
                return original(file, mode, *args, **kwargs)
            return guarded
        def readonly_os(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                raise AssertionError("historical verifier attempted os.open for writing")
            return original_os(path, flags, *args, **kwargs)
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(historical, "ANCHORS", self.anchors))
                stack.enter_context(patch.object(smoke, "load_evaluation_contract", return_value=self.contract))
                stack.enter_context(patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}))
                stack.enter_context(patch.object(builtins, "open", side_effect=readonly_open(original_builtin)))
                stack.enter_context(patch.object(io, "open", side_effect=readonly_open(original_io)))
                stack.enter_context(patch.object(os, "open", side_effect=readonly_os))
                for name in ("reserve", "transition", "save_draft", "_write"):
                    stack.enter_context(patch.object(AttemptLedger, name,
                        side_effect=AssertionError("historical verifier cannot mutate ledger")))
                for name in ("execute", "prepare", "worker", "reconcile", "verify", "runtime_environment"):
                    stack.enter_context(patch.object(smoke, name,
                        side_effect=AssertionError("historical verifier cannot execute campaign")))
                for name in ("is_available", "init", "_lazy_init", "manual_seed_all", "manual_seed",
                             "mem_get_info", "current_device", "get_device_properties"):
                    stack.enter_context(patch.object(torch.cuda, name,
                        side_effect=AssertionError("historical verifier cannot query CUDA")))
                stack.enter_context(patch.object(TSTZerveas, "forward",
                    side_effect=AssertionError("historical verifier cannot run production forward")))
                return historical.verify_history(self.root)
        finally:
            self.assertEqual(self.snapshot(), before, "verification changed evidence or backup bytes")

    def add_later(self, state="COMPLETED", family="SVM_RBF"):
        attempt = "fixture_later_" + family.lower()
        self.ledger.reserve(attempt, prereg("screening", family))
        self.ledger.transition(attempt, "STARTED")
        if state == "COMPLETED":
            self.ledger.transition(attempt, "COMPLETED", result={"fixture_only": True})
        return attempt

    def assert_rejected(self):
        result = self.verify_fixture()
        self.assertEqual(result["HISTORICAL_TST_SMOKE_VERIFIED"], "FAIL", result)
        self.assertTrue(result["reason"].strip())
        self.assertTrue(result["failure_phase"].strip())
        self.assertIs(result["smoke_reexecuted"], False)
        return result

    def replace_ledger(self, data, *, repair_chain=False):
        """Permite distinguir rechazo de cadena rota y de historia reescrita."""
        if repair_chain:
            previous = smoke.digest_json({key: value for key, value in data.items() if key != "events"})
            for number, event in enumerate(data["events"], 1):
                event.update(sequence=number, previous_sha256=previous)
                event["sha256"] = smoke.digest_json({key: value for key, value in event.items() if key != "sha256"})
                previous = event["sha256"]
        smoke.write_json(self.path, data, replace=True)


class HistoricalContinuityTests(HistoricalFixture):
    def test_original_completed_history_passes_without_writing(self):
        result = self.verify_fixture()
        self.assertEqual(result["HISTORICAL_TST_SMOKE_VERIFIED"], "PASS")
        self.assertEqual(result["historical_event_prefix_length_before"], self.before_count)
        self.assertEqual(result["historical_event_prefix_length_through_completion"], self.before_count + 3)
        self.assertEqual(result["subsequent_event_count"], 0)
        self.assertEqual(result["historical_hashes"], self.anchors)
        self.assertIs(result["smoke_reexecuted"], False)

    def test_later_svm_completed_preserves_tst_despite_changed_global_budget(self):
        self.add_later()
        with self.assertRaises(ValueError):
            smoke.assert_budget(self.ledger, allow_attempt=True)
        result = self.verify_fixture()
        self.assertEqual(result["HISTORICAL_TST_SMOKE_VERIFIED"], "PASS")
        self.assertEqual(self.ledger.budget()["prefreeze_scientific"]["used"], 5)
        self.assertEqual(result["global_budget_observed"]["prefreeze_scientific"]["used"], 5)
        self.assertEqual(result["subsequent_event_count"], 3)
        self.assertEqual(result["historical_budget_reference"]["scientific_fits"]["used"], 4)

    def test_valid_other_family_started_does_not_block_historical_verification(self):
        self.add_later(state="STARTED", family="LightGBM")
        with self.assertRaises(ValueError):
            smoke.assert_budget(self.ledger, allow_attempt=True)
        result = self.verify_fixture()
        self.assertEqual(result["HISTORICAL_TST_SMOKE_VERIFIED"], "PASS")
        self.assertEqual(result["subsequent_event_count"], 2)

    def test_successive_completed_and_started_future_attempts_keep_original_anchor(self):
        self.add_later()
        self.add_later(state="STARTED", family="LightGBM")
        original = deepcopy(self.anchors)
        self.assertEqual(self.verify_fixture()["HISTORICAL_TST_SMOKE_VERIFIED"], "PASS")
        self.assertEqual(self.anchors, original)
        self.assertNotEqual(smoke.sha(self.path), self.anchors["ledger_after"])

    def test_later_tst_scientific_fit_is_distinct_from_the_historical_smoke(self):
        self.add_later(family="TST_Zerveas")
        self.assertEqual(self.verify_fixture()["HISTORICAL_TST_SMOKE_VERIFIED"], "PASS")


class HistoricalEvidenceAttackTests(HistoricalFixture):
    def test_altered_preregistration_result_checkpoint_and_snapshot_are_rejected(self):
        for filename in ("preregistration.json", "result.json", "checkpoint.pt", "ledger_before.json"):
            path = self.directory / filename
            before = path.read_bytes()
            path.write_bytes(before + b" ")
            try:
                with self.subTest(filename=filename):
                    self.assert_rejected()
            finally:
                path.write_bytes(before)

    def test_changed_configuration_or_production_source_is_rejected(self):
        for relative in smoke.IMPLEMENTATION:
            path = self.root / relative
            before = path.read_bytes()
            path.write_bytes(before + b"\n# altered fixture identity\n")
            try:
                with self.subTest(relative=relative):
                    self.assert_rejected()
            finally:
                path.write_bytes(before)

    def test_changed_initial_history_is_rejected_even_after_rehashing_chain(self):
        data = self.ledger.read()
        data["events"][0]["timestamp_utc"] = "2025-01-01T00:00:00+00:00"
        self.replace_ledger(data, repair_chain=True)
        self.assert_rejected()

    def test_missing_tst_reserved_started_or_completed_event_is_rejected(self):
        original = self.ledger.read()
        for state in ("RESERVED", "STARTED", "COMPLETED"):
            altered = deepcopy(original)
            altered["events"] = [event for event in altered["events"]
                                 if not (event["attempt_id"] == self.attempt_id and event["state"] == state)]
            self.replace_ledger(altered, repair_chain=True)
            with self.subTest(state=state):
                self.assert_rejected()
            self.replace_ledger(original)

    def test_reordered_or_duplicated_tst_events_are_rejected(self):
        original = self.ledger.read()
        cases = []
        swapped = deepcopy(original)
        swapped["events"][-2], swapped["events"][-1] = swapped["events"][-1], swapped["events"][-2]
        cases.append(swapped)
        for offset in (-3, -2, -1):
            duplicated = deepcopy(original)
            duplicated["events"].append(deepcopy(duplicated["events"][offset]))
            cases.append(duplicated)
        for number, altered in enumerate(cases):
            self.replace_ledger(altered, repair_chain=True)
            with self.subTest(case=number):
                self.assert_rejected()
            self.replace_ledger(original)

    def test_tst_remaining_started_is_not_historically_complete(self):
        data = self.ledger.read()
        data["events"].pop()
        self.replace_ledger(data)
        self.assert_rejected()

    def test_wrong_terminal_result_hash_is_rejected_even_with_valid_event_chain(self):
        data = self.ledger.read()
        data["events"][-1]["result"]["result_sha256"] = "f" * 64
        self.replace_ledger(data, repair_chain=True)
        self.assert_rejected()

    def test_corrupt_future_event_is_not_ignored_as_unrelated(self):
        self.add_later()
        data = self.ledger.read()
        data["events"][-1]["sha256"] = "0" * 64
        self.replace_ledger(data)
        self.assert_rejected()

    def test_missing_live_ledger_does_not_reset_history_or_create_replacement(self):
        self.path.unlink()
        self.assert_rejected()
        self.assertFalse(self.path.exists())


class HistoricalPathTests(HistoricalFixture):
    def test_unauthorized_live_ledger_path_is_rejected_before_open(self):
        self.contract["future_ledger_path"] = "ml/data/test/unauthorized.atr"
        target = self.root / self.contract["future_ledger_path"]
        target.parent.mkdir(parents=True)
        target.write_bytes(b"forbidden fixture sentinel")
        original = Path.read_bytes
        def deny_target(path):
            if path == target:
                raise AssertionError("unauthorized path reached reader")
            return original(path)
        # El snapshot del helper también lee los archivos; bloquear solo dentro
        # de la invocación del verificador, no durante el inventario del fixture.
        verify = historical.verify_history
        with patch.object(historical, "verify_history", side_effect=lambda root: (
                self._verify_with_denied_reader(verify, root, deny_target))):
            self.assert_rejected()

    @staticmethod
    def _verify_with_denied_reader(verify, root, reader):
        with patch.object(Path, "read_bytes", reader):
            return verify(root)

    def test_symlinked_evidence_or_source_is_rejected(self):
        for relative in (smoke.REPORTS + "/checkpoint.pt", smoke.REPORTS + "/result.json",
                         smoke.IMPLEMENTATION[1]):
            path = self.root / relative
            target = self.root / "unauthorized_fixture_target"
            before = path.read_bytes()
            target.write_bytes(before)
            path.unlink()
            path.symlink_to(target)
            try:
                with self.subTest(relative=relative):
                    self.assert_rejected()
            finally:
                path.unlink()
                path.write_bytes(before)
                target.unlink()

    def test_unauthorized_historical_source_is_rejected_without_reading_annotations(self):
        self.contract["historical_ledger_sources"][0]["path"] = "ml/data/test/forbidden.atr"
        self.assert_rejected()


class HistoricalImportSafetyTests(unittest.TestCase):
    def test_import_and_cli_help_have_no_data_cuda_or_write_side_effects(self):
        source = Path(__file__).resolve().parents[1] / "src/rhythm"
        script = """
import importlib, os, runpy, sys
import torch
def guard(event, args):
    if event == 'open':
        path, mode, flags = args
        if isinstance(path, (str, bytes, os.PathLike)):
            name = os.fsdecode(path).replace('\\\\', '/')
            if any(part in name for part in ('/ml/data/', '/ml/models/', '/ml/reports/')):
                raise AssertionError('protected data opened')
        if isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            raise AssertionError('write attempted')
sys.addaudithook(guard)
def forbidden(*args, **kwargs):
    raise AssertionError('CUDA query not permitted')
for name in ('is_available','init','_lazy_init','manual_seed_all','manual_seed','mem_get_info'):
    setattr(torch.cuda, name, forbidden)
sys.path.insert(0, sys.argv[1])
if sys.argv[2] == 'help':
    sys.argv = ['tst_zerveas_history_verify.py', '--help']
    runpy.run_module('tst_zerveas_history_verify', run_name='__main__')
else:
    importlib.import_module('tst_zerveas_history_verify')
    print('HISTORICAL_IMPORT_SAFE')
"""
        for mode in ("import", "help"):
            completed = subprocess.run([sys.executable, "-B", "-c", script, str(source), mode],
                capture_output=True, text=True, timeout=45,
                env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1"})
            with self.subTest(mode=mode):
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                self.assertIn("HISTORICAL_IMPORT_SAFE" if mode == "import" else "usage:", completed.stdout)


if __name__ == "__main__":
    unittest.main()
