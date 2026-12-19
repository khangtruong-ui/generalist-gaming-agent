"""Kaggle kernel operations for GGA: package a sub_XXX.ipynb as a kernel, push, poll, fetch logs/output, submit.

The Kaggle queue outage is over (AGENTS.md rule 4), so candidates can be pushed and submitted from a session.
Hard-won facts (METHODOLOGY.md section 10):

* A kernel only gets the **RTX PRO 6000** when its push metadata carries ALL of: the competition source
  (`competition_sources`), the competition docker image (`docker_image`) and `machine_shape: NvidiaRtxPro6000`.
  `machine_shape` alone, or `kaggle kernels push --accelerator NvidiaRtxPro6000` alone, silently gives **2x Tesla T4**.
  `package_kernel` always writes all three and `verify_gpu` (see kernel_eval) fails the run if the box is not Blackwell.
* A *commit* run (what `kaggle kernels push` starts) is NOT the scored run: the notebook sees RERUN=False, skips the model
  server (`FULL_COMMIT=False`) and writes a placeholder submission.parquet in ~40 s. The score comes from the competition
  rerun that `kaggle competitions submit -k ... -v N` starts afterwards.
* At most 2 GPU kernel sessions at once (`MAX_PARALLEL_GPU`): `run_jobs` is a small scheduler that respects it.

CLI:
    python3 src/kaggle_ops.py push   submissions/sub_006.ipynb [--slug S] [--eval]   # package + push, print slug
    python3 src/kaggle_ops.py status SLUG [SLUG...]
    python3 src/kaggle_ops.py fetch  SLUG --out DIR            # log + output files of the latest run
    python3 src/kaggle_ops.py submit SLUG --version N -m MSG   # competition submission of a finished commit run
    python3 src/kaggle_ops.py subs                              # our competition submissions + scores
    python3 src/kaggle_ops.py commit-submit submissions/sub_006.ipynb -m MSG   # push as gga-sub-006, wait, submit to the competition
    python3 src/kaggle_ops.py submit-queue Q.json              # priority-ordered competition submissions, fired whenever < 2 are pending
    python3 src/kaggle_ops.py pipeline ITEMS.json               # many commit+submit items, <= 2 GPU sessions alive, retries on the session limit
    python3 src/kaggle_ops.py run JOBS.json [--parallel 2]      # push + wait + fetch, <= 2 at a time
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
COMPETITION = "generalist-gaming-agent"
MAX_PARALLEL_GPU = 2   # Kaggle allows two GPU sessions at a time
GPU_DOCKER_IMAGE = (
    "gcr.io/kaggle-private-byod/python@sha256:fc720c15545eb096a510e1f085b17fc118387a007599424d953a4f327b71cacf"
)
MACHINE_SHAPE = "NvidiaRtxPro6000"

# numeric ids in metadata.kaggle.dataSources -> the slugs `kernel-metadata.json` wants (verified 2026-12-15 against the
# metadata Kaggle itself generated for the user's working kernel khangtruong1108/submission-game)
SOURCE_SLUGS: Dict[int, Dict[str, str]] = {
    20134793: {"key": "dataset_sources", "slug": "dfranzen/pennyroyal-v253"},
    20607874: {"key": "dataset_sources", "slug": "carsonrodrigues/py312-portable"},
    374134198: {"key": "kernel_sources", "slug": "ozertuu/gga-0-397-sglang-cache-builder"},  # renamed from gga-sglang-cache-builder (old slug 404s since 2026-12-18)
    1007009: {"key": "model_sources", "slug": "dfranzen/albucino-qwen3-8-flash-next-drafter/Transformers/default/1"},
    1007514: {"key": "model_sources", "slug": "dfranzen/intel-qwen3.8-flash-next-w4a16-autoround/Transformers/default/1"},
}

DONE_STATES = ("COMPLETE", "ERROR", "CANCEL")


def kaggle_username() -> str:
    cfg = Path.home() / ".kaggle" / "kaggle.json"
    return json.loads(cfg.read_text())["username"]


def _kaggle(*args: str, timeout: int = 600, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"kaggle {' '.join(args)} failed: {r.stdout[-400:]} {r.stderr[-400:]}")
    return r


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _own_sources() -> Dict[int, Dict[str, str]]:
    """Our own pinned inputs (results/own_inputs.json: {"<sourceId>": {"key": ..., "slug": ...}}), e.g. the cache-builder kernel."""
    p = REPO / "results" / "own_inputs.json"
    return {int(k): v for k, v in json.loads(p.read_text()).items()} if p.exists() else {}


def package_kernel(nb_path: str | Path, slug: str, title: str, out_dir: str | Path, *, gpu: bool = True,
                   notebook_override: Optional[dict] = None, extra_sources: Optional[Dict[str, List[str]]] = None) -> Path:
    """Write <out_dir>/{notebook, kernel-metadata.json} ready for `kaggle kernels push -p out_dir`.

    The slug must equal slugify(title) or Kaggle renames it. Sources come from the notebook's own metadata.kaggle, so a
    notebook that passes validate_submissions.py is pushed with exactly the inputs it pins.
    """
    nb = notebook_override or json.loads(Path(nb_path).read_text(encoding="utf-8"))
    meta = nb.get("metadata", {}).get("kaggle", {})
    meta_out: Dict[str, Any] = {
        "id": f"{kaggle_username()}/{slug}", "title": title, "code_file": f"{slug}.ipynb", "language": "python",
        "kernel_type": "notebook", "is_private": True, "enable_gpu": gpu, "enable_tpu": False, "enable_internet": False,
        "dataset_sources": [], "kernel_sources": [], "competition_sources": [], "model_sources": [],
    }
    for src in meta.get("dataSources", []):
        sid, typ = int(src["sourceId"]), src["sourceType"]
        if typ == "competition":
            meta_out["competition_sources"].append(COMPETITION)
        elif sid in SOURCE_SLUGS or sid in _own_sources():
            ref = SOURCE_SLUGS.get(sid) or _own_sources()[sid]
            meta_out[ref["key"]].append(ref["slug"])
        else:
            raise KeyError(f"unknown dataSource {src}: add it to SOURCE_SLUGS in src/kaggle_ops.py")
    for key, slugs in (extra_sources or {}).items():      # inputs of a run that are not part of the notebook (eval-only datasets)
        meta_out[key] += [x for x in slugs if x not in meta_out[key]]
    if gpu:   # all three are needed for the RTX PRO 6000 (see module docstring)
        if not meta_out["competition_sources"]:
            meta_out["competition_sources"].append(COMPETITION)
        meta_out["docker_image"] = GPU_DOCKER_IMAGE
        meta_out["machine_shape"] = MACHINE_SHAPE
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{slug}.ipynb").write_text(json.dumps(nb), encoding="utf-8")
    (out / "kernel-metadata.json").write_text(json.dumps(meta_out, indent=1), encoding="utf-8")
    return out


def push(folder: str | Path, timeout_s: Optional[int] = None) -> str:
    args = ["kernels", "push", "-p", str(folder)]
    if timeout_s:
        args += ["-t", str(timeout_s)]
    r = _kaggle(*args)
    text = r.stdout + r.stderr
    if "successfully pushed" not in text:
        raise RuntimeError(f"push failed: {text[-600:]}")
    m = re.search(r"Kernel version (\d+) successfully pushed", text)
    return m.group(1) if m else "?"


def status(slug: str) -> str:
    """COMPLETE | RUNNING | QUEUED | ERROR | CANCEL_ACKNOWLEDGED | ... (the enum tail, upper-cased)."""
    ref = slug if "/" in slug else f"{kaggle_username()}/{slug}"
    r = _kaggle("kernels", "status", ref)
    m = re.search(r'KernelWorkerStatus\.(\w+)', r.stdout + r.stderr)
    return m.group(1) if m else "UNKNOWN"


def wait(slug: str, poll_s: int = 45, max_s: int = 3 * 3600, log=print) -> str:
    t0, last = time.time(), None
    while time.time() - t0 < max_s:
        s = status(slug)
        if s != last:
            log(f"[{time.strftime('%H:%M:%S')}] {slug}: {s}")
            last = s
        if s.startswith(DONE_STATES):
            return s
        time.sleep(poll_s)
    return "TIMEOUT"


def fetch(slug: str, out_dir: str | Path) -> Path:
    """Download the latest run's output files + log; also write <out>/log.txt (plain text)."""
    ref = slug if "/" in slug else f"{kaggle_username()}/{slug}"
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    _kaggle("kernels", "output", ref, "-p", str(out), timeout=1800)
    for f in out.glob("*.log"):
        try:
            events = json.loads(f.read_text())
            (out / "log.txt").write_text("".join(e.get("data", "") for e in events), encoding="utf-8")
        except Exception:
            shutil.copy(f, out / "log.txt")
    return out


