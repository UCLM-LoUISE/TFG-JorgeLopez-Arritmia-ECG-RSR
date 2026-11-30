"""Adaptador #125 del bundle físico de desarrollo #103 al contrato #94.

La API pública solo acepta registro y split. No abre RAW, ATR, modelos ni test.
Descriptor, señal y anotaciones se solicitan por separado. Importar o mostrar
ayuda no abre datos. No implementa ventanas, inferencia ni reproducción web.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat

import numpy as np

if __package__:
    from .evaluation_guards import DEVELOPMENT_RECORDS, SPLIT_SHA, checked_path, digest_json
    from .signal_preparation import CONTRACT_VERSION, load_profiles, prepare_fragment, profile_ref
else:
    from evaluation_guards import DEVELOPMENT_RECORDS, SPLIT_SHA, checked_path, digest_json
    from signal_preparation import CONTRACT_VERSION, load_profiles, prepare_fragment, profile_ref


ROOT = Path(__file__).resolve().parents[3]
BUILD_MANIFEST = "ml/data/manifests/rhythm_development_build_v1.json"
BUILD_SHA = "22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607"
SPLIT_PATH = "ml/data/splits/mitbih_original/rhythm_protocol_v1.json"
SIGNAL_BASE = "ml/data/processed/rhythm_v1/development_build_v1"
MAX_CHUNK_SAMPLES = 4096
ADAPTER_REF = "mitbih_replay_adapter/1.0.0"
POLICY_REF = "reference_uniform_v1"


@dataclass(frozen=True)
class _Authority:
    """Dependencia interna. Los tests inyectan su pin desde fuera del bundle.

    No se expone mediante el constructor público ni una opción de consola.
    Igual que #120, estas guardas no son un sandbox contra código Python hostil.
    """

    root: Path
    manifest_sha256: str
    namespace: str
    records: frozenset[str]


_PRODUCTION = _Authority(ROOT, BUILD_SHA, "mitbih_original/1.0.0",
                         frozenset().union(*DEVELOPMENT_RECORDS.values()))


def _authorize(record_id, split):
    # Antes de rutas, metadata, hashes o aperturas, incluso para argumentos raros.
    if (type(split) is not str or split not in DEVELOPMENT_RECORDS
            or type(record_id) is not str
            or record_id not in DEVELOPMENT_RECORDS[split]):
        raise PermissionError("Solo registro y split de desarrollo autorizados.")


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("SHA-256 ausente o inválido.")
    return value


def _json(payload):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Clave JSON duplicada.")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(f"JSON no finito: {value}")

    return json.loads(payload.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=invalid)


def _read_pinned(authority, relative, expected):
    """Ruta generada internamente, archivo regular, hash antes de decodificación."""
    _sha(expected)
    path = checked_path(authority.root, relative)
    # Además de checked_path, rechaza aliases léxicos y enlaces a sí mismos.
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise PermissionError("Solo archivo regular sin symlinks.")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError(f"Artefacto modificado: {relative}")
    return payload


def _group(record_id):
    return "mitdb_subject_201_202" if record_id in ("201", "202") else f"mitdb_subject_{record_id}"


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _record(record):
    if not isinstance(record, dict):
        raise ValueError("Descriptor de registro inválido.")
    rid, split = record.get("record_id"), record.get("split")
    _authorize(rid, split)
    channel = record.get("channel", {})
    n = record.get("samples_per_channel")
    if (record.get("group_id") != _group(rid) or record.get("fs_hz") != 360
            or type(n) is not int or n <= 0
            or channel.get("name") != "MLII" or channel.get("units") != "mV"
            or type(channel.get("index")) is not int or channel["index"] not in (0, 1)
            or not _finite(channel.get("adc_gain")) or channel["adc_gain"] <= 0
            or not _finite(channel.get("baseline"))
            or channel.get("lead", "MLII") != "MLII"):
        raise ValueError("Descriptor incompatible con MLII/mV/360 Hz y grupo congelado.")
    sources = record.get("source_sha256", {})
    if set(sources) != {f"{rid}.{ext}" for ext in ("hea", "dat", "atr")}:
        raise ValueError("Procedencia digital/cabecera/anotación incompleta.")
    for value in sources.values():
        _sha(value)


def assess_continuity(*, values, indices, ticks, source_id, signal_epoch_id,
                      channel_id, previous=None, start_of_source=False):
    """Política uniforme #94 sobre muestras entregadas, sin arreglar anomalías.

    `previous` es el último elemento realmente entregado, no contexto inferido.
    Un consumidor externo puede comprobar incidencias con esta misma función.
    El adaptador genera ticks de los índices originales del array firmado.
    """
    if len(values) != len(indices) or len(values) != len(ticks):
        raise ValueError("Arrays de muestras con longitudes distintas.")
    context = (source_id, signal_epoch_id, channel_id)
    if any(not isinstance(x, str) or not x for x in context):
        raise ValueError("Identidad de continuidad incompleta.")
    events = []

    def sample_ref(sample):
        if (sample is None or type(sample.get("index")) is not int or sample["index"] < 0
                or any(not isinstance(sample.get(k), str) or not sample[k]
                       for k in ("source_id", "signal_epoch_id", "channel_id"))):
            return None
        return "/".join(str(sample[k]) for k in
                        ("source_id", "signal_epoch_id", "channel_id", "index"))

    def event(kind, left, right, evidence, missing=None):
        row = {"kind": kind, "left_sample_ref": sample_ref(left),
               "right_sample_ref": sample_ref(right),
               "left_tick": left["tick"] if left and _finite(left.get("tick")) else None,
               "right_tick": right["tick"] if right and _finite(right.get("tick")) else None,
               "missing_source_samples": missing, "rule_ref": POLICY_REF,
               "evidence": evidence}
        events.append({"event_id": "continuity/sha256:" + digest_json(row), **row})

    known_left = previous is not None or start_of_source
    left = previous
    if left is not None and tuple(left.get(k) for k in
                                  ("source_id", "signal_epoch_id", "channel_id")) != context:
        event("epoch_boundary", left, None, {"reason": "source_or_epoch_changed"})
        left = None
        known_left = False
    for pos, (value, index, tick) in enumerate(zip(values, indices, ticks)):
        right = dict(zip(("source_id", "signal_epoch_id", "channel_id"), context))
        right.update(index=index, tick=tick, value=value)
        if pos == 0 and start_of_source:
            if index != 0 or tick != 0:
                raise ValueError("Origen declarado incompatible con índice/tick 0.")
            event("epoch_boundary", None, right, {"reason": "source_start"}, 0)
        if type(index) is not int or index < 0:
            event("invalid_sample", left, right, {"reason": "invalid_source_index"})
        if not _finite(value):
            event("invalid_sample", left, right, {"reason": "absent_or_nonfinite_value"})
        if not _finite(tick) or tick != index:
            event("invalid_timestamp", left, right, {"reason": "tick_must_equal_source_index"})
        if left is not None:
            if type(left.get("index")) is not int or left["index"] < 0:
                event("invalid_sample", left, right, {"reason": "invalid_left_source_index"})
            if not _finite(left.get("tick")) or left["tick"] != left.get("index"):
                event("invalid_timestamp", left, right, {"reason": "incoherent_left_timestamp"})
            if not _finite(left.get("value")):
                event("invalid_sample", left, right, {"reason": "invalid_left_boundary"})
            if type(left.get("index")) is int and type(index) is int and index != left["index"] + 1:
                event("index_gap", left, right, {"reason": "nonconsecutive_indices"},
                      max(0, index - left["index"] - 1))
            if not _finite(left.get("tick")) or not _finite(tick) or tick <= left["tick"]:
                event("invalid_timestamp", left, right, {"reason": "nonincreasing_or_missing_time"})
            elif tick - left["tick"] != 1:
                event("time_gap", left, right, {"expected_delta_ticks": 1})
        left = right
    bad = any(e["kind"] != "epoch_boundary" for e in events)
    status = "discontinuous" if bad else "continuous" if known_left and len(values) else "unknown"
    return {"policy_ref": POLICY_REF, "status": status, "events": events}


class MitBihReplayAdapter:
    """Lector por registro. Constructor/describe no abren señales ni anotaciones.

    El cursor es exclusivo del lector, no cambia el origen/época de los datos.
    Cada lectura verifica los bytes de su archivo antes de decodificarlos.
    Los objetos devueltos son copias, sin acceso al estado interno del lector.
    """

    def __init__(self, record_id: str, *, split: str):
        self._initialize(record_id, split, _PRODUCTION)

    def _initialize(self, record_id, split, authority):
        _authorize(record_id, split)
        if (not isinstance(authority, _Authority) or record_id not in authority.records
                or not authority.records <= _PRODUCTION.records):
            raise PermissionError("Registro ajeno a la autoridad fijada.")
        if not isinstance(authority.namespace, str) or not authority.namespace:
            raise ValueError("Namespace de procedencia ausente.")
        manifest = _json(_read_pinned(authority, BUILD_MANIFEST, authority.manifest_sha256))
        if (manifest.get("build_id") != "rhythm_development_build_v1"
                or manifest.get("revision") != "1.0.0"
                or manifest.get("identity") != {"dataset_id": "mitbih_original", "version": "1.0.0"}):
            raise ValueError("Bundle de referencia incompatible.")
        records = manifest.get("records", [])
        by_record = {}
        for record in records:
            _record(record)
            rid = record["record_id"]
            if rid in by_record or rid not in authority.records:
                raise ValueError("Registro duplicado o ajeno al bundle autorizado.")
            by_record[rid] = record
        if set(by_record) != authority.records:
            raise ValueError("Inventario incompleto frente a la autoridad.")
        expected_population = {
            part: {"records": sorted(authority.records & DEVELOPMENT_RECORDS[part]),
                   "groups": sorted({_group(rid) for rid in authority.records & DEVELOPMENT_RECORDS[part]})}
            for part in DEVELOPMENT_RECORDS}
        if manifest.get("population") != expected_population:
            raise ValueError("Población del bundle distinta de la asignación autorizada.")
        if authority is _PRODUCTION:
            assignment = _json(_read_pinned(authority, SPLIT_PATH, SPLIT_SHA))
            # Solo pertenencia de desarrollo, sin usar soporte o estadísticas test.
            for part, expected in expected_population.items():
                if {k: assignment["partitions"][part][k] for k in ("records", "groups")} != expected:
                    raise ValueError("Pertenencia del split congelado distinta de #120.")
        record = by_record[record_id]
        if record["split"] != split:
            raise PermissionError("Registro y split no corresponden.")
        artifacts = manifest.get("artifacts", {})
        for name in ["intervals.jsonl", *(f"signals/{rid}.npy" for rid in by_record)]:
            _sha(artifacts.get(name))
        # Los demás artefactos del bundle nunca autorizan rutas del llamador.
        self._authority, self._manifest, self._records = authority, manifest, by_record
        self._record_id, self._split, self._record = record_id, split, record
        self._profile = load_profiles()["profiles"]["mitbih_predictor"]
        self._cursor = self._delivered_start = self._complete_until = 0
        self._previous = None

    def describe(self):
        """Envoltura externa, no features. Procedencia de calibración original."""
        record, rid = self._record, self._record_id
        channel = record["channel"]
        source_id = f"{self._authority.namespace}/{rid}"
        origin = f"rhythm_development_build_v1/1.0.0/sha256:{self._authority.manifest_sha256}"
        raw = f"sha256:{self._manifest['artifacts'][f'signals/{rid}.npy']}"
        header = record["source_sha256"][f"{rid}.hea"]
        return {"identity": {"source_type": "annotated_reference", "source_id": source_id,
                             "capture_id": None, "device_session_id": None, "record_id": rid,
                             "subject_id": None, "group_id": record["group_id"],
                             "device_id": None, "firmware_build_id": None},
                "signal_epoch_id": source_id + "/epoch/0",
                "channel": {"channel_id": "MLII", "name": "MLII", "lead": "MLII", "unit": "mV",
                            "calibration_ref": f"{origin}#records/{rid}/channel/header-sha256:{header}"},
                "timebase": {"clock_id": source_id + "/clock/source-index", "ticks_per_second": 360,
                             "timestamp_origin": "uniform_source_reconstructed", "resolution_ticks": 1,
                             "uniform_period_ticks": 1, "grid_origin_tick": 0},
                "nominal_sampling_rate_hz": 360, "raw_ref": raw,
                "split": self._split, "source_end_tick": record["samples_per_channel"],
                "model_preprocessing_ref": profile_ref(self._profile),
                "calibration": {"adc_gain": channel["adc_gain"], "baseline": channel["baseline"],
                                "channel_index": channel["index"], "already_materialized_physical": True},
                "provenance": {"adapter_ref": ADAPTER_REF, "origin_ref": origin,
                               "dataset_id": "mitbih_original", "dataset_version": "1.0.0",
                               "artifact_hashes": {BUILD_MANIFEST: self._authority.manifest_sha256,
                                                   f"signals/{rid}.npy": raw.removeprefix("sha256:"),
                                                   **deepcopy(record["source_sha256"])},
                               "identity_mapping": {"record_id": origin + "#records/record_id",
                                                    "group_id": "rhythm_protocol_v1/sha256:" + SPLIT_SHA,
                                                    "subject_id": "not_provided",
                                                    "source_id": self._authority.namespace}}}

    def seek(self, tick):
        """Solo cursor. No acredita entrega del prefijo omitido ni cambia época."""
        if type(tick) is not int or not 0 <= tick <= self._record["samples_per_channel"]:
            raise ValueError("Seek fuera del registro o tick no entero.")
        self._cursor = self._delivered_start = tick
        self._previous = None

    def read_chunk(self, count):
        """Lee RAW físico acotado. No lee anotaciones ni selecciona por etiqueta."""
        if type(count) is not int or not 1 <= count <= MAX_CHUNK_SAMPLES:
            raise ValueError("Tamaño de fragmento debe estar entre 1 y 4096 muestras.")
        _authorize(self._record_id, self._split)
        relative = f"signals/{self._record_id}.npy"
        payload = _read_pinned(self._authority, f"{SIGNAL_BASE}/{relative}", self._manifest["artifacts"][relative])
        signal = np.load(io.BytesIO(payload), allow_pickle=False)
        if (not isinstance(signal, np.ndarray) or signal.ndim != 1 or signal.dtype.str != "<f8"
                or len(signal) != self._record["samples_per_channel"]):
            raise ValueError("Array de señal con forma, dtype o longitud incompatibles.")
        start, end = self._cursor, min(self._cursor + count, len(signal))
        values = [float(v) if np.isfinite(v) else None for v in signal[start:end]]
        indices = list(range(start, end))
        descriptor = self.describe()
        identity, epoch = descriptor["identity"], descriptor["signal_epoch_id"]
        continuity = assess_continuity(values=values, indices=indices, ticks=indices,
                                       source_id=identity["source_id"], signal_epoch_id=epoch,
                                       channel_id="MLII", previous=self._previous,
                                       start_of_source=start == 0)
        fragment = {"contract_version": CONTRACT_VERSION,
                    "fragment_id": f"{identity['source_id']}/chunk/{start}:{end}",
                    "identity": identity, "signal_epoch_id": epoch, "channel": descriptor["channel"],
                    "nominal_sampling_rate_hz": 360, "timebase": descriptor["timebase"],
                    "samples": {"values": values, "source_indices": indices, "time_ticks": indices.copy()},
                    "representation": "raw", "raw_ref": descriptor["raw_ref"], "processing_ref": None,
                    "continuity": continuity, "provenance": descriptor["provenance"]}
        prepare_fragment(fragment, self._profile)  # Identidad #104, nunca z-score o filtro.
        # Completar un fragmento tras seek no acredita el prefijo que se omitió.
        # No almacenamos rangos disjuntos: la frontera es deliberadamente
        # conservadora y solo avanza cuando esta entrega toca el prefijo probado.
        complete_until = max(self._complete_until, end) if start <= self._complete_until else self._complete_until
        result = {"signal": fragment,
                  "reader_state": {"delivered_start_tick": self._delivered_start,
                                   "delivered_end_tick": end,
                                   "data_complete_until_tick": complete_until,
                                   "end_of_source": end == len(signal)}}
        json.dumps(result, allow_nan=False)
        if indices:
            self._previous = {"source_id": identity["source_id"], "signal_epoch_id": epoch,
                              "channel_id": "MLII", "index": indices[-1], "tick": indices[-1],
                              "value": values[-1]}
        self._cursor = end
        self._complete_until = complete_until
        return result

    def read_annotations(self):
        """Pista RHYTHM independiente, intervalos originales completos del registro.

        #103 conserva un único JSONL para train y validation. Se verifica ese
        bundle autorizado, sin abrir señales de otros registros ni archivos ATR.
        """
        _authorize(self._record_id, self._split)
        sha = self._manifest["artifacts"]["intervals.jsonl"]
        payload = _read_pinned(self._authority, f"{SIGNAL_BASE}/intervals.jsonl", sha)
        seen, selected = set(), None
        for line in payload.splitlines():
            row = _json(line)
            if not isinstance(row, dict):
                raise ValueError("Fila de intervalos no es descriptor de registro.")
            rid = row.get("record_id")
            _authorize(rid, row.get("split"))
            if rid not in self._records or rid in seen:
                raise ValueError("Registro duplicado o no autorizado en intervalos.")
            if {k: v for k, v in row.items() if k != "episodes"} != self._records[rid]:
                raise ValueError("Descriptor de anotaciones distinto de la señal autorizada.")
            seen.add(rid)
            intervals, previous = [], 0
            episodes = row.get("episodes")
            if not isinstance(episodes, list):
                raise ValueError("Episodios deben ser una lista de intervalos originales.")
            for episode in episodes:
                if not isinstance(episode, dict):
                    raise ValueError("Intervalo original mal formado.")
                a, b, label = (episode.get(k) for k in ("start_sample", "end_sample", "label"))
                if (set(episode) != {"start_sample", "end_sample", "label"}
                        or type(a) is not int or type(b) is not int
                        or a != previous or not a < b <= row["samples_per_channel"]
                        or (label is not None and (not isinstance(label, str) or not label.startswith("(")
                                                   or len(label) < 2 or "\x00" in label))):
                    raise ValueError("Intervalos originales incoherentes o etiqueta inválida.")
                intervals.append({"start_tick": a, "end_tick": b, "label": label})
                previous = b
            if previous != row["samples_per_channel"]:
                raise ValueError("Intervalos no cubren el EOF original.")
            if rid == self._record_id:
                selected = intervals
        if seen != set(self._records):
            raise ValueError("Bundle de intervalos incompleto.")
        descriptor = self.describe()
        identity = descriptor["identity"]
        origin = f"{descriptor['provenance']['origin_ref']}#intervals.jsonl/record/{self._record_id}"
        result = {"annotation_set_id": f"{identity['source_id']}/rhythm/sha256:{sha}",
                  "version": "1.0.0", "origin_ref": origin, "hash": sha,
                  "source_id": identity["source_id"], "record_id": self._record_id,
                  "group_id": identity["group_id"], "clock_id": descriptor["timebase"]["clock_id"],
                  "signal_epoch_id": descriptor["signal_epoch_id"], "annotation_type": "rhythm",
                  "intervals": selected}
        json.dumps(result, allow_nan=False)
        return result


if __name__ == "__main__":
    import argparse
    argparse.ArgumentParser(description=__doc__).parse_args()
