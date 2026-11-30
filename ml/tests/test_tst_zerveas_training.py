"""#137 artificial CPU-only trainer tests; no data, GPU or canonical ledger."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

from evaluation_guards import digest_json
from fcn_model import configure_determinism
from tst_zerveas_model import TSTZerveas
from tst_zerveas_preregistration import proposed_config
import tst_zerveas_training as training


class Guard:
    def __init__(self, stop_at=None):
        self.calls, self.stop_at = 0, stop_at

    def check(self):
        self.calls += 1
        if self.calls == self.stop_at:
            raise KeyboardInterrupt("fabricated cancellation")


class TSTTrainingTests(unittest.TestCase):
    def setUp(self):
        configure_determinism(seed=42, threads=1, cuda=False)
        self.config = proposed_config()
        files = {"fabricated_training.py": "a" * 64}
        self.impl = {"files": files, "sha256": digest_json(files)}
        self.root = tempfile.TemporaryDirectory(prefix="issue137-training-fixture-")
        self.addCleanup(self.root.cleanup)
        self.directory = Path(self.root.name)
        self.x = np.stack([np.linspace(-1., 1., 12), np.linspace(.7, -.3, 12)]).astype(np.float32)[..., None]
        self.rows = self.make_rows("train", [0, 1])
        self.validation_rows = self.make_rows("validation", [0, 1])

    @staticmethod
    def make_rows(split, labels):
        return [{"window_id": "fixture-" + split + "-" + str(i),
                 "group_id": "fixture-subject-" + split + "-" + str(i),
                 "split": split, "target_class": value} for i, value in enumerate(labels)]

    def model(self):
        return TSTZerveas.for_cpu_fixture(length=12)

    def fit(self, *, guard=None, maximum_epochs=1, model=None, validation_x=None):
        model = model or self.model()
        optimizer = training.make_optimizer(model, self.config)
        summary = training.train_epochs(model, optimizer, self.x, [0, 1],
            self.x if validation_x is None else validation_x, self.validation_rows,
            self.config, self.impl, {"fixture": "engineering"}, self.directory,
            device="cpu", guard=guard or Guard(), fixture=True, maximum_epochs=maximum_epochs,
            train_rows=self.rows, train_rows_sha256=digest_json(self.rows))
        return model, summary

    def test_identity_is_only_float32_conversion(self):
        raw = self.x.astype(np.float64)
        out, valid, reasons = training.prepare_windows(raw, fixture=True, window_samples=12)
        np.testing.assert_array_equal(out, self.x)
        self.assertEqual(out.dtype, np.float32)
        self.assertEqual(valid.tolist(), [True, True])
        self.assertEqual(reasons, [None, None])

    def test_nonfinite_unavailable_but_finite_constant_preserved(self):
        raw = self.x.copy()
        raw[0, 2, 0] = np.nan
        raw[1] = 2.
        out, valid, reasons = training.prepare_windows(raw, fixture=True, window_samples=12)
        self.assertTrue(np.isnan(out[0, 2, 0]))
        self.assertEqual(valid.tolist(), [False, True])
        self.assertEqual(reasons, ["invalid_data", None])
        np.testing.assert_array_equal(out[1], raw[1])

    def test_short_windows_cannot_be_production(self):
        with self.assertRaises(ValueError):
            training.prepare_windows(self.x)

    def test_rejects_metadata_and_bad_shape(self):
        for value in ({"signal": self.x}, np.ones((2, 12)), np.ones((2, 12, 2))):
            with self.subTest(value=type(value).__name__), self.assertRaises(ValueError):
                training.prepare_windows(value, fixture=True, window_samples=12)

    def test_fixture_has_explicit_small_limits(self):
        with self.assertRaises(ValueError):
            training.prepare_windows(np.ones((33, 12, 1)), fixture=True, window_samples=12)
        with self.assertRaises(ValueError):
            training.prepare_windows(np.ones((1, 65, 1)), fixture=True, window_samples=65)

    def test_optimizer_candidate_is_adamw_not_other_models_adam(self):
        optimizer = training.make_optimizer(self.model(), self.config)
        self.assertIs(type(optimizer), torch.optim.AdamW)
        self.assertEqual(optimizer.defaults["lr"], .001)
        self.assertEqual(optimizer.defaults["betas"], (.9, .999))
        self.assertEqual(optimizer.defaults["weight_decay"], 0.)
        self.assertFalse(optimizer.defaults["foreach"])
        self.assertFalse(optimizer.defaults["fused"])

    def test_optimizer_rejects_opportunistic_changes(self):
        for key, value in (("learning_rate", .002), ("fused", True), ("optimizer", "Adam")):
            candidate = deepcopy(self.config)
            candidate["training"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                training.make_optimizer(self.model(), candidate)

    def test_singleton_loss_retains_train_balanced_weight_in_gradient(self):
        weights = [.75, 1.5]
        norms, losses = [], []
        for label in (0, 1):
            logits = torch.zeros((1, 2), dtype=torch.float32, requires_grad=True)
            loss = training.weighted_cross_entropy(logits, torch.tensor([label]), weights)
            loss.backward()
            norms.append(float(torch.linalg.vector_norm(logits.grad)))
            losses.append(float(loss.detach()))
        self.assertAlmostEqual(norms[1]/norms[0], 2.)
        self.assertAlmostEqual(losses[1]/losses[0], 2.)

    def test_loss_is_sample_mean_of_weighted_examples(self):
        logits = torch.tensor([[1., 0.], [1., 0.]], dtype=torch.float32)
        targets = torch.tensor([0, 1])
        raw = torch.nn.functional.cross_entropy(logits, targets, reduction="none")
        expected = float((raw * torch.tensor([.75, 1.5])).mean())
        self.assertAlmostEqual(float(training.weighted_cross_entropy(logits, targets, [.75, 1.5])), expected)

    def test_inference_is_eval_and_does_not_update_batchnorm(self):
        model = self.model().train()
        before = {k: v.clone() for k, v in model.state_dict().items()}
        predictions, scores, reasons = training.infer_batches(model, self.x, 1, "cpu", fixture=True)
        self.assertFalse(model.training)
        self.assertEqual(len(predictions), 2)
        self.assertEqual(reasons, [None, None])
        self.assertTrue(all(0 <= value <= 1 for value in scores))
        self.assertTrue(all(torch.equal(value, model.state_dict()[key]) for key, value in before.items()))

    def test_inference_never_forwards_invalid_rows(self):
        raw = self.x.copy()
        raw[0, 0, 0] = np.nan
        model = self.model()
        with patch.object(model, "forward", wraps=model.forward) as forward:
            predictions, scores, reasons = training.infer_batches(model, raw, 1, "cpu", fixture=True)
        self.assertEqual(forward.call_count, 1)
        self.assertEqual(predictions[0], "unavailable")
        self.assertIsNone(scores[0])
        self.assertEqual(reasons[0], "invalid_data")

    def test_inference_does_not_fallback_or_change_batch(self):
        for batch, device in ((2, "cpu"), (1, "cuda:0")):
            with self.subTest(batch=batch, device=device), self.assertRaises((ValueError, PermissionError)):
                training.infer_batches(self.model(), self.x, batch, device, fixture=True)

    def test_operational_matrix_includes_unavailable_and_monoclass_na(self):
        result = training.evaluate(self.validation_rows, [0, "unavailable"], [.2, None],
            {"fixture": "engineering"}, [None, "invalid_data"])
        self.assertEqual(result["confusion_matrix"], [[1, 0, 0], [0, 0, 1]])
        self.assertEqual(result["coverage"], .5)
        self.assertEqual(result["total"], 2)
        self.assertTrue(all(row["macro_f1"] is None for row in result["by_group"].values()))

    def test_support_gate_cannot_be_replaced_by_window_volume(self):
        rows = self.make_rows("train", [0, 1, 1, 1, 1, 1])
        for row in rows[1:]:
            row["group_id"] = "one-afib-subject"
        with self.assertRaisesRegex(RuntimeError, "SUPPORT_TRAIN"):
            training.validate_effective_support(rows, np.ones(len(rows), dtype=bool), "train")

    def test_prepare_preserves_all_validation_ids_and_train_only_balance(self):
        train = np.concatenate([self.x, self.x[:1]])
        rows = self.make_rows("train", [0, 1, 0])
        val = self.x.copy()
        val[1, 0, 0] = np.nan
        prepared = training.prepare_development(train, rows, val, self.validation_rows,
            fixture=True, window_samples=12)
        self.assertEqual(prepared["manifest"]["partitions"]["validation"]["original_windows"], 2)
        self.assertEqual(prepared["manifest"]["partitions"]["validation"]["valid_mask"], [True, False])
        np.testing.assert_array_equal(prepared["class_weights"], [.75, 1.5])

    def test_prepare_rejects_leaking_groups(self):
        rows = deepcopy(self.validation_rows)
        rows[0]["group_id"] = self.rows[0]["group_id"]
        with self.assertRaisesRegex(ValueError, "overlap"):
            training.prepare_development(self.x, self.rows, self.x, rows, fixture=True, window_samples=12)

    def test_balance_uses_effective_train_after_recorded_exclusion(self):
        train = np.concatenate([self.x, self.x[:1]])
        train[2, 0, 0] = np.nan
        rows = self.make_rows("train", [0, 1, 0])
        prepared = training.prepare_development(train, rows, self.x, self.validation_rows,
            fixture=True, window_samples=12)
        np.testing.assert_array_equal(prepared["class_weights"], [1., 1.])
        part = prepared["manifest"]["partitions"]["train"]
        self.assertEqual(part["original_windows"], 3)
        self.assertEqual(part["effective_windows"], 2)
        self.assertEqual(part["excluded"][0]["reason"], "invalid_data")

    def test_support_requires_two_windows_per_afib_subject(self):
        rows = self.make_rows("train", [0, 1, 1, 1, 1, 1, 1])
        for index, row in enumerate(rows[1:]):
            row["group_id"] = "afib-subject-" + str(index//2)
        mask = np.ones(len(rows), dtype=bool)
        self.assertEqual(training.validate_effective_support(rows, mask, "train")["support_gate"], "PASS")
        mask[-1] = False
        with self.assertRaisesRegex(RuntimeError, "SUPPORT_TRAIN"):
            training.validate_effective_support(rows, mask, "train")

    def test_finite_check_rejects_nan_and_non_tensor(self):
        with self.assertRaises(FloatingPointError):
            training.require_finite_tensors([torch.tensor([1.]), torch.tensor([float("nan")])], "fixture")
        with self.assertRaises(TypeError):
            training.require_finite_tensors([1.], "fixture")

    def test_one_artificial_epoch_persists_telemetry_before_return(self):
        model, summary = self.fit()
        early = json.loads((self.directory / "fit_telemetry.json").read_text())
        self.assertEqual(early["status"], "COMPLETED")
        self.assertEqual(early["completed_epochs"], 1)
        self.assertEqual(early["fit_wall_seconds"], summary["fit_wall_seconds"])
        self.assertEqual(early["cost_status"], "NOT_MEASURED")
        self.assertEqual(early["reload_status"], "NOT_VERIFIED")
        self.assertTrue((self.directory / "checkpoint.pt").is_file())
        self.assertTrue(any(int(value) > 0 for key, value in model.state_dict().items() if key.endswith("num_batches_tracked")))

    def test_strict_checkpoint_reload_matches_complete_fixture(self):
        _, summary = self.fit()
        model, payload = training.load_checkpoint(self.directory / "checkpoint.pt", self.config, self.impl,
            fixture=True, window_samples=12, expected_epoch=summary["best_epoch"],
            expected_weights=summary["class_weights"], train_rows_sha256=digest_json(self.rows),
            effective_train_rows_sha256=summary["effective_train_rows_sha256"],
            preparation_sha256=summary["preparation_sha256"])
        saved = json.loads((self.directory / "selected_predictions.json").read_text())
        after = training.infer_batches(model, self.x, 1, "cpu", fixture=True)
        self.assertLessEqual(training.compare_reload(*after, saved), 1e-6)
        self.assertTrue(payload["fixture"])

    def test_checkpoint_rejects_recipe_and_population_mismatch(self):
        _, summary = self.fit()
        for kwargs in ({"expected_epoch": 2}, {"train_rows_sha256": "b" * 64},
                       {"preparation_sha256": "c" * 64}, {"expected_weights": [2., 1.]}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                training.load_checkpoint(self.directory / "checkpoint.pt", self.config, self.impl,
                    fixture=True, window_samples=12, **kwargs)

    def test_checkpoint_refuses_symlink(self):
        self.fit()
        alias = self.directory / "alias.pt"
        alias.symlink_to(self.directory / "checkpoint.pt")
        with self.assertRaises(PermissionError):
            training.load_checkpoint(alias, self.config, self.impl, fixture=True, window_samples=12)

    def test_checkpoint_refuses_bad_tensor_dtype(self):
        self.fit()
        path = self.directory / "checkpoint.pt"
        value = torch.load(path, weights_only=True, map_location="cpu")
        key = next(k for k, v in value["state_dict"].items() if v.dtype == torch.float32)
        value["state_dict"][key] = value["state_dict"][key].double()
        torch.save(value, path)
        with self.assertRaisesRegex(ValueError, "dtype"):
            training.load_checkpoint(path, self.config, self.impl, fixture=True, window_samples=12)

    def test_no_resume_or_overwrite_of_existing_fit(self):
        self.fit()
        before = (self.directory / "curve.json").read_bytes()
        with self.assertRaisesRegex(RuntimeError, "never resume"):
            self.fit()
        self.assertEqual(before, (self.directory / "curve.json").read_bytes())

    def test_epoch_budget_never_exceeds_sixty(self):
        for budget in (0, 61, True):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                self.fit(maximum_epochs=budget)
        self.assertFalse((self.directory / "fit_telemetry.json").exists())

    def test_missing_effective_class_blocks_before_fit_and_keeps_preparation(self):
        train = self.x.copy()
        train[1, 0, 0] = np.nan
        model = self.model()
        with self.assertRaises(training.PreparationError):
            training.train_epochs(model, training.make_optimizer(model, self.config), train, [0, 1],
                self.x, self.validation_rows, self.config, self.impl, {"fixture": "engineering"},
                self.directory, device="cpu", guard=Guard(), fixture=True, maximum_epochs=1,
                train_rows=self.rows, train_rows_sha256=digest_json(self.rows))
        self.assertTrue((self.directory / "preparation_failure.json").is_file())
        self.assertFalse((self.directory / "checkpoint.pt").exists())

    def test_first_strict_maximum_and_patience_eight_with_artificial_scores(self):
        real = training.evaluate
        def constant_metric(*args, **kwargs):
            result = real(*args, **kwargs)
            result["macro_f1"] = .5
            return result
        with patch.object(training, "evaluate", side_effect=constant_metric):
            _, summary = self.fit(maximum_epochs=12)
        self.assertEqual(summary["best_epoch"], 1)
        self.assertEqual(summary["epochs"], 9)
        self.assertEqual(summary["stop_reason"], "patience_8")
        curve = json.loads((self.directory / "curve.json").read_text())
        self.assertEqual([r["epoch"] for r in curve if r["improved"]], [1])

    def test_interrupt_after_epoch_retains_selected_evidence_and_phase_times(self):
        # Two train windows*2 checks + two inference windows*2 checks + epoch guard =9.
        with self.assertRaises(KeyboardInterrupt):
            self.fit(guard=Guard(stop_at=9), maximum_epochs=2)
        early = json.loads((self.directory / "fit_telemetry.json").read_text())
        self.assertEqual(early["status"], "INTERRUPTED")
        self.assertEqual(early["completed_epochs"], 1)
        self.assertGreater(early["phase_times"]["training_seconds"], 0.)
        self.assertTrue((self.directory / "checkpoint.pt").is_file())
        self.assertTrue((self.directory / "selected_predictions.json").is_file())

    def test_interrupt_inside_first_epoch_keeps_telemetry_without_claiming_checkpoint(self):
        with self.assertRaises(KeyboardInterrupt):
            self.fit(guard=Guard(stop_at=2))
        early = json.loads((self.directory / "fit_telemetry.json").read_text())
        self.assertEqual(early["status"], "INTERRUPTED")
        self.assertEqual(early["completed_epochs"], 0)
        self.assertIsNone(early["best_epoch"])
        self.assertFalse((self.directory / "checkpoint.pt").exists())

    def test_bad_loss_preserves_failed_telemetry_without_retry(self):
        with patch.object(training, "weighted_cross_entropy", return_value=torch.tensor(float("nan"))):
            with self.assertRaises(FloatingPointError):
                self.fit()
        early = json.loads((self.directory / "fit_telemetry.json").read_text())
        self.assertEqual(early["status"], "FAILED")
        self.assertFalse(early["resume_permitted"])

    def test_reload_score_tolerance_has_no_relative_relaxation(self):
        saved = {"predictions": [1], "scores": [.9], "reasons": [None]}
        self.assertLessEqual(training.compare_reload([1], [.9000005], [None], saved), 1e-6)
        with self.assertRaises(ValueError):
            training.compare_reload([1], [.900002], [None], saved)
        self.assertEqual(training.RELOAD_RTOL, 0.)

    def test_reload_rejects_changed_availability(self):
        saved = {"predictions": ["unavailable"], "scores": [None], "reasons": ["invalid_data"]}
        with self.assertRaises(ValueError):
            training.compare_reload([0], [.1], [None], saved)

    def test_two_fresh_cpu_fixtures_are_deterministic(self):
        first = self.model().eval()
        configure_determinism(seed=42, threads=1, cuda=False)
        second = self.model().eval()
        for key, value in first.state_dict().items():
            self.assertTrue(torch.equal(value, second.state_dict()[key]))


if __name__ == "__main__":
    unittest.main()
