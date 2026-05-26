from __future__ import annotations
from dataclasses import dataclass, asdict
@dataclass
class ForecastPoint:
    node:str; horizon_step:int; predicted_utilization:float; predicted_latency_ms:float; predicted_temperature_c:float; congestion_risk:str; recommendation:str
def _risk(u,l,t):
    if u>.90 or l>140 or t>82: return 'critical'
    if u>.78 or l>100 or t>74: return 'high'
    if u>.65 or l>75 or t>68: return 'medium'
    return 'low'
def forecast_node(ev, steps:int=8):
    trend=.025 if ev.telemetry.queue_depth>20 else .012
    if ev.telemetry.incident!='none': trend+=.035
    pts=[]
    for step in range(1,steps+1):
        u=min(.99, ev.telemetry.utilization+trend*step)
        l=ev.predicted_latency_ms*(1+max(0,u-ev.telemetry.utilization)*1.85)
        t=ev.telemetry.temperature_c+(u-ev.telemetry.utilization)*28
        r=_risk(u,l,t)
        rec='pre-scale replicas or shift traffic' if r in {'critical','high'} else ('monitor and keep warm standby' if r=='medium' else 'no action needed')
        pts.append(ForecastPoint(ev.node.name,step,round(u,3),round(l,2),round(t,2),r,rec))
    return pts
def forecast_decision(decision, steps:int=8):
    rows=[]
    for ev in decision.evaluations: rows += [asdict(p) for p in forecast_node(ev,steps)]
    return rows
