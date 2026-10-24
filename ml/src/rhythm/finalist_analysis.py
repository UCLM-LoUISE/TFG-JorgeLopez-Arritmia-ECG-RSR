"""#139: pure descriptive aggregation of authenticated development results.

No files, model, approval, ranking or freeze are produced here. The caller
authenticates source bytes and population plans before supplying these values.
Missing/failed experiments remain visible and never become a favourable subset.
"""
from __future__ import annotations

from copy import deepcopy
import math
import re
import statistics

from evaluation_guards import digest_json
from operational_evaluation import evaluate_windows, metrics_from_confusion


FOLDS = ("201_202", "203", "210", "217", "222")
METRICS = ("macro_f1", "balanced_accuracy", "recall_AFIB", "specificity_AFIB",
           "precision_AFIB", "f1_AFIB", "recall_N", "precision_N", "f1_N", "coverage")
TERMINAL = {"COMPLETED", "FAILED", "INTERRUPTED", "CENSORED", "BLOCKED", "NOT_PERFORMED"}


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _bound_result(run, candidate_ref):
    if (not isinstance(run, dict) or not _sha(candidate_ref)
            or run.get("candidate_ref") != candidate_ref
            or run.get("state") not in TERMINAL
            or not isinstance(run.get("attempt_id"), str) or not run["attempt_id"]
            or not _sha(run.get("source_sha256"))):
        raise ValueError("Unbound or nonterminal result: authenticate its source first.")


def _dispersion(values):
    # No zero imputation for missing support and no selection of a best seed.
    if any(value is None for value in values):
        return {"values": values, "mean": None, "sample_std": None,
                "reason": "NA_IN_ONE_OR_MORE_RUNS"}
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
        raise ValueError("Nonfinite or invalid metric.")
    return {"values": values, "mean": statistics.mean(values),
            "sample_std": statistics.stdev(values), "reason": None}


def aggregate_seeds(runs, *, candidate_ref, population_sha256):
    """Three equivalent runs, no best-seed selection and no ensemble.

Each run provides seed/state/attempt_id/candidate_ref/source_sha256,
population_sha256 and the #120 metrics report. Source digests identify bytes,
not an approval or an assertion that this pure function read those bytes.
"""
    if not isinstance(runs, list) or len(runs) != 3 or not _sha(population_sha256):
        raise ValueError("Exactly three seed slots and an anchored population are required.")
    by_seed, attempts = {}, set()
    for run in runs:
        _bound_result(run, candidate_ref)
        seed = run.get("seed")
        if (type(seed) is not int or seed not in (42, 43, 44) or seed in by_seed
                or run["attempt_id"] in attempts
                or run.get("population_sha256") != population_sha256):
            raise ValueError("Different population, duplicate attempt or invalid seed.")
        by_seed[seed] = run
        attempts.add(run["attempt_id"])
    ordered = [by_seed[seed] for seed in (42, 43, 44)]
    result = {"scope": "DEVELOPMENT_SEED_SENSITIVITY_NOT_INDEPENDENT_TEST",
              "candidate_ref": candidate_ref, "population_sha256": population_sha256,
              "sources": [{key: run[key] for key in (
                  "seed", "attempt_id", "state", "source_sha256")} for run in ordered],
              "status": "INCOMPLETE", "aggregate": None, "selects_seed": False,
              "authorizes_execution": False, "declares_freeze": False}
    if any(run["state"] != "COMPLETED" for run in ordered):
        return result
    reports = []
    matrices = []
    for run in ordered:
        report = run.get("metrics")
        if not isinstance(report, dict):
            raise ValueError("Completed seed lacks its operational metrics.")
        computed = metrics_from_confusion(report.get("confusion_matrix"))
        if computed["macro_f1"] is None:
            raise ValueError("A completed seed requires both true classes.")
        for key in METRICS:
            if report.get(key) != computed[key]:
                raise ValueError("Stored metric differs from its complete-denominator confusion.")
        reports.append(computed)
        matrices.append(report["confusion_matrix"])
    supports = [report["support"] for report in reports]
    if any(support != supports[0] for support in supports[1:]):
        raise ValueError("Different class denominators despite the population reference.")
    result.update(status="DESCRIPTIVE_COMPLETE", aggregate={
        key: _dispersion([report[key] for report in reports]) for key in METRICS},
        confusion_by_seed=deepcopy(matrices),
        dispersion_definition="sample_standard_deviation_ddof1_three_seeds")
    return result


