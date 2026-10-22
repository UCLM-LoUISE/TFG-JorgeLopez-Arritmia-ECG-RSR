"""#138 CPU engineering only: generated arrays, temporary artifacts, no ECG."""
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import andreotti_training as training
from andreotti_model import build_model
from andreotti_preregistration import proposed_config
from evaluation_guards import digest_json, sha256_file
from fcn_experiment import EarlyStopping, Guard, read_json, write_bytes
from fcn_model import configure_determinism, make_optimizer


FILES = {"artificial_implementation.py": "a" * 64}
IMPL = {"files": FILES, "sha256": digest_json(FILES)}


def arrays(count=2):
    grid = np.linspace(-2, 3, 3600, dtype=np.float64)
    return np.stack([np.sin(grid * (index + 1)) + .1 * grid for index in range(count)])[:, :, None]


def rows(split="train", labels=(0, 1)):
    return [{"window_id": f"fixture_{split}_{index}", "target_class": label,
             "group_id": f"fixture_{split}_subject_{index}", "split": split}
            for index, label in enumerate(labels)]


def identity():
    return {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
            "population": "fabricated_CPU_engineering", "protocol": "fixture_only"}


class RecordingPredictor(torch.nn.Module):
    """Cheap artificial predictor to isolate preparation/mask tests."""
    window_samples = 3600

    def __init__(self):
        super().__init__()
        self.seen = []

    def forward(self, values):
        self.seen.append(values.detach().cpu().clone())
        return torch.zeros((len(values), 2), dtype=torch.float32, device=values.device)


