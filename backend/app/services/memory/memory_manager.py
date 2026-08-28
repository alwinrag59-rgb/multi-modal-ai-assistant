import json
import uuid
from typing import Sequence
from sqlalchemy.orm import Session

from app.core.exceptions import APIException
from app.models.models import (
    Conversation,
    Message,
    ImageReference,
    UserPreference
)
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.upload_repository import UploadRepository
from app.repositories.analysis_repository import AnalysisRepository
from app.services.memory.summarizer import MemorySummarizer
from app.services.memory.entity_tracker import EntityTracker

class MemoryManager:
    """Core Memory Subsystem managing sliding context windows, message persistence, and preferences."""

    def __init__(self):
        self.repo = ConversationRepository()
        self.upload_repo = UploadRepository()
        self.analysis_repo = AnalysisRepository()
        self.summarizer = MemorySummarizer()
        self.entity_tracker = EntityTracker()

    def estimate_token_count(self, content: str) -> int:
        """Estimates token length using word-count scaling heuristic."""
        if not content:
            return 0
        words = content.split()
        return int(len(words) * 1.3) + 1

    def create_conversation(
        self,
        db: Session,
        user_id: uuid.UUID,
        title: str = "New Conversation",
        system_prompt: str | None = None
    ) -> Conversation:
        """Creates a new conversation thread owned by user."""
        conversation = Conversation(
            user_id=user_id,
            title=title.strip() if title else "New Conversation",
            system_prompt=system_prompt.strip() if system_prompt else None
        )
        return self.repo.create_conversation(db, conversation)

    def get_conversation(self, db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID) -> Conversation:
        """Retrieves active conversation and enforces owner-only authorization."""
        conv = self.repo.get_conversation(db, conversation_id)
        if not conv:
            raise APIException(status_code=404, message="Conversation not found.")
        if conv.user_id != user_id:
            raise APIException(status_code=403, message="Access denied: You do not own this conversation.")
        return conv

    def list_conversations(
        db_self,
        db: Session,
        user_id: uuid.UUID,
        search_query: str | None = None,
        skip: int = 0,
        limit: int = 50
    ) -> Sequence[Conversation]:
        """Lists active conversations for a user with title search filter and pagination."""
        return ConversationRepository.list_conversations(db, user_id, search_query, skip, limit)

    def update_conversation(
        self,
        db: Session,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        title: str
    ) -> Conversation:
        """Renames a conversation thread with owner authorization."""
        self.get_conversation(db, user_id, conversation_id)
        updated = self.repo.update_conversation_title(db, conversation_id, title)
        if not updated:
            raise APIException(status_code=404, message="Conversation not found.")
        return updated

    def delete_conversation(self, db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
        """Soft deletes a conversation thread with owner authorization."""
        self.get_conversation(db, user_id, conversation_id)
        return self.repo.soft_delete_conversation(db, conversation_id)

    def add_message(
        self,
        db: Session,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        metadata: dict | None = None,
        image_upload_ids: list[uuid.UUID] | None = None
    ) -> Message:
        """Adds a message to a conversation thread, triggers entity extraction & auto-summarization."""
        if role not in ("user", "assistant", "system", "tool"):
            raise APIException(status_code=400, message=f"Invalid message role: {role}")

        # Verify conversation ownership
        conv = self.get_conversation(db, user_id, conversation_id)

        token_cnt = self.estimate_token_count(content)
        metadata_str = json.dumps(metadata) if metadata else "{}"

        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            metadata_json=metadata_str,
            token_count=token_cnt
        )
        saved_message = self.repo.create_message(db, message)

        # Bind image references if provided
        if image_upload_ids:
            for upload_id in image_upload_ids:
                upload_rec = self.upload_repo.get_by_id(db, upload_id)
                if upload_rec and upload_rec.user_id == user_id:
                    analysis_rec = self.analysis_repo.get_by_upload_id(db, upload_id)
                    img_ref = ImageReference(
                        conversation_id=conversation_id,
                        message_id=saved_message.id,
                        upload_id=upload_id,
                        analysis_id=analysis_rec.id if analysis_rec else None
                    )
                    self.repo.create_image_reference(db, img_ref)

        # Automatic Entity Extraction & Linking
        self.entity_tracker.extract_and_link_entities(db, conversation_id, saved_message.id, content)

        # Context Window Check: Trigger automatic memory summarization if message count threshold (>= 10) reached
        total_msgs = self.repo.count_messages(db, conversation_id)
        if total_msgs >= 10:
            all_msgs = self.repo.get_messages(db, conversation_id, skip=0, limit=100)
            self.summarizer.summarize_conversation_history(db, conv, list(all_msgs))

        return saved_message

    def get_messages(
        self,
        db: Session,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        skip: int = 0,
        limit: int = 50
    ) -> Sequence[Message]:
        """Gets paginated messages for a conversation after enforcing ownership security."""
        self.get_conversation(db, user_id, conversation_id)
        return self.repo.get_messages(db, conversation_id, skip, limit)

    def get_sliding_context_window(
        self,
        db: Session,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        window_size: int = 10
    ) -> dict:
        """Constructs sliding context window containing recent active messages and active summary."""
        conv = self.get_conversation(db, user_id, conversation_id)
        recent_messages = self.repo.get_recent_messages(db, conversation_id, limit=window_size)
        latest_summary = self.repo.get_latest_summary(db, conversation_id)

        return {
            "conversation_id": conv.id,
            "title": conv.title,
            "system_prompt": conv.system_prompt,
            "active_summary": latest_summary.summary_text if latest_summary else conv.summary,
            "recent_messages": recent_messages,
            "total_messages": self.repo.count_messages(db, conversation_id)
        }

    def set_user_preference(self, db: Session, user_id: uuid.UUID, key: str, value: str) -> UserPreference:
        """Sets or updates a key-value user preference."""
        return self.repo.set_user_preference(db, user_id, key, value)

    def get_user_preferences(self, db: Session, user_id: uuid.UUID) -> Sequence[UserPreference]:
        """Lists user preference memory items for current user."""
        return self.repo.get_user_preferences(db, user_id)
