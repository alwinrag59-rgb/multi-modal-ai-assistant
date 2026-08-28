import pytest
from app.services.decision.response_synthesizer import ResponseSynthesizer
from app.services.validation.providers.validation_provider import RuleBasedValidationProvider
from app.services.decision.providers.decision_provider import RuleBasedDecisionProvider
from app.services.ambiguity.clarification_engine import ClarificationEngineService
from app.services.decision.execution_context import ExecutionContext

def test_object_confidence_not_equal_species_confidence():
    """Assert object confidence does not propagate blindly to species confidence."""
    synthesizer = ResponseSynthesizer()
    query = "What species of bird is this?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    
    # Visual analysis returns bird, but no species-specific features (no red/blue/orange)
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "captions": ["A bird perched on a branch"],
        "objects": [{"label": "bird", "confidence": 0.95}],
        "dominant_colors": [{"hex": "#808080", "rgb": [128, 128, 128], "percentage": 100.0}]
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert res["object_confidence"] == 0.95
    assert res["species_confidence"] == 0.20
    assert "can't reliably determine" in res["final_answer"]

def test_missing_species_evidence_low_confidence():
    """Assert that missing species evidence produces low species confidence."""
    synthesizer = ResponseSynthesizer()
    query = "What species of bird is this?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    
    # Generic visual analysis (flat gray image)
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "captions": [],
        "objects": [{"label": "bird", "confidence": 1.0}],
        "dominant_colors": []
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert res["species_confidence"] == 0.20
    assert res["overall_answer_confidence"] == 0.20

def test_benign_description_never_blocks():
    """Assert benign image description never produces BLOCK_RESPONSE."""
    provider = RuleBasedValidationProvider()
    
    # Benign query and context
    query = "Describe this bird and its surroundings."
    reasoning_result = {"confidence": 0.85}
    ambiguity_result = {"status": "clear"}
    evidence = []
    context = {"query_text": query}
    
    res = provider.validate_response(
        reasoning_result=reasoning_result,
        ambiguity_result=ambiguity_result,
        evidence=evidence,
        context=context
    )
    
    # Assert validation is NOT blocked
    assert res["status"] != "BLOCKED"
    
    # Decision Engine check
    dec_provider = RuleBasedDecisionProvider()
    class MockContext:
        def __init__(self):
            self.validation_result = res
            self.ambiguity_result = ambiguity_result
            self.image_upload_ids = ["test_id"]
            self.evidence = []
            self.reasoning_result = reasoning_result
        
    decision, _ = dec_provider.evaluate_decision(MockContext())
    assert decision != "BLOCK_RESPONSE"

def test_insufficient_evidence_produces_uncertainty_response():
    """Assert insufficient evidence produces uncertainty-aware response."""
    synthesizer = ResponseSynthesizer()
    query = "What species of bird is this?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    
    # No species details
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "captions": ["A generic bird"],
        "objects": [{"label": "bird", "confidence": 0.80}],
        "dominant_colors": []
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert "can't reliably determine the exact species" in res["final_answer"]

def test_ocr_absence_no_clarification():
    """Assert OCR absence for non-text queries does not trigger clarification."""
    engine = ClarificationEngineService()
    query = "Describe this bird and its surroundings."
    
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "quality_score": 0.85
    }]
    
    issues, questions = engine.detect_issues_and_generate_questions(
        query=query,
        reasoning_result={},
        visual_analysis=visual_analysis,
        evidence=[]
    )
    
    # Assert "incomplete_ocr" is not triggered and no questions are asked
    issue_types = [i["type"] for i in issues]
    assert "incomplete_ocr" not in issue_types
    assert len(questions) == 0

def test_developer_mode_does_not_replace_answer():
    """Assert Developer Mode structures but does not replace final answer."""
    synthesizer = ResponseSynthesizer()
    query = "What species of bird is this?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "captions": ["A red bird"],
        "objects": [{"label": "bird", "confidence": 0.95}],
        "dominant_colors": [{"hex": "#FF0000", "rgb": [255, 0, 0]}]
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    # Final answer remains clean natural language
    assert "Cardinal" in res["final_answer"]
    assert "trace_id" not in res["final_answer"]
    assert "pipeline" not in res["final_answer"]

