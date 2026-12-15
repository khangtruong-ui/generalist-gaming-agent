"""A small REAL vision-language model behind the OpenAI-style endpoint the GGA agent expects (stand-in for SGLang+Qwen3.8-Flash-Next).

    python3 src/vlm_standin_server.py --model /root/vlm_models/Qwen3-VL-4B-Instruct --port 8101 --gpus 0,1 --trace /tmp/vlm_trace.jsonl

Purpose: exercise the agent end to end with genuine free-form model text (parsing, controller code, coach format) on small GPUs
(2x Tesla T4, fp16). It is NOT the target model: a 4B instruct model without thinking mode, so scores/latency do not transfer.

Deliberate deviations from the real stack (all counted in /stats so reports can state them):
  * one replica per GPU: actor requests -> GPU `gpus[0]`, coach / revise requests -> GPU `gpus[1]` (the real server shares one GPU)
  * images are down-scaled to <= --max-pixels (token budget) and only the last --max-images of a request keep their pixels
  * coach conversation history is cut to the last --history-pairs exchanges (HF generate has no prefix cache; T4 prefill is slow)
  * no thinking mode: `reasoning_content` is always empty; coach reply length is capped at --coach-cap tokens
  * greedy for the actor, sampled (T=0.6) for the coach, as the agent requests
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import re
import statistics
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import torch
from PIL import Image

# Turing (T4, sm75) has no flash-attention kernel. HF asks SDPA for native grouped-query attention when no mask is given,
# which only flash/math support -> silent fallback to the O(L^2)-memory math kernel (OOM at ~4.5k tokens on a 15 GB card).
# Expanding the KV heads ourselves makes the memory-efficient kernel eligible (10k-token prompts then fit and run ~3x faster).
import transformers.integrations.sdpa_attention as _sdpa_attention  # noqa: E402
_sdpa_attention.use_gqa_in_sdpa = lambda *a, **k: False

sys.path.insert(0, str(Path(__file__).parent))
from mock_model_server import classify, count_images, last_user_text  # noqa: E402  (same request-kind logic)

VERBS = {"click", "rclick", "clicks", "move", "drag", "scroll", "tap", "hold", "wait", "clear", "type", "press", "skip"}
CFG: dict = {}
LOCK = threading.Lock()
STATS: dict = {}
TRACE_LOCK = threading.Lock()


def reset_stats() -> None:
    STATS.clear()
    STATS.update({"requests": 0, "actor": 0, "plan": 0, "revise": 0, "errors": 0, "oom": 0, "actor_images": {},
                  "actor_pair_prompts": 0, "genre_tactics_in_system": 0, "stagnant_notes": 0, "score_values_sent": 0,
                  "actor_valid_format": 0, "actor_empty": 0, "plan_fields_ok": 0, "plan_has_code_block": 0,
                  "plan_finish_length": 0, "plan_missing_screen": 0, "images_downscaled": 0, "history_pairs_cut": 0,
                  "latency_s": {"actor": [], "plan": [], "revise": []}, "prompt_tokens": {"actor": [], "plan": [], "revise": []},
                  "completion_tokens": {"actor": [], "plan": [], "revise": []}})


class Replica:
    def __init__(self, path: str, gpu: int):
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.gpu = gpu
        self.device = f"cuda:{gpu}"
        self.processor = AutoProcessor.from_pretrained(path)
        self.model = AutoModelForImageTextToText.from_pretrained(path, dtype=torch.float16, device_map={"": gpu}, attn_implementation="sdpa").eval()
        self.lock = threading.Lock()

    def generate(self, messages: list, max_new: int, temperature: float, top_p: float, top_k: int, stop_newline: bool):
        inputs = self.processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, return_dict=True, return_tensors="pt")
        inputs = {k: (v.to(self.device) if hasattr(v, "to") else v) for k, v in inputs.items()}
        n_in = int(inputs["input_ids"].shape[1])
        kw = dict(max_new_tokens=max_new, do_sample=temperature > 0)
        if temperature > 0:
            kw.update(temperature=temperature, top_p=top_p, top_k=top_k)
        if stop_newline:
            kw.update(stop_strings=["\n"], tokenizer=self.processor.tokenizer)
        with self.lock, torch.inference_mode():
            out = self.model.generate(**inputs, **kw)
        new = out[0, n_in:]
        text = self.processor.tokenizer.decode(new, skip_special_tokens=True)
        finish = "length" if len(new) >= max_new and not bool((new == self.processor.tokenizer.eos_token_id).any()) else "stop"
        return text, n_in, int(len(new)), finish


def data_url_to_image(url: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB")


def fit_pixels(im: Image.Image, max_pixels: int) -> Image.Image:
    w, h = im.size
    if w * h > max_pixels:
        s = (max_pixels / (w * h)) ** 0.5
        im = im.resize((max(64, int(w * s)), max(64, int(h * s))), Image.LANCZOS)
        with LOCK:
            STATS["images_downscaled"] += 1
    return im


def convert_messages(msgs: list, kind: str) -> list:
    """OpenAI-style messages -> HF chat messages with down-scaled images and trimmed history."""
    sys_msg, rest = msgs[0], msgs[1:]
    cut = 0
    keep = 2 * CFG["history_pairs"] + 1
    if kind == "plan" and len(rest) > keep:
        cut = (len(rest) - keep) // 2
        rest = rest[-keep:]
        with LOCK:
            STATS["history_pairs_cut"] += cut
    # allow pixels only in the newest messages (last --max-images images overall, newest first)
    budget = CFG["max_images"]
    allow = {}
    for mi in range(len(rest) - 1, -1, -1):
        c = rest[mi].get("content")
        if isinstance(c, list):
            for pi in range(len(c) - 1, -1, -1):
                if c[pi].get("type") == "image_url":
                    allow[(mi, pi)] = budget > 0
                    budget -= 1
    out = [{"role": "system", "content": [{"type": "text", "text": str(sys_msg.get("content", ""))}]}]
    for mi, m in enumerate(rest):
        role = m.get("role", "user")
        c = m.get("content")
        parts = []
        if isinstance(c, list):
            for pi, p in enumerate(c):
                if p.get("type") == "image_url":
                    if allow.get((mi, pi)):
                        parts.append({"type": "image", "image": fit_pixels(data_url_to_image(p["image_url"]["url"]), CFG["max_pixels"])})
                    else:
                        parts.append({"type": "text", "text": "[earlier screenshot omitted]"})
                else:
                    parts.append({"type": "text", "text": p.get("text", "")})
        else:
            parts.append({"type": "text", "text": str(c or "")})
        out.append({"role": role, "content": parts})
    return out


def pct(v, q):
    if not v:
        return None
    s = sorted(v)
    return round(s[min(len(s) - 1, int(round(q * (len(s) - 1))))], 3)


def summarize(stats: dict) -> dict:
    s = json.loads(json.dumps(stats))
    for key in ("latency_s", "prompt_tokens", "completion_tokens"):
        s[key] = {k: ({"n": len(v), "median": round(statistics.median(v), 3), "p95": pct(v, 0.95), "max": round(max(v), 3)} if v else {"n": 0})
                  for k, v in stats[key].items()}
    return s


def trace(rec: dict) -> None:
    if CFG.get("trace"):
        with TRACE_LOCK, open(CFG["trace"], "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, payload: bytes, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path.startswith("/health") or self.path.startswith("/v1/models"):
            self._send(200, b"ok", "text/plain")
        elif self.path.startswith("/stats"):
            with LOCK:
                self._send(200, json.dumps(summarize(STATS)).encode())
        elif self.path.startswith("/reset"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            with LOCK:
                reset_stats()
                if q.get("trace"):
                    CFG["trace"] = q["trace"][0]
            self._send(200, b"reset", "text/plain")
        else:
            self._send(404, b"{}")

    def do_POST(self):
        t0 = time.time()
        kind = "actor"
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            msgs = body.get("messages", [])
            system = str(msgs[0].get("content", "")) if msgs else ""
            kind = classify(system)
            user = last_user_text(msgs)
            with LOCK:
                STATS["requests"] += 1
                STATS[kind] += 1
                if kind == "actor":
                    k = str(count_images(msgs))
                    STATS["actor_images"][k] = STATS["actor_images"].get(k, 0) + 1
                    STATS["actor_pair_prompts"] += int("Two screenshots" in user)
                if kind == "plan":
                    STATS["genre_tactics_in_system"] += int("Falling blocks" in system)
                    STATS["stagnant_notes"] += int("SCORE STAGNANT" in user)
                    STATS["score_values_sent"] += int("Score readings so far" in user)
            temp = float(body.get("temperature", 0.0) or 0.0)
            replica = REPLICAS[0] if kind == "actor" else REPLICAS[-1]
            max_new = int(body.get("max_tokens", 64))
            max_new = min(max_new, CFG["actor_cap"] if kind == "actor" else CFG["coach_cap"])
            hf = convert_messages(msgs, kind)
            text, n_in, n_out, finish = replica.generate(hf, max_new, temp, float(body.get("top_p", 1.0) or 1.0),
                                                         int(body.get("top_k", 0) or 0) or 20, stop_newline=bool(body.get("stop")))
            text = text.split("\n")[0] if body.get("stop") else text
            dt = time.time() - t0
            with LOCK:
                STATS["latency_s"][kind].append(dt)
                STATS["prompt_tokens"][kind].append(n_in)
                STATS["completion_tokens"][kind].append(n_out)
                if kind == "actor":
                    first = re.split(r"[\s;]", text.strip(), 1)[0].lower() if text.strip() else ""
                    STATS["actor_valid_format"] += int(first in VERBS)
                    STATS["actor_empty"] += int(not text.strip())
                elif kind == "plan":
                    up = text.upper()
                    STATS["plan_fields_ok"] += int(all(f in up for f in ("SCREEN", "PLAN", "ACT")))
                    STATS["plan_has_code_block"] += int("```" in text)
                    STATS["plan_finish_length"] += int(finish == "length")
                    STATS["plan_missing_screen"] += int("SCREEN" not in up)
            trace({"kind": kind, "latency_s": round(dt, 2), "prompt_tokens": n_in, "completion_tokens": n_out, "finish": finish,
                   "images": count_images(msgs), "reply": text[:1500]})
            resp = {"choices": [{"message": {"role": "assistant", "content": text, "reasoning_content": ""}, "finish_reason": finish}],
                    "usage": {"prompt_tokens": n_in, "completion_tokens": n_out, "prompt_tokens_details": {"cached_tokens": 0}}}
            self._send(200, json.dumps(resp).encode())
        except Exception as e:  # keep serving; the agent must cope with a failing model
            with LOCK:
                STATS["errors"] += 1
                STATS["oom"] += int("out of memory" in repr(e).lower())
            trace({"kind": kind, "error": repr(e)[:300]})
            torch.cuda.empty_cache()
            self._send(500, json.dumps({"error": repr(e)[:300]}).encode())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--port", type=int, default=8101)
    ap.add_argument("--gpus", default="0,1", help="actor GPU,coach GPU (same number twice = share one GPU)")
    ap.add_argument("--max-pixels", type=int, default=360_000)
    ap.add_argument("--max-images", type=int, default=6)
    ap.add_argument("--history-pairs", type=int, default=3)
    ap.add_argument("--actor-cap", type=int, default=56)
    ap.add_argument("--coach-cap", type=int, default=450)
    ap.add_argument("--trace", default=None)
    a = ap.parse_args()
    CFG.update(max_pixels=a.max_pixels, max_images=a.max_images, history_pairs=a.history_pairs,
               actor_cap=a.actor_cap, coach_cap=a.coach_cap, trace=a.trace)
    reset_stats()
    gpus = [int(g) for g in a.gpus.split(",")]
    global REPLICAS
    REPLICAS = []
    for g in gpus:
        t = time.time()
        r = REPLICAS[0] if REPLICAS and REPLICAS[0].gpu == g else Replica(a.model, g)
        REPLICAS.append(r)
        print(f"replica on GPU {g} ready in {time.time() - t:.0f}s", flush=True)
    # warm-up so the first real request does not pay kernel/JIT start-up
    dummy = Image.new("RGB", (640, 400), (40, 44, 52))
    for r in dict.fromkeys(REPLICAS):
        msg = [{"role": "user", "content": [{"type": "image", "image": dummy}, {"type": "text", "text": "Say ok."}]}]
        print("warm-up:", r.generate(msg, 6, 0.0, 1.0, 1, False)[0].strip()[:40], flush=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"vlm stand-in server on 127.0.0.1:{a.port} (actor GPU {gpus[0]}, coach GPU {gpus[-1]})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
