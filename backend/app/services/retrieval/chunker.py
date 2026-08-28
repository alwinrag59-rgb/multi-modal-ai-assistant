import re

class TextChunker:
    """Recursive sentence-boundary text chunker with token overlap support."""

    def __init__(self, chunk_size: int = 256, chunk_overlap: int = 32):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def estimate_tokens(self, text: str) -> int:
        """Estimates token length using word count multiplier heuristic."""
        if not text:
            return 0
        return int(len(text.split()) * 1.3) + 1

    def split_text(self, text: str) -> list[dict]:
        """Recursively splits text on sentence/paragraph boundaries into overlapping chunks."""
        cleaned_text = text.strip()
        if not cleaned_text:
            return []

        # Sentence boundary regex
        sentences = re.split(r'(?<=[.!?])\s+', cleaned_text)
        
        chunks = []
        current_words = []
        current_tokens = 0
        chunk_idx = 0

        for sentence in sentences:
            sentence_words = sentence.split()
            sentence_tokens = int(len(sentence_words) * 1.3) + 1

            if current_tokens + sentence_tokens > self.chunk_size and current_words:
                chunk_str = " ".join(current_words)
                chunks.append({
                    "chunk_index": chunk_idx,
                    "content": chunk_str,
                    "token_count": self.estimate_tokens(chunk_str)
                })
                chunk_idx += 1

                # Retain overlap words
                overlap_count = min(len(current_words), self.chunk_overlap)
                current_words = current_words[-overlap_count:]
                current_tokens = int(len(current_words) * 1.3)

            current_words.extend(sentence_words)
            current_tokens += sentence_tokens

        if current_words:
            chunk_str = " ".join(current_words)
            chunks.append({
                "chunk_index": chunk_idx,
                "content": chunk_str,
                "token_count": self.estimate_tokens(chunk_str)
            })

        return chunks
