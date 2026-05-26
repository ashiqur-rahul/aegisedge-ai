from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class Objective(str, Enum):
    BALANCED = "balanced"
    LATENCY_FIRST = "latency_first"
    CARBON_FIRST = "carbon_first"
    COST_FIRST = "cost_first"
    RELIABILITY_FIRST = "reliability_first"

class Scenario(str, Enum):
    NORMAL = "normal"
    TRAFFIC_SURGE = "traffic_surge"
    GPU_FAILURE = "gpu_failure"
    EDGE_OUTAGE = "edge_outage"
    THERMAL_SPIKE = "thermal_spike"
    CARBON_CRISIS = "carbon_crisis"
    LATENCY_ATTACK = "latency_attack"

@dataclass
class NodeProfile:
    node_id: str
    name: str
    node_type: str
    region: str
    tier: str
    max_rps: float
    base_latency_ms: float
    power_watts: float
    cost_per_hour_usd: float
    carbon_intensity_g_per_kwh: float
    memory_gb: float
    x: float = 0
    y: float = 0

@dataclass
class NodeTelemetry:
    node_id: str
    utilization: float
    queue_depth: int
    temperature_c: float
    health_score: float
    is_available: bool
    observed_rps: float
    queue_delay_ms: float
    carbon_intensity_g_per_kwh: float
    incident: str
    timestamp_step: int

@dataclass
class InferenceRequest:
    model_name: str = "mobilenetv2"
    request_rps: float = 180.0
    max_latency_ms: float = 100.0
    min_reliability: float = 0.75
    max_cost_per_1k: float = 0.06
    max_carbon_g_per_1k: float = 12.0
    memory_required_gb: float = 2.0
    objective: Objective = Objective.BALANCED
    benchmark_latency_ms: float | None = None
    benchmark_energy_mj: float | None = None

@dataclass
class AgentResult:
    agent: str
    score: float
    status: str
    message: str

@dataclass
class NodeEvaluation:
    node: NodeProfile
    telemetry: NodeTelemetry
    predicted_latency_ms: float
    energy_wh_per_1k: float
    carbon_g_per_1k: float
    cost_per_1k: float
    reliability: float
    feasible: bool
    failed_constraints: list[str] = field(default_factory=list)
    agent_results: list[AgentResult] = field(default_factory=list)
    total_score: float = 0.0

@dataclass
class RoutingDecision:
    selected_node: NodeEvaluation | None
    evaluations: list[NodeEvaluation]
    explanation: str
    trace: list[dict[str, Any]]
    events: list[dict[str, Any]]