def submit(slug: str, version: int | str, message: str, file_name: str = "submission.parquet") -> str:
    ref = slug if "/" in slug else f"{kaggle_username()}/{slug}"
    r = _kaggle("competitions", "submit", COMPETITION, "-k", ref, "-f", file_name, "-v", str(version), "-m", message)
    text = (r.stdout + r.stderr).strip()
    if r.returncode != 0 or "Error" in text or "error" in text.split("\n")[-1]:
        raise SubmitRefused(_refusal_reason(ref, version, message) or text[-300:])
    return text


class SubmitRefused(RuntimeError):
    """The competition refused the submission (most often: the team already has 2 pending submissions)."""


def _refusal_reason(ref: str, version, message: str) -> str:
    """The CLI hides the server's reason behind '400 Bad Request'; ask the API directly for the JSON body."""
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
        api = KaggleApi()
        api.authenticate()
        api.competition_submit_code("submission.parquet", message, COMPETITION, ref, int(version))
    except Exception as e:  # the exception carries the response
        resp = getattr(e, "response", None)
        if resp is not None:
            try:
                return json.loads(resp.text)["error"]["message"]
            except Exception:
                return resp.text[:300]
        return str(e)[:300]
    return ""   # it went through on the second try: should not happen; the caller then re-checks the submissions list


