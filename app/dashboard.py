from __future__ import annotations

import sys
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from aegisedge.benchmark.runner import run_synthetic_benchmark, run_onnx_benchmark, save_result, load_latest_result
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
from aegisedge.resilience.failover import ResilienceManager
from aegisedge.simulator.digital_twin import DigitalTwin
from aegisedge.storage.audit_log import AuditLog
from aegisedge.streaming.event_bus import TelemetryEventBus

st.set_page_config(page_title="AegisEdge AI", page_icon="🛰️", layout="wide")

st.markdown(
    """
<style>
[data-testid="stSidebar"] {
  background: linear-gradient(180deg,#0f172a 0%,#111827 100%);
}
[data-testid="stSidebar"] * { color:#e5e7eb; }
.hero-card {
  border:1px solid rgba(56,189,248,.28);
  border-radius:18px;
  padding:1.2rem 1.4rem;
  background:linear-gradient(135deg,#082f49 0%,#052e2b 100%);
  color:white;
  box-shadow:0 20px 50px rgba(2,6,23,.18);
}
.small-pill {
  display:inline-block;
  border:1px solid rgba(56,189,248,.35);
  border-radius:999px;
  padding:.25rem .6rem;
  color:#67e8f9;
  font-size:.72rem;
  font-weight:700;
  margin-bottom:.5rem;
}
</style>
""",
    unsafe_allow_html=True,
)

@st.cache_resource
def runtime():
    twin = DigitalTwin(ROOT / "configs" / "nodes.json")
    engine = RoutingEngine()
    policy_engine = PolicyEngine(ROOT / "configs" / "policies.yaml")
    audit_log = AuditLog(ROOT / "data" / "audit_logs" / "aegisedge_audit.jsonl")
    event_bus = TelemetryEventBus(ROOT / "data" / "stream" / "events.jsonl")
    cluster = KubernetesClusterSimulator(ROOT / "configs" / "deployments.yaml")
    governance = GovernanceEngine(ROOT / "configs" / "governance.yaml")
    resilience = ResilienceManager()
    model_registry = ModelRegistry(ROOT / "configs" / "model_registry.yaml")
    return twin, engine, policy_engine, audit_log, event_bus, cluster, governance, resilience, model_registry

twin, engine, policy_engine, audit_log, event_bus, cluster, governance, resilience, model_registry = runtime()


