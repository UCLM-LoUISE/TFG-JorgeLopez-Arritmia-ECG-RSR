"""#121: matching, métricas QRS/RR y validación independiente de resultados.

Solo procesa picos y metadata ya disponibles, nunca abre señales o referencias.
Cada evaluación conserva una ventana semiabierta de un único registro. Las
secciones del evaluador y del validador mantienen cálculos independientes: el
validador escalar no llama a evaluate_qrs/evaluate_rr ni reutiliza sus resúmenes.
El contrato del matcher conserva su identificador histórico, no una ruta nueva.
WFDB se importa únicamente al comprobar el mapping, nunca para el matching.
"""
from __future__ import annotations

from array import array
from collections import Counter
from collections.abc import Mapping
from copy import deepcopy
import hashlib
import json
import math
from numbers import Integral, Real

import numpy as np

# Matching ordenado y uno a uno

MATCHER_ID = "issue121_ordered_event_matching"
MATCHER_VERSION = "1.0.0"
WINDOW_SAMPLES = 3600
MATCH_WIDTH = 36
MAX_DP_CELLS = 1_000_000


def matcher_contract() -> dict:
    """Return a fresh, explicit description of the executable policy/limits."""
    count_bytes = array("H").itemsize
    error_bytes = array("L").itemsize
    return {
        "id": MATCHER_ID,
        "version": MATCHER_VERSION,
        "implementation": "qrs_event_matching.match_events",
        "scope": "already_detected_events_in_one_window; no_detector_no_io",
        "input": {
            "indices": "integral_non_boolean",
            "order": "strictly_increasing_unique",
            "domain": "0<=peak<3600",
            "window_samples": WINDOW_SAMPLES,
            "normalization": "none; reject_without_sort_crop_shift_or_deduplication",
        },
        "tolerance": {"absolute_difference_samples": MATCH_WIDTH,
                      "operator": "strict_less_than"},
        "one_to_one_required": True,
        "order_required": True,
        "objectives_in_order": [
            "maximize_pair_count",
            "minimize_total_absolute_error_samples",
            "lexicographically_smallest_list_of_reference_detection_index_pairs",
        ],
        "output": "list_of_[reference_index,detected_index]_in_original_sequences",
        "empty_input": "empty_pair_list; metric_NA_policy_belongs_to_evaluator",
        "algorithm": "suffix_dynamic_programming_then_lexicographic_reconstruction",
        "resources": {
            "maximum_dp_cells_including_boundaries": MAX_DP_CELLS,
            "cell_count": "(reference_count+1)*(detected_count+1)",
            "count_storage": "array_unsigned_short",
            "total_error_storage": "array_unsigned_long",
            "score_bytes_per_cell": count_bytes + error_bytes,
            "maximum_score_array_bytes": MAX_DP_CELLS * (count_bytes + error_bytes),
            "complexity": "O(n*m+n+m)_time; O((n+1)*(m+1)+n+m)_space",
            "overflow_policy": "ValueError_before_DP_allocation; no_fallback_no_dropped_events",
            "rationale": (
                "One million cells bounds both Python DP work and two compact score arrays. "
                "It admits 999 peaks per side without a physiological sparsity assumption; "
                "larger products are technical errors requiring review, never exclusions. "
                "At most 3600 pairs and 35 samples per pair fit the unsigned score types."
            ),
        },
    }


def _matching_validated_peaks(peaks, name: str) -> list[int]:
    """Copy integral coordinates, rejecting malformed inputs without coercion."""
    if (isinstance(peaks, (str, bytes, bytearray, dict, set, frozenset))
            or getattr(peaks, "ndim", 1) != 1):
        raise ValueError(f"{name}: expected a one-dimensional ordered integer sequence.")
    try:
        iterator = iter(peaks)
    except TypeError as error:
        raise ValueError(f"{name}: expected a one-dimensional ordered integer sequence.") from error
    result = []
    for value in iterator:
        # numpy integers implement Integral; numpy booleans do not. No numpy
        # dependency or float/string/bool-to-integer coercion is needed here.
        if not isinstance(value, Integral) or isinstance(value, bool):
            raise ValueError(f"{name}: peaks must be non-boolean integers.")
        integer = int(value)
        if not 0 <= integer < WINDOW_SAMPLES:
            raise ValueError(f"{name}: peak outside [0, 3600).")
        if result and integer <= result[-1]:
            raise ValueError(f"{name}: peaks must be unique and strictly increasing.")
        result.append(integer)
    return result


