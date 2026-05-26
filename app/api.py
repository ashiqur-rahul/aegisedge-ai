import sys
from pathlib import Path
from fastapi import FastAPI, Response
from pydantic import BaseModel
import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from aegisedge.adaptive.router_rl import AdaptiveRouterMemory
from aegisedge.benchmark.runner import run_synthetic_benchmark, run_onnx_benchmark, save_result
from aegisedge.core.models import InferenceRequest, Objective, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.economics.cost_carbon import summarize_economics, portfolio_scenario_summary
from aegisedge.forecasting.predictor import forecast_decision
from aegisedge.governance.policies import GovernanceEngine
from aegisedge.kubernetes.cluster import KubernetesClusterSimulator
from aegisedge.metrics.prometheus_exporter import decision_to_prometheus
from aegisedge.metrics.trace_exporter import decision_to_trace
from aegisedge.modelops.registry import ModelRegistry
from aegisedge.orchestrator.actions import plan_actions, actions_as_dicts
from aegisedge.orchestrator.runbook import generate_runbook
from aegisedge.policy.engine import PolicyEngine
from aegisedge.reporting.executive_report import build_executive_report
from aegisedge.replay.session_replay import ReplayStore
from aegisedge.resilience.failover import ResilienceManager
from aegisedge.simulator.digital_twin import DigitalTwin
from aegisedge.storage.audit_log import AuditLog
from aegisedge.streaming.event_bus import TelemetryEventBus

app = FastAPI(title="AegisEdge AI API", description="Autonomous distributed edge-cloud AI operations API.", version="0.8.0")

twin = DigitalTwin(ROOT / "configs" / "nodes.json")
engine = RoutingEngine()
policy_engine = PolicyEngine(ROOT / "configs" / "policies.yaml")
audit_log = AuditLog(ROOT / "data" / "audit_logs" / "aegisedge_audit.jsonl")
event_bus = TelemetryEventBus(ROOT / "data" / "stream" / "events.jsonl")
cluster = KubernetesClusterSimulator(ROOT / "configs" / "deployments.yaml")
adaptive = AdaptiveRouterMemory(ROOT / "data" / "adaptive" / "router_memory.json")
governance = GovernanceEngine(ROOT / "configs" / "governance.yaml")
resilience = ResilienceManager()
model_registry = ModelRegistry(ROOT / "configs" / "model_registry.yaml")
replay_store = ReplayStore(ROOT / "data" / "replay" / "sessions.jsonl")

class RouteRequest(BaseModel):
    model_name: str = "mobilenetv2"
    workload_name: str = "custom_workload"
    request_rps: float = 180.0
    max_latency_ms: float = 100.0
    min_reliability: float = 0.75
    max_cost_per_1k: float = 0.06
    max_carbon_g_per_1k: float = 12.0
    memory_required_gb: float = 2.0
    objective: Objective = Objective.BALANCED
    scenario: Scenario = Scenario.NORMAL
    benchmark_latency_ms: float | None = None
    benchmark_energy_mj: float | None = None
    policy: str = "default"
    allow_execute: bool = False
    role: str = "operator"

class BenchmarkRequest(BaseModel):
    runtime: str = "synthetic_cpu"
    model_name: str = "MobileNetV2"
    model_path: str | None = None
    iterations: int = 30
    warmup: int = 5

def make_decision(payload: RouteRequest):
    telemetry = twin.generate_telemetry(scenario=payload.scenario)
    objective = policy_engine.objective_for_policy(payload.policy, payload.objective)
    memory_required = payload.memory_required_gb
    if payload.model_name in model_registry.names():
        memory_required = model_registry.get(payload.model_name).memory_required_gb
    request = InferenceRequest(
        model_name=payload.model_name,
        request_rps=payload.request_rps,
        max_latency_ms=payload.max_latency_ms,
        min_reliability=payload.min_reliability,
        max_cost_per_1k=payload.max_cost_per_1k,
        max_carbon_g_per_1k=payload.max_carbon_g_per_1k,
        memory_required_gb=memory_required,
        objective=objective,
        benchmark_latency_ms=payload.benchmark_latency_ms,
        benchmark_energy_mj=payload.benchmark_energy_mj,
    )
    request = policy_engine.apply(payload.policy, request)
    decision = engine.route(twin.nodes, telemetry, request)
    event_bus.publish_from_decision(decision)
    adaptive.update(decision)
    return decision

def enrich(payload: RouteRequest):
    decision = make_decision(payload)
    actions = plan_actions(decision, allow_execute=payload.allow_execute)
    gov = governance.check(decision, role=payload.role, allow_execute=payload.allow_execute, policy=payload.policy)
    failover = resilience.build_plan(decision)
    economics = summarize_economics(decision, payload.request_rps)
    return decision, actions, gov, failover, economics

