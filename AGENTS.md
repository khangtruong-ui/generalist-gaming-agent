# AGENTS.md — Generalist Gaming Agent (GGA) Guidelines

## 1. Mission & Competition Overview

### Competition Problem
This repository targets Kaggle's **[Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent/overview)** competition (`competition_id: 165501`), organized by the Generalist Agent Research Collective (GARC):
- **Task:** Build a single offline generalist AI agent (`Agent.step(obs, tools) -> gga.protocol.Action`) capable of playing **32 unfamiliar real-time browser games across 10 genres** from raw pixels and a short runtime text brief.
- **Real-Time Continuous Environment:** Unlike turn-based benchmarks that pause while a model computes, games run continuously at **20 FPS** lockstep (decision point every 4 frames / **200 ms**; the game keeps running while `Agent.step` executes).
- **Dataset Splits:**
  - **4 public sample games** (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`) provided in competition assets (`kit/` + `gga`) for local development and testing.
  - **28 hidden games** kept secret until evaluation rerun time to test true zero-shot generalization.
  - Each game runs for up to **10 minutes** of game time.
- **Evaluation Metric:**
  - Each game is scored in `[0, 1]` (`0` = no progress beyond doing nothing; `1` = human baseline or better, capped at `1`).
  - Every submission plays all 32 games. **Public LB** averages **16 games** (including the 4 public sample games); **Private LB** averages the remaining **16 hidden games**.
- **Observation & Action Interface:**
  - `obs.image`: JPEG bytes of the current viewport frame.
  - `obs.frames`: Frames captured since the previous decision point as `(elapsed_s, jpeg)`.
  - `obs.history`: Up to 8 earlier full-size frames spaced since the last observation.
  - `obs.info`: Dict with `description`, `controls`, `remaining_s`, `width`, `height`, plus `obs.elapsed_s` and `obs.frame`.
  - Supported `Action` tools: `click`, `move`, `drag`, `scroll`, `press_key`, `hold_keys`, `key_down`, `key_up`, `wait`, `sequence` (timed micro-action timeline), and `skip`.
- **Submission & Runtime Constraints:**
  - Offline Kaggle Code Competition (**internet disabled**).
  - Default competition accelerator: **NVIDIA RTX Pro 6000** (`metadata.kaggle.accelerator = "nvidiaRtxPro6000"`, `dockerImageVersionId = 31499`).
  - Submission notebook writes `/kaggle/working/agent.py` (exposing `Agent`) and invokes `GGAInferenceServer().run()`.
  - **Startup limit:** Everything before `GGAInferenceServer` begins listening (Chromium/Xvfb setup, model loading, `Agent.__init__`) must finish within **15 minutes**. Guard any local demo/play cells with `if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):` so they never run during evaluation.
  - **Per-step limit:** Each `Agent.step` call must return within **90 seconds**.
  - Unlike CASMI26, open-weights VLMs/models are permitted via Kaggle `modelInstanceVersion` inputs (e.g., Gemma 4, Qwen3/3.8, etc.), subject to competition rules.

### Primary Objective
Systematically maximize zero-shot generalization and average human-normalized score across unseen games by balancing:
1. **Inference Latency vs. Decision Quality:** Minimizing vision-action round-trip time (frame throughput, action cadence, `sequence` buffering, fast actor / slower thinking coach architectures) without sacrificing spatial/rule comprehension.
2. **Generalist Visual & Control Grounding:** Accurate pixel/grid coordinate mapping, `obs.info['controls']` parsing, menu/game-over recovery, temporal delta awareness across `obs.frames` / `obs.history`, and stuck-state detection.
3. **Runtime & Startup Reliability:** Fast parallel weight pre-reading, clean local inference server startup (Transformers / vLLM / SGLang / llama.cpp), deterministic fallback to `Action('skip')` on parse errors, and zero timeout/OOM failures across 32 × 10-minute games.

---

## 2. Validation Integrity & Non-Negotiable Rules

1. **Zero-Shot Generalization Integrity:** Never hardcode game-specific rules, coordinates, cheat heuristics, or `obs.info['description']` branches tailored to the 4 public sample games (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`). Any prompt rule, tool helper, or policy must generalize to arbitrary unseen browser games.
2. **Full Multi-Game Diagnostics Before Claiming Gains:** Evaluate every serious candidate across all 4 sample games and report per-game and aggregate diagnostics: game progress/score, turn count, median / p95 / max `thought_s` latency, refused-action count, stuck/no-op fraction, startup wall-clock time, and peak VRAM.
3. **Study Public Shared Notebooks (Read-Only):** Inspect high-scoring public GGA kernels read-only using `.agents/skills/kaggle-notebook-audit` to learn serving tricks, `modelInstanceVersion` IDs, prompt patterns, and runtime pitfalls without copying blind spots.
4. **Kaggle Queue (outage resolved 2026-12-16, user-confirmed):** `kaggle kernels push` / `kaggle competitions submit` are allowed again, via `src/kaggle_ops.py`. Limits: 2 GPU sessions at once (queued count), 2 pending submissions, 5 submissions per UTC day, and sessions still queue 15-100 min, so never leave a GPU instance idle waiting and queue submission commits before evaluations. If the user says the queue is stuck again, return to local-only hand-off. See `.agents/skills/kaggle-queue-outage` and `.agents/skills/kaggle-kernel-gpu-eval`.
5. **Notebook-Only Hand-Off & Pinned Inputs:** The user submits notebooks directly and reads public LB scores. Therefore:
   - Pin every required competition, dataset, model, and kernel input inside the `.ipynb` `metadata.kaggle.dataSources` (do not depend on attaching extra unpinned inputs manually).
   - Start every submission notebook with a **strict pre-flight cell** (`id: "gga-preflight"`) that raises `RuntimeError` immediately if any required `/kaggle/input` resource is missing.
