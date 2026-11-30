"""Adaptadores CPU #127; no E/S, datos implícitos, reservas o autorización.

El runner debe validar procedencia, IDs, presupuesto y permisos antes de llamar.
Las constantes son propuestas de Fase A; ninguna importación entrena un modelo.
"""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from importlib.metadata import version
import io
import json
import warnings

import numpy as np

from g2_features import FEATURE_ORDER
from operational_evaluation import metrics_from_confusion


SCALER_PARAMETERS = {"copy": True, "with_mean": True, "with_std": True}
SVM_PARAMETERS = {
    "C": 1.0, "kernel": "rbf", "degree": 3, "gamma": "scale", "coef0": 0.0,
    "shrinking": True, "probability": False, "tol": 0.001, "cache_size": 200,
    "class_weight": "balanced", "verbose": False, "max_iter": 20000,
    "decision_function_shape": "ovr", "break_ties": False, "random_state": 42,
}
LIGHTGBM_PARAMETERS = {
    "boosting_type": "gbdt", "num_leaves": 15, "max_depth": -1,
    "learning_rate": 0.05, "n_estimators": 500, "subsample_for_bin": 200000,
    "objective": "binary", "class_weight": None, "min_split_gain": 0.0,
    "min_child_weight": 0.001, "min_child_samples": 20, "subsample": 1.0,
    "subsample_freq": 0, "colsample_bytree": 1.0, "reg_alpha": 0.0,
    "reg_lambda": 0.0, "random_state": 42, "n_jobs": 4,
    "importance_type": "split", "device_type": "cpu", "metric": "None",
    "is_unbalance": False,
}
LIBRARIES = ("scikit-learn", "lightgbm", "numpy", "threadpoolctl")


class ModelFitFailure(RuntimeError):
    """Fallo conservable por el runner, incluidos avisos y salida del backend."""
    def __init__(self, message, diagnostics, estimator=None):
        super().__init__(message)
        self.diagnostics = diagnostics
        self.estimator = estimator


def validate_matrix(X, feature_names=FEATURE_ORDER):
    """Exige exactamente G2 float64; la identidad de filas se valida aguas arriba."""
    if (not isinstance(X, np.ndarray) or isinstance(X, np.ma.MaskedArray)
            or X.dtype != np.dtype("float64") or X.ndim != 2
            or X.shape[0] < 1 or X.shape[1] != len(FEATURE_ORDER)
            or tuple(feature_names) != FEATURE_ORDER or not np.isfinite(X).all()):
        raise ValueError("G2 requiere (N,6), float64 finito y orden de columnas congelado.")
    return X


def _labels(y, *, size=None, callback=False):
    values = np.asarray(y)
    numeric = values.dtype.kind in ("i", "u") or (callback and values.dtype.kind == "f")
    if (not numeric or values.ndim != 1 or len(values) == 0
            or (size is not None and len(values) != size)
            or not np.isfinite(values).all() or not np.isin(values, [0, 1]).all()
            or set(values.tolist()) != {0, 1}):
        raise ValueError("Train/validation requieren ambas clases 0=N y 1=AFIB, sin NA.")
    return values.astype(np.int64, copy=False)


def effective_parameters(family, y_train):
    """Parámetros de la API instalada; balance derivado exclusivamente de train."""
    labels = _labels(y_train)
    if family == "svm":
        return {"scaler": deepcopy(SCALER_PARAMETERS), "classifier": deepcopy(SVM_PARAMETERS)}
    if family == "lightgbm":
        params = deepcopy(LIGHTGBM_PARAMETERS)
        params["scale_pos_weight"] = float(np.count_nonzero(labels == 0) / np.count_nonzero(labels == 1))
        return {"classifier": params}
    raise ValueError("Familia no autorizada: solo svm/lightgbm.")


