"""Exec the agent modules into one namespace, as the notebook does, for unit tests and mock-model runs.

    ns = load_agent(workdir, flags={'fix_turn_lockup': False})   # config / launch / serve are replaced by stubs
    agent = ns['QwenAgent']()

Needs the competition's `gga` package on sys.path (GGA_ROOT; the 100 KB mini kit is enough).
"""
from __future__ import annotations

import os
import sys
import time
import types
from pathlib import Path

from .manifest import AGENT, O1_FILES, SETUP, SKIP_LOCAL, TAIL

HERE = Path(__file__).parent


def stub_namespace(workdir: str, mock_url: str = "http://127.0.0.1:8099") -> dict:
    def flash_healthy(timeout: float = 2.0) -> bool:
        return False

    return {
        "__name__": "__gga_notebook__", "os": os, "sys": sys, "time": time, "Path": Path,
        "RERUN": True, "FULL_COMMIT": False, "WORKING_DIR": Path(workdir), "NOTEBOOK_START_TIME": time.time(),
        "FLASH_URL": mock_url, "SERVED_MODEL_NAME": "flashnext", "SERVED_MODEL_PORT": 8099,
        "FLASH_PROC": None, "FLASH_ARGS": None, "_flash_healthy": flash_healthy,
        "show_log_tail": lambda n=6000: None, "launch_flash": lambda: None,
    }


def load_agent(workdir: str, flags: dict | None = None, *, with_o1: bool = True, upto: str | None = None) -> dict:
    gga_root = os.environ.get("GGA_ROOT") or str(Path.home() / "gga-kit-min" / "gga")
    if gga_root not in sys.path:
        sys.path.insert(0, gga_root)
    Path(workdir).mkdir(parents=True, exist_ok=True)
    module = types.ModuleType("__gga_notebook__")
    sys.modules["__gga_notebook__"] = module
    ns = module.__dict__
    ns.update(stub_namespace(workdir))
    if flags:
        ns["AGENT_FLAGS"] = dict(flags)
    if with_o1:
        o1 = Path(workdir) / "o1"
        o1.mkdir(parents=True, exist_ok=True)
        for name in O1_FILES:
            (o1 / name).write_text((HERE / "o1" / name).read_text(encoding="utf-8"), encoding="utf-8")
        sys.path.insert(0, str(o1))
    cells = [c for c in SETUP if c[0] in ("gga-flags", "gga-backend")] + AGENT
    if with_o1:
        cells += [c for c in TAIL if c[0] not in SKIP_LOCAL]
    for cid, fname in cells:
        if cid in SKIP_LOCAL:
            continue
        src = (HERE / fname).read_text(encoding="utf-8").replace("/kaggle/working", workdir)
        exec(compile(src, f"<{cid}>", "exec"), ns)
        if upto == cid:
            break
    return ns
