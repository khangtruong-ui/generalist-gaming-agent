"""Run candidate notebooks' agents on the public sample games against the mock model server.

    GGA_ROOT=<kit root> DISPLAY=:99 PLAYWRIGHT_BROWSERS_PATH=/tmp/browsers \
    python3 src/local_eval.py submissions/sub_001.ipynb ... --minutes 1 --out results/local_eval/pilot1

PLUMBING ONLY: the model is a mock (src/mock_model_server.py), so scores say nothing about decision quality.
What it does prove: the agent loads, every step returns a legal action, no exception is swallowed, latency of the
agent's own logic is sane, and each variant's lever really reaches the model prompts.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from local_runtime import write_agent_file  # noqa: E402

SAMPLE_GAMES = ["asteroid_capitalist", "blarglike", "cavebots", "off_line"]
ERROR_PATTERNS = re.compile(r"agent error|Traceback|ctl tracker error|stagnation note error|score tracking error|two-frame error"
                            r"|actor error|coach error|death frame error|diff image error", re.I)


def pct(values, q):
    if not values:
        return None
    v = sorted(values)
    return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]


def wait_health(url: str, timeout: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def game_metrics(game_dir: Path, agent_log: str) -> dict:
    ep = json.loads((game_dir / "episode.json").read_text()) if (game_dir / "episode.json").exists() else {}
    steps = []
    sp = game_dir / "steps.jsonl"
    if sp.exists():
        for line in sp.read_text().splitlines():
            try:
                steps.append(json.loads(line))
            except ValueError:
                pass
    reply = [s.get("reply_s") for s in steps if s.get("reply_s") is not None]
    refused = sum(1 for s in steps if s.get("ok") is False or s.get("error"))
    # stuck: consecutive observations with an identical frame (nothing visibly changed after the action)
    same = sum(1 for a, b in zip(steps, steps[1:]) if a.get("obs_image_sha256") == b.get("obs_image_sha256"))
    tools = {}
    for s in steps:
        tools[s.get("tool")] = tools.get(s.get("tool"), 0) + 1
    return {
        "status": ep.get("status"),
        "steps": len(steps),
        "raw_best": ep.get("raw_best"),
        "score": ep.get("score"),
        "thought_s_median": round(statistics.median(reply), 4) if reply else None,
        "thought_s_p95": round(pct(reply, 0.95), 4) if reply else None,
        "thought_s_max": round(max(reply), 4) if reply else None,
        "refused_actions": refused,
        "stuck_frame_fraction": round(same / max(1, len(steps) - 1), 3),
        "skip_fraction": round(tools.get("skip", 0) / max(1, len(steps)), 3),
        "tools": tools,
        "agent_log_errors": len(ERROR_PATTERNS.findall(agent_log)),
        "decision_timeouts": ep.get("decision_timeouts"),
        "speed": (ep.get("render_stats") or {}).get("speed"),
    }


def agent_trace_summary(trace_path: Path) -> dict:
    """Per game (split where the game clock resets): histogram of the agent's internal modes and controller events."""
    games, cur, last_t = [], None, 1e9
    if trace_path.exists():
        for line in trace_path.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if cur is None or r["t"] < last_t - 0.5:
                cur = {"modes": {}, "ctl_start": 0, "ctl_reject": 0, "ctl_other": 0, "ctl_steps": 0, "turn_steps": 0, "steps": 0}
                games.append(cur)
            last_t = r["t"]
            cur["steps"] += 1
            cur["modes"][str(r.get("mode"))] = cur["modes"].get(str(r.get("mode")), 0) + 1
            cur["ctl_steps"] += int(bool(r.get("ctl_on")))
            cur["turn_steps"] += int(bool(r.get("turn_hold")))
            for e in r.get("ctl_events", []):
                key = "ctl_start" if e.startswith("start") else "ctl_reject" if e.startswith("reject") else "ctl_other"
                cur[key] += 1
    return games


