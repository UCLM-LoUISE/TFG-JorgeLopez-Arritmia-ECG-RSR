"""Reproducible segmented-heartbeat development primitives; no final-test loader."""

from datetime import datetime, timezone
import hashlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (AdaBoostClassifier, BaggingClassifier,
                              GradientBoostingClassifier, RandomForestClassifier)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix,
                             f1_score, precision_recall_fscore_support)
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from sklearn.utils.metaestimators import available_if
from sklearn.utils.validation import check_is_fitted

ROOT = Path(__file__).resolve().parents[2]
LABELS = np.arange(5)
CLASS_NAMES = ["N", "S", "V", "F", "Q"]
_PATHS = {
    "manifest": "ml/data/manifests/mitbih_kaggle.json",
    "development": "ml/data/raw/mitbih_train.csv",
    "split": "ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz",
    "metadata": "ml/data/splits/mitbih_kaggle/ecg_v2_split_metadata.json",
}
MANIFEST_PATH, SPLIT_PATH, METADATA_PATH = (ROOT / _PATHS[k] for k in ("manifest", "split", "metadata"))
FINAL_CONFIG_PATH = ROOT / "ml/configs/classic_heartbeat_final_v2.json"
_INDEX_NAMES = ("train_indices", "validation_indices", "excluded_indices")


def _require(condition, message):
    if not bool(condition):
        raise ValueError(message)


def sha256_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    def invalid_constant(value):
        raise ValueError(f"Non-finite JSON constant: {value}")
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=invalid_constant)


def write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")


def _matrix(X):
    values = np.asarray(X, dtype=np.float64)
    _require(values.ndim == 2 and values.shape[1] == 187, "Expected 187 signal features.")
    _require(np.isfinite(values).all(), "Signal contains non-finite values.")
    return values


def trailing_zero_summary(X, atol=None):
    """Notebook 05 definition: contiguous terminal suffix, not internal zeros."""
    values = _matrix(X)
    if atol is not None:
        _require(np.isfinite(atol) and atol >= 0, "Invalid near-zero tolerance.")
    informative = values != 0.0 if atol is None else np.abs(values) > atol
    useful = np.where(informative.any(axis=1),
                      187 - np.argmax(informative[:, ::-1], axis=1), 0).astype(np.int16)
    return (187 - useful).astype(np.int16), useful


def exact_groups(X):
    """Notebook 06 groups: float64 equality; minimum original row is group ID."""
    values = _matrix(X)
    canonical = values.copy() if np.any(np.signbit(values) & (values == 0)) else values
    if canonical is not values:
        canonical[canonical == 0] = 0.0
    hashes = pd.util.hash_pandas_object(pd.DataFrame(canonical), index=False).to_numpy(np.uint64)
    unique, counts = np.unique(hashes, return_counts=True)
    groups = np.arange(len(values), dtype=np.int64)
    for bucket in unique[counts > 1]:
        pending = np.flatnonzero(hashes == bucket).tolist()
        while pending:
            anchor, *rest = pending
            equal = [position for position in rest if np.array_equal(values[anchor], values[position])]
            groups[[anchor, *equal]] = anchor
            equal_set = set(equal)
            pending = [position for position in rest if position not in equal_set]
    return groups


def validate_split(root=ROOT):
    root = Path(root)
    metadata = read_json(root / _PATHS["metadata"])
    path = root / _PATHS["split"]
    _require(path.stat().st_size == metadata["indices_file_size_bytes"], "Split size mismatch.")
    _require(sha256_file(path) == metadata["indices_file_sha256"], "Split hash mismatch.")
    _require(metadata["random_state"] == 42 and metadata["selected_fold"] == 2,
             "Official split configuration differs from notebook 06.")
    with np.load(path, allow_pickle=False) as stored:
        _require(tuple(stored.files) == _INDEX_NAMES, "Unexpected NPZ keys.")
        indices = {name: stored[name].copy() for name in _INDEX_NAMES}
    for name, expected in zip(_INDEX_NAMES, (70043, 17511, 0)):
        vector = indices[name]
        _require(vector.ndim == 1 and vector.dtype == np.dtype(np.int64), "Invalid index vector.")
        _require(vector.size == expected and np.all(np.diff(vector) > 0), "Index count/order mismatch.")
        _require(hashlib.sha256(vector.tobytes(order="C")).hexdigest()
                 == metadata["index_array_sha256"][name], f"Index digest mismatch: {name}.")
    _require(np.array_equal(np.sort(np.concatenate(list(indices.values()))), np.arange(87554)),
             "Split overlaps, exclusions or coverage differ from the official partition.")
    return metadata, indices


