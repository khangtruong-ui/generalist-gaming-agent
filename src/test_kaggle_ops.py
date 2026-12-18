"""Offline tests of src/kaggle_ops.py (no network, no kaggle CLI):   python3 src/test_kaggle_ops.py"""
import json, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kaggle_ops as ko
import kernel_eval

REPO = Path(__file__).resolve().parent.parent


def test_slugify():
    assert ko.slugify("gga sub 006") == "gga-sub-006" and ko.slugify("gga eval 001 10m") == "gga-eval-001-10m"


def test_package_kernel_has_the_three_gpu_settings_and_all_sources():
    d = Path(tempfile.mkdtemp())
    ko.kaggle_username = lambda: "someone"
    pkg = ko.package_kernel(REPO / "submissions" / "sub_006.ipynb", "gga-sub-006", "gga sub 006", d)
    m = json.loads((pkg / "kernel-metadata.json").read_text())
    assert m["id"] == "someone/gga-sub-006" and m["machine_shape"] == "NvidiaRtxPro6000" and m["docker_image"] == ko.GPU_DOCKER_IMAGE
    assert m["competition_sources"] == ["generalist-gaming-agent"] and m["enable_gpu"] is True and m["enable_internet"] is False
    assert sorted(m["dataset_sources"]) == ["carsonrodrigues/py312-portable", "dfranzen/pennyroyal-v253"]
    assert m["kernel_sources"] == ["ozertuu/gga-0-397-sglang-cache-builder"] and len(m["model_sources"]) == 2
    assert all(s.endswith("/Transformers/default/1") for s in m["model_sources"])
    assert (pkg / "gga-sub-006.ipynb").exists()


def test_unknown_source_fails_loudly():
    nb = {"metadata": {"kaggle": {"dataSources": [{"sourceType": "datasetVersion", "sourceId": 1}]}}, "cells": []}
    try:
        ko.package_kernel("", "x-slug", "x slug", tempfile.mkdtemp(), notebook_override=nb)
    except KeyError:
        return
    raise AssertionError("an unmapped dataSource must raise")


def test_eval_notebook_enables_full_commit_and_replaces_serve_and_demo():
    nb = kernel_eval.build_eval_notebook(REPO / "submissions" / "sub_001.ipynb", ["off_line"], 1.5)
    ids = [c.get("id") for c in nb["cells"]]
    assert "gga-serve" not in ids and "gga-demo" not in ids and ids.index("gga-kernel-eval") > ids.index("gga-agent-start"), ids
    cfg = "".join(next(c for c in nb["cells"] if c.get("id") == "gga-config")["source"])
    assert "FULL_COMMIT = True" in cfg and "FULL_COMMIT = False" not in cfg
    ev = "".join(next(c for c in nb["cells"] if c.get("id") == "gga-kernel-eval")["source"])
    assert "EVAL_GAMES = ['off_line']" in ev and "EVAL_MINUTES = 1.5 " in ev
    compile(ev, "eval", "exec")                      # parses


def test_submit_queue_order_pending_limit_and_refusals():
    calls, pend = [], iter([2, 2, 1, 1, 0, 0])
    ko.status = lambda slug: "COMPLETE"
    ko.pending_count = lambda: next(pend)
    def fake_submit(slug, version, message):
        calls.append(slug)
        if slug == "b":
            raise ko.SubmitRefused("Daily submission limit reached")
        return "Successfully submitted"
    ko.submit = fake_submit
    ko.REPO = Path(tempfile.mkdtemp())
    items = [{"name": n, "slug": n, "version": "1", "message": n} for n in ("a", "b", "c")]
    t = time.time()
    done = ko.submit_queue(items, poll_s=0, max_s=30, log=lambda *_: None)
    assert calls == ["a", "b", "c"], calls            # priority order kept; a refusal skips that one only
    assert [d["ok"] for d in done] == [True, False, True] and "Daily" in done[1]["error"]
    assert time.time() - t < 5


def test_list_submissions_parses_both_cli_header_styles():
    class R:
        def __init__(self, out): self.stdout = out
    new = "ref,fileName,date,description,status,publicScore,privateScore\n1,submission.parquet,2026-12-16 22:52:02,,SubmissionStatus.PENDING,,\n2,submission.parquet,2026-12-16 16:28:04,Submission 007,SubmissionStatus.COMPLETE,0.147,\n"
    old = "fileName,date,description,status,publicScore,privateScore\nsubmission.parquet,2026-12-16 22:52:02,,SubmissionStatus.PENDING,,\n"
    saved = ko._kaggle
    try:
        ko._kaggle = lambda *a, **k: R(new)
        rows = ko.list_submissions()
        assert len(rows) == 2 and rows[0]["status"].endswith("PENDING") and rows[1]["publicScore"] == "0.147" and rows[1]["description"] == "Submission 007", rows
        assert ko.pending_count() == 1
        ko._kaggle = lambda *a, **k: R(old)
        assert ko.list_submissions()[0]["status"].endswith("PENDING")
    finally:
        ko._kaggle = saved


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_")):
        try:
            fn(); print("PASS", name)
        except Exception as e:
            failed += 1; print("FAIL", name, repr(e))
    print("ALL PASSED" if not failed else f"{failed} FAILED")
    raise SystemExit(1 if failed else 0)
