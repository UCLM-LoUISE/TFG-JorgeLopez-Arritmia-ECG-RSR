from abc import ABC, abstractmethod
from typing import Any


class StorageBackend(ABC):

    @abstractmethod
    async def append(self, record: dict[str, Any]) -> None:
        ...

    @abstractmethod
    async def read_latest(self, n: int = 10) -> list[dict[str, Any]]:
        ...