def build_model(family, y_train):
    params = effective_parameters(family, y_train)
    if family == "svm":
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.svm import SVC
        return Pipeline([("scaler", StandardScaler(**params["scaler"])),
                         ("svc", SVC(**params["classifier"]))])
    from lightgbm import LGBMClassifier
    return LGBMClassifier(**params["classifier"])


def macro_f1(y_true, positive_scores):
    """Métrica NO ponderada #120; p==0.5 produce N igual que LGBM.predict."""
    actual = _labels(y_true, callback=True)
    scores = np.asarray(positive_scores)
    if (scores.shape != actual.shape or scores.dtype.kind not in ("f", "i", "u")
            or not np.isfinite(scores).all() or np.any(scores < 0) or np.any(scores > 1)):
        raise ValueError("Score binario no calibrado inválido.")
    predicted = (scores > 0.5).astype(np.int64)
    matrix = [[0, 0, 0], [0, 0, 0]]
    for label, prediction in zip(actual, predicted):
        matrix[int(label)][int(prediction)] += 1
    return "macro_f1", metrics_from_confusion(matrix)["macro_f1"], True


class MacroF1Only:
    """Falla antes del early stopping si aparece otra métrica o población."""
    order = 25
    before_iteration = False

    def __call__(self, env):
        entries = env.evaluation_result_list
        if (not entries or len(entries) != 1 or len(entries[0]) != 4
                or entries[0][0:2] != ("validation", "macro_f1")
                or entries[0][3] is not True or not np.isfinite(entries[0][2])):
            raise ValueError("Early stopping requiere únicamente validation/macro_f1 sin ponderar.")


def _classes(estimator):
    if not np.array_equal(estimator.classes_, np.array([0, 1])):
        raise ValueError("classes_ debe ser [0,1], con score positivo orientado a AFIB.")


def _svm_diagnostics(estimator, X_train, y_train, caught):
    scaler, svc = estimator.named_steps["scaler"], estimator.named_steps["svc"]
    if (scaler.n_features_in_ != 6 or svc.n_features_in_ != 6
            or np.ndim(scaler.n_samples_seen_) != 0
            or int(scaler.n_samples_seen_) != len(y_train)):
        raise ValueError("Escalador/clasificador no identifican el train completo G2.")
    for value in (scaler.mean_, scaler.var_, scaler.scale_):
        if value.shape != (6,) or not np.isfinite(value).all():
            raise ValueError("Estadísticas aprendidas del escalador inválidas.")
    if (np.any(scaler.scale_ <= 0)
            or not np.allclose(scaler.mean_, X_train.mean(axis=0), rtol=1e-12, atol=1e-12)
            or not np.allclose(scaler.var_, X_train.var(axis=0), rtol=1e-12, atol=1e-12)):
        raise ValueError("Escalador distinto del ajustado solo con train.")
    expected_weights = np.array([len(y_train) / (2 * np.count_nonzero(y_train == c)) for c in (0, 1)])
    if not np.array_equal(svc.class_weight_, expected_weights):
        raise ValueError("Pesos SVM divergentes del balance de train.")
    converged = (int(svc.fit_status_) == 0
                 and not any(item["category"] == "ConvergenceWarning" for item in caught))
    return {
        "promotable": converged, "fit_status": int(svc.fit_status_),
        "n_iter": svc.n_iter_.tolist(), "n_support": svc.n_support_.tolist(),
        "class_weight": svc.class_weight_.tolist(), "scaler_mean": scaler.mean_.tolist(),
        "scaler_variance": scaler.var_.tolist(), "scaler_scale": scaler.scale_.tolist(),
        "scaler_training_rows": int(scaler.n_samples_seen_),
    }


