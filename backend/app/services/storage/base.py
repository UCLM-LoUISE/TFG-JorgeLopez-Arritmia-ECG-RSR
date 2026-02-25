"""Interfaz abstracta para backends de almacenamiento (patrón Strategy).

Permite desacoplar la lógica de negocio del mecanismo de
persistencia concreto.  Actualmente se implementa con NDJSON
(:class:`~app.services.storage.file_storage.FileStorage`); en
sprints posteriores se añadirá InfluxDB sin modificar los
endpoints que consumen esta interfaz.
"""

from abc import ABC, abstractmethod
from typing import Any


class StorageBackend(ABC):
    """Contrato que debe cumplir cualquier backend de almacenamiento.

    Las subclases deben implementar :meth:`append` para escritura
    y :meth:`read_latest` para lectura de los registros más recientes.
    """

    @abstractmethod
    async def append(self, record: dict[str, Any]) -> None:
        """Persiste un registro ECG.

        Args:
            record: Diccionario con los campos del modelo ECGRecord.
        """
        ...

    @abstractmethod
    async def read_latest(self, n: int = 10) -> list[dict[str, Any]]:
        """Devuelve los últimos *n* registros almacenados.

        Args:
            n: Cantidad máxima de registros a devolver (por defecto 10).

        Returns:
            Lista de diccionarios, ordenados del más antiguo al más reciente.
        """
        ...