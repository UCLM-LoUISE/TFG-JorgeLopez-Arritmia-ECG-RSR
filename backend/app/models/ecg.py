from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class ECGRecord(BaseModel):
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
        lengths = {len(self.lead_i), len(self.lead_ii), len(self.lead_iii)}
        if len(lengths) > 1:
            raise ValueError(
                f"Las 3 derivaciones deben tener la misma longitud. "
                f"Recibidas: lead_i={len(self.lead_i)}, "
                f"lead_ii={len(self.lead_ii)}, lead_iii={len(self.lead_iii)}"
            )
        return self


class ECGIngestResponse(BaseModel):
    status: str = "ok"
    message: str = "Registro ECG almacenado correctamente"
    timestamp: datetime
    samples_per_lead: int