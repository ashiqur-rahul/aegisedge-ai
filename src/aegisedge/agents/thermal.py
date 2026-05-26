from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import inverse_score


class ThermalAgent(Agent):
    name = "thermal"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        score = inverse_score(evaluation.telemetry.temperature_c, 90.0)
        msg = f"Temperature {evaluation.telemetry.temperature_c:.1f} °C."
        if evaluation.telemetry.temperature_c > 82:
            return self.fail(score, msg + " Thermal limit exceeded.")
        if evaluation.telemetry.temperature_c > 72:
            return self.warn(score, msg + " Thermal risk.")
        return self.ok(score, msg)
