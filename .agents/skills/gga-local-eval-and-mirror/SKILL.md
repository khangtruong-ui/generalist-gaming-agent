---
name: gga-local-eval-and-mirror
description: >-
  Guides local /kaggle/input mirroring, headless Chromium/Xvfb setup, and
  multi-game evaluation across the 4 public GGA sample games on GPU instances.
  Use when setting up a local GGA harness or benchmarking agent candidates
  before packaging submissions/sub_{00i}.ipynb.
---

# GGA Local Mirror & 4-Game Evaluation

> **Do NOT run heavy downloads, Chromium/Xvfb, or model inference on lightweight/CPU-only coordinator machines.** Run this workflow only on a capable GPU instance.

## 1. Local `/kaggle/input` Mirror Setup

1. Export Kaggle GPU paths if `nvidia-smi` is missing (`.agents/skills/kaggle-instance-env`):
   ```bash
   export PATH=/opt/bin:$PATH
   export LD_LIBRARY_PATH=/usr/local/nvidia/lib64:$LD_LIBRARY_PATH
   ```
2. Mirror competition files (`generalist-gaming-agent`) and required model/dataset inputs under `/kaggle/input/...` so notebooks run unmodified under the exact `/kaggle/input` layout.
3. Install headless browser runtime from competition `kit/` (copy `browsers` to `/tmp/browsers` with `chmod -R +x`, install `kit/debs/*.deb` if needed, install `kit/wheels` offline, launch `Xvfb :99 -screen 0 1920x1080x24`, and set `GGA_ROOT`, `DISPLAY=:99`, `PLAYWRIGHT_BROWSERS_PATH=/tmp/browsers`).

## 2. Disciplined Pilot -> Full Evaluation Loop

Test all **4 public sample games**:
- `asteroid_capitalist`
- `blarglike`
- `cavebots`
- `off_line`

1. **Fast Pilot (30–60 s per game):**
   - Wrap run with `GPUMonitor` (`src/gpu_monitor.py`).
   - Measure: startup wall-clock (must stay well under **15 min**), `turns`, `thought_s` (`median`, `p95`, `max`, must stay well under **90 s**), `refused` action count, frame gaps (`obs.frame` deltas), and peak VRAM.
2. **Full 10-Minute Evaluation (`minutes=10`):**
   - Promote only candidates that pass latency/VRAM/stability checks in the fast pilot.
   - Verify no late-episode KV-cache OOMs, memory leaks, or browser crashes across full 10-minute runs.

## 3. Anti-Overfitting & Operational Safety Rules

- **Zero-shot integrity:** Never inspect sample game internals to hardcode coordinates, timing tricks, or game-name branches inside `Agent`.
- **Safe process cleanup:** Never run `pkill -f <pattern>` when `<pattern>` appears in your own command string (it kills your own shell). Kill specific PIDs instead.