def _identity(root, metadata):
    return {**{key: {"path": relative, "sha256": sha256_file(Path(root) / relative),
                     "size_bytes": (Path(root) / relative).stat().st_size}
               for key, relative in _PATHS.items()},
            "index_array_sha256": metadata["index_array_sha256"]}


def _verify_identity(identity, root=None):
    root = Path(ROOT if root is None else root).resolve()
    for key, relative in _PATHS.items():
        record = identity[key]
        _require(record["path"] == relative, f"Unexpected canonical identity path: {key}.")
        _require((root / relative).resolve() == root / relative, "Canonical files cannot be symlinks.")
    for key, relative in _PATHS.items():
        record, path = identity[key], root / relative
        _require(path.stat().st_size == record["size_bytes"] and sha256_file(path) == record["sha256"],
                 f"Frozen identity mismatch: {key}.")
    metadata, _ = validate_split(root)
    _require(identity["index_array_sha256"] == metadata["index_array_sha256"], "Frozen indices differ.")
    manifest = read_json(root / _PATHS["manifest"])
    _require(identity["manifest"]["sha256"] == metadata["dataset_manifest_sha256"], "Manifest linkage differs.")
    _require(identity["development"]["sha256"] == metadata["source_file_sha256"]
             == manifest["files"]["development"]["sha256"], "Development linkage differs.")


def load_development(root=ROOT):
    """Validate and load only canonical development data and persisted membership."""
    root = Path(root)
    metadata, indices = validate_split(root)
    manifest = read_json(root / _PATHS["manifest"])
    schema, source = manifest["schema"], manifest["files"]["development"]
    _require(source["path"] == _PATHS["development"] and source["role"] == "development",
             "Manifest does not identify the canonical development source.")
    _require(schema["n_features"] == 187 and schema["columns"] == 188
             and schema["label_column_index"] == 187 and schema["has_header"] is False
             and schema["allowed_labels"] == LABELS.tolist(), "Dataset schema mismatch.")
    _require(manifest["class_mapping"] == dict(zip(map(str, LABELS), CLASS_NAMES)), "Class mapping mismatch.")
    identity = _identity(root, metadata)
    _verify_identity(identity, root)
    _require(identity["development"]["size_bytes"] == source["size_bytes"]
             == metadata["source_file_size_bytes"], "Development size mismatch.")
    raw = pd.read_csv(root / _PATHS["development"], header=None, dtype=np.float64).to_numpy()
    _require(raw.shape == (87554, 188) and np.isfinite(raw).all(), "Invalid development shape/finiteness.")
    X, labels = raw[:, :187].copy(), raw[:, 187]
    _require(np.all(labels == np.floor(labels)) and np.isin(labels, LABELS).all(), "Invalid labels.")
    _require(X.min() >= 0 and X.max() <= 1 and np.all(np.ptp(X, axis=1) > 0), "Invalid signal range/rows.")
    _require(hashlib.sha256(X.tobytes(order="C")).hexdigest() == metadata["features_matrix_sha256"],
             "Float64 feature matrix differs from notebook 06.")
    y, groups = labels.astype(np.int8), exact_groups(X)
    _require(np.unique(groups).size == metadata["n_exact_groups"] == 87554, "Exact groups changed.")
    _require(np.intersect1d(groups[indices["train_indices"]], groups[indices["validation_indices"]]).size == 0,
             "An exact signal group crosses the official split.")
    for partition, key in (("train", "train_indices"), ("validation", "validation_indices")):
        observed = np.bincount(y[indices[key]], minlength=5)
        expected = [metadata[f"class_distribution_{partition}"][str(label)]["count"] for label in LABELS]
        _require(np.array_equal(observed, expected), f"Class counts differ for {partition}.")
    return dict(X=X, y=y, groups=groups, indices=indices, manifest=manifest,
                metadata=metadata, identity=identity)


class HeartbeatRepresentation(TransformerMixin, BaseEstimator):
    def __init__(self, mode="original"):
        self.mode = mode

    def fit(self, X, y=None):
        _matrix(X)
        _require(self.mode in ("original", "resample", "padding_only"), "Unknown representation.")
        self.n_features_in_ = 187
        return self

    def transform(self, X):
        check_is_fitted(self)
        values = _matrix(X)
        if self.mode == "original":
            return values.astype(np.float32)
        padding, useful = trailing_zero_summary(values)
        if self.mode == "padding_only":
            return np.column_stack((useful, padding, padding > 0)).astype(np.float32)
        result = np.zeros(values.shape, dtype=np.float32)
        for row, length in enumerate(useful):
            if length:
                result[row] = np.interp(np.linspace(0, length - 1, 187),
                                        np.arange(length), values[row, :length])
        return result


