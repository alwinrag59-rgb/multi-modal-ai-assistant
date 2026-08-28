from datetime import datetime, timezone, timedelta
import uuid
from fastapi import APIRouter, Depends, status, Response, Request
from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
import redis

from app.database.database import get_db
from app.core.redis import get_redis
from app.core.config import settings
from app.core.exceptions import APIException
from app.core.security import (
    hash_password,
    verify_password,
    validate_password_strength,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    decode_access_token,
    DUMMY_PASSWORD_HASH
)
from app.models.models import User, Session as UserSession, RefreshToken
from app.schemas.schemas import UserRegister, UserLogin, UserResponse, TokenResponse, TokenRefresh
from app.api.deps import get_current_active_user

router = APIRouter(prefix="/auth", tags=["authentication"])

# ------------------------------------------------------------------------------
# Rate Limiting Foundation
# ------------------------------------------------------------------------------
def check_auth_rate_limit(request: Request, redis_client: redis.Redis = Depends(get_redis)):
    """Simple rate limiter foundation using Redis. Limits to 30 requests per minute per IP using a fixed window."""
    ip = request.client.host if request.client else "unknown"
    key = f"ratelimit:auth:{ip}"
    try:
        current = redis_client.get(key)
        if current and int(current) >= 30:
            raise APIException(status_code=429, message="Too many authentication requests. Try again in a minute.")
        
        # Get active TTL first
        ttl = redis_client.ttl(key)
        
        # Increment request counter. Only expire if the key is new to avoid sliding the expiration window
        pipe = redis_client.pipeline()
        pipe.incr(key)
        if ttl < 0:
            pipe.expire(key, 60)
        pipe.execute()
    except redis.RedisError:
        # Fail-open behavior: do not block registration/login if Redis is down
        pass

# ------------------------------------------------------------------------------
# Auth Routes
# ------------------------------------------------------------------------------
@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(check_auth_rate_limit)])
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """Registers a new user, hashes password, and creates account."""
    # 1. Enforce password complexity policy
    validate_password_strength(user_in.password)
    
    # 2. Check for email uniqueness (case-insensitive query)
    email_check = db.execute(
        select(User).where(User.email == user_in.email.lower(), User.deleted_at.is_(None))
    ).scalars().first()
    if email_check:
        raise APIException(status_code=400, message="Email address already registered.")
        
    # 3. Check for username uniqueness (case-insensitive check)
    username_check = db.execute(
        select(User).where(func.lower(User.username) == user_in.username.lower(), User.deleted_at.is_(None))
    ).scalars().first()
    if username_check:
        raise APIException(status_code=400, message="Username already taken.")
        
    # 4. Hash and create user profile
    hashed = hash_password(user_in.password)
    new_user = User(
        email=user_in.email.lower(),
        username=user_in.username,
        hashed_password=hashed,
        is_active=True,
        is_verified=False,
        role="user"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(check_auth_rate_limit)])
def login(response: Response, request: Request, credentials: UserLogin, db: Session = Depends(get_db)):
    """Authenticates credentials, logs session details, and returns access/refresh tokens."""
    # 1. Look up user by username or email (case-insensitive)
    user = db.execute(
        select(User).where(
            (func.lower(User.username) == credentials.username_or_email.lower()) | 
            (User.email == credentials.username_or_email.lower())
        ).where(User.deleted_at.is_(None))
    ).scalars().first()
    
    # 2. Prevent user enumeration: generic credentials error & timing attack defense
    if not user:
        verify_password(credentials.password, DUMMY_PASSWORD_HASH)
        raise APIException(status_code=401, message="Incorrect username/email or password.")
        
    if not verify_password(credentials.password, user.hashed_password):
        raise APIException(status_code=401, message="Incorrect username/email or password.")
        
    if not user.is_active:
        raise APIException(status_code=400, message="User account is deactivated.")

    # 3. Update last login timestamp
    user.last_login = datetime.now(timezone.utc)
    
    # 4. Create session and refresh token
    session_expiry = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    new_session = UserSession(
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:500],
        expires_at=session_expiry
    )
    db.add(new_session)
    db.flush()  # Extract session.id before commit
    
    # Create refresh token
    refresh_expiry = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    token_uuid = uuid.uuid4()
    # Sign user and session details in JWT refresh token
    refresh_jwt = create_refresh_token(user.id, new_session.id)
    
    new_refresh = RefreshToken(
        token=refresh_jwt,
        user_id=user.id,
        session_id=new_session.id,
        expires_at=refresh_expiry
    )
    db.add(new_refresh)
    db.commit()
    
    # 5. Issue short-lived access JWT
    access_jwt = create_access_token(user.id, user.role)
    
    # Configure cookie architecture readiness (HttpOnly, Secure, SameSite)
    response.set_cookie(
        key="access_token",
        value=access_jwt,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_jwt,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    )
    
    return {
        "access_token": access_jwt,
        "refresh_token": refresh_jwt,
        "token_type": "bearer"
    }


