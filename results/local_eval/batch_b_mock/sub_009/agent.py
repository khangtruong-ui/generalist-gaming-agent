import json, sys
sys.path.insert(0, '/root/generalist-gaming-agent/src')
from local_runtime import load_namespace
_ns = load_namespace('/root/generalist-gaming-agent/submissions/sub_009.ipynb', 'http://127.0.0.1:8021', '/root/generalist-gaming-agent/results/local_eval/batch_b_mock/sub_009/kaggle_working')
_Base = _ns['Agent']
_TRACE = '/root/generalist-gaming-agent/results/local_eval/batch_b_mock/sub_009/kaggle_working/trace.jsonl'
class Agent(_Base):
    _seen_events = 0
    def step(self, obs, tools):
        act = super().step(obs, tools)
        try:
            p = getattr(self, 'player', None)
            ev = list(getattr(p, 'ctl_events', []) or [])
            if len(ev) < self._seen_events:
                self._seen_events = 0
            new, self._seen_events = ev[self._seen_events:], len(ev)
            rec = {'t': obs.elapsed_s, 'mode': getattr(p, 'mode', None), 'tool': act.tool, 'cmd': str(getattr(self, 'last_action', ''))[:90],
                   'ctl_on': bool(getattr(p, 'ctl', None) is not None and p.ctl.on), 'turn_hold': bool(getattr(p, 'turn_hold', False)),
                   'ctl_events': [str(e)[:160] for e in new]}
            with open(_TRACE, 'a') as f:
                f.write(json.dumps(rec) + '\n')
        except Exception:
            pass
        return act
