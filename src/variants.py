"""Candidate definitions: one *control* plus four single/combined levers on the zero-shot-clean base.

Every candidate = base notebook (results/base) minus the sample-game solvers (src/base_notebook.py)
+ the shared behaviour-neutral patches + the feature cells listed here. Nothing names a game.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from base_notebook import Cell, replace_once

CELLS_DIR = Path(__file__).parent / "variant_cells"

# mixin class order matters: later entries wrap earlier ones (leftmost = outermost)
FEATURE_FILES = {
    "genre": ("gga-variant-genre", "genre_tactics.py"),
    "stagnation": ("gga-variant-stagnation", "stagnation_mixin.py"),
    "two_frame": ("gga-variant-two-frame", "two_frame_mixin.py"),
    "scene_guard": ("gga-variant-scene-guard", "scene_guard_mixin.py"),
    "turn_batch": ("gga-variant-turn-batch", "turn_batch_mixin.py"),
    "turn_think": ("gga-variant-turn-think", "turn_think_mixin.py"),
}
FEATURE_MIXIN = {"stagnation": "StagnationMixin", "two_frame": "TwoFrameMixin",
                 "scene_guard": "SceneGuardMixin", "turn_batch": "TurnBatchMixin",
                 "turn_think": "TurnThinkMixin"}
FEATURE_ORDER = ("genre", "stagnation", "two_frame", "scene_guard", "turn_batch", "turn_think")        # cell order
MIXIN_ORDER = ("two_frame", "stagnation", "scene_guard", "turn_batch", "turn_think")                    # leftmost = outermost

# Knob features: (cell id, old text, new text) edits to the base cells, each insisting on exactly one match.
THINK_PHASE_HELPER = (
    "COACH_THINK = 2000   # tokens of coach reasoning per call (0: thinking off)\n"
    "# [variant think-phase] the first coach calls of a game discover the rules (long thinking); later calls only steer\n"
    "COACH_THINK_FIRST = 5000\n"
    "COACH_THINK_FIRST_CALLS = 2\n"
    "COACH_THINK_LATER = 1200\n\n\n"
    "def coach_think_for(convo):\n"
    "    \"\"\"Thinking budget (tokens) of this coach call: long on the first calls of a game, short afterwards.\"\"\"\n"
    "    return COACH_THINK_FIRST if (convo is None or convo.turns < COACH_THINK_FIRST_CALLS) else COACH_THINK_LATER\n"
)
KNOBS = {
    "think_phase": [
        ("gga-backend", "COACH_THINK = 2000   # tokens of coach reasoning per call (0: thinking off)\n", THINK_PHASE_HELPER, "think budget helper"),
        ("gga-backend", "'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'max_tokens': COACH_THINK + int(max_new),",
         "'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'max_tokens': coach_think_for(convo) + int(max_new),", "converse max_tokens"),
    ],
    "think_lite": [
        ("gga-backend", "COACH_THINK = 2000   # tokens of coach reasoning per call (0: thinking off)",
         "COACH_THINK = 800   # [variant think-lite] tokens of coach reasoning per call (base: 2000)", "think 800"),
        ("gga-backend", "PLAN_EVERY_S=15.0, PLAN_MIN_GAP_S=6.0", "PLAN_EVERY_S=8.0, PLAN_MIN_GAP_S=3.5", "plan cadence"),
        ("gga-agent-core", "CTL_PLAN_EVERY_S = 6.0 ", "CTL_PLAN_EVERY_S = 4.0 ", "plan cadence while a controller plays"),
    ],
}

# ---- batch 3 knobs -------------------------------------------------------------------------------------------------
FAST_START_OLD = (
    '    precache(str(WHEELHOUSE_DIR))   # wheels first (the install reads them), weights stream in meanwhile\n'
    '    FLASH_ARGS, FLASH_ENV = _prepare_flashnext(str(FLASH_MODEL_DIR), str(FLASH_DRAFT_DIR or ""), str(WHEELHOUSE_DIR))\n'
    '    threading.Thread(target=precache, args=(str(FLASH_MODEL_DIR), str(FLASH_DRAFT_DIR or FLASH_MODEL_DIR)),\n'
    '                     kwargs={"threads": 3}, daemon=True).start()\n'
)
FAST_START_NEW = (
    '    # [variant fast-start] the weights (185 GB, storage-bound: 0.27-0.58 GB/s on the real boxes) are read from t=0 with 8 readers\n'
    '    # (saturation in results/kernel_eval/io_probe), not after the ~80 s bundle extraction with 3. Same bytes, earlier start.\n'
    '    threading.Thread(target=precache, args=(str(FLASH_MODEL_DIR), str(FLASH_DRAFT_DIR or FLASH_MODEL_DIR)),\n'
    '                     kwargs={"threads": 8}, daemon=True).start()\n'
    '    precache(str(WHEELHOUSE_DIR))   # wheels (the install reads them) while the weights stream in\n'
    '    FLASH_ARGS, FLASH_ENV = _prepare_flashnext(str(FLASH_MODEL_DIR), str(FLASH_DRAFT_DIR or ""), str(WHEELHOUSE_DIR))\n'
)
KNOBS["fast_start"] = [("gga-launch", FAST_START_OLD, FAST_START_NEW, "weights pre-read from t=0, 8 readers")]

KNOBS["actor_turns"] = [
    ("gga-agent-core",
     "if mode and mode[0].startswith('turn') and ops and (mouse or allow_kb_turn) and not busy:",
     "if mode and mode[0].startswith('turn') and ops and (mouse or allow_kb_turn) and not busy and not ACTOR_PLAYS_TURNS:",
     "turns: coach move hold off"),
    ("gga-agent-core",
     "TRAIL_HOLD_MS = 1600 ",
     "# [variant actor-turns] a coach reply MODE: turns no longer freezes the actor: the coach keeps steering through its notes, the actor moves\n"
     "ACTOR_PLAYS_TURNS = True\n"
     "TRAIL_HOLD_MS = 1600 ",
     "turns: flag"),
]

KNOBS["turn_think"] = [
    ("gga-backend", "COACH_THINK = 2000   # tokens of coach reasoning per call (0: thinking off)\n",
     "COACH_THINK = 2000   # tokens of coach reasoning per call (0: thinking off)\n"
     "# [variant turn-think] the agent sets this for the coach request it is about to send (None = COACH_THINK)\n"
     "COACH_THINK_NOW = None\n\n\n"
     "def coach_think_now():\n"
     "    return COACH_THINK if COACH_THINK_NOW is None else COACH_THINK_NOW\n",
     "think override helper"),
    ("gga-backend", "'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'max_tokens': COACH_THINK + int(max_new),",
     "'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'max_tokens': coach_think_now() + int(max_new),", "converse max_tokens"),
]

ACTOR_CALL_OLD = "text = MANAGER.generate(SYSTEM_ACT, [img], self._act_prompt(info, el, refused, skey), '',"
ACTOR_CALL_NEW = (
    "text = MANAGER.generate(SYSTEM_ACT, getattr(self, '_act_images', lambda i, e: [i])(img, el),\n"
    "                                        self._act_prompt(info, el, refused, skey), '',"
)


@dataclass
class Variant:
    key: str
    title: str
    features: Tuple[str, ...]
    hypothesis: str
    success_metric: str
    risks: str
    parent: str = "base-minus-solvers"
    notes: List[str] = field(default_factory=list)


VARIANTS: List[Variant] = [
    Variant(
        key="clean-control",
        title="Zero-shot clean control (base B14 minus the 4 sample-game solvers)",
        features=(),
        hypothesis=(
            "Removing the scripted sample-game solvers (forbidden by AGENTS.md rule 1) leaves the general "
            "start-step + Qwen3.8-Flash-Next coach/actor agent untouched. This is the honest reference: its public LB "
            "is expected to read far below the base's 0.36 because 4 of the 16 public games stop being scripted."
        ),
        success_metric="Reference only. Every other candidate is judged against this notebook's reads, not against 0.388.",
        risks="None beyond the base's own noise (single reads move by up to ~0.05).",
    ),
    Variant(
        key="genre-tactics",
        title="Genre tactics: 12 more browser-game archetypes in the coach prompt",
        features=("genre",),
        hypothesis=(
            "The coach prompt lists ~12 genre archetypes; the 28 hidden games span 10 genres. Adding falling-blocks, "
            "snake/maze, paddle, match-3, logic grids, typing/quiz, fighting, strategy/building, aim-and-launch, "
            "point-and-click, one-button and horde-survival tactics gives the coach a better first plan on games whose "
            "genre the list did not cover. Prompt-only, cached in the stateful conversation prefix."
        ),
        success_metric="Higher mean public LB than clean-control over >=3 reads, with no rise in refused actions.",
        risks="Longer coach prompt (+~450 tokens, prefilled once per game); a tactic could mislead on an atypical game.",
    ),
    Variant(
        key="stagnation-pivot",
        title="Stagnation pivot: warn the coach when the score stops rising",
        features=("stagnation",),
        hypothesis=(
            "The agent already collects the coach's SCORE readings but never acts on them. When no reading beats the "
            "current attempt's best for 3 replies and 45 s, the next coach request says so and demands a changed "
            "tactic (or dropping a useless controller). Targets the 'busy but not scoring' failure on hidden games."
        ),
        success_metric="Higher mean public LB than clean-control over >=3 reads; log lines show 'SCORE STAGNANT' fired.",
        risks="Can fire in games whose score legitimately moves slowly (turn-based puzzles) and nudge away from a good plan.",
    ),
    Variant(
        key="two-frame-actor",
        title="Two-frame actor: the fast actor sees an older screenshot beside NOW",
        features=("two_frame",),
        hypothesis=(
            "The actor decides every ~0.25-0.5 s from ONE image, so it cannot see direction or speed of moving objects; "
            "only the slow coach sees earlier frames. A second image ~0.6 s older (same crop and grid) lets it aim "
            "ahead of, and dodge, moving things in action, racing and sports games."
        ),
        success_metric=(
            "Higher mean public LB than clean-control over >=3 reads AND actor thought_s p95 still well under the "
            "0.5 s reply slot (compare the serve log's per-step latency with clean-control)."
        ),
        risks="Doubles actor image tokens (prefill latency); slower actor replies can cost more than the motion cue gains.",
    ),
    Variant(
        key="combined",
        title="Combined: genre tactics + stagnation pivot + two-frame actor",
        features=("genre", "stagnation", "two_frame"),
        hypothesis=(
            "The three levers act on different parts of the agent (coach knowledge, coach feedback, actor perception) "
            "so their effects might add. This tests whether stacking them beats the best single lever."
        ),
        success_metric="Mean public LB above every single-lever candidate over >=3 reads.",
        risks="Masks a lever that hurts; if it does not beat the best single lever, ship that single lever instead.",
    ),
]


# ---- batch 2 (sub_006..sub_010): each lever answers a failure seen in the REAL-model traces of sub_001 on the RTX PRO 6000
# (results/kernel_eval/sub_001: 4 games x 10 min; 39 of 136 coach calls hit the thinking cap, coach replies took 8-21 s,
# a stale controller clicked a Credits page for ~160 s, the coach wrote 100+ identical taps in a turn-based game).
VARIANTS_B: List[Variant] = [
    Variant(
        key="think-phase",
        title="Think-phase: long coach reasoning on the first two calls of a game, short afterwards",
        features=("think_phase",),
        hypothesis=(
            "Measured on the real model: 23-58% of coach calls (blarglike 50%, cavebots 58%) end at the 2000-token thinking cap and "
            "need a second 'finish your answer' call, and replies take 15-21 s, so the coach sees a 10-minute game only ~30 times. "
            "The first two calls are where the rules are discovered; later calls mostly renew a plan. Giving the first two calls 5000 "
            "thinking tokens and later calls 1200 should raise the quality of the first plan and shorten every later reply."
        ),
        success_metric=(
            "Higher mean public LB than clean-control over >=3 reads; in the eval log: fewer fallbacks per coach call after call 2 and "
            "a lower median coach gap (results/kernel_eval)."
        ),
        risks="A 1200-token cap may truncate genuinely hard mid-game reasoning (the fallback then answers from the unfinished analysis).",
    ),
    Variant(
        key="think-lite-fast-loop",
        title="Think-lite: 800-token coach reasoning and a faster coach cadence",
        features=("think_lite",),
        hypothesis=(
            "The opposite bet to think-phase: in real-time games the coach loop (15-21 s per reply with 2000 thinking tokens) is slower than "
            "the game changes, and the GPU is only ~63% utilised. Capping thinking at 800 tokens and asking again every 8 s "
            "(min gap 3.5 s; 4 s while a controller plays) should give ~2x more coach decisions, repairing bad controllers sooner."
        ),
        success_metric=(
            "Higher mean public LB than clean-control over >=3 reads; in the eval log: coach replies per game up >=1.5x with no rise in "
            "refused actions and actor p95 thought_s still < 0.6 s (the actor shares the GPU with more coach calls)."
        ),
        risks="Shallow reasoning can mis-read rules (puzzle / strategy games); more coach calls compete with the actor for the GPU.",
    ),
    Variant(
        key="scene-guard",
        title="Scene guard: leave credits / settings / help pages at once and stop controllers there",
        features=("scene_guard",),
        hypothesis=(
            "Seen in sub_001's cavebots run: after a game over the agent reached the Credits page and a controller written for play kept "
            "clicking there for ~160 s (27% of the game). The base counts only title / pause / game-over screens as menus. When the coach's "
            "own SCREEN line names a credits / settings / options / help / about page the next coach request carries an explicit 'leave now, "
            "no controller' note, a running controller is stopped, and both prompts say these pages are not the game."
        ),
        success_metric=(
            "Higher mean public LB than clean-control over >=3 reads; no coach reply keeps an off-game screen for >2 replies "
            "(eval log, coach.json)."
        ),
        risks="A game whose real play happens inside an 'options' style panel (settings-driven sims) could be pushed out of it.",
    ),
    Variant(
        key="turn-batch",
        title="Turn batch: at most 6 moves per turn-based ACT, no blind 100-tap chains",
        features=("turn_batch",),
        hypothesis=(
            "Seen in sub_001's blarglike run (turn-based dungeon, battery drains per move): the coach answered MODE: turns with the same "
            "`tap ArrowDown; wait 200` repeated >100 times until its token budget ended, which walks into walls blind, burns the "
            "battery and forces a fallback call; the game stayed on floor 1 for most of 10 minutes. Cutting a turns-mode ACT to 6 moves "
            "(waits free) makes the coach look at the new screen every few moves."
        ),
        success_metric=(
            "Higher mean public LB than clean-control over >=3 reads; in the eval log: blarglike coach replies shorter, fewer "
            "fallbacks, floor/score on screen rising (shots/)."
        ),
        risks="More coach calls per move on long forced routes; only affects games the coach classifies as MODE: turns.",
    ),
    Variant(
        key="robustness-bundle",
        title="Robustness bundle: think-phase + scene guard + turn batch + stagnation pivot",
        features=("think_phase", "scene_guard", "turn_batch", "stagnation"),
        hypothesis=(
            "The four levers touch different parts of the agent (coach budget, off-game screens, turn-based programs, score feedback) and each "
            "answers an observed failure, so their effects might add. This is the stacking test for batch 2: keep it only if it beats "
            "every single lever it contains."
        ),
        success_metric="Mean public LB above think-phase, scene-guard, turn-batch and sub_003 (stagnation) over >=3 reads each.",
        risks="Masks a lever that hurts; if it does not beat the best single lever, ship that single lever.",
    ),
]


# ---- batch 3 (sub_011..sub_013): startup safety + the turn-based bottleneck seen in every real-model blarglike trace
# (`turn-wait` = 429-2407 of ~2000-2650 agent steps: the coach's move is the only input and each reply takes 8-21 s)
VARIANTS_C: List[Variant] = [
    Variant(
        key="fast-start",
        title="Fast start: weights pre-read from t=0 with 8 readers (otherwise the control)",
        features=("fast_start",),
        hypothesis=(
            "Startup is the biggest reliability risk found on the RTX PRO 6000: 430-510 s on a fast-disk box, 730-780 s on a slow one, "
            "against a hard 900 s limit (METHODOLOGY section 10.6). The 185 GB weight pre-read begins only after the wheel pre-read and the "
            "~80 s bundle extraction and uses 3 readers; the I/O probe measured 220-245 MB/s with 3 readers and 293-320 MB/s with 8. "
            "Starting 8 readers at t=0 reads the same bytes earlier and faster. Gameplay is byte-identical to sub_001, so this notebook is "
            "also a second control read."
        ),
        success_metric=(
            "In the kernel eval: startup (`startup.json`) at least 60 s below the 430-782 s of the 6 earlier runs on the same kind of box, "
            "no OOM / page-cache regression; public LB within noise of sub_001 (it must not be worse)."
        ),
        risks="Wheel/tarball reads compete with the weight reads for the same disk; a slower extraction could cancel the gain (measured, not assumed).",
    ),
    Variant(
        key="actor-turns",
        title="Actor turns: the fast actor keeps playing when the coach says MODE: turns",
        features=("fast_start", "actor_turns"),
        hypothesis=(
            "In every real-model blarglike trace the turn hold (coach's ACT is the only input until its next reply, 8-21 s per reply) made "
            "46-65% of steps `turn-wait` skips and the dungeon stayed on floor 1. With the hold off, the coach still steers through its "
            "SCREEN / LEARNED / PLAN notes (and may write controllers) while the 0.3-0.4 s actor plays on every step, so a turn-based game gets "
            "10-30x more moves per minute, each made on a fresh screenshot instead of a blind chain. Generic: acts on the coach's own MODE field."
        ),
        success_metric=(
            "Kernel eval of the turn-based sample game: `turn-wait` steps ~0, stuck fraction below the 35-65% of the earlier runs, deeper progress on the "
            "HUD in shots/; public LB >= sub_011 over >=3 reads with no extra failed games."
        ),
        risks="Mouse-based turn games where one wrong click is costly (the coach can no longer veto a move); the actor reads the board less deeply than the coach.",
    ),
    Variant(
        key="turn-think",
        title="Turn think: 500-token coach reasoning while the coach plays a turn-based game",
        features=("fast_start", "turn_think"),
        hypothesis=(
            "The opposite way to unblock the same bottleneck as actor-turns: keep the coach as the mover (it reads boards better than the "
            "actor) but cap its thinking at 500 tokens whenever the turn hold is on, so a move costs ~4-6 s instead of 8-21 s, i.e. 2-4x more "
            "moves. Real-time games never enter the hold and keep the full 2000 tokens."
        ),
        success_metric=(
            "Kernel eval of the turn-based sample game: `turn-wait` share and coach gap in turns mode down >=2x with fallbacks not exploding; "
            "public LB >= sub_011 over >=3 reads."
        ),
        risks="Shallow thinking on puzzle-style turn games (sokoban-like) where careful lookahead matters; more fallback calls.",
    ),
]


# ---- batch 4 (sub_014, sub_015): the two turn-mode remedies WITHOUT the startup change.
# The first real-model evals of sub_011 / sub_012 (fast-start) were ready only at ~2380 s (limit 900 s): weight pre-read 856-968 s with 8 readers
# (the 3-reader runs took 321-695 s) and SGLang's own load_weight 2210 s. Until a control run says whether that was the Kaggle disk or the
# change, the turn-mode levers are evaluated on the original startup so that their behaviour is measured with the model up.
VARIANTS_D: List[Variant] = [
    Variant(
        key="actor-turns-solo",
        title="Actor turns: the fast actor keeps playing when the coach says MODE: turns (original startup)",
        features=("actor_turns",),
        hypothesis=VARIANTS_C[1].hypothesis,
        success_metric=VARIANTS_C[1].success_metric.replace("sub_011", "sub_001"),
        risks=VARIANTS_C[1].risks,
    ),
    Variant(
        key="turn-think-solo",
        title="Turn think: 500-token coach reasoning while the coach plays a turn-based game (original startup)",
        features=("turn_think",),
        hypothesis=VARIANTS_C[2].hypothesis,
        success_metric=VARIANTS_C[2].success_metric.replace("sub_011", "sub_001"),
        risks=VARIANTS_C[2].risks,
    ),
]

BATCHES = {"a": VARIANTS, "b": VARIANTS_B, "c": VARIANTS_C, "d": VARIANTS_D}


def apply_variant(cells: List[Cell], variant: Variant) -> List[Cell]:
    """Return a new cell list with the variant's feature cells inserted and wired in."""
    cells = list(cells)
    by_id = {c.cell_id: c for c in cells}
    insert_at = next(i for i, c in enumerate(cells) if c.cell_id == "gga-agent-revision") + 1
    new_cells: List[Cell] = []

    for feat in FEATURE_ORDER:
        if feat in variant.features and feat in FEATURE_FILES:
            cell_id, fname = FEATURE_FILES[feat]
            new_cells.append(Cell("code", (CELLS_DIR / fname).read_text(encoding="utf-8").rstrip() + "\n", cell_id))

    for feat, edits in KNOBS.items():
        if feat in variant.features:
            for cell_id, old, new, what in edits:
                by_id[cell_id].source = replace_once(by_id[cell_id].source, old, new, f"{feat}: {what}")

    mixins = [FEATURE_MIXIN[f] for f in MIXIN_ORDER if f in variant.features]
    if mixins:
        select = (
            "# [variant] the model agent = the base RevisionAgent wrapped by this candidate's mixins\n"
            f"class VariantAgent({', '.join(mixins + ['RevisionAgent'])}):\n"
            "    pass\n"
        )
        new_cells.append(Cell("code", select, "gga-variant-select"))
        start = by_id["gga-agent-start"]
        start.source = replace_once(start.source, "MODEL_AGENT = RevisionAgent", "MODEL_AGENT = VariantAgent", "select VariantAgent")

    if "two_frame" in variant.features:
        core = by_id["gga-agent-core"]
        core.source = replace_once(core.source, ACTOR_CALL_OLD, ACTOR_CALL_NEW, "actor call -> _act_images")

    cells[insert_at:insert_at] = new_cells
    return cells
