"""#121: frontera técnica común para evaluaciones QRS/RR de una ventana.

Solo inspecciona resultados e índices ya disponibles. No importa el detector,
no lee señales/anotaciones y no convierte incoherencias en un FAIL científico.
Los conteos RR se validan antes de sumar ventanas o registros distintos.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import math
from numbers import Integral, Real

from .matching import matcher_contract


FS = 360
WINDOW_SAMPLES = 3600
MATCH_WIDTH = 36
IDENTITY_FIELDS = (
    "window_id", "configuration_sha256", "record_id", "start_sample", "end_sample",
)
PEAK_HASH_FIELDS = ("reference_peaks_sha256", "detected_peaks_sha256")
QRS_COUNT_FIELDS = ("TP", "FP", "FN", "reference_count", "detected_count")
RR_COUNT_FIELDS = (
    "reference_rr_count", "detected_rr_count", "comparable_count",
    "reference_delta_rr_count", "detected_delta_rr_count", "comparable_delta_rr_count",
)


def _integer(value, path, *, nonnegative=True):
    if not isinstance(value, Integral) or isinstance(value, bool) or (nonnegative and value < 0):
        raise ValueError(f"{path}: entero no booleano {'no negativo' if nonnegative else 'requerido'}.")
    return int(value)


def _mapping(value, path):
    if not isinstance(value, Mapping):
        raise ValueError(f"{path}: se requiere un objeto de evaluación.")
    return value


def _finite_real(value):
    if not isinstance(value, Real) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def _sequence(value, path):
    if isinstance(value, (str, bytes, Mapping)):
        raise ValueError(f"{path}: se requiere una secuencia.")
    try:
        return list(value)
    except TypeError as error:
        raise ValueError(f"{path}: se requiere una secuencia.") from error


def _peaks(value, path):
    peaks = [_integer(item, path) for item in _sequence(value, path)]
    if any(item >= WINDOW_SAMPLES for item in peaks):
        raise ValueError(f"{path}: pico fuera de [0,3600).")
    if any(right <= left for left, right in zip(peaks, peaks[1:])):
        raise ValueError(f"{path}: picos no crecientes o repetidos.")
    return peaks


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _validate_identity(value, path, *, complete=True):
    identity = _mapping(value, path)
    allowed = set(IDENTITY_FIELDS + PEAK_HASH_FIELDS)
    if not identity or set(identity) - allowed:
        raise ValueError(f"{path}: campos de identidad ausentes o desconocidos.")
    if complete and set(identity) != allowed:
        raise ValueError(f"{path}: sello de ventana incompleto.")
    for name in ("window_id", "record_id"):
        if name in identity and (not isinstance(identity[name], str) or not identity[name].strip()):
            raise ValueError(f"{path}.{name}: identidad textual requerida.")
    for name in ("configuration_sha256", *PEAK_HASH_FIELDS):
        if name in identity:
            value = identity[name]
            if (not isinstance(value, str) or len(value) != 64
                    or any(char not in "0123456789abcdef" for char in value)):
                raise ValueError(f"{path}.{name}: SHA256 canónico requerido.")
    for name in ("start_sample", "end_sample"):
        if name in identity:
            _integer(identity[name], f"{path}.{name}")
    if "start_sample" in identity and "end_sample" in identity:
        if identity["end_sample"] - identity["start_sample"] != WINDOW_SAMPLES:
            raise ValueError(f"{path}: ventana debe tener 3.600 muestras.")
    return dict(identity)


def evaluation_identity(reference_peaks, detected_peaks, window_identity=None):
    """Sella metadata y snapshots; el valor por defecto identifica solo fixtures.

    La orquestación real debe proporcionar las cinco claves de ID/configuración/
    registro/ventana. La identidad derivada permite probar helpers puros sin
    atribuir los fixtures artificiales a una campaña o configuración aprobada.
    """
    reference = _peaks(reference_peaks, "reference_peaks")
    detected = _peaks(detected_peaks, "detected_peaks")
    if window_identity is None:
        fixture = _digest({"reference_peaks": reference, "detected_peaks": detected})
        metadata = {"window_id": "fixture:" + fixture, "record_id": "fixture",
                    "configuration_sha256": hashlib.sha256(b"issue121_fixture_evaluation_v1").hexdigest(),
                    "start_sample": 0, "end_sample": WINDOW_SAMPLES}
    else:
        metadata = dict(_mapping(window_identity, "window_identity"))
        if set(metadata) != set(IDENTITY_FIELDS):
            raise ValueError("window_identity: se requieren las cinco claves de ventana/configuración.")
    identity = dict(metadata, reference_peaks_sha256=_digest(reference),
                    detected_peaks_sha256=_digest(detected))
    return _validate_identity(identity, "evaluation_identity")


def _verify(actual, expected, path):
    """Igualdad estructural con tipos y tolerancia solo para redondeo flotante."""
    if isinstance(expected, dict):
        actual = _mapping(actual, path)
        for key, value in expected.items():
            if key not in actual:
                raise ValueError(f"{path}.{key}: campo requerido ausente.")
            _verify(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        actual = _sequence(actual, path)
        if len(actual) != len(expected):
            raise ValueError(f"{path}: cardinalidad incoherente.")
        for index, (item, value) in enumerate(zip(actual, expected)):
            _verify(item, value, f"{path}[{index}]")
    elif type(expected) is int:
        if _integer(actual, path, nonnegative=False) != expected:
            raise ValueError(f"{path}: conteo/índice incompatible con los originales.")
    elif type(expected) is float:
        if (not _finite_real(actual)
                or not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-15)):
            raise ValueError(f"{path}: valor no finito o incompatible con los originales.")
    elif actual != expected or (expected is None and actual is not None):
        raise ValueError(f"{path}: valor incompatible con el schema.")


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _summary(values):
    # Fórmulas escalares independientes del helper NumPy del evaluador.
    result = {"count": len(values), "quantile_method": "linear", "std_ddof": 0}
    quantiles = {"p05": .05, "p25": .25, "p50": .5, "p75": .75, "p95": .95}
    if not values:
        return dict(result, **{key: None for key in ("mean", "std", "min", *quantiles, "max")})
    ordered = sorted(values)
    mean = math.fsum(values) / len(values)
    result.update(mean=float(mean), std=math.sqrt(math.fsum((value - mean) ** 2 for value in values) / len(values)),
                  min=float(ordered[0]), max=float(ordered[-1]))
    for key, quantile in quantiles.items():
        position = (len(values) - 1) * quantile
        lower = int(position)
        upper = min(lower + 1, len(values) - 1)
        result[key] = float(ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower))
    return result


def _errors(signed):
    seconds = [value / FS for value in signed]
    vectors = {"signed_errors_samples": signed, "signed_errors_seconds": seconds,
               "absolute_errors_samples": [abs(value) for value in signed],
               "absolute_errors_seconds": [abs(value) for value in seconds]}
    return dict(vectors, error_summary={key: _summary(value) for key, value in vectors.items()})


def _matches(value, reference, detected):
    matches = []
    for index, pair in enumerate(_sequence(value, "qrs.matches")):
        pair = _sequence(pair, f"qrs.matches[{index}]")
        if len(pair) != 2:
            raise ValueError("matches: se requieren parejas de índices.")
        ri, di = (_integer(item, "match_index") for item in pair)
        if ri >= len(reference) or di >= len(detected):
            raise ValueError("matches: índice fuera de los picos originales.")
        if abs(detected[di] - reference[ri]) >= MATCH_WIDTH:
            raise ValueError("matches: tolerancia estricta abs(diff)<36 incumplida.")
        if matches and (ri <= matches[-1][0] or di <= matches[-1][1]):
            raise ValueError("matches: reutilización de pico u orden inválido.")
        matches.append([ri, di])
    return matches


def _rr_expected(reference, detected, matches):
    """Deriva partición e índices directamente, sin llamar evaluate_rr."""
    blocks, comparable, relative, signed = [], [], [], []
    accounting = {kind: {"events": 0, "reference_intervals": 0, "detected_intervals": 0}
                  for kind in ("comparable", "split", "merge", "complex")}
    covered_ref, covered_det = set(), set()
    for left, right in zip(matches, matches[1:]):
        ri, di = left
        rj, dj = right
        nr, nd = rj - ri, dj - di
        kind = "comparable" if (nr, nd) == (1, 1) else "split" if nr == 1 else "merge" if nd == 1 else "complex"
        reference_indices, detected_indices = list(range(ri, rj)), list(range(di, dj))
        covered_ref.update(reference_indices)
        covered_det.update(detected_indices)
        for key, value in (("events", 1), ("reference_intervals", nr), ("detected_intervals", nd)):
            accounting[kind][key] += value
        block = {"kind": kind, "left_match": left, "right_match": right,
                 "reference_interval_indices": reference_indices, "detected_interval_indices": detected_indices}
        blocks.append(block)
        if kind == "comparable":
            reference_rr, detected_rr = reference[rj] - reference[ri], detected[dj] - detected[di]
            error = detected_rr - reference_rr
            signed.append(error)
            relative.append(abs(error) / reference_rr)
            comparable.append(dict(block, reference_rr_seconds=reference_rr / FS,
                                   detected_rr_seconds=detected_rr / FS, signed_error_seconds=error / FS,
                                   relative_absolute_error=abs(error) / reference_rr))
    nr, nd = max(len(reference) - 1, 0), max(len(detected) - 1, 0)
    unmatched_ref = [index for index in range(nr) if index not in covered_ref]
    unmatched_det = [index for index in range(nd) if index not in covered_det]
    delta_pairs, delta_signed = [], []
    # Una terna consecutiva de matches es comparable si cada secuencia avanza 1,1.
    for first, middle, last in zip(matches, matches[1:], matches[2:]):
        if any(middle[i] != first[i] + 1 or last[i] != middle[i] + 1 for i in (0, 1)):
            continue
        r0, d0 = first
        r1, d1 = middle
        r2, d2 = last
        ref_delta = reference[r2] - 2 * reference[r1] + reference[r0]
        det_delta = detected[d2] - 2 * detected[d1] + detected[d0]
        error = det_delta - ref_delta
        delta_signed.append(error)
        delta_pairs.append({"reference_peak_indices": [r0, r1, r2], "detected_peak_indices": [d0, d1, d2],
                            "reference_delta_rr_seconds": ref_delta / FS, "detected_delta_rr_seconds": det_delta / FS,
                            "signed_error_seconds": error / FS})
    dr, dd = max(len(reference) - 2, 0), max(len(detected) - 2, 0)
    return {"fs_hz": FS, "matches": matches, "reference_rr_count": nr, "detected_rr_count": nd,
            "comparable_count": len(comparable), "comparable_pairs": comparable,
            "blocks": blocks, "interval_accounting": accounting,
            "reference_comparable_coverage": _ratio(len(comparable), nr),
            "detected_comparable_coverage": _ratio(len(comparable), nd),
            "unmatched_endpoint_reference_interval_indices": unmatched_ref,
            "unmatched_endpoint_detected_interval_indices": unmatched_det,
            "unmatched_endpoint_reference_interval_count": len(unmatched_ref),
            "unmatched_endpoint_detected_interval_count": len(unmatched_det),
            "noncomparable_reference_rr_count": nr - len(comparable),
            "noncomparable_detected_rr_count": nd - len(comparable),
            "relative_absolute_errors": relative, "relative_absolute_error_summary": _summary(relative),
            "relative_error_definition": "abs(detected_rr-reference_rr)/reference_rr; dimensionless",
            "reference_delta_rr_count": dr, "detected_delta_rr_count": dd,
            "comparable_delta_rr_count": len(delta_pairs), "comparable_delta_rr_pairs": delta_pairs,
            "reference_delta_rr_comparable_coverage": _ratio(len(delta_pairs), dr),
            "detected_delta_rr_comparable_coverage": _ratio(len(delta_pairs), dd),
            "delta_rr_errors": _errors(delta_signed),
            "error_scope": "conditional_on_consecutive_matched_endpoints_in_both_original_sequences",
            **_errors(signed)}


def validate_window_evaluation(qrs, rr, *, expected_identity=None):
    """Valida una pareja completa antes de cualquier dictamen o agregación.

    Devuelve el sello validado. Toda imposibilidad es ValueError técnico;
    no calcula el gate ni ejecuta nuevamente matching o detección.
    """
    qrs, rr = _mapping(qrs, "qrs"), _mapping(rr, "rr")
    try:
        qc = {key: _integer(qrs[key], "qrs." + key) for key in QRS_COUNT_FIELDS}
        rc = {key: _integer(rr[key], "rr." + key) for key in RR_COUNT_FIELDS}
        tp, fp, fn = (qc[key] for key in ("TP", "FP", "FN"))
        if tp + fn != qc["reference_count"] or tp + fp != qc["detected_count"]:
            raise ValueError("qrs: TP+FN=nref y TP+FP=ndet requeridos.")
        for side in ("reference", "detected"):
            count = qc[side + "_count"]
            if rc[side + "_rr_count"] != max(count - 1, 0):
                raise ValueError("rr: conteo RR incompatible por ventana.")
            if rc[side + "_delta_rr_count"] != max(count - 2, 0):
                raise ValueError("rr: conteo delta RR incompatible por ventana.")
        if rc["comparable_count"] > min(rc["reference_rr_count"], rc["detected_rr_count"]):
            raise ValueError("rr: Q excede min(Rref,Rauto).")
        if rc["comparable_delta_rr_count"] > min(rc["reference_delta_rr_count"], rc["detected_delta_rr_count"]):
            raise ValueError("rr: H excede min(Dref,Dauto).")
        for result, names in (
                (qrs, ("Se", "PPV", "F1", "matched_reference_coverage", "matched_detected_coverage")),
                (rr, ("reference_comparable_coverage", "detected_comparable_coverage",
                      "reference_delta_rr_comparable_coverage", "detected_delta_rr_comparable_coverage"))):
            for name in names:
                value = result[name]
                if value is not None and (not _finite_real(value) or not 0 <= value <= 1):
                    raise ValueError(f"{name}: cobertura/métrica fuera de [0,1].")
        identity = _validate_identity(qrs["evaluation_identity"], "qrs.evaluation_identity")
        other_identity = _validate_identity(rr["evaluation_identity"], "rr.evaluation_identity")
        if identity != other_identity:
            raise ValueError("QRS/RR: IDs/configuración/ventana o snapshots desalineados.")
        if expected_identity is not None:
            expected = _validate_identity(expected_identity, "expected_identity", complete=False)
            _verify(identity, expected, "evaluation_identity")
        reference = _peaks(qrs["reference_peaks"], "qrs.reference_peaks")
        detected = _peaks(qrs["detected_peaks"], "qrs.detected_peaks")
        _verify(rr["reference_peaks"], reference, "rr.reference_peaks")
        _verify(rr["detected_peaks"], detected, "rr.detected_peaks")
        _verify(identity, {"reference_peaks_sha256": _digest(reference),
                           "detected_peaks_sha256": _digest(detected)}, "evaluation_identity")
        _verify(qc, {"reference_count": len(reference), "detected_count": len(detected)}, "qrs")
        matches = _matches(qrs["matches"], reference, detected)
        _verify(tp, len(matches), "qrs.TP")
        matched_ref, matched_det = {r for r, _ in matches}, {d for _, d in matches}
        policy = matcher_contract()
        _verify(qrs, {"fs_hz": FS, "matching_method": policy["id"], "matching_version": policy["version"],
                      "window_width_samples": MATCH_WIDTH, "tolerance_operator": "abs(diff)<36",
                      "Se": _ratio(tp, tp + fn), "PPV": _ratio(tp, tp + fp),
                      "F1": _ratio(2 * tp, 2 * tp + fp + fn),
                      "unmatched_reference_indices": [i for i in range(len(reference)) if i not in matched_ref],
                      "unmatched_detected_indices": [i for i in range(len(detected)) if i not in matched_det],
                      "matched_reference_coverage": _ratio(tp, len(reference)),
                      "matched_detected_coverage": _ratio(tp, len(detected)),
                      **_errors([detected[d] - reference[r] for r, d in matches])}, "qrs")
        _verify(rr, _rr_expected(reference, detected, matches), "rr")
        return identity
    except KeyError as error:
        raise ValueError(f"Evaluación completa: campo requerido ausente {error.args[0]}.") from error