@app.get("/")
def root():
    return {"status": "running", "project": "AegisEdge AI", "version": "0.8.0", "docs": "/docs"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/models")
def models():
    return {"models": model_registry.as_table()}

@app.get("/workloads")
def workloads():
    path = ROOT / "configs" / "workloads.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {"workloads": {}}
    return raw

@app.get("/policies")
def policies():
    return {"policies": policy_engine.names()}

@app.post("/route")
def route(payload: RouteRequest):
    decision, actions, gov, failover, economics = enrich(payload)
    response = {
        "selected_node": decision.selected_node.node.name if decision.selected_node else None,
        "explanation": decision.explanation,
        "trace": decision.trace,
        "events": decision.events,
        "actions": actions_as_dicts(actions),
        "governance": governance.as_dict(gov),
        "failover": resilience.as_dict(failover),
        "economics": economics,
    }
    audit_log.write("route_decision", response)
    replay_store.record(response)
    return response

@app.post("/portfolio/simulate")
def portfolio_simulate():
    path = ROOT / "configs" / "workloads.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {"workloads": {}}
    rows = []
    for name, spec in raw.get("workloads", {}).items():
        payload = RouteRequest(
            workload_name=name,
            model_name=spec.get("model_name", "mobilenetv2"),
            request_rps=spec.get("request_rps", 180),
            max_latency_ms=spec.get("max_latency_ms", 125),
            objective=Objective(spec.get("objective", "balanced")),
            policy=spec.get("policy", "default"),
        )
        decision, _, gov, failover, economics = enrich(payload)
        rows.append({"workload": name, "model": payload.model_name, "selected_node": decision.selected_node.node.name if decision.selected_node else None, "governance_allowed": gov.allowed, "resilience_score": failover.resilience_score, **economics})
    return {"summary": portfolio_scenario_summary(rows), "workloads": rows}

@app.post("/report")
def report(payload: RouteRequest):
    decision, actions, gov, failover, economics = enrich(payload)
    text = build_executive_report(decision, economics, governance.as_dict(gov), resilience.as_dict(failover), model_name=payload.model_name, workload_name=payload.workload_name)
    return Response(content=text, media_type="text/markdown")

@app.get("/replay")
def replay(limit: int = 50):
    return {"sessions": replay_store.latest(limit)}

@app.post("/forecast")
def forecast(payload: RouteRequest):
    decision = make_decision(payload)
    return {"forecast": forecast_decision(decision)}

@app.post("/cluster")
def cluster_state(payload: RouteRequest):
    decision = make_decision(payload)
    plan = cluster.schedule(decision, request_rps=payload.request_rps)
    return cluster.as_dict(plan)

@app.post("/adaptive/state")
def adaptive_state(payload: RouteRequest):
    decision = make_decision(payload)
    state = adaptive.update(decision)
    return {"state": state, "table": adaptive.state_table()}

@app.post("/policy/check")
def policy_check(payload: RouteRequest):
    decision = make_decision(payload)
    gov = governance.check(decision, role=payload.role, allow_execute=payload.allow_execute, policy=payload.policy)
    return governance.as_dict(gov)

@app.post("/failover")
def failover(payload: RouteRequest):
    decision = make_decision(payload)
    plan = resilience.build_plan(decision)
    return resilience.as_dict(plan)

@app.get("/stream/events")
def stream_events(limit: int = 100):
    return event_bus.latest(limit)

@app.post("/orchestrate")
def orchestrate(payload: RouteRequest):
    decision = make_decision(payload)
    actions = plan_actions(decision, allow_execute=payload.allow_execute)
    runbook = generate_runbook(actions)
    response = {"selected_node": decision.selected_node.node.name if decision.selected_node else None, "actions": actions_as_dicts(actions), "runbook": runbook}
    audit_log.write("orchestration_plan", response)
    return response

@app.post("/trace")
def trace(payload: RouteRequest):
    decision = make_decision(payload)
    payload_out = decision_to_trace(decision)
    audit_log.write("trace_export", payload_out)
    return payload_out

@app.get("/audit")
def audit(limit: int = 50):
    return audit_log.latest(limit)

@app.post("/benchmark")
def benchmark(payload: BenchmarkRequest):
    if payload.runtime == "onnxruntime":
        if not payload.model_path:
            raise ValueError("model_path is required for onnxruntime benchmarks")
        result = run_onnx_benchmark(payload.model_path, iterations=payload.iterations, warmup=payload.warmup)
    else:
        result = run_synthetic_benchmark(model_name=payload.model_name, iterations=payload.iterations, warmup=payload.warmup)
    saved_to = save_result(result, ROOT / "data" / "benchmark_results")
    data = result.__dict__
    data["saved_to"] = str(saved_to)
    audit_log.write("benchmark", data)
    return data

@app.post("/metrics")
def metrics(payload: RouteRequest):
    decision = make_decision(payload)
    return Response(content=decision_to_prometheus(decision), media_type="text/plain")
