"""Turn a submissions/sub_XXX.ipynb into an in-kernel *evaluation* notebook for the RTX PRO 6000, run it, summarize it.

    python3 src/kernel_eval.py build submissions/sub_001.ipynb --minutes 10 -o /tmp/eval_001.ipynb
    python3 src/kernel_eval.py run submissions/sub_001.ipynb submissions/sub_003.ipynb --minutes 10 --games all
    python3 src/kernel_eval.py summarize results/kernel_eval/sub_001 [more dirs] --out results/kernel_eval/report.md

`run` pushes one kernel per notebook (<= 2 GPU sessions at once, src/kaggle_ops.py), waits, fetches `eval/` + log into
results/kernel_eval/<sub>/ and returns when all are done. The eval notebook differs from the submission in exactly two ways:
`FULL_COMMIT = True` (the commit run starts the real model server) and the serve + demo cells are replaced by
src/kernel_eval_cell.py (plays the games through gga.game.Game and writes eval/). Everything the agent does is the
submission's own code, so a measured latency/refusal/startup number is a property of that submission.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).parent))
import kaggle_ops  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SAMPLE_GAMES = ["asteroid_capitalist", "blarglike", "cavebots", "off_line"]
EXTRA_DIR = Path(__file__).parent / "extra_games"
EXTRA_GAMES = sorted(json.loads((EXTRA_DIR / "manifest.json").read_text(encoding="utf-8"))["games"])
EXTRA_DATASET = "khangtruong1108/gga-extra-games"          # built by src/extra_games/publish.py
CELL = (Path(__file__).parent / "kernel_eval_cell.py").read_text(encoding="utf-8")

OVERLAY_CELL = '''# [kernel-eval] overlay GGA root: kit + extra games with score readers (src/extra_games/overlay.py), BEFORE anything imports gga.
{overlay_src}

_extra = next(Path('/kaggle/input').rglob('games_extra.json')).parent
_root = build_overlay(harness, _extra, '/kaggle/working/ggaroot')
sys.path.insert(0, str(_root))
os.environ['GGA_ROOT'] = str(_root)
import importlib; importlib.invalidate_caches()
assert 'gga' not in sys.modules, 'gga was imported before the overlay: move this cell up'
print('overlay GGA root:', _root, '| extra games:', sorted(json.loads((_extra / 'games_extra.json').read_text())['games']))
'''


def resolve_games(spec: str) -> List[str]:
    """'all' = the 4 sample games (legacy), 'extra' = the 8 extra games, 'bench' = both, else a comma list."""
    return {"all": SAMPLE_GAMES, "extra": EXTRA_GAMES, "bench": SAMPLE_GAMES + EXTRA_GAMES}.get(spec) or spec.split(",")


def build_eval_notebook(sub_path: str | Path, games: List[str], minutes: float) -> dict:
    nb = json.loads(Path(sub_path).read_text(encoding="utf-8"))
    cells, out = nb["cells"], []
    hit = {"flag": False, "serve": False, "demo": False}
    need_overlay = any(g in EXTRA_GAMES for g in games)
    for c in cells:
        cid, src = c.get("id"), "".join(c["source"])
        if cid == "gga-config":
            assert "FULL_COMMIT = False" in src, "config cell changed: cannot enable FULL_COMMIT"
            c["source"] = src.replace("FULL_COMMIT = False", "FULL_COMMIT = True", 1)
            hit["flag"] = True
            out.append(c)
            if need_overlay:
                overlay_src = (EXTRA_DIR / "overlay.py").read_text(encoding="utf-8").replace("from __future__ import annotations\n", "")
                out.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "id": "gga-overlay",
                            "source": OVERLAY_CELL.format(overlay_src=overlay_src)})
            continue
        elif cid == "gga-serve":
            hit["serve"] = True
            continue
        elif cid == "gga-demo":
            hit["demo"] = True
            cell = dict(c)
            body = CELL.replace("EVAL_GAMES = ['asteroid_capitalist', 'blarglike', 'cavebots', 'off_line']", f"EVAL_GAMES = {games!r}", 1)
            body = body.replace("EVAL_MINUTES = 10.0 ", f"EVAL_MINUTES = {float(minutes)!r} ", 1)
            cell["source"] = body
            cell["id"] = "gga-kernel-eval"
            out.append(cell)
            continue
        out.append(c)
    assert all(hit.values()), f"expected cells missing in {sub_path}: {hit}"
    nb["cells"] = out
    return nb


def build_io_probe_notebook() -> dict:
    """A notebook (same pinned inputs as the submissions) whose only cell is src/kernel_io_probe_cell.py."""
    nb = json.loads((REPO / "submissions" / "sub_001.ipynb").read_text(encoding="utf-8"))
    cell = {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "id": "gga-kernel-io-probe",
            "source": (Path(__file__).parent / "kernel_io_probe_cell.py").read_text(encoding="utf-8")}
    nb["cells"] = [cell]
    return nb


def io_probe_job(out_root: Path) -> dict:
    return dict(name="io_probe", slug="gga-io-probe", title="gga io probe", notebook_obj=build_io_probe_notebook(),
                fetch_dir=str(out_root / "io_probe"), max_wait_s=3 * 3600, work_dir=str(REPO / "results" / "kaggle_runs" / "gga-io-probe" / "pkg"))


def kernel_name(sub_path: str | Path, minutes: float, games: List[str]) -> tuple[str, str]:
    stem = Path(sub_path).stem.replace("sub_", "")
    tag = f"{minutes:g}m" + ("" if games == SAMPLE_GAMES else f"-{len(games)}g")
    title = f"gga eval {stem} {tag}"
    return kaggle_ops.slugify(title), title


def make_job(sub_path: str | Path, games: List[str], minutes: float, out_root: Path, *, submit_msg: str | None = None) -> dict:
    slug, title = kernel_name(sub_path, minutes, games)
    return dict(name=Path(sub_path).stem, slug=slug, title=title, notebook_obj=build_eval_notebook(sub_path, games, minutes),
                fetch_dir=str(out_root / Path(sub_path).stem), max_wait_s=int((minutes * len(games) + 45) * 60 + 4 * 3600),   # + up to 4 h of queue (15-130 min seen)
                extra_sources={"dataset_sources": [EXTRA_DATASET]} if any(g in EXTRA_GAMES for g in games) else None,
                work_dir=str(REPO / "results" / "kaggle_runs" / slug / "pkg"))


# ------------------------------------------------------------------------------------------------------- summary
def gpu_stats(run_dir: Path) -> Dict:
    """Peak VRAM (MiB), mean / p95 util (%) from eval/gpu.csv, recomputed here so a bug in the in-kernel helper cannot mislead."""
    import csv
    p = run_dir / "eval" / "gpu.csv"
    if not p.exists():
        return {}
    rows = [r for r in csv.DictReader(open(p)) if r.get("mem_used_mib")]
    mem = [float(r["mem_used_mib"]) for r in rows]
    util = sorted(float(r["util_gpu_pct"]) for r in rows if float(r["mem_used_mib"]) > 20000)   # while the model is loaded
    return {"vram_peak_mib": max(mem) if mem else None, "util_mean": round(sum(util) / len(util), 1) if util else None,
            "util_p95": util[int(0.95 * (len(util) - 1))] if util else None}


def load_run(run_dir: Path) -> Dict:
    p = run_dir / "eval" / "summary.json"
    if not p.exists():
        return {"dir": str(run_dir), "missing": True}
    d = json.loads(p.read_text())
    d["dir"] = str(run_dir)
    d.update(gpu_stats(run_dir))   # authoritative: overrides the in-kernel vram_peak_mib
    return d


def summarize(run_dirs: List[Path]) -> str:
    coach = ["| run | game | coach calls | busy (share of episode) | fallback share | cached prompt share | trims | think budget end | ctl rejected / held / watchdog / turn-ban |",
             "| :-- | :-- | --: | --: | --: | --: | --: | --: | :-- |"]
    rows = ["| run | game | score [0,1] (raw) | turns | thought p50 / p95 / max (s) | wall_latency p50 / p95 (s) | refused | stuck | skip/wait | speed | modes |",
            "| :-- | :-- | :-- | --: | :-- | :-- | --: | --: | --: | --: | :-- |"]
    head = ["| run | startup (s) | model ready | peak VRAM (MiB) | GPU util mean / p95 (%) | games ok | turns total | coach calls | notebook wall (min) |", "| :-- | --: | :-: | --: | --: | --: | --: | --: | --: |"]
    for rd in run_dirs:
        d = load_run(rd)
        name = Path(rd).name
        if d.get("missing"):
            head.append(f"| {name} | - | - | - | - | missing | - | - | - |")
            continue
        games = d.get("games", [])
        ok = sum(1 for g in games if not g.get("error"))
        turns = sum(g.get("turns", 0) for g in games)
        head.append(f"| {name} | {d.get('startup_s')} | {d.get('games') is not None} | {d.get('vram_peak_mib')} | {d.get('util_mean')} / {d.get('util_p95')} | {ok}/{len(games)} | {turns} | "
                    f"{(d.get('coach_stats') or {}).get('calls')} | {round((d.get('notebook_wall_s') or 0) / 60, 1)} |")
        for g in games:
            if g.get("error") and "turns" not in g:
                rows.append(f"| {name} | {g.get('game')} | ERROR {g['error'][:60]} | | | | | | | | |")
                continue
            t, w = g.get("thought_s") or {}, g.get("wall_latency_s") or {}
            f = lambda x: "-" if x is None else f"{x:.2f}"
            cg, os_ = g.get("coach_game") or {}, g.get("ours_stats") or {}
            coach.append(f"| {name} | {g['game']} | {cg.get('calls')} | {g.get('coach_busy_frac')} | {g.get('coach_fallback_frac')} | {g.get('coach_cached_frac')} | "
                         f"{cg.get('trims')} | {(g.get('coach_stats') or {}).get('think_budget')} | "
                         f"{os_.get('ctl_rejected', 0)} / {os_.get('ctl_held', 0)} / {os_.get('ctl_watchdog', 0)} / {os_.get('turn_ban', 0)} |")
            sc = "-" if g.get("score") is None else f"{g['score']:.3f} ({g.get('raw_best'):g})"
            rows.append(f"| {name} | {g['game']} | {sc} | {g['turns']} | {f(t.get('median'))} / {f(t.get('p95'))} / {f(t.get('max'))} | "
                        f"{f(w.get('median'))} / {f(w.get('p95'))} | {g['refused']} | {g['stuck_frac']} | {g['skip_wait_frac']} | "
                        f"{(g.get('render') or {}).get('speed')} | {g.get('modes')} |")
    return "\n".join(head) + "\n\n" + "\n".join(rows) + "\n\n" + "\n".join(coach) + "\n"


def write_gpu_summary(run_dirs: List[Path], out: Path) -> None:
    """Merge the kernel evaluations' VRAM / utilisation into results/gpu_telemetry_summary.json (key kernel_eval_<run>)."""
    data = json.loads(out.read_text()) if out.exists() else {}
    for rd in run_dirs:
        d = load_run(rd)
        if d.get("missing"):
            continue
        data[f"kernel_eval_{Path(rd).name}"] = {
            "gpu": (d.get("gpu") or [[None]])[0][0], "startup_s": d.get("startup_s"), "vram_peak_mib": d.get("vram_peak_mib"),
            "vram_total_mib": 97887, "gpu_util_mean_pct_model_loaded": d.get("util_mean"), "gpu_util_p95_pct": d.get("util_p95"),
            "source": f"{rd}/eval/gpu.csv (nvidia-smi every 3 s inside the kernel)"}
    out.write_text(json.dumps(data, indent=2) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("sub"); b.add_argument("-o", required=True)
    r = sub.add_parser("run"); r.add_argument("subs", nargs="+"); r.add_argument("--out", default=str(REPO / "results" / "kernel_eval"))
    r.add_argument("--with-io-probe", action="store_true", help="run the weight-read throughput probe first (a short session)")
    io = sub.add_parser("io-probe"); io.add_argument("--out", default=str(REPO / "results" / "kernel_eval"))
    s = sub.add_parser("summarize"); s.add_argument("dirs", nargs="+"); s.add_argument("--out"); s.add_argument("--gpu-summary", help="also merge VRAM/util into this JSON (results/gpu_telemetry_summary.json)")
    for p in (b, r):
        p.add_argument("--minutes", type=float, default=10.0)
        p.add_argument("--games", default="all", help="'all' (4 public sample games, unscored locally), 'extra' (8 extra games WITH scores), 'bench' (both) or a comma list")
    a = ap.parse_args()
    if a.cmd == "summarize":
        txt = summarize([Path(d) for d in a.dirs])
        print(txt)
        if a.out:
            Path(a.out).write_text(txt)
        if a.gpu_summary:
            write_gpu_summary([Path(d) for d in a.dirs], Path(a.gpu_summary))
        return
    if a.cmd == "io-probe":
        print(json.dumps(kaggle_ops.run_jobs([io_probe_job(Path(a.out))], 1), indent=1))
        return
    games = resolve_games(a.games)
    if a.cmd == "build":
        Path(a.o).write_text(json.dumps(build_eval_notebook(a.sub, games, a.minutes)))
        print("wrote", a.o)
    else:
        jobs = ([io_probe_job(Path(a.out))] if a.with_io_probe else []) + [make_job(s, games, a.minutes, Path(a.out)) for s in a.subs]
        res = kaggle_ops.run_jobs(jobs)
        for x in res:
            print(x["name"], x["final_status"], f"{x['wall_s']}s", x["fetched_to"])


if __name__ == "__main__":
    main()