6. **Public LB != generalization:** most public GGA notebooks route the 4 sample games to scripted solvers (inflating the public board ~+0.2 and worth 0 on the private board) and single reads are noisy (+-0.02..0.05). Never compare a solver-free notebook with a title number; use >=3 reads per candidate and compare against a solver-free control.
6b. **Public notebooks are one code line (audited 2026-12-18, `METHODOLOGY.md` 12):** every top public notebook is the kindasomethin/ozertuu stateful coach + fast actor + controller line; the authors' own 51-run study cannot separate 17 variants (p=0.74). Re-auditing it or swapping to another fork will not move the real score; only a structurally different lever or more reads can. Do not write game-specific solvers for guessed hidden games either (rule 1).
7. **Check the Submission Ledger Before Designing Variants:** Always read `submissions/README.md`, `results/submissions_ledger.json`, and (when available) read-only `kaggle competitions submissions generalist-gaming-agent` before designing a new batch of candidates so variants build cumulatively on observed evidence.
8. **Agent code lives in `src/agent/` (2026-12-19):** change it there (flag + test + `src/candidates.py` entry) and emit notebooks only with `src/package_agent.py`; never patch notebook text. Local scores come from the 8 extra games (`--games bench|extra`, skill `gga-agent-modules`); the 4 sample games stay unscored. Same-agent run-to-run noise on the 8-game mean is ~0.09, so compare arms with >= 3 runs and read mechanism metrics (fallback / cached share, turn-wait, startup).

---

## 3. Repository Layout & Revision Discipline (NO `phaseN/` Folders)

- **Never create `phase1/`, `phase6/`, `phase7/`, `phase8/`, etc. directories.**
- Keep all reusable Python code, agent policies, serving helpers, evaluation harnesses, and submission builders inside **`src/`**. Use git branches and commit history for revisions instead of duplicating code into phase folders.

```text
├── AGENTS.md                 # Core non-negotiable agent rules & competition reference
├── METHODOLOGY.md            # Living technical log: hypotheses, experiments, errors, telemetry
├── README.md                 # Project overview, layout, and quick commands
├── pyproject.toml            # Lightweight package metadata (src/)
├── requirements.txt          # Core lightweight tooling dependencies
├── .agents/skills/           # Modular operational skills & helper scripts
├── src/                      # agent/ (plain modules), candidates.py + package_agent.py (packager), extra_games/, tests/, evaluators, monitors
├── submissions/              # Candidate Kaggle notebooks: sub_001.ipynb, sub_002.ipynb, ...
└── results/                  # Structured trial logs, eval summaries, telemetry, submissions_ledger.json
```

---

## 4. Experimental Methodology: Small Pilots Before Full Runs

Follow a strict **hypothesis -> fast small pilot -> verify -> scale** loop:
1. **Formulate Hypothesis First:** State *what* is changing, *why* it should improve real-time game score/latency/generalization across unseen genres, and *what metrics* define success.
2. **Run Fast Pilots First:** Test startup time, browser/Xvfb stability, `thought_s` latency distribution, refused action rate, and VRAM headroom on short (e.g., 30–60 s) runs across the 4 sample games before running full 10-minute evaluations.
3. **Gate Scaling on Evidence:** Scale only when pilots verify clean execution, healthy latency/VRAM, and clear directional gains.
4. **Log Both Kept & Discarded Trials:** Record every experiment (kept and discarded) with configuration, hypothesis, per-game metrics, wall-clock duration, and GPU telemetry in `results/` and `METHODOLOGY.md`.

