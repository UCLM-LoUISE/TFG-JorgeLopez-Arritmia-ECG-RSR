"""Evaluación operacional N/AFIB de #120, sin predictor ni E/S de datos.

La población autorizada y su identidad se suministran desde el manifiesto de
desarrollo validado por el llamador. Las identidades se comparan completas,
sin aceptar una identidad que solo se haya reetiquetado con el mismo nombre.
No se ordenan, emparejan ni descartan silenciosamente filas.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import json
import math
from numbers import Integral, Real

from evaluation_guards import digest_json as _digest, validate_identity


UNAVAILABLE = "unavailable"


def _ids(values, name: str) -> list[str]:
    if isinstance(values, (str, bytes, Mapping)):
        raise ValueError(f"{name}: se requiere una secuencia de IDs.")
    try:
        values = list(values)
    except TypeError as error:
        raise ValueError(f"{name}: se requiere una secuencia de IDs.") from error
    if not values or any(not isinstance(v, str) or not v or v != v.strip() for v in values):
        raise ValueError(f"{name}: IDs vacíos/no textuales o población vacía.")
    if len(set(values)) != len(values):
        raise ValueError(f"{name}: IDs duplicados.")
    return values


def _labels(values, size: int, *, predictions: bool) -> list:
    if isinstance(values, (str, bytes, Mapping)):
        raise ValueError("Las clases deben constituir una secuencia alineada.")
    try:
        values = list(values)
    except TypeError as error:
        raise ValueError("Las clases deben constituir una secuencia alineada.") from error
    if len(values) != size:
        raise ValueError("Longitud de clases incompatible con los IDs.")
    result = []
    for value in values:
        if predictions and isinstance(value, str) and value == UNAVAILABLE:
            result.append(UNAVAILABLE)
        elif isinstance(value, Integral) and not isinstance(value, bool) and value in (0, 1):
            result.append(int(value))
        else:
            raise ValueError("Clase inválida: N=0, AFIB=1 y unavailable solo en predicción.")
    return result


def metrics_from_confusion(matrix) -> dict:
    """Métricas desde conteos 2x3: filas 0/1, columnas 0/1/unavailable.

    Para [[a,b,c],[d,e,f]], F1_N=2a/(2a+b+c+d) y
    F1_AFIB=2e/(2e+b+d+f). La indisponibilidad es FN de su clase
    real, sin FP de la otra. Especificidad operacional AFIB=a/(a+b+c).

    TN cuenta exclusivamente negativos con predicción correcta. Por tanto,
    especificidad operacional no es TN/(TN+FP): el denominador también
    incluye negativos indisponibles, publicados por separado.
    Una clase sin soporte real tiene recall/F1=None; macro-F1 y balanced
    accuracy requieren soporte de ambas clases. Precisión sin predicciones
    tiene denominador cero: con soporte real se informa 0 por la convención
    histórica zero_division=0, junto a precision_defined=False; sin soporte
    real ni predicciones se informa None. Esa convención no altera F1.
    """
    try:
        rows = [list(row) for row in matrix]
    except TypeError as error:
        raise ValueError("Se requiere una confusión 2x3 de enteros no negativos.") from error
    if (len(rows) != 2 or any(len(row) != 3 for row in rows)
            or any(not isinstance(n, Integral) or isinstance(n, bool) or n < 0
                   for row in rows for n in row)):
        raise ValueError("Se requiere una confusión 2x3 de enteros no negativos.")
    rows = [[int(n) for n in row] for row in rows]
    total = sum(map(sum, rows))
    if total == 0:
        raise ValueError("La población de evaluación no puede estar vacía.")
    by_class = {}
    for c in (0, 1):
        other = 1 - c
        tp, fp = rows[c][c], rows[other][c]
        fn, tn = rows[c][other] + rows[c][2], rows[other][other]
        support, predicted = sum(rows[c]), tp + fp
        by_class[str(c)] = {
            "class_name": "N" if c == 0 else "AFIB", "support": support,
            "predicted": predicted, "TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "unavailable_true_class": rows[c][2],
            "unavailable_other_class": rows[other][2],
            "precision": tp / predicted if predicted else (0.0 if support else None),
            "precision_defined": bool(predicted),
            "recall": tp / support if support else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if support else None,
        }
    supported = all(by_class[str(c)]["support"] for c in (0, 1))
    unavailable = rows[0][2] + rows[1][2]
    available = total - unavailable
    return {
        "scope": "PRIMARY_OPERATIONAL", "positive_class": 1,
        "true_class_order": [0, 1], "predicted_class_order": [0, 1, UNAVAILABLE],
        "confusion_matrix": rows, "total": total, "available": available,
        "unavailable": unavailable, "coverage": available / total,
        "support": {str(c): by_class[str(c)]["support"] for c in (0, 1)},
        "macro_f1": sum(by_class[str(c)]["f1"] for c in (0, 1)) / 2 if supported else None,
        "balanced_accuracy": sum(by_class[str(c)]["recall"] for c in (0, 1)) / 2 if supported else None,
        "recall_AFIB": by_class["1"]["recall"],
        "sensitivity_AFIB": by_class["1"]["recall"],
        "specificity_AFIB": by_class["0"]["recall"],
        "recall_N": by_class["0"]["recall"],
        "precision_N": by_class["0"]["precision"], "f1_N": by_class["0"]["f1"],
        "precision_AFIB": by_class["1"]["precision"], "f1_AFIB": by_class["1"]["f1"],
        "by_class": by_class,
        "count_semantics": "TN_requires_available_correct_prediction; unavailable_other_class_is_separate",
        "missing_support_policy": "class_recall_and_f1_NA; two_class_means_NA_if_either_class_absent",
        "precision_zero_division_policy": "zero_if_true_support_present_for_historical_compatibility; otherwise_NA; precision_defined_false",
    }


def _validate_identity(identity, expected_identity) -> dict:
    try:
        validate_identity(identity, expected_identity)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError("Identidad/población incompatible o no serializable como JSON finito.") from error
    # Copia JSON independiente: la salida no presta diccionarios del llamador.
    return json.loads(json.dumps(dict(identity), ensure_ascii=False, allow_nan=False))


def _validate_scores(scores, metadata, predicted: list, size: int):
    if scores is None:
        if metadata is not None:
            raise ValueError("No se describe un score que el método no ha proporcionado.")
        return None, None
    if not isinstance(metadata, Mapping) or set(metadata) != {"kind", "calibrated", "source"}:
        raise ValueError("Scores requieren kind, calibrated y source explícitos.")
    if (metadata["kind"] not in ("decision_function", "logit", "probability")
            or type(metadata["calibrated"]) is not bool
            or (metadata["calibrated"] and metadata["kind"] != "probability")
            or not isinstance(metadata["source"], str) or not metadata["source"].strip()):
        raise ValueError("Semántica de scores inválida o calibración no declarable.")
    if isinstance(scores, (str, bytes, Mapping)):
        raise ValueError("Scores deben estar alineados con los IDs.")
    try:
        values = list(scores)
    except TypeError as error:
        raise ValueError("Scores deben estar alineados con los IDs.") from error
    if len(values) != size:
        raise ValueError("Scores de longitud incompatible.")
    result = []
    for score, prediction in zip(values, predicted):
        if prediction == UNAVAILABLE:
            if score is not None:
                raise ValueError("Una salida unavailable no puede conservar un score de predicción.")
            result.append(None)
            continue
        if (not isinstance(score, Real) or isinstance(score, bool) or not math.isfinite(score)
                or (metadata["kind"] == "probability" and not 0 <= score <= 1)):
            raise ValueError("Cada score AFIB disponible debe ser real finito.")
        result.append(float(score))
    return result, dict(metadata)


def evaluate_windows(*, authorized_ids, window_ids, y_true, group_ids,
                     predicted_ids, y_pred, identity, expected_identity,
                     unavailable_reasons=None, states=None, scores=None,
                     score_metadata=None, secondary_available: bool = False) -> dict:
    """Evalúa filas autorizadas, sin realinear IDs ni crear predicciones.

    window_ids, y_true y group_ids forman una tabla de referencia alineada,
    obtenida de desarrollo autorizado. predicted_ids identifica cada salida.
    expected_identity es la identidad confiable ya validada aguas arriba, no
    una identidad extraída del propio archivo de predicciones sin contraste.
    Los scores opcionales son escalares AFIB con su semántica declarada; no
    se convierten en clases ni se supone que estén calibrados.
    """
    authorized = _ids(authorized_ids, "authorized_ids")
    actual = _ids(window_ids, "window_ids")
    predicted_ids = _ids(predicted_ids, "predicted_ids")
    if actual != authorized or predicted_ids != authorized:
        raise ValueError("IDs/orden divergentes respecto de la población autorizada.")
    identity_copy = _validate_identity(identity, expected_identity)
    if ("population_ids_sha256" in identity_copy
            and identity_copy["population_ids_sha256"] != _digest(authorized)):
        raise ValueError("IDs autorizados incompatibles con la firma de población congelada.")
    size = len(authorized)
    expected = _labels(y_true, size, predictions=False)
    predicted = _labels(y_pred, size, predictions=True)
    if isinstance(group_ids, (str, bytes, Mapping)):
        raise ValueError("Los grupos requieren una secuencia alineada.")
    try:
        groups = list(group_ids)
    except TypeError as error:
        raise ValueError("Los grupos requieren una secuencia alineada.") from error
    if (len(groups) != size
            or any(not isinstance(g, str) or not g or g != g.strip() for g in groups)):
        raise ValueError("Grupos vacíos o longitud incompatible.")
    references = [{"window_id": identifier, "target_class": label, "group_id": group}
                  for identifier, label, group in zip(authorized, expected, groups)]
    if ("reference_rows_sha256" in identity_copy
            and identity_copy["reference_rows_sha256"] != _digest(references)):
        raise ValueError("Etiquetas/grupos/orden incompatibles con la firma de referencia congelada.")
    if type(secondary_available) is not bool:
        raise ValueError("secondary_available debe ser booleano explícito.")
    if isinstance(unavailable_reasons, (str, bytes, Mapping)) or isinstance(states, (str, bytes, Mapping)):
        raise ValueError("Estados/motivos requieren secuencias, no cadenas escalares.")
    try:
        reasons = [None] * size if unavailable_reasons is None else list(unavailable_reasons)
        actual_states = ([UNAVAILABLE if p == UNAVAILABLE else "available" for p in predicted]
                         if states is None else list(states))
    except TypeError as error:
        raise ValueError("Estados/motivos deben estar alineados con los IDs.") from error
    if len(reasons) != size or len(actual_states) != size:
        raise ValueError("Estados/motivos de longitud incompatible.")
    for prediction, reason, state in zip(predicted, reasons, actual_states):
        if prediction == UNAVAILABLE:
            if state != UNAVAILABLE or not isinstance(reason, str) or not reason.strip():
                raise ValueError("Una salida unavailable requiere estado y motivo no vacío.")
        elif state != "available" or reason is not None:
            raise ValueError("Una predicción disponible no puede tener motivo de indisponibilidad.")
    score_values, metadata = _validate_scores(scores, score_metadata, predicted, size)

    def summarize(indices):
        matrix = [[0, 0, 0], [0, 0, 0]]
        for i in indices:
            column = 2 if predicted[i] == UNAVAILABLE else predicted[i]
            matrix[expected[i]][column] += 1
        report = metrics_from_confusion(matrix)
        report["window_ids"] = [authorized[i] for i in indices]
        report["window_ids_sha256"] = _digest(report["window_ids"])
        report["unavailable_by_reason"] = dict(sorted(Counter(
            reasons[i] for i in indices if predicted[i] == UNAVAILABLE).items()))
        return report

    result = summarize(range(size))
    result["identity"] = identity_copy
    result["identity_sha256"] = _digest(identity_copy)
    result["group_count"] = len(set(groups))
    result["by_group"] = {g: summarize([i for i in range(size) if groups[i] == g])
                          for g in sorted(set(groups))}
    result["groups_with_true_class"] = {
        str(c): sorted({g for g, label in zip(groups, expected) if label == c})
        for c in (0, 1)}
    result["scores"] = score_values
    result["score_metadata"] = metadata
    if secondary_available:
        selected = [i for i, p in enumerate(predicted) if p != UNAVAILABLE]
        secondary = summarize(selected) if selected else {
            "total": 0, "window_ids": [], "window_ids_sha256": _digest([]),
            "confusion_matrix": [[0, 0, 0], [0, 0, 0]], "macro_f1": None,
            "balanced_accuracy": None, "coverage": None,
            "status": "NO_AVAILABLE_WINDOWS"}
        secondary["scope"] = "SECONDARY_CONDITIONAL_ON_AVAILABLE"
        result["secondary_available"] = secondary
    return result
