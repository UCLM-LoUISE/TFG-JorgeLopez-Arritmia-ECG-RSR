"""Private, read-only diagnosis of the preserved v2 classifier's FP/FN.

Uses existing CPU predictions, the existing threshold sweep and development-only
references. No model, checkpoint, ensemble, training or forward is executed.
RAW and cached tensors are plotted unchanged; descriptions are not diagnoses.
The output directory is exclusive: a failed/partial attempt is never replaced.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys

from .own_decision_v2 import logit_margin, operational_metrics, validate_policy


VALIDATION_RECORDS = frozenset({"108", "116", "118", "203", "209", "212", "217", "233"})
BUILD = "ml/data/processed/rhythm_v1/development_build_v1"
BUILD_MANIFEST = "ml/data/manifests/rhythm_development_build_v1.json"
RAW = "ml/data/raw/mitbih_original/1.0.0"
V1 = "ml/reports/rhythm_v1/own_nafib_20261030_v1"
V2 = "private/modelo-propio-v2-20261030"
DESTINATION = "private/modelo-propio-fp-v3-20261030/diagnosis"
SELF = "ml/src/rhythm/own_error_diagnosis_v3.py"
LIMITATIONS = [
    "Descriptive analysis of reused development data, not independent evaluation.",
    "N is a binary rhythm reference, not absence of ectopia, artefact or disease.",
    "Reference symbols and visual inspection are not new clinical adjudication.",
    "QC descriptors and rhythm-transition proximity do not establish error causality.",
    "Consecutive erroneous windows are not independent patients or false alarms/hour.",
    "No ensemble, forward, fit, test access or new human acquisition in this diagnostic.",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_path(root, relative):
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, "unsafe_relative_path")
    path = root / relative
    require(path.absolute() == path.resolve() and path.is_file(), "input_missing_or_symlink")
    return path


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read(root, relative, expected=None):
    path = safe_path(root, relative)
    if expected is not None:
        require(sha(path) == expected, "input_hash_changed:" + str(relative))
    return json.loads(path.read_text())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def write(path, value):
    payload = value if isinstance(value, bytes) else (json.dumps(
        value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def audit_rows(expected, predictions, delta):
    """Exact ordered join; missing/unavailable rows keep their denominator."""
    require(len(expected) == len(predictions), "row_count_mismatch")
    require(len({row["window_id"] for row in expected}) == len(expected), "duplicate_window")
    seen_supports, output = set(), []
    for source, prediction in zip(expected, predictions):
        require(source["record_id"] in VALIDATION_RECORDS and source["split"] == "validation",
                "not_authorized_validation")
        projected = {"window_id": source["window_id"], "record_id": source["record_id"],
                     "group_id": source["group_id"], "start_tick": source["start_sample"],
                     "end_tick": source["end_sample"], "target_class": source["target_class"]}
        require(all(prediction.get(key) == value for key, value in projected.items()), "row_identity_changed")
        support = (source["record_id"], source["start_sample"], source["end_sample"])
        require(support not in seen_supports, "duplicate_support")
        seen_supports.add(support)
        label = source["target_class"]
        require(label in (0, 1) and source.get("eligible") is True and source["duration_s"] == 10
                and source["target_purity"].get("(AFIB" if label else "(N") == 1
                and source["end_sample"] - source["start_sample"] == 3600
                and source["start_sample"] % 3600 == 0, "reference_contract_changed")
        availability = prediction.get("availability")
        if availability == "available":
            margin = logit_margin(prediction["logits"])
            old, new = int(margin > 0), int(margin > delta)
            scores = prediction.get("scores")
            require(prediction.get("predicted_class") == old and isinstance(scores, list) and len(scores) == 2
                    and all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in scores)
                    and abs(sum(scores) - 1) <= 2e-6, "persisted_output_invalid")
            reason = None
        else:
            require(availability == "unavailable" and prediction.get("reason"), "invalid_unavailability")
            require(prediction.get("logits") is None and prediction.get("scores") is None
                    and prediction.get("predicted_class") is None, "unavailable_has_output")
            margin, old, new, reason = None, None, None, prediction["reason"]
        outcome = ("unavailable" if new is None else
                   ("TP" if new else "FN") if label else ("FP" if new else "TN"))
        output.append({**projected, "start_s": source["start_sample"] / 360,
            "end_s": source["end_sample"] / 360, "reference_rhythm": "(AFIB" if label else "(N",
            "reference_purity": source["reference_purity"], "availability": availability,
            "availability_reason": reason, "technical_quality": source["technical_quality"],
            "v1_class_index": old, "v2_class_index": new, "v2_outcome": outcome,
            "logits": prediction.get("logits"), "scores": prediction.get("scores"),
            "margin": margin, "delta": delta, "tensor_sha256": prediction.get("tensor_sha256")})
    return output


def reference_context(start, end, episodes, length):
    """True annotated changes only; record limits are reported separately."""
    cursor, previous_label, changes, intersections = 0, None, [], []
    for index, episode in enumerate(episodes):
        a, b, label = episode["start_sample"], episode["end_sample"], episode["label"]
        require(type(a) is int and type(b) is int and a == cursor and a < b <= length,
                "episode_partition_invalid")
        if index and label != previous_label:
            changes.append(a)
        if a < end and b > start:
            intersections.append({"start_tick": max(start, a), "end_tick": min(end, b), "label": label})
        cursor, previous_label = b, label
    require(cursor == length and 0 <= start < end <= length, "episode_coverage_invalid")
    previous = [tick for tick in changes if tick <= start]
    following = [tick for tick in changes if tick >= end]
    inside = [tick for tick in changes if start < tick < end]
    distances = [max(start - tick, tick - end, 0) / 360 for tick in changes]
    return {"intersections": intersections, "within_window_change_count": len(inside),
            "distance_from_previous_change_s": (start - previous[-1]) / 360 if previous else None,
            "distance_to_next_change_s": (following[0] - end) / 360 if following else None,
            "nearest_change_distance_s": min(distances) if distances else None,
            "record_start_distance_s": start / 360, "record_end_distance_s": (length - end) / 360}


def error_runs(rows):
    """Runs of unique FP/FN supports; never bridge exclusions or record changes."""
    result, current = [], None
    for row in sorted(rows, key=lambda r: (r["record_id"], r["start_tick"])):
        if row["v2_outcome"] not in ("FP", "FN"):
            current = None
            continue
        if (current is None or current["record_id"] != row["record_id"]
                or current["outcome"] != row["v2_outcome"] or current["end_tick"] != row["start_tick"]):
            current = {"record_id": row["record_id"], "outcome": row["v2_outcome"],
                       "start_tick": row["start_tick"], "end_tick": row["end_tick"], "window_ids": []}
            result.append(current)
        current["end_tick"] = row["end_tick"]
        current["window_ids"].append(row["window_id"])
    for run in result:
        run["windows"] = len(run["window_ids"])
        run["duration_of_erroneous_support_s"] = (run["end_tick"] - run["start_tick"]) / 360
    return result


def descriptive_frontier(sweep_rows, n_total=1019, afib_total=135):
    """Select descriptive rows from the preserved sweep; never create new cuts."""
    require(bool(sweep_rows), "empty_existing_sweep")
    for row in sweep_rows:
        m = row["metrics"]
        require(m["n_total"] == n_total and m["afib_total"] == afib_total and m["coverage"] == 1
                and m["tn"] + m["fp"] == n_total and m["tp"] + m["fn"] == afib_total,
                "sweep_population_changed")
    def choose(condition, prefer_recall=False):
        candidates = [r for r in sweep_rows if condition(r["metrics"])]
        if not candidates:
            return None
        def key(r):
            m = r["metrics"]
            counts = (-m["tp"], m["fp"]) if prefer_recall else (m["fp"], -m["tp"])
            return (*counts, -m["macro_f1"], abs(r["delta"]), -r["delta"])
        return min(candidates, key=key)
    constraints = []
    for percent in (95, 98, 99):
        constraints.append({"constraint": f"specificity_at_least_{percent}_percent",
            "selected_descriptive_row": choose(lambda m, p=percent: m["tn"] * 100 >= p * n_total, True)})
    for percent in (80, 85, 90):
        constraints.append({"constraint": f"sensitivity_at_least_{percent}_percent",
            "selected_descriptive_row": choose(lambda m, p=percent: m["tp"] * 100 >= p * afib_total)})
    floor = choose(lambda m: m["fn"] <= 13)
    # Pareto points have no other persisted point with <=FP and <=FN, one strict.
    points, best_fn = [], math.inf
    for row in sorted(sweep_rows, key=lambda r: (r["metrics"]["fp"], r["metrics"]["fn"],
                                                abs(r["delta"]), -r["delta"])):
        if row["metrics"]["fn"] < best_fn:
            points.append(row)
            best_fn = row["metrics"]["fn"]
    return {"descriptive_only": True, "policy_replaced": False, "new_cut_search": False,
            "constraints": constraints, "minimum_fp_with_fn_at_most_13": floor,
            "any_cut_reduces_v2_fp_without_increasing_fn": floor is not None and floor["metrics"]["fp"] < 40,
            "pareto_points": points,
            "tie_rule": "integer count objective, opposite error count, macro-F1, abs(delta), larger delta"}


def _metrics(rows, field):
    return operational_metrics([r["target_class"] for r in rows], [r[field] for r in rows])


def validate_tensor_bytes(payload, row, cached, preparation_hash):
    require(cached["window_id"] == row["window_id"] and cached["status"] == "ready"
            and cached["reason"] is None
            and hashlib.sha256(payload).hexdigest() == row["tensor_sha256"]
            == cached["tensor_sha256"] == cached["preparation"]["tensor_sha256"]
            and cached["preparation"]["preparation_sha256"] == preparation_hash,
            "original_tensor_identity_changed")


def qc_descriptors(values):
    """Numerical descriptors with no clinical pass/fail or morphology labels."""
    import numpy as np
    x = np.asarray(values, dtype=np.float64).reshape(-1)
    finite = np.isfinite(x)
    result = {"samples": int(x.size), "finite_samples": int(finite.sum())}
    if not finite.all() or x.size < 2:
        return {**result, "descriptors_available": False}
    difference = np.diff(x)
    flat = difference == 0
    longest = run = 1
    for same in flat:
        run = run + 1 if same else 1
        longest = max(longest, run)
    q01, median, q99 = np.quantile(x, [0.01, 0.5, 0.99])
    power = np.square(np.abs(np.fft.rfft(x - x.mean())))
    frequencies = np.fft.rfftfreq(len(x), d=1 / 360)
    total_power = float(power.sum())
    return {**result, "descriptors_available": True, "min": float(x.min()), "max": float(x.max()),
            "mean": float(x.mean()), "std": float(x.std()), "q01": float(q01), "median": float(median),
            "q99": float(q99), "peak_to_peak": float(np.ptp(x)),
            "mean_abs_step": float(np.abs(difference).mean()), "max_abs_step": float(np.abs(difference).max()),
            "identical_adjacent_fraction": float(flat.mean()), "longest_equal_run_samples": longest,
            "first_250ms_std": float(x[:90].std()), "remaining_std": float(x[90:].std()),
            "spectral_power_fraction_above_40hz": float(power[frequencies > 40].sum() / total_power)
                if total_power else None}


def _install_guard(root, artifacts):
    """Deny weights, test signal files, writes to historical data and aliases."""
    permitted = {str(safe_path(root, relative)) for relative in artifacts}
    guarded = [root / "ml/data", root / "ml/models", root / V1, root / V2]
    def guard(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise PermissionError("diagnosis_network_forbidden")
        if event != "open" or not isinstance(args[0], (str, bytes, Path)):
            return
        path = Path(os.fsdecode(args[0])).absolute()
        resolved = path.resolve()
        if any(path.is_relative_to(base) or resolved.is_relative_to(base) for base in guarded):
            mode, flags = args[1:3]
            if (str(path) not in permitted or path != resolved or flags & 3
                    or mode and any(c in mode for c in "wax+")):
                raise PermissionError("diagnosis_read_scope_denied:" + str(path))
    sys.addaudithook(guard)


def load_inputs(root):
    """Metadata-only first; no unfiltered historical split manifest is read."""
    refs = {}
    def get(relative, expected=None):
        value = read(root, relative, expected)
        refs[relative] = sha(safe_path(root, relative))
        return value
    prereg = get(V2 + "/decision-preregistration.json")
    analysis_index = get(V2 + "/decision-analysis/artifacts.json")
    summary = get(V2 + "/decision-analysis/summary.json", analysis_index["files"]["summary.json"])
    sweep = get(V2 + "/decision-analysis/threshold-sweep.json", analysis_index["files"]["threshold-sweep.json"])
    require(summary["preregistration_sha256"] == refs[V2 + "/decision-preregistration.json"]
            == analysis_index["provenance"]["preregistration_sha256"], "v2_preregistration_changed")
    policy = validate_policy(get(V2 + "/decision-analysis/decision-policy.json",
                                 analysis_index["files"]["decision-policy.json"]))
    require(summary["selected_policy"] == policy and summary["selected_delta"] == policy["delta"],
            "preserved_v2_policy_changed")
    baseline_path = V2 + "/baseline-cpu-seed42.json"
    baseline = get(baseline_path, summary["baseline_sha256"])
    require(baseline["seed"] == 42 and baseline["test_executed"] is False
            and baseline["all_tensors_equal_training"] is True and baseline["device"] == "cpu"
            and baseline["actual_forwards"] == 1154 and baseline["class_disagreements"] == [],
            "baseline_not_preserved_cpu42")
    v1_prereg = get(V1 + "/preregistration.json")
    contract = get("ml/configs/rhythm_v1/evaluacion_preregistro_v1.json", v1_prereg["data_contract_sha256"])
    require(set(contract["development_partitions"]["validation"]["records"]) == VALIDATION_RECORDS,
            "validation_allowlist_changed")
    index_ref = contract["development_index_refs"]["main_index.jsonl"]
    index_path = safe_path(root, index_ref["path"])
    require(sha(index_path) == index_ref["sha256"], "development_index_changed")
    refs[index_ref["path"]] = index_ref["sha256"]
    expected = []
    for line in index_path.open():
        row = json.loads(line)
        require(row["split"] in ("train", "validation"), "reserved_partition_in_development_index")
        if row["split"] == "validation" and row["eligible"] and row["duration_s"] == 10:
            require(row["channel_name"] == "MLII" and row["units"] == "mV" and row["fs_hz"] == 360,
                    "native_profile_changed")
            expected.append(row)
    require(len(expected) == 1154 and sum(r["target_class"] for r in expected) == 135
            and hashlib.sha256(canonical(expected).encode()).hexdigest()
            == v1_prereg["population"]["validation"]["rows_sha256"], "validation_population_changed")
    rows = audit_rows(expected, baseline["rows"], policy["delta"])
    require(_metrics(rows, "v1_class_index") == baseline["metrics"]
            and _metrics(rows, "v2_class_index") == summary["representative_metrics"]
            and _metrics(rows, "v2_class_index")["matrix"] == [[979, 40, 0], [13, 122, 0]],
            "preserved_matrix_not_reproduced")
    build = get(BUILD_MANIFEST, contract["source_refs"][BUILD_MANIFEST])
    intervals_path = safe_path(root, BUILD + "/intervals.jsonl")
    require(sha(intervals_path) == build["artifacts"]["intervals.jsonl"], "interval_reference_changed")
    refs[BUILD + "/intervals.jsonl"] = build["artifacts"]["intervals.jsonl"]
    intervals = {}
    for line in intervals_path.open():
        item = json.loads(line)
        require(item["split"] in ("train", "validation"), "reserved_reference_in_development")
        if item["split"] == "validation":
            require(item["record_id"] in VALIDATION_RECORDS, "unapproved_reference")
            intervals[item["record_id"]] = item
    require(set(intervals) == VALIDATION_RECORDS, "missing_development_reference")
    registry = get(V1 + "/prepared-registry.json")
    prepared = get(V1 + "/prepared-validation.json", registry["validation"])
    require(prepared["preregistration_sha256"] == refs[V1 + "/preregistration.json"]
            and len(prepared["valid"]) == 1154 and all(v is True for v in prepared["valid"])
            and [r["window_id"] for r in prepared["windows"]] == [r["window_id"] for r in expected],
            "prepared_population_changed")
    refs[V1 + "/prepared-validation.npy"] = prepared["data_sha256"]
    for record in sorted(VALIDATION_RECORDS):
        item = next(r for r in build["records"] if r["record_id"] == record)
        require(item["split"] == "validation" and item["source_sha256"] == intervals[record]["source_sha256"],
                "reference_origin_mismatch")
        refs[BUILD + f"/signals/{record}.npy"] = build["artifacts"][f"signals/{record}.npy"]
        # rdann can also consult its local header for fs; no .dat is needed.
        for extension in ("atr", "hea"):
            refs[RAW + f"/{record}.{extension}"] = item["source_sha256"][f"{record}.{extension}"]
    return rows, prepared, intervals, sweep, refs, policy


def _annotation_rows(root, record):
    try:
        import wfdb
    except ImportError:
        return None
    annotation = wfdb.rdann(str(root / RAW / record), "atr", pn_dir=None)
    require(annotation.fs in (None, 360), "annotation_sampling_rate_mismatch")
    return [(int(tick), symbol, note.rstrip("\x00"))
            for tick, symbol, note in zip(annotation.sample, annotation.symbol, annotation.aux_note)]


def _qc_summary(rows):
    import statistics
    groups = defaultdict(list)
    for row in rows:
        groups[(row["record_id"], row["v2_outcome"])].append(row)
    result = []
    for (record, outcome), group in sorted(groups.items()):
        metrics = {}
        for field in ("std", "peak_to_peak", "mean_abs_step", "identical_adjacent_fraction",
                      "first_250ms_std", "spectral_power_fraction_above_40hz"):
            values = [r["raw_qc"].get(field) for r in group]
            values = [v for v in values if v is not None]
            metrics[field] = {"count": len(values), "median": statistics.median(values) if values else None,
                              "min": min(values) if values else None, "max": max(values) if values else None}
        result.append({"record_id": record, "outcome": outcome, "windows": len(group), "raw_descriptors": metrics})
    return result


def _plot_errors(destination, rows, tensors, signals):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    # No point simplification, interpolated smoothing or additional filtering.
    matplotlib.rcParams["path.simplify"] = False
    errors = [(i, row) for i, row in enumerate(rows) if row["v2_outcome"] in ("FP", "FN")]
    selected = set()
    for _, row in errors:
        key = (row["record_id"], row["v2_outcome"])
        if not any((r, o) == key for r, o, _ in selected):
            selected.add((*key, row["window_id"]))
    selected_ids = {item[2] for item in selected}
    pngs = []
    with PdfPages(destination / "all-53-errors-raw-and-tensor.pdf") as pdf:
        for page, (index, row) in enumerate(errors, 1):
            record, start, end = row["record_id"], row["start_tick"], row["end_tick"]
            times = np.arange(start, end, dtype=np.float64) / 360
            figure, axes = plt.subplots(2, 1, figsize=(13, 6), sharex=True)
            axes[0].plot(times, signals[record][start:end], color="#145d91", linewidth=0.65)
            axes[1].plot(times, tensors[index, :, 0], color="#805000", linewidth=0.65)
            axes[0].set_ylabel("Original physical MLII (mV)")
            axes[1].set_ylabel("Cached tensor (z-score)")
            axes[1].set_xlabel("Original record time (s); fixed 10 s support")
            for axis in axes:
                axis.set_xlim(start / 360, end / 360)
                axis.grid(alpha=0.2)
            axes[0].set_title(f"{record} {row['v2_outcome']} [{start / 360:g}, {end / 360:g}) s; "
                f"reference={row['reference_rhythm']}; v1={row['v1_class_index']}, v2={row['v2_class_index']}; "
                f"margin={row['margin']:.6g}")
            figure.text(0.01, 0.01, "Unchanged samples/tensor; separate vertical units. "
                "No clinical adjudication or causal conclusion.\n"
                f"Original annotation symbols: {row['annotation_symbol_counts']}; "
                f"nearest rhythm change: {row['reference_context']['nearest_change_distance_s']} s", fontsize=8)
            figure.tight_layout(rect=(0, 0.07, 1, 1))
            pdf.savefig(figure)
            if row["window_id"] in selected_ids:
                name = f"{record}-{row['v2_outcome']}-{start}-{end}.png"
                figure.savefig(destination / name, dpi=130)
                pngs.append(name)
            plt.close(figure)
            if page % 10 == 0:
                print(json.dumps({"stage": "diagnostic_plots", "pages": page, "total": len(errors)}), flush=True)
    return {"pages": len(errors), "png_selection": "first chronological error per record/outcome", "pngs": pngs}


def diagnose(root):
    root = Path(root).absolute()
    require(root == root.resolve(), "root_symlink_forbidden")
    rows, prepared, intervals, sweep, refs, policy = load_inputs(root)
    refs[SELF] = sha(safe_path(root, SELF))
    # Guard is installed before any array, annotation or model could be opened.
    _install_guard(root, refs)
    for relative, digest in refs.items():
        require(sha(safe_path(root, relative)) == digest, "input_changed:" + relative)
    destination = root / DESTINATION
    require(destination.parent.absolute() == destination.parent.resolve(), "output_parent_alias")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.mkdir(mode=0o700)  # exclusive; an incomplete output is retained after failure
    write(destination / "STARTED.json", {"schema": "own_nafib_fp_diagnosis/3.0.0", "inputs": refs,
                                        "forwards": 0, "fits": 0, "ensemble_executed": False})
    import numpy as np
    tensors = np.load(safe_path(root, V1 + "/prepared-validation.npy"), mmap_mode="r", allow_pickle=False)
    require(tensors.shape == (1154, 3600, 1) and tensors.dtype.str == "<f4", "cached_tensor_shape")
    signals, annotations = {}, {}
    for record in sorted(VALIDATION_RECORDS):
        signal = np.load(safe_path(root, BUILD + f"/signals/{record}.npy"), mmap_mode="r", allow_pickle=False)
        require(signal.ndim == 1 and signal.dtype.str == "<f8"
                and len(signal) == intervals[record]["samples_per_channel"], "native_signal_shape")
        signals[record] = signal
        annotations[record] = _annotation_rows(root, record)
    for index, row in enumerate(rows):
        record, start, end = row["record_id"], row["start_tick"], row["end_tick"]
        tensor = tensors[index]
        cached = prepared["windows"][index]
        validate_tensor_bytes(tensor.tobytes(order="C"), row, cached, policy["preparation_sha256"])
        original = signals[record][start:end]
        require(len(original) == 3600 and np.isfinite(original).all() and np.isfinite(tensor).all(),
                "unexpected_nonfinite_or_incomplete_native_support")
        row["raw_sha256_float64_le"] = hashlib.sha256(original.tobytes(order="C")).hexdigest()
        row["raw_qc"], row["tensor_qc"] = qc_descriptors(original), qc_descriptors(tensor)
        row["normalization"] = {key: cached["preparation"][key] for key in
            ("normalization_mean", "normalization_std", "filter_state_reset", "left_context_used")}
        row["reference_context"] = reference_context(start, end, intervals[record]["episodes"],
                                                     len(signals[record]))
        require(sum(r["end_tick"] - r["start_tick"] for r in row["reference_context"]["intersections"]
                    if r["label"] == row["reference_rhythm"]) == 3600, "rhythm_reference_not_pure")
        ann = annotations[record]
        selected = [item for item in ann if start <= item[0] < end] if ann is not None else None
        row["annotation_read_status"] = "existing_atr_read" if ann is not None else "wfdb_unavailable"
        row["annotation_symbol_counts"] = dict(sorted(Counter(item[1] for item in selected).items())) \
            if selected is not None else None
        row["annotation_aux_notes"] = dict(sorted(Counter(item[2] for item in selected if item[2]).items())) \
            if selected is not None else None
        if (index + 1) % 200 == 0:
            print(json.dumps({"stage": "descriptive_qc", "windows": index + 1, "total": len(rows)}), flush=True)
    errors = [r for r in rows if r["v2_outcome"] in ("FP", "FN")]
    require(Counter(r["v2_outcome"] for r in errors) == {"FP": 40, "FN": 13}, "error_inventory_changed")
    with (destination / "all-validation-diagnostics.jsonl").open("x") as stream:
        for row in rows:
            stream.write(canonical(row) + "\n")
        stream.flush(); os.fsync(stream.fileno())
    write(destination / "errors-40fp-13fn.json", errors)
    runs = error_runs(rows)
    write(destination / "error-runs.json", runs)
    frontier = descriptive_frontier(sweep["rows"])
    write(destination / "existing-v2-frontier.json", frontier)
    metric_fields = ("tn", "fp", "fn", "tp", "precision_afib", "recall_afib", "specificity_operational",
                     "f1_n", "f1_afib", "macro_f1", "coverage")
    with (destination / "existing-v2-tradeoffs.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["constraint", "delta", "delta_hex", *metric_fields])
        writer.writeheader()
        for item in [*frontier["constraints"], {"constraint": "fn_at_most_13",
                    "selected_descriptive_row": frontier["minimum_fp_with_fn_at_most_13"]}]:
            selected = item["selected_descriptive_row"]
            if selected:
                writer.writerow({"constraint": item["constraint"], "delta": selected["delta"],
                    "delta_hex": float(selected["delta"]).hex(),
                    **{key: selected["metrics"][key] for key in metric_fields}})
        stream.flush(); os.fsync(stream.fileno())
    plots = _plot_errors(destination, rows, tensors, signals)
    grouped = {record: [r for r in rows if r["record_id"] == record] for record in sorted(VALIDATION_RECORDS)}
    summary = {"schema": "own_nafib_fp_diagnosis/3.0.0", "status": "COMPLETED",
        "v1_metrics": _metrics(rows, "v1_class_index"), "v2_metrics": _metrics(rows, "v2_class_index"),
        "by_record": {record: {"v1": _metrics(group, "v1_class_index"),
                                "v2": _metrics(group, "v2_class_index")} for record, group in grouped.items()},
        "unique_windows": len(rows), "duplicate_input_ids_or_supports": 0,
        "transport_cache_ui_duplicates": "not_assessed_by_this_scientific_window_audit",
        "error_windows": dict(Counter(r["v2_outcome"] for r in errors)),
        "fp_in_108_and_233": sum(r["v2_outcome"] == "FP" and r["record_id"] in {"108", "233"} for r in rows),
        "error_run_count": len(runs), "max_error_run_windows": max(r["windows"] for r in runs),
        "qc_by_record_outcome": _qc_summary(rows),
        "rhythm_change_proximity_errors": {outcome: {"windows": sum(r["v2_outcome"] == outcome for r in rows),
            "within_10s_of_annotated_change": sum(r["v2_outcome"] == outcome
                and r["reference_context"]["nearest_change_distance_s"] is not None
                and r["reference_context"]["nearest_change_distance_s"] <= 10 for r in rows)} for outcome in ("FP", "FN")},
        "annotation_status": {record: "read" if ann is not None else "wfdb_unavailable"
                              for record, ann in annotations.items()},
        "frontier_min_fp_with_fn_at_most_13": frontier["minimum_fp_with_fn_at_most_13"],
        "plots": plots, "inputs": refs, "limits": LIMITATIONS,
        "new_fits": 0, "new_forwards": 0, "new_ensemble_analysis": False, "test_executed": False}
    # Detect mutation during the run, including the original array/annotation bytes.
    for relative, digest in refs.items():
        require(sha(safe_path(root, relative)) == digest, "input_mutated_during_diagnosis:" + relative)
    write(destination / "summary.json", summary)
    write(destination / "artifacts.json", {"files": {p.name: sha(p) for p in sorted(destination.iterdir())
        if p.is_file()}, "inputs": refs, "status": "COMPLETED"})
    return {"status": "COMPLETED", "output": DESTINATION, "windows": 1154, "fp": 40, "fn": 13,
            "plot_pages": plots["pages"], "new_forwards": 0, "new_fits": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    print(json.dumps(diagnose(parser.parse_args().root), allow_nan=False))
