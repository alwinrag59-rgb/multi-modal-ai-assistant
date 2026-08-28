import json
import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User, ImageAnalysis
from app.schemas.schemas import ImageAnalysisResponse
from app.api.deps import get_current_active_user
from app.services.vision.image_analysis_service import ImageAnalysisService

router = APIRouter(prefix="/images", tags=["images"])

def map_analysis_record_to_response(record: ImageAnalysis) -> dict:
    """Helper mapping ImageAnalysis DB record to Pydantic schema with parsed JSON fields."""
    try:
        objects_list = json.loads(record.objects_json) if record.objects_json else []
    except Exception:
        objects_list = []

    try:
        colors_list = json.loads(record.dominant_colors) if record.dominant_colors else []
    except Exception:
        colors_list = []

    return {
        "id": record.id,
        "upload_id": record.upload_id,
        "ocr_text": record.ocr_text,
        "detected_language": record.detected_language,
        "objects": objects_list,
        "scene_description": record.scene_description,
        "caption": record.caption,
        "dominant_colors": colors_list,
        "orientation_degrees": record.orientation_degrees,
        "quality_score": record.quality_score,
        "confidence": record.confidence,
        "status": record.status,
        "created_at": record.created_at,
        "updated_at": record.updated_at
    }


@router.post("/{upload_id}/analyze", response_model=ImageAnalysisResponse, status_code=status.HTTP_200_OK)
def analyze_image(
    upload_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Executes the visual analysis pipeline on an uploaded file and returns structured JSON."""
    service = ImageAnalysisService()
    record = service.analyze_image(db, current_user.id, upload_id)
    return map_analysis_record_to_response(record)


@router.get("/{upload_id}/analysis", response_model=ImageAnalysisResponse, status_code=status.HTTP_200_OK)
def get_image_analysis(
    upload_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves existing structured JSON visual analysis for an uploaded file."""
    service = ImageAnalysisService()
    record = service.get_analysis(db, current_user.id, upload_id)
    return map_analysis_record_to_response(record)
