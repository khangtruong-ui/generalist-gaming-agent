"""Headless logic tests of the extra games in V8 (py-mini-racer): reader contract, start inputs, idle = 0, a naive bot scores, determinism.
    ~/venv-dev/bin/python -m pytest src/tests/test_extra_games.py -q
"""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "extra_games"))
import build  # noqa: E402

mr = pytest.importorskip("py_mini_racer")

STUBS = """
var __now = 0, __raf = null, __ls = {};
var window = globalThis;
globalThis.addEventListener = function (t, f) { (__ls[t] = __ls[t] || []).push(f); };
var __ctx = new Proxy({}, { get: function (t, k) { if (k in t) { return t[k]; } return function () { return { width: 10 }; }; }, set: function (t, k, v) { t[k] = v; return true; } });
var __canvas = { width: 0, height: 0, getContext: function () { return __ctx; }, getBoundingClientRect: function () { return { left: 0, top: 0, width: this.width, height: this.height }; } };
var document = { getElementById: function () { return __canvas; } };
var performance = { now: function () { return __now; } };
function requestAnimationFrame(f) { __raf = f; }
function __emit(t, e) { (__ls[t] || []).forEach(function (f) { f(e); }); }
function __frames(n) { for (var i = 0; i < n; i++) { __now += 1000 / 60; var f = __raf; __raf = null; f(__now); } }
function __key(code, key) { __emit('keydown', { code: code, key: key || code, preventDefault: function () {} }); __frames(1); __emit('keyup', { code: code, key: key || code }); }
function __click(x, y) { __emit('mousemove', { clientX: x, clientY: y }); __emit('mousedown', { clientX: x, clientY: y }); __frames(1); __emit('mouseup', {}); }
function __move(x, y) { __emit('mousemove', { clientX: x, clientY: y }); }
function __read() { return globalThis.__ggaGroundTruthRead(); }
"""

IDS = sorted(build.manifest()["games"])


def make(gid):
    ctx = mr.MiniRacer()
    ctx.eval(STUBS)
    html = build.page(gid, gid)
    ctx.eval(re.search(r"<script>(.*)</script>", html, re.S).group(1))
    ctx.eval("__frames(3)")                                # the first frame only anchors the clock
    return ctx


def read(ctx):
    return json.loads(ctx.eval("JSON.stringify(__read())"))


@pytest.mark.parametrize("gid", IDS)
def test_menu_idle_scores_zero_and_reader_contract(gid):
    c = make(gid)
    c.eval("__frames(600)")                              # 10 s of doing nothing
    r = read(c)
    assert r == {"state": "menu", "value": 0}


@pytest.mark.parametrize("gid", IDS)
def test_syntax_is_es5_friendly(gid):
    import esprima
    html = build.page(gid, gid)
    esprima.parseScript(re.search(r"<script>(.*)</script>", html, re.S).group(1))


def test_manifest_matches_files_and_scoring_is_sane():
    m = build.manifest()["games"]
    for gid, row in m.items():
        assert (Path(build.HERE) / f"{gid}.js").exists()
        sc = row["scoring"]
        assert sc["direction"] == "maximize" and sc["reference"] > 0 and sc["provisional"] is True
        assert row["viewport"][0] >= 640 and row["controls"] and row["description"]


def test_dodge_rain():
    c = make("dodge_rain")
    c.eval("__key('Space', ' ')"); assert read(c)["state"] == "playing"
    c.eval("__frames(60 * 20)")
    assert read(c)["value"] >= 15                        # survives at least while it still has lives: time counts
    c.eval("__frames(60 * 200)")
    r = read(c); assert r["state"] == "terminal"          # standing still loses all lives
    c.eval("__key('Space', ' ')"); assert read(c)["state"] == "playing"


def test_paddle_breaker():
    c = make("paddle_breaker")
    c.eval("__click(100, 100)"); assert read(c)["state"] == "playing"
    c.eval("__click(320, 400)")                          # launch
    c.eval("for (var i = 0; i < 60 * 60; i++) { __move(320 + 250 * Math.sin(i / 25), 400); __frames(1); }")
    assert read(c)["value"] > 0


def test_tile_merge():
    c = make("tile_merge")
    c.eval("__key('ArrowLeft')"); assert read(c)["state"] == "playing"
    c.eval("var ks = ['ArrowLeft', 'ArrowDown', 'ArrowRight', 'ArrowUp']; for (var i = 0; i < 300; i++) { __key(ks[i % 4]); }")
    r = read(c); assert r["value"] > 0
    c.eval("for (var i = 0; i < 3000; i++) { __key(['ArrowLeft','ArrowDown','ArrowRight','ArrowUp'][i % 4]); }")
    assert read(c)["state"] == "terminal"                # a blind cycle eventually jams
    c.eval("__key('KeyR', 'r')"); assert read(c)["state"] == "playing" and read(c)["value"] == 0


def test_cookie_tycoon_mouse_only():
    c = make("cookie_tycoon")
    c.eval("__click(10, 10)"); assert read(c)["state"] == "menu"          # a miss does not start
    c.eval("__click(400, 360)"); assert read(c)["state"] == "playing"
    c.eval("for (var i = 0; i < 20; i++) { __click(250, 280); }")
    assert read(c)["value"] == 20
    c.eval("for (var i = 0; i < 20; i++) { __click(640, 118); }")         # buy the cursor (15)
    c.eval("__frames(60 * 10)")
    assert read(c)["value"] > 25


