import uuid
from typing import Generator
from fastapi import Depends, Request
from sqlalchemy.orm import Session
import redis

from app.database.database import get_db
from app.core.redis import get_redis
from app.core.security import decode_access_token
from app.core.exceptions import APIException
from app.models.models import User

async def get_token_from_header_or_cookie(request: Request) -> str | None:
    """Extracts access token from Authorization Bearer header, cookies, or query parameters."""
    # 1. Attempt header extraction
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        parts = auth_header.split(" ")
        if len(parts) == 2:
            return parts[1]
            
    # 2. Fall back to Cookie extraction
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token

    # 3. Fall back to Query parameter extraction
    return request.query_params.get("token")

async def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis)
) -> User:
    """Dependency helper to validate access token and return the authenticated user."""
    token = await get_token_from_header_or_cookie(request)
    if not token:
        raise APIException(status_code=401, message="Authentication credentials missing.")
        
    payload = decode_access_token(token)
    user_id_str = payload.get("sub")
    jti = payload.get("jti")
    
    # Check if access token was blacklisted on logout
    if redis_client.get(f"blacklist:{jti}"):
        raise APIException(status_code=401, message="Token has been blacklisted.")
        
    # Convert token subject string back to UUID object for SQLAlchemy compatibility
    try:
        user_uuid = uuid.UUID(user_id_str)
    except (ValueError, TypeError):
        raise APIException(status_code=401, message="Invalid token claims payload.")
        
    user = db.query(User).filter(User.id == user_uuid, User.deleted_at.is_(None)).first()
    if not user:
        raise APIException(status_code=404, message="User not found.")
        
    return user

def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Dependency helper checking that the authenticated user account is active."""
    if not current_user.is_active:
        raise APIException(status_code=400, message="User account is deactivated.")
    return current_user

def get_current_admin(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Dependency helper enforcing that the active user possesses admin privileges."""
    if current_user.role != "admin":
        raise APIException(status_code=403, message="Admin privileges required.")
    return current_user
