# [variant: scene-guard] Get off non-game screens (credits, settings, help ...) fast and never let a controller keep playing them.
# Seen on the real model (results/kernel_eval/sub_001, cavebots): after a game over the agent landed on a Credits screen and a
# stale controller kept clicking for ~160 s of a 600 s game. The base only treats title / pause / game-over screens as "menus".
# Generic: reads only the coach's own SCREEN line; nothing names a game.
import re as _re_sg

OFFGAME_RE = _re_sg.compile(
    r'\b(?:credits?|settings?|options?|about|help|how[- ]to[- ]play|instructions?|leader ?boards?|high ?scores?|achievements?|'
    r'tutorial menu|language|sound menu|audio)\b[^.\n]{0,24}\b(?:screen|menu|page|dialog|panel|overlay|window)\b|'
    r'\b(?:screen|menu|page|dialog|panel|overlay|window)\b[^.\n]{0,12}\b(?:credits?|settings?|options|help|about)\b', _re_sg.I)
OFFGAME_START_RE = _re_sg.compile(r'^\s*(?:the |a |an )?(?:\w+ ){0,2}?(?:credits?|settings?|options|help|about|how[- ]to[- ]play|instructions?|leader ?boards?)\b', _re_sg.I)
MAINMENU_RE = _re_sg.compile(r'main menu|title|start screen|play button|start button|buttons?\b', _re_sg.I)   # a menu that LISTS settings/credits is the way into the game


def is_offgame_screen(line):
    line = _re_sg.sub(r'^\s*SCREEN\s*:\s*', '', line or '', flags=_re_sg.I)   # the field name itself says "screen"
    return bool(OFFGAME_START_RE.search(line) or (OFFGAME_RE.search(line) and not MAINMENU_RE.search(line)))


OFFGAME_NOTE = ('OFF-GAME SCREEN: your SCREEN line names a credits / settings / options / help / about page. That is not the game and '
                'no score is earned there. Leave it NOW: tap Escape, or click its OK / Back / Close / X / Done button (centre of the '
                'button), then click Play / Start / Resume. Reply CODE: none (do not write a controller for this screen), and after '
                'leaving say in LEARNED which button leads into the game so you never click the others again.')
_SG_SYSTEM_LINE = ('\n- Credits, Settings, Options, Help, About and Leaderboard pages are NOT the game: leave them at once (Escape, or OK / Back / '
                   'Close), then press Play / Start. Never click a menu button that is not Play / Start / Continue / Retry unless the brief needs it.')


def _install_scene_guard_prompts():
    global SYSTEM_ACT, SYSTEM_PLAN
    marker = '\nReply with ONE line of commands and nothing else.'
    if marker in SYSTEM_ACT:
        SYSTEM_ACT = SYSTEM_ACT.replace(marker, _SG_SYSTEM_LINE + marker, 1)
    for m in ('\nReflect like a coach reviewing a replay', '\nMODE says who plays between your replies'):
        if m in SYSTEM_PLAN:
            SYSTEM_PLAN = SYSTEM_PLAN.replace(m, _SG_SYSTEM_LINE + '\n' + m, 1)
            break


try:
    _install_scene_guard_prompts()
except Exception as _e:   # never let a prompt tweak stop the notebook
    print('scene-guard prompts skipped:', repr(_e)[:120])


def _screen_line(notes):
    return next((l for l in (notes or '').splitlines() if l.upper().startswith('SCREEN')), '')


class SceneGuardMixin:
    def _new_game(self):
        super()._new_game()
        self.offgame_notes = 0

    def _plan_request(self, info, el, refused):
        req = super()._plan_request(info, el, refused)
        try:
            if req and len(req) > 5 and req[5] == 'plan' and is_offgame_screen(_screen_line(self.notes)):
                self.offgame_notes += 1
                if self.ctl is not None and self.ctl.on:
                    self._ctl_stop('off-game screen', el)       # a controller written for play must not run on a credits page
                req = list(req)
                req[2] = req[2] + '\n' + OFFGAME_NOTE
                req = tuple(req)
        except Exception as e:
            print('scene-guard error:', repr(e)[:120])
        return req
