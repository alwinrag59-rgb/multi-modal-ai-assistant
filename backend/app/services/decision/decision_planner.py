from app.services.decision.execution_context import ExecutionContext

class DecisionPlanner:
    """Evaluates query intent and plans necessary subsystem pipeline steps."""

    def plan_pipeline(self, context: ExecutionContext) -> list[str]:
        """Determines ordered subsystem steps required to fulfill user request."""
        q_lower = context.query_text.lower()
        
        # 1. Determine query intent category
        if "species" in q_lower or "kind of bird" in q_lower or "what bird" in q_lower or "type of bird" in q_lower:
            context.intent = "SPECIES_IDENTIFICATION"
        elif any(k in q_lower for k in ["how many", "count"]):
            context.intent = "COUNTING"
        elif any(k in q_lower for k in ["text", "written", "read", "words", "say", "paper"]):
            context.intent = "OCR"
        elif any(k in q_lower for k in ["describe", "surroundings", "background", "scene", "look like"]):
            context.intent = "SCENE_DESCRIPTION"
        elif any(k in q_lower for k in ["what is in", "what objects", "what is this", "visible", "detect", "what animal", "what object"]):
            context.intent = "OBJECT_DETECTION"
        elif "color" in q_lower:
            context.intent = "OBJECT_DESCRIPTION"
        elif any(k in q_lower for k in ["compare", "difference"]):
            context.intent = "IMAGE_COMPARISON"
        else:
            context.intent = "GENERAL_IMAGE_QA"

        pipeline = []

        # 2. Conversation Context Memory Step
        if context.conversation_id:
            pipeline.append("memory")

        # 3. Image Analysis Step
        if context.image_upload_ids:
            pipeline.append("image_analysis")

        # 4. Knowledge Retrieval Step
        # Skip retrieval for basic visual actions (description, objects, colors, OCR, counting)
        # when an image is attached. Text-only queries always run retrieval for information-seeking.
        if not context.image_upload_ids:
            pipeline.append("retrieval")
        elif context.intent in ("SPECIES_IDENTIFICATION", "GENERAL_IMAGE_QA"):
            pipeline.append("retrieval")

        # 5. Multi-Step Reasoning Step
        pipeline.append("reasoning")

        # 6. Ambiguity Evaluation Step
        pipeline.append("ambiguity")

        # 7. Response Validation Step
        pipeline.append("validation")

        return pipeline