---

## 5. Kaggle Instance Environment & GPU Telemetry Monitoring

### Mandatory Kaggle Instance `PATH` / `LD_LIBRARY_PATH` Fix
On Kaggle GPU/SSH instances, `nvidia-smi` and NVIDIA driver shared libraries are frequently absent from the default shell environment. Whenever `nvidia-smi` is missing or CUDA tools fail to locate driver libraries, run:
```bash
export PATH=/opt/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/nvidia/lib64:$LD_LIBRARY_PATH
```
Use `.agents/skills/kaggle-instance-env/scripts/check_kaggle_env.sh` to verify GPU visibility, CPU/RAM cgroup quotas, and disk space at session start. (`src/gpu_monitor.py` also injects these paths automatically into `nvidia-smi` subprocesses.)

### Kernels on the RTX PRO 6000 (measured 2026-12-16)
A pushed kernel gets the RTX PRO 6000 only if its metadata has competition source + competition docker image + `machine_shape: NvidiaRtxPro6000` (otherwise 2x T4); `src/kaggle_ops.py` writes all three. Real-model, 4-game x 10-min evals run inside such a kernel (`src/kernel_eval.py run`, ~50 min): they give startup/latency/VRAM/behaviour, never game scores (no score readers in the kit), and single runs do not rank coach-level levers (coach cost varied 2-29% capped calls between identical-coach runs). Startup is bimodal (424-551 s vs 730-780 s of the 900 s limit) with the original 3-reader weight pre-read; **never raise the pre-read threads or start it earlier** (8 readers from t=0 made the model ready at ~2400-2550 s, `METHODOLOGY.md` 11.2). Details: `METHODOLOGY.md` sections 10-11.

### Work box: low-disk GCP VM (sessions from 2026-12-17; skill `gcp-lowdisk-vm`)
The session may run on a GCP VM with ~1 GB RAM, 2 vCPU, ~5 GB free disk and no GPU. **Never delete or stop it**; watch `df -h /`, limit network egress, run nothing CPU/disk-heavy (no browsers, no model servers, no full 356 MB kit).
It only edits, builds notebooks, unit-tests (`GGA_ROOT` = 100 KB mini kit), calls the Kaggle CLI (venv `~/venv-kaggle`), and waits on kernels: real-model evals, commit runs and scored reruns are the only heavy work (one wait = `sleep 599` with `timeout: 600000`). Prune fetched eval results before committing; push once.

**Upstream input trap (2026-12-18):** the kernel input `ozertuu/gga-sglang-cache-builder` was renamed `ozertuu/gga-0-397-sglang-cache-builder`; the old slug silently drops out of a push and `gga-preflight` then fails after a ~1 h queue. Before every push check `kaggle kernels status <slug>` of each `kernel_sources` entry (must be COMPLETE, not RUNNING/CANCEL). Without the prebuilt cache the model is ready at ~1075 s (> 900 s limit). Our own cache kernel `khangtruong1108/gga-sglang-cache-builder` (kernelVersion 384806327, `package_agent.py build --cache own`) was ready at 479 s in 1 eval; confirm with a 2nd run before making it the default (skill `gga-agent-modules`).

### Test Instance vs. Target Hardware
Test instances may be far weaker than the target (e.g. 2x Tesla T4 cannot load the 125B Qwen3.8-Flash-Next). Submission notebooks **always target the RTX PRO 6000 and the large model**; never downsize them to fit a test box. On weak boxes verify plumbing with the canned-text mock (`src/mock_model_server.py`, NOT a smaller LLM) and say "unmeasured" for quality/latency/VRAM. To test parsing/format on real model text use the small VLM stand-in (`src/vlm_standin_server.py`, `METHODOLOGY.md` section 9); the public kit has no score readers, so local runs never yield game scores. Limits and the public-LB reads table: `METHODOLOGY.md` section 8.

### GPU Telemetry & Latency Protocol
- Wrap every GPU-bound pilot, serving benchmark, or local evaluation with `GPUMonitor` from `src/gpu_monitor.py`.
- Summarize and inspect logs immediately after pilots using `.agents/skills/gpu-telemetry-guard/scripts/check_gpu_health.py` and save summaries to `results/gpu_telemetry_summary.json`.
- For GGA VLM/agent workloads, monitor both **VRAM headroom** (preventing OOM across long 10-minute sessions / KV-cache growth) and **GPU stalls / CPU bottlenecks** (e.g., unremoved `compressed-tensors` dispatch wrappers, CPU image resizing/encoding overhead, synchronous blocking between frame capture and model generation).

