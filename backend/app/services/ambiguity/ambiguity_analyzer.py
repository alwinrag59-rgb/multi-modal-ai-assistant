import json
import uuid
from sqlalchemy.orm import Session

from app.models.models import (
    AmbiguitySession,
    ClarificationHistory,
    ConfidenceRecord
)
from app.repositories.ambiguity_repository import AmbiguityRepository
from app.services.reasoning.context_builder import ReasoningContextBuilder
from app.services.reasoning.reasoning_engine import ReasoningEngine
from app.services.ambiguity.confidence_evaluator import ConfidenceEvaluatorService
from app.services.ambiguity.clarification_engine import ClarificationEngineService

class AmbiguityAnalyzer:
    """Ambiguity Detection & Clarification Pipeline Coordinator."""

    def __init__(self):
        self.context_builder = ReasoningContextBuilder()
        self.reasoning_engine = ReasoningEngine()
        self.confidence_evaluator = ConfidenceEvaluatorService()
        self.clarification_engine = ClarificationEngineService()
        self.repo = AmbiguityRepository()

    def analyze_ambiguity(
        self,
        db: Session,
        user_id: uuid.UUID,
        query: str,
        reasoning_result: dict | None = None,
        reasoning_session_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ) -> dict:
        """Runs ambiguity evaluation and determines decision category and clarification questions."""
        # 1. Execute or fetch ReasoningResult if not directly provided
        if not reasoning_result:
            reasoning_result = self.reasoning_engine.run_reasoning_pipeline(
                db=db,
                user_id=user_id,
                query=query,
                conversation_id=conversation_id,
                image_upload_ids=image_upload_ids
            )
            if not reasoning_session_id and reasoning_result.get("trace_id"):
                try:
                    reasoning_session_id = uuid.UUID(reasoning_result["trace_id"])
                except Exception:
                    pass

        # 2. Build or fetch aggregated multi-modal context
        context = self.context_builder.build_context(
            db=db,
            user_id=user_id,
            query=query,
            conversation_id=conversation_id,
            image_upload_ids=image_upload_ids
        )

        visual_analysis = context.get("visual_analysis", [])
        evidence = context.get("evidence", [])

        # 3. Component & Overall Confidence Evaluation
        conf_eval = self.confidence_evaluator.evaluate(reasoning_result, visual_analysis, evidence)
        overall_confidence = float(conf_eval.get("overall", 0.85))
        component_scores = conf_eval.get("components", {})

        # 4. Ambiguity Triggers & Clarification Questions
        issues, questions = self.clarification_engine.detect_issues_and_generate_questions(
            query=query,
            reasoning_result=reasoning_result,
            visual_analysis=visual_analysis,
            evidence=evidence
        )

        # 5. Determine Decision Category
        status_category = "clear"
        issue_types = [i["type"] for i in issues]

        if "conflicting_evidence" in issue_types:
            status_category = "conflicting_evidence"
        elif "missing_evidence" in issue_types:
            status_category = "insufficient_evidence"
        elif "multiple_entities" in issue_types or "ambiguous_pronoun" in issue_types:
            status_category = "needs_clarification"
        elif overall_confidence < 0.65 or "low_image_quality" in issue_types or "incomplete_ocr" in issue_types:
            status_category = "low_confidence" if overall_confidence < 0.65 else "needs_clarification"
        elif issues:
            status_category = "needs_clarification"

        # 6. Initialize AmbiguitySession DB Record
        session = AmbiguitySession(
            user_id=user_id,
            reasoning_session_id=reasoning_session_id,
            status=status_category,
            confidence=overall_confidence,
            result_json="{}"
        )
        session = self.repo.create_session(db, session)

        # 7. Persist Clarification Histories & Confidence Records
        db_clarifications = [
            ClarificationHistory(
                session_id=session.id,
                question=q["question"],
                priority=q["priority"],
                issue_type=q["issue_type"]
            )
            for q in questions
        ]
        if db_clarifications:
            self.repo.create_clarifications(db, db_clarifications)

        db_conf_records = [
            ConfidenceRecord(
                session_id=session.id,
                component=comp,
                score=float(score)
            )
            for comp, score in component_scores.items()
        ]
        if db_conf_records:
            self.repo.create_confidence_records(db, db_conf_records)

        # 8. Construct Final AmbiguityResult Output
        result = {
            "status": status_category,
            "confidence": overall_confidence,
            "issues": issues,
            "clarification_questions": questions,
            "session_id": str(session.id)
        }

        session.result_json = json.dumps(result)
        db.commit()

        return result