def _lightgbm_diagnostics(estimator, *, technical):
    history = deepcopy(estimator.evals_result_)
    if technical:
        if history:
            raise ValueError("Smoke técnico no admite selección con validation.")
    elif (set(history) != {"validation"}
          or set(history["validation"]) != {"macro_f1"}
          or not history["validation"]["macro_f1"]):
        raise ValueError("Historial distinto de la única macro-F1 autorizada.")
    else:
        values = history["validation"]["macro_f1"]
        if (not np.isfinite(values).all() or len(values) > 500
                or int(estimator.best_iteration_) != int(np.argmax(values)) + 1):
            raise ValueError("Selección no coincide con primera iteración de macro-F1 máxima.")
    return {"promotable": True, "best_iteration": int(estimator.best_iteration_),
            "n_estimators": int(estimator.n_estimators_), "evals_result": history,
            "booster_parameters": json.loads(json.dumps(estimator.booster_.params, allow_nan=False)),
            "selection": "NOT_APPLICABLE_TECHNICAL" if technical else "first_max_validation_macro_f1"}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _json_copy(value):
    """También rechaza NaN/Infinity y objetos no pertenecientes al contrato JSON."""
    return json.loads(json.dumps(value, allow_nan=False))


def _same_json(actual, expected):
    # La igualdad de Python confunde True con 1: aquí los tipos forman evidencia.
    return (json.dumps(actual, sort_keys=True, allow_nan=False)
            == json.dumps(expected, sort_keys=True, allow_nan=False))


def _integer(value, *, minimum=0, maximum=None):
    return (type(value) is int and value >= minimum
            and (maximum is None or value <= maximum))


def _learned_integer(value):
    _require(isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_)),
             "Atributo aprendido entero inválido.")
    return int(value)


def _array_description(value):
    values = np.asarray(value)
    _require(values.dtype.kind in "fiu", "Atributo aprendido no numérico.")
    return {"shape": list(values.shape), "finite": bool(np.isfinite(values).all()),
            "dtype_kind": values.dtype.kind}


def describe_estimator(family, estimator):
    """Evidencia JSON del modelo confiable en memoria, sin fit/predict ni E/S.

    El worker vincula esta declaración al SHA del binario que acaba de emitir.
    No autentica un pickle ni demuestra que bytes arbitrarios sean un modelo:
    quien pueda sustituir simultáneamente toda la evidencia puede falsificarla.
    """
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    from lightgbm import LGBMClassifier
    try:
        if family == "svm":
            _require(type(estimator) is Pipeline and len(estimator.steps) == 2
                     and [name for name, _ in estimator.steps] == ["scaler", "svc"],
                     "Estructura Pipeline SVM no autorizada.")
            scaler, svc = (item for _, item in estimator.steps)
            _require(type(scaler) is StandardScaler and type(svc) is SVC,
                     "SVM requiere StandardScaler y SVC exactos.")
            _require(_learned_integer(scaler.n_features_in_) == 6
                     and _learned_integer(svc.n_features_in_) == 6
                     and estimator.memory is None and estimator.verbose is False
                     and getattr(estimator, "transform_input", None) is None,
                     "Dimensiones del estimador G2 inválidas.")
            seen = scaler.n_samples_seen_
            # sklearn puede conservar este contador escalar como np.float64.
            _require(np.ndim(seen) == 0 and not isinstance(seen, (bool, np.bool_))
                     and np.isfinite(seen) and seen >= 2 and int(seen) == seen,
                     "Conteo aprendido del escalador inválido.")
            support = _array_description(svc.support_)
            support.update({"min": int(np.min(svc.support_)), "max": int(np.max(svc.support_)),
                            "unique": len(np.unique(svc.support_)) == len(svc.support_)})
            learned = {"pipeline_steps": ["sklearn.preprocessing._data.StandardScaler",
                                           "sklearn.svm._classes.SVC"],
                       "scaler_training_rows": int(seen),
                       "scaler_mean": scaler.mean_.tolist(), "scaler_variance": scaler.var_.tolist(),
                       "scaler_scale": scaler.scale_.tolist(), "fit_status": _learned_integer(svc.fit_status_),
                       "n_iter": svc.n_iter_.tolist(), "n_support": svc.n_support_.tolist(),
                       "class_weight": svc.class_weight_.tolist(), "support": support,
                       "support_vectors": _array_description(svc.support_vectors_),
                       "dual_coef": _array_description(svc.dual_coef_),
                       "intercept": _array_description(svc.intercept_)}
            parameters = {"scaler": scaler.get_params(deep=False), "classifier": svc.get_params(deep=False)}
            estimator_type = "sklearn.pipeline.Pipeline"
        elif family == "lightgbm":
            _require(type(estimator) is LGBMClassifier, "LightGBM requiere LGBMClassifier exacto.")
            learned = {"best_iteration": _learned_integer(estimator.best_iteration_),
                       "n_estimators": _learned_integer(estimator.n_estimators_),
                       "evals_result": deepcopy(estimator.evals_result_),
                       "booster_parameters": deepcopy(estimator.booster_.params),
                       "booster_num_features": _learned_integer(estimator.booster_.num_feature()),
                       "booster_num_trees": _learned_integer(estimator.booster_.num_trees())}
            parameters = {"classifier": estimator.get_params(deep=False)}
            estimator_type = "lightgbm.sklearn.LGBMClassifier"
        else:
            raise ValueError("Familia no autorizada.")
        classes = np.asarray(estimator.classes_)
        _require(classes.dtype.kind in "iu" and np.array_equal(classes, [0, 1])
                 and _learned_integer(estimator.n_features_in_) == len(FEATURE_ORDER),
                 "Clases/dimensiones G2 inválidas.")
        return _json_copy({"schema_version": 1, "family": family, "estimator_type": estimator_type,
                           "classes": classes.tolist(), "n_features_in": 6, "parameters": parameters,
                           "learned": learned, "library_versions": {name: version(name) for name in LIBRARIES}})
    except (AttributeError, TypeError, KeyError, OverflowError) as error:
        raise ValueError("Estimador no ajustado o estructura aprendida inválida.") from error


