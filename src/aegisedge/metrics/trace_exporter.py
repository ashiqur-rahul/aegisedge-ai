from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from aegisedge.core.models import RoutingDecision


def decision_to_trace(decision: RoutingDecision) -> dict[str, Any]:
    trace_id = f"aegis-{int(datetime.utcnow().timestamp())}"
    spans = []

    spans.append({
        "trace_id": trace_id,
        "span_id": "routing-decision",
        "name": "AegisEdge routing decision",
        "timestamp": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "attributes": {
            "selected_node": decision.selected_node.node.name if decision.selected_node else None,
            "candidate_count": len(decision.evaluations),
        },
    })

    for ev in decision.evaluations:
        spans.append({
            "trace_id": trace_id,
            "span_id": f"eval-{ev.node.node_id}",
            "parent_span_id": "routing-decision",
            "name": f"Evaluate {ev.node.name}",
            "timestamp": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "attributes": {
                "node": ev.node.name,
                "region": ev.node.region,
                "score": ev.total_score,
                "latency_ms": ev.predicted_latency_ms,
                "carbon_g_per_1k": ev.carbon_g_per_1k,
                "cost_per_1k": ev.cost_per_1k,
                "feasible": ev.feasible,
                "failed_constraints": ev.failed_constraints,
            },
        })

    return {"trace_id": trace_id, "spans": spans}


def trace_to_json(decision: RoutingDecision) -> str:
    return json.dumps(decision_to_trace(decision), indent=2)
