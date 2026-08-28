import uuid
from datetime import datetime, timezone
from typing import Sequence
from sqlalchemy import select, or_, func
from sqlalchemy.orm import Session

from app.models.models import (
    Conversation,
    Message,
    MemorySummary,
    Entity,
    ImageReference,
    UserPreference
)

class ConversationRepository:
    """Repository managing database persistence for Phase 5 Context Memory tables."""

    # --------------------------------------------------------------------------
    # Conversation CRUD
    # --------------------------------------------------------------------------
    @staticmethod
    def create_conversation(db: Session, conversation: Conversation) -> Conversation:
        """Creates a new conversation record."""
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    @staticmethod
    def get_conversation(db: Session, conversation_id: uuid.UUID) -> Conversation | None:
        """Retrieves an active conversation record by ID."""
        return db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.deleted_at.is_(None)
            )
        ).scalars().first()

    @staticmethod
    def list_conversations(
        db: Session,
        user_id: uuid.UUID,
        search_query: str | None = None,
        skip: int = 0,
        limit: int = 50
    ) -> Sequence[Conversation]:
        """Lists active conversations for a user with optional title search and pagination."""
        stmt = select(Conversation).where(
            Conversation.user_id == user_id,
            Conversation.deleted_at.is_(None)
        )
        if search_query:
            stmt = stmt.where(Conversation.title.ilike(f"%{search_query}%"))
            
        stmt = stmt.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit)
        return db.execute(stmt).scalars().all()

    @staticmethod
    def update_conversation_title(db: Session, conversation_id: uuid.UUID, new_title: str) -> Conversation | None:
        """Updates title string of a conversation."""
        record = ConversationRepository.get_conversation(db, conversation_id)
        if record:
            record.title = new_title
            record.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(record)
        return record

    @staticmethod
    def soft_delete_conversation(db: Session, conversation_id: uuid.UUID) -> bool:
        """Soft deletes a conversation record and its associated messages."""
        record = ConversationRepository.get_conversation(db, conversation_id)
        if record:
            now = datetime.now(timezone.utc)
            record.deleted_at = now
            # Also soft delete messages
            db.query(Message).filter(Message.conversation_id == conversation_id).update({"deleted_at": now})
            db.commit()
            return True
        return False

    # --------------------------------------------------------------------------
    # Message CRUD & Windowing
    # --------------------------------------------------------------------------
    @staticmethod
    def create_message(db: Session, message: Message) -> Message:
        """Persists a new message in a conversation thread."""
        db.add(message)
        # Touch parent conversation updated_at
        conv = db.query(Conversation).filter(Conversation.id == message.conversation_id).first()
        if conv:
            conv.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(message)
        return message

    @staticmethod
    def get_messages(
        db: Session,
        conversation_id: uuid.UUID,
        skip: int = 0,
        limit: int = 50
    ) -> Sequence[Message]:
        """Fetches active messages for a conversation ordered chronologically."""
        return db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None)
            )
            .order_by(Message.created_at.asc())
            .offset(skip)
            .limit(limit)
        ).scalars().all()

    @staticmethod
    def get_recent_messages(db: Session, conversation_id: uuid.UUID, limit: int = 10) -> list[Message]:
        """Fetches the most recent active messages for active context window construction."""
        recent = db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None)
            )
            .order_by(Message.created_at.desc())
            .limit(limit)
        ).scalars().all()
        # Return in ascending chronological order
        return list(reversed(recent))

    @staticmethod
    def count_messages(db: Session, conversation_id: uuid.UUID) -> int:
        """Returns total active message count for a conversation."""
        return db.scalar(
            select(func.count(Message.id)).where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None)
            )
        ) or 0

    # --------------------------------------------------------------------------
    # Summaries & Long-term Context
    # --------------------------------------------------------------------------
    @staticmethod
    def create_summary(db: Session, summary: MemorySummary) -> MemorySummary:
        """Saves a new long-term context summary record."""
        db.add(summary)
        # Update summary field on conversation
        conv = db.query(Conversation).filter(Conversation.id == summary.conversation_id).first()
        if conv:
            conv.summary = summary.summary_text
        db.commit()
        db.refresh(summary)
        return summary

    @staticmethod
    def get_latest_summary(db: Session, conversation_id: uuid.UUID) -> MemorySummary | None:
        """Retrieves the most recent MemorySummary record for a conversation."""
        return db.execute(
            select(MemorySummary)
            .where(
                MemorySummary.conversation_id == conversation_id,
                MemorySummary.deleted_at.is_(None)
            )
            .order_by(MemorySummary.created_at.desc())
        ).scalars().first()

    # --------------------------------------------------------------------------
    # Entity Tracking & Image References
    # --------------------------------------------------------------------------
    @staticmethod
    def create_entity(db: Session, entity: Entity) -> Entity:
        """Saves a named entity linked to a conversation and message."""
        db.add(entity)
        db.commit()
        db.refresh(entity)
        return entity

    @staticmethod
    def get_entities_for_conversation(db: Session, conversation_id: uuid.UUID) -> Sequence[Entity]:
        """Lists active named entities extracted in a conversation thread."""
        return db.execute(
            select(Entity).where(
                Entity.conversation_id == conversation_id,
                Entity.deleted_at.is_(None)
            )
        ).scalars().all()

    @staticmethod
    def create_image_reference(db: Session, ref: ImageReference) -> ImageReference:
        """Links an uploaded image payload and analysis record to a message."""
        db.add(ref)
        db.commit()
        db.refresh(ref)
        return ref

    @staticmethod
    def get_image_references_for_message(db: Session, message_id: uuid.UUID) -> Sequence[ImageReference]:
        """Lists image references attached to a specific message."""
        return db.execute(
            select(ImageReference).where(
                ImageReference.message_id == message_id,
                ImageReference.deleted_at.is_(None)
            )
        ).scalars().all()

    # --------------------------------------------------------------------------
    # User Preferences Memory
    # --------------------------------------------------------------------------
    @staticmethod
    def set_user_preference(db: Session, user_id: uuid.UUID, key: str, value: str) -> UserPreference:
        """Sets or updates a user preference key-value pair."""
        pref = db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.key == key,
                UserPreference.deleted_at.is_(None)
            )
        ).scalars().first()

        if pref:
            pref.value = value
            pref.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(pref)
            return pref
        else:
            new_pref = UserPreference(user_id=user_id, key=key, value=value)
            db.add(new_pref)
            db.commit()
            db.refresh(new_pref)
            return new_pref

    @staticmethod
    def get_user_preferences(db: Session, user_id: uuid.UUID) -> Sequence[UserPreference]:
        """Lists all user preferences for a profile."""
        return db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.deleted_at.is_(None)
            )
        ).scalars().all()
