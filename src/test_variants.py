"""Unit tests for the variant logic (no browser, no model).   python3 src/test_variants.py

Loads a built candidate notebook into the mock runtime namespace (src/local_runtime.py) and exercises the
mixins directly. Needs GGA_ROOT (competition kit root) on the environment, like local_eval.py.
"""

from __future__ import annotations

import ast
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
from variants import BATCHES, VARIANTS  # noqa: E402

ALL_VARIANTS = [v for batch in BATCHES.values() for v in batch]
import nbformat  # noqa: E402
from submission_utils import write_submission_notebook  # noqa: E402
from build_submissions import DATA_SOURCES  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="gga_test_"))
URL = "http://127.0.0.1:8099"   # never contacted: nothing here calls the model


def build(key: str) -> str:
    v = next(v for v in ALL_VARIANTS if v.key == key)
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
    for v in ALL_VARIANTS:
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


def test_think_phase_budget_and_think_lite_knobs():
    ns, _ = agent_ns("think-phase")
    f = ns["coach_think_for"]
    C = type("C", (), {})
    c = C(); c.turns = 0
    assert f(c) == 5000 and f(None) == 5000
    c.turns = 1
    assert f(c) == 5000
    c.turns = 2
    assert f(c) == 1200 and f(c) == ns["COACH_THINK_LATER"]
    # the converse request really uses the helper (a single textual patch of the base)
    cell = next(c for c in make_notebook_cells(next(v for v in ALL_VARIANTS if v.key == "think-phase"), "x.ipynb") if c.get("id") == "gga-backend")
    assert cell.source.count("'max_tokens': coach_think_for(convo) + int(max_new)") == 1 and "COACH_THINK + int(max_new),\n" not in cell.source.split("def _converse")[1].split("def warmup")[0]
    ns2, _ = agent_ns("think-lite-fast-loop")
    assert ns2["COACH_THINK"] == 800 and ns2["FlashNextBackend"].timing["PLAN_EVERY_S"] == 8.0 and ns2["CTL_PLAN_EVERY_S"] == 4.0
    ns3, _ = agent_ns("clean-control")
    assert ns3["COACH_THINK"] == 2000 and ns3["FlashNextBackend"].timing["PLAN_EVERY_S"] == 15.0 and "coach_think_for" not in ns3


def test_scene_guard_detection_and_note():
    ns, a = agent_ns("scene-guard")
    f = ns["is_offgame_screen"]
    assert f("SCREEN: Credits screen with an OK button at the bottom.")
    assert f("SCREEN: Settings menu open") and f("SCREEN: The Options page is open")
    assert not f("SCREEN: Main menu with PLAY/SETTINGS/CREDITS buttons visible")     # the way INTO the game
    assert not f("SCREEN: Active dungeon map. HUD shows Battery") and not f("SCREEN: In-game, help text tooltip visible")
    assert not f("SCREEN: ") and not f("")
    assert "Credits, Settings, Options" in ns["SYSTEM_ACT"] and "Credits, Settings, Options" in ns["SYSTEM_PLAN"]
    assert "Reply in exactly this format" in ns["SYSTEM_PLAN"]
    a._new_game()
    a.fbox = None
    a.prev_small = ns["_small"](Image.new("RGB", (320, 200), (20, 20, 20)))
    a.frames.append((49.0, jpeg((20, 20, 20))))
    a.frames.append((50.0, jpeg((30, 20, 20))))
    a.notes = "SCREEN: Credits screen with an OK button\nPLAN: click OK"
    a.ctl = None
    req = a._plan_request({"description": "d", "controls": "c", "width": 320, "height": 200, "remaining_s": 500}, 50.0, "")
    assert "OFF-GAME SCREEN" in req[2] and a.offgame_notes == 1
    a.notes = "SCREEN: Active dungeon map"
    assert "OFF-GAME SCREEN" not in a._plan_request({"description": "d", "controls": "c", "width": 320, "height": 200, "remaining_s": 500}, 60.0, "")[2]


