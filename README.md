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
│   └── submission_utils.py   # Sequential sub_{00i}.ipynb builder, Kaggle metadata & ledger helpers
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

## Multi-Candidate Submission Workflow

Each research/coding run generates **multiple distinct candidate notebooks** in `submissions/` following the `sub_{00i}.ipynb` naming convention (`sub_001.ipynb`, `sub_002.ipynb`, ...), each with complete pinned `metadata.kaggle` (`accelerator: "nvidiaRtxPro6000"`, `dataSources`, `isInternetEnabled: false`) and a strict `gga-preflight` input verification cell.

Validate candidate notebooks offline before committing:

```bash
python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/sub_*.ipynb
```

## Progress & Submissions Ledger

See [`submissions/README.md`](./submissions/README.md) and [`results/submissions_ledger.json`](./results/submissions_ledger.json) for generated candidates, and [`METHODOLOGY.md`](./METHODOLOGY.md) for detailed technical notes and trial logs.

| Candidate | Variation / Hypothesis | Local 4-Game Avg | Median Step Latency | Public LB | Status |
| :--- | :--- | :---: | :---: | :---: | :--- |
| *Pending initial baseline* | — | — | — | — | — |
