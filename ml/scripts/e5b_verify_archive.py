"""Independently verify every archived web decision against frozen E5-B receipts.

Only JSON, Git blobs and an optional preserved ZIP are read. No checkpoint,
signal, estimator, runner or exporter is imported. Recalculation is arithmetic
replay of existing scores; it does not fit or select anything. SHA-256 establishes
integrity relative to an anchor, not a digital signature or external authority.
"""
from __future__ import annotations

import argparse
from collections import Counter
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import zipfile

from ml.scripts import e5b_audit as independent

AuditError = independent.AuditError
require = independent.insist
canonical_hash = independent.canonical_hash
compare = independent.compare
BLOCKS = {"P_to_Q": (independent.BLOCK_P, independent.BLOCK_Q),
          "Q_to_P": (independent.BLOCK_Q, independent.BLOCK_P)}
LEVELS = ("A", "B", "C_flat", "C_hier")
METHODS = ("uniform", "macro_f1", "joint")
CORE = ("manifest.json", "cohort.json", "calibrators.json", "evaluations.json",
        "candidates.json", "ledger.json", "summary.json", "audit.json",
        "audit-receipt.json", "freeze-receipt.json", "web/index.json")
PROTOCOL = "docs/ml/e5b_protocolo_propuesto.md"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exact_people(actual, expected, context):
    require(isinstance(actual, list) and all(isinstance(x, str) for x in actual)
            and len(actual) == len(set(actual)) and set(actual) == set(expected),
            context + ": exact_participant_set")


def read_snapshot(root, relative):
    """Walk pinned directory descriptors; never follow a swapped path component.

    O_NOFOLLOW on the final file alone is insufficient: a directory can become
    a symlink between validation and opening. Every ancestor is opened relative
    to its already-open parent, then its identity is checked again after reading.
    """
    relative = Path(relative)
    require(not relative.is_absolute() and relative.parts
            and not any(p in ("..", ".") for p in relative.parts), "unsafe_path")
    root = Path(root).absolute()
    require(".." not in root.parts, "unsafe_root")
    parts = root.parts[1:] + relative.parts
    opened, parents = [], []
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    try:
        parent = os.open(root.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        opened.append(parent)
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            opened.append(child)
            parents.append((parent, part, os.fstat(child)))
            parent = child
        before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        require(not stat.S_ISLNK(before.st_mode), "symlink_path")
        require(stat.S_ISREG(before.st_mode), "not_regular_file")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, "rb") as handle:
            require(identity(before) == identity(os.fstat(handle.fileno())), "file_changed_before_read")
            data = handle.read()
            after = os.fstat(handle.fileno())
        require(identity(before) == identity(after)
                == identity(os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)), "file_changed_during_read")
        for ancestor, name, expected in parents:
            actual = os.stat(name, dir_fd=ancestor, follow_symlinks=False)
            require(stat.S_ISDIR(actual.st_mode) and (actual.st_dev, actual.st_ino) == (expected.st_dev, expected.st_ino),
                    "directory_changed_during_read")
        return data
    except OSError as error:
        reason = "symlink_or_non_directory" if error.errno in (errno.ELOOP, errno.ENOTDIR) else "unsafe_or_unreadable_path"
        raise AuditError(reason) from error
    finally:
        for fd in reversed(opened):
            os.close(fd)


def _json(raw):
    def pairs(values):
        output = {}
        for key, value in values:
            require(key not in output, "duplicate_json_key:" + key)
            output[key] = value
        return output
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(AuditError("nonfinite_json:" + value)))


def _metrics(truth, predictions):
    result = independent.reconstruct_metrics(truth, predictions)
    result.update(row_order=["N", "AFIB"], column_order=["N", "AFIB", "unavailable"])
    return result


def _classify(score):
    return None if score is None else "AFIB" if score > .5 else "N"


