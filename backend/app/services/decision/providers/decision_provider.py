from app.services.decision.providers.base import BaseDecisionProvider

class RuleBasedDecisionProvider(BaseDecisionProvider):
    """Rule-based decision provider evaluating intent and assigning workflow decision categories."""

    def evaluate_decision(self, execution_context) -> tuple[str, list[dict]]:
        """Evaluates execution context and assigns workflow decision category."""
        logs = []

        val_res = execution_context.validation_result or {}
        ambig_res = execution_context.ambiguity_result or {}
        val_status = val_res.get("status", "")
        ambig_status = ambig_res.get("status", "")

        # 1. Check for Response Block
        if val_status == "BLOCKED":
            logs.append({
                "rule_triggered": "rule_block_validation_conflict",
                "log_message": f"Validation status '{val_status}' triggered BLOCK_RESPONSE decision."
            })
            return "BLOCK_RESPONSE", logs

        # 2. Check for Clarification Request
        if ambig_status in ("needs_clarification", "low_confidence"):
            logs.append({
                "rule_triggered": "rule_ask_clarification",
                "log_message": f"Ambiguity status '{ambig_status}' triggered ASK_CLARIFICATION decision."
            })
            return "ASK_CLARIFICATION", logs

        # 3. Check Image Payload Execution
        if execution_context.image_upload_ids:
            logs.append({
                "rule_triggered": "rule_image_analysis",
                "log_message": f"Detected {len(execution_context.image_upload_ids)} image payload(s). Decision: RUN_IMAGE_ANALYSIS."
            })
            return "RUN_IMAGE_ANALYSIS", logs

        # 4. Check Multi-Hop Reasoning
        if execution_context.reasoning_result and len(execution_context.reasoning_result.get("reasoning_steps", [])) > 2:
            logs.append({
                "rule_triggered": "rule_multi_hop_reasoning",
                "log_message": "Multi-hop reasoning steps detected. Decision: RUN_REASONING."
            })
            return "RUN_REASONING", logs

        # 5. Check Knowledge Retrieval
        if execution_context.evidence:
            logs.append({
                "rule_triggered": "rule_retrieval_evidence",
                "log_message": f"Retrieved {len(execution_context.evidence)} knowledge evidence objects. Decision: RUN_RETRIEVAL."
            })
            return "RUN_RETRIEVAL", logs

        # 6. Default Direct Response
        logs.append({
            "rule_triggered": "rule_direct_response",
            "log_message": "High confidence query with verified context. Decision: DIRECT_RESPONSE."
        })
        return "DIRECT_RESPONSE", logs