def aggregate_subject_controls(results, *, expected_folds, candidate_ref, epoch_budget_ref):
    """Pool five disjoint held-out predictions, with/without SUBJECT 203.

``expected_folds`` is an authenticated plan mapping the five fold IDs to
``train_rows`` and ``evaluation_rows``. Rows retain their original split.
Each result supplies predictions/scores/unavailable_reasons in that exact
evaluation order, never predictions from a technical cost sample.
"""
    if (not isinstance(results, list) or len(results) != 5
            or not isinstance(expected_folds, dict) or set(expected_folds) != set(FOLDS)
            or not _sha(epoch_budget_ref)):
        raise ValueError("Five planned controls and one fixed epoch budget are required.")
    by_fold, attempts = {}, set()
    for run in results:
        _bound_result(run, candidate_ref)
        fold = run.get("subject_fold_id")
        if (fold not in FOLDS or fold in by_fold or run["attempt_id"] in attempts
                or run.get("seed") != 42 or type(run.get("seed")) is not int
                or run.get("epoch_budget_ref") != epoch_budget_ref):
            raise ValueError("Duplicate/foreign control or changed training budget.")
        by_fold[fold] = run
        attempts.add(run["attempt_id"])
    seen_ids, seen_groups, all_ids = set(), set(), None
    for fold in FOLDS:
        expected = expected_folds[fold]
        training, evaluation = expected["train_rows"], expected["evaluation_rows"]
        ids = [row["window_id"] for row in evaluation]
        train_ids = [row["window_id"] for row in training]
        groups = {row["group_id"] for row in evaluation}
        train_groups = {row["group_id"] for row in training}
        if (not ids or len(ids) != len(set(ids)) or len(train_ids) != len(set(train_ids))
                or set(ids) & set(train_ids) or groups & train_groups
                or seen_ids & set(ids) or seen_groups & groups
                or len(groups) != 7 or len(train_groups) != 28
                or groups & {"mitdb_subject_" + item for item in FOLDS}
                != {"mitdb_subject_" + fold}):
            raise ValueError("Control plan leaks groups, duplicates windows or changes #92.")
        universe = set(ids) | set(train_ids)
        if all_ids is not None and universe != all_ids:
            raise ValueError("The five controls do not share the same development universe.")
        all_ids = universe
        if any(row.get("split") not in ("train", "validation")
               for row in training + evaluation):
            raise PermissionError("Only original development splits are allowed.")
        seen_ids.update(ids)
        seen_groups.update(groups)
    if seen_ids != all_ids or len(seen_groups) != 35:
        raise ValueError("Controls must cover development once, without omissions.")
    summary = {"scope": "POST_SELECTION_SUBJECT_SENSITIVITY_NOT_INDEPENDENT_TEST",
               "candidate_ref": candidate_ref, "epoch_budget_ref": epoch_budget_ref,
               "status": "INCOMPLETE", "pooled": None, "without_subject_203": None,
               "per_fold": {}, "sources": [{key: by_fold[fold][key] for key in (
                   "attempt_id", "state", "source_sha256", "subject_fold_id")} for fold in FOLDS],
               "authorizes_execution": False, "declares_freeze": False}
    # Incomplete rows remain in the inventory; no favourable complete subset.
    if any(by_fold[fold]["state"] != "COMPLETED" for fold in FOLDS):
        return summary
    pooled_rows, predictions, reasons = [], [], []
    for fold in FOLDS:
        run = by_fold[fold]
        rows = expected_folds[fold]["evaluation_rows"]
        if run.get("ids") != [row["window_id"] for row in rows]:
            raise ValueError("Predictions differ from the planned held-out population.")
        values = run.get("predictions")
        unavailable = run.get("unavailable_reasons")
        if not isinstance(values, list) or len(values) != len(rows):
            raise ValueError("Missing predictions may not remove denominators.")
        if unavailable is None:
            unavailable = [None] * len(rows)
        if not isinstance(unavailable, list) or len(unavailable) != len(rows):
            raise ValueError("Unavailable reasons are not aligned.")
        report = _evaluate(rows, values, unavailable)
        summary["per_fold"][fold] = report
        pooled_rows.extend(rows)
        predictions.extend(values)
        reasons.extend(unavailable)
    summary["pooled"] = _evaluate(pooled_rows, predictions, reasons)
    indices = [i for i, row in enumerate(pooled_rows)
               if row["group_id"] != "mitdb_subject_203"]
    summary["without_subject_203"] = _evaluate(
        [pooled_rows[i] for i in indices], [predictions[i] for i in indices],
        [reasons[i] for i in indices])
    summary["status"] = ("NON_EVALUABLE_FOLD_REQUIRES_REVIEW"
                         if any(report["macro_f1"] is None
                                for report in summary["per_fold"].values())
                         else "DESCRIPTIVE_COMPLETE")
    return summary


def _evaluate(rows, predictions, reasons):
    ids = [row["window_id"] for row in rows]
    identity = {"task_id": "rhythm_N_AFIB_v1", "split": "development_subject_control",
                "population_ids_sha256": digest_json(ids),
                "reference_rows_sha256": digest_json([
                    {key: row[key] for key in ("window_id", "target_class", "group_id")}
                    for row in rows])}
    return evaluate_windows(authorized_ids=ids, window_ids=ids, predicted_ids=ids,
                            y_true=[row["target_class"] for row in rows],
                            group_ids=[row["group_id"] for row in rows],
                            y_pred=predictions, unavailable_reasons=reasons,
                            identity=identity, expected_identity=identity)
