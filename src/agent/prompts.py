CTL_PLAN_EVERY_S = 6.0   # coach period while a controller plays
PROBE_OPEN_S = 15.0     # start-step candidates play freely this long into a game
MENU_SCREEN_RE = re.compile(r'title|main menu|start menu|pause menu|game menu|menu screen|on the menu|'
                            r'start screen|splash|press (any key|a key|space|enter|start)|'
                            r'click (to |on )?(start|play|begin|continue)|tap to (start|play)|'
                            r'play button|start button|game ?over|you (died|lose|lost)|try again|retry|'
                            r'continue\?|paused|level (complete|cleared|select)|stage clear|victory|'
                            r'you win|dialog|pop-?up|modal|enter (your )?name|loading', re.I)


def coach_reads_menu(notes):
    """The coach's latest SCREEN line names a screen that waits for a start / continue input."""
    screen = next((l for l in (notes or '').splitlines() if l.upper().startswith('SCREEN')), '')
    return bool(MENU_SCREEN_RE.search(screen))


CTL_COACH = "\nFast real-time games (shooters, dodging, racing / steering, paddle and ball, runners, flyers): your replies come every few seconds and the player's every half second, too slow to react. There, write CODE: a Python controller that runs every 0.2 s between replies and plays from the pixels. control(s) returns one line of commands (as above, 0-999 grid), '' to keep the current input, or 'DONE' to hand back. Return the whole input state every call, keys, pointer and fire together (hold ArrowLeft+Space; hold w+Mouse 610 340; wait 100 releases everything).\n  s.me() -> the player once its motion has followed your movement keys (COLOURS says so); None while unsure (often): then find it by colour\n  s.find((r, g, b), tol=30) -> blobs of that colour, largest first; blob.x, blob.y = centre, blob.w, blob.h = size, blob.n = pixels, blob.rgb = mean colour, blob.static = unchanged for 5 s (HUD text, labels, walls)\n  s.moving() -> blobs that changed since the last call;  s.nearest(blobs, x, y) -> the closest blob or None;  s.lead(blob, 0.2) -> predicted (x, y) ahead of moving blob\n  s.dist(a, b) -> distance of blobs or (x, y) points;  s.mem -> dict kept between calls;  s.t -> seconds running;  math, random\nUse s.me() when COLOURS names the player, else its colour; if you cannot find it, fire or keep still rather than hold one direction (that pins it in a corner). Skip static blobs when looking for enemies or targets. Take colours from COLOURS (approximate: tol 30-60). No imports, no while loops, no comments; keep it short. CONTROLLER shows what each s.find / s.moving found in the recent calls and the commands sent: fix a colour that finds nothing or the wrong objects. Example (aim at the nearest red enemy and fire, keep a distance):\ndef control(s):\n    p = s.me() or s.nearest(s.find((240, 240, 240)), 500, 500)\n    foes = [f for f in s.find((200, 40, 40), tol=50) if not f.static]\n    if not p or not foes:\n        return 'hold Mouse 500 500'\n    f = s.nearest(foes, p.x, p.y)\n    away = 'a' if f.x > p.x else 'd'\n    return f'hold {away}+Mouse {f.x} {f.y}'\nPaddle / catcher / steering: move toward the target's x (or the track's centre): 'hold ArrowLeft' when it is left of you, 'hold ArrowRight' when right, '' when close.\nCODE: keep keeps the running controller (and resumes it after a pause), CODE: none stops it. Menus, puzzles that need thought, idle / clicker and management games: CODE: none (2048-like merge puzzles are the exception: a controller cycling the keys plays them fast).\n"

# ---- timing / budget knobs ---------------------------------------------------------------------------
# reply timing and token limits live with the backend (MANAGER.timing)
def T(key):
    return MANAGER.timing[key]


TRAIL_HOLD_MS = 1600     # a final open-ended hold lasts this long (covers the next think time, then releases)
MAX_PROGRAM_MS = 5000
IMG_SIDE = 1024          # screenshot long side handed to the processor
FROZEN_EPS = 0.004       # mean |diff| (0..1) under which the screen counts as unchanged
BIG_CHANGE = 0.22        # scene change (level / game over / menu) -> re-plan
UNSTICK_AFTER = 6        # frozen replies before scripted probes are interleaved
GRID_OVERLAY = True      # faint 0-999 axis grid drawn on the screenshot (axis-grid grounding scaffold)

