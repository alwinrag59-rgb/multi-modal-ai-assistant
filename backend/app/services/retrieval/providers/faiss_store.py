import os
import pickle
import numpy as np
from app.services.retrieval.providers.base import BaseVectorStoreProvider

class FAISSVectorStore(BaseVectorStoreProvider):
    """FAISS (Facebook AI Similarity Search) vector store implementation."""

    def __init__(self, dimension: int = 768):
        self.dimension = dimension
        self._faiss_index = None
        self._vectors = []
        self._ids = []
        self._init_faiss()

    def _init_faiss(self):
        """Initializes FAISS IndexIDMap / IndexFlatIP if faiss is installed."""
        try:
            import faiss
            flat_index = faiss.IndexFlatIP(self.dimension)
            self._faiss_index = faiss.IndexIDMap(flat_index)
        except Exception:
            self._faiss_index = False  # Mark unavailable for NumPy fallback

    def insert(self, vectors: np.ndarray, vector_ids: list[int]) -> list[int]:
        """Inserts a batch of vectors with associated integer IDs into vector index."""
        if len(vectors) == 0:
            return []

        vectors = np.array(vectors, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)

        # Normalize for Cosine / Inner Product similarity
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        normalized = vectors / norms

        if self._faiss_index:
            try:
                ids_arr = np.array(vector_ids, dtype=np.int64)
                self._faiss_index.add_with_ids(normalized, ids_arr)
            except Exception:
                pass

        # Maintain NumPy fallback store
        for i, vec in enumerate(normalized):
            vid = vector_ids[i]
            if vid in self._ids:
                idx = self._ids.index(vid)
                self._vectors[idx] = vec
            else:
                self._vectors.append(vec)
                self._ids.append(vid)

        return vector_ids

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[tuple[int, float]]:
        """Performs nearest-neighbor search, returning list of (vector_id, similarity_score) tuples."""
        if len(self._ids) == 0:
            return []

        q = np.array(query_vector, dtype=np.float32).flatten()
        q_norm = np.linalg.norm(q)
        if q_norm > 0:
            q = q / q_norm

        if self._faiss_index:
            try:
                q_batch = np.array([q], dtype=np.float32)
                scores, indices = self._faiss_index.search(q_batch, top_k)
                results = []
                for score, vid in zip(scores[0], indices[0]):
                    if vid != -1:
                        results.append((int(vid), float(score)))
                if results:
                    return results
            except Exception:
                pass

        # NumPy Cosine Similarity fallback
        vectors_mat = np.array(self._vectors, dtype=np.float32)
        scores = np.dot(vectors_mat, q)
        
        top_indices = np.argsort(scores)[::-1][:top_k]
        results = []
        for idx in top_indices:
            results.append((int(self._ids[idx]), float(scores[idx])))
        return results

    def save(self, file_path: str) -> None:
        """Persists vector index and ID metadata to disk file."""
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        if self._faiss_index:
            try:
                import faiss
                faiss.write_index(self._faiss_index, file_path)
            except Exception:
                pass

        # Save metadata pickle file alongside
        meta_path = file_path + ".meta"
        with open(meta_path, "wb") as f:
            pickle.dump({"ids": self._ids, "vectors": self._vectors}, f)

    def load(self, file_path: str) -> None:
        """Loads vector index and metadata from disk file."""
        if os.path.exists(file_path):
            if self._faiss_index:
                try:
                    import faiss
                    self._faiss_index = faiss.read_index(file_path)
                except Exception:
                    pass

        meta_path = file_path + ".meta"
        if os.path.exists(meta_path):
            with open(meta_path, "rb") as f:
                data = pickle.load(f)
                self._ids = data.get("ids", [])
                self._vectors = data.get("vectors", [])
