from aegisedge.core.models import InferenceRequest, NodeEvaluation

def explain(best: NodeEvaluation | None, request: InferenceRequest) -> str:
    if best is None:
        return "No node was selected because all candidates violated hard constraints."
    ok_agents = [r.agent for r in best.agent_results if r.status == "ok"]
    warnings = [r for r in best.agent_results if r.status == "warning"]
    failures = [r for r in best.agent_results if r.status == "fail"]
    text = (
        f"Selected {best.node.name} in {best.node.region} for objective '{request.objective.value}'. "
        f"It provides {best.predicted_latency_ms:.1f} ms latency, {best.carbon_g_per_1k:.3f} gCO2/1k, "
        f"${best.cost_per_1k:.5f}/1k, reliability {best.reliability:.2f}, and temperature {best.telemetry.temperature_c:.1f} °C. "
        f"Healthy agents: {', '.join(ok_agents[:5])}."
    )
    if warnings:
        text += " Warnings: " + " ".join(w.message for w in warnings[:2])
    if failures:
        text += " No fully clean deployment was available, so the least-risk candidate was selected."
    return text

def trace_rows(evaluations: list[NodeEvaluation]) -> list[dict]:
    return [{
        "node": ev.node.name,
        "type": ev.node.node_type,
        "region": ev.node.region,
        "tier": ev.node.tier,
        "feasible": ev.feasible,
        "score": round(ev.total_score, 4),
        "latency_ms": round(ev.predicted_latency_ms, 2),
        "carbon_g_per_1k": round(ev.carbon_g_per_1k, 4),
        "cost_per_1k": round(ev.cost_per_1k, 5),
        "reliability": round(ev.reliability, 3),
        "utilization": round(ev.telemetry.utilization, 3),
        "queue_depth": ev.telemetry.queue_depth,
        "temperature_c": round(ev.telemetry.temperature_c, 1),
        "incident": ev.telemetry.incident,
        "failed_constraints": ", ".join(ev.failed_constraints) if ev.failed_constraints else "None",
    } for ev in evaluations]

def agent_rows(evaluation: NodeEvaluation) -> list[dict]:
    return [{"agent":r.agent, "status":r.status, "score":round(r.score,4), "message":r.message} for r in evaluation.agent_results]
