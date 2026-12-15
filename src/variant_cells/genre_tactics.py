# [variant: genre-tactics] More genre archetypes for the coach's tactics list (prompt only).
# The base prompt names ~12 archetypes; the 28 hidden games span 10 genres. These lines add common
# browser-game archetypes the list lacks. Generic genre knowledge only: nothing here names a game.
GENRE_TACTICS = """- Falling blocks (Tetris-like): move and rotate each piece so rows fill without holes; use the down / drop key only once the piece is lined up; keep the stack low.
- Snake / maze chase / Pac-Man-like: a key sets the heading and the character keeps going: plan turns early, never reverse into your own body, collect food or pellets, avoid walls and enemies.
- Pong / Breakout / paddle: launch the ball first (Space or click), then keep the paddle under the ball (a controller tracking the ball's x does this well).
- Match-3 / bubble shooter / tile clearing: choose the move that clears the most pieces (swap two neighbours by drag or by two clicks); in shooters aim the pointer at the biggest group of one colour and click.
- Minesweeper / sudoku / nonogram logic: act first on cells the rules prove safe or forced, deduce the rest, flag with right-click only when sure; never guess while a deduction exists.
- Typing / word / quiz / trivia: read the prompt, click the input if needed, `type TEXT`, then tap Enter; fast correct answers beat slow perfect ones.
- Fighting / brawler / duel: close the distance, repeat attacks, block or back off from incoming ones, use specials when the brief names their keys.
- Strategy / RTS / city, base or farm building: build income first (producers, workers, farms), then defence or expansion; use the hotkeys from the brief, hover the spot before pressing a build key, and spend money as it arrives.
- Physics / aim-and-launch (cannon, slingshot, golf-like): drag or hold to set angle and power, release, see where it landed, then correct.
- Point-and-click adventure / visual novel / escape room: click every highlighted or odd-looking object, advance all dialogue, pick up items and use them where they fit.
- One-button runners and flappers: tap or hold in a steady rhythm and time each input to the NEXT gap or obstacle, not the current one.
- Survival / horde shooters / .io games: keep moving, kite enemies in wide circles, collect XP and power-ups, stay off the screen edge."""


def _insert_genre_tactics():
    global SYSTEM_PLAN
    # Preferred spot: end of the tactics list, just before the coach-review paragraph. Fail soft: if the
    # base prompt ever changes shape the agent keeps its original prompt (never raise here).
    for marker in ('\nReflect like a coach reviewing a replay', '\nMODE says who plays between your replies',
                   '\nReply in exactly this format'):
        if marker in SYSTEM_PLAN:
            SYSTEM_PLAN = SYSTEM_PLAN.replace(marker, GENRE_TACTICS + '\n' + marker, 1)
            return marker.strip()[:40]
    return None


try:
    print('genre tactics inserted before:', _insert_genre_tactics())
except Exception as _e:   # pragma: no cover - never let a prompt tweak stop the notebook
    print('genre tactics skipped:', repr(_e)[:120])
