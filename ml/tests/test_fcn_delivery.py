"""Recuperación/verificación #123 con ledger y costes exclusivamente ficticios."""
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fcn_experiment as experiment
from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json
import test_attempt_ledger as ledger_fixtures
import test_fcn_costs as cost_fixtures


class FCNDeliveryTests(unittest.TestCase):
    def setUp(self):
        # Reutiliza únicamente el constructor del fixture, sin ejecutar su suite.
        fixture = cost_fixtures.FCNCostTests(
            "test_measured_contract_exact_110_calls_and_original_window_selection")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        self.costs, self.observations = fixture.run_measurement()
        # El runner real conserva el máximo de ambos procesos con este origen.
        self.costs["resources"]["process_peak_RSS_bytes"]["source"] = "maximum_of_fit_and_finalize_process_peaks"
        self.reports, self.models = self.root / "reports", self.root / "models"
        self.directory = self.reports / experiment.FIT_ID
        self.directory.mkdir(parents=True)
        self.models.mkdir()
        self.rows = [{**row, "target_class": i % 2} for i, row in enumerate(fixture.rows)]
        self.ids = [row["window_id"] for row in self.rows]
        self.identity = {"scope": "FABRICATED_METADATA_ONLY",
            "population_ids_sha256": digest_json(self.ids),
            "reference_rows_sha256": digest_json([
                {k: row[k] for k in ("window_id", "target_class", "group_id")}
                for row in self.rows])}
        self.contract = {"cost_policy": fixture.policy, "evaluation_identity": self.identity}
        self.impl = {"files": {"fixture_source.py": "a" * 64}, "sha256": "b" * 64}
        history, _ = ledger_fixtures.fixture_history(self.root)
        self.ledger = AttemptLedger(self.root / "fixture_attempts.json", history)
        experiment.write_json(self.reports / "ledger_before.json", self.ledger.read())
        self.ledger.reserve(experiment.FIT_ID, ledger_fixtures.prereg())
        self.ledger.transition(experiment.FIT_ID, "STARTED")
        predictions, scores = [1] * len(self.rows), [.8] * len(self.rows)
        metrics = experiment.evaluate(self.rows, predictions, scores, self.identity)
        experiment.write_json(self.directory / "reload_predictions.json", {
            "ids": self.ids, "predictions": predictions, "scores": scores, "metrics": metrics})
        experiment.write_json(self.directory / "costs.json", self.costs)
        experiment.write_json(self.directory / "cost_observations.json", self.observations)
        self.result = {"state": "ISSUE123_COMPLETED_LOCAL", "cost_status": "MEASURED",
            "reload_state": "PASS", "buffers_unchanged": True, "implementation": self.impl,
            "selected_epoch": 2, "metrics": metrics, "artifacts": {}}
        self.persist_result()

        stack = self.enterContext(ExitStack())
        stack.enter_context(patch.object(experiment, "paths", return_value=(self.reports, self.models)))
        stack.enter_context(patch.object(experiment, "check_prereg", return_value={"fixture": True}))
        stack.enter_context(patch.object(experiment, "implementation", return_value=self.impl))
        stack.enter_context(patch.object(experiment, "load_metadata", return_value=(self.contract, {"validation": self.rows})))
        stack.enter_context(patch.object(experiment, "ledger_for", return_value=self.ledger))
        for name in ("runtime_environment", "load_amplitudes", "measure_inference_costs", "train_epochs"):
            stack.enter_context(patch.object(experiment, name, side_effect=AssertionError("No execution during delivery verification")))
        stack.enter_context(patch.object(experiment.torch, "load", side_effect=AssertionError("No model loading")))
        stack.enter_context(patch.object(experiment.torch.cuda, "is_available", side_effect=AssertionError("No CUDA inspection")))
        self.enterContext(redirect_stdout(io.StringIO()))

    def persist_result(self):
        self.result["artifacts"] = {
            (self.directory / name).relative_to(self.root).as_posix(): experiment.sha(self.directory / name)
            for name in ("reload_predictions.json", "costs.json", "cost_observations.json")}
        experiment.write_json(self.directory / "result.json", self.result,
                              replace=(self.directory / "result.json").exists())

    def complete(self):
        experiment.complete_delivery(self.ledger, self.reports, self.directory, 2)

    def test_verify_complete_uses_persisted_evidence_and_is_read_only(self):
        self.complete()
        files = [self.ledger.path, self.reports / "ledger_before.json", self.reports / "ledger_after.json",
                 *self.directory.iterdir()]
        before = {path: path.read_bytes() for path in files}
        result = experiment.verify(self.root, {})
        self.assertEqual(result["metrics"]["total"], 100)
        self.assertEqual(before, {path: path.read_bytes() for path in files})

    def test_result_without_terminal_event_recovers_once_without_new_reservation(self):
        with self.assertRaisesRegex(ValueError, "terminal"):
            experiment.verify(self.root, {})
        prior = deepcopy(self.ledger.read()["events"])
        result = experiment.finalize(self.root, {})
        after = self.ledger.read()["events"]
        self.assertEqual(after[:-1], prior)
        self.assertEqual(after[-1]["state"], "COMPLETED")
        self.assertEqual(result["selected_epoch"], 2)
        self.assertEqual(self.ledger.budget()["categories"]["screening"]["used"], 2)
        experiment.finalize(self.root, {})
        self.assertEqual(after, self.ledger.read()["events"])

    def test_terminal_result_hash_rejects_later_content_change(self):
        self.complete()
        changed = experiment.read_json(self.directory / "result.json")
        changed["untrusted_note"] = "fixture alteration after completion"
        experiment.write_json(self.directory / "result.json", changed, replace=True)
        with self.assertRaisesRegex(ValueError, "hash terminal"):
            experiment.verify(self.root, {})

    def test_cost_observations_must_reproduce_costs_even_with_matching_file_hashes(self):
        # Sella una entrega ficticia incoherente para alcanzar la comprobación
        # semántica, no solo el hash del archivo alterado.
        changed = deepcopy(self.observations)
        changed["measurements"][0]["elapsed_seconds"] += 1.0
        experiment.write_json(self.directory / "cost_observations.json", changed, replace=True)
        self.persist_result()
        self.complete()
        with self.assertRaisesRegex(ValueError, "Costes no reproducibles"):
            experiment.verify(self.root, {})

    def test_reload_ids_cannot_be_reordered_even_with_matching_hashes(self):
        record = experiment.read_json(self.directory / "reload_predictions.json")
        record["ids"].reverse()
        experiment.write_json(self.directory / "reload_predictions.json", record, replace=True)
        self.persist_result()
        self.complete()
        with self.assertRaisesRegex(ValueError, "Orden de IDs"):
            experiment.verify(self.root, {})

    def test_failed_attempt_cannot_be_promoted_using_existing_result(self):
        self.ledger.transition(experiment.FIT_ID, "FAILED", reason="fixture failure")
        before = self.ledger.read()
        with self.assertRaisesRegex(ValueError, "terminal"):
            experiment.finalize(self.root, {})
        self.assertEqual(before, self.ledger.read())
        self.assertFalse((self.reports / "ledger_after.json").exists())

    def test_interrupted_finalization_is_not_reexecuted(self):
        # Simula corte después de comenzar, antes de existir entrega completa.
        (self.directory / "result.json").unlink()
        experiment.write_json(self.directory / "training_finished.json", {"artifacts": {}})
        experiment.write_json(self.directory / "finalization_started.json", {"fixture": True})
        before = self.ledger.read()
        with self.assertRaisesRegex(RuntimeError, "Finalización previa incierta"):
            experiment.finalize(self.root, {})
        self.assertEqual(before, self.ledger.read())


if __name__ == "__main__":
    unittest.main()
