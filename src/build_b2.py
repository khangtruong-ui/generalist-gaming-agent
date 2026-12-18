"""Batch "e": candidates built on the public notebook goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414 (code "B2").

    python3 src/build_b2.py            # allocate the next free sub_XXX indices and write the batch
    python3 src/build_b2.py --dry-run

Why B2 (METHODOLOGY.md section 12): it is the best-evidenced public code (17 public reads, mean 0.367; the
author's own 51-run study finds no variant of this family separable from another, p=0.74). Everything that exists
only for the four scripted sample-game solvers is dropped (AGENTS.md rule 1): the exported `Agent` is the start step
+ model agent, played on every game.

Deliberate deviations from the public code (all startup/safety, none changes gameplay):
  * weight pre-read threads 8 -> 3  (METHODOLOGY 11.2: more readers made startup 5x slower on this hardware)
  * SERVE_AT_S 13.5 -> 13.0 min      (15 min is the hard limit; this is the margin the earlier batches used)
  * `os.path.expanduser` for the one literal /root glob (validator) and STEP_LAT latency diagnostics
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List

sys.path.insert(0, str(Path(__file__).parent))

from nbformat.v4 import new_code_cell, new_markdown_cell  # noqa: E402

from base_notebook import Cell, replace_once, writefile_to_python  # noqa: E402
from build_submissions import DATA_SOURCES, REQUIRED_GLOBS  # noqa: E402
from submission_utils import make_preflight_cell, next_submission_paths, write_submission_notebook  # noqa: E402

B2_PATH = Path("results/base/goodpjw2008_gga_17_versions_b2.ipynb")
CELLS_DIR = Path(__file__).parent / "variant_cells"

# original cell index -> (new cell id, signature that must appear in the source)
CODE_CELLS = {
    8: ("gga-config", "# 1. Config + common setup"),
    10: ("gga-launch", "# 2. Launch Qwen3.8-Flash-Next"),
    12: ("gga-backend", "# 3. Model backend"),
    15: ("gga-agent-core", "closed-loop controllers written by the coach"),
    16: ("gga-o1-path", "/kaggle/working/o1"),
    17: ("gga-o1-perception", "%%writefile /kaggle/working/o1/o1_perception.py"),
    18: ("gga-o1-actions", "%%writefile /kaggle/working/o1/o1_actions.py"),
    19: ("gga-o1-pickers", "%%writefile /kaggle/working/o1/o1_pickers.py"),
    20: ("gga-o1-agent", "%%writefile /kaggle/working/o1/o1_agent.py"),
    21: ("gga-agent-start", "MODEL_AGENT = QwenAgent"),
    35: ("gga-serve", "GGAInferenceServer().run()"),
}
KEPT_MARKDOWN = (6, 7, 9, 11, 13, 14, 34)
DROPPED = tuple(range(22, 34))      # solver cells, dispatcher and its router (22..33)


# Placeholder after the serve cell: the in-kernel eval (src/kernel_eval.py) swaps it for its game runner. It never plays
# anything itself and never runs in the competition rerun.
DEMO_CELL = """# Local demo / eval slot: nothing to play here (no sample-game solver, no check game).
import os
if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):
    print('demo cell: placeholder (FULL_COMMIT =', FULL_COMMIT, ')')
