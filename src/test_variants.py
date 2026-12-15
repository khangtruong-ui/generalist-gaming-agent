"""Unit tests for the variant logic (no browser, no model).   python3 src/test_variants.py

Loads a built candidate notebook into the mock runtime namespace (src/local_runtime.py) and exercises the
mixins directly. Needs GGA_ROOT (competition kit root) on the environment, like local_eval.py.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PIL import Image  # noqa: E402

from base_notebook import load_clean_cells, replace_once, writefile_to_python  # noqa: E402
from build_submissions import make_notebook_cells  # noqa: E402
from local_runtime import load_namespace  # noqa: E402
from variants import VARIANTS  # noqa: E402
import nbformat  # noqa: E402
from submission_utils import write_submission_notebook  # noqa: E402
from build_submissions import DATA_SOURCES  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="gga_test_"))
URL = "http://127.0.0.1:8099"   # never contacted: nothing here calls the model


def build(key: str) -> str:
    v = next(v for v in VARIANTS if v.key == key)
    p = TMP / f"{key}.ipynb"
    write_submission_notebook(p, make_notebook_cells(v, p.name), DATA_SOURCES, overwrite=True)
    return str(p)


def agent_ns(key: str):
    ns = load_namespace(build(key), URL, str(TMP / ("wd_" + key)))
    return ns, ns["Agent"]().player


def jpeg(color, size=(320, 200)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "JPEG")
    return b.getvalue()


def test_writefile_roundtrip():
    for c in [c for c in load_clean_cells() if c.source.startswith("%%writefile")]:
        first, _, body = c.source.partition("\n")
        target = TMP / "rt" / Path(first.split()[1]).name
        code = writefile_to_python(c.source).replace(first.split()[1], str(target))
        exec(compile(code, "x", "exec"), {})
        assert target.read_text(encoding="utf-8") == body, c.cell_id


def test_replace_once_guard():
    assert replace_once("a b c", "b", "X", "t") == "a X c"
    try:
        replace_once("aa", "a", "b", "t")
        raise AssertionError("2 matches must raise")
    except ValueError:
        pass
    try:
        replace_once("abc", "q", "b", "t")
        raise AssertionError("0 matches must raise")
    except ValueError:
        pass


def test_no_sample_game_references_outside_guarded_demo():
    games = ("asteroid_capitalist", "blarglike", "cavebots", "off_line")
    for v in VARIANTS:
        for c in make_notebook_cells(v, "x.ipynb"):
            if c.cell_type != "code" or c.get("id") == "gga-demo":
                continue
            src = c.source
            for g in games:
                # a single explanatory comment in the start-step module is tolerated (no behaviour)
                for line in src.splitlines():
                    if g in line.lower() and not line.lstrip().startswith("#"):
                        raise AssertionError(f"{v.key}/{c.get('id')} mentions {g}: {line[:80]}")
        # and no solver / dispatcher cells survive
        ids = [c.get("id") for c in make_notebook_cells(v, "x.ipynb")]
        assert not any("solver" in str(i) or "dispatch" in str(i) for i in ids), ids


def test_score_parse_and_stagnation():
    ns, a = agent_ns("stagnation-pivot")
    sv = ns["_score_value"]
    assert sv("1,250") == 1250 and sv("$300") == 300 and sv("?") is None and sv("-5") == -5 and sv("12.5 pts") == 12.5
    a._new_game()
    a.notes = "SCREEN: playfield"
    # rising -> never stagnant
    a.score_series = [(10, 100), (20, 125), (30, 150), (40, 175), (50, 200)]
    assert a._stagnation_note(60) == ""
    # flat for 4 replies over 50 s -> note (names the best value and the count)
    a.score_series = [(10, 120), (20, 120), (35, 120), (50, 120), (62, 120)]
    note = a._stagnation_note(62)
    assert "SCORE STAGNANT" in note and "120" in note, note
    # same readings but too recent (<45 s since best) -> quiet
    a.score_series = [(10, 120), (14, 120), (18, 120), (22, 120), (26, 120)]
    assert a._stagnation_note(26) == ""
    # menu / game-over on screen -> quiet
    a.score_series = [(10, 120), (20, 120), (35, 120), (50, 120), (62, 120)]
    a.notes = "SCREEN: Game-over menu with a Retry button"
    assert a._stagnation_note(62) == ""


def test_score_reset_on_new_attempt():
    ns, a = agent_ns("stagnation-pivot")
    a._new_game()
    a.notes = "SCREEN: playfield"
    a.on_boundary = False
    # simulate coach replies via the real _read_advice (allow_actions False: no controller / turn side effects)
    for t, sc in [(5, 300), (15, 320), (25, 340), (35, 30), (45, 35)]:
        a._read_advice(f"SCREEN: playfield\nSCORE: {sc}\nLEARNED: x\nPLAN: y\nMODE: live\nACT: tap Space", t, allow_actions=False)
    # the drop 340 -> 30 starts a new attempt: only the 2 readings after it remain
    assert [v for _, v in a.score_series] == [30.0, 35.0], a.score_series


def test_plan_request_untouched_when_quiet():
    ns, a = agent_ns("stagnation-pivot")
    a._new_game()
    assert a._stagnation_note(10) == ""


def test_two_frame_picks_older_frame():
    ns, a = agent_ns("two-frame-actor")
    a._new_game()
    from collections import deque
    a.fbox = None
    now = a._view(Image.open(io.BytesIO(jpeg((10, 200, 10)))).convert("RGB"))
    a.frames = deque([(0.0, jpeg((200, 10, 10))), (0.4, jpeg((10, 10, 200))), (0.8, jpeg((90, 90, 90))), (1.0, jpeg((10, 200, 10)))])
    imgs = a._act_images(now, 1.0)
    assert len(imgs) == 2 and abs(a._pair_age - 0.6) < 1e-6, (len(imgs), a._pair_age)   # frame at 0.4 s is closest to 0.6 s old
    prompt = a._act_prompt({"description": "d", "controls": "c"}, 1.0, "", "k")
    assert "Two screenshots" in prompt and "0.6 s ago" in prompt, prompt[-400:]
    # only a too-young older frame -> single image, prompt unchanged
    a.frames = deque([(0.9, jpeg((9, 9, 9))), (1.0, jpeg((10, 200, 10)))])
    assert len(a._act_images(now, 1.0)) == 1 and a._pair_age is None
    assert "Two screenshots" not in a._act_prompt({"description": "d", "controls": "c"}, 1.0, "", "k")
    # corrupt older frame -> falls back to one image, never raises
    a.frames = deque([(0.4, b"not a jpeg"), (1.0, jpeg((10, 200, 10)))])
    assert len(a._act_images(now, 1.0)) == 1


def test_genre_tactics_only_in_genre_variants():
    for key, expect in [("clean-control", False), ("genre-tactics", True), ("stagnation-pivot", False),
                        ("two-frame-actor", False), ("combined", True)]:
        ns, _ = agent_ns(key)
        assert ("Falling blocks (Tetris-like)" in ns["SYSTEM_PLAN"]) is expect, key
        assert "Reply in exactly this format" in ns["SYSTEM_PLAN"]   # prompt still well-formed
        assert "Falling blocks" not in ns["SYSTEM_ACT"]               # actor prompt (latency path) untouched


def test_metadata_and_preflight():
    nb = nbformat.read(build("combined"), as_version=4)
    k = nb.metadata["kaggle"]
    assert k["accelerator"] == "nvidiaRtxPro6000" and k["isInternetEnabled"] is False
    assert any(d.get("sourceType") == "competition" and d.get("sourceId") == 165501 for d in k["dataSources"])
    kinds = sorted(d["sourceType"] for d in k["dataSources"])
    assert kinds == ["competition", "datasetVersion", "datasetVersion", "kernelVersion", "modelInstanceVersion", "modelInstanceVersion"], kinds
    pre = [c for c in nb.cells if c.get("id") == "gga-preflight"]
    assert len(pre) == 1 and "raise RuntimeError" in pre[0].source and nb.cells[1] is pre[0]


def main() -> int:
    if "GGA_ROOT" not in os.environ:
        print("set GGA_ROOT to the competition kit root")
        return 2
    failed = 0
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        try:
            fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"{'ALL PASSED' if not failed else str(failed) + ' FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
