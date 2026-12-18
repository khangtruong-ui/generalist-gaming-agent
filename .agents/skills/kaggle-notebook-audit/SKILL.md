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

## Fast audit of the public field (2026-12-18 findings; do not repeat)
* `kaggle kernels list --competition generalist-gaming-agent --sort-by scoreDescending --page-size 40` then `kaggle kernels pull owner/slug -p DIR` (add `-m` for kernel-metadata). Dump code cells with a 10-line script and `diff` the big agent cell against `results/base/*.ipynb`; strip base64 figures before reading markdown (they are 160 KB).
* All top notebooks are one code line; `goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414` ("B2", 17 reads, mean 0.367) is the best-evidenced code and the base of batch e (`src/build_b2.py`). Check its launch cell: public code pre-reads weights with `threads: 8`; ours must stay 3 (METHODOLOGY 11.2).
* Notebooks that pin `kernel_sources` depend on an author's output that can vanish (rename/cancel): compare `kernel-metadata.json` `kernel_sources` slugs with `kaggle kernels status`.
