from __future__ import annotations
from datetime import datetime
from typing import Any

def build_executive_report(decision, economics: dict[str, Any], governance: dict[str, Any], failover: dict[str, Any], model_name: str, workload_name: str = "custom_workload") -> str:
    selected = decision.selected_node.node.name if decision.selected_node else "None"
    lines = [
        "# AegisEdge AI Executive Report", "",
        f"Generated: {datetime.utcnow().isoformat(timespec='seconds')}Z", "",
        "## Workload Summary", "",
        f"- Workload: `{workload_name}`", f"- Model: `{model_name}`", f"- Selected node: `{selected}`", "",
        "## Decision Rationale", "", decision.explanation, "",
        "## Economic Impact", "",
        f"- Estimated monthly cost: `${economics.get('estimated_monthly_cost_usd', 0)}`",
        f"- Estimated monthly carbon: `{economics.get('estimated_monthly_carbon_kg', 0)} kgCO₂`",
        f"- Cost saving versus worst candidate: `{economics.get('savings_vs_worst_cost_percent', 0)}%`",
        f"- Carbon saving versus worst candidate: `{economics.get('savings_vs_worst_carbon_percent', 0)}%`", "",
        "## Governance", "",
        f"- Allowed: `{governance.get('allowed')}`",
        f"- Compliance score: `{governance.get('compliance_score')}`",
        f"- Violations: `{', '.join(governance.get('violations', [])) or 'None'}`", "",
        "## Resilience", "",
        f"- Resilience score: `{failover.get('resilience_score')}`",
        f"- Standby nodes: `{', '.join(failover.get('standby_nodes', [])) or 'None'}`", "",
        "## Recommendation", "",
    ]
    if governance.get("allowed") is False:
        lines.append("Do not execute automatically. Resolve governance violations first.")
    elif failover.get("resilience_score", 0) < 0.6:
        lines.append("Proceed cautiously. Add standby capacity before production rollout.")
    else:
        lines.append("Approved for controlled deployment or portfolio demonstration.")
    return "\n".join(lines)