def match_events(reference_peaks, detected_peaks) -> list[list[int]]:
    """Maximize ordered one-to-one matches, then minimize error and pair list.

    A suffix DP stores only the first two objectives. Every matching either
    skips a reference, skips a detection, or pairs both current events and
    continues strictly after them, so those three alternatives are exhaustive.

    Reconstruction scans candidate first pairs in (reference, detection)
    lexicographic order and takes the first that can attain the DP optimum.
    Repeating on its suffix proves the final full-list tie break. Each scanned
    reference row is consumed once, so reconstruction also costs O(n*m).

    Resource overflow is a technical ValueError before DP allocation. Inputs
    are validated even when the other side is empty. Neither side is mutated.
    """
    reference = _matching_validated_peaks(reference_peaks, "reference_peaks")
    detected = _matching_validated_peaks(detected_peaks, "detected_peaks")
    n, m = len(reference), len(detected)
    stride = m + 1
    cells = (n + 1) * stride
    if cells > MAX_DP_CELLS:
        raise ValueError(
            f"MATCHER_RESOURCE_LIMIT: {cells} DP cells exceed {MAX_DP_CELLS}; "
            "events have not been dropped or repaired.")
    if not n or not m:
        return []

    # H has at least 16 bits and L at least 32 bits. Domain/tolerance bound
    # counts by 3600 and total absolute error by 3600*35=126000.
    counts = array("H", [0]) * cells
    errors = array("L", [0]) * cells
    for ri in range(n - 1, -1, -1):
        row = ri * stride
        next_row = row + stride
        for di in range(m - 1, -1, -1):
            position = row + di
            down, right = next_row + di, position + 1
            best_count, best_error = counts[down], errors[down]
            if (counts[right] > best_count
                    or (counts[right] == best_count and errors[right] < best_error)):
                best_count, best_error = counts[right], errors[right]
            distance = abs(reference[ri] - detected[di])
            if distance < MATCH_WIDTH:
                diagonal = next_row + di + 1
                pair_count = 1 + counts[diagonal]
                pair_error = distance + errors[diagonal]
                if (pair_count > best_count
                        or (pair_count == best_count and pair_error < best_error)):
                    best_count, best_error = pair_count, pair_error
            counts[position], errors[position] = best_count, best_error

    pairs = []
    remaining_count, remaining_error = counts[0], errors[0]
    start_ref = start_det = 0
    while remaining_count:
        chosen = None
        for ri in range(start_ref, n):
            for di in range(start_det, m):
                distance = abs(reference[ri] - detected[di])
                suffix = (ri + 1) * stride + di + 1
                if (distance < MATCH_WIDTH
                        and 1 + counts[suffix] == remaining_count
                        and distance + errors[suffix] == remaining_error):
                    chosen = [ri, di]
                    break
            if chosen is not None:
                break
        if chosen is None:  # Internal invariant, not a recoverable data case.
            raise RuntimeError("No reconstruction attains the event matching DP optimum.")
        ri, di = chosen
        pairs.append(chosen)
        remaining_count -= 1
        remaining_error -= abs(reference[ri] - detected[di])
        start_ref, start_det = ri + 1, di + 1
    return pairs


# Evaluación de eventos e intervalos

FS = 360
WFDB_VERSION = "4.3.1"
QUANTILES = {"p05": .05, "p25": .25, "p50": .5, "p75": .75, "p95": .95}
ANNOTATION_SOURCES = [
    "https://physionet.org/physiotools/wpg/wpg_36.htm",
    "https://physionet.org/static/lightwave/doc/annotations.html",
    "wfdb 4.3.1: wfdb.io.annotation.ann_label_table",
]

# Codes 15 and 17 have no standard symbol in the installed WFDB table.
# LEARN/? is a beat not classified during learning, not a non-beat marker.
_evaluation_LABELS = [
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
            for code, symbol, include, description, reason in _evaluation_LABELS]


def _evaluation_check_version() -> None:
    import wfdb

    if wfdb.__version__ != WFDB_VERSION:
        raise ValueError(f"Se requiere WFDB {WFDB_VERSION}; instalado {wfdb.__version__}.")


def validate_reference_mapping(mapping=None) -> list[dict]:
    """Verifica versión, tabla instalada y mapping congelado, sin leer datos."""
    from wfdb.io.annotation import ann_label_table

    _evaluation_check_version()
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


