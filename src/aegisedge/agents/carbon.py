from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import inverse_score


class CarbonAgent(Agent):
    name = "carbon"

    def evaluate(self, evaluation: NodeEvaluation, request: InferenceRequest):
        score = inverse_score(evaluation.carbon_g_per_1k, request.max_carbon_g_per_1k)
        msg = f"Carbon estimate {evaluation.carbon_g_per_1k:.2f} gCO2/1k requests."
        if evaluation.carbon_g_per_1k > request.max_carbon_g_per_1k:
            return self.fail(score, msg)
        if evaluation.telemetry.carbon_intensity_g_per_kwh > 360:
            return self.warn(score, msg + " Regional carbon intensity is elevated.")
        return self.ok(score, msg)
