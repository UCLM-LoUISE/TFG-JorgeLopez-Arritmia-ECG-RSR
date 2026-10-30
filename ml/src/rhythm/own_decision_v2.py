"""Frozen-weight decision policy and development evaluation for own N/AFIB v2.

This module performs no I/O, fits or inference. Python floats are IEEE binary64;
each input logit is converted BEFORE subtraction. Reference labels are accepted
only by the separate evaluation helpers, never by ``decide``.
"""
from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
import hashlib
import json
import math
from numbers import Real
import statistics


POLICY_SCHEMA = "own_nafib_decision_policy/2.0.0"
SELECTION_PROCEDURE = "all_representable_margin_partitions_seed42/2.0.0"
MARGIN_DEFINITION = "float64(logit_AFIB)-float64(logit_N)"
CLASS_ORDER = ["N", "AFIB"]
GOALS = {"macro_f1_min": 0.80, "recall_afib_min": 0.80,
         "specificity_operational_min": 0.95}
_POLICY_FIELDS = {
    "schema", "policy_id", "checkpoint_sha256", "preparation_sha256",
    "population", "service_revision", "class_order", "margin_definition",
    "delta", "delta_hex", "precision", "comparison", "tie",
    "selection_procedure", "sha256",
}


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"invalid_{name}")
    try:
        converted = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"invalid_{name}") from error
    if not math.isfinite(converted):
        raise ValueError(f"nonfinite_{name}")
    return converted


def _identifier(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"invalid_{name}")
    return value


def _digest(value, name):
    if (not isinstance(value, str) or len(value) != 64
            or any(ch not in "0123456789abcdef" for ch in value)):
        raise ValueError(f"invalid_{name}")
    return value


