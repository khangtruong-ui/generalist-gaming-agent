---
name: gcp-lowdisk-vm
description: >-
  Working on the small GCP VM (1 GB RAM, 2 vCPU, ~5 GB free disk, no GPU, must never be deleted) that GGA sessions may run on:
  what is allowed locally, one-time setup (Kaggle CLI venv + 100 KB mini kit), disk/egress discipline, and the long-wait workflow
  against congested Kaggle queues. Use at the start of any session where `df -h /` is small or the user mentions the GCP VM.
---

# GGA on a low-disk GCP VM (first used 2026-12-16/17)

**Facts given by the user:** do not delete the VM (it cannot be deleted anyway), watch the disk, limit network egress, nothing CPU- or disk-heavy locally.
Kaggle was congested, so the user granted ~1 day of wall time: push kernels to the RTX PRO 6000 and wait. `/tmp` is a 483 MB tmpfs.

## Allowed locally
Editing, `src/build_submissions.py`, `src/test_variants.py` / `src/test_kaggle_ops.py` (mini kit), the validator, Kaggle CLI calls, reading fetched results.
**Not** local: browsers/Playwright/Chromium, model servers, the full 356 MB kit, `src/local_eval.py`, `src/test_kernel_eval.py` (needs `gga.game`; it only checks the in-kernel cell and fails with `No module named 'gga.game'` here: expected).

## Setup (once, ~60 MB egress)
`bash .agents/skills/gcp-lowdisk-vm/scripts/setup_vm.sh` then `export PATH=$HOME/venv-kaggle/bin:$PATH GGA_ROOT=$HOME/gga-kit-min/gga`.
Quirks: no `pip`/`venv` out of the box (script apt-installs `python3-venv python3-pip`); `kaggle` 2.x needs `six`, `python-slugify`, `python-dateutil` installed explicitly;
`kaggle competitions download -f gga/x.py` nests the file under its own path (script flattens it). Credentials: `~/.kaggle/kaggle.json` already present (chmod 600).

## Disk and egress discipline
* In-kernel eval fetches are ~25 MB per notebook: run `scripts/prune_eval_results.sh results/kernel_eval/sub_NNN` (every 10th shot, no `o1/`, gzip log) BEFORE `git add`; keep trace/coach/summary/startup/gpu files.
* Never re-download the kit or large Kaggle outputs; `kaggle kernels output` only for the kernel you need. Push the branch once at the end (the `.git` is ~40 MB).
* Test runs write to the tmpfs `/tmp` (small, gone after reboot): fine.
* Rename a finished `results/kernel_eval/<sub>` before re-running the same notebook (the fetch overwrites it in place).

## Long waits (Kaggle queue 40-90 min per GPU session, evals ~50 min, scored reruns hours)
* Bash calls time out at 120 s unless you pass `timeout` (max 600000 ms): wait with `sleep 599` + `timeout: 600000`, print one status line per poll.
* Start long jobs with `nohup python -u ... > ~/logs/x.log 2>&1 &`; never `pkill -f` a pattern that matches your own shell (find the pid with `pgrep -f` first).
* While GPU sessions queue, only 2 slots exist (queued count): put the commit run of a notebook you intend to SUBMIT ahead of further evals, delete queued evals you no longer need (`kaggle kernels delete ref -y`).
* The 2-pending-submission limit (a rerun took 5+ h) bounds reads per day more than the 5/day cap: pick which notebook gets each read in advance (>=1 control read per day).
* Read logs with `.agents/skills/kaggle-kernel-gpu-eval/scripts/klog.py` (never raw `cat`/`tail` of serve.log: 10-17 KB lines).
