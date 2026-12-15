---
name: kaggle-queue-outage
description: >-
  Guards against Kaggle's indefinite kernel-queuing outage (active since Dec
  2026): kernel commits sit in QUEUED for hours, so pushing/submitting Kaggle
  kernels from an agent session wastes time and compute. Use BEFORE any
  kaggle kernels push, kaggle competitions submit, or plan that waits on Kaggle.
---

# Kaggle Indefinite-Queue Outage: Do Not Push or Submit Kernels

## The Issue
Kaggle kernel commits can sit in `QUEUED` for up to ~12 hours before starting. Because GGA code-competition submissions require a finished notebook run, an agent session cannot reliably push, wait for execution, and read an LB score.

## Rules (Default Until User Says Otherwise)
1. **Do not `kaggle kernels push` and do not `kaggle competitions submit`.**
   Instead, ship ready-to-submit candidate notebooks in `submissions/sub_{00i}.ipynb` with:
   - complete pinned `metadata.kaggle.dataSources` (competition `165501`, datasets, `modelInstanceVersion`, kernels);
   - strict `gga-preflight` cell raising `RuntimeError` if any `/kaggle/input` source is missing;
   - `KAGGLE_IS_COMPETITION_RERUN` guard around local play/demo cells;
   - clear candidate hypothesis, local 4-game eval metrics, and decision rules in `submissions/README.md` and the PR body.
2. **Do not wait on Kaggle queues.** Never poll `kaggle kernels status` or sleep waiting for a remote kernel run while a GPU instance sits idle.
3. **Do all verification locally.** Mirror `/kaggle/input` locally and benchmark across the 4 sample games (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`) on the rented/local GPU machine (`.agents/skills/gga-local-eval-and-mirror`).
4. **Read-only Kaggle API calls are fine:** `kaggle kernels pull`, `kaggle kernels list`, `kaggle kernels output` of finished public notebooks, `kaggle competitions leaderboard`, `kaggle competitions submissions`, and downloading datasets/models.

## Quick Read-Only Check
```bash
kaggle kernels status <owner>/<slug>
```
If `QUEUED` for > 15–30 minutes, confirm the outage is active and stay local-only.
