#!/usr/bin/env python3
"""E2: deterministic selection from permitted rhythm annotations, without inference.

Run from the repository root with .venv/bin/python. Only original HEA/ATR files
of train/validation records are opened. DAT, model scores and test annotations
are deliberately outside this script's inputs. Technical output stays private.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
STEP = 3600
RULE = {
    "id": "e2_annotation_selection/1.0.0",
    "basis": "reference_only; no predictions, archived scores or signal amplitudes",
    "A": "Smallest eligible record ID whose known rhythm coverage is exclusively (N; first aligned 40 s after its first annotation.",
    "C": "Prefer direct N-AFIB-N with >=1 full origin-zero 10 s window in each state; shortest covering range, then record ID/time. If absent, retain documented 201 [450,550) s including NOD.",
    "B": "Exclude groups used by A/C; choose longest continuous AFIB episode, then record ID/start; first aligned 40 s in it.",
    "timing": "360 ticks/s; [start,end); 10 s context/stride; origin 0; no incomplete input padding",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def first_aligned(tick):
    return ((tick + STEP - 1) // STEP) * STEP


def pure_starts(episode):
    return list(range(first_aligned(episode["start_sample"]), episode["end_sample"] - STEP + 1, STEP))


def validate_coverage(episodes, length):
    """Reject gaps/overlap: never propagate a label across a discontinuity."""
    cursor = 0
    for episode in episodes:
        start, end = episode["start_sample"], episode["end_sample"]
        if start != cursor or not start < end <= length:
            raise ValueError("Discontinuous or overlapping rhythm coverage")
        cursor = end
    if cursor != length:
        raise ValueError("Incomplete rhythm coverage")


def clip_reference(episodes, start, end):
    """Includes the last valid rhythm before a crop; preserves unknown coverage."""
    return [dict(label=e["label"], start_tick=max(start, e["start_sample"]),
                 end_tick=min(end, e["end_sample"])) for e in episodes
            if e["start_sample"] < end and e["end_sample"] > start]


def case(record, key, start, end):
    windows = []
    for tick in range(first_aligned(start), end - STEP + 1, STEP):
        reference = clip_reference(record["episodes"], tick, tick + STEP)
        labels = {e["label"] for e in reference}
        label = next(iter(labels)) if len(labels) == 1 else "MIXED"
        windows.append({"start_tick": tick, "end_tick": tick + STEP,
                        "reference": label, "reference_intervals": reference,
                        "binary_evaluable": label in ("(N", "(AFIB")})
    last_end = windows[-1]["end_tick"] if windows else start
    return {"case": key, "record_id": record["record_id"], "group_id": record["group_id"],
            "split": record["split"], "channel": record["channel"],
            "source_sha256": record["source_sha256"], "fs_hz": 360,
            "start_tick": start, "end_tick": end, "start_s": start / 360,
            "end_s": end / 360, "source_end_tick": record["samples_per_channel"],
            "reference_intervals": clip_reference(record["episodes"], start, end),
            "windows": windows, "complete_windows": len(windows),
            "incomplete_tail_ticks": end - last_end,
            "prediction_exposure_for_selection": False}


def select(records):
    normal = [r for r in records if {e["label"] for e in r["episodes"] if e["label"]} == {"(N"}]
    a = min(normal, key=lambda r: r["record_id"])
    a_episode = next(e for e in a["episodes"] if e["label"] == "(N")
    a_start = first_aligned(a_episode["start_sample"])
    if a_start + 4 * STEP > a_episode["end_sample"]:
        raise ValueError("A lacks four complete N windows")
    direct = []
    for r in records:
        for i in range(1, len(r["episodes"]) - 1):
            triple = r["episodes"][i - 1:i + 2]
            if [e["label"] for e in triple] != ["(N", "(AFIB", "(N"]:
                continue
            grids = [pure_starts(e) for e in triple]
            eligible = all(grids)
            start = grids[0][-1] if grids[0] else triple[0]["start_sample"]
            end = grids[2][0] + STEP if grids[2] else triple[2]["end_sample"]
            direct.append({"record_id": r["record_id"], "episodes": triple,
                           "pure_window_counts": [len(g) for g in grids],
                           "eligible": eligible, "start_tick": start, "end_tick": end})
    options = [c for c in direct if c["eligible"]]
    if options:
        chosen = min(options, key=lambda c: (c["end_tick"] - c["start_tick"], c["record_id"], c["start_tick"]))
        c_record = next(r for r in records if r["record_id"] == chosen["record_id"])
        c = case(c_record, "C", chosen["start_tick"], chosen["end_tick"])
    else:
        c_record = next(r for r in records if r["record_id"] == "201")
        c = case(c_record, "C", 450 * 360, 550 * 360)
        if [e["label"] for e in c["reference_intervals"]] != ["(N", "(AFIB", "(NOD", "(N"]:
            raise ValueError("Documented fallback changed; review before inference")
    used = {a["group_id"], c_record["group_id"]}
    afib = [(r, e) for r in records if r["group_id"] not in used for e in r["episodes"]
            if e["label"] == "(AFIB" and first_aligned(e["start_sample"]) + 4 * STEP <= e["end_sample"]]
    b, b_episode = min(afib, key=lambda pair: (-(pair[1]["end_sample"] - pair[1]["start_sample"]), pair[0]["record_id"], pair[1]["start_sample"]))
    b_start = first_aligned(b_episode["start_sample"])
    selected = [case(a, "A", a_start, a_start + 4 * STEP), case(b, "B", b_start, b_start + 4 * STEP), c]
    return {"selection_rule": RULE, "cases": selected, "direct_transition_candidates": direct,
            "expected_operations": sum(c["complete_windows"] for c in selected),
            "expected_member_forwards": 3 * sum(c["complete_windows"] for c in selected),
            "actual_operations": 0, "actual_member_forwards": 0,
            "prior_prediction_exposure": "Not inspected by this inventory. Historical model development on train/validation remains disclosed; this is not independent evaluation."}


def inventory(root):
    # Read permissions first, before importing WFDB or opening any source record.
    split_path = root / "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
    catalog_path = root / "backend/src/research/mitbihCatalog.json"
    manifest_path = root / "ml/data/manifests/mitbih_original.json"
    bundle_manifest_path = root / "ml/data/manifests/rhythm_development_build_v1.json"
    bundle_path = root / "ml/data/processed/rhythm_v1/development_build_v1/intervals.jsonl"
    split = json.loads(split_path.read_text())
    catalog = json.loads(catalog_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    allowed = {rid: name for name in ("train", "validation") for rid in split["partitions"][name]["records"]}
    excluded = {r["record_id"] for r in split["excluded_records"]}
    forbidden = set(split["partitions"]["test"]["records"]) | excluded
    if forbidden & allowed.keys() or sha(split_path) != catalog["split_sha256"] or sha(manifest_path) != catalog["source_manifest_sha256"]:
        raise ValueError("Permissions/catalog identity mismatch")
    permitted = {r["record_id"]: r for r in catalog["records"] if r["record_id"] in allowed}
    if set(permitted) != set(allowed) or any(r["split"] != allowed[rid] for rid, r in permitted.items()):
        raise ValueError("Catalog and split disagree")
    bundle_manifest = json.loads(bundle_manifest_path.read_text())
    if sha(bundle_path) != bundle_manifest["artifacts"]["intervals.jsonl"]:
        raise ValueError("Development annotation bundle changed")
    bundle = {}
    for line in bundle_path.read_text().splitlines():
        row = json.loads(line)
        if row["record_id"] not in allowed or row["split"] != allowed[row["record_id"]]:
            raise ValueError("Forbidden/non-development record in bundle")
        if row["record_id"] in bundle:
            raise ValueError("Duplicate development record")
        bundle[row["record_id"]] = row
    if set(bundle) != set(permitted):
        raise ValueError("Incomplete development bundle")
    sys.path.insert(0, str(root / "ml/src"))
    import wfdb
    from data.audit_mitbih_original import rhythm_episodes
    raw = root / catalog["raw_relative_path"]
    output = []
    for rid, record in sorted(permitted.items()):
        if rid in forbidden or record["split"] not in ("train", "validation"):
            raise ValueError("Forbidden source access")
        row = bundle[rid]
        if row["group_id"] != record["group_id"]:
            raise ValueError("Participant group mismatch")
        for extension in ("hea", "atr"):
            digest = sha(raw / f"{rid}.{extension}")
            if digest != record["source_sha256"][extension] or digest != row["source_sha256"][f"{rid}.{extension}"]:
                raise ValueError(f"Original {extension} changed for permitted record {rid}")
        header = wfdb.rdheader(str(raw / rid))
        if hasattr(header, "n_seg") or header.fs != 360 or header.sig_len != row["samples_per_channel"] or header.file_name != [rid + ".dat"] * 2:
            raise ValueError("Discontinuous/multisegment or changed header; explicit review required")
        channel = row["channel"]
        index = channel["index"]
        if header.sig_name[index] != "MLII" or header.units[index] != "mV" or channel["name"] != "MLII":
            raise ValueError("Incompatible channel")
        ann = wfdb.rdann(str(raw / rid), "atr")
        episodes, event_counts = rhythm_episodes(ann.sample, ann.symbol, ann.aux_note, header.sig_len)
        if episodes != row["episodes"]:
            raise ValueError(f"Original/bundle rhythm mismatch for {rid}")
        validate_coverage(episodes, header.sig_len)
        # Verify source identity after parsing as well, to detect replacement.
        for extension in ("hea", "atr"):
            if sha(raw / f"{rid}.{extension}") != record["source_sha256"][extension]:
                raise ValueError("Source changed during inventory")
        coverage = Counter()
        for e in episodes:
            coverage[e["label"] or "UNKNOWN"] += e["end_sample"] - e["start_sample"]
        output.append({**row, "duration_s": header.sig_len / 360,
                       "rhythm_coverage_ticks": dict(sorted(coverage.items())),
                       "original_rhythm_events": event_counts,
                       "original_and_bundle_match": True,
                       "continuity": {"header_single_record": True, "annotation_gaps": [],
                                      "signal_amplitudes_inspected": False,
                                      "note": "Sample clock and annotation coverage are contiguous. Signal gaps/quality are checked by the productive replay adapter, not inferred from annotation continuity."}})
    if manifest["subjects"]["shared_records"] != [["201", "202"]] or permitted["201"]["group_id"] != permitted["202"]["group_id"]:
        raise ValueError("Documented shared participant changed")
    sources = {str(path.relative_to(root)): sha(path) for path in (split_path, catalog_path, manifest_path, bundle_manifest_path, bundle_path)}
    return {"schema": "e2_annotation_inventory/1.0.0", "dataset": catalog["dataset"],
            "sources": sources, "wfdb_version": wfdb.__version__, "records": output,
            "record_count": len(output), "group_count": len({r["group_id"] for r in output}),
            "forbidden_record_ids_not_opened": sorted(forbidden), "raw_amplitudes_opened": False}, select(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "private/demo-n-afib-e2")
    args = parser.parse_args()
    report, selection = inventory(ROOT)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in (("annotation-inventory.json", report), ("annotation-selection.json", {**selection, "sources": report["sources"]})):
        path = args.output_dir / name
        text = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        if path.exists() and path.read_text() != text:
            raise ValueError(f"Frozen evidence differs: {path}. Use a separate output directory; never silently replace selection.")
        path.write_text(text)
        print(f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: sha256={sha(path)}")
    for item in selection["cases"]:
        print(f"{item['case']}: {item['record_id']} {item['split']} [{item['start_s']},{item['end_s']}) s; {item['complete_windows']} windows")
    print(f"{report['record_count']} eligible records / {report['group_count']} groups; no amplitudes, scores or inference")


if __name__ == "__main__":
    main()
