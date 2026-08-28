import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, ConfigDict

class UserRegister(BaseModel):
    """Schema representing user registration input."""
    email: EmailStr = Field(..., description="User's unique email address")
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_-]+$", description="Unique username (alphanumeric, underscores, hyphens)")
    password: str = Field(..., min_length=8, description="Strong password matching security policy requirements")

class UserLogin(BaseModel):
    """Schema representing user login credentials."""
    username_or_email: str = Field(..., description="Unique username or email address")
    password: str = Field(..., description="User's plain password")

class UserResponse(BaseModel):
    """Schema representing sanitized user profile details."""
    id: uuid.UUID
    email: EmailStr
    username: str
    role: str
    is_active: bool
    is_verified: bool
    last_login: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class TokenResponse(BaseModel):
    """Schema representing successful login token response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class TokenRefresh(BaseModel):
    """Schema representing token refresh request."""
    refresh_token: str = Field(..., description="Long-lived Refresh Token")


class UploadedFileResponse(BaseModel):
    """Schema representing file metadata in API responses."""
    id: uuid.UUID
    original_filename: str
    mime_type: str
    file_extension: str
    checksum_sha256: str
    width: int | None = None
    height: int | None = None
    file_size: int
    status: str
    secure_reference: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DetectedObjectSchema(BaseModel):
    """Schema representing a single detected object in an image."""
    label: str
    confidence: float
    bbox: list[float] = Field(..., description="[xmin, ymin, xmax, ymax] normalized coordinates")


class ColorPaletteSchema(BaseModel):
    """Schema representing a dominant color in an image."""
    hex: str
    rgb: list[int]
    percentage: float


class ImageAnalysisResponse(BaseModel):
    """Schema representing structured JSON visual analysis response."""
    id: uuid.UUID
    upload_id: uuid.UUID
    ocr_text: str | None = None
    detected_language: str | None = None
    objects: list[DetectedObjectSchema] = []
    scene_description: str | None = None
    caption: str | None = None
    dominant_colors: list[ColorPaletteSchema] = []
    orientation_degrees: int = 0
    quality_score: float = 1.0
    confidence: float = 1.0
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Phase 5 Context Memory Schemas
# ------------------------------------------------------------------------------

class ConversationCreate(BaseModel):
    """Schema for creating a new conversation thread."""
    title: str = Field(default="New Conversation", max_length=255)
    system_prompt: str | None = None


class ConversationUpdate(BaseModel):
    """Schema for updating/renaming a conversation thread."""
    title: str = Field(..., min_length=1, max_length=255)


class MessageCreate(BaseModel):
    """Schema for posting a new message."""
    conversation_id: uuid.UUID
    role: str = Field(..., description="Role: 'user', 'assistant', 'system', or 'tool'")
    content: str = Field(..., min_length=1)
    image_upload_ids: list[uuid.UUID] = Field(default_factory=list)
    metadata: dict | None = None


class EntityResponse(BaseModel):
    """Schema for extracted named entities."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: uuid.UUID | None = None
    entity_name: str
    entity_type: str
    attributes_json: str = "{}"
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ImageReferenceResponse(BaseModel):
    """Schema for image attachment references."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    upload_id: uuid.UUID
    analysis_id: uuid.UUID | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    """Schema representing a stored message in API responses."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    metadata_json: str = "{}"
    token_count: int
    entities: list[EntityResponse] = []
    image_references: list[ImageReferenceResponse] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MemorySummaryResponse(BaseModel):
    """Schema for long-term memory summary records."""
    id: uuid.UUID
    conversation_id: uuid.UUID
    summary_text: str
    start_message_id: uuid.UUID | None = None
    end_message_id: uuid.UUID | None = None
    message_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationResponse(BaseModel):
    """Schema representing conversation metadata in API responses."""
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    summary: str | None = None
    system_prompt: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SlidingContextWindowResponse(BaseModel):
    """Schema representing active sliding context window payload."""
    conversation_id: uuid.UUID
    title: str
    system_prompt: str | None = None
    active_summary: str | None = None
    recent_messages: list[MessageResponse] = []
    total_messages: int