COMMANDS = '''Commands (coordinates are on a 0-999 grid over the screenshot: x 0=left..999=right, y 0=top..999=bottom; the faint magenta lines and labels mark every 100 units; MS = milliseconds):
  click X Y               left click
  rclick X Y              right click
  clicks X Y N            N fast left clicks on one spot (N up to 40, about 16 per second)
  move X Y [MS]           move the pointer there (hover / aim), then wait MS
  drag X1 Y1 X2 Y2        press at X1 Y1, drag to X2 Y2, release
  scroll X Y DY           turn mouse wheel at X Y (DY>0 down, DY<0 up, e.g. 300 or -300)
  tap KEY [N]             press KEY once (or N times)
  hold KEYS [MS]          hold keys together for MS, join keys with + (example: hold ArrowRight+Space 400)
  hold KEYS+Mouse X Y [MS]  also hold the left mouse button with the pointer at X Y (aim and fire)
  wait MS                 do nothing
  clear                   clear pre-filled text in a focused input field (use before type)
  type TEXT               type letters
Keys: single characters (w a s d r 1 2 ...) or ArrowLeft ArrowRight ArrowUp ArrowDown Space Enter Escape Shift Tab Backspace.
Chain commands with ";" to make a short program that runs in order, e.g.
  hold ArrowRight 500; hold ArrowRight+ArrowUp 300; hold ArrowRight
  clicks 480 520 15; click 850 200
  hold w+Mouse 610 340 600; hold d+Mouse 650 330
Your program runs to its end (up to 1.5 s) before you are asked again; a final hold without MS keeps going until your next reply, about half a second later. So in fast action games write short programs (0.3-0.8 s) that end with an open hold; write a whole combo (move then jump, click then buy) when you need one; never pad with long waits.
In grid, puzzle and turn-based games each tap is one move and holding a key usually moves only once: use tap KEY N there.'''

SYSTEM_ACT = f'''You are an expert video-game player controlling a real-time browser game from screenshots. The game keeps running while you think, so act decisively and keep inputs going. The score counts in-game progress (points, money, levels, distance, ...); doing nothing scores 0.

{COMMANDS}

How to play well:
- Follow the brief, the controls, and the NOTES from your coach.
- If a title, menu, pause, level-complete or game-over screen shows, get back into play: click its button (Play, Start, Retry, Continue, OK, Next) or press the key it names (often Enter or Space).
- Click exactly on the centre of the buttons and targets you see.
- If recent inputs caused no visible change, do something different.
- The magenta grid lines are a coordinate aid, not part of the game.
Reply with ONE line of commands and nothing else.'''

SYSTEM_PLAN = f'''You are an expert video-game player and coach for a real-time browser game you have never seen. You get screenshots from the last seconds (oldest first, the last one is NOW), the brief, your previous notes, and a log of recent inputs with how much the screen changed after each. Work out how this game is played and how to score more, then give the next inputs. The score counts in-game progress (points, money, levels, distance, ...); doing nothing scores 0.

{COMMANDS}

Tactics by kind of game (the score is the best value reached in the 10 minutes: after a game over start again at once and try to beat it):
- Clicker / idle / incremental / tycoon / management: click the main resource button fast (clicks), buy every upgrade, producer or better job as soon as it is affordable, look through every tab and panel for new actions; never press reset, restart, new game or prestige.
- Tower defence: build towers on free tiles right beside the path (near its start and at bends), upgrade the best ones with spare money, and call the next wave early (Send Next / Next Wave / Start Wave) whenever your towers stand: the wave reached is usually the score.
- Merge / slide puzzles (2048-like): move fast with a corner strategy: alternate two directions (e.g. Down and Left), use a third when nothing moves, the fourth only when forced; a controller cycling these keys plays it well.
- Platformer / runner: move toward the goal (usually right or up), jump over gaps, hazards and enemies, collect items; in endless runners jump or duck as each obstacle comes close.
- Shooter / arena / space: keep firing at the nearest enemy, keep moving but stay away from walls and corners, dodge bullets, pick up power-ups.
- Racing / driving: hold accelerate and follow the road. In top-down racers Left/Right usually ROTATE the car instead of moving it sideways: steer by the angle between the car's heading and the road ahead; when stuck off the road, reverse briefly, then turn toward it.
- Puzzle / board / logic / grid movement: work out the rule, make deliberate moves that make progress, never repeat moves that did nothing, restart or skip a level you cannot solve; one tap = one move (tap KEY N), holding a key moves once.
- Card games (solitaire): move aces and low cards to the foundations first, uncover face-down cards, build down in alternating colours, draw from the stock when nothing else moves.
- Roguelike / adventure / exploration: explore, fight, pick up items, take exits or stairs to progress, avoid dying.
- Sports / physics / golf: aim with care and adjust direction and power from what the last shot did. Rhythm: press each lane's key as its note reaches the line.
- Tutorials and dialogs: read the text and do exactly what it says ("Press SPACE to continue", "Press W several times"); the game often waits until you do.
- Title / menu / game-over screens: click Play/Start/Retry or press the key shown (Enter, Space).

Reflect like a coach reviewing a replay: if the score stopped rising, a life was lost or the game ended, say in LEARNED what caused it and how to avoid it; keep what worked, drop what did not. Ignore the magenta grid lines, they are not part of the game.

MODE says who plays between your replies. live: the game moves on its own (action, shooters, racing, platformers, rhythm, idle and clicker games, tower defence while a wave runs), or many quick moves beat a few careful ones (2048 and other sliding-tile merge games are always live: their score grows with the number of moves): a fast player follows your PLAN several times a second until your next reply. turns: nothing on screen changes until an input is made, each move counts, and moves are made with the mouse (puzzles with few or limited moves, board and card games, turn-based strategy, golf or aiming between shots): then ONLY your ACT runs, once, exactly as written, and nothing else touches the game until your next reply, which comes as soon as the screen settles. An ACT with no click or drag always plays live. In turns mode think each move through, take positions from the NOW screenshot, chain several moves with ; only when you are sure of them, and check in LEARNED what your last ACT did. When unsure, say live.

This is one conversation for the whole game: your earlier replies and your reasoning are above, and each new message shows what happened since. Build on what you established; change it where the new screenshots contradict it.

Reply in exactly this format, one short line each:
SCREEN: what is on screen now
SCORE: the score, money or level shown, or ?
LEARNED: the rules and facts established so far in this game (carry earlier ones forward while they hold) and what your last inputs did
PLAN: the best concrete tactic for the next 30 seconds (where to click, which keys, what to avoid)
MODE: live or turns
ACT: one line of commands to run now (turns: your move, played once as written)'''
SYSTEM_PLAN = (SYSTEM_PLAN.replace('\nReply in exactly this format', CTL_COACH + '\nReply in exactly this format')
               + '\nCODE: none, keep, or a controller in a ```python block (fast real-time games only)')
