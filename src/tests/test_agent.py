"""Unit tests for the B2 agent modules (src/agent/): the four bug fixes and the pieces they touch.
    ~/venv-dev/bin/python -m pytest src/tests -q          (numpy + pillow; GGA_ROOT = the 100 KB mini kit)
"""
import ast
import json

import pytest

from conftest import Obs

GOOD = """def control(s):
    p = s.me() or s.nearest(s.find((240, 240, 240)), 500, 500)
    foes = [f for f in s.find((200, 40, 40), tol=50) if not f.static]
    if not p or not foes:
        return 'hold Mouse 500 500'
    f = s.nearest(foes, p.x, p.y)
    away = 'a' if f.x > p.x else 'd'
    return f'hold {away}+Mouse {f.x} {f.y}'"""


# ------------------------------------------------------------------------------------------ bug 1: truncated controllers
@pytest.mark.parametrize("reply", [
    # cut inside an expression: the trailing indented line was code
    "SCREEN: x\nCODE:\n```python\ndef control(s):\n    p = s.me()\n    foes = [f for f in s.find((200, 40, 40), tol=50) if",
    # cut at a statement boundary: parses, never returns anything
    "CODE:\ndef control(s):\n    p = s.me()\n    foes = s.find((200, 40, 40))\n",
    # only a bare return of '' (dead no-op)
    "CODE:\ndef control(s):\n    p = s.me()\n    return ''\n",
    # falls off the end on one path
    "CODE:\ndef control(s):\n    p = s.me()\n    if p:\n        return 'hold d'\n",
])
def test_truncated_controller_is_rejected(make_agent, reply):
    ns, a = make_agent()
    a.last_elapsed = 10.0
    a._ctl_advice(reply)
    assert a.ctl is None
    assert 'rejected' in a.ctl_note, a.ctl_note
    assert any(e.startswith('reject') for e in a.ctl_events)


def test_truncated_controller_old_behaviour_with_flag_off(make_agent):
    ns, a = make_agent(fix_truncated_controller=False)
    a.last_elapsed = 10.0
    a._ctl_advice("CODE:\ndef control(s):\n    p = s.me()\n    foes = s.find((200, 40, 40))\n")
    assert a.ctl is not None          # the dead stump used to be started


@pytest.mark.parametrize("reply", [
    "CODE:\n" + GOOD,
    "CODE:\n```python\n" + GOOD + "\n```\nThis aims at the nearest red enemy.",
    "CODE:\n" + GOOD + "\nThis keeps its distance and fires.\n",                       # prose after the code is not truncation
    "CODE:\ndef control(s):\n    if s.t > 3:\n        return 'hold a'\n    else:\n        return 'hold d'\n",
    "CODE:\ndef control(s):\n    return 'hold ArrowLeft'\n",
])
def test_valid_controller_is_accepted(make_agent, reply):
    ns, a = make_agent()
    a.last_elapsed = 10.0
    a._ctl_advice(reply)
    assert a.ctl is not None and a.ctl.on, a.ctl_note


# -------------------------------------------------------------------------- bug 3: replies across a scene change are held
def test_reply_across_scene_change_is_held_and_told(make_agent):
    ns, a = make_agent()
    a.last_elapsed = 20.0
    a._read_advice("SCREEN: arena\nLEARNED: x\nPLAN: y\nMODE: live\nACT: hold d\nCODE:\n" + GOOD, 12.0, allow_actions=False)
    assert a.ctl is None and a.ctl_held is not None
    brief = a._ctl_brief(21.0)
    assert 'NOT started' in brief and 'CODE: keep' in brief
    a._ctl_advice("CODE: keep")                                   # the coach re-confirms
    assert a.ctl is not None and a.ctl.on and a.ctl_held is None and a.ctl_note == ''


def test_held_reply_with_broken_controller_tells_the_coach(make_agent):
    ns, a = make_agent()
    a.last_elapsed = 20.0
    a._read_advice("SCREEN: x\nCODE:\ndef control(s):\n    p = s.me()\n", 12.0, allow_actions=False)
    assert a.ctl_held is None and 'rejected' in a.ctl_note


def test_held_flag_off_drops_silently(make_agent):
    ns, a = make_agent(fix_held_controller=False)
    a.last_elapsed = 20.0
    a._read_advice("SCREEN: x\nCODE:\n" + GOOD, 12.0, allow_actions=False)
    assert a.ctl is None and a.ctl_held is None and a.ctl_note == ''


def test_note_is_shown_while_an_older_controller_exists(make_agent):
    ns, a = make_agent()
    a.last_elapsed = 10.0
    a._ctl_advice("CODE:\n" + GOOD)
    a._ctl_advice("CODE:\ndef control(s):\n    p = s.me()\n")     # a broken rewrite must not vanish quietly
    assert a.ctl is not None and 'rejected' in a._ctl_brief(11.0)


def test_fresh_controller_survives_the_scene_change_that_predates_it(make_agent):
    from PIL import Image
    ns, a = make_agent()
    a.last_elapsed = 10.0
    a._ctl_advice("CODE:\n" + GOOD)
    assert a.ctl.n == 0
    frame = Image.new("RGB", (320, 200), (30, 30, 30))
    a.ctl_vnow = ns['ctl_view'](frame, None)
    res = a._ctl_step(frame, 10.4, 0.6, '', 320, 200, 'k')       # delta 0.6 > BIG_CHANGE
    assert res is not None and a.ctl.on and a.ctl.n == 1
    res = a._ctl_step(frame, 10.6, 0.6, '', 320, 200, 'k')       # a change after it played is a real one
    assert res is None and not a.ctl.on and a.ctl.stopped == 'scene change'


