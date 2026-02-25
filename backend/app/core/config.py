"""Configuración centralizada de la aplicación.

Utiliza pydantic-settings para cargar variables de entorno
(o del fichero .env) con validación de tipos automática.
Todos los módulos importan la instancia ``settings`` de este
módulo para acceder a la configuración de forma consistente.
"""

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Parámetros de configuración de la API ECG.

    Cada atributo se puede sobreescribir con una variable de
    entorno del mismo nombre (case-sensitive).  Los valores
    por defecto son aptos para desarrollo local con Docker.
    """

    model_config = ConfigDict(env_file=".env", case_sensitive=True)

    # ── Metadatos de la aplicación ──────────────────────────
    APP_NAME: str = "ECG-Arritmia API"
    APP_VERSION: str = "0.1.0"

    # ── Almacenamiento ──────────────────────────────────────
    DATA_DIR: str = "/data"  # Ruta del volumen Docker para datos persistentes

    # ── Servidor (reservados para arranque programático) ────
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # ── Logging ─────────────────────────────────────────────
    LOG_LEVEL: str = "info"  # Niveles válidos: debug, info, warning, error


# Instancia global — se importa como ``from app.core.config import settings``
settings = Settings()