def list_submissions() -> List[Dict[str, str]]:
    r = _kaggle("competitions", "submissions", COMPETITION, "-v")
    # the header is `ref,fileName,date,...` (CLI 2.x) or `fileName,date,...` (1.x): start at the header LINE, not at the word
    lines = r.stdout.splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith(("ref,fileName", "fileName,"))), None)
    text = "\n".join(lines[head:]) if head is not None else ""
    return [{k: v for k, v in row.items() if k} for row in csv.DictReader(io.StringIO(text))]


def push_with_retry(pkg: Path, tag: str, *, poll_s: int = 60, max_s: int = 6 * 3600, log=print) -> str:
    """kaggle kernels push, waiting while Kaggle says the 2-GPU-session limit is reached (queued sessions count)."""
    t0 = time.time()
    while True:
        try:
            return push(pkg)
        except RuntimeError as e:
            if "session count" not in str(e) or time.time() - t0 > max_s:
                raise
            log(f"[{tag}] GPU session limit reached, retrying in {poll_s}s")
            time.sleep(poll_s)


def commit_and_submit(nb_path: str | Path, message: str, *, slug: Optional[str] = None, do_submit: bool = True,
                      resume_version: Optional[str] = None, log=print) -> Dict[str, Any]:
    """Push a submission notebook as its own kernel `gga-sub-NNN`, wait for the (~1 min) commit run, check it wrote
    submission.parquet, then enter that kernel version in the competition (which starts the scored rerun).

    resume_version: the kernel version is already pushed (e.g. an earlier session): skip the push and only wait + submit.
    The commit run needs a GPU session slot (machine_shape RTX PRO 6000), so it counts against MAX_PARALLEL_GPU while queued.
    """
    stem = Path(nb_path).stem
    title = f"gga {stem.replace('_', ' ')}"
    slug = slug or slugify(title)
    if resume_version:
        version = str(resume_version)
    else:
        pkg = package_kernel(nb_path, slug, title, REPO / "results" / "kaggle_runs" / slug / "pkg")
        version = push_with_retry(pkg, stem, log=log)
    log(f"[{stem}] {slug} v{version}")
    final = wait(slug, poll_s=20, max_s=12 * 3600, log=lambda m: log(f"[{stem}] {m}"))
    res: Dict[str, Any] = dict(notebook=str(nb_path), slug=slug, version=version, commit_status=final, message=message)
    if final != "COMPLETE":
        return res
    out = fetch(slug, REPO / "results" / "kaggle_runs" / slug / "commit_out")
    res["has_parquet"] = (out / "submission.parquet").exists()
    if do_submit and res["has_parquet"]:
        try:
            res["submit_reply"] = submit(slug, version, message)
            res["submitted_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        except SubmitRefused as e:
            res["submit_refused"] = str(e)
        log(f"[{stem}] {res.get('submit_reply') or res.get('submit_refused')}"[:220])
    return res


def submit_pipeline(items: List[Dict[str, str]], parallel: int = MAX_PARALLEL_GPU, log=print) -> List[Dict[str, Any]]:
    """items: [{notebook, message, [resume_version]}]. Commit runs + competition submissions, <= `parallel` GPU sessions at once.
    Each result is appended to results/kaggle_runs/submissions.jsonl as soon as it exists (crash-safe)."""
    parallel = max(1, min(parallel, MAX_PARALLEL_GPU))
    out_file = REPO / "results" / "kaggle_runs" / "submissions.jsonl"
    out_file.parent.mkdir(parents=True, exist_ok=True)

    def one(it):
        r = commit_and_submit(it["notebook"], it["message"], resume_version=it.get("resume_version"),
                              do_submit=it.get("submit", True), log=log)
        with open(out_file, "a") as f:
            f.write(json.dumps(r) + "\n")
        return r

    with ThreadPoolExecutor(max_workers=parallel) as ex:
        return [f.result() for f in [ex.submit(one, it) for it in items]]


MAX_PENDING_SUBMISSIONS = 2     # the competition refuses a third while two are still being scored
MAX_DAILY_SUBMISSIONS = 5       # per UTC day (competitions_list -> max_daily_submissions)


def pending_count() -> int:
    return sum(1 for r in list_submissions() if "PENDING" in (r.get("status") or "").upper())


def submit_queue(items: List[Dict[str, Any]], poll_s: int = 180, max_s: int = 10 * 3600, log=print) -> List[Dict[str, Any]]:
    """items (priority order): [{name, slug, version, message}]. Submits the next one whenever the team has < 2 pending
    submissions, until all are in, the daily limit is hit or max_s passes. Appends every outcome to
    results/kaggle_runs/submit_queue.jsonl. Run it in the background: scored reruns take hours."""
    out_file = REPO / "results" / "kaggle_runs" / "submit_queue.jsonl"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    todo, done, t0 = list(items), [], time.time()
    while todo and time.time() - t0 < max_s:
        it = todo[0]
        try:
            st = status(it["slug"])                       # the commit run must have finished (the pipeline may still be pushing it)
            if st.startswith(("ERROR", "CANCEL")):
                rec = dict(it, ok=False, error=f"commit run {st}")
                todo.pop(0)
                done.append(rec)
                with open(out_file, "a") as f:
                    f.write(json.dumps(rec) + "\n")
                log(f"[queue] {it['name']}: skipped, commit run {st}")
                continue
            if st != "COMPLETE" or pending_count() >= MAX_PENDING_SUBMISSIONS:
                time.sleep(poll_s)
                continue
            reply = submit(it["slug"], it["version"], it["message"])
            rec = dict(it, submitted_at=time.strftime("%Y-%m-%d %H:%M:%S"), reply=reply[-200:], ok=True)
            todo.pop(0)
        except SubmitRefused as e:
            reason = str(e)
            if "pending" in reason.lower():
                time.sleep(poll_s)
                continue
            rec = dict(it, ok=False, error=reason)
            todo.pop(0)               # not retryable (daily limit, bad kernel ...): skip it, keep going
        done.append(rec)
        with open(out_file, "a") as f:
            f.write(json.dumps(rec) + "\n")
        log(f"[queue] {it['name']}: {'submitted' if rec['ok'] else 'refused: ' + rec['error']}")
    return done


# ------------------------------------------------------------------------------------------------ job scheduler
def run_job(job: Dict[str, Any], log=print) -> Dict[str, Any]:
    """job: {name, notebook, slug, title, fetch_dir, [timeout_s], [gpu], [submit_msg]} -> job + result fields.

    push -> wait -> fetch; if `submit_msg` is set and the run completed, also submit that version to the competition.
    """
    work = Path(job.get("work_dir") or REPO / "results" / "kaggle_runs" / job["slug"] / "pkg")
    nb = job.get("notebook_obj")
    package_kernel(job.get("notebook", ""), job["slug"], job["title"], work, gpu=job.get("gpu", True), notebook_override=nb,
                   extra_sources=job.get("extra_sources"))
    t0 = time.time()
    version = push_with_retry(work, job["name"], log=log)
    log(f"[{job['name']}] pushed {job['slug']} v{version}")
    final = wait(job["slug"], log=lambda m: log(f"[{job['name']}] {m}"), max_s=job.get("max_wait_s", 4 * 3600))
    out = fetch(job["slug"], job["fetch_dir"])
    res = dict(job, version=version, final_status=final, wall_s=round(time.time() - t0), fetched_to=str(out))
    res.pop("notebook_obj", None)
    if job.get("submit_msg") and final == "COMPLETE":
        res["submit_reply"] = submit(job["slug"], version, job["submit_msg"])
        log(f"[{job['name']}] submitted: {res['submit_reply'][-120:]}")
    return res


def run_jobs(jobs: List[Dict[str, Any]], parallel: int = MAX_PARALLEL_GPU, log=print) -> List[Dict[str, Any]]:
    """Run jobs with at most `parallel` GPU sessions alive at once (Kaggle allows 2)."""
    parallel = max(1, min(parallel, MAX_PARALLEL_GPU))
    with ThreadPoolExecutor(max_workers=parallel) as ex:
        futs = [ex.submit(run_job, j, log) for j in jobs]
        return [f.result() for f in futs]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("push"); p.add_argument("notebook"); p.add_argument("--slug"); p.add_argument("--title")
    p = sub.add_parser("status"); p.add_argument("slugs", nargs="+")
    p = sub.add_parser("fetch"); p.add_argument("slug"); p.add_argument("--out", required=True)
    p = sub.add_parser("submit"); p.add_argument("slug"); p.add_argument("--version", required=True); p.add_argument("-m", "--message", required=True)
    sub.add_parser("subs")
    p = sub.add_parser("commit-submit"); p.add_argument("notebook"); p.add_argument("-m", "--message", required=True); p.add_argument("--no-submit", action="store_true")
    p = sub.add_parser("submit-queue"); p.add_argument("items_json", help='[{"name": "sub_010", "slug": "gga-sub-010", "version": "1", "message": "..."}] in priority order'); p.add_argument("--poll", type=int, default=180)
    p = sub.add_parser("pipeline"); p.add_argument("items_json", help='[{"notebook": "...", "message": "...", "resume_version": "1"}, ...]')
    p = sub.add_parser("run"); p.add_argument("jobs_json"); p.add_argument("--parallel", type=int, default=MAX_PARALLEL_GPU)
    a = ap.parse_args()
    if a.cmd == "push":
        title = a.title or f"gga {Path(a.notebook).stem.replace('_', ' ')}"
        slug = a.slug or slugify(title)
        pkg = package_kernel(a.notebook, slug, title, REPO / "results" / "kaggle_runs" / slug / "pkg")
        print(f"{slug} version {push(pkg)}")
    elif a.cmd == "status":
        for s in a.slugs:
            print(s, status(s))
    elif a.cmd == "fetch":
        print(fetch(a.slug, a.out))
    elif a.cmd == "submit":
        print(submit(a.slug, a.version, a.message))
    elif a.cmd == "subs":
        for row in list_submissions():
            print(row.get("date"), row.get("status"), row.get("publicScore"), row.get("description"))
    elif a.cmd == "commit-submit":
        print(json.dumps(commit_and_submit(a.notebook, a.message, do_submit=not a.no_submit), indent=1))
    elif a.cmd == "submit-queue":
        print(json.dumps(submit_queue(json.loads(Path(a.items_json).read_text()), a.poll), indent=1))
    elif a.cmd == "pipeline":
        print(json.dumps(submit_pipeline(json.loads(Path(a.items_json).read_text())), indent=1))
    elif a.cmd == "run":
        res = run_jobs(json.loads(Path(a.jobs_json).read_text()), a.parallel)
        print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
