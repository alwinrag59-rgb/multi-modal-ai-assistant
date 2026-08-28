import os
import sys
import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

# Add backend folder to the Python path to import main FastAPI application
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.main import app
from app.database.database import get_db
from app.core.redis import get_redis

# Create standard FastAPI TestClient
client = TestClient(app)

# ------------------------------------------------------------------------------
# Mock Providers
# ------------------------------------------------------------------------------
def mock_get_db_success():
    db = MagicMock()
    # SQLAlchemy session mock executing SELECT 1 successfully
    db.execute.return_value = None
    yield db

def mock_get_db_failure():
    db = MagicMock()
    db.execute.side_effect = Exception("Postgres connection timeout error")
    yield db

def mock_get_redis_success():
    redis_client = MagicMock()
    redis_client.ping.return_value = True
    yield redis_client

def mock_get_redis_failure():
    redis_client = MagicMock()
    redis_client.ping.side_effect = Exception("Redis connection refused error")
    yield redis_client

# ------------------------------------------------------------------------------
# Test Cases
# ------------------------------------------------------------------------------
def test_health_endpoint_all_healthy():
    """Verify that GET /health returns HTTP 200 and healthy status when all dependencies are connected."""
    app.dependency_overrides[get_db] = mock_get_db_success
    app.dependency_overrides[get_redis] = mock_get_redis_success
    
    try:
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "multimodal-ai-assistant"
        assert data["version"] == "1.0.0"
        assert data["details"] == {
            "postgres": "connected",
            "redis": "connected"
        }
    finally:
        app.dependency_overrides.clear()

def test_health_endpoint_postgres_down():
    """Verify that GET /health returns HTTP 503 and unhealthy status when Postgres connection fails."""
    app.dependency_overrides[get_db] = mock_get_db_failure
    app.dependency_overrides[get_redis] = mock_get_redis_success
    
    try:
        response = client.get("/health")
        assert response.status_code == 503
        
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["details"] == {
            "postgres": "unreachable",
            "redis": "connected"
        }
    finally:
        app.dependency_overrides.clear()

def test_health_endpoint_redis_down():
    """Verify that GET /health returns HTTP 503 and unhealthy status when Redis connection fails."""
    app.dependency_overrides[get_db] = mock_get_db_success
    app.dependency_overrides[get_redis] = mock_get_redis_failure
    
    try:
        response = client.get("/health")
        assert response.status_code == 503
        
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["details"] == {
            "postgres": "connected",
            "redis": "unreachable"
        }
    finally:
        app.dependency_overrides.clear()