def getv(obj, *names, default=None):
    """Safe attribute getter across Phase 6/7/8 object versions."""
    for name in names:
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def safe_value(value):
    """Convert nested project objects into Streamlit/PyArrow-safe values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "name") and isinstance(getattr(value, "name"), str):
        return getattr(value, "name")
    if hasattr(value, "value") and isinstance(getattr(value, "value"), str):
        return getattr(value, "value")
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "__dict__"):
        return {k: safe_value(v) for k, v in value.__dict__.items()}
    return str(value)


def safe_df(rows_or_df):
    """Make any DataFrame safe for st.dataframe and Plotly."""
    df = rows_or_df.copy() if isinstance(rows_or_df, pd.DataFrame) else pd.DataFrame(rows_or_df)
    for col in df.columns:
        df[col] = df[col].map(safe_value)
    return df


def first_existing(df, names, default=0):
    for name in names:
        if name in df.columns:
            return df[name]
    return pd.Series([default] * len(df))


def add_geo_columns(df):
    coords = {
        "Berlin": (52.5200, 13.4050),
        "Frankfurt": (50.1109, 8.6821),
        "London": (51.5072, -0.1276),
        "Virginia": (37.4316, -78.6569),
        "Singapore": (1.3521, 103.8198),
        "Tokyo": (35.6762, 139.6503),
    }
    out = df.copy()
    if "region" not in out.columns:
        out["region"] = "Unknown"
    out["lat"] = out["region"].map(lambda x: coords.get(str(x), (0, 0))[0])
    out["lon"] = out["region"].map(lambda x: coords.get(str(x), (0, 0))[1])
    return out


def system_health(trace_df):
    if trace_df.empty:
        return "warning", "No routing candidates available."
    max_temp = float(pd.to_numeric(first_existing(trace_df, ["temperature_c"], 0), errors="coerce").max())
    max_queue = float(pd.to_numeric(first_existing(trace_df, ["queue_depth"], 0), errors="coerce").max())
    max_latency = float(pd.to_numeric(first_existing(trace_df, ["latency_ms", "predicted_latency_ms"], 0), errors="coerce").max())
    infeasible = int((first_existing(trace_df, ["feasible"], True) == False).sum())
    if max_temp >= 78 or max_queue >= 90 or infeasible >= 3:
        return "error", f"Critical condition: max temp {max_temp:.1f} °C, max queue {max_queue:.0f}, infeasible nodes {infeasible}."
    if max_temp >= 70 or max_queue >= 60 or max_latency > 150:
        return "warning", f"Watch condition: max temp {max_temp:.1f} °C, max queue {max_queue:.0f}, max latency {max_latency:.1f} ms."
    return "success", f"Fleet healthy: max temp {max_temp:.1f} °C, max queue {max_queue:.0f}, systems nominal."


def readiness_score(trace_df, gov_decision, failover_plan):
    if trace_df.empty:
        return 50
    reliability = float(pd.to_numeric(first_existing(trace_df, ["reliability"], 0), errors="coerce").mean()) * 25
    feasibility = float((first_existing(trace_df, ["feasible"], True) == True).mean()) * 25
    governance_score = 25 if getattr(gov_decision, "allowed", False) else 5
    resilience_score = 25 if failover_plan else 10
    return round(min(100, reliability + feasibility + governance_score + resilience_score), 1)


def operations_timeline(events, selected_node):
    base = datetime.now()
    rows = []
    steps = [
        ("Telemetry refresh", "Digital Twin"),
        ("Policy evaluation", "Governance"),
        ("Candidate scoring", "Routing Engine"),
        ("Node selection", selected_node or "Selected Node"),
        ("Runbook generated", "Orchestrator"),
        ("Metrics exported", "Observability"),
    ]
    for i, (task, resource) in enumerate(steps):
        rows.append({"task": task, "resource": resource, "start": base + timedelta(seconds=i*5), "finish": base + timedelta(seconds=(i+1)*5)})
    for i, event in enumerate(events[:8] if events else []):
        rows.append({
            "task": str(event.get("event", event.get("event_type", "event")))[:60],
            "resource": str(event.get("agent", "Event Bus")),
            "start": base + timedelta(seconds=40 + i*3),
            "finish": base + timedelta(seconds=43 + i*3),
        })
    df = pd.DataFrame(rows)

    df["start"] = pd.to_datetime(df["start"])
    df["finish"] = pd.to_datetime(df["finish"])

    return df


def executive_markdown(best, objective, policy_name, health_msg, readiness, economics_summary, gov_decision):
    selected = best.node.name if best else "N/A"
    latency = getv(best, "latency_ms", "predicted_latency_ms", default=0) if best else 0
    carbon = getv(best, "carbon_g_per_1k", "carbon_per_1k", default=0) if best else 0
    cost = getv(best, "cost_per_1k", default=0) if best else 0
    return f"""# AegisEdge AI Executive Report

## Executive Summary
AegisEdge AI selected **{selected}** using the **{policy_name}** policy and **{objective}** objective.

## KPIs
- Selected node: **{selected}**
- Latency: **{latency:.1f} ms**
- Carbon: **{carbon:.3f} gCO₂ / 1k requests**
- Cost: **${cost:.5f} / 1k requests**
- Governance: **{"Allowed" if getattr(gov_decision, "allowed", False) else "Blocked"}**
- Deployment readiness: **{readiness}/100**
- System health: **{health_msg}**
- Monthly cost: **${economics_summary.get("estimated_monthly_cost_usd", 0):.2f}**
- Monthly carbon: **{economics_summary.get("estimated_monthly_carbon_kg", 0):.2f} kgCO₂**

