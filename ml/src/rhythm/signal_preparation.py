"""#104: preparación identidad y selección visual independiente, sin E/S ECG.

Consume SignalFragment RAW ya adaptado (#94), no archivos digitales WFDB.
No construye ventanas ni decide su aptitud: esas políticas siguen en #103/#94.
Los arrays se prestan sin copia y el llamador conserva el RAW inmutable.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from numbers import Real
from pathlib import Path
from typing import Mapping


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "ml/configs/rhythm_v1/preparacion_perfiles_v1.json"
IMPLEMENTATION_PATH = "ml/src/rhythm/signal_preparation.py"
CONTRACT_VERSION = "ecg_signal_inference/1.0.0"


def profile_hash(profile: Mapping) -> str:
    """SHA-256 de JSON canónico UTF-8, excluyendo únicamente config_hash.

    La receta incluye versión y hash de implementación. No hay autorreferencia,
    reloj de ejecución ni rutas personales en la identidad.
    """
    content = {key: value for key, value in profile.items() if key != "config_hash"}
    encoded = json.dumps(content, sort_keys=True, ensure_ascii=False,
                         allow_nan=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def profile_ref(profile: Mapping) -> str:
    """Comprueba el contenido antes de devolver una referencia resoluble."""
    if profile.get("config_hash") != profile_hash(profile):
        raise ValueError("Perfil modificado: config_hash no coincide.")
    return (f"{profile['processing_id']}/{profile['version']}/"
            f"sha256:{profile['config_hash']}")


def _validate_identity_profile(profile: Mapping) -> None:
    profile_ref(profile)
    if (profile.get("role") not in ("predictor", "capture_raw")
            or profile.get("operations") != []
            or any(profile.get(key) is not None for key in
                   ("filter", "resampling", "normalization", "fit_artifact_ref"))
            or profile.get("stateful") is not False
            or profile.get("warmup_samples") != 0
            or profile.get("past_context_samples") != 0
            or profile.get("future_context_samples") != 0
            or profile.get("raw_preserved") is not True
            or profile.get("sample_correspondence") != "identity"
            or profile.get("reset_policy") != "no_processing_state"
            or profile.get("gap_policy") != "preserve_events_no_fill_support_quality_external"):
        raise ValueError("La implementación v1 solo admite preparación identidad.")
    implementation = profile.get("implementation", {})
    if (implementation.get("path") != IMPLEMENTATION_PATH
            or implementation.get("sha256") != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError("Implementación distinta de la identificada por el perfil.")
    expected = profile["input"]
    if profile["output"] != expected:
        raise ValueError("La receta identidad no puede cambiar canal, unidades ni reloj.")
    if profile["role"] == "predictor":
        required = {"channel_name": "MLII", "lead": "MLII", "unit": "mV",
                    "nominal_sampling_rate_hz": 360, "ticks_per_second": 360,
                    "timestamp_origin": "uniform_source_reconstructed",
                    "uniform_period_ticks": 1, "resolution_ticks": 1,
                    "grid_origin_tick": 0, "continuity_policy_ref": "reference_uniform_v1"}
    else:
        required = {"channel_name": "A0", "lead": "unknown", "unit": "ADC_count",
                    "nominal_sampling_rate_hz": 200, "ticks_per_second": 1000,
                    "timestamp_origin": "source_observed", "uniform_period_ticks": None,
                    "resolution_ticks": 1, "grid_origin_tick": None,
                    "continuity_policy_ref": "device_observed_200_v1"}
    if expected != required:
        raise ValueError("Perfil de entrada no soportado por esta revisión.")


def load_profiles(path: Path = DEFAULT_CONFIG) -> dict:
    """Lee únicamente la configuración pequeña, nunca RAW ni arrays ECG."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if config.get("schema_version") != "1.0.0":
        raise ValueError("Versión de configuración no soportada.")
    for profile in config["profiles"].values():
        _validate_identity_profile(profile)
    profile_ref(config["visual_profile"])
    return config


@dataclass(frozen=True)
class PreparedFragment:
    """Envoltura de trazabilidad, no tensor ni resultado de inferencia."""

    signal: Mapping
    preparation_ref: str
    model_preprocessing_ref: str | None


