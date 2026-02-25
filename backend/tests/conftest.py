"""
Fixtures compartidos para los tests de la API ECG.

Estrategia de aislamiento:
    1. Se sobreescribe ``DATA_DIR`` **antes** de importar la app, ya que
       ``FileStorage`` se instancia en tiempo de importación y lee
       ``settings.DATA_DIR`` en su ``__init__``.  Si se hiciera después,
       el storage ya apuntaría a ``/data`` (producción).
    2. El fixture ``_clean_storage`` (autouse) borra y recrea el
       directorio temporal antes y después de cada test, garantizando
       que ningún test dependa del estado dejado por otro.
"""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

# ── IMPORTANTE: setear DATA_DIR ANTES de importar la app ──────────────
# FileStorage se inicializa al importar endpoints/ecg.py, que ocurre
# al importar app.main.  Si DATA_DIR no está seteado aquí primero,
# el storage apuntará a /data (volúmen Docker de producción).
os.environ["DATA_DIR"] = "/tmp/ecg_test_data"

from app.main import app  # noqa: E402  (import debe ir después del environ)


@pytest.fixture(autouse=True)
def _clean_storage(tmp_path: object) -> Generator[None, None, None]:
    """Limpia el directorio de datos antes y después de cada test.

    Es ``autouse=True``, por lo que se ejecuta automáticamente
    en todos los tests sin necesidad de inyectarlo explícitamente.
    El parámetro ``tmp_path`` se acepta por convención de pytest
    pero no se usa directamente (usamos un directorio fijo para
    que coincida con el que ``FileStorage`` ya inicializó).

    Yields:
        Control al test individual.
    """
    import shutil
    from pathlib import Path

    data_dir = Path(os.environ["DATA_DIR"])
    # Limpiar estado previo
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    yield
    # Limpiar estado posterior para no dejar residuos
    if data_dir.exists():
        shutil.rmtree(data_dir)


@pytest.fixture()
def client() -> TestClient:
    """Crea un cliente HTTP de test para la API FastAPI.

    Usa ``TestClient`` de Starlette/FastAPI, que ejecuta las
    peticiones en memoria sin necesidad de levantar un servidor real.

    Returns:
        Instancia de TestClient conectada a la app.
    """
    return TestClient(app)


@pytest.fixture()
def sample_ecg_payload() -> dict:
    """Genera un payload válido de ejemplo con 10 muestras por derivación.

    Los valores son secuenciales para facilitar la verificación
    en los tests de preservación de datos.

    Returns:
        Diccionario listo para enviar como body JSON a POST /ecg.
    """
    return {
        "device_id": "wemos-d1-001",
        "fs_hz": 360,
        "lead_i": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
        "lead_ii": [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1],
        "lead_iii": [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2],
        "source": "synthetic",
    }
