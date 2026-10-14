"""Cinco ventanas y bytes WFDB inventados, sin lecturas clínicas.

El formato histórico se conserva para probar la conversión de lectura. Los
únicos ficheros de referencia son anotaciones fabricadas en el temporal de
cada prueba. No se simulan archivos de código ni autoridades del repositorio.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct

from evaluation_guards import digest_json
from qrs_rr.detector import extract_g1
from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
from qrs_rr.reporting import build_campaign_report, gate_implementation_contract


PEAKS = [0, 360, 720, 1080, 1440]
PLAN_HASH = "a" * 64
ATTEMPT = "invented_issue121_attempt"
ORIGINAL_DIRECTORY = (
    "ml/reports/rhythm_v1/sprint09/issue121_xqrs_rr_campaign_v1/"
    "issue121_xqrs_default_01")
LEDGER_PATH = "ml/reports/rhythm_v1/sprint09/attempts.json"


def seal(value):
    value = deepcopy(value)
    value.pop("sha256", None)
    return dict(value, sha256=digest_json(value))


def write_json(root, relative, value):
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                          allow_nan=False) + "\n").encode("utf-8")
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def automatic(identifier, peaks=None):
    values = list(PEAKS if peaks is None else peaks)
    return dict(extract_g1(values), window_id=identifier, status="ok", peaks=values,
                error=None, learning={"requested": True, "observed": "failed",
                "learned_init_params": False, "fallback_used": True,
                "defaults_used": True}, warnings=[])


def evaluated(row):
    identity = {key: row[key] for key in (
        "window_id", "record_id", "start_sample", "end_sample")}
    identity["configuration_sha256"] = PLAN_HASH
    qrs = evaluate_qrs(PEAKS, PEAKS, window_identity=identity)
    rr = evaluate_rr(PEAKS, PEAKS, qrs["matches"], window_identity=identity)
    return {"qrs": qrs, "rr": rr, "reason": None}


def annotation_bytes():
    """SUB negativo C con extensión válida que rechazaba el decoder antiguo."""
    def word(code, value=0):
        return struct.pack("<H", (code << 10) | value)
    return word(1) + word(61, 1023) + b"".join(
        word(1, 360) for _ in range(4)) + b"\0\0"


def in_memory_fixture():
    proposal = {"scientific_plan_sha256": PLAN_HASH,
                "gate": {"quality_strata": gate_implementation_contract()["quality_strata"]},
                "population": {}, "original_support_by_group_class": {},
                "artifact_allowlist": {}}
    populations, outputs, entries = {"train": [], "validation": []}, {}, {}
    for split, pairs in (("train", (("100", 0), ("208", 0), ("210", 1))),
                         ("validation", (("217", 1), ("203", 1)))):
        outputs[split] = []
        for record, label in pairs:
            identifier = f"invented/{split}/{record}/0"
            row = {"window_id": identifier, "record_id": record, "split": split,
                   "group_id": "mitdb_subject_" + record, "target_class": label,
                   "start_sample": 0, "end_sample": 3600, "fs_hz": 360,
                   "clock_id": f"mitbih_original/1.0.0/{record}/epoch_0"}
            populations[split].append(row)
            outputs[split].append(automatic(identifier))
            complete = record in ("100", "217")
            entries[identifier] = {
                "evaluation": evaluated(row) if complete else {
                    "qrs": None, "rr": None, "reason": "decoder_reference_format"},
                "reference_issue": None if complete else {
                    "reason": "decoder_reference_format",
                    "detail": "Framing WFDB: campo extra repetido o ambiguo.",
                    "unknown_annotations": []}}
        rows = populations[split]
        proposal["population"][split] = {
            "windows": len(rows), "window_ids_sha256": digest_json([r["window_id"] for r in rows]),
            "by_class": dict(Counter(str(r["target_class"]) for r in rows)),
            "groups": len({r["group_id"] for r in rows})}
        counts = Counter((r["group_id"], r["target_class"]) for r in rows)
        proposal["original_support_by_group_class"][split] = [
            {"group_id": group, "class": label, "windows": count}
            for (group, label), count in sorted(counts.items())]
    proposal["config_hash"] = digest_json(proposal)
    return proposal, populations, outputs, entries


def reference_loader(row):
    return {"record_id": row["record_id"], "sample_origin": 0,
            "samples": list(PEAKS), "symbols": ["N"] * len(PEAKS)}


def make_fixture(root):
    """Artefactos mínimos con hashes propios, sin código marcador ficticio."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    proposal, populations, outputs, entries = in_memory_fixture()
    allowed_annotations = {}
    for record, split in (("208", "train"), ("210", "train"), ("203", "validation")):
        relative = f"ml/data/raw/mitbih_original/1.0.0/{record}.atr"
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(annotation_bytes())
        allowed_annotations[relative] = {"record_id": record, "split": split,
            "kind": "beat_reference", "samples": 3600,
            "sha256": hashlib.sha256(annotation_bytes()).hexdigest()}
    proposal["artifact_allowlist"] = deepcopy(allowed_annotations)
    proposal["config_hash"] = digest_json({k: v for k, v in proposal.items() if k != "config_hash"})
    design_path = "ml/configs/rhythm_v1/fixture_approved_design.json"
    design_ref = {"path": design_path, "sha256": write_json(root, design_path, proposal)}
    campaign = {"schema_version": "invented_campaign_fixture/1", "source_refs": {}}
    campaign["implementation_hash"] = digest_json(campaign)
    campaign_path = "ml/configs/rhythm_v1/fixture_original_implementation.json"
    campaign_ref = {"path": campaign_path, "sha256": write_json(root, campaign_path, campaign)}
    flat = [row for rows in populations.values() for row in rows]
    ids = [r["window_id"] for r in flat]
    identity = seal({"attempt_id": ATTEMPT, "approved_design_sha256": proposal["config_hash"],
                     "implementation_hash": campaign["implementation_hash"],
                     "population_ids_sha256": digest_json(ids)})
    report = build_campaign_report(proposal, populations, outputs,
        {identifier: entry["evaluation"] for identifier, entry in entries.items()})
    costs = {"status": "MEASURED", "fixture": True, "observations": [],
             "warmups_completed": 10, "invented_cost_seconds": 0.125}
    result = seal({"identity_sha256": identity["sha256"], "report": report,
                   "costs": costs, "g1_enabled": False})
    top = {"identity.json": identity, "result.json": result,
        "report.json": seal({"identity_sha256": identity["sha256"], "report": report}),
        "automatic_masks.json": seal({"identity_sha256": identity["sha256"], "masks": report["masks"]}),
        "costs.json": seal({"identity_sha256": identity["sha256"], "record": costs}),
        "automatic/identity.json": {"identity_hash": identity["sha256"],
            "window_ids_sha256": digest_json(ids), "window_count": len(ids)}}
    file_refs = {f"{ORIGINAL_DIRECTORY}/{name}": write_json(
        root, f"{ORIGINAL_DIRECTORY}/{name}", value) for name, value in top.items()}
    ledger = {"events": [{"attempt_id": ATTEMPT, "state": state,
        **({"result": {"result_sha256": result["sha256"]}} if state == "COMPLETED" else {})}
        for state in ("RESERVED", "STARTED", "COMPLETED")]}
    file_refs[LEDGER_PATH] = write_json(root, LEDGER_PATH, ledger)
    inventory = []
    by_id = {output["window_id"]: output for values in outputs.values() for output in values}
    for row in flat:
        identifier, token = row["window_id"], digest_json(row["window_id"])
        auto = seal({"identity_hash": identity["sha256"], "window_id": identifier,
                     "automatic_output": by_id[identifier]})
        ev = seal({"identity_sha256": identity["sha256"], "window_id": identifier, **entries[identifier]})
        inventory.append({"window_id": identifier,
            "automatic_file_sha256": write_json(root, f"{ORIGINAL_DIRECTORY}/automatic/{token}.json", auto),
            "evaluation_file_sha256": write_json(root, f"{ORIGINAL_DIRECTORY}/evaluation/{token}.json", ev)})
    inventory_path = "ml/reports/rhythm_v1/sprint09/fixture_inventory.json"
    affected = [identifier for identifier in ids if entries[identifier]["evaluation"]["qrs"] is None]
    reused = [identifier for identifier in ids if identifier not in affected]
    config = {"mode": "software_fixtures_only", "operation_id": "invented_reference_correction_01",
        "g1_enabled": False, "new_detector_calls": 0, "new_qrs_reservations": 0,
        "classification_fits_new": 0, "original_directory": ORIGINAL_DIRECTORY,
        "destination": "ml/reports/rhythm_v1/sprint09/fixture_derived",
        "original_attempt_id": ATTEMPT, "design_hash": proposal["config_hash"],
        "original_implementation_hash": campaign["implementation_hash"],
        "original_result_hash": result["sha256"], "original_report_hash": report["report_sha256"],
        "approved_design_ref": design_ref, "campaign_implementation_ref": campaign_ref,
        "history_source_refs": {},
        "fixture_populations": deepcopy(populations), "allowed_annotations": allowed_annotations,
        "population": {"count": len(ids), "ids_sha256": digest_json(ids)},
        "partition": {"affected": {"count": len(affected), "ids_sha256": digest_json(affected)},
            "reused": {"count": len(reused), "ids_sha256": digest_json(reused)},
            "affected_by_record": {"208": 1, "210": 1, "203": 1}},
        "original_file_refs": file_refs,
        "window_input_inventory": {"path": inventory_path,
            "sha256": write_json(root, inventory_path, inventory)}}
    return config, proposal, populations, inventory
