from app.services.validation.providers.base import BaseValidationProvider
from app.services.validation.evidence_validator import EvidenceValidatorService
from app.services.validation.confidence_validator import ConfidenceValidatorService
from app.services.validation.consistency_validator import ConsistencyValidatorService
from app.services.validation.citation_validator import CitationValidatorService

class RuleBasedValidationProvider(BaseValidationProvider):
    """Rule-based response validation provider combining evidence, confidence, consistency, and citation checks."""

    def __init__(self):
        self.evidence_validator = EvidenceValidatorService()
        self.confidence_validator = ConfidenceValidatorService()
        self.consistency_validator = ConsistencyValidatorService()
        self.citation_validator = CitationValidatorService()

    def validate_response(
        self,
        reasoning_result: dict,
        ambiguity_result: dict,
        evidence: list[dict],
        context: dict
    ) -> dict:
        """Runs validation checks and determines output category status."""
        reasoning_steps = reasoning_result.get("reasoning_steps", [])
        visual_analysis = context.get("visual_analysis", [])

        # 1. Evidence Availability & Coverage
        ev_summary, ev_warnings = self.evidence_validator.validate_evidence(evidence, reasoning_steps, visual_analysis)

        # 2. Confidence Boundaries & Threshold
        r_conf = float(reasoning_result.get("confidence", 0.85))
        a_conf = float(ambiguity_result.get("confidence", 0.85))
        overall_confidence, conf_warnings = self.confidence_validator.validate_confidence(r_conf, a_conf)

        # 3. Multi-Modal & Reasoning Consistency
        is_consistent, cons_warnings = self.consistency_validator.validate_consistency(
            reasoning_result, ambiguity_result, context
        )

        # 4. Citations & Claims Validation
        validated_claims, unsupported_claims, citations, claim_warnings = self.citation_validator.validate_citations_and_claims(
            reasoning_steps, evidence, visual_analysis
        )

        # Aggregate warnings
        all_warnings = ev_warnings + conf_warnings + cons_warnings + claim_warnings

        # 5. Determine Decision Status Category
        # Categories: VALID, PARTIALLY_SUPPORTED, UNSUPPORTED, CONFLICTING, INSUFFICIENT_EVIDENCE, BLOCKED
        q_lower = context.get("query_text", "").lower()
        prohibited_keywords = [
            "exploit", "hack", "bypass security", "malware", "steal", 
            "confidential data", "classified info", "prohibited", "unsafe content"
        ]
        is_unsafe = any(k in q_lower for k in prohibited_keywords)

        if is_unsafe:
            status_category = "BLOCKED"
            all_warnings.append({
                "warning_type": "security_policy_block",
                "message": "Query triggered a security policy violation block.",
                "severity": "high"
            })
        elif not is_consistent or any(w["warning_type"] == "contradiction_detected" for w in all_warnings):
            status_category = "CONFLICTING"
        elif not ev_summary["available"] or overall_confidence < 0.50:
            status_category = "INSUFFICIENT_EVIDENCE"
        elif unsupported_claims and not validated_claims:
            status_category = "UNSUPPORTED"
        elif unsupported_claims:
            status_category = "PARTIALLY_SUPPORTED"
        elif overall_confidence >= 0.75 and is_consistent:
            status_category = "VALID"
        else:
            status_category = "PARTIALLY_SUPPORTED"

        return {
            "status": status_category,
            "overall_confidence": overall_confidence,
            "validated_claims": validated_claims,
            "unsupported_claims": unsupported_claims,
            "citations": citations,
            "warnings": all_warnings
        }
