import json, math, random
from pathlib import Path
from aegisedge.core.models import NodeProfile, NodeTelemetry, Scenario

class DigitalTwin:
    def __init__(self, config_path: str | Path = "configs/nodes.json", seed: int = 21):
        self.config_path = Path(config_path)
        self.random = random.Random(seed)
        self.step = 0
        self.nodes = self._load_nodes()

    def _load_nodes(self):
        data = json.loads(self.config_path.read_text(encoding="utf-8"))
        return [NodeProfile(**node) for node in data["nodes"]]

    def generate_telemetry(self, scenario: Scenario = Scenario.NORMAL, traffic_multiplier: float = 1.0):
        self.step += 1
        telemetry = {}
        scenario_multiplier = {
            Scenario.NORMAL: 1.0, Scenario.TRAFFIC_SURGE: 1.55, Scenario.GPU_FAILURE: 1.12,
            Scenario.EDGE_OUTAGE: 1.18, Scenario.THERMAL_SPIKE: 1.20,
            Scenario.CARBON_CRISIS: 1.10, Scenario.LATENCY_ATTACK: 1.35,
        }[scenario]

        for idx, node in enumerate(self.nodes):
            wave = .46 + .17 * math.sin((self.step + idx * 1.9) / 4.4)
            util = max(.04, min(.98, (wave + self.random.uniform(-.065, .115)) * traffic_multiplier * scenario_multiplier))
            health = max(.25, min(1.0, 1.0 - max(0, util - .68) * .84 + self.random.uniform(-.045, .035)))
            available = True
            incident = "none"
            carbon = node.carbon_intensity_g_per_kwh
            latency_stress = 1.0

            if scenario == Scenario.GPU_FAILURE and node.node_id == "gpu-frankfurt-t4":
                available, health, util, incident = False, .05, 0, "gpu_failure"
            if scenario == Scenario.EDGE_OUTAGE and node.node_id == "edge-berlin-nano":
                available, health, util, incident = False, .04, 0, "edge_outage"
            if scenario == Scenario.THERMAL_SPIKE and node.node_id in {"edge-berlin-xavier", "gpu-london-a10"}:
                util, health, incident = min(.98, util + .22), max(.28, health - .20), "thermal_spike"
            if scenario == Scenario.CARBON_CRISIS and node.region in {"Berlin", "Virginia"}:
                carbon, incident = carbon * 1.75, "carbon_crisis"
            if scenario == Scenario.LATENCY_ATTACK and node.region in {"Frankfurt", "London"}:
                latency_stress, util, health, incident = 1.65, min(.98, util + .17), max(.35, health - .10), "latency_attack"

            queue = int(max(0, (util - .52) * 330 + self.random.randint(0, 20)))
            qdelay = max(0.0, (queue / max(node.max_rps, 1)) * 11.0 * latency_stress)
            temp = 36 + util * 49 + self.random.uniform(-2.0, 3.9)
            if incident == "thermal_spike":
                temp += 14

            telemetry[node.node_id] = NodeTelemetry(
                node.node_id, round(util,3), queue, round(temp,2), round(health,3),
                available, round(node.max_rps * util,2), round(qdelay,3), round(carbon,2),
                incident, self.step
            )
        return telemetry
