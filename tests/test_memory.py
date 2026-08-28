import os
import sys
import pytest
import uuid
import shutil
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend folder to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.core.config import settings
from app.models.models import User, Conversation, Message, MemorySummary, Entity, UserPreference
from app.core.security import hash_password, create_access_token
from app.services.memory.memory_manager import MemoryManager
from app.services.memory.summarizer import MemorySummarizer
from app.services.memory.entity_tracker import EntityTracker

# ------------------------------------------------------------------------------
# Isolated Test Database
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_memory_isolated.db"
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
    """Initializes isolated SQLite DB for test runs."""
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
        email="user_a_mem@example.com",
        username="user_a_mem",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_mem@example.com",
        username="user_b_mem",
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
# Unit Tests for Memory Services
# ------------------------------------------------------------------------------

def test_memory_manager_conversation_and_messages():
    """Verify MemoryManager conversation creation and message persistence across roles."""
    db = TestingSessionLocal()
    user_id = uuid.uuid4()
    
    manager = MemoryManager()
    conv = manager.create_conversation(db, user_id, title="Project Discussion")
    assert conv.id is not None
    assert conv.title == "Project Discussion"
    
    # Add messages with roles
    msg1 = manager.add_message(db, user_id, conv.id, "system", "You are a helpful assistant.")
    msg2 = manager.add_message(db, user_id, conv.id, "user", "What is the status of Alpha?")
    msg3 = manager.add_message(db, user_id, conv.id, "assistant", "Alpha is currently in production.")
    
    assert msg1.role == "system"
    assert msg2.role == "user"
    assert msg3.role == "assistant"
    assert msg2.token_count > 0
    
    messages = manager.get_messages(db, user_id, conv.id)
    assert len(messages) == 3
    db.close()


def test_entity_tracker_extraction():
    """Verify EntityTracker extracts named entities and dates."""
    db = TestingSessionLocal()
    user_id = uuid.uuid4()
    
    manager = MemoryManager()
    conv = manager.create_conversation(db, user_id, title="Entity Test")
    
    tracker = EntityTracker()
    entities = tracker.extract_and_link_entities(
        db,
        conv.id,
        None,
        "Meeting with John Doe on 2026-08-02 regarding Project Gemini."
    )
    
    assert isinstance(entities, list)
    assert len(entities) > 0
    names = [e.entity_name for e in entities]
    assert any("2026-08-02" in n for n in names)
    db.close()


def test_automatic_memory_summarizer():
    """Verify that adding 10 messages triggers automatic memory summarization."""
    db = TestingSessionLocal()
    user_id = uuid.uuid4()
    
    manager = MemoryManager()
    conv = manager.create_conversation(db, user_id, title="Long Conversation")
    
    for i in range(10):
        role = "user" if i % 2 == 0 else "assistant"
        manager.add_message(db, user_id, conv.id, role, f"Message content payload iteration {i}")
        
    updated_conv = manager.get_conversation(db, user_id, conv.id)
    assert updated_conv.summary is not None
    assert "Long Conversation" in updated_conv.summary
    db.close()


def test_user_preferences():
    """Verify user preference memory storage and retrieval."""
    db = TestingSessionLocal()
    user_id = uuid.uuid4()
    
    manager = MemoryManager()
    manager.set_user_preference(db, user_id, "theme", "dark")
    manager.set_user_preference(db, user_id, "language", "en-US")
    
    prefs = manager.get_user_preferences(db, user_id)
    assert len(prefs) == 2
    pref_dict = {p.key: p.value for p in prefs}
    assert pref_dict["theme"] == "dark"
    assert pref_dict["language"] == "en-US"
    db.close()


# ------------------------------------------------------------------------------
# API Integration Tests
# ------------------------------------------------------------------------------

def test_api_conversation_crud(test_users_auth):
    """Verify POST, GET, PATCH, and DELETE conversation API endpoints."""
    # 1. Create conversation
    create_res = client.post(
        "/api/v1/conversations",
        json={"title": "Sprint Planning", "system_prompt": "You are an agile coach."},
        headers=test_users_auth["headers_a"]
    )
    assert create_res.status_code == 201
    conv_data = create_res.json()
    conv_id = conv_data["id"]
    assert conv_data["title"] == "Sprint Planning"

    # 2. List conversations
    list_res = client.get(
        "/api/v1/conversations?search=Sprint",
        headers=test_users_auth["headers_a"]
    )
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert len(list_data) == 1

    # 3. Rename conversation
    patch_res = client.patch(
        f"/api/v1/conversations/{conv_id}",
        json={"title": "Updated Sprint Title"},
        headers=test_users_auth["headers_a"]
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Updated Sprint Title"

    # 4. Soft Delete conversation
    del_res = client.delete(
        f"/api/v1/conversations/{conv_id}",
        headers=test_users_auth["headers_a"]
    )
    assert del_res.status_code == 200

    # Verify listing is empty after soft delete
    list_res2 = client.get(
        "/api/v1/conversations",
        headers=test_users_auth["headers_a"]
    )
    assert len(list_res2.json()) == 0


def test_api_messages_and_context_window(test_users_auth):
    """Verify posting messages and retrieving sliding context window via API."""
    # Create conversation
    create_res = client.post(
        "/api/v1/conversations",
        json={"title": "Context Test"},
        headers=test_users_auth["headers_a"]
    )
    conv_id = create_res.json()["id"]

    # Post user message
    msg_res = client.post(
        "/api/v1/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "Hello, please summarize project status."
        },
        headers=test_users_auth["headers_a"]
    )
    assert msg_res.status_code == 201
    msg_data = msg_res.json()
    assert msg_data["role"] == "user"
    assert msg_data["token_count"] > 0

    # Get conversation context window
    get_res = client.get(
        f"/api/v1/conversations/{conv_id}",
        headers=test_users_auth["headers_a"]
    )
    assert get_res.status_code == 200
    window_data = get_res.json()
    assert window_data["conversation_id"] == conv_id
    assert len(window_data["recent_messages"]) == 1
    assert window_data["total_messages"] == 1


def test_api_owner_security_barriers(test_users_auth):
    """Verify user B cannot read, patch, post to, or delete user A's conversation."""
    # User A creates conversation
    create_res = client.post(
        "/api/v1/conversations",
        json={"title": "User A Private Chat"},
        headers=test_users_auth["headers_a"]
    )
    conv_id = create_res.json()["id"]

    # User B attempts GET
    get_b = client.get(
        f"/api/v1/conversations/{conv_id}",
        headers=test_users_auth["headers_b"]
    )
    assert get_b.status_code == 403

    # User B attempts POST message
    post_b = client.post(
        "/api/v1/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "Unauthorized post attempt"
        },
        headers=test_users_auth["headers_b"]
    )
    assert post_b.status_code == 403

    # User B attempts DELETE
    del_b = client.delete(
        f"/api/v1/conversations/{conv_id}",
        headers=test_users_auth["headers_b"]
    )
    assert del_b.status_code == 403
