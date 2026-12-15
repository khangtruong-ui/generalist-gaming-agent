---
name: post-session-skill-retro
description: >-
  Consolidates session learnings into AGENTS.md and .agents/skills/ in a single
  pass AFTER coding, evaluation, and submission generation finish and BEFORE
  committing and opening the PR. Prevents mid-session prompt-cache invalidation
  and accidental token overcharge.
---

# Post-Session Agentic Markdown & Skill Retro

Continuously refining `AGENTS.md` and `.agents/skills/` is strongly encouraged so every session makes future agents faster, safer, and more effective on GGA.

## Strict Timing Rule (Token & Cache Cost Control)

- **WHEN TO RUN:** **ONLY AFTER** all coding, experiments, evaluations, and `submissions/sub_{00i}.ipynb` generation/validation are completely finished, and **IMMEDIATELY BEFORE** final commit & PR creation.
- **WHEN NOT TO RUN:** **Never** edit `AGENTS.md` or `.agents/skills/` mid-session while iterating on code or running pilots. Modifying agentic markdown/skills mid-session invalidates prompt context and triggers accidental agent token overcharges.

## Retro Checklist

1. **Harvest 1–3 High-Leverage Lessons from This Session:**
   - Environment or harness surprises (e.g., `PATH`/`LD_LIBRARY_PATH` quirks, browser/Xvfb flags, cgroup limits).
   - Serving/inference wins or pitfalls (e.g., vLLM/SGLang flags, quantization wrappers, KV-cache OOM thresholds, prompt-lookup settings).
   - Reusable evaluation or submission-packaging commands/scripts you wrote or wished existed.
2. **Route Knowledge to the Right Layer (Progressive Disclosure):**
   - **`AGENTS.md`:** Add or tighten only concise, non-negotiable rules or key constants; prune anything obsolete so `AGENTS.md` remains scannable.
   - **`.agents/skills/<skill-name>/SKILL.md` & `scripts/`:** Put multi-step procedures, diagnostic checklists, reference tables, and reusable helper scripts here (create a new skill folder if a distinct workflow emerged).
3. **Verify Lightly & Summarize in PR:**
   - Run `python3 -m py_compile` on any edited Python skill scripts and `bash -n` on any edited shell scripts.
   - Add a brief **Post-Session Agentic/Skill Updates** section to the PR description listing what changed and why.