class PreparationAndEvaluationTests(unittest.TestCase):
    def test_train_exclusions_are_explicit_and_weights_use_effective_train(self):
        raw = arrays(5)
        raw[1] = 0
        prepared = training.prepare_development(raw, rows(labels=(0, 1, 0, 0, 1)),
                                                arrays(), rows("validation"), fixture=True)
        self.assertEqual(prepared["labels"].tolist(), [0, 0, 0, 1])
        np.testing.assert_array_equal(prepared["class_weights"], np.array([4 / 6, 2], np.float32))
        entry = prepared["manifest"]["partitions"]["train"]
        self.assertEqual(entry["original_windows"], 5)
        self.assertEqual(entry["valid_mask"], [True, False, True, True, True])
        self.assertEqual(entry["excluded"][0]["reason"], "sigma_zero")
        self.assertEqual(entry["excluded"][0]["window_id"], "fixture_train_1")
        self.assertEqual(len(entry["original_window_ids"]), 5)

    def test_missing_train_class_stops_instead_of_fabricating_weights(self):
        raw = arrays()
        raw[1] = 7
        with self.assertRaisesRegex(RuntimeError, "TRAIN_CLASS_MISSING"):
            training.prepare_development(raw, rows(), arrays(), rows("validation"), fixture=True)

    def test_validation_has_no_influence_on_train_transformation_or_weights(self):
        first = training.prepare_development(arrays(), rows(), arrays(), rows("validation"), fixture=True)
        second = training.prepare_development(arrays(), rows(), arrays() * 999 + 1e4,
                                               rows("validation", (1, 1)), fixture=True)
        np.testing.assert_array_equal(first["train"]["values"], second["train"]["values"])
        np.testing.assert_array_equal(first["class_weights"], second["class_weights"])

    def test_metadata_misalignment_duplicate_ids_and_subject_overlap_rejected(self):
        invalid = rows()
        invalid[1]["window_id"] = invalid[0]["window_id"]
        overlap = rows("validation")
        overlap[0]["group_id"] = rows()[0]["group_id"]
        for train, validation in ((invalid, rows("validation")), (rows()[:1], rows("validation")),
                                  (rows(), overlap)):
            with self.subTest(train=train, validation=validation), self.assertRaises(ValueError):
                training.prepare_development(arrays(), train, arrays(), validation, fixture=True)

    def test_effective_afib_subject_gate_includes_two_windows_per_subject(self):
        for split, groups in (("train", 3), ("validation", 2)):
            metadata = rows(split, (0,) + (1,) * (2 * groups))
            for index in range(1, len(metadata)):
                metadata[index]["group_id"] = f"fixture_{split}_afib_{(index - 1) // 2}"
            mask = np.ones(len(metadata), dtype=bool)
            report = training.validate_effective_support(metadata, mask, split)
            self.assertEqual(report["support_gate"], "PASS")
            mask[-1] = False
            with self.subTest(split=split), self.assertRaisesRegex(RuntimeError, "BLOCKED_EFFECTIVE_SUPPORT"):
                training.validate_effective_support(metadata, mask, split)

    def test_mask_must_be_boolean_and_support_gate_cannot_be_implicitly_relaxed(self):
        with self.assertRaises(ValueError):
            training.validate_effective_support(rows(), [1, 1], "train")
        with self.assertRaises(ValueError):
            training.validate_effective_support(rows(), [True, True], "train", fixture=1)
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_EFFECTIVE_SUPPORT"):
            training.validate_effective_support(rows(), [True, True], "train")

    def test_inference_keeps_invalid_positions_and_never_feeds_zero_replacements(self):
        model = RecordingPredictor()
        raw = arrays()
        raw[0] = 0
        predictions, scores, reasons = training.infer_batches(model, raw, 2, "cpu", fixture=True)
        self.assertEqual(predictions, ["unavailable", 0])
        self.assertEqual(scores, [None, .5])
        self.assertEqual(reasons, ["sigma_zero", None])
        self.assertEqual(len(model.seen), 1)
        self.assertEqual(tuple(model.seen[0].shape), (1, 3600, 1))
        self.assertAlmostEqual(float(model.seen[0].mean()), 0, places=6)
        metrics = training.evaluate(rows("validation"), predictions, scores, identity(), reasons=reasons)
        self.assertEqual(metrics["confusion_matrix"], [[0, 0, 1], [1, 0, 0]])
        self.assertEqual(metrics["total"], 2)
        self.assertEqual(metrics["coverage"], .5)
        self.assertEqual(metrics["unavailable_by_reason"], {"sigma_zero": 1})

    def test_all_unavailable_inference_performs_no_forward(self):
        model = RecordingPredictor()
        predictions, scores, reasons = training.infer_batches(model, np.zeros((2, 3600, 1)),
                                                               2, "cpu", fixture=True)
        self.assertEqual(model.seen, [])
        self.assertEqual(predictions, ["unavailable"] * 2)
        self.assertEqual(scores, [None, None])
        self.assertEqual(reasons, ["sigma_zero"] * 2)

    def test_fixture_gpu_and_production_cpu_paths_fail_before_forward(self):
        model = RecordingPredictor()
        for device, fixture in (("cuda:0", True), ("cpu", False)):
            with self.subTest(device=device), self.assertRaises(PermissionError):
                training.infer_batches(model, arrays(), 2, device, fixture=fixture)
        self.assertEqual(model.seen, [])

    def test_full_topology_fixture_caps_are_explicit(self):
        for raw, batch in ((arrays(3), 2), (arrays(), 16)):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                training.infer_batches(RecordingPredictor(), raw, batch, "cpu", fixture=True)

    def test_reload_comparison_handles_unavailable_masks_without_nan_imputation(self):
        saved = {"predictions": ["unavailable", 1], "scores": [None, .75],
                 "reasons": ["sigma_zero", None]}
        self.assertEqual(training.compare_reload(saved["predictions"], saved["scores"],
                                                  saved["reasons"], saved), 0)
        for change in ("mask", "reason", "score", "imputation"):
            current = deepcopy(saved)
            if change == "mask":
                current["predictions"][0] = 0
            elif change == "reason":
                current["reasons"][0] = "input_nonfinite"
            elif change == "score":
                current["scores"][1] = .8
            else:
                current["scores"][0] = 0.
            with self.subTest(change=change), self.assertRaises(ValueError):
                training.compare_reload(current["predictions"], current["scores"], current["reasons"], saved)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        configure_determinism(seed=42, threads=1, cuda=False)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "checkpoint.pt"
        self.config = proposed_config()
        self.model = build_model(self.config)
        self.identities = {"train_rows_sha256": "b" * 64,
                           "effective_train_rows_sha256": "c" * 64,
                           "preparation_sha256": "d" * 64}
        self.content = training.checkpoint_bytes(self.model, self.config, IMPL, [1., 1.], 1,
                                                  fixture=True, **self.identities)
        write_bytes(self.path, self.content)

    def load(self, **kwargs):
        return training.load_checkpoint(self.path, self.config, IMPL, fixture=True,
                                         expected_epoch=1, expected_weights=[1., 1.],
                                         **{**self.identities, **kwargs})

    def rewrite(self, change):
        payload = torch.load(io.BytesIO(self.content), map_location="cpu", weights_only=True)
        change(payload)
        buffer = io.BytesIO()
        torch.save(payload, buffer)
        write_bytes(self.path, buffer.getvalue(), replace=True)

    def test_exact_state_and_all_identity_fields_survive_reload(self):
        restored, payload = self.load()
        for key, value in self.model.state_dict().items():
            self.assertTrue(torch.equal(value, restored.state_dict()[key]))
        self.assertEqual(payload["fixture"], True)
        for key, value in self.identities.items():
            self.assertEqual(payload[key], value)

    def test_foreign_recipe_implementation_or_fixture_is_rejected(self):
        for field, value in (("config_hash", "f" * 64), ("implementation_hash", "f" * 64),
                             ("family", "TCN"), ("fixture", False), ("fixture", 1)):
            self.rewrite(lambda payload: payload.update({field: value}))
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.load()

    def test_population_preparation_epoch_and_weight_mismatch_rejected(self):
        for key in self.identities:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load(**{key: "e" * 64})
        for field, value in (("epoch", 2), ("class_weights", [1., 2.])):
            self.rewrite(lambda payload: payload.update({field: value}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.load()

    def test_tensor_dtype_shape_missing_key_and_nonfinite_corruption_rejected(self):
        def corrupt(payload, operation):
            key = next(iter(payload["state_dict"]))
            value = payload["state_dict"][key]
            if operation == "dtype":
                payload["state_dict"][key] = value.double()
            elif operation == "shape":
                payload["state_dict"][key] = value.flatten()[:1]
            elif operation == "missing":
                del payload["state_dict"][key]
            else:
                payload["state_dict"][key].flatten()[0] = float("nan")
        for operation in ("dtype", "shape", "missing", "nonfinite"):
            self.rewrite(lambda payload: corrupt(payload, operation))
            with self.subTest(operation=operation), self.assertRaises((ValueError, FloatingPointError)):
                self.load()

    def test_corrupt_bytes_and_symlink_rejected(self):
        write_bytes(self.path, b"not a torch checkpoint", replace=True)
        with self.assertRaises(ValueError):
            self.load()
        alias = self.path.parent / "alias.pt"
        alias.symlink_to(self.path)
        with self.assertRaises(PermissionError):
            training.load_checkpoint(alias, self.config, IMPL, fixture=True)

    def test_manifest_hash_cannot_be_unrelated_to_manifest_files(self):
        bad = {"files": FILES, "sha256": "e" * 64}
        with self.assertRaises(ValueError):
            training.checkpoint_bytes(self.model, self.config, bad, [1., 1.], 1,
                                      fixture=True, **self.identities)


class FitPersistenceTests(unittest.TestCase):
    def setUp(self):
        configure_determinism(seed=42, threads=1, cuda=False)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)

    def test_one_artificial_epoch_persists_timings_before_later_failure_and_reloads(self):
        config = proposed_config()
        model = build_model(config)
        train_rows, validation_rows = rows(), rows("validation")
        result = training.train_epochs(model, make_optimizer(model), arrays(), [0, 1],
            arrays(), validation_rows, config, IMPL, identity(), self.directory,
            device="cpu", guard=Guard(90, 4 * 1024**3), train_rows=train_rows,
            train_rows_sha256=digest_json(train_rows), fixture=True, maximum_epochs=1)
        telemetry_path = self.directory / "fit_telemetry.json"
        before = sha256_file(telemetry_path)
        telemetry = read_json(telemetry_path)
        self.assertEqual(telemetry["state"], "FIT_FINISHED_NOT_CAMPAIGN_COMPLETED")
        self.assertEqual(telemetry["cost_status"], "NOT_MEASURED")
        self.assertEqual(telemetry["fit_wall_seconds"], result["fit_wall_seconds"])
        self.assertGreater(result["fit_wall_seconds"], 0)
        self.assertEqual(telemetry["peak_cuda_allocated_bytes"], None)
        self.assertEqual(result["class_weights"], [1., 1.])
        self.assertEqual(result["epochs"], 1)
        self.assertTrue((self.directory / "preparation.json").is_file())
        with self.assertRaisesRegex(RuntimeError, "SIMULATED_LATE_BENCHMARK_FAILURE"):
            raise RuntimeError("SIMULATED_LATE_BENCHMARK_FAILURE")
        self.assertEqual(sha256_file(telemetry_path), before)
        restored, _ = training.load_checkpoint(self.directory / "checkpoint.pt", config, IMPL,
            fixture=True, expected_epoch=1, expected_weights=result["class_weights"],
            train_rows_sha256=digest_json(train_rows),
            effective_train_rows_sha256=result["effective_train_rows_sha256"],
            preparation_sha256=result["preparation_sha256"])
        predicted, scores, reasons = training.infer_batches(restored, arrays(), 2, "cpu", fixture=True)
        saved = read_json(self.directory / "selected_predictions.json")
        self.assertLessEqual(training.compare_reload(predicted, scores, reasons, saved), 1e-5)
        self.assertEqual(telemetry["checkpoint_sha256"], sha256_file(self.directory / "checkpoint.pt"))

    def test_training_population_hash_and_label_order_checked_before_optimizer_step(self):
        config = proposed_config()
        model = build_model(config)
        optimizer = make_optimizer(model)
        for labels, digest in (([1, 0], digest_json(rows())), ([0, 1], "e" * 64)):
            with self.subTest(labels=labels), patch.object(optimizer, "step") as step, self.assertRaises(ValueError):
                training.train_epochs(model, optimizer, arrays(), labels, arrays(), rows("validation"),
                    config, IMPL, identity(), self.directory, device="cpu", guard=Guard(),
                    train_rows=rows(), train_rows_sha256=digest, fixture=True, maximum_epochs=1)
            step.assert_not_called()
        self.assertFalse((self.directory / "preparation.json").exists())

    def test_failed_effective_support_persists_full_ids_and_reason_before_any_step(self):
        config = proposed_config()
        model = build_model(config)
        optimizer = make_optimizer(model)
        raw = arrays()
        raw[1] = 0
        with patch.object(optimizer, "step") as step, self.assertRaises(training.PreparationError):
            training.train_epochs(model, optimizer, raw, [0, 1], arrays(), rows("validation"),
                config, IMPL, identity(), self.directory, device="cpu", guard=Guard(),
                train_rows=rows(), train_rows_sha256=digest_json(rows()), fixture=True, maximum_epochs=1)
        step.assert_not_called()
        manifest = read_json(self.directory / "preparation.json")
        self.assertEqual(manifest["partitions"]["train"]["original_window_ids"],
                         ["fixture_train_0", "fixture_train_1"])
        self.assertEqual(manifest["partitions"]["train"]["reasons"], [None, "sigma_zero"])
        self.assertEqual(manifest["partitions"]["train"]["effective_support"]["support_gate"], "BLOCKED")
        failure = read_json(self.directory / "preparation_failure.json")
        self.assertEqual(failure["state"], "BLOCKED_BEFORE_FIT")
        self.assertEqual(failure["preparation_sha256"], sha256_file(self.directory / "preparation.json"))
        self.assertFalse((self.directory / "checkpoint.pt").exists())
        self.assertFalse((self.directory / "fit_telemetry.json").exists())

    def test_frozen_optimizer_and_epoch_limits_rejected_without_forward(self):
        config = proposed_config()
        model = build_model(config)
        for changed_optimizer, epochs in ((True, 1), (False, 2)):
            optimizer = make_optimizer(model)
            if changed_optimizer:
                optimizer.defaults["lr"] = .002
            with self.subTest(optimizer=changed_optimizer), patch.object(model, "forward") as forward:
                with self.assertRaises(ValueError):
                    training.train_epochs(model, optimizer, arrays(), [0, 1], arrays(), rows("validation"),
                        config, IMPL, identity(), self.directory, device="cpu", guard=Guard(),
                        train_rows=rows(), train_rows_sha256=digest_json(rows()),
                        fixture=True, maximum_epochs=epochs)
                forward.assert_not_called()

    def test_shared_selection_rule_retains_first_maximum_and_patience_eight(self):
        selector = EarlyStopping(8)
        self.assertEqual(selector.update(1, .5), (True, False))
        for epoch in range(2, 9):
            self.assertEqual(selector.update(epoch, .5), (False, False))
        self.assertEqual(selector.update(9, .5), (False, True))
        self.assertEqual(selector.best_epoch, 1)
        with self.assertRaises(ValueError):
            selector.update(10, float("nan"))


if __name__ == "__main__":
    unittest.main()
