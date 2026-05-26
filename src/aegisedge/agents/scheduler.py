from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation


class SchedulerAgent(Agent):
    name = "scheduler"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        if evaluation.node.memory_gb < request.memory_required_gb:
            return self.fail(0.0, f"Memory {evaluation.node.memory_gb:.1f} GB below required {request.memory_required_gb:.1f} GB.")

        spare_capacity = max(0.0, 1.0 - evaluation.telemetry.utilization)
        queue_penalty = min(0.45, evaluation.telemetry.queue_depth / 300.0)
        score = max(0.0, min(1.0, spare_capacity - queue_penalty + 0.22))
        msg = f"Utilization {evaluation.telemetry.utilization:.2f}, queue depth {evaluation.telemetry.queue_depth}."

        if evaluation.telemetry.utilization > 0.88:
            return self.warn(score, msg + " High utilization risk.")
        return self.ok(score, msg)
