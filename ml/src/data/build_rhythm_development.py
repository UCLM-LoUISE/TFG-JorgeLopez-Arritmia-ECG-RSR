#!/usr/bin/env python3
"""Fase A de #103: índices de desarrollo, sin entrenamiento ni lecturas de test.

Una señal física por registro y vistas por índices, sin duplicar ventanas ECG.
Desde raíz: .venv-ritmos/bin/python -B ml/src/data/build_rhythm_development.py
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys

import numpy as np
import wfdb
from audit_mitbih_original import MANIFEST, ROOT, concentration, read_records, sha256_file
from audit_rhythm_development import (
    CRITERIA, CRITERIA_SHA256, DEVELOPMENT, SPLIT, read_development_record,
    validate_assignment, validate_population,
)
from prepare_rhythm_protocol import canonical_json

CONFIG = ROOT / "ml/configs/rhythm_v1/construccion_desarrollo_v1.json"
OUTPUT = ROOT / "ml/data/processed/rhythm_v1/development_build_v1"
LABELS = {"(N": 0, "(AFIB": 1}
FLAG_PRIORITY = (
    "incompatible_channel", "incompatible_units", "incompatible_fs",
    "missing_data", "non_finite", "exact_constant", "incoherent_indices",
    "incoherent_time", "gap", "incomplete_window", "end_of_source",
    "mixed_rhythm", "unknown_rhythm", "other_rhythm",
)


def digest_json(value) -> str:
    """Identidad canónica independiente de rutas, reloj de ejecución y orden JSON."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def install_raw_guard(raw: Path, ids: list[str]) -> list[str]:
    """Deniega aperturas ajenas y toda escritura RAW, incluso dentro de WFDB."""
    allowed = {f"{rid}.{ext}" for rid in ids for ext in ("hea", "atr", "dat")}
    allowed.update({"RECORDS", "SHA256SUMS.txt"})
    opened = []
    raw = raw.resolve()

    def guard(event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, Path)):
            return
        path = Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).absolute()
        resolved = path.resolve()
        if path.is_relative_to(raw) or resolved.is_relative_to(raw):
            if not resolved.is_relative_to(raw) or path != resolved:
                raise PermissionError("RAW debe ser local y sin enlaces simbólicos.")
            relative = resolved.relative_to(raw).as_posix()
            # os.open también comunica modo=None y flags numéricos al audit hook.
            mode, flags = args[1:3]
            if relative not in allowed or (flags & 3) or (mode and any(c in mode for c in "wax+")):
                raise PermissionError(f"Apertura RAW no autorizada: {relative}")
            opened.append(relative)

    sys.addaudithook(guard)
    return opened


def read_signal(record_id: str, assignment: dict, raw: Path,
                manifest: dict, checksums: dict) -> tuple[dict, np.ndarray]:
    """Guarda antes de metadata, hash DAT y WFDB. Conserva máscara de ausencias."""
    validate_population([record_id], assignment)
    record = read_development_record(record_id, assignment, raw, manifest, checksums)
    filename = f"{record_id}.dat"
    path = raw / filename
    if path.is_symlink() or sha256_file(path) != checksums[filename]:
        raise ValueError(f"Señal de desarrollo distinta de referencia: {filename}")
    validate_population([record_id], assignment)
    signal = wfdb.rdrecord(str(raw / record_id), physical=False,
                           channels=[record["channel"]["index"]], return_res=16)
    if (signal.fs != record["fs_hz"] or signal.sig_len != record["samples_per_channel"]
            or signal.sig_name != ["MLII"] or signal.units != ["mV"]
            or signal.d_signal.shape != (record["samples_per_channel"], 1)
            or signal.adc_gain != [record["channel"]["adc_gain"]]
            or signal.baseline != [record["channel"]["baseline"]]):
        raise ValueError("WFDB no conserva la identidad física de MLII.")
    # Formato 212 fijado por manifiesto: -2048 representa muestra ausente.
    record["missing_mask"] = signal.d_signal[:, 0] == -2048
    values = signal.dac(inplace=False, return_res=64)[:, 0]
    record["source_sha256"][filename] = checksums[filename]
    return record, values


