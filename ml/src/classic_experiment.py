"""Issue #85: development selection and a separately gated final evaluation.

The two public entry points are called by notebooks 07 and 08 respectively.
No historical prepared archive is used: it contains the reserved test.
"""
from __future__ import annotations

import contextlib
import gc
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
import warnings
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import loguniform
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, StratifiedGroupKFold
from threadpoolctl import threadpool_limits

import classic_heartbeat as core

ROOT = core.ROOT
REPORTS = ROOT / "ml/reports/classic_heartbeat_v2"
FINAL_CONFIG = ROOT / "ml/configs/classic_heartbeat_final_v2.json"
MODEL_PATH = ROOT / "ml/models/classic_heartbeat_v2/final_model.joblib"
SEEDS = [42, 123, 2026, 31415, 27182]
MODEL_JOBS = 4
SEARCH_JOBS = 1
PLAN = {
    "protocol": "issue85-v2-1", "seed": 42, "stability_seeds": SEEDS,
    "finalists": 3, "broad_candidates": 6, "broad_folds": 3,
    "refinement_candidates": 3, "refinement_folds": 5,
    "cv": "StratifiedGroupKFold(shuffle=True, random_state=42); exact float64 groups",
    "scoring": "f1_macro", "search_n_jobs": SEARCH_JOBS,
    "estimator_n_jobs": MODEL_JOBS, "blas_threads": 1,
    "parallelism_reason": "16 logical CPUs but about 4 GiB available RAM; one fit at a time, four estimator workers",
    "selection_order": ["mean validation f1_macro", "mean balanced_accuracy", "worst-class mean F1", "lower seed standard deviation", "fit time"],
    "near_tie_tolerance": 0.001,
    "representation_policy": "original 187 features; resampling is a diagnostic ablation, not a candidate for the final benchmark",
    "padding_reason": "Time-normalising the useful segment removes explicit suffix position but alters duration and morphology timing; it does not recover the source signal or prove transferability.",
    "padding_only": "DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, random_state=42), balanced weights; control excluded from selection",
    "bootstrap": {"seed": 42, "replicates": 2000, "method": "class-stratified multinomial bootstrap of the same final confusion matrix; percentile 95%"},
    "no_pca": "No dimensionality bottleneck established for 187 features; compare scaling for distance/linear families without adding representation searches.",
    "no_resampling_balance": "Compare conservative fold-local weights; no synthetic ECG or removal of majority beats.",
}


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def versions():
    names = ["numpy", "pandas", "scipy", "scikit-learn", "joblib", "xgboost", "lightgbm", "matplotlib", "nbconvert", "ipykernel"]
    return {"python": platform.python_version(), **{n: importlib.metadata.version(n) for n in names}}


def source_identity():
    return {str(p.relative_to(ROOT)): core.sha256_file(p) for p in [Path(__file__), Path(core.__file__)]}


@contextlib.contextmanager
def protect_reserved_test():
    """Block Python file opens of the reserved CSV throughout development.

    Audit hooks cannot be removed; an inactive closure becomes a no-op on exit.
    No read, stat, or hash of the reserved CSV is needed to install this guard.
    """
    active = [True]
    reserved = os.path.abspath(ROOT / "ml/data/raw/mitbih_test.csv")

    def guard(event, args):
        if active[0] and event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.path.realpath(os.fsdecode(args[0]))
            if path == reserved:
                raise PermissionError("El test está prohibido durante el desarrollo de #85")

    sys.addaudithook(guard)
    try:
        yield
    finally:
        active[0] = False


def fit_evaluate(spec, X_train, y_train, X_validation, y_validation):
    model = core.build_pipeline(spec, n_jobs=MODEL_JOBS)
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
        warnings.simplefilter("always")
        started = time.perf_counter()
        model.fit(X_train, y_train)
        fit_seconds = time.perf_counter() - started
        started = time.perf_counter()
        prediction = model.predict(X_validation)
        predict_seconds = time.perf_counter() - started
    result = {"spec": deepcopy(spec), **core.metrics(y_validation, prediction),
              "fit_seconds": fit_seconds, "predict_seconds": predict_seconds,
              "warnings": sorted(set(f"{type(w.message).__name__}: {w.message}" for w in caught))}
    del model, prediction
    gc.collect()
    return result