def _evaluation_integer(value, name: str, *, minimum=0) -> int:
    if not isinstance(value, Integral) or isinstance(value, (bool, np.bool_)) or value < minimum:
        raise ValueError(f"{name}: se requiere entero >= {minimum}.")
    return int(value)


def _evaluation_integers(values, name: str) -> list[int]:
    if isinstance(values, (str, bytes, bytearray, dict, set, frozenset)) or (isinstance(values, np.ndarray) and values.ndim != 1):
        raise ValueError(f"{name}: se requiere secuencia 1D de enteros.")
    try:
        return [_evaluation_integer(value, name) for value in values]
    except TypeError as error:
        raise ValueError(f"{name}: se requiere secuencia 1D de enteros.") from error


def validate_peaks(peaks, name="peaks") -> np.ndarray:
    """Picos locales válidos; nunca ordena, deduplica ni recorta."""
    values = _evaluation_integers(peaks, name)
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
    start = _evaluation_integer(start_sample, "start_sample")
    end = _evaluation_integer(end_sample, "end_sample")
    origin = _evaluation_integer(sample_origin, "sample_origin")
    if end - start != WINDOW_SAMPLES:
        raise ValueError("La ventana de referencia debe tener 3.600 muestras.")
    if (annotation_record_id is None) != (expected_record_id is None):
        raise ValueError("Se requieren ambas identidades de registro o ninguna.")
    if annotation_record_id != expected_record_id:
        raise ValueError("Referencia de otro registro; compartir grupo no comparte reloj.")
    times = _evaluation_integers(samples, "annotation_samples")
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


def _evaluation_check_fs(fs):
    if not isinstance(fs, Real) or isinstance(fs, (bool, np.bool_)) or fs != FS:
        raise ValueError("La evaluación preregistrada requiere fs=360 Hz.")


def _evaluation_ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _evaluation_summary(values) -> dict:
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


def _evaluation_errors(signed_samples) -> dict:
    samples = [int(value) for value in signed_samples]
    seconds = [value / FS for value in samples]
    absolute_samples = [abs(value) for value in samples]
    absolute_seconds = [abs(value) for value in seconds]
    vectors = {"signed_errors_samples": samples, "signed_errors_seconds": seconds,
               "absolute_errors_samples": absolute_samples,
               "absolute_errors_seconds": absolute_seconds}
    return dict(vectors, error_summary={name: _evaluation_summary(values) for name, values in vectors.items()})


def _evaluation_metrics(tp, fp, fn) -> dict:
    return {"TP": tp, "FP": fp, "FN": fn, "reference_count": tp + fn,
            "detected_count": tp + fp, "Se": _evaluation_ratio(tp, tp + fn),
            "PPV": _evaluation_ratio(tp, tp + fp), "F1": _evaluation_ratio(2 * tp, 2 * tp + fp + fn)}


def _evaluation_validate_matches(matches, reference, detected) -> list[list[int]]:
    pairs = []
    for pair in matches:
        if not isinstance(pair, (list, tuple, np.ndarray)) or len(pair) != 2:
            raise ValueError("Cada pareja debe contener índices [referencia, detección].")
        ri, di = (_evaluation_integer(value, "match_index") for value in pair)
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
    _evaluation_check_fs(fs)
    reference = validate_peaks(reference_peaks, "reference_peaks")
    detected = validate_peaks(detected_peaks, "detected_peaks")
    pairs = match_events(reference, detected)
    policy = matcher_contract()
    identity = evaluation_identity(reference, detected, window_identity)
    matched_ref = {ri for ri, _ in pairs}
    matched_det = {di for _, di in pairs}
    tp = len(pairs)
    return dict(_evaluation_metrics(tp, len(detected) - tp, len(reference) - tp),
                fs_hz=FS, matching_method=policy["id"], matching_version=policy["version"],
                evaluation_identity=identity, reference_peaks=reference.tolist(),
                detected_peaks=detected.tolist(),
                window_width_samples=MATCH_WIDTH, tolerance_operator="abs(diff)<36",
                matches=pairs,
                unmatched_reference_indices=[i for i in range(len(reference)) if i not in matched_ref],
                unmatched_detected_indices=[i for i in range(len(detected)) if i not in matched_det],
                matched_reference_coverage=_evaluation_ratio(tp, len(reference)),
                matched_detected_coverage=_evaluation_ratio(tp, len(detected)),
                **_evaluation_errors([detected[di] - reference[ri] for ri, di in pairs]))