def _agreement(experts):
    counts = {label: sum(e["vote"] == label for e in experts) for label in ("N", "AFIB")}
    counts["unavailable"] = sum(e["vote"] is None for e in experts)
    status = ("not_estimable" if counts["unavailable"] else
              "unanimous_N" if counts["N"] == len(experts) else
              "unanimous_AFIB" if counts["AFIB"] == len(experts) else
              "tie" if counts["N"] == counts["AFIB"] else
              "majority_N" if counts["N"] > counts["AFIB"] else "majority_AFIB")
    return {"status": status, "counts": counts,
            "weight_mass": {label: math.fsum(e["effective_weight"] for e in experts if e["vote"] == label)
                            for label in ("N", "AFIB")}}


def _leaf(expert, support_id, nominal, effective, evaluation, manifest, cohort, calibrators, transformed):
    info = manifest["experts"][expert]
    cal = calibrators[evaluation["calibrator_ids"][expert]]
    score = transformed[expert][support_id]
    return {"id": expert, "family": info["family"],
            "checkpoint_sha256": info["checkpoint_hashes"][0] if len(info["checkpoint_hashes"]) == 1 else None,
            "checkpoint_sha256s": info["checkpoint_hashes"],
            "preparation": json.dumps(info["preparation"], ensure_ascii=False, sort_keys=True),
            "calibrator": {"id": cal["id"], "sha256": canonical_hash(cal), "kind": cal["kind"],
                           "adjustment_participants": cal["fit_participants"], "slope": cal.get("coef"),
                           "intercept": cal.get("intercept"), "parameters": cal["parameters"],
                           "clip": cal["clip"], "negative_slope": cal["negative_slope"], "version": cal["schema"]},
            "native_score": cohort["native_scores"][expert][support_id], "native_kind": info["score_kind"],
            "native_prediction": cohort["native_predictions"][expert][support_id],
            "transformed_score": score, "vote": _classify(score), "nominal_weight": nominal,
            "effective_weight": effective, "contribution": None if score is None else score * effective,
            "status": "unavailable" if score is None else "available"}


def _expert_compare(expected, actual, path):
    # Human-readable labels are presentation, not provenance. Every scientific
    # field is compared; participant ordering does not change population identity.
    actual = dict(actual)
    actual.pop("label", None)
    if expected.get("calibrator") is not None:
        actual["calibrator"] = dict(actual["calibrator"])
        people = expected["calibrator"]["adjustment_participants"]
        exact_people(actual["calibrator"]["adjustment_participants"], people, path + ".calibrator")
        actual["calibrator"]["adjustment_participants"] = people
    if "leaves" in expected:
        children = actual.pop("leaves")
        require(len(children) == len(expected["leaves"]), path + ": leaf_count")
        for number, (left, right) in enumerate(zip(expected["leaves"], children)):
            _expert_compare(left, right, path + f".leaves[{number}]")
        expected = {key: value for key, value in expected.items() if key != "leaves"}
    compare(expected, actual, path, independent.SCORE_TOLERANCE)


