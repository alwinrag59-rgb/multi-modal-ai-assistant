from abc import ABC, abstractmethod

class BaseValidationProvider(ABC):
    """Abstract interface for response validation provider implementations."""

    @abstractmethod
    def validate_response(
        self,
        reasoning_result: dict,
        ambiguity_result: dict,
        evidence: list[dict],
        context: dict
    ) -> dict:
        """Evaluates candidate response validity, claims, citations, warnings, and overall confidence."""
        pass
