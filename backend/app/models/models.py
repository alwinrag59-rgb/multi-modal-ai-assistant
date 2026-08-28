import uuid
from datetime import datetime, timezone
from sqlalchemy import DateTime, String, Boolean, ForeignKey, Uuid, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.database import Base

class TimestampMixin:
    """Mixin to add audited created_at, updated_at, and soft-delete deleted_at columns."""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

class User(Base, TimestampMixin):
    """User accounts table model."""
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    role: Mapped[str] = mapped_column(
        String(20),
        default="user",  # Roles: user, admin
        nullable=False
    )
    last_login: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    sessions: Mapped[list["Session"]] = relationship(
        "Session",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    uploaded_files: Mapped[list["UploadedFile"]] = relationship(
        "UploadedFile",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    preferences: Mapped[list["UserPreference"]] = relationship(
        "UserPreference",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    knowledge_documents: Mapped[list["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    retrieval_logs: Mapped[list["RetrievalLog"]] = relationship(
        "RetrievalLog",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    reasoning_sessions: Mapped[list["ReasoningSession"]] = relationship(
        "ReasoningSession",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    ambiguity_sessions: Mapped[list["AmbiguitySession"]] = relationship(
        "AmbiguitySession",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    validation_sessions: Mapped[list["ValidationSession"]] = relationship(
        "ValidationSession",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    execution_sessions: Mapped[list["ExecutionSession"]] = relationship(
        "ExecutionSession",
        back_populates="user",
        cascade="all, delete-orphan"
    )


class Session(Base, TimestampMixin):
    """Active device sessions table model."""
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ip_address: Mapped[str | None] = mapped_column(
        String(45),  # Fits IPv4 and IPv6 lengths
        nullable=True
    )
    user_agent: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True
    )
    last_activity: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="sessions")
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken",
        back_populates="session",
        cascade="all, delete-orphan"
    )


class RefreshToken(Base, TimestampMixin):
    """JWT Refresh Tokens tracking table model."""
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    token: Mapped[str] = mapped_column(
        String(512),
        unique=True,
        nullable=False,
        index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )
    revoked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")
    session: Mapped["Session"] = relationship("Session", back_populates="refresh_tokens")


class UploadedFile(Base, TimestampMixin):
    """Uploaded files tracking table model."""
    __tablename__ = "uploaded_files"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    file_extension: Mapped[str] = mapped_column(
        String(10),
        nullable=False
    )
    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )
    width: Mapped[int | None] = mapped_column(
        nullable=True
    )
    height: Mapped[int | None] = mapped_column(
        nullable=True
    )
    file_size: Mapped[int] = mapped_column(
        nullable=False
    )
    storage_path: Mapped[str] = mapped_column(
        String(512),
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="uploaded",
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="uploaded_files")
    analysis: Mapped["ImageAnalysis | None"] = relationship(
        "ImageAnalysis",
        back_populates="uploaded_file",
        uselist=False,
        cascade="all, delete-orphan"
    )


class ImageAnalysis(Base, TimestampMixin):
    """Structured image analysis results table model."""
    __tablename__ = "image_analysis"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    upload_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("uploaded_files.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )
    ocr_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )
    detected_language: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )
    objects_json: Mapped[str] = mapped_column(
        Text,
        default="[]",
        nullable=False
    )
    scene_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )
    caption: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )
    dominant_colors: Mapped[str] = mapped_column(
        Text,
        default="[]",
        nullable=False
    )
    orientation_degrees: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    quality_score: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="completed",
        nullable=False
    )

    # Relationships
    uploaded_file: Mapped["UploadedFile"] = relationship("UploadedFile", back_populates="analysis")


class Conversation(Base, TimestampMixin):
    """Conversation thread table model."""
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    title: Mapped[str] = mapped_column(
        String(255),
        default="New Conversation",
        nullable=False
    )
    summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )
    system_prompt: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )
    summaries: Mapped[list["MemorySummary"]] = relationship(
        "MemorySummary",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )
    entities: Mapped[list["Entity"]] = relationship(
        "Entity",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )
    image_references: Mapped[list["ImageReference"]] = relationship(
        "ImageReference",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )


class Message(Base, TimestampMixin):
    """Message table model storing user, assistant, system, and tool roles."""
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    metadata_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )
    token_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")
    entities: Mapped[list["Entity"]] = relationship(
        "Entity",
        back_populates="message",
        cascade="all, delete-orphan"
    )
    image_references: Mapped[list["ImageReference"]] = relationship(
        "ImageReference",
        back_populates="message",
        cascade="all, delete-orphan"
    )


