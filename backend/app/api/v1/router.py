"""Router principal de la API v1.

Agrupa todos los routers de endpoints bajo el prefijo ``/api/v1``.
Para añadir nuevos recursos, basta con importar su router e
incluirlo aquí con ``api_router.include_router(...)``.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import ecg

# Prefijo global — todas las rutas hijas heredan /api/v1
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(ecg.router)