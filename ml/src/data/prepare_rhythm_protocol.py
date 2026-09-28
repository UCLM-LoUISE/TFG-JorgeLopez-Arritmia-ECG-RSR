#!/usr/bin/env python3
"""Comprueba y reproduce la asignación de sujetos de #92 usando metadata de #86.

No lee .dat, no extrae ventanas y no entrena. --write crea el artefacto una sola
vez; por defecto verifica su igualdad exacta. Requiere la auditoría local previa.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from audit_mitbih_original import (
    MANIFEST, ROOT, group_records, rhythm_episodes, sha256_file,
)
import wfdb

REPORT = ROOT / "ml/reports/mitbih_original_audit.json"
ARTIFACT = ROOT / "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
AUDITOR = Path(__file__).with_name("audit_mitbih_original.py")
LABELS = ("(N", "(AFIB")
WINDOWS = (5, 10, 30)
SEED = "42"


def canonical_json(value: dict) -> str:
    """Serializa sin fecha, rutas personales ni valores no finitos."""
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


def grid_count(start: int, end: int, width: int, stride: int) -> int:
    """Cuenta rejilla k*stride contenida en [start,end), sin materializar ventanas."""
    if any(type(v) is not int for v in (start, end, width, stride)):
        raise ValueError("Límites y longitudes deben ser enteros.")
    if start < 0 or end < start or width <= 0 or stride <= 0:
        raise ValueError("Intervalo, ventana o stride inválidos.")
    first = (start + stride - 1) // stride
    last = (end - width) // stride
    return max(0, last - first + 1)


def validate_metadata(report: dict, manifest: dict) -> list[dict]:
    """Rechaza cohortes, grupos, canales o intervalos incoherentes del informe."""
    if (report.get("dataset_id") != manifest["dataset_id"]
            or report.get("dataset_version") != manifest["version"]
            or report.get("integrity", {}).get("ok") is not True):
        raise ValueError("Identidad o integridad de auditoría inválida.")
    records = report["records"]
    if sorted(r["record_id"] for r in records) != sorted(manifest["records"]):
        raise ValueError("Cohorte incompleta, duplicada o diferente.")
    groups = group_records(manifest["records"], manifest["subjects"]["shared_records"])
    for record in records:
        if record["group_id"] != groups[record["record_id"]]:
            raise ValueError("Grupo de sujeto diferente de la fuente.")
        if (record["fs_hz"] != manifest["expected_header"]["fs_hz"]
                or record["samples_per_channel"] != manifest["expected_header"]["samples_per_channel"]):
            raise ValueError("Frecuencia o longitud inesperada.")
        channels = record["channels"]
        if len(channels) != 2 or [c["index"] for c in channels] != [0, 1]:
            raise ValueError("Canales inválidos.")
        if sum(c["name"] == "MLII" for c in channels) > 1:
            raise ValueError("Selección MLII ambigua.")
        for channel in channels:
            if channel["units"] != "mV" or channel["adc_gain"] <= 0:
                raise ValueError("Conversión de unidades inválida.")
        previous, previous_label = 0, object()
        for episode in record["episodes"]:
            start, end, label = episode["start_sample"], episode["end_sample"], episode["label"]
            if (type(start) is not int or type(end) is not int or start != previous
                    or not start < end <= record["samples_per_channel"]
                    or (label is not None and not isinstance(label, str))
                    or label == previous_label):
                raise ValueError("Episodios no contiguos, inválidos o sin fusionar.")
            previous, previous_label = end, label
        if previous != record["samples_per_channel"]:
            raise ValueError("La cobertura de episodios no conserva el registro.")
    return sorted(records, key=lambda r: r["record_id"])


def verify_source_metadata(report: dict, manifest: dict) -> None:
    """Contrasta .hea/.atr con hashes oficiales y #86, sin volver a leer señales."""
    if report["manifest_sha256"] != sha256_file(MANIFEST) or report["script_sha256"] != sha256_file(AUDITOR):
        raise ValueError("El informe no corresponde al manifiesto/código auditado.")
    raw = ROOT / manifest["raw_path"]
    reference = manifest["integrity"]
    checksum = raw / reference["checksums_file"]
    if sha256_file(checksum) != reference["checksums_sha256"]:
        raise ValueError("Referencia oficial de hashes diferente.")
    if sha256_file(raw / manifest["records_file"]) != reference["records_sha256"]:
        raise ValueError("RECORDS diferente.")
    hashes = {name.lstrip("*"): digest for digest, name in
              (line.split(maxsplit=1) for line in checksum.read_text().splitlines())}
    for record in report["records"]:
        rid = record["record_id"]
        for suffix in ("hea", "atr"):
            name = f"{rid}.{suffix}"
            if sha256_file(raw / name) != hashes[name]:
                raise ValueError(f"Metadata alterada: {name}")
        header = wfdb.rdheader(str(raw / rid))
        if (header.fs != record["fs_hz"] or header.sig_len != record["samples_per_channel"]
                or header.n_sig != len(record["channels"])):
            raise ValueError(f"Cabecera e informe difieren: {rid}")
        for c in record["channels"]:
            i = c["index"]
            if (header.sig_name[i], header.units[i], header.adc_gain[i], header.baseline[i]) != (
                    c["name"], c["units"], c["adc_gain"], c["baseline"]):
                raise ValueError(f"Canal e informe difieren: {rid}")
        ann = wfdb.rdann(str(raw / rid), "atr")
        episodes, _ = rhythm_episodes(ann.sample, ann.symbol, ann.aux_note, header.sig_len)
        if episodes != record["episodes"]:
            raise ValueError(f"Episodios e informe difieren: {rid}")


