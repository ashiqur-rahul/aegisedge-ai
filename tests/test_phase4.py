from aegisedge.core.models import InferenceRequest, Objective, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.simulator.digital_twin import DigitalTwin

def test_routes_to_node():
    twin = DigitalTwin("configs/nodes.json", seed=5)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest(objective=Objective.BALANCED))
    assert decision.selected_node is not None
    assert len(decision.trace) == len(twin.nodes)
    assert len(decision.selected_node.agent_results) == 7

def test_failure_scenario_generates_incident_event():
    twin = DigitalTwin("configs/nodes.json", seed=6)
    telemetry = twin.generate_telemetry(scenario=Scenario.GPU_FAILURE)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest(max_latency_ms=220, min_reliability=0.2))
    assert any(event["agent"] == "IncidentAgent" for event in decision.events)

def test_all_objectives_route():
    twin = DigitalTwin("configs/nodes.json", seed=7)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    for objective in Objective:
        decision = engine.route(twin.nodes, telemetry, InferenceRequest(objective=objective))
        assert decision.selected_node is not None

def test_api_imports():
    from app.api import app
    assert app.title == "AegisEdge AI API"
