"""E5-C: fixed native-class committee; pure arithmetic, no model/data loading."""
from __future__ import annotations

import hashlib
import json
import math

EXPERTS = ("V3", "C2_42", "FCN_42", "TCN")
P = ("108", "118", "209", "203")
Q = ("116", "212", "233", "217")
V3_THRESHOLD = 0.21533401574318606
POLICY_ID = "e5c-native-vote-p-v1"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def metrics(truth, predicted):
    """N/AFIB metrics retaining unavailable decisions in an explicit third column."""
    require(len(truth) == len(predicted) and len(truth) > 0, "metric_population")
    matrix = [[0, 0, 0], [0, 0, 0]]
    for actual, result in zip(truth, predicted):
        require(actual in ("N", "AFIB") and result in ("N", "AFIB", None), "metric_label")
        matrix[("N", "AFIB").index(actual)][("N", "AFIB", None).index(result)] += 1
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    n, a = sum(matrix[0]), sum(matrix[1])
    ratio = lambda numerator, denominator: numerator / denominator if denominator else None
    f1n = ratio(2 * tn, 2 * tn + fp + fn + un)
    f1a = ratio(2 * tp, 2 * tp + fn + fp + ua)
    return {"n": len(truth), "classes": {"N": n, "AFIB": a},
            "matrix": matrix, "TN": tn, "FP": fp, "FN": fn, "TP": tp,
            "unavailable": un + ua, "coverage": (len(truth) - un - ua) / len(truth),
            "macro_f1": (f1n + f1a) / 2 if n and a else None,
            "f1_N": f1n, "f1_AFIB": f1a, "sensitivity_AFIB": ratio(tp, a),
            "specificity_N": ratio(tn, n), "precision_AFIB": ratio(tp, tp + fp),
            "accuracy": (tn + tp) / len(truth)}


def reliability_weights(truth, predictions):
    """One frozen formula; never receives evaluation labels, never searches weights."""
    require(set(predictions) == set(EXPERTS), "expert_population")
    tables = {expert: metrics(truth, predictions[expert]) for expert in EXPERTS}
    require(all(t["macro_f1"] is not None and t["sensitivity_AFIB"] is not None
                and t["coverage"] == 1 for t in tables.values()), "reliability_not_estimable")
    reliability = {expert: tables[expert]["macro_f1"] * tables[expert]["sensitivity_AFIB"]
                   for expert in EXPERTS}
    total = math.fsum(reliability.values())
    require(total > 0, "all_reliabilities_zero")
    return {expert: reliability[expert] / total for expert in EXPERTS}, tables, reliability


def native_vote(expert, scores):
    """Original rules: V3 fsum of three AFIB scores; others argmax, tie N."""
    require(expert in EXPERTS and isinstance(scores, list), "native_expert")
    if expert == "V3":
        require(len(scores) == 3 and all(type(x) in (int, float) and math.isfinite(x)
                and 0 <= x <= 1 for x in scores), "v3_member_scores")
        score = math.fsum(scores) / 3.0
        return score, "AFIB" if score > V3_THRESHOLD else "N"
    require(len(scores) == 2 and all(type(x) in (int, float) and math.isfinite(x)
            and 0 <= x <= 1 for x in scores) and abs(math.fsum(scores) - 1) <= 2e-6,
            "native_scores")
    return scores[1], "AFIB" if scores[1] > scores[0] else "N"


def combine_votes(votes, weights):
    require(set(weights) == set(EXPERTS) and all(type(v) in (int, float)
            and math.isfinite(v) and v >= 0 for v in weights.values())
            and abs(math.fsum(weights.values()) - 1) <= 1e-12, "committee_weights")
    require(set(votes).issubset(EXPERTS) and all(v in ("N", "AFIB", None)
            for v in votes.values()), "committee_votes")
    unavailable = [expert for expert in EXPERTS if votes.get(expert) is None]
    afib = math.fsum(weights[expert] for expert in EXPERTS if votes.get(expert) == "AFIB")
    normal = math.fsum(weights[expert] for expert in EXPERTS if votes.get(expert) == "N")
    opinions = {"N": sum(votes.get(e) == "N" for e in EXPERTS),
                "AFIB": sum(votes.get(e) == "AFIB" for e in EXPERTS),
                "unavailable": len(unavailable)}
    reason = "missing_expert" if unavailable else "exact_tie" if afib == .5 else None
    return {"status": "inconclusive" if reason else "available", "reason": reason,
            "predicted_class": None if reason else "AFIB" if afib > .5 else "N",
            "afib_mass": afib, "n_mass": normal, "opinions": opinions,
            "disagreement": opinions["N"] > 0 and opinions["AFIB"] > 0,
            "unavailable_experts": unavailable,
            "contributions": {e: {"AFIB": weights[e] if votes.get(e) == "AFIB" else 0.0,
                                  "N": weights[e] if votes.get(e) == "N" else 0.0}
                              for e in EXPERTS}}


