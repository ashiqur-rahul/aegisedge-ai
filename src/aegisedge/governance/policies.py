from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import yaml
@dataclass
class GovernanceDecision:
    allowed:bool; role:str; compliance_score:float; violations:list[str]; recommendations:list[str]
class GovernanceEngine:
    def __init__(self,path='configs/governance.yaml'):
        self.path=Path(path); self.config=self._load()
    def _load(self): return yaml.safe_load(self.path.read_text(encoding='utf-8')) if self.path.exists() else {'roles':{},'rules':{},'sensitive_regions':[]}
    def check(self,decision,role='operator',allow_execute=False,policy='default'):
        role_cfg=self.config.get('roles',{}).get(role,{}); rules=self.config.get('rules',{}); sensitive=set(self.config.get('sensitive_regions',[])); v=[]; rec=[]
        if allow_execute and not role_cfg.get('can_execute',False): v.append('role_not_allowed_to_execute'); rec.append('switch to operator/admin or disable execute mode')
        if decision.selected_node:
            node=decision.selected_node.node
            if rules.get('block_remote_cloud_for_sensitive_workloads',False) and node.region in sensitive: v.append('sensitive_workload_remote_region'); rec.append('route to local/regional node')
            if decision.selected_node.failed_constraints: v.append('selected_node_has_failed_constraints'); rec.append('relax constraints or trigger failover')
        return GovernanceDecision(len(v)==0,role,round(max(0,1-.22*len(v)),3),v,rec)
    def as_dict(self,d): return asdict(d)
