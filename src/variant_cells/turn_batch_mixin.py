# [variant: turn-batch] Stop blind move chains in turn-based games.
# Seen on the real model (results/kernel_eval/sub_001, blarglike, a turn-based dungeon with a battery that drains per move): the
# coach answered MODE: turns with `tap ArrowDown; wait 200; tap ArrowDown; wait 200; ...` repeated until its token budget ended
# (the same line > 100 times). Played blind, that walks into walls and burns the battery; the 1000-token reply also hits the
# length cap, which costs a second fallback call. Here a turns-mode ACT is cut to TURN_MAX_MOVES moves (waits do not count),
# so the coach looks at the screen again after a few moves, and the prompt says so.
import re as _re_tb

TURN_MAX_MOVES = 6
_TB_LINE = ('\nTURNS mode: ACT holds at most 6 moves. After them you see the new screen and decide again. For one repeated move write '
            '`tap KEY N` (N up to 6), never a long list of identical taps with waits between them.')


def _cap_turn_act(act, limit=TURN_MAX_MOVES):
    parts = [p.strip() for p in (act or '').split(';') if p.strip()]
    out, moves = [], 0
    for p in parts:
        if p.lower().startswith('wait'):
            out.append(p)
            continue
        m = _re_tb.match(r'(?i)^(tap|press|key)\s+(\S+)\s+(\d+)\s*$', p)
        n = int(m.group(3)) if m else 1
        if moves + n > limit:
            if m and moves < limit:                      # shorten `tap K 20` to what is left
                out.append(f'{m.group(1)} {m.group(2)} {limit - moves}')
                moves = limit
            break
        out.append(p)
        moves += n
    while out and out[-1].lower().startswith('wait'):
        out.pop()
    return '; '.join(out)



def _install_turn_batch_prompts():
    global SYSTEM_PLAN
    if '\nReply in exactly this format' in SYSTEM_PLAN:
        SYSTEM_PLAN = SYSTEM_PLAN.replace('\nReply in exactly this format', _TB_LINE + '\nReply in exactly this format', 1)


try:
    _install_turn_batch_prompts()
except Exception as _e:
    print('turn-batch prompts skipped:', repr(_e)[:120])


class TurnBatchMixin:
    def _new_game(self):
        super()._new_game()
        self.turn_caps = 0

    def _turn_advice(self, fields):
        try:
            act = fields.get('ACT')
            if act:
                capped = _cap_turn_act(act)
                if capped != act.strip():
                    self.turn_caps += 1
                    fields = dict(fields)
                    fields['ACT'] = capped
        except Exception as e:
            print('turn-batch error:', repr(e)[:120])
        return super()._turn_advice(fields)
