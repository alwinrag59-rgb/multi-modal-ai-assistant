import os
import sys
import uuid
import pytest
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend folder to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import Base, get_db
from app.core.redis import get_redis
from app.models.models import User, AmbiguitySession
from app.core.security import hash_password, create_access_token
from app.services.ambiguity.confidence_evaluator import ConfidenceEvaluatorService
from app.services.ambiguity.clarification_engine import ClarificationEngineService
from app.services.ambiguity.ambiguity_analyzer import AmbiguityAnalyzer

# ------------------------------------------------------------------------------
# Isolated Test Database
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_ambiguity_isolated.db"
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
        email="user_a_ambig@example.com",
        username="user_a_ambig",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_ambig@example.com",
        username="user_b_ambig",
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

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    yield {
        "db": db,
        "user_a": user_a,
        "headers_a": headers_a,
        "user_b": user_b,
        "headers_b": headers_b
    }
    db.close()


def test_confidence_evaluator():
    """Verifies component confidence score evaluation and overall weighting."""
    evaluator = ConfidenceEvaluatorService()
    reasoning_res = {"confidence": 0.90}
    visual_analysis = [{"quality_score": 0.80}]
    evidence = [{"score": 0.70, "rerank_score": 0.85}]

    res = evaluator.evaluate(reasoning_res, visual_analysis, evidence)
    assert "overall" in res
    assert 0.0 <= res["overall"] <= 1.0
    assert res["components"]["reasoning"] == 0.90
    assert res["components"]["vision"] == 0.80
    assert res["components"]["retrieval"] == 0.85


def test_clarification_engine_detection():
    """Verifies issue detection triggers and clarification question generation."""
    engine = ClarificationEngineService()

    # Blurry image / low OCR
    query = "What is written on this paper?"
    reasoning_res = {"confidence": 0.60, "contradictions": [], "resolved_entities": []}
    visual_analysis = [{"quality_score": 0.40, "ocr_text": "hi"}]
    evidence = []

    issues, questions = engine.detect_issues_and_generate_questions(query, reasoning_res, visual_analysis, evidence)
    issue_types = [i["type"] for i in issues]
    assert "low_image_quality" in issue_types
    assert "incomplete_ocr" in issue_types
    assert len(questions) >= 2


def test_ambiguity_analyzer_pipeline(test_users_auth):
    """Verifies AmbiguityAnalyzer pipeline execution and DB persistence."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]

    analyzer = AmbiguityAnalyzer()
    query = "What does this document mean?"

    result = analyzer.analyze_ambiguity(
        db=db,
        user_id=user_a.id,
        query=query
    )

    assert "status" in result
    assert result["status"] in ("clear", "needs_clarification", "insufficient_evidence", "conflicting_evidence", "low_confidence")
    assert "confidence" in result
    assert "issues" in result
    assert "clarification_questions" in result
    assert "session_id" in result

    session_uuid = uuid.UUID(result["session_id"])
    db_session = db.query(AmbiguitySession).filter(AmbiguitySession.id == session_uuid).first()
    assert db_session is not None
    assert db_session.user_id == user_a.id


def test_api_analyze_ambiguity(test_users_auth):
    """Verifies POST /api/v1/ambiguity/analyze REST API endpoint."""
    headers_a = test_users_auth["headers_a"]

    response = client.post(
        "/api/v1/ambiguity/analyze",
        headers=headers_a,
        json={"query": "Which project architecture is depicted on the left side?"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "confidence" in data
    assert "clarification_questions" in data
    assert "session_id" in data


def test_api_get_ambiguity_session(test_users_auth):
    """Verifies GET /api/v1/ambiguity/{session_id} REST API endpoint."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_a = test_users_auth["headers_a"]

    analyzer = AmbiguityAnalyzer()
    res = analyzer.analyze_ambiguity(db=db, user_id=user_a.id, query="What is Project Alpha?")

    response = client.get(f"/api/v1/ambiguity/{res['session_id']}", headers=headers_a)
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == res["session_id"]
    assert data["status"] == res["status"]


def test_api_ambiguity_session_authorization(test_users_auth):
    """Verifies 403 Forbidden security check when accessing another user's session."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_b = test_users_auth["headers_b"]

    analyzer = AmbiguityAnalyzer()
    res = analyzer.analyze_ambiguity(db=db, user_id=user_a.id, query="Private query")

    response = client.get(f"/api/v1/ambiguity/{res['session_id']}", headers=headers_b)
    assert response.status_code == 403
    assert "Access denied" in response.json()["message"]
