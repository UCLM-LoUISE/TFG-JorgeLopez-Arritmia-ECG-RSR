import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.models.ecg import ECGIngestResponse, ECGRecord
from app.services.storage.file_storage import FileStorage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ecg", tags=["ECG"])
storage = FileStorage()


@router.post("", response_model=ECGIngestResponse, status_code=201)
async def ingest_ecg(record: ECGRecord) -> ECGIngestResponse:
    logger.info(
        f"POST /ecg -> device_id={record.device_id}, "
        f"samples={len(record.lead_i)}, source={record.source}"
    )
    try:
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
    logger.info(f"GET /ecg/latest?n={n}")
    try:
        return await storage.read_latest(n)
    except Exception as e:
        logger.error(f"Error leyendo registros ECG: {e}")
        raise HTTPException(status_code=500, detail="Error interno al leer registros")