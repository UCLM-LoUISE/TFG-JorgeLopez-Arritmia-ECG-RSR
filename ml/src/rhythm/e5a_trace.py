"""Archived V3 arithmetic and trace cards. Standard library; no model loading.

This module cannot compute new ensemble policies or ECG attributions. The
proportional-weight helper is intentionally restricted to artificial examples.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

TAU = 0.21533401574318606
SEEDS = (42, 43, 44)
CHECKPOINTS = (
    "a5e55fad1c6b50434151ea4959238b41848073fac2238652b148ca263f3eb182",
    "67dd1104bb1bbbc58e1e0f090baaa98f7b3d00262b1f08dadff3f763ff9e80f5",
    "c73eff41262ed98fd81bffb06e51cb2b24dd75b3654fd4f0dfe3d68a3af96ea8",
)
VALIDATION = frozenset(("108", "116", "118", "203", "209", "212", "217", "233"))
RULE = "math_fsum_cpu_afib_scores_mean3_strict_gt"
ENSEMBLE_SHA256 = "d892fdde6af90747b5ae8fe13ed942b9d9fae98b699032f0b7b5ec2f96da01b0"
POLICY_SHA256 = "cfa878fe989e21c377e912cecac08c6aa6b2851720a9b74ac21785cac6ed41d4"
PREPARATION_SHA256 = "058efc1de53b4a617f12548f9dd80be4f2aab70a7047f121834e3bb00d5d9138"
OUTCOMES = (("N", "N", "TN"), ("AFIB", "AFIB", "TP"),
            ("N", "AFIB", "FP"), ("AFIB", "N", "FN"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                    allow_nan=False).encode()).hexdigest()


def valid_hash(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def validate_identity(identity):
    """The self-hash proves consistency, not membership in the authorized study."""
    require(isinstance(identity, dict), "identity object required")
    record = identity.get("record_id")
    require(identity.get("split") == "validation" and record in VALIDATION, "unauthorized record/split")
    source = "mitbih_original/1.0.0/" + record
    require(identity.get("source_ref") == source, "dataset/version identity mismatch")
    require(identity.get("group_id") == "mitdb_subject_" + record, "participant identity mismatch")
    require(identity.get("clock_id") == source + "/clock/source-index", "clock identity mismatch")
    require(type(identity.get("channel")) is int and identity["channel"] in (0, 1)
            and identity.get("channel_name") == "MLII" and identity.get("unit") == "mV", "channel/unit identity mismatch")
    start, end = identity.get("start_tick"), identity.get("end_tick")
    require(type(start) is int and type(end) is int and start >= 0 and end - start == 3600,
            "support identity mismatch")
    require(identity.get("ticks_per_second") == 360 and identity.get("length_seconds") == 10
            and identity.get("stride_seconds") == 5 and end % 1800 == 0, "profile identity mismatch")
    require(identity.get("job_id") == f"common:{record}:{end}:10", "job identity mismatch")
    for key, expected in (("ensemble_sha256", ENSEMBLE_SHA256), ("decision_policy_sha256", POLICY_SHA256),
                          ("preparation_sha256", PREPARATION_SHA256), ("checkpoint_sha256", list(CHECKPOINTS))):
        require(identity.get(key) == expected, "model identity mismatch: " + key)
    require(valid_hash(identity.get("tensor_sha256")), "tensor hash required")
    return identity


def finite_score(value):
    require(type(value) in (int, float) and math.isfinite(value), "nonfinite score")
    require(0 <= value <= 1, "score outside [0,1]")
    return float(value)


def historical_decision(score):
    return "AFIB" if finite_score(score) > TAU else "N"


def artificial_proportional_weights(metrics, *, provenance):
    """Exercise the proposed formula, never fit real candidate weights in E5-A."""
    require(provenance == "artificial", "real weight fitting is outside E5-A")
    require(isinstance(metrics, (tuple, list)) and len(metrics) > 0, "missing metrics")
    values = [finite_score(value) for value in metrics]
    denominator = math.fsum(values)
    require(denominator > 0, "zero denominator; no fallback policy")
    return [value / denominator for value in values]


def new_destination(repo_root, relative_path):
    """Create a NEW E5-A evidence directory; reject symlinks before resolving .."""
    root = Path(repo_root).resolve(strict=True)
    relative = Path(relative_path)
    require(not relative.is_absolute(), "relative destination required")
    current = root
    for part in relative.parts:
        current = current / part
        require(not current.is_symlink(), "symlink destination component")
    resolved = current.resolve()
    roots = (root / "private/e5a-auditoria-ensemble",
             root / "artifacts/tfg/e5a_ensemble_explicabilidad")
    require(any(resolved != base and resolved.is_relative_to(base) for base in roots),
            "destination must be a new revision within E5-A evidence")
    require(not resolved.exists(), "destination already exists; preserve previous evidence")
    resolved.mkdir(parents=True, exist_ok=False)
    return resolved


def reconstruct_v3(receipt):
    """Verify the already executed original mean. Never threshold individual members."""
    require(receipt.get("status") == "COMPLETED", "receipt not completed")
    require(receipt.get("member_forwards") == 3, "missing member execution receipt")
    require(receipt.get("ensemble_sha256") == ENSEMBLE_SHA256
            and receipt.get("decision_policy_sha256") == POLICY_SHA256, "original ensemble/policy identity required")
    certificate = receipt.get("decision_certificate", {})
    require(certificate.get("rule") == RULE, "original decision rule required")
    require(certificate.get("tau") == TAU and certificate.get("tie") == "N",
            "original threshold/tie required")
    require(certificate.get("member_seeds") == list(SEEDS), "member order mismatch")
    members = receipt.get("members", [])
    require(len(members) == 3, "three complete members required; no renormalization")
    scores = []
    for member, seed, digest in zip(members, SEEDS, CHECKPOINTS):
        require(member.get("seed") == seed and member.get("checkpoint_sha256") == digest,
                "checkpoint identity mismatch")
        vector = member.get("scores")
        require(isinstance(vector, list) and len(vector) == 2, "N,AFIB scores required")
        values = [finite_score(value) for value in vector]
        require(abs(math.fsum(values) - 1) <= 1e-6, "invalid historical softmax scores")
        scores.append(values[1])
    score = math.fsum(scores) / 3.0
    predicted = historical_decision(score)
    require(score == receipt.get("ensemble_score") == certificate.get("score"),
            "archived mean does not match original arithmetic")
    require(predicted == receipt.get("predicted_class") == certificate.get("predicted_class"),
            "archived class does not match original decision")
    return {"member_scores_afib": scores, "member_weights": ["1/3"] * 3,
            "arithmetic_contributions": [value / 3 for value in scores],
            "formula": "math.fsum([s42,s43,s44]) / 3.0", "score_afib": score,
            "threshold": TAU, "comparison": ">", "tie": "N", "prediction": predicted,
            "member_score_range": max(scores) - min(scores),
            "disagreement_meaning": "dispersión de scores; no confianza clínica calibrada",
            "member_votes": "no calculados: no se impone el umbral del ensemble a cada red"}


def trace_card(receipt, job, *, source_sha256):
    """One real archived validation support. References are comparator-only."""
    require(receipt.get("split") == job.get("split") == "validation", "validation only")
    require(receipt.get("record_id") in VALIDATION, "record outside authorized validation")
    for key in ("job_id", "record_id", "group_id", "split", "source_ref", "channel",
                "channel_name", "unit", "start_tick", "end_tick", "ticks_per_second",
                "length_seconds", "reference"):
        require(receipt.get(key) == job.get(key), "receipt/plan mismatch: " + key)
    require(receipt.get("group_id") == "mitdb_subject_" + receipt["record_id"], "participant mismatch")
    require(receipt.get("source_ref") == "mitbih_original/1.0.0/" + receipt["record_id"], "dataset/version mismatch")
    require(receipt.get("channel_name") == "MLII" and receipt.get("unit") == "mV", "unsupported source")
    require(receipt.get("length_seconds") == 10 and receipt.get("ticks_per_second") == 360,
            "only fixed 10-second reference supports")
    require(type(receipt.get("start_tick")) is int and type(receipt.get("end_tick")) is int,
            "exact integer ticks required")
    require(receipt["end_tick"] - receipt["start_tick"] == 3600, "support duration mismatch")
    require(receipt.get("tensor_shape") == [1, 3600, 1], "tensor shape mismatch")
    reference = receipt.get("reference", {})
    require(reference.get("disposition") == "pure_binary" and reference.get("label") in ("N", "AFIB"),
            "pure binary reference required")
    preparation = receipt.get("preparation", {})
    for key in ("start_tick", "end_tick"):
        require(preparation.get(key) == receipt[key], "preparation support mismatch")
    require(preparation.get("clock_id") == receipt["source_ref"] + "/clock/source-index", "clock mismatch")
    require(preparation.get("context_seconds") == 10 and preparation.get("stride_seconds") == 5,
            "preparation profile mismatch")
    require(preparation.get("preparation_sha256") == PREPARATION_SHA256, "original preparation required")
    require(preparation.get("tensor_sha256") == receipt.get("tensor_sha256") and receipt.get("tensor_sha256"),
            "tensor identity mismatch")
    calculation = reconstruct_v3(receipt)
    identity = {key: receipt[key] for key in ("job_id", "source_ref", "record_id", "group_id", "split",
                "channel", "channel_name", "unit", "start_tick", "end_tick", "ticks_per_second",
                "length_seconds", "ensemble_sha256", "decision_policy_sha256", "tensor_sha256")}
    identity.update(clock_id=preparation["clock_id"], stride_seconds=5,
                    preparation_sha256=preparation["preparation_sha256"],
                    checkpoint_sha256=list(CHECKPOINTS))
    card = {"schema": "e5a_trace_card/1", "provenance": "real_archived_development",
            "receipt_source_sha256": source_sha256, "identity": identity,
            "explanation_identity": dict(identity), "identity_sha256": canonical_hash(identity),
            "reference_annotated": reference["label"], "result": calculation["prediction"],
            "calculation": calculation,
            "availability": {"status": "disponible", "receipt": "COMPLETED",
                             "physiological_quality": "no disponible"},
            "ecg_attribution": {"status": "no calculada", "method": None, "baseline": None,
                                "controls": [], "values": None},
            "physiological_measurements": {"status": "no disponible", "values": None},
            "expert_review": {"status": "pendiente de revisión experta", "reviewer": None,
                              "date": None, "judgment": None},
            "interpretation": "Aportes aritméticos al score AFIB; sin atribución ECG ni interpretación fisiológica."}
    validate_card(card)
    return card


def validate_card(card):
    require(card.get("schema") == "e5a_trace_card/1", "unsupported trace schema")
    require(card.get("provenance") in ("real_archived_development", "artificial"), "provenance required")
    identity = card.get("identity")
    require(isinstance(identity, dict) and identity, "identity required")
    validate_identity(identity)
    require(valid_hash(card.get("receipt_source_sha256")), "source receipt hash required")
    require(identity == card.get("explanation_identity"), "explanation belongs to another segment/model")
    require(canonical_hash(identity) == card.get("identity_sha256"), "identity seal mismatch")
    require(identity.get("split") in ("train", "validation"), "reserved test rejected")
    require(card.get("result") in ("N", "AFIB") and card.get("reference_annotated") in ("N", "AFIB"),
            "binary class identity required")
    calculation = card.get("calculation", {})
    scores = calculation.get("member_scores_afib", [])
    require(len(scores) == 3 and calculation.get("member_weights") == ["1/3"] * 3,
            "existing weights required")
    values = [finite_score(value) for value in scores]
    score = math.fsum(values) / 3
    require(calculation.get("score_afib") == score and calculation.get("threshold") == TAU,
            "calculation mismatch or missing threshold")
    require(calculation.get("comparison") == ">" and calculation.get("tie") == "N", "decision rule mismatch")
    require(calculation.get("arithmetic_contributions") == [s / 3 for s in values], "arithmetic terms mismatch")
    require(card["result"] == calculation.get("prediction") == historical_decision(score), "class mismatch")
    require(card.get("ecg_attribution") == {"status": "no calculada", "method": None, "baseline": None,
                                          "controls": [], "values": None}, "E5-A cannot claim ECG attribution")
    require(card.get("physiological_measurements") == {"status": "no disponible", "values": None},
            "unmeasured physiology cannot be inferred")
    require(card.get("expert_review") == {"status": "pendiente de revisión experta", "reviewer": None,
                                         "date": None, "judgment": None}, "no documented expert review supplied")
    return card


def select_four(receipts, jobs, *, source_sha256):
    """First by record then exact support within each TN/TP/FP/FN; errors retained."""
    selected = {}
    seen = set()
    eligible = 0
    for receipt in receipts:
        require(receipt.get("split") in ("train", "validation"), "reserved test rejected")
        require(receipt.get("job_id") in jobs, "unplanned receipt")
        require(receipt["job_id"] not in seen, "duplicate receipt")
        seen.add(receipt["job_id"])
        if (receipt.get("kind") != "common" or receipt.get("length_seconds") != 10
                or receipt.get("split") != "validation"):
            continue
        if receipt.get("reference", {}).get("disposition") != "pure_binary":
            continue
        card = trace_card(receipt, jobs[receipt["job_id"]], source_sha256=source_sha256)
        eligible += 1
        outcome = next(code for truth, pred, code in OUTCOMES
                       if (truth, pred) == (card["reference_annotated"], card["result"]))
        key = (receipt["record_id"], receipt["start_tick"], receipt["end_tick"], receipt["job_id"])
        if outcome not in selected or key < selected[outcome][0]:
            selected[outcome] = (key, card)
    return {"selection": "first lexicographic record/start_tick/end_tick/job_id per TN,TP,FP,FN; validation 10s/5s pure N/AFIB",
            "eligible_receipts": eligible, "scanned_receipts": len(seen),
            "cards": {code: selected[code][1] for _, _, code in OUTCOMES if code in selected},
            "missing_outcomes": [code for _, _, code in OUTCOMES if code not in selected],
            "new_trained_forwards": 0, "new_backward_calls": 0}
