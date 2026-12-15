# METHODOLOGY.md — Generalist Gaming Agent Technical Log

> Living engineering & research log for Kaggle's [Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent/overview) competition.

---

## 1. Problem Formulation & Real-Time Constraints

- **Environment:** 32 browser games across 10 genres, executed via Playwright + Chromium + `Xvfb` at **20 FPS** continuous lockstep (1 decision tick = 4 frames = 200 ms; simulation continues while `Agent.step` computes).
- **Observation (`obs`):** `image` (current JPEG), `frames` (frames since last decision), `history` (up to 8 prior frames), `info` (`description`, `controls`, `remaining_s`, `width`, `height`), `elapsed_s`, `frame`.
- **Action Space (`gga.protocol.Action`):** `click`, `move`, `drag`, `scroll`, `press_key`, `hold_keys`, `key_down`, `key_up`, `wait`, `sequence`, `skip`.
- **Hard Kaggle Limits:**
  - Startup (setup + Chromium/Xvfb + server + weight loading + `Agent.__init__`) ≤ **15 minutes**.
  - Per-step inference timeout ≤ **90 seconds**.
  - Offline execution (`isInternetEnabled: false`) on **NVIDIA RTX Pro 6000**.
  - Public LB = 16 games (4 public + 12 hidden); Private LB = 16 hidden games.

---

## 2. Baseline Reference & Public Landscape

Public LB reads are single, noisy (+-0.02, up to 0.05). The public board averages 16 games INCLUDING the 4 sample games; the private board (final rank) has none of them.

