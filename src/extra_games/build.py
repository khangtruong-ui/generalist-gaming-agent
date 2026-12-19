"""Assemble <id>/web_build/index.html for every extra game from common.js + <id>.js (+ the page shell).

    python3 src/extra_games/build.py OUT_DIR       # OUT_DIR/assets/Extra/<id>/web_build/index.html + games_extra.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
SHELL = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>html,body{{margin:0;height:100%;background:#12141c;overflow:hidden}}
body{{display:flex;align-items:center;justify-content:center}}canvas{{background:#000;display:block}}</style></head>
<body><canvas id="c"></canvas>
<script>
{common}
{game}
</script></body></html>
"""


def manifest() -> dict:
    return json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))


def page(game_id: str, title: str) -> str:
    return SHELL.format(title=title, common=(HERE / "common.js").read_text(encoding="utf-8"),
                        game=(HERE / f"{game_id}.js").read_text(encoding="utf-8"))


def build(out: Path) -> list[str]:
    m = manifest()
    rows = {}
    for gid, row in m["games"].items():
        entry = f"Extra/{gid}/web_build/index.html"
        target = out / "assets" / entry
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page(gid, row["title"]), encoding="utf-8")
        rows[gid] = {**row, "entry": entry, "split": "unassigned"}
    (out / "games_extra.json").write_text(json.dumps({"games": rows}, indent=1), encoding="utf-8")
    return sorted(rows)


if __name__ == "__main__":
    print("built", build(Path(sys.argv[1])))
