from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import yaml

@dataclass
class ModelProfile:
    model_name: str
    family: str
    task: str
    size_mb: float
    parameters_m: float
    accuracy_score: float
    memory_required_gb: float
    preferred_runtime: str
    latency_sensitivity: str
    carbon_sensitivity: str

class ModelRegistry:
    def __init__(self, path: str | Path = "configs/model_registry.yaml"):
        self.path = Path(path)
        self.models = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        raw = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        return raw.get("models", {})

    def names(self) -> list[str]:
        return list(self.models.keys())

    def get(self, model_name: str) -> ModelProfile:
        data = self.models.get(model_name)
        if not data:
            names = ", ".join(self.names())
            raise KeyError(f"Unknown model '{model_name}'. Available: {names}")
        return ModelProfile(model_name=model_name, **data)

    def as_table(self) -> list[dict[str, Any]]:
        return [asdict(self.get(name)) for name in self.names()]
