import hashlib
import os
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import APIException
from app.models.models import UploadedFile
from app.repositories.upload_repository import UploadRepository
from app.services.storage_service import StorageService
from app.services.upload_validator import UploadValidator

class UploadService:
    """Service orchestrating file uploads, streaming hashes, integrity checks, and deduplication."""

    def __init__(self):
        self.storage = StorageService()
        self.validator = UploadValidator()
        self.repo = UploadRepository()

    async def process_image_upload(self, db: Session, user_id: uuid.UUID, upload_file: UploadFile) -> UploadedFile:
        """Processes, validates, streams, and registers an image upload."""
        # 1. Validate original file size limit and file extension (superficial check)
        filename = upload_file.filename or "unknown_image"
        # We read from the file size if headers available, otherwise we track it during streaming
        content_length = upload_file.size if upload_file.size is not None else 0
        ext_clean, ext = self.validator.validate_metadata(filename, content_length)

        # Generate secure path destination
        target_dir, full_path = self.storage._get_secure_path(user_id, filename)
        os.makedirs(target_dir, exist_ok=True)

        sha256_hash = hashlib.sha256()
        total_size = 0
        mime_type = ""
        first_chunk = True

        try:
            # Stream chunks from the uploaded file and write to disk
            # 64KB chunk size for efficient streaming
            async with aiofiles_open_helper(full_path) as f:
                while True:
                    chunk = await upload_file.read(65536)
                    if not chunk:
                        break
                    
                    total_size += len(chunk)
                    # Enforce size limits in real-time
                    if total_size > settings.MAX_UPLOAD_SIZE:
                        raise APIException(
                            status_code=400,
                            message=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE // (1024 * 1024)}MB."
                        )
                        
                    # Handle MIME validation on the first chunk
                    if first_chunk:
                        # Extract header segment for magic bytes verification
                        header_bytes = chunk[:1024]
                        mime_type = self.validator.validate_magic_bytes(header_bytes)
                        first_chunk = False
                        
                    # Update sha256 checksum and write chunk to disk
                    sha256_hash.update(chunk)
                    await f.write(chunk)
                    
        except Exception as e:
            # Clean up partial files from disk on streaming errors
            if os.path.exists(full_path):
                try:
                    os.remove(full_path)
                except OSError:
                    pass
            if isinstance(e, APIException):
                raise e
            raise APIException(status_code=500, message=f"Streaming upload failed: {str(e)}")

        # Validate that the file is not empty
        if total_size <= 0:
            if os.path.exists(full_path):
                os.remove(full_path)
            raise APIException(status_code=400, message="File is empty.")

        # 2. Check full image corruption/integrity using Pillow
        try:
            with open(full_path, "rb") as f_read:
                file_bytes = f_read.read()
            width, height = self.validator.validate_image_integrity(file_bytes)
        except Exception as e:
            # Clean up the file from disk if corrupt
            if os.path.exists(full_path):
                os.remove(full_path)
            if isinstance(e, APIException):
                raise e
            raise APIException(status_code=400, message="Malformed or corrupted image content.")

        # Calculate final checksum hash
        checksum = sha256_hash.hexdigest()

        # 3. Check for Duplicate Uploads (SHA256 checksum match)
        existing_record = self.repo.get_by_checksum(db, checksum)
        if existing_record:
            # Duplicate found! Remove the newly written duplicate file from disk to save space
            if os.path.exists(full_path):
                os.remove(full_path)
                
            # Check if this user already owns a reference to the existing file record
            user_has_file = db.query(UploadedFile).filter(
                UploadedFile.checksum_sha256 == checksum,
                UploadedFile.user_id == user_id,
                UploadedFile.deleted_at.is_(None)
            ).first()
            
            if user_has_file:
                # Return the existing metadata reference directly
                return user_has_file
                
            # If owned by another user, create a new metadata reference pointing to the same disk file
            new_ref = UploadedFile(
                user_id=user_id,
                original_filename=filename,
                stored_filename=existing_record.stored_filename,
                mime_type=existing_record.mime_type,
                file_extension=existing_record.file_extension,
                checksum_sha256=checksum,
                width=existing_record.width,
                height=existing_record.height,
                file_size=existing_record.file_size,
                storage_path=existing_record.storage_path,
                status="uploaded"
            )
            return self.repo.create(db, new_ref)

        # 4. Save unique file metadata to database
        stored_filename = os.path.basename(full_path)
        new_file = UploadedFile(
            user_id=user_id,
            original_filename=filename,
            stored_filename=stored_filename,
            mime_type=mime_type,
            file_extension=ext_clean,
            checksum_sha256=checksum,
            width=width,
            height=height,
            file_size=total_size,
            storage_path=full_path,
            status="uploaded"
        )
        
        return self.repo.create(db, new_file)

    def trigger_ai_pipeline_hook(self, db: Session | None, file_record: UploadedFile) -> None:
        """AI Pipeline Hook interface connecting Phase 3 Uploads to Phase 4 Image Understanding Engine."""
        if db is not None and file_record.mime_type.startswith("image/"):
            try:
                from app.services.vision.image_analysis_service import ImageAnalysisService
                service = ImageAnalysisService()
                service.analyze_image(db, file_record.user_id, file_record.id)
            except Exception:
                # Silently catch background hook errors to prevent upload response blocking
                pass

    def trigger_ai_pipeline_hook_background(self, file_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """AI Pipeline Hook running in a background task with its own DB session to prevent request blocking."""
        from app.database.database import SessionLocal
        from app.services.vision.image_analysis_service import ImageAnalysisService
        from loguru import logger
        
        db = SessionLocal()
        try:
            logger.info(f"Starting background image analysis for file {file_id}")
            service = ImageAnalysisService()
            service.analyze_image(db, user_id, file_id)
            logger.info(f"Background image analysis completed for file {file_id}")
        except Exception as e:
            logger.error(f"Background image analysis failed for file {file_id}: {str(e)}")
        finally:
            db.close()


def aiofiles_open_helper(path: str, mode: str = "wb"):
    """Helper wrapper around aiofiles open to support async context managers."""
    import aiofiles
    return aiofiles.open(path, mode)
