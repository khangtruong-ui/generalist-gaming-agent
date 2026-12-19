"""Candidate notebooks of the modular agent: key -> flags (src/agent/flags.py). Add one entry per hypothesis; never edit a built sub_XXX.

Evidence rule (AGENTS.md 2 / 6): every candidate is evaluated with `python3 src/kernel_eval.py run <sub> --games bench` (4 sample games +
8 extra games WITH scores) next to the b2-fixed control, >= 2 runs each, compared with `src/score_report.py compare`; public-LB reads need >= 3.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Candidate:
    key: str
    title: str
    hypothesis: str
    success: str
    risks: str
    flags: dict = field(default_factory=dict)


def flags_of(c: Candidate) -> dict:
    return dict(c.flags)


_SUCCESS = ("mean score over the 8 extra games (src/score_report.py compare, >= 2 runs per side) above the b2-fixed control by more than the "
            "run-to-run spread, and no regression in stuck fraction / latency / refusals; then >= 3 public-LB reads.")

CANDIDATES = {c.key: c for c in [
    Candidate(
        key="b2-fixed",
        title="B2 + four bug fixes (the new control)",
        hypothesis=("The B2 agent with the four defects found in the sub_016/017 traces fixed: truncated controllers accepted as dead no-ops, "
                    "replies across a scene change dropped silently (and fresh controllers killed by the change that predates them), `MODE: turns` "
                    "locking blarglike for 95% of the episode on dead clicks, and a coach that spent ~95% of every game inside capped double calls "
                    "and cache-thrashing trims. No new behaviour: this is what the old control should have been."),
        success=_SUCCESS.replace("above the b2-fixed control by more than the run-to-run spread", "not below the old B2 line (sub_016) on the same benchmark")
        + " Mechanism checks: blarglike `turn-wait` share falls from 95%, coach busy time and fallback share fall, rejected-controller notes appear.",
        risks="Rejecting controllers that do not return on every path may cost a coach round trip per rewrite; the adaptive budget may shorten useful thinking.",
    ),
    Candidate(
        key="b2-fixed-grounding",
        title="B2 fixed + control probe + click overlay (levers 1 and 2)",
        hypothesis=("The coach and actor guess what keys and clicks do from noisy 'screen changed 2.3%' logs (170 s in off_line taking the blue heal for the "
                    "player, 250 s in cavebots guessing builds), and the actor cannot see where its last click landed. A scripted probe of the inputs named "
                    "in obs.info['controls'] in the first ~10 s gives the coach an input -> effect table; a red crosshair on the last click and a white ring "
                    "on the pointer give the actor closed-loop feedback on click accuracy."),
        success=_SUCCESS, risks="The probe spends ~8-10 s of a 600 s episode and may press a destructive key (restart); the overlay may distract the model.",
        flags=dict(probe=True, overlay=True),
    ),
    Candidate(
        key="b2-fixed-controllers",
        title="B2 fixed + perception primitives + controller watchdog (levers 3 and 4)",
        hypothesis=("Coach controllers only see raw-RGB blobs and fail on textured / shaded / grid games; and a controller that fires blindly (cavebots: "
                    "clicking dead coordinates for 3 minutes) is never noticed. s.objects/s.grid/s.patch+match/s.changed widen what a controller can "
                    "perceive; the watchdog hands a blind or pinned controller back and asks the coach for a targeted fix at once."),
        success=_SUCCESS, risks="Bigger controller API = more ways to write a slow controller (the 120 ms call limit still applies); a false-positive watchdog stops a working controller.",
        flags=dict(perception_prims=True, ctl_watchdog=True),
    ),
    Candidate(
        key="b2-fixed-lean-coach",
        title="B2 fixed + smaller coach images + chunked prefill 2048 (lever 5)",
        hypothesis=("Actor p50 is 0.25-0.39 s but spikes to 4-9.6 s whenever a coach prefill runs on the single SGLang instance. 768 px coach images cut the "
                    "prefill tokens ~45% and `--chunked-prefill-size 2048` lets the actor's decode interleave with a coach prefill."),
        success=_SUCCESS + " Mechanism: actor step p95 / max fall on the real-time extra games.",
        risks="Chunk 2048 slows the coach prefill itself and changes the startup CUDA-graph / autotune path (startup must be re-measured twice); smaller images lose fine text.",
        flags=dict(coach_img_side=768, chunk=2048),
    ),
    Candidate(
        key="b2-fixed-all-levers",
        title="B2 fixed + all five levers",
        hypothesis="All structural levers together (probe, overlay, perception primitives, watchdog, lean coach): the upper bound of this batch and the combination to submit if the single-lever arms do not hurt.",
        success=_SUCCESS, risks="Interactions; five changes in one arm cannot be attributed, only the single-lever arms can.",
        flags=dict(probe=True, overlay=True, perception_prims=True, ctl_watchdog=True, coach_img_side=768, chunk=2048),
    ),
]}