class UserPreferenceCreate(BaseModel):
    """Schema for setting a user preference key-value pair."""
    key: str = Field(..., min_length=1, max_length=255)
    value: str = Field(...)


class UserPreferenceResponse(BaseModel):
    """Schema representing user preference memory in API responses."""
    id: uuid.UUID
    user_id: uuid.UUID
    key: str
    value: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Phase 6 Knowledge Retrieval & Evidence Collection Schemas
# ------------------------------------------------------------------------------

class IndexRequest(BaseModel):
    """Schema requesting document payload indexing into vector store and database."""
    source_type: str = Field(..., description="Source: 'message', 'summary', 'ocr', 'caption', 'scene', 'object', 'entity'")
    source_id: uuid.UUID
    title: str = Field(..., max_length=255)
    content: str = Field(..., min_length=1)
    metadata: dict = Field(default_factory=dict)


class SearchRequest(BaseModel):
    """Schema requesting hybrid semantic evidence search and reranking."""
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    source_type: str | None = None
    source_id: uuid.UUID | None = None


class EvidenceItem(BaseModel):
    """Schema representing a single ranked evidence object."""
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    source_type: str
    source_id: uuid.UUID
    title: str
    content: str
    score: float
    rerank_score: float
    metadata: dict = Field(default_factory=dict)


class SearchResponse(BaseModel):
    """Schema returning evidence search results."""
    query: str
    total_found: int
    evidence: list[EvidenceItem] = []


class KnowledgeDocumentResponse(BaseModel):
    """Schema representing indexed KnowledgeDocument metadata."""
    id: uuid.UUID
    user_id: uuid.UUID
    source_type: str
    source_id: uuid.UUID
    title: str
    content: str
    metadata_json: str = "{}"
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------------------
# Phase 7 Multi-Step Reasoning Engine Schemas
# ------------------------------------------------------------------------------

class ReasoningRunRequest(BaseModel):
    """Schema requesting multi-step reasoning execution."""
    query: str = Field(..., min_length=1, description="User query text to evaluate.")
    conversation_id: uuid.UUID | None = None
    image_upload_ids: list[uuid.UUID] = Field(default_factory=list)


class ReasoningStepSchema(BaseModel):
    """Schema representing a single reasoning step in the trace."""
    step_number: int
    task_type: str
    thought_process: str
    confidence: float


class ReasoningResultResponse(BaseModel):
    """Structured JSON reasoning result output."""
    reasoning_steps: list[ReasoningStepSchema] = []
    linked_evidence: list[dict] = []
    resolved_entities: list[dict] = []
    contradictions: list[dict] = []
    missing_information: list[str] = []
    confidence: float
    trace_id: str
    status: str = "completed"


# ------------------------------------------------------------------------------
# Phase 8 Ambiguity Detection & Clarification Engine Schemas
# ------------------------------------------------------------------------------

class AmbiguityAnalyzeRequest(BaseModel):
    """Schema requesting ambiguity analysis and clarification generation."""
    query: str = Field(..., min_length=1, description="User query text to evaluate for ambiguity.")
    reasoning_session_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    image_upload_ids: list[uuid.UUID] = Field(default_factory=list)


class IssueSchema(BaseModel):
    """Schema representing an ambiguity issue."""
    type: str
    severity: str


class ClarificationQuestionSchema(BaseModel):
    """Schema representing a prioritized clarification question."""
    priority: int
    issue_type: str
    question: str


class AmbiguityResultResponse(BaseModel):
    """Structured JSON ambiguity analysis result."""
    status: str = Field(..., description="'clear', 'needs_clarification', 'insufficient_evidence', 'conflicting_evidence', 'low_confidence'")
    confidence: float
    issues: list[IssueSchema] = []
    clarification_questions: list[ClarificationQuestionSchema] = []
    session_id: str


