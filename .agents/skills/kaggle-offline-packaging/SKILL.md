---
name: kaggle-offline-packaging
description: >-
  Packages and validates multi-candidate Kaggle submission notebooks under
  submissions/sub_{00i}.ipynb for Generalist Gaming Agent (GGA), checking
  pinned metadata.kaggle dataSources, strict pre-flight input checks, offline
  compatibility, rerun guards, GGAInferenceServer interface, and size limits.
---

# Kaggle Multi-Candidate Offline Packaging (`submissions/sub_{00i}.ipynb`)

Every coding/experiment run must produce **multiple distinct candidate notebooks** (`3–8+` candidates) in `submissions/` named sequentially: `sub_001.ipynb`, `sub_002.ipynb`, `sub_003.ipynb`, ...

## Requirements for Every `submissions/sub_{00i}.ipynb`

1. **Sequential Non-Overwriting Naming:**
   - Allocate paths via `src.submission_utils.next_submission_paths(count)`.
   - Never overwrite an already-assigned `sub_XXX.ipynb` unless fixing an unsubmitted draft in the same run.
2. **Complete Pinned Kaggle Metadata (`metadata.kaggle`):**
   - `accelerator`: `"nvidiaRtxPro6000"` (note: Kaggle sets `"isGpuEnabled": false` inside `.ipynb` metadata when `accelerator == "nvidiaRtxPro6000"`).
   - `isInternetEnabled`: `false`
   - `dockerImageVersionId`: `31499` (or verified competition image version)
   - `dataSources`: must include `{"sourceType": "competition", "sourceId": 165501}` plus every required `datasetVersion`, `modelInstanceVersion`, and `kernelVersion` source ID.
3. **Strict Pre-Flight Cell (`id: "gga-preflight"`):**
   - Placed at the top of the notebook (`src.submission_utils.make_preflight_cell(...)`).
   - Scans `/kaggle/input` and raises `RuntimeError` immediately if any required dataset, model weight, or competition kit file is missing.
4. **Rerun Guard & GGA Server Contract:**
   - Guard any local demo/play cell with `if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):` so it never eats into the 15-minute startup limit on Kaggle rerun.
   - Final cell writes `/kaggle/working/agent.py` (exposing `Agent`) and calls `GGAInferenceServer().run()`.
5. **Cleanliness & Size Limit:**
   - Strictly `< 1,048,576` bytes (`< 1 MiB`).
   - Zero hardcoded local paths (`/workspace/`, `/root/`, `/home/dev/`, `/dev/shm/`).
   - Every code cell parses cleanly with `ast.parse`.

## Validation Command

```bash
python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/sub_*.ipynb
```

Or validate the whole directory:

```bash
python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/
```

## Notes learned building the Qwen3.8-Flash-Next batch

- `validate_submissions.py` ast-parses every code cell: convert `%%writefile` cells to plain Python (`src/base_notebook.writefile_to_python`, byte-exact round trip) and avoid the literal `/root/` (use `os.path.expanduser('~/...')`).
- Numeric `metadata.kaggle.dataSources` ids: datasets via `GET /api/v1/datasets/view/<owner>/<slug>` (`id` = datasetId); model versions via `KaggleApi().model_instance_get('<owner>/<model>/<framework>/<variation>').version_id`; kernel versions are only visible in peer notebooks' `metadata.kaggle` (verify, then pin).
- Pre-flight globs must match the notebook's own lookups (`rglob`), and should require the prebuilt SGLang cache (`sgl-intel-prebuilt.tar*`) because startup without it risks the 15-min limit; do not require files whose layout you cannot verify.
- Build with `src/build_submissions.py` (single-match `replace_once` patches fail loudly if the base drifts); iterate in a scratch `--submissions-dir`, then build the real indices once.

## Pushing a packaged notebook as a kernel

`src/kaggle_ops.package_kernel` derives `kernel-metadata.json` from `metadata.kaggle` (and needs every `sourceId` in `SOURCE_SLUGS`; an unmapped one raises). Required for the RTX PRO 6000: `competition_sources`, the competition `docker_image` and `machine_shape`. `sub_XXX` -> kernel `gga-sub-XXX` (title "gga sub XXX"). Do not edit a `sub_XXX.ipynb` after its kernel version has been submitted.
