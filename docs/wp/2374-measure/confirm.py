"""Confirming pass: rerun each surviving fault against every fast test in the test FILES
that hold its covering tests (plus files a judge named), not only the tests the coverage
map charged with the line.  Closes the cache and module-fixture selection holes.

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


def pytest_run(targets, tag, timeout, stop_first=False):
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
        if old and old["files"] == r["files"] and old.get("outcome") not in (None, "timeout"):
            old.update(verdict=r["verdict"], effect=r["effect"], why=r["why"])
            continue
        if not r["files"]:
            r.update(outcome="no-test-files", failed=[], ran=0, seconds=0.0)
        else:
            full = os.path.join(TREE, r["fault"]["path"])
            original = open(full, encoding="utf-8").read()
            mutated = inject.apply_fault(original, r["fault"])
            try:
                open(full, "w", encoding="utf-8").write(mutated)
                was_timeout = r["first_outcome"] == "timeout"
                res = pytest_run(r["files"], "f", 1800 if was_timeout else a.timeout,
                                 stop_first=was_timeout or len(r["files"]) > 60)
            finally:
                open(full, "w", encoding="utf-8").write(original)
            failed = res["failed"]
            clean_failed = []
            if failed:
                clean = pytest_run(failed, "c", 1800)
                clean_failed = clean["failed"]
                failed = [t for t in failed if t not in clean_failed]
            if failed:
                outcome = "caught"
            elif res["exit"] == -9:
                outcome = "timeout"
            elif res["ran"] == 0:
                outcome = "no-report"
            else:
                outcome = "survived"
            r.update(outcome=outcome, failed=failed, fails_clean_too=clean_failed, ran=res["ran"], seconds=res["seconds"],
                     tail=res["tail"])
        done[r["id"]] = r
        json.dump(sorted(done.values(), key=lambda q: q["id"]), open(DEST, "w", encoding="utf-8"), indent=1)
        print(f"{r['id']} {r['outcome']:9s} was={r['first_outcome']} verdict={r['verdict']} files={len(r['files'])} "
              f"ran={r['ran']} failed={len(r['failed'])} {r['seconds']}s {r['failed'][:2]}", flush=True)
    json.dump(sorted(done.values(), key=lambda q: q["id"]), open(DEST, "w", encoding="utf-8"), indent=1)
    print("done", flush=True)


if __name__ == "__main__":
    main()
