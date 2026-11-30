"""Independent, standard-library reconstruction of the E5-B archived campaign.

This module deliberately imports neither the runner nor its arithmetic helpers.
It never deserializes a checkpoint, fits a calibrator, or reads an ECG signal.
Scientific receipts are checked against their input scores, not against another
call to the implementation which originally produced those receipts.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import argparse
import hashlib
import json
import math
from pathlib import Path


SCORE_TOLERANCE = 1e-10
METRIC_TOLERANCE = 1e-12
V3_THRESHOLD = 0.21533401574318606
PARTICIPANTS = frozenset({"108", "116", "118", "203", "209", "212", "217", "233"})
BLOCK_P = frozenset({"108", "118", "209", "203"})
BLOCK_Q = PARTICIPANTS - BLOCK_P
LIMITS = {"calibration": 112, "proportional": 32, "joint_candidate": 2080,
          "base_inference": 0}
CALIBRATOR_PARAMETERS = {"penalty": "l2", "C": 1.0, "fit_intercept": True,
                         "class_weight": None, "solver": "lbfgs", "max_iter": 100,
                         "tol": 1e-6}


class AuditError(ValueError):
    """A receipt cannot be independently reconstructed."""


def insist(condition, reason):
    if not condition:
        raise AuditError(reason)


def finite(value, field="value"):
    insist(type(value) in (int, float) and math.isfinite(value), field + ": nonfinite_or_nonnumeric")
    return float(value)


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def compare(actual, reported, path="root", tolerance=METRIC_TOLERANCE):
    """Recursive strict comparison: no omitted keys, silent nulls, or NaNs."""
    if isinstance(actual, dict):
        insist(isinstance(reported, dict) and actual.keys() == reported.keys(), path + ": keys")
        for key in actual:
            compare(actual[key], reported[key], path + "." + str(key), tolerance)
    elif isinstance(actual, (list, tuple)):
        insist(isinstance(reported, (list, tuple)) and len(actual) == len(reported), path + ": length")
        for index, (left, right) in enumerate(zip(actual, reported)):
            compare(left, right, path + f"[{index}]", tolerance)
    elif type(actual) is float:
        insist(type(reported) in (int, float) and math.isfinite(reported)
               and abs(actual - reported) <= tolerance, path + ": numeric_disagreement")
    else:
        insist(type(actual) is type(reported) and actual == reported, path + ": disagreement")


def calibrated_score(native, kind, coefficient, intercept):
    """Reconstruct a serialized sigmoid, with no sklearn or model dependency."""
    value = finite(native, "native_score")
    slope, offset = finite(coefficient, "coefficient"), finite(intercept, "intercept")
    if kind == "afib_score":
        insist(0 <= value <= 1, "native_score: out_of_range")
        clipped = min(1 - 1e-6, max(1e-6, value))
        predictor = math.log(clipped / (1 - clipped))
    elif kind == "margin":
        predictor = value
    else:
        raise AuditError("incompatible_score_kind")
    linear = slope * predictor + offset
    insist(math.isfinite(linear), "sigmoid_linear_nonfinite")
    if linear >= 0:
        return 1 / (1 + math.exp(-linear))
    exponential = math.exp(linear)
    return exponential / (1 + exponential)


def aggregate(scores, weights):
    """Missing required members fail even when their effective weight is zero."""
    insist(len(scores) == len(weights) and len(scores) > 0, "aggregate_dimension")
    weights = [finite(weight, "weight") for weight in weights]
    insist(all(weight >= 0 for weight in weights), "negative_weight")
    insist(abs(math.fsum(weights) - 1) <= METRIC_TOLERANCE, "weights_do_not_sum_one")
    if any(score is None for score in scores):
        return None, None
    scores = [finite(score, "transformed_score") for score in scores]
    insist(all(0 <= score <= 1 for score in scores), "transformed_score_out_of_range")
    total = math.fsum(score * weight for score, weight in zip(scores, weights))
    return total, "AFIB" if total > .5 else "N"


def original_v3(c1_scores):
    insist(len(c1_scores) == 3, "v3_requires_three_c1")
    if any(score is None for score in c1_scores):
        return None, None
    values = [finite(score, "v3_member_score") for score in c1_scores]
    insist(all(0 <= score <= 1 for score in values), "v3_member_score_out_of_range")
    value = math.fsum(values) / 3
    return value, "AFIB" if value > V3_THRESHOLD else "N"


def reconstruct_metrics(truth, predicted, scores=None):
    insist(len(truth) == len(predicted), "metrics_dimension")
    insist(all(label in ("N", "AFIB") for label in truth), "nonbinary_reference")
    insist(all(label in ("N", "AFIB", None) for label in predicted), "invalid_prediction")
    table = [[0, 0, 0], [0, 0, 0]]
    for label, prediction in zip(truth, predicted):
        table[int(label == "AFIB")][2 if prediction is None else int(prediction == "AFIB")] += 1
    tn, fp, missing_n = table[0]
    fn, tp, missing_a = table[1]
    normal, afib = sum(table[0]), sum(table[1])
    total = normal + afib
    safe_ratio = lambda numerator, denominator: numerator / denominator if denominator else None
    f1_n = safe_ratio(2 * tn, 2 * tn + fp + fn + missing_n) if normal else None
    f1_a = safe_ratio(2 * tp, 2 * tp + fp + fn + missing_a) if afib else None
    result = {"n": total, "matrix": table, "TN": tn, "FP": fp, "FN": fn, "TP": tp,
              "reference_support": {"N": normal, "AFIB": afib},
              "answered": total - missing_n - missing_a,
              "unavailable": missing_n + missing_a,
              "unavailable_N": missing_n, "unavailable_AFIB": missing_a,
              "coverage": safe_ratio(total - missing_n - missing_a, total),
              "f1_N": f1_n, "f1_AFIB": f1_a,
              "macro_f1": (f1_n + f1_a) / 2 if normal and afib else None,
              "sensitivity_AFIB": safe_ratio(tp, afib),
              "specificity": safe_ratio(tn, normal), "precision_AFIB": safe_ratio(tp, tp + fp)}
    if scores is not None:
        insist(len(scores) == total, "brier_dimension")
        usable = [(finite(score), int(label == "AFIB")) for label, score in zip(truth, scores)
                  if score is not None]
        insist(all(0 <= score <= 1 for score, _ in usable), "brier_out_of_range")
        result["brier_n"] = len(usable)
        result["brier"] = safe_ratio(math.fsum((score - label) ** 2 for score, label in usable), len(usable))
    exact = ((Fraction(2 * tn, 2 * tn + fp + fn + missing_n)
              + Fraction(2 * tp, 2 * tp + fp + fn + missing_a)) / 2) if normal and afib else None
    result["macro_f1"] = float(exact) if exact is not None else None
    result["macro_f1_exact"] = [exact.numerator, exact.denominator] if exact is not None else None
    return result


def reconstruct_complementarity(truth, baseline, predicted):
    insist(len(truth) == len(baseline) == len(predicted), "complementarity_dimension")
    output = dict.fromkeys(("both_correct", "baseline_error_corrected", "new_candidate_error",
                            "both_wrong", "disagreement", "baseline_unavailable",
                            "candidate_unavailable", "both_unavailable"), 0)
    for reference, original, candidate in zip(truth, baseline, predicted):
        insist(reference in ("N", "AFIB") and original in ("N", "AFIB", None)
               and candidate in ("N", "AFIB", None), "complementarity_label")
        if original is None or candidate is None:
            key = "both_unavailable" if original is candidate else (
                "baseline_unavailable" if original is None else "candidate_unavailable")
        elif original == reference:
            key = "both_correct" if candidate == reference else "new_candidate_error"
        else:
            key = "baseline_error_corrected" if candidate == reference else "both_wrong"
        output[key] += 1
        if original is not None and candidate is not None:
            output["disagreement"] += original != candidate
    return output


def proportional_weights(truth, block_scores):
    qualities = []
    for scores in block_scores:
        _, labels = zip(*(aggregate([score], [1.]) for score in scores))
        value = reconstruct_metrics(truth, labels)["macro_f1"]
        if value is None:
            return None
        qualities.append(value)
    denominator = math.fsum(qualities)
    return [quality / denominator for quality in qualities] if denominator else None


def finite_grid(level, count, proportional):
    """Independent prospective list, retaining duplicates and invalid vectors."""
    insist(level in ("A", "B", "C_flat", "C_hier") and count >= 2, "unknown_grid")
    if level == "A":
        insist(count == 2, "level_a_dimension")
        return [(f"a:{index}", [float(Fraction(10 - index, 10)), float(Fraction(index, 10))])
                for index in range(11)]
    uniform = [1 / count] * count
    rows = [("uniform", uniform), ("proportional", proportional)]
    for index in range(count):
        rows.append((f"vertex:{index}", [float(i == index) for i in range(count)]))
    for base_name, base in (("uniform", uniform), ("proportional", proportional)):
        for ratio in (.25, .5, .75):
            for index in range(count):
                rows.append((f"blend:{base_name}:{ratio}:{index}",
                             None if base is None else
                             [(1 - ratio) * weight + ratio * (i == index) for i, weight in enumerate(base)]))
    for base_name, base in (("uniform", uniform), ("proportional", proportional)):
        for index in range(count):
            remainder = None if base is None else math.fsum(weight for i, weight in enumerate(base) if i != index)
            rows.append((f"remove:{base_name}:{index}",
                         [0. if i == index else weight / remainder for i, weight in enumerate(base)]
                         if remainder else None))
    insist(len(rows) == 9 * count + 2, "grid_size")
    return rows


def exact_rank(matrix, weights):
    """Rank using counts, never a floating epsilon or evaluation labels."""
    insist(len(matrix) == 2 and all(len(row) == 3 for row in matrix), "rank_matrix")
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    insist(sum(matrix[0]) and sum(matrix[1]), "rank_requires_both_classes")
    f1_n = Fraction(2 * tn, 2 * tn + fp + fn + un)
    f1_a = Fraction(2 * tp, 2 * tp + fp + fn + ua)
    return ((f1_n + f1_a) / 2, -fn, -fp, -sum(weight > 0 for weight in weights), tuple(weights))


def _participant(value):
    return value.removeprefix("mitdb_subject_")


def _metrics_check(truth, decisions, scores, reported, path):
    rebuilt = reconstruct_metrics(truth, decisions, scores)
    insist(isinstance(reported, dict), path + ": missing_metrics")
    # The API may include descriptive row/column labels as well as numeric fields.
    rebuilt.update(row_order=["N", "AFIB"], column_order=["N", "AFIB", "unavailable"])
    required = {"matrix", "macro_f1", "coverage", "FP", "FN"}
    insist(required <= reported.keys(), path + ": required_metrics_absent")
    for name, value in reported.items():
        insist(name in rebuilt, path + ": unknown_metric:" + name)
        compare(rebuilt[name], value, path + "." + name)
    return rebuilt


def _validate_cohort(manifest, cohort, strict_population):
    insist(manifest.get("schema") == "e5b_protocol/1", "protocol_schema")
    supports = cohort["supports"]
    ids = [item["id"] for item in supports]
    insist(len(set(ids)) == len(ids), "duplicate_support")
    insist(ids, "empty_cohort")
    physical = set()
    for item in supports:
        record = item["record_id"]
        insist(record in PARTICIPANTS and _participant(item["participant"]) == record, "unauthorized_participant")
        insist(item["dataset"] == "mitbih_original" and item["version"] == "1.0.0"
               and item["split"] == "validation", "reserved_or_wrong_dataset")
        insist(item["channel"] == "MLII" and item["unit"] == "mV" and item["fs"] == 360,
               "support_profile")
        insist(type(item["start_tick"]) is int and type(item["end_tick"]) is int
               and item["start_tick"] >= 0 and item["end_tick"] - item["start_tick"] == 3600,
               "support_duration")
        insist(item["source_ref"] and item["clock_id"], "missing_source_clock")
        if strict_population:
            insist(item["source_ref"] == f"mitbih_original/1.0.0/{record}/MLII"
                   and item["clock_id"] == f"mitbih_original/1.0.0/{record}/source-index", "source_clock_identity")
        insist(item["truth"] in ("N", "AFIB"), "nonbinary_reference")
        key = tuple(item[name] for name in ("dataset", "version", "record_id", "participant", "split",
                                            "channel", "unit", "fs", "clock_id", "start_tick", "end_tick"))
        insist(key not in physical, "duplicate_physical_support")
        physical.add(key)
    people = sorted({_participant(row["participant"]) for row in supports})
    composition = dict(Counter(row["truth"] for row in supports))
    if strict_population:
        insist(len(ids) == 1154 and composition == {"N": 1019, "AFIB": 135}, "frozen_population_counts")
        insist(set(people) == PARTICIPANTS, "frozen_participant_counts")
        compare({"n": len(ids), "classes": composition, "participants": people},
                manifest["population"], "manifest.population")
    experts = manifest["experts"]
    expected = {f"{family}_{seed}" for family in ("C1", "C2", "FCN") for seed in (42, 43, 44)}
    expected.update({"TCN", "TST", "SVM", "LGBM"})
    insist(set(experts) == expected | {"V3"}, "frozen_expert_set")
    hashes = []
    for expert, info in experts.items():
        insist(info["id"] == expert and info["preparation"], "expert_identity")
        insist(info["score_kind"] == ("margin" if expert == "SVM" else "afib_score"), "expert_score_semantics")
        if strict_population:
            insist(info["class_order"] == ["N", "AFIB"] and info["campaign_state"] in (
                "COMPLETED", "ISSUE123_COMPLETED_LOCAL", "HISTORICAL_EXPORT_PRESENT"), "expert_admission")
            insist(not {_participant(p) for p in info["training_participants"]}.intersection(PARTICIPANTS),
                   "base_training_leakage")
        for digest in info["checkpoint_hashes"]:
            insist(isinstance(digest, str) and len(digest) == 64
                   and all(char in "0123456789abcdef" for char in digest), "checkpoint_sha256")
        if expert != "V3":
            insist(len(info["checkpoint_hashes"]) == 1, "one_checkpoint_per_leaf")
            hashes.extend(info["checkpoint_hashes"])
        insist(set(cohort["native_scores"][expert]) == set(ids)
               and set(cohort["native_predictions"][expert]) == set(ids), "expert_population_mismatch")
        for sid in ids:
            score = finite(cohort["native_scores"][expert][sid], "native_score")
            if info["score_kind"] == "afib_score":
                insist(0 <= score <= 1, "native_score_out_of_range")
            insist(cohort["native_predictions"][expert][sid] in ("N", "AFIB"), "missing_historical_prediction")
    insist(len(hashes) == 13 and len(set(hashes)) == 13, "duplicate_checkpoint_vote")
    insist(experts["V3"]["checkpoint_hashes"] == [experts[f"C1_{seed}"]["checkpoint_hashes"][0]
                                                for seed in (42, 43, 44)], "v3_members_mismatch")
    for sid in ids:
        # Operational V3 was archived on CPU; individual C1 scores may originate
        # from the historical GPU campaign. Do not invent bitwise CPU/GPU parity.
        if "baseline_member_scores" in cohort:
            members = cohort["baseline_member_scores"][sid]
        else:
            insist(not strict_population, "v3_original_members_missing")
            members = [cohort["native_scores"][f"C1_{seed}"][sid] for seed in (42, 43, 44)]
        score, decision = original_v3(members)
        compare(score, cohort["native_scores"]["V3"][sid], "v3.native_score", SCORE_TOLERANCE)
        compare(decision, cohort["native_predictions"]["V3"][sid], "v3.historical_decision")
    return {row["id"]: row for row in supports}, people, composition


def _validate_sets(manifest):
    expected_leaves = {
        "A": {"V3", "C2_42"},
        "B": {"V3", "C2_42", "FCN_42", "TCN", "TST", "SVM", "LGBM"},
        "C_flat": set(manifest["experts"]) - {"V3"},
        "C_hier": set(manifest["experts"]) - {"V3"},
    }
    insist(set(manifest["sets"]) == set(expected_leaves), "frozen_levels")
    for level, expected in expected_leaves.items():
        blocks = manifest["sets"][level]["blocks"]
        if "block_order" in manifest["sets"][level]:
            order = manifest["sets"][level]["block_order"]
            insist(len(order) == len(blocks) and set(order) == set(blocks), "block_order")
        members = [member for block in blocks.values() for member in block]
        insist(set(members) == expected and len(members) == len(expected), "set_members:" + level)
        insist(len(blocks) == {"A": 2, "B": 7, "C_flat": 13, "C_hier": 7}[level], "block_count:" + level)
        if level == "C_hier":
            families = set()
            for block in blocks.values():
                family = {manifest["experts"][member]["family"] for member in block}
                insist(len(family) == 1 and not families.intersection(family), "family_grouping")
                families.update(family)
        else:
            insist(all(len(block) == 1 for block in blocks.values()), "flat_structure")


def _validate_repetitions(manifest):
    repeats = manifest["repetitions"]
    if isinstance(repeats, dict):
        repeats = list(repeats.values())
    output = {}
    for repeat in repeats:
        rid = repeat["id"]
        insist(rid not in output, "duplicate_repetition")
        fit = {_participant(value) for value in repeat["fit_participants"]}
        evaluation = {_participant(value) for value in repeat["evaluation_participants"]}
        insist(not fit.intersection(evaluation), "participant_leakage")
        insist(evaluation in (BLOCK_P, BLOCK_Q), "evaluation_block")
        original_fit = BLOCK_Q if evaluation == BLOCK_P else BLOCK_P
        insist(fit <= original_fit and len(original_fit - fit) <= 1, "fit_block")
        expected_status = "ready" if fit.intersection({"203", "217"}) else "not_estimable"
        insist(repeat["status"] == expected_status, "repetition_estimability")
        output[rid] = repeat
    insist(len(output) == 10, "repetition_count")
    # Two principal repetitions plus every one-participant adjustment exclusion.
    for evaluation in (BLOCK_P, BLOCK_Q):
        original_fit = BLOCK_Q if evaluation == BLOCK_P else BLOCK_P
        observed = [frozenset(_participant(p) for p in row["fit_participants"])
                    for row in output.values()
                    if {_participant(p) for p in row["evaluation_participants"]} == evaluation]
        expected = [original_fit] + [original_fit - {person} for person in original_fit]
        insist(set(observed) == set(expected) and len(observed) == 5, "missing_or_duplicate_sensitivity")
    return output


def _validate_calibrators(manifest, cohort, support_map, calibrators, repetitions):
    completed, failed = 0, 0
    seen_fit = set()
    for cid, calibration in calibrators.items():
        insist(calibration["id"] == cid, "calibrator_id")
        expert = calibration["expert"]
        insist(expert in manifest["experts"], "calibrator_expert")
        fit_people = {_participant(p) for p in calibration["fit_participants"]}
        fit_key = expert, tuple(sorted(fit_people))
        insist(fit_key not in seen_fit, "duplicate_calibrator_fit")
        seen_fit.add(fit_key)
        allowed_fit = [{_participant(p) for p in rep["fit_participants"]} for rep in repetitions.values()]
        insist(fit_people in allowed_fit, "calibrator_unknown_population")
        expected_ids = {sid for sid, row in support_map.items() if _participant(row["participant"]) in fit_people}
        insist(set(calibration["fit_support_ids"]) == expected_ids
               and len(calibration["fit_support_ids"]) == len(expected_ids), "calibrator_fit_supports")
        available_classes = {support_map[sid]["truth"] for sid in expected_ids}
        insist(calibration["kind"] == manifest["experts"][expert]["score_kind"], "calibrator_transform")
        compare(CALIBRATOR_PARAMETERS, calibration["parameters"], "calibrator.parameters")
        insist(calibration["clip"] == (1e-6 if calibration["kind"] == "afib_score" else None), "calibrator_clip")
        insist(calibration["n"] == len(expected_ids), "calibrator_fit_n")
        compare(dict(Counter(support_map[sid]["truth"] for sid in expected_ids)),
                {key: value for key, value in calibration["class_counts"].items() if value}, "calibrator.classes_count")
        if calibration["status"] == "completed":
            completed += 1
            insist(available_classes == {"N", "AFIB"}, "calibrator_without_both_classes")
            insist(calibration["classes"] == ["N", "AFIB"], "calibrator_class_order")
            coefficient = finite(calibration["coef"], "calibrator_coef")
            finite(calibration["intercept"], "calibrator_intercept")
            insist(calibration["negative_slope"] is (coefficient < 0), "negative_slope_not_disclosed")
            n_iter = calibration["n_iter"]
            if isinstance(n_iter, list):
                insist(len(n_iter) == 1, "calibrator_iterations")
                n_iter = n_iter[0]
            insist(type(n_iter) is int and 0 < n_iter <= 100, "calibrator_iterations")
        else:
            insist(calibration["status"] in ("not_estimable", "failed")
                   and (calibration.get("error") or calibration.get("reason")),
                   "calibrator_unexplained_failure")
            failed += 1
    insist(len(calibrators) <= 140 and completed <= 112, "calibrator_budget")
    return {"completed": completed, "not_estimable_or_failed": failed}


def _block_scores(ids, blocks, calibrator_ids, calibrators, cohort, fit_people):
    flat = [expert for members in blocks.values() for expert in members]
    insist(len(flat) == len(set(flat)) and set(calibrator_ids) == set(flat), "duplicate_or_missing_member")
    by_expert = {}
    for expert in flat:
        calibration = calibrators[calibrator_ids[expert]]
        insist(calibration["expert"] == expert and {_participant(p) for p in calibration["fit_participants"]}
               == fit_people, "calibrator_population_or_expert")
        by_expert[expert] = [calibrated_score(cohort["native_scores"][expert][sid], calibration["kind"],
                                            calibration["coef"], calibration["intercept"])
                             for sid in ids] if calibration["status"] == "completed" else [None] * len(ids)
    output = []
    for members in blocks.values():
        block = []
        for index in range(len(ids)):
            scores = [by_expert[expert][index] for expert in members]
            block.append(math.fsum(scores) / len(scores) if all(score is not None for score in scores) else None)
        output.append(block)
    return output


def _predictions(block_scores, weights):
    if weights is None:
        return [None] * len(block_scores[0]), [None] * len(block_scores[0])
    values = [aggregate(row, weights) for row in zip(*block_scores)]
    return [row[0] for row in values], [row[1] for row in values]


def audit_campaign(manifest, cohort, calibrators, evaluations, ledger, candidates=None,
                   *, strict_population=True, repo_root=None):
    """Reconstruct sealed scores, calibrators, levels, matrices and accounting.

    ``strict_population=False`` exists only for small artificial regression
    fixtures. Production callers and the command-line entry point use True.
    """
    if strict_population:
        insist(manifest["cohort_hash"] == canonical_hash(cohort), "cohort_hash")
        compare({"calibrator": 112, "proportional": 32, "candidate": 2080}, manifest["budgets"], "frozen.budgets")
        compare(CALIBRATOR_PARAMETERS, manifest["calibration"], "frozen.calibration")
        compare({"scores": SCORE_TOLERANCE, "metrics": METRIC_TOLERANCE}, manifest["tolerances"], "frozen.tolerances")
        insist(manifest["base_inferences"] == 0 and manifest["rules"]["cutoff"] == .5
               and manifest["rules"]["operator"] == ">" and manifest["rules"]["tie"] == "N", "frozen.rules")
    support_map, participants, composition = _validate_cohort(manifest, cohort, strict_population)
    _validate_sets(manifest)
    repetitions = _validate_repetitions(manifest)
    calibration_counts = _validate_calibrators(manifest, cohort, support_map, calibrators, repetitions)
    evaluation_ids = set()
    scored = 0
    for result in evaluations:
        insist(result["id"] not in evaluation_ids, "duplicate_evaluation")
        evaluation_ids.add(result["id"])
        repetition = repetitions[result["rep_id"]]
        fit_people = {_participant(p) for p in repetition["fit_participants"]}
        evaluation_people = {_participant(p) for p in repetition["evaluation_participants"]}
        insist({_participant(p) for p in result["fit_participants"]} == fit_people
               and {_participant(p) for p in result["evaluation_participants"]} == evaluation_people,
               "evaluation_population")
        ids = result["ids"]
        expected_ids = {sid for sid, row in support_map.items() if _participant(row["participant"]) in evaluation_people}
        insist(set(ids) == expected_ids and len(ids) == len(expected_ids), "evaluation_supports")
        blocks = result["blocks"]
        level = result["level"]
        if level in manifest["sets"]:
            compare(manifest["sets"][level]["blocks"], blocks, "evaluation.blocks")
            order = manifest["sets"][level].get("block_order", list(blocks))
            if "block_order" in result:
                compare(order, result["block_order"], "evaluation.block_order")
            blocks = {name: blocks[name] for name in order}
        scores = _block_scores(ids, blocks, result["calibrator_ids"], calibrators, cohort, fit_people)
        rebuilt_scores, decisions = _predictions(scores, result["weights"])
        compare(rebuilt_scores, result["reported_scores"], "evaluation.scores", SCORE_TOLERANCE)
        compare(decisions, result["decisions"], "evaluation.decisions")
        if result["status"] == "completed":
            insist(all(value is not None for value in rebuilt_scores), "completed_result_unavailable")
        else:
            insist(result["status"] == "not_estimable" and any(value is None for value in rebuilt_scores),
                   "invalid_result_status")
        truth = [support_map[sid]["truth"] for sid in ids]
        _metrics_check(truth, decisions, rebuilt_scores, result["metrics"], "evaluation.metrics")
        baseline = [cohort["native_predictions"]["V3"][sid] for sid in ids]
        compare(reconstruct_complementarity(truth, baseline, decisions), result["complementarity"], "complementarity")
        per_participant = result["per_participant"]
        insist({_participant(p) for p in per_participant} == evaluation_people, "participant_metrics_missing")
        for person, reported in per_participant.items():
            positions = [index for index, sid in enumerate(ids) if _participant(support_map[sid]["participant"]) == _participant(person)]
            _metrics_check([truth[index] for index in positions], [decisions[index] for index in positions],
                           [rebuilt_scores[index] for index in positions], reported, "participant." + person)
        fit_ids = [sid for sid, row in support_map.items() if _participant(row["participant"]) in fit_people]
        fit_truth = [support_map[sid]["truth"] for sid in fit_ids]
        fit_scores = _block_scores(fit_ids, blocks, result["calibrator_ids"], calibrators, cohort, fit_people)
        all_calibrators_available = all(calibrators[cid]["status"] == "completed" for cid in result["calibrator_ids"].values())
        if result["method"] == "uniform":
            compare([1 / len(blocks)] * len(blocks) if all_calibrators_available else None,
                    result["weights"], "uniform_weights")
        elif result["method"] in ("proportional", "macro_f1"):
            compare(proportional_weights(fit_truth, fit_scores) if all_calibrators_available else None,
                    result["weights"], "proportional_weights")
        elif result["method"] == "joint":
            expected_grid = finite_grid(level, len(blocks), proportional_weights(fit_truth, fit_scores))
            ranking = []
            for _, weights in expected_grid:
                if weights is None:
                    continue
                _, fit_decisions = _predictions(fit_scores, weights)
                matrix = reconstruct_metrics(fit_truth, fit_decisions)["matrix"]
                if all(sum(row) for row in matrix) and all(value is not None for block in fit_scores for value in block):
                    ranking.append((exact_rank(matrix, weights), weights))
            winner = max(ranking, key=lambda item: item[0])[1] if ranking else None
            compare(winner, result["weights"], "joint_selected_on_fit")
        elif result["method"] not in ("individual", "individual_calibrated", "c1_calibrated_mean"):
            raise AuditError("unknown_weight_method")
        scored += len(ids)
    candidate_check = audit_candidates(manifest, cohort, support_map, calibrators, evaluations, candidates,
                                       require_complete=strict_population)
    counts = audit_ledger(ledger)
    if all("inputs" in job.get("metadata", {}) for job in ledger):
        linkage = audit_artifact_linkage(manifest, cohort, calibrators, evaluations, candidates, ledger)
    else:
        insist(not strict_population, "durable_inputs_missing")
        linkage = {"status": "artificial_fixture_without_durable_inputs"}
    if repo_root is not None:
        verified_sources = verify_source_hashes(manifest["source_hashes"], repo_root)
        if "code_hashes" in manifest:
            verify_source_hashes(manifest["code_hashes"], repo_root)
    else:
        verified_sources = None
    return {"schema": "e5b_independent_audit/1", "status": "passed", "population": len(support_map),
            "participants": participants, "composition": composition, "unique_checkpoints": 13,
            "calibrators": calibration_counts, "evaluations": len(evaluation_ids),
            "reconstructed_decisions": scored, "ledger": counts,
            "candidate_reconstruction": candidate_check,
            "artifact_linkage": linkage,
            "source_hashes_verified": verified_sources,
            "tolerances": {"score": SCORE_TOLERANCE, "metric": METRIC_TOLERANCE},
            "trained_models_loaded": 0, "new_calibrations": 0}


def audit_candidates(manifest, cohort, support_map, calibrators, evaluations, candidates,
                     *, require_complete=True):
    """Check every planned candidate, including duplicate/invalid provenance."""
    if candidates is None:
        insist(not require_complete, "candidate_receipts_required")
        return {"status": "artificial_fixture_without_candidate_archive"}
    repeats = manifest["repetitions"]
    if isinstance(repeats, dict):
        repeats = list(repeats.values())
    complete, evaluated, duplicate, invalid = 0, 0, 0, 0
    expected_groups = set()
    for rep in repeats:
        if rep["status"] != "ready":
            continue
        fit_people = {_participant(p) for p in rep["fit_participants"]}
        ids = [sid for sid, row in support_map.items() if _participant(row["participant"]) in fit_people]
        truth = [support_map[sid]["truth"] for sid in ids]
        for level, spec in manifest["sets"].items():
            expected_groups.add((rep["id"], level))
            entries = candidates[rep["id"]][level]
            related = [row for row in evaluations if row["rep_id"] == rep["id"] and row["level"] == level]
            insist({"proportional" if row["method"] == "macro_f1" else row["method"] for row in related}
                   == {"uniform", "proportional", "joint"}
                   and len(related) == 3, "missing_level_method_evaluation")
            blocks = {name: spec["blocks"][name] for name in spec.get("block_order", list(spec["blocks"]))}
            block_scores = _block_scores(ids, blocks, related[0]["calibrator_ids"], calibrators, cohort, fit_people)
            if any(calibrators[cid]["status"] != "completed" for cid in related[0]["calibrator_ids"].values()):
                insist(entries == [] and all(row["status"] == "not_estimable" and row["weights"] is None
                                            for row in related), "failed_calibrator_has_candidate_search")
                complete += 1
                continue
            planned = finite_grid(level, len(spec["blocks"]), proportional_weights(truth, block_scores))
            insist(len(entries) == len(planned), "candidate_grid_size")
            by_id, seen_weights = {}, {}
            expected_remaining = [weights for _, weights in planned]
            for entry in entries:
                identifier = entry["id"]
                insist(identifier not in by_id and isinstance(entry.get("formula"), str), "candidate_identity")
                weights = entry["weights"]
                match = None
                for index, expected in enumerate(expected_remaining):
                    if expected is None and weights is None:
                        match = index
                        break
                    if (expected is not None and weights is not None and len(expected) == len(weights)
                            and all(abs(left - right) <= METRIC_TOLERANCE for left, right in zip(expected, weights))):
                        match = index
                        break
                insist(match is not None, "candidate_not_in_frozen_grid")
                expected_remaining.pop(match)
                if weights is None:
                    insist(entry["status"] == "invalid" and entry.get("reason"), "invalid_candidate_not_explained")
                    insist(entry.get("metrics") is None, "invented_invalid_candidate_metrics")
                    invalid += 1
                else:
                    key = tuple(weights)
                    if key in seen_weights:
                        insist(entry["status"] == "duplicate" and entry.get("duplicate_of") == seen_weights[key],
                               "duplicate_candidate_not_accredited")
                        duplicate += 1
                    else:
                        insist(entry["status"] == "valid" and entry.get("duplicate_of") is None,
                               "candidate_status")
                        seen_weights[key] = identifier
                        values, labels = _predictions(block_scores, weights)
                        _metrics_check(truth, labels, values, entry["metrics"], "candidate." + identifier)
                        evaluated += 1
                by_id[identifier] = entry
            insist(not expected_remaining, "missing_planned_candidate")
            complete += 1
    found_groups = {(rep, level) for rep, levels in candidates.items() for level in levels}
    insist(found_groups == expected_groups, "unexpected_candidate_group")
    insist(evaluated <= 2080, "candidate_budget")
    return {"status": "passed", "groups": complete, "evaluated": evaluated,
            "duplicate": duplicate, "invalid": invalid}


def audit_ledger(jobs):
    insist(isinstance(jobs, list), "ledger_jobs_required")
    counts = {"calibrator": 0, "proportional": 0, "candidate": 0}
    states = Counter()
    seen = set()
    for job in jobs:
        insist(job["id"] not in seen, "duplicate_ledger_job")
        seen.add(job["id"])
        kind = job["kind"]
        insist(kind in counts, "unauthorized_job_kind")
        insist(job["status"] in ("completed", "failed", "reserved"), "ledger_status")
        insist(type(job["cost"]) is int and job["cost"] == 1, "ledger_cost")
        for field in ("input_hash",):
            value = job[field]
            insist(isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
                   "ledger_digest:" + field)
        if job["status"] == "completed":
            insist(job.get("result") is not None and job.get("result_hash") == canonical_hash(job["result"]),
                   "ledger_result_hash")
        if "inputs" in job.get("metadata", {}):
            insist(canonical_hash(job["metadata"]["inputs"]) == job["input_hash"], "ledger_input_hash")
        if job["status"] == "failed":
            insist(job.get("error"), "ledger_failed_without_error")
        counts[kind] += job["cost"]
        states[job["status"]] += 1
    insist(counts["calibrator"] <= 112 and counts["proportional"] <= 32 and counts["candidate"] <= 2080,
           "ledger_budget_exceeded")
    insist(states["reserved"] == 0, "ledger_incomplete_reserved_jobs")
    return {"reserved_consumption": counts, "states": dict(states), "jobs": len(jobs)}


def audit_artifact_linkage(manifest, cohort, calibrators, evaluations, candidates, ledger):
    """Cross-check durable jobs against the independently reconstructed output."""
    jobs = {row["id"]: row for row in ledger}
    fit_jobs = {key: row for key, row in jobs.items() if row["kind"] == "calibrator"}
    insist(set(fit_jobs) == set(calibrators), "ledger_calibrator_inventory")
    supports = {row["id"]: row for row in cohort["supports"]}
    for cid, calibration in calibrators.items():
        job = fit_jobs[cid]
        metadata = job["metadata"]
        inputs = metadata["inputs"]
        expert = calibration["expert"]
        insist(metadata["expert"] == expert and metadata["rep_id"] + "/" + expert == cid, "ledger_calibrator_identity")
        ids = calibration["fit_support_ids"]
        expected = {"scores": [cohort["native_scores"][expert][sid] for sid in ids],
                    "labels": [supports[sid]["truth"] for sid in ids], "ids": ids,
                    "expert": expert, "kind": calibration["kind"], "parameters": CALIBRATOR_PARAMETERS}
        compare(expected, inputs, "ledger.calibrator.inputs", SCORE_TOLERANCE)
        if job["result"] is not None:
            for field, value in job["result"].items():
                insist(field in calibration, "calibrator_result_field_missing")
                compare(value, calibration[field], "ledger.calibrator.result." + field, SCORE_TOLERANCE)
    candidate_jobs = [row for row in ledger if row["kind"] == "candidate"]
    seen_candidates = set()
    for job in candidate_jobs:
        meta = job["metadata"]
        identity = meta["rep_id"], meta["level"], meta["candidate_id"]
        insist(identity not in seen_candidates, "candidate_job_repeated")
        seen_candidates.add(identity)
        rows = candidates[identity[0]][identity[1]]
        matched = [row for row in rows if row["id"] == identity[2]]
        insist(len(matched) == 1 and matched[0]["status"] in ("valid", "failed"), "ledger_candidate_inventory")
        row = matched[0]
        if job["status"] == "completed":
            compare(row["metrics"], job["result"]["metrics"], "ledger.candidate.metrics")
        inputs = meta["inputs"]
        compare(row["weights"], inputs["weights"], "ledger.candidate.weights")
        compare(manifest["sets"][identity[1]]["blocks"], inputs["blocks"], "ledger.candidate.blocks")
        required = {expert for members in inputs["blocks"].values() for expert in members}
        insist(set(inputs["calibrator_hashes"]) == required, "candidate_calibrator_hash_inventory")
        for expert in required:
            insist(inputs["calibrator_hashes"][expert] == canonical_hash(calibrators[identity[0] + "/" + expert]),
                   "candidate_calibrator_hash")
    if candidates is not None:
        expected_candidates = {(rep, level, row["id"]) for rep, groups in candidates.items()
                               for level, rows in groups.items() for row in rows
                               if row["status"] in ("valid", "failed")}
        insist(seen_candidates == expected_candidates, "candidate_budget_output_mismatch")
    proportional_jobs = [row for row in ledger if row["kind"] == "proportional"]
    seen_proportional = set()
    for job in proportional_jobs:
        meta = job["metadata"]
        identity = meta["rep_id"], meta["level"]
        insist(identity not in seen_proportional, "proportional_job_repeated")
        seen_proportional.add(identity)
        matching = [row for row in evaluations if row["rep_id"] == identity[0] and row["level"] == identity[1]
                    and row["method"] in ("proportional", "macro_f1")]
        insist(len(matching) == 1, "ledger_proportional_inventory")
        if job["status"] == "completed":
            compare(matching[0]["weights"], job["result"]["weights"], "ledger.proportional.weights")
    return {"status": "passed", "calibrator_jobs": len(fit_jobs), "candidate_jobs": len(candidate_jobs),
            "proportional_jobs": len(proportional_jobs)}


def verify_source_hashes(source_hashes, repo_root):
    root = Path(repo_root).resolve()
    insist(source_hashes, "missing_source_hashes")
    for relative, expected in source_hashes.items():
        path = (root / relative).resolve()
        insist(path.is_relative_to(root), "source_outside_repository")
        insist(path.is_file(), "source_missing:" + relative)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        insist(digest == expected, "source_hash_mismatch:" + relative)
    return len(source_hashes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "cohort", "calibrators", "evaluations", "ledger", "candidates", "repo-root", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args(argv)
    paths = [Path(getattr(args, name)) for name in (
        "manifest", "cohort", "calibrators", "evaluations", "ledger", "candidates")]
    documents = [json.loads(path.read_text()) for path in paths]
    receipt = audit_campaign(*documents[:5], candidates=documents[5], repo_root=args.repo_root)
    receipt["input_files"] = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    receipt["auditor_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    # New receipt only; old audit and experiment evidence are never overwritten.
    with Path(args.output).open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": receipt["status"], "output": args.output}))


if __name__ == "__main__":
    main()
