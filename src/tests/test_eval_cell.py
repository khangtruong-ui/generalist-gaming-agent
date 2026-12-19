"""The in-kernel eval cell (src/kernel_eval_cell.py) against a fake Game: catches typos in the harness before a ~1 h queue does."""
import json
import os
import sys
import types
from pathlib import Path

import pytest

from conftest import Obs

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))


class FakeGame:
    """A scripted episode: 40 grid points, a reader for 'extra' ids only, score = raw / 100."""
    def __init__(self, game_id):
        self.game_id, self.n, self.stopped = game_id, 0, False
        self.reader = object() if game_id.startswith('x_') else None
        self.reading = {'state': 'playing', 'value': 42.0, 'metric_valid': True}
        self.render_stats = {'speed': 1.0}
        self.cadence_stats = {'replies': 0}

    def initialize(self, cfg): self.minutes = cfg['minutes']
    def tools(self):
        from gga.protocol import tools
        return tools(320, 200)
    def is_terminal(self): return self.n >= 40 or self.stopped
    def get_observation(self):
        self.n += 1
        return Obs(self.n * 0.2, (30 + self.n, 30, 30))
    def handle_tool(self, tool, params): return {'ok': True, 'frame': self.n, 'wall_latency_s': 0.01}
    def stop(self): self.stopped = True
    def get_score(self): return 0.42 if self.reader else None
    @property
    def best_value(self): return 42.0 if self.reader else None


def test_eval_cell_writes_scores_and_coach_deltas(tmp_path, monkeypatch):
    from agent.loader import load_agent
    import kernel_eval as ke
    monkeypatch.setenv("GGA_EVAL_ANY_GPU", "1")
    work = tmp_path / "wd"
    ns = load_agent(str(work), flags={'probe': True, 'overlay': True})
    ns["MANAGER"].ready = lambda: True
    ns["MANAGER"].wait_until = lambda *_a, **_k: True
    ns["MANAGER"].state = 'ready'
    ns["MANAGER"].generate = lambda *a, **k: "wait 200"
    ns["BACKGROUND_COACH"].available = lambda: False
    ns.update(chromium=types.SimpleNamespace(wait=lambda: 0), SERVE_AT_S=60.0)
    fake = types.ModuleType("gga.game"); fake.Game = FakeGame
    monkeypatch.setitem(sys.modules, "gga.game", fake)
    cell = ke.CELL.replace("/kaggle/working", str(work)).replace("EVAL_GAMES = ['asteroid_capitalist', 'blarglike', 'cavebots', 'off_line']", "EVAL_GAMES = ['x_scored', 'plain']").replace("EVAL_MINUTES = 10.0 ", "EVAL_MINUTES = 0.1 ")
    exec(compile(cell, "<eval>", "exec"), ns)
    d = json.loads((work / "eval" / "summary.json").read_text())
    by = {g["game"]: g for g in d["games"]}
    assert not by["x_scored"]["error"] and by["x_scored"]["score"] == 0.42 and by["x_scored"]["raw_best"] == 42.0 and by["x_scored"]["scored"] is True
    assert by["plain"]["score"] is None and by["plain"]["scored"] is False
    assert by["x_scored"]["turns"] == 40 and "coach_busy_frac" in by["x_scored"] and by["x_scored"]["agent_flags"]["probe"] is True
    sc = json.loads((work / "eval" / "scores.json").read_text())
    assert sc["mean_score"] == 0.42 and sc["n_scored"] == 1 and sc["n_played"] == 2
    txt = ke.summarize([tmp_path / "wd" / ".." / "wd"]) if False else None
    # the summary table renders the new columns
    run = tmp_path / "run"; (run / "eval").mkdir(parents=True)
    (run / "eval" / "summary.json").write_text(json.dumps(d))
    table = ke.summarize([run])
    assert "0.420 (42)" in table and "busy (share of episode)" in table
