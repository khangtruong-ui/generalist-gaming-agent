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

*To be populated during initial baseline inspection (`audit_kaggle_notebook.py`) and local 4-game benchmarking (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`).*

| Reference | Architecture / Serving | Key Idea | Reported Public LB | Notes |
| :--- | :--- | :--- | :---: | :--- |
| Starter (`martynaplomecka/gga-starter-gemma-4-31b-on-transformers`) | Gemma 4 31B QAT W4A16 (Transformers) | Single-frame VLM -> 0-999 grid JSON action + prompt lookup | — | Baseline reference |

---

## 3. Experiment & Trial Log

Every pilot and full run (kept and discarded) should be logged here and in `results/`:

| Trial ID | Scale | Hypothesis & Change | 4-Game Metrics (Progress / Turns / Refused) | Latency (`med` / `p95` / `max`) | Peak VRAM | Decision |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| *None yet* | — | — | — | — | — | — |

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

Summarize `GPUMonitor` logs (`results/gpu_telemetry_summary.json`) here after GPU pilots and full local runs.
