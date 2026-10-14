"""#121: salidas automáticas, disponibilidad y reporte científico v3.

Funciones puras conservadas desde los componentes revisados. No lee archivos,
reserva intentos ni ejecuta detectores. Una máscara conserva denominadores y
motivos NA. El reporte mantiene los vetos por grupo/clase y nunca habilita G1.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
import math

import numpy as np

from evaluation_guards import assert_alignment, assert_ids, digest_json
from .detector import G1_FEATURE_NAMES, extract_g1
from .evaluation import aggregate_qrs_evaluations
from .validation import validate_window_evaluation


OUTPUT_FIELDS = frozenset({
    "window_id", "status", "peaks", "rr_seconds", "features", "feature_names",
    "available", "reason", "error", "learning", "warnings",
})


MASK_FIELDS = frozenset({"window_id", "available", "reason"})


LEARNING_FIELDS = frozenset({
    "requested", "observed", "learned_init_params", "fallback_used", "defaults_used",
})


INVALID_PEAK_REASONS = frozenset({
    "masked", "boolean", "not_numeric", "not_1d", "not_integer",
    "outside_window", "not_strictly_increasing",
})


def _identifier(value):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError("window_id debe ser texto no vacío, sin espacios exteriores.")
    return value


def _availability(row):
    if type(row["available"]) is not bool:
        raise ValueError("available debe ser booleano JSON, sin coerciones.")
    reason = row["reason"]
    if row["available"]:
        if reason is not None:
            raise ValueError("Salida disponible con motivo de fallo.")
    elif type(reason) is not str or not reason.strip():
        raise ValueError("Indisponibilidad sin motivo de texto no vacío.")


def _number_vector(value, name):
    if type(value) is not list:
        raise ValueError(f"{name} debe ser una lista de números JSON finitos.")
    for number in value:
        try:
            valid = type(number) in (int, float) and math.isfinite(number)
        except (OverflowError, TypeError, ValueError):
            valid = False
        if not valid:
            raise ValueError(f"{name} contiene un valor no finito o una coerción.")


def _metadata(output):
    learning = output["learning"]
    if type(learning) is not dict or set(learning) != LEARNING_FIELDS:
        raise ValueError("Metadatos de aprendizaje incompletos o ajenos al detector.")
    requested, learned = learning["requested"], learning["learned_init_params"]
    if type(requested) is not bool or (learned is not None and type(learned) is not bool):
        raise ValueError("Estado de aprendizaje requiere booleanos JSON o null observacional.")
    if not requested:
        observed, fallback = "disabled", False
    elif learned is True:
        observed, fallback = "succeeded", False
    elif learned is False:
        observed, fallback = "failed", True
    else:
        observed, fallback = "not_observable", None
    defaults = None if learned is None else not learned
    # ``is`` impide que 0/1 pasen como False/True en estos metadatos.
    if (type(learning["observed"]) is not str or learning["observed"] != observed
            or learning["fallback_used"] is not fallback
            or learning["defaults_used"] is not defaults):
        raise ValueError("Metadatos de aprendizaje contradictorios.")
    warnings = output["warnings"]
    if type(warnings) is not list:
        raise ValueError("warnings debe ser una lista explícita.")
    for warning in warnings:
        if (type(warning) is not dict or set(warning) != {"category", "message"}
                or type(warning["category"]) is not str or not warning["category"].strip()
                or type(warning["message"]) is not str):
            raise ValueError("Aviso del detector estructuralmente inválido.")


def validate_automatic_output(output, *, expected_window_id=None):
    """Valida toda la salida de ``detect_window`` con su ID y devuelve copia.

    Los RR y las siete G1 se recalculan con el extractor puro existente y se
    comparan por igualdad numérica exacta, sin tolerancia implícita. Se acepta
    ``status=ok`` no disponible por RR insuficientes, conservando picos/RR.
    Los errores auténticos se devuelven sin convertirlos en excepción global;
    una estructura contradictoria sí lanza ValueError antes de persistirla.

    RR/características admiten números JSON int/float finitos, nunca bool,
    cadenas o contenedores que requieran coerción. Los picos requieren int.
    Se exigen también learning/warnings para conservar los metadatos completos
    del productor. La validación no modifica el objeto recibido.
    """
    if type(output) is not dict or set(output) != OUTPUT_FIELDS:
        raise ValueError("Salida automática completa ausente o con campos no permitidos.")
    identifier = _identifier(output["window_id"])
    if expected_window_id is not None and identifier != _identifier(expected_window_id):
        raise ValueError("Salida automática de otra ventana.")
    _availability(output)
    if (type(output["feature_names"]) is not list
            or any(type(name) is not str for name in output["feature_names"])
            or output["feature_names"] != list(G1_FEATURE_NAMES)):
        raise ValueError("Se requieren las siete características G1 en su orden exacto.")
    status = output["status"]
    if type(status) is not str or status not in ("ok", "detector_error", "invalid_output"):
        raise ValueError("Estado automático desconocido.")
    if status == "ok":
        if output["error"] is not None:
            raise ValueError("status=ok no admite un error del detector.")
        peaks = output["peaks"]
        if type(peaks) is not list or any(type(peak) is not int for peak in peaks):
            raise ValueError("Picos completos: lista de enteros JSON sin booleanos.")
        expected = extract_g1(peaks)
        if (expected["reason"] or "").startswith("invalid_peaks:"):
            raise ValueError("Picos fuera de ventana, repetidos o en orden inválido.")
        _number_vector(output["rr_seconds"], "rr_seconds")
        if output["features"] is not None:
            _number_vector(output["features"], "features")
        for name in ("available", "reason", "rr_seconds", "features"):
            if output[name] != expected[name]:
                raise ValueError(f"{name} no coincide con los picos y el esquema G1.")
    else:
        if output["available"]:
            raise ValueError("Un fallo del detector no puede estar disponible.")
        if any(output[name] is not None for name in ("peaks", "rr_seconds", "features")):
            raise ValueError("Un fallo del detector debe conservar picos/RR/G1 como null.")
        error = output["error"]
        if (type(error) is not dict or set(error) != {"type", "message"}
                or type(error["type"]) is not str or not error["type"].strip()
                or type(error["message"]) is not str):
            raise ValueError("Error del detector sin tipo/mensaje explícitos.")
        if status == "detector_error":
            if output["reason"] != "detector_exception":
                raise ValueError("Excepción del detector con motivo contradictorio.")
        elif (error["type"] != "InvalidDetectorOutput"
              or error["message"] not in INVALID_PEAK_REASONS
              or output["reason"] != "invalid_peaks:" + error["message"]):
            raise ValueError("Salida inválida del detector con error/motivo contradictorios.")
    _metadata(output)
    return deepcopy(output)


def validate_mask_rows(window_ids, rows):
    """Valida una máscara ya derivada, sin exigir picos ni características.

    El llamador verifica por separado el hash del contenedor firmado, si lo
    hay. Esta función conserva orden, IDs únicos y motivos, y devuelve copia.
    No puede acreditar la procedencia de una máscara construida fuera de la
    frontera que valida las salidas automáticas completas.
    """
    if isinstance(window_ids, (str, bytes, dict)) or isinstance(rows, (str, bytes, dict)):
        raise ValueError("Se requieren secuencias de IDs y filas de máscara.")
    try:
        identifiers, values = list(window_ids), list(rows)
    except TypeError as error:
        raise ValueError("Se requieren secuencias de IDs y filas de máscara.") from error
    for identifier in identifiers:
        _identifier(identifier)
    if len(set(identifiers)) != len(identifiers) or len(values) != len(identifiers):
        raise ValueError("Máscara con IDs duplicados o longitud distinta.")
    for identifier, row in zip(identifiers, values):
        if type(row) is not dict or set(row) != MASK_FIELDS:
            raise ValueError("Una máscara derivada solo contiene ID, disponibilidad y motivo.")
        if _identifier(row["window_id"]) != identifier:
            raise ValueError("Máscara con ventanas ausentes, ajenas o en distinto orden.")
        _availability(row)
    return deepcopy(values)


QUALITY = {"event_multiplier": 40, "rr_scale": 20, "rr_required": 19,
           "delta_scale": 10, "delta_required": 9,
           "mean_relative_max": .05, "p95_relative_max": .10,
           "availability_scale": 100, "minimum_afib_per_group": 2,
           "minimum_per_original_stratum": 1}


AFIB_GROUPS = {"train": ("mitdb_subject_201_202", "mitdb_subject_210", "mitdb_subject_222"),
               "validation": ("mitdb_subject_203", "mitdb_subject_217")}


def gate_implementation_contract():
    """Describe los mismos parámetros usados por las desigualdades ejecutables."""
    p = QUALITY
    return {
        "criteria": [
            {"id": "events_per_delta_budget", "predicate": f"{p['event_multiplier']}*E <= Dref"},
            {"id": "rr_reference_coverage", "predicate": f"{p['rr_scale']}*Q >= {p['rr_required']}*Rref"},
            {"id": "rr_automatic_coverage", "predicate": f"{p['rr_scale']}*Q >= {p['rr_required']}*Rauto"},
            {"id": "delta_reference_coverage", "predicate": f"{p['delta_scale']}*H >= {p['delta_required']}*Dref"},
            {"id": "delta_automatic_coverage", "predicate": f"{p['delta_scale']}*H >= {p['delta_required']}*Dauto"},
            {"id": "mean_relative_rr_error", "predicate": f"mean(z) <= {p['mean_relative_max']:.2f}"},
            {"id": "p95_relative_rr_error", "predicate": f"quantile_linear(z,0.95) <= {p['p95_relative_max']:.2f}"},
        ],
        "availability_predicate": f"{p['availability_scale']}*(U0*N1+U1*N0) <= N0*N1",
        "quality_strata": ["split", "split_rhythm_class", "split_group", "split_group_rhythm_class"],
        "afib_groups": {split: list(groups) for split, groups in AFIB_GROUPS.items()},
        "minimum_afib_windows_per_required_group": p["minimum_afib_per_group"],
        "minimum_afib_groups": {split: len(groups) for split, groups in AFIB_GROUPS.items()},
        "new_proposed_minimum_available_each_original_group_class": p["minimum_per_original_stratum"],
    }


def automatic_availability(window_ids, outputs):
    """Deriva la máscara solo tras validar TODA salida automática, sin referencias."""
    ids = assert_ids(window_ids)
    rows = [validate_automatic_output(row) for row in outputs]
    assert_alignment(ids, output_ids=[r["window_id"] for r in rows])
    result = [{"window_id": r["window_id"], "available": r["available"], "reason": r["reason"]}
              for r in rows]
    return {"rows": result, "sha256": digest_json(result)}


def availability_support_report(populations, masks):
    """Evalúa una máscara completa ya fijada, nunca la construye con etiquetas.

    Presupuesto nuevo propuesto: pérdida del techo BA <=0,005 por split.
    No es una cota del cambio real del clasificador ni de macro-F1.
    """
    expected_afib = AFIB_GROUPS
    result = {}
    for split in ("train", "validation"):
        rows = list(populations[split])
        mask = validate_mask_rows([r["window_id"] for r in rows], masks[split])
        totals, missing, strata = Counter(), Counter(), {}
        for row, flag in zip(rows, mask):
            label, group = row["target_class"], row["group_id"]
            if row["split"] != split or type(label) is not int or label not in (0, 1):
                raise ValueError("Metadata de soporte fuera de desarrollo N/AFIB.")
            totals[label] += 1
            missing[label] += int(not flag["available"])
            key = (group, label)
            cell = strata.setdefault(key, {"group_id": group, "target_class": label,
                                            "original": 0, "available": 0})
            cell["original"] += 1
            cell["available"] += int(flag["available"])
        evaluable = bool(totals[0] and totals[1])
        loss = (missing[0] / totals[0] + missing[1] / totals[1]) / 2 if evaluable else None
        # Comparación racional exacta, sin que redondear cambie una decisión.
        available_pass = (QUALITY["availability_scale"] * (missing[0] * totals[1] + missing[1] * totals[0])
                          <= totals[0] * totals[1]) if evaluable else False
        afib = {group: strata.get((group, 1), {}).get("available", 0)
                for group in expected_afib[split]}
        support_pass = (evaluable and all(n >= QUALITY["minimum_afib_per_group"] for n in afib.values())
                        and all(cell["available"] >= QUALITY["minimum_per_original_stratum"] for cell in strata.values()))
        result[split] = {"by_class": {str(k): {"original": totals[k], "unavailable": missing[k]}
                                                       for k in (0, 1)},
                         "by_group_class": [strata[key] for key in sorted(strata)],
                         "ceiling_balanced_accuracy_loss": loss,
                         "availability_state": ("PASS" if available_pass else "FAIL") if evaluable else "NOT_EVALUABLE",
                         "required_afib_available": afib,
                         "support_state": ("PASS" if support_pass else "FAIL") if evaluable else "NOT_EVALUABLE"}
    return result


def quality_stratum_report(qrs_results, rr_results, *, expected_identities=None):
    """Criterios propuestos de calidad, sobre salidas completas ya evaluadas.

    Se usa por cruce split/grupo/clase y agregados. No compara clasificadores.
    Los números son tolerancias de ingeniería propuestas, no normas clínicas.
    """
    qrs, rr = list(qrs_results), list(rr_results)
    if len(qrs) != len(rr):
        raise ValueError("Listas QRS/RR desalineadas.")
    if expected_identities is not None:
        expected = list(expected_identities)
        if len(expected) != len(qrs):
            raise ValueError("Población de identidades incompleta o desalineada.")
    else:
        expected = [None] * len(qrs)
    identities = []
    for q, r, e in zip(qrs, rr, expected):
        if (q is None) != (r is None):
            raise ValueError("Pareja QRS/RR incompleta o desalineada.")
        if q is not None:
            identities.append(validate_window_evaluation(q, r, expected_identity=e))
    ids = [identity["window_id"] for identity in identities]
    if len(ids) != len(set(ids)):
        raise ValueError("window_id duplicado antes del gate.")
    if len({i["configuration_sha256"] for i in identities}) > 1:
        raise ValueError("El estrato mezcla configuraciones QRS distintas.")
    if not qrs or len(identities) != len(qrs):
        return {"state": "NOT_EVALUABLE", "reason": "incomplete_evaluation", "criteria": []}
    names = ("reference_rr_count", "detected_rr_count", "comparable_count",
             "reference_delta_rr_count", "detected_delta_rr_count", "comparable_delta_rr_count")
    counts = {name: sum(row[name] for row in rr) for name in names}
    errors = sum(row["FP"] + row["FN"] for row in qrs)
    relative = [value for row in rr for value in row["relative_absolute_errors"]]
    if (any(type(v) is not int or v < 0 for v in counts.values()) or errors < 0
            or len(relative) != counts["comparable_count"]
            or any(not math.isfinite(v) or v < 0 for v in relative)):
        raise ValueError("Contabilidad RR inválida.")
    nr, na, comparable = (counts[k] for k in names[:3])
    dr, da, differences = (counts[k] for k in names[3:])
    mean = float(np.mean(relative)) if relative else None
    p95 = float(np.quantile(relative, .95, method="linear")) if relative else None
    criteria = []
    p = QUALITY
    for identifier, value, passed in (
            ("events_per_delta_budget", p["event_multiplier"] * errors / dr if dr else None, p["event_multiplier"] * errors <= dr),
            ("rr_reference_coverage", comparable / nr if nr else None, p["rr_scale"] * comparable >= p["rr_required"] * nr),
            ("rr_automatic_coverage", comparable / na if na else None, p["rr_scale"] * comparable >= p["rr_required"] * na),
            ("delta_reference_coverage", differences / dr if dr else None, p["delta_scale"] * differences >= p["delta_required"] * dr),
            ("delta_automatic_coverage", differences / da if da else None, p["delta_scale"] * differences >= p["delta_required"] * da),
            ("mean_relative_rr_error", mean, mean is not None and mean <= p["mean_relative_max"]),
            ("p95_relative_rr_error", p95, p95 is not None and p95 <= p["p95_relative_max"])):
        criteria.append({"id": identifier, "value": value,
                         "state": "NOT_EVALUABLE" if value is None else "PASS" if passed else "FAIL"})
    states = {r["state"] for r in criteria}
    state = "NOT_EVALUABLE" if "NOT_EVALUABLE" in states else "FAIL" if "FAIL" in states else "PASS"
    return {"state": state, "criteria": criteria, "counts": counts,
            "FP_plus_FN": errors, "quantile_method": "linear"}


SPLITS = ("train", "validation")


STRATUM_FIELDS = {
    "split": ("split",),
    "split_rhythm_class": ("split", "target_class"),
    "split_group": ("split", "group_id"),
    "split_group_rhythm_class": ("split", "group_id", "target_class"),
}


MODES = frozenset({"software_fixtures_only", "authorized_development_campaign"})


def _sha(value, name):
    if (type(value) is not str or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)):
        raise ValueError(f"{name}: SHA256 canónico requerido.")
    return value


def _split_mapping(value, name):
    if not isinstance(value, Mapping) or set(value) != set(SPLITS):
        raise ValueError(f"{name}: se requieren solo train y validation completos.")
    return value


def _sequence(value, name):
    if isinstance(value, (str, bytes, Mapping, set, frozenset)):
        raise ValueError(f"{name}: se requiere una secuencia ordenada.")
    try:
        return list(value)
    except TypeError as error:
        raise ValueError(f"{name}: se requiere una secuencia ordenada.") from error


def _conjunction(states):
    values = list(states)
    if not values or "NOT_EVALUABLE" in values:
        return "NOT_EVALUABLE"
    return "FAIL" if "FAIL" in values else "PASS"


def validate_campaign_population(proposal, populations):
    """Comprueba el denominador completo y su orden antes de mirar resultados."""
    populations = _split_mapping(populations, "populations")
    declared = _split_mapping(proposal["population"], "proposal.population")
    result, all_ids = {}, []
    for split in SPLITS:
        rows = _sequence(populations[split], f"populations.{split}")
        for row in rows:
            if not isinstance(row, Mapping):
                raise ValueError("Población: se requieren objetos de metadata.")
            required = {"window_id", "split", "group_id", "target_class", "record_id",
                        "start_sample", "end_sample"}
            if not required <= set(row):
                raise ValueError("Población: metadata de identidad incompleta.")
            if (row["split"] != split or type(row["target_class"]) is not int
                    or row["target_class"] not in (0, 1)):
                raise ValueError("Población fuera de desarrollo N/AFIB.")
            for key in ("group_id", "record_id"):
                if (type(row[key]) is not str or not row[key].strip()
                        or row[key] != row[key].strip()):
                    raise ValueError(f"Población: {key} vacío o inválido.")
            if (any(type(row[key]) is not int or row[key] < 0
                    for key in ("start_sample", "end_sample"))
                    or row["end_sample"] - row["start_sample"] != 3600):
                raise ValueError("Población: ventana debe contener 3.600 muestras.")
        ids = assert_ids([row["window_id"] for row in rows])
        reference = declared[split]
        if (type(reference["windows"]) is not int or len(rows) != reference["windows"]
                or digest_json(ids) != reference["window_ids_sha256"]
                or dict(Counter(str(row["target_class"]) for row in rows)) != reference["by_class"]
                or len({row["group_id"] for row in rows}) != reference["groups"]):
            raise ValueError(f"Población {split} incompleta, alterada o en distinto orden.")
        result[split] = deepcopy(rows)
        all_ids.extend(ids)
    assert_ids(all_ids, "campaign_window_ids")
    # Si el snapshot declara celdas originales, tampoco pueden cambiar sus
    # grupos o clases manteniendo los mismos conteos marginales.
    if "original_support_by_group_class" in proposal:
        support = _split_mapping(proposal["original_support_by_group_class"], "original_support")
        for split in SPLITS:
            actual = Counter((r["group_id"], r["target_class"]) for r in result[split])
            cells = _sequence(support[split], "original_support")
            expected = {(r["group_id"], r["class"]): r["windows"] for r in cells}
            if len(expected) != len(cells) or dict(actual) != expected:
                raise ValueError("Población: soporte original por grupo/clase alterado.")
    return result, all_ids


def _window_rows(proposal, populations, outputs, evaluations):
    rows = []
    for split in SPLITS:
        for metadata, output in zip(populations[split], outputs[split]):
            identifier = metadata["window_id"]
            value = evaluations[identifier]
            if (not isinstance(value, Mapping) or set(value) != {"qrs", "rr", "reason"}
                    or (value["qrs"] is None) != (value["rr"] is None)):
                raise ValueError("Referencia: pareja QRS/RR y motivo completos requeridos.")
            qrs, rr, reason = value["qrs"], value["rr"], value["reason"]
            expected = {key: metadata[key] for key in
                        ("window_id", "record_id", "start_sample", "end_sample")}
            expected["configuration_sha256"] = proposal["scientific_plan_sha256"]
            if qrs is None:
                if type(reason) is not str or not reason.strip():
                    raise ValueError("Referencia no evaluable sin motivo explícito.")
            else:
                if reason is not None or output["status"] != "ok":
                    raise ValueError("Referencia evaluada incompatible con error automático o motivo.")
                expected["detected_peaks_sha256"] = digest_json(output["peaks"])
                validate_window_evaluation(qrs, rr, expected_identity=expected)
            rows.append({**{key: metadata[key] for key in
                            ("window_id", "split", "group_id", "target_class", "record_id",
                             "start_sample", "end_sample")},
                         "automatic_status": output["status"], "available": output["available"],
                         "availability_reason": output["reason"],
                         "fallback_used": output["learning"]["fallback_used"],
                         "reference_state": "NOT_EVALUABLE" if qrs is None else "EVALUATED",
                         "reference_reason": reason, "expected_identity": expected,
                         "qrs": deepcopy(qrs), "rr": deepcopy(rr)})
    return rows


def _quality_reports(rows, dimensions):
    result = {}
    for dimension in dimensions:
        fields = STRATUM_FIELDS[dimension]
        strata = {}
        for row in rows:
            key = tuple(row[field] for field in fields)
            strata.setdefault(key, []).append(row)
        reports = []
        for key, selected in sorted(strata.items()):
            report = quality_stratum_report(
                [row["qrs"] for row in selected], [row["rr"] for row in selected],
                expected_identities=[row["expected_identity"] for row in selected])
            # En los reportes QRS existentes la clase se llama rhythm_class.
            stratum = {"rhythm_class" if name == "target_class" else name: value
                       for name, value in zip(fields, key)}
            reports.append({"stratum": stratum,
                            "window_ids": [row["window_id"] for row in selected],
                            "report": report})
        result[dimension] = reports
    return result


def build_campaign_report(proposal, populations, automatic_outputs_by_split,
                          reference_evaluations_by_id, *, mode="software_fixtures_only"):
    """Combina población completa, resultados persistidos y todos los vetos v3.

    ``reference_evaluations_by_id`` es un mapping, en orden train/validation,
    con exactamente cada ID y valores ``{qrs, rr, reason}``. QRS/RR son ambos
    None ante fallos, con motivo obligatorio. Un error nunca representa una
    detección vacía; ``status=ok`` con pocos picos sí conserva su evaluación.
    El modo solo rotula la evidencia: la autorización y cronología corresponden
    al orquestador, que debe fijar máscaras antes de consultar referencias.
    """
    if mode not in MODES:
        raise ValueError("Modo de reporte desconocido.")
    if not isinstance(proposal, Mapping):
        raise ValueError("proposal: se requiere el contrato validado.")
    _sha(proposal["config_hash"], "config_hash")
    _sha(proposal["scientific_plan_sha256"], "scientific_plan_sha256")
    dimensions = proposal["gate"]["quality_strata"]
    if dimensions != gate_implementation_contract()["quality_strata"]:
        raise ValueError("Los estratos de calidad deben ser exactamente los de v3.")
    populations, identifiers = validate_campaign_population(proposal, populations)
    outputs = _split_mapping(automatic_outputs_by_split, "automatic_outputs")
    validated_outputs, masks = {}, {}
    for split in SPLITS:
        validated_outputs[split] = [validate_automatic_output(row) for row in
                                    _sequence(outputs[split], f"automatic_outputs.{split}")]
        ids = [row["window_id"] for row in populations[split]]
        masks[split] = automatic_availability(ids, validated_outputs[split])
    if not isinstance(reference_evaluations_by_id, Mapping):
        raise ValueError("reference_evaluations_by_id: se requiere un mapping ordenado.")
    assert_alignment(identifiers, reference_evaluation_ids=list(reference_evaluations_by_id))
    rows = _window_rows(proposal, populations, validated_outputs, reference_evaluations_by_id)
    quality = _quality_reports(rows, dimensions)
    support = availability_support_report(populations, {s: masks[s]["rows"] for s in SPLITS})
    quality_state = _conjunction(cell["report"]["state"] for cells in quality.values() for cell in cells)
    availability_state = _conjunction(support[s]["availability_state"] for s in SPLITS)
    support_state = _conjunction(support[s]["support_state"] for s in SPLITS)
    aggregation_rows = [{"window_id": r["window_id"], "split": r["split"],
                         "group_id": r["group_id"], "rhythm_class": r["target_class"],
                         "qrs": r["qrs"], "fallback_used": r["fallback_used"]} for r in rows]
    result = {
        "schema_version": "rhythm_qrs_campaign_report/1.0.0", "mode": mode,
        "config_hash": proposal["config_hash"], "scientific_plan_sha256": proposal["scientific_plan_sha256"],
        "population": {s: {"window_count": len(populations[s]),
                           "window_ids_sha256": digest_json([r["window_id"] for r in populations[s]])}
                       for s in SPLITS},
        "masks": masks,
        "automatic_outputs_sha256": {s: digest_json(validated_outputs[s]) for s in SPLITS},
        "windows": rows, "qrs_aggregate": aggregate_qrs_evaluations(aggregation_rows),
        "quality": quality, "availability_support": support,
        "gate": {"state": _conjunction((quality_state, availability_state, support_state)),
                 "quality_state": quality_state, "availability_state": availability_state,
                 "support_state": support_state, "g1_global_enabled": False},
    }
    result["report_sha256"] = digest_json(result)
    return result
