class ConfidenceValidatorService:
    """Service validating confidence score boundaries and threshold requirements."""

    def validate_confidence(self, reasoning_confidence: float, ambiguity_confidence: float) -> tuple[float, list[dict]]:
        """Calculates overall confidence and evaluates threshold warnings."""
        warnings = []
        
        # Bounded confidence calculation
        r_conf = max(0.0, min(1.0, float(reasoning_confidence)))
        a_conf = max(0.0, min(1.0, float(ambiguity_confidence)))
        
        overall = round(0.60 * r_conf + 0.40 * a_conf, 4)

        if overall < 0.50:
            warnings.append({
                "warning_type": "low_overall_confidence",
                "message": f"Overall confidence score ({overall}) is below the minimum threshold (0.50).",
                "severity": "high"
            })
        elif overall < 0.75:
            warnings.append({
                "warning_type": "moderate_confidence",
                "message": f"Overall confidence score ({overall}) is moderate.",
                "severity": "medium"
            })

        return overall, warnings
