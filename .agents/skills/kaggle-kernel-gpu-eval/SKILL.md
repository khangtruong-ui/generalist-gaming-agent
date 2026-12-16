---
name: kaggle-kernel-gpu-eval
description: >-
  Runs and submits GGA notebooks through Kaggle kernels: getting the RTX PRO 6000 (not 2x T4), in-kernel real-model
  evaluation of sub_XXX.ipynb, commit runs vs scored reruns, the 2-GPU-session / 2-pending-submission / 5-per-day
  limits, and the submit queue. Use before any kaggle kernels push, kaggle competitions submit, or in-kernel eval.
---

# Kaggle kernels on the RTX PRO 6000: eval, commit, submit

All tooling is in `src/` (`kaggle_ops.py`, `kernel_eval.py`, `kernel_eval_cell.py`, `update_ledger.py`); measurements in `METHODOLOGY.md` section 10.

## Hard facts (verified 2026-12-16)
1. **GPU recipe.** `kernel-metadata.json` needs ALL of: `competition_sources: ["generalist-gaming-agent"]`, the competition `docker_image`, `machine_shape: "NvidiaRtxPro6000"`. Anything less silently gives 2x Tesla T4. `src/kaggle_ops.package_kernel` writes all three from a notebook's `metadata.kaggle`; `kernel_eval_cell.py` raises if the card is not an RTX PRO 6000.
2. **Commit run != scored run.** `kaggle kernels push` = commit run (~40 s, `FULL_COMMIT=False`, no model server, placeholder `submission.parquet`). Score only comes from `kaggle competitions submit -k user/slug -f submission.parquet -v N -m msg` (gateway rerun, hours).
3. **Limits.** 2 GPU kernel sessions at once (QUEUED ones count; the push answers `Maximum batch GPU session count of 2 reached`); **2 pending submissions per team** (`Your team already has 2 pending submissions` is a 400 whose body the CLI hides: `kaggle_ops._refusal_reason` fetches it); 5 submissions per UTC day.
4. **Queues are slow and bursty.** Sessions started in seconds at first, later waited 14-45 min in QUEUED (CPU kernels stalled even longer). Never queue evaluations ahead of the commit runs a submission needs; delete a queued kernel (`kaggle kernels delete ref -y`) to free its slot.
5. **Startup is bimodal (430-510 s vs 730-780 s of the 900 s limit)**; weight reads are storage-bound (~0.3 GB/s cold, saturated at ~8 threads, notebooks use 3). `python3 src/kernel_eval.py io-probe` measures it. Unshipped fix to measure first: start the weights pre-read at t=0 with 8-16 threads.
6. No score readers in the public kit: an in-kernel eval measures startup / latency / refusals / VRAM / behaviour, never game score.

## Reading results
A 4x10-min eval costs ~50 min of session plus 40-100 min of queueing. One run is NOT evidence of a lever: coach cost varied 2-29% capped calls and 136-202 calls between runs of identical coach settings. Use evals for crashes, startup, latency, VRAM, behaviour; use >=3 LB reads for quality.
`kaggle_ops.run_jobs` can lag in noticing COMPLETE; if `kaggle kernels status` says COMPLETE, `kaggle_ops.fetch(slug, dir)` yourself.

## Workflow
```bash
python3 src/test_kaggle_ops.py && python3 src/test_kernel_eval.py            # offline checks first (CPU box, needs GGA_ROOT kit mirror)
python3 src/kaggle_ops.py pipeline items.json                               # commit runs of notebooks -> kernels gga-sub-NNN (no submit: "submit": false)
python3 src/kaggle_ops.py submit-queue queue.json --poll 240 &              # priority order, fires whenever < 2 pending
python3 -u src/kernel_eval.py run submissions/sub_010.ipynb --minutes 10    # real-model eval, ~50 min + queue wait, <= 2 sessions
python3 src/kernel_eval.py summarize results/kernel_eval/sub_010 --gpu-summary results/gpu_telemetry_summary.json
python3 src/update_ledger.py                                                # ledger from variants + eval + submission records
```
Run long jobs with `nohup ... &` and `python3 -u`; poll with `kaggle kernels status`, never with a pattern `pkill -f` (it kills your own shell).
