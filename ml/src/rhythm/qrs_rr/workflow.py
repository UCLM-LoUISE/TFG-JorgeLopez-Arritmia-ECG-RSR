"""Recorrido compacto: fixtures y corrección futura de referencias persistidas.

Importar, --identity y --validate-history no detectan ni evalúan referencias.
La corrección real requiere una autorización nueva ligada al código final.
No hay nuevas reservas, mediciones de costes, resume o habilitación de G1.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime, timezone
import os
from pathlib import Path

from evaluation_guards import assert_alignment, assert_ids, canonical_json, digest_json, sha256_file
from .evaluation import evaluate_qrs, evaluate_rr
from .validation import validate_window_evaluation
from .reporting import MODES, SPLITS, build_campaign_report, validate_automatic_output, validate_campaign_population
from .references import ReferenceNotEvaluable, _row_identity, prepare_reference_window, CandidateDevelopmentReferenceLoader
from .history import active_config, implementation_identity, load_history, QRSDevelopmentReader

HISTORICAL_DECODER_REASON = "decoder_reference_format"
REFERENCE_NA_REASONS = frozenset({HISTORICAL_DECODER_REASON,
                                 "unknown_reference_symbol", "duplicate_reference_beats"})

def _ordered_ids(values, name):
    if isinstance(values, (str, bytes, Mapping, set, frozenset)):
        raise ValueError(f"{name}: lista ordenada de IDs requerida.")
    return assert_ids(list(values), name)


def _evaluation_entry(value, row):
    if not isinstance(value, Mapping) or not {"evaluation", "reference_issue"} <= set(value):
        raise ValueError("Entrada original sin evaluación y referencia tipada completas.")
    if "window_id" in value and value["window_id"] != row["window_id"]:
        raise ValueError("Entrada original correspondiente a otra ventana.")
    result = value["evaluation"]
    if not isinstance(result, Mapping) or set(result) != {"qrs", "rr", "reason"}:
        raise ValueError("Evaluación original: se requiere exactamente QRS/RR/motivo.")
    if (result["qrs"] is None) != (result["rr"] is None):
        raise ValueError("Pareja QRS/RR original incompleta.")
    issue = value["reference_issue"]
    if result["qrs"] is None:
        if (type(result["reason"]) is not str or not result["reason"].strip()
                or not isinstance(issue, Mapping)
                or issue.get("reason") != result["reason"]):
            raise ValueError("NA original sin motivo y evidencia tipada coherentes.")
    elif result["reason"] is not None or issue is not None:
        raise ValueError("Evaluación original completa con un fallo de referencia contradictorio.")
    return deepcopy(dict(value))


def run_reference_reevaluation(proposal, populations, automatic_outputs_by_split,
                               original_evaluations_by_id, *, affected_ids,
                               reference_loader, mode="software_fixtures_only"):
    """Reutiliza lo evaluado y produce solo evaluaciones para los NA del decoder.

    ``original_evaluations_by_id`` conserva el orden completo train/validation.
    Cada valor contiene ``evaluation={qrs,rr,reason}`` y ``reference_issue``.
    Los campos históricos adicionales se preservan en las entradas reutilizadas.
    ``affected_ids`` debe ser exactamente el subconjunto ordenado de NA con
    ``decoder_reference_format``. No se selecciona mediante métricas favorables.

    ``reference_loader(row)`` entrega muestras/símbolos originales autorizados,
    decodificados por el adaptador candidato explícito. Solo sus NA tipados y
    los del filtro congelado pueden convertirse en NA nuevos. E/S, autorización,
    identidad, matcher y evaluadores propagan sus errores como fallos técnicos.
    Los modos rotulan evidencia. La autorización real pertenece al runner.
    """
    if mode not in MODES:
        raise ValueError("Modo de reevaluación desconocido.")
    if not callable(reference_loader):
        raise TypeError("reference_loader debe ser invocable.")
    snapshots = {
        "proposal": digest_json(proposal), "populations": digest_json(populations),
        "automatic_outputs": digest_json(automatic_outputs_by_split),
        "original_evaluations": digest_json(original_evaluations_by_id),
    }
    proposal_input = proposal
    proposal = deepcopy(proposal)
    population_input = populations
    output_input = automatic_outputs_by_split
    original_input = original_evaluations_by_id
    populations, identifiers = validate_campaign_population(proposal, populations)
    if (not isinstance(automatic_outputs_by_split, Mapping)
            or set(automatic_outputs_by_split) != set(SPLITS)):
        raise ValueError("Salidas automáticas: solo train y validation completos.")
    if not isinstance(original_evaluations_by_id, Mapping):
        raise ValueError("Las evaluaciones originales requieren un mapping ordenado.")
    assert_alignment(identifiers, original_evaluation_ids=list(original_evaluations_by_id))
    affected = _ordered_ids(affected_ids, "affected_ids")
    outputs, originals, historical_affected = {}, {}, []
    # Toda incoherencia se rechaza antes de invocar el loader de referencias.
    for split in SPLITS:
        source = automatic_outputs_by_split[split]
        if isinstance(source, (str, bytes, Mapping, set, frozenset)):
            raise ValueError("Salidas automáticas: secuencia ordenada requerida.")
        values = list(source)
        expected_ids = [row["window_id"] for row in populations[split]]
        assert_alignment(expected_ids, automatic_ids=[value["window_id"] for value in values])
        for row, value in zip(populations[split], values):
            _row_identity(row)
            identifier = row["window_id"]
            output = validate_automatic_output(value, expected_window_id=identifier)
            outputs[identifier] = output
            entry = _evaluation_entry(original_evaluations_by_id[identifier], row)
            original = entry["evaluation"]
            if original["qrs"] is None:
                if original["reason"] != HISTORICAL_DECODER_REASON or output["status"] != "ok":
                    raise ValueError("Solo el NA histórico del decoder puede ser afectado.")
                historical_affected.append(identifier)
            else:
                if output["status"] != "ok":
                    raise ValueError("Evaluación completa incompatible con fallo automático.")
                expected = {key: row[key] for key in (
                    "window_id", "record_id", "start_sample", "end_sample")}
                expected.update(configuration_sha256=proposal["scientific_plan_sha256"],
                                detected_peaks_sha256=digest_json(output["peaks"]))
                validate_window_evaluation(original["qrs"], original["rr"],
                                           expected_identity=expected)
            originals[identifier] = entry
    if affected != historical_affected:
        raise ValueError("IDs afectados distintos del subconjunto NA original o en otro orden.")
    affected_set = set(affected)
    entries, provenance = {}, []
    rows = [row for split in SPLITS for row in populations[split]]
    for row in rows:
        identifier = row["window_id"]
        original = originals[identifier]
        if identifier not in affected_set:
            entry = deepcopy(original)
            source = "reused_original_evaluation"
        else:
            issue = None
            try:
                raw = reference_loader(deepcopy(row))
                reference = prepare_reference_window(raw, row)
            except ReferenceNotEvaluable as error:
                if error.reason not in REFERENCE_NA_REASONS:
                    raise ValueError("Motivo NA de referencia fuera de los casos previstos.") from error
                evaluated = {"qrs": None, "rr": None, "reason": error.reason}
                issue = {"reason": error.reason, "detail": error.detail,
                         "unknown_annotations": deepcopy(error.unknown_annotations)}
            else:
                identity = {key: row[key] for key in (
                    "window_id", "record_id", "start_sample", "end_sample")}
                identity["configuration_sha256"] = proposal["scientific_plan_sha256"]
                qrs = evaluate_qrs(reference["peaks"], outputs[identifier]["peaks"],
                                   window_identity=identity)
                rr = evaluate_rr(reference["peaks"], outputs[identifier]["peaks"],
                                 qrs["matches"], window_identity=identity)
                evaluated = {"qrs": qrs, "rr": rr, "reason": None}
            # No se atribuye la identidad de la campaña histórica al resultado
            # derivado. La identidad del origen vive en su procedencia explícita.
            entry = {"evaluation": evaluated, "reference_issue": issue}
            source = "reference_reevaluated_candidate"
        entries[identifier] = entry
        provenance.append({"window_id": identifier, "source": source,
                           "original_entry_sha256": digest_json(original),
                           "derived_entry_sha256": digest_json(entry),
                           "reference_state": "EVALUATED" if entry["evaluation"]["qrs"] is not None
                           else "NOT_EVALUABLE"})
    split_outputs = {split: [outputs[row["window_id"]] for row in populations[split]]
                     for split in SPLITS}
    report = build_campaign_report(
        proposal, populations, split_outputs,
        {identifier: entry["evaluation"] for identifier, entry in entries.items()}, mode=mode)
    # La validación pura del informe puede recalcular coherencia en memoria.
    # Las evaluaciones reutilizadas se entregan literalmente, sin reemplazarlas.
    for identifier in identifiers:
        if identifier not in affected_set and entries[identifier] != originals[identifier]:
            raise ValueError("Una evaluación reutilizada ha cambiado.")
    current = {
        "proposal": digest_json(proposal_input), "populations": digest_json(population_input),
        "automatic_outputs": digest_json(output_input),
        "original_evaluations": digest_json(original_input),
    }
    if current != snapshots:
        raise ValueError("Las entradas originales cambiaron durante la reevaluación.")
    result = {
        "schema_version": "rhythm_reference_reevaluation/1.0.0", "mode": mode,
        "report": report, "evaluations_by_id": entries, "provenance": provenance,
        "original_evaluations_sha256": snapshots["original_evaluations"],
        "automatic_outputs_sha256": snapshots["automatic_outputs"],
        "counts": {"population": len(identifiers), "reused": len(identifiers) - len(affected),
                   "reevaluated": len(affected),
                   "reference_evaluated": sum(entry["evaluation"]["qrs"] is not None
                                              for entry in entries.values()),
                   "reference_not_evaluable": sum(entry["evaluation"]["qrs"] is None
                                                  for entry in entries.values())},
        "g1_enabled": False,
    }
    result["reevaluation_sha256"] = digest_json(result)
    return result



def _write_new_json(path, value):
    # Serialización #120 y publicación exclusiva. Un corte durante la escritura
    # solo deja .pending, nunca un marcador COMPLETED parcialmente escrito.
    temporary = path.with_name("." + path.name + ".pending")
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical_json(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)  # publicación atómica, falla si el destino existe
    temporary.unlink()


def _unchanged_inputs(bundle):
    for relative, expected in bundle["fingerprints"].items():
        path = bundle["history_root"] / relative
        if path != path.resolve() or path.stat().st_nlink != 1 or sha256_file(path) != expected:
            raise ValueError("Entrada histórica modificada: " + relative)


def persist_correction(bundle, config, destination, reference_loader,
                       implementation_hash, authorization):
    """Una corrección derivada en destino exclusivo, nunca reanuda ni reserva.

    El argumento de autorización debe proceder de la declaración del operador,
    fuera de los resultados. Los tests usan solamente identidades ficticias.
    El recibo antiguo y el intento fallido no autorizan este código nuevo.
    """
    if (type(implementation_hash) is not str or len(implementation_hash)!=64
            or any(c not in "0123456789abcdef" for c in implementation_hash)
            or type(authorization) is not str or authorization != implementation_hash):
        raise PermissionError("Falta autorización nueva vinculada a la implementación final.")
    destination = Path(destination).absolute()
    source = Path(bundle["history_root"]).absolute()
    if (destination != destination.resolve() or destination == source
            or destination.is_relative_to(source) or source.is_relative_to(destination)):
        # Los fixtures guardan el derivado en su raíz temporal pero fuera del
        # directorio histórico concreto, igual que el formato original.
        original = source / config["original_directory"]
        if (config["mode"] != "software_fixtures_only" or destination != destination.resolve()
                or destination == source or destination.is_relative_to(original)
                or original.is_relative_to(destination)):
            raise PermissionError("Destino superpuesto al histórico o con alias.")
    if destination.exists():
        raise FileExistsError("El destino ya existe. No se sobrescribe ni reintenta.")
    _unchanged_inputs(bundle)
    before = digest_json({key: bundle[key] for key in
        ("original_costs", "original_masks", "automatic_outputs_by_split", "original_evaluations_by_id")})
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.mkdir(exist_ok=False)
    operation = {"operation_id":config["operation_id"], "state":"STARTED",
        "implementation_sha256":implementation_hash,
        "configuration_sha256":digest_json(config),
        "original_result_sha256":config["original_result_hash"],
        "authorization_source":"explicit operator authorization bound to implementation",
        "started_at_utc":datetime.now(timezone.utc).isoformat(),
        "new_detector_calls":0, "new_qrs_reservations":0, "classification_fits_new":0,
        "g1_enabled":False, "independent_confirmatory_replication":False}
    try:
        _write_new_json(destination/"operation.json",operation)
        derived = run_reference_reevaluation(bundle["proposal"], bundle["populations"],
            bundle["automatic_outputs_by_split"], bundle["original_evaluations_by_id"],
            affected_ids=bundle["affected_ids"], reference_loader=reference_loader,
            mode=config["mode"])
        if (derived["report"]["masks"] != bundle["original_masks"]
                or derived["report"]["automatic_outputs_sha256"] != bundle["original_report"]["automatic_outputs_sha256"]):
            raise ValueError("La corrección alteraría máscaras o salidas automáticas.")
        after = digest_json({key:bundle[key] for key in
            ("original_costs", "original_masks", "automatic_outputs_by_split", "original_evaluations_by_id")})
        if before != after:
            raise ValueError("La corrección mutó sus entradas históricas.")
        _unchanged_inputs(bundle)
        result = {"schema_version":"qrs_rr_compact_correction/1.0.0",
            "operation":operation, "state":"COMPLETED", "derived":derived,
            "scientific_state":derived["report"]["gate"]["state"],
            "historical_costs":deepcopy(bundle["original_costs"]),
            "historical_masks":deepcopy(bundle["original_masks"]),
            "new_detector_calls":0, "new_qrs_reservations":0,
            "classification_fits_new":0,"g1_enabled":False}
        result["sha256"]=digest_json(result)
        _write_new_json(destination/"result.json",result)
        _write_new_json(destination/"COMPLETED.json",{
            "state":"COMPLETED", "operation_id":config["operation_id"],
            "implementation_sha256":implementation_hash,"result_sha256":result["sha256"],
            "result_file_sha256":sha256_file(destination/"result.json"),"g1_enabled":False})
        return result
    except BaseException as error:
        state="INTERRUPTED" if isinstance(error,(KeyboardInterrupt,SystemExit)) else "FAILED"
        # Una interrupción posterior a la publicación del cierre no debe
        # convertir un resultado ya completo en dos estados contradictorios.
        if not (destination/"COMPLETED.json").exists():
            _write_new_json(destination/(state+".json"),{
                "state":state,"error_type":type(error).__name__,"message":str(error),
                "implementation_sha256":implementation_hash,"g1_enabled":False,
                "automatic_retry":False})
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--identity",action="store_true",help="Identidad nueva del código/configuración, sin datos.")
    actions.add_argument("--validate-history",action="store_true",help="Solo hashes y metadata históricos, sin gate.")
    actions.add_argument("--correct-references",action="store_true",help="Corrección real futura. Requiere autorización nueva.")
    parser.add_argument("--historical-root",type=Path)
    parser.add_argument("--references-root",type=Path)
    parser.add_argument("--destination",type=Path)
    parser.add_argument("--expected-implementation")
    parser.add_argument("--authorize-reference-correction")
    args=parser.parse_args(argv)
    config=active_config()
    identity=implementation_identity(config=config)
    current=identity["implementation_sha256"]
    if args.expected_implementation is not None and args.expected_implementation!=current:
        raise ValueError("Implementación distinta de la esperada antes de leer historia.")
    if args.identity:
        print(canonical_json(identity));return 0
    if args.historical_root is None:
        parser.error("Se requiere --historical-root explícito.")
    if args.correct_references:
        # Esta comprobación precede a cualquier lectura real de historia/ATR.
        if (args.expected_implementation!=current or args.authorize_reference_correction!=current
                or args.references_root is None or args.destination is None):
            raise PermissionError("Faltan identidad, autorización nueva o raíces/destino explícitos.")
        if args.destination.exists():
            raise FileExistsError("Destino existente: no se reintenta.")
    bundle=load_history(args.historical_root,config)
    if args.validate_history:
        print(canonical_json({"validation":"PASS","scope":"historical_metadata_readonly",
            "population":sum(len(rows) for rows in bundle["populations"].values()),
            "reused":config["partition"]["reused"]["count"],
            "affected":len(bundle["affected_ids"]),"historical_gate":bundle["original_report"]["gate"]["state"],
            "new_gate_calculated":False,"g1_enabled":False,"budget":bundle.get("budget"),
            "implementation_sha256":current}));return 0
    reader=QRSDevelopmentReader(args.references_root,config["allowed_annotations"])
    loader=CandidateDevelopmentReferenceLoader(reader)
    result=persist_correction(bundle,config,args.destination,loader,current,args.authorize_reference_correction)
    print(canonical_json({"state":result["state"],"scientific_gate":result["scientific_state"],
        "counts":result["derived"]["counts"],"g1_enabled":False,"result_sha256":result["sha256"]}))
    return 0