def evaluate_cached(spec, data, phase, signature):
    key = canonical_hash({"spec": spec, "signature": signature, "phase": phase})
    path = REPORTS / "development" / f"{phase}_{key[:16]}.json"
    if path.exists():
        cached = core.read_json(path)
        if cached["key"] != key:
            raise ValueError("La caché no coincide con datos/código/configuración")
        print(f"Reutilización verificada: {phase} {spec['family']}", flush=True)
        return cached["result"]
    print(f"Fit: {phase} {spec['family']} / {spec['balance']} / {spec['scaling']} / seed {spec['random_state']}", flush=True)
    result = fit_evaluate(spec, *data)
    core.write_json(path, {"key": key, "result": result})
    print(f"  macro-F1={result['f1_macro']:.6f}; BA={result['balanced_accuracy']:.6f}; fit={result['fit_seconds']:.1f}s", flush=True)
    return result


def parameter_space(family):
    """Predeclared broad spaces; only the three validation-selected families run."""
    spaces = {
        "logistic": {"C": loguniform(0.03, 30)},
        "gaussian_nb": {"var_smoothing": loguniform(1e-11, 1e-6)},
        "decision_tree": {"max_depth": [8, 16, 24, None], "min_samples_leaf": [1, 3, 8]},
        "knn": {"n_neighbors": [3, 5, 9, 15], "weights": ["uniform", "distance"], "p": [1, 2]},
        "random_forest": {"n_estimators": [100, 200], "max_features": ["sqrt", 0.3, 0.6], "min_samples_leaf": [1, 2, 4], "max_depth": [20, None]},
        "linear_svm": {"C": loguniform(0.01, 10)},
        "bagging": {"n_estimators": [25, 50, 75], "max_samples": [0.7, 1.0], "max_features": [0.7, 1.0]},
        "adaboost": {"n_estimators": [50, 100, 200], "learning_rate": loguniform(0.03, 1.0)},
        "gradient_boosting": {"n_estimators": [100, 150], "learning_rate": loguniform(0.03, 0.15), "max_depth": [2, 3, 4]},
        "xgboost": {"n_estimators": [100, 200, 300], "learning_rate": loguniform(0.03, 0.2), "max_depth": [3, 4, 6], "min_child_weight": [1, 5], "subsample": [0.8, 1.0]},
        "lightgbm": {"n_estimators": [200, 400], "learning_rate": loguniform(0.03, 0.12), "num_leaves": [15, 31, 63], "min_child_samples": [10, 20, 40], "reg_lambda": [0.0, 1.0]},
    }
    return {"classifier__estimator__" + key: value for key, value in spaces[family].items()}


def serial_space(space):
    return {k: (v if isinstance(v, list) else {"distribution": v.dist.name, "args": list(v.args)}) for k, v in space.items()}


def search_spec(base, parameters):
    spec = deepcopy(base)
    for key, value in parameters.items():
        if key.startswith("classifier__estimator__"):
            spec["params"][key.split("__", 2)[2]] = value
        else:
            raise ValueError(f"Parámetro no esperado: {key}")
    return spec


def refine_space(family, best):
    key = {"knn": "n_neighbors", "logistic": "C", "linear_svm": "C", "gaussian_nb": "var_smoothing",
           "decision_tree": "min_samples_leaf", "bagging": "n_estimators", "random_forest": "n_estimators",
           "adaboost": "learning_rate", "gradient_boosting": "learning_rate", "xgboost": "learning_rate", "lightgbm": "learning_rate"}[family]
    current = best["classifier__estimator__" + key]
    if key in {"n_neighbors", "min_samples_leaf"}:
        values = sorted(set([max(1, current-2), current, current+2]))
    elif key == "n_estimators":
        values = sorted(set([max(10, int(current*0.75)), current, int(current*1.25)]))
    else:
        values = [float(current*0.75), float(current), float(current*1.25)]
    return {"classifier__estimator__" + key: values}


