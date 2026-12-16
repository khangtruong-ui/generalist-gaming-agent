"""Local smoke test of the in-kernel eval cell (src/kernel_eval_cell.py) against the mock model server (CPU only).

    GGA_ROOT=<kit root> DISPLAY=:99 PLAYWRIGHT_BROWSERS_PATH=/tmp/browsers python3 src/test_kernel_eval.py [sub.ipynb] [game] [minutes]

Builds the eval notebook, runs every cell except preflight/config/launch/serve in a registered module with the stubs of
src/local_runtime.py, and checks that eval/summary.json is complete. Catches typos before a ~10 min Kaggle startup does.
"""
import json, os, subprocess, sys, tempfile, time, types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kernel_eval, local_runtime
from base_notebook import LOCAL_SKIP_IDS

sub = sys.argv[1] if len(sys.argv) > 1 else "submissions/sub_001.ipynb"
game = sys.argv[2] if len(sys.argv) > 2 else "off_line"
minutes = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
port = 8031
work = tempfile.mkdtemp(prefix="kev_")
srv = subprocess.Popen([sys.executable, str(Path(__file__).parent / "mock_model_server.py"), "--port", str(port)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    from local_eval import wait_health
    assert wait_health(f"http://127.0.0.1:{port}"), "mock server did not start"
    nb = kernel_eval.build_eval_notebook(sub, [game], minutes)
    os.environ["GGA_EVAL_ANY_GPU"] = "1"
    if os.environ.get("GGA_ROOT") and os.environ["GGA_ROOT"] not in sys.path:
        sys.path.insert(0, os.environ["GGA_ROOT"])
    module = types.ModuleType("__gga_notebook__"); sys.modules["__gga_notebook__"] = module
    ns = module.__dict__
    ns.update(local_runtime.stub_namespace(f"http://127.0.0.1:{port}", work))
    ns.update(chromium=types.SimpleNamespace(wait=lambda: 0), SERVE_AT_S=60.0)
    for cell in nb["cells"]:
        if cell["cell_type"] != "code" or cell.get("id") in LOCAL_SKIP_IDS:
            continue
        src = "".join(cell["source"]).replace("/kaggle/working", work)
        exec(compile(src, f"<{cell.get('id')}>", "exec"), ns)
    summ = json.loads((Path(work) / "eval" / "summary.json").read_text())
    g = summ["games"][0]
    assert not g.get("error"), g
    assert g["turns"] > 3 and g["thought_s"]["median"] is not None, g
    assert (Path(work) / "eval" / "gpu.csv").exists() and (Path(work) / "eval" / game / "shots").exists()
    print("OK", json.dumps({k: g[k] for k in ("turns", "thought_s", "refused", "stuck_frac", "modes")}), "work:", work)
finally:
    srv.terminate()
