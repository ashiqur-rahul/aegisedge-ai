from aegisedge.agents.base import Agent
from aegisedge.core.models import InferenceRequest, NodeEvaluation
from aegisedge.core.scoring import inverse_score, direct_score

class RoutingAgent(Agent):
    name = "routing"
    def evaluate(self, ev: NodeEvaluation, request: InferenceRequest):
        if ev.node.memory_gb < request.memory_required_gb:
            return self.fail(0, f"Insufficient memory: {ev.node.memory_gb:.1f} GB.")
        spare = max(0, 1 - ev.telemetry.utilization)
        queue_penalty = min(.45, ev.telemetry.queue_depth / 320)
        score = max(0, min(1, spare - queue_penalty + .25))
        msg = f"Capacity from utilization {ev.telemetry.utilization:.2f} and queue {ev.telemetry.queue_depth}."
        return self.warn(score, msg + " Near saturation.") if ev.telemetry.utilization > .90 else self.ok(score, msg)

class LatencyAgent(Agent):
    name = "latency"
    def evaluate(self, ev, request):
        score = inverse_score(ev.predicted_latency_ms, request.max_latency_ms)
        msg = f"Predicted latency {ev.predicted_latency_ms:.1f} ms vs SLO {request.max_latency_ms:.1f} ms."
        if ev.predicted_latency_ms > request.max_latency_ms: return self.fail(score, msg)
        if score < .30: return self.warn(score, msg + " Close to threshold.")
        return self.ok(score, msg)

class CarbonAgent(Agent):
    name = "carbon"
    def evaluate(self, ev, request):
        score = inverse_score(ev.carbon_g_per_1k, request.max_carbon_g_per_1k)
        msg = f"{ev.carbon_g_per_1k:.3f} gCO2/1k at {ev.telemetry.carbon_intensity_g_per_kwh:.0f} gCO2/kWh."
        if ev.carbon_g_per_1k > request.max_carbon_g_per_1k: return self.fail(score, msg)
        if ev.telemetry.carbon_intensity_g_per_kwh > 400: return self.warn(score, msg + " Carbon intensity high.")
        return self.ok(score, msg)

class CostAgent(Agent):
    name = "cost"
    def evaluate(self, ev, request):
        score = inverse_score(ev.cost_per_1k, request.max_cost_per_1k)
        msg = f"Estimated cost ${ev.cost_per_1k:.5f}/1k."
        return self.fail(score, msg) if ev.cost_per_1k > request.max_cost_per_1k else self.ok(score, msg)

class ReliabilityAgent(Agent):
    name = "reliability"
    def evaluate(self, ev, request):
        score = direct_score(ev.reliability)
        msg = f"Availability={ev.telemetry.is_available}, health={ev.telemetry.health_score:.2f}."
        if not ev.telemetry.is_available: return self.fail(0, msg + " Node unavailable.")
        if ev.reliability < request.min_reliability: return self.fail(score, msg + " Below threshold.")
        if ev.reliability < .85: return self.warn(score, msg + " Degraded.")
        return self.ok(score, msg)

class ThermalAgent(Agent):
    name = "thermal"
    def evaluate(self, ev, request):
        score = inverse_score(ev.telemetry.temperature_c, 92)
        msg = f"Temperature {ev.telemetry.temperature_c:.1f} °C."
        if ev.telemetry.temperature_c > 84: return self.fail(score, msg + " Limit exceeded.")
        if ev.telemetry.temperature_c > 74: return self.warn(score, msg + " Thermal warning.")
        return self.ok(score, msg)

class IncidentAgent(Agent):
    name = "incident"
    def evaluate(self, ev, request):
        incident = ev.telemetry.incident
        if incident == "none": return self.ok(1, "No active incident.")
        if "failure" in incident or "outage" in incident: return self.fail(0, f"Active incident: {incident}.")
        return self.warn(.45, f"Active incident: {incident}.")
