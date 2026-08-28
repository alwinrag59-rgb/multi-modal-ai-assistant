import os
import sys
import pytest
import uuid
import io
import shutil
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from PIL import Image

# Add backend folder to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.core.config import settings
from app.models.models import User, UploadedFile
from app.core.security import hash_password, create_access_token

# ------------------------------------------------------------------------------
# Isolated Test Settings
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_upload_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
TEST_UPLOAD_DIR = "./test_uploads_sandbox"

engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Mock Redis
mock_redis = MagicMock()
mock_redis.get.return_value = None
mock_redis.ttl.return_value = -1

# Overrides
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

def override_get_redis():
    yield mock_redis

@pytest.fixture(autouse=True)
def setup_overrides():
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

# Helper function to generate clean test image bytes
def generate_image_bytes(format_name="PNG", size=(100, 100)) -> bytes:
    img = Image.new("RGB", size, color="blue")
    buf = io.BytesIO()
    img.save(buf, format=format_name)
    return buf.getvalue()

@pytest.fixture(autouse=True)
def setup_sandbox():
    """Initializes isolated SQLite and directory paths for validation testing."""
    # Cleanup previous instances
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
    if os.path.exists(TEST_UPLOAD_DIR):
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)

    # Configure app config settings to point to sandbox upload folder
    settings.UPLOAD_DIR = TEST_UPLOAD_DIR
    os.makedirs(TEST_UPLOAD_DIR, exist_ok=True)

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    # Final cleanup
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
    if os.path.exists(TEST_UPLOAD_DIR):
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)