def run_notebook(nb: Path, games, minutes: float, out: Path, port: int, score_mode: str, actor_ms: int, coach_ms: int,
                 backend_url: str | None = None) -> dict:
    run_dir = out / nb.stem
    run_dir.mkdir(parents=True, exist_ok=True)
    url = backend_url or f"http://127.0.0.1:{port}"
    mock = None
    if backend_url is None:
        mock = subprocess.Popen(
            [sys.executable, str(Path(__file__).parent / "mock_model_server.py"), "--port", str(port), "--score-mode", score_mode,
             "--actor-ms", str(actor_ms), "--coach-ms", str(coach_ms)],
            stdout=(run_dir / "mock.log").open("w"), stderr=subprocess.STDOUT)
    try:
        if not wait_health(url, 20 if mock else 5):
            raise RuntimeError("model backend did not answer /health")
        if backend_url:
            urllib.request.urlopen(f"{url}/reset?trace={run_dir / 'vlm_trace.jsonl'}", timeout=5).read()
        workdir = str(run_dir / "kaggle_working")
        agent_py = write_agent_file(str(nb), str(run_dir / "agent.py"), url, workdir)
        env = dict(os.environ)
        which = ["--games", "public"] if sorted(games) == sorted(SAMPLE_GAMES) else ["--game", games[0]]
        if which[0] == "--game" and len(games) != 1:
            raise SystemExit("pass exactly one game, or all four sample games")
        cmd = [sys.executable, "-m", "gga.runner", *which, "--agent", str(agent_py),
               "--minutes", str(minutes), "--out", str(run_dir / "run")]
        t0 = time.time()
        proc = subprocess.run(cmd, cwd=env["GGA_ROOT"], env=env, capture_output=True, text=True)
        wall = time.time() - t0
        (run_dir / "runner.out").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr)
        stats = json.loads(urllib.request.urlopen(f"{url}/stats", timeout=5).read())
    finally:
        if mock is not None:
            mock.terminate()
            try:
                mock.wait(timeout=5)
            except Exception:
                mock.kill()
    agent_log = (run_dir / "run" / "agent.log").read_text(errors="replace") if (run_dir / "run" / "agent.log").exists() else ""
    per_game = {g: game_metrics(run_dir / "run" / g, agent_log) for g in games}
    traces = agent_trace_summary(Path(workdir) / "trace.jsonl")
    for g, t in zip(games, traces):
        per_game[g]["agent_modes"] = t
    return {"notebook": nb.name, "runner_exit": proc.returncode, "wall_s": round(wall, 1), "per_game": per_game,
            "backend": "vlm-standin" if backend_url else "mock", "backend_stats": stats, "mock_stats": stats, "agent_log_error_lines": [l for l in agent_log.splitlines() if ERROR_PATTERNS.search(l)][:12]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("notebooks", nargs="+", type=Path)
    ap.add_argument("--games", default=",".join(SAMPLE_GAMES))
    ap.add_argument("--minutes", type=float, default=1.0)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--port", type=int, default=8021)
    ap.add_argument("--score-mode", default="mixed", choices=["stagnant", "rising", "mixed"])
    ap.add_argument("--actor-ms", type=int, default=150)
    ap.add_argument("--coach-ms", type=int, default=2000)
    ap.add_argument("--backend-url", default=None, help="use an already running server (e.g. src/vlm_standin_server.py) instead of the mock")
    a = ap.parse_args()
    if "GGA_ROOT" not in os.environ:
        sys.exit("set GGA_ROOT (plus DISPLAY and PLAYWRIGHT_BROWSERS_PATH) as in .agents/skills/gga-local-eval-and-mirror")
    a.out.mkdir(parents=True, exist_ok=True)
    games = a.games.split(",")
    results = []
    for nb in a.notebooks:
        print(f"== {nb.name}", flush=True)
        r = run_notebook(nb, games, a.minutes, a.out, a.port, a.score_mode, a.actor_ms, a.coach_ms, a.backend_url)
        results.append(r)
        (a.out / "summary.json").write_text(json.dumps(results, indent=2))
        for g, m in r["per_game"].items():
            print(f"  {g:20s} {m['status']} steps={m['steps']} thought med/p95/max={m['thought_s_median']}/{m['thought_s_p95']}/"
                  f"{m['thought_s_max']} refused={m['refused_actions']} stuck={m['stuck_frame_fraction']} errs={m['agent_log_errors']}", flush=True)
        print("  backend:", json.dumps(r["backend_stats"])[:900], flush=True)


if __name__ == "__main__":
    main()
