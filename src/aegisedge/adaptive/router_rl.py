from __future__ import annotations
import json
from pathlib import Path
class AdaptiveRouterMemory:
    def __init__(self,path='data/adaptive/router_memory.json'):
        self.path=Path(path); self.path.parent.mkdir(parents=True, exist_ok=True); self.state=self._load()
    def _load(self):
        if not self.path.exists(): return {'node_rewards':{},'history':[]}
        try: return json.loads(self.path.read_text(encoding='utf-8'))
        except Exception: return {'node_rewards':{},'history':[]}
    def reward_from_evaluation(self,ev):
        lat=max(0,1-ev.predicted_latency_ms/180); car=max(0,1-ev.carbon_g_per_1k/20); cost=max(0,1-ev.cost_per_1k/.12); bonus=.15 if ev.feasible else -.25
        return round(.32*lat+.22*car+.16*cost+.30*ev.reliability+bonus,4)
    def update(self,decision):
        for ev in decision.evaluations:
            r=self.reward_from_evaluation(ev); old=float(self.state['node_rewards'].get(ev.node.name,r)); self.state['node_rewards'][ev.node.name]=round(old*.82+r*.18,4)
        if decision.selected_node:
            self.state['history'].append({'selected_node':decision.selected_node.node.name,'reward':self.reward_from_evaluation(decision.selected_node),'score':round(decision.selected_node.total_score,4)})
            self.state['history']=self.state['history'][-100:]
        self.path.write_text(json.dumps(self.state,indent=2),encoding='utf-8'); return self.state
    def state_table(self): return [{'node':n,'adaptive_reward':r} for n,r in sorted(self.state['node_rewards'].items(),key=lambda x:x[1],reverse=True)]
