import uuid
from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.models.models import User
from app.schemas.schemas import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    SlidingContextWindowResponse
)
from app.api.deps import get_current_active_user
from app.services.memory.memory_manager import MemoryManager

router = APIRouter(prefix="/conversations", tags=["conversations"])

@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Creates a new conversation thread owned by current user."""
    manager = MemoryManager()
    return manager.create_conversation(db, current_user.id, payload.title, payload.system_prompt)


@router.get("", response_model=List[ConversationResponse], status_code=status.HTTP_200_OK)
def list_conversations(
    search: str | None = Query(None, description="Title search filter"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Lists active conversations for the authenticated user with title search and pagination."""
    manager = MemoryManager()
    return manager.list_conversations(db, current_user.id, search, skip, limit)


@router.get("/{conversation_id}", response_model=SlidingContextWindowResponse, status_code=status.HTTP_200_OK)
def get_conversation_details(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves conversation thread details including active summary and recent sliding context window."""
    manager = MemoryManager()
    return manager.get_sliding_context_window(db, current_user.id, conversation_id)


@router.patch("/{conversation_id}", response_model=ConversationResponse, status_code=status.HTTP_200_OK)
def rename_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Renames an existing conversation title."""
    manager = MemoryManager()
    return manager.update_conversation(db, current_user.id, conversation_id, payload.title)


@router.delete("/{conversation_id}", status_code=status.HTTP_200_OK)
def delete_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Soft-deletes a conversation thread and its associated message history."""
    manager = MemoryManager()
    manager.delete_conversation(db, current_user.id, conversation_id)
    return {"status": "success", "message": "Conversation deleted successfully."}


# Message endpoints
messages_router = APIRouter(prefix="/messages", tags=["messages"])

@messages_router.post("", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def post_message(
    payload: MessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Posts a message to a conversation thread (role: user, assistant, system, or tool)."""
    manager = MemoryManager()
    return manager.add_message(
        db,
        current_user.id,
        payload.conversation_id,
        payload.role,
        payload.content,
        metadata=payload.metadata,
        image_upload_ids=payload.image_upload_ids
    )


@messages_router.get("/{conversation_id}", response_model=List[MessageResponse], status_code=status.HTTP_200_OK)
def list_messages(
    conversation_id: uuid.UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves paginated messages for a conversation thread."""
    manager = MemoryManager()
    return manager.get_messages(db, current_user.id, conversation_id, skip, limit)
