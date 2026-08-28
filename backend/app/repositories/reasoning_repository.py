import uuid
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    ReasoningSession,
    ReasoningTrace,
    ReasoningEvidence
)

class ReasoningRepository:
    """Repository managing database operations for Phase 7 Reasoning tables."""

    @staticmethod
    def create_session(db: Session, session: ReasoningSession) -> ReasoningSession:
        """Persists a new reasoning session."""
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session_by_id(db: Session, session_id: uuid.UUID) -> ReasoningSession | None:
        """Retrieves active reasoning session by ID."""
        return db.execute(
            select(ReasoningSession).where(
                ReasoningSession.id == session_id,
                ReasoningSession.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_sessions_by_user(db: Session, user_id: uuid.UUID, skip: int = 0, limit: int = 50) -> Sequence[ReasoningSession]:
        """Lists reasoning sessions owned by user."""
        return db.execute(
            select(ReasoningSession)
            .where(
                ReasoningSession.user_id == user_id,
                ReasoningSession.deleted_at.is_(None)
            )
            .order_by(ReasoningSession.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def create_traces(db: Session, traces: list[ReasoningTrace]) -> list[ReasoningTrace]:
        """Persists a list of reasoning trace steps."""
        db.add_all(traces)
        db.commit()
        for t in traces:
            db.refresh(t)
        return traces

    @staticmethod
    def create_evidences(db: Session, evidences: list[ReasoningEvidence]) -> list[ReasoningEvidence]:
        """Persists evidence link records."""
        db.add_all(evidences)
        db.commit()
        for e in evidences:
            db.refresh(e)
        return evidences

    @staticmethod
    def get_traces_by_session(db: Session, session_id: uuid.UUID) -> list[ReasoningTrace]:
        """Retrieves ordered reasoning trace steps for a session."""
        return list(db.execute(
            select(ReasoningTrace)
            .where(
                ReasoningTrace.session_id == session_id,
                ReasoningTrace.deleted_at.is_(None)
            )
            .order_by(ReasoningTrace.step_number.asc())
        ).scalars().all())