def cv_search(base, X, y, groups, phase, signature, space, folds, random):
    key = canonical_hash({"spec": base, "signature": signature, "phase": phase, "space": serial_space(space), "folds": folds})
    path = REPORTS / "development" / f"search_{key[:16]}.json"
    if path.exists():
        cached = core.read_json(path)
        if cached["key"] != key:
            raise ValueError("Identidad de búsqueda incorrecta")
        return cached["result"]
    model = core.build_pipeline(base, n_jobs=MODEL_JOBS)
    cv = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=42)
    # Materialise once and explicitly audit groups; no validation row enters this call.
    partitions = list(cv.split(X, y, groups))
    for train, valid in partitions:
        if np.intersect1d(groups[train], groups[valid]).size:
            raise ValueError("Fuga de grupos en CV interna")
    options = dict(scoring="f1_macro", cv=partitions, refit=False, n_jobs=SEARCH_JOBS,
                   pre_dispatch=SEARCH_JOBS, error_score="raise", return_train_score=False, verbose=1)
    search = RandomizedSearchCV(model, space, n_iter=PLAN["broad_candidates"], random_state=42, **options) if random else GridSearchCV(model, space, **options)
    print(f"Búsqueda {phase}: {base['family']}, {folds} folds", flush=True)
    start = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
        warnings.simplefilter("always")
        search.fit(X, y)
    records = []
    for i, params in enumerate(search.cv_results_["params"]):
        records.append({"params": params, "mean_test_score": float(search.cv_results_["mean_test_score"][i]),
                        "std_test_score": float(search.cv_results_["std_test_score"][i]),
                        "mean_fit_time": float(search.cv_results_["mean_fit_time"][i]),
                        "fold_scores": [float(search.cv_results_[f"split{j}_test_score"][i]) for j in range(folds)]})
    result = {"best_params": search.best_params_, "best_cv_f1_macro": float(search.best_score_),
              "space": serial_space(space), "folds": folds, "records": records,
              "seconds": time.perf_counter()-start,
              "warnings": sorted(set(f"{type(w.message).__name__}: {w.message}" for w in caught))}
    core.write_json(path, {"key": key, "result": result})
    del search, model
    gc.collect()
    return result


def rank_result(result):
    return (result["f1_macro"], result["balanced_accuracy"], min(v["f1"] for v in result["per_class"].values()), -result["fit_seconds"])


def draw_confusion(result, stem):
    for normalized, key in [(False, "confusion_matrix"), (True, "confusion_matrix_normalized")]:
        matrix = np.array(result[key])
        fig, ax = plt.subplots(figsize=(6, 5))
        artist = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1 if normalized else None)
        ax.set(xticks=range(5), yticks=range(5), xticklabels=core.CLASS_NAMES, yticklabels=core.CLASS_NAMES,
               xlabel="Clase predicha", ylabel="Clase real", title=stem.replace("_", " ") + (" · normalizada" if normalized else ""))
        threshold = matrix.max()/2
        for i in range(5):
            for j in range(5):
                ax.text(j, i, f"{matrix[i,j]:.3f}" if normalized else str(matrix[i,j]), ha="center", va="center", color="white" if matrix[i,j]>threshold else "black")
        fig.colorbar(artist, ax=ax)
        fig.tight_layout()
        fig.savefig(REPORTS / "figures" / f"{stem}_{'normalized' if normalized else 'absolute'}.png", dpi=160)
        plt.close(fig)


def development_figures(result):
    (REPORTS / "figures").mkdir(parents=True, exist_ok=True)
    for name, rows in [("baseline_macro_f1", result["baselines"]), ("finalists_validation", result["optimized"])]:
        ordered = sorted(rows, key=lambda row: row["f1_macro"])
        fig, ax = plt.subplots(figsize=(9, 6))
        ys = np.arange(len(ordered))
        ax.barh(ys-0.18, [r["f1_macro"] for r in ordered], height=.35, label="Macro-F1")
        ax.barh(ys+0.18, [r["balanced_accuracy"] for r in ordered], height=.35, label="Balanced accuracy")
        ax.set(yticks=ys, yticklabels=[r["spec"]["family"] for r in ordered], xlim=(0,1), xlabel="Validación oficial")
        ax.legend(); fig.tight_layout(); fig.savefig(REPORTS/"figures"/f"{name}.png", dpi=160); plt.close(fig)
    original = result["winner_validation"]
    ablation = result["padding"]["ablation"]
    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(5)
    for shift, row, label in [(-.2, original, "Original"), (.2, ablation, "Control temporal")]:
        ax.bar(x+shift, [row["per_class"][c]["f1"] for c in core.CLASS_NAMES], width=.4, label=label)
    ax.set(xticks=x, xticklabels=core.CLASS_NAMES, ylim=(0,1), ylabel="F1 por clase · validación")
    ax.legend(); fig.tight_layout(); fig.savefig(REPORTS/"figures/padding_control.png", dpi=160); plt.close(fig)
    draw_confusion(original, "validation_winner")


