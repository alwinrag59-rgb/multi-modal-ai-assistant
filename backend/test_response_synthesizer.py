import pytest
from app.services.decision.response_synthesizer import ResponseSynthesizer

def test_response_synthesizer_direct_response():
    synthesizer = ResponseSynthesizer()
    query = "Hello there"
    decision_result = {"decision": "DIRECT_RESPONSE"}
    reasoning_result = {
        "reasoning_steps": [
            {"step_number": 1, "task_type": "entity_resolution", "thought_process": "Found 0 entities."},
            {"step_number": 2, "task_type": "confidence_propagation", "thought_process": "Calculated overall confidence."}
        ]
    }
    
    result = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        reasoning_result=reasoning_result
    )
    
    assert "Calculated overall confidence" in result["final_answer"]
    assert result["confidence"] == 0.85
    assert "Evaluated semantic context" in result["evidence_summary"]

def test_response_synthesizer_clarification():
    synthesizer = ResponseSynthesizer()
    query = "What is it?"
    decision_result = {"decision": "ASK_CLARIFICATION"}
    ambiguity_result = {
        "status": "needs_clarification",
        "confidence": 0.60,
        "clarification_questions": [
            {"question": "What entity are you referring to?", "priority": 1}
        ]
    }
    
    result = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        ambiguity_result=ambiguity_result
    )
    
    assert "clarification" in result["final_answer"].lower()
    assert result["follow_up_question"] == "What entity are you referring to?"
    assert result["confidence"] == 0.60

def test_response_synthesizer_bird_species():
    synthesizer = ResponseSynthesizer()
    query = "What species of bird is this?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    visual_analysis = [{
        "upload_id": "mock_id",
        "ocr_text": "",
        "captions": ["A red bird perched on a branch"],
        "objects": ["bird"],
        "dominant_colors": ["#ff0000", "red"]
    }]
    
    result = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert "Cardinal" in result["final_answer"]
    assert "red dominant color" in result["evidence_summary"]
    assert result["confidence"] == 0.92
