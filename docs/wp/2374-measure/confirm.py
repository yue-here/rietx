"""Confirming pass: rerun each surviving fault against every fast test in the test FILES
that hold its covering tests (plus files a judge named), not only the tests the coverage
map charged with the line.  Closes the cache and module-fixture selection holes.

A fault is written into WP2374_TREE for the length of one run and restored in a `finally`.
A kill in mid-run can leave it there: compare the copy's `src` with the evaluation commit's
before the next run.  One instance at a time, since every run writes the same copy.

usage: WP2374_TREE=<scratch copy> confirm.py [--plan] [--only ID ...] [--max-files N]
"""
import argparse
import glob
import json
import os
import re
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# The run's records are too large for the repository (about 5 MB): they stay in a local folder.
DATA = os.environ.get("WP2374_DATA", os.path.expanduser("~/rietx-local-data/wp2374"))
sys.path.insert(0, HERE)
import inject  # noqa: E402

RUN = DATA + "/cap40"
COV = DATA + "/coverage-4e4e190eb-fast-nokernels.sqlite"
# The scratch copy faults are planted in (`git archive 4e4e190eb | tar -x`), never a worktree.
TREE = os.environ["WP2374_TREE"]
PY = os.path.join(REPO, ".venv", "bin", "python")
OUT = DATA + "/confirm"
DEST = OUT + "/results.json"
WORKERS = 8


