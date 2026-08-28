import uuid
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    ValidationSession,
    ValidatedClaim,
    CitationRecord,
    ValidationWarning
)

class ValidationRepository:
    """Repository managing database operations for Phase 9 Validation tables."""

    @staticmethod
    def create_session(db: Session, session: ValidationSession) -> ValidationSession:
        """Persists a new response validation session."""
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session_by_id(db: Session, session_id: uuid.UUID) -> ValidationSession | None:
        """Retrieves active validation session by ID."""
        return db.execute(
            select(ValidationSession).where(
                ValidationSession.id == session_id,
                ValidationSession.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_sessions_by_user(db: Session, user_id: uuid.UUID, skip: int = 0, limit: int = 50) -> Sequence[ValidationSession]:
        """Lists validation sessions owned by user."""
        return db.execute(
            select(ValidationSession)
            .where(
                ValidationSession.user_id == user_id,
                ValidationSession.deleted_at.is_(None)
            )
            .order_by(ValidationSession.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def create_claims(db: Session, claims: list[ValidatedClaim]) -> list[ValidatedClaim]:
        """Persists validated claim records."""
        db.add_all(claims)
        db.commit()
        for c in claims:
            db.refresh(c)
        return claims

    @staticmethod
    def create_citations(db: Session, citations: list[CitationRecord]) -> list[CitationRecord]:
        """Persists citation records."""
        db.add_all(citations)
        db.commit()
        for c in citations:
            db.refresh(c)
        return citations

    @staticmethod
    def create_warnings(db: Session, warnings: list[ValidationWarning]) -> list[ValidationWarning]:
        """Persists validation warning records."""
        db.add_all(warnings)
        db.commit()
        for w in warnings:
            db.refresh(w)
        return warnings

    @staticmethod
    def get_claims_by_session(db: Session, session_id: uuid.UUID) -> list[ValidatedClaim]:
        """Retrieves validated claims for a session."""
        return list(db.execute(
            select(ValidatedClaim).where(
                ValidatedClaim.session_id == session_id,
                ValidatedClaim.deleted_at.is_(None)
            )
        ).scalars().all())

    @staticmethod
    def get_citations_by_session(db: Session, session_id: uuid.UUID) -> list[CitationRecord]:
        """Retrieves citations for a session."""
        return list(db.execute(
            select(CitationRecord).where(
                CitationRecord.session_id == session_id,
                CitationRecord.deleted_at.is_(None)
            )
        ).scalars().all())

    @staticmethod
    def get_warnings_by_session(db: Session, session_id: uuid.UUID) -> list[ValidationWarning]:
        """Retrieves validation warnings for a session."""
        return list(db.execute(
            select(ValidationWarning).where(
                ValidationWarning.session_id == session_id,
                ValidationWarning.deleted_at.is_(None)
            )
        ).scalars().all())
