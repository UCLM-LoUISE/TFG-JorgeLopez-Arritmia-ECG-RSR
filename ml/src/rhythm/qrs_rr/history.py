"""Lectura compatible de la campaña histórica, sin gate ni nuevas detecciones.

Usa hashes externos de la configuración actual y utilidades de #120. Las
referencias reales solo se abren mediante el lector explícito y una acción
posterior autorizada. No importa ni ejecuta módulos históricos archivados.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform

from attempt_ledger import AttemptLedger, load_historical_consumption
from cost_protocol import validate_cost_policy
from evaluation_guards import (
    DEVELOPMENT_RECORDS, assert_ids, canonical_json, checked_path, digest_json,
    load_development_indices, load_evaluation_contract, sha256_file,
)
from .detector import G1_FEATURE_NAMES, default_detector_config
from .matching import matcher_contract
from .reporting import (
    gate_implementation_contract, validate_automatic_output,
    validate_campaign_population,
)
from .validation import validate_window_evaluation

ORIGINAL_DIRECTORY = "ml/reports/rhythm_v1/sprint09/issue121_xqrs_rr_campaign_v1/issue121_xqrs_default_01"
LEDGER_PATH = "ml/reports/rhythm_v1/sprint09/attempts.json"
ANNOTATIONS = "ml/data/raw/mitbih_original/1.0.0"
EXPECTED_AFFECTED = {"208": 121, "210": 169, "203": 126}
CONFIG_PATH = "ml/configs/rhythm_v1/xqrs_rr_actual_v1.json"
DESIGN_HASH = "65f1908688b151a66c98fde22235eda964a105029d8c5f21052024441270390f"

def _validate_executable_policy(proposal):
    """Identificar bytes no basta si se declaran decisiones incompatibles."""
    from .evaluation import validate_reference_mapping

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
    root = Path(root) if root is not None else Path(__file__).resolve().parents[4]
    value = strict_json(checked_path(root, CONFIG_PATH).read_text(encoding="utf-8"))
    if (value.get("schema_version") != "qrs_rr_compact/1.0.0"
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
    root = Path(root) if root is not None else Path(__file__).resolve().parents[4]
    config = active_config(root) if config is None else config
    files = {name: sha256_file(checked_path(root, name))
             for name in config["implementation_files"]}
    for name, expected in config["infrastructure120_refs"].items():
        actual = sha256_file(checked_path(root, name))
        if actual != expected:
            raise ValueError("Infraestructura #120 modificada.")
        files[name] = actual
    identity = {"schema_version": "qrs_rr_compact_identity/1.0.0",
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
        if root == Path(__file__).resolve().parents[4]:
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
