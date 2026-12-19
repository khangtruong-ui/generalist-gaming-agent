"""The overlay GGA root: games.json merge, readers registry, pause stub, scoring of an extra game. Uses a fake mini kit."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extra_games"))
import build  # noqa: E402
import overlay  # noqa: E402

REAL_KIT_FILES = Path("/tmp/claude-1000/s/317914246178/scratchpad/kitfiles")   # games.json + gga/*.py fetched read-only (optional)
MINI = Path.home() / "gga-kit-min" / "gga"


@pytest.fixture
def kit(tmp_path):
    k = tmp_path / "kit"
    shutil_tree(MINI / "gga", k / "gga")
    (k / "gga" / "readers").mkdir(exist_ok=True)
    (k / "gga" / "readers" / "__init__.py").write_text("READERS: dict = {}\n")
    (k / "assets" / "Racing" / "off-line" / "web_build" / "src").mkdir(parents=True)
    (k / "assets" / "Racing" / "off-line" / "web_build" / "src" / "index.html").write_text("<html></html>")
    (k / "games.json").write_text(json.dumps({"default_viewport": [1600, 1000], "default_minutes": 10, "games": {
        "off_line": {"title": "Off Line", "genre": "Racing", "description": "d", "entry": "Racing/off-line/web_build/src/index.html",
                     "split": "public", "published": True, "scoring": {"metric": "score", "direction": "maximize", "reference": 781}}}}))
    return k


def shutil_tree(a, b):
    import shutil
    shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__"))


@pytest.fixture
def extra(tmp_path):
    e = tmp_path / "extra"
    build.build(e)
    return e


def run_py(root, code):
    r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(root)!r})\n" + code],
                       cwd="/", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    return r.stdout


def test_overlay_merges_games_and_registers_readers(kit, extra, tmp_path):
    root = overlay.build_overlay(kit, extra, tmp_path / "ov")
    out = run_py(root, """
import json
from gga.spec import load_games
from gga.readers import READERS
from gga.readers.pause import pause_input_script, without_pause
from gga.state import instrument, validate
g = load_games()
print(sorted(g))
print(sorted(READERS))
r = READERS['snake_grid']
print(instrument(r, g['snake_grid'].entry_path.parents[3]))   # no hooks: nothing patched, pins empty
print(without_pause(r) is r, pause_input_script('snake_grid'))
print(g['snake_grid'].split, g['snake_grid'].scoring['reference'], g['off_line'].split, g['snake_grid'].entry_path.is_file())
print(validate({'state': 'playing', 'value': 7}))
""")
    assert "'snake_grid'" in out and "'off_line'" in out
    assert "{}" in out and "True None" in out
    assert "unassigned 25 public True" in out
    assert "'metric_valid': True" in out


def test_overlay_scoring_of_an_extra_game(kit, extra, tmp_path):
    root = overlay.build_overlay(kit, extra, tmp_path / "ov")
    out = run_py(root, """
from gga.spec import load_games
from gga.scoring import normalize, floor_of
sc = load_games()['dodge_rain'].scoring
print(normalize(200, sc['reference'], sc['direction'], floor_of(sc)), normalize(900, sc['reference'], sc['direction'], floor_of(sc)))
""")
    assert out.split() == ["0.5", "1.0"]


def test_overlay_refuses_a_clashing_game(kit, extra, tmp_path):
    g = json.loads((kit / "games.json").read_text())
    g["games"]["snake_grid"] = g["games"]["off_line"]
    (kit / "games.json").write_text(json.dumps(g))
    with pytest.raises(ValueError):
        overlay.build_overlay(kit, extra, tmp_path / "ov")
