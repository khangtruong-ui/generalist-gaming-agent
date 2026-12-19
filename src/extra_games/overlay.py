"""Build an overlay GGA root: the competition kit's `gga` package + games.json, plus the extra games and their score readers.

The public kit ships no score readers (`gga/readers/__init__.py`: READERS = {}), so the four sample games cannot be scored
locally. The extra games carry their own reader in the page (`globalThis.__ggaGroundTruthRead`, common.js), and this overlay
registers an empty-hook `Reader` for each of them so `gga.game.Game` scores them exactly as the gateway scores a real game:
best valid reading over the episode, normalized with games.json `scoring` (reference / floor).

    from overlay import build_overlay
    root = build_overlay(kit_root, extra_dir, '/kaggle/working/ggaroot')    # then sys.path.insert(0, root); GGA_ROOT=root

Kit files are only read; the overlay copies the python package (a few hundred KB) and symlinks the 350 MB asset tree.
Nothing here can change what the evaluation service does: it is a local scoring harness for development.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

PAUSE_STUB = '''"""Stub of the per-game pause policy the full kit ships (gga/browser.py imports it for any game with a reader)."""


def without_pause(reader):
    return reader


def pause_input_script(game_id):
    return None
'''

READERS_TEMPLATE = '''"""Readers of the extra games (overlay). The sample games stay unscored: their readers are withheld from the public kit."""
from ..state import Reader

EXTRA_IDS = {ids!r}
READERS: dict = {{gid: Reader(game=gid, hooks=(), pins=(), aggregation="max", note="page-side reader (extra game)")
                 for gid in EXTRA_IDS}}
'''


def build_overlay(kit_root: str | Path, extra_dir: str | Path, out_root: str | Path) -> Path:
    kit, extra, out = Path(kit_root), Path(extra_dir), Path(out_root)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copytree(kit / "gga", out / "gga", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    games = json.loads((kit / "games.json").read_text(encoding="utf-8"))
    rows = json.loads((extra / "games_extra.json").read_text(encoding="utf-8"))["games"]
    clash = set(rows) & set(games["games"])
    if clash:
        raise ValueError(f"extra games clash with kit games: {sorted(clash)}")
    games["games"].update(rows)
    games["comment"] = str(games.get("comment", "")) + " + extra games (overlay)"
    (out / "games.json").write_text(json.dumps(games, indent=1), encoding="utf-8")
    readers = out / "gga" / "readers"
    readers.mkdir(exist_ok=True)
    (readers / "__init__.py").write_text(READERS_TEMPLATE.format(ids=sorted(rows)), encoding="utf-8")
    (readers / "pause.py").write_text(PAUSE_STUB, encoding="utf-8")
    assets = out / "assets"
    assets.mkdir()
    for p in sorted((kit / "assets").iterdir()):
        os.symlink(p, assets / p.name)
    if (assets / "Extra").exists() or (assets / "Extra").is_symlink():
        raise ValueError("kit already has an assets/Extra directory")
    shutil.copytree(extra / "assets" / "Extra", assets / "Extra")
    if (kit / "assets.sha256").exists():
        shutil.copy(kit / "assets.sha256", out / "assets.sha256")
    return out
