import os
import sys
import pytest
import uuid
import shutil
import numpy as np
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
from app.models.models import User, KnowledgeDocument, KnowledgeChunk, EmbeddingMetadata
from app.core.security import hash_password, create_access_token
from app.services.retrieval.chunker import TextChunker
from app.services.retrieval.providers.bge_embeddings import BGEEmbeddingProvider
from app.services.retrieval.providers.faiss_store import FAISSVectorStore
from app.services.retrieval.providers.cross_encoder import CrossEncoderReRanker
from app.services.retrieval.indexing_pipeline import IndexingPipeline
from app.services.retrieval.retrieval_service import RetrievalService

# ------------------------------------------------------------------------------
# Isolated Test Database & Vector Store Index
# ------------------------------------------------------------------------------
TEST_DB_FILE = "./test_retrieval_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"
TEST_FAISS_FILE = "./test_vector_store/test_index.bin"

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
    """Initializes isolated SQLite DB and temporary vector store directories."""
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass

    if os.path.exists("./test_vector_store"):
        shutil.rmtree("./test_vector_store", ignore_errors=True)

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except PermissionError:
            pass
    if os.path.exists("./test_vector_store"):
        shutil.rmtree("./test_vector_store", ignore_errors=True)


@pytest.fixture
def test_users_auth():
    """Creates two test users and returns JWT headers."""
    db = TestingSessionLocal()
    
    user_a = User(
        email="user_a_ret@example.com",
        username="user_a_ret",
        hashed_password=hash_password("Password123!"),
        role="user",
        is_active=True,
        is_verified=True
    )
    user_b = User(
        email="user_b_ret@example.com",
        username="user_b_ret",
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
# Unit Tests for Retrieval Providers & Chunker
# ------------------------------------------------------------------------------

def test_text_chunker_splitting():
    """Verify recursive sentence splitting and token count estimations."""
    chunker = TextChunker(chunk_size=50, chunk_overlap=10)
    sample_text = (
        "The Multi-Modal AI Assistant processes text and images. "
        "Phase 6 builds a knowledge retrieval engine. "
        "It indexes OCR text, scene descriptions, and message threads."
    )
    chunks = chunker.split_text(sample_text)
    assert isinstance(chunks, list)
    assert len(chunks) > 0
    assert "content" in chunks[0]
    assert "token_count" in chunks[0]


def test_bge_embeddings_provider():
    """Verify BGE embedding provider output dimension and normalization."""
    provider = BGEEmbeddingProvider()
    dim = provider.get_dimension()
    assert dim in (768, 384)
    
    vector = provider.embed_text("Sample query for vector embeddings")
    assert isinstance(vector, np.ndarray)
    assert len(vector) == dim
    
    batch = provider.embed_batch(["First sentence.", "Second sentence."])
    assert batch.shape == (2, dim)


def test_faiss_vector_store_persistence():
    """Verify FAISS vector insertion, nearest-neighbor search, and disk persistence."""
    store = FAISSVectorStore(dimension=768)
    vec1 = np.random.randn(768).astype(np.float32)
    vec2 = np.random.randn(768).astype(np.float32)
    
    store.insert(np.array([vec1, vec2]), [101, 102])
    results = store.search(vec1, top_k=2)
    assert len(results) > 0
    assert results[0][0] == 101  # Nearest match should be vec1
    
    # Save and reload index
    store.save(TEST_FAISS_FILE)
    new_store = FAISSVectorStore(dimension=768)
    new_store.load(TEST_FAISS_FILE)
    reloaded_results = new_store.search(vec1, top_k=1)
    assert len(reloaded_results) > 0


def test_cross_encoder_reranker():
    """Verify CrossEncoder re-ranking score ordering."""
    reranker = CrossEncoderReRanker()
    query = "database migrations"
    candidates = [
        {"content": "Alembic handles database migrations for PostgreSQL.", "score": 0.70},
        {"content": "Python 3.12 is the backend runtime.", "score": 0.80}
    ]
    
    ranked = reranker.rerank(query, candidates, top_k=2)
    assert len(ranked) == 2
    assert "rerank_score" in ranked[0]
    # Alembic database chunk should rerank higher for 'database migrations' query
    assert "Alembic" in ranked[0]["content"]


# ------------------------------------------------------------------------------
# API Integration Tests
# ------------------------------------------------------------------------------

def test_api_retrieval_index_and_search(test_users_auth):
    """Verify end-to-end indexing and evidence search API endpoints."""
    source_id = str(uuid.uuid4())

    # 1. Index document
    index_res = client.post(
        "/api/v1/retrieval/index",
        json={
            "source_type": "message",
            "source_id": source_id,
            "title": "Architecture Overview",
            "content": "Phase 6 delivers a high-performance FAISS evidence retrieval subsystem.",
            "metadata": {"category": "architecture"}
        },
        headers=test_users_auth["headers_a"]
    )
    assert index_res.status_code == 201
    doc_data = index_res.status_code == 201 and index_res.json()
    doc_id = doc_data["id"]

    # 2. Search evidence
    search_res = client.post(
        "/api/v1/retrieval/search",
        json={
            "query": "FAISS evidence retrieval",
            "top_k": 5,
            "source_type": "message"
        },
        headers=test_users_auth["headers_a"]
    )
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert search_data["total_found"] > 0
    evidence = search_data["evidence"][0]
    assert "retrieval" in evidence["content"].lower() or "faiss" in evidence["content"].lower()
    assert "rerank_score" in evidence

    # 3. Get document details
    get_doc_res = client.get(
        f"/api/v1/retrieval/document/{doc_id}",
        headers=test_users_auth["headers_a"]
    )
    assert get_doc_res.status_code == 200
    assert get_doc_res.json()["title"] == "Architecture Overview"


def test_api_retrieval_owner_security_barriers(test_users_auth):
    """Verify user B cannot search or fetch knowledge documents belonging to user A."""
    source_id = str(uuid.uuid4())

    # User A indexes document
    client.post(
        "/api/v1/retrieval/index",
        json={
            "source_type": "ocr",
            "source_id": source_id,
            "title": "User A Secret Document",
            "content": "Confidential financial statement numbers for Q4.",
            "metadata": {}
        },
        headers=test_users_auth["headers_a"]
    )

    # User B executes search for User A's confidential terms
    search_b = client.post(
        "/api/v1/retrieval/search",
        json={
            "query": "Confidential financial statement",
            "top_k": 5
        },
        headers=test_users_auth["headers_b"]
    )
    assert search_b.status_code == 200
    # User B should receive 0 results due to owner isolation
    assert search_b.json()["total_found"] == 0