## Interpretation
This dashboard demonstrates policy-aware, carbon-aware, and resilience-aware AI infrastructure routing across edge, GPU, and cloud nodes.
"""


st.sidebar.header("🛰️ AegisEdge Controls")
auto_refresh = st.sidebar.checkbox("Live auto-refresh", value=False)
refresh_interval = st.sidebar.slider("Refresh interval (sec)", 2, 15, 5)
policy_name = st.sidebar.selectbox("Policy", policy_engine.names() if hasattr(policy_engine, "names") else ["default"])
role = st.sidebar.selectbox("Role", ["viewer", "operator", "admin"], index=1)

scenario_map = {
    "Normal operations": Scenario.NORMAL,
    "Traffic surge": Scenario.TRAFFIC_SURGE,
    "GPU failure": Scenario.GPU_FAILURE,
    "Edge outage": Scenario.EDGE_OUTAGE,
    "Thermal spike": Scenario.THERMAL_SPIKE,
    "Carbon crisis": Scenario.CARBON_CRISIS,
    "Latency attack": Scenario.LATENCY_ATTACK,
}
scenario_label = st.sidebar.selectbox("Scenario preset", list(scenario_map.keys()))
scenario = scenario_map[scenario_label]

objective = st.sidebar.selectbox("Optimization objective", [o.value for o in Objective])
model_name = st.sidebar.selectbox("Model", model_registry.names() or ["mobilenetv2"])

request_rps = st.sidebar.slider("Requested RPS", 10, 1000, 180)
latency_slo = st.sidebar.slider("Latency SLO (ms)", 5, 250, 125)
min_reliability = st.sidebar.slider("Minimum reliability", 0.0, 1.0, 0.75)
max_cost = st.sidebar.slider("Max cost per 1k requests ($)", 0.0, 0.25, 0.06)
max_carbon = st.sidebar.slider("Max carbon per 1k requests (gCO₂)", 0.0, 100.0, 12.0)
memory_required = st.sidebar.slider("Memory required (GB)", 1.0, 80.0, 2.0)
allow_execute = st.sidebar.checkbox("Allow execute mode", value=False)

latest_benchmark = None
try:
    latest_benchmark = load_latest_result(ROOT / "data" / "benchmark_results")
except Exception:
    latest_benchmark = None

use_benchmark = st.sidebar.checkbox("Use latest benchmark in routing", value=False, disabled=latest_benchmark is None)

failure_inject = st.sidebar.selectbox(
    "Failure injection",
    ["None", "GPU outage", "Thermal overload", "Latency attack", "Carbon spike"],
)
if failure_inject == "GPU outage":
    scenario = Scenario.GPU_FAILURE
elif failure_inject == "Thermal overload":
    scenario = Scenario.THERMAL_SPIKE
elif failure_inject == "Latency attack":
    scenario = Scenario.LATENCY_ATTACK
elif failure_inject == "Carbon spike":
    scenario = Scenario.CARBON_CRISIS
benchmark_latency = getattr(latest_benchmark, "avg_latency_ms", None) if use_benchmark and latest_benchmark else None
benchmark_energy = getattr(latest_benchmark, "estimated_energy_mj_per_inference", None) if use_benchmark and latest_benchmark else None

st.markdown(
    """
<div class="hero-card">
  <div class="small-pill">PHASE 8 • AI PORTFOLIO INTELLIGENCE & EXECUTIVE OPS</div>
  <h1 style="margin:.2rem 0 .35rem 0;">AegisEdge AI — AI Portfolio Intelligence Control Plane</h1>
  <div style="opacity:.88">Model registry, workload portfolio simulation, cost-carbon economics, executive reporting, replayable decisions, governance, resilience, forecasting, and distributed AI infrastructure observability.</div>