| Reference | Architecture / Serving | Key Idea | Reported Public LB | Notes |
| :--- | :--- | :--- | :---: | :--- |
| Starter (`martynaplomecka/gga-starter-gemma-4-31b-on-transformers`) | Gemma 4 31B QAT W4A16 (Transformers) | Single-frame VLM -> 0-999 grid JSON action | - | Baseline reference |
| **`goodpjw2008/...digit-key-fix-lb-noise-study` (our base)** | Qwen3.8-Flash-Next 125B MoE W4A16 on Pennyroyal SGLang + MTP drafter; stateful thinking coach + fast actor + coach-written Python controllers | digit-key fix on lightningv08's agent | title 0.388 (best read); own mean 0.358 (n=6) | **Routes the 4 sample games to scripted solvers.** Solvers "score near the cap" (lopure's notebook), so ~4 of the ~5.7 summed points behind 0.358 are solver points: the 12 other public games average roughly 0.14. Forbidden here (AGENTS rule 1) and zero value for the private board. |
| lightningv08 / ozertuu / kindasomethin / alexchilton / dosjannazirbayev families | same stack, variants of coach cadence, think budget, stall recovery, failure notes | - | 0.34-0.43 titles, means ~0.36-0.38 | Same plateau; all differences are inside the read-to-read noise (alexchilton: 0.410 then 0.358 for identical code). |
| Daniel Franzen (LB #1, 0.588) | unknown (no public GGA notebook) | - | 0.588 | Author of the Pennyroyal runtime and ARC-AGI-3 harness the whole field reuses. The plateau is therefore not the ceiling. |

--- | :--- | :--- | :---: | :--- |
| Starter (`martynaplomecka/gga-starter-gemma-4-31b-on-transformers`) | Gemma 4 31B QAT W4A16 (Transformers) | Single-frame VLM -> 0-999 grid JSON action + prompt lookup | — | Baseline reference |

---

## 3. Experiment & Trial Log

Every pilot and full run (kept and discarded) should be logged here and in `results/`:

| Trial ID | Scale | Hypothesis & Change | 4-Game Metrics (Progress / Turns / Refused) | Latency (`med` / `p95` / `max`) | Peak VRAM | Decision |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| T0 | 4 games x 0.5 min, MOCK model | clean-control (sub_001, draft build): does the solver-free base load and play? | 4/4 ok, 0 agent errors, refused 0-1 (mock garbage replies) | agent step 0.23-0.47 / 0.26-0.76 / 1.03 s (CPU-bound on a 4-core T4 box, mock answers in 0.15 s) | n/a (no GPU model) | keep |
| T1 | 4 games x 0.5 min, MOCK | drafts of 002-005 | 16/16 ok, 0 agent errors; genre text in 15-16/16 coach prompts (002, 005 only); 2 images on 172/179 actor calls (004, 005 only) | as T0 (+0.04-0.09 s for two-frame) | n/a | superseded by T3 (notebooks were rebuilt with the latency print) |
| T2 | 1 game x 2.5 min, MOCK flat score | does the stagnation warning fire? (003, 005) | `SCORE STAGNANT` in 3 coach prompts each; 0 agent errors | 0.23 / 0.26 / 0.9 s | n/a | keep |
| T3 | 5 final files x 4 games x 0.5 min, MOCK | final-file verification | 20/20 ok, 0 agent errors, 0 decision timeouts | two-frame +0.01-0.09 s median vs control | n/a | keep (this is the evidence in the ledger) |
| T4 | combined x 4 games x 3 min, MOCK, rising score | soak: late-episode stability, no false stagnation alarms | 4/4 ok, 0 errors, 0 stagnant notes | 0.24-0.53 s median, max 1.25 s | n/a | keep |
| - | not run | scripted-solver variant of the base | - | - | - | discarded by policy (AGENTS rule 1) |
| - | not run | real Qwen3.8-Flash-Next quality/latency | - | - | - | impossible here: 2x Tesla T4 (2x15 GB) cannot load the 125B MoE and SGLang/Pennyroyal targets SM120 (RTX PRO 6000); needs that GPU |

All T-rows use `src/mock_model_server.py`: they validate plumbing and lever wiring, not decision quality. Run them with
`src/local_eval.py` (summaries in `results/local_eval/`), unit tests with `src/test_variants.py`.

---

## 4. Candidate Submission Batches (`submissions/sub_{00i}.ipynb`)

Track multi-candidate batches generated per run in [`submissions/README.md`](./submissions/README.md) and [`results/submissions_ledger.json`](./results/submissions_ledger.json).

---

## 5. Error Analysis & Generalization Notes

- **Zero-Shot Rule:** Do not hardcode rules, pixel coordinates, or control overrides specific to the 4 public sample games.
- **Common Failure Modes to Track:**
  - Startup > 15 min (missing `KAGGLE_IS_COMPETITION_RERUN` guard, slow single-stream weight reads, missing `remove_dispatch`, slow SGLang/vLLM compilation).
  - Step latency > 200 ms–2 s causing missed reactions in real-time action/arcade games.
  - Menu / title / game-over traps where the agent repeats an ineffective gameplay key instead of clicking Start/Retry.
  - Refused actions (out-of-bounds coordinates, invalid key names vs `gga.protocol.NAMED_KEYS`, malformed JSON).

---

## 6. GPU & Inference Telemetry Log

No GPU-bound workload ran in this session: the only GPUs present were 2x Tesla T4 (15 GB each), the Qwen3.8-Flash-Next server was never started, and the
mock model server is CPU-only. `GPUMonitor` was therefore not applicable and there is no peak-VRAM or `gpu_telemetry_summary.json` to report.
Startup wall-clock is likewise unmeasured (the base reports ~6.5 min with the prebuilt SGLang cache; the pre-flight now requires that cache).
Measured instead: the agent's own per-step CPU time (above) which matters because it adds to every model call.

## 7. Session lessons (2026-12-15)

- Public leaderboard numbers of the whole Qwen3.8-Flash-Next family are inflated by scripted sample-game solvers; judge by relative reads of solver-free notebooks.
- `kaggle competitions download generalist-gaming-agent` works (356 MB) and `python -m gga.runner --game G --agent path/agent.py` runs real games on CPU at speed 0.999.
- `/kaggle/input` can be read-only on a Kaggle SSH box: mirror the kit elsewhere and set `GGA_ROOT`.
- The repo validator `ast.parse`s cells, so `%%writefile` magics must be turned into plain Python.
- Never `pkill -f <pattern in your own command>`: it killed the shell once this session.

## 8. Test instances vs. the target: difficulties and what a "mock model" is

**Target:** every `submissions/sub_XXX.ipynb` is written for the **RTX PRO 6000** and the **large model** (Qwen3.8-Flash-Next 125B MoE, W4A16, served by
the Pennyroyal SGLang fork with the MTP drafter, plus the prebuilt SM120 kernel cache). That is a fixed requirement, not a choice made for testing.

**Test instance used so far (and likely again):** 2x Tesla T4 (15 GB each, ~30 GB VRAM total), 4 CPU cores, 31 GB RAM, Kaggle SSH box, Python 3.13, `/kaggle/input` read-only.

| Difficulty | Consequence | Workaround used |
| :--- | :--- | :--- |
| The model does not fit: the checkpoint is listed at ~181 GB on disk (125B MoE) vs ~30 GB VRAM; the SGLang wheels/kernels are built for SM120 (Blackwell), the T4 is SM75 | The real stack cannot be started, so no quality, latency, VRAM or startup-time measurement of the submitted agent is possible here | Mock model (below); all such numbers stay "unmeasured" until a run on the RTX PRO 6000 |
| Two T4s do not help: tensor-parallel over 30 GB still cannot hold the weights, and the kernels do not target them | Same | None; do not spend time on it |
| 4 CPU cores run Chromium + Xvfb + agent together | Agent-side CPU time per step (0.23-0.5 s) is inflated and only usable for *relative* comparisons between candidates | Run one browser set at a time; keep game `speed` ~1.0 |
| `/kaggle/input` is read-only; Kaggle queues are unreliable | Cannot mirror the exact Kaggle layout; cannot run the notebooks end to end | Kit mirrored in a scratch dir + `GGA_ROOT`; notebooks are only *handed off* (`submissions/`), never pushed |
| Real LB reads are the only quality signal, they are noisy (+-0.02..0.05) and the user submits them | A candidate cannot be ranked from this box | >=3 reads per candidate; reads are logged in the table below and in `results/submissions_ledger.json` |

**What "mock model" means here:** `src/mock_model_server.py` is NOT a smaller LLM. It is a tiny HTTP server that returns **canned, pseudo-random,
format-correct text** (e.g. `hold ArrowRight 400`, a fixed coach template with a scripted SCORE line, a few intentionally bad replies and a deliberately
broken controller). It looks at nothing in the screenshot. So it can prove: the agent starts, every step returns a legal action, exceptions are not swallowed,
a lever's text/images actually reach the request, fallbacks work. It cannot say anything about whether the model plays well, how a real model would react to
a change, or real latency. Scores/"stuck" fractions from it are meaningless.

**Possible upgrade (not built):** serve a small real vision-language model on the T4s behind the same OpenAI-style endpoint. That would additionally catch
parsing/format problems on genuine free-form model text (which canned replies cannot), but its play quality would still not transfer to the 125B model.

**Workflow from now on:** (1) build notebooks for the large model with `src/build_submissions.py`; (2) smoke-test plumbing on any available instance with
`src/local_eval.py` + the mock; (3) the user submits on the RTX PRO 6000 and reports public-LB reads (and, if readable, the notebook run log lines
`agent step latency so far:` / `coach thinking so far:`); (4) the next session uses those reads to rank candidates and design the next batch.

### Public LB reads (fill in after submitting; one row per read)
| Notebook | Variant | Read # | Public LB | Date | Run-log notes (step latency p95, coach stats, startup time) |
| :--- | :--- | :---: | :---: | :--- | :--- |
| sub_001 | clean-control | | | | |
| sub_002 | genre-tactics | | | | |
| sub_003 | stagnation-pivot | | | | |
| sub_004 | two-frame-actor | | | | |
| sub_005 | combined | | | | |
