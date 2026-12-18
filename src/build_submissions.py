"""Build the candidate notebooks submissions/sub_{00i}.ipynb from the base notebook + variants.

    python3 src/build_submissions.py            # allocate the next free indices and write the batch
    python3 src/build_submissions.py --dry-run  # show what would be written

Never overwrites an existing sub_XXX.ipynb (src.submission_utils.next_submission_paths).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from nbformat.v4 import new_code_cell, new_markdown_cell  # noqa: E402

from base_notebook import BASE_PATH, apply_shared_patches, load_clean_cells  # noqa: E402
from submission_utils import (  # noqa: E402
    make_preflight_cell,
    next_submission_paths,
    write_submission_notebook,
)
from variants import BATCHES, Variant, apply_variant  # noqa: E402

# ids verified against the Kaggle API / peer notebooks on 2026-12-15 (see results/submissions_ledger.json)
DATA_SOURCES = [
    {"sourceType": "competition", "sourceId": 165501},
    {"sourceType": "datasetVersion", "sourceId": 20134793, "datasetId": 12273106},   # dfranzen/pennyroyal-v253
    {"sourceType": "datasetVersion", "sourceId": 20607874, "datasetId": 12523104},   # carsonrodrigues/py312-portable
    {"sourceType": "kernelVersion", "sourceId": 374134198},                          # ozertuu/gga-0-397-sglang-cache-builder (renamed; the numeric id is the old version, the slug decides what a pushed kernel gets)
    {"sourceType": "modelInstanceVersion", "sourceId": 1007009},                     # dfranzen/albucino-qwen3-8-flash-next-drafter
    {"sourceType": "modelInstanceVersion", "sourceId": 1007514},                     # dfranzen/intel-qwen3.8-flash-next-w4a16-autoround
]

# every pattern is resolved with Path('/kaggle/input').rglob(pattern); one miss -> RuntimeError
REQUIRED_GLOBS = [
    "gga/protocol.py",                                         # competition kit
    "kit/wheels",                                              # Playwright wheels + Chromium
    "requirements.lock",                                       # dfranzen/pennyroyal-v253
    "py312-portable",                                          # carsonrodrigues/py312-portable (dir)
    "sgl-intel-prebuilt.tar*",                                 # ozertuu/gga-0-397-sglang-cache-builder output (startup budget)
    "*flash-next-w4a16*/**/model.safetensors.index.json",      # main weights
    "*flash-next-drafter*/**/model.safetensors.index.json",    # MTP drafter
]

INTRO = """# GGA | {title}

**Candidate `{file}` · variant `{key}`** · built by `src/build_submissions.py` from the public notebook
[GGA | Digit-Key Fix + LB Noise Study](https://www.kaggle.com/code/goodpjw2008/gga-digit-key-fix-lb-noise-study-lb-0-388)
(lightningv08 / ozertuu / lopure / nihilisticneuralnet / dfranzen; Apache-2.0, credits in section 8).

## What is different from that notebook

1. **No scripted sample-game solvers.** The base sends `asteroid_capitalist`, `blarglike`, `cavebots` and `off_line` to
   hand-written pixel solvers (4 of the 16 public-LB games; none of the 16 private games). That is game-specific
   hardcoding, so it is removed: **every game here is played by the general agent**. Expect this notebook's public LB to read
   well below the base's ~0.36 for that reason alone; compare candidates with each other, not with 0.388.
2. A strict `gga-preflight` cell raises `RuntimeError` if any pinned `/kaggle/input` resource is missing.
3. One literal `/root/...` glob became `os.path.expanduser('~/...')` (identical on Kaggle).
{variant_section}
## How to read its score

* Single public-LB reads of this agent family move by about +-0.02 (up to 0.05); use >=3 reads per candidate.
* Decision rule: **{success}**
* Known risk: {risks}
* {measured}
"""

VARIANT_SECTION = """
## This candidate's change: {title}

{hypothesis}
"""


MEASURED = {
    "a": ("Not measured locally: the 125B Qwen3.8-Flash-Next server needs the RTX PRO 6000; only the agent plumbing was "
          "smoke-tested here with a mock model server (see `results/` and `METHODOLOGY.md`)."),
    "b": ("Measured on a real RTX PRO 6000 kernel session (4 sample games x 10 min, real Qwen3.8-Flash-Next server): startup, "
          "latency, refusals, VRAM and traces are in `results/kernel_eval/` and `METHODOLOGY.md` section 10. Game scores cannot be "
          "read locally (the public kit has no score readers); only the public LB scores this notebook."),
    "d": ("Batch 4 (2026-12-17): same as batch 3 but without the startup change; measured by in-kernel evals on the RTX PRO 6000 "
          "(`results/kernel_eval/`, `METHODOLOGY.md` section 11); game scores exist only on the public LB."),
    "c": ("Batch 3 (2026-12-17): built on a GCP VM that cannot run the model; plumbing is unit-tested locally and startup/latency/behaviour are "
          "measured by an in-kernel eval on the RTX PRO 6000 (`results/kernel_eval/`, `METHODOLOGY.md` section 11). Game scores exist only on the public LB."),
}


def make_notebook_cells(variant: Variant, file_name: str, batch: str = "a"):
    cells = load_clean_cells(BASE_PATH)
    apply_shared_patches(cells)
    cells = apply_variant(cells, variant)

    section = "" if not variant.features else VARIANT_SECTION.format(title=variant.title, hypothesis=variant.hypothesis)
    if not variant.features:
        section = "\n## This candidate's change: none (control)\n\n" + variant.hypothesis + "\n"
    intro = INTRO.format(
        title=variant.title, file=file_name, key=variant.key, variant_section=section,
        success=variant.success_metric, risks=variant.risks, measured=MEASURED[batch],
    )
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
    ap.add_argument("--batch", default="a", choices=sorted(BATCHES), help="a = sub_001..005, b = sub_006..010, c = sub_011..013, d = sub_014..015 (never rebuild a finished batch)")
    args = ap.parse_args()

    variants = BATCHES[args.batch]
    paths = next_submission_paths(len(variants), args.submissions_dir)
    manifest = []
    for variant, path in zip(variants, paths):
        cells = make_notebook_cells(variant, path.name, args.batch)
        if args.dry_run:
            print(f"{path.name}: {variant.key} ({len(cells)} cells)")
        else:
            write_submission_notebook(path, cells, DATA_SOURCES)
            print(f"wrote {path} ({path.stat().st_size} bytes, {len(cells)} cells) <- {variant.key}")
        manifest.append({"file": path.name, "variant": variant.key, "features": list(variant.features)})
    if not args.dry_run:
        print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