def validate_intervals(record: dict) -> None:
    """Comprueba cobertura contigua completa, sin consultar metadata histórica."""
    previous = 0
    for episode in record["episodes"]:
        a, b = episode["start_sample"], episode["end_sample"]
        if type(a) is not int or type(b) is not int or a != previous or not a < b <= record["samples_per_channel"]:
            raise ValueError("Intervalos incompletos, solapados o fuera del registro.")
        previous = b
    if previous != record["samples_per_channel"]:
        raise ValueError("Intervalos no conservan el reloj del registro.")


def make_windows(record: dict, signal: np.ndarray, duration_s: int, config: dict) -> list[dict]:
    """Ventanas completas y cola trazada. Etiqueta y validez son independientes."""
    if record["split"] not in DEVELOPMENT or duration_s not in (5, 10, 30):
        raise ValueError("Solo desarrollo y duraciones predeclaradas.")
    validate_intervals(record)
    values = np.asarray(signal, dtype=np.float64)
    if values.ndim != 1:
        raise ValueError("Se requiere una señal monocanal por registro.")
    n, width = record["samples_per_channel"], duration_s * 360
    if type(n) is not int or n <= 0:
        raise ValueError("Longitud de registro inválida.")
    for gap in record.get("gaps", []):
        if (type(gap["left_sample"]) is not int or type(gap["right_sample"]) is not int
                or not 0 <= gap["left_sample"] < gap["right_sample"] < n):
            raise ValueError("Gap conocido inválido: revisar la fuente, no ignorarlo.")
    policy = digest_json(config)
    rows = []
    for start in range(0, n, width):
        end, observed_end = start + width, min(start + width, n)
        part = values[start:observed_end]
        flags, technical = set(), set()
        intersections = []
        for episode in record["episodes"]:
            a, b = max(start, episode["start_sample"]), min(observed_end, episode["end_sample"])
            if a < b:
                intersections.append({"label": episode["label"], "start_sample": a, "end_sample": b})
        labels = {e["label"] for e in intersections}
        pure_label = next(iter(labels)) if len(labels) == 1 and end <= n else None
        target_class = LABELS.get(pure_label)
        fractions = {label: sum(e["end_sample"] - e["start_sample"] for e in intersections
                               if e["label"] == label) / width for label in LABELS}
        reference_purity = max((sum(e["end_sample"] - e["start_sample"] for e in intersections
                                    if e["label"] == label) / width for label in labels), default=0)
        if len(labels) > 1:
            flags.add("mixed_rhythm")
        if None in labels:
            flags.add("unknown_rhythm")
        if any(label is not None and label not in LABELS for label in labels):
            flags.add("other_rhythm")
        if end > n:
            technical.update(("incomplete_window", "end_of_source"))
        if len(values) != n or len(part) != observed_end - start:
            technical.add("missing_data")
        if record["channel"]["name"] != "MLII":
            technical.add("incompatible_channel")
        if record["channel"]["units"] != "mV":
            technical.add("incompatible_units")
        if record["fs_hz"] != 360:
            technical.add("incompatible_fs")
        if "missing_mask" in record:
            mask = np.asarray(record["missing_mask"])
            if mask.shape != (n,) or np.any(mask[start:observed_end]):
                technical.add("missing_data")
        if np.any(~np.isfinite(part)):
            technical.add("non_finite")
        if part.size and np.all(np.isfinite(part)) and np.all(part == part[0]):
            technical.add("exact_constant")
        if "sample_indices" in record:
            indices = np.asarray(record["sample_indices"])[start:observed_end]
            if not np.array_equal(indices, np.arange(start, observed_end)):
                technical.add("incoherent_indices")
        if "sample_times_s" in record:
            times = np.asarray(record["sample_times_s"])[start:observed_end]
            if not np.array_equal(times, np.arange(start, observed_end) / 360):
                technical.add("incoherent_time")
        gaps = [f"gap:{i}" for i, gap in enumerate(record.get("gaps", []))
                if gap["left_sample"] < gap["right_sample"]
                and gap["left_sample"] < observed_end and gap["right_sample"] > start]
        if gaps:
            technical.add("gap")
        flags.update(technical)
        ordered = [f for f in FLAG_PRIORITY if f in flags]
        reason = None
        if any(f.startswith("incompatible_") for f in technical):
            reason = "incompatible_input"
        elif technical.intersection({"missing_data", "non_finite", "exact_constant", "incoherent_indices", "incoherent_time"}):
            reason = "invalid_data"
        elif "gap" in technical:
            reason = "gap"
        elif "incomplete_window" in technical:
            reason = "insufficient_data"
        source = {"dataset_id": "mitbih_original", "version": "1.0.0", "record_id": record["record_id"]}
        purpose = "secondary_coverage" if duration_s == 30 else "benchmark_native"
        identity = {"source_ref": source, "channel": "MLII", "start_sample": start,
                    "end_sample": end, "policy_sha256": policy, "purpose": purpose}
        rows.append({
            "window_id": digest_json(identity), "source_ref": source, "purpose": purpose,
            "record_id": record["record_id"], "group_id": record["group_id"], "split": record["split"],
            "clock_id": f"mitbih_original/1.0.0/{record['record_id']}/epoch_0",
            "start_sample": start, "end_sample": end, "observed_end_sample": observed_end,
            "start_s": start / 360, "end_s": end / 360, "duration_s": duration_s,
            "observed_duration_s": (observed_end - start) / 360,
            "fs_hz": record["fs_hz"], "channel_name": record["channel"]["name"],
            "units": record["channel"]["units"], "preparation_ref": config["preparation_ref"],
            "rhythm_intersections": intersections, "pure_label": pure_label,
            "target_class": target_class, "target_purity": fractions, "reference_purity": reference_purity,
            "technical_quality": {"policy_ref": policy, "status": "fail" if technical else "pass",
                                  "event_refs": gaps, "flags": [f for f in FLAG_PRIORITY if f in technical]},
            "eligible": target_class is not None and not technical,
            "exclusion_flags": ordered, "primary_exclusion_reason": ordered[0] if ordered else None,
            "reason_code": reason, "complete": end <= n,
        })
    return rows


