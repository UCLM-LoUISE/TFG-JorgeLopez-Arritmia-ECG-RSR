"""Referencias corregidas #121: bytes, identidad y bordes, sin E/S implícita.

El decoder NUM/SUB conserva las funciones revisadas de la candidata histórica.
La lectura autorizada, hashes y particiones corresponden al lector inyectado.
Los errores de identidad/lectura son técnicos, nunca referencias difíciles.
El cargador de corrección limita sus entradas a 208/210/203. Su uso con datos
reales requiere autorización expresa para la operación. La recuperación de
resultados completos nunca necesita volver a abrir las referencias.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import re

import numpy as np
import wfdb
from wfdb.io import annotation

from evaluation_guards import DEVELOPMENT_RECORDS
import qrs_metrics as evaluation

_FS_NOTE = re.compile(r"## time resolution: ([0-9]+(?:\.[0-9]+)?)")
_CUSTOM_LABEL = re.compile(r"[0-9]+\s+\S+\s+.+")


def _validate_framing(pairs):
    """Recorre palabras, saltando solo los bytes declarados de SKIP y AUX.

    La función WFDB presupone framing válido y puede saltar más allá de EOF.
    Este recorrido acotado valida sus precondiciones sin interpretar muestras
    ni modificar el parser aprobado. Cada paso consume al menos una palabra.
    """
    end, index = len(pairs) - 1, 0
    while index < end:
        # SKIP ocupa indicador + dos palabras de desplazamiento; necesita
        # después otro SKIP o una palabra de anotación, nunca solo EOF.
        while int(pairs[index, 1]) >> 2 == 59:
            if (int(pairs[index, 0]) != 0 or int(pairs[index, 1]) & 3
                    or index + 3 >= end):
                raise ValueError("Framing WFDB: SKIP truncado o ambiguo.")
            index += 3
        code = int(pairs[index, 1]) >> 2
        if code >= 59:
            raise ValueError("Framing WFDB: campo extra sin anotación previa.")
        if int(pairs[index, 0]) == 0 and int(pairs[index, 1]) == 0:
            raise ValueError("Framing WFDB: terminador anterior al final.")
        index += 1
        seen = set()
        while index < end and int(pairs[index, 1]) >> 2 > 59:
            code = int(pairs[index, 1]) >> 2
            # NUM/SUB son signed char. Python escribe el byte bajo con
            # extensión cero, mientras C extiende el signo dentro de DATA.
            # Se conservan ambas representaciones y se rechazan extensiones
            # 01/10 y 11 sobre un byte bajo positivo. CHN/AUX siguen unsigned.
            extension = int(pairs[index, 1]) & 3
            negative_byte = bool(int(pairs[index, 0]) & 128)
            signed_extra = code in (60, 61)
            valid_extension = (extension == 0 or
                               (signed_extra and negative_byte and extension == 3))
            if code in seen or not valid_extension:
                raise ValueError("Framing WFDB: campo extra repetido o ambiguo.")
            seen.add(code)
            if code == 63:
                length = int(pairs[index, 0])
                words = (length + 1) // 2
                if index + 1 + words > end:
                    raise ValueError("Framing WFDB: AUX truncado o consume el terminador.")
                if length % 2 and int(pairs[index + words, 1]) != 0:
                    raise ValueError("Framing WFDB: padding AUX debe ser cero.")
                index += 1 + words
            else:
                index += 1


def _validate_definitions(definitions, auxiliary):
    """Examina índices reales, sin el bucle defectuoso de WFDB para notas ##."""
    found_fs = False
    for index in sorted(definitions):
        note = auxiliary[index]
        stripped = note.strip()
        match = _FS_NOTE.fullmatch(stripped)
        if match:
            if found_fs or Decimal(match.group(1)) != 360:
                raise ValueError("Referencia: reloj declarado distinto de 360 Hz o duplicado.")
            found_fs = True
        elif ("annotation type definitions" in stripped
              or "end of definitions" in stripped
              or _CUSTOM_LABEL.fullmatch(stripped)):
            raise ValueError("Definición de símbolos personalizada fuera del mapping aprobado.")
        elif stripped.startswith("##"):
            raise ValueError("Metadata de referencia ## desconocida o malformada.")


