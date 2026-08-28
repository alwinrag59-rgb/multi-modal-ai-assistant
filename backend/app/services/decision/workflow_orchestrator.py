import time
from sqlalchemy.orm import Session
from app.services.decision.execution_context import ExecutionContext
from app.services.decision.providers.workflow_provider import SequentialWorkflowProvider
from app.services.reasoning.context_builder import ReasoningContextBuilder
from app.services.reasoning.reasoning_engine import ReasoningEngine
from app.services.ambiguity.ambiguity_analyzer import AmbiguityAnalyzer
from app.services.validation.response_validator import ResponseValidator

class WorkflowOrchestrator:
    """Orchestrates subsystem execution steps in the planned workflow pipeline."""

    def __init__(self):
        self.provider = SequentialWorkflowProvider()
        self.context_builder = ReasoningContextBuilder()
        self.reasoning_engine = ReasoningEngine()
        self.ambiguity_analyzer = AmbiguityAnalyzer()
        self.response_validator = ResponseValidator()

    def orchestrate_workflow(self, db: Session, context: ExecutionContext, planned_pipeline: list[str]) -> list[dict]:
        """Runs the sequential pipeline workflow steps, measuring timing metrics and updating execution context."""
        step_records = []
        db_start = time.perf_counter()

        # Build context from previous phases (simulating lazy execution/pre-fetching)
        ctx_data = self.context_builder.build_context(
            db=db,
            user_id=context.user_id,
            query=context.query_text,
            conversation_id=context.conversation_id,
            image_upload_ids=context.image_upload_ids
        )
        context.visual_analysis = ctx_data.get("visual_analysis", [])
        context.conversation_history = ctx_data.get("conversation_history", [])
        context.memory_summaries = ctx_data.get("memory_summaries", [])
        context.entities = ctx_data.get("entities", [])
        context.evidence = ctx_data.get("evidence", [])

        context.db_latency_ms = round((time.perf_counter() - db_start) * 1000, 2)

        for step in planned_pipeline:
            start = time.perf_counter()
            status = "completed"

            try:
                if step == "memory":
                    context.log_diagnostic("memory", "Retrieved conversation context and active summaries.")
                elif step == "image_analysis":
                    context.log_diagnostic("image_analysis", f"Fetched visual analysis for {len(context.image_upload_ids)} images.")
                elif step == "retrieval":
                    context.log_diagnostic("retrieval", f"Retrieved {len(context.evidence)} evidence objects.")
                elif step == "reasoning":
                    model_start = time.perf_counter()
                    context.reasoning_result = self.reasoning_engine.run_reasoning_pipeline(
                        db=db,
                        user_id=context.user_id,
                        query=context.query_text,
                        conversation_id=context.conversation_id,
                        image_upload_ids=context.image_upload_ids
                    )
                    context.model_latency_ms += (time.perf_counter() - model_start) * 1000
                    context.log_diagnostic("reasoning", "Completed multi-step reasoning steps.")
                elif step == "ambiguity":
                    model_start = time.perf_counter()
                    context.ambiguity_result = self.ambiguity_analyzer.analyze_ambiguity(
                        db=db,
                        user_id=context.user_id,
                        query=context.query_text,
                        reasoning_result=context.reasoning_result,
                        conversation_id=context.conversation_id,
                        image_upload_ids=context.image_upload_ids
                    )
                    context.model_latency_ms += (time.perf_counter() - model_start) * 1000
                    context.log_diagnostic("ambiguity", "Completed ambiguity and clarification checks.")
                elif step == "validation":
                    model_start = time.perf_counter()
                    context.validation_result = self.response_validator.validate_pipeline(
                        db=db,
                        user_id=context.user_id,
                        query=context.query_text,
                        reasoning_result=context.reasoning_result,
                        ambiguity_result=context.ambiguity_result,
                        conversation_id=context.conversation_id,
                        image_upload_ids=context.image_upload_ids
                    )
                    context.model_latency_ms += (time.perf_counter() - model_start) * 1000
                    context.log_diagnostic("validation", "Completed response validation layer checks.")
            except Exception as e:
                status = "failed"
                context.log_diagnostic(step, f"Subsystem execution failed: {str(e)}")

            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            step_records.append({
                "step_name": step,
                "status": status,
                "duration_ms": duration_ms
            })

        context.model_latency_ms = round(context.model_latency_ms, 2)
        return step_records
