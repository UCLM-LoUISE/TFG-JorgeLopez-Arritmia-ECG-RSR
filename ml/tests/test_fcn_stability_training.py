"""#139 artificial CPU fixtures only; run exclusively through its safe harness."""
from contextlib import redirect_stdout
from copy import deepcopy
import inspect
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import fcn_stability_training as training
import fcn_experiment as original
import fcn_model as fcn


class Guard:
    def check(self):
        return None


def rows(labels, prefix):
    return [{"window_id": f"fabricated_{prefix}_{i}", "target_class": int(label),
             "group_id": f"fabricated_group_{prefix}"} for i, label in enumerate(labels)]


def identity():
    return {"scope": "ISSUE139_FABRICATED_CPU_ONLY"}


class EpochLoggingFixtures(unittest.TestCase):
    def test_production_epoch_logging_serializes_artificial_seed_and_control_rows(self):
        records = [
            {"epoch": 1, "train_weighted_loss": 0.75, "training_seconds": 0.01,
             "validation_macro_f1": 0.5, "validation_confusion": [[2, 0, 0], [2, 0, 0]],
             "improved": True, "patience_counter": 0, "validation_seconds": 0.02,
             "selection_seconds": 0.001},
            {"epoch": 1, "train_weighted_loss": 0.75, "training_seconds": 0.01,
             "checkpoint_policy": "final_fixed_epoch_no_heldout_selection"},
        ]
        for row in records:
            with self.subTest(row=row):
                before = deepcopy(row)
                output = io.StringIO()
                with redirect_stdout(output), patch("builtins.print", wraps=print) as emit:
                    training._log_epoch(row, fixture=False)
                self.assertEqual(json.loads(output.getvalue()), row)
                emit.assert_called_once_with(
                    json.dumps(row, sort_keys=True, allow_nan=False), flush=True)
                self.assertEqual(row, before)

    def test_production_epoch_logging_rejects_nonfinite_json_without_output(self):
        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(ValueError):
            training._log_epoch({"epoch": 1, "train_weighted_loss": float("nan")},
                                fixture=False)
        self.assertEqual(output.getvalue(), "")


