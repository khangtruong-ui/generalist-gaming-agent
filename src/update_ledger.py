"""Write batch-2/3/4 entries and the real-model evaluation evidence into results/submissions_ledger.json.

    python3 src/update_ledger.py                # idempotent: rebuilds entries for sub_006..010 and adds kernel_eval to sub_001/004
    python3 src/update_ledger.py --submitted sub_006=<slug>:<version>:<message>      # record a competition submission

The ledger keeps one entry per submissions/sub_XXX.ipynb (keyed by `file`, see src/submission_utils.record_submission_ledger).
Sources of the numbers: results/local_eval/batch_b_mock/summary.json (mock plumbing run), results/kernel_eval*/<sub>/eval/summary.json
(real Qwen3.8-Flash-Next on an RTX PRO 6000 kernel session; src/kernel_eval.py), results/kaggle_runs/commit_*.json (submission records).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_submissions import DATA_SOURCES  # noqa: E402
from kernel_eval import load_run  # noqa: E402
from submission_utils import record_submission_ledger  # noqa: E402
from variants import VARIANTS_B, VARIANTS_C, VARIANTS_D  # noqa: E402
import kaggle_ops  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LEDGER = REPO / "results" / "submissions_ledger.json"
BASE = "kaggle:goodpjw2008/gga-digit-key-fix-lb-noise-study-lb-0-388 (v20)"


def kernel_eval_block(sub: str) -> dict | None:
    """Real-model evaluation summary for a sub (the newest results/kernel_eval*/<sub> with an eval/summary.json)."""
    runs = sorted(REPO.glob(f"results/kernel_eval*/{sub}"))
    for rd in reversed(runs):
        d = load_run(rd)
        if d.get("missing"):
            continue
        games = d.get("games", [])
        return {
            "kind": "REAL Qwen3.8-Flash-Next W4A16 + MTP drafter on SGLang, RTX PRO 6000 Blackwell kernel session (no game scores: the public kit has no score readers)",
            "run_dir": str(rd.relative_to(REPO)),
            "minutes_per_game": games[0].get("minutes") if games else None,
            "games": [g.get("game") for g in games],
            "startup_s": d.get("startup_s"), "vram_peak_mib": d.get("vram_peak_mib"),
            "gpu_util_mean_pct": d.get("util_mean"), "gpu_util_p95_pct": d.get("util_p95"),
            "games_ok": sum(1 for g in games if not g.get("error")),
            "per_game": {g["game"]: {"turns": g.get("turns"), "thought_s": g.get("thought_s"), "wall_latency_s": g.get("wall_latency_s"),
                                     "refused": g.get("refused"), "stuck_frac": g.get("stuck_frac"), "skip_wait_frac": g.get("skip_wait_frac"),
                                     "modes": g.get("modes"), "coach_replies": g.get("coach_replies"),
                                     "speed": (g.get("render") or {}).get("speed")} for g in games if "turns" in g},
        }
    return None


def mock_block(sub: str) -> dict | None:
    p = REPO / "results" / "local_eval" / "batch_b_mock" / "summary.json"
    if not p.exists():
        return None
    for r in json.loads(p.read_text()):
        if r["notebook"].startswith(sub):
            pg = r["per_game"]
            return {"kind": "MOCK model, plumbing only (no decision-quality information)", "games": len(pg), "minutes_per_game": 0.5,
                    "all_games_ok": all(g["status"] == "ok" for g in pg.values()),
                    "agent_log_errors": sum(g["agent_log_errors"] for g in pg.values()),
                    "refused_actions": sum(g["refused_actions"] for g in pg.values()),
                    "agent_step_median_s_by_game": {k: g["thought_s_median"] for k, g in pg.items()},
                    "agent_step_p95_s_by_game": {k: g["thought_s_p95"] for k, g in pg.items()},
                    "mock_stats": r.get("mock_stats")}
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--submitted", action="append", default=[], help="sub_006=slug:version:message")
    a = ap.parse_args()
    ledger = json.loads(LEDGER.read_text())
    by_file = {e["file"]: e for e in ledger["submissions"]}

    batches = [(VARIANTS_B, 6), (VARIANTS_C, 11), (VARIANTS_D, 14)]
    pairs = [(v, first + i) for variants, first in batches for i, v in enumerate(variants)]
    for v, num in pairs:
        f = f"sub_{num:03d}.ipynb"
        e = by_file.get(f, {})
        e.update({"file": f, "variant": v.key, "parent": v.parent, "features": list(v.features), "base": BASE,
                  "hypothesis": v.hypothesis, "decision_rule": v.success_metric, "risks": v.risks, "pinned_inputs": DATA_SOURCES,
                  "public_lb": e.get("public_lb")})
        e["local_eval"] = mock_block(f[:7]) or e.get("local_eval")
        ke = kernel_eval_block(f[:7])
        if ke:
            e["kernel_eval"] = ke
        e.setdefault("status", "ready, not yet submitted")
        by_file[f] = e

    for f in sorted(by_file):
        ke = kernel_eval_block(f[:7])
        if ke and f in by_file:
            by_file[f]["kernel_eval"] = ke
    if "sub_004.ipynb" in by_file and by_file["sub_004.ipynb"].get("kernel_eval"):
        by_file["sub_004.ipynb"]["kernel_eval_verdict"] = (
            "FAILS its own latency rule: actor p95 grew +0.14 (asteroid) / +0.19 (off_line) / +0.46 s (cavebots) vs sub_001 (limit ~0.15 s); "
            "startup 782 s on a slow-disk machine (see METHODOLOGY section 10.3). Still submittable as a read, but not a candidate to adopt on latency grounds.")

    for f in ("sub_011.ipynb", "sub_012.ipynb", "sub_013.ipynb"):
        if f in by_file:
            by_file[f]["status"] = "DISCARDED, never submitted: fast-start made the real startup 5x slower (model ready at ~2380-2556 s, limit 900 s; METHODOLOGY 11.2)"
    rerun = REPO / "results" / "kernel_eval" / "sub_001_rerun1"
    if "sub_001.ipynb" in by_file and rerun.exists():
        d = load_run(rerun)
        if not d.get("missing"):
            by_file["sub_001.ipynb"]["kernel_eval_rerun"] = {"run_dir": str(rerun.relative_to(REPO)), "startup_s": d.get("startup_s"),
                                                           "note": "second real-model run of the control (2026-12-17 01:14 UTC), same window as sub_014"}
    # public-LB reads from the competition API (read-only): by submission message
    reads = []
    try:
        for r in kaggle_ops.list_submissions():
            if "COMPLETE" in (r.get("status") or "").upper() and r.get("publicScore"):
                reads.append({"ref": r["ref"], "date": r["date"][:19], "description": r.get("description", ""), "public_lb": float(r["publicScore"])})
    except Exception as e:  # offline / CLI missing: keep the previous reads
        print("could not read submissions:", repr(e)[:100])
    for r in reads:
        m = __import__("re").match(r"(?:sub_|Submission )(\d{3})\b", r["description"])
        if m and f"sub_{m.group(1)}.ipynb" in by_file:
            e = by_file[f"sub_{m.group(1)}.ipynb"]
            e.setdefault("public_lb_reads", [])
            if r["ref"] not in [x["ref"] for x in e["public_lb_reads"]]:
                e["public_lb_reads"].append({**r, "mapping": "message names the notebook" if r["description"].startswith("sub_") else "inferred from the user's 'Submission NNN' message"})
            e["public_lb"] = round(sum(x["public_lb"] for x in e["public_lb_reads"]) / len(e["public_lb_reads"]), 3)
    if reads:
        ledger["public_lb_reads_all"] = reads

    # commit runs (kernel versions ready to submit) and competition submissions recorded by src/kaggle_ops.py
    runs = REPO / "results" / "kaggle_runs"
    if (runs / "submissions.jsonl").exists():
        for line in (runs / "submissions.jsonl").read_text().splitlines():
            r = json.loads(line)
            f = Path(r["notebook"]).name
            if f in by_file and r.get("commit_status") == "COMPLETE" and r.get("has_parquet"):
                by_file[f]["kaggle_kernel"] = {"slug": f"khangtruong1108/{r['slug']}", "version": int(r["version"]), "commit_run": "COMPLETE, submission.parquet written"}
                by_file[f]["status"] = "kernel version committed; competition submission " + ("see kaggle_submission" if by_file[f].get("kaggle_submission") else "not yet entered")
    if (runs / "submit_queue.jsonl").exists():
        for line in (runs / "submit_queue.jsonl").read_text().splitlines():
            r = json.loads(line)
            f = f"{r['name']}.ipynb"
            if f in by_file:
                if r.get("ok"):
                    by_file[f]["kaggle_submission"] = {"kernel": r["slug"], "version": int(r["version"]), "message": r["message"], "submitted_at_utc": r["submitted_at"]}
                    by_file[f]["status"] = "submitted; scored rerun pending (read the public LB with `python3 src/kaggle_ops.py subs`)"
                else:
                    by_file[f]["kaggle_submission_refused"] = r.get("error")

    for item in a.submitted:
        sub, rest = item.split("=", 1)
        slug, version, message = rest.split(":", 2)
        e = by_file[f"{sub}.ipynb"]
        e["kaggle_submission"] = {"kernel": slug, "version": int(version), "message": message}
        e["status"] = "submitted (scored rerun pending)"

    for e in by_file.values():
        rs = e.get("public_lb_reads") or []
        if rs:
            e["status"] = f"scored: {len(rs)} public read(s) {[x['public_lb'] for x in rs]}, mean {e['public_lb']} (single reads move +-0.04)"

    ledger["kaggle_reads"] = [   # public-LB reads of the user's own kernel `khangtruong1108/submission-game` (read-only API, 2026-12-16)
        {"version": 1, "submitted": "2026-12-15 15:29:57", "public_lb": 0.201, "notebook": "not recorded (sub_001 control is the likely content)",
         "note": "the only completed read so far; it is a solver-free notebook, so it is far below the ~0.36-0.39 of solver-using public notebooks"},
        {"version": 2, "submitted": "2026-12-15 22:33:41", "public_lb": 0.197, "notebook": "not recorded (sub_002 likely)"},
        {"version": 3, "submitted": "2026-12-15 22:34:26", "public_lb": 0.129, "notebook": "sub_003 (the live version's code cells are identical to sub_003: stagnation pivot) - UNVERIFIED mapping",
         "note": "0.129 vs 0.201/0.197 is -0.07, larger than the +-0.02..0.05 single-read noise: the stagnation pivot may hurt. sub_010 contains it."}]
    ledger["submissions"] = [by_file[k] for k in sorted(by_file)]
    LEDGER.write_text(json.dumps(ledger, indent=2) + "\n")
    print("ledger entries:", [e["file"] for e in ledger["submissions"]])


if __name__ == "__main__":
    main()
