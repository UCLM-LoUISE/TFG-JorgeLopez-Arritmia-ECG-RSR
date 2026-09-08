#!/usr/bin/env python3
"""Audita MIT-BIH original sin transformar RAW, crear ventanas ni entrenar.

Desde la raíz: .venv/bin/python ml/src/data/audit_mitbih_original.py
El manifiesto fija la identidad; el JSON es el único informe derivado completo.
--update-doc actualiza exclusivamente la tabla delimitada del documento #86.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.metadata
import json
from pathlib import Path, PurePosixPath
import platform
import re
from statistics import mean, median
import sys

import numpy as np
import wfdb


ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "ml/data/manifests/mitbih_original.json"
REPORT = ROOT / "ml/reports/mitbih_original_audit.json"
DOCUMENT = ROOT / "docs/ml/issue_86_auditoria_mitbih_original.md"
BEGIN = "<!-- BEGIN MITBIH AUDIT: GENERATED -->"
END = "<!-- END MITBIH AUDIT: GENERATED -->"
UNKNOWN = "UNANNOTATED"  # Categoría de cobertura, nunca una clase de ritmo.
WINDOW_SECONDS = (5, 10, 30)
RHYTHM_SOURCE = "https://physionet.org/physiobank/database/html/mitdbdir/intro.htm"
RHYTHM_MEANINGS = {
    "(AB": "Bigeminismo auricular",
    "(AFIB": "Fibrilación auricular",
    "(AFL": "Flutter auricular",
    "(B": "Bigeminismo ventricular",
    "(BII": "Bloqueo auriculoventricular de segundo grado",
    "(IVR": "Ritmo idioventricular",
    "(N": "Ritmo sinusal normal",
    "(NOD": "Ritmo nodal (unión auriculoventricular)",
    "(P": "Ritmo estimulado por marcapasos",
    "(PREX": "Preexcitación (WPW)",
    "(SBR": "Bradicardia sinusal",
    "(SVTA": "Taquiarritmia supraventricular",
    "(T": "Trigeminismo ventricular",
    "(VFL": "Flutter ventricular",
    "(VT": "Taquicardia ventricular",
}


def sha256_file(path: Path) -> str:
    """Calcula SHA-256 por bloques, sin cargar un archivo RAW entero."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_records(path: Path, expected: list[str]) -> list[str]:
    """Lee exclusivamente RECORDS raíz y rechaza duplicados, rutas o cambios."""
    records = path.read_text(encoding="ascii").splitlines()
    if not records or any(not re.fullmatch(r"[0-9]{3}", r) for r in records):
        raise ValueError("RECORDS debe contener un identificador de tres cifras por línea.")
    if len(records) != len(set(records)) or records != expected:
        raise ValueError("RECORDS no coincide con la lista canónica del manifiesto.")
    return records


def group_records(records: list[str], shared: list[list[str]]) -> dict[str, str]:
    """Asigna grupos estables y une únicamente relaciones documentadas."""
    groups = {r: f"mitdb_subject_{r}" for r in records}
    assigned = set()
    for members in shared:
        if (len(members) < 2 or len(set(members)) != len(members)
                or not set(members) <= set(records) or assigned.intersection(members)):
            raise ValueError("Relación de sujetos duplicada, solapada o desconocida.")
        group = "mitdb_subject_" + "_".join(sorted(members))
        groups.update({r: group for r in members})
        assigned.update(members)
    return groups


def verify_integrity(raw: Path, manifest: dict) -> dict:
    """Comprueba la referencia fijada, cada hash y archivos ausentes/adicionales."""
    reference = manifest["integrity"]
    checksum_path = raw / reference["checksums_file"]
    if sha256_file(checksum_path) != reference["checksums_sha256"]:
        raise ValueError("SHA256SUMS.txt difiere de la referencia oficial fijada.")
    expected = {}
    for line in checksum_path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) +\*?(.+)", line)
        if not match:
            raise ValueError("Línea inválida en la lista de hashes.")
        digest, name = match.groups()
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts
                or name in expected or "\\" in name):
            raise ValueError(f"Ruta inválida o duplicada en SHA256SUMS: {name}")
        expected[name] = digest
    entries = list(raw.rglob("*"))
    if any(p.is_symlink() for p in entries):
        raise ValueError("La extracción RAW debe contener archivos, no enlaces simbólicos.")
    found = {p.relative_to(raw).as_posix() for p in entries if p.is_file()}
    missing = sorted(set(expected) - found)
    extra = sorted(found - set(expected) - {reference["checksums_file"]})
    mismatches = sorted(name for name in set(expected) & found
                        if sha256_file(raw / name) != expected[name])
    required = {f"{r}.{ext}" for r in manifest["records"]
                for ext in manifest["used_extensions"]}
    uncovered = sorted(required - set(expected))
    record_hash_ok = (manifest["records_file"] in found
                      and sha256_file(raw / manifest["records_file"])
                      == reference["records_sha256"])
    return {
        "ok": not (missing or extra or mismatches or uncovered) and record_hash_ok,
        "reference_sha256": reference["checksums_sha256"],
        "files_found": len(found),
        "files_listed_in_checksums": len(expected),
        "files_verified": len(set(expected) & found) - len(mismatches),
        "missing_files": missing,
        "unexpected_files": extra,
        "hash_mismatches": mismatches,
        "required_files_without_reference": uncovered,
        "records_hash_ok": record_hash_ok,
        "experimental_files": len(required),
        "auxiliary_files_verified": len(set(expected) - required),
        "alternative_root_annotations": sorted(
            name for name in expected if "/" not in name and ".at" in name
            and name not in required),
    }