@router.post("/refresh", response_model=TokenResponse)
def refresh(response: Response, request: Request, refresh_in: TokenRefresh | None = None, db: Session = Depends(get_db)):
    """Validates refresh token, executes token rotation, revokes old refresh tokens, and returns new credentials."""
    # Extract from request body, fall back to cookie
    refresh_jwt = None
    if refresh_in and refresh_in.refresh_token:
        refresh_jwt = refresh_in.refresh_token
    else:
        refresh_jwt = request.cookies.get("refresh_token")
        
    if not refresh_jwt:
        raise APIException(status_code=401, message="Refresh token missing.")
        
    payload = decode_refresh_token(refresh_jwt)
    user_id_str = payload.get("sub")
    session_id_str = payload.get("sid")
    
    try:
        user_uuid = uuid.UUID(user_id_str)
        session_uuid = uuid.UUID(session_id_str)
    except (ValueError, TypeError):
        raise APIException(status_code=401, message="Invalid token claims.")
        
    # Query refresh token record (including revoked ones to check for replay attacks)
    token_record = db.execute(
        select(RefreshToken).where(RefreshToken.token == refresh_jwt)
    ).scalars().first()
    
    if not token_record:
        raise APIException(status_code=401, message="Invalid or expired refresh session.")
        
    # Query user associated with the token
    user = db.query(User).filter(User.id == user_uuid, User.deleted_at.is_(None)).first()
    if not user or not user.is_active:
        raise APIException(status_code=401, message="Authenticated user profile is offline.")
        
    # Refresh Token Reuse / Replay Attack Breach Containment
    if token_record.revoked:
        now = datetime.now(timezone.utc)
        revoked_time = token_record.updated_at.replace(tzinfo=timezone.utc)
        
        # 1. Grace period (10 seconds) to handle frontend parallel request race conditions
        if (now - revoked_time).total_seconds() < 10:
            active_token = db.execute(
                select(RefreshToken)
                .where(RefreshToken.session_id == session_uuid, RefreshToken.revoked.is_(False))
                .order_by(RefreshToken.created_at.desc())
            ).scalars().first()
            
            if active_token:
                new_access_jwt = create_access_token(user.id, user.role)
                response.set_cookie(
                    key="access_token",
                    value=new_access_jwt,
                    httponly=True,
                    secure=True,
                    samesite="lax",
                    max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
                )
                response.set_cookie(
                    key="refresh_token",
                    value=active_token.token,
                    httponly=True,
                    secure=True,
                    samesite="lax",
                    max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
                )
                return {
                    "access_token": new_access_jwt,
                    "refresh_token": active_token.token,
                    "token_type": "bearer"
                }
        
        # 2. Outside grace period: Revoke all user tokens and sessions (breach containment)
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_uuid)
            .values(revoked=True)
        )
        db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_uuid)
            .values(expires_at=now)
        )
        db.commit()
        raise APIException(status_code=401, message="Security breach detected: Refresh token reused.")
        
    # Perform rotation: revoke old refresh token
    token_record.revoked = True
    
    # Update session activity
    session_record = db.query(UserSession).filter(UserSession.id == session_uuid).first()
    if session_record:
        session_record.last_activity = datetime.now(timezone.utc)
        session_record.expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
    # Generate new refresh token
    new_refresh_expiry = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    new_refresh_jwt = create_refresh_token(user.id, session_uuid)
    
    new_refresh_record = RefreshToken(
        token=new_refresh_jwt,
        user_id=user.id,
        session_id=session_uuid,
        expires_at=new_refresh_expiry
    )
    db.add(new_refresh_record)
    db.commit()
    
    # Generate new access token
    new_access_jwt = create_access_token(user.id, user.role)
    
    # Set updated cookies
    response.set_cookie(
        key="access_token",
        value=new_access_jwt,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_jwt,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    )
    
    return {
        "access_token": new_access_jwt,
        "refresh_token": new_refresh_jwt,
        "token_type": "bearer"
    }


@router.post("/logout")
def logout(response: Response, request: Request, refresh_in: TokenRefresh | None = None, db: Session = Depends(get_db), redis_client: redis.Redis = Depends(get_redis)):
    """Revokes refresh token, blacklists access token in Redis, and clears cookies."""
    # 1. Blacklist Access Token (if valid)
    auth_header = request.headers.get("Authorization")
    access_jwt = None
    if auth_header and auth_header.lower().startswith("bearer "):
        access_jwt = auth_header.split(" ")[1]
    else:
        access_jwt = request.cookies.get("access_token")
        
    if access_jwt:
        try:
            payload = decode_access_token(access_jwt)
            jti = payload.get("jti")
            exp = payload.get("exp")
            # Calculate remaining lifespan in seconds
            now = datetime.now(timezone.utc).timestamp()
            remaining = int(exp - now)
            if remaining > 0:
                redis_client.setex(f"blacklist:{jti}", remaining, "true")
        except Exception:
            # Bypass access token decode failure (e.g. if already expired)
            pass

    # 2. Revoke Refresh Token
    refresh_jwt = None
    if refresh_in and refresh_in.refresh_token:
        refresh_jwt = refresh_in.refresh_token
    else:
        refresh_jwt = request.cookies.get("refresh_token")
        
    if refresh_jwt:
        try:
            payload = decode_refresh_token(refresh_jwt)
            session_id_str = payload.get("sid")
            session_uuid = uuid.UUID(session_id_str)
            
            # Update database records
            token_record = db.execute(
                select(RefreshToken).where(RefreshToken.token == refresh_jwt)
            ).scalars().first()
            if token_record:
                token_record.revoked = True
                
            session_record = db.query(UserSession).filter(UserSession.id == session_uuid).first()
            if session_record:
                # Soft delete or force expire session
                session_record.expires_at = datetime.now(timezone.utc)
                
            db.commit()
        except Exception:
            pass
            
    # 3. Clear HttpOnly cookies
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    
    return {"status": "success", "message": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_active_user)):
    """Returns active authenticated user profile details."""
    return current_user
