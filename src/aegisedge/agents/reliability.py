from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import direct_score


class ReliabilityAgent(Agent):
    name = "reliability"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        score = direct_score(evaluation.reliability)
        msg = f"Health score {evaluation.telemetry.health_score:.2f}, availability={evaluation.telemetry.is_available}."
        if not evaluation.telemetry.is_available:
            return self.fail(0.0, msg + " Node unavailable.")
        if evaluation.reliability < request.min_reliability:
            return self.fail(score, msg + " Below reliability threshold.")
        if evaluation.reliability < 0.85:
            return self.warn(score, msg)
        return self.ok(score, msg)
