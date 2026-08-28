import json
import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import ValidationRequest, ValidationResultResponse
from app.api.deps import get_current_active_user
from app.services.validation.response_validator import ResponseValidator
from app.repositories.validation_repository import ValidationRepository
from app.core.exceptions import APIException

router = APIRouter(prefix="/validation", tags=["validation"])

@router.post("/validate", response_model=ValidationResultResponse, status_code=status.HTTP_200_OK)
def validate_response(
    payload: ValidationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Executes response validation pipeline and returns structured validation result."""
    validator = ResponseValidator()
    result = validator.validate_pipeline(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        reasoning_session_id=payload.reasoning_session_id,
        ambiguity_session_id=payload.ambiguity_session_id,
        conversation_id=payload.conversation_id,
        image_upload_ids=payload.image_upload_ids
    )
    return result


@router.get("/{trace_id}", response_model=ValidationResultResponse, status_code=status.HTTP_200_OK)
def get_validation_session(
    trace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves stored response validation session trace."""
    repo = ValidationRepository()
    session = repo.get_session_by_id(db, trace_id)
    if not session:
        raise APIException(status_code=404, message="Validation session trace not found.")
    if session.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this validation session.")

    try:
        result_dict = json.loads(session.result_json) if session.result_json else {}
    except Exception:
        result_dict = {}

    if not result_dict.get("status"):
        claims = repo.get_claims_by_session(db, session.id)
        citations = repo.get_citations_by_session(db, session.id)
        warnings = repo.get_warnings_by_session(db, session.id)

        v_claims = [{"claim_text": c.claim_text, "is_supported": c.is_supported, "confidence": c.confidence} for c in claims if c.is_supported]
        u_claims = [{"claim_text": c.claim_text, "is_supported": c.is_supported, "confidence": c.confidence} for c in claims if not c.is_supported]
        c_items = [{"source_type": c.source_type, "source_id": str(c.source_id), "citation_text": c.citation_text} for c in citations]
        w_items = [{"warning_type": w.warning_type, "message": w.message, "severity": w.severity} for w in warnings]

        result_dict = {
            "status": session.status,
            "overall_confidence": session.overall_confidence,
            "validated_claims": v_claims,
            "unsupported_claims": u_claims,
            "citations": c_items,
            "warnings": w_items,
            "trace_id": str(session.id)
        }

    return result_dict
