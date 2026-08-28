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
from app.models.models import User, ExecutionSession
from app.core.security import hash_password, create_access_token
from app.services.decision.execution_context import ExecutionContext
from app.services.decision.decision_planner import DecisionPlanner
from app.services.decision.providers.decision_provider import RuleBasedDecisionProvider
from app.services.decision.workflow_orchestrator import WorkflowOrchestrator
from app.services.decision.decision_engine import DecisionEngine

# ------------------------------------------------------------------------------
# Isolated Test Database
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_decision_isolated.db"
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
        email="user_a_dec@example.com",
        username="user_a_dec",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_dec@example.com",
        username="user_b_dec",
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


def test_decision_planner():
    """Verifies intent evaluation and conditional step planning."""
    planner = DecisionPlanner()
    user_id = uuid.uuid4()
    
    # 1. Simple direct context planner check
    ctx_simple = ExecutionContext(user_id=user_id, query="Hi")
    plan_simple = planner.plan_pipeline(ctx_simple)
    assert "memory" not in plan_simple
    assert "image_analysis" not in plan_simple
    assert "reasoning" in plan_simple

    # 2. Multimodal context planner check
    ctx_complex = ExecutionContext(user_id=user_id, query="What species of bird is this?", conversation_id=uuid.uuid4(), image_upload_ids=[uuid.uuid4()])
    plan_complex = planner.plan_pipeline(ctx_complex)
    assert "memory" in plan_complex
    assert "image_analysis" in plan_complex
    assert "retrieval" in plan_complex


def test_decision_provider():
    """Verifies rule-based decision provider category selection."""
    provider = RuleBasedDecisionProvider()
    user_id = uuid.uuid4()
    context = ExecutionContext(user_id=user_id, query="Evaluate project architecture.")

    # Blocked validation check
    context.validation_result = {"status": "BLOCKED"}
    decision, logs = provider.evaluate_decision(context)
    assert decision == "BLOCK_RESPONSE"
    assert any(log["rule_triggered"] == "rule_block_validation_conflict" for log in logs)

    # Needs clarification check
    context.validation_result = {"status": "VALID"}
    context.ambiguity_result = {"status": "needs_clarification"}
    decision, logs = provider.evaluate_decision(context)
    assert decision == "ASK_CLARIFICATION"


def test_workflow_orchestrator(test_users_auth):
    """Verifies workflow sequential execution and timing metrics collection."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]

    orchestrator = WorkflowOrchestrator()
    context = ExecutionContext(user_id=user_a.id, query="Search architecture.", conversation_id=uuid.uuid4())
    steps = ["memory", "retrieval", "reasoning"]

    step_records = orchestrator.orchestrate_workflow(db, context, steps)
    assert len(step_records) == 3
    assert all(s["status"] == "completed" for s in step_records)
    assert context.db_latency_ms >= 0.0


def test_decision_engine_pipeline(test_users_auth):
    """Verifies complete DecisionEngine execution and DB persistence."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]

    engine_service = DecisionEngine()
    result = engine_service.run_decision_pipeline(
        db=db,
        user_id=user_a.id,
        query="What is the data flow pipeline?",
        conversation_id=uuid.uuid4()
    )

    assert "decision" in result
    assert result["decision"] in ("DIRECT_RESPONSE", "RUN_RETRIEVAL", "RUN_REASONING", "RUN_IMAGE_ANALYSIS", "ASK_CLARIFICATION", "BLOCK_RESPONSE")
    assert "pipeline" in result
    assert "trace_id" in result
    assert "timing" in result
    assert "steps" in result

    trace_uuid = uuid.UUID(result["trace_id"])
    db_session = db.query(ExecutionSession).filter(ExecutionSession.id == trace_uuid).first()
    assert db_session is not None
    assert db_session.user_id == user_a.id


def test_api_execute_workflow_decision(test_users_auth):
    """Verifies POST /api/v1/decision/execute REST API endpoint."""
    headers_a = test_users_auth["headers_a"]

    response = client.post(
        "/api/v1/decision/execute",
        headers=headers_a,
        json={"query": "Run workflow orchestrator to evaluate documentation."}
    )
    assert response.status_code == 200
    data = response.json()
    assert "decision" in data
    assert "pipeline" in data
    assert "trace_id" in data
    assert "timing" in data


def test_api_get_execution_session_trace(test_users_auth):
    """Verifies GET /api/v1/decision/{trace_id} REST API endpoint."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_a = test_users_auth["headers_a"]

    engine_service = DecisionEngine()
    res = engine_service.run_decision_pipeline(db=db, user_id=user_a.id, query="Query execution trace")

    response = client.get(f"/api/v1/decision/{res['trace_id']}", headers=headers_a)
    assert response.status_code == 200
    data = response.json()
    assert data["trace_id"] == res["trace_id"]
    assert data["decision"] == res["decision"]


def test_api_execution_trace_authorization(test_users_auth):
    """Verifies 403 Forbidden security check when accessing another user's execution trace."""
    db = test_users_auth["db"]
    user_a = test_users_auth["user_a"]
    headers_b = test_users_auth["headers_b"]

    engine_service = DecisionEngine()
    res = engine_service.run_decision_pipeline(db=db, user_id=user_a.id, query="Secure execution trace")

    response = client.get(f"/api/v1/decision/{res['trace_id']}", headers=headers_b)
    assert response.status_code == 403
    assert "Access denied" in response.json()["message"]