def verify_decision(row, support, evaluation, manifest, cohort, calibrators, transformed, weighting, *, hashes=None):
    """Rebuild every numeric opinion before independently checking the reference."""
    rid = evaluation["rep_id"]
    fit, testing = BLOCKS[rid]
    sid = support["id"]
    require(row["id"] == sid and row["configuration_id"] == evaluation["id"], "decision_identity")
    require(support["participant"] in testing, "decision_wrong_evaluation_block")
    manifest_hash, cohort_hash = hashes or (canonical_hash(manifest), canonical_hash(cohort))
    expected_identity = {"dataset": "mitbih", "dataset_original": "mitbih_original", "version": support["version"],
                         "record_id": support["record_id"], "participant_id": support["record_id"],
                         "participant_group_id": support["participant_id"], "split": "validation",
                         "channel": "MLII", "unit": "mV", "source_ref": support["source_ref"],
                         "clock_id": support["clock_id"], "signal_epoch_id": support["clock_id"],
                         "execution_id": "e5b:" + manifest_hash, "session_id": "archived:" + rid,
                         "window_id": sid, "start_tick": support["start_tick"], "end_tick": support["end_tick"],
                         "sample_rate": 360, "duration_seconds": 10, "stride_seconds": 10}
    compare(expected_identity, row["identity"], "identity")
    actual_weighting = dict(row["weighting"])
    for key, people in (("adjustment_participants", fit), ("evaluation_participants", testing)):
        exact_people(actual_weighting[key], people, "weighting." + key)
        actual_weighting[key] = weighting[key]
    # Display explanations are prose; all provenance and numeric metrics remain exact.
    actual_weighting.pop("explanation", None)
    compare(weighting, actual_weighting, "weighting")
    expected_experts = []
    for block, weight in zip(evaluation["block_order"], evaluation["weights"]):
        members = evaluation["blocks"][block]
        if len(members) == 1:
            expected_experts.append(_leaf(members[0], sid, weight, weight, evaluation, manifest,
                                          cohort, calibrators, transformed))
            continue
        leaves = [_leaf(member, sid, 1 / len(members), weight / len(members), evaluation,
                        manifest, cohort, calibrators, transformed) for member in members]
        values = [leaf["transformed_score"] for leaf in leaves]
        score = None if None in values else math.fsum(values) / len(values)
        expected_experts.append({"id": "family:" + block, "family": block, "native_score": None,
                                "native_kind": "family_mean_of_calibrated_scores", "calibrator": None,
                                "preparation": "Preparación individual conservada; media interna fija de scores calibrados.",
                                "checkpoint_sha256s": [h for leaf in leaves for h in leaf["checkpoint_sha256s"]],
                                "transformed_score": score, "vote": _classify(score), "nominal_weight": weight,
                                "effective_weight": weight, "contribution": None if score is None else score * weight,
                                "status": "unavailable" if score is None else "available", "leaves": leaves})
    require(len(row["experts"]) == len(expected_experts), "expert_count")
    for number, (expected, actual) in enumerate(zip(expected_experts, row["experts"])):
        _expert_compare(expected, actual, f"experts[{number}]")
    missing = [e["id"] for e in expected_experts if e["status"] != "available"]
    score = None if missing else math.fsum(e["contribution"] for e in expected_experts)
    result = {"status": "unavailable" if missing else "available", "decision": _classify(score),
              "score": score, "threshold": .5, "operator": ">", "missing": missing}
    compare(result, row["result"], "result", independent.SCORE_TOLERANCE)
    compare(_agreement(expected_experts), row["agreement"], "agreement", independent.SCORE_TOLERANCE)
    hierarchical = any("leaves" in expert for expert in expected_experts)
    require(("leaf_agreement" in row) == hierarchical, "family_vs_leaf_agreement")
    if hierarchical:
        compare(_agreement([leaf for expert in expected_experts for leaf in expert.get("leaves", [expert])]),
                row["leaf_agreement"], "leaf_agreement", independent.SCORE_TOLERANCE)
    compare({"label": support["truth"]}, row["reference"], "reference")
    compare({"signal_attribution": "not_calculated", "expert_review": "pending"}, row["explanation"], "explanation")
    compare({"manifest_sha256": manifest_hash, "cohort_sha256": cohort_hash,
             "model_execution_context": cohort["execution_context"], "kind": "archived_experimental",
             "calibrator_ids": evaluation["calibrator_ids"]}, row["provenance"], "provenance")
    require(row["timings"]["base_inference"] == "not_measured", "invented_base_inference_time")
    return result


