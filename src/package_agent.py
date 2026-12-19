"""The one packager: plain modules in src/agent/ -> submissions/sub_XXX.ipynb (and the SGLang cache-builder / eval notebooks).

    python3 src/package_agent.py list                          # candidates in src/candidates.py
    python3 src/package_agent.py build [--keys a,b] [--cache upstream|own] [--dry-run]    # next free sub_XXX indices
    python3 src/package_agent.py cache-builder [--push]        # our own SGLang prebuilt-cache kernel (instead of ozertuu's)
    python3 src/package_agent.py register-cache VERSION_ID     # pin the finished builder run for `--cache own`

A candidate is `src/agent/*` + a flags dict (src/agent/flags.py); nothing is patched by text replacement any more. To change the
agent, edit the module; to try a variant, add a candidate with different flags. Cell ids stay stable (gga-config, gga-serve,
gga-demo, ...) because src/kernel_eval.py swaps cells by id.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nbformat.v4 import new_code_cell, new_markdown_cell  # noqa: E402

import inputs  # noqa: E402
from agent.manifest import AGENT, O1_FILES, SETUP, TAIL  # noqa: E402
from submission_utils import make_preflight_cell, next_submission_paths, write_submission_notebook  # noqa: E402

AGENT_DIR = Path(__file__).parent / "agent"
REPO = Path(__file__).resolve().parent.parent

INTRO = """# GGA | {title}

**Candidate `{file}` · key `{key}`** · built by `src/package_agent.py` from the plain modules in `src/agent/` (flags: `{flags}`).
Agent lineage: the public notebook goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414 (lightningv08 / ozertuu / lopure /
nihilisticneuralnet / dfranzen; Apache-2.0), **without** the scripted sample-game solvers: every game is played by the general agent.

## What this candidate is

{hypothesis}

## Bug fixes carried by every `b2-fixed*` candidate (2026-12-19; unit-tested in `src/tests/`)

1. A truncated `def control(s)` (cut off mid-function, or falling off its end) is rejected and the coach is told, instead of running as a dead no-op.
2. A coach reply that arrives across a scene change is no longer dropped silently: its controller is validated and held, and the coach is told to confirm it (`CODE: keep`).
3. `MODE: turns` is switched off after turn moves that change nothing on screen (clicks on a keyboard-only screen), until the next scene change.
4. The coach's thinking budget adapts to length-capped calls (fewer double calls) and trims keep fewer exchanges without old reasoning (cache-friendly).

## How to read its score

* Public-LB reads of this agent family move by +-0.02..0.05 per read; use >=3 reads. The public board includes 4 sample games.
* Decision rule: **{success}**
* Known risk: {risks}
"""

DEMO_CELL = """# Local demo / eval slot: nothing to play here (no sample-game solver, no check game).
import os
if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):
    print('demo cell: placeholder (FULL_COMMIT =', FULL_COMMIT, ')')
