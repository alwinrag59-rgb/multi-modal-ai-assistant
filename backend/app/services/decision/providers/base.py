from abc import ABC, abstractmethod

class BaseDecisionProvider(ABC):
    """Abstract interface for workflow decision provider implementations."""

    @abstractmethod
    def evaluate_decision(self, execution_context) -> tuple[str, list[dict]]:
        """Evaluates execution context and returns decision category string and triggered rules log list."""
        pass


class BaseWorkflowProvider(ABC):
    """Abstract interface for workflow orchestrator provider implementations."""

    @abstractmethod
    def execute_workflow(self, execution_context, planned_pipeline: list[str]) -> list[dict]:
        """Executes planned pipeline steps and records step duration metrics."""
        pass