"""


def _src(cell: dict) -> str:
    s = cell["source"]
    return s if isinstance(s, str) else "".join(s)


def load_b2_cells(path: Path = B2_PATH) -> List[Cell]:
    nb = json.loads(Path(path).read_text(encoding="utf-8"))
    out: List[Cell] = []
    for idx, c in enumerate(nb["cells"]):
        if idx <= 5 or idx in DROPPED:
            continue
        if idx in CODE_CELLS:
            cell_id, sig = CODE_CELLS[idx]
            src = _src(c)
            if c["cell_type"] != "code" or sig not in src:
                raise ValueError(f"B2 cell {idx} no longer matches {sig!r}")
            out.append(Cell("code", src, cell_id))
        elif idx in KEPT_MARKDOWN:
            out.append(Cell("markdown", _src(c), f"gga-md-{idx:02d}"))
        else:
            raise ValueError(f"unexpected B2 cell {idx}; update build_b2.py")
    out.append(Cell("code", DEMO_CELL, "gga-demo"))
    return out


def shared_patches(cells: List[Cell]) -> None:
    by_id = {c.cell_id: c for c in cells}
    for c in cells:
        if c.cell_type == "code" and c.source.startswith("%%writefile"):
            c.source = writefile_to_python(c.source)
    launch = by_id["gga-launch"]
    launch.source = replace_once(
        launch.source, '"/root/.local/share/uv/python/cpython-3.12*/bin/python3.12"',
        'os.path.expanduser("~/.local/share/uv/python/cpython-3.12*/bin/python3.12")', "launch: expanduser")
    launch.source = replace_once(launch.source, 'kwargs={"threads": 8}', 'kwargs={"threads": 3}', "launch: pre-read threads 8 -> 3")
    cfg = by_id["gga-config"]
    cfg.source = replace_once(cfg.source, "SERVE_AT_S = 13.5 * 60", "SERVE_AT_S = 13.0 * 60", "config: serve margin")
    core = by_id["gga-agent-core"]
    core.source = replace_once(
        core.source, "CTL_SIDE = 256 ",
        "STEP_LAT = []           # [diagnostic] seconds each agent.step() took, summarised at every game boundary\nCTL_SIDE = 256 ",
        "core: STEP_LAT")
    core.source = replace_once(
        core.source, "        self.thought_s = time.time() - t0\n",
        "        self.thought_s = time.time() - t0\n        STEP_LAT.append(self.thought_s)\n        del STEP_LAT[:-20000]\n",
        "core: record latency")
    core.source = replace_once(
        core.source, "        print('coach thinking so far:', COACH_STATS, '| ours:', OURS_STATS)\n",
        "        print('coach thinking so far:', COACH_STATS, '| ours:', OURS_STATS)\n"
        "        if STEP_LAT:\n"
        "            _s = sorted(STEP_LAT)\n"
        "            print('agent step latency so far: n=%d median=%.3fs p95=%.3fs max=%.3fs' % (\n"
        "                len(_s), _s[len(_s) // 2], _s[int(0.95 * (len(_s) - 1))], _s[-1]))\n",
        "core: print latency")


def genre_tactics(cells: List[Cell]) -> None:
    """Prompt-only: more genre archetypes in the coach's tactics list (same text as batch-1 sub_002)."""
    core = {c.cell_id: c for c in cells}["gga-agent-core"]
    text = (CELLS_DIR / "genre_tactics.py").read_text(encoding="utf-8")
    block = text.split('GENRE_TACTICS = """', 1)[1].split('"""', 1)[0]
    anchor = "SYSTEM_PLAN = (SYSTEM_PLAN.replace('\\nReply in exactly this format', CTL_COACH"
    marker = "\\nReflect like a coach reviewing a replay"
    insert = (
        "# [variant genre-tactics] more genre archetypes in the coach's tactics list (prompt only; generic genre knowledge)\n"
        f"_GENRE_TACTICS = {block!r}\n"
        f"assert '{marker}' in SYSTEM_PLAN, 'genre-tactics: prompt anchor moved'\n"
        f"SYSTEM_PLAN = SYSTEM_PLAN.replace('{marker}', '\\n' + _GENRE_TACTICS + '\\n' + '{marker[2:]}', 1)\n"
        # '{marker[2:]}' drops the escaped newline; the real newline is written above
    )
    core.source = replace_once(core.source, anchor, insert + anchor, "core: genre tactics")


@dataclass
class Variant:
    key: str
    title: str
    hypothesis: str
    success: str
    risks: str
    apply: Callable[[List[Cell]], None] | None = None


