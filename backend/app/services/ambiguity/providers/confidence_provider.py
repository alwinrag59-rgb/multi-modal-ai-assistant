from app.services.ambiguity.providers.base import BaseConfidenceProvider

class RuleBasedConfidenceEvaluator(BaseConfidenceProvider):
    """Rule-based component confidence evaluator."""

    def evaluate_confidence(self, reasoning_result: dict, visual_analysis: list[dict], evidence: list[dict]) -> dict:
        """Calculates component confidence scores and weighted overall confidence."""
        # 1. Reasoning Confidence Score
        reasoning_score = float(reasoning_result.get("confidence", 0.85))

        # 2. Retrieval Confidence Score
        if evidence:
            scores = [float(e.get("rerank_score", e.get("score", 0.5))) for e in evidence]
            retrieval_score = sum(scores) / len(scores) if scores else 0.5
        else:
            retrieval_score = 0.40

        # 3. Vision Quality Confidence Score
        if visual_analysis:
            quality_scores = [float(v.get("quality_score", 1.0)) for v in visual_analysis]
            vision_score = sum(quality_scores) / len(quality_scores) if quality_scores else 1.0
        else:
            vision_score = 1.0  # Default 1.0 if no vision input required

        # 4. Overall Weighted Confidence Calculation
        overall = round(0.40 * reasoning_score + 0.35 * retrieval_score + 0.25 * vision_score, 4)
        overall = max(0.0, min(1.0, overall))

        return {
            "overall": overall,
            "components": {
                "reasoning": round(reasoning_score, 4),
                "retrieval": round(retrieval_score, 4),
                "vision": round(vision_score, 4)
            }
        }
