from aegisedge.adaptive.router_rl import AdaptiveRouterMemory
from aegisedge.core.models import InferenceRequest, Scenario
from aegisedge.core.routing import RoutingEngine
from aegisedge.forecasting.predictor import forecast_decision
from aegisedge.governance.policies import GovernanceEngine
from aegisedge.kubernetes.cluster import KubernetesClusterSimulator
from aegisedge.resilience.failover import ResilienceManager
from aegisedge.simulator.digital_twin import DigitalTwin
from aegisedge.streaming.event_bus import TelemetryEventBus

def _decision(seed=21,scenario=Scenario.NORMAL):
    twin=DigitalTwin('configs/nodes.json',seed=seed); telemetry=twin.generate_telemetry(scenario=scenario); return RoutingEngine().route(twin.nodes,telemetry,InferenceRequest())
def test_forecast_decision():
    rows=forecast_decision(_decision(),steps=4); assert len(rows)>=4 and 'predicted_latency_ms' in rows[0]
def test_kubernetes_cluster_simulator():
    data=KubernetesClusterSimulator('configs/deployments.yaml').as_dict(KubernetesClusterSimulator('configs/deployments.yaml').schedule(_decision(),request_rps=700)); assert len(data['pods'])>=1
def test_adaptive_memory(tmp_path):
    m=AdaptiveRouterMemory(tmp_path/'memory.json'); state=m.update(_decision()); assert 'node_rewards' in state and len(m.state_table())>=1
def test_governance_engine():
    result=GovernanceEngine('configs/governance.yaml').check(_decision(),role='operator'); assert result.role=='operator' and result.compliance_score>=0
def test_resilience_manager():
    plan=ResilienceManager().build_plan(_decision()); assert plan.resilience_score>=0 and isinstance(plan.standby_nodes,list)
def test_streaming_event_bus(tmp_path):
    bus=TelemetryEventBus(tmp_path/'events.jsonl'); events=bus.publish_from_decision(_decision(scenario=Scenario.GPU_FAILURE)); assert len(events)>=1 and len(bus.latest())>=1
def test_phase7_api_imports():
    from app.api import app
    assert app.version=='0.8.0'
