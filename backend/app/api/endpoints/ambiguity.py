import json
import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import AmbiguityAnalyzeRequest, AmbiguityResultResponse
from app.api.deps import get_current_active_user
from app.services.ambiguity.ambiguity_analyzer import AmbiguityAnalyzer
from app.repositories.ambiguity_repository import AmbiguityRepository
from app.core.exceptions import APIException

router = APIRouter(prefix="/ambiguity", tags=["ambiguity"])

@router.post("/analyze", response_model=AmbiguityResultResponse, status_code=status.HTTP_200_OK)
def analyze_ambiguity(
    payload: AmbiguityAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Evaluates context for ambiguity triggers and generates prioritized clarification questions."""
    analyzer = AmbiguityAnalyzer()
    result = analyzer.analyze_ambiguity(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        reasoning_session_id=payload.reasoning_session_id,
        conversation_id=payload.conversation_id,
        image_upload_ids=payload.image_upload_ids
    )
    return result


@router.get("/{session_id}", response_model=AmbiguityResultResponse, status_code=status.HTTP_200_OK)
def get_ambiguity_session(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves stored ambiguity session and clarification questions."""
    repo = AmbiguityRepository()
    session = repo.get_session_by_id(db, session_id)
    if not session:
        raise APIException(status_code=404, message="Ambiguity session not found.")
    if session.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this ambiguity session.")

    try:
        result_dict = json.loads(session.result_json) if session.result_json else {}
    except Exception:
        result_dict = {}

    if not result_dict.get("status"):
        clarifications = repo.get_clarifications_by_session(db, session.id)
        questions = [
            {
                "priority": c.priority,
                "issue_type": c.issue_type,
                "question": c.question
            }
            for c in clarifications
        ]
        result_dict = {
            "status": session.status,
            "confidence": session.confidence,
            "issues": [],
            "clarification_questions": questions,
            "session_id": str(session.id)
        }

    return result_dict
