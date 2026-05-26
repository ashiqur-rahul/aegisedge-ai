from aegisedge.core.models import InferenceRequest, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.economics.cost_carbon import summarize_economics, portfolio_scenario_summary
from aegisedge.governance.policies import GovernanceEngine
from aegisedge.modelops.registry import ModelRegistry
from aegisedge.reporting.executive_report import build_executive_report
from aegisedge.replay.session_replay import ReplayStore
from aegisedge.resilience.failover import ResilienceManager
from aegisedge.simulator.digital_twin import DigitalTwin

def _decision(seed=31):
    twin = DigitalTwin("configs/nodes.json", seed=seed)
    telemetry = twin.generate_telemetry(scenario=Scenario.NORMAL)
    engine = RoutingEngine()
    return engine.route(twin.nodes, telemetry, InferenceRequest())

def test_model_registry_loads():
    registry = ModelRegistry("configs/model_registry.yaml")
    assert "mobilenetv2" in registry.names()
    assert registry.get("mobilenetv2").memory_required_gb > 0

def test_economics_summary():
    decision = _decision()
    summary = summarize_economics(decision, request_rps=180)
    assert summary["estimated_monthly_cost_usd"] >= 0
    assert "savings_vs_worst_carbon_percent" in summary

def test_portfolio_summary():
    rows = [
        {"estimated_monthly_cost_usd": 1.0, "estimated_monthly_carbon_kg": 2.0, "savings_vs_worst_cost_percent": 10, "savings_vs_worst_carbon_percent": 20},
        {"estimated_monthly_cost_usd": 2.0, "estimated_monthly_carbon_kg": 3.0, "savings_vs_worst_cost_percent": 30, "savings_vs_worst_carbon_percent": 40},
    ]
    summary = portfolio_scenario_summary(rows)
    assert summary["workload_count"] == 2
    assert summary["portfolio_monthly_cost_usd"] == 3.0

def test_executive_report():
    decision = _decision()
    economics = summarize_economics(decision, 180)
    gov_engine = GovernanceEngine("configs/governance.yaml")
    gov = gov_engine.as_dict(gov_engine.check(decision))
    res_manager = ResilienceManager()
    failover = res_manager.as_dict(res_manager.build_plan(decision))
    report = build_executive_report(decision, economics, gov, failover, "mobilenetv2")
    assert "AegisEdge AI Executive Report" in report
    assert "Economic Impact" in report

def test_replay_store(tmp_path):
    store = ReplayStore(tmp_path / "sessions.jsonl")
    store.record({"selected_node": "test"})
    assert store.latest(1)[0]["selected_node"] == "test"

def test_phase8_api_imports():
    from app.api import app
    assert app.version == "0.8.0"
