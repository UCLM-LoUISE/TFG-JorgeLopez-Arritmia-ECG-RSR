"""#123: integración artificial CPU, persistencia y contabilidad temporal.

Todas las reservas de esta suite pertenecen a ledgers fabricados en
TemporaryDirectory. No se abre el ledger ni desarrollo científicos reales.
"""
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import fcn_experiment as experiment
from attempt_ledger import AttemptLedger
from fcn_model import (FCN, class_weights, configure_determinism,
                       fit_normalizer, make_optimizer)
from test_attempt_ledger import fixture_history, prereg


def setUpModule():
    configure_determinism(cuda=False)


def fabricated_rows(labels):
    return [{"window_id": f"fabricated_{i}", "target_class": int(y),
             "group_id": "fixture_group"} for i, y in enumerate(labels)]


def fixture_identity(rows):
    return {"scope": "FABRICATED_CPU_ONLY",
            "population_ids_sha256": experiment.digest_json([r["window_id"] for r in rows]),
            "reference_rows_sha256": experiment.digest_json(rows)}


class EarlyStoppingTests(unittest.TestCase):
    def test_first_epoch_exact_ties_and_eight_consecutive_non_improvements(self):
        selector = experiment.EarlyStopping(patience=8)
        self.assertEqual(selector.update(1, .4), (True, False))
        for epoch in range(2, 9):
            self.assertEqual(selector.update(epoch, .4), (False, False))
        self.assertEqual(selector.update(9, .4), (False, True))
        self.assertEqual(selector.best_epoch, 1)
        self.assertEqual(selector.bad, 8)

    def test_strict_improvement_below_family_margin_resets_patience(self):
        selector = experiment.EarlyStopping(patience=8)
        selector.update(1, .4)
        selector.update(2, .3)
        self.assertEqual(selector.update(3, .400001), (True, False))
        self.assertEqual(selector.best_epoch, 3)
        self.assertEqual(selector.bad, 0)

    def test_nonfinite_selection_score_fails(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                experiment.EarlyStopping().update(1, value)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_atomic_create_refuses_overwrite_and_explicit_replace_works(self):
        path = self.root / "result.json"
        experiment.write_json(path, {"value": 1})
        before = path.read_bytes()
        with self.assertRaises(FileExistsError):
            experiment.write_json(path, {"value": 2})
        self.assertEqual(path.read_bytes(), before)
        experiment.write_json(path, {"value": 3}, replace=True)
        self.assertEqual(experiment.read_json(path), {"value": 3})
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_interrupted_fsync_leaves_no_partial_result(self):
        path = self.root / "result.json"
        with patch.object(experiment.os, "fsync", side_effect=OSError("fixture disk failure")):
            with self.assertRaises(OSError):
                experiment.write_json(path, {"value": 1})
        self.assertFalse(path.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_replace_failure_preserves_previous_complete_bytes(self):
        path = self.root / "checkpoint.pt"
        experiment.write_bytes(path, b"fixture complete checkpoint")
        with patch.object(experiment.os, "replace", side_effect=OSError("fixture replace failure")):
            with self.assertRaises(OSError):
                experiment.write_bytes(path, b"incomplete replacement", replace=True)
        self.assertEqual(path.read_bytes(), b"fixture complete checkpoint")
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_strict_json_rejects_nonfinite_and_duplicate_keys(self):
        path = self.root / "fixture.json"
        with self.assertRaises(ValueError):
            experiment.write_json(path, {"value": float("nan")})
        self.assertFalse(path.exists())
        for raw in ('{"value": 1, "value": 2}', '{"value": NaN}'):
            path.write_text(raw, encoding="utf-8")
            with self.assertRaises(ValueError):
                experiment.read_json(path)


class TrainingIntegrationTests(unittest.TestCase):
    def test_preregistration_agrees_with_concrete_model_and_optimizer(self):
        root = Path(__file__).resolve().parents[2]
        config = experiment.read_json(root / experiment.CONFIG)
        model = FCN()
        architecture = config["architecture"]
        convs = [m for m in model.features if isinstance(m, torch.nn.Conv1d)]
        norms = [m for m in model.features if isinstance(m, torch.nn.BatchNorm1d)]
        pads = [m for m in model.features if isinstance(m, torch.nn.ConstantPad1d)]
        self.assertEqual([m.out_channels for m in convs], architecture["channels"])
        self.assertEqual([m.kernel_size[0] for m in convs], architecture["kernels"])
        self.assertEqual([list(m.padding) for m in pads], architecture["padding"])
        self.assertEqual(sum(p.numel() for p in model.parameters()), architecture["expected_parameters"])
        self.assertEqual(model.classifier.out_features, architecture["head_logits"])
        for layer in convs:
            self.assertEqual(layer.stride, (architecture["stride"],))
            self.assertEqual(layer.dilation, (architecture["dilation"],))
            self.assertEqual(layer.groups, architecture["groups"])
            self.assertEqual(layer.bias is not None, architecture["bias"])
            self.assertTrue(torch.equal(layer.bias, torch.zeros_like(layer.bias)))
        for layer in norms:
            for name, value in architecture["batchnorm"].items():
                self.assertEqual(getattr(layer, name), value)
            self.assertTrue(torch.equal(layer.weight, torch.ones_like(layer.weight)))
            self.assertTrue(torch.equal(layer.bias, torch.zeros_like(layer.bias)))
            self.assertTrue(torch.equal(layer.running_mean, torch.zeros_like(layer.running_mean)))
            self.assertTrue(torch.equal(layer.running_var, torch.ones_like(layer.running_var)))
        self.assertFalse(any(isinstance(m, torch.nn.Dropout) for m in model.modules()))
        actual_defaults = json.loads(json.dumps(make_optimizer(model).defaults))
        self.assertEqual(config["optimizer"]["name"], "Adam")
        for name, value in config["optimizer"].items():
            if name != "name":
                self.assertEqual(actual_defaults[name], value)
        params = fit_normalizer(np.array([[0., 2.]]), fixture=True)
        self.assertEqual(params["ddof"], config["normalization"]["ddof"])
        self.assertEqual(params["epsilon"], config["normalization"]["epsilon_mv"])
        self.assertEqual(params["dtype_accumulation"], config["normalization"]["accumulation_dtype"])
        self.assertEqual(params["dtype_output"], config["normalization"]["tensor_dtype"])
        self.assertEqual(config["training"]["max_epochs"], 60)
        self.assertEqual(config["training"]["patience"], experiment.EarlyStopping().patience)
        self.assertEqual(config["training"]["batch_sequence"], [16, 8, 4])
        self.assertEqual(config["training"]["ties"], "first_epoch")
        self.assertFalse(config["training"]["drop_last"])
        self.assertFalse(config["training"]["amp"])
        self.assertFalse(config["training"]["scheduler"])
        self.assertFalse(config["training"]["clipping"])
        self.assertEqual(config["seed"], 42)

    def test_complete_population_macro_is_not_mean_of_batch_f1(self):
        rows = fabricated_rows([0, 1, 0, 1, 0, 1])
        predictions = [0, 1, 0, 0, 1, 0]
        scores = [.1, .8, .2, .3, .8, .3]
        complete = experiment.evaluate(rows, predictions, scores, fixture_identity(rows))
        self.assertEqual(complete["confusion_matrix"], [[2, 1, 0], [2, 1, 0]])
        self.assertAlmostEqual(complete["macro_f1"], (4 / 7 + 2 / 5) / 2)
        batch_scores = []
        for start in range(0, 6, 2):
            batch_rows = rows[start:start + 2]
            result = experiment.evaluate(batch_rows, predictions[start:start + 2],
                                         scores[start:start + 2], fixture_identity(batch_rows))
            batch_scores.append(result["macro_f1"])
        self.assertNotAlmostEqual(complete["macro_f1"], sum(batch_scores) / 3)
        self.assertEqual(complete["total"], 6)

    def test_inference_keeps_buffers_and_next_epoch_reenters_train(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(5, 16, 1))
        y = np.array([0, 1, 0, 1, 0], dtype=np.int64)
        validation = rng.normal(size=(4, 16, 1))
        rows = fabricated_rows([0, 1, 0, 1])
        normalizer = fit_normalizer(x, fixture=True)
        model = FCN(window_samples=16, fixture=True)
        modes = []
        hook = model.register_forward_pre_hook(lambda module, _args: modes.append(module.training))
        with tempfile.TemporaryDirectory() as temporary, redirect_stdout(io.StringIO()):
            result = experiment.train_epochs(
                model, make_optimizer(model), x, y, validation, rows, normalizer,
                class_weights(y), fixture_identity(rows), Path(temporary), batch=3,
                max_epochs=2, patience=8, device="cpu", guard=experiment.Guard(), fixture=True)
            self.assertEqual(result["epochs"], 2)
            self.assertEqual(modes, [True, True, False, False] * 2)
            curve = experiment.read_json(Path(temporary) / "curve.json")
            self.assertEqual(len(curve), 2)
            for epoch in curve:
                self.assertEqual(sum(map(sum, epoch["validation_confusion"])), 4)
            before = deepcopy(model.state_dict())
            preds, scores = experiment.infer_batches(model, validation, normalizer, 3, "cpu", fixture=True)
            self.assertEqual(len(preds), len(validation))
            self.assertEqual(len(scores), len(validation))
            for name, value in model.state_dict().items():
                torch.testing.assert_close(value, before[name], rtol=0, atol=0)
        hook.remove()

    def test_resource_limits_raise_before_continuing(self):
        with patch.object(experiment.time, "perf_counter", side_effect=[0., 11.]):
            guard = experiment.Guard(seconds=10)
            with self.assertRaises(experiment.ResourceLimit):
                guard.check()
        with patch.object(experiment, "peak_rss", return_value=101):
            with self.assertRaises(experiment.ResourceLimit):
                experiment.Guard(seconds=7200, rss=100).check()


class LedgerAndDuplicateInvocationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        history, _ = fixture_history(self.root)
        self.ledger = AttemptLedger(self.root / "fixture_attempts.json", history)
        self.reports = self.root / "reports"
        self.models = self.root / "models"
        self.config = {"training": {"batch_sequence": [16, 8, 4]},
                       "smoke": {"initial_id": "fixture_smoke", "retry_ids": ["fixture_retry_1", "fixture_retry_2"]}}

    def mocks(self):
        stack = ExitStack()
        stack.enter_context(patch.object(experiment, "paths", return_value=(self.reports, self.models)))
        stack.enter_context(patch.object(experiment, "check_prereg", return_value={}))
        stack.enter_context(patch.object(experiment, "load_metadata", return_value=({}, {})))
        stack.enter_context(patch.object(experiment, "ledger_for", return_value=self.ledger))
        stack.enter_context(patch.object(experiment, "runtime_environment", side_effect=AssertionError("No GPU access")))
        stack.enter_context(patch.object(experiment, "load_amplitudes", side_effect=AssertionError("No signal access")))
        return stack

    def reserve_fit(self):
        self.ledger.reserve(experiment.FIT_ID, prereg())
        self.ledger.transition(experiment.FIT_ID, "STARTED")

    def reserve_completed_smoke(self):
        self.ledger.reserve("fixture_smoke", prereg("technical_smoke", smoke_kind="initial"))
        self.ledger.transition("fixture_smoke", "STARTED")
        result = {"state": "PASS", "attempt_id": "fixture_smoke", "batch": 16}
        self.ledger.transition("fixture_smoke", "COMPLETED", result=result)
        experiment.write_json(self.reports / "smoke_pass.json", result)
        experiment.write_json(self.reports / "fixture_smoke/result.json", result)

    def test_interruption_preserves_consumed_attempt_and_previous_events(self):
        self.reserve_fit()
        before = deepcopy(self.ledger.read()["events"])
        experiment.finish_failure(self.ledger, experiment.FIT_ID, KeyboardInterrupt("fixture"), self.reports)
        self.assertEqual(experiment.states(self.ledger)[experiment.FIT_ID], "INTERRUPTED")
        self.assertEqual(self.ledger.read()["events"][:len(before)], before)
        self.assertEqual(self.ledger.budget()["prefreeze_scientific"]["used"], 4)
        self.assertEqual(experiment.read_json(self.reports / "failure.json")["state"], "INTERRUPTED")
        with self.assertRaises(ValueError):
            self.ledger.reserve(experiment.FIT_ID, prereg())

    def test_censored_resource_attempt_keeps_cup_and_reason(self):
        self.reserve_fit()
        experiment.finish_failure(self.ledger, experiment.FIT_ID,
                                  experiment.ResourceLimit("fixture RSS"), self.reports)
        self.assertEqual(experiment.states(self.ledger)[experiment.FIT_ID], "CENSORED")
        self.assertEqual(self.ledger.budget()["prefreeze_scientific"]["used"], 4)
        self.assertIn("fixture RSS", experiment.read_json(self.reports / "failure.json")["reason"])

    def test_failure_record_write_error_still_terminates_reserved_attempt(self):
        self.reserve_fit()
        with patch.object(experiment, "write_json", side_effect=OSError("fixture full disk")):
            with self.assertRaises(OSError):
                experiment.finish_failure(self.ledger, experiment.FIT_ID, ValueError("fixture fail"), self.reports)
        self.assertEqual(experiment.states(self.ledger)[experiment.FIT_ID], "FAILED")
        self.assertEqual(self.ledger.budget()["prefreeze_scientific"]["used"], 4)

    def test_second_prepare_cannot_hide_an_existing_family_attempt(self):
        self.reserve_fit()
        before = deepcopy(self.ledger.read())
        with self.mocks(), patch.object(self.ledger, "reserve", side_effect=AssertionError("No extra reserve")):
            with self.assertRaisesRegex(ValueError, "Ya existe intento FCN"):
                experiment.prepare(self.root, self.config)
        self.assertEqual(self.ledger.read(), before)

    def test_second_smoke_rejected_before_runtime_or_new_reservation(self):
        self.reserve_completed_smoke()
        before = deepcopy(self.ledger.read())
        with self.mocks(), patch.object(self.ledger, "reserve", side_effect=AssertionError("No extra reserve")):
            with self.assertRaisesRegex(ValueError, "repetida"):
                experiment.smoke(self.root, self.config, 16)
        self.assertEqual(self.ledger.read(), before)

    def test_second_fit_rejected_before_runtime_or_new_reservation(self):
        self.reserve_completed_smoke()
        self.reserve_fit()
        before = deepcopy(self.ledger.read())
        with self.mocks(), patch.object(self.ledger, "reserve", side_effect=AssertionError("No extra reserve")):
            with self.assertRaisesRegex(ValueError, "Fit ya reservado"):
                experiment.fit(self.root, self.config)
        self.assertEqual(self.ledger.read(), before)

    def test_incomplete_training_cannot_finalize_from_checkpoint_existence(self):
        self.reserve_fit()
        self.models.mkdir()
        (self.models / "checkpoint.pt").write_bytes(b"fabricated incomplete checkpoint")
        with self.mocks():
            with self.assertRaises(FileNotFoundError):
                experiment.finalize(self.root, self.config)
        self.assertEqual(experiment.states(self.ledger)[experiment.FIT_ID], "STARTED")


class CleanProcessCLITests(unittest.TestCase):
    def run_cli(self, *arguments, cwd):
        environment = dict(os.environ, CUDA_VISIBLE_DEVICES="", PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-B", str(Path(experiment.__file__).resolve()), *arguments],
                              cwd=cwd, env=environment, text=True, capture_output=True, timeout=60)

    def test_help_from_empty_directory_has_no_scientific_side_effects(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_cli("--help", cwd=temporary)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("--fixture-check", result.stdout)
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_actual_fixture_cli_train_persist_reload_and_reject_duplicate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "fabricated_cpu"
            result = self.run_cli("--fixture-check", str(output), cwd=root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("FIXTURE_CHECK_PASS_NO_SCIENTIFIC_RESERVATION", result.stdout)
            self.assertIn("FIXTURE_RELOAD_PASS_CPU", result.stdout)
            before = {p.name: p.read_bytes() for p in output.iterdir()}
            self.assertFalse(any("attempt" in p or "ledger" in p for p in before))
            reloaded = self.run_cli("--fixture-reload", str(output), cwd=root)
            self.assertEqual(reloaded.returncode, 0, reloaded.stdout + reloaded.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})
            duplicate = self.run_cli("--fixture-check", str(output), cwd=root)
            self.assertNotEqual(duplicate.returncode, 0)
            self.assertIn("destino nuevo", duplicate.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})


if __name__ == "__main__":
    unittest.main()
