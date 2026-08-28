from app.services.ambiguity.providers.confidence_provider import RuleBasedConfidenceEvaluator

class ConfidenceEvaluatorService:
    """Service evaluating component confidence scores and overall pipeline confidence."""

    def __init__(self):
        self.provider = RuleBasedConfidenceEvaluator()

    def evaluate(self, reasoning_result: dict, visual_analysis: list[dict], evidence: list[dict]) -> dict:
        """Evaluates overall confidence score and component score breakdown."""
        return self.provider.evaluate_confidence(reasoning_result, visual_analysis, evidence)
