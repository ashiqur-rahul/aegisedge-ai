from aegisedge.core.models import InferenceRequest, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.metrics.trace_exporter import decision_to_trace
from aegisedge.orchestrator.actions import plan_actions
from aegisedge.orchestrator.runbook import generate_runbook
from aegisedge.policy.engine import PolicyEngine
from aegisedge.simulator.digital_twin import DigitalTwin


def test_policy_engine_loads():
    engine = PolicyEngine("configs/policies.yaml")
    assert "default" in engine.names()


def test_orchestrator_plans_actions():
    twin = DigitalTwin("configs/nodes.json", seed=11)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest())
    actions = plan_actions(decision)
    assert len(actions) >= 1
    assert actions[0].action_type == "route_workload"


def test_runbook_generation():
    twin = DigitalTwin("configs/nodes.json", seed=12)
    telemetry = twin.generate_telemetry(scenario=Scenario.GPU_FAILURE)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest(max_latency_ms=220, min_reliability=0.2))
    actions = plan_actions(decision)
    runbook = generate_runbook(actions)
    assert "AegisEdge Autonomous Operations Runbook" in runbook
    assert "Command preview" in runbook


def test_trace_exporter():
    twin = DigitalTwin("configs/nodes.json", seed=13)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest())
    trace = decision_to_trace(decision)
    assert "trace_id" in trace
    assert len(trace["spans"]) >= 2


def test_phase6_api_imports():
    from app.api import app
    assert app.version == "0.8.0"
