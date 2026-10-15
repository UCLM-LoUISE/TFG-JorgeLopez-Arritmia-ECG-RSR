"""Históricos, recuperación y CLI de #121, sin nuevas detecciones científicas.

El archivo privado aporta contratos y resultados, nunca módulos ejecutables.
La recuperación verifica una corrección COMPLETED sin abrir ECG o anotaciones.
La identidad de este software no reemplaza la de la ejecución histórica.
"""
from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform

from attempt_ledger import AttemptLedger, load_historical_consumption
from cost_protocol import validate_cost_policy
from evaluation_guards import (
    DEVELOPMENT_RECORDS, assert_alignment, assert_ids, canonical_json,
    checked_path, digest_json, load_development_indices,
    load_evaluation_contract, sha256_file,
)
from xqrs_rr import G1_FEATURE_NAMES, default_detector_config
from qrs_metrics import (
    evaluate_qrs, evaluate_rr, matcher_contract, validate_window_evaluation,
)
from qrs_reporting import (
    MODES, SPLITS, build_campaign_report, gate_implementation_contract,
    validate_automatic_output, validate_campaign_population,
)
from qrs_references import (
    ReferenceNotEvaluable, _row_identity, prepare_reference_window,
    CandidateDevelopmentReferenceLoader,
)


ORIGINAL_DIRECTORY = "ml/reports/rhythm_v1/sprint09/issue121_xqrs_rr_campaign_v1/issue121_xqrs_default_01"


LEDGER_PATH = "ml/reports/rhythm_v1/sprint09/attempts.json"


ANNOTATIONS = "ml/data/raw/mitbih_original/1.0.0"


EXPECTED_AFFECTED = {"208": 121, "210": 169, "203": 126}


CONFIG_PATH = "ml/configs/rhythm_v1/xqrs_rr_actual_v1.json"


DESIGN_HASH = "65f1908688b151a66c98fde22235eda964a105029d8c5f21052024441270390f"


def _validate_executable_policy(proposal):
    """Identificar bytes no basta si se declaran decisiones incompatibles."""
    from qrs_metrics import validate_reference_mapping

    policy, gate, g1 = gate_implementation_contract(), proposal["gate"], proposal["g1"]
    if canonical_json(proposal["detector"]) != canonical_json(default_detector_config()):
        raise ValueError("Detector declarado distinto de los parámetros ejecutables.")
    validate_reference_mapping(proposal["beat_mapping"])
    if (gate["quality_strata"] != policy["quality_strata"]
            or [{"id": r["id"], "predicate": r["predicate"]} for r in gate["criteria"]] != policy["criteria"]
            or gate["availability"]["predicate"] != policy["availability_predicate"]):
        raise ValueError("Criterios declarados distintos del gate ejecutable.")
    for key in ("afib_groups", "minimum_afib_windows_per_required_group", "minimum_afib_groups",
                "new_proposed_minimum_available_each_original_group_class"):
        if canonical_json(gate["support"][key]) != canonical_json(policy[key]):
            raise ValueError("Soporte declarado distinto de la implementación.")
    if gate["support"]["both_222_afib_windows_required"] is not True or gate["support"]["no_subject_moves"] is not True:
        raise ValueError("Veto de soporte o sujetos alterado.")
    required = {"schema_id": "g1_rr_irregularity_v1", "version": "1.0.0", "dtype": "float64",
                "rr_formula": "(p[i+1]-p[i])/360", "rr_unit": "s", "minimum_positive_finite_rr": 3,
                "minimum_peaks": 4, "ddof": 0, "quantile_method": "linear",
                "feature_names": list(G1_FEATURE_NAMES), "robust_dispersion_choice": "IQR_only"}
    if any(canonical_json(g1.get(key)) != canonical_json(value) for key, value in required.items()):
        raise ValueError("Esquema G1 distinto del extractor ejecutable.")
    formulas = ["sum(RR)/n", "median(RR)", "sqrt(sum((RR-mean(RR))**2)/n)",
                "std_ddof0(RR)/mean(RR)", "Q_linear(0.75,RR)-Q_linear(0.25,RR)",
                "mean(abs(diff(RR)))", "sqrt(mean(diff(RR)**2))"]
    expected_features = [{"position": i, "name": name, "formula": formula,
                          "unit": "dimensionless" if name == "rr_cv" else "s"}
                         for i, (name, formula) in enumerate(zip(G1_FEATURE_NAMES, formulas))]
    if canonical_json(g1["features"]) != canonical_json(expected_features):
        raise ValueError("Fórmulas/unidades G1 diferentes de la representación propuesta.")


