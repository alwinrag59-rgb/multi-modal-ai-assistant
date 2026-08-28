import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt

from app.core.config import settings
from app.core.exceptions import APIException

# Initialize Argon2 Password Hasher with OWASP recommended configuration
ph = PasswordHasher(
    memory_cost=65536,  # 64 MiB
    time_cost=3,        # 3 iterations
    parallelism=4       # 4 threads
)

# Pre-computed valid hash to use in dummy verifications to protect against timing attacks
DUMMY_PASSWORD_HASH = ph.hash("dummy_timing_placeholder_password")

# Password policy pattern matching
# Requires: Min 8 chars, 1 uppercase, 1 lowercase, 1 digit, 1 special character
PASSWORD_REGEX = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*(),.?\":{}|<>])[A-Za-z\d!@#$%^&*(),.?\":{}|<>]{8,}$"
)

def hash_password(password: str) -> str:
    """Hashes a password using Argon2."""
    return ph.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a password against its Argon2 hash in constant-time."""
    try:
        return ph.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False

def validate_password_strength(password: str) -> None:
    """Validates that a password satisfies the complexity policy."""
    if len(password) < 8:
        raise APIException(
            status_code=400,
            message="Password must be at least 8 characters long."
        )
    if not re.search(r"[A-Z]", password):
        raise APIException(
            status_code=400,
            message="Password must contain at least one uppercase letter."
        )
    if not re.search(r"[a-z]", password):
        raise APIException(
            status_code=400,
            message="Password must contain at least one lowercase letter."
        )
    if not re.search(r"\d", password):
        raise APIException(
            status_code=400,
            message="Password must contain at least one numerical digit."
        )
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        raise APIException(
            status_code=400,
            message="Password must contain at least one special character."
        )

# ------------------------------------------------------------------------------
# JWT Token Actions
# ------------------------------------------------------------------------------
def create_access_token(user_id: uuid.UUID, role: str) -> str:
    """Generates a short-lived access JWT token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodes and validates an access JWT token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        if payload.get("type") != "access":
            raise jwt.InvalidTokenError("Token is not an access token type.")
        return payload
    except jwt.ExpiredSignatureError:
        raise APIException(status_code=401, message="Access token has expired.")
    except jwt.InvalidTokenError as e:
        raise APIException(status_code=401, message=f"Invalid access token: {str(e)}")

def create_refresh_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    """Generates a long-lived refresh JWT token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    }
    return jwt.encode(payload, settings.REFRESH_SECRET_KEY, algorithm="HS256")

def decode_refresh_token(token: str) -> Dict[str, Any]:
    """Decodes and validates a refresh JWT token."""
    try:
        payload = jwt.decode(token, settings.REFRESH_SECRET_KEY, algorithms=["HS256"])
        if payload.get("type") != "refresh":
            raise jwt.InvalidTokenError("Token is not a refresh token type.")
        return payload
    except jwt.ExpiredSignatureError:
        raise APIException(status_code=401, message="Refresh token has expired.")
    except jwt.InvalidTokenError as e:
        raise APIException(status_code=401, message=f"Invalid refresh token: {str(e)}")