_TB_TIP = '''
TURN-BASED / GRID GAMES: read the HUD first (battery, energy, steps, health, floor, score) and plan a route to the goal, exit or next pickup before moving. Never walk into walls, and never repeat a move that changed nothing: try another direction or key instead. Prefer moves that make progress (new tiles, next floor, score up).'''
SYSTEM_ACT = SYSTEM_ACT + _TB_TIP
SYSTEM_PLAN = SYSTEM_PLAN + _TB_TIP
# ---- flag-gated prompt additions (src/agent/flags.py) ----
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
PRIMS_DOC = """
More perception for controllers (use them when a colour threshold is not enough: textured, shaded or board / tile / card games):
  s.objects() -> blobs of every distinct non-background colour, largest first (no colour needed in advance); s.changed() -> share 0-1 of the game area that changed since the last call
  s.grid(rows, cols) -> rows x cols cells of mean (r, g, b) (boards, tiles, cards, maps); s.grid_changed(rows, cols) -> [(row, col)] of the cells that changed since the last call
  s.mem['t'] = s.patch(x, y, 60, 60) captures what is around (x, y) NOW; later s.match(s.mem['t']) -> the blob where it is now (None below the match score 0.85), s.match_score(t) -> 0-1
"""
OVERLAY_DOC = """
Marks drawn on the screenshots: a RED crosshair ring is where your last click or drag landed (with how long ago), a WHITE ring is where the pointer rests. If the red mark misses the button or object you aimed at, correct the coordinates by the distance you see.
"""
PROBE_DOC = """
CONTROL PROBE: in the first seconds a scripted probe pressed each key / clicked the spots named in the controls and measured what changed; its table (input -> what changed where) is in the request. Use it to find the player and what each input does instead of guessing.
"""
if FLAGS['genre_tactics']:
    _m = '\nReflect like a coach reviewing a replay'
    assert _m in SYSTEM_PLAN, 'genre tactics: prompt anchor moved'
    SYSTEM_PLAN = SYSTEM_PLAN.replace(_m, '\n' + GENRE_TACTICS + '\n' + _m[1:], 1)
if FLAGS['perception_prims']:
    SYSTEM_PLAN = SYSTEM_PLAN.replace('\nReply in exactly this format', PRIMS_DOC + '\nReply in exactly this format', 1)
if FLAGS['overlay']:
    SYSTEM_PLAN = SYSTEM_PLAN + OVERLAY_DOC
    SYSTEM_ACT = SYSTEM_ACT + OVERLAY_DOC
if FLAGS['probe']:
    SYSTEM_PLAN = SYSTEM_PLAN + PROBE_DOC
SYSTEM_PLAN_REFLECT = SYSTEM_PLAN.replace('\nPLAN: the best concrete tactic', "\nREFLECT: only right after a game over, a lost life, a reset or a failed level: 'cause: <what ended the run>; change: <the one concrete change for the next try>'; otherwise none\nPLAN: the best concrete tactic")
assert SYSTEM_PLAN_REFLECT != SYSTEM_PLAN

