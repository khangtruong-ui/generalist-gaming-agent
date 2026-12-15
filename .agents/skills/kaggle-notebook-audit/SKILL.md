---
name: kaggle-notebook-audit
description: >-
  Performs read-only forensic inspection of public or internal GGA Kaggle
  notebooks to extract pinned metadata.kaggle.dataSources IDs, serving setups,
  KAGGLE_IS_COMPETITION_RERUN guards, startup time risks, and potential
  sample-game hardcoding.
---

# Kaggle Notebook Forensic Audit (GGA)

Inspect public or internal GGA notebooks read-only before adopting ideas, models, or pinned `dataSources` IDs.

## Workflow

1. Run the automated GGA notebook auditor:
   ```bash
   python3 .agents/skills/kaggle-notebook-audit/scripts/audit_kaggle_notebook.py \
     --slug owner/kernel-slug \
     --compare-slug owner2/kernel-slug2 \
     --out results/audit_slug.json
   ```
2. Review the emitted JSON report for:
   - **Pinned `metadata.kaggle` (`accelerator`, `dockerImageVersionId`, `dataSources`):** capture exact `modelInstanceVersion`, `datasetVersion`, and `kernelVersion` source IDs needed for `submissions/sub_{00i}.ipynb`.
   - **Rerun contract (`GGAInferenceServer`, `agent.py`, `KAGGLE_IS_COMPETITION_RERUN`):** confirm local demo cells do not run during competition reruns (15-min startup budget).
   - **Zero-shot integrity:** verify the agent code does not hardcode sample-game names (`asteroid_capitalist`, `blarglike`, `cavebots`, `off_line`) outside the non-rerun demo cell.
   - **Execution logs:** check for startup bottlenecks, refused actions, timeouts, or silent fallbacks.