def support(records: list[dict], labels: tuple[str, ...] = LABELS) -> dict:
    """Resume duraciones, episodios y rejilla antes de calidad, agrupando sujetos."""
    result = {}
    for label in labels:
        selected = [(r, e) for r in records for e in r["episodes"] if e["label"] == label]
        samples = sum(e["end_sample"] - e["start_sample"] for _, e in selected)
        counts = {}
        for seconds in WINDOWS:
            for divisor in (1, 2):
                width = seconds * 360
                by_group = defaultdict(int)
                for record, episode in selected:
                    by_group[record["group_id"]] += grid_count(
                        episode["start_sample"], episode["end_sample"], width, width // divisor)
                counts[f"w{seconds}_stride{seconds / divisor:g}"] = {
                    "windows": sum(by_group.values()),
                    "groups": sum(v > 0 for v in by_group.values()),
                }
        result[label] = {
            "samples": samples, "seconds": round(samples / 360, 6),
            "episodes": len(selected),
            "groups": len({r["group_id"] for r, _ in selected}),
            "records": len({r["record_id"] for r, _ in selected}),
            "grid_before_quality": counts,
        }
    return result


def rank_group(group: str) -> str:
    """Orden estable SHA-256 de semilla|grupo, independiente de RNG o plataforma."""
    return hashlib.sha256(f"{SEED}|{group}".encode("utf-8")).hexdigest()


def assign_groups(records: list[dict]) -> tuple[dict, dict]:
    """Aplica una única estratificación de soporte predefinida; no busca splits."""
    by_group = defaultdict(list)
    for record in records:
        by_group[record["group_id"]].append(record)
    strata = {"afib_30s": [], "afib_short_only": [], "without_afib": []}
    for group, members in by_group.items():
        afib = support(members)["(AFIB"]
        key = ("afib_30s" if afib["grid_before_quality"]["w30_stride30"]["windows"]
               else "afib_short_only" if afib["samples"] else "without_afib")
        strata[key].append(group)
    strata = {key: sorted(values, key=rank_group) for key, values in strata.items()}
    if [len(strata[key]) for key in strata] != [6, 1, 36]:
        raise ValueError("El soporte no coincide con las restricciones justificadas en #92; revisar, no reasignar.")
    long, short, normal = (strata[k] for k in strata)
    assigned = {
        "train": sorted(long[:2] + short + normal[:24]),
        "validation": sorted(long[2:4] + normal[24:30]),
        "test": sorted(long[4:] + normal[30:]),
    }
    all_groups = [g for values in assigned.values() for g in values]
    if len(all_groups) != len(set(all_groups)) or set(all_groups) != set(by_group):
        raise ValueError("Asignación incompleta o con fuga de sujetos.")
    return assigned, strata


def build_evidence(report: dict, manifest: dict) -> dict:
    """Genera evidencia compacta de soporte y partición, sin valores de señal."""
    records = validate_metadata(report, manifest)
    mlii = [r for r in records if any(c["name"] == "MLII" for c in r["channels"])]
    eligible = [r for r in mlii if any(e["label"] in LABELS for e in r["episodes"])]
    assigned, strata = assign_groups(eligible)
    partitions = {}
    for name, groups in assigned.items():
        subset = [r for r in eligible if r["group_id"] in groups]
        stats = support(subset)
        for label in LABELS:
            if any(stats[label]["grid_before_quality"][f"w{w}_stride{w}"]["groups"] < 2 for w in WINDOWS):
                raise ValueError("No hay dos grupos con soporte por clase y partición para todas las duraciones.")
        partitions[name] = {"groups": groups, "records": [r["record_id"] for r in subset], "support": stats}
    # Los contextos principales deben conservar los tres sujetos AFIB de train.
    for name in ("train", "validation"):
        for group in assigned[name]:
            members = [r for r in eligible if r["group_id"] == group]
            afib = support(members)["(AFIB"]
            if afib["samples"] and any(
                    afib["grid_before_quality"][f"w{w}_stride{w}"]["windows"] < 2 for w in (5, 10)):
                raise ValueError("Soporte AFIB insuficiente por sujeto en desarrollo para ventanas principales.")
    if any(partitions["train"]["support"]["(AFIB"]["grid_before_quality"][f"w{w}_stride{w}"]["groups"] < 3
           for w in (5, 10)):
        raise ValueError("Se requieren tres sujetos AFIB de train en ventanas principales.")
    all_labels = tuple(sorted({e["label"] for r in records for e in r["episodes"] if e["label"]}))
    rows = []
    for record in eligible:
        channel = next(c for c in record["channels"] if c["name"] == "MLII")
        rows.append({"record_id": record["record_id"], "group_id": record["group_id"],
                     "channel": channel, "support": support([record])})
    return {
        "protocol_id": "mitbih_rhythm_v1", "revision": "1.0.0",
        "status": "propuesta_para_revision_test_reservado",
        "identity": {"dataset_id": manifest["dataset_id"], "version": manifest["version"]},
        "selection": {"labels": list(LABELS), "channel": "MLII", "units": "mV", "fs_hz": 360},
        "assignment": {"seed": SEED, "rank": "sha256(UTF8(seed + '|' + group_id)) ascending",
                       "strata": strata, "quotas_train_validation_test": {
                           "afib_30s": [2, 2, 2], "afib_short_only": [1, 0, 0], "without_afib": [24, 6, 6]}},
        "excluded_records": [{"record_id": r["record_id"], "reason":
                              "sin_MLII" if r not in mlii else "sin_N_ni_AFIB"}
                             for r in records if r not in eligible],
        "support_all_corpus": support(records, all_labels),
        "support_mlii_corpus": support(mlii, all_labels),
        "partitions": partitions, "record_support": rows,
        "support_scope": "Conteos aritméticos en rejilla desde muestra 0, pureza 100%, antes de calidad; no ventanas extraídas.",
    }


def main() -> int:
    """Valida fuentes y crea/verifica el artefacto; nunca sobrescribe otra propuesta."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Crear evidencia; rechazar sobrescritura diferente.")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    report = json.loads(REPORT.read_text())
    validate_metadata(report, manifest)
    verify_source_metadata(report, manifest)
    evidence = build_evidence(report, manifest)
    evidence["provenance"] = {
        "manifest_path": MANIFEST.relative_to(ROOT).as_posix(), "manifest_sha256": sha256_file(MANIFEST),
        "audit_report_path": REPORT.relative_to(ROOT).as_posix(), "audit_report_sha256": sha256_file(REPORT),
        "audit_script_sha256": sha256_file(AUDITOR), "protocol_script_sha256": sha256_file(Path(__file__)),
        "verified_now": "RECORDS, referencia SHA256SUMS, 48 .hea y 48 .atr; metadata contrastada con #86. Sin lectura .dat.",
    }
    text = canonical_json(evidence)
    if ARTIFACT.exists():
        if ARTIFACT.read_text() != text:
            raise ValueError("La evidencia difiere: no sobrescribir ni cambiar el test; revisar la discrepancia.")
        print("OK: evidencia idéntica; 43 grupos / 44 registros; test reservado.")
    elif args.write:
        ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
        with ARTIFACT.open("x") as stream:
            stream.write(text)
        print(f"Creada propuesta: {ARTIFACT.relative_to(ROOT)}")
    else:
        raise FileNotFoundError("Falta evidencia. Revisar protocolo y usar --write para la primera creación.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