def decode_reference_bytes(payload, record_id):
    """Devuelve muestras absolutas/símbolos estándar sin leer archivos.

    Acepta el terminador vacío y conserva el primer beat, incluso en muestra
    cero. Campos adicionales no cambian la identidad de los eventos. Bytes
    truncados/ambiguos, símbolos desconocidos y definiciones no aprobadas son
    ValueError: el orquestador podrá conservar la referencia no evaluable.
    """
    if wfdb.__version__ != "4.3.1":
        raise ValueError("Se requiere el decoder WFDB congelado 4.3.1.")
    if (type(record_id) is not str or not record_id.strip()
            or record_id != record_id.strip()):
        raise ValueError("record_id: identidad textual explícita requerida.")
    if (not isinstance(payload, bytes) or len(payload) < 2 or len(payload) % 2
            or payload[-2:] != b"\x00\x00"):
        raise ValueError("Anotaciones truncadas o sin terminador WFDB.")
    try:
        pairs = np.frombuffer(payload, dtype=np.uint8).reshape(-1, 2)
        _validate_framing(pairs)
        fields = annotation.proc_ann_bytes(pairs, None)
        if len(fields) != 6 or len({len(value) for value in fields}) != 1:
            raise ValueError("Framing WFDB: campos de anotación desalineados.")
        samples, codes, subtypes, channels, numbers, auxiliary = fields
        # get_special_inds compara arrays contra escalares. Proporcionamos
        # arrays explícitos y respetamos los índices originales que devuelve.
        definitions, remove = annotation.get_special_inds(
            np.asarray(samples, dtype=np.int64), np.asarray(codes, dtype=np.int64), auxiliary)
        _validate_definitions(definitions, auxiliary)
        samples, codes, _, _, _, _ = annotation.rm_empty_indices(
            remove, samples, codes, subtypes, channels, numbers, auxiliary)
        mapping = {int(row.label_store): row.symbol for row in annotation.ann_label_table.itertuples()}
        if any(code not in mapping for code in codes):
            raise ValueError("Código de anotación desconocido, sin conversión a beat N.")
        return {"samples": [int(value) for value in samples],
                "symbols": [mapping[code] for code in codes],
                "record_id": record_id, "sample_origin": 0}
    except (IndexError, TypeError, OverflowError) as error:
        raise ValueError("Framing WFDB de referencia inválido.") from error


class ReferenceNotEvaluable(ValueError):
    """Referencia autorizada no evaluable, con motivo y evidencia explícitos."""

    def __init__(self, reason, *, unknown_annotations=None, detail=None):
        self.reason = reason
        self.unknown_annotations = deepcopy(unknown_annotations or [])
        self.detail = detail
        super().__init__(reason if detail is None else f"{reason}:{detail}")


def _row_identity(row):
    if not isinstance(row, dict):
        raise TypeError("La ventana de referencia debe ser un diccionario.")
    rid = row["record_id"]
    if type(rid) is not str or not rid.strip() or rid != rid.strip():
        raise ValueError("record_id: identidad textual explícita requerida.")
    split = row["split"]
    if split not in DEVELOPMENT_RECORDS or rid not in DEVELOPMENT_RECORDS[split]:
        raise PermissionError("Referencia fuera de la partición de desarrollo autorizada.")
    start = evaluation._evaluation_integer(row["start_sample"], "start_sample")
    end = evaluation._evaluation_integer(row["end_sample"], "end_sample")
    if end - start != evaluation.WINDOW_SAMPLES:
        raise ValueError("La ventana de referencia debe tener 3.600 muestras.")
    evaluation._evaluation_check_fs(row["fs_hz"])
    clock = f"mitbih_original/1.0.0/{rid}/epoch_0"
    if row["clock_id"] != clock:
        raise ValueError("Reloj de ventana incompatible con el registro de referencia.")
    return rid, split, start, end, clock


def _check_declared_clock(payload):
    """Comprueba el reloj fuera de NA, usando el framing candidato.

    Conserva la frontera del adaptador histórico. Si el framing impide
    inspeccionar la declaración, el decoder expresa ese formato como NA.
    Un reloj válido de otro dominio, o duplicado, sigue siendo fallo técnico.
    """
    if len(payload) < 2 or len(payload) % 2 or payload[-2:] != b"\x00\x00":
        return
    try:
        pairs = np.frombuffer(payload, dtype=np.uint8).reshape(-1, 2)
        _validate_framing(pairs)
        fields = annotation.proc_ann_bytes(pairs, None)
        if len(fields) != 6 or len({len(value) for value in fields}) != 1:
            return
        samples, codes, _, _, _, auxiliary = fields
        definitions, _ = annotation.get_special_inds(
            np.asarray(samples, dtype=np.int64), np.asarray(codes, dtype=np.int64), auxiliary)
        notes = [auxiliary[index].strip() for index in sorted(definitions)]
    except (ValueError, IndexError, TypeError, OverflowError):
        return
    clocks = [match.group(1) for note in notes
              if (match := _FS_NOTE.fullmatch(note)) is not None]
    if len(clocks) > 1 or any(Decimal(value) != evaluation.FS for value in clocks):
        raise ValueError("Referencia: reloj declarado distinto de 360 Hz o duplicado.")


