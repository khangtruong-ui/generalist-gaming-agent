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

| ID | File | Parent / Base | Key Variation & Hypothesis | Pinned Inputs | Local 4-Game Eval | Public LB | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| *Pending* | — | — | — | — | — | — | — |