# ------------------------------------------------------------------------------
# Phase 9 Response Validation Layer Schemas
# ------------------------------------------------------------------------------

class ValidationRequest(BaseModel):
    """Schema requesting response validation pipeline execution."""
    query: str = Field(..., min_length=1, description="User query text to validate against evidence.")
    reasoning_session_id: uuid.UUID | None = None
    ambiguity_session_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    image_upload_ids: list[uuid.UUID] = Field(default_factory=list)


class ValidatedClaimSchema(BaseModel):
    """Schema representing a verified claim."""
    claim_text: str
    is_supported: bool
    confidence: float


class CitationItemSchema(BaseModel):
    """Schema representing an evidence citation record."""
    source_type: str
    source_id: str
    citation_text: str


class ValidationWarningSchema(BaseModel):
    """Schema representing a validation warning flag."""
    warning_type: str
    message: str
    severity: str = "medium"


class ValidationResultResponse(BaseModel):
    """Structured JSON response validation result."""
    status: str = Field(..., description="'VALID', 'PARTIALLY_SUPPORTED', 'UNSUPPORTED', 'CONFLICTING', 'INSUFFICIENT_EVIDENCE'")
    overall_confidence: float
    validated_claims: list[ValidatedClaimSchema] = []
    unsupported_claims: list[ValidatedClaimSchema] = []
    citations: list[CitationItemSchema] = []
    warnings: list[ValidationWarningSchema] = []
    trace_id: str


# ------------------------------------------------------------------------------
# Phase 10 Intelligent Decision Engine Schemas
# ------------------------------------------------------------------------------

class DecisionExecuteRequest(BaseModel):
    """Schema requesting workflow decision execution."""
    query: str = Field(..., min_length=1, description="User query text to trigger workflow orchestrator.")
    conversation_id: uuid.UUID | None = None
    image_upload_ids: list[uuid.UUID] = Field(default_factory=list)


class ExecutionStepSchema(BaseModel):
    """Schema representing pipeline execution step performance timing."""
    step_name: str
    status: str
    duration_ms: float


class TimingMetricsSchema(BaseModel):
    """Schema representing overall execution timing performance metrics."""
    total_duration_ms: float
    db_latency_ms: float
    model_latency_ms: float


class FinalResponseSchema(BaseModel):
    """Canonical user answer and accompanying metadata."""
    answer: str
    confidence: float | None = None
    evidence: list[dict] = []


class DeveloperDiagnosticsSchema(BaseModel):
    """Pipeline logs, timings, step metrics, and validation summaries."""
    pipeline_steps: list[str] = []
    confidence_dimensions: dict = {}
    timings: dict = {}
    validation: dict | None = None


class DecisionResultResponse(BaseModel):
    """Structured JSON workflow decision result."""
    decision: str = Field(..., description="'DIRECT_RESPONSE', 'RUN_RETRIEVAL', 'RUN_REASONING', 'RUN_IMAGE_ANALYSIS', 'ASK_CLARIFICATION', 'BLOCK_RESPONSE'")
    pipeline: list[str] = []
    trace_id: str
    status: str = "completed"
    timing: TimingMetricsSchema
    steps: list[ExecutionStepSchema] = []
    logs: list[dict] = []
    final_answer: str | None = None
    confidence: float | None = None
    evidence_summary: str | None = None
    follow_up_question: str | None = None
    validation: dict | None = None
    object_confidence: float | None = None
    species_confidence: float | None = None
    visual_quality_confidence: float | None = None
    evidence_confidence: float | None = None
    overall_answer_confidence: float | None = None
    final_response: FinalResponseSchema | None = None
    developer_diagnostics: DeveloperDiagnosticsSchema | None = None
