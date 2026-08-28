import os
import sys
import pytest
import uuid
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend folder to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.models.models import (
    User,
    Conversation,
    Message,
    Entity,
    ImageAnalysis,
    UploadedFile
)
from app.core.security import hash_password, create_access_token
from app.services.reasoning.context_builder import ReasoningContextBuilder
from app.services.reasoning.reasoning_engine import ReasoningEngine
from app.services.reasoning.providers.llm_provider import ModularLLMProvider

# ------------------------------------------------------------------------------
# Isolated Test Database
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_reasoning_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"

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

@pytest.fixture(autouse=True)
def setup_sandbox():
    """Initializes isolated SQLite DB."""
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass


@pytest.fixture
def test_users_auth():
    """Creates two test users and returns JWT headers."""
    db = TestingSessionLocal()
    
    user_a = User(
        email="user_a_reas@example.com",
        username="user_a_reas",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_reas@example.com",
        username="user_b_reas",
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
# Unit Tests for Reasoning Context Builder & Tasks
# ------------------------------------------------------------------------------

def test_reasoning_context_builder(test_users_auth):
    """Verify combining conversation history, entities, and vision analysis into ReasoningContext."""
    db = TestingSessionLocal()
    user_a = test_users_auth["user_a"]

    # 1. Create Conversation & Message
    conv = Conversation(user_id=user_a.id, title="Project Discussion")
    db.add(conv)
    db.commit()
    db.refresh(conv)

    msg = Message(conversation_id=conv.id, role="user", content="Discussing Project Alpha deployment.")
    db.add(msg)
    db.commit()
    db.refresh(msg)

    # 2. Create Entity
    entity = Entity(conversation_id=conv.id, message_id=msg.id, entity_name="Project Alpha", entity_type="product")
    db.add(entity)
    db.commit()

    # 3. Create UploadedFile & ImageAnalysis
    upload = UploadedFile(
        user_id=user_a.id,
        original_filename="diagram.png",
        stored_filename="diagram.png",
        file_extension="png",
        checksum_sha256="1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",
        storage_path="/tmp/diagram.png",
        file_size=1024,
        mime_type="image/png"
    )
    db.add(upload)
    db.commit()
    db.refresh(upload)

    analysis = ImageAnalysis(
        upload_id=upload.id,
        ocr_text="System Architecture Diagram Alpha",
        caption="A software architecture diagram.",
        objects_json='[{"label": "diagram", "confidence": 0.95}]'
    )
    db.add(analysis)
    db.commit()

    # Build Context
    builder = ReasoningContextBuilder()
    ctx = builder.build_context(
        db=db,
        user_id=user_a.id,
        query="What is the architecture for Project Alpha?",
        conversation_id=conv.id,
        image_upload_ids=[upload.id]
    )

    assert ctx["user_id"] == str(user_a.id)
    assert len(ctx["conversation_history"]) > 0
    assert len(ctx["entities"]) == 1
    assert ctx["entities"][0]["entity_name"] == "Project Alpha"
    assert len(ctx["visual_analysis"]) == 1
    assert "System Architecture" in ctx["visual_analysis"][0]["ocr_text"]
    db.close()


def test_llm_provider_reasoning_tasks():
    """Verify task-specific reasoning step output formatting and confidence propagation."""
    provider = ModularLLMProvider()

    # Entity Resolution Task
    ctx_entities = {
        "query_text": "What is the status of Alice and Project Titan?",
        "entities": [
            {"entity_name": "Alice", "entity_type": "person"},
            {"entity_name": "Project Titan", "entity_type": "product"}
        ]
    }
    step_ent = provider.generate_reasoning_step("entity_resolution", ctx_entities)
    assert step_ent["confidence"] >= 0.90
    assert len(step_ent["data"]["resolved_entities"]) == 2

    # Conflict Detection Task
    ctx_conflicts = {
        "query_text": "Is the server active?",
        "evidence": [
            {"content": "Server is active and online."},
            {"content": "Server is not active and offline."}
        ]
    }
    step_conflict = provider.generate_reasoning_step("conflict_detection", ctx_conflicts)
    assert len(step_conflict["data"]["contradictions"]) == 1

    # Cross-Modal Task
    ctx_visual = {
        "query_text": "Find diagram",
        "visual_analysis": [{
            "upload_id": "u1",
            "ocr_text": "Architecture diagram",
            "objects": [{"label": "diagram", "confidence": 0.95}]
        }]
    }
    step_cross = provider.generate_reasoning_step("cross_modal", ctx_visual)
    assert len(step_cross["data"]["cross_modal_links"]) > 0


# ------------------------------------------------------------------------------
# API Integration Tests
# ------------------------------------------------------------------------------

def test_api_reasoning_pipeline_run_and_get_trace(test_users_auth):
    """Verify end-to-end multi-step reasoning execution and trace retrieval endpoints."""
    # 1. Run reasoning pipeline
    run_res = client.post(
        "/api/v1/reasoning/run",
        json={
            "query": "Analyze deployment conflicts for Project Titan"
        },
        headers=test_users_auth["headers_a"]
    )
    assert run_res.status_code == 200
    res_data = run_res.json()
    
    assert res_data["status"] == "completed"
    assert "trace_id" in res_data
    assert len(res_data["reasoning_steps"]) == 5
    assert res_data["confidence"] > 0.0

    trace_id = res_data["trace_id"]

    # 2. Get trace details
    get_res = client.get(
        f"/api/v1/reasoning/{trace_id}",
        headers=test_users_auth["headers_a"]
    )
    assert get_res.status_code == 200
    trace_data = get_res.json()
    assert trace_data["trace_id"] == trace_id
    assert len(trace_data["reasoning_steps"]) == 5


def test_api_reasoning_owner_security_barriers(test_users_auth):
    """Verify user B cannot access reasoning trace sessions belonging to user A."""
    # User A executes reasoning
    run_res = client.post(
        "/api/v1/reasoning/run",
        json={
            "query": "Confidential financial analysis query"
        },
        headers=test_users_auth["headers_a"]
    )
    trace_id = run_res.json()["trace_id"]

    # User B attempts to access User A's trace session
    get_b = client.get(
        f"/api/v1/reasoning/{trace_id}",
        headers=test_users_auth["headers_b"]
    )
    assert get_b.status_code == 403
    assert "Access denied" in get_b.json()["message"]
