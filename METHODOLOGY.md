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
| T5 | 5 final files x 4 games x 3 min x 2 repetitions (40 runs, ~3.8 h), REAL 4B VLM stand-in (Qwen3-VL-4B-Instruct fp16, 1 replica per T4) | Does the real free-form model text parse, do all levers reach the real model, does anything crash/time out over 3-min episodes? | 40/40 ok, 0 agent-log errors, 0 decision timeouts. Actor commands valid 953/953 (100%), coach replies in the required field format 301/301 calls (100%, 0 cut off), 0 coach code blocks (see section 9). refused 0-1 per run. **No ground-truth score exists locally** (public kit withholds score readers) | agent `thought_s` per game: 0.19-0.28 s median on the turn-based games (no model call), 2.2-4.0 s median / 3.2-8.3 s p95 / max 16 s where the actor is called; server request time actor 2.9-3.0 / 4.4-6.5 / <=8.2 s, coach 31-35 / 41-58 / <=78.5 s (~10k-token prompts) | GPU0 (actor) 9.5 GB, GPU1 (coach) 14.0 GB of 15 GB | keep as evidence of plumbing/format robustness; **not** a ranking (section 9) |
| T5a | 1 game x 1.5 min, REAL 4B VLM | first smoke run | 7 coach OOMs (CUDA out of memory, prompt >4.5k tokens), actor fine | actor 3.7 s | GPU1 14.5 GB (full) | discarded; fixed in the server (section 9) |
| T6 | sub_001 x 4 games x 10 min, REAL Qwen3.8-Flash-Next on an RTX PRO 6000 kernel session (`src/kernel_eval.py`) | First real-model measurement of the control: startup, latency, VRAM, behaviour (section 10) | 4/4 ok, 9436 turns, 0 refused, 0 agent errors; game speed 1.0 (blarglike 0.89) | agent step p50 0.04-0.07 / p95 0.27-0.51 / max 2-6.3 s (actor-only calls p50 0.27-0.48 s) | 93.3 GB of 97.9 (SGLang pool), GPU util mean 63% | keep (control reference) |
| T7 | sub_004 (two-frame actor) x 4 games x 10 min, REAL, RTX PRO 6000 | Does the second image cost latency? (its own decision rule) | 4/4 ok, 8406 turns, 0 refused | actor-only p50 0.32-0.57 s, p95 0.54-0.95 s: **+0.10 to +0.46 s p95 vs control on 3 of 4 games** (cavebots +0.46) | 93.4 GB, util 54% | **fails its latency criterion (p95 +<=0.15 s)**; startup 782 s (slow disk, see section 10) |
| T8 | probes of kernel hardware (`khangtruong1108/gga-gpu-probe*`) | Can a pushed kernel use the RTX PRO 6000? | yes, but only with competition source + competition docker image + machine_shape | - | 95 GB card, 176 GB RAM, 65 bf16 TFLOPS | keep (recipe in section 10) |
| T9 | sub_006..010 x 4 games x 0.5 min, MOCK, local | Plumbing of the batch-2 levers before spending Kaggle sessions | 20/20 game runs ok, 0 agent errors, 0 backend errors (refused 0-1 per game is canned-text noise) | CPU box, relative only | n/a | keep |
| T10 | sub_006, 008, 009, 010 x 4 games x 10 min, REAL, RTX PRO 6000 (one run each) | Crash/latency/VRAM check of batch 2 on the real model | all 16 game runs ok, 0 refused; startup 430-733 s | actor p95 0.27-0.60 s, max 6.3 s | 93.3-93.4 GB, util 59-66% | keep as plumbing evidence only (one run each cannot rank levers, section 10.6)
| T10b | sub_007 x 4 games x 10 min, REAL | same | **not run**: kernel queued 80 min, deleted | - | - | discarded (time limit) |
| T11 | weight-read I/O probe on the RTX PRO 6000 kernel (`results/kernel_eval/io_probe`) | Do more reader threads shorten the startup? | 3 thr 220-245 MB/s, 8-64 thr 293-320 MB/s (cold files) | - | - | keep: patch proposed, NOT shipped (needs an end-to-end startup measurement) |
| T12 | sub_011 (fast-start) and sub_012 (fast-start + actor-turns) x 4 games x 10 min, REAL, RTX PRO 6000 (2026-12-16 23:32) | Does reading the weights from t=0 with 8 readers shorten startup? (section 11.2) | games played mostly WITHOUT the model (no-model 2982/2999 steps in game 1) | n/a | 93.3 GB (012: 71.6 GB, model still loading) | **discarded: model ready only at ~2380 s (limit 900 s)**; weight pre-read 856-968 s, SGLang load_weight 2210 s |
| T13 | sub_001 control re-run (original startup), `results/kernel_eval/sub_001_rerun1` | Same-window control for T12 and behaviour reference | 4/4 ok, 9118 turns, 0 refused; blarglike `turn-wait` 2092 of 2682 steps, stuck 0.65 | actor p95 0.16-0.38 s | 93.3 GB | keep (startup 432 s) |
| T14 | sub_014 (actor-turns, original startup) x 4 x 10 min, REAL | Does letting the actor play in `MODE: turns` remove the turn-wait bottleneck? (section 11.3) | 4/4 ok, 6935 turns, 0 refused; blarglike `turn-wait` 0, stuck 0.30, coach 43 calls | blarglike p95 see report | 93.3 GB | **keep: candidate** (startup 424 s) |
| T15 | sub_015 (turn-think, original startup) x 4 x 10 min, REAL | Does a 500-token coach budget in the turn hold shorten the wait? | 4/4 ok, 8266 turns, 0 refused; blarglike `turn-wait` 1215 of 1995, stuck 0.49 | blarglike p95 0.53 s | 93.3 GB | keep as weaker alternative (startup 551 s) |
| T16 | sub_011 (fast-start) re-run, REAL (2026-12-17 03:05) | Was T12 the disk or the change? | model ready at 2556 s again (pre-read 824 s, load_weight 2373 s) | n/a | 93.3 GB | **confirmed: fast-start is harmful** (controls in neighbouring windows: 424 s and 551 s) |
| - | not run | scripted-solver variant of the base | - | - | - | discarded by policy (AGENTS rule 1) |
| - | not run | real Qwen3.8-Flash-Next quality/latency | - | - | - | impossible here: 2x Tesla T4 (2x15 GB) cannot load the 125B MoE and SGLang/Pennyroyal targets SM120 (RTX PRO 6000); needs that GPU |

T0-T4 use `src/mock_model_server.py` (canned text), T5/T5a use the real small VLM stand-in `src/vlm_standin_server.py`. Both validate plumbing and lever wiring, not decision quality. Run them with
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

