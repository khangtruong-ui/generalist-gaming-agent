"""The packaged notebook is the modules, in the cell order a kernel runs them; flags land in the flags cell; the eval harness can still swap cells."""
import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
pytest.importorskip("nbformat")
import package_agent as pk  # noqa: E402
from candidates import CANDIDATES  # noqa: E402
from submission_utils import write_submission_notebook  # noqa: E402
import inputs  # noqa: E402


def build(tmp_path, key="b2-fixed-all-levers", cache="upstream"):
    p = tmp_path / f"sub_{key.replace('-', '_')}.ipynb"
    write_submission_notebook(p, pk.build_notebook(CANDIDATES[key], p.name), inputs.data_sources(cache))
    return p, json.loads(p.read_text())


def test_cells_ids_and_order(tmp_path):
    p, nb = build(tmp_path)
    ids = [c["id"] for c in nb["cells"]]
    assert ids[:3] == ["gga-intro", "gga-preflight", "gga-config"]
    for must in ("gga-flags", "gga-launch", "gga-backend", "gga-agent-core", "gga-agent-start", "gga-serve", "gga-demo"):
        assert must in ids
    assert ids.index("gga-flags") < ids.index("gga-launch") < ids.index("gga-backend") < ids.index("gga-agent-core") < ids.index("gga-serve") < ids.index("gga-demo")
    assert len(ids) == len(set(ids))
    flags = "".join(next(c for c in nb["cells"] if c["id"] == "gga-flags")["source"])
    assert "'probe': True" in flags and "'chunk': 2048" in flags


def test_metadata_pins_and_guards(tmp_path):
    p, nb = build(tmp_path)
    k = nb["metadata"]["kaggle"]
    assert k["accelerator"] == "nvidiaRtxPro6000" and k["isInternetEnabled"] is False
    assert {"sourceType": "competition", "sourceId": 165501} in k["dataSources"]
    pre = "".join(next(c for c in nb["cells"] if c["id"] == "gga-preflight")["source"])
    assert "sgl-intel-prebuilt.tar*" in pre and "RuntimeError" in pre
    serve = "".join(next(c for c in nb["cells"] if c["id"] == "gga-serve")["source"])
    assert "GGAInferenceServer().run()" in serve and "/kaggle/working/agent.py" in serve
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            compile("".join(c["source"]), c["id"], "exec")


def test_no_sample_game_names_in_agent_code():
    banned = ("asteroid_capitalist", "blarglike", "cavebots", "off_line", "asteroid-capitalist")
    for f in list((SRC / "agent").glob("*.py")) + list((SRC / "agent" / "o1").glob("*.py")):
        text = f.read_text(encoding="utf-8")
        hits = [b for b in banned if b in text]
        assert not hits, (f.name, hits)


def test_packaged_notebook_runs_in_the_mock_runtime(tmp_path, monkeypatch):
    import os
    monkeypatch.setenv("GGA_ROOT", str(Path.home() / "gga-kit-min" / "gga"))
    from local_runtime import load_namespace
    p, nb = build(tmp_path, "b2-fixed")
    ns = load_namespace(str(p), "http://127.0.0.1:8099", str(tmp_path / "wd"))
    a = ns["Agent"]()
    assert a.gemma.__class__.__name__ == "QwenAgent" and ns["FLAGS"]["fix_turn_lockup"] is True
    ns2 = load_namespace(str(build(tmp_path, "b2-fixed-all-levers")[0]), "http://127.0.0.1:8099", str(tmp_path / "wd2"))
    assert ns2["FLAGS"]["probe"] and ns2["FLAGS"]["chunk"] == 2048


def test_eval_notebook_swaps_cells_and_adds_overlay(tmp_path):
    import kernel_eval as ke
    p, _ = build(tmp_path, "b2-fixed")
    nb = ke.build_eval_notebook(p, ke.EXTRA_GAMES + ke.SAMPLE_GAMES[:1], 1.0)
    ids = [c["id"] for c in nb["cells"]]
    assert "gga-serve" not in ids and "gga-kernel-eval" in ids and ids.index("gga-overlay") == ids.index("gga-config") + 1
    cfg = "".join(next(c for c in nb["cells"] if c["id"] == "gga-config")["source"])
    assert "FULL_COMMIT = True" in cfg
    ov = "".join(next(c for c in nb["cells"] if c["id"] == "gga-overlay")["source"])
    compile(ov, "overlay", "exec")
    ev = "".join(next(c for c in nb["cells"] if c["id"] == "gga-kernel-eval")["source"])
    assert "'dodge_rain'" in ev and "EVAL_MINUTES = 1.0" in ev
    nb2 = ke.build_eval_notebook(p, ke.SAMPLE_GAMES, 1.0)
    assert "gga-overlay" not in [c["id"] for c in nb2["cells"]]


def test_cache_builder_notebook(tmp_path):
    nb = pk.cache_builder_notebook()
    ids = [c["id"] for c in nb]
    assert ids[-1] == "gga-cache-builder" and "gga-launch" in ids and "gga-agent-core" not in ids
    cfg = next(c for c in nb if c["id"] == "gga-config")["source"]
    assert "FULL_COMMIT = True" in cfg
    pre = next(c for c in nb if c["id"] == "gga-preflight")["source"]
    assert "sgl-intel-prebuilt" not in pre                      # it produces that file
    for c in nb:
        if c["cell_type"] == "code":
            compile(c["source"], c["id"], "exec")


def test_own_cache_requires_registration(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, "OWN_INPUTS", tmp_path / "none.json")
    with pytest.raises(RuntimeError):
        inputs.data_sources("own")
    (tmp_path / "o.json").write_text(json.dumps({"777": {"key": "kernel_sources", "slug": inputs.OWN_CACHE_SLUG}}))
    monkeypatch.setattr(inputs, "OWN_INPUTS", tmp_path / "o.json")
    assert {"sourceType": "kernelVersion", "sourceId": 777} in inputs.data_sources("own")
