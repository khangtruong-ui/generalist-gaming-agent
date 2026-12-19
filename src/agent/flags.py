# Agent flags: defaults here, per-candidate overrides come from the AGENT_FLAGS dict the packager writes in the
# `gga-flags` cell before this one (src/package_agent.py). Every behaviour change that is not a pure bug fix is a flag, so a
# candidate notebook is "the same code with different flags" and A/B differences are attributable.
DEFAULT_FLAGS = dict(
    # ---- bug fixes (on by default; flags exist only so an A/B can show their effect) ----
    fix_truncated_controller=True,   # reject a def control(s) cut off mid-function / not returning on every path
    fix_held_controller=True,        # a coach reply that arrives across a scene change is held + the coach is told
    fix_turn_lockup=True,            # MODE: turns is switched off after moves that change nothing on screen
    fix_coach_budget=True,           # adaptive thinking budget (fewer length-capped double calls) + trim hysteresis
    # ---- structural levers (off by default; see METHODOLOGY.md section 13) ----
    probe=False,                     # lever 1: first-seconds control-discovery probe -> action/effect table for the coach
    overlay=False,                   # lever 2: crosshair on the last click + motion trail on actor/coach frames
    perception_prims=False,          # lever 3: s.match / s.cells / s.changed primitives for coach-written controllers
    ctl_watchdog=False,              # lever 4: hand a blind (no-hit / pinned) controller back and tell the coach
    chunk=8192,                      # lever 5: SGLang --chunked-prefill-size (smaller: a coach prefill blocks the actor for less time)
    coach_img_side=1024,             # lever 5: long side of coach images (actor keeps IMG_SIDE); 768 = smaller prefill
    genre_tactics=False,             # prompt-only: more genre archetypes in the coach's tactics list
)
try:
    FLAGS = {**DEFAULT_FLAGS, **AGENT_FLAGS}          # AGENT_FLAGS: written by the packager (absent in unit tests)
except NameError:
    FLAGS = dict(DEFAULT_FLAGS)
_unknown = set(FLAGS) - set(DEFAULT_FLAGS)
assert not _unknown, f'unknown agent flags: {sorted(_unknown)}'
print('agent flags:', {k: v for k, v in FLAGS.items() if v != DEFAULT_FLAGS[k]} or 'defaults')