def _validate_svm_description(learned, diagnostic, rows, counts):
    _require(learned.get("pipeline_steps") == ["sklearn.preprocessing._data.StandardScaler",
                                               "sklearn.svm._classes.SVC"], "Pasos SVM inválidos.")
    for key in ("fit_status", "n_iter", "n_support", "class_weight", "scaler_training_rows",
                "scaler_mean", "scaler_variance", "scaler_scale"):
        _require(key in diagnostic and _same_json(learned.get(key), diagnostic[key]),
                 "Descripción SVM divergente de diagnósticos: " + key)
    _require(_integer(learned["fit_status"], maximum=0)
             and _integer(learned["scaler_training_rows"], minimum=rows, maximum=rows),
             "SVM no convergida o escalador fuera de train.")
    _require(isinstance(learned["n_iter"], list) and len(learned["n_iter"]) == 1
             and _integer(learned["n_iter"][0], minimum=1, maximum=SVM_PARAMETERS["max_iter"]),
             "Iteraciones SVM inválidas.")
    support = learned["n_support"]
    _require(isinstance(support, list) and len(support) == 2
             and all(_integer(value, minimum=1, maximum=counts[str(label)])
                     for label, value in enumerate(support)), "Soportes SVM inválidos.")
    weights = [rows / (2 * counts[str(label)]) for label in (0, 1)]
    _require(_same_json(learned["class_weight"], weights), "Balance SVM no derivado de train.")
    for key in ("scaler_mean", "scaler_variance", "scaler_scale"):
        values = learned[key]
        _require(isinstance(values, list) and len(values) == 6
                 and all(type(value) in (int, float) and np.isfinite(value) for value in values),
                 "Estadísticas del escalador inválidas.")
    _require(all(value >= 0 for value in learned["scaler_variance"])
             and all(value > 0 for value in learned["scaler_scale"]), "Varianza/escala inválida.")
    n_support = sum(support)
    for key, shape in (("support", [n_support]), ("support_vectors", [n_support, 6]),
                       ("dual_coef", [1, n_support]), ("intercept", [1])):
        item = learned.get(key)
        _require(isinstance(item, dict) and item.get("finite") is True
                 and _same_json(item.get("shape"), shape)
                 and item.get("dtype_kind") in ("f", "i", "u"), "Atributo SVM inválido: " + key)
    item = learned["support"]
    _require(item["dtype_kind"] in ("i", "u") and item.get("unique") is True
             and _integer(item.get("min"), maximum=rows - 1)
             and _integer(item.get("max"), minimum=item["min"], maximum=rows - 1),
             "Índices de soporte fuera de train.")


