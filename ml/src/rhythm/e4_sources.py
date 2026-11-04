"""Bounded E4 source inventory and causal window delivery; never runs a model.

The fixed development selection is checked against the existing library authority
before any source open. Annotation access belongs to inventory/evaluation only.
The inference iterator requests RAW pages with annotations=False and exposes only
the support at or before its advertised frontier, despite bounded read-ahead.
"""
from collections import Counter, deque
import csv
import hashlib
import json
import math
from pathlib import Path
import time

from . import mitbih_library as library


VALIDATION = ("108", "116", "118", "203", "209", "212", "217", "233")
DIAGNOSTICS = (("100", 10, 50), ("210", 1120, 1160),
               ("201", 450, 550), ("202", 1120, 1175))
SPLIT = "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
CONTEXT_TICKS = 3600
PAGE_LIMIT = 7200
DEVICE_CSV = "ml/data/real/processed/issue108_subject01/issue108_I3/samples.csv"
DEVICE_METADATA = "ml/data/real/metadata/issue108_subject01/issue108_I3.json"
DEVICE_SHA256 = "a77d7c12153041697e6ed3a316fc769934f51bac94bc64b07aeeb420f55cc2c2"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def file_sha(path):
    """Hash without retaining complete original files in memory."""
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), "e4_source_path")
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    after = path.stat()
    require((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "e4_source_changed_while_hashing")
    return digest.hexdigest()


def window_bounds(start_tick, end_tick, *, ticks_per_second=360, stride_seconds=1):
    """Integer original-zero grid. Every yielded [start,end) is wholly in scope."""
    require(all(type(v) is int for v in (start_tick, end_tick, ticks_per_second, stride_seconds)),
            "e4_noninteger_time")
    require(0 <= start_tick < end_tick and ticks_per_second > 0 and stride_seconds in (1, 2, 10),
            "e4_invalid_grid")
    context = 10 * ticks_per_second
    stride = stride_seconds * ticks_per_second
    first = ((start_tick + context + stride - 1) // stride) * stride
    for end in range(first, end_tick + 1, stride):
        yield end - context, end


def _authority(root, expected=None):
    context, grant, digest = library.read_authority(root)
    require(expected is None or expected == digest, "e4_read_authority_changed")
    return context, grant, digest


def _scope_request(row, start, count, *, annotations=False):
    return {"record_id": row["record_id"], "channel": row["channel"],
            "start_tick": start, "count": count, "annotations": annotations}


def _check_scope(row, context, grant):
    record = next((r for r in context["catalog"]["records"] if r["record_id"] == row["record_id"]), None)
    require(record is not None and record["split"] == row["split"]
            and row["split"] in ("train", "validation")
            and row["group_id"] == record["group_id"]
            and row["channel"] == 0 and row["ticks_per_second"] == 360
            and 0 <= row["start_tick"] < row["end_tick"] <= record["samples_per_channel"],
            "e4_selection_scope")
    for start, count in ((row["start_tick"], 1), (row["end_tick"] - 1, 1)):
        library.validate_request(_scope_request(row, start, count, annotations=True), grant, context["catalog"])
    return record


def audit_sources(root):
    """Inspect fixed allowed metadata/annotations and hash RAW, without decoding DAT."""
    root = Path(root).resolve()
    # Partition and existing authority are read first. No header/annotation until
    # all twelve ranges have been checked; no held-out detail is opened here.
    split = json.loads((root / SPLIT).read_text())
    context, grant, authority_sha256 = _authority(root)
    require(tuple(split["partitions"]["validation"]["records"]) == VALIDATION,
            "e4_validation_population_changed")
    forbidden = set(split["partitions"]["test"]["records"]) | {
        row["record_id"] for row in split["excluded_records"]}
    catalog = context["catalog"]
    records = {r["record_id"]: r for r in catalog["records"]}
    selection = []
    for rid, subset, start, end in (
        [(rid, "validation", 0, records[rid]["samples_per_channel"]) for rid in VALIDATION] +
        [(rid, "diagnostic_train", start * 360, end * 360) for rid, start, end in DIAGNOSTICS]
    ):
        record = records[rid]
        source = f"mitbih_original/1.0.0/{rid}"
        row = {"record_id": rid, "group_id": record["group_id"],
               "split": "validation" if subset == "validation" else "train",
               "subset": subset, "start_tick": start, "end_tick": end,
               "channel": 0, "channel_name": "MLII", "channel_ref": "MLII", "unit": "mV",
               "ticks_per_second": 360, "grid_origin_tick": 0,
               "source_ref": source, "signal_epoch_id": source + "/epoch/0",
               "clock_id": source + "/clock/source-index",
               "source_sha256": record["source_sha256"], "raw_sha256": record["source_sha256"]["dat"]}
        require(rid not in forbidden and rid in split["partitions"][row["split"]]["records"],
                "e4_forbidden_record")
        _check_scope(row, context, grant)
        selection.append(row)
    require(records["201"]["group_id"] == records["202"]["group_id"], "e4_shared_group_changed")

    import wfdb
    from data.audit_mitbih_original import rhythm_episodes
    files = {relative: file_sha(root / relative) for relative in (
        SPLIT, library.CATALOG_PATH, "ml/data/manifests/mitbih_original.json")}
    annotations = {}
    counts = {"validation": {}, "diagnostic_train": {}, "all": {}}
    for row in selection:
        rid = row["record_id"]
        record = records[rid]
        raw = root / catalog["raw_relative_path"] / rid
        for ext in ("hea", "atr", "dat"):
            path = raw.with_suffix("." + ext)
            digest = file_sha(path)
            require(digest == record["source_sha256"][ext], "e4_original_source_changed")
            files[str(path.relative_to(root))] = digest
        header = wfdb.rdheader(str(raw))
        require(not hasattr(header, "n_seg") and header.fs == 360 and header.sig_len == 650000
                and header.n_sig == 2 and header.file_name == [rid + ".dat"] * 2
                and header.sig_name[0] == "MLII" and header.units[0] == "mV",
                "e4_original_header_changed")
        ann = wfdb.rdann(str(raw), "atr")
        episodes, _ = rhythm_episodes(ann.sample, ann.symbol, ann.aux_note, header.sig_len)
        cursor = 0
        output = []
        for episode in episodes:
            start, end = episode["start_sample"], episode["end_sample"]
            require(start == cursor and start < end <= header.sig_len, "e4_annotation_gap_or_overlap")
            cursor = end
            if start < row["end_tick"] and end > row["start_tick"]:
                output.append({"start_tick": max(start, row["start_tick"]),
                               "end_tick": min(end, row["end_tick"]), "label": episode["label"],
                               "original_start_tick": start, "original_end_tick": end,
                               "left_censored": start < row["start_tick"],
                               "right_censored": end >= row["end_tick"]})
        require(cursor == header.sig_len, "e4_annotation_coverage_incomplete")
        annotations[rid] = output
        row["policy_counts"] = {str(s): sum(1 for _ in window_bounds(row["start_tick"], row["end_tick"], stride_seconds=s))
                                for s in (10, 2, 1)}
    require([a["label"] for a in annotations["201"]] == ["(N", "(AFIB", "(NOD", "(N"],
            "e4_201_reference_changed")
    require([a["label"] for a in annotations["202"]] == ["(N", "(AFIB", "(N"],
            "e4_202_reference_changed")
    for subset in counts:
        selected = selection if subset == "all" else [r for r in selection if r["subset"] == subset]
        counts[subset] = {str(s): sum(r["policy_counts"][str(s)] for r in selected) for s in (10, 2, 1)}
    for relative, expected in files.items():
        require(file_sha(root / relative) == expected, "e4_source_changed_during_inventory")
    _authority(root, authority_sha256)
    return {"schema": "e4_sources/1.0.0", "selection": selection, "annotations": annotations,
            "files": files, "authority_sha256": authority_sha256, "counts": counts,
            "unique_windows": counts["all"]["1"],
            "cache_reuses": counts["all"]["10"] + counts["all"]["2"],
            "member_forwards_unique": 3 * counts["all"]["1"],
            "forbidden_record_ids_not_opened": sorted(forbidden),
            "raw_amplitudes_decoded": False, "wfdb_version": wfdb.__version__}


def _validate_page(page, selected, start, end):
    signal = page["signal"]
    identity = signal["identity"]
    require(page["kind"] == "library_page" and page["start_tick"] == start and page["end_tick"] == end
            and page.get("annotations") is None and page["artificial"] is False
            and signal["representation"] == "raw" and signal["processing_ref"] is None
            and identity["source_id"] == selected["source_ref"]
            and identity["record_id"] == selected["record_id"]
            and identity["group_id"] == selected["group_id"]
            and signal["signal_epoch_id"] == selected["signal_epoch_id"]
            and signal["timebase"]["clock_id"] == selected["clock_id"]
            and signal["timebase"]["ticks_per_second"] == 360
            and signal["timebase"]["grid_origin_tick"] == 0
            and signal["timebase"]["uniform_period_ticks"] == 1
            and signal["timebase"]["timestamp_origin"] == "uniform_source_reconstructed"
            and signal["split"] == selected["split"]
            and signal["channel"]["index"] == 0 and signal["channel"]["name"] == "MLII"
            and signal["channel"]["unit"] == "mV" and signal["channel"]["lead"] == "MLII"
            and signal["raw_ref"] == "sha256:" + selected["raw_sha256"]
            and signal["provenance"]["source_sha256"] == selected["source_sha256"],
            "e4_page_identity_changed")
    samples = signal["samples"]
    require(len(samples["values"]) == end - start
            and samples["source_indices"] == samples["time_ticks"] == list(range(start, end)),
            "e4_page_discontinuity")
    return samples


def iter_windows(root, freeze):
    """Yield the unique one-second grid with bounded RAW buffers and no labels.

    A page may prefetch later samples. Only the exact half-open 3600-sample
    support is exported; original frontiers are independent of offline I/O wall
    time. The caller must treat real computational time separately.
    """
    root = Path(root).resolve()
    sources = freeze.get("sources", freeze)
    context, grant, _ = _authority(root, sources["authority_sha256"])
    for relative, expected in sources["files"].items():
        require(file_sha(root / relative) == expected, "e4_frozen_source_changed")
    for selected in sources["selection"]:
        _check_scope(selected, context, grant)
        values_buffer = deque()
        buffer_start = selected["start_tick"]
        loaded_until = buffer_start
        read_wall = 0.0
        page_count = 0
        for start, end in window_bounds(selected["start_tick"], selected["end_tick"]):
            while buffer_start < start and values_buffer:
                values_buffer.popleft()
                buffer_start += 1
            while loaded_until < end:
                context, grant, _ = _authority(root, sources["authority_sha256"])
                count = min(PAGE_LIMIT, selected["end_tick"] - loaded_until)
                request = _scope_request(selected, loaded_until, count)
                library.validate_request(request, grant, context["catalog"])
                page = library.read_page(root, request, context["catalog"], grant)
                samples = _validate_page(page, selected, loaded_until, loaded_until + count)
                values_buffer.extend(samples["values"])
                loaded_until += count
                page_count += 1
                read_wall += page["read_costs"]["wall_seconds"]
                _authority(root, sources["authority_sha256"])
            # A non-aligned range may contain an unused prefix before first
            # decision. Remove it after the first page is available as well.
            while buffer_start < start:
                values_buffer.popleft()
                buffer_start += 1
            require(len(values_buffer) <= PAGE_LIMIT + CONTEXT_TICKS, "e4_raw_buffer_limit")
            values = [values_buffer[i] for i in range(CONTEXT_TICKS)]
            indices = list(range(start, end))
            raw_values_sha256 = hashlib.sha256(json.dumps(values, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
            row = {key: value for key, value in selected.items() if key not in ("policy_counts", "start_tick", "end_tick")}
            row.update(start_tick=start, end_tick=end, support_frontier_tick=end,
                       duration_ticks=CONTEXT_TICKS, source_range_start_tick=selected["start_tick"],
                       source_range_end_tick=selected["end_tick"], raw_values_sha256=raw_values_sha256,
                       read_ahead_end_tick=loaded_until, offline_read_pages_cumulative=page_count,
                       offline_read_wall_seconds_cumulative=read_wall,
                       policy_strides_seconds=[s for s in (10, 2, 1) if end % (s * 360) == 0],
                       identity={"source_type": "annotated_reference", "source_id": selected["source_ref"],
                                 "record_id": selected["record_id"], "group_id": selected["group_id"]})
            yield row, values, indices, end
        for ext, expected in selected["source_sha256"].items():
            relative = f"{context['catalog']['raw_relative_path']}/{selected['record_id']}.{ext}"
            require(file_sha(root / relative) == expected, "e4_source_changed_after_record")
    _authority(root, sources["authority_sha256"])


def device_audit(root):
    """Archived ADC preparation only: 17 original-zero nonoverlap windows.

    No predictions or clinical metrics. Dense ADC remains guarded in production
    and is deliberately not relabelled as an E4 native-reference experiment.
    """
    root = Path(root).resolve()
    historical = json.loads((root / "ml/configs/rhythm_v1/own_nafib_20261030_v1.json").read_text())
    require("existing device captures" in historical["author_authorization"], "e4_device_prior_scope_missing")
    metadata_sha = file_sha(root / DEVICE_METADATA)
    metadata = json.loads((root / DEVICE_METADATA).read_text())
    require(metadata["files"]["processed_csv"] == DEVICE_CSV
            and metadata["subject_id"] == "issue108_subject01" and metadata["session_id"] == "issue108_I3"
            and metadata["device"]["source"] == "A0" and metadata["device"]["lead"] == "unknown",
            "e4_device_identity_changed")
    csv_sha = file_sha(root / DEVICE_CSV)
    require(csv_sha == DEVICE_SHA256, "e4_device_archive_changed")
    from .own_preparation import prepare_adc, PreparationError
    source = "ecg-device/archived/issue108_subject01/issue108_I3"
    epoch, clock = source + "/epoch/0", source + "/clock/device-ms"
    results, gaps = [], []
    buffer = deque()
    previous = None
    total = 0
    first_sample = last_sample = None
    max_buffer = 0
    starts = iter(range(410000, 580000, 10000))
    start = next(starts)
    with (root / DEVICE_CSV).open(newline="") as stream:
        for raw in csv.DictReader(stream):
            require(raw["subject_id"] == metadata["subject_id"] and raw["session_id"] == metadata["session_id"]
                    and raw["device_id"] == metadata["device"]["device_id"]
                    and raw["source"] == "A0" and raw["lead"] == "unknown", "e4_device_sample_identity")
            sample = {"tick": int(raw["time_ms"]), "index": int(raw["sample_index"]), "value": float(raw["value"])}
            require(math.isfinite(sample["value"]), "e4_device_nonfinite")
            if previous:
                require(sample["tick"] > previous["tick"] and sample["index"] > previous["index"],
                        "e4_device_clock_or_index_reset")
                if sample["tick"] - previous["tick"] > 15 or sample["index"] - previous["index"] != 1:
                    gaps.append({"left_tick": previous["tick"], "right_tick": sample["tick"],
                                 "index_delta": sample["index"] - previous["index"]})
            previous = sample
            total += 1
            first_sample = first_sample or sample
            last_sample = sample
            if start is None:
                continue
            buffer.append(sample)
            while len(buffer) >= 2 and buffer[1]["tick"] < start:
                buffer.popleft()
            max_buffer = max(max_buffer, len(buffer))
            require(len(buffer) <= 10000, "e4_device_buffer_limit")
            if sample["tick"] < start + 10000:
                continue
            interior = [s for s in buffer if start <= s["tick"] < start + 10000]
            antecedent = next((s for s in reversed(buffer) if s["tick"] < start), None)
            context = None if antecedent is None else {"source_id": source, "signal_epoch_id": epoch,
                "clock_id": clock, "time_tick": antecedent["tick"], "source_index": antecedent["index"], "value": antecedent["value"]}
            entry = {"start_tick": start, "end_tick": start + 10000, "ticks_per_second": 1000,
                     "observed_frontier_tick": sample["tick"], "closure_wait_ms": sample["tick"] - (start + 10000),
                     "raw_sample_count": len(interior), "member_forwards": 0}
            began = time.perf_counter()
            try:
                prepared = prepare_adc([s["value"] for s in interior], [s["tick"] for s in interior],
                    [s["index"] for s in interior], window_start_tick=start, grid_origin_tick=0,
                    source_id=source, signal_epoch_id=epoch, clock_id=clock,
                    data_complete_until_tick=sample["tick"], left_context=context)
                entry.update(status="prepared", tensor_sha256=prepared.tensor_sha256,
                             preparation=prepared.metadata)
            except PreparationError as error:
                entry.update(status="unavailable", reason=error.code)
            entry["preparation_wall_seconds"] = time.perf_counter() - began
            results.append(entry)
            start = next(starts, None)
    require(len(results) == 17 and total == metadata["capture"]["valid_messages"]
            and first_sample["tick"] == metadata["sample_range"]["first_time_ms"]
            and last_sample["tick"] == metadata["sample_range"]["last_time_ms"]
            and first_sample["index"] == metadata["sample_range"]["first_sample_index"]
            and last_sample["index"] == metadata["sample_range"]["last_sample_index"],
            "e4_device_metadata_range_changed")
    require(file_sha(root / DEVICE_CSV) == csv_sha and file_sha(root / DEVICE_METADATA) == metadata_sha,
            "e4_device_changed_during_audit")
    return {"schema": "e4_device_technical/1.0.0", "csv_path": DEVICE_CSV, "csv_sha256": csv_sha,
            "metadata_path": DEVICE_METADATA, "metadata_sha256": metadata_sha,
            "total_samples": total, "clock_scale": "original device milliseconds, not 360Hz",
            "gaps": gaps, "maximum_buffered_samples": max_buffer, "windows": results,
            "counts": dict(Counter(w["status"] for w in results)), "member_forwards": 0,
            "dense_ADC_policies_executed": False, "independent_annotations": False,
            "efficacy_metrics": None, "clinical_delay": None,
            "note": "Measured CPU preparation only; closure wait is observed archive clock, not measured delivery latency."}
