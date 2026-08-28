import io
import os
import puremagic
from PIL import Image
from app.core.config import settings
from app.core.exceptions import APIException

class UploadValidator:
    """Validator class enforcing payload size limits, image formats, and file integrity."""

    @staticmethod
    def validate_metadata(filename: str, file_size: int) -> tuple[str, str]:
        """Performs initial superficial checks on extension and size limits."""
        # 1. Enforce maximum payload limit (20 MB) only if file size is populated
        if file_size and file_size > settings.MAX_UPLOAD_SIZE:
            raise APIException(
                status_code=400,
                message=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE // (1024 * 1024)}MB."
            )

        # 3. Check file extension compliance
        _, ext = os.path.splitext(filename.lower())
        ext_clean = ext.lstrip(".")
        if ext_clean not in settings.ALLOWED_EXTENSIONS:
            raise APIException(
                status_code=400,
                message=f"File extension '.{ext_clean}' is not supported. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )

        return ext_clean, ext

    @staticmethod
    def validate_magic_bytes(header_bytes: bytes) -> str:
        """Reads file signatures (magic bytes) to verify actual content type."""
        try:
            detected_mime = puremagic.from_string(header_bytes, mime=True)
        except Exception:
            raise APIException(status_code=400, message="Unable to identify file type signatures.")

        # Ensure detected MIME is in whitelisted set
        if detected_mime not in settings.ALLOWED_MIMES:
            raise APIException(
                status_code=400,
                message="File signature mismatch or unsupported content type."
            )

        return detected_mime

    @staticmethod
    def validate_image_integrity(file_bytes: bytes) -> tuple[int, int]:
        """Attempts to parse the file via Pillow to detect corruption and extract dimensions."""
        try:
            # Pillow's BytesIO parse
            img = Image.open(io.BytesIO(file_bytes))
            img.verify()  # Verifies structural header validity
            
            # Re-open required to read dimensions after verify()
            img = Image.open(io.BytesIO(file_bytes))
            width, height = img.size
            return width, height
        except Exception:
            raise APIException(status_code=400, message="Malformed, invalid, or corrupted image file.")