def _validate_lightgbm_description(learned, diagnostic, parameters):
    for key in ("best_iteration", "n_estimators", "evals_result", "booster_parameters"):
        _require(key in diagnostic and _same_json(learned.get(key), diagnostic[key]),
                 "Descripción LightGBM divergente de diagnósticos: " + key)
    _require(_integer(learned["n_estimators"], minimum=1, maximum=500)
             and _integer(learned.get("booster_num_features"), minimum=6, maximum=6)
             and _integer(learned.get("booster_num_trees"), minimum=1, maximum=learned["n_estimators"])
             and learned["booster_num_trees"] == learned["n_estimators"],
             "Estructura Booster inválida.")
    booster = learned["booster_parameters"]
    _require(isinstance(booster, dict), "Parámetros Booster ausentes.")
    aliases = {"n_jobs": "num_threads", "n_estimators": "num_iterations"}
    expected_keys = {aliases.get(key, key) for key in parameters["classifier"]
                     if key not in ("class_weight", "importance_type")}
    _require(set(booster) == expected_keys, "Parámetros Booster extra/ausentes.")
    for key, value in parameters["classifier"].items():
        if key in ("class_weight", "importance_type"):
            continue  # Opciones de la envoltura sklearn, no del Booster.
        name = aliases.get(key, key)
        if key == "metric":
            value = [value]  # La envoltura normaliza metric="None" a ["None"].
        _require(name in booster and _same_json(booster[name], value),
                 "Parámetro Booster no autorizado: " + name)
    history = learned["evals_result"]
    if diagnostic["technical"]:
        _require(history == {} and _integer(learned["best_iteration"], maximum=0)
                 and diagnostic.get("selection") == "NOT_APPLICABLE_TECHNICAL",
                 "Smoke LightGBM contiene selección/validation.")
    else:
        _require(isinstance(history, dict) and set(history) == {"validation"}
                 and isinstance(history["validation"], dict)
                 and set(history["validation"]) == {"macro_f1"}, "Historial LightGBM inválido.")
        values = history["validation"]["macro_f1"]
        _require(isinstance(values, list) and 1 <= len(values) <= 500
                 and all(type(value) in (int, float) and np.isfinite(value) and 0 <= value <= 1
                         for value in values), "Macro-F1 de selección inválida.")
        _require(_integer(learned["best_iteration"], minimum=1, maximum=len(values))
                 and learned["best_iteration"] == int(np.argmax(values)) + 1
                 and learned["n_estimators"] <= learned["best_iteration"]
                 and diagnostic.get("selection") == "first_max_validation_macro_f1",
                 "Selección LightGBM no coincide con primera macro-F1 máxima.")


