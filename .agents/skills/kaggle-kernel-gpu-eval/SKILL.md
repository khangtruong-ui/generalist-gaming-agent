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
5. **Startup is bimodal (424-782 s of the 900 s limit with the original 3-reader pre-read after the bundle extraction).** Do NOT "fix" it by pre-reading the weights from t=0 with 8 readers: measured twice (sub_011) it made the model ready at 2379 s / 2556 s (pre-read 824-968 s, SGLang `load_weight` 2211-2373 s vs ~280 s); the I/O probe's +30% for 8 readers does not transfer to the real load. Any startup change needs two end-to-end kernel evals next to a same-window control (`METHODOLOGY.md` 11.2).
6. No score readers in the public kit: an in-kernel eval measures startup / latency / refusals / VRAM / behaviour, never game score.

## Reading results
A 4x10-min eval costs ~50 min of session plus 40-100 min of queueing. One run is NOT evidence of a lever: coach cost varied 2-29% capped calls and 136-202 calls between runs of identical coach settings. Use evals for crashes, startup, latency, VRAM, behaviour; use >=3 LB reads for quality.
`kaggle_ops.run_jobs` can lag in noticing COMPLETE; if `kaggle kernels status` says COMPLETE, `kaggle_ops.fetch(slug, dir)` yourself.

## Pitfalls found 2026-12-17
* `kernel_eval.py run` gives up (`TIMEOUT`, ~6950 s counted from the push) while the kernel may still run: check `kaggle kernels status`, then `kaggle_ops.fetch(slug, dir)` yourself. It also overwrites `results/kernel_eval/<sub>` in place (move old runs first).
* The eval cell now waits up to ~1 h past the 900 s limit for the model (`ready_at_s` in `startup.json`; `model_ready` stays the 900 s verdict), so a slow startup no longer yields all-`no-model` traces.
* `kaggle_ops.list_submissions` mis-parsed CLI 2.x output (header `ref,fileName,...`), so `pending_count()` was always 0 before 2026-12-17; fixed + tested. A scored rerun of one submission can stay PENDING >5 h.
* `commit-submit` pushes + waits + submits one notebook; `pipeline` with `"submit": false` only creates the kernel version; `submit-queue` (needs the version) fires when <2 pending.

## Pitfalls found 2026-12-18
* `kernel_sources` slug renames/cancelled runs: see AGENTS.md "Upstream input trap"; `kaggle kernels files <slug> --page-size 200` shows every file with a ~850-byte placeholder size for other authors' kernels, so it proves presence only, never content.
* `src/kernel_eval_cell.py` must tolerate the agent class of the notebook under test (`Agent.player` for the solver-router base, `.gemma` and `.notes` for B2's start-step Agent); a mismatch shows as every game ending after 1 turn with `AttributeError` in `eval/summary.json` while startup looks fine: read `games[].error` first.
* A builder for a new base notebook must emit a `gga-demo` cell (the eval harness swaps it) and keep `gga-config` / `gga-serve` ids.
* The submit queue fires reads as slots free; 5 submissions per UTC day, so a 4-item queue started mid-day stops at the cap and resumes after 00:00 UTC.

## Reading logs (context-safe) and what the CLI can NOT see
* Raw `cat`/`tail` of kernel logs wastes context: `serve.log` has a 10-17 KB `server_args=` line, JSON-lines logs have 2 KB lines. Use `python3 .agents/skills/kaggle-kernel-gpu-eval/scripts/klog.py FILE` (summary of startup/ready/error events), `-g 'regex' -n 20 -w 160` (matches only), `--tail 15`. Handles `.gz`. Same rule for `grep`: always `grep -o ... | cut -c1-200`.
* `kaggle kernels output|logs <slug>` returns only the LATEST COMMIT/EVAL run (for `gga-sub-NNN`: a 4 KB placeholder log, 40 s). The log of a **scored rerun is never available** through the CLI/API; `kaggle competitions submissions <comp> --format json` shows only status + score (+ description). There is no cancel command in the CLI (`kernels` has list/files/get/init/push/output/status/logs/delete/topics).
* A kernel page that shows **"Cancelling"** (seen 2026-12-17 for `gga-sub-001` after its scored rerun) is a web-UI-only state: the API still said COMPLETE for the kernel and the submission (score 0.176 arrived). Do not delete the kernel to clear it (that destroys the submittable version); cancel the session in the UI. A leftover session would only matter if `kaggle kernels push` answers `Maximum batch GPU session count of 2 reached` while `kaggle kernels list --mine` shows nothing queued/running: then free it in the UI.
* Check a kernel with `kaggle kernels status <slug>` (one line) and a submission with the JSON format; fetch full outputs only for eval kernels you need (`kaggle_ops.fetch`).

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

Scored evals, extra games, own cache, waiter/fetch traps (2026-12-19): see skill `gga-agent-modules` and `METHODOLOGY.md` section 13.
