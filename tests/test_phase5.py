from aegisedge.benchmark.runner import run_synthetic_benchmark
from aegisedge.core.models import InferenceRequest, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.metrics.prometheus_exporter import decision_to_prometheus
from aegisedge.simulator.digital_twin import DigitalTwin


def test_synthetic_benchmark_runs():
    result = run_synthetic_benchmark(iterations=3, warmup=1)
    assert result.avg_latency_ms > 0
    assert result.throughput_rps > 0


def test_prometheus_exporter():
    twin = DigitalTwin("configs/nodes.json", seed=8)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    decision = engine.route(twin.nodes, telemetry, InferenceRequest())
    text = decision_to_prometheus(decision)
    assert "aegisedge_node_latency_ms" in text
    assert "aegisedge_node_selected" in text


def test_benchmark_aware_request_routes():
    twin = DigitalTwin("configs/nodes.json", seed=9)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    request = InferenceRequest(benchmark_latency_ms=12.5, benchmark_energy_mj=6.0)
    decision = engine.route(twin.nodes, telemetry, request)
    assert decision.selected_node is not None


def test_api_imports():
    from app.api import app
    assert app.title == "AegisEdge AI API"