def validate_estimator_description(description, family, *, training_rows, diagnostics):
    """Valida evidencia JSON sin deserializar ni ejecutar el estimador.

    La autoridad de filas, los hashes y la procedencia del worker son deber del
    llamador. Este contrato acredita consistencia técnica dentro de esa frontera.
    """
    try:
        _require(family in ("svm", "lightgbm") and _integer(training_rows, minimum=2),
                 "Familia/población de entrenamiento inválida.")
        _require(isinstance(description, dict) and isinstance(diagnostics, dict),
                 "Descripción/diagnósticos deben ser objetos JSON.")
        _json_copy(description)
        _json_copy(diagnostics)
        expected_type = ("sklearn.pipeline.Pipeline" if family == "svm"
                         else "lightgbm.sklearn.LGBMClassifier")
        _require(_integer(description.get("schema_version"), minimum=1, maximum=1)
                 and description.get("family") == family and description.get("estimator_type") == expected_type
                 and _same_json(description.get("classes"), [0, 1])
                 and _integer(description.get("n_features_in"), minimum=6, maximum=6),
                 "Identidad/clases/dimensiones del estimador inválidas.")
        _require(diagnostics.get("family") == family and type(diagnostics.get("technical")) is bool
                 and _integer(diagnostics.get("training_rows"), minimum=training_rows, maximum=training_rows)
                 and diagnostics.get("feature_order") == list(FEATURE_ORDER)
                 and diagnostics.get("promotable") is True
                 and _integer(diagnostics.get("threads_target"), minimum=4, maximum=4)
                 and "failure_phase" not in diagnostics and "error_type" not in diagnostics,
                 "Diagnósticos no acreditan ajuste completado y promocionable.")
        for name in ("stdout", "stderr"):
            _require(isinstance(diagnostics.get(name), str), "Salida de backend ausente.")
        caught = diagnostics.get("warnings")
        _require(isinstance(caught, list) and all(isinstance(item, dict)
                 and set(item) == {"category", "message"} and isinstance(item["category"], str)
                 and bool(item["category"]) and isinstance(item["message"], str)
                 and item["category"] != "ConvergenceWarning" for item in caught),
                 "Avisos ausentes/inválidos o no convergencia.")
        versions = description.get("library_versions")
        _require(isinstance(versions, dict) and set(versions) == set(LIBRARIES)
                 and all(isinstance(value, str) and value for value in versions.values())
                 and _same_json(versions, diagnostics.get("library_versions")), "Versiones divergentes/ausentes.")
        counts = diagnostics.get("training_class_counts")
        _require(isinstance(counts, dict) and set(counts) == {"0", "1"}
                 and all(_integer(value, minimum=1) for value in counts.values())
                 and sum(counts.values()) == training_rows, "Conteos de clases train inválidos.")
        parameters = {"classifier": deepcopy(SVM_PARAMETERS if family == "svm" else LIGHTGBM_PARAMETERS)}
        if family == "svm":
            parameters["scaler"] = deepcopy(SCALER_PARAMETERS)
        else:
            parameters["classifier"]["scale_pos_weight"] = float(counts["0"] / counts["1"])
        _require(_same_json(description.get("parameters"), parameters)
                 and _same_json(diagnostics.get("parameters"), parameters),
                 "Parámetros/balance no coinciden con snapshot y train.")
        learned = description.get("learned")
        _require(isinstance(learned, dict), "Estado aprendido ausente.")
        if family == "svm":
            _validate_svm_description(learned, diagnostics, training_rows, counts)
        else:
            _validate_lightgbm_description(learned, diagnostics, parameters)
    except (TypeError, KeyError, AttributeError, OverflowError) as error:
        raise ValueError("Evidencia de estimador mal formada.") from error


