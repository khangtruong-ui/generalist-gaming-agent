# Structural levers (flags in flags.py; all off by default). Loaded after commands.py (needs parse_program at call time only).
#   probe     lever 1: scripted control-discovery probe -> input/effect table for the coach
#   overlay   lever 2: red crosshair on the last click, white ring on the pointer, drawn on actor/coach frames
#   watchdog  lever 4: a controller that finds nothing / keeps one command on a still screen is handed back with a reason
import re as _lre
from collections import deque as _ldeque

import numpy as _lnp
from PIL import Image as _LImage, ImageDraw as _LDraw

PROBE_MAX = 10           # probes tried (each ~0.8 s of game time)
PROBE_HOLD_MS = 450      # a key probe holds the key this long
PROBE_WINDOW_S = 30.0    # the probe gives up this long after it started (a controller took over, or the game is slow)
PROBE_GAP = 3            # grid points (0.2 s) to wait after a probe before reading its effect and starting the next
WATCHDOG_BLIND = 25      # controller calls (5 s) in a row in which none of its queries found anything
WATCHDOG_PINNED = 40     # calls (8 s) with one unchanged command and (almost) no screen change
MARK_KEEP = 3            # click marks drawn

_ARROWS = ('ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown')


def probe_candidates(controls, description=''):
    """The inputs worth trying, from the controls text: [(label, program text in the command language)]. No game knowledge."""
    text = f'{controls} {description}'
    low = text.lower()
    out = []

    def add(label, prog):
        if all(label != l for l, _ in out):
            out.append((label, prog))

    if _lre.search(r'arrow', low):
        for k in _ARROWS:
            add(f'hold {k}', f'hold {k} {PROBE_HOLD_MS}')
    if _lre.search(r'\bwasd\b|\bw\s*,?\s*a\s*,?\s*s\s*,?\s*d\b', low):
        for k in 'wasd':
            add(f'hold {k}', f'hold {k} {PROBE_HOLD_MS}')
    if _lre.search(r'\bspace\b', low):
        add('tap Space', 'tap Space')
    if _lre.search(r'\benter\b|\breturn\b', low):
        add('tap Enter', 'tap Enter')
    for m in _lre.finditer(r"[\"'‘“]([A-Za-z])[\"'’”]", text):          # 'R' to restart
        add(f'tap {m.group(1).lower()}', f'tap {m.group(1).lower()}')
    m = _lre.search(r'press (?:any key|a key)', low)
    if m and not out:
        add('tap Space', 'tap Space')
    if _lre.search(r'click|mouse|pointer|aim|drag|tap', low):
        add('click centre', 'click 500 500')
        add('click upper left', 'click 250 250')
        add('click lower right', 'click 750 750')
    if not out:                                                          # nothing readable: the universal four
        for k in _ARROWS + ('Space',):
            add(f'hold {k}', f'hold {k} {PROBE_HOLD_MS}')
        add('click centre', 'click 500 500')
    # keyboard first (cheap, reversible), then pointer
    return sorted(out, key=lambda x: x[0].startswith('click'))[:PROBE_MAX]


def _changed_region(a, b, tol=0.06):
    """(share changed, cx, cy, w, h) on the 0-999 grid for two small grey frames, or (0.0, ...) when nothing changed."""
    if a is None or b is None or a.shape != b.shape:
        return 0.0, 0, 0, 0, 0
    m = _lnp.abs(a - b) > tol
    share = float(m.mean())
    if not m.any():
        return share, 0, 0, 0, 0
    ys, xs = _lnp.nonzero(m)
    h, w = m.shape
    return (share, int((xs.min() + xs.max() + 1) / 2 * 1000 / w), int((ys.min() + ys.max() + 1) / 2 * 1000 / h),
            int((xs.max() - xs.min() + 1) * 1000 / w), int((ys.max() - ys.min() + 1) * 1000 / h))


