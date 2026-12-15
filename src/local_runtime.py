"""Run a submission notebook's *agent* cells locally, against a mock model server.

The notebook is executed cell by cell in one namespace exactly like the Kaggle kernel does, except the
cells that need Kaggle inputs or the real SGLang server (preflight, config, launch, serve, demo) are skipped
and replaced by small stubs. `/kaggle/working` is redirected to a scratch directory.

This verifies *plumbing* (no crash, actions parse, levers fire). It says nothing about decision quality: the
real Qwen3.8-Flash-Next server only runs on the RTX PRO 6000.
"""

from __future__ import annotations

import json
import os
import sys
import time
import types
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from base_notebook import LOCAL_SKIP_IDS  # noqa: E402


def stub_namespace(mock_url: str, workdir: str) -> dict:
    """Names the skipped cells (config + launch) define and the later cells use."""
    def flash_healthy(timeout: float = 2.0) -> bool:
        try:
            with urllib.request.urlopen(f"{mock_url}/health", timeout=timeout) as r:
                return r.status == 200
        except Exception:
            return False

    return {
        "__name__": "__gga_notebook__",
        "os": os,
        "sys": sys,
        "time": time,
        "Path": Path,
        "RERUN": True,
        "FULL_COMMIT": False,
        "WORKING_DIR": Path(workdir),
        "NOTEBOOK_START_TIME": time.time(),
        "FLASH_URL": mock_url,
        "SERVED_MODEL_NAME": "flashnext",
        "SERVED_MODEL_PORT": int(mock_url.rsplit(":", 1)[1]),
        "FLASH_PROC": None,
        "FLASH_ARGS": None,
        "_flash_healthy": flash_healthy,
        "show_log_tail": lambda n=6000: None,
        "launch_flash": lambda: None,
    }


def load_namespace(nb_path: str, mock_url: str, workdir: str) -> dict:
    nb = json.loads(Path(nb_path).read_text(encoding="utf-8"))
    gga_root = os.environ.get("GGA_ROOT")   # the config cell does this on Kaggle (harness dir on sys.path)
    if gga_root and gga_root not in sys.path:
        sys.path.insert(0, gga_root)
    # cells run inside a real, registered module (the kernel's __main__): @dataclass and pickling look it up
    module = types.ModuleType("__gga_notebook__")
    sys.modules["__gga_notebook__"] = module
    ns = module.__dict__
    ns.update(stub_namespace(mock_url, workdir))
    Path(workdir).mkdir(parents=True, exist_ok=True)
    for cell in nb["cells"]:
        if cell["cell_type"] != "code" or cell.get("id") in LOCAL_SKIP_IDS:
            continue
        src = "".join(cell["source"]).replace("/kaggle/working", workdir)
        exec(compile(src, f"<{cell.get('id')}>", "exec"), ns)
    if "Agent" not in ns:
        raise RuntimeError(f"{nb_path}: no Agent defined after running the notebook cells")
    return ns


def write_agent_file(nb_path: str, out_path: str, mock_url: str, workdir: str) -> Path:
    """An agent.py for `python -m gga.runner --agent` that builds the notebook's Agent in-process."""
    src_dir = str(Path(__file__).parent.resolve())
    text = (
        "import sys\n"
        f"sys.path.insert(0, {src_dir!r})\n"
        "from local_runtime import load_namespace\n"
        f"_ns = load_namespace({str(Path(nb_path).resolve())!r}, {mock_url!r}, {workdir!r})\n"
        "Agent = _ns['Agent']\n"
    )
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p