class MemorySummary(Base, TimestampMixin):
    """Long-term rolled-up context summaries for a conversation."""
    __tablename__ = "memory_summaries"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    summary_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    start_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        nullable=True
    )
    end_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        nullable=True
    )
    message_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="summaries")


class Entity(Base, TimestampMixin):
    """Extracted named entities (people, orgs, locations, products, dates, custom)."""
    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    entity_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )
    entity_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    attributes_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="entities")
    message: Mapped["Message | None"] = relationship("Message", back_populates="entities")


class ImageReference(Base, TimestampMixin):
    """Tracks uploaded file and analysis attachments bound to conversations/messages."""
    __tablename__ = "image_references"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    upload_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("uploaded_files.id", ondelete="CASCADE"),
        nullable=False
    )
    analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("image_analysis.id", ondelete="SET NULL"),
        nullable=True
    )

    # Relationships
    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="image_references")
    message: Mapped["Message"] = relationship("Message", back_populates="image_references")


class UserPreference(Base, TimestampMixin):
    """User-level settings and preference memory key-value pairs."""
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )
    value: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="preferences")


class KnowledgeDocument(Base, TimestampMixin):
    """Indexed knowledge source payload (message, ocr, caption, scene, summary, entity)."""
    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    metadata_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="knowledge_documents")
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(
        "KnowledgeChunk",
        back_populates="document",
        cascade="all, delete-orphan"
    )


class KnowledgeChunk(Base, TimestampMixin):
    """Splitted text chunk indexing boundary."""
    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    chunk_index: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    token_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )
    vector_id: Mapped[int] = mapped_column(
        default=-1,
        nullable=False,
        index=True
    )

    # Relationships
    document: Mapped["KnowledgeDocument"] = relationship("KnowledgeDocument", back_populates="chunks")
    embeddings: Mapped[list["EmbeddingMetadata"]] = relationship(
        "EmbeddingMetadata",
        back_populates="chunk",
        cascade="all, delete-orphan"
    )


class EmbeddingMetadata(Base, TimestampMixin):
    """Metadata tracking chunk vector embeddings."""
    __tablename__ = "embedding_metadata"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("knowledge_chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    model_name: Mapped[str] = mapped_column(
        String(100),
        default="BAAI/bge-base-en-v1.5",
        nullable=False
    )
    dimension: Mapped[int] = mapped_column(
        default=768,
        nullable=False
    )

    # Relationships
    chunk: Mapped["KnowledgeChunk"] = relationship("KnowledgeChunk", back_populates="embeddings")


class RetrievalLog(Base, TimestampMixin):
    """Audit log storing evidence queries and result counts."""
    __tablename__ = "retrieval_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    query_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    top_k: Mapped[int] = mapped_column(
        default=5,
        nullable=False
    )
    filters_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )
    results_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="retrieval_logs")


class ReasoningSession(Base, TimestampMixin):
    """Reasoning session tracking multi-step reasoning execution for a query."""
    __tablename__ = "reasoning_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    query_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="completed",
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )
    result_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="reasoning_sessions")
    traces: Mapped[list["ReasoningTrace"]] = relationship(
        "ReasoningTrace",
        back_populates="session",
        cascade="all, delete-orphan"
    )


class ReasoningTrace(Base, TimestampMixin):
    """Step-by-step reasoning trace step."""
    __tablename__ = "reasoning_traces"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("reasoning_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    step_number: Mapped[int] = mapped_column(
        nullable=False
    )
    task_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    input_data_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )
    thought_process: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )

    # Relationships
    session: Mapped["ReasoningSession"] = relationship("ReasoningSession", back_populates="traces")
    evidences: Mapped[list["ReasoningEvidence"]] = relationship(
        "ReasoningEvidence",
        back_populates="trace",
        cascade="all, delete-orphan"
    )


class ReasoningEvidence(Base, TimestampMixin):
    """Evidence bindings used in a specific reasoning trace step."""
    __tablename__ = "reasoning_evidences"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    trace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("reasoning_traces.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    evidence_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True
    )
    relevance_score: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )

    # Relationships
    trace: Mapped["ReasoningTrace"] = relationship("ReasoningTrace", back_populates="evidences")