def common_pairs(windows: list[dict]) -> list[dict]:
    """Selecciona pares de validation por referencia/calidad, nunca predicciones."""
    lookup = {(w["record_id"], w["duration_s"], w["end_sample"]): w for w in windows}
    if len(lookup) != len(windows):
        raise ValueError("Índices de ventana duplicados en la comparación común.")
    pairs = []
    for ten in sorted(windows, key=lambda w: (w["record_id"], w["end_sample"], w["duration_s"])):
        if ten["split"] != "validation" or ten["duration_s"] != 10 or not ten["eligible"]:
            continue
        five = lookup.get((ten["record_id"], 5, ten["end_sample"]))
        if five is None or not five["eligible"] or five["target_class"] != ten["target_class"]:
            continue
        if (five["start_sample"] != ten["end_sample"] - 1800
                or ten["start_sample"] != ten["end_sample"] - 3600
                or ten["end_sample"] % 3600):
            raise ValueError("Par común fuera de rejilla.")
        pairs.append({"record_id": ten["record_id"], "group_id": ten["group_id"],
                      "split": "validation", "end_sample": ten["end_sample"],
                      "decision_time_s": ten["end_sample"] / 360, "target_class": ten["target_class"],
                      "start_sample_5s": five["start_sample"], "start_sample_10s": ten["start_sample"],
                      "window_id_5s": five["window_id"], "window_id_10s": ten["window_id"]})
    return pairs


