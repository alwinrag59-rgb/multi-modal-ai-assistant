import json
import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import ReasoningRunRequest, ReasoningResultResponse
from app.api.deps import get_current_active_user
from app.services.reasoning.reasoning_engine import ReasoningEngine
from app.repositories.reasoning_repository import ReasoningRepository
from app.core.exceptions import APIException

router = APIRouter(prefix="/reasoning", tags=["reasoning"])

@router.post("/run", response_model=ReasoningResultResponse, status_code=status.HTTP_200_OK)
def run_reasoning(
    payload: ReasoningRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Executes multi-step reasoning pipeline on aggregated context and returns structured ReasoningResult JSON."""
    engine = ReasoningEngine()
    result = engine.run_reasoning_pipeline(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        conversation_id=payload.conversation_id,
        image_upload_ids=payload.image_upload_ids
    )
    return result


@router.get("/{trace_id}", response_model=ReasoningResultResponse, status_code=status.HTTP_200_OK)
def get_reasoning_trace(
    trace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves stored structured reasoning result and execution trace steps for a session."""
    repo = ReasoningRepository()
    session = repo.get_session_by_id(db, trace_id)
    if not session:
        raise APIException(status_code=404, message="Reasoning trace session not found.")
    if session.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this reasoning trace.")

    try:
        result_dict = json.loads(session.result_json) if session.result_json else {}
    except Exception:
        result_dict = {}

    if not result_dict.get("reasoning_steps"):
        traces = repo.get_traces_by_session(db, session.id)
        steps = [
            {
                "step_number": t.step_number,
                "task_type": t.task_type,
                "thought_process": t.thought_process,
                "confidence": t.confidence
            }
            for t in traces
        ]
        result_dict = {
            "reasoning_steps": steps,
            "linked_evidence": result_dict.get("linked_evidence", []),
            "resolved_entities": result_dict.get("resolved_entities", []),
            "contradictions": result_dict.get("contradictions", []),
            "missing_information": result_dict.get("missing_information", []),
            "confidence": session.confidence,
            "trace_id": str(session.id),
            "status": session.status
        }

    return result_dict
