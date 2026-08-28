from abc import ABC, abstractmethod

class BaseLLMProvider(ABC):
    """Abstract interface for LLM providers (Gemini, OpenAI, Anthropic, Qwen, Llama)."""

    @abstractmethod
    def generate_reasoning_step(self, task_type: str, context: dict) -> dict:
        """Generates a structured reasoning step for a specific task_type."""
        pass


class BaseReasoningProvider(ABC):
    """Abstract interface for multi-step reasoning engines."""

    @abstractmethod
    def execute_reasoning(self, context: dict) -> dict:
        """Executes multi-step reasoning pipeline and returns structured JSON result."""
        pass
