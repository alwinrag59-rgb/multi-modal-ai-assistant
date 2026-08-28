from abc import ABC, abstractmethod
import numpy as np

class BaseEmbeddingProvider(ABC):
    """Abstract interface for text embedding models."""

    @abstractmethod
    def get_dimension(self) -> int:
        """Returns vector dimension produced by this embedding model."""
        pass

    @abstractmethod
    def embed_text(self, text: str) -> np.ndarray:
        """Generates embedding vector for a single text string."""
        pass

    @abstractmethod
    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """Generates embedding vectors for a batch of text strings."""
        pass


class BaseVectorStoreProvider(ABC):
    """Abstract interface for vector databases (FAISS, Qdrant, Milvus, OpenSearch)."""

    @abstractmethod
    def insert(self, vectors: np.ndarray, vector_ids: list[int]) -> list[int]:
        """Inserts vectors with associated integer IDs into index."""
        pass

    @abstractmethod
    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[tuple[int, float]]:
        """Performs nearest-neighbor search, returning (vector_id, similarity_score) tuples."""
        pass

    @abstractmethod
    def save(self, file_path: str) -> None:
        """Persists vector index to disk file."""
        pass

    @abstractmethod
    def load(self, file_path: str) -> None:
        """Loads vector index from disk file."""
        pass


class BaseReRankProvider(ABC):
    """Abstract interface for CrossEncoder re-ranking models."""

    @abstractmethod
    def rerank(self, query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
        """Reranks candidate evidence objects, adding fine-grained rerank_score."""
        pass
