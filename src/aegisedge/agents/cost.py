from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import inverse_score


class CostAgent(Agent):
    name = "cost"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        score = inverse_score(evaluation.cost_per_1k, request.max_cost_per_1k)
        msg = f"Cost estimate ${evaluation.cost_per_1k:.4f}/1k requests."
        if evaluation.cost_per_1k > request.max_cost_per_1k:
            return self.fail(score, msg)
        return self.ok(score, msg)
