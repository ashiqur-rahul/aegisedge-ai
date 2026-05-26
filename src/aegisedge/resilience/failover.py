from __future__ import annotations
from dataclasses import dataclass, asdict
@dataclass
class FailoverPlan:
    primary_node:str|None; standby_nodes:list[str]; regional_risk:dict[str,str]; recovery_steps:list[str]; resilience_score:float
class ResilienceManager:
    def build_plan(self,decision):
        primary=decision.selected_node.node.name if decision.selected_node else None; feasible=[ev for ev in decision.evaluations if ev.feasible]
        standby=[ev.node.name for ev in feasible if ev.node.name!=primary][:3]; rr={}
        rank={'low':0,'medium':1,'high':2}
        for ev in decision.evaluations:
            r='high' if ev.telemetry.incident!='none' else ('medium' if ev.telemetry.utilization>.82 or ev.telemetry.temperature_c>74 else 'low')
            if rank[r] > rank.get(rr.get(ev.node.region,'low'),0): rr[ev.node.region]=r
        steps=[]
        if primary: steps.append(f'Keep {primary} as active serving target.')
        if standby: steps += [f'Warm standby nodes: {", ".join(standby)}.','Replicate model artifacts to standby nodes.','Pre-authorize failover and health probes.']
        else: steps.append('No clean standby found. Escalate capacity planning.')
        score=min(1,.35+.18*len(standby)+.10*len(set(ev.node.region for ev in feasible)));
        if any(v=='high' for v in rr.values()): score-=.20
        return FailoverPlan(primary,standby,rr,steps,round(max(0,score),3))
    def as_dict(self,p): return asdict(p)