def pytest_run(targets, tag, timeout, stop_first=False, deselect=()):
    args_file = os.path.join(TREE, f".confirm-{tag}.args")
    junit = os.path.join(TREE, f".confirm-{tag}.xml")
    log = os.path.join(TREE, f".confirm-{tag}.log")
    with open(args_file, "w", encoding="utf-8") as fh:
        fh.write("\n".join(targets) + "\n")
    env = dict(os.environ, PYTHONPATH=os.path.join(TREE, "src"), RIETX_TELEMETRY="0", RIETX_COMPILED="0")
    cmd = [PY, "-m", "pytest", f"@{args_file}", "-p", "no:cacheprovider", "-m", "not slow", "-n", str(WORKERS),
           "--dist", "loadgroup", f"--junitxml={junit}", "-o", "junit_family=xunit1"]
    if stop_first:
        cmd.append("-x")
    for d in deselect:
        cmd.append(f"--deselect={d}")
    if os.path.exists(junit):
        os.remove(junit)
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as fh:
        p = subprocess.Popen(cmd, cwd=TREE, env=env, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            code = -9
    lines = open(log, encoding="utf-8", errors="replace").read().strip().splitlines()
    tail = "timeout" if code == -9 else (lines or [""])[-1][:160]
    failed, ran = [], 0
    if os.path.exists(junit):
        for case in ET.parse(junit).getroot().iter("testcase"):
            ran += 1
            if case.find("failure") is not None or case.find("error") is not None:
                failed.append(inject.node_id(case))
    return dict(exit=code, tail=tail, seconds=round(time.time() - t0, 1), ran=ran, failed=sorted(set(failed)))


def base(test_id):
    """A parametrised id "file::name[param]" without its parameter: `--deselect` matches by prefix."""
    return test_id.split("[", 1)[0]


def items():
    named = {}
    for f in glob.glob(HERE + "/rulings/rulings-*.json"):
        for r in json.load(open(f, encoding="utf-8")):
            text = (r.get("test_that_would_catch") or "") + " " + (r.get("what_the_fault_does") or "")
            named[r["id"]] = dict(files=sorted(set(re.findall(r"tests/[\w/]+\.py", text))), verdict=r["verdict"],
                                  effect=r["effect"], why=r["why_uncaught"])
    cov_cache = {}
    out = []
    for f in sorted(glob.glob(RUN + "/pr*.json")):
        j = json.load(open(f, encoding="utf-8"))
        k = t = 0
        for x in j["faults"]:
            if x["outcome"] == "survived":
                k += 1
                fid = f"{j['pr']}-{k:02d}"
            elif x["outcome"] == "timeout":
                t += 1
                fid = f"{j['pr']}-T{t}"
            else:
                continue
            if x["path"] not in cov_cache:
                cov_cache[x["path"]] = inject.tests_by_line(COV, x["path"])
            ids = cov_cache[x["path"]].get(x["line"], set())
            files = {i.split("::")[0] for i in ids}
            extra = named.get(fid, {})
            files |= {p for p in extra.get("files", []) if os.path.exists(os.path.join(TREE, p))}
            out.append(dict(id=fid, pr=j["pr"], fault={q: x[q] for q in ("kind", "path", "line", "col", "old", "new")},
                            first_outcome=x["outcome"], covering_tests=len(ids), files=sorted(files),
                            verdict=extra.get("verdict"), effect=extra.get("effect"), why=extra.get("why")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--max-files", type=int, default=0)
    ap.add_argument("--timeout", type=int, default=2400)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    todo = sorted(items(), key=lambda r: (len(r["files"]), r["id"]))
    # 1786-T1 is an endless loop by reading (`while name in seen` negated): not rerun
    todo = [r for r in todo if r["id"] != "1786-T1"]
    if a.only:
        todo = [r for r in todo if r["id"] in a.only]
    if a.plan:
        for r in todo:
            print(r["id"], r["first_outcome"], r["verdict"], "tests", r["covering_tests"], "files", len(r["files"]))
        print(len(todo), "faults")
        return
    done = {}
    if os.path.exists(DEST):
        done = {r["id"]: r for r in json.load(open(DEST, encoding="utf-8"))}
    for r in todo:
        if a.max_files and len(r["files"]) > a.max_files:
            continue
        old = done.get(r["id"])
        cut_short = old and "stop_first" not in old and old.get("fails_clean_too") and (
            len(old["files"]) > 60 or old["first_outcome"] == "timeout")
        if old and old["files"] == r["files"] and old.get("outcome") not in (None, "timeout", "stopped-early") \
                and not cut_short:
            old.update(verdict=r["verdict"], effect=r["effect"], why=r["why"])
            continue
        if not r["files"]:
            r.update(outcome="no-test-files", failed=[], ran=0, seconds=0.0)
        else:
            full = os.path.join(TREE, r["fault"]["path"])
            original = open(full, encoding="utf-8").read()
            mutated = inject.apply_fault(original, r["fault"])
            was_timeout = r["first_outcome"] == "timeout"
            stop_first = was_timeout or len(r["files"]) > 60
            clean_failed, unchecked, seconds = [], [], 0.0
            # Under -x a test that fails without the fault ends the run before the tests the
            # fault would fail.  So such a test is deselected and the fault is run again.
            for _ in range(6):
                try:
                    open(full, "w", encoding="utf-8").write(mutated)
                    res = pytest_run(r["files"], "f", 1800 if was_timeout else a.timeout, stop_first=stop_first,
                                     deselect=[base(t) for t in clean_failed])
                finally:
                    open(full, "w", encoding="utf-8").write(original)
                seconds += res["seconds"]
                failed = [t for t in res["failed"] if t not in clean_failed]
                fresh = []
                if failed:
                    clean = pytest_run(failed, "c", 1800)
                    reported = clean["ran"] >= len(failed) and clean["exit"] in (0, 1)
                    # a clean rerun that did not report every test proves nothing about them
                    unchecked = [] if reported else failed
                    fresh = clean["failed"]
                    clean_failed += fresh
                    failed = [t for t in failed if t not in fresh]
                if failed or not (stop_first and fresh):
                    break
            if failed and not unchecked:
                outcome = "caught"
            elif failed:
                outcome = "caught-unchecked"
            elif res["exit"] == -9:
                outcome = "timeout"
            elif res["ran"] == 0:
                outcome = "no-report"
            elif stop_first and fresh:
                outcome = "stopped-early"
            else:
                outcome = "survived"
            r.update(outcome=outcome, failed=failed, fails_clean_too=sorted(set(clean_failed)), ran=res["ran"],
                     seconds=round(seconds, 1), tail=res["tail"], stop_first=stop_first)
        done[r["id"]] = r
        json.dump(sorted(done.values(), key=lambda q: q["id"]), open(DEST, "w", encoding="utf-8"), indent=1)
        print(f"{r['id']} {r['outcome']:9s} was={r['first_outcome']} verdict={r['verdict']} files={len(r['files'])} "
              f"ran={r['ran']} failed={len(r['failed'])} {r['seconds']}s {r['failed'][:2]}", flush=True)
    json.dump(sorted(done.values(), key=lambda q: q["id"]), open(DEST, "w", encoding="utf-8"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