def validate_cohort(cohort):
    rows = cohort["supports"]
    require(len(rows) == 1154 and len({r["id"] for r in rows}) == 1154,
            "cohort_support_population")
    require({r["participant"] for r in rows} == set(P + Q)
            and sum(r["truth"] == "AFIB" for r in rows) == 135, "cohort_class_population")
    for row in rows:
        rid = row["record_id"]
        require(row["participant"] == rid and row["split"] == "validation"
                and row["dataset"] == "mitbih_original" and row["version"] == "1.0.0"
                and row["fs"] == 360 and row["channel"] == "MLII" and row["unit"] == "mV"
                and type(row["start_tick"]) is int and type(row["end_tick"]) is int
                and row["start_tick"] >= 0 and row["start_tick"] % 3600 == 0
                and row["end_tick"] - row["start_tick"] == 3600
                and row["truth"] in ("N", "AFIB"), "cohort_support_identity")
    ids = {r["id"] for r in rows}
    for expert in EXPERTS:
        require(set(cohort["native_predictions"][expert]) == ids
                and set(cohort["native_scores"][expert]) == ids, "cohort_expert_supports")
        for key in ids:
            score = cohort["native_scores"][expert][key]
            require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1
                    and cohort["native_predictions"][expert][key] in ("N", "AFIB"),
                    "cohort_native_output")
            if expert == "V3":
                actual_score, actual_label = native_vote("V3", cohort["baseline_member_scores"][key])
                require(score == actual_score and cohort["native_predictions"][expert][key] == actual_label,
                        "cohort_v3_native_rule")
    return rows


def evaluate_direction(cohort, fit, evaluation):
    require(set(fit).isdisjoint(evaluation), "fit_evaluation_leakage")
    rows = cohort["supports"]
    adjustment = [r for r in rows if r["participant"] in fit]
    held = [r for r in rows if r["participant"] in evaluation]
    require(adjustment and held and set(fit + evaluation) == {r["participant"] for r in rows},
            "direction_population")
    weights, fit_metrics, reliability = reliability_weights([r["truth"] for r in adjustment],
        {e: [cohort["native_predictions"][e][r["id"]] for r in adjustment] for e in EXPERTS})
    decisions = [dict(id=r["id"], participant=r["participant"], truth=r["truth"],
        **combine_votes({e: cohort["native_predictions"][e][r["id"]] for e in EXPERTS}, weights))
        for r in held]
    table = metrics([r["truth"] for r in held], [r["predicted_class"] for r in decisions])
    individual = {e: metrics([r["truth"] for r in held],
                            [cohort["native_predictions"][e][r["id"]] for r in held]) for e in EXPERTS}
    per_participant = {participant: metrics([r["truth"] for r in decisions if r["participant"] == participant],
         [r["predicted_class"] for r in decisions if r["participant"] == participant]) for participant in evaluation}
    accepted = table["macro_f1"] >= .8 and table["sensitivity_AFIB"] >= .8 and table["FN"] <= individual["V3"]["FN"] and table["coverage"] == 1
    return {"fit_participants": list(fit), "evaluation_participants": list(evaluation),
            "fit_support_ids": [r["id"] for r in adjustment], "evaluation_support_ids": [r["id"] for r in held],
            "weights": weights, "reliability": reliability, "fit_metrics": fit_metrics,
            "metrics": table, "individuals": individual, "per_participant": per_participant,
            "exploratory_criteria_met": accepted, "decisions": decisions}
