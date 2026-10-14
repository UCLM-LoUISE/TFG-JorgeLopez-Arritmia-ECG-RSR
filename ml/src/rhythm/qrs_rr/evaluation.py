"""#121: evaluación de eventos QRS/RR; nunca lee ECG ni abre anotaciones.

Cada llamada corresponde a una única ventana de 3.600 muestras de un único
registro. Las referencias evalúan salidas ya persistidas: no producen G1.
Adenda propuesta: matcher local ordenado, tolerancia estricta de 36 muestras.
No usa ni repara la heurística WFDB; XQRS 4.3.1 conserva su identidad.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from numbers import Integral, Real

import numpy as np
import wfdb
from .matching import match_events, matcher_contract
from .validation import evaluation_identity


FS = 360
WINDOW_SAMPLES = 3600
MATCH_WIDTH = 36
WFDB_VERSION = "4.3.1"
QUANTILES = {"p05": .05, "p25": .25, "p50": .5, "p75": .75, "p95": .95}
ANNOTATION_SOURCES = [
    "https://physionet.org/physiotools/wpg/wpg_36.htm",
    "https://physionet.org/static/lightwave/doc/annotations.html",
    "wfdb 4.3.1: wfdb.io.annotation.ann_label_table",
]

# Codes 15 and 17 have no standard symbol in the installed WFDB table.
# LEARN/? is a beat not classified during learning, not a non-beat marker.
_LABELS = [
    (0, " ", False, "Not an actual annotation", "not_an_annotation"),
    (1, "N", True, "Normal beat", "beat"),
    (2, "L", True, "Left bundle branch block beat", "beat"),
    (3, "R", True, "Right bundle branch block beat", "beat"),
    (4, "a", True, "Aberrated atrial premature beat", "beat"),
    (5, "V", True, "Premature ventricular contraction", "beat"),
    (6, "F", True, "Fusion of ventricular and normal beat", "beat"),
    (7, "J", True, "Nodal (junctional) premature beat", "beat"),
    (8, "A", True, "Atrial premature contraction", "beat"),
    (9, "S", True, "Premature or ectopic supraventricular beat", "beat"),
    (10, "E", True, "Ventricular escape beat", "beat"),
    (11, "j", True, "Nodal (junctional) escape beat", "beat"),
    (12, "/", True, "Paced beat", "beat"),
    (13, "Q", True, "Unclassifiable beat", "unclassifiable_beat_included"),
    (14, "~", False, "Signal quality change", "signal_quality_marker"),
    (16, "|", False, "Isolated QRS-like artifact", "artifact_not_a_beat"),
    (18, "s", False, "ST change", "non_beat_change"),
    (19, "T", False, "T-wave change", "non_beat_change"),
    (20, "*", False, "Systole", "non_beat_measurement"),
    (21, "D", False, "Diastole", "non_beat_measurement"),
    (22, '"', False, "Comment annotation", "comment"),
    (23, "=", False, "Measurement annotation", "measurement"),
    (24, "p", False, "P-wave peak", "non_qrs_wave"),
    (25, "B", True, "Left or right bundle branch block", "beat"),
    (26, "^", False, "Non-conducted pacer spike", "non_conducted_spike"),
    (27, "t", False, "T-wave peak", "non_qrs_wave"),
    (28, "+", False, "Rhythm change", "rhythm_annotation_not_beat"),
    (29, "u", False, "U-wave peak", "non_qrs_wave"),
    (30, "?", True, "Learning", "beat_unclassified_during_learning"),
    (31, "!", False, "Ventricular flutter wave", "flutter_wave_not_individual_qrs"),
    (32, "[", False, "Start of ventricular flutter/fibrillation", "episode_boundary"),
    (33, "]", False, "End of ventricular flutter/fibrillation", "episode_boundary"),
    (34, "e", True, "Atrial escape beat", "beat"),
    (35, "n", True, "Supraventricular escape beat", "beat"),
    (36, "@", False, "Link to external data (aux_note contains URL)", "external_link"),
    (37, "x", False, "Non-conducted P-wave (blocked APB)", "non_conducted_p_wave"),
    (38, "f", True, "Fusion of paced and normal beat", "beat"),
    (39, "(", False, "Waveform onset", "waveform_boundary"),
    (40, ")", False, "Waveform end", "waveform_boundary"),
    (41, "r", True, "R-on-T premature ventricular contraction", "beat"),
]


def reference_mapping() -> list[dict]:
    """Tabla completa estándar instalada; las extensiones desconocidas bloquean."""
    return [{"code": code, "symbol": symbol, "include": include,
             "description": description, "reason": reason,
             "sources": list(ANNOTATION_SOURCES)}
            for code, symbol, include, description, reason in _LABELS]


def _check_version() -> None:
    if wfdb.__version__ != WFDB_VERSION:
        raise ValueError(f"Se requiere WFDB {WFDB_VERSION}; instalado {wfdb.__version__}.")


def validate_reference_mapping(mapping=None) -> list[dict]:
    """Verifica versión, tabla instalada y mapping congelado, sin leer datos."""
    from wfdb.io.annotation import ann_label_table

    _check_version()
    expected = reference_mapping()
    installed = [(int(row.label_store), row.symbol, row.description)
                 for row in ann_label_table.itertuples()]
    frozen = [(row["code"], row["symbol"], row["description"]) for row in expected]
    if installed != frozen:
        raise ValueError("La tabla estándar WFDB no coincide con el mapping #121.")
    if mapping is not None and mapping != expected:
        raise ValueError("El mapping de referencia difiere del preregistrado.")
    return expected


class UnknownReferenceSymbol(ValueError):
    """Referencia no evaluable; conserva símbolos/índices para el informe."""

    def __init__(self, unknown_annotations):
        self.unknown_annotations = deepcopy(unknown_annotations)
        super().__init__(f"UNKNOWN_REFERENCE_SYMBOL: {unknown_annotations!r}")


def _integer(value, name: str, *, minimum=0) -> int:
    if not isinstance(value, Integral) or isinstance(value, (bool, np.bool_)) or value < minimum:
        raise ValueError(f"{name}: se requiere entero >= {minimum}.")
    return int(value)


def _integers(values, name: str) -> list[int]:
    if isinstance(values, (str, bytes, bytearray, dict, set, frozenset)) or (isinstance(values, np.ndarray) and values.ndim != 1):
        raise ValueError(f"{name}: se requiere secuencia 1D de enteros.")
    try:
        return [_integer(value, name) for value in values]
    except TypeError as error:
        raise ValueError(f"{name}: se requiere secuencia 1D de enteros.") from error


def validate_peaks(peaks, name="peaks") -> np.ndarray:
    """Picos locales válidos; nunca ordena, deduplica ni recorta."""
    values = _integers(peaks, name)
    if any(value >= WINDOW_SAMPLES for value in values):
        raise ValueError(f"{name}: coordenadas locales fuera de [0, 3600).")
    if any(right <= left for left, right in zip(values, values[1:])):
        raise ValueError(f"{name}: picos deben ser estrictamente crecientes y únicos.")
    return np.asarray(values, dtype=np.int64)


def filter_reference_annotations(samples, symbols, *, start_sample, end_sample,
                                 sample_origin=0, annotation_record_id=None,
                                 expected_record_id=None) -> dict:
    """Filtra anotaciones ya autorizadas por tiempo y símbolo, sin abrir .atr.

    ``sample_origin=0`` para ``rdann(..., shift_samps=False)``. Si se usó
    ``shift_samps=True``, el origen es el ``sampfrom`` realmente leído.
    ``rdann.apply_range`` usa un límite superior inclusivo en 4.3.1; aquí se
    aplica siempre [start, end), incluyendo el primer beat si corresponde.
    Anotaciones no beat pueden compartir muestra. Beats duplicados bloquean.
    """
    start = _integer(start_sample, "start_sample")
    end = _integer(end_sample, "end_sample")
    origin = _integer(sample_origin, "sample_origin")
    if end - start != WINDOW_SAMPLES:
        raise ValueError("La ventana de referencia debe tener 3.600 muestras.")
    if (annotation_record_id is None) != (expected_record_id is None):
        raise ValueError("Se requieren ambas identidades de registro o ninguna.")
    if annotation_record_id != expected_record_id:
        raise ValueError("Referencia de otro registro; compartir grupo no comparte reloj.")
    times = _integers(samples, "annotation_samples")
    if isinstance(symbols, (str, bytes)):
        raise ValueError("symbols debe ser una secuencia alineada.")
    labels = list(symbols)
    if len(times) != len(labels) or any(not isinstance(s, str) for s in labels):
        raise ValueError("Símbolos y muestras deben estar alineados y ser textuales.")
    if any(right < left for left, right in zip(times, times[1:])):
        raise ValueError("Anotaciones desordenadas; no se reparan silenciosamente.")
    mapping = {row["symbol"]: row for row in validate_reference_mapping()}
    inside = [i for i, sample in enumerate(times) if start <= sample + origin < end]
    unknown = [{"index": i, "sample": times[i] + origin, "symbol": labels[i]}
               for i in inside if labels[i] not in mapping]
    if unknown:
        raise UnknownReferenceSymbol(unknown)
    included = [i for i in inside if mapping[labels[i]]["include"]]
    peaks = [times[i] + origin - start for i in included]
    validate_peaks(peaks, "reference_peaks")
    excluded = Counter(labels[i] for i in inside if not mapping[labels[i]]["include"])
    return {"peaks": peaks, "included_annotation_indices": included,
            "excluded_nonbeat_by_symbol": dict(sorted(excluded.items())),
            "outside_window_count": len(times) - len(inside),
            "annotation_count_in_window": len(inside),
            "unknown_annotations": [], "record_id": annotation_record_id,
            "start_sample": start, "end_sample": end, "sample_origin": origin}


def _check_fs(fs):
    if not isinstance(fs, Real) or isinstance(fs, (bool, np.bool_)) or fs != FS:
        raise ValueError("La evaluación preregistrada requiere fs=360 Hz.")


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _summary(values) -> dict:
    array = np.asarray(values, dtype=np.float64)
    result = {"count": len(array), "quantile_method": "linear", "std_ddof": 0}
    names = ["mean", "std", "min", *QUANTILES, "max"]
    if not len(array):
        return dict(result, **{name: None for name in names})
    result.update(mean=float(np.mean(array)), std=float(np.std(array, ddof=0)),
                  min=float(np.min(array)), max=float(np.max(array)))
    result.update({name: float(np.quantile(array, q, method="linear"))
                   for name, q in QUANTILES.items()})
    return result


def _errors(signed_samples) -> dict:
    samples = [int(value) for value in signed_samples]
    seconds = [value / FS for value in samples]
    absolute_samples = [abs(value) for value in samples]
    absolute_seconds = [abs(value) for value in seconds]
    vectors = {"signed_errors_samples": samples, "signed_errors_seconds": seconds,
               "absolute_errors_samples": absolute_samples,
               "absolute_errors_seconds": absolute_seconds}
    return dict(vectors, error_summary={name: _summary(values) for name, values in vectors.items()})


def _metrics(tp, fp, fn) -> dict:
    return {"TP": tp, "FP": fp, "FN": fn, "reference_count": tp + fn,
            "detected_count": tp + fp, "Se": _ratio(tp, tp + fn),
            "PPV": _ratio(tp, tp + fp), "F1": _ratio(2 * tp, 2 * tp + fp + fn)}


def _validate_matches(matches, reference, detected) -> list[list[int]]:
    pairs = []
    for pair in matches:
        if not isinstance(pair, (list, tuple, np.ndarray)) or len(pair) != 2:
            raise ValueError("Cada pareja debe contener índices [referencia, detección].")
        ri, di = (_integer(value, "match_index") for value in pair)
        if ri >= len(reference) or di >= len(detected):
            raise ValueError("Índice de pareja fuera de la secuencia original.")
        if abs(int(detected[di]) - int(reference[ri])) >= MATCH_WIDTH:
            raise ValueError("Pareja fuera de la tolerancia estricta abs(diff)<36.")
        if pairs and (ri <= pairs[-1][0] or di <= pairs[-1][1]):
            raise ValueError("Matching reutiliza picos o viola el orden uno a uno.")
        pairs.append([ri, di])
    return pairs


def evaluate_qrs(reference_peaks, detected_peaks, fs=FS, *, window_identity=None) -> dict:
    """Adenda local propuesta: cardinalidad, error absoluto y desempate por índices.

    El matcher no detecta eventos ni usa anotaciones para modificar XQRS. El
    resultado lleva snapshots e identidad por ventana para validar QRS/RR.
    Una campaña real debe aportar window_identity explícita, no la de fixture.
    """
    _check_fs(fs)
    reference = validate_peaks(reference_peaks, "reference_peaks")
    detected = validate_peaks(detected_peaks, "detected_peaks")
    pairs = match_events(reference, detected)
    policy = matcher_contract()
    identity = evaluation_identity(reference, detected, window_identity)
    matched_ref = {ri for ri, _ in pairs}
    matched_det = {di for _, di in pairs}
    tp = len(pairs)
    return dict(_metrics(tp, len(detected) - tp, len(reference) - tp),
                fs_hz=FS, matching_method=policy["id"], matching_version=policy["version"],
                evaluation_identity=identity, reference_peaks=reference.tolist(),
                detected_peaks=detected.tolist(),
                window_width_samples=MATCH_WIDTH, tolerance_operator="abs(diff)<36",
                matches=pairs,
                unmatched_reference_indices=[i for i in range(len(reference)) if i not in matched_ref],
                unmatched_detected_indices=[i for i in range(len(detected)) if i not in matched_det],
                matched_reference_coverage=_ratio(tp, len(reference)),
                matched_detected_coverage=_ratio(tp, len(detected)),
                **_errors([detected[di] - reference[ri] for ri, di in pairs]))


def evaluate_rr(reference_peaks, detected_peaks, matches, fs=FS, *, window_identity=None) -> dict:
    """Compara RR solo con extremos consecutivos en ambas secuencias originales.

    Los bloques entre parejas de matches consecutivas particionan los RR con
    extremos emparejados. RR anteriores/posteriores quedan sin extremos; no
    se completan con otra ventana/registro. Eventos y RR afectados difieren.
    """
    _check_fs(fs)
    reference = validate_peaks(reference_peaks, "reference_peaks")
    detected = validate_peaks(detected_peaks, "detected_peaks")
    pairs = _validate_matches(matches, reference, detected)
    comparable, blocks, signed, relative_absolute = [], [], [], []
    affected = {kind: {"events": 0, "reference_intervals": 0, "detected_intervals": 0}
                for kind in ("comparable", "split", "merge", "complex")}
    covered_ref, covered_det = set(), set()
    for (r0, d0), (r1, d1) in zip(pairs, pairs[1:]):
        nr, nd = r1 - r0, d1 - d0
        kind = ("comparable" if nr == nd == 1 else "split" if nr == 1
                else "merge" if nd == 1 else "complex")
        ref_indices, det_indices = list(range(r0, r1)), list(range(d0, d1))
        covered_ref.update(ref_indices)
        covered_det.update(det_indices)
        counts = affected[kind]
        counts["events"] += 1
        counts["reference_intervals"] += nr
        counts["detected_intervals"] += nd
        block = {"kind": kind, "left_match": [r0, d0], "right_match": [r1, d1],
                 "reference_interval_indices": ref_indices, "detected_interval_indices": det_indices}
        blocks.append(block)
        if kind == "comparable":
            ref_rr = int(reference[r1] - reference[r0])
            det_rr = int(detected[d1] - detected[d0])
            error = det_rr - ref_rr
            signed.append(error)
            relative_absolute.append(abs(error) / ref_rr)
            comparable.append(dict(block, reference_rr_seconds=ref_rr / FS,
                                   detected_rr_seconds=det_rr / FS,
                                   signed_error_seconds=error / FS,
                                   relative_absolute_error=abs(error) / ref_rr))
    n_ref, n_det = max(0, len(reference) - 1), max(0, len(detected) - 1)
    unmatched_ref = [i for i in range(n_ref) if i not in covered_ref]
    unmatched_det = [i for i in range(n_det) if i not in covered_det]
    # Dos RR comparables solo forman un ΔRR comparable si comparten el pico
    # central original en ambas secuencias. No se salta un split/merge/gap.
    delta_pairs, delta_signed = [], []
    for left, right in zip(comparable, comparable[1:]):
        if left["right_match"] != right["left_match"]:
            continue
        r0, d0 = left["left_match"]
        r1, d1 = left["right_match"]
        r2, d2 = right["right_match"]
        ref_delta = int(reference[r2] - 2 * reference[r1] + reference[r0])
        det_delta = int(detected[d2] - 2 * detected[d1] + detected[d0])
        error = det_delta - ref_delta
        delta_signed.append(error)
        delta_pairs.append({"reference_peak_indices": [r0, r1, r2],
                            "detected_peak_indices": [d0, d1, d2],
                            "reference_delta_rr_seconds": ref_delta / FS,
                            "detected_delta_rr_seconds": det_delta / FS,
                            "signed_error_seconds": error / FS})
    n_delta_ref, n_delta_det = max(0, len(reference) - 2), max(0, len(detected) - 2)
    return {"fs_hz": FS, "evaluation_identity": evaluation_identity(reference, detected, window_identity),
            "reference_peaks": reference.tolist(), "detected_peaks": detected.tolist(), "matches": pairs,
            "reference_rr_count": n_ref, "detected_rr_count": n_det,
            "comparable_count": len(comparable), "comparable_pairs": comparable,
            "blocks": blocks, "interval_accounting": affected,
            "reference_comparable_coverage": _ratio(len(comparable), n_ref),
            "detected_comparable_coverage": _ratio(len(comparable), n_det),
            "unmatched_endpoint_reference_interval_indices": unmatched_ref,
            "unmatched_endpoint_detected_interval_indices": unmatched_det,
            "unmatched_endpoint_reference_interval_count": len(unmatched_ref),
            "unmatched_endpoint_detected_interval_count": len(unmatched_det),
            "noncomparable_reference_rr_count": n_ref - len(comparable),
            "noncomparable_detected_rr_count": n_det - len(comparable),
            "relative_absolute_errors": relative_absolute,
            "relative_absolute_error_summary": _summary(relative_absolute),
            "relative_error_definition": "abs(detected_rr-reference_rr)/reference_rr; dimensionless",
            "reference_delta_rr_count": n_delta_ref, "detected_delta_rr_count": n_delta_det,
            "comparable_delta_rr_count": len(delta_pairs), "comparable_delta_rr_pairs": delta_pairs,
            "reference_delta_rr_comparable_coverage": _ratio(len(delta_pairs), n_delta_ref),
            "detected_delta_rr_comparable_coverage": _ratio(len(delta_pairs), n_delta_det),
            "delta_rr_errors": _errors(delta_signed),
            "error_scope": "conditional_on_consecutive_matched_endpoints_in_both_original_sequences",
            **_errors(signed)}


def aggregate_qrs_evaluations(rows) -> dict:
    """Agrega conteos por ventana, split/grupo/clase y sus cruces, sin relojes comunes.

    Filas: window_id, split, group_id, rhythm_class (0/1), qrs (o None si
    falló), fallback_used (bool/None opcional). Una fila fallida se conserva;
    los conteos describen el subconjunto evaluado y el gate queda incompleto.
    No convierte fallos de ejecución en falsas detecciones vacías.
    """
    records = list(rows)
    ids = [row["window_id"] for row in records]
    if len(ids) != len(set(ids)):
        raise ValueError("window_id duplicado en agregación.")
    for row in records:
        if (row["split"] not in ("train", "validation")
                or not isinstance(row["group_id"], str) or not row["group_id"]
                or type(row["rhythm_class"]) is not int or row["rhythm_class"] not in (0, 1)):
            raise ValueError("Metadata de agregación incompatible con desarrollo N/AFIB.")

    def summary(selected):
        evaluated = [row["qrs"] for row in selected if row["qrs"] is not None]
        tp, fp, fn = (sum(result[name] for result in evaluated) for name in ("TP", "FP", "FN"))
        return dict(_metrics(tp, fp, fn), window_count=len(selected),
                    evaluated_window_count=len(evaluated), failed_window_count=len(selected) - len(evaluated),
                    complete=len(evaluated) == len(selected),
                    count_scope="evaluated_windows_only; failures_remain_in_window_denominator",
                    no_detections_window_count=sum(result["detected_count"] == 0 for result in evaluated),
                    fallback_window_count=sum(row.get("fallback_used") is True for row in selected),
                    fallback_unknown_window_count=sum(row.get("fallback_used") is None for row in selected),
                    **_errors([error for result in evaluated for error in result["signed_errors_samples"]]))

    def grouped(fields):
        groups = {}
        for row in records:
            key = tuple(str(row[field]) for field in fields)
            groups.setdefault(key, []).append(row)
        return [{"stratum": dict(zip(fields, key)), **summary(selected)}
                for key, selected in sorted(groups.items())]

    return {"overall": summary(records), "by_split": grouped(["split"]),
            "by_group": grouped(["group_id"]), "by_class": grouped(["rhythm_class"]),
            "by_split_group_class": grouped(["split", "group_id", "rhythm_class"])}
