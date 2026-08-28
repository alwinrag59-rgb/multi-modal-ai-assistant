import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import (
    IndexRequest,
    SearchRequest,
    SearchResponse,
    KnowledgeDocumentResponse
)
from app.api.deps import get_current_active_user
from app.services.retrieval.indexing_pipeline import IndexingPipeline
from app.services.retrieval.retrieval_service import RetrievalService
from app.repositories.retrieval_repository import RetrievalRepository
from app.core.exceptions import APIException

router = APIRouter(prefix="/retrieval", tags=["retrieval"])

@router.post("/index", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_201_CREATED)
def index_content(
    payload: IndexRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Indexes text/visual document content into BGE vector store and database."""
    pipeline = IndexingPipeline()
    return pipeline.index_content(
        db,
        current_user.id,
        payload.source_type,
        payload.source_id,
        payload.title,
        payload.content,
        payload.metadata
    )


@router.post("/search", response_model=SearchResponse, status_code=status.HTTP_200_OK)
def search_evidence(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Performs hybrid semantic search and CrossEncoder reranking, returning structured Evidence objects."""
    service = RetrievalService()
    evidence_list = service.search_evidence(
        db,
        current_user.id,
        payload.query,
        top_k=payload.top_k,
        source_type=payload.source_type,
        source_id=payload.source_id
    )
    return {
        "query": payload.query,
        "total_found": len(evidence_list),
        "evidence": evidence_list
    }


@router.get("/document/{id}", response_model=KnowledgeDocumentResponse, status_code=status.HTTP_200_OK)
def get_document(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves metadata and content for an indexed KnowledgeDocument."""
    repo = RetrievalRepository()
    doc = repo.get_document_by_id(db, id)
    if not doc:
        raise APIException(status_code=404, message="Knowledge document not found.")
    if doc.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this document.")
    return doc
