from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any

from aegisedge.core.models import RoutingDecision


@dataclass
class OrchestrationAction:
    action_id: str
    action_type: str
    target_node: str
    status: str
    reason: str
    command_preview: str
    timestamp: str
    risk_level: str
    metadata: dict[str, Any]


def _risk_from_decision(decision: RoutingDecision) -> str:
    if not decision.selected_node:
        return "critical"
    selected = decision.selected_node
    if selected.failed_constraints:
        return "high"
    warning_count = sum(1 for r in selected.agent_results if r.status == "warning")
    if warning_count >= 2:
        return "medium"
    return "low"


def plan_actions(decision: RoutingDecision, allow_execute: bool = False) -> list[OrchestrationAction]:
    actions: list[OrchestrationAction] = []
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"

    if not decision.selected_node:
        actions.append(
            OrchestrationAction(
                action_id=f"act-{int(datetime.utcnow().timestamp())}-no-route",
                action_type="escalate",
                target_node="none",
                status="planned",
                reason="No feasible node was available for the workload.",
                command_preview="notify_oncall --severity critical --service aegisedge",
                timestamp=now,
                risk_level="critical",
                metadata={"selected": False},
            )
        )
        return actions

    selected = decision.selected_node
    risk = _risk_from_decision(decision)
    status = "executed" if allow_execute else "planned"

    actions.append(
        OrchestrationAction(
            action_id=f"act-{int(datetime.utcnow().timestamp())}-route",
            action_type="route_workload",
            target_node=selected.node.name,
            status=status,
            reason=decision.explanation,
            command_preview=f"kubectl annotate deployment ai-inference aegisedge/target-node='{selected.node.node_id}'",
            timestamp=now,
            risk_level=risk,
            metadata={
                "node_id": selected.node.node_id,
                "latency_ms": round(selected.predicted_latency_ms, 3),
                "score": round(selected.total_score, 4),
                "feasible": selected.feasible,
            },
        )
    )

    for ev in decision.evaluations:
        if ev.telemetry.incident != "none":
            actions.append(
                OrchestrationAction(
                    action_id=f"act-{int(datetime.utcnow().timestamp())}-{ev.node.node_id}-incident",
                    action_type="quarantine_node",
                    target_node=ev.node.name,
                    status=status,
                    reason=f"Incident detected: {ev.telemetry.incident}",
                    command_preview=f"kubectl cordon {ev.node.node_id}",
                    timestamp=now,
                    risk_level="high",
                    metadata={"incident": ev.telemetry.incident, "node_id": ev.node.node_id},
                )
            )

        if ev.telemetry.temperature_c > 74:
            actions.append(
                OrchestrationAction(
                    action_id=f"act-{int(datetime.utcnow().timestamp())}-{ev.node.node_id}-thermal",
                    action_type="reduce_load",
                    target_node=ev.node.name,
                    status=status,
                    reason=f"Thermal pressure detected: {ev.telemetry.temperature_c:.1f} °C",
                    command_preview=f"kubectl scale deployment ai-inference-{ev.node.node_id} --replicas=0",
                    timestamp=now,
                    risk_level="medium",
                    metadata={"temperature_c": ev.telemetry.temperature_c, "node_id": ev.node.node_id},
                )
            )

    return actions[:12]


def actions_as_dicts(actions: list[OrchestrationAction]) -> list[dict[str, Any]]:
    return [asdict(action) for action in actions]