**Upgrade (built, section 9):** `src/vlm_standin_server.py` serves a small real vision-language model (Qwen3-VL-4B-Instruct) on the two T4s behind the same endpoint, so the agent sees genuine free-form model text. Its play quality still does not transfer to the 125B model.

**Workflow from now on:** (1) build notebooks for the large model with `src/build_submissions.py`; (2) smoke-test plumbing on any available instance with
`src/local_eval.py` + the mock; (3) the user submits on the RTX PRO 6000 and reports public-LB reads (and, if readable, the notebook run log lines
`agent step latency so far:` / `coach thinking so far:`); (4) the next session uses those reads to rank candidates and design the next batch.

---

## 9. Real small-VLM stand-in on the T4s (what it proves, what it cannot)

**Setup.** `src/vlm_standin_server.py`: Qwen3-VL-4B-Instruct, fp16 (T4 has no bf16), one replica per GPU: actor requests -> GPU0, coach/revise -> GPU1, same
OpenAI-style endpoint and message format as the SGLang server. `src/local_eval.py --backend-url` points the harness at it (`/reset` before and `/stats` after every notebook;
`local_runtime.py` additionally traces the agent's internal mode per step). Loading both replicas took 27 s / 6 s (cached). Run: `python3 src/vlm_standin_server.py ... &`,
then `python3 src/local_eval.py submissions/sub_00*.ipynb --minutes 3 --backend-url http://127.0.0.1:8101 --out DIR`, then `src/summarize_vlm_eval.py DIR...`.

**Declared deviations from the real stack** (all reported in `/stats`): no thinking mode (`reasoning_content` empty; the real coach thinks up to 2000 tokens); coach history cut to
the last 3 exchanges (HF `generate` has no prefix cache; prefill is slow on T4); images down-scaled to <=360k pixels; coach reply capped at 450 tokens; actor and coach on separate GPUs
(the real server shares one GPU); greedy actor / T=0.6 coach as the agent requests.

**Difficulties found and fixed (useful for any future T4 work):**
1. *OOM at ~4.5k tokens.* On sm75 there is no flash-attention kernel and HF requests native GQA in SDPA, which only the flash/math kernels support -> fallback to the O(L^2)-memory math kernel.
   Fix: `transformers.integrations.sdpa_attention.use_gqa_in_sdpa = lambda *a, **k: False` (expand KV heads ourselves) so the memory-efficient kernel is eligible. Result: a 10.5k-token prompt peaks at 10.5 GB (was OOM at 4.5k) and prefill is ~3x faster.
   Forcing `enable_math_sdp(False)` alone just raises `RuntimeError: Invalid backend`.
2. *The public kit has no score readers* (`gga/readers/__init__.py`: `READERS = {}`, "withheld from the participant dataset"). `episode.json` therefore has `score: null, raw_best: null` on every run. The model's own `SCORE:` line is a noisy on-screen reading (often `?` or a stale number), not a score. **Local game progress cannot be measured at all**; only behaviour/format/latency can.
3. *Three of the four games cannot be rendered in real time on 4 CPUs*: `asteroid_capitalist` ran at 0.31-0.33x, `blarglike` 0.22-0.24x, `cavebots` 0.24-0.29x game speed (software WebGL, the runner prints "wall-capped"), only `off_line` ran at 1.0x. The agent saw fewer game-seconds there; per-game decision counts are not comparable across games.

**Results (details: `results/vlm_standin/report.md`, raw per-run JSON `rep1/rep2.summary.json`, every request/reply in `traces/`):**
- Robustness: 40/40 runs ok, 0 agent-log errors, 0 decision timeouts, 0 OOM after fix 1. Worst agent-side step 16 s (limit 90 s) - but that is a 4B model on a T4; the real model's latency is unmeasured.
- Format: the actor's output was a valid command in 953/953 calls (the agent's parser accepted all; refusals 0-1 per run come from the first menu clicks, not parsing). The coach filled the `SCREEN/SCORE/LEARNED/PROBE/PLAN/MODE/ACT/CODE` template every time; `CODE: none` every time, so **no coach-written controller was ever produced by the 4B model** - the controller path (`ctl`) was exercised only by the mock (T0-T4), never with real model text.
- Lever wiring on real requests: genre tactics present in 61/61 and 62/62 coach system prompts of 002/005 (0 in the others); 'Two screenshots' pair prompts reached the actor 4x (004) and 11x (005) - few, because the pair is only used on steps that call the actor (turn-based games mostly do not); `SCORE STAGNANT` notes were sent 7x (003) and 2x (005), 0x in 001/002/004. They fired on the 4B model's noisy/unchanging `SCORE:` readings, so on a model that misreads scores the note can fire spuriously (it stays quiet on menu screens).
- Behaviour of the 4B model (qualitative, from `traces/`): on a start screen it repeats `click 500 500` for ~3 requests per coach cycle, then discovers `tap Space` after the coach (reading "press space to start") says so - i.e. the coach/actor split does what it should even with a weak model. It never wrote a controller.
- Noise: repeating the identical configuration changes the number of decisions per game by up to 3x (005 blarglike 106 vs 32; 004 blarglike 25 vs 89) and the stuck-frame fraction between 0.10 and 0.64 on the same game. **Between-notebook differences are within this repetition noise, so nothing here ranks 001-005.** The ranking must come from LB reads of the real stack.
- Anomaly not explained: 004 `asteroid_capitalist` agent-step median 0.04 s (vs 3.6-4.0 s in the other notebooks, same game); likely the actor reply arriving as the previous step's async result, not investigated further.
- GPU telemetry (`results/vlm_standin/gpu_vlm_batch.csv`, `results/gpu_telemetry_summary.json` key `vlm_standin_batch`): GPU0 (actor) mean util 8.8% (idle 85% of samples), peak 9.5 GB; GPU1 (coach) mean 62% (91% when active), peak 14.0 GB of 15 GB - the coach GPU runs close to its memory limit with ~12k-token prompts. Startup: both replicas up in <1 min; real-stack startup (15-min limit) is unmeasured.
- Counter quirk: `plan_fields_ok` can exceed `plan` by 1 at notebook boundaries (a coach request in flight across `/reset`).

**What this does NOT show:** any score, any prediction of how the 125B Qwen3.8-Flash-Next plays, its latency/VRAM/startup on the RTX PRO 6000, or whether a lever helps. Treat as a regression test for plumbing and prompt format on real model text.

