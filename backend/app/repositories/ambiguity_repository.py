import uuid
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    AmbiguitySession,
    ClarificationHistory,
    ConfidenceRecord
)

class AmbiguityRepository:
    """Repository managing database operations for Phase 8 Ambiguity & Clarification tables."""

    @staticmethod
    def create_session(db: Session, session: AmbiguitySession) -> AmbiguitySession:
        """Persists a new ambiguity evaluation session."""
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session_by_id(db: Session, session_id: uuid.UUID) -> AmbiguitySession | None:
        """Retrieves active ambiguity session by ID."""
        return db.execute(
            select(AmbiguitySession).where(
                AmbiguitySession.id == session_id,
                AmbiguitySession.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_sessions_by_user(db: Session, user_id: uuid.UUID, skip: int = 0, limit: int = 50) -> Sequence[AmbiguitySession]:
        """Lists ambiguity sessions owned by user."""
        return db.execute(
            select(AmbiguitySession)
            .where(
                AmbiguitySession.user_id == user_id,
                AmbiguitySession.deleted_at.is_(None)
            )
            .order_by(AmbiguitySession.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def create_clarifications(db: Session, items: list[ClarificationHistory]) -> list[ClarificationHistory]:
        """Persists generated clarification question records."""
        db.add_all(items)
        db.commit()
        for i in items:
            db.refresh(i)
        return items

    @staticmethod
    def create_confidence_records(db: Session, records: list[ConfidenceRecord]) -> list[ConfidenceRecord]:
        """Persists component-level confidence records."""
        db.add_all(records)
        db.commit()
        for r in records:
            db.refresh(r)
        return records

    @staticmethod
    def get_clarifications_by_session(db: Session, session_id: uuid.UUID) -> list[ClarificationHistory]:
        """Retrieves clarification questions generated for a session."""
        return list(db.execute(
            select(ClarificationHistory)
            .where(
                ClarificationHistory.session_id == session_id,
                ClarificationHistory.deleted_at.is_(None)
            )
            .order_by(ClarificationHistory.priority.asc())
        ).scalars().all())
