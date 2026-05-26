from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import yaml
@dataclass
class Pod:
    pod_name:str; deployment:str; node:str; status:str; cpu_request:float; memory_request_gb:float; gpu_required:bool
@dataclass
class ClusterPlan:
    pods:list[Pod]; deployment_health:list[dict]; autoscaling_events:list[dict]
class KubernetesClusterSimulator:
    def __init__(self,deployment_path='configs/deployments.yaml'):
        self.deployment_path=Path(deployment_path); self.deployments=self._load()
    def _load(self):
        return yaml.safe_load(self.deployment_path.read_text(encoding='utf-8')) if self.deployment_path.exists() else {'deployments':{}}
    def schedule(self,decision,request_rps:float=180.0):
        ranked=sorted(decision.evaluations,key=lambda e:e.total_score,reverse=True); pods=[]; health=[]; events=[]
        for name,spec in self.deployments.get('deployments',{}).items():
            replicas=int(spec.get('replicas',1)); gpu=bool(spec.get('gpu_required',False))
            cand=[ev for ev in ranked if ev.feasible and (not gpu or 'gpu' in ev.node.node_type)] or ranked[:1]
            if request_rps>500: replicas+=2; events.append({'deployment':name,'event':'scale_up','reason':'high request rate','replicas':replicas})
            elif request_rps<80 and replicas>1: replicas-=1; events.append({'deployment':name,'event':'scale_down','reason':'low request rate','replicas':replicas})
            for i in range(replicas):
                ev=cand[i%len(cand)]; pods.append(Pod(f'{name}-{i}',name,ev.node.name,'Running' if ev.feasible else 'Pending',float(spec.get('cpu_request',1.0)),float(spec.get('memory_request_gb',2.0)),gpu))
            running=sum(1 for p in pods if p.deployment==name and p.status=='Running')
            health.append({'deployment':name,'desired_replicas':replicas,'running_replicas':running,'health':'healthy' if running==replicas else 'degraded'})
        return ClusterPlan(pods,health,events)
    def as_dict(self,plan): return {'pods':[asdict(p) for p in plan.pods],'deployment_health':plan.deployment_health,'autoscaling_events':plan.autoscaling_events}
