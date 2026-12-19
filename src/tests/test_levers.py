"""Unit tests of the structural levers (flags off by default): probe, overlay, perception primitives, watchdog, coach image side."""
import io

import numpy as np
import pytest
from PIL import Image

from conftest import Obs


def test_probe_candidates_from_controls(make_agent):
    ns, a = make_agent()
    cands = ns['probe_candidates']("Press Space to start; use the arrow keys to steer. Click the cookie.", "")
    labels = [l for l, _ in cands]
    assert 'tap Space' in labels and 'hold ArrowLeft' in labels and 'click centre' in labels
    assert labels.index('click centre') > labels.index('hold ArrowLeft')     # keyboard first
    assert len(cands) <= ns['PROBE_MAX']
    r = ns['probe_candidates']("Press 'R' to restart. WASD moves.", "")
    assert 'tap r' in [l for l, _ in r] and 'hold w' in [l for l, _ in r]
    assert ns['probe_candidates']("", "")                                    # unreadable controls: the universal inputs


def test_probe_measures_what_changed(make_agent):
    ns, a = make_agent()
    P = ns['ControlProbe']([('hold ArrowLeft', 'hold ArrowLeft 450'), ('tap Space', 'tap Space')])
    f0 = np.zeros((54, 96), dtype=np.float32)
    f1 = f0.copy(); f1[10:20, 10:30] = 1.0                                   # something moved top-left
    assert P.next_program(f0) == 'hold ArrowLeft 450'
    assert [P.next_program(f0) for _ in range(2)] == [None, None]
    assert P.next_program(f1) == 'tap Space'                                  # row for the first probe recorded
    for _ in range(2):
        P.next_program(f1)
    P.next_program(f1)
    assert P.done
    t = P.table()
    assert 'hold ArrowLeft' in t and 'changed, around' in t and 'tap Space: nothing changed' in t


def test_probe_plays_first_and_the_coach_hears_about_it(make_agent):
    ns, a = make_agent(probe=True)
    modes, t = [], 10.0
    for k in range(80):
        a._step(Obs(t, (40 + (k % 7) * 3, 40, 40)), a._tools)
        modes.append(a.mode)
        t += 0.2
    assert 'probe' in modes and modes[0] == 'probe-wait'
    assert a.probe.done and a.probe_text.startswith('CONTROL PROBE')
    ns['MANAGER'].ready = lambda: True
    txt = a._plan_request({'description': 'x', 'controls': 'arrows'}, t, '')[2]
    assert 'CONTROL PROBE' in txt
    txt2 = a._plan_request({'description': 'x', 'controls': 'arrows'}, t + 20, '')[2]
    a._plan_request({'description': 'x', 'controls': 'arrows'}, t + 40, '')
    assert a.probe_shown == 2                                                 # told twice, then dropped from the request


def test_overlay_draws_only_when_flagged_and_after_a_click(make_agent):
    for flag in (False, True):
        ns, a = make_agent(overlay=flag)
        a.screen_wh = (320, 200)
        frame = Image.new('RGB', (320, 200), (30, 30, 30))
        before = np.asarray(a._view(frame, marks=True, el=5.0))
        a.click_marks.append((160, 100, 4.0, 'click'))
        after = np.asarray(a._view(frame, marks=True, el=5.0))
        assert (np.abs(after.astype(int) - before.astype(int)).sum() > 0) == flag


def test_overlay_marks_land_where_the_click_went(make_agent):
    ns, a = make_agent(overlay=True)
    a.screen_wh = (400, 400)
    img = Image.new('RGB', (200, 200), (0, 0, 0))
    out = np.asarray(ns['draw_marks'](img, [(300, 100, 1.0, 'click')], None, (200, 0, 400, 200), 3.0)).astype(int)   # crop box right half
    ys, xs = np.nonzero(out[..., 0] > 200)
    assert abs(xs.mean() - 100) < 25 and abs(ys.mean() - 100) < 25            # screen (300,100) -> view (100,100)


def test_compiler_records_click_marks(make_agent):
    ns, a = make_agent()
    ops = ns['parse_program']('click 500 500; hold d 300')
    comp = ns['Compiler'](320, 200, ns['ToolTable'](a._tools), None, None)
    comp.compile(ops, True)
    assert comp.marks and comp.marks[0][2] == 'click' and abs(comp.marks[0][0] - 160) <= 2


def _state(ns, cur, prev=None):
    return ns['CtlState'](cur.astype(np.int16), None if prev is None else prev.astype(np.int16), {}, 0.0, 0, '')


