"""A mock OpenAI-compatible chat server standing in for SGLang + Qwen3.8-Flash-Next (plumbing tests only).

    python3 src/mock_model_server.py --port 8001 --actor-ms 150 --coach-ms 2000 --score-mode stagnant

It answers the three request kinds the agent makes (fast actor line, coach plan, controller revision) with
format-correct but *meaningless* replies, deliberately including bad ones (empty, garbage, a controller that
raises) so the agent's fallbacks are exercised. GET /stats returns what it received (image counts per actor
call, whether the genre tactics / stagnation note reached the prompts) so a lever can be proven to fire.
"""

from __future__ import annotations

import argparse
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ACTOR_REPLIES = [
    "hold ArrowRight 400", "tap Space", "click 500 500", "hold a+Mouse 300 400 300", "hold ArrowUp",
    "tap Enter", "hold d 300; tap w", "wait 100", "this is not a command", "", "hold Mouse 500 500",
    "clicks 480 520 5", "tap 1", "move 700 300 200",
]

GOOD_CONTROLLER = """def control(s):
    p = s.me() or s.nearest(s.find((240, 240, 240)), 500, 500)
    foes = [f for f in s.find((200, 40, 40), tol=50) if not f.static]
    if not foes:
        return 'hold ArrowRight'
    f = s.nearest(foes, 500, 500)
    return f'hold Mouse {f.x} {f.y}'
"""
BAD_CONTROLLER = """def control(s):
    p = s.me()
    return 'hold Mouse ' + p.x
"""

STATS = {"requests": 0, "actor": 0, "plan": 0, "revise": 0, "actor_images": {}, "actor_pair_prompts": 0,
         "genre_tactics_in_system": 0, "stagnant_notes": 0, "score_values_sent": 0, "errors": 0}
LOCK = threading.Lock()
CFG: dict = {}


def classify(system: str) -> str:
    s = system.lstrip()
    if s.startswith("Review one controller"):
        return "revise"
    if "player and coach" in s[:400] or "Reply in exactly this format" in s:
        return "plan"
    return "actor"


def last_user_text(msgs: list) -> str:
    for m in reversed(msgs):
        if m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, list):
                return " ".join(p.get("text", "") for p in c if p.get("type") == "text")
            return str(c)
    return ""


def count_images(msgs: list) -> int:
    n = 0
    for m in msgs[-1:]:
        c = m.get("content")
        if isinstance(c, list):
            n += sum(1 for p in c if p.get("type") == "image_url")
    return n


def plan_reply(rng: random.Random, call_no: int) -> str:
    if CFG["score_mode"] == "stagnant":
        score = "120"
    elif CFG["score_mode"] == "rising":
        score = str(100 + 25 * call_no)
    else:  # mixed: rises for 3 calls, then flat
        score = str(100 + 25 * min(call_no, 3))
    screen = rng.choice(["Playfield with a player and enemies", "Game-over menu with a Retry button",
                         "Main menu with a Play button", "Grid board, turn-based"])
    mode = "turns" if "Grid" in screen else "live"
    code = {0: "none", 1: "```python\n" + GOOD_CONTROLLER + "```", 2: "keep", 3: "```python\n" + BAD_CONTROLLER + "```"}[call_no % 4]
    return (f"SCREEN: {screen}\nSCORE: {score}\nLEARNED: arrows move the player ?\nPLAN: keep shooting the red enemies\n"
            f"MODE: {mode}\nACT: {rng.choice(['click 500 500', 'hold ArrowRight', 'tap Space'])}\nCODE: {code}\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def _send(self, code: int, payload: bytes, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path.startswith("/health") or self.path.startswith("/v1/models"):
            self._send(200, b"ok", "text/plain")
        elif self.path.startswith("/stats"):
            with LOCK:
                self._send(200, json.dumps(STATS).encode())
        else:
            self._send(404, b"{}")

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            msgs = body.get("messages", [])
            system = str(msgs[0].get("content", "")) if msgs else ""
            kind = classify(system)
            user = last_user_text(msgs)
            thinking = bool((body.get("chat_template_kwargs") or {}).get("enable_thinking"))
            with LOCK:
                STATS["requests"] += 1
                STATS[kind] += 1
                n = STATS[kind]
                if kind == "actor":
                    k = str(count_images(msgs))
                    STATS["actor_images"][k] = STATS["actor_images"].get(k, 0) + 1
                    if "Two screenshots" in user:
                        STATS["actor_pair_prompts"] += 1
                if kind == "plan":
                    if "Falling blocks" in system:
                        STATS["genre_tactics_in_system"] += 1
                    if "SCORE STAGNANT" in user:
                        STATS["stagnant_notes"] += 1
                    if "Score readings so far" in user:
                        STATS["score_values_sent"] += 1
            rng = random.Random(CFG["seed"] + n * 7919 + sum(map(ord, kind)) % 97)
            time.sleep((CFG["coach_ms"] if kind == "plan" else CFG["actor_ms"] if kind == "actor" else CFG["actor_ms"] * 3) / 1000)
            if kind == "actor":
                content, reasoning = rng.choice(ACTOR_REPLIES), ""
            elif kind == "revise":
                content, reasoning = "SCREEN: playfield\nSCORE: ?\nLEARNED: unknown\nPROBE: none\nPLAN: keep\nMODE: live\nACT: hold ArrowRight\nCODE: keep\n", ""
            else:
                content = plan_reply(rng, n)
                reasoning = "Let me think about the screen and what changed. " * 8 if thinking else ""
            tokens = max(1, len(json.dumps(body)) // 4)
            resp = {"choices": [{"message": {"role": "assistant", "content": content, "reasoning_content": reasoning},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": tokens, "completion_tokens": len(content) // 4 + len(reasoning) // 4,
                              "prompt_tokens_details": {"cached_tokens": tokens // 2}}}
            self._send(200, json.dumps(resp).encode())
        except Exception as e:  # keep serving; the agent must cope with a failing model
            with LOCK:
                STATS["errors"] += 1
            self._send(500, json.dumps({"error": repr(e)}).encode())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--actor-ms", type=int, default=150)
    ap.add_argument("--coach-ms", type=int, default=2000)
    ap.add_argument("--score-mode", choices=["stagnant", "rising", "mixed"], default="mixed")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    CFG.update(actor_ms=a.actor_ms, coach_ms=a.coach_ms, score_mode=a.score_mode, seed=a.seed)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"mock model server on 127.0.0.1:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
