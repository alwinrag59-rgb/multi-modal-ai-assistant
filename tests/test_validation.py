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
from app.models.models import User, ValidationSession
from app.core.security import hash_password, create_access_token
from app.services.validation.evidence_validator import EvidenceValidatorService
from app.services.validation.confidence_validator import ConfidenceValidatorService
from app.services.validation.consistency_validator import ConsistencyValidatorService
from app.services.validation.citation_validator import CitationValidatorService
from app.services.validation.response_validator import ResponseValidator

# ------------------------------------------------------------------------------
# Isolated Test Database
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_validation_isolated.db"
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
        email="user_a_val@example.com",
        username="user_a_val",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_val@example.com",
        username="user_b_val",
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


def test_evidence_validator():
    """Verifies evidence availability, coverage ratio, and duplicate detection."""
    service = EvidenceValidatorService()
    evidence = [
        {"chunk_id": "c1", "source_type": "message", "content": "Proof A"},
        {"chunk_id": "c1", "source_type": "message", "content": "Proof A"}  # Duplicate
    ]
    steps = [{"confidence": 0.90}, {"confidence": 0.40}]

    summary, warnings = service.validate_evidence(evidence, steps)
    assert summary["available"] is True
    assert summary["has_duplicates"] is True
    assert summary["coverage_ratio"] == 0.50
    assert any(w["warning_type"] == "duplicate_evidence" for w in warnings)


def test_confidence_validator():
    """Verifies confidence score boundaries and threshold warnings."""
    service = ConfidenceValidatorService()
    overall, warnings = service.validate_confidence(reasoning_confidence=0.40, ambiguity_confidence=0.50)
    assert 0.0 <= overall <= 1.0
    assert any(w["warning_type"] == "low_overall_confidence" for w in warnings)


def test_consistency_validator():
    """Verifies contradiction detection and image-text quality mismatch warnings."""
    service = ConsistencyValidatorService()
    reasoning_res = {"contradictions": [{"details": "Statement A conflicts with B"}]}
    ambiguity_res = {"status": "conflicting_evidence"}
    context = {"visual_analysis": [{"quality_score": 0.40}]}

    is_consistent, warnings = service.validate_consistency(reasoning_res, ambiguity_res, context)
    assert is_consistent is False
    assert any(w["warning_type"] == "contradiction_detected" for w in warnings)
    assert any(w["warning_type"] == "image_text_mismatch" for w in warnings)


def test_citation_validator():
    """Verifies validated vs. unsupported claims construction with citation mappings."""
    service = CitationValidatorService()
    steps = [
        {"thought_process": "System uses FAISS index.", "confidence": 0.95},
        {"thought_process": "System uses unknown algorithm.", "confidence": 0.40}
    ]
    evidence = [{"chunk_id": str(uuid.uuid4()), "source_type": "message", "content": "FAISS details"}]
    visual_analysis = []

    v_claims, u_claims, citations, warnings = service.validate_citations_and_claims(steps, evidence, visual_analysis)
    assert len(v_claims) == 1
    assert len(u_claims) == 1
    assert len(citations) == 1
    assert any(w["warning_type"] == "unsupported_claim" for w in warnings)


def test_response_validator_pipeline(test_users_auth):
    """Verifies ResponseValidator pipeline execution and DB persistence."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]

    validator = ResponseValidator()
    query = "What is the system architecture?"

    result = validator.validate_pipeline(
        db=db,
        user_id=user_a.id,
        query=query
    )

    assert "status" in result
    assert result["status"] in ("VALID", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONFLICTING", "INSUFFICIENT_EVIDENCE")
    assert "overall_confidence" in result
    assert "validated_claims" in result
    assert "citations" in result
    assert "warnings" in result
    assert "trace_id" in result

    trace_uuid = uuid.UUID(result["trace_id"])
    db_session = db.query(ValidationSession).filter(ValidationSession.id == trace_uuid).first()
    assert db_session is not None
    assert db_session.user_id == user_a.id


def test_api_validate_response(test_users_auth):
    """Verifies POST /api/v1/validation/validate REST API endpoint."""
    headers_a = test_users_auth["headers_a"]

    response = client.post(
        "/api/v1/validation/validate",
        headers=headers_a,
        json={"query": "Verify architecture claims against retrieved documentation."}
    )
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "overall_confidence" in data
    assert "validated_claims" in data
    assert "citations" in data
    assert "trace_id" in data


def test_api_get_validation_session(test_users_auth):
    """Verifies GET /api/v1/validation/{trace_id} REST API endpoint."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_a = test_users_auth["headers_a"]

    validator = ResponseValidator()
    res = validator.validate_pipeline(db=db, user_id=user_a.id, query="Validate Project Alpha")

    response = client.get(f"/api/v1/validation/{res['trace_id']}", headers=headers_a)
    assert response.status_code == 200
    data = response.json()
    assert data["trace_id"] == res["trace_id"]
    assert data["status"] == res["status"]


def test_api_validation_session_authorization(test_users_auth):
    """Verifies 403 Forbidden security check when accessing another user's trace."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_b = test_users_auth["headers_b"]

    validator = ResponseValidator()
    res = validator.validate_pipeline(db=db, user_id=user_a.id, query="Private validation trace")

    response = client.get(f"/api/v1/validation/{res['trace_id']}", headers=headers_b)
    assert response.status_code == 403
    assert "Access denied" in response.json()["message"]
