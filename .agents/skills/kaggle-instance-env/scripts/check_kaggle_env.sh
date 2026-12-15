#!/usr/bin/env bash
set -u

export PATH="/opt/bin:${PATH:-}"
export LD_LIBRARY_PATH="/usr/local/nvidia/lib64:${LD_LIBRARY_PATH:-}"

echo "=== Environment Paths ==="
echo "PATH=$PATH"
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"

echo "=== GPU Check ==="
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader || true
else
  echo "nvidia-smi not found (expected on CPU-only or non-GPU hosts)."
fi

echo "=== CPU / Memory / Disk ==="
nproc 2>/dev/null || true
if [ -r /sys/fs/cgroup/cpu.max ]; then
  echo "cgroup cpu.max: $(cat /sys/fs/cgroup/cpu.max)"
fi
free -h 2>/dev/null || true
df -h . 2>/dev/null || true
