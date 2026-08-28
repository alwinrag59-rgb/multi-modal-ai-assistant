from sqlalchemy.orm import Session
from app.models.models import Conversation, Message, MemorySummary
from app.repositories.conversation_repository import ConversationRepository

class MemorySummarizer:
    """Automatic Context Memory Summarizer service rolling historical messages into summary records."""

    def __init__(self):
        self.repo = ConversationRepository()

    def summarize_conversation_history(
        self,
        db: Session,
        conversation: Conversation,
        messages: list[Message]
    ) -> MemorySummary | None:
        """Rolls up historical messages into a structured MemorySummary record."""
        if not messages:
            return None

        message_count = len(messages)
        start_id = messages[0].id
        end_id = messages[-1].id

        # Extract topics and key queries/responses
        user_queries = [m.content for m in messages if m.role == "user"]
        assistant_replies = [m.content for m in messages if m.role == "assistant"]

        top_queries = " | ".join(user_queries[:3]) if user_queries else "General discussion."
        
        summary_text = (
            f"Conversation thread '{conversation.title}' containing {message_count} messages. "
            f"Key user topics explored: '{top_queries}'. "
            f"Exchanged {len(user_queries)} user inputs and {len(assistant_replies)} assistant responses."
        )

        summary_record = MemorySummary(
            conversation_id=conversation.id,
            summary_text=summary_text,
            start_message_id=start_id,
            end_message_id=end_id,
            message_count=message_count
        )

        return self.repo.create_summary(db, summary_record)
