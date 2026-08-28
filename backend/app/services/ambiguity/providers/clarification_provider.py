from app.services.ambiguity.providers.base import BaseClarificationProvider

class RuleBasedClarificationEngine(BaseClarificationProvider):
    """Rule-based clarification question generator."""

    def generate_clarifications(self, issues: list[dict]) -> list[dict]:
        """Generates prioritized clarification questions based on detected ambiguity issues."""
        questions = []
        priority = 1

        for issue in issues:
            itype = issue.get("type", "")
            if itype == "low_image_quality":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "Can you upload a higher-resolution image with better lighting?"
                })
                priority += 1
            elif itype == "incomplete_ocr":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "The text in the image appears unreadable or incomplete. Could you provide a clearer photo of the text?"
                })
                priority += 1
            elif itype == "conflicting_evidence":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "We detected contradictory information between saved sources. Which detail is correct?"
                })
                priority += 1
            elif itype == "multiple_entities":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "Your query matches multiple entities. Which specific item or project are you referring to?"
                })
                priority += 1
            elif itype == "ambiguous_pronoun":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "Can you specify who or what you are referring to in your prompt?"
                })
                priority += 1
            elif itype == "missing_evidence":
                questions.append({
                    "priority": priority,
                    "issue_type": itype,
                    "question": "No matching knowledge documents were found. Can you provide more background context?"
                })
                priority += 1

        if not questions and issues:
            questions.append({
                "priority": 1,
                "issue_type": "general_ambiguity",
                "question": "Can you provide additional context to help answer your request accurately?"
            })

        return questions