def evaluate_rr(reference_peaks, detected_peaks, matches, fs=FS, *, window_identity=None) -> dict:
    """Compara RR solo con extremos consecutivos en ambas secuencias originales.

    Los bloques entre parejas de matches consecutivas particionan los RR con
    extremos emparejados. RR anteriores/posteriores quedan sin extremos; no
    se completan con otra ventana/registro. Eventos y RR afectados difieren.
    """
    _evaluation_check_fs(fs)
    reference = validate_peaks(reference_peaks, "reference_peaks")
    detected = validate_peaks(detected_peaks, "detected_peaks")
    pairs = _evaluation_validate_matches(matches, reference, detected)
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
            "reference_comparable_coverage": _evaluation_ratio(len(comparable), n_ref),
            "detected_comparable_coverage": _evaluation_ratio(len(comparable), n_det),
            "unmatched_endpoint_reference_interval_indices": unmatched_ref,
            "unmatched_endpoint_detected_interval_indices": unmatched_det,
            "unmatched_endpoint_reference_interval_count": len(unmatched_ref),
            "unmatched_endpoint_detected_interval_count": len(unmatched_det),
            "noncomparable_reference_rr_count": n_ref - len(comparable),
            "noncomparable_detected_rr_count": n_det - len(comparable),
            "relative_absolute_errors": relative_absolute,
            "relative_absolute_error_summary": _evaluation_summary(relative_absolute),
            "relative_error_definition": "abs(detected_rr-reference_rr)/reference_rr; dimensionless",
            "reference_delta_rr_count": n_delta_ref, "detected_delta_rr_count": n_delta_det,
            "comparable_delta_rr_count": len(delta_pairs), "comparable_delta_rr_pairs": delta_pairs,
            "reference_delta_rr_comparable_coverage": _evaluation_ratio(len(delta_pairs), n_delta_ref),
            "detected_delta_rr_comparable_coverage": _evaluation_ratio(len(delta_pairs), n_delta_det),
            "delta_rr_errors": _evaluation_errors(delta_signed),
            "error_scope": "conditional_on_consecutive_matched_endpoints_in_both_original_sequences",
            **_evaluation_errors(signed)}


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
        return dict(_evaluation_metrics(tp, fp, fn), window_count=len(selected),
                    evaluated_window_count=len(evaluated), failed_window_count=len(selected) - len(evaluated),
                    complete=len(evaluated) == len(selected),
                    count_scope="evaluated_windows_only; failures_remain_in_window_denominator",
                    no_detections_window_count=sum(result["detected_count"] == 0 for result in evaluated),
                    fallback_window_count=sum(row.get("fallback_used") is True for row in selected),
                    fallback_unknown_window_count=sum(row.get("fallback_used") is None for row in selected),
                    **_evaluation_errors([error for result in evaluated for error in result["signed_errors_samples"]]))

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


# Validación escalar independiente de resultados persistidos

IDENTITY_FIELDS = (
    "window_id", "configuration_sha256", "record_id", "start_sample", "end_sample",
)
PEAK_HASH_FIELDS = ("reference_peaks_sha256", "detected_peaks_sha256")
QRS_COUNT_FIELDS = ("TP", "FP", "FN", "reference_count", "detected_count")
RR_COUNT_FIELDS = (
    "reference_rr_count", "detected_rr_count", "comparable_count",
    "reference_delta_rr_count", "detected_delta_rr_count", "comparable_delta_rr_count",
)


def _validation_integer(value, path, *, nonnegative=True):
    if not isinstance(value, Integral) or isinstance(value, bool) or (nonnegative and value < 0):
        raise ValueError(f"{path}: entero no booleano {'no negativo' if nonnegative else 'requerido'}.")
    return int(value)


def _validation_mapping(value, path):
    if not isinstance(value, Mapping):
        raise ValueError(f"{path}: se requiere un objeto de evaluación.")
    return value


def _validation_finite_real(value):
    if not isinstance(value, Real) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def _validation_sequence(value, path):
    if isinstance(value, (str, bytes, Mapping)):
        raise ValueError(f"{path}: se requiere una secuencia.")
    try:
        return list(value)
    except TypeError as error:
        raise ValueError(f"{path}: se requiere una secuencia.") from error


