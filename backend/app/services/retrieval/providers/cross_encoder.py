import numpy as np
from app.services.retrieval.providers.base import BaseReRankProvider

class CrossEncoderReRanker(BaseReRankProvider):
    """CrossEncoder re-ranking provider implementation scoring query-document pairs."""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        self.model_name = model_name
        self._encoder = None

    def _get_encoder(self):
        """Lazy load CrossEncoder model if available."""
        if self._encoder is None:
            try:
                from sentence_transformers import CrossEncoder
                self._encoder = CrossEncoder(self.model_name)
            except Exception:
                self._encoder = False  # Mark unavailable for fallback
        return self._encoder

    def rerank(self, query: str, candidates: list[dict], top_k: int = 5) -> list[dict]:
        """Reranks candidate evidence objects using CrossEncoder relevance scores."""
        if not candidates:
            return []

        encoder = self._get_encoder()
        query_text = query.strip()

        if encoder:
            try:
                pairs = [[query_text, c.get("content", "")] for c in candidates]
                scores = encoder.predict(pairs)
                
                # Apply sigmoid normalization to scores
                sigmoids = 1.0 / (1.0 + np.exp(-np.array(scores)))
                
                for i, c in enumerate(candidates):
                    c["rerank_score"] = round(float(sigmoids[i]), 4)
                    
                sorted_candidates = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
                return sorted_candidates[:top_k]
            except Exception:
                pass

        # Fallback Lexical Word-Overlap Re-ranker
        q_words = set(query_text.lower().split())
        for c in candidates:
            c_text = c.get("content", "").lower()
            c_words = set(c_text.split())
            overlap = len(q_words.intersection(c_words))
            base_score = float(c.get("score", 0.5))
            
            # Combine initial similarity score with lexical word overlap ratio
            overlap_ratio = overlap / float(max(1, len(q_words)))
            rerank_score = round(min(1.0, 0.6 * base_score + 0.4 * overlap_ratio), 4)
            c["rerank_score"] = rerank_score

        sorted_candidates = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
        return sorted_candidates[:top_k]
