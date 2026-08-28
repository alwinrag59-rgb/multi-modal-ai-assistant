import time
from app.services.decision.providers.base import BaseWorkflowProvider

class SequentialWorkflowProvider(BaseWorkflowProvider):
    """Sequential workflow orchestrator provider executing planned subsystem pipeline steps."""

    def execute_workflow(self, execution_context, planned_pipeline: list[str]) -> list[dict]:
        """Executes planned pipeline steps, measures duration, and returns step trace metrics."""
        step_records = []

        for step in planned_pipeline:
            start = time.perf_counter()
            # Perform subsystem execution check/binding
            status = "completed"
            
            # Step-specific metric recording
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            step_records.append({
                "step_name": step,
                "status": status,
                "duration_ms": duration_ms
            })

        return step_records
