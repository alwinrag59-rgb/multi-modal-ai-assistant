import json
import uuid
from sqlalchemy.orm import Session

from app.models.models import (
    ReasoningSession,
    ReasoningTrace,
    ReasoningEvidence
)
from app.repositories.reasoning_repository import ReasoningRepository
from app.services.reasoning.context_builder import ReasoningContextBuilder
from app.services.reasoning.providers.llm_provider import ModularLLMProvider

class ReasoningEngine:
    """Multi-Step Reasoning Engine executing structured cross-modal & multi-hop context reasoning."""

    def __init__(self):
        self.context_builder = ReasoningContextBuilder()
        self.llm_provider = ModularLLMProvider()
        self.repo = ReasoningRepository()

    def run_reasoning_pipeline(
        self,
        db: Session,
        user_id: uuid.UUID,
        query: str,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ) -> dict:
        """Executes multi-step reasoning pipeline and returns structured JSON result."""
        # 1. Build aggregated ReasoningContext payload
        context = self.context_builder.build_context(
            db=db,
            user_id=user_id,
            query=query,
            conversation_id=conversation_id,
            image_upload_ids=image_upload_ids
        )

        # 2. Initialize ReasoningSession DB Record
        session = ReasoningSession(
            user_id=user_id,
            conversation_id=conversation_id,
            query_text=query,
            status="processing",
            confidence=1.0,
            result_json="{}"
        )
        session = self.repo.create_session(db, session)

        reasoning_steps = []
        linked_evidence = []
        resolved_entities = []
        contradictions = []
        missing_information = []
        step_confidences = []

        pipeline_tasks = [
            "entity_resolution",
            "conflict_detection",
            "cross_modal",
            "multi_hop",
            "confidence_propagation"
        ]

        db_traces = []
        db_evidences = []

        for step_idx, task_type in enumerate(pipeline_tasks, start=1):
            step_output = self.llm_provider.generate_reasoning_step(task_type, context)
            step_conf = float(step_output.get("confidence", 0.85))
            step_confidences.append(step_conf)

            thought = step_output.get("thought_process", "")
            step_data = step_output.get("data", {})

            reasoning_steps.append({
                "step_number": step_idx,
                "task_type": task_type,
                "thought_process": thought,
                "confidence": step_conf
            })

            # Record DB Trace
            trace_obj = ReasoningTrace(
                session_id=session.id,
                step_number=step_idx,
                task_type=task_type,
                input_data_json=json.dumps(step_data),
                thought_process=thought,
                confidence=step_conf
            )
            db_traces.append(trace_obj)

            # Extract structured result categories
            if "resolved_entities" in step_data:
                resolved_entities.extend(step_data["resolved_entities"])
            if "contradictions" in step_data:
                contradictions.extend(step_data["contradictions"])
            if "missing_information" in step_data:
                missing_information.extend(step_data["missing_information"])
            if "cross_modal_links" in step_data:
                for link in step_data["cross_modal_links"]:
                    linked_evidence.append({
                        "source": "image_analysis",
                        "id": link.get("image_upload_id"),
                        "modality": link.get("modality"),
                        "confidence": link.get("confidence")
                    })
            if "multi_hop_links" in step_data:
                for hop in step_data["multi_hop_links"]:
                    linked_evidence.append({
                        "source": "retrieval_chunk",
                        "id": hop.get("hop_id"),
                        "source_type": hop.get("source_type"),
                        "score": hop.get("score")
                    })

        # Save Traces to DB
        saved_traces = self.repo.create_traces(db, db_traces)

        # Link evidence to first trace step
        if saved_traces:
            first_trace = saved_traces[0]
            for ev in context.get("evidence", []):
                chunk_id = ev.get("chunk_id")
                if chunk_id and isinstance(chunk_id, uuid.UUID):
                    db_evidences.append(ReasoningEvidence(
                        trace_id=first_trace.id,
                        evidence_source="retrieval_chunk",
                        evidence_id=chunk_id,
                        relevance_score=float(ev.get("rerank_score", ev.get("score", 1.0)))
                    ))
            if db_evidences:
                self.repo.create_evidences(db, db_evidences)

        # Calculate Overall Confidence
        global_confidence = round(sum(step_confidences) / len(step_confidences), 4) if step_confidences else 1.0

        # Construct Final ReasoningResult JSON
        result = {
          "reasoning_steps": reasoning_steps,
          "linked_evidence": linked_evidence,
          "resolved_entities": resolved_entities,
          "contradictions": contradictions,
          "missing_information": missing_information,
          "confidence": global_confidence,
          "trace_id": str(session.id),
          "status": "completed"
        }

        # Update Session Record
        session.status = "completed"
        session.confidence = global_confidence
        session.result_json = json.dumps(result)
        db.commit()

        return result