def _validation_peaks(value, path):
    peaks = [_validation_integer(item, path) for item in _validation_sequence(value, path)]
    if any(item >= WINDOW_SAMPLES for item in peaks):
        raise ValueError(f"{path}: pico fuera de [0,3600).")
    if any(right <= left for left, right in zip(peaks, peaks[1:])):
        raise ValueError(f"{path}: picos no crecientes o repetidos.")
    return peaks


def _validation_digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _validation_validate_identity(value, path, *, complete=True):
    identity = _validation_mapping(value, path)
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
            _validation_integer(identity[name], f"{path}.{name}")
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
    reference = _validation_peaks(reference_peaks, "reference_peaks")
    detected = _validation_peaks(detected_peaks, "detected_peaks")
    if window_identity is None:
        fixture = _validation_digest({"reference_peaks": reference, "detected_peaks": detected})
        metadata = {"window_id": "fixture:" + fixture, "record_id": "fixture",
                    "configuration_sha256": hashlib.sha256(b"issue121_fixture_evaluation_v1").hexdigest(),
                    "start_sample": 0, "end_sample": WINDOW_SAMPLES}
    else:
        metadata = dict(_validation_mapping(window_identity, "window_identity"))
        if set(metadata) != set(IDENTITY_FIELDS):
            raise ValueError("window_identity: se requieren las cinco claves de ventana/configuración.")
    identity = dict(metadata, reference_peaks_sha256=_validation_digest(reference),
                    detected_peaks_sha256=_validation_digest(detected))
    return _validation_validate_identity(identity, "evaluation_identity")


def _validation_verify(actual, expected, path):
    """Igualdad estructural con tipos y tolerancia solo para redondeo flotante."""
    if isinstance(expected, dict):
        actual = _validation_mapping(actual, path)
        for key, value in expected.items():
            if key not in actual:
                raise ValueError(f"{path}.{key}: campo requerido ausente.")
            _validation_verify(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        actual = _validation_sequence(actual, path)
        if len(actual) != len(expected):
            raise ValueError(f"{path}: cardinalidad incoherente.")
        for index, (item, value) in enumerate(zip(actual, expected)):
            _validation_verify(item, value, f"{path}[{index}]")
    elif type(expected) is int:
        if _validation_integer(actual, path, nonnegative=False) != expected:
            raise ValueError(f"{path}: conteo/índice incompatible con los originales.")
    elif type(expected) is float:
        if (not _validation_finite_real(actual)
                or not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-15)):
            raise ValueError(f"{path}: valor no finito o incompatible con los originales.")
    elif actual != expected or (expected is None and actual is not None):
        raise ValueError(f"{path}: valor incompatible con el schema.")


def _validation_ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _validation_summary(values):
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


def _validation_errors(signed):
    seconds = [value / FS for value in signed]
    vectors = {"signed_errors_samples": signed, "signed_errors_seconds": seconds,
               "absolute_errors_samples": [abs(value) for value in signed],
               "absolute_errors_seconds": [abs(value) for value in seconds]}
    return dict(vectors, error_summary={key: _validation_summary(value) for key, value in vectors.items()})


def _validation_matches(value, reference, detected):
    matches = []
    for index, pair in enumerate(_validation_sequence(value, "qrs.matches")):
        pair = _validation_sequence(pair, f"qrs.matches[{index}]")
        if len(pair) != 2:
            raise ValueError("matches: se requieren parejas de índices.")
        ri, di = (_validation_integer(item, "match_index") for item in pair)
        if ri >= len(reference) or di >= len(detected):
            raise ValueError("matches: índice fuera de los picos originales.")
        if abs(detected[di] - reference[ri]) >= MATCH_WIDTH:
            raise ValueError("matches: tolerancia estricta abs(diff)<36 incumplida.")
        if matches and (ri <= matches[-1][0] or di <= matches[-1][1]):
            raise ValueError("matches: reutilización de pico u orden inválido.")
        matches.append([ri, di])
    return matches


