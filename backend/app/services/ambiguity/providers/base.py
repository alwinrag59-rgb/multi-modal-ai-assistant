from abc import ABC, abstractmethod

class BaseConfidenceProvider(ABC):
    """Abstract interface for confidence score evaluation engines."""

    @abstractmethod
    def evaluate_confidence(self, reasoning_result: dict, visual_analysis: list[dict], evidence: list[dict]) -> dict:
        """Returns component scores and overall weighted confidence float."""
        pass


class BaseClarificationProvider(ABC):
    """Abstract interface for clarification question generators."""

    @abstractmethod
    def generate_clarifications(self, issues: list[dict]) -> list[dict]:
        """Generates prioritized clarification questions based on detected issues."""
        pass