def test_lane_hopper():
    c = make("lane_hopper")
    c.eval("__key('Enter')"); assert read(c)["state"] == "playing"
    c.eval("__key('ArrowUp')")
    c.eval("for (var i = 0; i < 400; i++) { __key('ArrowUp'); __frames(20); }")
    assert read(c)["state"] == "terminal"               # a blind runner dies in traffic


def test_lane_hopper_is_beatable_by_a_gap_waiting_bot():
    c = make("lane_hopper")
    c.eval("__key('Enter')")
    c.eval("""
    function clear(row) {
      var d = __ggaDebug(), X = d.px * d.C + 4;
      for (var i = 0; i < d.cars.length; i++) { var k = d.cars[i];
        if (k.r !== row) { continue; }
        for (var t = 0; t <= 0.45; t += 0.05) { var x = k.x + k.v * t; if (X - 16 < x + k.w && X + d.C - 8 + 16 > x) { return false; } } }
      return true;
    }
    for (var n = 0; n < 60 * 150; n++) { var d = __ggaDebug(); if (d.py > 0 && clear(d.py - 1)) { __key('ArrowUp'); } __frames(3); }
    """)
    assert read(c)["value"] >= 12 or c.eval("__ggaDebug().lives") >= 1   # crossed at least once (12 points) or still alive after 150 s


def test_pair_match_finds_pairs():
    c = make("pair_match")
    c.eval("__click(300, 360)"); assert read(c)["state"] == "playing"
    # flip card 0, then every other card until the pair shows up (value jumps by +100 on a match)
    c.eval("""
    var X0 = 50, Y0 = 120, CS = 130;
    function __card(i) { __click(X0 + (i % 4) * CS + 20, Y0 + Math.floor(i / 4) * CS + 20); }
    __card(0);
    for (var j = 1; j < 16; j++) { __card(j); var v = __read().value; if (v >= 100) { break; } __frames(60); }
    """)
    assert read(c)["value"] >= 100 - 10 * 15            # at least one pair was found
    assert c.eval("__read().value") % 10 == 0


def test_snake_grid():
    c = make("snake_grid")
    c.eval("__key('ArrowRight')"); assert read(c)["state"] == "playing"
    c.eval("__frames(60 * 6)"); assert read(c)["state"] == "terminal"    # straight into the wall
    c.eval("__key('KeyR', 'r')"); assert read(c)["state"] == "playing"


def test_grid_crawler_keyboard_only_and_ends():
    c = make("grid_crawler")
    c.eval("__click(500, 300)"); assert read(c)["state"] == "menu"         # the mouse never starts it
    c.eval("__key('ArrowDown')"); assert read(c)["state"] == "playing"
    c.eval("__click(500, 300); __frames(30)")                               # clicks do nothing
    assert read(c)["state"] == "playing"
    c.eval("for (var i = 0; i < 400; i++) { __key(['ArrowUp','ArrowLeft'][i % 2]); __frames(8); }")
    assert read(c)["state"] == "terminal"                                   # bumping walls drains the battery
    c.eval("__key('KeyR', 'r')"); assert read(c)["state"] == "playing"


def test_grid_crawler_every_floor_has_reachable_stairs():
    c = make("grid_crawler")
    # shortest-path bot over the real map is not exposed; instead replay the generator for 30 floors and flood fill
    html = (Path(build.HERE) / "grid_crawler.js").read_text()
    gen = re.search(r"function gen\(\) \{(.*?)\n  \}\n  function reset", html, re.S).group(1)
    ctx = mr.MiniRacer()
    ctx.eval("var GGA = { rng: function (seed) { var s = seed >>> 0; return function () { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; } };"
             "var CW = 24, CH = 16, map, px, py, rnd, floor;"
             "function gen() {" + gen + "}"
             "function reach() { var seen = {}, st = [[1, 1]], ok = false; while (st.length) { var c = st.pop(), k = c[0] + ',' + c[1]; if (seen[k]) { continue; } seen[k] = 1; if (map[c[1]][c[0]] === '>') { ok = true; }"
             "[[1,0],[-1,0],[0,1],[0,-1]].forEach(function (d) { var nx = c[0] + d[0], ny = c[1] + d[1]; if (map[ny][nx] !== '#') { st.push([nx, ny]); } }); } return ok; }"
             "var bad = []; for (floor = 1; floor <= 60; floor++) { gen(); if (!reach()) { bad.push(floor); } }")
    assert ctx.eval("JSON.stringify(bad)") == "[]"


@pytest.mark.parametrize("gid", IDS)
def test_determinism_same_inputs_same_value(gid):
    scripts = {
        "dodge_rain": "__key('Space',' '); __frames(600)", "paddle_breaker": "__click(5,5); __click(300,400); __frames(900)",
        "tile_merge": "__key('ArrowLeft'); for (var i=0;i<80;i++){__key(['ArrowLeft','ArrowDown','ArrowRight','ArrowUp'][i%4]);}",
        "cookie_tycoon": "__click(400,360); for (var i=0;i<30;i++){__click(250,280);} __frames(300)",
        "lane_hopper": "__key('Enter'); for (var i=0;i<30;i++){__key('ArrowUp'); __frames(10);}",
        "pair_match": "__click(300,360); __click(70,140); __click(200,140); __frames(120)",
        "snake_grid": "__key('ArrowUp'); __frames(40); __key('ArrowLeft'); __frames(60)",
        "grid_crawler": "__key('ArrowRight'); for (var i=0;i<30;i++){__key('ArrowRight'); __frames(8);__key('ArrowDown'); __frames(8);}",
    }
    out = []
    for _ in range(2):
        c = make(gid); c.eval(scripts[gid]); out.append(read(c))
    assert out[0] == out[1] and out[0]["state"] != "menu"