def test_perception_primitives(make_agent):
    ns, a = make_agent(perception_prims=True)
    img = np.zeros((100, 160, 3), dtype=np.uint8); img[:] = (10, 10, 10)
    img[40:50, 20:30] = (250, 0, 0); img[60:75, 100:120] = (0, 250, 0)
    s = _state(ns, img)
    objs = s.objects()
    cols = sorted(tuple(int(v) for v in o.rgb) if hasattr(o, 'rgb') else () for o in objs)
    assert len(objs) == 2                                                      # red + green, no background
    g = s.grid(4, 4)
    assert len(g) == 4 and len(g[0]) == 4 and g[0][0] == (10, 10, 10)
    tpl = s.patch(180, 450, 60, 60)                                            # around the red square (x 20..30 of 160 -> ~156 units)
    assert tpl is not None
    moved = img.copy(); moved[40:50, 20:30] = (10, 10, 10); moved[10:20, 90:100] = (250, 0, 0)
    s2 = _state(ns, moved, img)
    assert 0 < s2.changed() < 0.2 and s2.grid_changed(4, 4)
    red = np.zeros((100, 160, 3), dtype=np.uint8); red[:] = (10, 10, 10); red[30:40, 70:80] = (250, 0, 0)
    t = _state(ns, red).patch(7 * 1000 // 16 + 20, 350, 40, 40)
    hit = _state(ns, moved).match(t, 0.5)
    assert hit is not None and hit.x > 500 and hit.y < 300                    # found at its new place (upper right)
    assert _state(ns, moved).match_score(t) > 0.5
    assert _state(ns, img).match(None) is None


def test_primitives_are_usable_from_a_coach_controller(make_agent):
    ns, a = make_agent(perception_prims=True)
    fn, err = ns['ctl_compile']("def control(s):\n    o = s.objects()\n    if not o:\n        return ''\n    return f'hold Mouse {o[0].x} {o[0].y}'")
    assert fn is not None, err
    img = np.zeros((100, 160, 3), dtype=np.uint8); img[40:50, 20:30] = (250, 0, 0)
    out = fn(_state(ns, img)); assert out.startswith('hold Mouse')
    assert 'PRIMS_DOC' in ns and 's.objects()' in ns['SYSTEM_PLAN']


def test_prompt_additions_follow_flags(make_agent):
    ns, a = make_agent()
    assert 's.objects()' not in ns['SYSTEM_PLAN'] and 'CONTROL PROBE' not in ns['SYSTEM_PLAN'] and 'Falling blocks' not in ns['SYSTEM_PLAN']
    ns2, _ = make_agent(genre_tactics=True, overlay=True, probe=True)
    assert 'Falling blocks' in ns2['SYSTEM_PLAN'] and 'RED crosshair' in ns2['SYSTEM_ACT'] and 'CONTROL PROBE' in ns2['SYSTEM_PLAN']


def test_watchdog_blind_and_pinned(make_agent):
    ns, a = make_agent()
    W = ns['ControllerWatchdog']()
    reasons = [W.update({('find', (1, 2, 3), 30): 0}, 'hold d', True) for _ in range(ns['WATCHDOG_BLIND'])]
    assert reasons[-1].startswith('blind') and not any(reasons[:-1])
    W = ns['ControllerWatchdog']()
    for _ in range(ns['WATCHDOG_BLIND'] - 1):
        W.update({('find', (1, 2, 3), 30): 0}, 'hold d', True)
    assert W.update({('find', (1, 2, 3), 30): 2}, 'hold d', True) == ''        # it found something: the blind count restarts
    W = ns['ControllerWatchdog']()
    r = [W.update({}, 'hold ArrowLeft', False) for _ in range(ns['WATCHDOG_PINNED'] + 1)]
    assert r[-1].startswith('pinned')
    W = ns['ControllerWatchdog']()
    assert not any(W.update({}, 'hold ArrowLeft', True) for _ in range(200))   # the screen reacts: not pinned


def test_watchdog_hands_a_blind_controller_back_and_asks_the_coach(make_agent):
    ns, a = make_agent(ctl_watchdog=True)
    a.last_elapsed = 10.0
    a._ctl_advice("CODE:\ndef control(s):\n    b = s.find((1, 250, 3))\n    if not b:\n        return 'hold d'\n    return f'hold Mouse {b[0].x} {b[0].y}'")
    assert a.ctl is not None
    frame = Image.new('RGB', (320, 200), (30, 30, 30))
    stopped = None
    for k in range(60):
        a.ctl_vnow = ns['ctl_view'](frame, None)
        a.ctl_cur = a.ctl_prev = a.ctl_vnow                                     # a changing screen would keep it from freezing
        a.ctl.still = 0
        res = a._ctl_step(frame, 10.2 + 0.2 * k, 0.0, '', 320, 200, 'k')
        if res is None:
            stopped = k; break
    assert stopped is not None and 'blind' in a.ctl.stopped and a.force_plan and 'watchdog' in a.ctl_note


def test_coach_images_use_their_own_side(make_agent):
    ns, a = make_agent(coach_img_side=512)
    a.screen_wh = (1600, 1000)
    from collections import deque
    j = io.BytesIO(); Image.new('RGB', (1600, 1000), (50, 60, 70)).save(j, 'JPEG')
    a.frames = deque([(1.0, j.getvalue()), (9.0, j.getvalue())])
    imgs = a._plan_images(10.0)
    assert max(imgs[-1][1].size) <= 512