@pytest.fixture
def test_users_auth():
    """Creates two test users in the database and returns access headers."""
    db = TestingSessionLocal()
    
    # User A
    user_a = User(
        email="usera@example.com",
        username="usera",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    # User B
    user_b = User(
        email="userb@example.com",
        username="userb",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    
    db.add(user_a)
    db.add(user_b)
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)
    
    token_a = create_access_token(user_a.id, user_a.role)
    token_b = create_access_token(user_b.id, user_b.role)
    
    db.close()
    
    return {
        "user_a": user_a,
        "user_b": user_b,
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "headers_b": {"Authorization": f"Bearer {token_b}"}
    }


# ------------------------------------------------------------------------------
# Integration Tests
# ------------------------------------------------------------------------------

def test_upload_valid_image(test_users_auth):
    """Verify that uploading a valid image returns metadata and serves secure content."""
    image_data = generate_image_bytes(format_name="PNG")
    files = {"file": ("test_avatar.png", image_data, "image/png")}
    
    response = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert response.status_code == 201
    res_data = response.json()
    assert res_data["original_filename"] == "test_avatar.png"
    assert res_data["mime_type"] == "image/png"
    assert res_data["file_extension"] == "png"
    assert res_data["width"] == 100
    assert res_data["height"] == 100
    assert "secure_reference" in res_data
    
    # Verify we can fetch file bytes via secure reference url
    ref_response = client.get(
        res_data["secure_reference"],
        headers=test_users_auth["headers_a"]
    )
    assert ref_response.status_code == 200
    assert ref_response.content == image_data


def test_upload_invalid_type_rejection(test_users_auth):
    """Verify uploads fail when extension is invalid."""
    files = {"file": ("script.exe", b"MZ\x00\x00\x00\x00\x00\x00", "application/x-msdownload")}
    response = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert response.status_code == 400
    assert "extension" in response.json()["message"].lower()


def test_upload_magic_bytes_clash_rejection(test_users_auth):
    """Verify upload fails if file extension claims to be an image but contains non-image data."""
    files = {"file": ("spoofed.png", b"this is text content not a png", "image/png")}
    response = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert response.status_code == 400
    assert "signature" in response.json()["message"].lower() or "type" in response.json()["message"].lower()


def test_upload_oversized_rejection(test_users_auth):
    """Verify uploads fail if size exceeds maximum constraints."""
    original_limit = settings.MAX_UPLOAD_SIZE
    try:
        # Dynamic low limit override to speed up test execution
        settings.MAX_UPLOAD_SIZE = 50
        files = {"file": ("oversized.png", generate_image_bytes(format_name="PNG"), "image/png")}
        response = client.post(
            "/api/v1/uploads/image",
            files=files,
            headers=test_users_auth["headers_a"]
        )
        assert response.status_code == 400
        assert "exceeds" in response.json()["message"].lower()
    finally:
        settings.MAX_UPLOAD_SIZE = original_limit


def test_upload_corrupted_rejection(test_users_auth):
    """Verify upload fails if signature matches but image structural parsing fails (corrupted file)."""
    # Valid PNG magic header + garbage trailing bytes
    corrupted_data = b"\x89PNG\r\n\x1a\n" + b"randomgarbagebytes" * 20
    files = {"file": ("corrupt.png", corrupted_data, "image/png")}
    response = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert response.status_code == 400
    assert "corrupted" in response.json()["message"].lower() or "invalid" in response.json()["message"].lower()


def test_upload_unauthorized_rejection():
    """Verify uploads fail without Authorization headers."""
    image_data = generate_image_bytes()
    files = {"file": ("unauthorized.png", image_data, "image/png")}
    response = client.post("/api/v1/uploads/image", files=files)
    assert response.status_code == 401


def test_upload_duplicate_detection(test_users_auth):
    """Verify that uploading the exact same file twice returns the original reference metadata."""
    image_data = generate_image_bytes(format_name="WEBP")
    files = {"file": ("duplicate1.webp", image_data, "image/webp")}
    
    # First Upload
    r1 = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert r1.status_code == 201
    data1 = r1.json()
    
    # Second Upload
    r2 = client.post(
        "/api/v1/uploads/image",
        files={"file": ("duplicate2.webp", image_data, "image/webp")},
        headers=test_users_auth["headers_a"]
    )
    assert r2.status_code == 201
    data2 = r2.json()
    
    # Verify both records map to the same id
    assert data1["id"] == data2["id"]
    assert data1["checksum_sha256"] == data2["checksum_sha256"]


def test_metadata_owner_authorization(test_users_auth):
    """Verify that only the owner can query file metadata or download files."""
    image_data = generate_image_bytes(format_name="PNG")
    files = {"file": ("owner_only.png", image_data, "image/png")}
    
    # User A uploads image
    r = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    data = r.json()
    file_id = data["id"]
    
    # User B tries to view metadata
    meta_response = client.get(
        f"/api/v1/uploads/{file_id}",
        headers=test_users_auth["headers_b"]
    )
    assert meta_response.status_code == 403
    
    # User B tries to view file preview
    preview_response = client.get(
        data["secure_reference"],
        headers=test_users_auth["headers_b"]
    )
    assert preview_response.status_code == 403


def test_delete_upload_removes_physical_file(test_users_auth):
    """Verify that deletion soft-deletes database records and cleans files from disk."""
    image_data = generate_image_bytes(format_name="PNG")
    files = {"file": ("to_delete.png", image_data, "image/png")}
    
    r = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    data = r.json()
    file_id = data["id"]
    
    # Retrieve DB details to check physical file path
    db = TestingSessionLocal()
    record = db.query(UploadedFile).filter(UploadedFile.id == uuid.UUID(file_id)).first()
    assert record is not None
    storage_path = record.storage_path
    assert os.path.exists(storage_path)
    db.close()
    
    # Delete file
    del_response = client.delete(
        f"/api/v1/uploads/{file_id}",
        headers=test_users_auth["headers_a"]
    )
    assert del_response.status_code == 200
    assert del_response.json()["status"] == "success"
    
    # Check that it is physically removed
    assert not os.path.exists(storage_path)
    
    # Try retrieving metadata again
    get_res = client.get(
        f"/api/v1/uploads/{file_id}",
        headers=test_users_auth["headers_a"]
    )
    assert get_res.status_code == 404


def test_get_file_query_parameter_token(test_users_auth):
    """Verify we can fetch file bytes via query parameter token instead of header."""
    image_data = generate_image_bytes(format_name="PNG")
    files = {"file": ("query_auth.png", image_data, "image/png")}
    
    response = client.post(
        "/api/v1/uploads/image",
        files=files,
        headers=test_users_auth["headers_a"]
    )
    assert response.status_code == 201
    res_data = response.json()
    
    # Extract token from headers_a Bearer header
    token = test_users_auth["headers_a"]["Authorization"].split(" ")[1]
    
    # Fetch file using token in query string without Auth headers
    ref_response = client.get(
        f"{res_data['secure_reference']}?token={token}"
    )
    assert ref_response.status_code == 200
    assert ref_response.content == image_data

