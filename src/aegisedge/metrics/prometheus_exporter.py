from __future__ import annotations

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from aegisedge.core.models import RoutingDecision


def decision_to_prometheus(decision: RoutingDecision) -> str:
    registry = CollectorRegistry()

    latency = Gauge("aegisedge_node_latency_ms", "Predicted latency by node", ["node"], registry=registry)
    carbon = Gauge("aegisedge_node_carbon_g_per_1k", "Estimated carbon per 1000 requests by node", ["node"], registry=registry)
    cost = Gauge("aegisedge_node_cost_per_1k", "Estimated cost per 1000 requests by node", ["node"], registry=registry)
    score = Gauge("aegisedge_node_score", "AegisEdge routing score by node", ["node"], registry=registry)
    feasible = Gauge("aegisedge_node_feasible", "Whether node is feasible", ["node"], registry=registry)
    utilization = Gauge("aegisedge_node_utilization", "Node utilization", ["node"], registry=registry)
    temperature = Gauge("aegisedge_node_temperature_c", "Node temperature", ["node"], registry=registry)
    selected = Gauge("aegisedge_node_selected", "Whether node is selected", ["node"], registry=registry)

    selected_node = decision.selected_node.node.name if decision.selected_node else None

    for ev in decision.evaluations:
        node = ev.node.name
        latency.labels(node=node).set(ev.predicted_latency_ms)
        carbon.labels(node=node).set(ev.carbon_g_per_1k)
        cost.labels(node=node).set(ev.cost_per_1k)
        score.labels(node=node).set(ev.total_score)
        feasible.labels(node=node).set(1 if ev.feasible else 0)
        utilization.labels(node=node).set(ev.telemetry.utilization)
        temperature.labels(node=node).set(ev.telemetry.temperature_c)
        selected.labels(node=node).set(1 if node == selected_node else 0)

    return generate_latest(registry).decode("utf-8")
