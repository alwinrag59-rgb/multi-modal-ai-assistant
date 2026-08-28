import uuid
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    ExecutionSession,
    ExecutionStep,
    DecisionLog,
    ExecutionMetrics
)

class DecisionRepository:
    """Repository managing database operations for Phase 10 Decision & Workflow tables."""

    @staticmethod
    def create_session(db: Session, session: ExecutionSession) -> ExecutionSession:
        """Persists a new workflow execution session."""
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_session_by_id(db: Session, session_id: uuid.UUID) -> ExecutionSession | None:
        """Retrieves active execution session trace by ID."""
        return db.execute(
            select(ExecutionSession).where(
                ExecutionSession.id == session_id,
                ExecutionSession.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_sessions_by_user(db: Session, user_id: uuid.UUID, skip: int = 0, limit: int = 50) -> Sequence[ExecutionSession]:
        """Lists workflow execution sessions owned by user."""
        return db.execute(
            select(ExecutionSession)
            .where(
                ExecutionSession.user_id == user_id,
                ExecutionSession.deleted_at.is_(None)
            )
            .order_by(ExecutionSession.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def create_steps(db: Session, steps: list[ExecutionStep]) -> list[ExecutionStep]:
        """Persists pipeline execution step records."""
        db.add_all(steps)
        db.commit()
        for s in steps:
            db.refresh(s)
        return steps

    @staticmethod
    def create_logs(db: Session, logs: list[DecisionLog]) -> list[DecisionLog]:
        """Persists decision audit logs."""
        db.add_all(logs)
        db.commit()
        for l in logs:
            db.refresh(l)
        return logs

    @staticmethod
    def create_metrics(db: Session, metrics: ExecutionMetrics) -> ExecutionMetrics:
        """Persists execution timing performance metrics."""
        db.add(metrics)
        db.commit()
        db.refresh(metrics)
        return metrics

    @staticmethod
    def get_steps_by_session(db: Session, session_id: uuid.UUID) -> list[ExecutionStep]:
        """Retrieves execution steps for a session."""
        return list(db.execute(
            select(ExecutionStep).where(
                ExecutionStep.session_id == session_id,
                ExecutionStep.deleted_at.is_(None)
            )
        ).scalars().all())

    @staticmethod
    def get_logs_by_session(db: Session, session_id: uuid.UUID) -> list[DecisionLog]:
        """Retrieves decision logs for a session."""
        return list(db.execute(
            select(DecisionLog).where(
                DecisionLog.session_id == session_id,
                DecisionLog.deleted_at.is_(None)
            )
        ).scalars().all())

    @staticmethod
    def get_metrics_by_session(db: Session, session_id: uuid.UUID) -> ExecutionMetrics | None:
        """Retrieves performance timing metrics for a session."""
        return db.execute(
            select(ExecutionMetrics).where(
                ExecutionMetrics.session_id == session_id,
                ExecutionMetrics.deleted_at.is_(None)
            )
        ).scalars().first()
