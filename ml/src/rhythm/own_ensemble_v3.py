"""Fixed three-member exploratory analysis, with no model or signal loading.

Only the CLI reads persisted development predictions. It requires an external,
previously sealed preregistration and verifies all input and implementation
hashes before combining scores. All decision arithmetic is Python binary64;
selection metrics and tie breakers use exact integer ratios.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
from fractions import Fraction

CAMPAIGN_ID = "own-nafib-c1-mean3-fp-v3"
SERVICE_REVISION = "own-nafib-mean3-service/3.0.0"
SEEDS = (42, 43, 44)
RULE = "math_fsum_cpu_afib_scores_mean3_strict_gt"
FORMULA = "math.fsum([float(s42), float(s43), float(s44)]) / 3.0"
PREPARATION_SHA256 = "058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138"
BASE_COMMIT = "376c2ff4b90547ecaa522594dced3d8592a9fd0e"
SUPPORTS = {"108": (179, 0), "116": (179, 0), "118": (179, 0),
            "203": (0, 126), "209": (161, 0), "212": (179, 0),
            "217": (0, 9), "233": (142, 0)}
EPOCHS = (6, 5, 13)
CHECKPOINT_HASHES = (
    "a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182",
    "67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5",
    "c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def content_sha256(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _finite(value, name):
    require(type(value) in (int, float), f"{name}: real number required")
    result = float(value)
    require(math.isfinite(result), f"{name}: finite value required")
    return result


def _hash(value):
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def combine_scores(member_scores, member_seeds=SEEDS):
    """Combine exactly three AFIB scores; a missing member is an abstention."""
    require(isinstance(member_seeds, (list, tuple)) and tuple(member_seeds) == SEEDS,
            "member order must be 42,43,44")
    require(isinstance(member_scores, (list, tuple)) and len(member_scores) == 3,
            "exactly three member scores required")
    values = []
    for value in member_scores:
        if value is None:
            values.append(None)
        else:
            score = _finite(value, "member score")
            require(0.0 <= score <= 1.0, "member score outside [0,1]")
            values.append(score)
    if any(value is None for value in values):
        return None
    return math.fsum(values) / 3.0


def preregistration_spec():
    return {
        "formula": FORMULA, "member_order": list(SEEDS), "rule": RULE,
        "comparison": ">", "tie": "N", "reference_tau": 0.5,
        "precision": "IEEE754_binary64_fsum_division",
        "candidates": "sorted distinct scores; midpoint a<=tau<b else a; maximum; finite nextafter(min,-inf); 0.5; deduplicate; all partitions",
        "selection": ["require B,C,D", "min FP", "max TP", "max exact macro-F1",
                      "min exact abs(tau-0.5)", "max tau"],
        "goals": {"A": "FP<=20", "B": "FN<=13 and TP>=122",
                  "C": "TP203>=114/126 and TP217>=8/9",
                  "D": "1154/1154 available and macro-F1>=17/20"},
        "population": {"total": 1154, "N": 1019, "AFIB": 135,
                       "record_supports": {k: list(v) for k, v in SUPPORTS.items()}},
        "missing_member": "unavailable; retain denominator; no renormalization",
        "selection_arithmetic": "Fraction from integer counts; Fraction.from_float for cut distance",
        "export_gate": "all A,B,C,D and complete input integrity; otherwise no policy",
        "new_fits": 0, "analysis_forwards": 0, "test_access": False,
        "evaluation": "exploratory development already observed; not independent",
    }


def input_paths():
    base = "private/modelo-propio-v2-20261030"
    reports = "ml/reports/rhythm_v1/own_nafib_20261030_v1"
    paths = {
        "config": "ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json",
        "protocol": "docs/ml/modelo_propio_fp_v3_protocolo_2026-10-30.md",
        "v2_policy": "ml/models/rhythm_v1/own_nafib_20261030_v2/decision-policy.json",
        "v2_sweep": f"{base}/decision-analysis/threshold-sweep.json",
        "v2_audit": "private/modelo-propio-fp-v3-20261030/v2-audit.json",
        "prepared_validation": f"{reports}/prepared-validation.json",
    }
    for seed in SEEDS:
        paths[f"cpu_{seed}"] = f"{base}/baseline-cpu-seed{seed}.json"
        paths[f"result_{seed}"] = f"{reports}/C1_seed{seed}/result.json"
        paths[f"gpu_metadata_{seed}"] = f"{reports}/C1_seed{seed}/predictions.json"
    return paths


def create_policy(tau, members, population, preregistration_sha256):
    cut = _finite(tau, "tau")
    policy = {
        "schema": "own_nafib_mean3_decision_policy/3.0.0",
        "policy_id": f"{CAMPAIGN_ID}-development-cut", "campaign_id": CAMPAIGN_ID,
        "service_revision": SERVICE_REVISION, "formula": FORMULA,
        "rule": RULE, "comparison": ">", "tie": "N", "class_order": ["N", "AFIB"],
        "precision": "IEEE754_binary64_fsum_division",
        "tau": cut, "tau_hex": cut.hex(), "members": members,
        "preparation_sha256": PREPARATION_SHA256, "population": population,
        "preregistration_sha256": preregistration_sha256,
        "calibrated_clinical_probability": False,
    }
    policy["sha256"] = content_sha256(policy)
    validate_policy(policy)
    return policy


def validate_policy(policy):
    require(isinstance(policy, dict), "policy object required")
    expected = {"schema": "own_nafib_mean3_decision_policy/3.0.0",
                "policy_id": f"{CAMPAIGN_ID}-development-cut", "campaign_id": CAMPAIGN_ID,
                "service_revision": SERVICE_REVISION, "formula": FORMULA, "rule": RULE,
                "comparison": ">", "tie": "N", "class_order": ["N", "AFIB"],
                "precision": "IEEE754_binary64_fsum_division",
                "preparation_sha256": PREPARATION_SHA256,
                "calibrated_clinical_probability": False}
    for key, value in expected.items():
        require(policy.get(key) == value, f"policy identity mismatch: {key}")
    cut = _finite(policy.get("tau"), "tau")
    require(policy.get("tau_hex") == cut.hex(), "policy tau hex mismatch")
    require(_hash(policy.get("preregistration_sha256")), "policy preregistration hash missing")
    require(len(policy.get("members", [])) == 3, "policy members missing")
    for member, seed, epoch, digest in zip(policy["members"], SEEDS, EPOCHS, CHECKPOINT_HASHES):
        require(member == {"configuration": "C1", "seed": seed, "epoch": epoch,
                           "checkpoint_sha256": digest}, "policy original member identity mismatch")
    population = policy.get("population", {})
    require(population.get("windows") == 1154 and population.get("N") == 1019
            and population.get("AFIB") == 135 and population.get("partition") == "validation"
            and population.get("independent_evaluation") is False,
            "policy population mismatch")
    require(_hash(population.get("ordered_window_ids_sha256")), "policy population hash missing")
    unhashed = {key: value for key, value in policy.items() if key != "sha256"}
    require(policy.get("sha256") == content_sha256(unhashed), "policy content hash mismatch")
    return policy


def decide(member_scores, policy, member_seeds=SEEDS):
    validate_policy(policy)
    score = combine_scores(member_scores, member_seeds)
    predicted = None if score is None else ("AFIB" if score > policy["tau"] else "N")
    return {
        "availability": "unavailable" if score is None else "available",
        "ensemble_score": score, "predicted_class": predicted,
        "decision_policy_id": policy["policy_id"], "decision_policy_sha256": policy["sha256"],
        "service_revision": SERVICE_REVISION,
        "decision_certificate": {"rule": RULE, "member_seeds": list(SEEDS),
                                 "score": score, "tau": policy["tau"], "tie": "N",
                                 "predicted_class": predicted},
        "clinical_confidence": False,
    }


def threshold_candidates(scores):
    finite = sorted(set(_finite(s, "score") for s in scores if s is not None))
    require(all(0 <= s <= 1 for s in finite), "score outside [0,1]")
    if not finite:
        return [0.5]
    lower = math.nextafter(finite[0], -math.inf)
    require(math.isfinite(lower), "no finite lower cut")
    cuts = {lower, finite[-1], 0.5}
    for a, b in zip(finite, finite[1:]):
        midpoint = a + (b - a) / 2.0
        cuts.add(midpoint if a <= midpoint < b else a)
    candidates = sorted(cuts)
    require({bisect_right(finite, cut) for cut in candidates} == set(range(len(finite) + 1)),
            "threshold candidate partition coverage failure")
    return candidates


def _ratio(numerator, denominator):
    return Fraction(numerator, denominator) if denominator else Fraction(0)


def _exact_metrics(matrix):
    tn, fp, un = matrix[0]
    fn, tp, ua = matrix[1]
    f1n = _ratio(2 * tn, 2 * tn + fp + fn + un)
    f1a = _ratio(2 * tp, 2 * tp + fp + fn + ua)
    return {"f1_n": f1n, "f1_afib": f1a, "macro_f1": (f1n + f1a) / 2,
            "recall_afib": _ratio(tp, fn + tp + ua), "specificity": _ratio(tn, tn + fp + un),
            "precision_afib": _ratio(tp, tp + fp), "coverage": _ratio(tn + fp + fn + tp, sum(map(sum, matrix)))}


def operational_metrics(targets, predictions):
    require(len(targets) == len(predictions), "prediction population length mismatch")
    matrix = [[0, 0, 0], [0, 0, 0]]
    for target, prediction in zip(targets, predictions):
        require(type(target) is int and target in (0, 1), "invalid binary reference")
        require(prediction is None or (type(prediction) is int and prediction in (0, 1)),
                "invalid prediction")
        matrix[target][2 if prediction is None else prediction] += 1
    exact = _exact_metrics(matrix)
    return {"matrix": matrix, "row_order": ["N", "AFIB"],
            "column_order": ["N", "AFIB", "unavailable"], "zero_division": 0,
            "total": len(targets), "n_total": sum(matrix[0]), "afib_total": sum(matrix[1]),
            "tn": matrix[0][0], "fp": matrix[0][1], "fn": matrix[1][0], "tp": matrix[1][1],
            "unavailable_n": matrix[0][2], "unavailable_afib": matrix[1][2],
            **{key: float(value) for key, value in exact.items()},
            "exact": {key: [value.numerator, value.denominator] for key, value in exact.items()},
            "binary_representative": bool(sum(matrix[0]) and sum(matrix[1]))}


def grouped_metrics(targets, predictions, groups):
    require(len(groups) == len(targets), "group population length mismatch")
    result = {}
    for group in sorted(set(groups)):
        indices = [i for i, key in enumerate(groups) if key == group]
        result[group] = operational_metrics([targets[i] for i in indices],
                                             [predictions[i] for i in indices])
    return result


def criteria(metrics, by_record):
    full_support = (metrics["total"] == 1154 and metrics["n_total"] == 1019
                    and metrics["afib_total"] == 135)
    a = metrics["fp"] <= 20
    b = metrics["fn"] <= 13 and metrics["tp"] >= 122
    rec203, rec217 = by_record.get("203", {}), by_record.get("217", {})
    c = (rec203.get("afib_total") == 126 and rec217.get("afib_total") == 9
         and rec203.get("tp", 0) >= 114 and rec217.get("tp", 0) >= 8)
    exact = _exact_metrics(metrics["matrix"])
    d = full_support and exact["coverage"] == 1 and exact["macro_f1"] >= Fraction(17, 20)
    return {"A": a, "B": b, "C": c, "D": d}


def _selection_key(row):
    metrics = row["metrics"]
    tau = Fraction.from_float(row["tau"])
    return (metrics["fp"], -metrics["tp"], -_exact_metrics(metrics["matrix"])["macro_f1"],
            abs(tau - Fraction(1, 2)), -tau)


def select_candidate(rows):
    admissible = [row for row in rows if all(row["criteria"][key] for key in ("B", "C", "D"))]
    return min(admissible, key=_selection_key) if admissible else None


def sweep(scores, targets, records):
    require(len(scores) == len(targets) == len(records), "sweep population mismatch")
    rows = []
    for cut in threshold_candidates(scores):
        predictions = [None if score is None else int(score > cut) for score in scores]
        metrics = operational_metrics(targets, predictions)
        by_record = grouped_metrics(targets, predictions, records)
        rows.append({"tau": cut, "tau_hex": cut.hex(), "metrics": metrics,
                     "by_record": by_record, "criteria": criteria(metrics, by_record)})
    return {"candidate_count": len(rows), "distinct_score_count": len(set(scores) - {None}),
            "all_partitions_verified": True, "rows": rows, "selected": select_candidate(rows)}


def _safe_path(root, relative):
    require(isinstance(relative, str), "relative path required")
    part = Path(relative)
    require(not part.is_absolute() and ".." not in part.parts, "unsafe relative path")
    path = root / part
    require(path.resolve().is_relative_to(root.resolve()), "path escaped repository")
    require(not any((root / Path(*part.parts[:i])).is_symlink() for i in range(1, len(part.parts) + 1)),
            "symbolic link not permitted for evidence")
    return path


def _json(path):
    def reject_constant(value):
        raise ValueError(f"non-finite JSON constant: {value}")
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant,
                      object_pairs_hook=unique_pairs)


def verified_inputs(root, preregistration_path):
    """Verify the complete seal before reading or combining any score values."""
    root = Path(root).resolve()
    path = _safe_path(root, preregistration_path)
    prereg = _json(path)
    require(prereg.get("schema") == "own_nafib_mean3_preregistration/3.0.0", "preregistration schema")
    require(prereg.get("campaign_id") == CAMPAIGN_ID, "preregistration campaign")
    require(prereg.get("base_commit") == BASE_COMMIT, "preregistration preservation commit")
    require(prereg.get("procedure") == preregistration_spec(), "preregistered procedure mismatch")
    require(prereg.get("scores_combined_before_registration") is False,
            "preregistration must precede score combination")
    paths = input_paths()
    require(set(prereg.get("inputs", {})) == set(paths), "preregistration input aliases mismatch")
    for alias, relative in paths.items():
        pin = prereg["inputs"][alias]
        require(pin.get("path") == relative and _hash(pin.get("sha256")), "input pin identity")
        require(file_sha256(_safe_path(root, relative)) == pin["sha256"], f"input hash mismatch: {alias}")
    implementations = prereg.get("implementation", {})
    required = {"ml/src/rhythm/own_ensemble_v3.py", "ml/tests/test_own_ensemble_v3.py"}
    require(required <= set(implementations), "analysis implementation and tests must be sealed")
    require(Path(__file__).resolve() == (root / "ml/src/rhythm/own_ensemble_v3.py").resolve(),
            "executed implementation differs from sealed path")
    for relative, digest in implementations.items():
        require(_hash(digest) and file_sha256(_safe_path(root, relative)) == digest,
                f"implementation hash mismatch: {relative}")
    objects = {alias: _json(root / relative) for alias, relative in paths.items() if alias != "protocol"}
    return prereg, objects, file_sha256(path)


def _allclose(left, right):
    return abs(left - right) <= 1e-5 + 1e-5 * abs(right)


def validate_population(objects, pins):
    """Cross-check CPU source, original selected GPU metadata and preparation.

    This checks provenance and arithmetic of existing members, never computes
    a combined score and never opens a checkpoint or signal file.
    """
    config = objects["config"]
    require(config.get("campaign_id") == CAMPAIGN_ID and config.get("model_id") == CAMPAIGN_ID
            and config.get("service_revision") == SERVICE_REVISION and config.get("formula") == FORMULA
            and config.get("class_order") == ["N", "AFIB"]
            and config.get("preparation", {}).get("sha256") == PREPARATION_SHA256,
            "configuration identity mismatch")
    require(len(config.get("members", [])) == 3, "configuration member count")
    audit = objects["v2_audit"]
    require(audit.get("status") == "PASS_EXISTING_V2_ARITHMETIC_AND_IDENTITIES"
            and audit.get("new_forwards") == 0 and audit.get("v3_scores_calculated") is False,
            "v2 audit not complete")
    policy = objects["v2_policy"]
    require(policy.get("sha256") == content_sha256({k: v for k, v in policy.items() if k != "sha256"})
            and policy.get("delta") == -2.372333511710167
            and policy.get("checkpoint_sha256") == CHECKPOINT_HASHES[0]
            and policy.get("service_revision") == "own-nafib-service/2.0.0"
            and policy.get("preparation_sha256") == PREPARATION_SHA256,
            "frozen v2 policy mismatch")
    require(objects["v2_sweep"].get("selected", {}).get("delta") == policy["delta"],
            "v2 sweep and frozen policy mismatch")
    prepared = objects["prepared_validation"]
    require(len(prepared.get("windows", [])) == 1154 and prepared.get("valid") == [True] * 1154,
            "prepared population incomplete")
    reference = objects["cpu_42"]["rows"]
    require(len(reference) == 1154, "population must contain 1154 rows")
    require(len({row["window_id"] for row in reference}) == 1154, "duplicate window identity")
    require(len({(row["record_id"], row["start_tick"], row["end_tick"]) for row in reference}) == 1154,
            "duplicate original support")
    supports = Counter((row["record_id"], row["target_class"]) for row in reference)
    require(supports == Counter({(record, label): count for record, counts in SUPPORTS.items()
                                for label, count in enumerate(counts) if count}), "fixed population supports mismatch")
    identity_keys = ("window_id", "record_id", "group_id", "start_tick", "end_tick", "target_class", "tensor_sha256")
    for offset, (seed, epoch, checkpoint_hash) in enumerate(zip(SEEDS, EPOCHS, CHECKPOINT_HASHES)):
        member = config["members"][offset]
        cpu, result, gpu = (objects[f"{kind}_{seed}"] for kind in ("cpu", "result", "gpu_metadata"))
        require(member.get("seed") == seed and member.get("epoch") == epoch
                and member.get("configuration") == "C1" and member.get("checkpoint_sha256") == checkpoint_hash
                and member.get("checkpoint_path") == f"ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed{seed}/checkpoint.pt"
                and member.get("cpu_predictions") == input_paths()[f"cpu_{seed}"]
                and member.get("selection_metadata") == input_paths()[f"result_{seed}"]
                and member.get("cpu_predictions_sha256") == pins[f"cpu_{seed}"]["sha256"]
                and member.get("selection_metadata_sha256") == pins[f"result_{seed}"]["sha256"],
                "configured member provenance mismatch")
        require(result.get("seed") == seed and result.get("checkpoint_epoch") == epoch
                and result.get("configuration") == "C1" and result.get("checkpoint_sha256") == checkpoint_hash
                and result.get("status") == "COMPLETED" and result.get("test_executed") is False
                and result.get("reload_equal") is True
                and content_sha256(result.get("preparation")) == PREPARATION_SHA256,
                "original checkpoint selection mismatch")
        require(cpu.get("seed") == seed and cpu.get("checkpoint_sha256") == checkpoint_hash
                and cpu.get("device") == "cpu" and cpu.get("batch") == 1 and cpu.get("threads") == 4
                and cpu.get("precision") == "float32" and cpu.get("actual_forwards") == 1154
                and cpu.get("new_fits") == 0 and cpu.get("test_executed") is False
                and cpu.get("all_tensors_equal_training") is True
                and cpu.get("allclose_failures") == [] and cpu.get("class_disagreements") == [],
                "CPU provenance or equivalence failed")
        require(cpu.get("gpu_predictions_sha256") == pins[f"gpu_metadata_{seed}"]["sha256"],
                "original GPU prediction hash mismatch")
        require(len(cpu["rows"]) == len(gpu["rows"]) == len(gpu["logits"]) == len(gpu["scores"])
                == len(gpu["predictions"]) == 1154, "member prediction population incomplete")
        for i, row in enumerate(cpu["rows"]):
            original, tensor = gpu["rows"][i], prepared["windows"][i]
            require(all(row.get(key) == reference[i].get(key) for key in identity_keys), "member rows misaligned")
            require(type(row["target_class"]) is int and _hash(row["window_id"])
                    and _hash(row["tensor_sha256"]), "row identity malformed")
            require(row["group_id"] == f"mitdb_subject_{row['record_id']}"
                    and type(row["start_tick"]) is int and row["start_tick"] >= 0
                    and row["start_tick"] % 3600 == 0 and row["end_tick"] == row["start_tick"] + 3600,
                    "row support or group changed")
            require(original.get("window_id") == row["window_id"]
                    and original.get("record_id") == row["record_id"] and original.get("group_id") == row["group_id"]
                    and original.get("target_class") == row["target_class"]
                    and original.get("start_sample") == row["start_tick"] and original.get("end_sample") == row["end_tick"]
                    and original.get("split") == "validation" and original.get("fs_hz") == 360
                    and original.get("channel_name") == "MLII" and original.get("units") == "mV"
                    and original.get("complete") is True and original.get("eligible") is True
                    and original.get("reference_purity") == 1.0
                    and original.get("pure_label") == ("(N" if row["target_class"] == 0 else "(AFIB")
                    and original.get("clock_id") == f"mitbih_original/1.0.0/{row['record_id']}/epoch_0"
                    and original.get("source_ref") == {"dataset_id": "mitbih_original", "record_id": row["record_id"], "version": "1.0.0"}
                    and original.get("exclusion_flags") == [], "original reference/support changed")
            require(tensor.get("window_id") == row["window_id"] and tensor.get("tensor_sha256") == row["tensor_sha256"]
                    and tensor.get("status") == "ready"
                    and tensor.get("preparation", {}).get("preparation_sha256") == PREPARATION_SHA256
                    and tensor.get("preparation", {}).get("raw_preserved") is True,
                    "tensor preparation mismatch")
            require(row.get("availability") in ("available", "unavailable"), "availability malformed")
            if row["availability"] == "unavailable":
                require(row.get("scores") is None and row.get("logits") is None
                        and row.get("predicted_class") is None and isinstance(row.get("reason"), str)
                        and bool(row["reason"].strip()), "unavailable member requires reason and no output")
                continue
            require(len(row.get("scores", [])) == len(row.get("logits", [])) == 2, "member output shape")
            require(len(gpu["logits"][i]) == len(gpu["scores"][i]) == 2, "original GPU output shape")
            logits = [_finite(x, "logit") for x in row["logits"]]
            scores = [_finite(x, "softmax score") for x in row["scores"]]
            require(all(0 <= x <= 1 for x in scores) and abs(math.fsum(scores) - 1) <= 2e-6,
                    "malformed member softmax")
            require(all(_allclose(a, _finite(b, "GPU logit")) for a, b in zip(logits, gpu["logits"][i]))
                    and all(_allclose(a, _finite(b, "GPU score")) for a, b in zip(scores, gpu["scores"][i])),
                    "member CPU/GPU mismatch")
            require(row.get("predicted_class") == int(logits[1] > logits[0]) == gpu["predictions"][i],
                    "original member class mismatch")
    return reference


def paired_summary(targets, before, after):
    require(len(targets) == len(before) == len(after), "paired population mismatch")
    transitions = [[0, 0, 0] for _ in range(3)]
    corrected = worsened = 0
    for target, left, right in zip(targets, before, after):
        transitions[2 if left is None else left][2 if right is None else right] += 1
        corrected += left != target and right == target
        worsened += left == target and right != target
    return {"decision_order": ["N", "AFIB", "unavailable"], "transition_matrix": transitions,
            "corrected": corrected, "worsened": worsened, "total": len(targets)}


def analyze(objects, pins, preregistration_sha256):
    rows = validate_population(objects, pins)
    targets = [row["target_class"] for row in rows]
    records = [row["record_id"] for row in rows]
    groups = [row["group_id"] for row in rows]
    member_scores = [[objects[f"cpu_{seed}"]["rows"][i]["scores"][1]
                      if objects[f"cpu_{seed}"]["rows"][i]["availability"] == "available" else None
                      for seed in SEEDS] for i in range(len(rows))]
    scores = [combine_scores(values) for values in member_scores]
    result = sweep(scores, targets, records)
    selected = result["selected"]
    success = selected is not None and all(selected["criteria"].values())
    population = {"windows": 1154, "N": 1019, "AFIB": 135, "partition": "validation",
                  "ordered_window_ids_sha256": content_sha256([row["window_id"] for row in rows]),
                  "independent_evaluation": False}
    policy = None
    if success:
        members = [{"configuration": "C1", "seed": seed, "epoch": epoch, "checkpoint_sha256": digest}
                   for seed, epoch, digest in zip(SEEDS, EPOCHS, CHECKPOINT_HASHES)]
        policy = create_policy(selected["tau"], members, population, preregistration_sha256)
    v1 = [None if row["availability"] != "available" else int(row["logits"][1] > row["logits"][0]) for row in rows]
    delta = objects["v2_policy"]["delta"]
    v2 = [None if row["availability"] != "available" else int(float(row["logits"][1]) - float(row["logits"][0]) > delta)
          for row in rows]
    # An inadmissible candidate is shown at its fixed reference cut, never exported.
    report_tau = selected["tau"] if selected is not None else 0.5
    candidate = [None if score is None else int(score > report_tau) for score in scores]
    comparison = {}
    for name, predictions in (("v1", v1), ("v2", v2), ("candidate", candidate)):
        comparison[name] = {"global": operational_metrics(targets, predictions),
                            "by_record": grouped_metrics(targets, predictions, records),
                            "by_group": grouped_metrics(targets, predictions, groups)}
    paired = {name: paired_summary(targets, before, candidate) for name, before in (("v1_to_candidate", v1), ("v2_to_candidate", v2))}
    paired["by_record"] = {record: paired_summary([targets[i] for i, r in enumerate(records) if r == record],
                                                [v2[i] for i, r in enumerate(records) if r == record],
                                                [candidate[i] for i, r in enumerate(records) if r == record])
                           for record in sorted(set(records))}
    paired["by_group"] = {group: paired_summary([targets[i] for i, g in enumerate(groups) if g == group],
                                              [v2[i] for i, g in enumerate(groups) if g == group],
                                              [candidate[i] for i, g in enumerate(groups) if g == group])
                          for group in sorted(set(groups))}
    predictions = [{**{key: row[key] for key in ("window_id", "record_id", "group_id", "start_tick", "end_tick", "target_class", "tensor_sha256")},
                    "member_seeds": list(SEEDS), "member_scores_afib": member_scores[i],
                    "ensemble_score": scores[i], "v1_prediction": v1[i], "v2_prediction": v2[i],
                    "candidate_prediction": candidate[i], "candidate_tau": report_tau,
                    "availability": "unavailable" if scores[i] is None else "available"}
                   for i, row in enumerate(rows)]
    summary = {"schema": "own_nafib_mean3_analysis/3.0.0", "campaign_id": CAMPAIGN_ID,
               "preregistration_sha256": preregistration_sha256, "population": population,
               "status": "GOALS_MET" if success else ("FP_TARGET_NOT_MET" if selected else "NO_ADMISSIBLE_CUT"),
               "goals_met": success, "criteria": selected["criteria"] if selected else None,
               "selected_cut": selected, "selected_policy": policy,
               "report_tau": report_tau, "report_tau_basis": "BCD admissible selected cut" if selected else "fixed reference 0.5, not selected",
               "comparison": comparison, "paired": paired,
               "candidate_count": result["candidate_count"], "all_partitions_verified": True,
               "new_fits": 0, "new_forwards": 0, "test_executed": False,
               "limitation": "Reused development; correlated windows and members; no independent or clinical evaluation"}
    return summary, result, predictions


def _write_json(path, value):
    with path.open("xb") as handle:
        handle.write(canonical_bytes(value) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def run(root, preregistration_path, output):
    root = Path(root).resolve()
    prereg, objects, prereg_hash = verified_inputs(root, preregistration_path)
    destination = _safe_path(root, output)
    require(destination.is_relative_to(root / "private/modelo-propio-fp-v3-20261030"),
            "analysis output must be in the independent private v3 directory")
    require(not destination.exists(), "output already exists; never overwrite an experiment")
    destination.mkdir(parents=True, exist_ok=False)
    _write_json(destination / "STARTED.json", {"status": "STARTED", "preregistration_sha256": prereg_hash,
                "started_at_utc": datetime.now(timezone.utc).isoformat(), "new_forwards": 0})
    try:
        return _run_exclusive(root, preregistration_path, destination, prereg, objects, prereg_hash)
    except BaseException as error:
        _write_json(destination / "FAILED.json", {"status": "FAILED", "preregistration_sha256": prereg_hash,
                    "failed_at_utc": datetime.now(timezone.utc).isoformat(), "error": type(error).__name__,
                    "reason": str(error), "new_forwards": 0})
        raise


def _run_exclusive(root, preregistration_path, destination, prereg, objects, prereg_hash):
    summary, result, rows = analyze(objects, prereg["inputs"], prereg_hash)
    _write_json(destination / "summary.json", summary)
    _write_json(destination / "threshold-sweep.json", result)
    _write_json(destination / "paired-predictions.json", rows)
    if summary["selected_policy"] is not None:
        _write_json(destination / "decision-policy.json", summary["selected_policy"])
    with (destination / "threshold-sweep.csv").open("x", newline="", encoding="utf-8") as handle:
        fields = ["tau", "tau_hex", "tn", "fp", "fn", "tp", "unavailable_n", "unavailable_afib",
                  "macro_f1", "f1_n", "f1_afib", "recall_afib", "specificity", "precision_afib", "coverage",
                  "tp203", "tp217", "A", "B", "C", "D"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["rows"]:
            writer.writerow({"tau": repr(row["tau"]), "tau_hex": row["tau_hex"],
                             **{key: row["metrics"][key] for key in fields[2:15]},
                             "tp203": row["by_record"].get("203", {}).get("tp", 0),
                             "tp217": row["by_record"].get("217", {}).get("tp", 0), **row["criteria"]})
        handle.flush()
        os.fsync(handle.fileno())
    final_prereg, _, final_hash = verified_inputs(root, preregistration_path)
    require(final_hash == prereg_hash and final_prereg == prereg, "seal changed during analysis")
    artifacts = {file.name: file_sha256(file) for file in sorted(destination.iterdir()) if file.is_file()}
    _write_json(destination / "artifacts.json", {"preregistration_sha256": prereg_hash,
                                                "inputs": prereg["inputs"], "implementation": prereg["implementation"],
                                                "artifacts": artifacts})
    _write_json(destination / "COMPLETED.json", {"status": "COMPLETED", "preregistration_sha256": prereg_hash,
                "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                "artifacts_sha256": file_sha256(destination / "artifacts.json"), "new_forwards": 0})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--preregistration", default="private/modelo-propio-fp-v3-20261030/preregistration.json")
    parser.add_argument("--output", default="private/modelo-propio-fp-v3-20261030/ensemble-analysis")
    args = parser.parse_args()
    summary = run(args.root, args.preregistration, args.output)
    print(json.dumps({"status": summary["status"], "goals_met": summary["goals_met"],
                      "new_forwards": 0, "output": args.output}, sort_keys=True))


if __name__ == "__main__":
    main()
