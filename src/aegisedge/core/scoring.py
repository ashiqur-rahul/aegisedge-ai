from aegisedge.core.models import Objective

OBJECTIVE_WEIGHTS = {
    Objective.BALANCED: {"routing":.14,"latency":.20,"carbon":.16,"cost":.13,"reliability":.20,"thermal":.10,"incident":.07},
    Objective.LATENCY_FIRST: {"routing":.12,"latency":.42,"carbon":.08,"cost":.08,"reliability":.17,"thermal":.08,"incident":.05},
    Objective.CARBON_FIRST: {"routing":.10,"latency":.12,"carbon":.40,"cost":.08,"reliability":.14,"thermal":.10,"incident":.06},
    Objective.COST_FIRST: {"routing":.10,"latency":.12,"carbon":.10,"cost":.40,"reliability":.14,"thermal":.08,"incident":.06},
    Objective.RELIABILITY_FIRST: {"routing":.12,"latency":.12,"carbon":.08,"cost":.08,"reliability":.42,"thermal":.10,"incident":.08},
}

def inverse_score(value: float, limit: float) -> float:
    if limit <= 0:
        return 0.0
    return max(0.0, min(1.0, 1.0 - value / limit))

def direct_score(value: float) -> float:
    return max(0.0, min(1.0, value))

def weighted_score(scores: dict[str, float], objective: Objective) -> float:
    return sum(scores.get(k, 0.0) * v for k, v in OBJECTIVE_WEIGHTS[objective].items())