def select_development():
    """Notebook 07 entry point. The reserved test is inaccessible in this context."""
    with protect_reserved_test():
        if FINAL_CONFIG.exists():
            frozen = core.load_frozen_config(FINAL_CONFIG)
            result = core.read_json(REPORTS / "development_summary.json")
            if canonical_hash(result) != frozen["selection"]["development_summary_sha256"]:
                raise ValueError("Informe de desarrollo distinto de la decisión congelada")
            print("Decisión ya congelada: se muestran resultados verificados, sin nueva selección.")
            return result
        dataset = core.load_development()
        signature = {"data": dataset["identity"], "code": source_identity(), "plan": PLAN, "versions": versions()}
        REPORTS.mkdir(parents=True, exist_ok=True)
        core.write_json(REPORTS / "development_plan.json", {"created_at": now(), **signature})
        idx = dataset["indices"]
        train, valid = idx["train_indices"], idx["validation_indices"]
        X, y = dataset["X"], dataset["y"]
        data = (X[train], y[train], X[valid], y[valid])
        groups = dataset["groups"][train]
        specs = core.baseline_specs()
        baselines = [evaluate_cached(spec, data, "baseline", signature) for spec in specs.values()]
        ranked = sorted([r for r in baselines if r["spec"]["family"] != "dummy"], key=rank_result, reverse=True)
        finalists = [r["spec"]["family"] for r in ranked[:PLAN["finalists"]]]
        core.write_json(REPORTS / "baseline_summary.json", {"baselines": baselines, "finalists": finalists})
        print("Finalistas por validación limpia:", finalists, flush=True)
        searches, comparisons, optimized = {}, {}, []
        for family in finalists:
            base = deepcopy(specs[family])
            broad = cv_search(base, *data[:2], groups, "broad", signature, parameter_space(family), 3, True)
            broad_spec = search_spec(base, broad["best_params"])
            fine = cv_search(broad_spec, *data[:2], groups, "refinement", signature, refine_space(family, broad["best_params"]), 5, False)
            tuned = search_spec(broad_spec, fine["best_params"])
            searches[family] = {"broad": broad, "refinement": fine}
            modes = ["none"] if family=="knn" else ["none", "balanced"]
            if family=="random_forest": modes.append("balanced_subsample")
            variants = []
            for balance in modes:
                for scaling in (["none", "standard"] if family in {"knn", "logistic", "linear_svm"} else ["none"]):
                    spec = deepcopy(tuned); spec.update(balance=balance, scaling=scaling)
                    variants.append(evaluate_cached(spec, data, "weight_scale", signature))
            # Keep the original baseline as an external-validation control; tuning need not improve it.
            variants.append(next(r for r in baselines if r["spec"]["family"]==family))
            best = max(variants, key=rank_result)
            comparisons[family] = variants
            optimized.append(best)
        stability = []
        for candidate in optimized:
            family = candidate["spec"]["family"]
            seeds = [42] if family in {"knn", "gaussian_nb", "dummy", "logistic"} else SEEDS
            repeats = []
            for seed in seeds:
                if seed==42:
                    repeats.append(candidate)
                else:
                    spec = deepcopy(candidate["spec"]); spec["random_state"] = seed
                    repeats.append(evaluate_cached(spec, data, "stability", signature))
            values = [r["f1_macro"] for r in repeats]
            stability.append({"family": family, "spec": candidate["spec"], "seeds": seeds, "repeats": repeats,
                              "f1_macro_mean": float(np.mean(values)), "f1_macro_std": float(np.std(values)),
                              "f1_macro_min": float(np.min(values)), "f1_macro_max": float(np.max(values)),
                              "balanced_accuracy_mean": float(np.mean([r["balanced_accuracy"] for r in repeats])),
                              "worst_class_f1_mean": min(float(np.mean([r["per_class"][c]["f1"] for r in repeats])) for c in core.CLASS_NAMES)})
        # Fixed tolerance, not a post-hoc rule. Primary metric is the mean, never the best seed.
        contenders = stability
        for metric, reverse in [("f1_macro_mean", True), ("balanced_accuracy_mean", True), ("worst_class_f1_mean", True)]:
            optimum = max(r[metric] for r in contenders)
            contenders = [r for r in contenders if optimum-r[metric] <= PLAN["near_tie_tolerance"]]
        winner = min(contenders, key=lambda r: (r["f1_macro_std"], r["repeats"][0]["fit_seconds"], r["family"]))
        winner_validation = winner["repeats"][0]
        padding_spec = {"family": "decision_tree", "params": {"max_depth":3, "min_samples_leaf":30}, "representation":"padding_only", "scaling":"none", "balance":"balanced", "random_state":42}
        padding_only = evaluate_cached(padding_spec, data, "padding_only", signature)
        ablation_spec = deepcopy(winner["spec"]); ablation_spec["representation"] = "resample"
        ablation = evaluate_cached(ablation_spec, data, "padding_ablation", signature)
        lengths = core.trailing_zero_summary(X)[1]
        padding_description = {c: {"median_useful_length": float(np.median(lengths[y==i])), "mean_useful_length": float(np.mean(lengths[y==i])), "count": int(np.sum(y==i))} for i,c in enumerate(core.CLASS_NAMES)}
        result = {"created_at": now(), "plan": PLAN, "identity": dataset["identity"], "versions": versions(),
                  "source_sha256": source_identity(), "git_head": subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True).strip(),
                  "hardware": {"cpu": platform.processor(), "logical_cpus": os.cpu_count(), "platform": platform.platform()},
                  "baselines": baselines, "finalists": finalists, "searches": searches, "weight_scale_comparisons": comparisons,
                  "optimized": optimized, "stability": stability, "winner": winner, "winner_validation": winner_validation,
                  "padding": {"definition":"exact trailing zero suffix on float64, notebook05", "description":padding_description,
                              "only": padding_only, "ablation": ablation, "policy": PLAN["representation_policy"]}}
        core.write_json(REPORTS / "development_summary.json", result)
        development_figures(result)
        final_spec = deepcopy(winner["spec"])
        resolved = core.build_pipeline(final_spec, n_jobs=MODEL_JOBS).named_steps["classifier"].estimator.get_params(deep=False)
        final_spec["params"] = {k:v for k,v in resolved.items() if k not in {"class_weight", "random_state", "n_jobs"}}
        config = {"decision_id": "issue85-" + now(), "model_spec": final_spec,
                  "identity": dataset["identity"], "versions": versions(), "classes": dict(zip(map(str,range(5)),core.CLASS_NAMES)),
                  "train_indices": {"archive": "ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz", "key":"train_indices", "count":len(train), "sha256":dataset["identity"]["index_array_sha256"]["train_indices"]},
                  "validation_indices": {"archive": "ml/data/splits/mitbih_kaggle/ecg_v2_split_indices.npz", "key":"validation_indices", "count":len(valid), "sha256":dataset["identity"]["index_array_sha256"]["validation_indices"]},
                  "excluded_indices": {"key":"excluded_indices", "count":0},
                  "selection": {"criterion": PLAN["selection_order"], "tolerance":PLAN["near_tie_tolerance"],
                                "validation_f1_macro_mean":winner["f1_macro_mean"], "validation_balanced_accuracy_mean":winner["balanced_accuracy_mean"],
                                "seed_42_metrics": winner_validation, "stability_seeds":SEEDS,
                                "development_summary_sha256":canonical_hash(result)},
                  "padding_policy": {"definition":result["padding"]["definition"], "decision":PLAN["representation_policy"], "reason":PLAN["padding_reason"]},
                  "source_sha256":source_identity(), "resolved_estimator_parameters":resolved,
                  "final_random_state":42, "test_used_for_selection":False,
                  "test_history":"Inspected and used for selection during Sprint01; not globally blind."}
        core.freeze_config(config, FINAL_CONFIG)
        print("CONFIGURACIÓN CONGELADA; no se ha abierto el test.", flush=True)
        return result


