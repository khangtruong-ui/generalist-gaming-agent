# [variant: turn-think] Short coach reasoning while the coach is the one making the moves of a turn-based game.
# Seen on the real model (results/kernel_eval/*, a turn-based dungeon): in MODE: turns the coach's ACT is the ONLY input, so every move waits
# for a coach reply (8-21 s with 2000 thinking tokens); 429-2407 of ~2000-2650 agent steps were `turn-wait` skips and the dungeon stayed on floor 1.
# Thinking is capped at TURN_THINK tokens for requests sent while the turn hold is on (the cap hit is already handled by the base
# fallback call, which answers from the unfinished analysis with the prefix cached). Real-time games never enter the hold: unchanged there.
TURN_THINK = 500


class TurnThinkMixin:
    def _plan_request(self, info, el, refused):
        global COACH_THINK_NOW
        try:
            COACH_THINK_NOW = TURN_THINK if (self.turn_hold and COACH_THINK > TURN_THINK) else None
            if COACH_THINK_NOW is not None:
                self.turn_think_calls = getattr(self, 'turn_think_calls', 0) + 1
        except Exception as e:
            COACH_THINK_NOW = None
            print('turn-think error:', repr(e)[:120])
        return super()._plan_request(info, el, refused)