</div>
""",
    unsafe_allow_html=True,
)

telemetry = twin.generate_telemetry(scenario=scenario)

try:
    model_profile = model_registry.get(model_name) if model_name in model_registry.names() else None
    memory_for_model = model_profile.memory_required_gb if model_profile else memory_required
except Exception:
    model_profile = None
    memory_for_model = memory_required

request = InferenceRequest(
    model_name=model_name,
    request_rps=request_rps,
    max_latency_ms=latency_slo,
    min_reliability=min_reliability,
    max_cost_per_1k=max_cost,
    max_carbon_g_per_1k=max_carbon,
    memory_required_gb=memory_for_model,
    objective=policy_engine.objective_for_policy(policy_name, Objective(objective)),
    benchmark_latency_ms=benchmark_latency,
    benchmark_energy_mj=benchmark_energy,
)

request = policy_engine.apply(policy_name, request)
decision = engine.route(twin.nodes, telemetry, request)

actions = plan_actions(decision, allow_execute=allow_execute)
gov_decision = governance.check(decision, role=role, allow_execute=allow_execute, policy=policy_name)
failover_plan = resilience.build_plan(decision)
cluster_plan = cluster.schedule(decision, request_rps=request_rps)
economics_summary = summarize_economics(decision, request_rps)

event_bus.publish_from_decision(decision)
audit_log.write("dashboard_decision", {
    "selected_node": decision.selected_node.node.name if decision.selected_node else None,
    "policy": policy_name,
    "role": role,
    "scenario": scenario.value,
})

best = decision.selected_node

if best:
    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    c1.metric("Selected Node", best.node.name)
    c2.metric("Latency", f"{getv(best, 'latency_ms', 'predicted_latency_ms', default=0):.1f} ms")
    c3.metric("Reliability", f"{getv(best, 'reliability', default=0):.2f}")
    c4.metric("Carbon", f"{getv(best, 'carbon_g_per_1k', 'carbon_per_1k', default=0):.3f} g/1k")
    c5.metric("Cost", f"${getv(best, 'cost_per_1k', default=0):.5f}/1k")
    c6.metric("Governance", "Allowed" if gov_decision.allowed else "Blocked")
    c7.metric("Monthly Cost", f"${economics_summary['estimated_monthly_cost_usd']:.2f}")
    st.success(decision.explanation)

trace_rows = []
for ev in decision.evaluations:
    row = ev.__dict__.copy()
    node_obj = row.get("node")
    row["node"] = getattr(node_obj, "name", str(node_obj))
    row["node_id"] = getattr(node_obj, "node_id", row.get("node_id", row["node"]))
    # Keep agent results for selected-node detail only, not in dataframe table.
    row.pop("agent_results", None)
    trace_rows.append(row)

trace_df = safe_df(trace_rows)

# Normalize column names across project phases
if "predicted_latency_ms" in trace_df.columns and "latency_ms" not in trace_df.columns:
    trace_df["latency_ms"] = trace_df["predicted_latency_ms"]
if "carbon_per_1k" in trace_df.columns and "carbon_g_per_1k" not in trace_df.columns:
    trace_df["carbon_g_per_1k"] = trace_df["carbon_per_1k"]
if "score" not in trace_df.columns:
    if "total_score" in trace_df.columns:
        trace_df["score"] = trace_df["total_score"]
    elif "weighted_score" in trace_df.columns:
        trace_df["score"] = trace_df["weighted_score"]
    else:
        trace_df["score"] = 0.0
if "feasible" not in trace_df.columns:
    if "is_feasible" in trace_df.columns:
        trace_df["feasible"] = trace_df["is_feasible"]
    else:
        trace_df["feasible"] = True
if "cost_per_1k" not in trace_df.columns:
    trace_df["cost_per_1k"] = 0.0

telemetry_df = safe_df([
    {"node_id": key, **(value.__dict__ if hasattr(value, "__dict__") else value)}
    for key, value in telemetry.items()
])

health_level, health_msg = system_health(trace_df)
readiness = readiness_score(trace_df, gov_decision, failover_plan)

if health_level == "success":
    st.success(health_msg)
elif health_level == "warning":
    st.warning(health_msg)
else:
    st.error(health_msg)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Fleet Nodes", len(twin.nodes))
k2.metric("Avg Latency", f"{pd.to_numeric(first_existing(trace_df, ['latency_ms'], 0), errors='coerce').mean():.1f} ms")
k3.metric("Avg Carbon", f"{pd.to_numeric(first_existing(trace_df, ['carbon_g_per_1k'], 0), errors='coerce').mean():.3f} g/1k")
k4.metric("Incidents", int((first_existing(trace_df, ['incident'], 'none') != 'none').sum()) if not trace_df.empty else 0)
k5.metric("Readiness", f"{readiness}/100")
k6.metric("Regions", trace_df['region'].nunique() if 'region' in trace_df.columns else 0)

tabs = st.tabs([
    "Mission Control", "Fleet Map", "Operations Timeline",
    "Topology", "Agent Trace", "Digital Twin", "Incident Stream",
    "Benchmark Lab", "Orchestrator", "Audit & Trace", "Metrics & API",
    "Forecasting", "Kubernetes", "Governance", "Resilience",
    "Model Registry", "Portfolio Simulator", "Executive Report"
])

(
    tab1, tab_map, tab_timeline,
    tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9,
    tab10, tab11, tab12, tab13, tab14, tab15, tab16
) = tabs

with tab1:
    c1, c2 = st.columns([1.5, 1])
    with c1:
        if not trace_df.empty:
            fig = px.scatter(
                trace_df,
                x="latency_ms",
                y="carbon_g_per_1k",
                size="cost_per_1k",
                color="feasible",
                hover_name="node",
                title="Deployment Trade-off: Latency vs Carbon, Cost as Bubble Size",
            )
            st.plotly_chart(fig, use_container_width=True)
    with c2:
        if not trace_df.empty:
            fig = px.bar(
                trace_df.sort_values("score") if "score" in trace_df.columns else trace_df,
                x="score",
                y="node",
                orientation="h",
                color="feasible",
                title="Candidate Ranking",
            )
            st.plotly_chart(fig, use_container_width=True)
    st.dataframe(safe_df(trace_df), use_container_width=True)

with tab_map:
    st.subheader("Fleet Map Visualization")
    map_df = add_geo_columns(trace_df)
    if not map_df.empty:
        fig = px.scatter_geo(
            map_df,
            lat="lat",
            lon="lon",
            size="latency_ms",
            color="carbon_g_per_1k",
            hover_name="node",
            hover_data=["region", "latency_ms", "carbon_g_per_1k", "cost_per_1k", "reliability"],
            projection="natural earth",
            title="Global Edge-Cloud AI Deployment Map",
        )
        fig.update_layout(height=560, margin=dict(l=0, r=0, t=50, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No fleet nodes available for map visualization.")

with tab_timeline:
    st.subheader("Operations Timeline")
    events = event_bus.latest(30)
    timeline_df = operations_timeline(events, best.node.name if best else None)
    if not timeline_df.empty:
        fig = px.timeline(timeline_df, x_start="start", x_end="finish", y="task", color="resource", title="Operational Decision Timeline")
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(timeline_df, use_container_width=True)

with tab2:
    st.subheader("Infrastructure Topology")
    if not trace_df.empty:
        st.info("Candidate infrastructure nodes ranked and monitored from digital-twin telemetry.")
        st.dataframe(trace_df[["node", "latency_ms", "carbon_g_per_1k", "cost_per_1k", "reliability", "feasible"]], use_container_width=True)

with tab3:
    st.subheader("Multi-Agent Decision Trace")
    if best:
        agent_df = safe_df([safe_value(x) for x in best.agent_results])
        st.dataframe(safe_df(agent_df), use_container_width=True)
        if not agent_df.empty:
            st.plotly_chart(px.bar(agent_df, x="agent", y="score", color="status", text_auto=".3f"), use_container_width=True)

with tab4:
    st.subheader("Digital Twin State")
    st.dataframe(safe_df(telemetry_df), use_container_width=True)

with tab5:
    st.subheader("Live Incident & Agent Event Stream")
    events = event_bus.latest(50)
    if events:
        st.dataframe(safe_df(events), use_container_width=True)
    else:
        st.info("No events yet.")

with tab6:
    st.subheader("Benchmark Lab")
    runtime_choice = st.selectbox("Benchmark runtime", ["synthetic_cpu", "onnxruntime"])
    iterations = st.slider("Benchmark iterations", 5, 200, 30)
    warmup = st.slider("Warmup iterations", 0, 30, 5)
    model_path = st.text_input("ONNX model path", "models/model.onnx")
    if st.button("Run Benchmark"):
        try:
            result = run_onnx_benchmark(model_path, iterations=iterations, warmup=warmup) if runtime_choice == "onnxruntime" else run_synthetic_benchmark(iterations=iterations, warmup=warmup)
            saved_to = save_result(result, ROOT / "data" / "benchmark_results")
            st.success(f"Benchmark complete. Saved to {saved_to}")
            st.json(result.__dict__)
        except Exception as exc:
            st.error(str(exc))

with tab7:
    st.subheader("Autonomous Orchestrator")
    st.dataframe(safe_df(actions_as_dicts(actions)), use_container_width=True)
    st.code(generate_runbook(actions), language="markdown")

with tab8:
    st.subheader("Audit Log")
    rows = audit_log.latest(30)
    if rows:
        st.dataframe(safe_df(rows), use_container_width=True)
    st.subheader("OpenTelemetry-style Trace JSON")
    st.json(decision_to_trace(decision))

with tab9:
    st.subheader("Prometheus-style Metrics")
    st.code(decision_to_prometheus(decision), language="text")
    st.code("uvicorn app.api:app --reload", language="bash")
    st.markdown("API docs: http://127.0.0.1:8000/docs")

with tab10:
    st.subheader("Forecasting")
    fdf = pd.DataFrame(forecast_decision(decision, steps=8))
    st.dataframe(fdf, use_container_width=True)
    if not fdf.empty and "predicted_latency_ms" in fdf.columns:
        st.plotly_chart(px.line(fdf, x="horizon_step", y="predicted_latency_ms", color="node"), use_container_width=True)

with tab11:
    st.subheader("Kubernetes Cluster Simulation")
    st.json(cluster.as_dict(cluster_plan) if hasattr(cluster, "as_dict") else cluster_plan)

with tab12:
    st.subheader("Governance")
    st.json(governance.as_dict(gov_decision))

with tab13:
    st.subheader("Resilience / Failover")
    st.json(resilience.as_dict(failover_plan))

with tab14:
    st.subheader("Model Registry")
    st.dataframe(safe_df(model_registry.as_table()), use_container_width=True)
    if model_profile:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Selected Model", model_profile.model_name)
        c2.metric("Family", model_profile.family)
        c3.metric("Memory Required", f"{model_profile.memory_required_gb:.1f} GB")
        c4.metric("Accuracy Proxy", f"{model_profile.accuracy_score:.3f}")

with tab15:
    st.subheader("Portfolio Simulator")
    workload_path = ROOT / "configs" / "workloads.yaml"
    raw = yaml.safe_load(workload_path.read_text(encoding="utf-8")) if workload_path.exists() else {"workloads": {}}
    rows = []
    for workload, spec in raw.get("workloads", {}).items():
        mdl = spec.get("model_name", "mobilenetv2")
        mem = model_registry.get(mdl).memory_required_gb if mdl in model_registry.names() else 2
        obj = Objective(spec.get("objective", "balanced"))
        pol = spec.get("policy", "default")
        local_request = InferenceRequest(
            model_name=mdl,
            request_rps=spec.get("request_rps", 180),
            max_latency_ms=spec.get("max_latency_ms", 125),
            min_reliability=min_reliability,
            max_cost_per_1k=max_cost,
            max_carbon_g_per_1k=max_carbon,
            memory_required_gb=mem,
            objective=policy_engine.objective_for_policy(pol, obj),
        )
        local_request = policy_engine.apply(pol, local_request)
        local_decision = engine.route(twin.nodes, telemetry, local_request)
        econ = summarize_economics(local_decision, spec.get("request_rps", 180))
        rows.append({
            "workload": workload,
            "model": mdl,
            "policy": pol,
            "objective": obj.value,
            "selected_node": local_decision.selected_node.node.name if local_decision.selected_node else None,
            **econ,
        })
    portfolio_df = pd.DataFrame(rows)
    st.dataframe(safe_df(portfolio_df), use_container_width=True)
    if rows:
        summary = portfolio_scenario_summary(rows)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Workloads", summary["workload_count"])
        c2.metric("Monthly Cost", f"${summary['portfolio_monthly_cost_usd']:.2f}")
        c3.metric("Monthly Carbon", f"{summary['portfolio_monthly_carbon_kg']:.2f} kgCO₂")
        c4.metric("Avg Carbon Savings", f"{summary['average_carbon_savings_percent']:.1f}%")
        st.plotly_chart(px.bar(portfolio_df, x="workload", y="estimated_monthly_cost_usd", color="model", title="Estimated Monthly Cost by Workload"), use_container_width=True)
        st.plotly_chart(px.bar(portfolio_df, x="workload", y="estimated_monthly_carbon_kg", color="selected_node", title="Estimated Monthly Carbon by Workload"), use_container_width=True)

with tab16:
    st.subheader("Executive Report")
    try:
        report_md = build_executive_report(
            decision,
            economics_summary,
            governance.as_dict(gov_decision),
            resilience.as_dict(failover_plan),
            model_name=model_name,
            workload_name="dashboard_workload",
        )
    except Exception:
        report_md = executive_markdown(best, objective, policy_name, health_msg, readiness, economics_summary, gov_decision)

    c1, c2, c3 = st.columns(3)
    c1.download_button("Download Markdown Report", report_md, file_name="aegisedge_executive_report.md")
    c2.download_button("Download Candidate CSV", trace_df.to_csv(index=False), file_name="aegisedge_candidates.csv")
    c3.download_button("Download Decision JSON", str(decision_to_trace(decision)), file_name="aegisedge_trace.json")
    st.code(report_md, language="markdown")
