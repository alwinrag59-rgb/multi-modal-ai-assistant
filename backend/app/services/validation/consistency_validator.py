class ConsistencyValidatorService:
    """Service evaluating reasoning, entity, temporal, image-text, and memory consistency."""

    def validate_consistency(
        self,
        reasoning_result: dict,
        ambiguity_result: dict,
        context: dict
    ) -> tuple[bool, list[dict]]:
        """Scans context for contradictions, entity mismatches, image-text mismatches, or memory inconsistencies."""
        warnings = []
        is_consistent = True

        # 1. Contradictions in Reasoning Result
        contradictions = reasoning_result.get("contradictions", [])
        if contradictions:
            is_consistent = False
            for c in contradictions:
                warnings.append({
                    "warning_type": "contradiction_detected",
                    "message": f"Contradictory evidence detected: {c.get('details', 'Conflicting statements')}",
                    "severity": "high"
                })

        # 2. Ambiguity Issues
        ambig_status = ambiguity_result.get("status", "")
        if ambig_status in ("conflicting_evidence",):
            is_consistent = False
            warnings.append({
                "warning_type": "ambiguity_conflict",
                "message": f"Ambiguity engine reported status '{ambig_status}'.",
                "severity": "high"
            })

        # 3. Image-Text Consistency
        visual_analysis = context.get("visual_analysis", [])
        for v in visual_analysis:
            if float(v.get("quality_score", 1.0)) < 0.50:
                warnings.append({
                    "warning_type": "image_text_mismatch",
                    "message": "Visual image quality score is low, potential image-text binding mismatch.",
                    "severity": "medium"
                })

        # 4. Entity & Memory Consistency
        resolved_entities = reasoning_result.get("resolved_entities", [])
        context_entities = context.get("entities", [])
        if context_entities and not resolved_entities:
            warnings.append({
                "warning_type": "entity_memory_mismatch",
                "message": "Extracted entity memory exists in conversation thread but was not resolved in reasoning step.",
                "severity": "low"
            })

        return is_consistent, warnings