class ControlProbe:
    """Plays each candidate input once, early in a game, and records what it changed: an input -> effect table for the coach."""

    def __init__(self, candidates):
        self.todo = list(candidates)
        self.rows = []                    # (label, share, cx, cy, w, h)
        self.cur = None                   # (label, grey frame before the probe)
        self.wait = 0
        self.done = not self.todo

    def next_program(self, small):
        """Called once per observation with the grey game-area frame; returns a program text, or None while waiting / when done."""
        if self.done:
            return None
        if self.cur is not None:
            self.wait -= 1
            if self.wait > 0:
                return None
            label, before = self.cur
            self.rows.append((label,) + _changed_region(before, small))
            self.cur = None
        if not self.todo:
            self.done = True
            return None
        label, prog = self.todo.pop(0)
        self.cur, self.wait = (label, small), PROBE_GAP
        return prog

    def table(self):
        if not self.rows:
            return ''
        lines = []
        for label, share, cx, cy, w, h in self.rows:
            lines.append(f'  {label}: ' + ('nothing changed' if share < 0.002 else
                                          f'{100 * share:.1f}% of the screen changed, around ({cx},{cy}) spanning {w}x{h}'))
        return 'CONTROL PROBE (input -> effect, measured in the first seconds; effects of earlier probes can overlap):\n' + '\n'.join(lines)


def draw_marks(img, marks, pointer, box, el):
    """img: PIL view of the game area. marks: [(px, py, t, label)] screen pixels; pointer: (px, py) or None; box: (x0, y0, x1, y1)
    screen-pixel box that `img` shows (None: the whole screen, scale from W/H = img size)."""
    if not marks and pointer is None:
        return img
    im = img.convert('RGB')
    d = _LDraw.Draw(im)
    w, h = im.size
    if box:
        x0, y0, x1, y1 = box
    else:
        x0, y0, x1, y1 = 0, 0, None, None

    def to_view(px, py):
        if x1 is None:
            return None
        return (px - x0) * w / max(1, x1 - x0), (py - y0) * h / max(1, y1 - y0)

    def ring(p, r, color, width):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], outline=color, width=width)

    for i, (px, py, t, label) in enumerate(list(marks)[-MARK_KEEP:]):
        p = to_view(px, py)
        if p is None or not (-20 <= p[0] <= w + 20 and -20 <= p[1] <= h + 20):
            continue
        last = i == len(list(marks)[-MARK_KEEP:]) - 1
        col = (255, 40, 40) if last else (255, 150, 150)
        ring(p, 11, col, 2)
        d.line([p[0] - 18, p[1], p[0] + 18, p[1]], fill=col, width=1)
        d.line([p[0], p[1] - 18, p[0], p[1] + 18], fill=col, width=1)
        d.text((p[0] + 13, p[1] + 9), f'{label} {max(0, el - t):.0f}s', fill=col)
    if pointer is not None:
        p = to_view(*pointer)
        if p is not None and 0 <= p[0] <= w and 0 <= p[1] <= h:
            ring(p, 6, (255, 255, 255), 2)
    return im


class ControllerWatchdog:
    """Judges a running controller from its recent calls. blind: its queries (s.find / s.objects / s.me ...) found nothing for
    WATCHDOG_BLIND calls in a row (a colour that does not exist: it is firing at nothing). pinned: one command repeated for
    WATCHDOG_PINNED calls while the screen did not change (a key held into a wall, a click on a dead spot)."""

    def __init__(self):
        self.blind = 0
        self.same = 0
        self.last = None

    def update(self, seen_counts, command, screen_changed):
        """seen_counts: {query: n blobs found} of this call. Returns '' or the reason to hand back."""
        if seen_counts and not any(seen_counts.values()):
            self.blind += 1
        else:
            self.blind = 0
        if command and command == self.last and not screen_changed:
            self.same += 1
        else:
            self.same = 0
        self.last = command
        if self.blind >= WATCHDOG_BLIND:
            return (f'blind: none of its queries found anything in the last {self.blind} calls '
                    f'({self.blind * 0.2:.0f} s); the colours / thresholds it uses are not on screen')
        if self.same >= WATCHDOG_PINNED:
            return (f'pinned: it sent the same command {self.same} times in a row while the screen did not change '
                    f'({self.same * 0.2:.0f} s)')
        return ''
