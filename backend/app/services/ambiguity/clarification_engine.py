from app.services.ambiguity.providers.clarification_provider import RuleBasedClarificationEngine

class ClarificationEngineService:
    """Service evaluating ambiguity issue triggers and generating prioritized clarification questions."""

    def __init__(self):
        self.provider = RuleBasedClarificationEngine()

    def detect_issues_and_generate_questions(
        self,
        query: str,
        reasoning_result: dict,
        visual_analysis: list[dict],
        evidence: list[dict]
    ) -> tuple[list[dict], list[dict]]:
        """Scans context for ambiguity triggers and generates clarification questions."""
        issues = []
        q_lower = query.lower()

        # 1. Low Image Quality / Incomplete OCR
        text_query_keywords = ["read", "invoice", "text", "write", "written", "say", "words", "document", "letter", "page", "paper", "number", "total", "amount", "due"]
        is_text_seeking_query = any(k in q_lower for k in text_query_keywords)
        if any(p in q_lower for p in ["is there", "any text", "contain text", "detect text", "visible text"]):
            is_text_seeking_query = False

        for v in visual_analysis:
            q_score = float(v.get("quality_score", 1.0))
            ocr_txt = v.get("ocr_text", "")
            if q_score < 0.50:
                issues.append({"type": "low_image_quality", "severity": "high"})
            if is_text_seeking_query and len(ocr_txt.strip()) < 5:
                issues.append({"type": "incomplete_ocr", "severity": "medium"})

        # 2. Conflicting Evidence
        contradictions = reasoning_result.get("contradictions", [])
        if contradictions:
            issues.append({"type": "conflicting_evidence", "severity": "high"})

        # 3. Multiple Matching Entities / Ambiguous Pronouns
        resolved_entities = reasoning_result.get("resolved_entities", [])
        if len(resolved_entities) > 1:
            issues.append({"type": "multiple_entities", "severity": "medium"})

        pronouns = ["this", "that", "they", "them", "it"]
        words = q_lower.split()
        if any(p in words for p in pronouns) and not resolved_entities and not visual_analysis:
            issues.append({"type": "ambiguous_pronoun", "severity": "medium"})

        # 4. Missing Evidence
        if not evidence and not visual_analysis:
            issues.append({"type": "missing_evidence", "severity": "high"})

        questions = self.provider.generate_clarifications(issues)
        return issues, questions
