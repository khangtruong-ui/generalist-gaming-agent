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

## 4. CPU-only plumbing harness with a mock model (no 125B model needed)

When the GPU cannot load the real model (e.g. 2x Tesla T4: ~30 GB VRAM vs the ~181 GB checkpoint, and SM75 vs the SM120 SGLang build), still prove a notebook's agent code runs on real games:

```bash
mkdir -p $M && cd $M && kaggle competitions download generalist-gaming-agent && unzip -q *.zip -d kit_root   # 356 MB; /kaggle/input may be read-only
cp -r kit_root/kit/browsers /tmp/ && chmod -R +x /tmp/browsers && dpkg -i kit_root/kit/debs/*.deb
pip install --no-index --find-links kit_root/kit/wheels playwright; (Xvfb :99 -screen 0 1920x1080x24 &)
export GGA_ROOT=$M/kit_root DISPLAY=:99 PLAYWRIGHT_BROWSERS_PATH=/tmp/browsers GGA_SEED=0
python3 src/local_eval.py submissions/sub_001.ipynb --minutes 0.5 --out /tmp/eval     # 4 sample games, one agent
python3 src/test_variants.py                                                          # unit tests
```
`src/local_runtime.py` executes the notebook's agent cells (skipping preflight/config/launch/serve/demo) in a registered module;
`src/mock_model_server.py` answers actor/coach/revise requests with format-correct junk and exposes `/stats` to prove a lever reaches the prompts.
Scores from it carry NO decision-quality information. The runner has no built-in `random` agent in the public kit: write an `agent.py`.
Run only ONE browser set at a time on 4 CPUs (game `speed` must stay ~1.0). Use `Monitor`/background `until` loops, never foreground sleeps.

**The mock is canned text, not a smaller LLM.** It ignores the screenshot and returns format-correct pseudo-random replies, so it validates wiring only.
Notebooks must still target the RTX PRO 6000 + the large model; test instances never change that. After the user submits, record their public-LB reads in
`METHODOLOGY.md` section 8 and the ledger, and design the next batch from those reads. Full discussion of limits: `METHODOLOGY.md` section 8.

## 5. Real small-VLM stand-in (2x Tesla T4) - when the mock is not enough

`src/vlm_standin_server.py` serves Qwen3-VL-4B-Instruct (fp16, one replica per GPU: actor on GPU0, coach on GPU1) behind the same endpoint. Use it to test parsing/format on real
free-form text and to see latency shape; never to rank candidates (no thinking mode, trimmed coach history, different model).
```bash
huggingface-cli download Qwen/Qwen3-VL-4B-Instruct --local-dir /root/vlm_models/Qwen3-VL-4B-Instruct      # 8.3 GB; HF is reachable from the test box
nohup python3 src/vlm_standin_server.py --model /root/vlm_models/Qwen3-VL-4B-Instruct --port 8101 --gpus 0,1 > server.log 2>&1 &   # ready line: "stand-in server on"
python3 src/local_eval.py submissions/sub_00*.ipynb --minutes 3 --backend-url http://127.0.0.1:8101 --out DIR   # ~23 min per notebook for 4 games
python3 src/summarize_vlm_eval.py DIR/rep1 DIR/rep2 --out DIR/report.md
```
Traps: (1) on sm75 HF's GQA-SDPA falls back to the O(L^2) math kernel and OOMs at ~4.5k tokens; the server patches `use_gqa_in_sdpa` (do not "fix" it with `enable_math_sdp(False)` - it raises `Invalid backend`).
(2) The public kit has NO score readers (`READERS = {}`), so `score`/`raw_best` are always null locally; do not promise game scores from a local run.
(3) On 4 CPUs only `off_line` renders at 1.0x; the other games run at 0.22-0.33x (decision counts are not comparable across games).
(4) Never `pkill -f` (it matches your own shell); kill by PID. (5) Wrap long runs in `GPUMonitor` and summarize with `gpu-telemetry-guard`.
Repeat every configuration >=2x: identical configs differ up to 3x in decisions per game, which is larger than any lever effect seen.

## 6. Real-model evaluation: prefer a kernel on the RTX PRO 6000 over a rented box

Without a GPU instance, push the eval into a Kaggle kernel (`.agents/skills/kaggle-kernel-gpu-eval`): same hardware and inputs as the scored rerun, no mirror needed. The local mock/stand-in harnesses above remain the way to check plumbing of a variant before spending a 1-3 h GPU-session slot; run `src/test_variants.py` and `src/test_kaggle_ops.py` first. This coordinator box (Claude Code session) is CPU-only.
