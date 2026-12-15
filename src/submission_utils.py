"""Utilities for generating multi-candidate Kaggle submission notebooks (sub_{00i}.ipynb)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

GGA_COMPETITION_ID = 165501
DEFAULT_DOCKER_IMAGE_VERSION_ID = 31499
DEFAULT_ACCELERATOR = "nvidiaRtxPro6000"
SUB_PATTERN = re.compile(r"^sub_(\d{3})\.ipynb$")


def next_submission_index(submissions_dir: str | Path = "submissions") -> int:
    """Return the next unused 1-based integer index for sub_{00i}.ipynb."""
    sub_dir = Path(submissions_dir)
    if not sub_dir.exists():
        return 1
    max_idx = 0
    for entry in sub_dir.iterdir():
        m = SUB_PATTERN.match(entry.name)
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def format_submission_name(index: int) -> str:
    """Format a 1-based index into sub_{00i}.ipynb (3-digit zero-padded)."""
    if index < 1:
        raise ValueError(f"Submission index must be >= 1, got {index}")
    return f"sub_{index:03d}.ipynb"


def next_submission_paths(
    count: int,
    submissions_dir: str | Path = "submissions",
) -> List[Path]:
    """Allocate `count` non-colliding sequential sub_{00i}.ipynb paths."""
    if count < 1:
        raise ValueError(f"count must be >= 1, got {count}")
    sub_dir = Path(submissions_dir)
    start = next_submission_index(sub_dir)
    return [sub_dir / format_submission_name(start + offset) for offset in range(count)]


def build_kaggle_metadata(
    data_sources: Sequence[Dict[str, Any]],
    accelerator: str = DEFAULT_ACCELERATOR,
    docker_image_version_id: int = DEFAULT_DOCKER_IMAGE_VERSION_ID,
    is_internet_enabled: bool = False,
) -> Dict[str, Any]:
    """Build complete metadata.kaggle block with competition 165501 pinned."""
    normalized: List[Dict[str, Any]] = [dict(src) for src in data_sources]
    has_comp = any(
        src.get("sourceType") == "competition" and int(src.get("sourceId", -1)) == GGA_COMPETITION_ID
        for src in normalized
    )
    if not has_comp:
        normalized.insert(0, {"sourceType": "competition", "sourceId": GGA_COMPETITION_ID})

    # Kaggle sets isGpuEnabled=False when accelerator is nvidiaRtxPro6000 in .ipynb metadata.
    is_gpu_enabled = accelerator != "nvidiaRtxPro6000"
    return {
        "accelerator": accelerator,
        "dataSources": normalized,
        "dockerImageVersionId": docker_image_version_id,
        "isInternetEnabled": is_internet_enabled,
        "language": "python",
        "sourceType": "notebook",
        "isGpuEnabled": is_gpu_enabled,
    }


def make_preflight_cell(
    required_globs: Sequence[str],
    cell_id: str = "gga-preflight",
) -> nbformat.NotebookNode:
    """Create a strict pre-flight code cell that raises RuntimeError on missing /kaggle/input sources."""
    patterns_literal = json.dumps(list(required_globs), indent=4)
    src = (
        "from pathlib import Path\n\n"
        "INPUT_ROOT = Path('/kaggle/input')\n"
        f"REQUIRED_GLOBS = {patterns_literal}\n\n"
        "missing = []\n"
        "resolved = {}\n"
        "for pattern in REQUIRED_GLOBS:\n"
        "    hits = sorted(str(p) for p in INPUT_ROOT.rglob(pattern))\n"
        "    if not hits:\n"
        "        missing.append(pattern)\n"
        "    else:\n"
        "        resolved[pattern] = hits[0]\n\n"
        "if missing:\n"
        "    raise RuntimeError(f'[preflight] Missing required Kaggle inputs under /kaggle/input: {missing}')\n"
        "print(f'[preflight] {len(resolved)}/{len(REQUIRED_GLOBS)} required inputs verified')\n"
    )
    cell = new_code_cell(source=src)
    cell["id"] = cell_id
    return cell


def write_submission_notebook(
    out_path: str | Path,
    cells: Sequence[nbformat.NotebookNode],
    data_sources: Sequence[Dict[str, Any]],
    accelerator: str = DEFAULT_ACCELERATOR,
    docker_image_version_id: int = DEFAULT_DOCKER_IMAGE_VERSION_ID,
    extra_metadata: Optional[Dict[str, Any]] = None,
    overwrite: bool = False,
) -> Path:
    """Assemble and write a validated nbformat v4 Kaggle submission notebook."""
    target = Path(out_path)
    if target.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing submission notebook: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)

    metadata: Dict[str, Any] = {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3",
        },
        "language_info": {
            "name": "python",
            "version": "3.13.15",
        },
        "kaggle": build_kaggle_metadata(
            data_sources=data_sources,
            accelerator=accelerator,
            docker_image_version_id=docker_image_version_id,
        ),
    }
    if extra_metadata:
        metadata.update(extra_metadata)

    nb = new_notebook(cells=list(cells), metadata=metadata)
    nbformat.validate(nb)
    with open(target, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)
    return target


def record_submission_ledger(
    entry: Dict[str, Any],
    ledger_path: str | Path = "results/submissions_ledger.json",
) -> Dict[str, Any]:
    """Append or update an entry in results/submissions_ledger.json keyed by `file`."""
    path = Path(ledger_path)
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = {
            "competition": "generalist-gaming-agent",
            "competition_id": GGA_COMPETITION_ID,
            "accelerator": DEFAULT_ACCELERATOR,
            "submissions": [],
        }

    subs = data.setdefault("submissions", [])
    file_key = entry.get("file")
    replaced = False
    if file_key is not None:
        for i, existing in enumerate(subs):
            if existing.get("file") == file_key:
                subs[i] = entry
                replaced = True
                break
    if not replaced:
        subs.append(entry)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


__all__ = [
    "DEFAULT_ACCELERATOR",
    "DEFAULT_DOCKER_IMAGE_VERSION_ID",
    "GGA_COMPETITION_ID",
    "build_kaggle_metadata",
    "format_submission_name",
    "make_preflight_cell",
    "new_code_cell",
    "new_markdown_cell",
    "next_submission_index",
    "next_submission_paths",
    "record_submission_ledger",
    "write_submission_notebook",
]
