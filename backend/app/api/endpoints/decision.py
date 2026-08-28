import json
import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import DecisionExecuteRequest, DecisionResultResponse
from app.api.deps import get_current_active_user
from app.services.decision.decision_engine import DecisionEngine
from app.repositories.decision_repository import DecisionRepository
from app.core.exceptions import APIException

router = APIRouter(prefix="/decision", tags=["decision"])

@router.post("/execute", response_model=DecisionResultResponse, status_code=status.HTTP_200_OK)
def execute_workflow_decision(
    payload: DecisionExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Executes full workflow orchestration pipeline and returns structured workflow decision output."""
    engine = DecisionEngine()
    result = engine.run_decision_pipeline(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        conversation_id=payload.conversation_id,
        image_upload_ids=payload.image_upload_ids
    )
    return result


@router.get("/{trace_id}", response_model=DecisionResultResponse, status_code=status.HTTP_200_OK)
def get_execution_session_trace(
    trace_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves stored workflow execution trace session."""
    repo = DecisionRepository()
    session = repo.get_session_by_id(db, trace_id)
    if not session:
        raise APIException(status_code=404, message="Execution trace session not found.")
    if session.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this execution session trace.")

    try:
        result_dict = json.loads(session.result_json) if session.result_json else {}
    except Exception:
        result_dict = {}

    if not result_dict.get("decision"):
        steps = repo.get_steps_by_session(db, session.id)
        logs = repo.get_logs_by_session(db, session.id)
        metrics = repo.get_metrics_by_session(db, session.id)

        step_records = [{"step_name": s.step_name, "status": s.status, "duration_ms": s.duration_ms} for s in steps]
        log_records = [{"rule_triggered": l.rule_triggered, "log_message": l.log_message} for l in logs]
        timing = {
            "total_duration_ms": metrics.total_duration_ms if metrics else session.execution_time_ms,
            "db_latency_ms": metrics.db_latency_ms if metrics else 0.0,
            "model_latency_ms": metrics.model_latency_ms if metrics else 0.0
        }

        result_dict = {
            "decision": session.decision,
            "pipeline": json.loads(session.pipeline_steps_json) if session.pipeline_steps_json else [],
            "trace_id": str(session.id),
            "status": "completed",
            "timing": timing,
            "steps": step_records,
            "logs": log_records
        }

    return result_dict
