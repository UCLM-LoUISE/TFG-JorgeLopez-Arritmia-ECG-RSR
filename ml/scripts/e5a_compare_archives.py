"""Reproduce E5-A from a fixed development-only archive allowlist.

Run from repository root: python -m ml.scripts.e5a_compare_archives --output
private/e5a-auditoria-ensemble/REVISION/diagnostics.json
Weights are hashed as bytes solely for provenance; never deserialized.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path

from ml.src.rhythm.e5a_archive import (
    ArchivedPrediction, CandidateSpec, CLASSES, SegmentIdentity,
    VALIDATION_RECORDS, compare_candidates, index_predictions, metrics, require,
)


BUILD = "ml/data/manifests/rhythm_development_build_v1.json"
COMMON = "ml/data/processed/rhythm_v1/development_build_v1/common_validation.jsonl"
REPORTS = "ml/reports/rhythm_v1/"
MODELS = "ml/models/rhythm_v1/"
OWN = "own_nafib_20261030_v1/"
C3 = "private/e4c3-mitbih-completo/"
PAIRED = "private/modelo-propio-fp-v3-20261030/ensemble-analysis/paired-predictions.json"
OWN_PREPARATION = "own_nafib_grid360_lowpass40_window_zscore/1.0.0"
IDENTITY_PREPARATION = "mitbih_mlii_identity_v1/1.0.0"
TARGET = Path("private/e5a-auditoria-ensemble")


class ArchiveReader:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.receipts = {}

    def path(self, relative):
        rel = Path(relative)
        require(not rel.is_absolute() and ".." not in rel.parts, "unsafe_input_path")
        path = self.root / rel
        require(path.resolve() == path.absolute() and path.is_file(), "input_missing_or_symlink")
        return path

    def hash(self, relative):
        path = self.path(relative)
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(block)
        self.receipts[relative] = {"sha256": h.hexdigest(), "bytes": path.stat().st_size}
        return h.hexdigest()

    def text(self, relative):
        require(Path(relative).suffix in {".json", ".jsonl", ".csv"}, "not_a_text_archive")
        self.hash(relative)
        return self.path(relative).read_text()

    def json(self, relative):
        return json.loads(self.text(relative))

    def jsonl(self, relative):
        return [json.loads(line) for line in self.text(relative).splitlines() if line.strip()]

    def verify(self, relative, expected_sha256):
        require(self.hash(relative) == expected_sha256, "archived_artifact_hash_changed:" + relative)


def write_new(root, relative, payload):
    """Exclusive evidence write, under E5-A only; reject symlinks and traversal."""
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, "unsafe_output_path")
    require(relative.is_relative_to(TARGET) and relative.suffix == ".json", "outside_e5a_evidence")
    root = Path(root).resolve()
    path = root / relative
    require(path.resolve() == path.absolute(), "output_symlink")
    require(not path.exists(), "output_exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def spec(name, family, hashes, preparation, score_kind="afib_score",
         decision="archived_label", state="COMPLETED"):
    return CandidateSpec(name, family, "rhythm_N_AFIB", CLASSES, "annotated_N_rhythm",
                         tuple(hashes), preparation, score_kind, decision, state)


def _class(value):
    return CLASSES[value] if type(value) is int and value in (0, 1) else None


def identity(record, start, end, label, records):
    require(record in VALIDATION_RECORDS, "not_authorized_validation")
    meta = records[record]
    require(meta["split"] == "validation", "record_split_disagreement")
    return SegmentIdentity("mitbih_original", "1.0.0", record, meta["group_id"], "validation",
                           meta["channel"]["name"], meta["channel"]["units"],
                           f"mitbih_original/1.0.0/{record}/source-index", start, end,
                           meta["fs_hz"], label)


def references(reader):
    build = reader.json(BUILD)
    require(build["identity"] == {"dataset_id": "mitbih_original", "version": "1.0.0"}, "dataset_changed")
    require(all(r["split"] in {"train", "validation"} for r in build["records"]), "reserved_record_in_build")
    records = {r["record_id"]: r for r in build["records"]}
    text = reader.text(COMMON)
    require(reader.receipts[COMMON]["sha256"] == build["artifacts"]["common_validation.jsonl"],
            "frozen_reference_hash_changed")
    refs = {}
    for row in map(json.loads, text.splitlines()):
        require(row["split"] == "validation" and row["group_id"] == records[row["record_id"]]["group_id"],
                "historical_reference_split_or_group_changed")
        key = row["window_id_10s"]
        require(key not in refs, "duplicate_reference_id")
        refs[key] = identity(row["record_id"], row["start_sample_10s"], row["end_sample"],
                             _class(row["target_class"]), records)
    return records, refs


def check_metrics_identity(meta, reader):
    require(meta["task_id"] == "rhythm_N_AFIB_v1" and meta["label_mapping"] == {"N": 0, "AFIB": 1},
            "incompatible_task_or_order")
    require(meta["channel"] == "MLII" and meta["units"] == "mV" and meta["fs_hz"] == 360
            and meta["duration_s"] == 10 and meta["stride_samples"] == 3600
            and meta["grid_origin_sample"] == 0 and meta["purity"] == 1.0
            and meta["split"] == "validation", "incompatible_historical_support")
    require(meta["reference_sha256"] == reader.receipts[COMMON]["sha256"], "reference_hash_mismatch")


def neural_preparation(family, configuration=None, transform=None):
    """Accredit the family-specific archived transform, without loading tensors."""
    if family == "FCN":
        require(transform is not None and transform.get("method") == "train_global_zscore_v1"
                and transform.get("dtype_output") == "float32" and transform.get("window_samples") == 3600,
                "fcn_training_transform_required")
        return "train_global_zscore_v1; train-fitted mu/sigma; float32; 3600 samples"
    require(family in {"BiLSTM", "TCN", "TST"} and configuration is not None, "unsupported_preparation_family")
    source = configuration["input"]
    require(source.get("preparation") == "identity" and source.get("dtype") == "float32"
            and source.get("window_samples") == 3600 and source.get("sampling_rate_hz") == 360
            and source.get("source_unit") == "mV", "identity_input_contract_changed")
    return IDENTITY_PREPARATION + "; float32; no external normalization"


def array_predictions(payload, ids_key, labels_key, refs, score_kind):
    """Columns within one archive are paired with their own IDs, never row-joined to another file."""
    ids, labels = payload[ids_key], payload[labels_key]
    scores = payload.get("scores", [None] * len(ids))
    reasons = payload.get("reasons", [None] * len(ids))
    require(len(ids) == len(labels) == len(scores) == len(reasons), "archive_column_length_mismatch")
    output = []
    for wid, label, score, reason in zip(ids, labels, scores, reasons):
        require(wid in refs, "prediction_id_not_authorized")
        output.append(ArchivedPrediction(refs[wid], _class(label), score, score_kind,
                                         "unavailable" if reason else "available", reason))
    index_predictions(refs.values(), output)
    return output


def c3_baseline(reader, records):
    protocol = reader.json(C3 + "protocol.json")
    require(protocol["lengths_seconds"] == [5, 7, 10] and protocol["stride_seconds"] == 5, "c3_design_changed")
    member_hashes = tuple(member["checkpoint_sha256"] for member in protocol["members"])
    jobs = {}
    expected = []
    counts = {"all_validation_10s_supports": 0, "excluded_nonbinary_validation_10s": 0}
    for job in protocol["jobs"]:
        require(job["split"] in {"train", "validation"}, "reserved_job")
        if job["kind"] != "common" or job["split"] != "validation" or job["length_seconds"] != 10:
            continue
        counts["all_validation_10s_supports"] += 1
        if job["reference"]["disposition"] != "pure_binary":
            counts["excluded_nonbinary_validation_10s"] += 1
            continue
        ident = identity(job["record_id"], job["start_tick"], job["end_tick"], job["reference"]["label"], records)
        require(job["channel_name"] == ident.channel and job["unit"] == ident.unit and
                job["group_id"] == ident.group_id and job["ticks_per_second"] == ident.ticks_per_second,
                "c3_identity_disagreement")
        jobs[job["job_id"]] = (job, ident)
        expected.append(ident)
    rows, hashes = [], set()
    # The archived campaign is explicitly development-only; refuse foreign splits.
    for result in reader.jsonl(C3 + "results.jsonl"):
        require(result["split"] in {"train", "validation"}, "reserved_result")
        if result["job_id"] not in jobs:
            continue
        job, ident = jobs[result["job_id"]]
        for field in ("record_id", "group_id", "split", "start_tick", "end_tick", "ticks_per_second",
                      "channel_name", "unit", "reference"):
            require(result[field] == job[field], "c3_result_identity_disagreement:" + field)
        cert = result.get("decision_certificate", {})
        if result["status"] == "COMPLETED":
            require(cert.get("rule") == "math_fsum_cpu_afib_scores_mean3_strict_gt" and
                    cert.get("tau") == 0.21533401574318606 and cert.get("tie") == "N",
                    "v3_decision_changed")
            prep = result["preparation"]
            require(prep["clock_id"] == f"mitbih_original/1.0.0/{ident.record_id}/clock/source-index",
                    "unaccredited_clock_alias")
            actual_hashes = tuple(member["checkpoint_sha256"] for member in result["members"])
            require(actual_hashes == member_hashes and result["ensemble_sha256"] == protocol["ensemble_sha256"],
                    "c3_model_identity_disagreement")
            hashes.add(actual_hashes)
        rows.append(ArchivedPrediction(ident, result.get("predicted_class"), result.get("ensemble_score"),
                                         "afib_score", "available" if result["status"] == "COMPLETED" else "unavailable",
                                         None if result["status"] == "COMPLETED" else result["status"]))
    require(len(hashes) == 1, "v3_checkpoint_identity_changed")
    baseline = spec("V3-C1-mean3", "CNN1D-C1-ensemble", next(iter(hashes)), OWN_PREPARATION,
                    decision="math.fsum(AFIB scores)/3 > 0.21533401574318606; tie N")
    return baseline, expected, rows, counts


def load_candidates(reader, refs, records):
    candidates = []
    configurations = (
        ("SVM-RBF-G2", "SVM-RBF", "issue127_classical_v1/issue127_svm_fit_01/", "predictions.json", "margin"),
        ("LightGBM-G2", "LightGBM", "issue127_classical_v1/issue127_lightgbm_fit_01/", "predictions.json", "afib_score"),
        ("FCN-Wang", "FCN", "issue123_fcn_v1/issue123_fcn_screening_01/", "reload_predictions.json", "afib_score"),
        ("BiLSTM-partial-FAILED", "BiLSTM", "issue136_bilstm_v1/issue136_bilstm_screening_01/", "selected_predictions.json", "afib_score"),
        ("TCN", "TCN", "issue136_tcn_v1/issue136_tcn_screening_01/", "selected_predictions.json", "afib_score"),
        ("TST-Zerveas", "TST", "issue137_tst_zerveas_v1/issue137_tst_screening_01/", "selected_predictions.json", "afib_score"),
    )
    for name, family, folder, filename, score_kind in configurations:
        source = REPORTS + folder + filename
        payload = reader.json(source)
        if family in {"SVM-RBF", "LightGBM"}:
            metrics_payload = reader.json(REPORTS + folder + "metrics.json")
            check_metrics_identity(metrics_payload["identity"], reader)
            model_hash = reader.hash(REPORTS + folder + "model.joblib")
            ids_key, labels_key = "window_ids", "labels"
            config_path = "ml/configs/rhythm_v1/" + ("svm_rbf_g2_v1.json" if family == "SVM-RBF" else "lightgbm_g2_v1.json")
            config = reader.json(config_path)
            preparation = config["data"]["evaluation_identity"]["preparation_ref"] + "; " + config["data"]["g2_ref"]
            if family == "SVM-RBF":
                require(config["scaler"]["fit_scope"] == "authorized_train_only", "svm_scaler_scope_changed")
                preparation += "; " + config["scaler"]["class"] + "; train-only fit"
            decision = ("SVC.predict(X), archived labels with classes [0,1]; decision_function margin separately"
                        if family == "SVM-RBF" else "LGBMClassifier.predict_proba(AFIB) > 0.5; tie N; checked against predict")
        else:
            check_metrics_identity(payload["metrics"]["identity"], reader)
            model_hash = reader.hash(MODELS + folder + "checkpoint.pt")
            ids_key, labels_key = "ids", "predictions"
            config_path = MODELS + folder + "executed_config.json"
            configuration = reader.json(config_path)
            if family == "FCN":
                transform_path = MODELS + folder + "transform.json"
                preparation = neural_preparation(family, transform=reader.json(transform_path))
                preparation += "; transform_sha256:" + reader.receipts[transform_path]["sha256"]
            else:
                preparation = neural_preparation(family, configuration=configuration)
                preparation += "; config_sha256:" + reader.receipts[config_path]["sha256"]
            decision = "torch.argmax(binary logits [N,AFIB]); tie N; AFIB softmax archived separately"
        final_result = reader.json(REPORTS + folder + "result.json")
        state = final_result["state"]
        if family in {"SVM-RBF", "LightGBM", "TCN", "TST"}:
            worker_path = REPORTS + folder + "worker_result.json"
            reader.verify(worker_path, final_result["worker_result_sha256"])
            artifacts = reader.json(worker_path)["payload"]["artifacts"]
            if family in {"SVM-RBF", "LightGBM"}:
                reader.verify(source, artifacts[filename])
                reader.verify(REPORTS + folder + "model.joblib", artifacts["model.joblib"])
            else:
                reader.verify(source, artifacts["reports/" + filename])
                reader.verify(MODELS + folder + "checkpoint.pt", artifacts["models/checkpoint.pt"])
                reader.verify(config_path, artifacts["models/executed_config.json"])
        elif family == "FCN":
            reader.verify(source, final_result["artifacts"][source])
            reader.verify(MODELS + folder + "checkpoint.pt", final_result["artifacts"][MODELS + folder + "checkpoint.pt"])
            reader.verify(transform_path, final_result["artifacts"][transform_path])
        candidate = spec(name, family, [model_hash], preparation, score_kind, decision=decision, state=state)
        rows = array_predictions(payload, ids_key, labels_key, refs, score_kind)
        candidates.append((candidate, list(refs.values()), rows, source))

    rf_source = REPORTS + "issue103_duration_v1/common_predictions.csv"
    rf_rows = []
    for row in csv.DictReader(io.StringIO(reader.text(rf_source))):
        if row["candidate_id"] != "rf_g2_10s":
            continue
        require(row["window_id"] in refs, "rf_unknown_support")
        ident = refs[row["window_id"]]
        require(row["record_id"] == ident.record_id and row["group_id"] == ident.group_id and
                int(row["end_sample"]) == ident.end_tick and int(row["duration_s"]) == 10 and
                _class(int(row["target_class"])) == ident.reference, "rf_identity_mismatch")
        rf_rows.append(ArchivedPrediction(ident, _class(int(row["predicted_class"])), None, "label_only"))
    g2 = reader.json("ml/configs/rhythm_v1/g2_features_v1.json")
    rf = spec("RF-G2-10s", "RandomForest", [reader.hash(MODELS + "issue103_duration_v1/rf_g2_10s.joblib")],
              g2["input"]["model_preprocessing_ref"] + "; g2_simple_ecg_v1; no feature standardization",
              "label_only", decision="RandomForestClassifier.predict(G2), classes [0,1]; archived labels")
    rf_result = reader.json(REPORTS + "issue103_duration_v1/rf_g2_10s_result.json")
    reader.verify(rf_result["model_ref"]["path"], rf_result["model_ref"]["sha256"])
    candidates.append((rf, list(refs.values()), rf_rows, rf_source))

    for family in ("C1", "C2"):
        for seed in (42, 43, 44):
            folder = OWN + f"{family}_seed{seed}/"
            source = REPORTS + folder + "predictions.json"
            payload = reader.json(source)
            result = reader.json(REPORTS + folder + "result.json")
            checkpoint = reader.hash(MODELS + folder + "checkpoint.pt")
            require(result["checkpoint_sha256"] == checkpoint, "own_checkpoint_hash_changed")
            require(len(payload["rows"]) == len(payload["predictions"]) == len(payload["scores"]), "own_columns_mismatch")
            rows = []
            for record, pred, scores in zip(payload["rows"], payload["predictions"], payload["scores"]):
                require(record["window_id"] in refs, "own_unknown_support")
                ident = refs[record["window_id"]]
                require(record["source_ref"] == {"dataset_id": ident.dataset, "version": ident.version,
                                                "record_id": ident.record_id} and record["split"] == ident.split and
                        record["group_id"] == ident.group_id and record["channel_name"] == ident.channel and
                        record["units"] == ident.unit and record["fs_hz"] == ident.ticks_per_second and
                        record["clock_id"] == f"{ident.dataset}/{ident.version}/{ident.record_id}/epoch_0" and
                        record["start_sample"] == ident.start_tick and record["end_sample"] == ident.end_tick and
                        _class(record["target_class"]) == ident.reference and record["reference_purity"] == 1.0 and
                        record["eligible"] is True, "own_identity_mismatch")
                score = scores[1] if isinstance(scores, list) and len(scores) == 2 else None
                rows.append(ArchivedPrediction(ident, _class(pred), score, "afib_score"))
            candidate = spec(f"{family}-seed{seed}", "CNN1D-" + family, [checkpoint], OWN_PREPARATION,
                             decision="historical argmax N/AFIB; tie N", state=result["status"])
            candidates.append((candidate, list(refs.values()), rows, source))

    # V2 changed the decision rule of C1 seed42, not its checkpoint.
    paired = reader.json(PAIRED)
    policy = reader.json("private/modelo-propio-v2-20261030/decision-analysis/decision-policy.json")
    baseline_cpu = reader.json("private/modelo-propio-v2-20261030/baseline-cpu-seed42.json")
    cpu = {r["window_id"]: r for r in baseline_cpu["rows"]}
    require(len(cpu) == len(baseline_cpu["rows"]), "duplicate_cpu_identity")
    rows = []
    for old in paired:
        require(old["window_id"] in refs, "v2_unknown_support")
        ident = refs[old["window_id"]]
        require(old["record_id"] == ident.record_id and old["group_id"] == ident.group_id and
                old["start_tick"] == ident.start_tick and old["end_tick"] == ident.end_tick and
                _class(old["target_class"]) == ident.reference, "v2_identity_mismatch")
        receipt = cpu[old["window_id"]]
        require(all(receipt[key] == old[key] for key in ("record_id", "group_id", "start_tick", "end_tick", "target_class")),
                "v2_cpu_identity_mismatch")
        if old["availability"] == "available":
            require(int(float(receipt["logits"][1]) - float(receipt["logits"][0]) > policy["delta"]) == old["v2_prediction"],
                    "v2_historical_policy_disagreement")
        rows.append(ArchivedPrediction(ident, _class(old["v2_prediction"]), receipt["scores"][1], "afib_score",
                                       old["availability"]))
    v2 = spec("V2-C1-seed42-cut", "CNN1D-C1", [policy["checkpoint_sha256"]], OWN_PREPARATION,
              decision=f"float64(logit_AFIB)-float64(logit_N) > {policy['delta']}; tie N")
    candidates.append((v2, list(refs.values()), rows, PAIRED))
    return candidates


def run(root):
    reader = ArchiveReader(root)
    records, refs = references(reader)
    baseline, expected, rows, counts = c3_baseline(reader, records)
    candidates = load_candidates(reader, refs, records)
    comparisons = []
    for candidate, candidate_expected, predictions, source in candidates:
        comparison = compare_candidates(baseline, candidate, expected, candidate_expected, rows, predictions)
        comparison["source"] = source
        comparison["candidate_spec"] = asdict(candidate)
        comparison["archive_execution_context"] = (
            "historical GPU evaluation; CPU/GPU equivalence and reload archived, no new parity in E5-A"
            if candidate.candidate_id.startswith(("C1-", "C2-")) else
            "historical CPU baseline" if candidate.candidate_id.startswith("V2-") else
            "historical candidate runner; see inventory for device and reload evidence")
        comparison["new_predictions_needed_for_pure_10_5"] = comparison["outside_baseline_only"]["windows"]
        comparison["new_predictions_needed_for_full_10_5"] = counts["all_validation_10s_supports"] - len(candidate_expected)
        comparisons.append(comparison)
    # Check the old V3 receipt without repeating its arithmetic or inference.
    old_v3 = reader.json(PAIRED)
    bp = index_predictions(expected, rows)
    old_vs_c3 = sum(_class(r["candidate_prediction"]) != bp[refs[r["window_id"]]].label for r in old_v3)
    for source in ("ml/src/rhythm/e5a_archive.py", "ml/scripts/e5a_compare_archives.py",
                   "ml/src/rhythm/classical_g2_models.py", "ml/src/rhythm/fcn_model.py",
                   "ml/src/rhythm/sequence_training.py", "ml/src/rhythm/tst_zerveas_experiment.py",
                   "ml/src/rhythm/own_campaign.py", "ml/src/rhythm/compare_duration.py"):
        reader.hash(source)
    return {"schema": "e5a_archive_complementarity/1.0.0", "baseline_spec": asdict(baseline),
            "execution": {"new_trained_inferences": 0, "model_deserializations": 0, "test_access": False,
                          "new_weights_computed": False, "new_thresholds_selected": False},
            "population": {**counts, "historical_10_10": len(refs), "current_10_5_pure": len(expected),
                           "records": sorted(VALIDATION_RECORDS), "split": "validation",
                           "independent_evaluation": False, "AFIB_participants": ["203", "217"]},
            "baseline_full_pure": metrics(expected, bp),
            "historical_V3_vs_C3_class_disagreements_on_exact_intersection": old_vs_c3,
            "comparisons": comparisons, "inputs": reader.receipts,
            "clock_aliases": {"historical": "mitbih_original/1.0.0/{record}/epoch_0",
                              "c3": "mitbih_original/1.0.0/{record}/clock/source-index",
                              "canonical": "mitbih_original/1.0.0/{record}/source-index",
                              "justification": "same original record/version, origin zero, integer sample ticks at 360Hz"},
            "limitations": ["Reused development validation; descriptive, not OOF or independent test.",
                            "Partial BiLSTM predictions retain FAILED campaign status.",
                            "C1 members and V2 share V3 checkpoints and are not additional independent experts.",
                            "Missing 10/5 supports are not filled from 10/10 predictions.",
                            "Historical labels retain historical decision rules; no common cutoff invented.",
                            "Per-participant binary Macro-F1 is non-estimable if a true class is absent."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.root)
    write_new(args.root, args.output, result)
    print(json.dumps({"output": args.output, "candidates": len(result["comparisons"]),
                      "population": result["population"], "execution": result["execution"]}, indent=2))


if __name__ == "__main__":
    main()