---

## 6. Multi-Candidate Kaggle Submissions (`submissions/sub_{00i}.ipynb`)

Every coding/experiment run that produces submissions **must generate more than one candidate submission** (typically **3–8+ distinct candidates**) with meaningful architectural, algorithmic, prompting, or serving variations aimed at real improvements — never trivial near-duplicates.

1. **Directory & Naming Convention:**
   - Save every candidate notebook in `submissions/` named strictly **`sub_{00i}.ipynb`** using 3-digit zero-padding: `sub_001.ipynb`, `sub_002.ipynb`, `sub_003.ipynb`, ...
   - Never overwrite previously numbered `sub_XXX.ipynb` files; use `src/submission_utils.py` (`next_submission_paths`) to allocate the next sequential indices.
2. **Mandatory Kaggle Metadata & Pre-Flight:**
   - Every `sub_XXX.ipynb` must contain complete `metadata.kaggle` (`accelerator: "nvidiaRtxPro6000"`, `isInternetEnabled: false`, `dockerImageVersionId`, and full pinned `dataSources` including `{"sourceType": "competition", "sourceId": 165501}` plus all `datasetVersion`, `modelInstanceVersion`, and `kernelVersion` entries).
   - Every `sub_XXX.ipynb` must include a strict pre-flight cell (`id: "gga-preflight"`) verifying required `/kaggle/input` paths and raising `RuntimeError` if anything is missing.
   - Guard any local demo/play cell with `if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):`.
   - Ensure the final cell writes `/kaggle/working/agent.py` (with `Agent`) and calls `GGAInferenceServer().run()`.
3. **Validation & Ledger Updates:**
   - Validate every generated batch with:
     ```bash
     python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/sub_*.ipynb
     ```
   - Update `submissions/README.md` and `results/submissions_ledger.json` with each candidate's variation, hypothesis, pinned inputs, and local eval metrics.

---

## 7. Post-Session Agentic Retro (Skills & Markdown Evolution)

Continuously improving `AGENTS.md` and `.agents/skills/` is strongly encouraged so future sessions inherit hard-won lessons (environment quirks, VLM serving flags, action-parsing traps, evaluation workflows, helper scripts).

- **Strict Timing Rule — AFTER Coding, BEFORE PR:**
  - **Do NOT** edit `AGENTS.md` or `.agents/skills/` incrementally during active coding/debugging loops. Mid-session edits invalidate prompt context/caches and cause accidental agent token overcharges.
  - Perform a single consolidated retro pass **only after** all coding, experiments, evaluation, and `submissions/sub_XXX.ipynb` generation/validation are complete, and **immediately before** committing and opening the PR.
- Follow `.agents/skills/post-session-skill-retro/SKILL.md`: keep `AGENTS.md` concise and high-signal, move detailed procedures/scripts into `.agents/skills/`, and briefly summarize skill/doc updates in the PR body.

---

## 8. Branching, Pull Request & Instance Teardown

1. **Work on a Dedicated Feature Branch:** Branch off `main` (e.g., `exp/fast-actor-coach-v1`) for all development, experiments, `results/`, `submissions/`, and post-session skill updates.
2. **Open a Pull Request When Done:** Push the branch and open a PR into `main` containing:
   - **Summary & Headline Progress:** Local 4-game sample metrics and latency improvements vs. baseline.
   - **Complete Trial Log (Kept & Discarded):** Hypothesis, configuration, per-game metrics, latency (`median`/`p95`/`max`), refused actions, wall-clock duration, and keep/discard decision.
   - **Candidate Submissions Manifest (`submissions/sub_XXX.ipynb`):** Table of all generated notebooks, their distinct hypotheses/variations, validation status, manual steps (if any, at the top of the PR), and decision rules for adopting each candidate.
   - **GPU Telemetry Summary:** Peak VRAM, GPU utilization stats, and bottleneck fixes.
   - **Post-Session Agentic/Skill Updates:** Concise summary of updates made to `AGENTS.md` or `.agents/skills/`.
3. **Destroy/Stop the Running Instance After Opening the PR:**
   - **Vast.ai instances:** Push branch and open PR first, then run `bash .agents/skills/vast-instance-teardown/scripts/destroy_instance.sh 60 60 30` (see `.agents/skills/vast-instance-teardown`).
   - **GCP VM (work box):** do NOT destroy or stop it; just push the branch and open the PR.
   - **Kaggle instances:** Push branch and open PR first, sleep 1 minute to let agent output finish settling, then stop the shutdown-blocking binary via `kaggle-ssh-blocker --stop` (see `.agents/skills/kaggle-instance-env`).
