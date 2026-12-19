"""Build the extra-games dataset and publish it as a (private) Kaggle dataset.

    python3 src/extra_games/publish.py            # build results/extra_games_dataset/ and create/update khangtruong1108/gga-extra-games
    python3 src/extra_games/publish.py --build-only

The dataset only feeds in-kernel evaluations (src/kernel_eval.py attaches it as an extra dataset source). Submission notebooks never
list it: a competition rerun must not depend on it.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

REPO = HERE.parent.parent
OUT = REPO / "results" / "extra_games_dataset"
SLUG = "gga-extra-games"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--message", default="extra GGA games")
    a = ap.parse_args()
    ids = build.build(OUT)
    user = json.loads((Path.home() / ".kaggle" / "kaggle.json").read_text())["username"]
    (OUT / "dataset-metadata.json").write_text(json.dumps({
        "title": "GGA extra games", "id": f"{user}/{SLUG}", "licenses": [{"name": "CC0-1.0"}],
        "subtitle": "Small browser games with page-side score readers for local GGA benchmarking"}, indent=1))
    print("built", ids, "->", OUT)
    if a.build_only:
        return
    exists = subprocess.run(["kaggle", "datasets", "status", f"{user}/{SLUG}"], capture_output=True, text=True)
    cmd = (["kaggle", "datasets", "version", "-p", str(OUT), "-m", a.message, "--dir-mode", "tar"] if exists.returncode == 0 and "ready" in exists.stdout.lower()
           else ["kaggle", "datasets", "create", "-p", str(OUT), "--dir-mode", "tar"])
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout[-500:], r.stderr[-500:])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
