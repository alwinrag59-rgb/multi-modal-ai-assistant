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
from PIL import Image, ImageDraw

# Add backend folder to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.core.config import settings
from app.models.models import User, UploadedFile, ImageAnalysis
from app.core.security import hash_password, create_access_token
from app.services.vision.ocr_engine import OCREngine
from app.services.vision.object_detector import ObjectDetector
from app.services.vision.scene_captioner import SceneCaptioner
from app.services.vision.metadata_extractor import MetadataExtractor

# ------------------------------------------------------------------------------
# Isolated Test Database & Sandbox
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_analysis_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
TEST_UPLOAD_DIR = "./test_analysis_sandbox"

engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

mock_redis = MagicMock()
mock_redis.get.return_value = None
mock_redis.ttl.return_value = -1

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

def create_sample_text_image() -> bytes:
    """Creates a sample PNG image with text rendered on it."""
    img = Image.new("RGB", (300, 100), color="white")
    d = ImageDraw.Draw(img)
    d.text((10, 40), "HELLO AI ASSISTANT", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(autouse=True)
def setup_sandbox():
    """Initializes isolated SQLite DB and temporary upload directories."""
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
    if os.path.exists(TEST_UPLOAD_DIR):
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)

    settings.UPLOAD_DIR = TEST_UPLOAD_DIR
    os.makedirs(TEST_UPLOAD_DIR, exist_ok=True)

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
    if os.path.exists(TEST_UPLOAD_DIR):
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)


@pytest.fixture
def test_users_auth():
    """Creates two test users in database and returns headers."""
    db = TestingSessionLocal()
    
    user_a = User(
        email="user_a@example.com",
        username="user_a",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b@example.com",
        username="user_b",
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
# Unit Tests for Vision Services
# ------------------------------------------------------------------------------

def test_ocr_engine_text_extraction(tmp_path):
    """Verify OCR engine extracts text and language from an image."""
    img_path = str(tmp_path / "test_ocr.png")
    img_bytes = create_sample_text_image()
    with open(img_path, "wb") as f:
        f.write(img_bytes)
        
    ocr_engine = OCREngine()
    text, lang, conf = ocr_engine.extract_text(img_path)
    assert isinstance(text, str)
    assert isinstance(lang, str)
    assert isinstance(conf, float)


def test_object_detector_bounding_boxes(tmp_path):
    """Verify object detector outputs bounding box lists and confidence scores."""
    img_path = str(tmp_path / "test_obj.png")
    img = Image.new("RGB", (200, 200), color="red")
    img.save(img_path)
    
    detector = ObjectDetector()
    objects, conf = detector.detect_objects(img_path)
    assert isinstance(objects, list)
    assert len(objects) > 0
    first_obj = objects[0]
    assert "label" in first_obj
    assert "confidence" in first_obj
    assert "bbox" in first_obj
    assert len(first_obj["bbox"]) == 4


def test_scene_captioner_generation(tmp_path):
    """Verify scene understanding and caption string generation."""
    img_path = str(tmp_path / "test_scene.png")
    img = Image.new("RGB", (200, 200), color="blue")
    img.save(img_path)
    
    captioner = SceneCaptioner()
    desc, caption, conf = captioner.generate_scene_understanding(img_path, [{"label": "test_object", "confidence": 0.9}])
    assert len(desc) > 0
    assert len(caption) > 0
    assert isinstance(conf, float)


def test_metadata_extractor_colors_quality(tmp_path):
    """Verify dominant color palette and image quality score calculations."""
    img_path = str(tmp_path / "test_meta.png")
    img = Image.new("RGB", (100, 100), color="green")
    img.save(img_path)
    
    colors = MetadataExtractor.extract_dominant_colors(img_path, k=2)
    orientation = MetadataExtractor.detect_orientation(img_path)
    quality = MetadataExtractor.calculate_quality_score(img_path)
    
    assert isinstance(colors, list)
    assert len(colors) > 0
    assert "hex" in colors[0]
    assert "rgb" in colors[0]
    assert "percentage" in colors[0]
    assert orientation in (0, 90, 180, 270)
    assert 0.0 <= quality <= 1.0


# ------------------------------------------------------------------------------
# API Integration Tests
# ------------------------------------------------------------------------------

def test_api_image_analysis_pipeline(test_users_auth):
    """Verify end-to-end image analysis POST and GET endpoints."""
    # 1. Upload image payload
    img_bytes = create_sample_text_image()
    upload_res = client.post(
        "/api/v1/uploads/image",
        files={"file": ("sample.png", img_bytes, "image/png")},
        headers=test_users_auth["headers_a"]
    )
    assert upload_res.status_code == 201
    upload_id = upload_res.json()["id"]

    # 2. Trigger Image Analysis (POST)
    analyze_res = client.post(
        f"/api/v1/images/{upload_id}/analyze",
        headers=test_users_auth["headers_a"]
    )
    assert analyze_res.status_code == 200
    data = analyze_res.json()
    assert data["upload_id"] == upload_id
    assert "objects" in data
    assert "scene_description" in data
    assert "caption" in data
    assert "dominant_colors" in data
    assert "quality_score" in data
    assert data["status"] == "completed"

    # 3. Retrieve Image Analysis (GET)
    get_res = client.get(
        f"/api/v1/images/{upload_id}/analysis",
        headers=test_users_auth["headers_a"]
    )
    assert get_res.status_code == 200
    get_data = get_res.json()
    assert get_data["id"] == data["id"]
    assert get_data["upload_id"] == upload_id


def test_api_analysis_owner_authorization(test_users_auth):
    """Verify non-owners cannot trigger or fetch image analysis for other users' files."""
    # User A uploads file
    img_bytes = create_sample_text_image()
    upload_res = client.post(
        "/api/v1/uploads/image",
        files={"file": ("protected.png", img_bytes, "image/png")},
        headers=test_users_auth["headers_a"]
    )
    upload_id = upload_res.json()["id"]

    # User B tries to trigger analysis
    b_analyze_res = client.post(
        f"/api/v1/images/{upload_id}/analyze",
        headers=test_users_auth["headers_b"]
    )
    assert b_analyze_res.status_code == 403

    # User A triggers analysis
    client.post(
        f"/api/v1/images/{upload_id}/analyze",
        headers=test_users_auth["headers_a"]
    )

    # User B tries to fetch analysis
    b_get_res = client.get(
        f"/api/v1/images/{upload_id}/analysis",
        headers=test_users_auth["headers_b"]
    )
    assert b_get_res.status_code == 403


def test_api_analysis_non_existent_upload(test_users_auth):
    """Verify 404 error when targeting a non-existent upload_id."""
    fake_id = str(uuid.uuid4())
    res = client.post(
        f"/api/v1/images/{fake_id}/analyze",
        headers=test_users_auth["headers_a"]
    )
    assert res.status_code == 404