def prepare_fragment(fragment: Mapping, profile: Mapping) -> PreparedFragment:
    """Identidad sobre valores físicos/ADC originales, sin estado entre llamadas.

    Valida compatibilidad de perfil y estructura. Mantiene valores ausentes,
    tiempos anómalos y eventos para que la política de ventana decida aptitud.
    Una entrega de una muestra no se rechaza por constancia de ese lote.
    """
    _validate_identity_profile(profile)
    expected = profile["input"]
    if (fragment.get("contract_version") != CONTRACT_VERSION
            or fragment.get("representation") != "raw"
            or fragment.get("processing_ref") is not None):
        raise ValueError("incompatible_input: se requiere el fragmento RAW de #94.")
    for container, keys in ((fragment.get("identity", {}), ("source_id",)),
                            (fragment, ("signal_epoch_id", "raw_ref")),
                            (fragment.get("timebase", {}), ("clock_id",))):
        if any(not isinstance(container.get(key), str) or not container[key] for key in keys):
            raise ValueError("invalid_data: falta identidad de fuente, RAW o reloj.")
    channel = fragment.get("channel", {})
    if ("calibration_ref" not in channel or any(channel.get(key) != expected[field] for key, field in
           (("name", "channel_name"), ("lead", "lead"), ("unit", "unit")))):
        raise ValueError("incompatible_input: canal o unidades no corresponden al perfil.")
    timebase = fragment["timebase"]
    for key in ("ticks_per_second", "timestamp_origin", "uniform_period_ticks", "resolution_ticks"):
        if key not in timebase or timebase[key] != expected[key]:
            raise ValueError("incompatible_input: no se sustituye el reloj de la fuente.")
    origin = timebase.get("grid_origin_tick")
    if (not isinstance(origin, Real) or not float("-inf") < origin < float("inf")
            or (expected["grid_origin_tick"] is not None and origin != expected["grid_origin_tick"])):
        raise ValueError("incompatible_input: origen temporal ausente o incompatible.")
    if "nominal_sampling_rate_hz" not in fragment:
        raise ValueError("invalid_data: falta la frecuencia nominal anulable.")
    nominal = fragment["nominal_sampling_rate_hz"]
    if profile["role"] == "predictor":
        if nominal != expected["nominal_sampling_rate_hz"]:
            raise ValueError("incompatible_input: frecuencia MIT-BIH distinta de 360 Hz.")
        provenance = fragment.get("provenance", {})
        if (provenance.get("dataset_id") not in ("mitbih_original", "mitdb")
                or provenance.get("dataset_version") != "1.0.0"
                or not isinstance(channel.get("calibration_ref"), str)
                or not channel["calibration_ref"]
                or not fragment["identity"].get("record_id")):
            raise ValueError("incompatible_input: falta procedencia física MIT-BIH v1.0.0.")
    elif ((nominal is not None and nominal != expected["nominal_sampling_rate_hz"])
          or channel.get("calibration_ref") is not None):
        raise ValueError("incompatible_input: ADC sin calibración ni reloj uniforme inventado.")
    continuity = fragment.get("continuity", {})
    if (continuity.get("policy_ref") != expected["continuity_policy_ref"]
            or continuity.get("status") not in ("continuous", "discontinuous", "unknown")
            or not isinstance(continuity.get("events"), list)):
        raise ValueError("invalid_data: conservar una política de continuidad identificada.")
    samples = fragment["samples"]
    values, ticks, indices = (samples[key] for key in ("values", "time_ticks", "source_indices"))
    arrays = (values, ticks) if indices is None else (values, ticks, indices)
    if (profile["role"] == "predictor" and indices is None):
        raise ValueError("invalid_data: MIT-BIH exige índices originales.")
    if any(getattr(array, "ndim", 1) != 1 or len(array) != len(values) for array in arrays):
        raise ValueError("invalid_data: arrays monocanal de igual longitud requeridos.")
    ref = profile_ref(profile)
    return PreparedFragment(fragment, ref, ref if profile["role"] == "predictor" else None)


@dataclass(frozen=True)
class ViewSelection:
    """Selección de política visual mínima. No implementa el botón del frontend."""

    viewer_mode: str
    viewer_processing_ref: str | None
    model_preprocessing_ref: str | None
    representation: str | None
    signal: Mapping | None
    available: bool


def select_view(prepared: PreparedFragment, viewer_mode: str,
                visual_profile: Mapping) -> ViewSelection:
    """La vista nunca reemplaza la receta del predictor ni simula un filtrado."""
    profile_ref(visual_profile)
    if (visual_profile.get("status") != "investigation_pending"
            or visual_profile.get("implemented") is not False):
        raise ValueError("La rama visual no está implementada en esta revisión.")
    if viewer_mode == "raw":
        return ViewSelection("raw", None, prepared.model_preprocessing_ref,
                             "raw", prepared.signal, True)
    if viewer_mode == "processed":
        return ViewSelection("processed", None, prepared.model_preprocessing_ref,
                             None, None, False)
    raise ValueError("viewer_mode debe ser raw o processed según #94.")
