"""Synthetic checks for the development protocol and the final-test gate.

These tests never load the reserved evaluation CSV or historical data arrays.
The official split contains row indices only; all fitted inputs are synthetic.
"""

from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.utils.class_weight import compute_sample_weight


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))

import classic_heartbeat as heartbeat  # noqa: E402


def synthetic_heartbeats(n_per_class: int = 8) -> tuple[np.ndarray, np.ndarray]:
    """Return reproducible miniature signals, independent of every ECG CSV."""
    rng = np.random.default_rng(2026)
    labels = np.repeat(np.arange(5), n_per_class)
    values = rng.uniform(0.05, 0.15, size=(len(labels), 187))
    for row, label in enumerate(labels):
        values[row, 10 + 20 * label : 20 + 20 * label] += 0.6
        values[row, 140:] = 0.0
    return values, labels


def notebook_padding_reference():
    """Compile just the audited function, never another notebook statement."""
    path = ROOT / "ml/notebooks/05_exploracion_dataset_ecg_v2.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    definitions = []
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.FunctionDef) and node.name == "trailing_zero_summary":
                definitions.append(node)
    if len(definitions) != 1:
        raise AssertionError("Notebook 05 must define exactly one padding reference.")

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    namespace = {"np": np, "N_FEATURES": 187, "require": require}
    isolated = ast.Module(body=definitions, type_ignores=[])
    exec(compile(ast.fix_missing_locations(isolated), str(path), "exec"), namespace)
    return namespace["trailing_zero_summary"]


class SampleWeightRecorder(ClassifierMixin, BaseEstimator):
    """Observe precisely which labels and weights a cloned CV fit received."""

    def fit(self, X, y, sample_weight=None):
        self.classes_ = np.unique(y)
        self.n_features_in_ = X.shape[1]
        self.fit_labels_ = np.array(y, copy=True)
        self.received_weights_ = (
            None if sample_weight is None else np.array(sample_weight, copy=True)
        )
        return self

    def predict(self, X):
        return np.full(len(X), self.classes_[0])


class ClassicHeartbeatPaddingTest(unittest.TestCase):
    def test_padding_matches_notebook_05_including_degenerate_rows(self):
        values = np.zeros((9, 187), dtype=np.float64)
        values[1, 0] = 1.0
        values[2, -1] = 0.25
        values[3, 3] = 0.5
        values[3, 40] = 1e-12
        values[4, :] = np.linspace(0.0, 1.0, 187)
        values[5, :17] = 0.4
        values[6, :80] = 0.6
        values[6, 50] = 0.0  # Internal zero is not trailing padding.
        values[7, :] = -0.0
        values[8, 55] = -1e-7
        reference = notebook_padding_reference()
        for tolerance in (None, 0.0, 1e-9, 1e-6):
            with self.subTest(tolerance=tolerance):
                expected = reference(values, atol=tolerance)
                actual = heartbeat.trailing_zero_summary(values, atol=tolerance)
                for expected_vector, actual_vector in zip(expected, actual):
                    np.testing.assert_array_equal(actual_vector, expected_vector)
                    self.assertEqual(actual_vector.dtype, np.dtype("int16"))
        padding, useful = heartbeat.trailing_zero_summary(values)
        np.testing.assert_array_equal(padding + useful, np.full(9, 187))
        self.assertEqual(useful[0], 0)
        self.assertEqual(padding[2], 0)
        with self.assertRaises(ValueError):
            heartbeat.trailing_zero_summary(values, atol=-1e-6)

    def test_padding_only_ignores_morphology_at_equal_lengths(self):
        values = np.zeros((3, 187))
        values[0, :80] = np.linspace(0.1, 0.9, 80)
        values[1, :80] = np.linspace(0.9, 0.1, 80)
        values[2, :120] = 0.5
        actual = heartbeat.HeartbeatRepresentation("padding_only").fit_transform(values)
        self.assertEqual(actual.shape[0], 3)
        self.assertLessEqual(actual.shape[1], 3)
        np.testing.assert_array_equal(actual[0], actual[1])
        self.assertFalse(np.array_equal(actual[0], actual[2]))

    def test_resampling_removes_only_suffix_and_interpolates_useful_signal(self):
        values = np.zeros((3, 187))
        values[0, :4] = [0.2, 0.8, 0.4, 0.6]
        values[1, 0] = 0.7
        original = values.copy()
        transformed = heartbeat.HeartbeatRepresentation("resample").fit_transform(values)
        expected = np.interp(np.linspace(0, 3, 187), np.arange(4), values[0, :4])
        np.testing.assert_allclose(transformed[0], expected)
        np.testing.assert_allclose(transformed[1], np.full(187, 0.7))
        np.testing.assert_array_equal(transformed[2], np.zeros(187))
        np.testing.assert_array_equal(values, original)

    def test_exact_groups_keep_duplicates_together_without_rounding(self):
        values = np.zeros((6, 187), dtype=np.float64)
        values[0, 0] = values[2, 0] = 0.2
        values[1, 0] = 0.7
        values[3, 0] = 0.2 + 1e-12
        groups = heartbeat.exact_groups(values)
        self.assertEqual(groups.dtype, np.dtype("int64"))
        self.assertEqual(groups[0], groups[2])
        self.assertEqual(groups[4], groups[5])
        self.assertNotEqual(groups[0], groups[3])
        self.assertEqual(len(np.unique(groups)), 4)
        np.testing.assert_array_equal(groups, heartbeat.exact_groups(values.copy()))