def summarize_rows(rows: list[dict], label: str | None = None) -> dict:
    """Conjuntos anidados y pérdidas por flags. Colas separadas de candidatas."""
    candidates = [w for w in rows if w["complete"]]
    pure = [w for w in candidates if w["pure_label"] == label] if label else [
        w for w in candidates if w["pure_label"] in LABELS]
    valid = [w for w in pure if w["technical_quality"]["status"] == "pass"]
    eligible = [w for w in valid if w["eligible"]]
    represented = valid if label == "(B" else eligible
    related = [w for w in rows if any(e["label"] == label for e in w["rhythm_intersections"])]
    intersecting = [w for w in related if w["complete"]]
    reference_samples = sum(e["end_sample"] - e["start_sample"] for w in related
                            for e in w["rhythm_intersections"] if e["label"] == label)
    durations = Counter()
    for w in represented:
        durations[w["group_id"]] += w["duration_s"]
    return {"candidates": len(candidates), "pure": len(pure),
            "technically_valid_all_candidates": sum(w["technical_quality"]["status"] == "pass" for w in candidates),
            "valid_pure": len(valid), "eligible": len(eligible),
            "potential_evidence_only": len(valid) if label == "(B" else 0,
            "label_intersecting_candidates": len(intersecting),
            "label_impure_candidates": len(intersecting) - len(pure),
            "label_reference_duration_s": reference_samples / 360,
            "label_related_exclusions": dict(sorted(Counter(f for w in related for f in w["exclusion_flags"]).items())),
            "pure_quality_losses": len(pure) - len(valid), "not_pure": len(candidates) - len(pure),
            "tail_events": sum(not w["complete"] for w in rows),
            "exclusions": dict(sorted(Counter(f for w in rows for f in w["exclusion_flags"]).items())),
            "records": sorted({w["record_id"] for w in represented}),
            "groups": sorted(durations), "represented_duration_s": sum(durations.values()),
            "concentration_by_group": concentration(dict(durations)) if durations else None}


def coverage(windows: list[dict], records: list[dict]) -> dict:
    """Cobertura nativa y por grupo, incluidos grupos con cero ventanas válidas."""
    result = {"native": [], "by_group": [], "afib_gate": [], "b_evidence": []}
    for duration in (5, 10, 30):
        for split in (*DEVELOPMENT, "development"):
            subset = [w for w in windows if w["duration_s"] == duration
                      and (split == "development" or w["split"] == split)]
            for label in ("(N", "(AFIB", "(B"):
                result["native"].append({"duration_s": duration, "split": split, "label": label,
                                          **summarize_rows(subset, label)})
            if split == "development":
                continue
            members = [r for r in records if r["split"] == split]
            for group in sorted({r["group_id"] for r in members}):
                group_rows = [w for w in subset if w["group_id"] == group]
                for label in ("(N", "(AFIB", "(B"):
                    result["by_group"].append({"duration_s": duration, "split": split, "group_id": group,
                                               "label": label, **summarize_rows(group_rows, label)})
            if duration in (5, 10):
                expected = sorted({r["group_id"] for r in members if any(
                    e["label"] == "(AFIB" for e in r["episodes"])})
                counts = {g: sum(w["eligible"] and w["pure_label"] == "(AFIB"
                                 for w in subset if w["group_id"] == g) for g in expected}
                result["afib_gate"].append({"duration_s": duration, "split": split,
                    "minimum_groups": 3 if split == "train" else 2, "minimum_windows_per_group": 2,
                    "eligible_by_expected_group": counts,
                    "pass": len(expected) >= (3 if split == "train" else 2) and all(c >= 2 for c in counts.values())})
            if duration == 5:
                expected = sorted({r["group_id"] for r in members if any(e["label"] == "(B" for e in r["episodes"])})
                counts = {g: sum(w["pure_label"] == "(B" and w["technical_quality"]["status"] == "pass"
                                 for w in subset if w["group_id"] == g) for g in expected}
                result["b_evidence"].append({"split": split, "duration_s": 5, "valid_by_annotated_group": counts,
                    "minimum_groups": 2, "groups_with_valid_windows": sum(c > 0 for c in counts.values()),
                    "passes_necessary_group_condition": sum(c > 0 for c in counts.values()) >= 2,
                    "accepted_main_class": False})
    return result


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")


