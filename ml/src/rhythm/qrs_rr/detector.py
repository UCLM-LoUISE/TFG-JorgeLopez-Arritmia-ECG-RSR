"""Propuesta #121: XQRS por ventana y siete estadísticas RR de G1.

No lee archivos ni ejecuta detectores al importar. La propuesta no habilita
G1 ni autoriza una campaña: las guardas de población y aprobación pertenecen
al llamador. Solo recibe la ventana recortada; no acepta referencias o clases.
El filtrado nativo de XQRS utiliza la ventana completa y no es causal muestra
a muestra. No se usan muestras exteriores ni estado de otra ventana.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
import warnings

import numpy as np


FS_HZ = 360
WINDOW_SAMPLES = 3600
PREPARATION_ID = "mitbih_mlii_identity_v1"
WFDB_VERSION = "4.3.1"
G1_FEATURE_NAMES = (
    "rr_mean_s", "rr_median_s", "rr_std_s", "rr_cv", "rr_iqr_s",
    "rr_mean_abs_diff_s", "rr_rmssd_s",
)


def default_detector_config() -> dict:
    """Parámetros efectivos propuestos, pendientes de aprobación de Jorge.

    Conf conserva los ocho valores por defecto de WFDB 4.3.1. Se especifica
    toda la ventana local y se desactiva únicamente la impresión de progreso.
    Devuelve objetos independientes, sin abrir configuración en disco.
    """
    return {
        "family": "XQRS",
        "wfdb_version": WFDB_VERSION,
        "conf": {
            "hr_init": 75, "hr_max": 200, "hr_min": 25,
            "qrs_width": 0.1, "qrs_thr_init": 0.13, "qrs_thr_min": 0,
            "ref_period": 0.2, "t_inspect_period": 0,
        },
        "detect": {"sampfrom": 0, "sampto": "end", "learn": True, "verbose": False},
    }


def _validated_config(config) -> dict:
    expected = default_detector_config()
    if config is None:
        return expected
    if not isinstance(config, Mapping) or set(config) != set(expected):
        raise ValueError("Configuración XQRS incompleta o con campos no permitidos.")
    config = copy.deepcopy(dict(config))
    if config["family"] != "XQRS" or config["wfdb_version"] != WFDB_VERSION:
        raise ValueError("Se requiere XQRS de WFDB 4.3.1.")
    conf, detect = config["conf"], config["detect"]
    if not isinstance(conf, Mapping) or set(conf) != set(expected["conf"]):
        raise ValueError("Conf debe declarar exactamente los ocho parámetros XQRS.")
    if not isinstance(detect, Mapping) or set(detect) != set(expected["detect"]):
        raise ValueError("detect debe declarar exactamente sus cuatro argumentos.")
    if (type(detect["sampfrom"]) is not int or detect["sampfrom"] != 0
            or detect["sampto"] != "end" or type(detect["learn"]) is not bool
            or detect["verbose"] is not False):
        raise ValueError("Solo se procesa la ventana local completa, sin salida verbose.")
    for value in conf.values():
        try:
            finite_number = type(value) in (int, float) and np.isfinite(float(value))
        except (TypeError, OverflowError, ValueError):
            finite_number = False
        if not finite_number:
            raise ValueError("Conf requiere números JSON finitos, sin booleanos.")
    if not 0 < conf["hr_min"] < conf["hr_init"] < conf["hr_max"]:
        raise ValueError("Se requiere 0 < hr_min < hr_init < hr_max.")
    if (conf["qrs_width"] <= 0 or conf["ref_period"] < 0
            or conf["t_inspect_period"] < 0
            or not 0 <= conf["qrs_thr_min"] <= conf["qrs_thr_init"]):
        raise ValueError("Anchura, periodos o umbrales XQRS inválidos.")
    return config


def _validated_peaks(peaks) -> np.ndarray:
    """Valida sin ordenar, deduplicar, desplazar ni truncar picos."""
    if np.ma.isMaskedArray(peaks):
        raise ValueError("masked")
    # La conversión de una secuencia mixta borra el tipo booleano: False
    # pasaría a ser el pico 0. Se rechaza antes de cualquier coerción NumPy.
    if isinstance(peaks, Sequence) and any(isinstance(p, (bool, np.bool_)) for p in peaks):
        raise ValueError("boolean")
    try:
        array = np.asarray(peaks)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("not_numeric") from error
    if array.ndim != 1:
        raise ValueError("not_1d")
    # WFDB devuelve float64 vacío, también en su salida de señal constante.
    if array.size == 0 and array.dtype.kind in "iuf":
        return np.empty(0, dtype=np.int64)
    if array.dtype.kind not in "iu":
        raise ValueError("not_integer")
    if np.any(array < 0) or np.any(array >= WINDOW_SAMPLES):
        raise ValueError("outside_window")
    if np.any(array[1:] <= array[:-1]):
        raise ValueError("not_strictly_increasing")
    return np.array(array, dtype=np.int64, copy=True)


def _unavailable(reason: str, rr_seconds=None) -> dict:
    return {"available": False, "reason": reason, "rr_seconds": rr_seconds,
            "feature_names": list(G1_FEATURE_NAMES), "features": None}


def extract_g1(peaks) -> dict:
    """G1 propuesto, float64; RR_i=(p_(i+1)-p_i)/360, en segundos.

    Orden: media, mediana, std(ddof=0), std/media, Q.75-Q.25 (linear),
    media(abs(diff(RR))),
    sqrt(media(diff(RR)**2)). Todas las unidades son segundos salvo CV,
    adimensional. Tres RR positivos finitos son el mínimo operativo del
    bloque; no acreditan validez fisiológica o estabilidad. RR constantes
    positivos producen dispersiones y diferencias cero, sin excepción.
    Los picos inválidos o valores no finitos deshabilitan el bloque completo;
    no se borran intervalos, imputan valores ni reparan resultados.
    """
    try:
        validated = _validated_peaks(peaks)
    except ValueError as error:
        return _unavailable(f"invalid_peaks:{error}")
    rr = np.diff(validated).astype(np.float64) / FS_HZ
    rr_seconds = rr.tolist()
    if not np.all(np.isfinite(rr)) or np.any(rr <= 0):
        return _unavailable("invalid_rr", rr_seconds)
    if rr.size < 3:
        return _unavailable("insufficient_rr", rr_seconds)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            mean = np.mean(rr)
            median = np.median(rr)
            std = np.std(rr, ddof=0)
            q25, q75 = np.quantile(rr, [0.25, 0.75], method="linear")
            differences = np.diff(rr)
            features = np.array([
                mean, median, std, std / mean, q75 - q25,
                np.mean(np.abs(differences)),
                np.sqrt(np.mean(differences ** 2)),
            ], dtype=np.float64)
    except FloatingPointError:
        return _unavailable("non_finite_features", rr_seconds)
    if not np.all(np.isfinite(features)):
        return _unavailable("non_finite_features", rr_seconds)
    return {"available": True, "reason": None, "rr_seconds": rr_seconds,
            "feature_names": list(G1_FEATURE_NAMES), "features": features.tolist()}


def _learning_state(detector, requested: bool) -> dict:
    observed = getattr(detector, "learned_init_params", None)
    if not isinstance(observed, (bool, np.bool_)):
        observed = None
    else:
        observed = bool(observed)
    if not requested:
        state, fallback = "disabled", False
    elif observed is True:
        state, fallback = "succeeded", False
    elif observed is False:
        state, fallback = "failed", True
    else:
        state, fallback = "not_observable", None
    return {"requested": requested, "observed": state,
            "learned_init_params": observed, "fallback_used": fallback,
            "defaults_used": None if observed is None else not observed}


def _default_detector_factory(*, sig, fs, conf):
    # La biblioteca se carga solo al invocar el detector, nunca al importar.
    import wfdb
    from wfdb.processing import XQRS

    if wfdb.__version__ != WFDB_VERSION:
        raise RuntimeError("La versión instalada no es WFDB 4.3.1.")
    return XQRS(sig=sig, fs=fs, conf=XQRS.Conf(**conf))


def detect_window(signal, *, fs=FS_HZ, channel="MLII", units="mV",
                  preparation_id=PREPARATION_ID, config=None,
                  detector_factory=None) -> dict:
    """Detecta en una copia autónoma de 3600 muestras y devuelve JSON finito.

    Requiere ndarray float32/float64, canal MLII, mV e identidad #104.
    Estos metadatos son declaraciones del llamador; la autorización y la
    procedencia verificable se validan antes de leer mediante otras guardas.
    Entradas incompatibles lanzan ValueError antes de crear el detector.
    Fallos de ejecución/salidas inválidas se conservan como no disponibles.
    La fábrica inyectable es para pruebas, recibe sig/fs/conf y debe crear
    un objeto nuevo en cada llamada. La fábrica por defecto siempre lo hace.
    No se captura KeyboardInterrupt ni se reintenta tras una excepción.
    """
    if (isinstance(fs, (bool, np.bool_)) or not isinstance(fs, (int, float, np.number))
            or not np.isrealobj(fs) or fs != FS_HZ):
        raise ValueError("La frecuencia debe ser 360 Hz.")
    if channel != "MLII" or units != "mV" or preparation_id != PREPARATION_ID:
        raise ValueError("Se requiere MLII/mV y preparación mitbih_mlii_identity_v1.")
    if (not isinstance(signal, np.ndarray) or np.ma.isMaskedArray(signal)
            or signal.ndim != 1 or signal.size != WINDOW_SAMPLES
            or signal.dtype.kind != "f" or signal.dtype.itemsize not in (4, 8)):
        raise ValueError("Se requiere ndarray 1D de 3600 muestras float32/float64.")
    if not np.all(np.isfinite(signal)):
        raise ValueError("La ventana no admite NaN/Inf ni reparación de muestras.")
    effective = _validated_config(config)
    # copy=True y subok=False eliminan base/vistas/subclases del contenedor.
    cropped = np.array(signal, dtype=np.float64, copy=True, order="C", subok=False)
    factory = _default_detector_factory if detector_factory is None else detector_factory
    if not callable(factory):
        raise ValueError("detector_factory debe ser invocable.")
    detector = None
    caught = []
    failure = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            detector = factory(sig=cropped, fs=FS_HZ, conf=effective["conf"])
            detector.detect(**effective["detect"])
        except Exception as error:
            failure = {"type": type(error).__name__, "message": str(error)}
    metadata = {
        "learning": _learning_state(detector, effective["detect"]["learn"]),
        "warnings": [{"category": item.category.__name__, "message": str(item.message)}
                     for item in caught],
        "error": failure,
    }
    if failure is not None:
        return {"status": "detector_error", "peaks": None,
                **_unavailable("detector_exception"), **metadata}
    try:
        peaks = _validated_peaks(getattr(detector, "qrs_inds", None))
    except ValueError as error:
        metadata["error"] = {"type": "InvalidDetectorOutput", "message": str(error)}
        return {"status": "invalid_output", "peaks": None,
                **_unavailable(f"invalid_peaks:{error}"), **metadata}
    return {"status": "ok", "peaks": peaks.tolist(), **extract_g1(peaks), **metadata}
