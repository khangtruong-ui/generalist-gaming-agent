#!/usr/bin/env bash
# Fetch only the python files of the competition kit that src/test_variants.py needs (~100 KB) instead of the 356 MB kit.
# Result: GGA_ROOT=$HOME/gga-kit-min/gga  (gga/*.py). The kit's gga/game.py (browser) is NOT fetched: browser-dependent tests need the full kit.
set -euo pipefail
export PATH="$HOME/venv-kaggle/bin:$PATH"
root="$HOME/gga-kit-min/gga"; tmp="$HOME/gga-kit-min/.dl"
mkdir -p "$root/gga/readers" "$tmp"
for f in gga/__init__.py gga/protocol.py gga/lockstep.py gga/spec.py gga/state.py gga/scoring.py gga/client.py gga/replay.py gga/readers/__init__.py; do
  kaggle competitions download generalist-gaming-agent -f "$f" -p "$tmp/$(dirname "$f")" -q
done
# the CLI nests the file under its own path inside the -p dir (and may zip it): flatten into $root
find "$tmp" -name '*.zip' -exec sh -c 'unzip -oq "$1" -d "$(dirname "$1")" && rm "$1"' _ {} \;
for f in gga/__init__.py gga/protocol.py gga/lockstep.py gga/spec.py gga/state.py gga/scoring.py gga/client.py gga/replay.py gga/readers/__init__.py; do
  src="$(find "$tmp" -path "*/$f" -type f | head -1)"; cp "$src" "$root/$f"
done
rm -rf "$tmp"
"$HOME/venv-kaggle/bin/python" -c "import sys; sys.path.insert(0, '$root'); from gga.protocol import Action; print('mini kit ok:', Action('skip'))"
