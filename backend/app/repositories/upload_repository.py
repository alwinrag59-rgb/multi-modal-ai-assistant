import uuid
from datetime import datetime, timezone
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import UploadedFile

class UploadRepository:
    """Repository class managing database operations for UploadedFile records."""
    
    @staticmethod
    def create(db: Session, file_record: UploadedFile) -> UploadedFile:
        """Persists a new UploadedFile record in the database."""
        db.add(file_record)
        db.commit()
        db.refresh(file_record)
        return file_record

    @staticmethod
    def get_by_id(db: Session, file_id: uuid.UUID) -> UploadedFile | None:
        """Retrieves an active UploadedFile record by its unique ID."""
        return db.execute(
            select(UploadedFile).where(
                UploadedFile.id == file_id,
                UploadedFile.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def get_by_user(db: Session, user_id: uuid.UUID) -> Sequence[UploadedFile]:
        """Lists all active UploadedFile records belonging to a specific user."""
        return db.execute(
            select(UploadedFile).where(
                UploadedFile.user_id == user_id,
                UploadedFile.deleted_at.is_(None)
            ).order_by(UploadedFile.created_at.desc())
        ).scalars().all()

    @staticmethod
    def get_by_checksum(db: Session, checksum_sha256: str) -> UploadedFile | None:
        """Finds an active UploadedFile record matching a SHA256 checksum."""
        return db.execute(
            select(UploadedFile).where(
                UploadedFile.checksum_sha256 == checksum_sha256,
                UploadedFile.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def soft_delete(db: Session, file_id: uuid.UUID) -> bool:
        """Soft deletes an UploadedFile record by setting the deleted_at timestamp."""
        record = db.execute(
            select(UploadedFile).where(
                UploadedFile.id == file_id,
                UploadedFile.deleted_at.is_(None)
            )
        ).scalars().first()
        
        if record:
            record.deleted_at = datetime.now(timezone.utc)
            record.status = "deleted"
            db.commit()
            return True
        return False
