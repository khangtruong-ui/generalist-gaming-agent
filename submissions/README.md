# Candidate Submissions (`submissions/sub_{00i}.ipynb`)

Every coding/experiment session generates **multiple distinct candidate notebooks** (`3–8+` candidates per batch) with meaningful variation across hypotheses/levers — never trivial duplicates.

## Naming & Packaging Rules

1. **Sequential Naming:** `sub_001.ipynb`, `sub_002.ipynb`, `sub_003.ipynb`, ... (3-digit zero-padded, monotonically increasing). Never overwrite previously generated candidate indices. Allocate new paths using `src.submission_utils.next_submission_paths`.
2. **Complete Kaggle Metadata:** Every notebook must embed `metadata.kaggle` (`accelerator: "nvidiaRtxPro6000"`, `isInternetEnabled: false`, `dockerImageVersionId`, and full pinned `dataSources` including `{"sourceType": "competition", "sourceId": 165501}` plus all required `datasetVersion`, `modelInstanceVersion`, and `kernelVersion` sources).
3. **Strict Pre-Flight Cell:** Include cell `id: "gga-preflight"` at the top that checks `/kaggle/input` for every required input and raises `RuntimeError` immediately if anything is missing.
4. **Rerun Guard & Interface:** Guard any local demo/play cell with `if not os.getenv('KAGGLE_IS_COMPETITION_RERUN'):`, write `/kaggle/working/agent.py` (exposing `Agent`), and invoke `GGAInferenceServer().run()`.
5. **Validate Before Committing:**
   ```bash
   python3 .agents/skills/kaggle-offline-packaging/scripts/validate_submissions.py submissions/sub_*.ipynb
   ```

## Manifest

All five are built by `python3 src/build_submissions.py` from `results/base/` (public notebook
`goodpjw2008/gga-digit-key-fix-lb-noise-study-lb-0-388`, v20) **minus its four scripted sample-game solvers** (AGENTS.md rule 1).
Expect every public LB read here to sit well below that notebook's ~0.36: 4 of the 16 public games are no longer scripted.
Compare the candidates with each other (control = `sub_001`), never with 0.388.

| ID | File | Variant | Change vs control | Local check (mock model, 4 games x 0.5 min) | Public LB | Status |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | `sub_001.ipynb` | clean-control | none (base minus solvers) | 4/4 ok, 0 agent errors | - | submit first: it is the reference |
| 2 | `sub_002.ipynb` | genre-tactics | +12 genre archetypes in the coach prompt | tactics in 15/15 coach prompts | - | ready |
| 3 | `sub_003.ipynb` | stagnation-pivot | coach told when the score has not risen for 3 replies / 45 s | note fired 3x on a flat score, 0x on a rising one | - | ready |
| 4 | `sub_004.ipynb` | two-frame-actor | actor sees an older frame (~0.6 s) beside NOW | 2 images on 166/175 actor calls; +0.01-0.09 s agent-side step time | - | ready; check latency |
| 5 | `sub_005.ipynb` | combined | 2 + 3 + 4 | all of the above; 3-min soak clean | - | ready |

Pinned inputs (identical in all five): competition 165501; datasetVersion 20134793 (`dfranzen/pennyroyal-v253`) and 20607874
(`carsonrodrigues/py312-portable`); kernelVersion 374134198 (`ozertuu/gga-sglang-cache-builder`, taken from three peer notebooks
that use this stack; the kernel's current version is 26, so confirm the attach picked the intended one); modelInstanceVersion
1007514 (`dfranzen/intel-qwen3.8-flash-next-w4a16-autoround`) and 1007009 (`dfranzen/albucino-qwen3-8-flash-next-drafter`).

## How to choose (decision rules)

Single reads move by about +-0.02 (up to 0.05), so **take >=3 reads per notebook** before comparing, and only call a difference
real if the mean gap is >~0.03.

1. Submit `sub_001` (3 reads) to learn the honest solver-free level.
2. Submit `sub_002`, `sub_003`, `sub_004` (3 reads each). Adopt a lever only if its mean beats `sub_001` by >0.03 with no extra failed/zero games.
3. `sub_004` additionally needs its actor latency to stay acceptable: compare the `agent step latency so far:` lines in its log with `sub_001`'s (p95 should not grow by more than ~0.15 s).
4. `sub_005` is the stacking test: keep it only if it beats the best single lever; otherwise ship the best single lever.

Real small-VLM stand-in (Qwen3-VL-4B on the 2x T4, 5 notebooks x 4 games x 3 min x 2 reps, `results/vlm_standin/`): 40/40 runs ok, 0 errors, 0 decision timeouts, 100% valid actor commands and coach format, all levers reach the real model's requests; no controller code was ever produced by the 4B model; no ground-truth score exists locally and repetition noise exceeds between-notebook differences, so it does not rank the candidates.

What was NOT measured: any score or latency of the real Qwen3.8-Flash-Next server (no RTX PRO 6000 in the build session; the test box is 2x Tesla T4, which cannot load the model; the local "mock model" is canned text, not a smaller LLM). Details and the reads table: `METHODOLOGY.md` section 8.
