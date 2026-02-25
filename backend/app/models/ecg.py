"""Modelos Pydantic para señales ECG de 3 derivaciones.

Define los esquemas de validación para la entrada (ECGRecord)
y la respuesta (ECGIngestResponse) de la API de ingestión.
FastAPI utiliza estos modelos para serializar/deserializar
automáticamente los cuerpos JSON de las peticiones.
"""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class ECGRecord(BaseModel):
    """Registro de señal ECG recibido desde un dispositivo o generador.

    Contiene las 3 derivaciones estándar (I, II, III) del triángulo
    de Einthoven, junto con metadatos del dispositivo emisor.

    Attributes:
        device_id: Identificador único del dispositivo (e.g. "wemos-d1-001").
        timestamp: Marca temporal UTC; se genera automáticamente si no se envía.
        fs_hz: Frecuencia de muestreo en Hz (opcional, entre 1 y 10 000).
        lead_i: Muestras de la derivación I (electrodo R).
        lead_ii: Muestras de la derivación II (electrodo V).
        lead_iii: Muestras de la derivación III (electrodo A).
        source: Origen de los datos: ``synthetic``, ``device`` o ``dataset``.
    """

    device_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Identificador único del dispositivo ECG",
        examples=["wemos-d1-001"],
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Marca temporal UTC",
    )
    fs_hz: Optional[int] = Field(
        default=None,
        ge=1,
        le=10000,
        description="Frecuencia de muestreo en Hz",
    )
    lead_i: list[float] = Field(
        ..., min_length=1, description="Derivación I (electrodo R)"
    )
    lead_ii: list[float] = Field(
        ..., min_length=1, description="Derivación II (electrodo V)"
    )
    lead_iii: list[float] = Field(
        ..., min_length=1, description="Derivación III (electrodo A)"
    )
    source: str = Field(
        default="synthetic",
        description="Origen de los datos: synthetic, device, dataset",
    )

    @model_validator(mode="after")
    def validate_leads_same_length(self) -> "ECGRecord":
        """Valida que las 3 derivaciones tengan la misma longitud.

        Se ejecuta después de la validación individual de cada campo.
        Si las longitudes difieren, se lanza ``ValueError`` con detalle
        de las longitudes recibidas, que FastAPI convierte en HTTP 422.

        Returns:
            La instancia validada sin modificar.

        Raises:
            ValueError: Si las derivaciones tienen distinto número de muestras.
        """
        lengths = {len(self.lead_i), len(self.lead_ii), len(self.lead_iii)}
        if len(lengths) > 1:
            raise ValueError(
                f"Las 3 derivaciones deben tener la misma longitud. "
                f"Recibidas: lead_i={len(self.lead_i)}, "
                f"lead_ii={len(self.lead_ii)}, lead_iii={len(self.lead_iii)}"
            )
        return self


class ECGIngestResponse(BaseModel):
    """Respuesta tras almacenar un registro ECG exitosamente.

    Attributes:
        status: Siempre ``"ok"`` si la operación fue exitosa.
        message: Mensaje descriptivo de confirmación.
        timestamp: Marca temporal del registro almacenado.
        samples_per_lead: Número de muestras por derivación.
    """

    status: str = "ok"
    message: str = "Registro ECG almacenado correctamente"
    timestamp: datetime
    samples_per_lead: int