def rhythm_episodes(samples, symbols, notes, n_samples: int) -> tuple[list[dict], dict]:
    """Convierte cambios RHYTHM en intervalos [inicio, fin) sin inventar etiquetas.

    Antes del primer cambio el ritmo es desconocido. Se fusionan repeticiones
    consecutivas de la misma etiqueta y se conserva el último ritmo hasta EOF.
    Los NUL finales de aux_note son relleno del formato, no parte del nombre.
    """
    if n_samples <= 0 or not (len(samples) == len(symbols) == len(notes)):
        raise ValueError("Anotaciones de longitud incompatible o registro vacío.")
    episodes = []
    current = None
    start = 0
    previous_sample = -1
    previous_change = -1
    events = repeated = nul_padded = 0
    for raw_sample, symbol, note in zip(samples, symbols, notes):
        sample = int(raw_sample)
        if sample != raw_sample or not 0 <= sample < n_samples or sample < previous_sample:
            raise ValueError("Anotaciones fuera de orden o del intervalo del registro.")
        previous_sample = sample
        if symbol != "+":
            if note.startswith("("):
                raise ValueError("aux_note con aspecto de ritmo sin código RHYTHM (+).")
            continue
        label = note.rstrip("\x00")
        if not label.startswith("(") or len(label) < 2 or "\x00" in label:
            raise ValueError("Cambio RHYTHM sin etiqueta interpretable.")
        events += 1
        nul_padded += int(label != note)
        if sample == previous_change and label != current:
            raise ValueError("Dos ritmos diferentes en la misma muestra: revisión necesaria.")
        previous_change = sample
        if label == current:
            repeated += 1
            continue
        if sample > start:
            episodes.append({"start_sample": start, "end_sample": sample, "label": current})
        current, start = label, sample
    episodes.append({"start_sample": start, "end_sample": n_samples, "label": current})
    if sum(e["end_sample"] - e["start_sample"] for e in episodes) != n_samples:
        raise ValueError("La cobertura temporal no coincide con la longitud del registro.")
    return episodes, {
        "rhythm_events": events,
        "repeated_same_rhythm_events": repeated,
        "nul_padded_rhythm_notes": nul_padded,
    }


def audit_record(raw: Path, record: str, group: str, expected: dict) -> dict:
    """Verifica cabecera y señal digital; extrae metadata y episodios de .atr."""
    base = str(raw / record)
    header = wfdb.rdheader(base)
    if (header.record_name != record or header.fs != expected["fs_hz"]
            or header.n_sig != expected["n_channels"]
            or header.sig_len != expected["samples_per_channel"]
            or header.fmt != [expected["signal_format"]] * header.n_sig
            or header.file_name != [f"{record}.dat"] * header.n_sig
            or header.samps_per_frame != [1] * header.n_sig):
        raise ValueError(f"{record}: cabecera diferente de la identidad registrada.")
    if (raw / f"{record}.dat").stat().st_size != header.sig_len * header.n_sig * 3 // 2:
        raise ValueError(f"{record}: tamaño incompatible con el formato 212.")
    signal = wfdb.rdrecord(base, physical=False, return_res=16).d_signal
    if signal.shape != (header.sig_len, header.n_sig):
        raise ValueError(f"{record}: número de muestras decodificadas incorrecto.")
    checksums = [int(v) % 65536 for v in signal.sum(axis=0, dtype=np.int64)]
    if (checksums != [v % 65536 for v in header.checksum]
            or signal[0].tolist() != header.init_value):
        raise ValueError(f"{record}: checksum WFDB o muestra inicial incorrectos.")
    annotation = wfdb.rdann(base, "atr")
    episodes, counters = rhythm_episodes(
        annotation.sample, annotation.symbol, annotation.aux_note, header.sig_len)
    return {
        "record_id": record,
        "group_id": group,
        "fs_hz": header.fs,
        "samples_per_channel": header.sig_len,
        "duration_s": header.sig_len / header.fs,
        "channels": [
            {"index": i, "name": name, "format": header.fmt[i],
             "adc_gain": header.adc_gain[i], "baseline": header.baseline[i],
             "units": header.units[i], "adc_resolution_bits": header.adc_res[i]}
            for i, name in enumerate(header.sig_name)
        ],
        "digital_signal_checksums_ok": True,
        "annotation_symbol_counts": dict(sorted(Counter(annotation.symbol).items())),
        **counters,
        "episodes": episodes,
    }


