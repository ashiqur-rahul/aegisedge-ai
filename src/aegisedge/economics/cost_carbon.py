from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any

@dataclass
class EconomicsSummary:
    selected_node: str | None
    hourly_requests: float
    estimated_hourly_cost_usd: float
    estimated_hourly_carbon_g: float
    estimated_daily_cost_usd: float
    estimated_daily_carbon_kg: float
    estimated_monthly_cost_usd: float
    estimated_monthly_carbon_kg: float
    savings_vs_worst_cost_percent: float
    savings_vs_worst_carbon_percent: float

def summarize_economics(decision, request_rps: float) -> dict[str, Any]:
    selected = decision.selected_node
    hourly_requests = request_rps * 3600
    if not selected:
        return asdict(EconomicsSummary(None, hourly_requests, 0, 0, 0, 0, 0, 0, 0, 0))
    selected_cost_hour = selected.cost_per_1k * (hourly_requests / 1000)
    selected_carbon_hour = selected.carbon_g_per_1k * (hourly_requests / 1000)
    worst_cost = max((ev.cost_per_1k for ev in decision.evaluations), default=selected.cost_per_1k)
    worst_carbon = max((ev.carbon_g_per_1k for ev in decision.evaluations), default=selected.carbon_g_per_1k)
    worst_cost_hour = worst_cost * (hourly_requests / 1000)
    worst_carbon_hour = worst_carbon * (hourly_requests / 1000)
    cost_saving = 0 if worst_cost_hour == 0 else (1 - selected_cost_hour / worst_cost_hour) * 100
    carbon_saving = 0 if worst_carbon_hour == 0 else (1 - selected_carbon_hour / worst_carbon_hour) * 100
    return asdict(EconomicsSummary(
        selected_node=selected.node.name,
        hourly_requests=round(hourly_requests, 2),
        estimated_hourly_cost_usd=round(selected_cost_hour, 6),
        estimated_hourly_carbon_g=round(selected_carbon_hour, 4),
        estimated_daily_cost_usd=round(selected_cost_hour * 24, 4),
        estimated_daily_carbon_kg=round(selected_carbon_hour * 24 / 1000, 4),
        estimated_monthly_cost_usd=round(selected_cost_hour * 24 * 30, 4),
        estimated_monthly_carbon_kg=round(selected_carbon_hour * 24 * 30 / 1000, 4),
        savings_vs_worst_cost_percent=round(cost_saving, 2),
        savings_vs_worst_carbon_percent=round(carbon_saving, 2),
    ))

def portfolio_scenario_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total_monthly_cost = sum(row.get("estimated_monthly_cost_usd", 0) for row in rows)
    total_monthly_carbon = sum(row.get("estimated_monthly_carbon_kg", 0) for row in rows)
    return {
        "workload_count": len(rows),
        "portfolio_monthly_cost_usd": round(total_monthly_cost, 4),
        "portfolio_monthly_carbon_kg": round(total_monthly_carbon, 4),
        "average_cost_savings_percent": round(sum(row.get("savings_vs_worst_cost_percent", 0) for row in rows) / max(1, len(rows)), 2),
        "average_carbon_savings_percent": round(sum(row.get("savings_vs_worst_carbon_percent", 0) for row in rows) / max(1, len(rows)), 2),
    }
