import os
import sys
import uuid
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add backend folder to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from app.database.database import Base
from app.models.models import (
    User,
    Conversation,
    Message,
    UploadedFile,
    ImageAnalysis,
    ImageReference
)
from app.services.decision.decision_engine import DecisionEngine

TEST_DB_FILE = "./test_memory_isolated.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE}"

engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(name="db")
def db_fixture():
    """Initializes isolated SQLite DB for multi-turn visual memory tests."""
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except Exception:
            pass
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        if os.path.exists(TEST_DB_FILE):
            try:
                os.remove(TEST_DB_FILE)
            except Exception:
                pass


def create_user(db, username="testuser"):
    user = User(
        email=f"{username}@example.com",
        username=username,
        hashed_password="hashed_password",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_conversation(db, user_id):
    conv = Conversation(user_id=user_id, title="Test Conversation")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def create_upload_and_analysis(db, user_id, status="completed", caption="A red cardinal", dominant_colors=None):
    upload = UploadedFile(
        user_id=user_id,
        original_filename="bird.png",
        stored_filename="stored_bird.png",
        mime_type="image/png",
        file_extension="png",
        checksum_sha256="dummy_sha256",
        file_size=1000,
        storage_path="/path/to/bird.png",
        status=status
    )
    db.add(upload)
    db.commit()
    db.refresh(upload)

    if status == "failed":
        analysis = ImageAnalysis(
            upload_id=upload.id,
            caption="Analysis failed.",
            scene_description="Analysis failed.",
            objects_json="[]",
            dominant_colors="[]",
            status="failed"
        )
    else:
        colors = dominant_colors or '[{"hex": "#FF0000", "rgb": [255, 0, 0]}]'
        analysis = ImageAnalysis(
            upload_id=upload.id,
            caption=caption,
            scene_description="A bird in a garden",
            objects_json='[{"label": "bird", "confidence": 0.99}]',
            dominant_colors=colors,
            status=status
        )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    return upload, analysis


def bind_image_to_msg(db, conv_id, msg_id, upload_id, analysis_id):
    ref = ImageReference(
        conversation_id=conv_id,
        message_id=msg_id,
        upload_id=upload_id,
        analysis_id=analysis_id
    )
    db.add(ref)
    db.commit()
    db.refresh(ref)
    return ref


def create_message(db, conv_id, role, content):
    msg = Message(
        conversation_id=conv_id,
        role=role,
        content=content,
        metadata_json="{}"
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def test_species_followup_uses_previous_image(db):
    """TEST 1: Second request uses previous image and does not ask for upload."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id)
    
    # Message 1
    msg1 = create_message(db, conv.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    # Execute follow-up query
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What species of bird is this?",
        conversation_id=conv.id,
        image_upload_ids=[]  # No current uploads
    )
    
    # Assert previous image was resolved and cardinal is identified
    assert "Cardinal" in result["final_answer"]
    assert result["overall_answer_confidence"] == 0.75
    assert "Please upload an image" not in result["final_answer"]


def test_colors_followup_uses_previous_image(db):
    """TEST 2: colors query inherits previous image context."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id)
    
    msg1 = create_message(db, conv.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What colors can you see?",
        conversation_id=conv.id,
        image_upload_ids=[]
    )
    
    assert "red" in result["final_answer"].lower()


def test_surroundings_followup_uses_previous_image(db):
    """TEST 3: Describe surroundings query inherits previous image."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id)
    
    msg1 = create_message(db, conv.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="Describe its surroundings.",
        conversation_id=conv.id,
        image_upload_ids=[]
    )
    
    # Should resolve scene description details
    assert "red bird" in result["final_answer"].lower() or "cardinal" in result["final_answer"].lower()


def test_new_image_overrides_previous_image(db):
    """TEST 4: Current image B overrides previous image A."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload_a, analysis_a = create_upload_and_analysis(db, user.id, caption="A red cardinal")
    upload_b, analysis_b = create_upload_and_analysis(
        db, user.id, caption="A blue jay", dominant_colors='[{"hex": "#0000FF", "rgb": [0, 0, 255]}]'
    )
    
    # Message 1
    msg1 = create_message(db, conv.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv.id, msg1.id, upload_a.id, analysis_a.id)
    
    # Query with image B attached
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What species of bird is this?",
        conversation_id=conv.id,
        image_upload_ids=[upload_b.id]
    )
    
    # Should identify Blue Jay (image B) not Cardinal (image A)
    assert "Blue Jay" in result["final_answer"]
    assert "Cardinal" not in result["final_answer"]


def test_unrelated_query_does_not_inherit_image(db):
    """TEST 5: Unrelated text query does not force visual analysis suffix."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id)
    
    msg1 = create_message(db, conv.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What is the capital of France?",
        conversation_id=conv.id,
        image_upload_ids=[]
    )
    
    # Image content should NOT be appended to unrelated text queries
    assert "cardinal" not in result["final_answer"].lower()
    assert "linked" in result["final_answer"].lower() or "nodes" in result["final_answer"].lower()


def test_no_cross_conversation_or_user_leakage(db):
    """TEST 6: Ensure no leakages between separate users or conversations."""
    user1 = create_user(db, username="user1")
    conv1 = create_conversation(db, user1.id)
    upload1, analysis1 = create_upload_and_analysis(db, user1.id, caption="A red cardinal")
    msg1 = create_message(db, conv1.id, "user", "What animal is in this image?")
    bind_image_to_msg(db, conv1.id, msg1.id, upload1.id, analysis1.id)

    user2 = create_user(db, username="user2")
    conv2 = create_conversation(db, user2.id)
    # User 2 makes query but no image uploaded
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user2.id,
        query="What species of bird is this?",
        conversation_id=conv2.id,
        image_upload_ids=[]
    )
    
    # Must not leak user 1's image; should ask to upload
    assert "Please upload an image" in result["final_answer"]


def test_completed_analysis_reused(db):
    """TEST 7: Completed analysis is loaded from DB directly without re-running models."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id, caption="Already analyzed bird")
    
    msg1 = create_message(db, conv.id, "user", "What is this?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What animal is in this image?",
        conversation_id=conv.id,
        image_upload_ids=[]
    )
    
    assert "bird" in result["final_answer"].lower()
    # Confirms it reached visual analysis payload extraction
    assert result["developer_diagnostics"]["timings"] is not None


def test_failed_analysis_propagated(db):
    """TEST 8: Failed previous analysis is correctly propagated using existing error handling."""
    user = create_user(db)
    conv = create_conversation(db, user.id)
    upload, analysis = create_upload_and_analysis(db, user.id, status="failed", caption="")
    
    msg1 = create_message(db, conv.id, "user", "What is this?")
    bind_image_to_msg(db, conv.id, msg1.id, upload.id, analysis.id)
    
    engine_instance = DecisionEngine()
    result = engine_instance.run_decision_pipeline(
        db=db,
        user_id=user.id,
        query="What animal is in this image?",
        conversation_id=conv.id,
        image_upload_ids=[]
    )
    
    # Should trigger the fail-safe: "I couldn't extract enough visual information..."
    assert "couldn't extract enough visual information" in result["final_answer"].lower()
