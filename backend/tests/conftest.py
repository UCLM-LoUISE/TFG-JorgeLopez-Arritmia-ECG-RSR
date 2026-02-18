"""
Fixtures compartidos para los tests de la API ECG.

Se crea un directorio temporal para cada test, evitando
escribir en el almacenamiento real (/data).
"""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

# Sobreescribir DATA_DIR ANTES de importar la app, para que
# FileStorage utilice un directorio temporal en lugar de /data.
os.environ["DATA_DIR"] = "/tmp/ecg_test_data"

from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_storage(tmp_path: object) -> Generator[None, None, None]:
    """Limpia el directorio de datos antes y después de cada test."""
    import shutil
    from pathlib import Path

    data_dir = Path(os.environ["DATA_DIR"])
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    yield
    if data_dir.exists():
        shutil.rmtree(data_dir)


@pytest.fixture()
def client() -> TestClient:
    """Cliente de test para la API FastAPI."""
    return TestClient(app)


@pytest.fixture()
def sample_ecg_payload() -> dict:
    """Payload válido de ejemplo con 10 muestras por derivación."""
    return {
        "device_id": "wemos-d1-001",
        "fs_hz": 360,
        "lead_i": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
        "lead_ii": [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1],
        "lead_iii": [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2],
        "source": "synthetic",
    }