class ClassicHeartbeatPipelineTest(unittest.TestCase):
    def test_pipeline_scaler_is_fitted_only_on_training_and_seed_reconstructs(self):
        train, labels = synthetic_heartbeats(5)
        validation = np.full((3, 187), 20.0)
        spec = {"family":"random_forest", "params":{"n_estimators":5,"max_depth":3},
                "representation":"original", "scaling":"standard", "balance":"balanced", "random_state":42}
        one = heartbeat.build_pipeline(spec,n_jobs=1).fit(train,labels)
        mean = one.named_steps["scale"].mean_.copy()
        np.testing.assert_allclose(mean,train.astype(np.float32).mean(axis=0,dtype=np.float64))
        one.predict(validation)
        np.testing.assert_array_equal(mean,one.named_steps["scale"].mean_)
        two = heartbeat.build_pipeline(json.loads(json.dumps(spec)),n_jobs=1).fit(train,labels)
        np.testing.assert_array_equal(one.predict(train),two.predict(train))
        for values in (np.zeros((5,186)),np.full((5,187),np.nan)):
            with self.assertRaises(ValueError):
                heartbeat.HeartbeatRepresentation().fit(values)
        with self.assertRaises(ValueError):
            heartbeat.metrics(np.array([5]),np.array([0]))

    def test_class_order_and_empty_class_metrics_are_explicit(self):
        labels = np.array([0, 0, 1, 2, 3, 4])
        predictions = np.array([0, 0, 0, 0, 0, 0])
        report = heartbeat.metrics(labels, predictions)
        self.assertEqual(list(report["per_class"]), ["N", "S", "V", "F", "Q"])
        self.assertAlmostEqual(report["balanced_accuracy"], 0.2)
        self.assertAlmostEqual(report["f1_macro"], 0.1)
        expected = np.zeros((5, 5), dtype=int)
        expected[:, 0] = [2, 1, 1, 1, 1]
        np.testing.assert_array_equal(report["confusion_matrix"], expected)
        for name in ("S", "V", "F", "Q"):
            self.assertEqual(report["per_class"][name]["f1"], 0.0)
            self.assertEqual(report["per_class"][name]["support"], 1)
        missing = heartbeat.metrics(np.array([0, 0]), np.array([0, 0]))
        self.assertEqual(np.asarray(missing["confusion_matrix"]).shape, (5, 5))
        self.assertTrue(np.isfinite(missing["confusion_matrix_normalized"]).all())

    def test_balanced_sample_weights_are_calculated_inside_each_cv_fit(self):
        labels = np.array([0] * 12 + [1] * 6 + [2] * 4 + [3] * 3 + [4] * 3)
        values = np.arange(len(labels) * 187, dtype=float).reshape(-1, 187)
        groups = np.arange(len(labels))
        prototype = heartbeat.FoldWeightedClassifier(SampleWeightRecorder(), balance="balanced")
        splitter = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42)
        saw_different_weights = False
        global_weights = compute_sample_weight("balanced", labels)
        for train, validation in splitter.split(values, labels, groups):
            fitted = clone(prototype).fit(values[train], labels[train])
            observed = fitted.estimator_.received_weights_
            np.testing.assert_allclose(observed, compute_sample_weight("balanced", labels[train]))
            np.testing.assert_array_equal(fitted.estimator_.fit_labels_, labels[train])
            self.assertEqual(len(observed), len(train))
            self.assertEqual(np.intersect1d(train, validation).size, 0)
            saw_different_weights |= not np.allclose(observed, global_weights[train])
        self.assertTrue(saw_different_weights, "Fixture must distinguish fold-local from global weights.")

    def test_no_balancing_passes_no_implicit_weights(self):
        values, labels = synthetic_heartbeats(2)
        model = heartbeat.FoldWeightedClassifier(SampleWeightRecorder(), balance="none")
        model.fit(values, labels)
        self.assertIsNone(model.estimator_.received_weights_)