class DevelopmentReferenceLoader:
    """Carga un registro autorizado; conserva como máximo un registro en memoria."""

    allowed_records = None

    def __init__(self, reader):
        self.reader = reader
        self._cache_key = None
        self._cache = None

    def __call__(self, row):
        rid, split, _, _, _ = _row_identity(row)
        # Entorno e identidad no son anotaciones difíciles. Su validación debe
        # preceder al decoder y también a la reutilización de su caché.
        key = (split, rid)
        if self.allowed_records is not None and key not in self.allowed_records:
            raise PermissionError("Referencia fuera de la allowlist de reevaluación técnica.")
        evaluation.validate_reference_mapping()
        if key != self._cache_key:
            # Autorización, hash y E/S están deliberadamente fuera de la captura.
            payload = self.reader.read_bytes(
                f"ml/data/raw/mitbih_original/1.0.0/{rid}.atr",
                split=split, kind="beat_reference")
            if not isinstance(payload, bytes):
                raise TypeError("El lector autorizado debe entregar bytes íntegros.")
            _check_declared_clock(payload)
            try:
                raw = decode_reference_bytes(payload, rid)
            except ValueError as error:
                raise ReferenceNotEvaluable("decoder_reference_format", detail=str(error)) from error
            self._cache_key, self._cache = key, raw
        return deepcopy(self._cache)


AUTHORIZED_REFERENCE_RECORDS = frozenset({
    ("train", "208"), ("train", "210"), ("validation", "203"),
})


class CandidateDevelopmentReferenceLoader(DevelopmentReferenceLoader):
    """Decoder corregido, restringido a las tres referencias NA históricas."""

    allowed_records = AUTHORIZED_REFERENCE_RECORDS


def prepare_reference_window(raw, row):
    """Aplica el filtro congelado con una captura limitada a sus casos NA.

    Valida estructura/identidad antes de tratar símbolos desconocidos o beats
    duplicados. No invoca el matcher ni los evaluadores QRS/RR.
    """
    rid, _, start, end, clock = _row_identity(row)
    if not isinstance(raw, dict):
        raise TypeError("La referencia debe ser un diccionario.")
    if type(raw["record_id"]) is not str or raw["record_id"] != rid:
        raise ValueError("Referencia de otro registro; compartir grupo no comparte reloj.")
    origin = evaluation._evaluation_integer(raw["sample_origin"], "sample_origin")
    if "fs_hz" in raw:
        evaluation._evaluation_check_fs(raw["fs_hz"])
    if "clock_id" in raw and raw["clock_id"] != clock:
        raise ValueError("Reloj de referencia incompatible con el registro de la ventana.")
    times = evaluation._evaluation_integers(raw["samples"], "annotation_samples")
    symbols = raw["symbols"]
    if isinstance(symbols, (str, bytes)):
        raise ValueError("symbols debe ser una secuencia alineada.")
    labels = list(symbols)
    if len(times) != len(labels) or any(not isinstance(symbol, str) for symbol in labels):
        raise ValueError("Símbolos y muestras deben estar alineados y ser textuales.")
    if any(right < left for left, right in zip(times, times[1:])):
        raise ValueError("Anotaciones desordenadas; no se reparan silenciosamente.")
    mapping = {entry["symbol"]: entry for entry in evaluation.validate_reference_mapping()}
    inside = [index for index, sample in enumerate(times) if start <= sample + origin < end]
    if all(labels[index] in mapping for index in inside):
        included = [times[index] + origin for index in inside if mapping[labels[index]]["include"]]
        if len(included) != len(set(included)):
            raise ReferenceNotEvaluable("duplicate_reference_beats")
    try:
        return evaluation.filter_reference_annotations(
            times, labels, start_sample=start, end_sample=end, sample_origin=origin,
            annotation_record_id=raw["record_id"], expected_record_id=rid)
    except evaluation.UnknownReferenceSymbol as error:
        raise ReferenceNotEvaluable("unknown_reference_symbol",
                                    unknown_annotations=error.unknown_annotations) from error
