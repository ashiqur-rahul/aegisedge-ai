from __future__ import annotations
import json, random
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any
@dataclass
class StreamEvent:
    event_id:str; timestamp:str; event_type:str; source:str; severity:str; message:str; payload:dict[str,Any]
class TelemetryEventBus:
    def __init__(self,path:str|Path='data/stream/events.jsonl',seed:int=42):
        self.path=Path(path); self.path.parent.mkdir(parents=True, exist_ok=True); self.random=random.Random(seed); self.counter=0
    def publish(self,event_type,source,severity,message,payload):
        self.counter+=1
        ev=StreamEvent(f'evt-{int(datetime.utcnow().timestamp())}-{self.counter}', datetime.utcnow().isoformat(timespec='seconds')+'Z', event_type, source, severity, message, payload)
        with self.path.open('a',encoding='utf-8') as f: f.write(json.dumps(asdict(ev))+'\n')
        return ev
    def publish_from_decision(self,decision):
        out=[]
        if decision.selected_node:
            s=decision.selected_node
            out.append(self.publish('routing.selected','RoutingEngine','success',f'Selected {s.node.name}', {'node':s.node.name,'score':s.total_score,'latency_ms':s.predicted_latency_ms}))
        for ev in decision.evaluations:
            if ev.telemetry.incident!='none':
                sev='critical' if ('failure' in ev.telemetry.incident or 'outage' in ev.telemetry.incident) else 'warning'
                out.append(self.publish('incident.detected','IncidentAgent',sev,f'{ev.telemetry.incident} on {ev.node.name}', {'node':ev.node.name,'incident':ev.telemetry.incident}))
            if ev.telemetry.utilization>.86:
                out.append(self.publish('capacity.pressure','TelemetryBus','warning',f'High utilization on {ev.node.name}', {'node':ev.node.name,'utilization':ev.telemetry.utilization}))
        return out
    def latest(self,limit:int=100):
        if not self.path.exists(): return []
        lines=self.path.read_text(encoding='utf-8').splitlines()
        return [json.loads(x) for x in lines[-limit:] if x.strip()][::-1]
