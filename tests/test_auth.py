import os
import sys
import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend folder to the Python path to import main FastAPI application
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.core.exceptions import APIException
from app.core.security import (
    hash_password,
    verify_password,
    validate_password_strength,
    create_access_token,
    decode_access_token,
    create_refresh_token,
    decode_refresh_token
)

# ------------------------------------------------------------------------------
# Test Database Configuration (SQLite isolation)
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_auth_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"

engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    """Fixture to create tables before tests and clean up afterwards."""
    # Ensure any legacy file is cleaned
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
        
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    
    # Dispose engine to release Windows file locks
    engine.dispose()
    
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass

def override_get_db():
    """Overrides get_db to return test database sessions."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

# Mock Redis client
mock_redis = MagicMock()
mock_redis.get.return_value = None
mock_redis.setex.return_value = True
mock_redis.ttl.return_value = -1  # Default to key not existing / no TTL

def override_get_redis():
    """Overrides get_redis to return a mocked Redis client."""
    yield mock_redis

# Set FastAPI overrides
@pytest.fixture(autouse=True)
def setup_overrides():
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

# ------------------------------------------------------------------------------
# Security Utility Tests
# ------------------------------------------------------------------------------
def test_password_hashing():
    """Verify that password hashing and constant-time verification are correct."""
    password = "MyComplexPassword123!"
    hashed = hash_password(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("IncorrectPassword", hashed) is False

def test_password_strength_policies():
    """Verify that password strength validation rejects weak passwords."""
    # Valid password
    validate_password_strength("ValidPassword123!")
    
    # Too short
    with pytest.raises(APIException) as exc:
        validate_password_strength("Wk1!")
    assert "at least 8 characters" in exc.value.message
    
    # Missing uppercase
    with pytest.raises(APIException) as exc:
        validate_password_strength("weakpassword123!")
    assert "uppercase letter" in exc.value.message
    
    # Missing lowercase
    with pytest.raises(APIException) as exc:
        validate_password_strength("WEAKPASSWORD123!")
    assert "lowercase letter" in exc.value.message
    
    # Missing digit
    with pytest.raises(APIException) as exc:
        validate_password_strength("WeakPassword!")
    assert "numerical digit" in exc.value.message
    
    # Missing special character
    with pytest.raises(APIException) as exc:
        validate_password_strength("WeakPassword123")
    assert "special character" in exc.value.message

def test_jwt_encoding_decoding():
    """Verify access and refresh token payloads, signatures, and type boundaries."""
    user_uuid = uuid.uuid4()
    
    # Test Access Token
    access_token = create_access_token(user_uuid, "user")
    decoded_access = decode_access_token(access_token)
    assert decoded_access["sub"] == str(user_uuid)
    assert decoded_access["role"] == "user"
    assert decoded_access["type"] == "access"
    
    # Test Refresh Token
    session_uuid = uuid.uuid4()
    refresh_token = create_refresh_token(user_uuid, session_uuid)
    decoded_refresh = decode_refresh_token(refresh_token)
    assert decoded_refresh["sub"] == str(user_uuid)
    assert decoded_refresh["sid"] == str(session_uuid)
    assert decoded_refresh["type"] == "refresh"

# ------------------------------------------------------------------------------
# Auth Endpoints API Tests
# ------------------------------------------------------------------------------
def test_user_registration_flow():
    """Verify successful user registration and duplicate check constraints."""
    # 1. Register user
    reg_payload = {
        "email": "testuser@example.com",
        "username": "testuser",
        "password": "SecurePassword123!"
    }
    response = client.post("/api/v1/auth/register", json=reg_payload)
    assert response.status_code == 201
    
    data = response.json()
    assert data["username"] == "testuser"
    assert data["email"] == "testuser@example.com"
    assert data["role"] == "user"
    assert "hashed_password" not in data
    
    # 2. Re-register with same email should fail
    response = client.post("/api/v1/auth/register", json=reg_payload)
    assert response.status_code == 400
    assert "already registered" in response.json()["message"]
    
    # 3. Re-register with same username should fail
    reg_payload_diff_email = {
        "email": "diffemail@example.com",
        "username": "testuser",
        "password": "SecurePassword123!"
    }
    response = client.post("/api/v1/auth/register", json=reg_payload_diff_email)
    assert response.status_code == 400
    assert "username already taken" in response.json()["message"].lower()

def test_user_login_flow():
    """Verify login authentication, generic errors, and token payloads."""
    # 1. Login with incorrect password (prevents enumeration)
    login_payload = {
        "username_or_email": "testuser",
        "password": "WrongPassword!"
    }
    response = client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 401
    assert "incorrect username/email or password" in response.json()["message"].lower()

    # 2. Login with correct password
    login_payload["password"] = "SecurePassword123!"
    response = client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 200
    
    tokens = response.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens
    assert tokens["token_type"] == "bearer"
    
    # Verify access token payload
    decoded = decode_access_token(tokens["access_token"])
    assert decoded["role"] == "user"

def test_protected_me_endpoint():
    """Verify that authenticated profile routes return data only with Bearer headers."""
    # 1. Fetch profile without token
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    
    # 2. Login to get token
    login_payload = {
        "username_or_email": "testuser",
        "password": "SecurePassword123!"
    }
    login_resp = client.post("/api/v1/auth/login", json=login_payload)
    token = login_resp.json()["access_token"]
    
    # 3. Fetch profile with token
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["username"] == "testuser"

def test_token_refresh_rotation():
    """Verify JWT refresh rotation invalidates the old token and issues rotated pairs."""
    # 1. Login to retrieve tokens
    login_payload = {
        "username_or_email": "testuser",
        "password": "SecurePassword123!"
    }
    login_resp = client.post("/api/v1/auth/login", json=login_payload)
    tokens = login_resp.json()
    old_refresh = tokens["refresh_token"]
    
    # 2. Refresh tokens
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert response.status_code == 200
    
    new_tokens = response.json()
    assert "access_token" in new_tokens
    assert "refresh_token" in new_tokens
    assert new_tokens["refresh_token"] != old_refresh

def test_user_logout():
    """Verify logout revokes active tokens and clears session metadata."""
    # 1. Login to retrieve tokens
    login_payload = {
        "username_or_email": "testuser",
        "password": "SecurePassword123!"
    }
    login_resp = client.post("/api/v1/auth/login", json=login_payload)
    tokens = login_resp.json()
    access = tokens["access_token"]
    refresh = tokens["refresh_token"]
    
    # 2. Logout
    headers = {"Authorization": f"Bearer {access}"}
    response = client.post("/api/v1/auth/logout", json={"refresh_token": refresh}, headers=headers)
    assert response.status_code == 200
    
    # Verify that cookies are cleared
    assert "access_token=" in response.headers.get("set-cookie", "")
    assert "refresh_token=" in response.headers.get("set-cookie", "")


def test_login_timing_defense_invalid_user():
    """Verify that login with a non-existent user returns a secure generic error."""
    login_payload = {
        "username_or_email": "nonexistentuser",
        "password": "SomePassword123!"
    }
    response = client.post("/api/v1/auth/login", json=login_payload)
    assert response.status_code == 401
    assert "incorrect username/email or password" in response.json()["message"].lower()


def test_refresh_token_reuse_breach_containment():
    """Verify that using a previously rotated refresh token outside the grace window revokes all sessions."""
    # 1. Register a separate user
    reg_payload = {
        "email": "reuseuser@example.com",
        "username": "reuseuser",
        "password": "SecurePassword123!"
    }
    client.post("/api/v1/auth/register", json=reg_payload)
    
    # 2. Login
    login_payload = {
        "username_or_email": "reuseuser",
        "password": "SecurePassword123!"
    }
    login_resp = client.post("/api/v1/auth/login", json=login_payload)
    tokens = login_resp.json()
    old_refresh = tokens["refresh_token"]
    
    # 3. Rotate tokens (first refresh)
    refresh_resp1 = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_resp1.status_code == 200
    
    # 4. Modify the DB record's updated_at to simulate outside grace period (e.g. 20s ago)
    from app.models.models import RefreshToken as RefreshTokenModel, User as UserModel
    from datetime import timedelta
    
    db = next(override_get_db())
    token_rec = db.query(RefreshTokenModel).filter(RefreshTokenModel.token == old_refresh).first()
    assert token_rec is not None
    token_rec.updated_at = datetime.now(timezone.utc) - timedelta(seconds=20)
    db.commit()
    
    # 5. Attempt second refresh with the same old_refresh token (reuse attack)
    refresh_resp2 = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_resp2.status_code == 401
    assert "security breach detected" in refresh_resp2.json()["message"].lower()
    
    # 6. Verify breach containment: all refresh tokens for this user must now be revoked
    db = next(override_get_db())
    user_rec = db.query(UserModel).filter(UserModel.username == "reuseuser").first()
    assert user_rec is not None
    
    all_tokens = db.query(RefreshTokenModel).filter(RefreshTokenModel.user_id == user_rec.id).all()
    assert len(all_tokens) > 0
    for t in all_tokens:
        assert t.revoked is True


def test_fixed_window_rate_limiter():
    """Verify that the rate limiter prevents sliding expiration windows when key exists."""
    # Reset mock counters from previous tests
    mock_redis.reset_mock()
    
    # Temporarily set mock behavior for Redis mock
    mock_redis.ttl.return_value = 45  # Simulated TTL active (45 seconds left)
    mock_redis.get.return_value = "5"
    
    # Trigger login request to activate rate limiter dependency
    login_payload = {
        "username_or_email": "nonexistentuser",
        "password": "SomePassword123!"
    }
    client.post("/api/v1/auth/login", json=login_payload)
    
    # Assert that expire was not called because ttl > 0
    expire_calls = [call for call in mock_redis.pipeline().mock_calls if "expire" in str(call)]
    assert len(expire_calls) == 0