class TrainingFixtures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = {"reports": self.root / "reports", "models": self.root / "models"}
        self.train_rows = rows([0, 0, 0, 1], "train")
        self.eval_rows = rows([0, 1, 0, 1], "heldout")
        self.x = np.linspace(-2., 3., 32, dtype=np.float32).reshape(4, 8, 1)
        self.eval_x = np.linspace(10., 30., 32, dtype=np.float32).reshape(4, 8, 1)
        self.bound = {"seed": 43, "config_hash": "a" * 64,
                      "implementation_hash": "b" * 64, "guard": Guard(),
                      "device": "cpu", "fixture": True}

    def seed(self, **kwargs):
        params = {**self.bound, "batch": 2, "max_epochs": 2, "patience": 2, **kwargs}
        with redirect_stdout(io.StringIO()):
            return training.train_seed(self.x, self.train_rows, self.eval_x,
                self.eval_rows, identity(), self.output, **params)

    def control(self, epochs=2, **kwargs):
        return training.train_control(self.x, self.train_rows, identity(), self.output,
            epochs=epochs, **{**self.bound, "seed": 42, "batch": 2, **kwargs})

    def finalize(self, *, kind="seed", **kwargs):
        bound = {**self.bound, **kwargs}
        if kind == "subject":
            bound["seed"] = 42
        return training.finalize(self.eval_x, self.eval_rows, identity(), self.output,
                                 kind=kind, **bound)

    def read(self, filename, part="reports"):
        return json.loads((self.output[part] / filename).read_bytes())

    def own_checkpoint(self):
        return torch.load(self.output["models"] / "checkpoint.pt",
                          map_location="cpu", weights_only=True)

    def announce_fixture_checkpoint(self):
        """Only artificial tests rebind an outer checksum to inspect inner guards."""
        early = self.read("fit_telemetry.json")
        early["checkpoint_sha256"] = hashlib.sha256(
            (self.output["models"] / "checkpoint.pt").read_bytes()).hexdigest()
        original.write_json(self.output["reports"] / "fit_telemetry.json", early, replace=True)

    def test_normalizer_and_weights_are_fitted_exclusively_from_train(self):
        result = self.seed(max_epochs=1)
        normalizer = self.read("transform.json", "models")
        self.assertEqual(normalizer, fcn.fit_normalizer(self.x, fixture=True))
        self.assertNotEqual(normalizer["mu"], fcn.fit_normalizer(self.eval_x, fixture=True)["mu"])
        self.assertEqual(result["class_weights"], fcn.class_weights(np.array([0, 0, 0, 1])).tolist())
        self.assertEqual(normalizer["window_count"], 4)
        self.assertEqual(result["effective_train_windows"], 4)

    def test_normalization_and_optimizer_are_the_historical_fcn_helpers(self):
        with patch.object(fcn, "fit_normalizer", wraps=fcn.fit_normalizer) as normalize, \
             patch.object(fcn, "make_optimizer", wraps=fcn.make_optimizer) as optimizer, \
             patch.object(fcn, "weighted_cross_entropy", wraps=fcn.weighted_cross_entropy) as loss:
            self.seed(max_epochs=1)
        normalize.assert_called_once()
        self.assertIs(normalize.call_args.args[0], self.x)
        optimizer.assert_called_once()
        self.assertEqual(loss.call_count, 2)

    def test_first_exact_tie_keeps_first_checkpoint_and_stops_at_patience(self):
        report = {"macro_f1": .4, "confusion_matrix": [[2, 0, 0], [2, 0, 0]]}
        with patch.object(original, "evaluate", return_value=report):
            result = self.seed(max_epochs=4, patience=2)
        self.assertEqual((result["epochs"], result["best_epoch"]), (3, 1))
        self.assertEqual(self.own_checkpoint()["epoch"], 1)
        self.assertEqual([e["patience_counter"] for e in self.read("curve.json")], [0, 1, 2])

    def test_seed_rng_is_explicit_and_reproducible(self):
        with patch.object(np.random, "default_rng", wraps=np.random.default_rng) as rng:
            self.seed(seed=44, max_epochs=1)
        rng.assert_called_once_with(44)

    def test_subject_training_has_no_heldout_argument_or_evaluation(self):
        self.assertNotIn("validation_x", inspect.signature(training.train_control).parameters)
        self.assertNotIn("evaluation_x", inspect.signature(training.train_control).parameters)
        with patch.object(original, "infer_batches", side_effect=AssertionError("NO_HELDOUT")) as infer, \
             patch.object(original, "evaluate", side_effect=AssertionError("NO_SELECTION")) as evaluate:
            result = self.control(epochs=3)
        infer.assert_not_called()
        evaluate.assert_not_called()
        self.assertEqual((result["epochs"], result["best_epoch"], result["fixed_epochs"]), (3, 3, 3))
        self.assertIsNone(result["best_macro_f1"])
        self.assertEqual(result["stop_reason"], "fixed_epochs")
        self.assertEqual(result["phase_times"]["validation_seconds"], 0)
        self.assertEqual(result["phase_times"]["selection_seconds"], 0)
        self.assertFalse((self.output["reports"] / "selected_predictions.json").exists())
        self.assertTrue(all("validation_macro_f1" not in e for e in self.read("curve.json")))

    def test_control_checkpoint_is_final_fixed_epoch_and_bn_saw_only_train(self):
        self.control(epochs=2)
        checkpoint = self.own_checkpoint()
        self.assertEqual(checkpoint["epoch"], 2)
        counters = [v.item() for k, v in checkpoint["state_dict"].items()
                    if k.endswith("num_batches_tracked")]
        self.assertEqual(counters, [4, 4, 4])
        self.assertEqual(checkpoint["normalizer"], fcn.fit_normalizer(self.x, fixture=True))

    def test_control_evaluation_occurs_only_after_fixed_fit_and_reload_is_exact(self):
        self.control(epochs=1)
        early = (self.output["reports"] / "fit_telemetry.json").read_bytes()
        model, normalizer, result = self.finalize(kind="subject")
        self.assertEqual(result["reload_status"], "VERIFIED")
        self.assertEqual(result["maximum_score_absolute_difference"], 0)
        self.assertTrue(self.read("reload_predictions.json")["classes_exact"])
        self.assertEqual(self.read("selected_predictions.json")["ids"], [r["window_id"] for r in self.eval_rows])
        self.assertEqual(early, (self.output["reports"] / "fit_telemetry.json").read_bytes())
        self.assertEqual(self.read("fit_telemetry.json")["cost_status"], "NOT_MEASURED")
        self.assertEqual(self.read("fit_telemetry.json")["reload_status"], "NOT_VERIFIED")
        self.assertFalse(model.training)

    def test_seed_strict_reload_preserves_selected_classes_scores_and_bn(self):
        self.seed()
        expected = self.own_checkpoint()["state_dict"]
        model, _, result = self.finalize()
        self.assertEqual(result["reload_status"], "VERIFIED")
        self.assertEqual(result["maximum_score_absolute_difference"], 0)
        for key, value in model.state_dict().items():
            self.assertTrue(torch.equal(value.cpu(), expected[key]))

    def test_late_reload_failure_preserves_complete_fit_telemetry(self):
        self.seed(max_epochs=1)
        path = self.output["reports"] / "fit_telemetry.json"
        before = path.read_bytes()
        with patch.object(torch, "load", side_effect=ValueError("ARTIFICIAL_LATE_RELOAD")):
            with self.assertRaisesRegex(ValueError, "ARTIFICIAL_LATE_RELOAD"):
                self.finalize()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.read("fit_telemetry.json")["status"], "COMPLETED")
        self.assertFalse((self.output["reports"] / "reload_predictions.json").exists())

    def test_existing_evidence_cannot_restart_a_seed_or_control(self):
        self.control(epochs=1)
        before = (self.output["models"] / "checkpoint.pt").read_bytes()
        with self.assertRaises(FileExistsError):
            self.control(epochs=1)
        self.assertEqual((self.output["models"] / "checkpoint.pt").read_bytes(), before)

    def test_second_finalize_cannot_overwrite_reload_evidence(self):
        self.seed(max_epochs=1)
        self.finalize()
        path = self.output["reports"] / "reload_predictions.json"
        before = path.read_bytes()
        with self.assertRaises(FileExistsError):
            self.finalize()
        self.assertEqual(path.read_bytes(), before)

    def test_changed_checkpoint_identity_is_rejected_before_inference(self):
        self.seed(max_epochs=1)
        checkpoint = self.own_checkpoint()
        checkpoint["identity"]["seed"] = 44
        torch.save(checkpoint, self.output["models"] / "checkpoint.pt")
        self.announce_fixture_checkpoint()
        with patch.object(original, "infer_batches", side_effect=AssertionError("NO_FORWARD")) as infer:
            with self.assertRaisesRegex(ValueError, "identity"):
                self.finalize()
            infer.assert_not_called()

    def test_checkpoint_dtype_is_strictly_rejected_without_silent_casting(self):
        self.seed(max_epochs=1)
        checkpoint = self.own_checkpoint()
        key = next(k for k, v in checkpoint["state_dict"].items() if v.dtype == torch.float32)
        checkpoint["state_dict"][key] = checkpoint["state_dict"][key].double()
        torch.save(checkpoint, self.output["models"] / "checkpoint.pt")
        self.announce_fixture_checkpoint()
        with self.assertRaisesRegex(ValueError, "dtype/shape"):
            self.finalize()

    def test_changed_checkpoint_bytes_are_rejected_before_deserialization(self):
        self.seed(max_epochs=1)
        path = self.output["models"] / "checkpoint.pt"
        path.write_bytes(path.read_bytes() + b"FABRICATED_TAMPERING")
        with patch.object(torch, "load", side_effect=AssertionError("NO_DESERIALIZATION")) as load:
            with self.assertRaisesRegex(ValueError, "Checkpoint bytes"):
                self.finalize()
            load.assert_not_called()

    def test_train_validation_group_overlap_is_rejected(self):
        self.eval_rows[0]["group_id"] = self.train_rows[0]["group_id"]
        with patch.object(training, "_backend", side_effect=AssertionError("NO_MODEL")):
            with self.assertRaisesRegex(ValueError, "disjoint"):
                self.seed()

    def test_nonfinite_training_data_is_a_stop_not_silent_exclusion(self):
        self.x[1, 2, 0] = np.nan
        with self.assertRaisesRegex(ValueError, "no finitas"):
            self.seed()
        self.assertFalse((self.output["reports"] / "preparation.json").exists())

    def test_production_rejects_batch_changes_cpu_fallback_and_other_seed_before_import(self):
        for params in ({"batch": 8}, {"device": "cpu"}, {"seed": 45}):
            actual = {**self.bound, "fixture": False, "device": "cuda:0", **params}
            with self.subTest(params=params), patch.object(training, "_backend", side_effect=AssertionError("NO_MODEL")):
                with self.assertRaises(ValueError):
                    training.train_seed(self.x, self.train_rows, self.eval_x, self.eval_rows,
                                        identity(), self.output, **actual)

    def test_fixed_epoch_budget_has_no_automatic_default_or_noninteger_rounding(self):
        for value in (None, 0, 61, True, 2.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.control(epochs=value)

    def test_seed42_fixture_matches_historical_fcn_training_and_checkpoint(self):
        self.seed(seed=42, max_epochs=2, patience=2)
        ours = self.own_checkpoint()
        old_dir = self.root / "historical_fixture"
        fcn.configure_determinism(seed=42, threads=4, cuda=False)
        normalizer = fcn.fit_normalizer(self.x, fixture=True)
        weights = fcn.class_weights(np.array([0, 0, 0, 1]))
        model = fcn.FCN(window_samples=8, fixture=True)
        optimizer = fcn.make_optimizer(model)
        with redirect_stdout(io.StringIO()):
            result = original.train_epochs(model, optimizer, self.x,
                np.array([0, 0, 0, 1]), self.eval_x, self.eval_rows, normalizer,
                weights, identity(), old_dir, batch=2, max_epochs=2, patience=2,
                device="cpu", guard=Guard(), fixture=True)
        historical = torch.load(old_dir / "checkpoint.pt", map_location="cpu", weights_only=True)
        self.assertEqual(ours["epoch"], historical["epoch"])
        self.assertEqual(ours["normalizer"], historical["normalizer"])
        self.assertEqual(ours["class_weights"], historical["class_weights"])
        for key, value in ours["state_dict"].items():
            self.assertTrue(torch.equal(value, historical["state_dict"][key]), key)
        self.assertEqual(self.read("fit_telemetry.json")["best_macro_f1"], result["best_macro_f1"])


if __name__ == "__main__":
    unittest.main()
