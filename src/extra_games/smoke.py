"""Push the CPU smoke kernel for the extra games and fetch smoke.json.

    python3 src/extra_games/smoke.py [--seconds 45]        # needs the dataset (publish.py) and a CPU kernel slot
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import kaggle_ops  # noqa: E402

REPO = HERE.parent.parent
SLUG, TITLE = "gga-extra-games-smoke", "gga extra games smoke"


def notebook(seconds: float) -> dict:
    overlay_src = (HERE / "overlay.py").read_text(encoding="utf-8").replace("from __future__ import annotations\n", "")
    cell = (HERE / "smoke_cell.py").read_text(encoding="utf-8").replace("OVERLAY_SRC_PLACEHOLDER = None   # replaced by src/extra_games/smoke.py with overlay.py's text", overlay_src)
    cell = cell.replace("os.environ.get('SMOKE_SECONDS', '45')", repr(str(seconds)))
    return {"cells": [{"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "id": "smoke", "source": cell}],
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "kaggle": {"dataSources": [{"sourceType": "competition", "sourceId": 165501}], "isInternetEnabled": False,
                                    "language": "python", "sourceType": "notebook"}},
            "nbformat": 4, "nbformat_minor": 5}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=45.0)
    ap.add_argument("--fetch-only", action="store_true")
    a = ap.parse_args()
    out = REPO / "results" / "extra_games_smoke"
    if not a.fetch_only:
        work = REPO / "results" / "kaggle_runs" / SLUG / "pkg"
        kaggle_ops.package_kernel("", SLUG, TITLE, work, gpu=False, notebook_override=notebook(a.seconds),
                                  extra_sources={"dataset_sources": ["khangtruong1108/gga-extra-games"]})
        # a CPU kernel still needs the competition input to mount the kit
        meta = json.loads((work / "kernel-metadata.json").read_text())
        meta["competition_sources"] = ["generalist-gaming-agent"]
        (work / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
        print("pushed v" + kaggle_ops.push(work))
        print(kaggle_ops.wait(SLUG, max_s=3 * 3600))
    print(kaggle_ops.fetch(SLUG, out))


if __name__ == "__main__":
    main()