def verify_archive(campaign, repo_root, *, strict_population=True, original_zip=None,
                   expected_zip_sha256=None, expected_index_sha256=None, expected_manifest_sha256=None,
                   historical_commit=None):
    """Verify a full snapshot. Optional external pins/copy are reported explicitly."""
    require(original_zip is not None or expected_zip_sha256 is None, "zip_pin_requires_preserved_zip")
    campaign, repo_root = Path(campaign), Path(repo_root)
    hashes, raw_inputs, inputs = {}, {}, {}
    for name in CORE:
        raw_inputs[name] = read_snapshot(campaign, name)
        hashes[name] = sha(raw_inputs[name])
        inputs[name] = _json(raw_inputs[name])
    manifest, cohort, calibrators = (inputs[name] for name in ("manifest.json", "cohort.json", "calibrators.json"))
    index, seal, audit = (inputs[name] for name in ("web/index.json", "audit-receipt.json", "audit.json"))
    mh, ch = canonical_hash(manifest), canonical_hash(cohort)
    if expected_manifest_sha256 is not None:
        require(mh == expected_manifest_sha256, "external_manifest_anchor")
    if expected_index_sha256 is not None:
        require(hashes["web/index.json"] == expected_index_sha256, "external_index_anchor")
    require(inputs["freeze-receipt.json"]["manifest_hash"] == mh
            and inputs["freeze-receipt.json"]["cohort_hash"] == ch
            and manifest["cohort_hash"] == ch, "freeze_canonical_hash_chain")
    require(seal["schema"] == "e5b_audit_seal/1" and audit["schema"] == "e5b_independent_audit/1"
            and audit["status"] == "passed", "historical_audit_contract")
    required_seal = set(CORE) - {"audit-receipt.json", "freeze-receipt.json", "web/index.json"}
    require(set(seal["inputs"]) == required_seal, "audit_seal_inventory")
    for name, expected in seal["inputs"].items():
        require(hashes[name] == expected, "historical_audit_bytes:" + name)
    require(index["schema"] == "e5b-archive-index/1.0" and index["manifest_sha256"] == mh
            and index["archive_id"] == "e5b-" + mh[:16], "index_campaign_manifest")
    require(index["provenance"]["audit_sha256"] == hashes["audit.json"]
            and index["provenance"]["cohort_n"] == len(cohort["supports"])
            and index["provenance"]["kind"] == "archived_experimental"
            and index["provenance"]["unavailable_configurations"] == [], "index_provenance")
    support_map, people, composition = independent._validate_cohort(manifest, cohort, strict_population)
    independent._validate_sets(manifest)
    repeats = independent._validate_repetitions(manifest)
    independent._validate_calibrators(manifest, cohort, support_map, calibrators, repeats)
    for rid, (fit, testing) in BLOCKS.items():
        exact_people(repeats[rid]["fit_participants"], fit, rid + ".fit")
        exact_people(repeats[rid]["evaluation_participants"], testing, rid + ".evaluation")
    expected_configs = {"/".join((rid, level, method)) for rid in BLOCKS for level in LEVELS for method in METHODS}
    configs = index["configurations"]
    require(len(configs) == 24 and {c["id"] for c in configs} == expected_configs, "exact_24_configurations")
    evaluations = {e["id"]: e for e in inputs["evaluations.json"]}
    require(len(evaluations) == len(inputs["evaluations.json"]), "duplicate_evaluation")
    transformed = {}
    for rid, (fit, _) in BLOCKS.items():
        transformed[rid] = {}
        for expert, info in manifest["experts"].items():
            cid = rid + "/" + expert
            cal = calibrators[cid]
            exact_people(cal["fit_participants"], fit, cid)
            require(cal["id"] == cid and cal["expert"] == expert, "calibrator_repetition_expert")
            transformed[rid][expert] = {
                sid: independent.calibrated_score(cohort["native_scores"][expert][sid], info["score_kind"], cal["coef"], cal["intercept"])
                if cal["status"] == "completed" else None for sid in support_map}
    checked, total, filenames = [], 0, set()
    zip_file = zipfile.ZipFile(original_zip) if original_zip else None
    zip_hash = None
    zip_checked = 0
    try:
        if zip_file:
            with open(original_zip, "rb") as stream:
                zip_hash = hashlib.file_digest(stream, "sha256").hexdigest()
            if expected_zip_sha256:
                require(zip_hash == expected_zip_sha256, "external_zip_anchor")
            names = zip_file.namelist()
            require(len(names) == len(set(names)), "duplicate_zip_member")
            for name, raw in raw_inputs.items():
                require(zip_file.read(campaign.name + "/" + name) == raw, "preserved_zip_mismatch:" + name)
                zip_checked += 1
        for config in configs:
            cid, rid = config["id"], config["fold"]
            require(rid in BLOCKS and cid == "/".join((rid, config["level"], config["weighting"])), "configuration_identity")
            filename = config["decisions_file"]
            require(filename == cid.replace("/", "__") + ".json" and filename not in filenames, "configuration_filename")
            filenames.add(filename)
            path = "web/" + filename
            raw = read_snapshot(campaign, path)
            hashes[path] = sha(raw)
            require(hashes[path] == config["decisions_sha256"], "decision_file_hash:" + cid)
            if zip_file:
                require(zip_file.read(campaign.name + "/" + path) == raw, "preserved_zip_mismatch:" + path)
                zip_checked += 1
            payload = _json(raw)
            require(payload["schema"] == "e5b-archive-decisions/1.0" and payload["configuration_id"] == cid, "decision_contract")
            evaluation = evaluations[cid]
            fit, testing = BLOCKS[rid]
            exact_people(evaluation["fit_participants"], fit, cid + ".fit")
            exact_people(evaluation["evaluation_participants"], testing, cid + ".evaluation")
            require(evaluation["rep_id"] == rid and evaluation["level"] == config["level"]
                    and evaluation["method"] == config["weighting"] and evaluation["status"] == "completed"
                    and evaluation["sensitivity"] is False, "evaluation_identity")
            spec = manifest["sets"][config["level"]]
            compare(spec["blocks"], evaluation["blocks"], "evaluation.blocks")
            compare(spec["block_order"], evaluation["block_order"], "evaluation.block_order")
            expected_ids = {sid for sid, support in support_map.items() if support["participant"] in testing}
            ids = evaluation["ids"]
            require(set(ids) == expected_ids and len(ids) == len(expected_ids), "evaluation_supports")
            leaves = [expert for group in evaluation["blocks"].values() for expert in group]
            compare({e: rid + "/" + e for e in leaves}, evaluation["calibrator_ids"], "evaluation.calibrators")
            independent.aggregate([0.] * len(evaluation["block_order"]), evaluation["weights"])
            fit_ids = [sid for sid, support in support_map.items() if support["participant"] in fit]
            fit_metrics = {}
            for block in evaluation["block_order"]:
                scores = [math.fsum(transformed[rid][e][sid] for e in evaluation["blocks"][block]) / len(evaluation["blocks"][block]) for sid in fit_ids]
                fit_metrics[block] = _metrics([support_map[sid]["truth"] for sid in fit_ids], [_classify(v) for v in scores])
            candidate_id = evaluation["selected_candidate_id"]
            selected = next((c for c in inputs["candidates.json"][rid][config["level"]] if c["id"] == candidate_id), None)
            require(candidate_id is None or selected is not None, "missing_selected_candidate")
            method = evaluation["method"]
            if method == "uniform":
                compare([1 / len(spec["block_order"])] * len(spec["block_order"]), evaluation["weights"], "uniform_weights")
            elif method == "macro_f1":
                values = [fit_metrics[b]["macro_f1"] for b in spec["block_order"]]
                compare([v / math.fsum(values) for v in values], evaluation["weights"], "proportional_weights")
            else:
                require(selected is not None, "joint_selected_candidate_required")
                compare(selected["weights"], evaluation["weights"], "selected_weights")
            weighting = {"method": evaluation["method"], "vector_id": candidate_id or evaluation["method"],
                         "adjustment_participants": evaluation["fit_participants"],
                         "individual_adjustment_metrics": fit_metrics, "selection_metric": selected["metrics"] if selected else None,
                         "evaluation_metrics": evaluation["metrics"], "evaluation_participants": evaluation["evaluation_participants"]}
            rows = payload["decisions"]
            require(len(rows) == config["count"] == len(ids) and [r["id"] for r in rows] == ids, "configuration_support_inventory")
            results = []
            for row, sid in zip(rows, ids):
                try:
                    results.append(verify_decision(row, support_map[sid], evaluation, manifest, cohort,
                                                   calibrators, transformed[rid], weighting, hashes=(mh, ch)))
                except (KeyError, TypeError, ValueError) as error:
                    raise AuditError(cid + "/" + sid + ": " + str(error)) from error
            compare([r["score"] for r in results], evaluation["reported_scores"], cid + ".scores", independent.SCORE_TOLERANCE)
            compare([r["decision"] for r in results], evaluation["decisions"], cid + ".decisions")
            compare(_metrics([support_map[sid]["truth"] for sid in ids], [r["decision"] for r in results]), evaluation["metrics"], cid + ".metrics")
            checked.append({"id": cid, "decisions": len(rows), "participants": sorted(testing),
                            "support_ids_sha256": canonical_hash(ids), "sha256": hashes[path], "status": "passed"})
            total += len(rows)
    finally:
        if zip_file:
            zip_file.close()
    git_evidence = None
    if historical_commit:
        require(len(historical_commit) == 40 and all(c in "0123456789abcdef" for c in historical_commit), "git_commit_id")
        def blob(path):
            return subprocess.check_output(["git", "show", historical_commit + ":" + path], cwd=repo_root)
        require(sha(blob(PROTOCOL)) == manifest["scientific_protocol_sha256"], "historical_protocol_hash")
        for path, expected in manifest["code_hashes"].items():
            require(sha(blob(path)) == expected, "historical_code_hash:" + path)
        require(manifest["code_hashes"]["ml/scripts/e5b_audit.py"] == seal["auditor_sha256"] == audit["auditor_sha256"], "historical_auditor_hash")
        git_evidence = {"commit": historical_commit, "protocol_sha256": manifest["scientific_protocol_sha256"],
                        "code_blobs_verified": len(manifest["code_hashes"]), "manifest_committed": False}
    if strict_population:
        require(total == 13848 and Counter(c["decisions"] for c in checked) == {509: 12, 645: 12}, "frozen_archive_counts")
    # Verify that original files still identify the same snapshot after the full audit.
    for path, expected in hashes.items():
        require(sha(read_snapshot(campaign, path)) == expected, "file_changed_during_audit:" + path)
    return {"schema": "e5b_archive_independent_verification/1", "status": "passed",
            "population": len(support_map), "composition": composition, "participants": people,
            "configurations": checked, "configuration_count": len(checked), "errors": [], "decisions_checked": total,
            "distinct_supports": len(support_map), "unique_leaf_checkpoints": 13,
            "calibrators_checked": len(calibrators), "canonical_hashes": {"manifest": mh, "cohort": ch},
            "byte_hashes": hashes, "historical_audit_reused": hashes["audit.json"],
            "trust": {"explicit_manifest_pin": expected_manifest_sha256, "explicit_index_pin": expected_index_sha256,
                      "preserved_zip_sha256": zip_hash, "zip_entries_compared": zip_checked,
                      "zip_hash_pinned": expected_zip_sha256 is not None, "historical_git": git_evidence,
                      "digital_signature": False, "external_authenticity_proven": False,
                      "limitation": "Local preserved copies and Git blobs establish reproducible correspondence; no independent authority or signature authenticates the data."},
            "new_model_inferences": 0, "new_calibrations": 0, "new_weight_searches": 0,
            "tolerances": {"scores": 1e-10, "metrics": 1e-12}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output", required=True)
    parser.add_argument("--original-zip")
    parser.add_argument("--expected-zip-sha256")
    parser.add_argument("--expected-index-sha256")
    parser.add_argument("--expected-manifest-sha256")
    parser.add_argument("--historical-commit")
    args = parser.parse_args(argv)
    output = Path(args.output)
    require(not output.exists(), "receipt_already_exists")
    result = verify_archive(args.campaign, args.repo_root, original_zip=args.original_zip,
                            expected_zip_sha256=args.expected_zip_sha256,
                            expected_index_sha256=args.expected_index_sha256,
                            expected_manifest_sha256=args.expected_manifest_sha256,
                            historical_commit=args.historical_commit)
    result["verifier_sha256"] = sha(Path(__file__).read_bytes())
    result["independent_arithmetic_sha256"] = sha(Path(independent.__file__).read_bytes())
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "configurations": result["configuration_count"],
                      "decisions_checked": result["decisions_checked"], "output": str(output)}))


if __name__ == "__main__":
    main()
