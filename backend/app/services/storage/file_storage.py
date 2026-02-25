"""Implementación de almacenamiento basada en fichero NDJSON.

NDJSON (Newline-Delimited JSON) escribe un objeto JSON por línea,
lo que permite *append* atómico sin necesidad de leer/reescribir
el fichero completo.  Esta implementación es provisional y será
reemplazada por InfluxDB en sprints posteriores.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.storage.base import StorageBackend

logger = logging.getLogger(__name__)


class FileStorage(StorageBackend):
    """Backend de almacenamiento que persiste registros ECG en NDJSON.

    Cada registro se serializa como una línea JSON independiente
    dentro del fichero ``ecg_ingest.ndjson``, ubicado en el
    directorio configurado por ``DATA_DIR``.

    Attributes:
        data_dir: Directorio raíz de almacenamiento.
        file_path: Ruta absoluta al fichero NDJSON.
    """

    def __init__(self, data_dir: str | None = None) -> None:
        """Inicializa el almacenamiento y crea el directorio si no existe.

        Args:
            data_dir: Ruta al directorio de datos.  Si es ``None``,
                      se usa ``settings.DATA_DIR`` (variable de entorno).
        """
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self.file_path = self.data_dir / "ecg_ingest.ndjson"
        self._ensure_data_dir()
        logger.info(f"FileStorage inicializado -> {self.file_path}")

    def _ensure_data_dir(self) -> None:
        """Crea el directorio y el fichero NDJSON si no existen."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self.file_path.touch()

    @staticmethod
    def _serialize(record: dict[str, Any]) -> str:
        """Convierte un diccionario a cadena JSON de una línea.

        Maneja la serialización de objetos ``datetime`` a formato
        ISO 8601 mediante un serializador personalizado.

        Args:
            record: Diccionario con los campos del registro ECG.

        Returns:
            Cadena JSON sin saltos de línea.

        Raises:
            TypeError: Si el diccionario contiene tipos no serializables.
        """
        def default(obj: Any) -> str:
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Tipo no serializable: {type(obj)}")
        return json.dumps(record, default=default, ensure_ascii=False)

    async def append(self, record: dict[str, Any]) -> None:
        """Añade un registro al final del fichero NDJSON.

        Args:
            record: Diccionario con los campos del modelo ECGRecord.
        """
        line = self._serialize(record)
        # Modo 'a' (append) — no necesita leer el fichero existente
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        logger.debug(f"Registro guardado: device_id={record.get('device_id')}")

    async def read_latest(self, n: int = 10) -> list[dict[str, Any]]:
        """Lee los últimos *n* registros del fichero NDJSON.

        Args:
            n: Número máximo de registros a devolver.

        Returns:
            Lista de diccionarios con los registros más recientes.
            Lista vacía si el fichero no existe o está vacío.
        """
        if not self.file_path.exists():
            return []
        with open(self.file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # Filtrar líneas vacías y tomar solo las últimas n
        valid_lines = [l.strip() for l in lines if l.strip()]
        records = []
        for line in valid_lines[-n:]:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                # Líneas corruptas se ignoran para no bloquear la lectura
                logger.warning("Línea NDJSON inválida ignorada")
        return records