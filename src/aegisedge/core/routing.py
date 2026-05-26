from aegisedge.agents.all_agents import RoutingAgent, LatencyAgent, CarbonAgent, CostAgent, ReliabilityAgent, ThermalAgent, IncidentAgent
from aegisedge.agents.explainability import explain, trace_rows
from aegisedge.core.models import InferenceRequest, NodeEvaluation, RoutingDecision
from aegisedge.core.scoring import weighted_score

class RoutingEngine:
    def __init__(self):
        self.agents = [RoutingAgent(), LatencyAgent(), CarbonAgent(), CostAgent(), ReliabilityAgent(), ThermalAgent(), IncidentAgent()]

    def evaluate_node(self, node, telemetry, request: InferenceRequest) -> NodeEvaluation:
        benchmark_latency = request.benchmark_latency_ms if request.benchmark_latency_ms else node.base_latency_ms
        latency = benchmark_latency * (1 + max(0, telemetry.utilization - .52) * 1.60) + telemetry.queue_delay_ms

        rps = max(min(node.max_rps, request.request_rps), 1.0)
        hours = 1000.0 / (rps * 3600.0)

        if request.benchmark_energy_mj:
            energy = (request.benchmark_energy_mj / 3.6) * 1000.0
        else:
            energy = node.power_watts * hours * (.55 + telemetry.utilization)

        carbon = (energy / 1000.0) * telemetry.carbon_intensity_g_per_kwh
        cost = node.cost_per_hour_usd * hours
        reliability = telemetry.health_score * (1.0 if telemetry.is_available else 0.0)

        failed = []
        if not telemetry.is_available: failed.append("availability")
        if latency > request.max_latency_ms: failed.append("latency_slo")
        if reliability < request.min_reliability: failed.append("reliability")
        if carbon > request.max_carbon_g_per_1k: failed.append("carbon")
        if cost > request.max_cost_per_1k: failed.append("cost")
        if node.memory_gb < request.memory_required_gb: failed.append("memory")
        if telemetry.temperature_c > 84: failed.append("thermal")
        if "failure" in telemetry.incident or "outage" in telemetry.incident: failed.append("incident")

        ev = NodeEvaluation(node, telemetry, latency, energy, carbon, cost, reliability, len(failed) == 0, failed)
        for agent in self.agents:
            ev.agent_results.append(agent.evaluate(ev, request))

        score_map = {r.agent: r.score for r in ev.agent_results}
        ev.total_score = weighted_score(score_map, request.objective)
        if not ev.feasible:
            ev.total_score *= .30
        return ev

    def route(self, nodes, telemetry, request: InferenceRequest) -> RoutingDecision:
        evaluations = sorted([self.evaluate_node(n, telemetry[n.node_id], request) for n in nodes], key=lambda e: e.total_score, reverse=True)
        feasible = [e for e in evaluations if e.feasible]
        selected = feasible[0] if feasible else (evaluations[0] if evaluations else None)
        return RoutingDecision(selected, evaluations, explain(selected, request), trace_rows(evaluations), self._events(evaluations, selected))

    def _events(self, evaluations, selected):
        events = []
        if selected:
            events.append({"severity":"success", "agent":"RoutingAgent", "node":selected.node.name, "event":f"Routed inference workload to {selected.node.name}"})
        for ev in evaluations:
            if ev.telemetry.incident != "none":
                sev = "critical" if ("failure" in ev.telemetry.incident or "outage" in ev.telemetry.incident) else "warning"
                events.append({"severity":sev, "agent":"IncidentAgent", "node":ev.node.name, "event":ev.telemetry.incident})
            for result in ev.agent_results:
                if result.status in {"warning", "fail"}:
                    events.append({"severity":result.status, "agent":result.agent, "node":ev.node.name, "event":result.message})
        return events[:60]
