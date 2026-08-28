import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import ImageAnalysis

class AnalysisRepository:
    """Repository managing database persistence for ImageAnalysis records."""

    @staticmethod
    def create_or_update(db: Session, record: ImageAnalysis) -> ImageAnalysis:
        """Persists or updates an ImageAnalysis record in the database."""
        existing = db.execute(
            select(ImageAnalysis).where(
                ImageAnalysis.upload_id == record.upload_id,
                ImageAnalysis.deleted_at.is_(None)
            )
        ).scalars().first()

        if existing:
            existing.ocr_text = record.ocr_text
            existing.detected_language = record.detected_language
            existing.objects_json = record.objects_json
            existing.scene_description = record.scene_description
            existing.caption = record.caption
            existing.dominant_colors = record.dominant_colors
            existing.orientation_degrees = record.orientation_degrees
            existing.quality_score = record.quality_score
            existing.confidence = record.confidence
            existing.status = record.status
            existing.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(existing)
            return existing
        else:
            db.add(record)
            db.commit()
            db.refresh(record)
            return record

    @staticmethod
    def get_by_upload_id(db: Session, upload_id: uuid.UUID) -> ImageAnalysis | None:
        """Retrieves an active ImageAnalysis record by upload_id."""
        return db.execute(
            select(ImageAnalysis).where(
                ImageAnalysis.upload_id == upload_id,
                ImageAnalysis.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def get_by_id(db: Session, analysis_id: uuid.UUID) -> ImageAnalysis | None:
        """Retrieves an active ImageAnalysis record by analysis primary key ID."""
        return db.execute(
            select(ImageAnalysis).where(
                ImageAnalysis.id == analysis_id,
                ImageAnalysis.deleted_at.is_(None)
            )
        ).scalars().first()
