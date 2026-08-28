import os
import uuid
from typing import List
from fastapi import APIRouter, Depends, status, UploadFile, File, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import redis

from app.database.database import get_db
from app.core.redis import get_redis
from app.core.config import settings
from app.core.exceptions import APIException
from app.models.models import User, UploadedFile
from app.schemas.schemas import UploadedFileResponse
from app.api.deps import get_current_active_user
from app.repositories.upload_repository import UploadRepository
from app.services.upload_service import UploadService
from app.services.storage_service import StorageService

router = APIRouter(prefix="/uploads", tags=["uploads"])

def map_file_record_to_response(record: UploadedFile) -> dict:
    """Helper mapping database models to Pydantic responses with secure references."""
    return {
        "id": record.id,
        "original_filename": record.original_filename,
        "mime_type": record.mime_type,
        "file_extension": record.file_extension,
        "checksum_sha256": record.checksum_sha256,
        "width": record.width,
        "height": record.height,
        "file_size": record.file_size,
        "status": record.status,
        "secure_reference": f"{settings.API_V1_STR}/uploads/{record.id}/file",
        "created_at": record.created_at,
        "updated_at": record.updated_at
    }

# ------------------------------------------------------------------------------
# Upload Rate Limiting
# ------------------------------------------------------------------------------
def check_upload_rate_limit(
    current_user: User = Depends(get_current_active_user),
    redis_client: redis.Redis = Depends(get_redis)
):
    """Enforces a limit of 20 uploads per minute per user using a fixed-window limiter in Redis."""
    key = f"ratelimit:upload:{current_user.id}"
    try:
        current = redis_client.get(key)
        if current and int(current) >= 20:
            raise APIException(
                status_code=429,
                message="Upload rate limit exceeded. Max 20 file uploads per minute allowed."
            )
            
        # Get active TTL first
        ttl = redis_client.ttl(key)
        
        # Increment counter. Set expiration only if the key is new
        pipe = redis_client.pipeline()
        pipe.incr(key)
        if ttl < 0:
            pipe.expire(key, 60)
        pipe.execute()
    except redis.RedisError:
        # Fail-open behavior: do not block uploads if Redis cache is degraded
        pass

# ------------------------------------------------------------------------------
# API Endpoints
# ------------------------------------------------------------------------------
@router.post("/image", response_model=UploadedFileResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(check_upload_rate_limit)])
async def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Securely uploads and validates an image file, returning metadata with secure references."""
    upload_service = UploadService()
    record = await upload_service.process_image_upload(db, current_user.id, file)
    
    # Trigger Phase 4 AI Pipeline hook interface asynchronously in background to prevent blocking
    background_tasks.add_task(
        upload_service.trigger_ai_pipeline_hook_background,
        record.id,
        current_user.id
    )
    
    return map_file_record_to_response(record)


@router.get("", response_model=List[UploadedFileResponse])
def list_my_uploads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves all active files uploaded by the authenticated user."""
    records = UploadRepository.get_by_user(db, current_user.id)
    return [map_file_record_to_response(r) for r in records]


@router.get("/{file_id}", response_model=UploadedFileResponse)
def get_upload_metadata(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Fetches metadata details for a specific upload. Enforces ownership check."""
    record = UploadRepository.get_by_id(db, file_id)
    if not record:
        raise APIException(status_code=404, message="File not found.")
        
    if record.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this file.")
        
    return map_file_record_to_response(record)


@router.get("/{file_id}/file")
def get_file_bytes(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Serves the raw file bytes for rendering image previews. Enforces ownership check."""
    record = UploadRepository.get_by_id(db, file_id)
    if not record:
        raise APIException(status_code=404, message="File not found.")
        
    if record.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this file.")
        
    # Verify file physically exists on disk before serving
    if not os.path.exists(record.storage_path):
        raise APIException(status_code=404, message="Physical file missing on server storage.")
        
    return FileResponse(record.storage_path, media_type=record.mime_type)


@router.delete("/{file_id}", status_code=status.HTTP_200_OK)
def delete_upload(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Soft-deletes file metadata and cleans up the physical storage allocation."""
    record = UploadRepository.get_by_id(db, file_id)
    if not record:
        raise APIException(status_code=404, message="File not found.")
        
    if record.user_id != current_user.id:
        raise APIException(status_code=403, message="Access denied: You do not own this file.")
        
    # Check if other active UploadedFile rows still point to the same physical file (checksum sharing)
    # If no other users are sharing this file, we can physically delete it from disk
    other_users_using_file = db.query(UploadedFile).filter(
        UploadedFile.checksum_sha256 == record.checksum_sha256,
        UploadedFile.id != record.id,
        UploadedFile.deleted_at.is_(None)
    ).first()
    
    # 1. Soft-delete database metadata record
    success = UploadRepository.soft_delete(db, file_id)
    
    # 2. Physically remove from disk if no other user references exist
    if success and not other_users_using_file:
        storage_service = StorageService()
        storage_service.delete_file(record.storage_path)
        
    return {"status": "success", "message": "File deleted successfully."}