def fit_model(family, X_train, y_train, X_validation=None, y_validation=None, *, technical=False):
    """Ajuste CPU de arrays explícitos; solo lo invoca un runner autorizado o fixtures.

    No carga datos, no reserva intentos ni decide la autorización. Los fallos del
    backend se propagan al supervisor; la no convergencia SVM conserva el modelo
    y diagnósticos pero impide promocionarlo.
    """
    if type(technical) is not bool:
        raise ValueError("technical debe ser booleano.")
    validate_matrix(X_train)
    y_train = _labels(y_train, size=len(X_train))
    if technical and (X_validation is not None or y_validation is not None):
        raise ValueError("Smoke técnico no acepta validation.")
    if X_validation is not None or y_validation is not None:
        validate_matrix(X_validation)
        _labels(y_validation, size=len(X_validation))
    if family == "lightgbm" and not technical and X_validation is None:
        raise ValueError("LightGBM científico necesita validation autorizada para early stopping.")
    estimator = build_model(family, y_train)
    kwargs = {}
    if family == "lightgbm" and not technical:
        from lightgbm import early_stopping
        kwargs = {"eval_set": [(X_validation, y_validation)], "eval_names": ["validation"],
                  "eval_metric": macro_f1,
                  "callbacks": [MacroF1Only(), early_stopping(30, first_metric_only=True,
                                                             min_delta=0.0, verbose=False)]}
    from threadpoolctl import threadpool_limits
    output, errors = io.StringIO(), io.StringIO()
    failure = None
    with threadpool_limits(limits=4), warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        with redirect_stdout(output), redirect_stderr(errors):
            try:
                estimator.fit(X_train, y_train, **kwargs)
            except Exception as error:
                failure = error
    caught = [{"category": item.category.__name__, "message": str(item.message)} for item in captured]
    common = {"family": family, "technical": technical, "feature_order": list(FEATURE_ORDER),
              "training_rows": len(y_train), "parameters": effective_parameters(family, y_train),
              "training_class_counts": {str(label): int(np.count_nonzero(y_train == label)) for label in (0, 1)},
              "warnings": caught, "stdout": output.getvalue(), "stderr": errors.getvalue(),
              "threads_target": 4,
              "library_versions": {name: version(name) for name in LIBRARIES}}
    if failure is not None:
        raise ModelFitFailure(str(failure), dict(common, promotable=False, failure_phase="FIT",
                              error_type=type(failure).__name__), estimator) from failure
    try:
        _classes(estimator)
        diagnostics = (_svm_diagnostics(estimator, X_train, y_train, caught) if family == "svm"
                       else _lightgbm_diagnostics(estimator, technical=technical))
    except Exception as error:
        raise ModelFitFailure(str(error), dict(common, promotable=False,
                              failure_phase="POST_FIT_VALIDATION", error_type=type(error).__name__),
                              estimator) from error
    diagnostics.update(common)
    return estimator, diagnostics


def predict_scores(family, estimator, X):
    if family not in ("svm", "lightgbm"):
        raise ValueError("Familia no autorizada.")
    validate_matrix(X)
    _classes(estimator)
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=4):
        labels = np.asarray(estimator.predict(X))
        if family == "svm":
            scores = np.asarray(estimator.decision_function(X))
            metadata = {"kind": "decision_function", "calibrated": False, "source": "SVC.decision_function_AFIB"}
        elif family == "lightgbm":
            probabilities = np.asarray(estimator.predict_proba(X))
            if (probabilities.shape != (len(X), 2) or not np.isfinite(probabilities).all()
                    or np.any(probabilities < 0) or np.any(probabilities > 1)
                    or not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-12, rtol=1e-12)):
                raise ValueError("Scores LightGBM inválidos; no convertir NA en N.")
            scores = probabilities[:, 1]
            if not np.array_equal(labels, (scores > 0.5).astype(np.int64)):
                raise ValueError("predict diverge del cutoff fijo 0.5 y empate N.")
            metadata = {"kind": "probability", "calibrated": False, "source": "LGBMClassifier.predict_proba_AFIB"}
        else:
            raise ValueError("Familia no autorizada.")
    if (labels.shape != (len(X),) or labels.dtype.kind not in ("i", "u")
            or not np.isin(labels, [0, 1]).all() or scores.shape != labels.shape
            or not np.isfinite(scores).all()):
        raise ValueError("Predicciones/scores inválidos; no fabricar salidas disponibles.")
    return labels, scores, metadata