"""


def _read(name: str) -> str:
    return (AGENT_DIR / name).read_text(encoding="utf-8")


def _code(cell_id: str, src: str):
    c = new_code_cell(src)
    c["id"] = cell_id
    return c


def _md(cell_id: str, src: str):
    c = new_markdown_cell(src)
    c["id"] = cell_id
    return c


def agent_cells(flags: dict | None, *, with_serve: bool = True) -> list:
    """Code cells of the agent notebook in run order (no intro / preflight / demo)."""
    flags = dict(flags or {})
    cells = []
    for cid, fname in SETUP:
        src = _read(fname)
        if cid == "gga-flags":
            src = f"AGENT_FLAGS = {flags!r}   # this candidate's overrides of DEFAULT_FLAGS (written by src/package_agent.py)\n" + src
        cells.append(_code(cid, src))
    for cid, fname in AGENT:
        cells.append(_code(cid, _read(fname)))
    cells.append(_code("gga-o1-path", "Path('/kaggle/working/o1').mkdir(parents=True, exist_ok=True)   # the start step's modules are written here\n"
                                      "sys.path.insert(0, '/kaggle/working/o1')\n"))
    for name in O1_FILES:
        body = (AGENT_DIR / "o1" / name).read_text(encoding="utf-8")
        cells.append(_code("gga-" + name.replace("_", "-").removesuffix(".py"),
                           f"Path('/kaggle/working/o1/{name}').write_text({body!r}, encoding='utf-8')\n"))
    for cid, fname in TAIL:
        if cid == "gga-serve" and not with_serve:
            continue
        cells.append(_code(cid, _read(fname)))
    return cells


def build_notebook(cand, file_name: str, cache: str = "upstream") -> list:
    from candidates import flags_of
    flags = flags_of(cand)
    intro = INTRO.format(title=cand.title, file=file_name, key=cand.key, flags=flags or "defaults", hypothesis=cand.hypothesis,
                         success=cand.success, risks=cand.risks)
    cells = [_md("gga-intro", intro), make_preflight_cell(inputs.required_globs())]
    cells += agent_cells(flags)
    cells.append(_code("gga-demo", DEMO_CELL))
    return cells


def cache_builder_notebook():
    cells = [_md("gga-intro", "# GGA SGLang cache builder (own copy of the upstream recipe)\n\nStarts the real server once, warms the agent's "
                              "request shapes and packs `/tmp/sgl-intel/{venv,cache}` as `sgl-intel-prebuilt.tar.zst`. Submissions pin this "
                              "kernel's output (src/inputs.py). Generated by `src/package_agent.py cache-builder`."),
             make_preflight_cell(inputs.required_globs(with_cache=False))]
    for c in agent_cells({}, with_serve=False):
        if c["id"] not in {cid for cid, _ in SETUP}:      # only what starts the server: config, flags, launch, backend
            continue
        if c["id"] == "gga-config":
            assert "FULL_COMMIT = False" in c["source"]
            c["source"] = c["source"].replace("FULL_COMMIT = False", "FULL_COMMIT = True", 1)
        cells.append(c)
    cells.append(_code("gga-cache-builder", _read("cache_builder.py")))
    return cells


def write_cache_builder(out: Path) -> Path:
    return write_submission_notebook(out, cache_builder_notebook(), inputs.data_sources(with_cache=False), overwrite=True)


def main() -> None:
    from candidates import CANDIDATES
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    b = sub.add_parser("build"); b.add_argument("--keys"); b.add_argument("--cache", default="upstream", choices=("upstream", "own"))
    b.add_argument("--dry-run", action="store_true"); b.add_argument("--submissions-dir", default="submissions")
    c = sub.add_parser("cache-builder"); c.add_argument("--push", action="store_true")
    r = sub.add_parser("register-cache"); r.add_argument("version_id", type=int)
    a = ap.parse_args()

    if a.cmd == "list":
        for k, v in CANDIDATES.items():
            print(f"{k:28s} {v.title}")
    elif a.cmd == "build":
        keys = a.keys.split(",") if a.keys else list(CANDIDATES)
        unknown = [k for k in keys if k not in CANDIDATES]
        if unknown:
            raise SystemExit(f"unknown candidates {unknown}; see `list`")
        paths = next_submission_paths(len(keys), a.submissions_dir)
        sources = inputs.data_sources(a.cache)
        manifest = []
        for key, path in zip(keys, paths):
            cells = build_notebook(CANDIDATES[key], path.name, a.cache)
            if a.dry_run:
                print(f"{path.name}: {key} ({len(cells)} cells)")
            else:
                write_submission_notebook(path, cells, sources)
                print(f"wrote {path} ({path.stat().st_size} bytes, {len(cells)} cells) <- {key}")
            manifest.append({"file": path.name, "key": key})
        print(json.dumps(manifest, indent=1))
    elif a.cmd == "cache-builder":
        out = REPO / "results" / "kaggle_runs" / "gga-sglang-cache-builder" / "nb.ipynb"
        write_cache_builder(out)
        print("wrote", out)
        if a.push:
            import kaggle_ops
            title = "gga sglang cache builder"
            work = out.parent / "pkg"
            kaggle_ops.package_kernel(out, kaggle_ops.slugify(title), title, work, gpu=True)
            meta = json.loads((work / "kernel-metadata.json").read_text())
            meta["is_private"] = True
            (work / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
            print("pushed version", kaggle_ops.push_with_retry(work, "cache-builder"))
            print("wait with: kaggle kernels status", meta["id"])
    elif a.cmd == "register-cache":
        p = inputs.OWN_INPUTS
        data = json.loads(p.read_text()) if p.exists() else {}
        data[str(a.version_id)] = {"key": "kernel_sources", "slug": inputs.OWN_CACHE_SLUG}
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=1))
        print("registered", a.version_id, "->", inputs.OWN_CACHE_SLUG)


if __name__ == "__main__":
    main()
