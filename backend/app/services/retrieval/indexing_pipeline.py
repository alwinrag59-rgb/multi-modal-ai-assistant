import os
import json
import uuid
from sqlalchemy.orm import Session

from app.models.models import (
    KnowledgeDocument,
    KnowledgeChunk,
    EmbeddingMetadata
)
from app.repositories.retrieval_repository import RetrievalRepository
from app.services.retrieval.chunker import TextChunker
from app.services.retrieval.providers.bge_embeddings import BGEEmbeddingProvider
from app.services.retrieval.providers.faiss_store import FAISSVectorStore

INDEX_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../vector_store/faiss_index.bin"))

# Global singleton vector store instance
global_vector_store = FAISSVectorStore(dimension=768)
if os.path.exists(INDEX_FILE_PATH):
    try:
        global_vector_store.load(INDEX_FILE_PATH)
    except Exception:
        pass


class IndexingPipeline:
    """Indexing pipeline ingesting textual and visual content into DB and FAISS."""

    def __init__(self):
        self.chunker = TextChunker(chunk_size=256, chunk_overlap=32)
        self.embedding_provider = BGEEmbeddingProvider()
        self.vector_store = global_vector_store
        self.repo = RetrievalRepository()

    def _generate_vector_id(self) -> int:
        """Generates incremental integer vector ID."""
        import time
        return int(time.time() * 1000) % 2147483647

    def index_content(
        self,
        db: Session,
        user_id: uuid.UUID,
        source_type: str,
        source_id: uuid.UUID,
        title: str,
        content: str,
        metadata: dict | None = None
    ) -> KnowledgeDocument:
        """Indexes raw document payload into KnowledgeDocument, KnowledgeChunks, BGE vectors & FAISS."""
        # 1. Deduplicate/Upsert KnowledgeDocument
        existing_doc = self.repo.get_document_by_source(db, source_type, source_id)
        if existing_doc:
            doc = existing_doc
            doc.title = title
            doc.content = content
            doc.metadata_json = json.dumps(metadata) if metadata else "{}"
        else:
            doc = KnowledgeDocument(
                user_id=user_id,
                source_type=source_type,
                source_id=source_id,
                title=title,
                content=content,
                metadata_json=json.dumps(metadata) if metadata else "{}"
            )
            doc = self.repo.create_document(db, doc)

        # 2. Text Chunking
        chunk_dicts = self.chunker.split_text(content)
        if not chunk_dicts:
            chunk_dicts = [{"chunk_index": 0, "content": content, "token_count": self.chunker.estimate_tokens(content)}]

        # 3. Batch BGE Embeddings
        chunk_texts = [c["content"] for c in chunk_dicts]
        embeddings = self.embedding_provider.embed_batch(chunk_texts)

        # 4. Insert vectors into FAISS Vector Store
        vector_ids = [self._generate_vector_id() + i for i in range(len(chunk_texts))]
        self.vector_store.insert(embeddings, vector_ids)
        self.vector_store.save(INDEX_FILE_PATH)

        # 5. Persist KnowledgeChunks & EmbeddingMetadata in DB
        db_chunks = []
        for i, c_dict in enumerate(chunk_dicts):
            vid = vector_ids[i]
            chunk_obj = KnowledgeChunk(
                document_id=doc.id,
                chunk_index=c_dict["chunk_index"],
                content=c_dict["content"],
                token_count=c_dict["token_count"],
                vector_id=vid
            )
            db_chunks.append(chunk_obj)

        saved_chunks = self.repo.create_chunks(db, db_chunks)

        for chunk_obj in saved_chunks:
            meta = EmbeddingMetadata(
                chunk_id=chunk_obj.id,
                model_name=self.embedding_provider.model_name,
                dimension=self.embedding_provider.get_dimension()
            )
            self.repo.create_embedding_metadata(db, meta)

        return doc
