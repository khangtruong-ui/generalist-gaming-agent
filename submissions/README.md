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

What was NOT measured in batch 1's build session: any score or latency of the real Qwen3.8-Flash-Next server (no RTX PRO 6000 then). **Batch-2 session update:** the real server was measured on an RTX PRO 6000 kernel for sub_001 and sub_004 (`METHODOLOGY.md` section 10, `results/kernel_eval/`); sub_004 fails its own latency rule (actor p95 +0.14 / +0.19 / +0.46 s vs control on 3 of 4 games, limit ~0.15 s). The user's `submission-game` v1 read **0.201** public LB (notebook not recorded; probably sub_001); v2 and v3 (v3 = sub_003) were still pending at the end of the session.


---

# Batch 2: `sub_006` - `sub_010` (session of 2026-12-16)

Built by `python3 src/build_submissions.py --batch b` on the same base as batch 1 (public notebook `goodpjw2008/...lb-0-388` v20 minus its four
scripted sample-game solvers; identical pinned inputs; identical `gga-preflight`). Each lever answers a failure that was **observed in the real-model traces
of sub_001 on an RTX PRO 6000** (`METHODOLOGY.md` section 10.4), not a guess. Control for every comparison is **sub_001** (single reads are noisy by
+-0.02..0.05; take >=3 reads per candidate; the one read we have, 0.201, is probably sub_001's).

| ID | File | Variant | Change vs control | Evidence behind it | Local checks | Kaggle state |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| 6 | `sub_006.ipynb` | think-phase | coach thinking budget 5000 tokens for the first 2 calls of a game, 1200 afterwards (base 2000 always) | 29% of sub_001's coach calls hit a token cap and needed a 2nd call; 15-21 s per call; the first calls decide how well the rules are understood | unit tests, mock plumbing ok; REAL model 4x10 min ok: startup 511 s, 174 coach calls / 41 capped, 0 refused | kernel `gga-sub-006` v1 committed; **not yet submitted** |
| 7 | `sub_007.ipynb` | think-lite-fast-loop | coach thinking 800 tokens, plan every 8 s (min gap 3.5 s, 4 s while a controller plays) | coach saw a 10-min game only 26-58 times; GPU util only 63% | unit tests, mock plumbing ok; real model NOT run (queue) | kernel `gga-sub-007` v1 committed; **not yet submitted** |
| 8 | `sub_008.ipynb` | scene-guard | when the coach's SCREEN line names a credits/settings/options/help/about page: explicit "leave now, no controller" note, stop a running controller, both prompts say these pages are not the game | cavebots: a stale controller clicked the Credits page ~160 s (27% of the game) | unit tests, mock ok; REAL ok: startup 733 s, 202 calls / 5 capped; guard never fired | kernel `gga-sub-008` v1; **submitted 2026-12-16 04:46 UTC, pending** |
| 9 | `sub_009.ipynb` | turn-batch | a turns-mode ACT is cut to 6 moves (waits free), prompt says so | blarglike: coach wrote `tap ArrowDown; wait 200` >100 times, stayed on floor 1 | unit tests, mock ok; REAL ok: startup 537 s, 181 calls / 26 capped, blarglike stuck 46% | kernel `gga-sub-009` v1 committed; **not yet submitted** |
| 10 | `sub_010.ipynb` | robustness-bundle | 6 + 8 + 9 + the stagnation pivot of sub_003 | stacking test | unit tests, mock ok; REAL ok: startup 430 s, 196 calls / 26 capped | kernel `gga-sub-010` v1; **submitted 2026-12-16 04:42 UTC, pending** |

Submission to the competition is **limited by Kaggle to 2 pending submissions per team** (`Your team already has 2 pending submissions; please wait for one to
finish scoring.`) and 5 per UTC day, and the user's v2/v3 occupied both pending slots all session. `src/kaggle_ops.py submit-queue` therefore holds a
priority-ordered queue (**sub_010, sub_008, sub_006, sub_009, sub_007**) that submits the next candidate whenever a pending slot frees. At the end of the session sub_010 and sub_008 were submitted (04:42 / 04:46 UTC); 006, 009, 007 were still waiting for a pending slot (the queue process dies with the instance). The public-LB reads of the user's own kernel were v1 0.201, v2 0.197, v3 0.129 (v3 probably sub_003: its stagnation pivot is also part of sub_010). A candidate that is not yet submitted can be
submitted by the user from the Kaggle UI: open kernel `khangtruong1108/gga-sub-00N`, version 1, "Submit to competition".

Decision rules for batch 2 (read after >=3 reads each; compare with sub_001's reads, never with 0.388):
1. Adopt a single lever (006/007/008/009) if its mean beats sub_001 by >0.03 with no extra failed games.
2. `sub_010` is kept only if it beats every single lever it contains (006, 008, 009 and sub_003).
3. 006 and 007 pull the coach budget in opposite directions: keep at most one; the run-log lines `coach thinking so far:` (calls / fallbacks / seconds) show which behaved as described.


---

# Batch 3 (`sub_011` - `sub_013`, DISCARDED) and batch 4 (`sub_014`, `sub_015`), session of 2026-12-16/17

The session ran on a tiny GCP VM (no model, no browser): plumbing is unit-tested (`src/test_variants.py`), everything else is measured by in-kernel evals on the RTX PRO 6000
(`METHODOLOGY.md` section 11, `results/kernel_eval/report_batch_cd.md`). All notebooks are built from the same base as before (public notebook `goodpjw2008/...lb-0-388` v20 minus its four
scripted sample-game solvers; identical pinned inputs and `gga-preflight`). Control for every comparison: **`sub_001`** (re-measured in the same window: startup 432 s).

| ID | File | Variant | Change vs sub_001 | Real-model eval (4 games x 10 min) | Status |
| :-- | :-- | :-- | :-- | :-- | :-- |
| 11 | `sub_011.ipynb` | fast-start | weight pre-read from t=0 with 8 readers (gameplay identical) | model ready at 2379 s and 2556 s in two runs (limit 900 s): 5x SLOWER than the control's 424-551 s | **discarded, do not submit** |
| 12 | `sub_012.ipynb` | actor-turns + fast-start | 014's change plus the bad startup change | model never ready in the run | **discarded** (superseded by 014) |
| 13 | `sub_013.ipynb` | turn-think + fast-start | 015's change plus the bad startup change | not run (deleted from the queue) | **discarded** (superseded by 015) |
| 14 | `sub_014.ipynb` | actor-turns | a coach reply `MODE: turns` no longer freezes the actor: the coach steers through notes, the actor plays every step | startup 424 s; blarglike `turn-wait` 2092 -> 0 of ~1400-2700 steps, stuck 0.65 -> 0.30; 0 refused, p95 step 0.2-0.65 s | **candidate**; 2 public reads 0.145 / 0.135 (control 0.143): no visible difference |
| 15 | `sub_015.ipynb` | turn-think | coach thinking capped at 500 tokens while the turn hold is on | startup 551 s; blarglike `turn-wait` 2092 -> 1215, stuck 0.65 -> 0.49; 0 refused | lower-risk alternative of 014 (kernel `gga-sub-015`); 1 public read 0.159 |

Decision rules: (1) adopt `sub_014` over `sub_001` only if the mean of >=3 public reads is >0.03 above `sub_001`'s reads (single reads move +-0.04: `sub_001`-class reads so far 0.155-0.201). The eval proves the mechanism (no more
turn-wait skipping), not a higher score. (2) `sub_015` is an alternative remedy for the same bottleneck: keep at most one of 014 / 015. (3) Never ship the startup change of 011 (METHODOLOGY 11.2).

**Reads (2026-12-17, UTC):** sub_001 0.143 / 0.176 (mean 0.16), sub_014 0.145 / 0.135 (0.140), sub_015 0.159. All within noise of each other and of the batch-2 reads (0.136-0.155); blarglike is 1 of 16 public games, so a turn-mode fix cannot move
the public mean by more than ~0.02. The case for 014 / 015 is mechanical (turn-wait 2092 -> 0 / 1215 steps on the real model), to be paid on the private board. No candidate beats the control's reads (sub_001 mean 0.16). The mechanical turn-mode fix is a bet on the private board only: `sub_015` is the lower-risk version (n=1 read 0.159), `sub_014` the stronger; otherwise keep `sub_001`.


---

# Batch 5 / "e" (`sub_016`, `sub_017`), session of 2026-12-18: rebase on the best-evidenced public code (B2)

Built by `python3 src/build_b2.py` from public notebook `goodpjw2008/gga-17-versions-no-clear-gain-lb-0-414` (code "B2": 17 public reads, mean 0.367) **minus its four scripted
sample-game solvers**; same pinned inputs and `gga-preflight` as before. Audit and reasoning: `METHODOLOGY.md` section 12 (the public field is one code line whose variants the
authors themselves cannot tell apart). Deviation from the public code for startup safety: weight pre-read threads 8 -> 3, `SERVE_AT_S` 13.0 min.

| ID | File | Variant | Change | Local checks | Kaggle state |
| :-- | :-- | :-- | :-- | :-- | :-- |
| 16 | `sub_016.ipynb` | b2-clean | none (new control for the B2 line) | validator passed; cells parse; builder pins every patch with an exact-match guard | kernel `gga-sub-016` queued (commit run) |
| 17 | `sub_017.ipynb` | b2-genre-tactics | +12 genre archetypes in the coach prompt (prompt only) | as above; prompt insertion exec-tested | kernel `gga-sub-017` queued (commit run) |

Decision rules: compare `sub_016` with `sub_001` (0.143 / 0.176); adopt the B2 line only if the mean of >=3 reads is not below sub_001's. Adopt `sub_017` over `sub_016` only if its >=3-read mean is >0.03 higher.

**Reads (2026-12-18, UTC):** sub_016 0.194 / 0.146 / 0.127 (mean 0.156), sub_017 0.184 / 0.130; control sub_001 0.143 / 0.176. Mean gaps (-0.004, -0.003) are far below the 0.03 decision threshold and below the same-code read spread (~0.05): **no variant of this batch is adopted over the control**; sub_016 is an equally valid control built on the better-documented code. Real-model eval: 4/4 games ok, 0 refused, startup 449-800 s (see METHODOLOGY 12.4).


---

# Batch 6 / "f" (`sub_018`..`sub_022`), session of 2026-12-19: modular agent, bug fixes, structural levers

Built by `python3 src/package_agent.py build` from the plain modules in `src/agent/` (no `replace_once` patching any more) with the flags of `src/candidates.py`.
Same pinned inputs and `gga-preflight` as `sub_016` (upstream cache kernel; `--cache own` switches to our own builder once it has run, `src/inputs.py`).
Evaluation: `python3 src/kernel_eval.py run submissions/sub_0XX.ipynb --games bench` plays the 4 sample games and the 8 **scored** extra games (`results/extra_games_dataset/`,
Kaggle dataset `khangtruong1108/gga-extra-games`); compare runs with `python3 src/score_report.py compare`. Notes: `METHODOLOGY.md` section 13.

| ID | File | Candidate key | Change vs `sub_016` | Hypothesis in one line |
| :-- | :-- | :-- | :-- | :-- |
| 18 | `sub_018.ipynb` | b2-fixed | 4 bug fixes only | the control of this batch: truncated controllers rejected, held replies kept, turn lockup released, adaptive coach budget |
| 19 | `sub_019.ipynb` | b2-fixed-grounding | + probe + click overlay (levers 1, 2) | an input -> effect table and a visible last click let the coach/actor stop guessing |
| 20 | `sub_020.ipynb` | b2-fixed-controllers | + perception primitives + watchdog (levers 3, 4) | controllers that can see textured/grid scenes and get handed back when blind |
| 21 | `sub_021.ipynb` | b2-fixed-lean-coach | + 768 px coach images + chunked prefill 2048 (lever 5) | fewer actor stalls behind coach prefills |
| 22 | `sub_022.ipynb` | b2-fixed-all-levers | all of the above | upper bound; submit only if no single-lever arm regresses |

Decision rules: see each entry in `results/submissions_ledger.json`. Nothing here has a public read yet; the real-model benchmark runs are logged in `METHODOLOGY.md` section 13.

| 23 | `sub_023.ipynb` | b2-fixed-owncache | same agent as `sub_018`, **own cache** (`khangtruong1108/gga-sglang-cache-builder` v1 = kernelVersion 384806327) | startup check of our own prebuilt SGLang cache (builder: model ready at 540 s, 7.22 GB `tar.gz`, packed in 83 s) |
