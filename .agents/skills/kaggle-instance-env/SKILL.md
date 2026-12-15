---
name: kaggle-instance-env
description: >-
  Configures and checks Kaggle SSH/GPU runtime environments where nvidia-smi or
  CUDA driver libraries are missing from the default shell PATH/LD_LIBRARY_PATH,
  inspects cgroup CPU/RAM quotas and disk, and handles clean Kaggle instance teardown.
---

# Kaggle Instance Environment & Teardown

## 1. Fix Missing `nvidia-smi` & NVIDIA Libraries

On Kaggle GPU instances, `nvidia-smi` and CUDA driver shared libraries often live outside the default shell `PATH` and `LD_LIBRARY_PATH`. Run this at the start of any Kaggle instance shell session (or prepend to scripts):

```bash
export PATH=/opt/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/nvidia/lib64:$LD_LIBRARY_PATH
```

Quick diagnostic check (lightweight, safe with or without GPU):

```bash
bash .agents/skills/kaggle-instance-env/scripts/check_kaggle_env.sh
```

Note: `src/gpu_monitor.py` automatically prepends `/opt/bin` and `/usr/local/nvidia/lib64` when launching `nvidia-smi`.

## 2. Check Quotas & Disk Before Mirroring / Serving

- **Disk:** `df -h` (ensure enough headroom for competition assets + open-weights VLMs).
- **CPU quota:** `cat /sys/fs/cgroup/cpu.max 2>/dev/null` (visible core counts can exceed cgroup quota).
- **Anon RAM vs Page Cache:** Watch `anon` in `/sys/fs/cgroup/memory.stat` rather than total `memory.current` when loading large `.safetensors` files via mmap/pread.

## 3. Kaggle Instance Teardown (End of Session)

When all research, validation, `submissions/sub_XXX.ipynb` generation, post-session skill updates, branch push, and PR creation are complete:

1. Confirm `git status` is clean and your branch is pushed to `origin`.
2. Sleep 1 minute so agent generation/output completes cleanly, then stop the shutdown-blocking binary:
   ```bash
   sleep 60 && kaggle-ssh-blocker --stop
   ```
   Terminal outputs remain available after instance teardown.