def write_coverage_csv(path: Path, rows: list[dict]) -> None:
    fields = ["duration_s", "split", "group_id", "label", "candidates", "pure",
              "technically_valid_all_candidates", "valid_pure", "eligible", "potential_evidence_only", "not_pure",
              "pure_quality_losses", "tail_events", "represented_duration_s", "exclusions"]
    fields += ["label_intersecting_candidates", "label_impure_candidates", "label_reference_duration_s",
               "label_related_exclusions"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            output = {k: row[k] for k in fields}
            output["exclusions"] = json.dumps(output["exclusions"], sort_keys=True, separators=(",", ":"))
            output["label_related_exclusions"] = json.dumps(output["label_related_exclusions"], sort_keys=True, separators=(",", ":"))
            writer.writerow(output)


def build(output: Path = OUTPUT) -> dict:
    """Construcción completa local de Fase A. No existe ningún camino de fit."""
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if (config["main_dataset_labels"] != LABELS or config["durations_s"] != [5, 10, 30]
            or config["pure_label_fraction"] != 1.0 or config["grid_origin_sample"] != 0
            or config["stride_equals_duration"] is not True or config["preparation_ref"] is not None
            or config["phase"] != "A" or config["flag_priority"] != list(FLAG_PRIORITY)):
        raise ValueError("Configuración distinta de Fase A v1: necesita revisión explícita.")
    initial = config["initial_reference"]
    if (initial["channel"] != "MLII" or initial["units"] != "mV" or initial["fs_hz"] != 360
            or any(initial[k] is not None for k in ("filter", "resampling", "normalization"))):
        raise ValueError("Referencia inicial incompatible con #92/#95.")
    hashes = {p: sha256_file(ROOT / p) for p in config["protected_sources"]}
    if hashes != config["protected_sources"] or sha256_file(CRITERIA) != CRITERIA_SHA256:
        raise ValueError("Fuentes protegidas modificadas: detener, no reconstruir v1.")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    # Cargar JSON persistido no autoriza consumir su soporte histórico.
    assignment = validate_assignment(manifest, json.loads(SPLIT.read_text(encoding="utf-8")))
    ids = sorted(assignment["records"]["train"] + assignment["records"]["validation"])
    validate_population(ids, assignment)
    output = output.resolve()
    if output.is_relative_to(ROOT) and output != OUTPUT.resolve():
        raise ValueError("La salida del repositorio debe ser la carpeta ignorada específica de #103.")
    output.mkdir(parents=True, exist_ok=True)
    (output / "signals").mkdir(exist_ok=True)
    raw = ROOT / manifest["raw_path"]
    opened = install_raw_guard(raw, ids)
    integrity = manifest["integrity"]
    checksum_file = raw / integrity["checksums_file"]
    if (sha256_file(checksum_file) != integrity["checksums_sha256"]
            or sha256_file(raw / manifest["records_file"]) != integrity["records_sha256"]):
        raise ValueError("Referencia oficial de identidad alterada.")
    read_records(raw / manifest["records_file"], manifest["records"])
    checksums = {name.lstrip("*"): digest for digest, name in
                 (line.split(maxsplit=1) for line in checksum_file.read_text().splitlines())}
    records, windows = [], []
    for rid in ids:
        record, values = read_signal(rid, assignment, raw, manifest, checksums)
        np.save(output / "signals" / f"{rid}.npy", values.astype("<f8", copy=False), allow_pickle=False)
        for seconds in config["durations_s"]:
            windows.extend(make_windows(record, values, seconds, config))
        records.append({k: v for k, v in record.items() if k != "missing_mask"})
    windows.sort(key=lambda w: (w["record_id"], w["duration_s"], w["start_sample"]))
    pairs = common_pairs(windows)
    result = coverage(windows, records)
    result["common_validation"] = {"pairs": len(pairs), "groups": sorted({p["group_id"] for p in pairs}),
        "by_class": {str(c): sum(p["target_class"] == c for p in pairs) for c in (0, 1)},
        "by_group_class": {g: {str(c): sum(p["group_id"] == g and p["target_class"] == c for p in pairs)
                              for c in (0, 1)} for g in sorted({r["group_id"] for r in records if r["split"] == "validation"})},
        "represented_context_union_s": len(pairs) * 10,
        "represented_5s_union_s": len(pairs) * 5}
    write_jsonl(output / "intervals.jsonl", records)
    write_jsonl(output / "windows.jsonl", windows)
    write_jsonl(output / "main_index.jsonl", [w for w in windows if w["eligible"] and w["duration_s"] in (5, 10)])
    write_jsonl(output / "common_validation.jsonl", pairs)
    write_coverage_csv(output / "coverage_by_group.csv", result["by_group"])
    (output / "coverage.json").write_text(canonical_json(result), encoding="utf-8")
    produced = ["intervals.jsonl", "windows.jsonl", "main_index.jsonl", "common_validation.jsonl",
                "coverage_by_group.csv", "coverage.json"] + [f"signals/{rid}.npy" for rid in ids]
    code = Path(__file__)
    provenance = {**hashes, CONFIG.relative_to(ROOT).as_posix(): sha256_file(CONFIG),
                  code.relative_to(ROOT).as_posix(): sha256_file(code)}
    result_manifest = {
        "build_id": config["build_id"], "revision": config["revision"], "phase": "A",
        "identity": {"dataset_id": manifest["dataset_id"], "version": manifest["version"]},
        "base_commit": config["base_commit"], "provenance": provenance,
        "policy": {k: config[k] for k in ("main_dataset_labels", "durations_s", "grid_origin_sample",
                    "stride_equals_duration", "pure_label_fraction", "preparation_ref", "initial_reference")},
        "population": {s: {"records": assignment["records"][s], "groups": assignment["groups"][s]} for s in DEVELOPMENT},
        "records": [{k: v for k, v in r.items() if k != "episodes"} for r in records],
        "artifacts": {p: sha256_file(output / p) for p in produced},
        "coverage_summary": {k: v for k, v in result.items() if k != "by_group"},
        "environment": {"python": platform.python_version(), **{
            name: importlib.metadata.version(name) for name in ("numpy", "wfdb")}},
        "safeguards": {"raw_files_opened": sorted(set(opened)), "records_opened": ids,
                       "test_records_opened": [], "split_regenerated": False, "mapping_changed": False},
        "phase_b": {"status": "waiting_final_scope_102", "adjustments_consumed_duration": 0,
                    "required": ["final_scope_102", "identified_initial_preparation", "frozen_exact_G2"]},
    }
    result_manifest["scientific_identity_sha256"] = digest_json(result_manifest)
    if any(sha256_file(ROOT / p) != digest for p, digest in provenance.items()):
        raise ValueError("Procedencia cambió durante la construcción.")
    (output / "build_manifest.json").write_text(canonical_json(result_manifest), encoding="utf-8")
    return result_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    result = build(args.output_dir)
    print(f"Fase A: {len(result['records'])} registros, identidad {result['scientific_identity_sha256']}")
    print("RF no ejecutado. Siguiente gate: dictamen final de alcance #102.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
