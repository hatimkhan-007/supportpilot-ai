"""Vector store abstraction. Implement ``VectorStore`` to swap the backend."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class VectorRecord:
    id: str
    embedding: list[float]
    text: str
    metadata: dict[str, str | int | float | bool] = field(default_factory=dict)


@dataclass(frozen=True)
class VectorHit:
    id: str
    text: str
    metadata: dict[str, str | int | float | bool]
    score: float  # cosine similarity, higher is more similar


class VectorStore(ABC):
    """Tenant-scoped vector storage.

    Every operation takes a ``business_id``: an implementation must never
    return or modify another business's vectors.
    """

    @abstractmethod
    def upsert(self, business_id: int, records: list[VectorRecord]) -> None: ...

    @abstractmethod
    def query(
        self, business_id: int, embedding: list[float], top_k: int
    ) -> list[VectorHit]:
        """Return up to ``top_k`` most similar records, best first."""

    @abstractmethod
    def delete_document(self, business_id: int, document_id: int) -> None: ...

    @abstractmethod
    def delete_business(self, business_id: int) -> None: ...
