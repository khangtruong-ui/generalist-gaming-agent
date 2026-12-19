---
name: gga-agent-modules
description: >-
  How the agent is built and measured since 2026-12-19: plain modules in src/agent/, one packager (src/package_agent.py + src/candidates.py)
  that emits submissions/sub_XXX.ipynb, the 8 scored extra games (dataset khangtruong1108/gga-extra-games, overlay GGA root, score_report),
  the A/B flags (bug fixes and the 5 structural levers), our own SGLang prebuilt-cache kernel, and the test commands. Use before editing
  the agent, adding a candidate, running an eval with scores, or touching the cache kernel.
---

# GGA agent modules, packager, scored benchmark, own cache

Measurements and the trial table: `METHODOLOGY.md` section 13. This file is the how-to.

## Edit the agent / add a candidate (no `replace_once` any more)
* The agent is `src/agent/*.py`; **one file = one notebook cell**, order and cell ids in `src/agent/manifest.py`. `o1/` files are written to `/kaggle/working/o1` by a generated cell.
  Add a behaviour as a flag in `src/agent/flags.py` (`DEFAULT_FLAGS`, unknown flags are refused), gate it with `FLAGS['x']`, add a test, then a `Candidate` in `src/candidates.py` (hypothesis, success rule, risks, flags).
* `python3 src/package_agent.py build --keys a,b [--cache upstream|own]` -> next free `sub_XXX.ipynb` (never overwrites); validate with `validate_submissions.py`; record with `src/ledger_modular.py sub_0XX=<key>` and a README row.
  Cell ids `gga-config/-flags/-launch/-backend/-agent-*/-serve/-demo` are load-bearing: `kernel_eval.py` swaps cells by id. No sample-game name may appear in `src/agent/` (a test enforces rule 1).
* Needs `~/venv-dev` (numpy, pillow, pytest, nbformat, py-mini-racer): `GGA_ROOT=~/gga-kit-min/gga ~/venv-dev/bin/python -m pytest src/tests -q` (~30 s, 86 tests). `agent.loader.load_agent(workdir, flags)` execs the modules with stubs for tests.

## Scored benchmark (the public kit has no readers)
* 8 extra games `src/extra_games/*.js` (+ `manifest.json` references, **provisional author estimates**; calibrate from real runs, saturation = references too low) expose `__ggaGroundTruthRead()`. `python3 src/extra_games/publish.py` rebuilds + versions the private dataset `khangtruong1108/gga-extra-games`; `overlay.py` builds the GGA root (kit + extras + reader registry + `pause` stub) inside the eval kernel.
* `python3 src/kernel_eval.py run submissions/sub_0XX.ipynb --minutes 5 --games bench` (4 samples unscored + 8 scored; `--games extra` for scores only). ~70 min wall + 15-130 min queue. Idle = 0 on all extra games (smoke: `src/extra_games/smoke.py`, CPU kernel).
* Compare with `python3 src/score_report.py compare --a runsA... --b runsB...`; scores are recomputed from `raw_best` with the *current* manifest references. **Same agent, two runs differ by 0.09 on the mean (single games up to 0.7)**: need >= 3 runs per arm and trust mechanism metrics (fallback share, cached prompt share, turn-wait, startup) over single scores.
* Summary tables (`kernel_eval.py summarize`) also list coach busy / fallback / cached share / trims per game (per-game deltas of cumulative `COACH_STATS`).
* Prune fetched runs before committing: `rm -rf ggaroot o1 eval/*/shots; gzip serve.log` (24 MB -> 7 MB).

## Own SGLang cache (replaces ozertuu's builder)
* `python3 src/package_agent.py cache-builder --push` -> kernel `khangtruong1108/gga-sglang-cache-builder` (GPU, ~11 min run; packs gzip because the image has no zstd). Kernel **version id** is not shown by the CLI: take it from the output file URL (`.../kf/<id>/...`, `kagglesdk` `ListKernelSessionOutput`), then `package_agent.py register-cache <id>`; `build --cache own` pins it. Download only `cache_manifest.json` (`kaggle kernels output --file-pattern`), never the 7 GB archive (egress).
* v1 = kernelVersion 384806327: model ready 479 s in one eval (upstream 439-469 s). Rule before dropping upstream: <= 750 s in 2 runs.

## Kaggle ops traps found 2026-12-19
* `kernel_eval.py run` waiter counted queue time in its limit (fixed: +4 h). If a waiter dies, fetch only: `kaggle_ops.wait(slug)` then `kaggle_ops.fetch(slug, dir)`. There is no cancel command in the CLI; do not `pkill` a waiter and expect the kernel to stop.
* Check `kaggle kernels status` of every `kernel_sources` entry (upstream builder was re-queued the same day); GPU queue time was 60-130 min for eval kernels.

## Structural-lever flags (default off; measure before enabling)
`probe`, `overlay`, `perception_prims`, `ctl_watchdog`, `coach_img_side`/`chunk`; bug-fix flags `fix_*` default on (A/B them off to see the old behaviour). Real-run status in METHODOLOGY 13.6: no measurable score effect yet, mechanisms confirmed.