def concentration(durations: dict[str, float]) -> dict:
    """Cuantifica cuánto depende una clase de sus registros o grupos dominantes."""
    ranked = sorted(durations.items(), key=lambda item: (-item[1], item[0]))
    total = sum(durations.values())
    return {
        "top_id": ranked[0][0],
        "top_share_pct": 100 * ranked[0][1] / total,
        "top_3_share_pct": 100 * sum(value for _, value in ranked[:3]) / total,
        "effective_count_by_duration": 1 / sum((value / total) ** 2 for value in durations.values()),
        "duration_without_top_s": total - ranked[0][1],
    }


def preliminary_viability(label: str, n_groups: int, top_share: float, windows: dict) -> dict:
    """Aplica criterios estructurales explícitos; no decide clases ni particiones."""
    if label == UNKNOWN or label not in RHYTHM_MEANINGS:
        return {"status": "pendiente de análisis", "reason": "Cobertura sin ritmo o significado no documentado; no es una clase seleccionada."}
    if n_groups < 3:
        return {"status": "insuficiente", "reason": "Menos de tres sujetos: imposible representar la clase en train/validation/test disjuntos."}
    if windows["5"]["n_groups"] < 3:
        return {"status": "insuficiente", "reason": "Ni la ventana candidata más corta conserva episodios puros en tres sujetos."}
    if n_groups >= 6 and top_share <= 50 and windows["30"]["n_groups"] >= 6:
        return {"status": "candidato fuerte", "reason": "Soporte estructural: al menos seis sujetos con episodios de 30 s y ninguno aporta la mayoría del tiempo; viabilidad conjunta y calidad pendientes."}
    return {"status": "candidato con reservas", "reason": "Tres o más sujetos, pero soporte reducido, concentración o pérdida de diversidad con ventanas largas; requiere estudiar la partición conjunta."}