def test_turn_batch_caps_blind_chains():
    ns, a = agent_ns("turn-batch")
    cap = ns["_cap_turn_act"]
    long_act = "tap ArrowRight; wait 200; " + "; ".join(["tap ArrowDown; wait 200"] * 40)
    out = cap(long_act)
    assert sum(1 for p in out.split(";") if not p.strip().startswith("wait")) == 6 and not out.endswith("wait 200"), out
    assert cap("tap ArrowDown 20") == "tap ArrowDown 6" and cap("tap a 3; tap b 5") == "tap a 3; tap b 3"
    assert cap("click 500 500") == "click 500 500" and cap("") == ""
    assert "at most 6 moves" in ns["SYSTEM_PLAN"] and "Reply in exactly this format" in ns["SYSTEM_PLAN"]
    ns0, _ = agent_ns("clean-control")
    assert "at most 6 moves" not in ns0["SYSTEM_PLAN"]


def test_bundle_has_every_lever_and_mro_is_sane():
    ns, a = agent_ns("robustness-bundle")
    names = [k.__name__ for k in type(a).__mro__]
    for m in ("StagnationMixin", "SceneGuardMixin", "TurnBatchMixin", "RevisionAgent"):
        assert m in names, names
    assert "coach_think_for" in ns and "OFF-GAME" in ns["OFFGAME_NOTE"] and "at most 6 moves" in ns["SYSTEM_PLAN"]


def _req_info():
    return {"description": "d", "controls": "c", "width": 320, "height": 200, "remaining_s": 500}


def _prime(a, ns):
    a._new_game()
    a.fbox = None
    a.prev_small = ns["_small"](Image.new("RGB", (320, 200), (20, 20, 20)))
    a.frames.append((49.0, jpeg((20, 20, 20))))
    a.frames.append((50.0, jpeg((30, 20, 20))))
    a.ctl = None


def test_fast_start_patch_only_reorders_the_weight_preread():
    base = next(c for c in load_clean_cells() if c.cell_id == "gga-launch").source
    for key, fast in (("clean-control", False), ("fast-start", True), ("actor-turns", True), ("turn-think", True)):
        cells = make_notebook_cells(next(v for v in ALL_VARIANTS if v.key == key), "x.ipynb")
        src = next(c for c in cells if c.get("id") == "gga-launch").source
        assert src.count("threading.Thread(target=precache") == 1, key
        assert ('"threads": 8' in src) is fast and ('"threads": 3' in src) is (not fast), key
        if fast:
            # the weight thread starts before the wheel pre-read and before the bundle extraction (_prepare_flashnext)
            assert src.index("threading.Thread(target=precache") < src.index("precache(str(WHEELHOUSE_DIR))") < src.index("_prepare_flashnext(str(FLASH_MODEL_DIR)")
        ast.parse(src)
    assert base.count("precache(") >= 2


def test_actor_turns_releases_the_turn_hold():
    ns, a = agent_ns("actor-turns")
    assert ns["ACTOR_PLAYS_TURNS"] is True
    ns0, a0 = agent_ns("clean-control")
    assert "ACTOR_PLAYS_TURNS" not in ns0
    for agent in (a, a0):
        agent._new_game()
        agent.desc = "A turn-based roguelike with moves left"
        agent.notes = "SCREEN: map"
        agent.last_elapsed = 12.0
        agent.idle_live_streak, agent.turn_live_prev = 0, 0.0
        agent._turn_advice({"MODE": "turns", "ACT": "click 400 500"})
    assert a.turn_hold is False and a.turn_ops is None
    assert a0.turn_hold is True and a0.turn_ops          # control: the coach's move is the only input


def test_turn_think_caps_only_inside_the_turn_hold():
    ns, a = agent_ns("turn-think")
    assert ns["coach_think_now"]() == 2000 and ns["COACH_THINK_NOW"] is None
    _prime(a, ns)
    a.turn_hold = False
    a._plan_request(_req_info(), 50.0, "")
    assert ns["COACH_THINK_NOW"] is None and ns["coach_think_now"]() == 2000
    a.turn_hold = True
    a._plan_request(_req_info(), 60.0, "")
    assert ns["COACH_THINK_NOW"] == 500 and ns["coach_think_now"]() == 500 and a.turn_think_calls == 1
    a.turn_hold = False
    a._plan_request(_req_info(), 70.0, "")
    assert ns["COACH_THINK_NOW"] is None
    cell = next(c for c in make_notebook_cells(next(v for v in ALL_VARIANTS if v.key == "turn-think"), "x.ipynb") if c.get("id") == "gga-backend")
    assert cell.source.count("coach_think_now() + int(max_new)") == 1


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
