"""Pinned Kaggle inputs of every agent notebook (one place; package_agent.py and kaggle_ops.py read it).

The SGLang prebuilt cache (`sgl-intel-prebuilt.tar*`, ~5 min of startup) comes from a *kernel output*. Upstream's builder
(ozertuu/gga-0-397-sglang-cache-builder) was renamed/cancelled once already (2026-12-18), so the preferred source is our own
builder (src/agent/cache_builder.py, `python3 src/package_agent.py cache-builder --push`). Its version id is stored in
results/own_inputs.json once it has run; until then `cache='upstream'` is used.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
COMPETITION_ID = 165501
OWN_INPUTS = REPO / "results" / "own_inputs.json"          # {"<kernelVersion id>": {"key": "kernel_sources", "slug": "user/slug"}}
OWN_CACHE_SLUG = "khangtruong1108/gga-sglang-cache-builder"

PENNYROYAL = {"sourceType": "datasetVersion", "sourceId": 20134793, "datasetId": 12273106}   # dfranzen/pennyroyal-v253
PY312 = {"sourceType": "datasetVersion", "sourceId": 20607874, "datasetId": 12523104}        # carsonrodrigues/py312-portable
UPSTREAM_CACHE = {"sourceType": "kernelVersion", "sourceId": 374134198}                      # ozertuu/gga-0-397-sglang-cache-builder
DRAFTER = {"sourceType": "modelInstanceVersion", "sourceId": 1007009}                        # dfranzen/albucino-qwen3-8-flash-next-drafter
MODEL = {"sourceType": "modelInstanceVersion", "sourceId": 1007514}                          # dfranzen/intel-qwen3.8-flash-next-w4a16-autoround

# every pattern is resolved with Path('/kaggle/input').rglob(pattern); one miss -> RuntimeError (gga-preflight)
BASE_GLOBS = [
    "gga/protocol.py",                                         # competition kit
    "kit/wheels",                                              # Playwright wheels + Chromium
    "requirements.lock",                                       # dfranzen/pennyroyal-v253
    "py312-portable",                                          # carsonrodrigues/py312-portable (dir)
    "*flash-next-w4a16*/**/model.safetensors.index.json",      # main weights
    "*flash-next-drafter*/**/model.safetensors.index.json",    # MTP drafter
]
CACHE_GLOB = "sgl-intel-prebuilt.tar*"


def own_cache_source() -> dict | None:
    """Our cache-builder kernelVersion pin, or None until it has run once."""
    if not OWN_INPUTS.exists():
        return None
    for sid, ref in json.loads(OWN_INPUTS.read_text()).items():
        if ref.get("slug") == OWN_CACHE_SLUG:
            return {"sourceType": "kernelVersion", "sourceId": int(sid)}
    return None


def data_sources(cache: str = "upstream", *, with_cache: bool = True) -> list[dict]:
    srcs = [{"sourceType": "competition", "sourceId": COMPETITION_ID}, dict(PENNYROYAL), dict(PY312)]
    if with_cache:
        if cache == "own":
            own = own_cache_source()
            if own is None:
                raise RuntimeError("no own cache yet: run `python3 src/package_agent.py cache-builder --push`, wait for it to "
                                   "complete, then `python3 src/package_agent.py register-cache <version id>`")
            srcs.append(own)
        elif cache == "upstream":
            srcs.append(dict(UPSTREAM_CACHE))
        else:
            raise ValueError(cache)
    srcs += [dict(DRAFTER), dict(MODEL)]
    return srcs


def required_globs(*, with_cache: bool = True) -> list[str]:
    return BASE_GLOBS[:4] + ([CACHE_GLOB] if with_cache else []) + BASE_GLOBS[4:]
