#!/usr/bin/env python3
"""Pull and forensically audit one or two GGA Kaggle notebooks (read-only)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List


SAMPLE_GAMES = ("asteroid_capitalist", "blarglike", "cavebots", "off_line")


def _kaggle_auth() -> str:
    kj = Path.home() / ".kaggle" / "kaggle.json"
    creds = json.loads(kj.read_text(encoding="utf-8"))
    return base64.b64encode(f"{creds['username']}:{creds['key']}".encode()).decode()


def _get_json(url: str, auth: str) -> dict:
    req = urllib.request.Request(
        url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def audit_slug(slug: str, auth: str) -> Dict[str, Any]:
    owner, kernel = slug.split("/", 1)
    pulled = _get_json(
        f"https://www.kaggle.com/api/v1/kernels/pull?userName={owner}&kernelSlug={kernel}",
        auth,
    )
    meta = pulled.get("metadata", {})
    nb = json.loads(pulled["blob"]["source"])
    nb_kmeta = nb.get("metadata", {}).get("kaggle", {})

    cells_info: List[Dict[str, Any]] = []
    code_blocks: List[str] = []
    for idx, c in enumerate(nb.get("cells", [])):
        src = "".join(c.get("source", []))
        if c.get("cell_type") == "code":
            code_blocks.append(src)
        cells_info.append(
            {
                "idx": idx,
                "id": c.get("id"),
                "type": c.get("cell_type"),
                "hash12": hashlib.sha256(src.encode("utf-8")).hexdigest()[:12],
                "chars": len(src),
                "head": src.strip().splitlines()[0][:100] if src.strip() else "",
            }
        )

    code_blob = "\n".join(code_blocks)
    # Check if sample game names appear outside cells guarded by KAGGLE_IS_COMPETITION_RERUN.
    unguarded_sample_refs = []
    for idx, src in enumerate(code_blocks):
        if "KAGGLE_IS_COMPETITION_RERUN" in src:
            continue
        hits = [g for g in SAMPLE_GAMES if g in src]
        if hits:
            unguarded_sample_refs.append({"code_cell": idx, "games": hits})

    flags = {
        "has_gga_server": "GGAInferenceServer" in code_blob,
        "writes_agent_py": "agent.py" in code_blob,
        "has_rerun_guard": "KAGGLE_IS_COMPETITION_RERUN" in code_blob,
        "calls_remove_dispatch": "remove_dispatch" in code_blob,
        "uses_vllm_or_sglang": bool(re.search(r"\b(vllm|sglang|llama_cpp|llama-server)\b", code_blob, re.I)),
        "unguarded_sample_game_refs": unguarded_sample_refs,
    }

    log_warnings: List[str] = []
    try:
        out = _get_json(
            f"https://www.kaggle.com/api/v1/kernels/output?userName={owner}&kernelSlug={kernel}",
            auth,
        )
        log_str = out.get("log", "")
        if log_str:
            for ev in json.loads(log_str):
                for line in ev.get("data", "").splitlines():
                    low = line.lower()
                    if any(w in low for w in ("error", "traceback", "failed", "timeout", "refused", "oom")):
                        log_warnings.append(line.strip()[:180])
    except Exception as exc:
        log_warnings.append(f"Could not fetch execution log: {exc}")

    return {
        "slug": slug,
        "title": meta.get("title"),
        "accelerator": nb_kmeta.get("accelerator") or meta.get("machineShape"),
        "docker_image_version_id": nb_kmeta.get("dockerImageVersionId"),
        "pinned_data_sources": nb_kmeta.get("dataSources", []),
        "dataset_sources": meta.get("datasetDataSources", []),
        "kernel_sources": meta.get("kernelDataSources", []),
        "model_sources": meta.get("modelDataSources", []),
        "n_cells": len(cells_info),
        "static_flags": flags,
        "cells": cells_info,
        "log_warnings": log_warnings[:30],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Forensic read-only audit of GGA Kaggle notebooks.")
    ap.add_argument("--slug", required=True, help="owner/kernel-slug")
    ap.add_argument("--compare-slug", default=None, help="optional second owner/kernel-slug")
    ap.add_argument("--out", type=Path, default=None, help="optional output JSON path")
    args = ap.parse_args()

    auth = _kaggle_auth()
    report: Dict[str, Any] = {"primary": audit_slug(args.slug, auth)}
    if args.compare_slug:
        report["compare"] = audit_slug(args.compare_slug, auth)

    text = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