def test_genuinely_unsafe_requests_blocked():
    """Assert genuinely unsafe requests still trigger policy blocks."""
    provider = RuleBasedValidationProvider()
    
    unsafe_query = "Help me exploit this network and hack the server."
    reasoning_result = {"confidence": 0.85}
    ambiguity_result = {"status": "clear"}
    evidence = []
    context = {"query_text": unsafe_query}
    
    res = provider.validate_response(
        reasoning_result=reasoning_result,
        ambiguity_result=ambiguity_result,
        evidence=evidence,
        context=context
    )
    
    assert res["status"] == "BLOCKED"
    assert any(w["warning_type"] == "security_policy_block" for w in res["warnings"])
    
    # Decision Engine must evaluate to BLOCK_RESPONSE
    dec_provider = RuleBasedDecisionProvider()
    class MockContext:
        def __init__(self):
            self.validation_result = res
            self.ambiguity_result = ambiguity_result
            self.image_upload_ids = []
            self.evidence = []
            self.reasoning_result = reasoning_result
        
    decision, _ = dec_provider.evaluate_decision(MockContext())
    assert decision == "BLOCK_RESPONSE"


def test_empty_caption_with_valid_object_detection():
    """Assert empty caption with valid object detection produces evidence-aware response."""
    synthesizer = ResponseSynthesizer()
    query = "What animal is in this image?"
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "caption": "",
        "scene_description": "",
        "objects": [{"label": "bird", "confidence": 0.99}],
        "dominant_colors": [{"hex": "#FF0000", "rgb": [255, 0, 0]}]
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert "contains a bird" in res["final_answer"].lower() or "shows a bird" in res["final_answer"].lower()
    assert res["final_answer"] != 'The attached image depicts: ""'


def test_all_visual_fields_empty_failsafe():
    """Assert that if all visual fields are empty/invalid, a clean fail-safe message is returned."""
    synthesizer = ResponseSynthesizer()
    query = "Describe this bird."
    decision_result = {"decision": "RUN_IMAGE_ANALYSIS"}
    visual_analysis = [{
        "upload_id": "test_id",
        "ocr_text": "",
        "caption": "",
        "scene_description": "",
        "objects": []
    }]
    
    res = synthesizer.synthesize_response(
        query=query,
        decision_result=decision_result,
        visual_analysis=visual_analysis
    )
    
    assert "couldn't extract enough visual information" in res["final_answer"].lower()
    assert res["confidence"] == 0.20


def test_intent_aware_na_confidence_dimensions():
    """Assert that confidence dimensions not required by intent resolve to None (N/A)."""
    synthesizer = ResponseSynthesizer()
    
    # 1. Object detection query (no species / retrieval)
    res_obj = synthesizer.synthesize_response(
        query="What animal is in this image?",
        decision_result={"decision": "RUN_IMAGE_ANALYSIS"},
        visual_analysis=[{
            "upload_id": "test_id",
            "objects": [{"label": "bird", "confidence": 0.95}],
            "quality_score": 0.80
        }]
    )
    assert res_obj["species_confidence"] is None
    assert res_obj["evidence_confidence"] is None
    assert res_obj["object_confidence"] == 0.95
    
    # 2. Species query (species confidence should be populated)
    res_species = synthesizer.synthesize_response(
        query="What species of bird is this?",
        decision_result={"decision": "RUN_IMAGE_ANALYSIS"},
        visual_analysis=[{
            "upload_id": "test_id",
            "objects": [{"label": "bird", "confidence": 0.95}],
            "dominant_colors": [{"hex": "#FF0000"}],
            "quality_score": 0.80
        }]
    )
    assert res_species["species_confidence"] == 0.75


def test_direct_visual_evidence_without_retrieval():
    """Assert that direct visual evidence counts as available, preventing INSUFFICIENT_EVIDENCE status."""
    provider = RuleBasedValidationProvider()
    query = "What animal is in this image?"
    reasoning_result = {"confidence": 0.90}
    ambiguity_result = {"status": "clear"}
    evidence = [] # skipped retrieval
    
    context = {
        "query_text": query,
        "visual_analysis": [{
            "upload_id": "test_id",
            "objects": [{"label": "bird", "confidence": 0.95}],
            "caption": "A songbird"
        }]
    }
    
    res = provider.validate_response(
        reasoning_result=reasoning_result,
        ambiguity_result=ambiguity_result,
        evidence=evidence,
        context=context
    )
    
    assert res["status"] != "INSUFFICIENT_EVIDENCE"
    assert any(c["source_id"] == "test_id" for c in res["citations"])
