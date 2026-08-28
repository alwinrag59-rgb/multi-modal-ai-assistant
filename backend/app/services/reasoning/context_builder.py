import json
import uuid
from sqlalchemy.orm import Session

from app.models.models import ImageAnalysis
from app.repositories.conversation_repository import ConversationRepository
from app.services.memory.memory_manager import MemoryManager
from app.services.retrieval.retrieval_service import RetrievalService

class ReasoningContextBuilder:
    """Aggregates multi-modal context (messages, summaries, entities, evidence, vision) for reasoning engine."""

    def __init__(self):
        self.memory_manager = MemoryManager()
        self.retrieval_service = RetrievalService()

    def build_context(
        self,
        db: Session,
        user_id: uuid.UUID,
        query: str,
        conversation_id: uuid.UUID | None = None,
        image_upload_ids: list[uuid.UUID] | None = None,
        top_k_evidence: int = 5
    ) -> dict:
        """Constructs comprehensive ReasoningContext payload."""
        context = {
            "user_id": str(user_id),
            "query_text": query.strip(),
            "conversation_id": str(conversation_id) if conversation_id else None,
            "conversation_history": [],
            "memory_summaries": [],
            "entities": [],
            "evidence": [],
            "visual_analysis": []
        }

        # 1. Fetch Conversation Context, Memory Summaries, and Extracted Entities
        if conversation_id:
            conv_repo = ConversationRepository()
            conv = conv_repo.get_conversation(db, conversation_id)
            if conv and conv.user_id == user_id:
                # Active Sliding Window Messages
                sliding_window = self.memory_manager.get_sliding_context_window(db, user_id, conversation_id)
                recent_msgs = sliding_window.get("recent_messages", [])
                context["conversation_history"] = [
                    {"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()}
                    for m in recent_msgs
                ]
                
                # Active Memory Summary
                latest_summary = conv_repo.get_latest_summary(db, conversation_id)
                context["memory_summaries"] = [latest_summary.summary_text] if latest_summary else ([conv.summary] if conv.summary else [])

                # Linked Extracted Entities
                entities = conv_repo.get_entities_for_conversation(db, conversation_id)
                context["entities"] = [
                    {
                        "entity_name": e.entity_name,
                        "entity_type": e.entity_type,
                        "attributes": json.loads(e.attributes_json) if e.attributes_json else {}
                    }
                    for e in entities
                ]

        # 2. Retrieve Hybrid Evidence Chunks via RetrievalService
        evidence_list = self.retrieval_service.search_evidence(
            db=db,
            user_id=user_id,
            query=query,
            top_k=top_k_evidence
        )
        context["evidence"] = evidence_list

        # 3. Aggregate Image Analysis Payloads (OCR text, detected objects, scene captions)
        if image_upload_ids:
            for upload_id in image_upload_ids:
                analysis = db.query(ImageAnalysis).filter(
                    ImageAnalysis.upload_id == upload_id,
                    ImageAnalysis.deleted_at.is_(None)
                ).first()

                if analysis:
                    try:
                        detected_objs = json.loads(analysis.objects_json) if analysis.objects_json else []
                    except Exception:
                        detected_objs = []

                    try:
                        color_palette = json.loads(analysis.dominant_colors) if analysis.dominant_colors else []
                    except Exception:
                        color_palette = []

                    context["visual_analysis"].append({
                        "upload_id": str(upload_id),
                        "ocr_text": analysis.ocr_text or "",
                        "captions": [analysis.caption] if analysis.caption else [],
                        "scene_description": analysis.scene_description or "",
                        "objects": detected_objs,
                        "dominant_colors": color_palette,
                        "quality_score": analysis.quality_score
                    })

        return context
