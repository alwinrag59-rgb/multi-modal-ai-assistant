class EvidenceValidatorService:
    """Service evaluating evidence availability, coverage ratio, and duplicate evidence detection."""

    def validate_evidence(self, evidence: list[dict], reasoning_steps: list[dict], visual_analysis: list[dict] = None) -> tuple[dict, list[dict]]:
        """Evaluates evidence availability, coverage ratio, and generates warnings for missing/duplicate evidence."""
        warnings = []
        
        has_visual = False
        if visual_analysis:
            for v in visual_analysis:
                caption = (v.get("captions", [""])[0] if v.get("captions") else v.get("caption", "") or "").strip()
                scene_desc = (v.get("scene_description", "") or "").strip()
                ocr = (v.get("ocr_text", "") or "").strip()
                objects = v.get("objects", []) or []
                
                if caption or scene_desc or ocr or objects:
                    has_visual = True
                    break

        if not evidence and not has_visual:
            return {
                "available": False,
                "count": 0,
                "coverage_ratio": 0.0,
                "has_duplicates": False
            }, [{
                "warning_type": "missing_evidence",
                "message": "No supporting evidence objects were retrieved.",
                "severity": "high"
            }]

        # Check duplicate evidence chunks
        seen_ids = set()
        has_duplicates = False
        for e in evidence:
            eid = e.get("chunk_id", e.get("id"))
            if eid in seen_ids:
                has_duplicates = True
                warnings.append({
                    "warning_type": "duplicate_evidence",
                    "message": f"Duplicate evidence item detected (ID: {eid}).",
                    "severity": "low"
                })
            elif eid:
                seen_ids.add(eid)

        # Calculate coverage ratio against reasoning steps
        total_steps = len(reasoning_steps)
        supported_steps = sum(1 for step in reasoning_steps if step.get("confidence", 0.0) >= 0.70)
        coverage_ratio = round(supported_steps / total_steps, 4) if total_steps > 0 else 1.0

        if coverage_ratio < 0.50:
            warnings.append({
                "warning_type": "low_evidence_coverage",
                "message": f"Low evidence coverage ratio: {coverage_ratio * 100:.1f}%.",
                "severity": "medium"
            })

        return {
            "available": True,
            "count": len(evidence) + (1 if has_visual else 0),
            "coverage_ratio": coverage_ratio,
            "has_duplicates": has_duplicates
        }, warnings