def _validation_rr_expected(reference, detected, matches):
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
            "reference_comparable_coverage": _validation_ratio(len(comparable), nr),
            "detected_comparable_coverage": _validation_ratio(len(comparable), nd),
            "unmatched_endpoint_reference_interval_indices": unmatched_ref,
            "unmatched_endpoint_detected_interval_indices": unmatched_det,
            "unmatched_endpoint_reference_interval_count": len(unmatched_ref),
            "unmatched_endpoint_detected_interval_count": len(unmatched_det),
            "noncomparable_reference_rr_count": nr - len(comparable),
            "noncomparable_detected_rr_count": nd - len(comparable),
            "relative_absolute_errors": relative, "relative_absolute_error_summary": _validation_summary(relative),
            "relative_error_definition": "abs(detected_rr-reference_rr)/reference_rr; dimensionless",
            "reference_delta_rr_count": dr, "detected_delta_rr_count": dd,
            "comparable_delta_rr_count": len(delta_pairs), "comparable_delta_rr_pairs": delta_pairs,
            "reference_delta_rr_comparable_coverage": _validation_ratio(len(delta_pairs), dr),
            "detected_delta_rr_comparable_coverage": _validation_ratio(len(delta_pairs), dd),
            "delta_rr_errors": _validation_errors(delta_signed),
            "error_scope": "conditional_on_consecutive_matched_endpoints_in_both_original_sequences",
            **_validation_errors(signed)}


def validate_window_evaluation(qrs, rr, *, expected_identity=None):
    """Valida una pareja completa antes de cualquier dictamen o agregación.

    Devuelve el sello validado. Toda imposibilidad es ValueError técnico;
    no calcula el gate ni ejecuta nuevamente matching o detección.
    """
    qrs, rr = _validation_mapping(qrs, "qrs"), _validation_mapping(rr, "rr")
    try:
        qc = {key: _validation_integer(qrs[key], "qrs." + key) for key in QRS_COUNT_FIELDS}
        rc = {key: _validation_integer(rr[key], "rr." + key) for key in RR_COUNT_FIELDS}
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
                if value is not None and (not _validation_finite_real(value) or not 0 <= value <= 1):
                    raise ValueError(f"{name}: cobertura/métrica fuera de [0,1].")
        identity = _validation_validate_identity(qrs["evaluation_identity"], "qrs.evaluation_identity")
        other_identity = _validation_validate_identity(rr["evaluation_identity"], "rr.evaluation_identity")
        if identity != other_identity:
            raise ValueError("QRS/RR: IDs/configuración/ventana o snapshots desalineados.")
        if expected_identity is not None:
            expected = _validation_validate_identity(expected_identity, "expected_identity", complete=False)
            _validation_verify(identity, expected, "evaluation_identity")
        reference = _validation_peaks(qrs["reference_peaks"], "qrs.reference_peaks")
        detected = _validation_peaks(qrs["detected_peaks"], "qrs.detected_peaks")
        _validation_verify(rr["reference_peaks"], reference, "rr.reference_peaks")
        _validation_verify(rr["detected_peaks"], detected, "rr.detected_peaks")
        _validation_verify(identity, {"reference_peaks_sha256": _validation_digest(reference),
                           "detected_peaks_sha256": _validation_digest(detected)}, "evaluation_identity")
        _validation_verify(qc, {"reference_count": len(reference), "detected_count": len(detected)}, "qrs")
        matches = _validation_matches(qrs["matches"], reference, detected)
        _validation_verify(tp, len(matches), "qrs.TP")
        matched_ref, matched_det = {r for r, _ in matches}, {d for _, d in matches}
        policy = matcher_contract()
        _validation_verify(qrs, {"fs_hz": FS, "matching_method": policy["id"], "matching_version": policy["version"],
                      "window_width_samples": MATCH_WIDTH, "tolerance_operator": "abs(diff)<36",
                      "Se": _validation_ratio(tp, tp + fn), "PPV": _validation_ratio(tp, tp + fp),
                      "F1": _validation_ratio(2 * tp, 2 * tp + fp + fn),
                      "unmatched_reference_indices": [i for i in range(len(reference)) if i not in matched_ref],
                      "unmatched_detected_indices": [i for i in range(len(detected)) if i not in matched_det],
                      "matched_reference_coverage": _validation_ratio(tp, len(reference)),
                      "matched_detected_coverage": _validation_ratio(tp, len(detected)),
                      **_validation_errors([detected[d] - reference[r] for r, d in matches])}, "qrs")
        _validation_verify(rr, _validation_rr_expected(reference, detected, matches), "rr")
        return identity
    except KeyError as error:
        raise ValueError(f"Evaluación completa: campo requerido ausente {error.args[0]}.") from error
