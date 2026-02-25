"""Endpoints HTTP para ingestión y consulta de señales ECG.

Expone dos rutas bajo el prefijo ``/ecg`` (montado en ``/api/v1``):

- **POST /ecg** — Recibe un registro ECG, lo valida y lo almacena.
- **GET /ecg/latest** — Devuelve los últimos *n* registros almacenados.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.models.ecg import ECGIngestResponse, ECGRecord
from app.services.storage.file_storage import FileStorage

logger = logging.getLogger(__name__)

# Router con prefijo /ecg — las rutas finales serán /api/v1/ecg y /api/v1/ecg/latest
router = APIRouter(prefix="/ecg", tags=["ECG"])

# Instancia del backend de almacenamiento (NDJSON en desarrollo)
storage = FileStorage()


@router.post("", response_model=ECGIngestResponse, status_code=201)
async def ingest_ecg(record: ECGRecord) -> ECGIngestResponse:
    """Recibe y almacena un registro de señal ECG.

    FastAPI valida automáticamente el body JSON contra el modelo
    ``ECGRecord``.  Si la validación falla (campos faltantes,
    derivaciones de distinta longitud, etc.), se devuelve HTTP 422.

    Args:
        record: Registro ECG validado por Pydantic.

    Returns:
        Confirmación con la marca temporal y el número de muestras.

    Raises:
        HTTPException (500): Si ocurre un error de I/O al almacenar.
    """
    logger.info(
        f"POST /ecg -> device_id={record.device_id}, "
        f"samples={len(record.lead_i)}, source={record.source}"
    )
    try:
        # Convertir modelo Pydantic a dict para almacenamiento genérico
        await storage.append(record.model_dump())
        return ECGIngestResponse(
            timestamp=record.timestamp,
            samples_per_lead=len(record.lead_i),
        )
    except Exception as e:
        logger.error(f"Error almacenando registro ECG: {e}")
        raise HTTPException(status_code=500, detail="Error interno al almacenar el registro")


@router.get("/latest", response_model=list[dict])
async def get_latest_ecg(
    n: Annotated[int, Query(ge=1, le=1000, description="Número de registros")] = 10,
) -> list[dict]:
    """Devuelve los últimos *n* registros ECG almacenados.

    Args:
        n: Cantidad de registros a devolver (1–1000, por defecto 10).
           Validado automáticamente por FastAPI.

    Returns:
        Lista de diccionarios con los registros, del más antiguo
        al más reciente.  Lista vacía si no hay registros.

    Raises:
        HTTPException (422): Si ``n`` está fuera del rango [1, 1000].
        HTTPException (500): Si ocurre un error de I/O al leer.
    """
    logger.info(f"GET /ecg/latest?n={n}")
    try:
        return await storage.read_latest(n)
    except Exception as e:
        logger.error(f"Error leyendo registros ECG: {e}")
        raise HTTPException(status_code=500, detail="Error interno al leer registros")