### Public LB reads (fill in after submitting; one row per read)
| Notebook | Variant | Read # | Public LB | Date | Run-log notes (step latency p95, coach stats, startup time) |
| :--- | :--- | :---: | :---: | :--- | :--- |
| sub_001 | clean-control | | | | |
| sub_002 | genre-tactics | | | | |
| sub_003 | stagnation-pivot | | | | |
| sub_004 | two-frame-actor | | | | |
| sub_005 | combined | | | | |

---

## 10. Kaggle kernels on the RTX PRO 6000 (session of 2026-12-15/16)

The user reported that the queue outage was over and asked whether pushed kernels can use the RTX PRO 6000. Everything below was measured from this session; the tooling is `src/kaggle_ops.py` (push/poll/fetch/submit, 2-session scheduler) and `src/kernel_eval.py` + `src/kernel_eval_cell.py` (real-model evaluation inside a kernel).

### 10.1 Yes, a kernel can use the RTX PRO 6000 - but only with the full competition configuration

Probe kernel (nvidia-smi + torch bf16 matmul), three configurations of `kernel-metadata.json`:

| Probe | `machine_shape` | `competition_sources` | `docker_image` | Result |
| :-- | :-- | :-- | :-- | :-- |
| A | `NvidiaRtxPro6000` | none | default | **2x Tesla T4** (15 GB each), 31 GB RAM, 2.1 bf16 TFLOPS |
| B | `kaggle kernels push --accelerator NvidiaRtxPro6000` | none | default | **2x Tesla T4** (the flag is not enough either) |
| C | `NvidiaRtxPro6000` | `generalist-gaming-agent` | competition image (`gcr.io/kaggle-private-byod/python@sha256:fc720c...`, the one in the user's working kernel) | **NVIDIA RTX PRO 6000 Blackwell Server Edition, 95 GB VRAM, 176 GB RAM, driver 580.178.04 / CUDA 13.0, 65.7 bf16 TFLOPS** |

`src/kaggle_ops.package_kernel` always writes all three and `src/kernel_eval_cell.py` raises if the card is not an RTX PRO 6000 (no silent fallback to T4s).

### 10.2 Three kinds of run, and what each is good for

1. **Commit run** (what `kaggle kernels push` starts, ~40 s): the notebook sees `KAGGLE_IS_COMPETITION_RERUN` unset and `FULL_COMMIT=False`, so no model server starts; it writes a placeholder `submission.parquet`. It exists to create a *kernel version* that can be submitted.
2. **Scored rerun** (`kaggle competitions submit -k <kernel> -v <version> -f submission.parquet -m <msg>`): the gateway reruns the notebook on the competition hardware against all 32 games; this is the only place a game score exists. At most **5 submissions per UTC day** (`max_daily_submissions` from the API).
3. **In-kernel evaluation** (new, `src/kernel_eval.py`): the submission notebook with `FULL_COMMIT=True` (the commit run now starts the real SGLang server) and the serve + demo cells replaced by `src/kernel_eval_cell.py`, which plays the 4 public sample games through `gga.game.Game` (the class the gateway uses: lockstep 20 fps, the game does not wait for the agent) and writes `eval/` (per-step trace, coach replies, screenshots every 20 game-seconds, `gpu.csv` every 3 s, server log tail). It reproduces startup, latency, refusals, VRAM and behaviour on the target hardware. It **cannot** produce a game score: the public kit's `gga/readers` is empty, so `get_score()` is `None`.

### 10.3 Real-model measurements of sub_001 (control) and sub_004 (two-frame actor): 4 games x 10 min each

Reports: `results/kernel_eval/report_001_004.md`, raw `results/kernel_eval/sub_00{1,4}/eval/`.

| | sub_001 | sub_004 |
| :-- | --: | --: |
| startup to "model ready" (limit 900 s) | **447 s** | **782 s** (ready at 830 s) |
| weights pre-read (`Precaching ... 185 GB`) | 321 s | **695 s** |
| peak VRAM (of 97.9 GB) | 93.3 GB | 93.4 GB |
| GPU util mean / p95 | 63% / 97% | 54% / 97% |
| turns, refused actions, agent errors | 9436, 0, 0 | 8406, 0, 0 |
| coach calls per game (asteroid / blarglike / cavebots / off_line) | 26 / 26 / 26 / 58 | 60 / 36 / 64 / 35 |
| coach calls ending at a token cap (needing the fallback call) | 6 / 13 / 15 / 5 (29%) | 6 / 5 / 0 / 9 (10%) |
| mean coach call (s) | 15.6 / 20.7 / 19.1 / 7.9 | 5.9 / 14.0 / 7.6 / 14.7 |

* **Startup is the biggest reliability risk found.** The same notebook's weight read took 321 s on one machine and 695 s on another (disk throughput 580 vs 267 MB/s), so the model was ready at 445 s vs 830 s. sub_004's 830 s exceeded `SERVE_AT_S` (780 s): the agent served anyway and played 109 'no-model' steps of game 1 on scripted probes. A slower machine would cross the 900 s limit. The weight pre-read starts only after the ~80 s SGLang bundle extraction and uses 3 threads (`precache(..., threads=3)`); starting it at t=0 and using more readers is the obvious mitigation (see 10.5, not yet measured).
* **VRAM is full by design** (SGLang pool, 93.3 of 97.9 GB): there is no headroom for a second model; KV growth is handled by the server.
* **Actor latency** (steps in which the actor model was called, `mode=act`): single image p50 0.27-0.48 s, p95 0.35-0.92 s; two images p50 0.32-0.57 s, p95 0.54-0.95 s. Occasional 2-10 s stalls happen when a coach prefill collides with an actor call (max 4-10 s in every game). **sub_004 fails its own decision rule** (p95 may grow by at most ~0.15 s; it grew +0.14 / +0.19 / +0.46 s on asteroid / off_line / cavebots).
* **Coach cost**: in sub_001, 39 of 136 coach calls (29%; blarglike 50%, cavebots 58%) ended at the 2000-token thinking cap or the 1000-token answer cap and needed a second "finish your answer" call, and a call took 15.6-20.7 s on three games, so the coach saw a game only 26-58 times. The sub_004 run of the *same* coach settings had 10% capped calls and 5.9-14.7 s per call (35-64 calls per game). **Run-to-run variance of the coach is therefore large (2-3x in calls per game), as the earlier stand-in study also found; one in-kernel run cannot rank two coach-level levers (batch 2 think-phase / think-lite): only the LB reads (>=3 each) or >=3 evaluation repetitions can.**
* **Time on non-game screens** (coach SCREEN line names a title / game-over / credits / dialog screen; share of the 600 s): control 5-21%, two-frame 6-44% (off_line 262 s, because every 10-40 s run ends in a results menu and the restart waits for a coach reply).

### 10.4 Failure modes seen in the real traces (the evidence behind batch 2)

* *Stale controller on a non-game screen* (cavebots, sub_001): after a game over the agent reached the Credits page and a coach-written controller clicked there for ~160 s (27% of the game).
* *Blind move chains in a turn-based game* (blarglike, sub_001): the coach answered `MODE: turns` with `tap ArrowDown; wait 200` repeated >100 times until its token cap; the dungeon stayed on floor 1 for most of 10 minutes (HUD in `shots/`), 50% of its coach calls hit a cap.
* *Copied-forward LEARNED lines*: the coach repeated identical LEARNED text for 10+ replies in blarglike without updating it.
* *Slow coach vs fast games*: coach gap 12.9 s (asteroid), 15.6 s (cavebots), 19.6 s (blarglike).

### 10.5 Operating constraints learned (all new)

* **Two GPU sessions at a time, queued ones count.** `kaggle kernels push` answers `Maximum batch GPU session count of 2 reached.` while two GPU sessions are queued or running. `src/kaggle_ops.push_with_retry` waits on that message.
* **The queue can stall.** The first six sessions of this session (23:21-23:28 UTC) started within seconds. From 00:25 UTC every new session (2 GPU evaluations, a CPU I/O probe, a trivial CPU "hello" kernel, a commit run) stayed `QUEUED` for the whole observation window (>30 min); it then drained slowly: the batch-2 commit runs ran 01:09-02:05, the first evaluation started at 02:43 (38 min in the queue), the weight-read probe 05:02 (88 min), later evaluations 40-100 min each. Plan for ~1 h of queueing per GPU session; the user's competition reruns (v2, v3, submitted 22:33) were still `PENDING` too. No `failureMessage` is exposed. Evaluation kernels that wait in the queue also block the commit runs needed for submissions (they share the 2-session limit), so **do not queue evaluations ahead of submissions**; queue the submission commits first.
* A deleted kernel (`kaggle kernels delete <ref> -y`) frees its session slot immediately.
* Kernel logs are only available after the run ends (`kaggle kernels logs` printed nothing while RUNNING); fetch with `kaggle kernels output`.
* Large outputs are fine: a 4-game x 10-min evaluation writes ~22 MB (`eval/`), the run costs ~50 min (7.5-14 min startup + 40 min of games).

### 10.6 Batch-2 real-model evaluations and the I/O probe (RTX PRO 6000, 4 games x 10 min each)

Raw data: `results/kernel_eval/<sub>/eval/` (trace.jsonl, coach.json, gpu.csv, shots/), tables `python3 src/kernel_eval.py summarize ...`, GPU summary
`results/gpu_telemetry_summary.json`. Quality (game score) is NOT measurable here; these are latency, stability and behaviour numbers.

| run | startup (s) | peak VRAM (MiB of 97887) | GPU util mean / p95 | games ok | turns | refused | coach calls / capped (fallback) | actor step p95 range (s) |
| :-- | --: | --: | --: | --: | --: | --: | --: | --: |
| sub_001 control | 447 | 93303 | 63 / 97 | 4/4 | 9436 | 0 | 136 / 39 | 0.27-0.51 |
| sub_004 two-frame | 782 (model ready ~830 s: 109 'no-model' steps in game 1) | 93383 | 54 / 97 | 4/4 | 8406 | 0 | 195 / 20 | 0.15-0.68 |
| sub_006 think-phase | 511 | 93443 | 66 / 99 | 4/4 | 7223 | 0 | 174 / 41 | 0.36-0.59 |
| sub_008 scene-guard | 733 | 93323 | 59 / 97 | 4/4 | 8170 | 0 | 202 / 5 | 0.27-0.58 |
| sub_009 turn-batch | 537 | 93343 | 62 / 99 | 4/4 | 7560 | 0 | 181 / 26 | 0.33-0.58 |
| sub_010 bundle | 430 | 93325 | 63 / 98 | 4/4 | 7558 | 0 | 196 / 26 | 0.30-0.60 |

sub_007 (think-lite) was **not evaluated on the real model**: its evaluation kernel waited 80 min in the queue and was deleted at 07:55 to stay inside the session limit. Its only checks are the unit tests, the mock plumbing run and the validator. Startup over the six runs: 430 / 447 / 511 / 537 / 733 / 782 s.

What these four runs say, and do not say:

1. **Nothing crashed, nothing was refused**, 0 refused actions in ~33,000 turns; the worst single step was 6.3 s (limit 90 s). VRAM peak 93.3 GB of 97.9 GB in every run, a constant 4.5 GB headroom: the KV cache is sized to fill the card, so VRAM is not a lever.
2. **Startup is bimodal and is the biggest reliability risk**: 447 / 430 s in two runs, 733 / 782 s in the other two, against a hard limit of 900 s. The slow runs read the weights at about 0.27 GB/s instead of 0.58 GB/s. A cold-cache probe on the same configuration (`results/kernel_eval/io_probe/eval/io_probe.json`, files never read before) measured sustained 220-245 MB/s with the 3 threads the notebooks use, 293-320 MB/s with 8-64 threads (saturated at ~8). So (a) more threads give at most +30% in the slow mode, (b) 185 GB at 0.3 GB/s is ~620 s, i.e. a slow machine plus the 80 s bundle extraction leaves < 3 min of margin and a slower one fails the whole submission. **Proposed, unshipped (needs its own measurement): start the weights pre-read at t=0 (not after the extraction) with 8-16 threads**; expected gain 80 s + up to 25% of the slow-mode read. Not applied to sub_006-010 because it was not measured in an end-to-end startup.
3. **Coach variance dominates every lever we tested.** sub_008 differs from sub_001 only by a prompt line that never fired in the games (no off-game screen appeared), yet it made 202 coach calls with 5 capped vs 136 and 39 for sub_001; sub_004 (also unchanged coach) 195 / 20. So the first-run 'sub_001: 136 calls' was an unlucky/slow run, and any claim that a batch-2 lever changed coach cost based on one run is invalid. The only real evidence for batch 2 is the public LB (>= 3 reads each).
4. **scene-guard (008, 010) was never triggered** in 8 game-runs: no coach SCREEN line named a credits/settings page. The cavebots Credits incident of sub_001 did not recur, so the lever is untested on the real model; it is cheap and inert when unused.
5. **cavebots: sub_001 is the outlier, not the batch-2 levers.** In 5 of the 6 real runs (sub_004, 006, 008, 009, 010) the coach wrote no controller at all in cavebots (0 of 62 / 34 / 35 / 41 / 72 coach calls respectively) and decided to "idle" for the survival score (`ACT: wait 1400`), driving the game from the actor at 0.35-0.40 s per step (1050-1290 turns vs 2650 for sub_001, whose coach did write controllers in 27 of 41 calls). Whether idling scores better or worse than a controller is not measurable offline; it shows how unstable the coach's strategy is from run to run.
5b. **think-phase (006) did not reduce capped coach calls** (41 of 174 = 24%, sub_001 29%, sub_008 2%, sub_010 13%): the spread between identical-coach runs (2-29%) is larger than any lever effect.
6. **blarglike (turns mode) is still stuck** in 46-57% of turns in sub_006/008/009/010 (sub_001: 35%, sub_004: 65%): `turn-wait` 429-1890 turns. turn-batch (009: 46% stuck, 429 turn-wait turns, the lowest of the batch but with the coach in 'live' mode in 18 of 28 calls) did not fix it (it caps the moves of an ACT; the coach still wastes turns). Next lever: a per-turn "did the screen change" check, not another prompt cap.
7. **Public LB reads of the user's own notebook** (`khangtruong1108/submission-game`): v1 0.201, v2 0.197, v3 0.129 (mapping to sub_001/002/003 inferred, unverified). v3 is 0.07 below v1/v2: more than the +-0.02..0.05 single-read noise, so the stagnation pivot (sub_003, and part of sub_010) may hurt. sub_010 is the most at risk of the batch.

---

## 11. Batch 3/4 on a GCP VM + Kaggle kernels (session of 2026-12-16/17)

### 11.1 Setup and constraints
The session ran on a small GCP VM (Debian 13, 1 GB RAM, 2 vCPU, ~5.4 GB free disk, no GPU, cannot be deleted); everything heavy ran in Kaggle kernels on the RTX PRO 6000
(`src/kernel_eval.py`, `src/kaggle_ops.py`). Local work was limited to editing, building notebooks, unit tests (`src/test_variants.py`, 19 tests, mini kit), and Kaggle CLI calls
(CLI in a venv; the 356 MB competition kit was NOT downloaded: the ~100 KB of `gga/*.py` files were fetched one by one with `kaggle competitions download -f`). Results were pruned
before committing (every 5th screenshot, no `o1/`, gzip'd server log) to keep disk and push egress small.

### 11.2 Negative result: reading the weights from t=0 with 8 readers made startup 5x slower
`sub_011` = control gameplay + (`fast-start`) the 185 GB weight pre-read started at t=0 with 8 readers instead of after the ~85 s bundle extraction with 3 readers (the I/O probe had measured
+30% throughput for 8 readers on cold files). Same notebook, three real runs:

| run (UTC start) | weight pre-read | SGLang `load_weight` | model ready (notebook s) | note |
| :-- | --: | --: | --: | :-- |
| sub_011 23:32 (8 readers, t=0) | 856 s | 2211 s | 2379 | 3 games played with no model |
| sub_012 23:32 (8 readers, t=0) | 968 s | not logged (model never ready in the run) | >2400 | all 4 games no model |
| sub_011 03:05 re-run (8 readers, t=0) | 824 s | 2373 s | 2556 | |
| sub_001 01:14 (3 readers, original) | 298 s | 279 s | 432 | control |
| sub_014 01:14 (3 readers, original) | 294 s | 275 s | 424 | |
| sub_015 02:54 (3 readers, original) | 419 s | 394 s | 551 | |
| 6 earlier real runs (3 readers) | 321-695 s | - | 430-782 | METHODOLOGY 10.3 / 10.6 |

With 3 readers the pre-read took 294-695 s and `load_weight` 275-394 s in the three runs that logged both (earlier runs: pre-read 321-695 s); with 8 early readers the pre-read itself got slower (824-968 s) and SGLang's own
checkpoint loader (4 prefetch threads, serial) slowed 6-8x (2211-2373 s). Likely cause: the extra readers evict / contend with the loader's own reads (not measured further). **Lesson: do not raise the pre-read thread count
or start it earlier; 3 readers after extraction is the measured-good configuration (430-782 s of 900 s).** Any future startup change must be measured end-to-end TWICE, in the real server load, not by the I/O probe.
The eval cell now waits up to ~1 h past the limit for the model (`ready_at_s` in `startup.json`) so a slow startup does not discard the game traces; `model_ready` keeps the 900 s verdict.

### 11.3 Turn-based bottleneck (blarglike): the actor should play while the coach thinks
With the turn hold (the coach's ACT is the only input until its next reply) 78% (control, `turn-wait` 2092 of 2682 steps) of blarglike steps were skips. Both remedies were measured on the real model (original startup):

| | sub_001 control | sub_014 actor-turns | sub_015 turn-think (500 tokens) |
| :-- | --: | --: | --: |
| `turn-wait` steps / total | 2092 / 2682 | 0 / 1441 | 1215 / 1995 |
| stuck fraction | 0.65 | 0.30 | 0.49 |
| coach calls | 18 | 43 | 34 |
| best SCORE the coach read | 1 | 2 | (misread) |
| other 3 games | normal | normal (cavebots 1172 turns, off_line ctl 870 vs 2234 steps: coach-controller variance) | normal |

One run each: the stuck-fraction / turn-wait numbers are mechanically caused by the change (turn-wait is exactly 0 with the hold off), but whether more moves means a higher game score is only answerable by public-LB reads of several notebooks. Per-game coach SCORE
readings across 10 real runs vary 2-5x between runs of the same code (asteroid max read 940-1320, cavebots 162-594, off_line 20-84), so they cannot rank candidates.

### 11.4 Operating notes learned
* The queue was 38-60 min per GPU session in this window; `kernel_eval.py run` gives up after ~6950 s counted from the push (queue + run): a slow-startup run can outlive it; fetch with `kaggle_ops.fetch(slug, dir)` once the kernel is COMPLETE.
* `kernel_eval.py run` overwrites `results/kernel_eval/<sub>` in place: move a finished run to a new name BEFORE re-running the same notebook, and do not pass the same dir name to `--gpu-summary` twice (it overwrites the JSON key).
* Submissions: the user's own 22:52 UTC submission stayed PENDING for > 5 h, so the 2-pending limit, not the 5/day limit, bounds the number of reads per day.

### 11.5 Public-LB reads collected (solver-free notebooks; `kaggle competitions submissions generalist-gaming-agent -v`, UTC)
| Notebook | Variant | Reads | Mean | Submitted |
| :-- | :-- | :-- | --: | :-- |
| sub_001 | clean-control | 0.143, 0.176 | 0.16 | 2026-12-17 11:24 / 17:28 |
| sub_014 | actor-turns | 0.145, 0.135 | 0.140 | 2026-12-17 05:05 / 05:07 |
| sub_015 | turn-think | 0.159 | 0.159 | 2026-12-17 11:24 |
| sub_006 / 007 / 008 / 010 | batch 2 | 0.136 / 0.147 / 0.155 / 0.149 (one read each; 006/007 mapped from the user's "Submission NNN" messages) | | 2026-12-16 |
| user's own v1 / v2 / v3 / 22:52 submission | notebooks not recorded | 0.201 / 0.197 / 0.129 / 0.134 | | 2026-12-15/16 |

**Reading:** twelve solver-free reads of eight different notebooks span 0.129-0.201 (sd of the same-code pairs ~0.01-0.05); the control (0.143 / 0.176, mean 0.16), actor-turns (0.140) and turn-think (0.159) are indistinguishable (the two control reads alone differ by 0.033). This is expected from the arithmetic:
blarglike is 1 of the 16 public games, so even raising its score by 0.3 moves the average by ~0.02, below the single-read noise. The evidence for 014/015 is the *mechanism* (section 11.3, measured on the real model), not the public LB; it can only show up on the private LB (16 hidden games, a few of them turn-based). Rank of risk: 015 changes the least (it keeps the coach as mover, ~42% fewer wait steps), 014 changes the most (hold off, stuck 0.30).

### 11.6 Follow-up (2026-12-18): stuck "Cancelling" session and log reading
The user saw `gga-sub-001` stuck at "Cancelling" in the Kaggle UI after yesterday's scored rerun. Through the API everything was final: kernel status COMPLETE for `gga-sub-001/014/015` and all eval kernels, submission 60021046 COMPLETE with 0.176. The CLI exposes no scored-rerun log and no cancel command, so the state can only be cleared in the UI (details and the leftover-session test in the `kaggle-kernel-gpu-eval` skill). New helper `klog.py` keeps log reading small (the raw serve log has a 17 KB line).


## 12. Public-notebook audit and batch "e" (session of 2026-12-18)

### 12.1 What the public field shows (read-only audit, `kaggle kernels pull` of 7 notebooks)
* Every high-scoring public notebook (ozertuu 0.429, kindasomethin 0.415, goodpjw2008 0.414, flexonafft, lopure, areebbb, evgendvorkin, piloli forks) is **one code line**: kindasomethin's stateful coach + fast actor + coach-written controllers on Qwen3.8-Flash-Next, plus the four scripted sample-game solvers. No public notebook uses a different approach; Daniel Franzen (0.588) publishes none.
* The authors' own repeat measurements show the plateau is noise-limited: goodpjw2008 (`gga-17-versions-no-clear-gain-lb-0-414`) submitted 17 versions 51 times, mean 0.359, sd 0.018, permutation p = 0.74 between versions; its 0.414 title is the best of 51 runs (copy of that code: ~0.37 expected). evgendvorkin's reproductions of the "0.429" notebook read 0.354-0.385; of the 0.415 one 0.352 / 0.363; of the 0.388 one 0.334.
* **Why our public reads are ~0.14-0.16 and theirs ~0.36:** the sample-game solvers are worth ~+0.2 on the public board and 0 on the private one. Outside the 4 sample games both sides are at ~0.14 average, i.e. no public notebook is measurably better than ours at the part that counts.
* evgendvorkin's library also ships "specialist solvers" for ~10 other public jam games (Glitched 15, Terraform, Bridge the Gap, ...). Writing game-specific solvers for guessed hidden games is the same hardcoding as the sample-game solvers (AGENTS.md rule 1): not done.

### 12.2 Batch e: rebase on B2 (`src/build_b2.py`, `results/base/goodpjw2008_gga_17_versions_b2.ipynb`)
B2 is the best-evidenced public code (17 reads, mean 0.367; the base used so far, B14, has mean 0.354 over 9 reads: a 0.013 gap, itself inside the noise). Trace-grounded diffs vs B14: coach REFLECT field after game-overs, controller auto-resume after a hit flash, start-step cap, a stalled-frame second image for the actor, `ACT_SECONDS=0.25`, 16:10/16:9 actor warm-up, no `RevisionAgent` layer.
**Startup trap found in B2:** its launch cell pre-reads the weights with `threads: 8` (B14: 3). Section 11.2 measured more readers as much slower startup on this hardware, so the build resets it to 3 and `SERVE_AT_S` 13.5 -> 13.0 min. These are the only behavioural-neutral deviations (plus `expanduser` and latency logging).
| ID | Variant | Change vs sub_016 | Hypothesis |
| :-- | :-- | :-- | :-- |
| sub_016 | b2-clean | none | new control for the B2 line; compare with sub_001 (0.143 / 0.176) |
| sub_017 | b2-genre-tactics | +12 genre archetypes in the coach prompt (text of batch-1 sub_002, which was never submitted) | hidden games span 10 genres; the coach otherwise derives genre rules in its first reply |
Expectation, stated up front: both will read within +-0.04 of 0.15; only a >0.03 mean gap over >=3 reads counts.

### 12.3 Upstream cache outage and the no-cache startup measurement (2026-12-18)
* Both commit runs of batch e (v1) failed in `gga-preflight`: `sgl-intel-prebuilt.tar*` missing. Cause: `ozertuu/gga-sglang-cache-builder` was renamed `ozertuu/gga-0-397-sglang-cache-builder` (old slug 404s; the push silently drops the input), and the renamed kernel's latest run was CANCELled, so a v2 push with the new slug failed the same way (kernel has no output while its run is cancelled/queued). The strict pre-flight did its job: ~1 h of queue per failed try, no wasted scored rerun.
* **Startup without the prebuilt cache** (real model, RTX PRO 6000, `results/kernel_eval/nocache_probe_b2_01/`): serving began at 780 s (`SERVE_AT_S`), model ready only at **1075 s**; SGLang `load_weight` 817 s, `target_verify` graph capture 141 s. With the cache the earlier runs were ready at 424-780 s. So the cache is worth ~5 min and a no-cache notebook would play its first game(s) on scripted probes: do not submit without it. (A third-party 7 GB dataset `yyy1024/gga-sglang-prebuilt` exists; not attached: unvetted code input.)
* The same eval's games all errored `'Agent' object has no attribute 'player'`: `src/kernel_eval_cell.py` assumed the solver-router `Agent.player`; fixed (`getattr(pilot, 'player') or pilot.gemma`). No B2 gameplay has been measured yet.

### 12.4 Batch e real-model eval and public reads (solver-free; UTC)
Real-model 4 x 10 min (`results/kernel_eval/sub_016`, `sub_017`; first attempts `*_harnessfail` ended after 1 turn because the eval cell expected `Agent.last_coach`; fixed): 4/4 games ok, 0 refused actions, step latency p50/p95 0.04-0.34 / 0.07-0.65 s (same as sub_001), peak VRAM 93.3-93.4 GB, GPU util 64-67%, startup: first pair 449 / 488 s, second pair "slow mode" (weights 636-648 s) with the model answering at 799 / 802 s, i.e. after the 780 s serve cut-off but inside the 900 s limit. Coach calls 159 / 131 with 51 / 48 token-cap fallbacks (32-37%, higher than sub_001's earlier 14-29%).
| Notebook | Variant | Reads | Submitted |
| :-- | :-- | :-- | :-- |
| sub_016 | b2-clean | 0.194, 0.146, 0.127 (mean 0.156) | 2026-12-18 04:44 / 10:54 / 17:06 |
| sub_017 | b2-genre-tactics | 0.184, 0.130 (mean 0.157) | 2026-12-18 06:12 / 12:24 |
| (control sub_001) | old line | 0.143, 0.176 (mean 0.16) | 2026-12-17 |
**Reading:** the first reads (0.194, 0.184) sat above the sub_001 mean; the second reads (0.146, 0.130) fell back: the same-code pairs differ by 0.048 and 0.054, larger than any between-notebook gap (sub_016 mean of 3 = 0.156, sub_017 0.157, sub_001 0.160; the third sub_016 read was 0.127, a 0.067 spread within one notebook). Exactly the plateau the public 51-run study describes: B2, the genre prompt and the old line are not separable with 2 reads each, and the daily cap (5 submissions) stopped a third sub_017 read. The B2 line is kept as a valid alternative control; it does not improve the solver-free public score, and no claim of gain is made.

## 13. Codebase session of 2026-12-19: scored benchmark, modular agent, four bug fixes, five lever flags

Scope the user set: improve the *codebase* (evaluator, bugs, refactor, own cache), then build the structural levers on top of the evaluator. No claim of a score gain is made here;
the levers are flags with unit tests and a benchmark to measure them, and the fixes are mechanism fixes.

### 13.1 Evaluator that reads scores (kept)
* The public kit has an empty `READERS` registry, so the 4 sample games cannot be scored locally and agent code must not special-case them (AGENTS.md rule 1).
  Instead the benchmark gets **8 extra games** (`src/extra_games/*.js`, shared runtime `common.js`) whose pages expose `globalThis.__ggaGroundTruthRead()` (`{state, value}`, the contract of
  `gga/readers`). `src/extra_games/overlay.py` builds a GGA root = kit `gga/` package + merged `games.json` rows (`split: "unassigned"`) + a `gga/readers/__init__.py` registering empty-hook
  `Reader`s + a `pause` stub (`gga/browser.py` imports `gga.readers.pause`, absent from the public kit) + the kit assets. `game.get_score()` then returns the real normalised [0,1] score.
* Delivered as private Kaggle dataset `khangtruong1108/gga-extra-games` (versioned; only in-kernel evals attach it, submissions never do). `kernel_eval.py --games extra|bench|a,b` inserts a
  `gga-overlay` cell after `gga-config`; `kernel_eval_cell.py` writes `score`, `raw_best`, `scored` per game and `eval/scores.json`; `src/score_report.py compare` pairs runs per game
  (t-interval + run-to-run spread verdict).
* **Smoke run on a CPU kernel (45 s per game, Idle vs RandomInput)**: idle scores exactly 0 on all 8 (every game needs an input to start; floor = 0), random input scores >0 on 5 (dodge_rain 17,
  grid_crawler 1, lane_hopper 4, paddle_breaker 80, tile_merge 1004), 0 errors, speed 1.0, scoring path through the real kit OK. A random agent reached 0.50 on tile_merge, so its provisional reference was
  raised 2000 -> 12000 (dataset version 2). All references remain **provisional author estimates**: scores compare agents against each other, not against humans.
* Test layers (`src/tests/`, run with `GGA_ROOT=~/gga-kit-min/gga ~/venv-dev/bin/python -m pytest src/tests -q`): V8 headless harness for the games (determinism, a gap-waiting bot clearing lane_hopper,
  stairs reachability for 60 grid_crawler floors, ES5 syntax), overlay on a fake mini kit, eval cell against a fake `Game`, score report maths.

### 13.2 Bug reports reproduced from the sub_016 trace, and fixes (all flag-gated `fix_*`, default on)
| bug | evidence | fix |
| :-- | :-- | :-- |
| truncated `def control(s)` accepted as a dead no-op | a controller cut at max_tokens compiled (syntax OK up to the cut) and returned `None` forever | `ctl_extract` flags trailing dropped indented lines; `ctl_shape_error` demands a non-empty return and every path ending in return/raise; the coach is told why |
| coach 95% of an episode in fallbacks and trims | asteroid 20/21 and blarglike 25/26 calls hit the thinking cap, 5 trims in 21 calls, 49% cached prompt tokens | adaptive thinking budget (x0.6 on a cap, x1.15+40 back, floor 600) + brevity hint; trim keeps `CONVO_KEEP_PAIRS-1` pairs and drops old `reasoning_content`/`<think>`, so the prefix stays cacheable |
| reply across a scene change silently dropped, fresh controller killed by the change that predates it | `coach_reply_can_act=False` skipped `_ctl_advice`; first controller step saw `delta > BIG_CHANGE` | held replies are validated and stored (`ctl_held`), the coach is told and answers `CODE: keep`; `fresh = c.n == 0` survives the change; `ctl_note` is shown even when an older controller exists |
| `MODE: turns` lockup on a non-clickable screen | blarglike: 2646 of 2792 steps in `turn-wait` | dead moves (screen change < `TURN_EFFECT_EPS` after a send) counted, after `TURN_MAX_DEAD` the hold is banned until the next scene change and the coach gets `mode_note` |
Unit tests for each (24 in `test_agent.py`), including flag-off parity. **Not measured on the real model yet**: the claim that busy time falls rests on `coach_busy_frac`, `coach_fallback_frac`,
`coach_cached_frac` of the new eval summary (per-game deltas of the cumulative `COACH_STATS`). Caveat noted before measuring: a smaller thinking budget makes length-caps *more* likely per call; the fix only
pays if the shorter calls plus the brevity hint beat the double calls.

### 13.3 Modular agent + one packager (kept)
`src/agent/*.py` are the B2 cells (config, flags, launch, backend, controller, prompts, commands, levers, perception, core, start, serve, o1/*), one file = one notebook cell, order in `manifest.py`.
`src/package_agent.py build` writes `submissions/sub_XXX.ipynb` from `src/candidates.py` (a candidate = flags), pinned inputs in `src/inputs.py`; `loader.load_agent` runs the same modules in tests.
`kernel_eval.py` still swaps cells by id. Guard test: no sample-game name in `src/agent/`. Diff of sub_018 against sub_016 = exactly the intended 553 changed lines in the agent modules, 1 line in launch (`CHUNK`).

### 13.4 Own SGLang cache (in progress)
`python3 src/package_agent.py cache-builder --push` -> kernel `khangtruong1108/gga-sglang-cache-builder` (config FULL_COMMIT=True + launch + backend + warm-up of actor/coach shapes + `tar -I zstd` of
`/tmp/sgl-intel/{venv,cache}`; no third-party kernel input). After it is COMPLETE: `python3 src/package_agent.py register-cache <kernelVersion id>`, then `build --cache own`. Until then notebooks pin the upstream
kernel. **Result (2026-12-19):** the builder (v1, kernelVersion 384806327) was ready at 540 s, packed `sgl-intel-prebuilt.tar.gz` (7.22 GB; no zstd in the image, so gzip) in 83 s, `cache_manifest.json` records it. `sub_023` (same agent as `sub_018`, own cache) was ready at **479 s** (upstream cache: 439 s for sub_018, 469 s for sub_022): within the bimodal 424-551 s band, 1 run only. The decision rule asks for <= 750 s in 2 runs, so the own cache is *usable* but not yet *confirmed*: do one more run (any candidate with `--cache own`) before dropping upstream as the default. Registering: the kernel *version id* is not in the CLI; it is the number in the output file URL (`.../kf/<id>/...`, `ListKernelSessionOutput`) -> `package_agent.py register-cache <id>`.

### 13.5 Structural levers (flags, default off; unit tests in `test_levers.py`)
1 `probe`: scripted input -> effect table for the first ~10 s, fed to the first two coach calls. 2 `overlay`: red crosshair on the last clicks and white ring on the pointer for actor and coach frames.
3 `perception_prims`: `s.objects()`, `s.grid()`, `s.grid_changed()`, `s.patch()/match()/match_score()` (FFT normalised cross-correlation, ~4 ms; the first sliding-window SAD took 3-5 s and was replaced), `s.changed()`.
4 `ctl_watchdog`: a controller whose queries find nothing for 25 steps, or whose commands change nothing on screen for 40, is stopped, the coach is told, and `force_plan` triggers an immediate request.
5 `coach_img_side` (1024 -> 768) and `chunk` (SGLang chunked prefill 8192 -> 2048; changes startup, must be re-measured twice before any submission).

### 13.6 Trials (kept and discarded)
Real Qwen3.8-Flash-Next on RTX PRO 6000 kernels, 12 games x 5 min each (4 samples unscored + 8 extra scored), upstream cache, one run per arm. Raw: `results/kernel_eval/sub_0XX/`.

| arm | startup / model ready | peak VRAM | games ok | extra-game mean score | coach: calls / game, fallback share, cached prompt share | decision |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| sub_016 (old B2, saved trace) | 449-800 s | ~93 GB | 4/4 | n/a (unscored) | ~21-26 / 600 s game, 95%, 49% | reference for the bugs |
| sub_018 b2-fixed | 439 s | 93.4 GB | 12/12 | 0.344 | 23-55, 0-14% (except pair_match 7%), 77-88% | **kept**: control of this batch |
| sub_023 b2-fixed, own cache (2nd control read) | 479 s | 93.3 GB | 12/12 | 0.174 on the current references (sub_018: 0.262) | 20-67, 0-18%, 64-88% | **kept**: noise estimate and own-cache startup |
| sub_022 all levers | 469 s | 91.5 GB | 12/12 | 0.357 (diff +0.012, CI [-0.07, +0.10], 'no evidence') | 13-46, 0-17% (pair_match 85%), 77-88% (pair_match 20%) | **kept as flags, not adopted**: no measurable effect; needs more reads |

Per-game scores (raw): sub_018 / sub_022: cookie_tycoon 133115 / 137843 (both 1.0: **reference too low**), dodge_rain 108 / 75, grid_crawler 6 / 2, lane_hopper 15 / 10, paddle_breaker 450 / 500 (both ~1.0), pair_match 50 / 10, snake_grid 2 / 8, tile_merge 2316 / 2912.

**Noise between two runs of the SAME agent (sub_018 vs sub_023, current references): mean score 0.262 vs 0.174, per-game differences up to 0.74 (paddle_breaker 0.90 vs 0.27) and -0.35 (pair_match 0.01 vs 0.37), CI of the mean difference [-0.17, +0.34].** A 0.03 difference between arms (sub_022 vs sub_018) is therefore far inside the noise; this benchmark needs >= 3 runs per arm and still only resolves differences of ~0.1. Stable, informative features are the mechanism metrics (fallback, cached share, turn-wait, startup), not the scores of single runs.

What the real runs show (and do not):
* **Bug fixes work as mechanisms.** Fallback share ~95% -> 0-14%, cached prompt tokens 49% -> 77-88%, blarglike `turn-wait` 2646 of 2792 steps -> 92 of 972, rejected controllers are reported (`ctl_rejected` 1-3). The coach still has a call in flight ~0.4-0.95 of the episode (busy share 0.83 on the sample games vs ~0.93 before): the claim "coach busy time falls a lot" is **not** supported; the fixes make the calls useful, not rare.
* **Levers.** The probe ran in all 12 games (25-40 steps, 3-10 probe actions). Chunk 2048 + 768 px images did not hurt startup (469 s vs 439 s, one run each) and did not change actor p95 visibly (0.25-0.7 s on the slow-actor games both arms). Watchdog fired once in total (the counter is cumulative over the 12 games). No score difference is detectable with one run per arm and 8 games; a single-lever arm comparison was not run (sub_019/020/021 unrun: GPU queue 15-100 min each).
* **Benchmark findings (kept as to-do):** `cookie_tycoon` and `paddle_breaker` saturate at 1.0 (references 8000 / 300 are far below what a controller clicking at 20 Hz reaches, 133k / 450-500): raise to 300000 / 500. `pair_match` spends ~94% of its steps in `turn-wait` in both control runs (1385 / 1410 of ~1470) yet scored 0.013 once and 0.365 once, and under sub_022 a degraded coach (13 calls, 85% fallback). `turn-wait` there is the coach playing one card flip per ~10 s reply, so it is slow rather than locked: a faster move loop (several moves per reply, or the actor playing between replies) is the lever, not a ban.
* `OURS_STATS` was cumulative across the games of one eval in these runs (the per-game `coach_game` deltas were right; the last table column was not per game). `kernel_eval_cell.py` now stores per-game deltas, effective for evals pushed from now on.