def strict_json(payload):
    """No convierte claves duplicadas o NaN en un contrato aparentemente válido."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Clave JSON duplicada: {key}")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError(f"JSON no finito: {value}")

    return json.loads(payload, object_pairs_hook=unique, parse_constant=nonfinite)


def unseal(value):
    if (type(value) is not dict or value.get("sha256") !=
            digest_json({k: v for k, v in value.items() if k != "sha256"})):
        raise ValueError("Artefacto original sin hash canónico válido.")
    return value


def read_ref(root, relative, expected_sha):
    if (not isinstance(relative, str) or not relative.endswith(".json")
            or relative.startswith(("ml/data/raw/", "ml/models/"))):
        raise PermissionError("La conversión histórica solo admite JSON identificados, nunca RAW/modelos.")
    path = checked_path(root, relative)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise PermissionError("Entrada inexistente o con alias por hardlink.")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_sha:
        raise ValueError(f"SHA de entrada incompatible: {relative}")
    return strict_json(payload.decode("utf-8"))


def partition_ids(rows):
    ids, affected, reused = [], [], []
    for row in rows:
        identifier = row["window_id"]
        ids.append(identifier)
        if row["qrs"] is None:
            if row["rr"] is not None or row["reference_reason"] != "decoder_reference_format":
                raise ValueError("NA histórico distinto del defecto de decoder identificado.")
            affected.append(identifier)
        else:
            if row["rr"] is None or row["reference_reason"] is not None:
                raise ValueError("Referencia histórica incoherente.")
            reused.append(identifier)
    if len(ids) != len(set(ids)):
        raise ValueError("IDs históricos duplicados.")
    return ids, affected, reused


def load_bundle(root, manifest, proposal, populations, inventory):
    """Verifica JSON existentes sin recalcular informe, matching o gate."""
    loaded = {p: read_ref(root, p, sha) for p, sha in manifest["original_file_refs"].items()}
    identity = unseal(loaded[ORIGINAL_DIRECTORY + "/identity.json"])
    result = unseal(loaded[ORIGINAL_DIRECTORY + "/result.json"])
    wrapper = unseal(loaded[ORIGINAL_DIRECTORY + "/report.json"])
    masks = unseal(loaded[ORIGINAL_DIRECTORY + "/automatic_masks.json"])
    costs = unseal(loaded[ORIGINAL_DIRECTORY + "/costs.json"])
    checkpoint = loaded[ORIGINAL_DIRECTORY + "/automatic/identity.json"]
    report = wrapper["report"]
    if (result["sha256"] != manifest["original_result_hash"]
            or report["report_sha256"] != manifest["original_report_hash"]
            or digest_json({k: v for k, v in report.items() if k != "report_sha256"}) != report["report_sha256"]
            or result["report"] != report or identity["attempt_id"] != manifest["original_attempt_id"]
            or identity["approved_design_sha256"] != manifest["design_hash"]
            or identity["implementation_hash"] != manifest["original_implementation_hash"]
            or result["g1_enabled"] is not False):
        raise ValueError("Identidad del resultado original incompatible.")
    for value in (wrapper, masks, costs, result):
        if value["identity_sha256"] != identity["sha256"]:
            raise ValueError("Artefacto original de otro intento.")
    if result["costs"] != costs["record"] or report["masks"] != masks["masks"]:
        raise ValueError("Máscaras/costes originales desalineados.")
    ids, affected, reused = partition_ids(report["windows"])
    flat = [row for split in ("train", "validation") for row in populations[split]]
    if ids != [r["window_id"] for r in flat] or identity["population_ids_sha256"] != digest_json(ids):
        raise ValueError("Orden/identidad de población original incompatible.")
    if (checkpoint["identity_hash"] != identity["sha256"] or checkpoint["window_ids_sha256"] != digest_json(ids)
            or checkpoint["window_count"] != len(ids)):
        raise ValueError("Checkpoint automático incompatible.")
    for name, selected in (("affected", affected), ("reused", reused)):
        if manifest["partition"][name] != {"count": len(selected), "ids_sha256": digest_json(selected)}:
            raise ValueError("Partición derivada alterada.")
    affected_set, reused_set = set(affected), set(reused)
    actual = Counter(row["record_id"] for row in report["windows"] if row["window_id"] in affected_set)
    if dict(actual) != manifest["partition"]["affected_by_record"]:
        raise ValueError("Reparto afectado distinto del prefijado.")
    if manifest["mode"] == "authorized_development_campaign":
        if len(ids) != 5319 or len(reused) != 4903 or dict(actual) != EXPECTED_AFFECTED:
            raise ValueError("No se conserva 5319 / 4903 / 121+169+126.")
        for row in report["windows"]:
            if row["window_id"] in affected_set:
                expected = {"208": ("train", 0), "210": ("train", 1), "203": ("validation", 1)}[row["record_id"]]
                if (row["split"], row["target_class"]) != expected:
                    raise ValueError("Clase/partición afectada incompatible.")
    ledger = loaded[LEDGER_PATH]
    events = ledger["events"]
    if (len(events) != 3 or [e["state"] for e in events] != ["RESERVED", "STARTED", "COMPLETED"]
            or any(e["attempt_id"] != manifest["original_attempt_id"] for e in events)
            or events[-1]["result"]["result_sha256"] != result["sha256"]):
        raise ValueError("La campaña original no tiene cierre válido en el ledger.")
    automatic, evaluations = {"train": [], "validation": []}, {}
    for row, historical, entry in zip(flat, report["windows"], inventory):
        identifier = row["window_id"]
        for key in ("split", "group_id", "target_class", "record_id", "start_sample", "end_sample"):
            if row[key] != historical[key]:
                raise ValueError("Metadata de población/report incompatible.")
        token = digest_json(identifier)
        auto = unseal(read_ref(root, f"{ORIGINAL_DIRECTORY}/automatic/{token}.json", entry["automatic_file_sha256"]))
        ev = unseal(read_ref(root, f"{ORIGINAL_DIRECTORY}/evaluation/{token}.json", entry["evaluation_file_sha256"]))
        if (auto["identity_hash"] != identity["sha256"] or ev["identity_sha256"] != identity["sha256"]
                or auto["window_id"] != identifier or ev["window_id"] != identifier):
            raise ValueError("Ventana/checkpoint de otro intento.")
        output = validate_automatic_output(auto["automatic_output"], expected_window_id=identifier)
        evaluation = ev["evaluation"]
        if evaluation != {"qrs": historical["qrs"], "rr": historical["rr"], "reason": historical["reference_reason"]}:
            raise ValueError("Evaluación individual distinta del informe original.")
        if identifier in reused_set:
            if ev["reference_issue"] is not None:
                raise ValueError("Referencia evaluada con issue contradictorio.")
            expected = {k: row[k] for k in ("window_id", "record_id", "start_sample", "end_sample")}
            expected.update(configuration_sha256=proposal["scientific_plan_sha256"], detected_peaks_sha256=digest_json(output["peaks"]))
            validate_window_evaluation(evaluation["qrs"], evaluation["rr"], expected_identity=expected)
        elif (ev["reference_issue"] is None or ev["reference_issue"]["reason"] != "decoder_reference_format"
              or ev["reference_issue"]["detail"] != "Framing WFDB: campo extra repetido o ambiguo."):
            raise ValueError("NA fuera del defecto histórico identificado.")
        automatic[row["split"]].append(output)
        evaluations[identifier] = {"evaluation": deepcopy(evaluation), "reference_issue": deepcopy(ev["reference_issue"])}
    for split in ("train", "validation"):
        if digest_json(automatic[split]) != report["automatic_outputs_sha256"][split]:
            raise ValueError("Las salidas automáticas no corresponden al informe.")
    return {"populations": populations, "automatic_outputs_by_split": automatic,
            "original_evaluations_by_id": evaluations, "affected_ids": affected,
            "original_report": report, "original_costs": deepcopy(result["costs"]),
            "original_masks": deepcopy(masks["masks"]), "identity": identity}


def active_config(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    value = strict_json(checked_path(root, CONFIG_PATH).read_text(encoding="utf-8"))
    if (value.get("schema_version") != "qrs_rr_delivery/1.0.0"
            or value.get("mode") != "authorized_development_campaign"
            or value.get("design_hash") != DESIGN_HASH
            or value.get("g1_enabled") is not False
            or value.get("real_measurement_authorized") is not False):
        raise ValueError("Configuración compacta o diseño aprobado incompatibles.")
    return value


def implementation_identity(root=None, config=None):
    """Identidad propia: configuración actual y bytes de producción/#120.

    No se presenta como identidad de la campaña original ni como firma digital.
    La identidad esperada se comunica fuera de los resultados antes de ejecutar.
    """
    root = Path(root) if root is not None else Path(__file__).resolve().parents[3]
    config = active_config(root) if config is None else config
    files = {name: sha256_file(checked_path(root, name))
             for name in config["implementation_files"]}
    for name, expected in config["infrastructure120_refs"].items():
        actual = sha256_file(checked_path(root, name))
        if actual != expected:
            raise ValueError("Infraestructura #120 modificada.")
        files[name] = actual
    identity = {"schema_version": "qrs_rr_delivery_identity/1.0.0",
                "config_sha256": digest_json(config), "files": files}
    return dict(identity, implementation_sha256=digest_json(identity))


def _verify_environment(proposal):
    libraries = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "wfdb")}
    current = {"python_version": platform.python_version(), "platform": platform.platform(),
               "libraries": libraries, "dependencies_sha256": digest_json(libraries)}
    if current != proposal["environment"]:
        raise ValueError("Entorno distinto del diseño aprobado. No se instala ni actualiza.")
    # Leer fuentes instaladas no requiere importar wfdb.processing ni llamar detectores.
    package = importlib.util.find_spec("wfdb")
    if package is None or not package.submodule_search_locations:
        raise ValueError("WFDB no disponible.")
    base = Path(next(iter(package.submodule_search_locations))).resolve()
    for name, expected in proposal["wfdb_source_refs"].items():
        relative = name.removeprefix("wfdb.").replace(".", "/") + ".py"
        if sha256_file(checked_path(base, relative)) != expected:
            raise ValueError("Fuente WFDB instalada distinta de la histórica.")


def load_history(root, config):
    """Conversión SOLO lectura, conserva objetos originales y orden de IDs.

    No llama a build_campaign_report, matching, decoder o evaluadores. Las
    comprobaciones de coherencia técnica no reemplazan ninguna evaluación.
    Los fixtures suministran poblaciones fabricadas y hashes propios.
    """
    root = Path(root).absolute()
    if root != root.resolve():
        raise PermissionError("Raíz histórica con symlink no permitida.")
    expected_top = {f"{ORIGINAL_DIRECTORY}/{name}" for name in
        ("identity.json", "result.json", "report.json", "automatic_masks.json",
         "costs.json", "automatic/identity.json")} | {LEDGER_PATH}
    if (config["original_directory"] != ORIGINAL_DIRECTORY
            or set(config["original_file_refs"]) != expected_top):
        raise PermissionError("Archivos históricos fuera del conjunto explícito.")
    for relative, expected in config.get("history_source_refs", {}).items():
        if (not isinstance(relative, str) or Path(relative).suffix not in (".py", ".json", ".md")
                or relative.startswith(("ml/data/raw/", "ml/models/"))):
            raise PermissionError("Referencia histórica fuera del código/metadata autorizado.")
        if sha256_file(checked_path(root, relative)) != expected:
            raise ValueError("Fuente histórica modificada: " + relative)
    ref = config["approved_design_ref"]
    proposal = read_ref(root, ref["path"], ref["sha256"])
    if (proposal.get("config_hash") != config["design_hash"]
            or digest_json({k:v for k,v in proposal.items() if k != "config_hash"}) != config["design_hash"]):
        raise ValueError("Diseño histórico sin su identidad aprobada.")
    ref = config["campaign_implementation_ref"]
    old_implementation = read_ref(root, ref["path"], ref["sha256"])
    if (old_implementation.get("implementation_hash") != config["original_implementation_hash"]
            or digest_json({k:v for k,v in old_implementation.items() if k != "implementation_hash"}) != config["original_implementation_hash"]):
        raise ValueError("Implementación original incompatible.")
    fixtures = config["mode"] == "software_fixtures_only"
    if fixtures:
        # No hay opción CLI para convertir una campaña real en fixture.
        if root == Path(__file__).resolve().parents[3]:
            raise PermissionError("Fixtures requieren una raíz temporal independiente.")
        populations = deepcopy(config["fixture_populations"])
    else:
        if config["mode"] != "authorized_development_campaign" or config["design_hash"] != DESIGN_HASH:
            raise ValueError("Solo se acepta la campaña histórica aprobada.")
        _validate_executable_policy(proposal)
        if canonical_json(proposal["matching"]) != canonical_json(matcher_contract()):
            raise ValueError("Comparador distinto de la adenda aprobada.")
        _verify_environment(proposal)
        common = load_evaluation_contract(root)
        if common["config_hash"] != proposal["contract120_hash"]:
            raise ValueError("Contrato #120 distinto del diseño histórico.")
        populations, _ = load_development_indices(root, common)
        validate_cost_policy(common["cost_policy"])
        allowed = {f"{ANNOTATIONS}/{rid}.atr": proposal["artifact_allowlist"][f"{ANNOTATIONS}/{rid}.atr"]
                   for rid in ("208", "210", "203")}
        if config["allowed_annotations"] != allowed:
            raise ValueError("Allowlist de corrección distinta de las tres referencias aprobadas.")
    populations, ids = validate_campaign_population(proposal, populations)
    if config["population"] != {"count":len(ids),"ids_sha256":digest_json(ids)}:
        raise ValueError("Población o su orden no corresponden a la configuración.")
    ref = config["window_input_inventory"]
    inventory = read_ref(root, ref["path"], ref["sha256"])
    if (type(inventory) is not list or [r["window_id"] for r in inventory] != ids
            or any(set(r) != {"window_id","automatic_file_sha256","evaluation_file_sha256"} for r in inventory)):
        raise ValueError("Inventario de ventanas incompleto o en orden distinto.")
    # El conversor conserva la validación comprobada del formato original.
    bundle = load_bundle(root, config, proposal, populations, inventory)
    fingerprints = dict(config["original_file_refs"])
    for entry in inventory:
        token = digest_json(entry["window_id"])
        for folder,key in (("automatic","automatic_file_sha256"),("evaluation","evaluation_file_sha256")):
            fingerprints[f"{ORIGINAL_DIRECTORY}/{folder}/{token}.json"] = entry[key]
    bundle.update(proposal=proposal, fingerprints=fingerprints,
                  history_root=root, historical_integrity="PASS")
    if not fixtures:
        history = load_historical_consumption(root, common["historical_ledger_sources"])
        ledger = AttemptLedger(checked_path(root, LEDGER_PATH), history)
        budget = ledger.budget()  # read-only, no lock/reserve/transition
        if (budget["categories"]["qrs_configuration"]["used"] != 1
                or budget["prefreeze_scientific"]["used"] != 3):
            raise ValueError("El presupuesto histórico no es QRS1/2 y ajustes3/36.")
        validate_historical_cost_record(bundle["original_costs"], common["cost_policy"], proposal)
        bundle["budget"] = budget
    return bundle


def validate_historical_cost_record(record, policy, proposal):
    """Adaptación de lectura del coste QRS histórico, sin mediciones nuevas.

    La política se valida con #120 y el registro se vincula a los bytes del
    resultado congelado antes de llegar aquí. No es el schema de un clasificador
    ni se reconstruyen medianas, cuantiles o calentamientos.
    """
    if (record.get("schema_version") != "rhythm_qrs_rr_cost/1.0.0"
            or record.get("policy_ref") != policy["policy_sha256"]
            or record.get("window_ids") != policy["selected_window_ids"]
            or record.get("status") != "MEASURED" or record.get("session_status") != "FINISHED"
            or record.get("batch_size") != 1 or record.get("warmups_completed") != 10
            or len(record.get("warmup_observations", [])) != 10
            or [r["window_id"] for r in record.get("observations", [])] != policy["selected_window_ids"]
            or record.get("environment") != proposal["environment"]
            or record.get("resources_limits") != proposal["resources"]):
        raise ValueError("Registro histórico del extractor incompatible con su política #120.")
    return record


class QRSDevelopmentReader:
    """Solo referencias explícitas de desarrollo, con identidad previa a E/S.

    La CLI futura entrega exclusivamente 208/210/203 después de su autorización.
    No permite señales, modelos ni test. General para fixtures de otros registros
    de desarrollo, sin ampliar la allowlist de la corrección real.
    """
    def __init__(self, root, artifacts):
        self.root = Path(root).absolute()
        self.artifacts = deepcopy(artifacts)
        for relative,spec in self.artifacts.items():
            self._descriptor(relative,spec)

    @staticmethod
    def _descriptor(relative, spec):
        if type(spec) is not dict:
            raise PermissionError("Descriptor explícito de anotación requerido.")
        rid,split = spec.get("record_id"),spec.get("split")
        if (split not in DEVELOPMENT_RECORDS or rid not in DEVELOPMENT_RECORDS[split]
                or spec.get("kind") != "beat_reference" or relative != f"{ANNOTATIONS}/{rid}.atr"):
            raise PermissionError("Referencia fuera de desarrollo o de la ruta explícita.")
        sha = spec.get("sha256")
        if (type(sha) is not str or len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha)
                or type(spec.get("samples")) is not int or spec["samples"] < 3600):
            raise ValueError("Identidad o longitud de referencia inválidas.")

    def read_bytes(self, relative, *, split, kind):
        if relative not in self.artifacts:
            raise PermissionError("Ruta no autorizada antes de E/S.")
        spec = self.artifacts[relative]
        self._descriptor(relative,spec)
        if split != spec["split"] or kind != spec["kind"]:
            raise PermissionError("Partición/tipo no autorizados antes de E/S.")
        path = checked_path(self.root,relative)
        if not path.is_file() or path.stat().st_nlink!=1:
            raise PermissionError("Referencia ausente o alias por hardlink.")
        if path.stat().st_size > 16*1024*1024:
            raise ValueError("Referencia demasiado grande.")
        payload=path.read_bytes()
        if len(payload)>16*1024*1024 or hashlib.sha256(payload).hexdigest()!=spec["sha256"]:
            raise ValueError("SHA de referencia incompatible antes de decodificar.")
        return payload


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


def _completed_files(directory, expected):
    """Un resultado íntegro sin cierre, o con estados contradictorios, no vale."""
    directory = Path(directory).absolute()
    if directory != directory.resolve():
        raise PermissionError("La recuperación no admite una raíz con alias.")
    required = {"operation.json", "result.json", "COMPLETED.json"}
    if set(expected["files"]) != required:
        raise ValueError("Se requieren las tres identidades de la corrección completada.")
    if not directory.is_dir():
        raise FileNotFoundError("Falta la evidencia privada de la corrección completada.")
    if {path.name for path in directory.iterdir()} != required:
        raise ValueError("Corrección incompleta o con archivos/estados adicionales.")
    return {name: read_ref(directory, name, expected["files"][name])
            for name in sorted(required)}


def _completed_identity(values, expected, config):
    operation, result, completed = (values[name] for name in
                                   ("operation.json", "result.json", "COMPLETED.json"))
    unseal(result)
    if (result.get("schema_version") != "qrs_rr_compact_correction/1.0.0"
            or operation.get("state") != "STARTED"
            or result.get("state") != "COMPLETED"
            or completed.get("state") != "COMPLETED"
            or result["operation"] != operation
            or operation.get("operation_id") != expected["operation_id"]
            or completed.get("operation_id") != expected["operation_id"]
            or operation.get("implementation_sha256") != expected["implementation_sha256"]
            or completed.get("implementation_sha256") != expected["implementation_sha256"]
            or operation.get("configuration_sha256") != expected["configuration_sha256"]
            or operation.get("original_result_sha256") != config["original_result_hash"]
            or result["sha256"] != expected["result_sha256"]
            or completed.get("result_sha256") != result["sha256"]
            or completed.get("result_file_sha256") != expected["files"]["result.json"]):
        raise ValueError("Cierre, origen o identidad de la corrección incompatibles.")
    for value in (operation, result):
        if (any(type(value.get(key)) is not int or value[key] != 0 for key in
                ("new_detector_calls", "new_qrs_reservations", "classification_fits_new"))
                or value.get("g1_enabled") is not False):
            raise ValueError("La corrección no conserva sus límites de ejecución.")
    if (completed.get("g1_enabled") is not False
            or operation.get("independent_confirmatory_replication") is not False):
        raise ValueError("La corrección no es una réplica ni habilita G1.")
    derived = result["derived"]
    if (digest_json({k: v for k, v in derived.items() if k != "reevaluation_sha256"})
            != derived.get("reevaluation_sha256") or derived.get("g1_enabled") is not False):
        raise ValueError("Identidad derivada inválida.")
    return result


def _completed_entries(bundle, derived):
    """Contrasta cada entrada y su procedencia sin llamar matcher ni decoder."""
    rows = [row for split in SPLITS for row in bundle["populations"][split]]
    ids = [row["window_id"] for row in rows]
    entries = derived["evaluations_by_id"]
    if (set(entries) != set(ids)
            or [row["window_id"] for row in derived["provenance"]] != ids):
        raise ValueError("Población corregida incompleta o procedencia desordenada.")
    affected = set(bundle["affected_ids"])
    for row, provenance in zip(rows, derived["provenance"]):
        identifier = row["window_id"]
        original = bundle["original_evaluations_by_id"][identifier]
        entry = _evaluation_entry(entries[identifier], row)
        reused = identifier not in affected
        if reused and entry != original:
            raise ValueError("Evaluación reutilizada alterada.")
        state = "EVALUATED" if entry["evaluation"]["qrs"] is not None else "NOT_EVALUABLE"
        expected = {"window_id": identifier,
                    "source": "reused_original_evaluation" if reused else "reference_reevaluated_candidate",
                    "original_entry_sha256": digest_json(original),
                    "derived_entry_sha256": digest_json(entry), "reference_state": state}
        if provenance != expected:
            raise ValueError("Procedencia por ventana incompatible con los resultados.")
    counts = {"population": len(ids), "reused": len(ids) - len(affected),
              "reevaluated": len(affected),
              "reference_evaluated": sum(entries[i]["evaluation"]["qrs"] is not None for i in ids),
              "reference_not_evaluable": sum(entries[i]["evaluation"]["qrs"] is None for i in ids)}
    if derived["counts"] != counts:
        raise ValueError("Conteos de recuperación incompatibles.")
    return {identifier: entries[identifier]["evaluation"] for identifier in ids}


def verify_completed_correction(bundle, config, directory):
    """Ruta A: verificación aritmética en lectura, nunca réplica de campaña.

    Comprueba los bytes y cierres persistidos. Reconstruye el resumen desde
    evaluaciones guardadas para contrastar sus criterios sin generar picos,
    leer anotaciones, medir tiempos del detector o escribir resultados.
    """
    expected = config.get("completed_correction")
    if not isinstance(expected, dict):
        raise ValueError("Falta el contrato de la corrección completada que se quiere recuperar.")
    values = _completed_files(directory, expected)
    result = _completed_identity(values, expected, config)
    derived = result["derived"]
    if (result["historical_costs"] != bundle["original_costs"]
            or result["historical_masks"] != bundle["original_masks"]
            or derived["original_evaluations_sha256"] != digest_json(bundle["original_evaluations_by_id"])
            or derived["automatic_outputs_sha256"] != digest_json(bundle["automatic_outputs_by_split"])):
        raise ValueError("Costes, máscaras o identidades históricas alterados.")
    entries = _completed_entries(bundle, derived)
    report = build_campaign_report(bundle["proposal"], bundle["populations"],
                                   bundle["automatic_outputs_by_split"], entries,
                                   mode=config["mode"])
    if (report != derived["report"]
            or report["report_sha256"] != expected["report_sha256"]
            or report["gate"]["state"] != result["scientific_state"]
            or report["masks"] != bundle["original_masks"]
            or report["automatic_outputs_sha256"] != bundle["original_report"]["automatic_outputs_sha256"]):
        raise ValueError("El resumen guardado no coincide con las evaluaciones persistidas.")
    _unchanged_inputs(bundle)
    # Detectar también cambios de evidencia concurrentes a esta lectura.
    for name, sha in expected["files"].items():
        if sha256_file(checked_path(directory, name)) != sha:
            raise ValueError("La corrección cambió durante su verificación.")
    return {"execution_state": "COMPLETED", "evidence_integrity": "PASS",
            "scientific_gate": result["scientific_state"], "g1_enabled": False,
            "verification_scope": "persisted_results_arithmetic_readonly",
            "counts": derived["counts"], "result_sha256": result["sha256"],
            "report_sha256": report["report_sha256"],
            "historical_implementation_sha256": expected["implementation_sha256"],
            "new_detector_calls": 0, "new_qrs_reservations": 0,
            "classification_fits_new": 0, "new_detector_benchmarks": 0,
            "budget": bundle.get("budget")}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--identity",action="store_true",help="Identidad nueva del código/configuración, sin datos.")
    actions.add_argument("--validate-history",action="store_true",help="Solo hashes y metadata históricos, sin gate.")
    actions.add_argument("--verify-completed", action="store_true",
                         help="Recupera y verifica la corrección COMPLETED en lectura.")
    actions.add_argument("--correct-references",action="store_true",help="Corrección real futura. Requiere autorización nueva.")
    parser.add_argument("--historical-root",type=Path)
    parser.add_argument("--references-root",type=Path)
    parser.add_argument("--destination",type=Path)
    parser.add_argument("--completed-root", type=Path)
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
        if config.get("completed_correction"):
            raise PermissionError("Existe una corrección identificada. Use --verify-completed, sin repetirla.")
    if args.verify_completed and args.completed_root is None:
        parser.error("Se requiere --completed-root explícito.")
    bundle=load_history(args.historical_root,config)
    if args.verify_completed:
        result = verify_completed_correction(bundle, config, args.completed_root)
        result["verification_implementation_sha256"] = current
        print(canonical_json(result))
        return 0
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


if __name__ == "__main__":
    raise SystemExit(main())
