import uuid
from typing import Any

class ExecutionContext:
    """Unified container storing state, data payloads, metrics, and diagnostics across pipeline phases."""

    def __init__(
        self,
        user_id: uuid.UUID,
        query: str,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ):
        self.user_id = user_id
        self.query_text = query.strip()
        self.conversation_id = conversation_id
        self.image_upload_ids = image_upload_ids or []
        self.intent: str = "GENERAL_IMAGE_QA"

        # Multi-modal Subsystem Inputs & Outputs
        self.visual_analysis: list[dict] = []
        self.conversation_history: list[dict] = []
        self.memory_summaries: list[str] = []
        self.entities: list[dict] = []
        self.evidence: list[dict] = []
        self.reasoning_result: dict | None = None
        self.ambiguity_result: dict | None = None
        self.validation_result: dict | None = None

        # Timing & Performance Metrics
        self.total_duration_ms: float = 0.0
        self.db_latency_ms: float = 0.0
        self.model_latency_ms: float = 0.0

        # Diagnostics & Trace Logs
        self.diagnostics: list[dict] = []

    def log_diagnostic(self, stage: str, message: str, details: Any = None):
        """Appends a diagnostic trace entry."""
        self.diagnostics.append({
            "stage": stage,
            "message": message,
            "details": details
        })

    def to_dict(self) -> dict:
        """Serializes ExecutionContext into dictionary structure."""
        return {
            "user_id": str(self.user_id),
            "query_text": self.query_text,
            "conversation_id": str(self.conversation_id) if self.conversation_id else None,
            "image_upload_ids": [str(i) for i in self.image_upload_ids],
            "visual_analysis_count": len(self.visual_analysis),
            "conversation_messages": len(self.conversation_history),
            "evidence_count": len(self.evidence),
            "has_reasoning": self.reasoning_result is not None,
            "has_ambiguity": self.ambiguity_result is not None,
            "has_validation": self.validation_result is not None,
            "timing": {
                "total_duration_ms": self.total_duration_ms,
                "db_latency_ms": self.db_latency_ms,
                "model_latency_ms": self.model_latency_ms
            }
        }