class AmbiguitySession(Base, TimestampMixin):
    """Session tracking ambiguity evaluation, status, and generated clarification questions."""
    __tablename__ = "ambiguity_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    reasoning_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("reasoning_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="clear",
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )
    result_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="ambiguity_sessions")
    clarifications: Mapped[list["ClarificationHistory"]] = relationship(
        "ClarificationHistory",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    confidence_records: Mapped[list["ConfidenceRecord"]] = relationship(
        "ConfidenceRecord",
        back_populates="session",
        cascade="all, delete-orphan"
    )


class ClarificationHistory(Base, TimestampMixin):
    """History of generated clarification questions and user responses."""
    __tablename__ = "clarification_histories"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("ambiguity_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    question: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    priority: Mapped[int] = mapped_column(
        default=1,
        nullable=False
    )
    issue_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    user_response: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Relationships
    session: Mapped["AmbiguitySession"] = relationship("AmbiguitySession", back_populates="clarifications")


class ConfidenceRecord(Base, TimestampMixin):
    """Component-level confidence score tracking record."""
    __tablename__ = "confidence_records"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("ambiguity_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    component: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    score: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )

    # Relationships
    session: Mapped["AmbiguitySession"] = relationship("AmbiguitySession", back_populates="confidence_records")


class ValidationSession(Base, TimestampMixin):
    """Session tracking response validation, output category, overall confidence, and audit JSON."""
    __tablename__ = "validation_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    reasoning_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("reasoning_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    ambiguity_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ambiguity_sessions.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="VALID",
        nullable=False
    )
    overall_confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )
    result_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="validation_sessions")
    validated_claims: Mapped[list["ValidatedClaim"]] = relationship(
        "ValidatedClaim",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    citations: Mapped[list["CitationRecord"]] = relationship(
        "CitationRecord",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    warnings: Mapped[list["ValidationWarning"]] = relationship(
        "ValidationWarning",
        back_populates="session",
        cascade="all, delete-orphan"
    )


class ValidatedClaim(Base, TimestampMixin):
    """Individual claim verification result."""
    __tablename__ = "validated_claims"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("validation_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    claim_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    is_supported: Mapped[bool] = mapped_column(
        default=True,
        nullable=False
    )
    confidence: Mapped[float] = mapped_column(
        default=1.0,
        nullable=False
    )

    # Relationships
    session: Mapped["ValidationSession"] = relationship("ValidationSession", back_populates="validated_claims")


class CitationRecord(Base, TimestampMixin):
    """Citation record binding claim statement to evidence/vision ID."""
    __tablename__ = "citation_records"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("validation_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        nullable=False,
        index=True
    )
    citation_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Relationships
    session: Mapped["ValidationSession"] = relationship("ValidationSession", back_populates="citations")


class ValidationWarning(Base, TimestampMixin):
    """Validation warning flag generated during verification."""
    __tablename__ = "validation_warnings"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("validation_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    warning_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    message: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    severity: Mapped[str] = mapped_column(
        String(20),
        default="medium",
        nullable=False
    )

    # Relationships
    session: Mapped["ValidationSession"] = relationship("ValidationSession", back_populates="warnings")


class ExecutionSession(Base, TimestampMixin):
    """Session tracking workflow decision, planned pipeline steps, execution time, and audit JSON."""
    __tablename__ = "execution_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    decision: Mapped[str] = mapped_column(
        String(50),
        default="DIRECT_RESPONSE",
        nullable=False
    )
    pipeline_steps_json: Mapped[str] = mapped_column(
        Text,
        default="[]",
        nullable=False
    )
    result_json: Mapped[str] = mapped_column(
        Text,
        default="{}",
        nullable=False
    )
    execution_time_ms: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="execution_sessions")
    steps: Mapped[list["ExecutionStep"]] = relationship(
        "ExecutionStep",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    logs: Mapped[list["DecisionLog"]] = relationship(
        "DecisionLog",
        back_populates="session",
        cascade="all, delete-orphan"
    )
    metrics: Mapped[list["ExecutionMetrics"]] = relationship(
        "ExecutionMetrics",
        back_populates="session",
        cascade="all, delete-orphan"
    )


class ExecutionStep(Base, TimestampMixin):
    """Individual subsystem execution step record in the workflow pipeline."""
    __tablename__ = "execution_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("execution_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    step_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="completed",
        nullable=False
    )
    duration_ms: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False
    )

    # Relationships
    session: Mapped["ExecutionSession"] = relationship("ExecutionSession", back_populates="steps")


class DecisionLog(Base, TimestampMixin):
    """Log entry detailing rules triggered and decision evaluation steps."""
    __tablename__ = "decision_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("execution_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    rule_triggered: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    log_message: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Relationships
    session: Mapped["ExecutionSession"] = relationship("ExecutionSession", back_populates="logs")


class ExecutionMetrics(Base, TimestampMixin):
    """Performance timing metrics detailing database latency, model latency, and total duration."""
    __tablename__ = "execution_metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("execution_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    total_duration_ms: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False
    )
    db_latency_ms: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False
    )
    model_latency_ms: Mapped[float] = mapped_column(
        default=0.0,
        nullable=False
    )

    # Relationships
    session: Mapped["ExecutionSession"] = relationship("ExecutionSession", back_populates="metrics")
