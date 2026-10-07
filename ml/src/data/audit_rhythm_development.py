#!/usr/bin/env python3
"""Audita intervalos de desarrollo de #102 sin leer ECG, test ni crear ventanas.

Desde la raíz: .venv/bin/python -B ml/src/data/audit_rhythm_development.py
Los criterios deben existir antes del análisis. La asignación v1 nunca se crea
ni se regenera. El informe JSON es local y no declara clases nuevas aceptadas.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
from pathlib import Path
import platform
from statistics import mean, median

import wfdb
from audit_mitbih_original import (
    MANIFEST, RHYTHM_MEANINGS, ROOT, concentration, group_records,
    read_records, rhythm_episodes, sha256_file,
)
from prepare_rhythm_protocol import canonical_json

SPLIT = ROOT / "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
CRITERIA = ROOT / "ml/configs/rhythm_v1/criterios_predeclarados_v1.json"
CRITERIA_SHA256 = "95ed5cd93ee01a64018535f92c9c9922aa22b3858ae1d1563dead49bdf9f675a"
REPORT = ROOT / "ml/reports/rhythm_development_audit_v1.json"
DEVELOPMENT = ("train", "validation")
# Duraciones principales vigentes de #92 §4.2, no mínimos nuevos de soporte.
PRINCIPAL_WINDOW_SECONDS = (5, 10)
TEMPORAL_PROTOCOL = ROOT / "docs/ml/issue_92_protocolo_ritmos_ecg.md"


def validate_assignment(manifest: dict, artifact: dict) -> dict:
    """Valida solo identidad y pertenencia persistidas, sin consumir soporte."""
    if (artifact["identity"] != {"dataset_id": manifest["dataset_id"], "version": manifest["version"]}
            or artifact["protocol_id"] != "mitbih_rhythm_v1"
            or artifact["revision"] != "1.0.0"
            or artifact["selection"] != {
                "channel": "MLII", "fs_hz": 360, "labels": ["(N", "(AFIB"], "units": "mV"}
            or artifact["assignment"]["seed"] != "42"):
        raise ValueError("Identidad, selección o semilla v1 diferente: revisar, no reasignar.")
    if set(artifact["partitions"]) != {"train", "validation", "test"}:
        raise ValueError("Se requieren las tres particiones persistidas.")
    canonical = manifest["records"]
    if len(set(canonical)) != len(canonical):
        raise ValueError("Registros duplicados en el manifiesto.")
    groups_by_record = group_records(canonical, manifest["subjects"]["shared_records"])
    if ({"201", "202"} <= set(canonical)
            and groups_by_record["201"] != groups_by_record["202"]):
        raise ValueError("201/202 deben compartir el grupo documentado.")
    records, groups = {}, {}
    seen_records, seen_groups = set(), set()
    for name in (*DEVELOPMENT, "test"):
        partition = artifact["partitions"][name]
        ids, gids = partition["records"], partition["groups"]
        if (not isinstance(ids, list) or not isinstance(gids, list) or not ids
                or len(set(ids)) != len(ids) or len(set(gids)) != len(gids)
                or not set(ids) <= set(canonical)
                or seen_records.intersection(ids) or seen_groups.intersection(gids)):
            raise ValueError("Pertenencia inválida o registros/grupos compartidos entre splits.")
        if {groups_by_record[r] for r in ids} != set(gids):
            raise ValueError("Los grupos persistidos no corresponden a sus registros.")
        seen_records.update(ids)
        seen_groups.update(gids)
        records[name], groups[name] = sorted(ids), sorted(gids)
    excluded = [r["record_id"] for r in artifact["excluded_records"]]
    if (len(set(excluded)) != len(excluded) or seen_records.intersection(excluded)
            or seen_records.union(excluded) != set(canonical)):
        raise ValueError("Cohorte y exclusiones no cubren exactamente el manifiesto.")
    if any({"201", "202"}.intersection(ids) and not {"201", "202"} <= set(ids)
           for ids in records.values()):
        raise ValueError("201/202 deben permanecer juntos sin concatenar registros.")
    return {"records": records, "groups": groups, "group_by_record": groups_by_record}


def validate_population(record_ids: list[str], assignment: dict) -> None:
    """Rechaza test y cualquier ID no autorizado antes de abrir sus archivos."""
    development = set(assignment["records"]["train"]) | set(assignment["records"]["validation"])
    test = set(assignment["records"]["test"])
    if (development.intersection(test) or test.intersection(record_ids)
            or not set(record_ids) <= development or len(set(record_ids)) != len(record_ids)):
        raise ValueError("Población no autorizada: test, duplicados o IDs fuera de desarrollo.")


def read_development_record(record_id: str, assignment: dict, raw: Path,
                            manifest: dict, checksums: dict) -> dict:
    """Lee únicamente .hea/.atr autorizados y selecciona MLII por su nombre."""
    validate_population([record_id], assignment)
    hashes = {}
    for suffix in ("hea", "atr"):
        filename = f"{record_id}.{suffix}"
        path = raw / filename
        if path.is_symlink() or sha256_file(path) != checksums[filename]:
            raise ValueError(f"Metadata de desarrollo diferente de la referencia: {filename}")
        hashes[filename] = checksums[filename]
    base = str(raw / record_id)
    header = wfdb.rdheader(base)
    expected = manifest["expected_header"]
    if (header.record_name != record_id or header.fs != expected["fs_hz"]
            or header.sig_len != expected["samples_per_channel"]
            or header.n_sig != expected["n_channels"]
            or header.fmt != [expected["signal_format"]] * header.n_sig
            or header.file_name != [f"{record_id}.dat"] * header.n_sig
            or header.samps_per_frame != [1] * header.n_sig
            or header.sig_name.count("MLII") != 1):
        raise ValueError(f"Cabecera de desarrollo incompatible: {record_id}")
    index = header.sig_name.index("MLII")
    if (header.units[index] != "mV" or not math.isfinite(header.adc_gain[index])
            or header.adc_gain[index] <= 0 or not math.isfinite(header.baseline[index])):
        raise ValueError(f"Conversión física MLII inválida: {record_id}")
    annotation = wfdb.rdann(base, "atr")
    episodes, _ = rhythm_episodes(
        annotation.sample, annotation.symbol, annotation.aux_note, header.sig_len)
    split = next(name for name in DEVELOPMENT if record_id in assignment["records"][name])
    return {
        "record_id": record_id, "group_id": assignment["group_by_record"][record_id],
        "split": split, "fs_hz": header.fs, "samples_per_channel": header.sig_len,
        "channel": {"index": index, "name": "MLII", "units": header.units[index],
                    "adc_gain": header.adc_gain[index], "baseline": header.baseline[index]},
        "source_sha256": hashes, "episodes": episodes,
    }


def label_statistics(records: list[dict], label: str | None) -> dict:
    """Cuenta intervalos y duración, conservando registros y grupos distintos."""
    by_record, by_group = {}, {}
    durations = []
    for record in sorted(records, key=lambda r: r["record_id"]):
        lengths = [(e["end_sample"] - e["start_sample"]) / record["fs_hz"]
                   for e in record["episodes"] if e["label"] == label]
        if not lengths:
            continue
        if any(not math.isfinite(v) or v <= 0 for v in lengths):
            raise ValueError("Duración de episodio inválida.")
        durations.extend(lengths)
        rid, gid = record["record_id"], record["group_id"]
        by_record[rid] = {"record_id": rid, "group_id": gid,
                          "episodes_count": len(lengths), "duration_s": sum(lengths)}
        group = by_group.setdefault(gid, {
            "group_id": gid, "records": [], "episodes_count": 0, "duration_s": 0.0})
        group["records"].append(rid)
        group["episodes_count"] += len(lengths)
        group["duration_s"] += sum(lengths)
    record_seconds = {k: v["duration_s"] for k, v in by_record.items()}
    group_seconds = {k: v["duration_s"] for k, v in by_group.items()}
    return {
        "records_count": len(by_record), "groups_count": len(by_group),
        "episodes_count": len(durations), "duration_s": sum(durations),
        "episode_duration_s": {
            "min": min(durations) if durations else None,
            "mean": mean(durations) if durations else None,
            "median": median(durations) if durations else None,
            "max": max(durations) if durations else None},
        "by_record": [by_record[k] for k in sorted(by_record)],
        "by_group": [by_group[k] for k in sorted(by_group)],
        "record_concentration": concentration(record_seconds) if record_seconds else None,
        "group_concentration": concentration(group_seconds) if group_seconds else None,
    }


def provisional_decision(label: str, stats: dict, criteria: dict) -> dict:
    """Aplica C2/C6 sin aceptar clases ni convertir concentración en un umbral."""
    rule = criteria["criteria"]["C6_provisional_decision"]
    if label not in RHYTHM_MEANINGS:
        return {"status": rule["pending_status"], "reason": "Significado de ritmo no documentado."}
    independence = criteria["criteria"]["C2_independence"]
    limits = independence["afib_minimum_groups"] if label == "(AFIB" else independence["minimum_groups"]
    counts = {name: stats[name]["groups_count"] for name in DEVELOPMENT}
    failed = [name for name in DEVELOPMENT if counts[name] < limits[name]]
    if failed:
        baseline = label in criteria["baseline_labels"]
        return {
            "status": rule["pending_status"] if baseline else rule["rejected_status"],
            "reason": f"C2: grupos train/validation={counts['train']}/{counts['validation']}, "
                      f"mínimos={limits['train']}/{limits['validation']}. "
                      + ("Gate v1 bloqueado, sin reasignación." if baseline
                         else "La cobertura posterior no puede crear grupos independientes ausentes.")}
    return {"status": rule["candidate_status"],
            "reason": f"C2: grupos train/validation={counts['train']}/{counts['validation']}. "
                      "Supera independencia anotada, no suficiencia efectiva. C3/C4/C5 pendientes de #103."}


def principal_protocol_decision(label: str, stats: dict, criteria: dict, screen: dict) -> dict:
    """Distingue una imposibilidad temporal necesaria de la cobertura no medida."""
    rule = criteria["criteria"]["C6_provisional_decision"]
    if (screen["status"] != rule["candidate_status"]
            or criteria["criteria"]["C5_effective_coverage"]["pure_label_fraction"] != 1.0):
        return screen
    for name in DEVELOPMENT:
        maximum = stats[name]["episode_duration_s"]["max"]
        if maximum is not None and maximum < min(PRINCIPAL_WINDOW_SECONDS):
            return {
                "status": rule["pending_status"] if label in criteria["baseline_labels"]
                          else rule["rejected_status"],
                "reason": f"{name}: episodio máximo={maximum:.6f} s < 5 s. "
                          "Imposible una ventana pura completa de 5/10 s del protocolo principal "
                          "vigente (#92 §4.1–4.2), sin contar ventanas. #103 no puede cambiar "
                          "esta condición. No excluye otros diseños temporales."}
    return screen


def summarize(records: list[dict], criteria: dict) -> dict:
    """Resume solo desarrollo y desconocidos, sin construir o contar ventanas."""
    if any(r["split"] not in DEVELOPMENT for r in records):
        raise ValueError("El resumen admite únicamente train/validation.")
    if len({r["record_id"] for r in records}) != len(records):
        raise ValueError("Registros duplicados en el resumen.")
    observed = {e["label"] for r in records for e in r["episodes"] if e["label"] is not None}
    populations = {name: [r for r in records if r["split"] == name] for name in DEVELOPMENT}
    populations["development"] = records
    rows = []
    for label in sorted(observed | set(criteria["baseline_labels"])):
        stats = {name: label_statistics(subset, label) for name, subset in populations.items()}
        screen = provisional_decision(label, stats, criteria)
        rows.append({"label": label, "meaning_es": RHYTHM_MEANINGS.get(label), **stats,
                     "independence_screen": screen,
                     "provisional": principal_protocol_decision(label, stats, criteria, screen)})
    unknown = {name: label_statistics(subset, None) for name, subset in populations.items()}
    return {"rhythms": rows, "unannotated": unknown,
            "quality_loss": None, "effective_coverage": None,
            "pending_issue": 103, "final_additional_classes": None}


def audit_development() -> dict:
    """Comprueba referencias fijadas y audita únicamente los IDs autorizados."""
    if sha256_file(CRITERIA) != CRITERIA_SHA256:
        raise ValueError("Criterios v1 distintos de la predeclaración: requiere nueva revisión explícita.")
    criteria = json.loads(CRITERIA.read_text(encoding="utf-8"))
    if (criteria["criteria_id"] != "criterios_predeclarados_v1"
            or criteria["revision"] != "1.0.0"
            or criteria["analysis_splits"] != list(DEVELOPMENT)):
        raise ValueError("Falta la predeclaración v1 exclusivamente de desarrollo.")
    criteria_hash = sha256_file(CRITERIA)
    for relative, expected in criteria["protected_sources"].items():
        if sha256_file(ROOT / relative) != expected:
            raise ValueError(f"Fuente protegida alterada: {relative}")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    artifact = json.loads(SPLIT.read_text(encoding="utf-8"))
    if (artifact["provenance"]["manifest_sha256"] != sha256_file(MANIFEST)
            or artifact["provenance"]["audit_script_sha256"] != sha256_file(
                Path(__file__).with_name("audit_mitbih_original.py"))
            or artifact["provenance"]["protocol_script_sha256"] != sha256_file(
                Path(__file__).with_name("prepare_rhythm_protocol.py"))):
        raise ValueError("La procedencia persistida no coincide con los archivos protegidos.")
    assignment = validate_assignment(manifest, artifact)
    ids = sorted(assignment["records"]["train"] + assignment["records"]["validation"])
    validate_population(ids, assignment)
    raw = ROOT / manifest["raw_path"]
    reference = manifest["integrity"]
    checksum_path = raw / reference["checksums_file"]
    if (sha256_file(checksum_path) != reference["checksums_sha256"]
            or sha256_file(raw / manifest["records_file"]) != reference["records_sha256"]):
        raise ValueError("Referencia oficial de identidad diferente.")
    read_records(raw / manifest["records_file"], manifest["records"])
    checksums = {name.lstrip("*"): digest for digest, name in
                 (line.split(maxsplit=1) for line in checksum_path.read_text().splitlines())}
    records = [read_development_record(rid, assignment, raw, manifest, checksums) for rid in ids]
    result = summarize(records, criteria)
    result.update({
        "audit_id": "rhythm_development_audit_v1", "revision": "1.0.1",
        "status": "provisional_pending_issue_103", "identity": artifact["identity"],
        "provenance": {
            "criteria_path": CRITERIA.relative_to(ROOT).as_posix(), "criteria_sha256": criteria_hash,
            "protected_sources": criteria["protected_sources"],
            "temporal_protocol_path": TEMPORAL_PROTOCOL.relative_to(ROOT).as_posix(),
            "temporal_protocol_sha256": sha256_file(TEMPORAL_PROTOCOL),
            "principal_window_durations_s": list(PRINCIPAL_WINDOW_SECONDS),
            "script_sha256": sha256_file(Path(__file__)),
            "environment": {"python": platform.python_version(),
                            "wfdb": importlib.metadata.version("wfdb"),
                            "numpy": importlib.metadata.version("numpy")}},
        "population": {name: {"records": assignment["records"][name],
                              "groups": assignment["groups"][name]} for name in DEVELOPMENT},
        "safeguards": {
            "development_test_intersection_empty": True,
            "records_analyzed": ids, "test_records_analyzed": [],
            "data_extensions_read": ["hea", "atr"], "signal_read": False,
            "split_regenerated": False, "mapping_changed": False},
        "records": records})
    if sha256_file(CRITERIA) != criteria_hash or any(
            sha256_file(ROOT / p) != digest for p, digest in criteria["protected_sources"].items()):
        raise ValueError("Criterios o fuentes cambiaron durante la auditoría.")
    return result


def main() -> int:
    """Genera un informe específico local y nunca sobrescribe evidencia histórica."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPORT, help="JSON específico o salida fuera del repositorio.")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.suffix != ".json" or (output.is_relative_to(ROOT) and output != REPORT):
        raise ValueError("Solo se admite el informe específico o un JSON fuera del repositorio.")
    result = audit_development()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(canonical_json(result), encoding="utf-8")
    print(f"OK: {len(result['records'])} registros de desarrollo, sin lectura de test/ECG. Informe: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
