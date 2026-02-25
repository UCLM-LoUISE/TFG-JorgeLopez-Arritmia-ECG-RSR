"""Punto de entrada de la aplicación FastAPI.

Configura:
    - Logging global con formato y nivel desde ``settings.LOG_LEVEL``.
    - Ciclo de vida (*lifespan*) para logs de arranque/parada.
    - Middleware CORS para permitir peticiones desde cualquier origen.
    - Montaje del router de la API v1.
    - Endpoint ``/health`` para comprobación de disponibilidad.
"""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings

# ── Configuración global de logging ────────────────────────────
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Gestiona el ciclo de vida de la aplicación.

    El código antes de ``yield`` se ejecuta al arrancar (startup);
    el código después de ``yield`` se ejecutaría al parar (shutdown).
    Sustituye al patrón deprecated ``@app.on_event("startup")``.

    Args:
        app: Instancia de FastAPI inyectada automáticamente.
    """
    logger.info(f"{settings.APP_NAME} v{settings.APP_VERSION} iniciada")
    logger.info(f"Data dir: {settings.DATA_DIR}")
    yield


# ── Instancia principal de FastAPI ───────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="API REST para ingestión y consulta de señales ECG de 3 derivaciones.",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS permisivo — restringir allow_origins en producción
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar todos los endpoints de /api/v1
app.include_router(api_router)


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """Comprueba que la API está operativa.

    Returns:
        Dict con el estado, nombre y versión de la aplicación.
    """
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}