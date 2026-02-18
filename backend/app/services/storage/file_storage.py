import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.storage.base import StorageBackend

logger = logging.getLogger(__name__)


class FileStorage(StorageBackend):

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self.file_path = self.data_dir / "ecg_ingest.ndjson"
        self._ensure_data_dir()
        logger.info(f"FileStorage inicializado -> {self.file_path}")

    def _ensure_data_dir(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self.file_path.touch()

    @staticmethod
    def _serialize(record: dict[str, Any]) -> str:
        def default(obj: Any) -> str:
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Tipo no serializable: {type(obj)}")
        return json.dumps(record, default=default, ensure_ascii=False)

    async def append(self, record: dict[str, Any]) -> None:
        line = self._serialize(record)
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        logger.debug(f"Registro guardado: device_id={record.get('device_id')}")

    async def read_latest(self, n: int = 10) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            return []
        with open(self.file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        valid_lines = [l.strip() for l in lines if l.strip()]
        records = []
        for line in valid_lines[-n:]:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                logger.warning("Línea NDJSON inválida ignorada")
        return records