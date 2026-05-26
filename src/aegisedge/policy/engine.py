from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aegisedge.core.models import InferenceRequest, Objective


class PolicyEngine:
    def __init__(self, policy_path: str | Path = "configs/policies.yaml"):
        self.policy_path = Path(policy_path)
        self.policies = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.policy_path.exists():
            return {}
        raw = yaml.safe_load(self.policy_path.read_text(encoding="utf-8")) or {}
        return raw.get("policies", {})

    def names(self) -> list[str]:
        return list(self.policies.keys())

    def get(self, name: str) -> dict[str, Any]:
        return self.policies.get(name, self.policies.get("default", {}))

    def apply(self, name: str, request: InferenceRequest) -> InferenceRequest:
        policy = self.get(name)
        constraints = policy.get("hard_constraints", {})

        return InferenceRequest(
            model_name=request.model_name,
            request_rps=request.request_rps,
            max_latency_ms=float(constraints.get("max_latency_ms", request.max_latency_ms)),
            min_reliability=float(constraints.get("min_reliability", request.min_reliability)),
            max_cost_per_1k=float(constraints.get("max_cost_per_1k", request.max_cost_per_1k)),
            max_carbon_g_per_1k=float(constraints.get("max_carbon_g_per_1k", request.max_carbon_g_per_1k)),
            memory_required_gb=request.memory_required_gb,
            objective=request.objective,
            benchmark_latency_ms=request.benchmark_latency_ms,
            benchmark_energy_mj=request.benchmark_energy_mj,
        )

    def objective_for_policy(self, name: str, fallback: Objective) -> Objective:
        if name == "green_ai":
            return Objective.CARBON_FIRST
        if name == "latency_critical":
            return Objective.LATENCY_FIRST
        return fallback
