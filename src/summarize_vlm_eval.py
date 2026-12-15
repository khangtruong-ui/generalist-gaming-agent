"""Turn local_eval.py summaries (VLM stand-in runs) into compact Markdown + JSON tables.

    python3 src/summarize_vlm_eval.py results/vlm_standin/rep1 results/vlm_standin/rep2 --out results/vlm_standin/report.md
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

NAMES = {"sub_001.ipynb": "001 clean-control", "sub_002.ipynb": "002 genre-tactics", "sub_003.ipynb": "003 stagnation-pivot",
         "sub_004.ipynb": "004 two-frame-actor", "sub_005.ipynb": "005 combined"}
GAMES = ["asteroid_capitalist", "blarglike", "cavebots", "off_line"]


def load(rep_dir: Path) -> dict:
    return {r["notebook"]: r for r in json.loads((rep_dir / "summary.json").read_text())}


def fnum(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def lat(stats: dict, kind: str) -> str:
    d = stats["latency_s"].get(kind, {})
    return "-" if not d.get("n") else f"{d['median']:.1f}/{d['p95']:.1f}/{d['max']:.1f} (n={d['n']})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("reps", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    reps = [load(r) for r in a.reps]
    L = []
    L.append("### 1. Format validity and failures (real 4B VLM; aggregated over all games and repetitions)\n")
    L.append("| Notebook | actor calls | valid command | empty | coach calls | coach fields ok | with code block | cut off (length) | OOM/errors | revise calls |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for nb in NAMES:
        agg = {k: 0 for k in ("actor", "actor_valid_format", "actor_empty", "plan", "plan_fields_ok", "plan_has_code_block", "plan_finish_length", "errors", "revise")}
        for rep in reps:
            if nb in rep:
                for k in agg:
                    agg[k] += rep[nb]["backend_stats"].get(k, 0)
        L.append(f"| {NAMES[nb]} | {agg['actor']} | {agg['actor_valid_format']} ({100 * agg['actor_valid_format'] / max(1, agg['actor']):.0f}%) | {agg['actor_empty']} | "
                 f"{agg['plan']} | {agg['plan_fields_ok']} ({100 * agg['plan_fields_ok'] / max(1, agg['plan']):.0f}%) | {agg['plan_has_code_block']} | "
                 f"{agg['plan_finish_length']} | {agg['errors']} | {agg['revise']} |")
    L.append("\n### 2. Lever wiring (did the change reach the real model?)\n")
    L.append("| Notebook | genre tactics in coach system prompt | actor calls with 2 images | 'Two screenshots' prompts | 'SCORE STAGNANT' notes | score readings sent |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for nb in NAMES:
        g = p2 = pair = st = sc = 0
        for rep in reps:
            if nb in rep:
                b = rep[nb]["backend_stats"]
                g += b["genre_tactics_in_system"]; p2 += b["actor_images"].get("2", 0); pair += b["actor_pair_prompts"]
                st += b["stagnant_notes"]; sc += b["score_values_sent"]
        L.append(f"| {NAMES[nb]} | {g} | {p2} | {pair} | {st} | {sc} |")
    L.append("\n### 3. Latency on 2x Tesla T4 (seconds, median/p95/max; request time at the server, includes prefill)\n")
    L.append("| Notebook | actor (1 GPU) | coach (other GPU) | actor prompt tokens (median) | coach prompt tokens (median/max) |")
    L.append("|---|---|---|---:|---:|")
    for nb in NAMES:
        acts, plans, ap_tok, pl_tok = [], [], [], []
        # pool the medians across reps for a compact view (per-rep detail lives in the JSON summaries)
        for rep in reps:
            if nb in rep:
                s = rep[nb]["backend_stats"]
                if s["latency_s"]["actor"].get("n"): acts.append(s["latency_s"]["actor"])
                if s["latency_s"]["plan"].get("n"): plans.append(s["latency_s"]["plan"])
                if s["prompt_tokens"]["actor"].get("n"): ap_tok.append(s["prompt_tokens"]["actor"]["median"])
                if s["prompt_tokens"]["plan"].get("n"): pl_tok.append((s["prompt_tokens"]["plan"]["median"], s["prompt_tokens"]["plan"]["max"]))
        def cell(ds):
            return "-" if not ds else f"{statistics.mean(d['median'] for d in ds):.1f}/{statistics.mean(d['p95'] for d in ds):.1f}/{max(d['max'] for d in ds):.1f}"
        L.append(f"| {NAMES[nb]} | {cell(acts)} | {cell(plans)} | {statistics.mean(ap_tok):.0f} | "
                 f"{statistics.mean(m for m, _ in pl_tok):.0f} / {max(x for _, x in pl_tok):.0f} |" if ap_tok and pl_tok else f"| {NAMES[nb]} | {cell(acts)} | {cell(plans)} | - | - |")
    L.append("\n### 4. Agent behaviour per game (mode histogram of the agent's own decisions; rep1 | rep2)\n")
    L.append("`act`=actor model call, `repeat`=reused last good program, `commit`=waiting for a program to finish, `ctl`=coach-written controller, "
             "`turn*`=turn-based handling, `unstick`=scripted probe, `no-model`=server not ready.\n")
    L.append("| Notebook | Game | steps | modes (rep1) | controller starts/rejects (rep1) | steps | modes (rep2) | controller starts/rejects (rep2) |")
    L.append("|---|---|---:|---|---|---:|---|---|")
    for nb in NAMES:
        for g in GAMES:
            cells = []
            for rep in reps[:2]:
                m = rep.get(nb, {}).get("per_game", {}).get(g, {}).get("agent_modes")
                if not m:
                    cells += ["-", "-", "-"]
                    continue
                modes = ", ".join(f"{k}:{v}" for k, v in sorted(m["modes"].items(), key=lambda kv: -kv[1])[:5])
                cells += [str(m["steps"]), modes, f"{m['ctl_start']}/{m['ctl_reject']}"]
            L.append(f"| {NAMES[nb]} | {g} | " + " | ".join([cells[0], cells[1], cells[2], cells[3] if len(cells) > 3 else "-", cells[4] if len(cells) > 4 else "-", cells[5] if len(cells) > 5 else "-"]) + " |")
    L.append("\n### 5. Per-run outcome (3 min requested; the public kit withholds score readers, so there is NO ground-truth score locally)\n")
    L.append("`speed` = game seconds per wall second (1.0 = real time); <1 means this 4-CPU box could not render the game at full rate, so the agent saw fewer game-seconds. "
             "Cells are rep1 / rep2.\n")
    L.append("| Notebook | Game | status | decisions | game speed | stuck-frame frac | refused |")
    L.append("|---|---|---|---:|---|---|---|")
    for nb in NAMES:
        for g in GAMES:
            rows = [rep.get(nb, {}).get("per_game", {}).get(g) for rep in reps[:2]]
            if not any(rows):
                continue
            def col(f):
                return " / ".join("-" if not r else str(r.get(f)) for r in rows)
            def speed(r):
                return "-" if not r or r.get("speed") is None else f"{r['speed']:.2f}"
            L.append(f"| {NAMES[nb]} | {g} | {'/'.join(str(r.get('status')) if r else '-' for r in rows)} | {col('steps')} | {' / '.join(speed(r) for r in rows)} | {col('stuck_frame_fraction')} | {col('refused_actions')} |")
    a.out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(a.out, len("\n".join(L)), "chars")


if __name__ == "__main__":
    main()