class FoldWeightedClassifier(ClassifierMixin, BaseEstimator):
    """Weights are computed by each fit, hence within every CV training fold."""
    def __init__(self, estimator, balance="none"):
        self.estimator = estimator
        self.balance = balance

    def fit(self, X, y, sample_weight=None):
        _require(self.balance in ("none", "balanced", "balanced_subsample"), "Unknown balance strategy.")
        self.estimator_ = clone(self.estimator)
        parameters = self.estimator_.get_params(deep=False)
        fit_parameters = {}
        if self.balance != "none":
            if isinstance(self.estimator_, KNeighborsClassifier):
                raise ValueError("KNN does not support class/sample weighting.")
            if self.balance == "balanced_subsample":
                _require(isinstance(self.estimator_, RandomForestClassifier), "balanced_subsample requires Random Forest.")
            if "class_weight" in parameters:
                self.estimator_.set_params(class_weight=self.balance)
            else:
                weights = compute_sample_weight("balanced", y)
                sample_weight = weights if sample_weight is None else weights * sample_weight
        elif "class_weight" in parameters:
            self.estimator_.set_params(class_weight=None)
        if sample_weight is not None:
            _require("sample_weight" in inspect.signature(self.estimator_.fit).parameters,
                     "Estimator does not accept sample_weight.")
            fit_parameters["sample_weight"] = sample_weight
        self.estimator_.fit(X, y, **fit_parameters)
        self.classes_ = self.estimator_.classes_
        self.n_features_in_ = np.asarray(X).shape[1]
        return self

    def predict(self, X):
        check_is_fitted(self, "estimator_")
        return self.estimator_.predict(X)

    @available_if(lambda self: hasattr(getattr(self, "estimator_", self.estimator), "predict_proba"))
    def predict_proba(self, X):
        check_is_fitted(self, "estimator_")
        return self.estimator_.predict_proba(X)


def baseline_specs():
    historical = {
        "dummy": ({"strategy": "most_frequent"}, "none"),
        "logistic": ({"max_iter": 1000}, "balanced"),
        "gaussian_nb": ({}, "none"),
        "decision_tree": ({}, "balanced"),
        "knn": ({"n_neighbors": 5, "weights": "distance", "metric": "minkowski"}, "none"),
        "random_forest": ({"n_estimators": 100, "max_features": "sqrt"}, "balanced_subsample"),
        "linear_svm": ({"max_iter": 5000}, "balanced"),
        "bagging": ({"n_estimators": 50}, "none"),
        "adaboost": ({"n_estimators": 50, "learning_rate": 1.0}, "none"),
        "gradient_boosting": ({"n_estimators": 100, "learning_rate": 0.1, "max_depth": 3}, "none"),
        "xgboost": ({"n_estimators": 100, "learning_rate": 0.1, "max_depth": 4,
                     "subsample": 0.8, "colsample_bytree": 0.8, "objective": "multi:softprob",
                     "num_class": 5, "eval_metric": "mlogloss", "tree_method": "hist", "verbosity": 0}, "none"),
        "lightgbm": ({"n_estimators": 200, "learning_rate": 0.05, "num_leaves": 31,
                      "objective": "multiclass", "verbose": -1}, "balanced"),
    }
    return {family: dict(family=family, params=params, representation="original",
                         scaling="none", balance=balance, random_state=42)
            for family, (params, balance) in historical.items()}


def build_pipeline(spec, n_jobs=4):
    constructors = dict(dummy=DummyClassifier, logistic=LogisticRegression,
                        gaussian_nb=GaussianNB, decision_tree=DecisionTreeClassifier,
                        knn=KNeighborsClassifier, random_forest=RandomForestClassifier,
                        linear_svm=LinearSVC, bagging=BaggingClassifier,
                        adaboost=AdaBoostClassifier, gradient_boosting=GradientBoostingClassifier)
    family = spec["family"]
    if family == "xgboost":
        from xgboost import XGBClassifier
        constructors[family] = XGBClassifier
    if family == "lightgbm":
        from lightgbm import LGBMClassifier
        constructors[family] = LGBMClassifier
    _require(family in constructors, "Unknown classifier family.")
    estimator = constructors[family]()
    parameters = dict(spec.get("params", {}))
    supported = estimator.get_params(deep=False)
    _require("class_weight" not in parameters, "Use the explicit balance strategy.")
    if "random_state" in supported:
        parameters["random_state"] = spec.get("random_state", 42)
    if "n_jobs" in supported and family != "logistic":
        parameters["n_jobs"] = n_jobs
    estimator.set_params(**parameters)
    scaling = spec.get("scaling", "none")
    _require(scaling in ("none", "standard"), "Unknown scaling.")
    return Pipeline([
        ("representation", HeartbeatRepresentation(spec.get("representation", "original"))),
        ("scale", StandardScaler() if scaling == "standard" else "passthrough"),
        ("classifier", FoldWeightedClassifier(estimator, spec.get("balance", "none"))),
    ])


