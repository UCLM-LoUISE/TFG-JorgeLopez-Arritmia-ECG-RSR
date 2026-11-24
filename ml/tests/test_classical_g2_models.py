"""Fixtures CPU #127: no abre ECG, arrays históricos, ledger o modelos reales."""
from __future__ import annotations

from copy import deepcopy
from importlib.metadata import version
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import warnings

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import classical_g2_models as models
from evaluation_guards import digest_json
from operational_evaluation import evaluate_windows


def fabricated():
    random = np.random.default_rng(127)
    X = random.normal(size=(160, 6)).astype(np.float64)
    y = np.array([0] * 120 + [1] * 40, dtype=np.int64)
    X[y == 1, 0] += 2
    validation = random.normal(size=(60, 6)).astype(np.float64)
    labels = np.array([0] * 40 + [1] * 20, dtype=np.int64)
    validation[labels == 1, 0] += 2
    return X, y, validation, labels


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.X, cls.y, cls.validation, cls.labels = fabricated()
        cls.svm, cls.svm_diagnostics = models.fit_model("svm", cls.X, cls.y, cls.validation, cls.labels)
        cls.lightgbm, cls.lgbm_diagnostics = models.fit_model("lightgbm", cls.X, cls.y, cls.validation, cls.labels)

    def test_exact_svm_pipeline_and_parameters(self):
        self.assertEqual(list(self.svm.named_steps), ["scaler", "svc"])
        self.assertEqual(self.svm.named_steps["scaler"].get_params(), models.SCALER_PARAMETERS)
        self.assertEqual(self.svm.named_steps["svc"].get_params(), models.SVM_PARAMETERS)
        self.assertEqual(models.SVM_PARAMETERS["max_iter"], 20000)
        self.assertFalse(models.SVM_PARAMETERS["probability"])
        self.assertTrue(self.svm_diagnostics["promotable"])

    def test_scaler_and_balance_fit_only_training_despite_validation_extremes(self):
        altered = self.validation * 1e12 + 1e15
        other, diagnostic = models.fit_model("svm", self.X, self.y, altered, 1 - self.labels)
        for name in ("mean_", "var_", "scale_"):
            np.testing.assert_array_equal(getattr(other.named_steps["scaler"], name),
                                          getattr(self.svm.named_steps["scaler"], name))
        np.testing.assert_array_equal(other.named_steps["svc"].class_weight_, [2/3, 2])
        np.testing.assert_array_equal(other.named_steps["svc"].support_vectors_,
                                      self.svm.named_steps["svc"].support_vectors_)
        self.assertEqual(diagnostic["scaler_training_rows"], 160)
        before = other.named_steps["scaler"].mean_.copy()
        models.predict_scores("svm", other, altered)
        np.testing.assert_array_equal(before, other.named_steps["scaler"].mean_)

    def test_svm_nonconvergence_status_without_warning_blocks_promotion(self):
        fake = deepcopy(self.svm)
        fake.named_steps["svc"].fit_status_ = 1
        with patch.object(fake, "fit", return_value=fake), patch.object(models, "build_model", return_value=fake):
            _, diagnostic = models.fit_model("svm", self.X, self.y)
        self.assertFalse(diagnostic["promotable"])
        self.assertEqual(diagnostic["fit_status"], 1)
        self.assertEqual(diagnostic["warnings"], [])

    def test_svm_convergence_warning_with_zero_status_blocks_promotion(self):
        from sklearn.exceptions import ConvergenceWarning
        fake = deepcopy(self.svm)
        def warning_fit(*args, **kwargs):
            warnings.warn("solver warning retained verbatim", ConvergenceWarning)
            return fake
        with patch.object(fake, "fit", side_effect=warning_fit), patch.object(models, "build_model", return_value=fake):
            _, diagnostic = models.fit_model("svm", self.X, self.y)
        self.assertFalse(diagnostic["promotable"])
        self.assertEqual(diagnostic["warnings"], [{"category": "ConvergenceWarning", "message": "solver warning retained verbatim"}])

    def test_backend_error_retains_warnings_and_output(self):
        fake = deepcopy(self.svm)
        def failed(*args, **kwargs):
            print("backend message")
            warnings.warn("before backend failure", RuntimeWarning)
            raise RuntimeError("fixture failure")
        with patch.object(fake, "fit", side_effect=failed), patch.object(models, "build_model", return_value=fake):
            with self.assertRaises(models.ModelFitFailure) as error:
                models.fit_model("svm", self.X, self.y)
        self.assertFalse(error.exception.diagnostics["promotable"])
        self.assertIn("backend message", error.exception.diagnostics["stdout"])
        self.assertEqual(error.exception.diagnostics["warnings"][0]["message"], "before backend failure")
        self.assertEqual(error.exception.diagnostics["failure_phase"], "FIT")
        self.assertIs(error.exception.estimator, fake)

    def test_post_fit_validation_failure_preserves_model_warnings_and_output(self):
        cases = [("svm", deepcopy(self.svm)), ("lightgbm", deepcopy(self.lightgbm))]
        cases[0][1].named_steps["scaler"].mean_[0] += 10
        cases[1][1]._evals_result = {"validation": {"binary_logloss": [0.4]}}
        for family, fake in cases:
            def finished(*args, **kwargs):
                print("fit finished before invalid metadata")
                warnings.warn("retained post-fit warning", UserWarning)
                return fake
            with self.subTest(family=family), patch.object(fake, "fit", side_effect=finished), \
                    patch.object(models, "build_model", return_value=fake):
                with self.assertRaises(models.ModelFitFailure) as error:
                    models.fit_model(family, self.X, self.y, self.validation, self.labels)
            diagnostic = error.exception.diagnostics
            self.assertFalse(diagnostic["promotable"])
            self.assertEqual(diagnostic["failure_phase"], "POST_FIT_VALIDATION")
            self.assertEqual(diagnostic["warnings"][0]["message"], "retained post-fit warning")
            self.assertIn("fit finished", diagnostic["stdout"])
            self.assertIs(error.exception.estimator, fake)

    def test_lightgbm_exact_cpu_parameters_train_balance_and_single_metric(self):
        parameters = self.lightgbm.get_params()
        self.assertEqual(parameters, models.effective_parameters("lightgbm", self.y)["classifier"])
        self.assertEqual(parameters["scale_pos_weight"], 3.0)
        self.assertIsNone(parameters["class_weight"])
        self.assertFalse(parameters["is_unbalance"])
        self.assertEqual(parameters["device_type"], "cpu")
        self.assertEqual(parameters["metric"], "None")
        self.assertEqual(parameters["n_jobs"], 4)
        self.assertEqual(set(self.lightgbm.evals_result_), {"validation"})
        self.assertEqual(set(self.lightgbm.evals_result_["validation"]), {"macro_f1"})
        self.assertEqual(self.lightgbm.best_iteration_, int(np.argmax(self.lightgbm.evals_result_["validation"]["macro_f1"])) + 1)

    def test_lightgbm_fit_has_only_validation_no_weighted_eval(self):
        fake = deepcopy(self.lightgbm)
        with patch.object(fake, "fit", return_value=fake) as fit, patch.object(models, "build_model", return_value=fake):
            models.fit_model("lightgbm", self.X, self.y, self.validation, self.labels)
        keywords = fit.call_args.kwargs
        self.assertEqual(set(keywords), {"eval_set", "eval_names", "eval_metric", "callbacks"})
        self.assertEqual(keywords["eval_names"], ["validation"])
        self.assertIs(keywords["eval_set"][0][0], self.validation)
        self.assertIs(keywords["eval_set"][0][1], self.labels)
        self.assertIs(keywords["eval_metric"], models.macro_f1)
        stopper = keywords["callbacks"][1]
        self.assertEqual(stopper.stopping_rounds, 30)
        self.assertTrue(stopper.first_metric_only)
        self.assertEqual(stopper.min_delta, 0.0)

    def test_diagnostics_capture_versions_and_effective_booster_parameters(self):
        for diagnostic in (self.svm_diagnostics, self.lgbm_diagnostics):
            self.assertEqual(diagnostic['library_versions'], {name:version(name) for name in
                             ('scikit-learn', 'lightgbm', 'numpy', 'threadpoolctl')})
            json.dumps(diagnostic, allow_nan=False)
        self.assertEqual(self.lgbm_diagnostics['booster_parameters'], self.lightgbm.booster_.params)
        self.assertEqual(self.lgbm_diagnostics['booster_parameters']['num_threads'], 4)

    def test_estimator_description_roundtrip_without_fit_prediction_or_loading(self):
        import joblib
        for family, estimator, diagnostic in (("svm", self.svm, self.svm_diagnostics),
                                               ("lightgbm", self.lightgbm, self.lgbm_diagnostics)):
            with self.subTest(family=family), \
                    patch.object(estimator, "fit", side_effect=AssertionError("no fit")), \
                    patch.object(estimator, "predict", side_effect=AssertionError("no predict")), \
                    patch.object(joblib, "load", side_effect=AssertionError("no deserialize")):
                description = json.loads(json.dumps(models.describe_estimator(family, estimator), allow_nan=False))
                self.assertIsNone(models.validate_estimator_description(
                    description, family, training_rows=len(self.y), diagnostics=diagnostic))
                self.assertEqual(description["classes"], [0, 1])
                self.assertEqual(description["n_features_in"], 6)
                self.assertEqual(diagnostic["training_class_counts"], {"0": 120, "1": 40})

    def test_description_rejects_wrong_family_unfitted_or_untrusted_structure(self):
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.svm import SVC
        invalid = [("svm", self.lightgbm), ("lightgbm", self.svm),
                   ("svm", models.build_model("svm", self.y)),
                   ("svm", Pipeline([("scaler", StandardScaler()), ("wrong", SVC())])),
                   ("svm", SimpleNamespace(classes_=np.array([0, 1]), n_features_in_=6))]
        extra_pipeline_options = deepcopy(self.svm)
        extra_pipeline_options.verbose = True
        invalid.append(("svm", extra_pipeline_options))
        for family, estimator in invalid:
            with self.subTest(family=family, estimator=type(estimator).__name__), self.assertRaises(ValueError):
                models.describe_estimator(family, estimator)

    def test_svm_description_rejects_corrupt_structure_and_learned_state(self):
        original = models.describe_estimator("svm", self.svm)
        cases = [("classes", [1, 0]), ("n_features_in", True), ("family", "lightgbm"),
                 ("estimator_type", "fabricated.Pipeline"), ("schema_version", True),
                 ("parameters.classifier.C", 100), ("learned.fit_status", 1),
                 ("learned.n_iter", [20001]), ("learned.n_support", [0, 1]),
                 ("learned.class_weight", [1.0, 1.0]),
                 ("learned.scaler_training_rows", 159),
                 ("learned.scaler_mean", [0.0] * 5),
                 ("learned.scaler_variance", [-1.0] * 6),
                 ("learned.scaler_scale", [0.0] * 6),
                 ("learned.support_vectors.finite", False),
                 ("learned.dual_coef.shape", [2, 2]),
                 ("learned.support.max", 160)]
        for path, value in cases:
            description = deepcopy(original)
            target = description
            keys = path.split(".")
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                models.validate_estimator_description(description, "svm", training_rows=160,
                                                       diagnostics=self.svm_diagnostics)

    def test_description_rejects_invalid_diagnostics_and_train_balance(self):
        for family, estimator, original in (("svm", self.svm, self.svm_diagnostics),
                                             ("lightgbm", self.lightgbm, self.lgbm_diagnostics)):
            description = models.describe_estimator(family, estimator)
            cases = [("promotable", False), ("technical", "false"), ("family", "other"),
                     ("training_rows", 159), ("training_class_counts", {"0": 80, "1": 80}),
                     ("training_class_counts", {"0": 160, "1": 0}),
                     ("training_class_counts", {"0": True, "1": 159}),
                     ("warnings", [{"category": "ConvergenceWarning", "message": "failed"}]),
                     ("warnings", "not JSON diagnostics"), ("feature_order", ["invented"]),
                     ("library_versions", {}), ("stdout", None)]
            for key, value in cases:
                diagnostic = deepcopy(original)
                diagnostic[key] = value
                with self.subTest(family=family, key=key, value=value), self.assertRaises(ValueError):
                    models.validate_estimator_description(description, family, training_rows=160,
                                                           diagnostics=diagnostic)
            with self.assertRaises(ValueError):
                models.validate_estimator_description(description, family, training_rows=160,
                                                       diagnostics={})

    def test_lightgbm_description_requires_cpu_selection_and_finite_metrics(self):
        original = models.describe_estimator("lightgbm", self.lightgbm)
        cases = [("parameters.classifier.device_type", "cuda"),
                 ("parameters.classifier.scale_pos_weight", 1.0),
                 ("learned.booster_num_features", 5), ("learned.booster_num_trees", 0),
                 ("learned.best_iteration", 0), ("learned.n_estimators", 501),
                 ("learned.evals_result", {"validation": {"macro_f1": [float("nan")]}}),
                 ("learned.evals_result", {"validation": {"macro_f1": [1e9]}}),
                 ("learned.booster_parameters.num_threads", 5)]
        for path, value in cases:
            description = deepcopy(original)
            target = description
            keys = path.split(".")
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                models.validate_estimator_description(description, "lightgbm", training_rows=160,
                                                       diagnostics=self.lgbm_diagnostics)
        description = deepcopy(original)
        diagnostic = deepcopy(self.lgbm_diagnostics)
        description["learned"]["booster_parameters"]["device"] = "cuda"
        diagnostic["booster_parameters"]["device"] = "cuda"
        with self.assertRaises(ValueError):
            models.validate_estimator_description(description, "lightgbm", training_rows=160,
                                                   diagnostics=diagnostic)

    def test_technical_lightgbm_description_retains_no_selection_contract(self):
        fitted, diagnostic = models.fit_model("lightgbm", self.X, self.y, technical=True)
        description = models.describe_estimator("lightgbm", fitted)
        models.validate_estimator_description(description, "lightgbm", training_rows=160,
                                              diagnostics=diagnostic)
        diagnostic = deepcopy(diagnostic)
        diagnostic["selection"] = "first_max_validation_macro_f1"
        with self.assertRaises(ValueError):
            models.validate_estimator_description(description, "lightgbm", training_rows=160,
                                                   diagnostics=diagnostic)

    def test_real_lightgbm_plateau_stops_at_30_and_first_tie(self):
        # Sin señal ECG: características constantes fabricadas => métrica constante.
        X = np.zeros((60, 6), dtype=np.float64)
        y = np.array([0] * 30 + [1] * 30)
        fitted, diagnostics = models.fit_model("lightgbm", X, y, X.copy(), y.copy())
        history = diagnostics["evals_result"]["validation"]["macro_f1"]
        self.assertEqual(len(history), 31)
        self.assertEqual(fitted.best_iteration_, 1)
        self.assertEqual(len(set(history)), 1)
        self.assertIn("[Warning]", diagnostics["stdout"])

    def test_macro_f1_callback_matches_operational_evaluator_and_half_tie(self):
        actual = np.array([0, 0, 1, 1, 1, 0])
        scores = np.array([0.5, 0.7, 0.5, 0.9, 0.3, 0.1])
        labels = (scores > 0.5).astype(int)
        ids = [f"fabricated-{i}" for i in range(6)]
        identity = {"population_ids_sha256": digest_json(ids), "fixture": True}
        report = evaluate_windows(authorized_ids=ids, window_ids=ids, predicted_ids=ids,
                                  y_true=actual, y_pred=labels, group_ids=["a", "a", "a", "b", "b", "b"],
                                  identity=identity, expected_identity=identity)
        name, metric, higher = models.macro_f1(actual.astype(np.float32), scores)
        self.assertEqual((name, higher), ("macro_f1", True))
        self.assertEqual(metric, report["macro_f1"])
        self.assertEqual(report["confusion_matrix"], [[2, 1, 0], [2, 1, 0]])

    def test_callback_rejects_logloss_extra_datasets_and_invalid_metric(self):
        guard = models.MacroF1Only()
        guard(SimpleNamespace(evaluation_result_list=[("validation", "macro_f1", 0.4, True)]))
        invalid = [[], [("validation", "binary_logloss", 0.4, False)],
                   [("training", "macro_f1", 0.4, True)],
                   [("validation", "macro_f1", float("nan"), True)],
                   [("validation", "macro_f1", 0.4, False)],
                   [("validation", "macro_f1", 0.4, True), ("validation", "binary_logloss", 0.4, False)]]
        for entries in invalid:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                guard(SimpleNamespace(evaluation_result_list=entries))

    def test_scores_use_predict_classes_and_explicit_uncalibrated_semantics(self):
        for family, estimator, kind in (("svm", self.svm, "decision_function"),
                                        ("lightgbm", self.lightgbm, "probability")):
            with self.subTest(family=family), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                labels, scores, metadata = models.predict_scores(family, estimator, self.validation)
                np.testing.assert_array_equal(labels, estimator.predict(self.validation))
                np.testing.assert_array_equal(estimator.classes_, [0, 1])
                self.assertEqual(metadata["kind"], kind)
                self.assertFalse(metadata["calibrated"])
                if family == "svm":
                    np.testing.assert_array_equal(labels[scores != 0], (scores[scores != 0] > 0).astype(int))
                else:
                    self.assertTrue(np.all((scores >= 0) & (scores <= 1)))

    def test_fake_half_probability_agrees_with_predict_tie_N(self):
        estimator = SimpleNamespace(classes_=np.array([0, 1]),
                                    predict=lambda X: np.zeros(len(X), dtype=int),
                                    predict_proba=lambda X: np.full((len(X), 2), 0.5))
        labels, scores, _ = models.predict_scores("lightgbm", estimator, self.validation)
        self.assertGreater(len(self.validation), 0)
        np.testing.assert_array_equal(labels, np.zeros(len(self.validation), dtype=int))
        np.testing.assert_array_equal(scores, np.full(len(self.validation), 0.5))

    def test_untrusted_classes_nan_and_class_score_divergence_rejected(self):
        cases = [([1, 0], [[0.8, 0.2]], [0]), ([0, 1], [[np.nan, np.nan]], [0]),
                 ([0, 1], [[0.9, 0.1]], [1]), ([0, 1], [[-0.1, 1.1]], [1])]
        for classes, probabilities, labels in cases:
            estimator = SimpleNamespace(classes_=np.array(classes), predict=lambda X: np.array(labels),
                                        predict_proba=lambda X: np.array(probabilities))
            with self.subTest(classes=classes, scores=probabilities), self.assertRaises(ValueError):
                models.predict_scores("lightgbm", estimator, self.validation[:1])

    def test_invalid_inputs_rejected_before_factory(self):
        variants = [self.X.astype(np.float32), self.X[:, :5], self.X.tolist(),
                    self.X.astype(object), np.full_like(self.X, np.nan), np.ma.array(self.X)]
        with patch.object(models, "build_model", side_effect=AssertionError("factory must not run")):
            for matrix in variants:
                with self.subTest(type=type(matrix)), self.assertRaises(ValueError):
                    models.fit_model("svm", matrix, self.y)
            for labels in (np.zeros(160, dtype=int), self.y.astype(bool), self.y[:-1], self.y.astype(float)):
                with self.subTest(labels=labels.dtype), self.assertRaises(ValueError):
                    models.fit_model("svm", self.X, labels)

    def test_feature_names_must_be_exact_and_ordered(self):
        for names in (tuple(reversed(models.FEATURE_ORDER)), ("label",) + models.FEATURE_ORDER[1:],
                      models.FEATURE_ORDER + ("record_id",), ("age",) + models.FEATURE_ORDER[1:]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                models.validate_matrix(self.X, names)

    def test_technical_cannot_receive_validation_and_scientific_lgbm_requires_it(self):
        with patch.object(models, "build_model", side_effect=AssertionError("factory must not run")):
            for family in ("svm", "lightgbm"):
                with self.assertRaises(ValueError):
                    models.fit_model(family, self.X, self.y, self.validation, self.labels, technical=True)
            with self.assertRaises(ValueError):
                models.fit_model("lightgbm", self.X, self.y)
            with self.assertRaises(ValueError):
                models.fit_model("svm", self.X, self.y, technical="yes")

    def test_technical_lightgbm_no_eval_no_selection(self):
        fitted, diagnostic = models.fit_model("lightgbm", self.X, self.y, technical=True)
        self.assertEqual(fitted.evals_result_, {})
        self.assertEqual(diagnostic["selection"], "NOT_APPLICABLE_TECHNICAL")
        self.assertEqual(fitted.get_params()["n_estimators"], 500)
        self.assertTrue(diagnostic["technical"])

    def test_serialized_trusted_fixtures_preserve_predictions_and_scores(self):
        import joblib
        with tempfile.TemporaryDirectory(prefix="issue127_models_") as temporary:
            for family, estimator in (("svm", self.svm), ("lightgbm", self.lightgbm)):
                path = Path(temporary) / f"fabricated-{family}.joblib"
                joblib.dump(estimator, path)
                reloaded = joblib.load(path)  # Solo este fixture creado dentro del test.
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    before = models.predict_scores(family, estimator, self.validation)
                    after = models.predict_scores(family, reloaded, self.validation)
                np.testing.assert_array_equal(before[0], after[0])
                np.testing.assert_array_equal(before[1], after[1])
                self.assertEqual(before[2], after[2])

    def test_unknown_family_denied_before_model_prediction(self):
        estimator = SimpleNamespace(predict=lambda X: self.fail("unknown family executed"))
        with self.assertRaises(ValueError):
            models.predict_scores("other", estimator, self.validation)
        with self.assertRaises(ValueError):
            models.effective_parameters("other", self.y)


if __name__ == "__main__":
    unittest.main()
