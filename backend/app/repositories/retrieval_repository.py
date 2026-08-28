import uuid
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    KnowledgeDocument,
    KnowledgeChunk,
    EmbeddingMetadata,
    RetrievalLog
)

class RetrievalRepository:
    """Repository managing database operations for Phase 6 Knowledge Retrieval tables."""

    @staticmethod
    def create_document(db: Session, doc: KnowledgeDocument) -> KnowledgeDocument:
        """Persists a new knowledge document."""
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return doc

    @staticmethod
    def get_document_by_id(db: Session, doc_id: uuid.UUID) -> KnowledgeDocument | None:
        """Retrieves active knowledge document by ID."""
        return db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.id == doc_id,
                KnowledgeDocument.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def get_document_by_source(db: Session, source_type: str, source_id: uuid.UUID) -> KnowledgeDocument | None:
        """Retrieves active knowledge document by source_type and source_id."""
        return db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.source_type == source_type,
                KnowledgeDocument.source_id == source_id,
                KnowledgeDocument.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_documents(db: Session, user_id: uuid.UUID, skip: int = 0, limit: int = 50) -> Sequence[KnowledgeDocument]:
        """Lists knowledge documents owned by user."""
        return db.execute(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.user_id == user_id,
                KnowledgeDocument.deleted_at.is_(None)
            )
            .order_by(KnowledgeDocument.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def create_chunks(db: Session, chunks: list[KnowledgeChunk]) -> list[KnowledgeChunk]:
        """Persists a batch of knowledge chunks."""
        db.add_all(chunks)
        db.commit()
        for c in chunks:
            db.refresh(c)
        return chunks

    @staticmethod
    def get_chunks_by_vector_ids(db: Session, vector_ids: list[int]) -> list[KnowledgeChunk]:
        """Retrieves knowledge chunks matching a list of FAISS vector indices."""
        if not vector_ids:
            return []
        return list(db.execute(
            select(KnowledgeChunk).where(
                KnowledgeChunk.vector_id.in_(vector_ids),
                KnowledgeChunk.deleted_at.is_(None)
            )
        ).scalars().all())

    @staticmethod
    def create_embedding_metadata(db: Session, meta: EmbeddingMetadata) -> EmbeddingMetadata:
        """Persists embedding metadata for a chunk."""
        db.add(meta)
        db.commit()
        db.refresh(meta)
        return meta

    @staticmethod
    def log_retrieval(db: Session, log: RetrievalLog) -> RetrievalLog:
        """Logs a search query execution into retrieval_logs."""
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
