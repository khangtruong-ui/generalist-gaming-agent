---
name: gpu-telemetry-guard
description: >-
  Monitors GPU utilization and VRAM via nvidia-smi during GGA VLM serving,
  training, and local multi-game evaluation runs to prevent stalls, CPU
  bottlenecks, or VRAM OOMs. Use whenever launching GPU workloads or auditing
  GPU telemetry logs.
---

# GPU Telemetry Guard

Ensure healthy GPU utilization and safe VRAM headroom during GGA VLM inference, agent loops, and training runs.

## Pre-Flight on Kaggle Instances

If `nvidia-smi` is missing from default PATH, export:
```bash
export PATH=/opt/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/nvidia/lib64:$LD_LIBRARY_PATH
```
(`src/gpu_monitor.py` injects these paths automatically for its `nvidia-smi` subprocess.)

## Steps

1. Wrap GPU-bound Python workloads with `GPUMonitor` from `src/gpu_monitor.py`:
   ```python
   from src.gpu_monitor import GPUMonitor
   with GPUMonitor("work/logs/gpu_my_run.csv", interval_sec=5):
       ...
   ```
2. Immediately after a pilot or full run, summarize and validate GPU health:
   ```bash
   python3 .agents/skills/gpu-telemetry-guard/scripts/check_gpu_health.py \
     --log work/logs/gpu_my_run.csv \
     --run-name my_run \
     --update-summary results/gpu_telemetry_summary.json
   ```
3. Inspect both full-run and active-phase (`util > 0%`) statistics (`gpu_util_mean`, `gpu_util_std`, `gpu_util_p10/p50/p90`, `gpu_util_le_5pct_frac`, `vram_used_mb_peak`).
4. Diagnose GGA-specific bottlenecks if utilization collapses or step latency spikes:
   - Check whether `compressed_tensors.offload.remove_dispatch(model)` was called when using quantized Transformers weights.
   - Check if synchronous PIL/JPEG decoding, prompt formatting, or browser frame polling is blocking the inference loop.
   - Monitor KV-cache / prefix-cache VRAM growth over 10-minute episodes to avoid late-episode OOMs on RTX Pro 6000.
