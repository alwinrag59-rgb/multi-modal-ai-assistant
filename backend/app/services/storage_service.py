import os
import uuid
from datetime import datetime, timezone
import aiofiles
from app.core.config import settings
from app.core.exceptions import APIException

class StorageService:
    """Service class managing async disk I/O operations and path traversal security."""

    def __init__(self, base_dir: str = settings.UPLOAD_DIR):
        # Resolve absolute storage root
        self.base_dir = os.path.abspath(base_dir)

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitizes filename strings to eliminate unsafe path components."""
        # Extract base name to block path injection
        base = os.path.basename(filename)
        # Strip common dangerous symbols
        clean = "".join(c for c in base if c.isalnum() or c in (".", "_", "-"))
        # De-duplicate periods
        while ".." in clean:
            clean = clean.replace("..", ".")
        return clean or "unnamed_file"

    def _get_secure_path(self, user_id: uuid.UUID, original_filename: str) -> tuple[str, str]:
        """Generates a secure, chronological absolute path and folder structure."""
        user_id_str = str(user_id)
        now = datetime.now(timezone.utc)
        year = f"{now.year:04d}"
        month = f"{now.month:02d}"
        
        # Format: base_dir/user_id/yyyy/mm/
        target_dir = os.path.abspath(os.path.join(self.base_dir, user_id_str, year, month))
        
        # Enforce directory containment check (Path Traversal Protection)
        if not target_dir.startswith(self.base_dir):
            raise APIException(status_code=400, message="Unsafe file path directory.")

        # Sanitize extension and construct unique stored filename
        sanitized_orig = self._sanitize_filename(original_filename)
        _, ext = os.path.splitext(sanitized_orig.lower())
        unique_name = f"{uuid.uuid4()}{ext}"
        
        full_path = os.path.join(target_dir, unique_name)
        
        # Enforce file path containment check
        if not full_path.startswith(self.base_dir):
            raise APIException(status_code=400, message="Unsafe file storage target.")
            
        return target_dir, full_path

    async def save_file_stream(self, user_id: uuid.UUID, filename: str, file_generator) -> str:
        """Streams and saves files asynchronously in chunks to prevent memory spikes."""
        target_dir, full_path = self._get_secure_path(user_id, filename)
        
        # Ensure directories exist
        os.makedirs(target_dir, exist_ok=True)
        
        # Stream chunks asynchronously to disk
        async with aiofiles.open(full_path, "wb") as f:
            async for chunk in file_generator:
                await f.write(chunk)
                
        return full_path

    def delete_file(self, absolute_path: str) -> bool:
        """Safely removes a file physically from disk, verifying path containment."""
        abs_target = os.path.abspath(absolute_path)
        
        # Validate that the file resides strictly within the uploads base directory
        if not abs_target.startswith(self.base_dir):
            raise APIException(status_code=403, message="Access denied: target path is outside allowed directory.")
            
        if os.path.exists(abs_target):
            try:
                os.remove(abs_target)
                return True
            except OSError:
                return False
        return False