# ------------------------------------------------------------------------------------- bug 4: MODE: turns lockup
CLICK_TURN = "SCREEN: map\nMODE: turns\nACT: click 600 100\n"


def _drive(ns, a, steps, t0=10.0, color=(40, 40, 40)):
    modes = []
    t = t0
    for _ in range(steps):
        act, _ = a._step(Obs(t, color), a._tools)
        modes.append(a.mode)
        t += 0.2
    return modes, t


def test_turns_mode_is_released_when_clicks_change_nothing(make_agent):
    ns, a = make_agent()
    modes, t = _drive(ns, a, 3)                                   # settle: opening state
    for k in range(3):                                            # the coach keeps answering MODE: turns + a click
        a.last_elapsed = t
        a._read_advice(CLICK_TURN, t, allow_actions=True)
        modes_k, t = _drive(ns, a, 40, t)                         # the click plays, the screen never reacts
        a.turn_until = t - 5                                      # (settled)
    assert a.turn_ban, 'two dead turn moves must switch turns off'
    assert not a.turn_hold
    assert 'switched off' in a.mode_note
    assert ns['OURS_STATS'].get('turn_ban', 0) >= 1
    modes, t = _drive(ns, a, 10, t)
    assert 'turn-wait' not in modes and 'act' in modes             # the actor plays again


def test_turns_mode_stays_when_the_screen_reacts(make_agent):
    ns, a = make_agent()
    t = 10.0
    for k in range(4):
        a.last_elapsed = t
        a._read_advice(CLICK_TURN, t, allow_actions=True)
        _, t = _drive(ns, a, 2, t, color=(40 + 30 * k, 40, 40))
        a.turn_seen = 0.05                                        # the move changed the screen
    assert not a.turn_ban and a.turn_hold


def test_turn_ban_lifts_on_a_scene_change(make_agent):
    ns, a = make_agent()
    a.turn_ban, a.turn_dead, a.mode_note = True, 2, 'x'
    _drive(ns, a, 2, 10.0, color=(40, 40, 40))
    _drive(ns, a, 2, 10.4, color=(250, 250, 250))
    assert not a.turn_ban and a.mode_note == ''


def test_turns_lockup_flag_off_keeps_old_behaviour(make_agent):
    ns, a = make_agent(fix_turn_lockup=False)
    t = 10.0
    for k in range(3):
        a.last_elapsed = t
        a._read_advice(CLICK_TURN, t, allow_actions=True)
        _, t = _drive(ns, a, 20, t)
    assert not a.turn_ban and a.turn_hold


# -------------------------------------------------------------------------- bug 2: coach budget + trim hysteresis
def test_budget_shrinks_after_capped_calls_and_recovers(make_agent):
    ns, a = make_agent()
    for _ in range(3):
        ns['coach_budget_update'](True)
    assert ns['COACH_BUDGET']['think'] == max(ns['COACH_THINK_MIN'], int(((2000 * .6) * .6) * .6))
    low = ns['COACH_BUDGET']['think']
    for _ in range(20):
        ns['coach_budget_update'](False)
    assert ns['COACH_BUDGET']['think'] == ns['COACH_THINK'] and low < ns['COACH_THINK']


def _convo(a, n_pairs):
    for i in range(n_pairs):
        a.convo.messages += [
            {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:x"}}, {"type": "text", "text": f"u{i}"}]},
            {"role": "assistant", "content": f"a{i}", "reasoning_content": "think " * 500}]
    a.convo.tokens = 50000


def test_trim_drops_old_reasoning_and_images_and_keeps_less(make_agent):
    ns, a = make_agent()
    _convo(a, 6)
    a._convo_trim({}, 100.0)
    msgs = a.convo.messages
    assert len(msgs) == 2 * (ns['CONVO_KEEP_PAIRS'] - 1) and a.convo.trims == 1
    assert 'reasoning_content' not in msgs[0] if msgs[0]['role'] == 'assistant' else True
    assert not any(p.get('type') == 'image_url' for m in msgs[:-2] if isinstance(m['content'], list) for p in m['content'])
    assert 'reasoning_content' in msgs[-1]                         # the latest reply keeps its reasoning


def test_trim_flag_off_keeps_three_pairs(make_agent):
    ns, a = make_agent(fix_coach_budget=False)
    _convo(a, 6)
    a._convo_trim({}, 100.0)
    assert len(a.convo.messages) == 2 * ns['CONVO_KEEP_PAIRS']


# ---------------------------------------------------------------------------------------------------- plumbing
def test_all_modules_parse_and_flags_are_known():
    from agent.manifest import AGENT, SETUP, TAIL, O1_FILES
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / 'agent'
    for _, f in SETUP + AGENT + TAIL:
        ast.parse((root / f).read_text())
    for f in O1_FILES:
        ast.parse((root / 'o1' / f).read_text())


def test_unknown_flag_is_refused(make_agent):
    with pytest.raises(AssertionError):
        make_agent(not_a_flag=True)