def metrics(y, pred):
    _require(np.isin(y, LABELS).all() and np.isin(pred, LABELS).all(), "Unexpected evaluation labels.")
    precision, recall, f1, support = precision_recall_fscore_support(
        y, pred, labels=LABELS, zero_division=0)
    return {"f1_macro": float(f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)),
            "balanced_accuracy": float(np.mean(recall[support > 0])),
            "accuracy": float(accuracy_score(y, pred)),
            "f1_weighted": float(f1_score(y, pred, labels=LABELS, average="weighted", zero_division=0)),
            "per_class": {name: dict(precision=float(precision[i]), recall=float(recall[i]),
                                     f1=float(f1[i]), support=int(support[i])) for i, name in enumerate(CLASS_NAMES)},
            "confusion_matrix": confusion_matrix(y, pred, labels=LABELS).tolist(),
            "confusion_matrix_normalized": confusion_matrix(y, pred, labels=LABELS, normalize="true").tolist()}


def environment_versions():
    return {"python": platform.python_version(), **{name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scipy", "scikit-learn", "xgboost", "lightgbm", "joblib")}}


def _decision_digest(config):
    payload = {key: value for key, value in config.items() if key != "decision_sha256"}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def _validate_decision(config, root=None):
    _require({"model_spec", "identity", "selection", "versions", "decision_id"} <= config.keys(),
             "Final decision is incomplete.")
    _require(config.get("status") == "frozen" and config.get("test_used_for_selection") is False,
             "Final configuration must be frozen without test-based selection.")
    _require(config.get("decision_sha256") == _decision_digest(config), "Frozen configuration checksum mismatch.")
    _require(isinstance(config["decision_id"], str) and bool(config["decision_id"]), "Missing decision ID.")
    spec = config["model_spec"]
    _require({"family", "params", "representation", "scaling", "balance", "random_state"} <= spec.keys(),
             "Model specification must be explicit.")
    _require(spec["random_state"] == config.get("final_random_state") == 42,
             "The final seed must be the predefined seed 42.")
    _require(spec["representation"] == "original", "The preregistered benchmark retains the original representation.")
    _require(spec["balance"] in ("none", "balanced", "balanced_subsample"), "Invalid balance policy.")
    _require(config.get("classes") == dict(zip(map(str, LABELS), CLASS_NAMES)), "Missing or reordered class mapping.")
    selection = config["selection"]
    _require(isinstance(selection.get("criterion"), list) and selection["criterion"]
             and "f1_macro" in selection["criterion"][0], "Macro-F1 must be the primary criterion.")
    _require(selection.get("stability_seeds") == [42, 123, 2026, 31415, 27182], "Unexpected stability seeds.")
    for metric in ("validation_f1_macro_mean", "validation_balanced_accuracy_mean"):
        _require(isinstance(selection.get(metric), (int, float)) and 0 <= selection[metric] <= 1,
                 "Missing or invalid validation metric.")
    measured = selection.get("seed_42_metrics", {})
    _require(set(measured.get("per_class", {})) == set(CLASS_NAMES), "Missing per-class validation metrics.")
    for values in measured["per_class"].values():
        _require(all(isinstance(values.get(k), (int, float)) and 0 <= values[k] <= 1
                     for k in ("precision", "recall", "f1")), "Invalid per-class metric.")
        _require(isinstance(values.get("support"), int) and values["support"] > 0, "Invalid class support.")
    _require(len(selection.get("development_summary_sha256", "")) == 64, "Missing selection evidence digest.")
    for name, current in environment_versions().items():
        _require(config["versions"].get(name) == current, f"Environment differs from frozen decision: {name}.")
    _verify_identity(config["identity"], root)
    build_pipeline(spec)


def freeze_config(config, path=FINAL_CONFIG_PATH, root=None):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Decision already frozen: {path}")
    _require(config.get("test_used_for_selection", False) is False, "Test-based selection cannot be frozen.")
    frozen = {**config, "status": "frozen", "test_used_for_selection": False,
              "frozen_at_utc": datetime.now(timezone.utc).isoformat()}
    frozen["decision_sha256"] = _decision_digest(frozen)
    _validate_decision(frozen, root)
    text = json.dumps(frozen, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return frozen


def load_frozen_config(path=FINAL_CONFIG_PATH, root=None):
    config = read_json(path)
    _validate_decision(config, root)
    return config
