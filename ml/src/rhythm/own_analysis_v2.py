"""Reproducible v2 threshold analysis of persisted development CPU outputs.

No forward, weight load or fit. Invocation is explicit and requires the signed
preregistration plus a separate pre-analysis hash seal for this orchestration
module. Window-level artifacts remain private; public-summary.json is aggregate.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path

from .own_decision_v2 import (create_policy, logit_margin, operational_metrics,
    precision_recall_summary, serialize_policy, stability_summary, sweep_thresholds)
from .own_evaluation_v2 import CONFIG, EVIDENCE, development_rows
from .own_worker import strict_json


SELF_PATH = "ml/src/rhythm/own_analysis_v2.py"
LIMITATIONS = [
    "Validation already selected epochs/architectures; threshold selection adds development reuse.",
    "This is not independent test, external validation or clinical validation.",
    "Validation AFIB is concentrated in records 203 and 217; windows are correlated observations.",
    "Same seed42-selected delta is applied to seeds43/44; no per-patient/source/seed cuts.",
    "No device efficacy can be inferred without independent device reference labels.",
    "Changing the threshold changes decisions, not score ordering or average precision.",
]


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read(path, maximum=32 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("analysis_input_file_invalid")
    return strict_json(path.read_bytes())


def _json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def _write(path, value):
    payload = value if isinstance(value, bytes) else _json_bytes(value)
    with Path(path).open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def validate_reports(reports, expected_rows):
    """Exact three-seed population identity before examining decision cutoffs."""
    if set(reports) != {42, 43, 44} or not expected_rows:
        raise ValueError("analysis_incomplete_three_seed_population")
    expected_ids = [row["window_id"] for row in expected_rows]
    if len(set(expected_ids)) != len(expected_ids):
        raise ValueError("analysis_duplicate_expected_window")
    tensor_hashes = {}
    for seed in (42, 43, 44):
        report = reports[seed]
        rows = report.get("rows")
        if (report.get("schema") != "own_nafib_v2_baseline_cpu/1.0.0" or report.get("seed") != seed
                or report.get("test_executed") is not False or report.get("all_tensors_equal_training") is not True
                or report.get("device") != "cpu" or report.get("batch") != 1
                or report.get("threads") != 4 or report.get("precision") != "float32"
                or not isinstance(rows, list) or len(rows) != len(expected_rows)):
            raise ValueError("analysis_baseline_identity")
        if [row.get("window_id") for row in rows] != expected_ids:
            raise ValueError("analysis_window_order_mismatch")
        for row, expected in zip(rows, expected_rows):
            projected = {"window_id": expected["window_id"], "record_id": expected["record_id"],
                         "group_id": expected["group_id"], "start_tick": expected["start_sample"],
                         "end_tick": expected["end_sample"], "target_class": expected["target_class"]}
            if any(row.get(key) != value for key, value in projected.items()):
                raise ValueError("analysis_reference_or_support_mismatch")
            if row.get("availability") == "available":
                margin = logit_margin(row.get("logits"))
                if row.get("predicted_class") != int(margin > 0.0):
                    raise ValueError("analysis_original_argmax_mismatch")
                scores = row.get("scores")
                if (not isinstance(scores, list) or len(scores) != 2
                        or any(type(value) not in (int, float) or not math.isfinite(value)
                               or not 0 <= value <= 1 for value in scores)
                        or abs(sum(scores) - 1) > 2e-6):
                    raise ValueError("analysis_score_shape")
                digest = row.get("tensor_sha256")
                if not isinstance(digest, str) or len(digest) != 64:
                    raise ValueError("analysis_tensor_identity")
                previous = tensor_hashes.setdefault(row["window_id"], digest)
                if previous != digest:
                    raise ValueError("analysis_tensor_changed_between_seeds")
            elif row.get("availability") == "unavailable":
                if (row.get("logits") is not None or row.get("scores") is not None
                        or row.get("predicted_class") is not None or not row.get("reason")):
                    raise ValueError("analysis_unavailable_has_prediction")
            else:
                raise ValueError("analysis_availability")
        reconstructed = operational_metrics([row["target_class"] for row in rows],
            [row["predicted_class"] if row["availability"] == "available" else None for row in rows])
        if report.get("metrics") != reconstructed:
            raise ValueError("analysis_persisted_metrics_mismatch")
    return reports


def metrics_at(rows, delta):
    labels = [row["target_class"] for row in rows]
    predictions = [int(logit_margin(row["logits"]) > delta)
                   if row["availability"] == "available" else None for row in rows]
    return operational_metrics(labels, predictions)


def _subgroups(rows, field, delta):
    return {group: metrics_at([row for row in rows if row[field] == group], delta)
            for group in sorted({row[field] for row in rows})}


def _quantile(ordered, proportion):
    if not ordered:
        return None
    position = (len(ordered) - 1) * proportion
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def distribution(values):
    values = sorted(values)
    return {"count": len(values), "min": values[0] if values else None,
            "q05": _quantile(values, 0.05), "q25": _quantile(values, 0.25),
            "median": _quantile(values, 0.5), "q75": _quantile(values, 0.75),
            "q95": _quantile(values, 0.95), "max": values[-1] if values else None}


def analyze_reports(reports, expected_rows):
    """Pure numerical orchestration, useful for artificial regression fixtures."""
    validate_reports(reports, expected_rows)
    representative = reports[42]["rows"]
    labels = [row["target_class"] for row in representative]
    logits = [row["logits"] if row["availability"] == "available" else None for row in representative]
    sweep = sweep_thresholds(labels, logits)
    selected_delta = sweep["selected"]["delta"] if sweep["selected"] else None
    by_seed, pr, distributions = {}, {}, {}
    for seed in (42, 43, 44):
        rows = reports[seed]["rows"]
        margins = [logit_margin(row["logits"]) if row["availability"] == "available" else None for row in rows]
        by_seed[seed] = {"checkpoint_sha256": reports[seed]["checkpoint_sha256"],
                         "delta_zero": {"metrics": metrics_at(rows, 0.0),
                                        "by_group": _subgroups(rows, "group_id", 0.0),
                                        "by_record": _subgroups(rows, "record_id", 0.0)},
                         "selected_policy": None}
        if selected_delta is not None:
            by_seed[seed]["selected_policy"] = {"delta": selected_delta,
                "metrics": metrics_at(rows, selected_delta),
                "by_group": _subgroups(rows, "group_id", selected_delta),
                "by_record": _subgroups(rows, "record_id", selected_delta)}
        pr[seed] = {"all": precision_recall_summary([row["target_class"] for row in rows], margins),
                    "by_record": {record: precision_recall_summary(
                        [row["target_class"] for row in rows if row["record_id"] == record],
                        [margin for row, margin in zip(rows, margins) if row["record_id"] == record])
                        for record in sorted({row["record_id"] for row in rows})}}
        grouped = defaultdict(lambda: {"margin": [], "score_afib": []})
        for row, margin in zip(rows, margins):
            if margin is None:
                continue
            for key in (f"class:{row['target_class']}",
                        f"record:{row['record_id']}/class:{row['target_class']}",
                        f"group:{row['group_id']}/class:{row['target_class']}"):
                grouped[key]["margin"].append(margin)
                grouped[key]["score_afib"].append(row["scores"][1])
        distributions[seed] = {key: {name: distribution(values) for name, values in group.items()}
                                for key, group in sorted(grouped.items())}
    zero_stability = stability_summary({seed: by_seed[seed]["delta_zero"]["metrics"] for seed in by_seed})
    selected_stability = (stability_summary({seed: by_seed[seed]["selected_policy"]["metrics"] for seed in by_seed})
                          if selected_delta is not None else None)
    # These are transparent compromises, never a fallback "selected" candidate.
    best_macro = max(sweep["rows"], key=lambda row: (row["metrics"]["macro_f1"],
                     row["metrics"]["specificity_operational"], -abs(row["delta"]), row["delta"]))
    fp_controlled = [row for row in sweep["rows"] if row["metrics"]["fp"] <= 50]
    best_recall = max(fp_controlled, key=lambda row: (row["metrics"]["recall_afib"],
                     row["metrics"]["macro_f1"], row["metrics"]["specificity_operational"],
                     -abs(row["delta"]), row["delta"])) if fp_controlled else None
    return {"schema": "own_nafib_decision_analysis/2.0.0", "representative_seed": 42,
            "selected_delta": selected_delta, "goals_met": selected_delta is not None,
            "sweep": sweep, "by_seed": by_seed, "precision_recall": pr,
            "distributions": distributions, "delta_zero_stability": zero_stability,
            "selected_policy_stability": selected_stability,
            "unselected_compromises": {"best_macro": best_macro,
                "best_recall_with_fp_at_most_50": best_recall,
                "selection_authorized_by_compromise": False,
                "fp_50_meaning": "Declared full-population count constraint; not a new selection goal."},
            "limitations": LIMITATIONS.copy(), "new_fits": 0, "forwards": 0, "test_executed": False}


def _plots(destination, analysis, reports):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.2})
    figure, axis = plt.subplots(figsize=(7.5, 5))
    for seed in (42, 43, 44):
        pr = analysis["precision_recall"][seed]["all"]
        points = pr["curve"]
        axis.step([0.0] + [point["recall_operational"] for point in points],
                  [1.0] + [point["precision"] for point in points], where="pre",
                  label=f"seed {seed}: AP={pr['average_precision_operational']:.4f}")
    axis.set(xlabel="AFIB recall — full eligible denominator", ylabel="AFIB precision",
             xlim=(0, 1), ylim=(0, 1.02), title="Development CPU · precision–recall (stepwise AP)")
    axis.legend()
    figure.tight_layout()
    figure.savefig(destination / "precision-recall.png", dpi=160)
    figure.savefig(destination / "precision-recall.svg")
    plt.close(figure)
    rows = analysis["sweep"]["rows"]
    figure, axis = plt.subplots(figsize=(9, 5))
    for name, label in (("macro_f1", "Macro-F1"), ("recall_afib", "AFIB recall"),
                        ("specificity_operational", "TN / N_total")):
        axis.plot([row["delta"] for row in rows], [row["metrics"][name] for row in rows], label=label)
    axis.axvline(0, color="grey", linestyle="--", label="v1 delta=0")
    if analysis["selected_delta"] is not None:
        axis.axvline(analysis["selected_delta"], color="black", linestyle=":", label="Selected seed42 delta")
    axis.set(xlabel="Binary64 logit margin cutoff delta", ylabel="Metric (full denominator)", ylim=(0, 1.02),
             title="Seed42 development threshold sweep")
    axis.legend()
    figure.tight_layout()
    figure.savefig(destination / "threshold-metrics.png", dpi=160)
    plt.close(figure)
    representative = reports[42]["rows"]
    records = sorted({row["record_id"] for row in representative})
    figure, axes = plt.subplots(math.ceil(len(records) / 2), 2, figsize=(11, 3 * math.ceil(len(records) / 2)), squeeze=False)
    for axis, record in zip(axes.flat, records):
        subset = [row for row in representative if row["record_id"] == record and row["availability"] == "available"]
        for target, name in ((0, "N"), (1, "AFIB")):
            values = [logit_margin(row["logits"]) for row in subset if row["target_class"] == target]
            if values:
                axis.hist(values, bins=25, alpha=0.55, label=f"{name}, n={len(values)}")
        axis.axvline(0, color="grey", linestyle="--")
        if analysis["selected_delta"] is not None:
            axis.axvline(analysis["selected_delta"], color="black", linestyle=":")
        axis.set(title=f"Record {record} · seed42", xlabel="Logit margin", ylabel="Window count")
        axis.legend()
    for axis in list(axes.flat)[len(records):]:
        axis.set_visible(False)
    figure.tight_layout()
    figure.savefig(destination / "margin-distributions-by-record.png", dpi=160)
    plt.close(figure)


def analyze(root):
    root = Path(root).resolve()
    evidence = root / EVIDENCE
    prereg = _read(evidence / "decision-preregistration.json")
    for relative, expected in prereg["implementation"].items():
        if _sha(root / relative) != expected:
            raise ValueError("analysis_preregistered_implementation_changed")
    seal = _read(evidence / "analysis-script-sha.json")
    if (seal.get("path") != SELF_PATH or seal.get("sha256") != _sha(root / SELF_PATH)
            or seal.get("preregistration_sha256") != _sha(evidence / "decision-preregistration.json")):
        raise ValueError("analysis_script_not_sealed")
    config = _read(root / CONFIG)
    _, populations = development_rows(root)
    inputs = {seed: evidence / f"baseline-cpu-seed{seed}.json" for seed in (42, 43, 44)}
    reports = {seed: _read(path) for seed, path in inputs.items()}
    analysis = analyze_reports(reports, populations["validation"])
    analysis["provenance"] = {"baseline_inputs": {str(seed): {"path": str(path.relative_to(root)), "sha256": _sha(path)}
                                                for seed, path in inputs.items()},
                              "analysis_script_sha256": _sha(root / SELF_PATH),
                              "preregistration_sha256": _sha(evidence / "decision-preregistration.json")}
    destination = evidence / "decision-analysis"
    destination.mkdir(mode=0o700)  # Exclusive campaign output; never overwrite/reselect.
    _write(destination / "analysis.json", analysis)
    _write(destination / "threshold-sweep.json", analysis["sweep"])
    with (destination / "threshold-sweep.csv").open("x", newline="") as stream:
        fields = ["delta", "delta_hex", "meets_goals", "tn", "fp", "fn", "tp", "unavailable_n", "unavailable_afib",
                  "coverage", "precision_afib", "recall_afib", "specificity_binary_available", "specificity_operational",
                  "f1_n", "f1_afib", "macro_f1"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in analysis["sweep"]["rows"]:
            writer.writerow({key: row[key] if key in row else row["metrics"][key] for key in fields})
    policy = None
    if analysis["goals_met"]:
        ids = [row["window_id"] for row in populations["validation"]]
        policy = create_policy(analysis["selected_delta"], policy_id="own-nafib-v2-c1-seed42-development-cut",
            checkpoint_sha256=reports[42]["checkpoint_sha256"], preparation_sha256=config["preparation"]["sha256"],
            population={"partition": "validation", "windows": len(ids), "afib": 135,
                        "ordered_window_ids_sha256": hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest(),
                        "baseline_cpu_sha256": _sha(inputs[42]), "selection_seed": 42, "independent_evaluation": False},
            service_revision=config["service_revision"])
        _write(destination / "decision-policy.json", serialize_policy(policy))
    _write(destination / "summary.json", {
        "schema": "own_nafib_decision_selection/2.0.0", "representative_seed": 42,
        "goals_met": analysis["goals_met"], "selected_policy": policy,
        "selected_delta": analysis["selected_delta"],
        "preregistration_sha256": analysis["provenance"]["preregistration_sha256"],
        "baseline_sha256": _sha(inputs[42]),
        "representative_metrics": analysis["by_seed"][42]["selected_policy"]["metrics"] if policy else None,
        "forwards": 0, "new_fits": 0, "test_executed": False})
    public = {key: analysis[key] for key in ("schema", "representative_seed", "selected_delta", "goals_met", "by_seed",
              "delta_zero_stability", "selected_policy_stability", "unselected_compromises", "limitations", "new_fits", "forwards", "test_executed")}
    public["average_precision"] = {seed: {key: value for key, value in analysis["precision_recall"][seed]["all"].items()
                                         if key != "curve"} for seed in (42, 43, 44)}
    public["cpu_gpu_comparison"] = {seed: {"max_logit_abs_difference": reports[seed].get("max_logit_abs_difference"),
        "max_score_abs_difference": reports[seed].get("max_score_abs_difference"),
        "class_disagreements": len(reports[seed].get("class_disagreements", [])),
        "allclose_failures": len(reports[seed].get("allclose_failures", []))} for seed in (42, 43, 44)}
    _write(destination / "public-summary.json", public)
    _plots(destination, analysis, reports)
    files = {path.name: _sha(path) for path in sorted(destination.iterdir()) if path.is_file()}
    _write(destination / "artifacts.json", {"files": files, "provenance": analysis["provenance"]})
    return {"directory": str(destination), "goals_met": analysis["goals_met"],
            "selected_delta": analysis["selected_delta"], "candidate_count": analysis["sweep"]["candidate_count"],
            "new_fits": 0, "forwards": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    print(json.dumps(analyze(parser.parse_args().root), allow_nan=False))
