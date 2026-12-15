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
}
FEATURE_MIXIN = {"stagnation": "StagnationMixin", "two_frame": "TwoFrameMixin"}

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


def apply_variant(cells: List[Cell], variant: Variant) -> List[Cell]:
    """Return a new cell list with the variant's feature cells inserted and wired in."""
    cells = list(cells)
    by_id = {c.cell_id: c for c in cells}
    insert_at = next(i for i, c in enumerate(cells) if c.cell_id == "gga-agent-revision") + 1
    new_cells: List[Cell] = []

    for feat in ("genre", "stagnation", "two_frame"):
        if feat in variant.features:
            cell_id, fname = FEATURE_FILES[feat]
            new_cells.append(Cell("code", (CELLS_DIR / fname).read_text(encoding="utf-8").rstrip() + "\n", cell_id))

    mixins = [FEATURE_MIXIN[f] for f in ("two_frame", "stagnation") if f in variant.features]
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