class ClassicHeartbeatGateTest(unittest.TestCase):
    def decision(self):
        report=heartbeat.metrics(np.arange(5),np.arange(5))
        return {"decision_id":"synthetic-unit-test", "identity":{},
                "test_used_for_selection":False, "final_random_state":42,
                "model_spec":{"family":"decision_tree","params":{"max_depth":2},
                              "representation":"original","scaling":"none","balance":"none","random_state":42},
                "classes":dict(zip(map(str,range(5)),heartbeat.CLASS_NAMES)),
                "versions":heartbeat.environment_versions(),
                "selection":{"criterion":["mean validation f1_macro"],
                             "validation_f1_macro_mean":1.0,"validation_balanced_accuracy_mean":1.0,
                             "seed_42_metrics":report,"stability_seeds":[42,123,2026,31415,27182],
                             "development_summary_sha256":"a"*64}}

    def test_gate_requires_complete_freeze_rejects_tampering_and_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(heartbeat,"_verify_identity"):
            path=Path(tmp)/"decision.json"
            with self.assertRaises(FileNotFoundError): heartbeat.load_frozen_config(path)
            frozen=heartbeat.freeze_config(self.decision(),path)
            self.assertEqual(heartbeat.load_frozen_config(path),frozen)
            with self.assertRaises(FileExistsError): heartbeat.freeze_config(self.decision(),path)
            frozen["model_spec"]["params"]["max_depth"]=8
            heartbeat.write_json(path,frozen)
            with self.assertRaisesRegex(ValueError,"checksum"): heartbeat.load_frozen_config(path)
            for bad_key in ("selection","versions","classes","model_spec"):
                invalid=self.decision(); invalid[bad_key]={}
                with self.assertRaises((ValueError,KeyError)):
                    heartbeat.freeze_config(invalid,Path(tmp)/(bad_key+".json"))

    def test_official_npz_is_loaded_without_regenerating_partition(self):
        metadata,indices=heartbeat.validate_split()
        self.assertEqual([len(indices[k]) for k in ("train_indices","validation_indices","excluded_indices")],[70043,17511,0])
        np.testing.assert_array_equal(np.sort(np.concatenate(list(indices.values()))),np.arange(87554))
        self.assertEqual(metadata["random_state"],42)
        self.assertEqual(np.intersect1d(indices["train_indices"],indices["validation_indices"]).size,0)
        self.assertEqual(np.intersect1d(indices["train_indices"],indices["excluded_indices"]).size,0)

    def test_final_notebook_cannot_load_data_without_frozen_configuration(self):
        import classic_experiment as experiment
        with tempfile.TemporaryDirectory() as tmp, patch.object(experiment,"FINAL_CONFIG",Path(tmp)/"missing.json"), \
             patch.object(heartbeat,"load_development") as development, patch.object(experiment.pd,"read_csv") as csv:
            with self.assertRaises(FileNotFoundError): experiment.evaluate_final()
            development.assert_not_called(); csv.assert_not_called()
        notebook=json.loads((ROOT/"ml/notebooks/08_evaluacion_final_modelo_clasico_ecg_v2.ipynb").read_text())
        code="\n".join("".join(c["source"]) for c in notebook["cells"] if c["cell_type"]=="code")
        self.assertIn("exp.evaluate_final()",code)
        for forbidden in ("GridSearchCV","RandomizedSearchCV","train_test_split","select_development"):
            self.assertNotIn(forbidden,code)

    def test_development_guard_blocks_open_before_reserved_file_is_read(self):
        import classic_experiment as experiment
        with experiment.protect_reserved_test():
            with self.assertRaisesRegex(PermissionError,"prohibido"):
                (ROOT/"ml/data/raw/mitbih_test.csv").open("rb")

    def test_bootstrap_reuses_confusion_counts_and_fixed_seed(self):
        import classic_experiment as experiment
        matrix=np.eye(5,dtype=int)*20
        matrix[0,0]-=2; matrix[0,1]+=2
        first=experiment.bootstrap_intervals(matrix,replicates=100,seed=42)
        self.assertEqual(first,experiment.bootstrap_intervals(matrix,replicates=100,seed=42))
        for metric in ("f1_macro","balanced_accuracy"):
            lo,hi=first[metric]
            self.assertTrue(0<=lo<=hi<=1)

    def test_final_workflow_predicts_once_and_replay_does_not_reopen_data(self):
        import classic_experiment as experiment
        values, labels=synthetic_heartbeats(10)
        spec=self.decision()["model_spec"]
        frozen={"model_spec":spec,"decision_sha256":"b"*64,
                "source_sha256":experiment.source_identity()}
        predictions=[]
        original_predict=heartbeat.FoldWeightedClassifier.predict
        def tracked_predict(model,X):
            predictions.append(len(X))
            return original_predict(model,X)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); reports=root/"reports"; reports.mkdir()
            path=root/"synthetic_evaluation.csv"
            np.savetxt(path,np.column_stack([values[:10],labels[::5][:10]]),delimiter=",")
            dataset={"X":values,"y":labels,
                     "indices":{"train_indices":np.arange(40),"validation_indices":np.arange(40,50),"excluded_indices":np.array([],dtype=int)},
                     "manifest":{"files":{"final_evaluation":{"path":path.name,"rows":10,
                                 "size_bytes":path.stat().st_size,"sha256":heartbeat.sha256_file(path)}}}}
            with patch.object(experiment,"ROOT",root), patch.object(experiment,"REPORTS",reports), \
                 patch.object(experiment,"MODEL_PATH",root/"model.joblib"), \
                 patch.object(experiment,"source_identity",return_value=frozen["source_sha256"]), \
                 patch.object(experiment,"draw_confusion"), \
                 patch.object(heartbeat,"load_frozen_config",return_value=frozen), \
                 patch.object(heartbeat,"load_development",return_value=dataset) as development, \
                 patch.object(heartbeat.FoldWeightedClassifier,"predict",tracked_predict), \
                 patch.object(experiment.pd,"read_csv",wraps=experiment.pd.read_csv) as csv:
                first=experiment.evaluate_final()
                second=experiment.evaluate_final()
                self.assertEqual(first,second)
                self.assertEqual(predictions,[10])
                self.assertEqual(csv.call_count,1)
                self.assertEqual(development.call_count,1)
                self.assertEqual(first["fit_rows"],50)
                self.assertEqual(first["model_spec"],spec)
                self.assertEqual(json.loads((reports/"final_test_access.json").read_text())["status"],"completed")


if __name__ == "__main__":
    unittest.main()
