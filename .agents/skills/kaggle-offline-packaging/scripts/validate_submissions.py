#!/usr/bin/env python3
"""Validate GGA multi-candidate Kaggle submission notebooks (submissions/sub_{00i}.ipynb)."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

import nbformat

KAGGLE_MAX_BYTES = 1_048_576
GGA_COMPETITION_ID = 165501
SUB_NAME_RE = re.compile(r"^sub_\d{3}\.ipynb$")
FORBIDDEN_LITERALS = ("/workspace/", "/root/", "/home/dev/", "/dev/shm/")


def _collect_notebooks(targets: List[Path]) -> List[Path]:
    found: List[Path] = []
    for target in targets:
        if target.is_dir():
            found.extend(sorted(target.glob("*.ipynb")))
        else:
            found.append(target)
    return found


def validate_notebook(nb_path: Path, allow_any_name: bool = False) -> Dict[str, Any]:
    """Run static schema, metadata, pre-flight, and GGA contract checks on one notebook."""
    errors: List[str] = []
    if not nb_path.is_file():
        return {"notebook": str(nb_path), "passed": False, "errors": ["File does not exist"]}

    if not allow_any_name and not SUB_NAME_RE.match(nb_path.name):
        errors.append(f"Filename '{nb_path.name}' does not match sub_{{00i}}.ipynb (e.g. sub_001.ipynb)")

    raw_bytes = nb_path.stat().st_size
    if raw_bytes >= KAGGLE_MAX_BYTES:
        errors.append(f"Notebook size {raw_bytes} >= Kaggle 1 MiB limit ({KAGGLE_MAX_BYTES})")

    nb = nbformat.read(nb_path, as_version=4)
    nbformat.validate(nb)

    kmeta = nb.get("metadata", {}).get("kaggle", {})
    if not kmeta:
        errors.append("Missing metadata.kaggle block")
    else:
        if kmeta.get("isInternetEnabled") is not False:
            errors.append("metadata.kaggle.isInternetEnabled must be false")
        if not kmeta.get("accelerator") and not kmeta.get("isGpuEnabled"):
            errors.append("metadata.kaggle must specify an accelerator (e.g. nvidiaRtxPro6000) or isGpuEnabled")
        data_sources = kmeta.get("dataSources", [])
        has_comp = any(
            isinstance(ds, dict)
            and ds.get("sourceType") == "competition"
            and int(ds.get("sourceId", -1)) == GGA_COMPETITION_ID
            for ds in data_sources
        )
        if not has_comp:
            errors.append(f"metadata.kaggle.dataSources missing competition {GGA_COMPETITION_ID}")
    data_sources_count = len(kmeta.get("dataSources", [])) if isinstance(kmeta, dict) else 0

    code_cells = 0
    has_preflight = False
    has_gga_server = False
    has_agent_py = False
    forbidden_hits: List[tuple[int, str]] = []

    for idx, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        code_cells += 1
        src = cell.source
        try:
            ast.parse(src)
        except SyntaxError as exc:
            errors.append(f"Cell {idx} syntax error: {exc}")

        if (cell.get("id") == "gga-preflight" or "/kaggle/input" in src) and "raise RuntimeError" in src:
            has_preflight = True
        if "GGAInferenceServer" in src:
            has_gga_server = True
        if "agent.py" in src:
            has_agent_py = True
        for bad in FORBIDDEN_LITERALS:
            if bad in src:
                forbidden_hits.append((idx, bad))

    if not has_preflight:
        errors.append("Missing strict pre-flight cell (raising RuntimeError on missing /kaggle/input)")
    if not has_gga_server:
        errors.append("Missing GGAInferenceServer invocation")
    if not has_agent_py:
        errors.append("Missing /kaggle/working/agent.py export")
    if forbidden_hits:
        errors.append(f"Forbidden local path literals found: {forbidden_hits}")

    return {
        "notebook": str(nb_path),
        "bytes": raw_bytes,
        "under_1mb": raw_bytes < KAGGLE_MAX_BYTES,
        "code_cells": code_cells,
        "data_sources": data_sources_count,
        "accelerator": kmeta.get("accelerator") if isinstance(kmeta, dict) else None,
        "has_preflight": has_preflight,
        "has_gga_server": has_gga_server,
        "has_agent_py": has_agent_py,
        "forbidden_hits": forbidden_hits,
        "passed": len(errors) == 0,
        "errors": errors,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Validate GGA sub_{00i}.ipynb submission notebooks.")
    ap.add_argument("targets", nargs="+", type=Path, help="Notebook paths or directories (e.g. submissions/).")
    ap.add_argument("--allow-any-name", action="store_true", help="Skip sub_{00i}.ipynb filename check.")
    args = ap.parse_args()

    notebooks = _collect_notebooks(args.targets)
    if not notebooks:
        print("No .ipynb files found to validate.", file=sys.stderr)
        raise SystemExit(1)

    reports = [validate_notebook(nb, allow_any_name=args.allow_any_name) for nb in notebooks]
    all_passed = all(r["passed"] for r in reports)
    print(json.dumps({"all_passed": all_passed, "count": len(reports), "reports": reports}, indent=2))
    if not all_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
