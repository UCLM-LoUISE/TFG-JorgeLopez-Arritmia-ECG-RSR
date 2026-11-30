"""Freeze then evaluate ONE E5-C native-vote formula using sealed archives only."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "ml/src")]
from rhythm.e5c_committee import (EXPERTS, P, Q, POLICY_ID, V3_THRESHOLD, digest,
                                 evaluate_direction, require, validate_cohort)
from ml.scripts.e5b_verify_archive import read_snapshot, _json

OUTPUT = "private/e5c-criterio-expertos/revision-20261110-01/offline"
ARCHIVE = "private/e5b-comite-expertos/revision-20261109-01/"
INPUTS = {
    ARCHIVE + "manifest.json": "b3d5dbaba556f2c9a4956396296d26ec3399edf982c0a8626f206890d3d4d384",
    ARCHIVE + "cohort.json": "dbc05d498aef938d538444fc4c802d58631b444b6749678c99d2eba78930670f",
    ARCHIVE + "calibrators.json": "87549ac30167f86143721f8017f77d3a21f2fa9520fe1c3742e15801601a9f6f",
    ARCHIVE + "evaluations.json": "d6fd02b6eccfb10c56d3ae27edb29282abf9ea78f9fa119582f19fa6937ec846",
}
IMPLEMENTATION = ("ml/scripts/e5c_study.py", "ml/src/rhythm/e5c_committee.py",
                  "docs/ml/e5c_protocolo_criterio_expertos.md")
CHECKPOINTS = {**{f"C1_{s}": f"ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed{s}/checkpoint.pt"
                  for s in (42, 43, 44)},
    "C2_42": "ml/models/rhythm_v1/own_nafib_20261030_v1/C2_seed42/checkpoint.pt",
    "FCN_42": "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/checkpoint.pt",
    "TCN": "ml/models/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/checkpoint.pt"}
TRANSFORM = "ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/transform.json"
TCN_CONFIG = "ml/models/rhythm_v1/issue136_tcn_v1/issue136_tcn_screening_01/executed_config.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        output.write("\n")


def freeze(root, output):
    require(not output.exists(), "freeze_output_exists")
    inputs = {}
    for relative, expected in INPUTS.items():
        data = read_snapshot(root, relative)
        require(sha(data) == expected, "sealed_archive_changed:" + relative)
        inputs[relative] = expected
    manifest = _json(read_snapshot(root, ARCHIVE + "manifest.json"))
    checkpoint_records = []
    for key, relative in CHECKPOINTS.items():
        expected = manifest["experts"][key]["checkpoint_hashes"][0]
        actual = sha(read_snapshot(root, relative))
        require(actual == expected, "checkpoint_bytes_changed:" + key)
        checkpoint_records.append({"id": key, "path": relative, "sha256": actual})
    metadata = {relative: sha(read_snapshot(root, relative)) for relative in (TRANSFORM, TCN_CONFIG)}
    metadata.update({relative: sha(read_snapshot(root, relative)) for relative in
        ("ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py",
         "ml/src/rhythm/fcn_model.py", "ml/src/rhythm/sequence_models.py")})
    payload = {"schema": "e5c_native_vote_protocol/1", "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_base": "5cc99df496717c561487315818f51dcd3e116f9a", "inputs": inputs,
        "implementation": {p: sha(read_snapshot(root, p)) for p in IMPLEMENTATION},
        "model_metadata": metadata, "checkpoints": checkpoint_records,
        "expert_order": list(EXPERTS), "P": list(P), "Q": list(Q),
        "operational_adjustment": "P", "primary": "P_to_Q", "robustness": "Q_to_P",
        "reliability": "macro_f1*sensitivity_AFIB", "weights": "reliability/sum_reliability",
        "decision": {"comparison": "AFIB iff mass>0.5; N iff mass<0.5", "tie": "inconclusive",
                     "missing_expert": "inconclusive_without_renormalization"},
        "criteria": {"macro_f1_min": .8, "sensitivity_AFIB_min": .8, "coverage": 1,
                     "FN_no_greater_than_V3": True, "both_directions_required": True},
        "population": {"n": 1154, "N": 1019, "AFIB": 135},
        "budget": {"offline_new_model_invocations": 0, "all_E5C_checkpoint_ceiling": 300,
                   "trained_execution_requires_separate_frozen_technical_protocol": True},
        "scope": "exploratory_reused_validation_not_independent_test", "test_access": False}
    output.mkdir(parents=True, exist_ok=False)
    write_new(output / "protocol.json", payload)
    return payload


def run(root, output):
    protocol_bytes = read_snapshot(root, str((output / "protocol.json").relative_to(root)))
    protocol = _json(protocol_bytes)
    for relative, expected in {**protocol["inputs"], **protocol["implementation"], **protocol["model_metadata"]}.items():
        require(sha(read_snapshot(root, relative)) == expected, "freeze_changed:" + relative)
    require(protocol["expert_order"] == list(EXPERTS) and protocol["P"] == list(P)
            and protocol["Q"] == list(Q), "protocol_population")
    cohort = _json(read_snapshot(root, ARCHIVE + "cohort.json"))
    manifest = _json(read_snapshot(root, ARCHIVE + "manifest.json"))
    rows = validate_cohort(cohort)
    comparisons = {"P_to_Q": evaluate_direction(cohort, P, Q), "Q_to_P": evaluate_direction(cohort, Q, P)}
    negative = _json(read_snapshot(root, ARCHIVE + "calibrators.json"))
    diagnostic = {"negative_slope_count": sum(c.get("negative_slope") is True for c in negative.values()),
        "native_voting_does_not_use_E5B_calibrators": True,
        "note": "No causal attribution: calibration, class imbalance and changed decision rule differ jointly."}
    per_participant = {p: {e: comparisons["P_to_Q" if p in Q else "Q_to_P"]["per_participant"][p]
                           for e in ["committee"]} for p in sorted(P + Q)}
    # Audit all member identities and training exclusions before emitting policy.
    checkpoints = protocol["checkpoints"]
    require(len(checkpoints) == 6 and len({c["sha256"] for c in checkpoints}) == 6, "duplicate_checkpoint")
    experts = []
    for name in EXPERTS:
        source = manifest["experts"][name]
        require(not set(source["training_participants"]).intersection(r["participant_id"] for r in rows), "training_population_leakage")
        members = [c for c in checkpoints if c["id"].startswith("C1_")] if name == "V3" else [c for c in checkpoints if c["id"] == name]
        require([c["sha256"] for c in members] == source["checkpoint_hashes"], "member_order_changed")
        experts.append({"id": name, "family": source["family"], "checkpoints": members,
            "preparation": source["preparation"], "weight": comparisons["P_to_Q"]["weights"][name],
            "fit_metrics": comparisons["P_to_Q"]["fit_metrics"][name],
            "reliability": comparisons["P_to_Q"]["reliability"][name],
            "native_rule": source["historical_rule"]})
    policy = {"schema": "e5c_committee_policy/1", "policy_id": POLICY_ID,
        "expert_order": list(EXPERTS), "experts": experts, "weights": comparisons["P_to_Q"]["weights"],
        "class_order": ["N", "AFIB"], "fit_participants": list(P),
        "fit_support_ids": comparisons["P_to_Q"]["fit_support_ids"],
        "reliability_formula": "macro_f1*sensitivity_AFIB", "calibration": None,
        "source_profile": {"dataset": "mitbih_original", "version": "1.0.0", "channel": "MLII", "unit": "mV", "fs": 360,
                           "window_seconds": 10, "stride_seconds": 10},
        "v3_threshold": V3_THRESHOLD, "vote_threshold": .5, "tie": "inconclusive",
        "missing_expert": "inconclusive_without_renormalization", "checkpoint_invocations_per_window": 6,
        "normalizer_path": TRANSFORM, "tcn_config_path": TCN_CONFIG,
        "model_metadata_hashes": protocol["model_metadata"],
        "scientific_protocol_sha256": sha(protocol_bytes), "archive_hashes": protocol["inputs"],
        "claims": {"clinical_validation": False, "independent_test": False, "superiority_demonstrated": False},
        "attribution": "atribución no calculada", "expert_review": "revisión experta pendiente"}
    result = {"schema": "e5c_native_vote_study/1", "protocol_sha256": sha(protocol_bytes),
        "policy_sha256_canonical": digest(policy), "comparisons": comparisons,
        "per_participant": per_participant, "prior_diagnostic": diagnostic,
        "criteria_met_both_directions": all(c["exploratory_criteria_met"] for c in comparisons.values()),
        "new_checkpoint_invocations": 0, "calibrations": 0, "weight_searches": 0,
        "limitations": ["validation previously reused for development and model selection",
                        "only two AFIB participants; Q has 9 AFIB supports", "same weights trained on 10 seconds",
                        "native individual CPU/GPU archived contexts differ; runtime parity pending",
                        "no physical device acquisition tested", "no proof of optimal duration or clinical validity"]}
    write_new(output / "policy.json", policy)
    write_new(output / "results.json", result)
    write_new(output / "receipt.json", {"schema": "e5c_offline_receipt/1", "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": {name: sha((output / name).read_bytes()) for name in ("protocol.json", "policy.json", "results.json")},
        "new_checkpoint_invocations": 0, "inputs": protocol["inputs"], "implementation": protocol["implementation"]})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("freeze", "evaluate"))
    args = parser.parse_args()
    output = ROOT / OUTPUT
    result = freeze(ROOT, output) if args.phase == "freeze" else run(ROOT, output)
    print(json.dumps({"phase": args.phase, "output": str(output),
                      "criteria_met_both_directions": result.get("criteria_met_both_directions")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