def canonical_policy_content(policy):
    """UTF-8 JSON, sorted keys, no whitespace/NaN; digest field excluded.

    The exact binary64 threshold is additionally encoded by ``float.hex``.
    This is a Python-owned serialization contract, not a JavaScript JSON hash.
    """
    if not isinstance(policy, Mapping):
        raise ValueError("invalid_policy")
    content = {key: value for key, value in policy.items() if key != "sha256"}
    return json.dumps(content, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def policy_sha256(policy):
    return hashlib.sha256(canonical_policy_content(policy)).hexdigest()


def serialize_policy(policy):
    """Canonical complete artifact bytes, no newline; distinct from content hash."""
    checked = validate_policy(policy)
    return json.dumps(checked, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def policy_file_sha256(policy):
    return hashlib.sha256(serialize_policy(policy)).hexdigest()


def create_policy(delta, *, policy_id, checkpoint_sha256, preparation_sha256,
                  population, service_revision,
                  selection_procedure=SELECTION_PROCEDURE):
    """Create a standalone artifact tied to weights, preparation and population."""
    delta = _finite(delta, "delta")
    # Normalize negative zero without losing any partition or decision.
    delta = 0.0 if delta == 0 else delta
    policy = {
        "schema": POLICY_SCHEMA, "policy_id": policy_id,
        "checkpoint_sha256": checkpoint_sha256,
        "preparation_sha256": preparation_sha256, "population": population,
        "service_revision": service_revision, "class_order": CLASS_ORDER.copy(),
        "margin_definition": MARGIN_DEFINITION, "delta": delta,
        "delta_hex": delta.hex(), "precision": "IEEE754_binary64",
        "comparison": ">", "tie": "N",
        "selection_procedure": selection_procedure,
    }
    policy["sha256"] = policy_sha256(policy)
    return validate_policy(policy)


def validate_policy(policy, *, expected_checkpoint_sha256=None,
                    expected_preparation_sha256=None,
                    expected_service_revision=None, expected_policy_sha256=None):
    """Reject malformed, tampered or wrongly bound policies; return a JSON copy."""
    if not isinstance(policy, Mapping) or set(policy) != _POLICY_FIELDS:
        raise ValueError("invalid_policy_schema")
    if (policy["schema"] != POLICY_SCHEMA or policy["class_order"] != CLASS_ORDER
            or policy["margin_definition"] != MARGIN_DEFINITION
            or policy["precision"] != "IEEE754_binary64"
            or policy["comparison"] != ">" or policy["tie"] != "N"):
        raise ValueError("invalid_policy_rule")
    for field in ("policy_id", "service_revision", "selection_procedure"):
        _identifier(policy[field], field)
    for field in ("checkpoint_sha256", "preparation_sha256", "sha256"):
        _digest(policy[field], field)
    delta = _finite(policy["delta"], "delta")
    if policy["delta_hex"] != delta.hex() or (delta == 0 and math.copysign(1, delta) < 0):
        raise ValueError("policy_delta_encoding")
    population = policy["population"]
    if not isinstance(population, Mapping) or not population:
        raise ValueError("invalid_policy_population")
    # The parent preregistration supplies the exact population manifest binding.
    # JSON serialization rejects nonfinite nested metadata and unsupported types.
    if policy_sha256(policy) != policy["sha256"]:
        raise ValueError("policy_hash_mismatch")
    for field, expected in (("checkpoint_sha256", expected_checkpoint_sha256),
                            ("preparation_sha256", expected_preparation_sha256),
                            ("service_revision", expected_service_revision),
                            ("sha256", expected_policy_sha256)):
        if expected is not None and policy[field] != expected:
            raise ValueError(f"policy_binding_mismatch:{field}")
    return json.loads(json.dumps(dict(policy), ensure_ascii=False, allow_nan=False))


def logit_margin(logits):
    """Convert each of exactly two finite logits before binary64 subtraction."""
    if isinstance(logits, (str, bytes, Mapping)):
        raise ValueError("invalid_logits_shape")
    try:
        if len(logits) != 2:
            raise ValueError("invalid_logits_shape")
        normal = _finite(logits[0], "logit_N")
        afib = _finite(logits[1], "logit_AFIB")
    except TypeError as error:
        raise ValueError("invalid_logits_shape") from error
    margin = afib - normal
    if not math.isfinite(margin):
        raise ValueError("nonfinite_margin")
    return margin


def decide(logits, policy):
    """The single reusable serving/evaluation decision implementation."""
    policy = validate_policy(policy)
    margin = logit_margin(logits)
    index = int(margin > policy["delta"])
    label = CLASS_ORDER[index]
    return {"class_index": index, "predicted_class": label,
            "margin": margin, "decision_margin": margin,
            "decision_policy_id": policy["policy_id"],
            "decision_policy_sha256": policy["sha256"],
            "service_revision": policy["service_revision"],
            "decision_certificate": {"rule": "float64_logit_margin_strict_gt",
                                     "margin": margin, "delta": policy["delta"],
                                     "tie": "N", "predicted_class": label}}


def threshold_candidates(margins):
    """Every distinct binary64 decision partition, plus the original zero cut.

    Midpoints are formed without overflowing. Rounding to the right endpoint
    falls back to the left endpoint, as required by strict ``margin > delta``.
    A minimum equal to the most-negative finite float has no finite lower cut;
    reject that unrepresentable all-AFIB case instead of claiming coverage.
    """
    unique = sorted({_finite(value, "margin") for value in margins})
    if not unique:
        raise ValueError("empty_margin_population")
    below = math.nextafter(unique[0], -math.inf)
    if not math.isfinite(below):
        raise ValueError("finite_all_afib_cut_unrepresentable")
    candidates = {below, unique[-1], 0.0}
    for left, right in zip(unique, unique[1:]):
        midpoint = left / 2.0 + right / 2.0
        if not left <= midpoint < right:
            midpoint = left
        candidates.add(midpoint)
    result = sorted(candidates)
    # There are n+1 partitions of n distinct margins. Prove all are represented.
    from bisect import bisect_right
    partitions = {bisect_right(unique, cut) for cut in result}
    if partitions != set(range(len(unique) + 1)):
        raise AssertionError("threshold_partition_coverage")
    return result


def _class(value, *, unavailable=False):
    if value is None and unavailable:
        return None
    if isinstance(value, bool) or not isinstance(value, Real) or value not in (0, 1):
        raise ValueError("invalid_class")
    return int(value)


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def operational_metrics(y_true, predictions):
    """2x3 matrix: rows N/AFIB; columns predicted N/AFIB/unavailable.

    Abstentions remain in class denominators and in each class's operational
    false negatives. They cannot improve operational recall/F1 or TN/N_total.
    """
    actual, predicted = list(y_true), list(predictions)
    if len(actual) != len(predicted) or not actual:
        raise ValueError("invalid_evaluation_population")
    matrix = [[0, 0, 0], [0, 0, 0]]
    for label, prediction in zip(actual, predicted):
        label, prediction = _class(label), _class(prediction, unavailable=True)
        matrix[label][2 if prediction is None else prediction] += 1
    tn, fp, unavailable_n = matrix[0]
    fn, tp, unavailable_afib = matrix[1]
    n_total, afib_total = map(sum, matrix)
    f1_n = _ratio(2 * tn, 2 * tn + fp + fn + unavailable_n)
    f1_afib = _ratio(2 * tp, 2 * tp + fp + fn + unavailable_afib)
    count = len(actual)
    return {
        "matrix": matrix, "row_labels": CLASS_ORDER.copy(),
        "column_labels": ["N", "AFIB", "unavailable"],
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "unavailable_n": unavailable_n, "unavailable_afib": unavailable_afib,
        "n_total": n_total, "afib_total": afib_total, "total": count,
        "available": count - unavailable_n - unavailable_afib,
        "coverage": (count - unavailable_n - unavailable_afib) / count,
        "precision_afib": _ratio(tp, tp + fp),
        "recall_afib": _ratio(tp, afib_total), "recall_n": _ratio(tn, n_total),
        "specificity_binary_available": _ratio(tn, tn + fp),
        "specificity_binary_available_defined": tn + fp > 0,
        "specificity_operational": _ratio(tn, n_total),
        "f1_n": f1_n, "f1_afib": f1_afib, "macro_f1": (f1_n + f1_afib) / 2,
    }


def _exact_metrics(metrics):
    tn, fp, fn, tp = (metrics[key] for key in ("tn", "fp", "fn", "tp"))
    def fraction(numerator, denominator):
        return Fraction(numerator, denominator) if denominator else Fraction(0)
    macro = (fraction(2 * tn, 2 * tn + fp + fn + metrics["unavailable_n"])
             + fraction(2 * tp, 2 * tp + fp + fn + metrics["unavailable_afib"])) / 2
    return macro, fraction(tp, metrics["afib_total"]), fraction(tn, metrics["n_total"])


def meets_goals(metrics):
    macro, recall, specificity = _exact_metrics(metrics)
    return (metrics["n_total"] > 0 and metrics["afib_total"] > 0
            and macro >= Fraction(4, 5) and recall >= Fraction(4, 5)
            and specificity >= Fraction(19, 20))


def select_threshold(rows):
    """Exact rational metric comparisons; all documented tie breaks in order."""
    eligible = [row for row in rows if meets_goals(row["metrics"])]
    if not eligible:
        return None
    def key(row):
        macro, _, specificity = _exact_metrics(row["metrics"])
        delta = _finite(row["delta"], "delta")
        return macro, specificity, -abs(delta), delta
    return max(eligible, key=key)


def sweep_thresholds(y_true, logits_by_row):
    """Full deterministic sweep; an absent logit pair remains unavailable."""
    labels, logits = list(y_true), list(logits_by_row)
    if len(labels) != len(logits) or not labels:
        raise ValueError("invalid_evaluation_population")
    for label in labels:
        _class(label)
    margins = [None if pair is None else logit_margin(pair) for pair in logits]
    available = [margin for margin in margins if margin is not None]
    candidates = threshold_candidates(available) if available else [0.0]
    rows = []
    for delta in candidates:
        predictions = [None if margin is None else int(margin > delta) for margin in margins]
        metrics = operational_metrics(labels, predictions)
        rows.append({"delta": delta, "delta_hex": delta.hex(),
                     "metrics": metrics, "meets_goals": meets_goals(metrics)})
    return {"procedure": SELECTION_PROCEDURE, "goals": GOALS.copy(),
            "candidate_count": len(rows), "available_margin_count": len(available),
            "distinct_margin_count": len(set(available)),
            "rows": rows, "selected": select_threshold(rows)}


def precision_recall_summary(y_true, margins):
    """Grouped-tie PR and stepwise AP (never trapezoidal area).

    Standard AP uses available rows and is named accordingly. Operational AP
    keeps unavailable AFIB in its recall denominator, ending below recall 1.
    Both are reported so missing predictions cannot disappear unnoticed.
    """
    labels, values = list(y_true), list(margins)
    if len(labels) != len(values) or not labels:
        raise ValueError("invalid_evaluation_population")
    labels = [_class(label) for label in labels]
    grouped = {}
    for label, value in zip(labels, values):
        if value is not None:
            margin = _finite(value, "margin")
            grouped.setdefault(margin, [0, 0])[label] += 1
    positive_total = sum(labels)
    positive_available = sum(counts[1] for counts in grouped.values())
    available_count = sum(sum(counts) for counts in grouped.values())
    tp = fp = 0
    ap_numerator = 0.0
    curve = []
    for threshold, counts in sorted(grouped.items(), reverse=True):
        fp += counts[0]
        tp += counts[1]
        precision = _ratio(tp, tp + fp)
        ap_numerator += counts[1] * precision
        curve.append({"inclusive_margin_threshold": threshold,
                      "precision": precision,
                      "recall_available": _ratio(tp, positive_available),
                      "recall_operational": _ratio(tp, positive_total)})
    return {"curve": curve, "definition": "stepwise_recall_weighted_precision_not_trapezoid",
            "average_precision_available": _ratio(ap_numerator, positive_available),
            "average_precision_available_defined": positive_available > 0,
            "average_precision_operational": _ratio(ap_numerator, positive_total),
            "average_precision_operational_defined": positive_total > 0,
            "coverage": available_count / len(labels), "total": len(labels),
            "available": available_count, "positive_total": positive_total,
            "positive_available": positive_available}


def stability_summary(metrics_by_seed):
    """Sample SD (ddof=1) across all three fixed seeds; no seed omission."""
    if set(metrics_by_seed) != {42, 43, 44} or any(
            not isinstance(metrics_by_seed[seed], Mapping) for seed in (42, 43, 44)):
        raise ValueError("incomplete_three_seed_recipe")
    result = {}
    for metric in ("macro_f1", "recall_afib", "specificity_operational"):
        values = [_finite(metrics_by_seed[seed][metric], metric) for seed in (42, 43, 44)]
        result[metric] = {"mean": statistics.mean(values), "std_sample": statistics.stdev(values),
                          "min": min(values), "max": max(values), "range": max(values) - min(values)}
    return {"seeds": [42, 43, 44], "count": 3, "metrics": result}
