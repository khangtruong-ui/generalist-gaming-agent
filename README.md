# Generalist Gaming Agent (GGA)

Offline generalist real-time browser-gaming agent workspace for Kaggle's **[Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent/overview)** competition (`competition_id: 165501`).

## Competition Summary

- **Goal:** Build a single offline agent (`Agent.step(obs, tools) -> gga.protocol.Action`) capable of playing **32 real-time browser games across 10 genres** (up to 10 minutes per game at **20 FPS** continuous lockstep).
- **Public vs. Hidden Split:** **4 public sample games** (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`) + **28 hidden games**.
- **Scoring:** `[0, 1]` per game (`0` = no-op, `1` = human baseline, capped at `1`). Public LB = mean over 16 games (including the 4 public sample games); Private LB = mean over the remaining 16 hidden games.
- **Runtime Contract:** Offline Kaggle Notebook on **NVIDIA RTX Pro 6000** (`isInternetEnabled: false`), writing `/kaggle/working/agent.py` and running `GGAInferenceServer().run()`. Startup must complete within **15 minutes** and each `step()` within **90 seconds**.

## Repository Layout

```text
├── AGENTS.md                 # Competition rules, validation integrity, workflow & retro protocol
├── METHODOLOGY.md            # Living technical log (hypotheses, trials, errors, telemetry)
├── pyproject.toml            # Lightweight package metadata (src/)
├── requirements.txt          # Core lightweight tooling dependencies
├── .agents/skills/           # Operational skills and verification scripts
├── src/                      # All agent code, evaluators, telemetry & submission builders (no phaseN/ folders)
│   ├── gpu_monitor.py        # nvidia-smi telemetry logger & summarizer (auto-injects Kaggle PATH/LD_LIBRARY_PATH)
│   ├── submission_utils.py   # Sequential sub_{00i}.ipynb builder, Kaggle metadata & ledger helpers
│   ├── build_submissions.py  # base notebook + variants (src/variants.py, src/variant_cells/) -> sub_XXX.ipynb (--batch a|b)
│   ├── kaggle_ops.py         # push / status / fetch / submit kernels; 2-GPU-session scheduler; commit+submit pipeline
│   ├── kernel_eval.py        # sub_XXX.ipynb -> in-kernel REAL-model evaluation on the RTX PRO 6000 (+ summarize)
│   ├── kernel_eval_cell.py   # the cell that plays the 4 sample games inside the kernel and writes eval/ (trace, gpu.csv, shots)
│   ├── update_ledger.py      # results/submissions_ledger.json from the variants + evaluation results
│   └── local_eval.py ...     # CPU-only plumbing harness (mock model / small-VLM stand-in) and its unit tests
├── submissions/              # Multi-candidate submission notebooks: sub_001.ipynb, sub_002.ipynb, ...
│   └── README.md             # Submission manifest & variation notes
└── results/                  # Experiment logs, local eval summaries, telemetry, submissions_ledger.json
    └── submissions_ledger.json
```

> **Note:** Do not create top-level `phase1/`, `phase6/`, `phase7/`, `phase8/`, etc. folders. All code revisions live in `src/` and git history.

## Kaggle GPU Instance Setup

On Kaggle instances where `nvidia-smi` or CUDA shared libraries are missing from the default shell environment:

```bash
export PATH=/opt/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/nvidia/lib64:$LD_LIBRARY_PATH
bash .agents/skills/kaggle-instance-env/scripts/check_kaggle_env.sh
```

## Kaggle kernels, the RTX PRO 6000 and submitting (queue outage is over, with caveats)

A pushed kernel only gets the RTX PRO 6000 when its metadata has the competition source, the competition docker image **and**
`machine_shape: NvidiaRtxPro6000` (`src/kaggle_ops.package_kernel` writes all three; otherwise you silently get 2x T4). At most 2 GPU
sessions at a time (queued ones count) and 5 submissions per UTC day. Details and measurements: `METHODOLOGY.md` section 10.

```bash
python3 src/kernel_eval.py run submissions/sub_001.ipynb --minutes 10 --games all    # real-model eval in a kernel, ~50 min, <= 2 at a time
python3 src/kernel_eval.py summarize results/kernel_eval/sub_001 --gpu-summary results/gpu_telemetry_summary.json
python3 src/kaggle_ops.py pipeline results/kaggle_runs/pipeline_items.json          # commit run + competition submission per notebook
python3 src/kaggle_ops.py subs                                                       # our submissions and public-LB scores
```

## Multi-Candidate Submission Workflow

Each research/coding run generates **multiple distinct candidate notebooks** in `submissions/` following the `sub_{00i}.ipynb` naming convention (`sub_001.ipynb`, `sub_002.ipynb`, ...), each with complete pinned `metadata.kaggle` (`accelerator: "nvidiaRtxPro6000"`, `dataSources`, `isInternetEnabled: false`) and a strict `gga-preflight` input verification cell.

Validate candidate notebooks offline before committing:

```bash
python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/sub_*.ipynb
```

## Progress & Submissions Ledger

See [`submissions/README.md`](./submissions/README.md) and [`results/submissions_ledger.json`](./results/submissions_ledger.json) for generated candidates, and [`METHODOLOGY.md`](./METHODOLOGY.md) for detailed technical notes and trial logs.

| Candidate | Variation / hypothesis | Real-model 4-game run (RTX PRO 6000 kernel) | Public LB | Status |
| :--- | :--- | :--- | :---: | :--- |
| sub_001 (control) | base minus sample-game solvers | 4/4 ok, startup 447 s, 9436 turns, 0 refused | 0.201 / 0.197 (user's kernel v1/v2, mapping unverified) | read |
| sub_003 | stagnation pivot | not run | 0.129 (v3, mapping unverified) | read |
| sub_004 | two-frame actor | startup 782 s, actor p95 +0.14..0.46 s | - | fails its own latency rule |
| sub_006 | think-phase | startup 511 s, 174 coach calls / 41 capped | - | committed, not submitted |
| sub_007 | think-lite | not run on the real model | - | committed, not submitted |
| sub_008 | scene-guard | startup 733 s, guard never fired | pending | submitted 2026-12-16 |
| sub_009 | turn-batch | startup 537 s, blarglike still 46% stuck | - | committed, not submitted |
| sub_010 | bundle (006+008+009+stagnation) | startup 430 s | pending | submitted 2026-12-16 |

See `METHODOLOGY.md` section 10 for the measurements and what they do not show.