def bootstrap_intervals(confusion, replicates=2000, seed=42):
    """Stratified row bootstrap via sufficient confusion counts; no new predictions.

    This conditions on observed class counts and does not model patient clustering.
    """
    matrix = np.asarray(confusion, dtype=int)
    rng = np.random.default_rng(seed)
    draws = np.stack([rng.multinomial(int(row.sum()), row/row.sum(), size=replicates) for row in matrix], axis=1)
    tp = np.diagonal(draws, axis1=1, axis2=2)
    real = draws.sum(axis=2); predicted = draws.sum(axis=1)
    f1 = np.divide(2*tp, real+predicted, out=np.zeros_like(tp,dtype=float), where=(real+predicted)>0).mean(axis=1)
    ba = (tp/real).mean(axis=1)
    return {"method":PLAN["bootstrap"]["method"], "seed":seed, "replicates":replicates,
            "f1_macro":np.quantile(f1,[.025,.975]).tolist(), "balanced_accuracy":np.quantile(ba,[.025,.975]).tolist(),
            "limitation":"Conditional beat-level intervals; absent patient identifiers prevent a patient-cluster bootstrap. They may understate uncertainty and are not clinical confidence bounds."}


def evaluate_final():
    """Notebook 08: load frozen choice, fit development, then open/predict test once."""
    frozen = core.load_frozen_config(FINAL_CONFIG)  # Must fail BEFORE any data loading without a valid freeze.
    if frozen["source_sha256"] != source_identity():
        raise ValueError("El código ejecutable difiere del registrado antes del test; revisar antes de continuar.")
    summary_path = REPORTS / "final_summary.json"
    receipt_path = REPORTS / "final_test_access.json"
    if summary_path.exists():
        result = core.read_json(summary_path)
        if result["decision_sha256"] != frozen["decision_sha256"] or core.sha256_file(MODEL_PATH) != result["model"]["sha256"]:
            raise ValueError("Resultado/modelo local distinto de la decisión congelada")
        print("Evaluación final existente: se muestra el mismo resultado; no se reabre ni se vuelve a predecir test.")
        return result
    if receipt_path.exists():
        raise RuntimeError("El test ya se abrió y no existe un informe completo. Detenerse y documentar el incidente; no repetir automáticamente.")
    dataset = core.load_development()
    selected = np.sort(np.concatenate([dataset["indices"]["train_indices"],dataset["indices"]["validation_indices"]]))
    model = core.build_pipeline(frozen["model_spec"], n_jobs=MODEL_JOBS)
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
        warnings.simplefilter("always")
        start = time.perf_counter()
        model.fit(dataset["X"][selected], dataset["y"][selected])
        fit_seconds = time.perf_counter()-start
        # Recheck freeze after fit and immediately before first reserved-data access.
        if core.load_frozen_config(FINAL_CONFIG)["decision_sha256"] != frozen["decision_sha256"]:
            raise ValueError("La configuración cambió durante el ajuste final")
        with receipt_path.open("x", encoding="utf-8") as stream:
            json.dump({"first_access_started_at":now(), "decision_sha256":frozen["decision_sha256"], "status":"started"},stream,indent=2)
            stream.write("\n")
        entry = dataset["manifest"]["files"]["final_evaluation"]
        path = ROOT / entry["path"]
        if path.stat().st_size != entry["size_bytes"] or core.sha256_file(path) != entry["sha256"]:
            raise ValueError("Integridad del test incorrecta: detener evaluación")
        raw = pd.read_csv(path, header=None, dtype=np.float64).to_numpy()
        if raw.shape != (entry["rows"],188) or not np.isfinite(raw).all():
            raise ValueError("Esquema del test inválido")
        X_test, labels = raw[:,:187], raw[:,187]
        if not np.array_equal(labels,np.floor(labels)) or set(np.unique(labels)) != set(range(5)) or X_test.min()<0 or X_test.max()>1:
            raise ValueError("Valores del test fuera del esquema canónico")
        y_test = labels.astype(np.int8)
        start = time.perf_counter()
        prediction = model.predict(X_test)  # The ONLY final test predict.
        predict_seconds = time.perf_counter()-start
    result = {"evaluated_at":now(), "decision_sha256":frozen["decision_sha256"], "model_spec":frozen["model_spec"],
              **core.metrics(y_test,prediction), "fit_seconds":fit_seconds, "predict_seconds":predict_seconds,
              "predict_calls":1, "fit_rows":len(selected), "test_rows":len(y_test), "versions":versions(),
              "warnings": sorted(set(f"{type(w.message).__name__}: {w.message}" for w in caught))}
    MODEL_PATH.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,MODEL_PATH,compress=3)
    result["model"] = {"path":str(MODEL_PATH.relative_to(ROOT)), "size_bytes":MODEL_PATH.stat().st_size,
                       "sha256":core.sha256_file(MODEL_PATH), "estimator_class":type(model.named_steps["classifier"].estimator_).__name__,
                       "hyperparameters":frozen["model_spec"]["params"], "random_state":42}
    result["confidence_intervals"] = bootstrap_intervals(result["confusion_matrix"])
    np.savez_compressed(REPORTS / "final_predictions.npz", y_true=y_test,y_pred=prediction)
    core.write_json(summary_path,result)
    core.write_json(receipt_path,{"status":"completed", "decision_sha256":frozen["decision_sha256"], "predict_calls":1, "completed_at":now()})
    draw_confusion(result,"test_final")
    return result
