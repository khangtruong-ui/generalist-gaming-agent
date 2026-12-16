---
name: kaggle-queue-outage
description: >-
  Status of Kaggle's kernel-queue outage (Dec 2026). RESOLVED as of 2026-12-16: pushing kernels and submitting is allowed
  again, but sessions still queue 40-100 min and limits apply. Use BEFORE any kaggle kernels push, kaggle competitions
  submit, or a plan that waits on Kaggle.
---

# Kaggle queue: pushing and submitting is allowed again (user confirmed 2026-12-16), with limits

History: until 2026-12-15 kernel commits sat in `QUEUED` for hours, so the rule was "never push or submit". The user stated on 2026-12-16 that
the problem is resolved. If the user says it is active again, go back to local-only work and ship notebooks.

## What still bites (measured 2026-12-16, see `METHODOLOGY.md` section 10)
1. **Queue time is real**: GPU sessions waited 14-100 min before RUNNING (first six sessions: seconds). Poll with `kaggle kernels status`; do not sit idle: write docs/tests meanwhile.
2. **2 GPU sessions at a time, queued ones count**; **2 pending competition submissions per team**; **5 submissions per UTC day**.
3. **Order matters**: queue the submission commit runs first; evaluations share the 2 slots. Delete a queued kernel to free its slot.
4. A pushed kernel is a *commit run* (~40 s, no model server). Only `kaggle competitions submit` scores it, and a scored rerun takes hours.

Use `.agents/skills/kaggle-kernel-gpu-eval` for the workflow (`src/kaggle_ops.py submit-queue` keeps the pending slots full in priority order).
Never submit more than the user's intent allows: confirm the daily budget (`max_daily_submissions`) before a batch.
