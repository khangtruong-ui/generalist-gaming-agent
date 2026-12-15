# [variant: stagnation-pivot] Tell the coach when the score has stopped rising.
# The base agent already parses the coach's `SCORE:` line into `self.scores` but only echoes it back as text.
# Here the readings of the CURRENT attempt are tracked; when no reading beats the attempt's best for
# SCORE_STAGNANT_TURNS replies AND SCORE_STAGNANT_S seconds of game time, the next coach request carries a
# plain warning: what is being done is not scoring, say why, change the tactic (or stop a useless controller).
# Generic: it only reads the number the coach itself reports for whatever game is on screen.
import re as _re_stag

SCORE_STAGNANT_TURNS = 3      # coach replies without a new best reading ...
SCORE_STAGNANT_S = 45.0       # ... and at least this much game time since that best
SCORE_RESET_DROP = 0.5        # a reading below this share of the previous one starts a new attempt (game over / retry)
_SCORE_NUM = _re_stag.compile(r'-?\d[\d,]*(?:\.\d+)?')


def _score_value(text):
    m = _SCORE_NUM.search(text or '')
    if not m:
        return None
    try:
        return float(m.group(0).replace(',', ''))
    except ValueError:
        return None


class StagnationMixin:
    def _new_game(self):
        super()._new_game()
        self.score_series = []        # (game seconds, value) of the current attempt, one per coach reply
        self.stagnation_notes = 0

    def _read_advice(self, out, el, *, allow_actions=True):
        super()._read_advice(out, el, allow_actions=allow_actions)
        try:
            m = _re_stag.search(r'(?im)^\s*SCORE\s*:\s*(.*)$', out or '')
            v = _score_value(m.group(1)) if m else None
            if v is None or getattr(self, 'on_boundary', False):
                return
            s = self.score_series
            if s and s[-1][1] > 0 and v < SCORE_RESET_DROP * s[-1][1]:
                s.clear()                 # score fell back: a new attempt, not a stall
            s.append((el, v))
            del s[:-16]
        except Exception as e:
            print('score tracking error:', repr(e)[:120])

    def _stagnation_note(self, el):
        s = self.score_series
        if len(s) < SCORE_STAGNANT_TURNS + 1 or coach_reads_menu(self.notes):
            return ''
        best_i = 0
        for i, (_, v) in enumerate(s):
            if v > s[best_i][1]:
                best_i = i
        replies_since = len(s) - 1 - best_i
        secs_since = el - s[best_i][0]
        if replies_since < SCORE_STAGNANT_TURNS or secs_since < SCORE_STAGNANT_S:
            return ''
        self.stagnation_notes += 1
        readings = ', '.join(f'{t:.0f}s: {v:g}' for t, v in s[-5:])
        return ('SCORE STAGNANT: the score has not gone above ' + f'{s[best_i][1]:g}' + f' for {replies_since} replies '
                f'({secs_since:.0f} s); recent readings {readings}. What you are doing is not scoring. In LEARNED name the '
                'most likely reason (wrong target, wrong input, a rule you have not found, a hazard, an idle screen), then '
                'change the tactic clearly: other inputs, another part of the screen, other buttons, tabs or menus. If a '
                'controller is running and not helping, reply CODE: none or write a different one.')

    def _plan_request(self, info, el, refused):
        req = super()._plan_request(info, el, refused)
        try:
            if req and len(req) > 5 and req[5] == 'plan':
                note = self._stagnation_note(el)
                if note:
                    req = list(req)
                    req[2] = req[2] + '\n' + note
                    req = tuple(req)
        except Exception as e:
            print('stagnation note error:', repr(e)[:120])
        return req