VARIANTS_E = [
    Variant(
        key="b2-clean",
        title="B2 clean: the best-evidenced public code, played by the general agent on every game",
        hypothesis=("Control of the new code line. Same agent as public notebook `goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414` "
                    "(B2: 17 public reads, mean 0.367, sd 0.018) minus the four sample-game solvers, with the startup safety settings of "
                    "the earlier batches (3 pre-read threads, serve margin 13.0 min). It adds the B2 changes the earlier base lacks: coach "
                    "REFLECT field after game-overs, controller auto-resume after hit flashes, start-step cap, stalled-frame input, "
                    "ACT_SECONDS 0.25 and the 16:10 / 16:9 actor warm-up."),
        success="No lever here: it exists to be compared with `sub_001` (old line, 0.143 / 0.176) over >=3 reads each; adopt it as the new control only if its mean is not below sub_001's.",
        risks="Startup is still bimodal (430-780 s of 900 s); B2 differs from the old base in ~500 lines, so its failure modes on the real model are only known after the kernel eval.",
    ),
    Variant(
        key="b2-genre-tactics",
        title="B2 + genre tactics: twelve more genre archetypes in the coach prompt",
        hypothesis=("The coach prompt of every public notebook of this family names ~12 archetypes, the 28 hidden games span 10 genres. "
                    "Adding falling blocks, snake/maze, paddle, match-3, logic puzzles, typing/quiz, fighting, strategy/builders, aim-and-launch, "
                    "adventure, one-button runners and survival shooters gives the coach a rule for genres it would otherwise have to derive in "
                    "its first reply. Prompt-only, generic, and (never read on the public board before: batch-1 sub_002 was not submitted) the "
                    "only untested lever from the first batch that does not touch latency."),
        success="Mean of >=3 public reads above `sub_016`'s by >0.03 with no extra zero games; the log line `genre tactics inserted` appears at startup.",
        risks="A longer coach prompt (+~600 tokens, cached in the stateful prefix) can slow the first coach call; generic advice can mislead on games that mix genres.",
        apply=genre_tactics,
    ),
]

INTRO = """# GGA | {title}

**Candidate `{file}` · variant `{key}`** · built by `src/build_b2.py` from the public notebook
[GGA | 17 Versions, No Clear Gain](https://www.kaggle.com/code/goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414)
(code "B2": ozertuu v21 + six flagged changes; credits kindasomethin / lightningv08 / dosjannazirbayev / evgendvorkin / nihilisticneuralnet / dfranzen, Apache-2.0).

## What is different from that notebook

1. **No scripted sample-game solvers.** The source routes `asteroid_capitalist`, `blarglike`, `cavebots` and `off_line` to hand-written pixel solvers
   (4 of the 16 public-LB games, none of the 16 private ones). That is game-specific hardcoding, so it is removed: **every game is played by the general
   agent**. Expect the public LB to read well below that notebook's 0.36-0.41 for that reason alone; compare candidates with each other.
2. A strict `gga-preflight` cell raises `RuntimeError` if any pinned `/kaggle/input` resource is missing.
3. Startup safety: weight pre-read threads 8 -> 3 and `SERVE_AT_S` 13.5 -> 13.0 min (measured startup behaviour of the earlier batches), one `/root` glob made
   `expanduser`, per-step latency diagnostics in the log.

## This candidate: {title}

{hypothesis}

## How to read its score

* Single public-LB reads of this family move by about +-0.02 (up to 0.05); take >=3 reads per candidate.
* Decision rule: **{success}**
* Known risk: {risks}
"""


def build(variant: Variant, file_name: str):
    cells = load_b2_cells()
    shared_patches(cells)
    if variant.apply:
        variant.apply(cells)
    intro = INTRO.format(title=variant.title, file=file_name, key=variant.key, hypothesis=variant.hypothesis,
                         success=variant.success, risks=variant.risks)
    out = [new_markdown_cell(intro)]
    out[0]["id"] = "gga-intro"
    out.append(make_preflight_cell(REQUIRED_GLOBS))
    for c in cells:
        node = new_code_cell(c.source) if c.cell_type == "code" else new_markdown_cell(c.source)
        node["id"] = c.cell_id
        out.append(node)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--submissions-dir", default="submissions")
    args = ap.parse_args()
    paths = next_submission_paths(len(VARIANTS_E), args.submissions_dir)
    manifest = []
    for variant, path in zip(VARIANTS_E, paths):
        cells = build(variant, path.name)
        if args.dry_run:
            print(f"{path.name}: {variant.key} ({len(cells)} cells)")
        else:
            write_submission_notebook(path, cells, DATA_SOURCES)
            print(f"wrote {path} ({path.stat().st_size} bytes, {len(cells)} cells) <- {variant.key}")
        manifest.append({"file": path.name, "variant": variant.key})
    if not args.dry_run:
        print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
