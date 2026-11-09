"""Offline E5-B mathematics; no model/checkpoint loader or signal acquisition.

Only fitting and evaluation functions accept reference labels. Prediction,
aggregation, classification and consensus never receive the reference. Frozen
calibrators are plain JSON values, not executable pickle objects.
"""
from __future__ import annotations

from fractions import Fraction
import math
from numbers import Real
import warnings


CLASSES = ("N", "AFIB")
CALIBRATOR_SCHEMA = "e5b.sigmoid.v1"
CLIP = 1e-6
WEIGHT_SUM_TOLERANCE = 1e-12
CALIBRATOR_PARAMETERS = {
    "penalty": "l2", "C": 1.0, "fit_intercept": True,
    "class_weight": None, "solver": "lbfgs", "max_iter": 100, "tol": 1e-6,
}


def _finite(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def _probability(value):
    return _finite(value) and 0 <= value <= 1


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def transform_score(score, kind):
    """An accredited AFIB margin keeps its sign; a bounded score gets logit."""
    _require(kind in {"afib_score", "margin"}, "incompatible_score_kind")
    if not _finite(score) or (kind == "afib_score" and not 0 <= score <= 1):
        return None
    if kind == "margin":
        return float(score)
    clipped = min(1 - CLIP, max(CLIP, float(score)))
    return math.log(clipped / (1 - clipped))


def _sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exponential = math.exp(value)
    return exponential / (1 + exponential)


def fit_calibrator(scores, labels, kind):
    """Fit the one prespecified sigmoid or return an explicit failed receipt.

    A caller must reserve its budget BEFORE invoking this function. Missing
    classes/data and convergence warnings never trigger a retry or fallback.
    """
    _require(kind in {"afib_score", "margin"}, "incompatible_score_kind")
    import sklearn
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression

    scores, labels = list(scores), list(labels)
    result = {
        "schema": CALIBRATOR_SCHEMA, "status": "not_estimable", "kind": kind,
        "classes": list(CLASSES), "parameters": dict(CALIBRATOR_PARAMETERS),
        "clip": CLIP if kind == "afib_score" else None,
        "sklearn_version": sklearn.__version__, "n": len(scores),
        "class_counts": {label: labels.count(label) for label in CLASSES},
        "coef": None, "intercept": None, "n_iter": None,
        "negative_slope": None, "warnings": [],
    }
    if len(scores) != len(labels) or not labels:
        return dict(result, reason="empty_or_mismatched_fit_population")
    if any(label not in CLASSES for label in labels):
        return dict(result, reason="incompatible_reference_class")
    if set(labels) != set(CLASSES):
        return dict(result, reason="missing_fit_class")
    transformed = [transform_score(score, kind) for score in scores]
    if any(score is None for score in transformed):
        return dict(result, reason="missing_or_invalid_fit_score")
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model = LogisticRegression(**CALIBRATOR_PARAMETERS)
            model.fit([[score] for score in transformed], [CLASSES.index(label) for label in labels])
        result["warnings"] = [
            {"category": warning.category.__name__, "message": str(warning.message)}
            for warning in caught
        ]
        result["n_iter"] = int(model.n_iter_[0])
        if any(issubclass(warning.category, ConvergenceWarning) for warning in caught):
            return dict(result, reason="calibration_not_converged")
        if list(model.classes_) != [0, 1]:
            return dict(result, reason="calibrator_class_orientation_invalid")
        coefficient, intercept = float(model.coef_[0][0]), float(model.intercept_[0])
        if not _finite(coefficient) or not _finite(intercept):
            return dict(result, reason="nonfinite_calibrator_parameter")
        result.update(coef=coefficient, intercept=intercept,
                      negative_slope=coefficient < 0, status="completed", reason=None)
        # Replay uses the sealed coefficients, without a fitted estimator object.
        if any(value is None for value in apply_calibrator(result, scores)):
            return dict(result, status="not_estimable", reason="invalid_calibrated_output")
        return result
    except (ValueError, FloatingPointError, OverflowError) as error:
        return dict(result, reason="calibration_failed", error_type=type(error).__name__,
                    error=str(error))


def apply_calibrator(calibrator, scores):
    """Apply a sealed sigmoid, retaining missing inputs as unavailable."""
    scores = list(scores)
    _require(isinstance(calibrator, dict), "calibrator_object_required")
    _require(calibrator.get("schema") == CALIBRATOR_SCHEMA, "unknown_calibrator_schema")
    kind = calibrator.get("kind")
    _require(kind in {"afib_score", "margin"}, "incompatible_score_kind")
    _require(calibrator.get("classes") == list(CLASSES), "invalid_calibrator_classes")
    _require(calibrator.get("parameters") == CALIBRATOR_PARAMETERS, "changed_calibrator_parameters")
    _require(calibrator.get("clip") == (CLIP if kind == "afib_score" else None), "changed_clip")
    _require(calibrator.get("status") in {"completed", "not_estimable"}, "invalid_calibrator_status")
    if calibrator["status"] != "completed":
        return [None] * len(scores)
    coefficient, intercept = calibrator.get("coef"), calibrator.get("intercept")
    _require(_finite(coefficient) and _finite(intercept), "invalid_calibrator_coefficients")
    values = []
    for score in scores:
        transformed = transform_score(score, kind)
        if transformed is None:
            values.append(None)
            continue
        linear = coefficient * transformed + intercept
        values.append(_sigmoid(linear) if _finite(linear) else None)
    return values


def validate_weights(weights, count=None):
    weights = list(weights)
    _require(bool(weights) and (count is None or len(weights) == count), "weight_count_mismatch")
    _require(all(_finite(weight) and weight >= 0 for weight in weights), "invalid_weight")
    _require(abs(math.fsum(weights) - 1) <= WEIGHT_SUM_TOLERANCE, "weights_do_not_sum_to_one")
    return [float(weight) for weight in weights]


def combine(scores_by_expert, weights):
    """One support, every required expert, no renormalization on missing data."""
    scores = list(scores_by_expert)
    weights = validate_weights(weights, len(scores))
    if any(not _probability(score) for score in scores):
        return None
    score = math.fsum(weight * float(value) for weight, value in zip(weights, scores))
    # Do not clamp, renormalize or silently replace invalid arithmetic.
    return score if _probability(score) else None


def classify(score, threshold=0.5):
    _require(_probability(threshold), "invalid_threshold")
    if not _probability(score):
        return None
    return "AFIB" if score > threshold else "N"


def metrics(y_true, predictions):
    """Fixed denominator; unavailability is a miss only for its true class."""
    labels, predictions = list(y_true), list(predictions)
    _require(len(labels) == len(predictions), "metric_population_mismatch")
    _require(all(label in CLASSES for label in labels), "incompatible_reference_class")
    _require(all(label in CLASSES or label is None for label in predictions), "invalid_prediction_class")
    matrix = [[0, 0, 0], [0, 0, 0]]
    for truth, prediction in zip(labels, predictions):
        matrix[CLASSES.index(truth)][2 if prediction is None else CLASSES.index(prediction)] += 1
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    n, afib = sum(matrix[0]), sum(matrix[1])
    f1n = Fraction(2 * tn, 2 * tn + fp + fn + un) if n else None
    f1a = Fraction(2 * tp, 2 * tp + fp + fn + ua) if afib else None
    macro = (f1n + f1a) / 2 if f1n is not None and f1a is not None else None

    def divide(numerator, denominator):
        return numerator / denominator if denominator else None

    return {
        "n": len(labels), "matrix": matrix, "row_order": list(CLASSES),
        "column_order": [*CLASSES, "unavailable"], "reference_support": {"N": n, "AFIB": afib},
        "TN": tn, "FP": fp, "FN": fn, "TP": tp,
        "unavailable_N": un, "unavailable_AFIB": ua, "unavailable": un + ua,
        "answered": len(labels) - un - ua, "coverage": divide(len(labels) - un - ua, len(labels)),
        "f1_N": float(f1n) if f1n is not None else None,
        "f1_AFIB": float(f1a) if f1a is not None else None,
        "macro_f1": float(macro) if macro is not None else None,
        "macro_f1_exact": [macro.numerator, macro.denominator] if macro is not None else None,
        "sensitivity_AFIB": divide(tp, afib), "specificity": divide(tn, n),
        "precision_AFIB": divide(tp, tp + fp),
    }


def proportional_weights(metrics_list):
    values = [item.get("macro_f1") if isinstance(item, dict) else item for item in metrics_list]
    if not values or any(not _probability(value) for value in values):
        return None
    denominator = math.fsum(values)
    if denominator == 0:
        return None
    return validate_weights([value / denominator for value in values])


def weight_candidates(count, proportional, level):
    """Finite registered grid, including aliases and invalid planned candidates.

    Only status=valid records require an evaluation. Duplicate provenance and
    non-estimable P-dependent formulas remain in the returned list.
    """
    _require(type(count) is int and count >= 2, "invalid_expert_count")
    _require(level in {"A", "B", "C", "C_flat", "C_hier", "C_hierarchical"}, "unknown_weight_level")
    if proportional is not None:
        proportional = validate_weights(proportional, count)
    uniform = [1 / count] * count
    records, seen = [], {}

    def add(identifier, formula, weights, reason=None):
        record = {"id": identifier, "formula": formula, "weights": weights,
                  "status": "invalid" if weights is None else "valid",
                  "reason": reason, "duplicate_of": None}
        if weights is not None:
            weights = validate_weights(weights, count)
            record["weights"] = weights
            key = tuple(weights)
            if key in seen:
                record.update(status="duplicate", duplicate_of=seen[key])
            else:
                seen[key] = identifier
        records.append(record)

    if level == "A":
        _require(count == 2, "level_A_requires_two_experts")
        for step in range(11):
            right = Fraction(step, 10)
            add(f"A:{step:02d}", f"(1-{step}/10, {step}/10)", [float(1 - right), float(right)])
        return records

    add("U", "1/K", uniform)
    add("P", "MacroF1_i/sum(MacroF1)", proportional,
        "proportional_not_estimable" if proportional is None else None)
    for index in range(count):
        vertex = [float(index == other) for other in range(count)]
        add(f"vertex:{index}", f"e_{index}", vertex)
    for origin, base in (("U", uniform), ("P", proportional)):
        for numerator in (1, 2, 3):
            lam = numerator / 4
            for index in range(count):
                vector = None if base is None else [
                    (1 - lam) * weight + lam * (index == other)
                    for other, weight in enumerate(base)
                ]
                add(f"blend:{origin}:{numerator}/4:{index}", f"(1-{lam}){origin}+{lam}e_{index}", vector,
                    "proportional_not_estimable" if vector is None else None)
    for origin, base in (("U", uniform), ("P", proportional)):
        for index in range(count):
            remaining = math.fsum(weight for other, weight in enumerate(base) if other != index) if base else 0
            vector = [0.0 if index == other else weight / remaining for other, weight in enumerate(base)] if remaining else None
            add(f"leave_zero:{origin}:{index}", f"{origin} with component {index}=0, normalize remaining", vector,
                "proportional_not_estimable" if base is None else "zero_remaining_mass" if remaining == 0 else None)
    _require(len(records) == 9 * count + 2, "finite_grid_count_failure")
    return records


def ranking_key(candidate):
    """Integer-derived rational tie break; no adaptive floating tolerance."""
    result = candidate["metrics"]
    matrix = result["matrix"]
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    if not sum(matrix[0]) or not sum(matrix[1]):
        raise ValueError("selection_macro_f1_not_estimable")
    macro = (Fraction(2 * tn, 2 * tn + fp + fn + un)
             + Fraction(2 * tp, 2 * tp + fp + fn + ua)) / 2
    weights = validate_weights(candidate["weights"])
    return (macro, -fn, -fp, -sum(weight > 0 for weight in weights), tuple(weights))


def select_candidate(evaluated_candidates):
    candidates = [candidate for candidate in evaluated_candidates
                  if candidate.get("status", "valid") == "valid"
                  and candidate.get("metrics", {}).get("macro_f1") is not None
                  and candidate["metrics"].get("unavailable", 0) == 0]
    return max(candidates, key=ranking_key) if candidates else None


def aggregate_families(scores_by_leaf, families, weights=None):
    """Fixed within-family means, with no duplicated or hidden leaf."""
    _require(isinstance(scores_by_leaf, dict) and isinstance(families, dict) and bool(families), "family_mapping_required")
    leaves = [leaf for members in families.values() for leaf in members]
    _require(all(isinstance(members, (list, tuple)) and members for members in families.values()), "empty_or_invalid_family")
    _require(len(leaves) == len(set(leaves)), "duplicate_leaf_across_families")
    _require(set(scores_by_leaf) == set(leaves), "family_leaf_identity_mismatch")
    means = {}
    for family, members in families.items():
        values = [scores_by_leaf[leaf] for leaf in members]
        means[family] = math.fsum(values) / len(values) if all(_probability(value) for value in values) else None
    result = {"family_scores": means, "leaf_count": len(leaves), "family_count": len(families)}
    if weights is not None:
        weights = validate_weights(weights, len(families))
        result["effective_weights"] = {
            leaf: weight / len(members)
            for (_, members), weight in zip(families.items(), weights) for leaf in members
        }
        result["score"] = combine(means.values(), weights)
    return result


def consensus(scores, weights):
    """Descriptive votes and mass are distinct from the weighted decision."""
    scores = list(scores)
    weights = validate_weights(weights, len(scores))
    votes = [classify(score) for score in scores]
    counts = {label: votes.count(label) for label in CLASSES}
    missing = votes.count(None)
    weighted = combine(scores, weights)
    if missing:
        state, majority = "not_estimable", None
    elif counts["N"] == counts["AFIB"]:
        state, majority = "tie", None
    else:
        majority = "N" if counts["N"] > counts["AFIB"] else "AFIB"
        state = "unanimous" if counts[majority] == len(votes) else "majority"
    return {
        "state": state, "majority": majority, "votes": votes, "vote_counts": counts,
        "required": len(votes), "available": len(votes) - missing, "unavailable": missing,
        "vote_proportion": {label: counts[label] / len(votes) for label in CLASSES},
        "weight_mass": {label: math.fsum(weight for vote, weight in zip(votes, weights) if vote == label) for label in CLASSES},
        "score": weighted, "prediction": classify(weighted),
        "majority_disagrees_with_ensemble": majority is not None and majority != classify(weighted),
    }


def complementarity(y_true, baseline, candidate):
    labels, baseline, candidate = list(y_true), list(baseline), list(candidate)
    _require(len(labels) == len(baseline) == len(candidate), "metric_population_mismatch")
    metrics(labels, baseline)
    metrics(labels, candidate)
    result = {name: 0 for name in ("both_correct", "baseline_error_corrected", "new_candidate_error", "both_wrong", "disagreement", "baseline_unavailable", "candidate_unavailable", "both_unavailable")}
    for truth, left, right in zip(labels, baseline, candidate):
        if left is None or right is None:
            result["both_unavailable" if left is None and right is None else "baseline_unavailable" if left is None else "candidate_unavailable"] += 1
            continue
        a, b = left == truth, right == truth
        result["both_correct" if a and b else "baseline_error_corrected" if b else "new_candidate_error" if a else "both_wrong"] += 1
        result["disagreement"] += left != right
    return result


def brier_calibration(y_true, scores):
    """Descriptive Brier and ten fixed bins; missing values keep denominator."""
    labels, scores = list(y_true), list(scores)
    _require(len(labels) == len(scores) and all(label in CLASSES for label in labels), "invalid_brier_population")
    bins = [{"lower": index / 10, "upper": (index + 1) / 10, "n": 0,
             "score_sum": 0.0, "afib": 0} for index in range(10)]
    errors = []
    for label, score in zip(labels, scores):
        if not _probability(score):
            continue
        row = bins[min(9, int(score * 10))]
        row["n"] += 1
        row["score_sum"] += score
        row["afib"] += label == "AFIB"
        errors.append((score - (label == "AFIB")) ** 2)
    for row in bins:
        row["mean_score"] = row["score_sum"] / row["n"] if row["n"] else None
        row["observed_afib_fraction"] = row["afib"] / row["n"] if row["n"] else None
    return {"n": len(labels), "available": len(errors), "unavailable": len(labels) - len(errors),
            "brier": math.fsum(errors) / len(errors) if errors else None, "bins": bins,
            "interpretation": "Descriptive; Brier is not exclusively a calibration measure."}
