"""Scores of in-kernel evaluations (the extra games have page-side readers) and paired comparisons between candidates.

    python3 src/score_report.py show results/kernel_eval/sub_018 [more run dirs]
    python3 src/score_report.py compare --a results/kernel_eval/sub_018 results/kernel_eval/sub_018_run2 \\
                                        --b results/kernel_eval/sub_016 results/kernel_eval/sub_016_run2

A run dir holds eval/summary.json (src/kernel_eval_cell.py). A game without a reader (the 4 sample games) has score None and is left
out; a scored game that was not played counts 0 (the leaderboard rule). `compare` pairs the two sides by game (mean over each side's
runs), reports the mean difference with a 95% t interval over games and a sign count, and says plainly when the evidence is too thin:
8 games x 1 run each cannot separate candidates that differ by less than the run-to-run spread, which is printed too.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional


_MANIFEST = Path(__file__).parent / "extra_games" / "manifest.json"


def _current_score(game: str, raw, stored):
    """Score from the raw best value under the CURRENT references of src/extra_games/manifest.json (floor 0, maximize), so runs made
    against different dataset versions compare on one scale. Falls back to the stored score for anything unknown."""
    try:
        sc = json.loads(_MANIFEST.read_text())["games"][game]["scoring"]
        if raw is None:
            return 0.0 if stored is not None else None
        return max(0.0, min(1.0, float(raw) / float(sc["reference"]))) if sc.get("direction", "maximize") == "maximize" else stored
    except (OSError, KeyError, ValueError):
        return stored


def run_scores(run_dir: Path) -> Dict[str, Optional[float]]:
    p = Path(run_dir) / "eval" / "summary.json"
    d = json.loads(p.read_text())
    return {g["game"]: _current_score(g["game"], g.get("raw_best"), g.get("score"))
            for g in d.get("games", []) if "game" in g and g.get("scored", g.get("score") is not None)}


def t975(df: int) -> float:
    z = 1.959963985   # Cornish-Fisher expansion, same as gga.scoring.t975
    return (z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)
            + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * df**3))


def side_means(runs: List[Path]) -> Dict[str, float]:
    per: Dict[str, List[float]] = {}
    for r in runs:
        for g, s in run_scores(r).items():
            per.setdefault(g, []).append(0.0 if s is None else float(s))
    return {g: statistics.fmean(v) for g, v in per.items()}


def compare(a_runs: List[Path], b_runs: List[Path]) -> dict:
    a, b = side_means(a_runs), side_means(b_runs)
    games = sorted(set(a) & set(b))
    if not games:
        raise ValueError("the two sides share no scored game")
    d = [a[g] - b[g] for g in games]
    n, mean = len(d), statistics.fmean(d)
    out = {"games": games, "mean_a": statistics.fmean(a[g] for g in games), "mean_b": statistics.fmean(b[g] for g in games),
           "diff": mean, "better": sum(x > 1e-9 for x in d), "worse": sum(x < -1e-9 for x in d), "per_game": dict(zip(games, d))}
    if n >= 3:
        half = t975(n - 1) * statistics.stdev(d) / math.sqrt(n)
        out["ci95"] = (mean - half, mean + half)
    for name, runs in (("a", a_runs), ("b", b_runs)):      # what one candidate does against itself
        if len(runs) > 1:
            means = [statistics.fmean(0.0 if (s := run_scores(r).get(g)) is None else s for g in games) for r in runs]
            out[f"run_means_{name}"] = means
            out[f"run_spread_{name}"] = max(means) - min(means)
    spread = max([out.get("run_spread_a", 0.0), out.get("run_spread_b", 0.0)])
    out["verdict"] = ("no evidence" if "ci95" in out and out["ci95"][0] <= 0 <= out["ci95"][1]
                      else "difference outside the 95% interval over games" if "ci95" in out else "too few games for an interval")
    if spread and abs(mean) <= spread:
        out["verdict"] += f"; |diff| {abs(mean):.3f} <= run-to-run spread {spread:.3f}: not separable from noise"
    return out


def show(run_dirs: List[Path]) -> str:
    rows = ["| run | " + " | ".join(["game", "score", "raw"]) + " |", "| :-- | :-- | --: | --: |"]
    for r in run_dirs:
        d = json.loads((Path(r) / "eval" / "summary.json").read_text())
        sc = [g for g in d["games"] if g.get("score") is not None]
        for g in d["games"]:
            if "game" in g:
                rows.append(f"| {Path(r).name} | {g['game']} | {'-' if g.get('score') is None else format(g['score'], '.3f')} | {g.get('raw_best')} |")
        mean = statistics.fmean(g["score"] for g in sc) if sc else None
        rows.append(f"| {Path(r).name} | **mean over {len(sc)} scored** | {'-' if mean is None else format(mean, '.3f')} | |")
    return "\n".join(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show"); s.add_argument("dirs", nargs="+")
    c = sub.add_parser("compare"); c.add_argument("--a", nargs="+", required=True); c.add_argument("--b", nargs="+", required=True)
    args = ap.parse_args()
    if args.cmd == "show":
        print(show([Path(d) for d in args.dirs]))
    else:
        print(json.dumps(compare([Path(x) for x in args.a], [Path(x) for x in args.b]), indent=1, default=list))


if __name__ == "__main__":
    main()
