from abc import ABC, abstractmethod
from aegisedge.core.models import AgentResult, InferenceRequest, NodeEvaluation

class Agent(ABC):
    name: str

    @abstractmethod
    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest) -> AgentResult:
        raise NotImplementedError

    def ok(self, score: float, message: str) -> AgentResult:
        return AgentResult(self.name, max(0, min(1, score)), "ok", message)

    def warn(self, score: float, message: str) -> AgentResult:
        return AgentResult(self.name, max(0, min(1, score)), "warning", message)

    def fail(self, score: float, message: str) -> AgentResult:
        return AgentResult(self.name, max(0, min(1, score)), "fail", message)
