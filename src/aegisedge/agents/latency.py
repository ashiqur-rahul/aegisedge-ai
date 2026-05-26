from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import inverse_score


class LatencyAgent(Agent):
    name = "latency"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        score = inverse_score(evaluation.predicted_latency_ms, request.max_latency_ms)
        msg = f"Predicted latency {evaluation.predicted_latency_ms:.1f} ms vs SLO {request.max_latency_ms:.1f} ms."
        if evaluation.predicted_latency_ms > request.max_latency_ms:
            return self.fail(score, msg)
        if score < 0.35:
            return self.warn(score, msg)
        return self.ok(score, msg)
