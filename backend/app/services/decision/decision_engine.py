import json
import uuid
import time
from sqlalchemy.orm import Session

from app.models.models import (
    ExecutionSession,
    ExecutionStep,
    DecisionLog,
    ExecutionMetrics
)
from app.repositories.decision_repository import DecisionRepository
from app.services.decision.execution_context import ExecutionContext
from app.services.decision.decision_planner import DecisionPlanner
from app.services.decision.workflow_orchestrator import WorkflowOrchestrator
from app.services.decision.providers.decision_provider import RuleBasedDecisionProvider

class DecisionEngine:
    """Intelligent Decision Engine pipeline coordinator."""

    def __init__(self):
        self.planner = DecisionPlanner()
        self.orchestrator = WorkflowOrchestrator()
        self.decision_provider = RuleBasedDecisionProvider()
        self.repo = DecisionRepository()

    def run_decision_pipeline(
        self,
        db: Session,
        user_id: uuid.UUID,
        query: str,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ) -> dict:
        """Runs workflow execution pipeline, evaluates decisions, and persists timing traces."""
        start_time = time.perf_counter()

        # 1. Build ExecutionContext
        context = ExecutionContext(
            user_id=user_id,
            query=query,
            conversation_id=conversation_id,
            image_upload_ids=image_upload_ids
        )

        # Resolve previous conversation visual context if current request has no images
        if not context.image_upload_ids and context.conversation_id:
            q_lower = context.query_text.lower()
            words = {w.strip("?,.!") for w in q_lower.split()}
            is_visual_query = (
                any(k in q_lower for k in [
                    "species", "kind of bird", "what bird", "type of bird", "how many", "count", 
                    "text", "written", "read", "words", "say", "paper", "describe", "surroundings", 
                    "background", "scene", "look like", "what is in", "what objects", "what is this", 
                    "visible", "detect", "what animal", "what object", "color", "colors", "compare", 
                    "difference"
                ])
                or any(p in words for p in ["it", "its", "this", "that", "image", "picture", "photo", "see", "visible"])
            )
            if is_visual_query:
                from app.models.models import ImageReference, UploadedFile
                last_ref = db.query(ImageReference).join(
                    UploadedFile, ImageReference.upload_id == UploadedFile.id
                ).filter(
                    ImageReference.conversation_id == context.conversation_id,
                    UploadedFile.user_id == context.user_id,
                    UploadedFile.deleted_at.is_(None)
                ).order_by(
                    ImageReference.created_at.desc()
                ).first()
                if last_ref:
                    context.image_upload_ids = [last_ref.upload_id]

        # 2. Plan Pipeline
        planned_steps = self.planner.plan_pipeline(context)

        # 3. Execute Pipeline Steps via WorkflowOrchestrator
        steps_records = self.orchestrator.orchestrate_workflow(db, context, planned_steps)

        # 4. Evaluate Final Decision Result
        decision, rule_logs = self.decision_provider.evaluate_decision(context)

        total_duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        context.total_duration_ms = total_duration_ms

        # 5. Persist Session Trace to Database
        session = ExecutionSession(
            user_id=user_id,
            conversation_id=conversation_id,
            decision=decision,
            pipeline_steps_json=json.dumps(planned_steps),
            result_json="{}",
            execution_time_ms=total_duration_ms
        )
        session = self.repo.create_session(db, session)

        # Persist Steps
        db_steps = [
            ExecutionStep(
                session_id=session.id,
                step_name=s["step_name"],
                status=s["status"],
                duration_ms=float(s["duration_ms"])
            )
            for s in steps_records
        ]
        if db_steps:
            self.repo.create_steps(db, db_steps)

        # Persist Logs
        db_logs = [
            DecisionLog(
                session_id=session.id,
                rule_triggered=log["rule_triggered"],
                log_message=log["log_message"]
            )
            for log in rule_logs
        ]
        if db_logs:
            self.repo.create_logs(db, db_logs)

        # Persist Metrics
        db_metrics = ExecutionMetrics(
            session_id=session.id,
            total_duration_ms=total_duration_ms,
            db_latency_ms=context.db_latency_ms,
            model_latency_ms=context.model_latency_ms
        )
        self.repo.create_metrics(db, db_metrics)

        # 5. Synthesize Final Response
        from app.services.decision.response_synthesizer import ResponseSynthesizer
        synthesizer = ResponseSynthesizer()
        synthesis = synthesizer.synthesize_response(
            query=context.query_text,
            decision_result={"decision": decision},
            reasoning_result=context.reasoning_result,
            validation_result=context.validation_result,
            ambiguity_result=context.ambiguity_result,
            visual_analysis=context.visual_analysis,
            evidence=context.evidence
        )

        # 6. Construct Final Response & Developer Diagnostics objects
        citations_list = []
        if context.validation_result and "citations" in context.validation_result:
            for c in context.validation_result["citations"]:
                citations_list.append({
                    "source_type": c.get("source_type", "image_analysis"),
                    "source_id": c.get("source_id"),
                    "citation_text": c.get("citation_text")
                })

        final_response_obj = {
            "answer": synthesis["final_answer"],
            "confidence": synthesis["overall_answer_confidence"],
            "evidence": citations_list
        }

        developer_diagnostics_obj = {
            "pipeline_steps": planned_steps,
            "confidence_dimensions": {
                "object_confidence": synthesis.get("object_confidence"),
                "species_confidence": synthesis.get("species_confidence"),
                "visual_quality_confidence": synthesis.get("visual_quality_confidence"),
                "evidence_confidence": synthesis.get("evidence_confidence"),
                "overall_answer_confidence": synthesis.get("overall_answer_confidence")
            },
            "timings": {
                "total_duration_ms": total_duration_ms,
                "db_latency_ms": context.db_latency_ms,
                "model_latency_ms": context.model_latency_ms
            },
            "validation": context.validation_result
        }

        # 7. Construct Final DecisionResult Output
        result = {
            "decision": decision,
            "pipeline": planned_steps,
            "trace_id": str(session.id),
            "status": "completed",
            "timing": {
                "total_duration_ms": total_duration_ms,
                "db_latency_ms": context.db_latency_ms,
                "model_latency_ms": context.model_latency_ms
            },
            "steps": steps_records,
            "logs": rule_logs,
            "final_answer": synthesis["final_answer"],
            "confidence": synthesis["confidence"],
            "evidence_summary": synthesis["evidence_summary"],
            "follow_up_question": synthesis["follow_up_question"],
            "validation": context.validation_result,
            "object_confidence": synthesis.get("object_confidence"),
            "species_confidence": synthesis.get("species_confidence"),
            "visual_quality_confidence": synthesis.get("visual_quality_confidence"),
            "evidence_confidence": synthesis.get("evidence_confidence"),
            "overall_answer_confidence": synthesis.get("overall_answer_confidence"),
            "final_response": final_response_obj,
            "developer_diagnostics": developer_diagnostics_obj
        }

        session.result_json = json.dumps(result)
        db.commit()

        return result
