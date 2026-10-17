"""#127: arrays y metadata fabricados, exclusivamente en TemporaryDirectory."""
from copy import deepcopy
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from rhythm import classical_g2_data as data
from rhythm.operational_evaluation import evaluate_windows


class G2ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="issue127_fake_g2_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.rows = {}
        for split, count, records in (("train", 32, ("201", "202")),
                                       ("validation", 100, ("108", "203"))):
            rows = []
            for i in range(count):
                label = int(i >= count // 2)
                record = records[label]
                group = "mitdb_subject_201_202" if split == "train" else f"mitdb_subject_{record}"
                rows.append({"window_id": f"fixture_{split}_{i}", "split": split,
                             "record_id": record, "group_id": group, "target_class": label})
            self.rows[split] = rows
        self.common = [{"window_id_10s": r["window_id"], **r} for r in self.rows["validation"]]
        self.refs = {"10": {name: [r["window_id"] for r in self.rows[split]]
                            for split, name in data.SPLIT_NAMES.items()}}
        self.manifest = {"g2_ref": data.G2_REF,
                         "model_preprocessing_ref_104": data.guards.PREPARATION_REF, "artifacts": {}}
        self.contract = {
            "source_refs": {}, "evaluation_identity": {
                "task_id": data.guards.TASK_ID, "split_sha256": data.guards.SPLIT_SHA,
                "preparation_ref": data.guards.PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
                "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
                "duration_s": 10, "samples": 3600, "stride_samples": 3600, "grid_origin_sample": 0,
                "purity": 1.0, "split": "validation", "population_ids_sha256": "1" * 64,
                "reference_sha256": "2" * 64, "reference_rows_sha256": "3" * 64},
            "development_index_refs": {"main_index.jsonl": {"sha256": "4" * 64}},
            "population": {}, "development_partitions": {}}
        for split, rows in self.rows.items():
            self.contract["population"][split] = {
                "windows": len(rows), "by_class": {"0": len(rows) // 2, "1": len(rows) // 2},
                "groups": len({r["group_id"] for r in rows}),
                "window_ids_sha256": data.guards.digest_json([r["window_id"] for r in rows])}
            self.contract["development_partitions"][split] = {
                "records": sorted({r["record_id"] for r in rows}),
                "groups": sorted({r["group_id"] for r in rows})}
            self.save_array(split, "X", np.arange(len(rows) * 6, dtype=np.float64).reshape(len(rows), 6))
            self.save_array(split, "y", np.array([r["target_class"] for r in rows], dtype=np.int64))
        policy = data.costs.make_cost_policy(self.rows["validation"], "5" * 64)
        history = {"pair_selection": policy["sampling_algorithm"], "batch_size": 1, "warmups": 10,
                   "pair_ids": policy["selected_window_ids"],
                   "pair_ids_sha256": policy["selected_window_ids_sha256"], "measurement_pairs": 100}
        self.contract["cost_policy"] = data.costs.make_cost_policy(
            self.rows["validation"], "5" * 64, historical_policy=history)
        self.save_refs()
        self.save_manifest()
        self.addCleanup(patch.stopall)
        patch.object(data.guards, "load_evaluation_contract", return_value=self.contract).start()
        patch.object(data.guards, "load_development_indices", return_value=(self.rows, self.common)).start()
        patch.object(data.g2_features, "load_schema", return_value={}).start()
        patch.object(data.g2_features, "schema_ref", return_value=data.G2_REF).start()

    def write(self, relative, payload):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return hashlib.sha256(payload).hexdigest()

    def save_array(self, split, kind, values):
        stream = io.BytesIO()
        np.save(stream, values)
        relative = f"{data.FEATURE_BASE}/10s_{data.SPLIT_NAMES[split]}_{kind}.npy"
        self.manifest["artifacts"][relative] = self.write(relative, stream.getvalue())

    def save_refs(self):
        self.manifest["artifacts"][data.REFERENCES_PATH] = self.write(
            data.REFERENCES_PATH, json.dumps(self.refs).encode())

    def save_manifest(self):
        self.contract["source_refs"][data.MANIFEST_PATH] = self.write(
            data.MANIFEST_PATH, json.dumps(self.manifest).encode())

    def read(self, split="train"):
        return data.read_g2(self.root, split=split, authorized=True)

    def test_default_denial_precedes_all_io(self):
        with patch.object(data, "load_metadata", side_effect=AssertionError("metadata accessed")):
            for authorized in (False, None, 1, "true"):
                with self.subTest(authorized=authorized), self.assertRaises(PermissionError):
                    data.read_g2(self.root, split="train", authorized=authorized)

    def test_test_or_other_split_denied_before_io(self):
        with patch.object(data, "load_metadata", side_effect=AssertionError("metadata accessed")):
            for split in ("test", "real", "../validation", "common_validation"):
                with self.subTest(split=split), self.assertRaises(PermissionError):
                    self.read(split)

    def test_metadata_does_not_open_npy_and_selects_train_only(self):
        original = Path.read_bytes
        def read(path):
            self.assertNotEqual(path.suffix, ".npy")
            self.assertTrue(path.is_relative_to(self.root))
            return original(path)
        with patch.object(Path, "read_bytes", read):
            metadata = data.load_metadata(self.root)
        self.assertEqual(metadata["smoke_train_ids"], [r["window_id"] for r in self.rows["train"]])
        self.assertFalse(set(metadata["smoke_train_ids"]) & set(metadata["reference_ids"]["common_validation"]))
        self.assertEqual(metadata["smoke_train_ids_sha256"], data.guards.digest_json(metadata["smoke_train_ids"]))

    def test_signed_fixture_arrays_are_read_only_aligned_float64(self):
        for split in ("train", "validation"):
            X, y, rows = self.read(split)
            self.assertEqual(X.shape, (len(self.rows[split]), 6))
            self.assertEqual(X.dtype, np.float64)
            self.assertEqual(y.dtype, np.int64)
            self.assertFalse(X.flags.writeable)
            self.assertFalse(y.flags.writeable)
            self.assertEqual(y.tolist(), [r["target_class"] for r in rows])

    def test_smoke_balanced_subset_preserves_interleaved_original_order(self):
        original = self.rows["train"][:]
        self.rows["train"][:] = [row for pair in zip(original[:16], original[16:]) for row in pair]
        ids = [r["window_id"] for r in self.rows["train"]]
        self.refs["10"]["train"] = ids
        self.contract["population"]["train"]["window_ids_sha256"] = data.guards.digest_json(ids)
        self.save_refs()
        self.save_manifest()
        self.assertEqual(data.load_metadata(self.root)["smoke_train_ids"], ids)

    def test_reader_identity_tamper_rejected_before_arrays(self):
        metadata = data.load_metadata(self.root)
        metadata["identities"]["train"]["reference_sha256"] = "0" * 64
        with patch.object(data, "load_metadata", return_value=metadata):
            with patch.object(data.guards.DevelopmentReader, "read_bytes", side_effect=AssertionError("array read")):
                with self.assertRaises(ValueError):
                    self.read()

    def test_corrupted_array_hash_is_rejected_before_numpy_load(self):
        relative = f"{data.FEATURE_BASE}/10s_train_X.npy"
        (self.root / relative).write_bytes(b"corruption")
        with patch.object(data.np, "load", side_effect=AssertionError("np.load before hash")):
            with self.assertRaisesRegex(ValueError, "firma"):
                self.read()

    def test_external_alias_and_symlink_rejected(self):
        relative = f"{data.FEATURE_BASE}/10s_train_X.npy"
        path = self.root / relative
        original = path.read_bytes()
        path.unlink()
        target = self.root / "fixture_elsewhere.npy"
        target.write_bytes(original)
        path.symlink_to(target)
        with patch.object(data.np, "load", side_effect=AssertionError("np.load on symlink")):
            with self.assertRaises(PermissionError):
                self.read()

    def test_unexpected_descriptor_paths_rejected_before_array_read(self):
        metadata = data.load_metadata(self.root)
        key = f"{data.FEATURE_BASE}/10s_train_X.npy"
        metadata["descriptors"]["train"]["ml/data/test/not_allowed.npy"] = metadata["descriptors"]["train"].pop(key)
        with patch.object(data, "load_metadata", return_value=metadata):
            with patch.object(data.guards.DevelopmentReader, "read_bytes", side_effect=AssertionError("array read")):
                with self.assertRaises(PermissionError):
                    self.read()

    def test_missing_manifest_or_frozen_manifest_hash_rejected(self):
        path = self.root / data.MANIFEST_PATH
        original = path.read_bytes()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.read()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "Metadata"):
            self.read()

    def test_schema_and_preparation_tampering_rejected(self):
        for key in ("g2_ref", "model_preprocessing_ref_104"):
            previous = self.manifest[key]
            self.manifest[key] = "forged"
            self.save_manifest()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Representación"):
                self.read()
            self.manifest[key] = previous

    def test_split_identity_rejected_before_array_read(self):
        self.contract["evaluation_identity"]["split_sha256"] = "0" * 64
        with patch.object(data.guards.DevelopmentReader, "read_bytes", side_effect=AssertionError("array read")):
            with self.assertRaises(ValueError):
                self.read()

    def test_reordered_or_duplicate_references_rejected(self):
        original = self.refs["10"]["train"][:]
        for ids in (list(reversed(original)), [original[0]] * len(original)):
            self.refs["10"]["train"] = ids
            self.save_refs()
            self.save_manifest()
            with self.subTest(ids=ids[:2]), self.assertRaises(ValueError):
                self.read()

    def test_population_denominator_does_not_follow_arrays(self):
        self.contract["population"]["train"]["windows"] -= 1
        with self.assertRaisesRegex(ValueError, "Población"):
            self.read()

    def test_nonfinite_wrong_dtype_shape_and_object_features_rejected(self):
        bad_nan = np.ones((32, 6), dtype=np.float64)
        bad_nan[0, 0] = np.nan
        for X in (bad_nan, np.ones((32, 6), dtype=np.float32), np.ones((32, 7)),
                  np.ones((31, 6)), np.array([["metadata"] * 6] * 32, dtype=object)):
            self.save_array("train", "X", X)
            self.save_manifest()
            with self.subTest(dtype=X.dtype, shape=X.shape), self.assertRaises(ValueError):
                self.read()

    def test_reversed_labels_or_single_class_rejected(self):
        for y in (np.array([r["target_class"] for r in reversed(self.rows["train"])], dtype=np.int64),
                  np.zeros(32, dtype=np.int64), np.arange(32, dtype=np.float64)):
            self.save_array("train", "y", y)
            self.save_manifest()
            with self.assertRaisesRegex(ValueError, "Dtype"):
                self.read()

    def test_feature_names_cannot_include_privileged_metadata_or_reorder(self):
        metadata = data.load_metadata(self.root)
        for names in (["record_id", *data.g2_features.FEATURE_ORDER[1:]],
                      list(reversed(data.g2_features.FEATURE_ORDER))):
            metadata["feature_names"] = names
            with patch.object(data, "load_metadata", return_value=metadata):
                with self.assertRaisesRegex(ValueError, "Columnas"):
                    self.read()

    def test_cost_template_uses_100_historical_ids_and_no_measurements(self):
        metadata = data.load_metadata(self.root)
        for family in ("svm", "lightgbm"):
            policy, record = data.make_classical_cost_template(metadata, family)
            self.assertEqual(policy, self.contract["cost_policy"])
            self.assertEqual(policy["sample_size"], 100)
            self.assertEqual(policy["warmups"], 10)
            self.assertEqual(policy["batch_size"], 1)
            self.assertEqual(record["status"], "TEMPLATE_NOT_EXECUTED")
            self.assertEqual(record["environment"]["gpu_count"], "NOT_MEASURED")
            self.assertEqual(record["environment"]["cuda_available"], "NOT_MEASURED")
            self.assertEqual(record["timings"]["full_inference_wall_seconds"]["status"], "NOT_MEASURED")
            self.assertEqual(record["timings"]["g2_extraction_wall_seconds"]["status"], "NOT_MEASURED")
            self.assertEqual(record["resources"]["cuda_peak_allocated_bytes"]["status"], "NOT_APPLICABLE")
            self.assertIsNone(record["resources"]["cuda_peak_allocated_bytes"]["value"])
            self.assertTrue(data.costs.validate_cost_record(record, policy))

    def test_missing_costs_cannot_be_promoted_to_measured(self):
        policy, record = data.make_classical_cost_template(data.load_metadata(self.root), "svm")
        record["status"] = "MEASURED"
        with self.assertRaises(ValueError):
            data.costs.validate_cost_record(record, policy)

    def test_cost_policy_cannot_replace_historical_ids(self):
        metadata = data.load_metadata(self.root)
        metadata["contract"] = deepcopy(metadata["contract"])
        metadata["contract"]["cost_policy"]["selected_window_ids"].reverse()
        with self.assertRaises(ValueError):
            data.make_classical_cost_template(metadata, "svm")


class PersistedFitValidationTests(unittest.TestCase):
    """Solo predicciones y metadata inventadas en memoria: ninguna E/S G2."""

    def setUp(self):
        self.rows = [{"window_id": f"invented_validation_{i}", "split": "validation",
                      "target_class": int(i >= 1019), "group_id": f"invented_group_{i % 4}"}
                     for i in range(1154)]
        self.ids = [row["window_id"] for row in self.rows]
        references = [{key: row[key] for key in ("window_id", "target_class", "group_id")}
                      for row in self.rows]
        self.identity = {
            "task_id": data.guards.TASK_ID, "split_sha256": data.guards.SPLIT_SHA,
            "preparation_ref": data.guards.PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
            "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
            "duration_s": 10, "samples": 3600, "stride_samples": 3600, "grid_origin_sample": 0,
            "purity": 1.0, "split": "validation", "population_ids_sha256": data.guards.digest_json(self.ids),
            "reference_sha256": "a" * 64, "reference_rows_sha256": data.guards.digest_json(references)}
        self.metadata = {"indices": {"validation": self.rows}, "contract": {
            "evaluation_identity": self.identity, "population": {"validation": {
                "windows": 1154, "by_class": {"0": 1019, "1": 135}, "groups": 4,
                "window_ids_sha256": data.guards.digest_json(self.ids)}}}}

    def fixture(self, family="svm"):
        labels = [int(i % 3 == 0) for i in range(1154)]
        scores = [1.25 if label else -0.75 for label in labels]
        metadata = {"kind": "decision_function", "calibrated": False,
                    "source": "SVC.decision_function_AFIB"}
        if family == "lightgbm":
            scores = [0.75 if label else 0.25 for label in labels]
            metadata = {"kind": "probability", "calibrated": False,
                        "source": "LGBMClassifier.predict_proba_AFIB"}
        predictions = {"window_ids": self.ids[:], "labels": labels, "scores": scores,
                       "score_metadata": metadata}
        return self.report(predictions), predictions

    def report(self, predictions):
        return evaluate_windows(
            authorized_ids=self.ids, window_ids=self.ids,
            y_true=[row["target_class"] for row in self.rows],
            group_ids=[row["group_id"] for row in self.rows], predicted_ids=predictions["window_ids"],
            y_pred=predictions["labels"], identity=self.identity, expected_identity=self.identity,
            scores=predictions["scores"], score_metadata=predictions["score_metadata"])

    def validate(self, report, predictions, family="svm"):
        return data.validate_persisted_fit(report, predictions, self.metadata, family)

    def test_complete_fixture_accepted_for_both_families_without_io_or_model(self):
        for family in ("svm", "lightgbm"):
            report, predictions = self.fixture(family)
            with self.subTest(family=family), \
                    patch.object(Path, "open", side_effect=AssertionError("opened a file")), \
                    patch.object(data, "load_metadata", side_effect=AssertionError("loaded metadata")), \
                    patch.object(data, "read_g2", side_effect=AssertionError("read G2")), \
                    patch.object(data.np, "load", side_effect=AssertionError("loaded an array")):
                actual = self.validate(report, predictions, family)
            self.assertEqual(actual, report)
            self.assertIsNot(actual, report)
            self.assertEqual(actual["total"], 1154)
            self.assertEqual(actual["coverage"], 1.0)
            self.assertEqual([len(row) for row in actual["confusion_matrix"]], [3, 3])
            self.assertEqual(set(actual["by_group"]), {f"invented_group_{i}" for i in range(4)})

    def test_h10_impossible_metrics_and_bad_labels_rejected(self):
        report, predictions = self.fixture()
        report.update(macro_f1=1000000000, recall_AFIB="EXCELLENT")
        predictions["labels"] = ["BAD"] * 1154
        with self.assertRaises(ValueError):
            self.validate(report, predictions)

    def test_every_report_component_is_checked_against_recomputation(self):
        original, predictions = self.fixture()
        alterations = (
            ("macro_f1", 1000000000), ("recall_AFIB", "EXCELLENT"), ("coverage", True),
            ("total", 1153), ("group_count", 3), ("by_group", {}),
            ("confusion_matrix", [[1, 2], [3, 4]]), ("by_class", {}),
            ("support", {"0": 1018, "1": 136}), ("window_ids_sha256", "g" * 64),
            ("identity_sha256", "b" * 64), ("groups_with_true_class", {"0": [], "1": []}),
            ("scores", [0.0] * 1154), ("score_metadata", None), ("unknown_field", True))
        for field, value in alterations:
            report = deepcopy(original)
            report[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
        for field in original:
            report = deepcopy(original)
            del report[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.validate(report, predictions)

    def test_group_metrics_ids_and_identity_cannot_be_forged(self):
        original, predictions = self.fixture()
        for field, value in (("macro_f1", -1), ("total", 1154), ("support", {"0": 1154, "1": 0}),
                             ("window_ids_sha256", "b" * 64), ("window_ids", self.ids)):
            report = deepcopy(original)
            report["by_group"]["invented_group_0"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
        report = deepcopy(original)
        report["by_group"]["nonexistent_group"] = report["by_group"].pop("invented_group_0")
        with self.assertRaises(ValueError):
            self.validate(report, predictions)

    def test_report_nonfinite_values_and_json_type_changes_rejected(self):
        original, predictions = self.fixture()
        for field, value in (("macro_f1", float("nan")), ("recall_AFIB", float("inf")),
                             ("coverage", 1), ("available", 1154.0), ("positive_class", True)):
            report = deepcopy(original)
            report[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.validate(report, predictions)

    def test_exact_unique_ordered_authorized_ids_required(self):
        report, original = self.fixture()
        for ids in (self.ids[::-1], self.ids[:-1], self.ids + ["extra"], [self.ids[0]] * 1154,
                    ["invented_elsewhere", *self.ids[1:]]):
            predictions = deepcopy(original)
            predictions["window_ids"] = ids
            with self.subTest(ids=ids[:2], count=len(ids)), self.assertRaises(ValueError):
                self.validate(report, predictions)

    def test_only_explicit_binary_prediction_labels_are_allowed(self):
        report, original = self.fixture()
        for label in ("BAD", "0", "unavailable", True, 1.0, None, -1, 2):
            predictions = deepcopy(original)
            predictions["labels"][0] = label
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.validate(report, predictions)
        predictions = deepcopy(original)
        predictions["labels"].pop()
        with self.assertRaises(ValueError):
            self.validate(report, predictions)

    def test_score_semantics_are_fixed_for_each_family(self):
        for family in ("svm", "lightgbm"):
            report, original = self.fixture(family)
            for field, value in (("source", "invented_source"), ("kind", "logit"),
                                 ("calibrated", True), ("calibrated", 0), ("extra", "value")):
                predictions = deepcopy(original)
                predictions["score_metadata"][field] = value
                with self.subTest(family=family, field=field, value=value), self.assertRaises(ValueError):
                    self.validate(report, predictions, family)
            with self.subTest(wrong_family=family), self.assertRaises(ValueError):
                self.validate(report, original, "lightgbm" if family == "svm" else "svm")
        with self.assertRaises(ValueError):
            self.validate(report, original, "unknown")

    def test_scores_must_be_finite_aligned_numeric_and_probability_bounded(self):
        for family in ("svm", "lightgbm"):
            report, original = self.fixture(family)
            bad_values = [None, True, "0.5", float("nan"), float("inf"), -float("inf"), 10 ** 1000]
            if family == "lightgbm":
                bad_values += [-0.01, 1.01]
            for score in bad_values:
                predictions = deepcopy(original)
                predictions["scores"][0] = score
                with self.subTest(family=family, score=score), self.assertRaises(ValueError):
                    self.validate(report, predictions, family)
            predictions = deepcopy(original)
            predictions["scores"].pop()
            with self.assertRaises(ValueError):
                self.validate(report, predictions, family)

    def test_inverted_classes_and_optimized_threshold_rejected_even_with_matching_report(self):
        for family in ("svm", "lightgbm"):
            _, predictions = self.fixture(family)
            predictions["labels"] = [1 - label for label in predictions["labels"]]
            forged_report = self.report(predictions)
            with self.subTest(family=family), self.assertRaisesRegex(ValueError, "umbral fijo"):
                self.validate(forged_report, predictions, family)

    def test_family_boundary_ties_follow_estimator_api(self):
        for family, score, expected in (("svm", 0.0, 1), ("svm", -0.0, 1), ("lightgbm", 0.5, 0)):
            _, predictions = self.fixture(family)
            predictions["scores"][0] = score
            predictions["labels"][0] = expected
            report = self.report(predictions)
            with self.subTest(family=family, score=score):
                self.assertEqual(self.validate(report, predictions, family), report)
            predictions["labels"][0] = 1 - expected
            with self.assertRaisesRegex(ValueError, "umbral fijo"):
                self.validate(self.report(predictions), predictions, family)

    def test_authorized_reference_labels_and_groups_are_bound_by_identity(self):
        report, predictions = self.fixture()
        for field, value in (("target_class", 1), ("group_id", "invented_replacement"),
                             ("window_id", "invented_replacement")):
            original = self.rows[0][field]
            self.rows[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
            self.rows[0][field] = original

    def test_complete_scientific_identity_and_hashes_required(self):
        report, predictions = self.fixture()
        original = deepcopy(self.identity)
        for field, value in (("split", "train"), ("split", "test"), ("label_mapping", {"N": 1, "AFIB": 0}),
                             ("positive_class", 0), ("duration_s", 5), ("reference_sha256", "x" * 64),
                             ("reference_rows_sha256", "b" * 64), ("population_ids_sha256", "b" * 64)):
            self.identity[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.validate(report, predictions)
            self.identity.clear()
            self.identity.update(original)
        for field in ("population_ids_sha256", "reference_sha256", "reference_rows_sha256"):
            del self.identity[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
            self.identity.update(original)

    def test_production_count_and_contract_population_cannot_be_redefined(self):
        report, predictions = self.fixture()
        population = self.metadata["contract"]["population"]["validation"]
        for field, value in (("windows", 1153), ("windows", 1154.0), ("groups", 3),
                             ("by_class", {"0": 1018, "1": 136}), ("window_ids_sha256", "b" * 64)):
            original = population[field]
            population[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
            population[field] = original
        self.rows.pop()
        population["windows"] = 1153
        with self.assertRaisesRegex(ValueError, "1.154"):
            self.validate(report, predictions)

    def test_predicted_reference_fields_and_missing_prediction_components_rejected(self):
        report, original = self.fixture()
        for field in ("y_true", "group_ids", "identity"):
            predictions = deepcopy(original)
            predictions[field] = []
            with self.subTest(extra=field), self.assertRaises(ValueError):
                self.validate(report, predictions)
        for field in original:
            predictions = deepcopy(original)
            del predictions[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.validate(report, predictions)

    def test_malformed_metadata_or_prediction_lists_fail_closed(self):
        report, original = self.fixture()
        for field in ("indices", "contract"):
            metadata = deepcopy(self.metadata)
            del metadata[field]
            with self.subTest(metadata_missing=field), self.assertRaises(ValueError):
                data.validate_persisted_fit(report, original, metadata, "svm")
        for field in ("labels", "scores", "window_ids"):
            for value in (None, "not_a_list", {}):
                predictions = deepcopy(original)
                predictions[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.validate(report, predictions)


class PersistedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{"window_id": f"fixture_w{i}", "target_class": int(i >= 2),
                      "group_id": "fixture_normal" if i < 2 else "fixture_afib", "split": "validation"}
                     for i in range(4)]
        self.ids = [r["window_id"] for r in self.rows]
        self.identity = {
            "task_id": data.guards.TASK_ID, "split_sha256": data.guards.SPLIT_SHA,
            "preparation_ref": data.guards.PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
            "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
            "duration_s": 10, "samples": 3600, "stride_samples": 3600, "grid_origin_sample": 0,
            "purity": 1.0, "split": "validation", "population_ids_sha256": data.guards.digest_json(self.ids),
            "reference_sha256": "1" * 64, "reference_rows_sha256": data.guards.digest_json(
                [{k: r[k] for k in ("window_id", "target_class", "group_id")} for r in self.rows])}
        self.current = self.report([0, 1, 0, 1])
        self.history = {"Dummy": self.report([0, 0, 0, 0]), "RF-G2": self.report([0, 1, 0, 0]),
                        "FCN": self.report([0, 0, 1, 0])}
        self.hashes = {"CURRENT": data.guards.digest_json(self.current),
                       **{k: data.guards.digest_json(v) for k, v in self.history.items()}}

    def report(self, predictions):
        return evaluate_windows(authorized_ids=self.ids, window_ids=self.ids,
                                predicted_ids=self.ids, y_true=[r["target_class"] for r in self.rows],
                                group_ids=[r["group_id"] for r in self.rows], y_pred=predictions,
                                identity=self.identity, expected_identity=self.identity,
                                unavailable_reasons=["fixture_missing" if x == "unavailable" else None for x in predictions])

    def compare(self):
        return data.compare_persisted_evaluations(
            self.current, self.history, current_method="svm", expected_identity=self.identity,
            authorized_rows=self.rows, expected_report_hashes=self.hashes)

    def test_comparison_copies_persisted_metrics_without_io_or_ranking(self):
        with patch.object(Path, "open", side_effect=AssertionError("comparison opened a file")):
            result = self.compare()
        self.assertEqual([r["method"] for r in result["rows"]], ["svm", "Dummy", "RF-G2", "FCN"])
        self.assertFalse(result["new_predictions"])
        self.assertFalse(result["historical_retraining"])
        self.assertFalse(result["superiority_claim"])
        self.assertEqual(result["rows"][1]["metrics"]["recall_AFIB"], 0)
        self.assertIsNone(result["rows"][1]["by_group"]["fixture_normal"]["recall_AFIB"])
        self.assertEqual(result["rows"][0]["metrics"]["macro_f1"], self.current["macro_f1"])

    def test_incompatible_identity_fails_even_when_report_digest_is_updated(self):
        self.history["FCN"]["identity"]["duration_s"] = 5
        self.hashes["FCN"] = data.guards.digest_json(self.history["FCN"])
        with self.assertRaises(ValueError):
            self.compare()

    def test_edited_historical_metric_fails_external_hash(self):
        self.history["Dummy"]["recall_AFIB"] = 1.0
        with self.assertRaisesRegex(ValueError, "inventario"):
            self.compare()

    def test_reordered_ids_cannot_be_silently_realigned(self):
        self.history["RF-G2"]["window_ids"].reverse()
        self.hashes["RF-G2"] = data.guards.digest_json(self.history["RF-G2"])
        with self.assertRaises(ValueError):
            self.compare()

    def test_changed_denominator_or_removed_group_rejected(self):
        for field, value in (("total", 3), ("by_group", {})):
            original = self.history["Dummy"][field]
            self.history["Dummy"][field] = value
            self.hashes["Dummy"] = data.guards.digest_json(self.history["Dummy"])
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compare()
            self.history["Dummy"][field] = original

    def test_unavailable_windows_remain_in_full_population(self):
        self.current = self.report([0, "unavailable", 1, 1])
        self.hashes["CURRENT"] = data.guards.digest_json(self.current)
        result = self.compare()["rows"][0]["metrics"]
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["coverage"], 0.75)
        self.assertEqual(result["confusion_matrix"], [[1, 0, 1], [0, 2, 0]])

    def test_external_reference_group_tampering_rejected(self):
        self.rows[0]["group_id"] = "invented_group"
        with self.assertRaisesRegex(ValueError, "acredita"):
            self.compare()


class HistoricalNormalizationTests(unittest.TestCase):
    """Predicciones históricas enteramente inventadas; sin modelos ni E/S."""

    def setUp(self):
        PersistedComparisonTests.setUp(self)
        for i, row in enumerate(self.rows):
            row.update(record_id="108" if i < 2 else "203", end_sample=(i + 1) * 3600)
        self.metadata = {"indices": {"validation": self.rows}, "contract": {
            "evaluation_identity": self.identity,
            "population": {"validation": {"windows": 4, "by_class": {"0": 2, "1": 2},
                                             "groups": 2,
                                             "window_ids_sha256": data.guards.digest_json(self.ids)}}}}

    report = PersistedComparisonTests.report

    def payloads(self, method="Dummy"):
        labels = {"Dummy": [0, 0, 0, 0], "RF-G2": [0, 1, 0, 0], "FCN": [0, 0, 1, 0]}[method]
        report = self.report(labels)
        if method == "FCN":
            scores = [0.75 if x else 0.25 for x in labels]
            report = evaluate_windows(
                authorized_ids=self.ids, window_ids=self.ids, predicted_ids=self.ids,
                y_true=[r["target_class"] for r in self.rows],
                group_ids=[r["group_id"] for r in self.rows], y_pred=labels,
                identity=self.identity, expected_identity=self.identity, scores=scores,
                score_metadata={"kind": "probability", "calibrated": False,
                                "source": "FCN_softmax_AFIB"})
            predictions = {"ids": self.ids[:], "predictions": labels, "scores": scores, "metrics": report}
            metrics = {"metrics": report}
            return json.dumps(predictions).encode(), json.dumps(metrics).encode()

        def legacy(part, grouped=False):
            result = {"confusion_matrix": [r[:2] for r in part["confusion_matrix"]],
                      "pairs": part["total"], "balanced_accuracy": part["balanced_accuracy"],
                      "recall_AFIB": part["recall_AFIB"], "recall_N": part["recall_N"],
                      "sensitivity_AFIB": part["sensitivity_AFIB"], "specificity_N": part["specificity_AFIB"]}
            if grouped:
                result["by_class"] = part["support"]
            else:
                result.update({key: part[key] for key in ("macro_f1", "support", "positive_class",
                              "precision_AFIB", "precision_N", "f1_AFIB", "f1_N")})
                result.update(class_order=[0, 1], by_group={group: legacy(value, True)
                              for group, value in part["by_group"].items()})
                result["confusion_matrix_normalized_true"] = [
                    [count / sum(row) if sum(row) else 0.0 for count in row]
                    for row in result["confusion_matrix"]]
            return result
        metrics = legacy(report)
        rows = []
        for row, prediction in zip(self.rows, labels):
            entry = {"candidate_id": "dummy_most_frequent_10s" if method == "Dummy" else "rf_g2_10s",
                     **{k: row[k] for k in ("record_id", "group_id", "window_id", "end_sample", "target_class")},
                     "predicted_class": prediction}
            if method == "RF-G2":
                entry.update(duration_s=10, pair_window_id_10s=row["window_id"])
            rows.append(entry)
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        if method == "RF-G2":
            metrics = {"candidate_id": "rf_g2_10s", "duration_s": 10, "metrics": metrics}
        return stream.getvalue().encode(), json.dumps(metrics).encode()

    def adapt(self, method="Dummy", prediction_payload=None, metrics_payload=None, hashes=None):
        default_predictions, default_metrics = self.payloads(method)
        prediction_payload = default_predictions if prediction_payload is None else prediction_payload
        metrics_payload = default_metrics if metrics_payload is None else metrics_payload
        paths = data.HISTORICAL_EVALUATION_PATHS[method]
        hashes = hashes or {paths["predictions"]: hashlib.sha256(prediction_payload).hexdigest(),
                            paths["metrics"]: hashlib.sha256(metrics_payload).hexdigest()}
        return data.normalize_historical_evaluation(
            method, prediction_payload=prediction_payload, metrics_payload=metrics_payload,
            metadata=self.metadata, expected_source_hashes=hashes,
            historical_identity_sha256="a" * 64)

    def test_three_formats_normalize_without_io_or_model_and_keep_originals(self):
        before = deepcopy(self.metadata)
        for method in ("Dummy", "RF-G2", "FCN"):
            with self.subTest(method=method), patch.object(Path, "open", side_effect=AssertionError("file opened")), \
                    patch.object(data.np, "load", side_effect=AssertionError("array opened")):
                result = self.adapt(method)
                self.assertEqual(result["report"]["window_ids"], self.ids)
                self.assertEqual(result["report"]["coverage"], 1.0)
                self.assertEqual(result["report"]["unavailable"], 0)
                self.assertEqual(result["report_sha256"], data.guards.digest_json(result["report"]))
                self.assertFalse(result["new_predictions"])
                self.assertFalse(result["historical_retraining"])
        self.assertEqual(self.metadata, before)

    def test_source_hash_mismatch_rejected_before_parsing(self):
        paths = data.HISTORICAL_EVALUATION_PATHS["Dummy"]
        with self.assertRaisesRegex(ValueError, "hash"):
            self.adapt(prediction_payload=b"not csv", hashes={paths["predictions"]: "0" * 64,
                                                             paths["metrics"]: "0" * 64})

    def test_legacy_aggregate_and_group_metrics_recomputed(self):
        predictions, metrics = self.payloads()
        original = json.loads(metrics)
        for field, value in (("macro_f1", 0.99), ("support", {"0": 3, "1": 1}),
                             ("confusion_matrix", [[2, 0], [0, 2]]), ("pairs", 3),
                             ("positive_class", True), ("by_group", {})):
            modified = deepcopy(original)
            modified[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.adapt(prediction_payload=predictions, metrics_payload=json.dumps(modified).encode())
        original["by_group"]["fixture_normal"]["recall_N"] = 0.1
        with self.assertRaises(ValueError):
            self.adapt(prediction_payload=predictions, metrics_payload=json.dumps(original).encode())

    def test_legacy_rows_require_exact_ids_labels_groups_records_and_times(self):
        predictions, metrics = self.payloads()
        entries = list(csv.DictReader(io.StringIO(predictions.decode())))
        for field, value in (("window_id", "foreign"), ("group_id", "foreign"),
                             ("record_id", "foreign"), ("end_sample", "0"),
                             ("target_class", "1"), ("predicted_class", "unavailable")):
            modified = deepcopy(entries)
            modified[0][field] = value
            stream = io.StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=list(modified[0]))
            writer.writeheader(); writer.writerows(modified)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.adapt(prediction_payload=stream.getvalue().encode(), metrics_payload=metrics)
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(entries[0]))
        writer.writeheader(); writer.writerows(entries[::-1])
        with self.assertRaises(ValueError):
            self.adapt(prediction_payload=stream.getvalue().encode(), metrics_payload=metrics)

    def test_fcn_payload_identity_scores_and_duplicate_metrics_checked(self):
        predictions, metrics = self.payloads("FCN")
        original = json.loads(predictions)
        for field, value in (("ids", self.ids[::-1]), ("predictions", [True, 0, 1, 0]),
                             ("scores", [float("nan")] * 4)):
            changed = deepcopy(original); changed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.adapt("FCN", json.dumps(changed).encode(), metrics)
        changed = json.loads(metrics)
        changed["metrics"]["identity"]["duration_s"] = 5
        with self.assertRaises(ValueError):
            self.adapt("FCN", predictions, json.dumps(changed).encode())

    def test_malformed_json_roots_and_metrics_fail_as_validation_errors(self):
        for method in ("Dummy", "RF-G2", "FCN"):
            predictions, _ = self.payloads(method)
            for value in (None, [], "not an object", 42, {"metrics": None}, {"metrics": []}):
                with self.subTest(method=method, root=value), self.assertRaises(ValueError):
                    self.adapt(method, predictions, json.dumps(value).encode())

    def test_historical_only_comparison_never_invents_a_current_classifier(self):
        adapted = {method: self.adapt(method)["report"] for method in ("Dummy", "RF-G2", "FCN")}
        result = data.compare_persisted_evaluations(
            None, adapted, current_method=None, expected_identity=self.identity,
            authorized_rows=self.rows,
            expected_report_hashes={name: data.guards.digest_json(report) for name, report in adapted.items()})
        self.assertEqual([entry["method"] for entry in result["rows"]], ["Dummy", "RF-G2", "FCN"])
        self.assertFalse(result["new_predictions"])

    def test_historical_only_mode_requires_both_current_fields_to_be_absent(self):
        adapted = {method: self.adapt(method)["report"] for method in ("Dummy", "RF-G2", "FCN")}
        for report, method in ((None, "svm"), ({}, None)):
            with self.subTest(method=method), self.assertRaises(ValueError):
                data.compare_persisted_evaluations(
                    report, adapted, current_method=method, expected_identity=self.identity,
                    authorized_rows=self.rows,
                    expected_report_hashes={name: data.guards.digest_json(value) for name, value in adapted.items()})


if __name__ == "__main__":
    unittest.main()
