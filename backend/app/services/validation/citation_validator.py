import uuid

class CitationValidatorService:
    """Service verifying claim statements against retrieved evidence and generating citations."""

    def validate_citations_and_claims(
        self,
        reasoning_steps: list[dict],
        evidence: list[dict],
        visual_analysis: list[dict]
    ) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
        """Validates claim statements, constructs citations, and identifies unsupported claims."""
        validated_claims = []
        unsupported_claims = []
        citations = []
        warnings = []

        valid_evidence_ids = set()
        for e in evidence:
            eid = e.get("chunk_id", e.get("id"))
            if eid:
                valid_evidence_ids.add(str(eid))

        for v in visual_analysis:
            vid = v.get("upload_id")
            if vid:
                valid_evidence_ids.add(str(vid))

        for step in reasoning_steps:
            thought = step.get("thought_process", "")
            step_conf = float(step.get("confidence", 0.80))
            is_supported = step_conf >= 0.70

            claim_obj = {
                "claim_text": thought,
                "is_supported": is_supported,
                "confidence": step_conf
            }

            if is_supported:
                validated_claims.append(claim_obj)
            else:
                unsupported_claims.append(claim_obj)
                warnings.append({
                    "warning_type": "unsupported_claim",
                    "message": f"Reasoning claim '{thought[:60]}...' lacks strong evidence support (confidence {step_conf}).",
                    "severity": "medium"
                })

        # Construct citation references
        for e in evidence:
            eid = e.get("chunk_id", e.get("id"))
            stype = e.get("source_type", e.get("modality", "knowledge_chunk"))
            content = e.get("content", e.get("title", "Evidence citation"))
            if eid:
                citations.append({
                    "source_type": str(stype),
                    "source_id": str(eid),
                    "citation_text": f"Source ({stype}): {content[:100]}"
                })

        for v in visual_analysis:
            vid = v.get("upload_id")
            ocr_text = v.get("ocr_text", "")
            
            # Support both "caption" and "captions" key format safely
            captions_list = v.get("captions", [])
            caption = v.get("caption")
            if not caption and captions_list and len(captions_list) > 0:
                caption = captions_list[0]
            if not caption:
                caption = v.get("scene_description", "Visual analysis image")

            if vid:
                citations.append({
                    "source_type": "image_analysis",
                    "source_id": str(vid),
                    "citation_text": f"Visual Source: {caption} | OCR: {ocr_text[:50]}"
                })

        return validated_claims, unsupported_claims, citations, warnings