def summarize_rhythms(records: list[dict]) -> list[dict]:
    """Agrega episodios, duración, diversidad y capacidad temporal sin segmentar ECG."""
    occurrences = defaultdict(list)
    total_s = sum(r["duration_s"] for r in records)
    for record in records:
        for episode in record["episodes"]:
            length = episode["end_sample"] - episode["start_sample"]
            occurrences[episode["label"] or UNKNOWN].append(
                (record["record_id"], record["group_id"], length, record["fs_hz"]))
    summary = []
    for label, items in sorted(occurrences.items()):
        durations = [length / fs for _, _, length, fs in items]
        by_record, by_group = Counter(), Counter()
        for record, group, length, fs in items:
            by_record[record] += length / fs
            by_group[group] += length / fs
        windows = {}
        for seconds in WINDOW_SECONDS:
            eligible = [x for x in items if x[2] >= seconds * x[3]]
            windows[str(seconds)] = {
                "n_episodes": len(eligible),
                "n_records": len({x[0] for x in eligible}),
                "n_groups": len({x[1] for x in eligible}),
                "group_ids": sorted({x[1] for x in eligible}),
                "pure_nonoverlap_upper_bound": sum(int(length // (seconds * fs))
                                                    for _, _, length, fs in items),
                "time_in_shorter_episodes_pct": 100 * sum(
                    length / fs for _, _, length, fs in items if length < seconds * fs
                ) / sum(durations),
            }
        group_concentration = concentration(by_group)
        summary.append({
            "label": label,
            "meaning_es": RHYTHM_MEANINGS.get(label, "Sin etiqueta de ritmo documentada"),
            "n_episodes": len(items),
            "duration_s": sum(durations),
            "mean_episode_s": mean(durations),
            "median_episode_s": median(durations),
            "min_episode_s": min(durations),
            "max_episode_s": max(durations),
            "time_pct": 100 * sum(durations) / total_s,
            "n_records": len(by_record),
            "n_groups": len(by_group),
            "duration_s_by_record": dict(sorted(by_record.items())),
            "duration_s_by_group": dict(sorted(by_group.items())),
            "record_concentration": concentration(by_record),
            "group_concentration": group_concentration,
            "candidate_windows_s": windows,
            "preliminary_viability": preliminary_viability(
                label, len(by_group), group_concentration["top_share_pct"], windows),
        })
    if not np.isclose(sum(r["duration_s"] for r in summary), total_s, rtol=0, atol=1e-8):
        raise ValueError("La distribución de ritmos no conserva la duración total.")
    return summary


def audit(raw: Path, manifest: dict) -> dict:
    """Ejecuta la auditoría completa solo si los archivos superan la integridad."""
    integrity = verify_integrity(raw, manifest)
    report = {
        "schema_version": "1.0.0",
        "dataset_id": manifest["dataset_id"],
        "dataset_version": manifest["version"],
        "manifest_path": MANIFEST.relative_to(ROOT).as_posix(),
        "manifest_sha256": sha256_file(MANIFEST),
        "script_sha256": sha256_file(Path(__file__)),
        "raw_path": manifest["raw_path"],
        "environment": {"python": platform.python_version(), **{
            name: importlib.metadata.version(name) for name in ("wfdb", "numpy", "pandas")}},
        "integrity": integrity,
    }
    if not integrity["ok"]:
        return report
    names = read_records(raw / manifest["records_file"], manifest["records"])
    groups = group_records(names, manifest["subjects"]["shared_records"])
    if len(set(groups.values())) != manifest["subjects"]["published_count"]:
        raise ValueError("Los grupos no coinciden con el número de sujetos publicado.")
    records = [audit_record(raw, name, groups[name], manifest["expected_header"]) for name in names]
    rhythms = summarize_rhythms(records)
    unknown = next((r["duration_s"] for r in rhythms if r["label"] == UNKNOWN), 0)
    channel_sets = Counter(tuple(c["name"] for c in r["channels"]) for r in records)
    report.update({
        "summary": {
            "n_records": len(records), "n_groups": len(set(groups.values())),
            "fs_hz": sorted({r["fs_hz"] for r in records}),
            "samples_per_channel_total": sum(r["samples_per_channel"] for r in records),
            "duration_s": sum(r["duration_s"] for r in records),
            "n_rhythm_labels": sum(r["label"] != UNKNOWN for r in rhythms),
            "rhythm_events": sum(r["rhythm_events"] for r in records),
            "n_labeled_episodes": sum(r["n_episodes"] for r in rhythms if r["label"] != UNKNOWN),
            "unannotated_duration_s": unknown,
            "channel_configurations": [{"names": list(k), "n_records": v}
                                       for k, v in sorted(channel_sets.items())],
        },
        "methods": {
            "rhythm_source": RHYTHM_SOURCE,
            "rhythm_code": "+", "rhythm_aux_field": "aux_note",
            "intervals": "[start_sample, end_sample); sin extrapolación antes del primer RHYTHM; último estado hasta fin del extracto.",
            "episode_definition": "Tramo contiguo de una etiqueta, fusionando RHYTHM consecutivos iguales; recortado por los límites del registro.",
            "window_bounds": "Solo aritmética de longitudes de episodios, alineación ideal a su inicio, sin filtrar calidad ni extraer ventanas. No equivale al tamaño del futuro dataset.",
            "viability": "Menos de 3 sujetos impide tres particiones con presencia de clase. Fuerte exige al menos 6 sujetos con episodios de 30 s (posibilidad individual de 2 por partición) y ningún sujeto con mayoría >50% del tiempo. Son criterios de cribado, no garantías estadísticas ni de factibilidad conjunta.",
        },
        "records": records,
        "rhythms": rhythms,
        "warnings": [
            "Los grupos siguen las relaciones publicadas (201/202); no son identidades clínicas verificadas de forma independiente.",
            "Auditoría exploratoria de todo el corpus previa al split: el futuro test no será ciego respecto a esta distribución de etiquetas.",
            "Ritmo anotado no equivale a señal limpia: se cuentan símbolos de calidad (~), comentarios y artefactos, pero no se excluyen intervalos por calidad.",
            "Episodios observados en extractos: sus límites no garantizan inicio/fin clínico ni precisión fisiológica de las transiciones.",
            "No hay clases finales, ventanas, split, features, métricas de modelos ni validación clínica en esta auditoría.",
        ] + (["Existe tiempo inicial sin etiqueta; UNANNOTATED se excluye de los candidatos de ritmo."] if unknown else [])
        + [f"Etiqueta no documentada: {r['label']}" for r in rhythms
           if r["label"] not in RHYTHM_MEANINGS and r["label"] != UNKNOWN],
    })
    return report


def render_summary(report: dict) -> str:
    """Genera las tablas del documento desde el informe, sin transcripción manual."""
    total = report["summary"]
    integrity = report["integrity"]
    lines = [
        f"Verificados **{integrity['files_verified']} archivos** de la lista oficial; "
        f"**{integrity['files_found']}** en la extracción incluyendo SHA256SUMS.txt. "
        f"Faltantes: {len(integrity['missing_files'])}; adicionales inesperados: {len(integrity['unexpected_files'])}; hashes incorrectos: {len(integrity['hash_mismatches'])}.",
        "",
        f"**{total['n_records']} registros / {total['n_groups']} grupos**, "
        f"{total['samples_per_channel_total']:,} muestras por canal en total, "
        f"{total['duration_s']:.6f} s ({total['duration_s'] / 3600:.6f} h). "
        f"{total['n_rhythm_labels']} ritmos; {total['rhythm_events']} eventos RHYTHM; "
        f"{total['n_labeled_episodes']} episodios etiquetados. "
        f"Tiempo sin etiqueta: **{total['unannotated_duration_s']:.6f} s**.",
        "",
        "| Ritmo | Duración (s) | Episodios | Media / mediana (s) | Registros / grupos | % tiempo | Máx. registro / sujeto (%) | Viabilidad preliminar |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for rhythm in report["rhythms"]:
        lines.append(
            f"| `{rhythm['label']}` | {rhythm['duration_s']:.3f} | {rhythm['n_episodes']} | "
            f"{rhythm['mean_episode_s']:.3f} / {rhythm['median_episode_s']:.3f} | "
            f"{rhythm['n_records']} / {rhythm['n_groups']} | {rhythm['time_pct']:.4f} | "
            f"{rhythm['record_concentration']['top_share_pct']:.2f} / "
            f"{rhythm['group_concentration']['top_share_pct']:.2f} | {rhythm['preliminary_viability']['status']} |")
    lines += ["", "Capacidad temporal ideal: **grupos con episodios suficientemente largos / máximo de ventanas puras sin solapamiento**. No se han generado ventanas.", "",
              "| Ritmo | 5 s | 10 s | 30 s |", "|---|---:|---:|---:|"]
    for rhythm in report["rhythms"]:
        if rhythm["label"] == UNKNOWN:
            continue
        cells = [f"{rhythm['candidate_windows_s'][str(w)]['n_groups']} / "
                 f"{rhythm['candidate_windows_s'][str(w)]['pure_nonoverlap_upper_bound']}"
                 for w in WINDOW_SECONDS]
        lines.append(f"| `{rhythm['label']}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def update_document(report: dict) -> None:
    """Sustituye únicamente el bloque generado; conserva la interpretación escrita."""
    document = DOCUMENT.read_text(encoding="utf-8")
    if document.count(BEGIN) != 1 or document.count(END) != 1:
        raise ValueError("El documento debe contener exactamente un bloque de resultados.")
    before, rest = document.split(BEGIN)
    _, after = rest.split(END)
    DOCUMENT.write_text(before + BEGIN + "\n\n" + render_summary(report) + "\n\n" + END + after,
                        encoding="utf-8")


def main() -> int:
    """Ofrece ejecución local reproducible y salida no cero ante fallos de auditoría."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPORT,
                        help="Informe JSON local; por defecto ml/reports/mitbih_original_audit.json.")
    parser.add_argument("--update-doc", action="store_true",
                        help="Regenera la tabla del documento #86 tras una auditoría correcta.")
    args = parser.parse_args()
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        raw = ROOT / manifest["raw_path"]
        output = args.output.resolve()
        if output.is_relative_to((ROOT / "ml/data").resolve()) or output.suffix != ".json":
            raise ValueError("El informe debe ser JSON y quedar fuera de ml/data para proteger los datos.")
        report = audit(raw, manifest)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True,
                                     allow_nan=False) + "\n", encoding="utf-8")
        if not report["integrity"]["ok"]:
            print(json.dumps(report["integrity"], ensure_ascii=False), file=sys.stderr)
            return 1
        if args.update_doc:
            update_document(report)
        print(render_summary(report))
        print(f"\nInforme: {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}")
        return 0
    except (OSError, ValueError) as error:
        print(f"Auditoría interrumpida: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
