#!/usr/bin/env bash
# One-time setup of the GGA work box (small GCP VM: ~1 GB RAM, 2 vCPU, ~5 GB free disk, no GPU).
# Installs only the Kaggle CLI + the few libs src/ needs, in a venv outside the repo, and fetches the ~100 KB mini kit.
# Egress: apt (python3-venv, python3-pip: a few MB) + pip (~60 MB incl. kaggle) + a handful of competition files.
set -euo pipefail
command -v python3 >/dev/null
if ! python3 -m venv --help >/dev/null 2>&1 || ! python3 -c "import ensurepip" 2>/dev/null; then
  sudo -n apt-get install -y --no-install-recommends python3-venv python3-pip
fi
[ -x "$HOME/venv-kaggle/bin/python" ] || python3 -m venv "$HOME/venv-kaggle"
# kaggle 2.x imports six / python-slugify / dateutil without declaring them -> install explicitly
"$HOME/venv-kaggle/bin/pip" install --no-cache-dir -q kaggle six python-slugify python-dateutil tqdm urllib3 pillow numpy nbformat requests psutil
chmod 600 "$HOME/.kaggle/kaggle.json"
export PATH="$HOME/venv-kaggle/bin:$PATH"
bash "$(dirname "$0")/fetch_mini_kit.sh"
echo "ready: export PATH=\$HOME/venv-kaggle/bin:\$PATH GGA_ROOT=\$HOME/gga-kit-min/gga"
df -h / | tail -1
