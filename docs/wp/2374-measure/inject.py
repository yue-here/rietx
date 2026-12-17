"""Inject faults into the lines a pull request owns and record every test that fails.

Faults are written into a scratch copy of the evaluation tree (``git archive``),
never into a worktree.  The tests run for a fault are the ones the coverage map
shows executing its line, all of them, with no stop at the first failure and
with the compiled kernels off so the Python line is the one that runs.

    python3 inject.py <prs.json> <coverage.sqlite> <scratch-tree> <python> <out-dir>
                      [--pr N ...] [--per-pr 20] [--workers 4] [--seed 2374]
                      [--max-tests 1500] [--budget-minutes 0] [--fault-timeout 1200]

One JSON file per pull request goes to <out-dir>, rewritten after every fault.
A fault already in it is kept, so a stopped run resumes, and a larger
``--per-pr`` extends an earlier run (the order of faults is fixed by the seed).
A fault whose tests outlive ``--fault-timeout`` seconds is recorded ``timeout``.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import random
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

ARITH = {ast.Add: ("+", "-"), ast.Sub: ("-", "+"), ast.Mult: ("*", "/"), ast.Div: ("/", "*")}
COMPARE = {ast.Lt: ("<", ">="), ast.Gt: (">", "<="), ast.LtE: ("<=", ">"), ast.GtE: (">=", "<"),
           ast.Eq: ("==", "!="), ast.NotEq: ("!=", "==")}
SMALL = 1.01


def parser_lines(src: str, keepends: bool = False) -> list[str]:
    """The lines as ``ast`` numbers them.  ``str.splitlines`` also breaks on a
    form feed and on U+2028, which the parser does not."""
    lines = src.split("\n")
    if keepends:
        return [line + "\n" for line in lines[:-1]] + [lines[-1]]
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def char(line: str, byte_offset: int) -> int:
    """An ``ast`` column, which counts UTF-8 bytes, as a character index."""
    return len(line.encode("utf-8")[:byte_offset].decode("utf-8", errors="ignore"))


def find_faults(src: str, owned: set[int]) -> list[dict]:
    """Every single-token fault on an owned line: (kind, line, col, old, new)."""
    tree = ast.parse(src)
    lines = parser_lines(src)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
    out: list[dict] = []
    in_function = set()
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(fn):
                in_function.add(id(node))
    for node in ast.walk(tree):
        if id(node) not in in_function:
            continue
        if isinstance(node, ast.BinOp) and type(node.op) in ARITH:
            lhs, r = node.left, node.right
            if lhs.end_lineno != r.lineno or lhs.end_lineno not in owned:
                continue
            if any(isinstance(x, ast.JoinedStr) or (isinstance(x, ast.Constant) and isinstance(x.value, (str, bytes))) for x in (lhs, r)):
                continue
            old, new = ARITH[type(node.op)]
            text = lines[lhs.end_lineno - 1]
            a, b = char(text, lhs.end_col_offset), char(text, r.col_offset)
            seg = text[a:b]
            if seg.count(old) != 1 or "**" in seg or "//" in seg:
                continue
            out.append(dict(kind="arithmetic", line=lhs.end_lineno, col=a + seg.index(old), old=old, new=new))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in COMPARE:
            lhs, r = node.left, node.comparators[0]
            if lhs.end_lineno != r.lineno or lhs.end_lineno not in owned:
                continue
            old, new = COMPARE[type(node.ops[0])]
            text = lines[lhs.end_lineno - 1]
            a, b = char(text, lhs.end_col_offset), char(text, r.col_offset)
            seg = text[a:b]
            if seg.strip() != old:
                continue
            out.append(dict(kind="comparison", line=lhs.end_lineno, col=a + seg.index(old), old=old, new=new))
        elif isinstance(node, ast.Constant) and isinstance(node.value, float) and id(node) not in docstrings:
            if node.lineno != node.end_lineno or node.lineno not in owned or node.value in (0.0,):
                continue
            text = lines[node.lineno - 1]
            a, b = char(text, node.col_offset), char(text, node.end_col_offset)
            old = text[a:b]
            if not old or old[0] in "+-":
                continue
            out.append(dict(kind="small", line=node.lineno, col=a, old=old, new=f"({old} * {SMALL})"))
        elif isinstance(node, (ast.If, ast.While)) or isinstance(node, ast.IfExp):
            t = node.test
            if t.lineno != t.end_lineno or t.lineno not in owned:
                continue
            text = lines[t.lineno - 1]
            a, b = char(text, t.col_offset), char(text, t.end_col_offset)
            old = text[a:b]
            if not old:
                continue
            out.append(dict(kind="negation", line=t.lineno, col=a, old=old, new=f"(not ({old}))"))
    seen, unique = set(), []
    for f in out:
        key = (f["kind"], f["line"], f["col"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return sorted(unique, key=lambda f: (f["line"], f["col"], f["kind"]))


def apply_fault(src: str, f: dict) -> str:
    lines = parser_lines(src, keepends=True)
    text = lines[f["line"] - 1]
    assert text[f["col"]:f["col"] + len(f["old"])] == f["old"], (f, text)
    lines[f["line"] - 1] = text[:f["col"]] + f["new"] + text[f["col"] + len(f["old"]):]
    mutated = "".join(lines)
    ast.parse(mutated)
    return mutated


def bare(test_id: str) -> str:
    """A node id without the ``@group`` suffix ``--dist loadgroup`` appends."""
    at = test_id.rfind("@")
    return test_id[:at] if at > 0 and "]" not in test_id[at:] else test_id


def tests_by_line(cov_path: str, worktree_src_file: str, src: str | None = None) -> dict[int, set[str]]:
    """The tests that executed each line of one source file.  ``src`` is the
    text the faults go into: where the measured file is still on disk and
    differs from it, the map describes another tree and the run stops."""
    import coverage

    data = coverage.CoverageData(basename=cov_path)
    data.read()
    match = [f for f in data.measured_files() if f.endswith("/" + worktree_src_file)]
    if not match:
        return {}
    if src is not None and os.path.exists(match[0]):
        measured = open(match[0], encoding="utf-8").read()
        if measured != src:
            raise SystemExit(f"{match[0]} differs from the scratch copy: the coverage map is not this tree's")
    out: dict[int, set[str]] = {}
    for lineno, contexts in data.contexts_by_lineno(match[0]).items():
        ids = {bare(c.rsplit("|", 1)[0]) for c in contexts if c and "::" in c}
        if ids:
            out[lineno] = ids
    return out


def node_id(case) -> str:
    """The pytest node id of a junit ``testcase``, class chain included."""
    cls = case.get("classname", "")
    path = case.get("file")
    if path:
        module = path[:-3].replace("/", ".")
        chain = cls[len(module):].strip(".") if cls.startswith(module) else ""
    else:
        parts = cls.split(".")
        k = next((i for i, part in enumerate(parts) if part.startswith("test_")), len(parts) - 1)
        path, chain = "/".join(parts[: k + 1]) + ".py", ".".join(parts[k + 1:])
    return bare(path + ("::" + chain.replace(".", "::") if chain else "") + "::" + case.get("name"))


def run_pytest(tree: str, python: str, ids: list[str], workers: int, deselect: list[str], tag: str, timeout: int) -> dict:
    args_file = os.path.join(tree, f".inject-{tag}.args")
    junit = os.path.join(tree, f".inject-{tag}.xml")
    with open(args_file, "w", encoding="utf-8") as fh:
        fh.write("\n".join(ids) + "\n")
    env = dict(os.environ, PYTHONPATH=os.path.join(tree, "src"), RIETX_TELEMETRY="0", RIETX_COMPILED="0")
    cmd = [python, "-m", "pytest", f"@{args_file}", "-p", "no:cacheprovider", "-n", str(workers), "--dist", "loadgroup",
           f"--junitxml={junit}", "-o", "junit_family=xunit1"]
    for d in deselect:
        cmd += ["--deselect", d]
    if os.path.exists(junit):
        os.remove(junit)
    t0 = time.time()
    log = os.path.join(tree, f".inject-{tag}.log")
    with open(log, "w", encoding="utf-8") as fh:
        # its own process group, so a timeout takes the xdist workers too
        p = subprocess.Popen(cmd, cwd=tree, env=env, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            code = -9
    out_lines = open(log, encoding="utf-8", errors="replace").read().strip().splitlines()
    tail = "timeout" if code == -9 else (out_lines or [""])[-1][:160]
    secs = time.time() - t0
    failed: list[str] = []
    ran = 0
    if os.path.exists(junit):
        for case in ET.parse(junit).getroot().iter("testcase"):
            ran += 1
            if case.find("failure") is not None or case.find("error") is not None:
                failed.append(node_id(case))
    return dict(exit=code, tail=tail, seconds=round(secs, 1), ran=ran, failed=sorted(set(failed)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("prs"), ap.add_argument("coverage"), ap.add_argument("tree"), ap.add_argument("python"), ap.add_argument("out")
    ap.add_argument("--pr", type=int, action="append")
    ap.add_argument("--per-pr", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=2374)
    ap.add_argument("--max-tests", type=int, default=1500)
    ap.add_argument("--budget-minutes", type=float, default=0)
    ap.add_argument("--fault-timeout", type=int, default=1200)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    started = time.time()
    chk = subprocess.run([a.python, "-c", "import rietx; print(rietx.__file__)"], cwd=a.tree,
                         env=dict(os.environ, PYTHONPATH=os.path.join(a.tree, "src")), capture_output=True, text=True)
    assert chk.stdout.strip().startswith(os.path.realpath(a.tree)) or chk.stdout.strip().startswith(a.tree), chk.stdout
    prs = json.load(open(a.prs, encoding="utf-8"))["prs"]
    for pr in prs:
        if a.pr and pr["pr"] not in a.pr:
            continue
        dest = os.path.join(a.out, f"pr{pr['pr']}.json")
        done: dict[tuple, dict] = {}
        if os.path.exists(dest):
            earlier = json.load(open(dest, encoding="utf-8"))
            if earlier.get("complete") and earlier.get("per_pr", 0) >= a.per_pr:
                continue
            done = {(f["kind"], f["path"], f["line"], f["col"]): f for f in earlier["faults"]}
        if a.budget_minutes and (time.time() - started) / 60 > a.budget_minutes:
            print("budget reached; stopping before", pr["pr"], flush=True)
            break
        rng = random.Random(f"{a.seed}-{pr['pr']}")
        t_pr = time.time()
        candidates: list[dict] = []
        coverage_of: dict[str, dict[int, set[str]]] = {}
        owned_total = owned_covered = 0
        for path, owned in pr["owned"].items():
            full = os.path.join(a.tree, path)
            if not os.path.exists(full):
                continue
            src = open(full, encoding="utf-8").read()
            cov = tests_by_line(a.coverage, path, src)
            coverage_of[path] = cov
            executable = set()
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.stmt) and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
                    executable.add(node.lineno)
            own_exec = set(owned) & executable
            owned_total += len(own_exec)
            owned_covered += len(own_exec & set(cov))
            for f in find_faults(src, set(owned)):
                f["path"] = path
                f["text"] = parser_lines(src)[f["line"] - 1].strip()[:140]
                candidates.append(f)
        by_kind: dict[str, list[dict]] = {}
        for f in candidates:
            by_kind.setdefault(f["kind"], []).append(f)
        for v in by_kind.values():
            rng.shuffle(v)
        picks: list[dict] = []
        while len(picks) < a.per_pr and any(by_kind.values()):
            for kind in sorted(by_kind):
                if by_kind[kind] and len(picks) < a.per_pr:
                    picks.append(by_kind[kind].pop())
        union: set[str] = set()
        for f in picks:
            ids = coverage_of[f["path"]].get(f["line"], set())
            f["covering_tests"] = len(ids)
            if len(ids) > a.max_tests:
                own = {t for t in ids if any(t.startswith(n.split("::")[0]) and n.split("::")[1] in t for n in pr["new_tests"])}
                rest = sorted(ids - own)
                rng.shuffle(rest)
                ids = own | set(rest[: a.max_tests - len(own)])
                f["capped"] = True
            f["_ids"] = sorted(ids)
            union |= ids
        result = dict(pr=pr["pr"], merge=pr["merge"], branch=pr["branch"], authors=pr["authors"], new_tests=pr["new_tests"],
                      owned_executable_lines=owned_total, owned_covered_lines=owned_covered,
                      candidates={k: len(v) + sum(1 for p in picks if p["kind"] == k) for k, v in by_kind.items()},
                      per_pr=a.per_pr, complete=False, faults=[])
        baseline_failed: list[str] = []
        if union:
            base = run_pytest(a.tree, a.python, sorted(union), a.workers, [], "base", 3600)
            if base["ran"] == 0 or base["exit"] not in (0, 1):
                # nothing a fault run reports could be told from this failure
                result["baseline"] = dict(tests=len(union), seconds=base["seconds"], failed=[], tail=base["tail"])
                result["error"] = f"the baseline did not run (exit {base['exit']}, {base['ran']} tests reported)"
                json.dump(result, open(dest, "w", encoding="utf-8"), indent=1)
                print(f"#{pr['pr']} skipped: {result['error']}: {base['tail']}", flush=True)
                continue
            baseline_failed = base["failed"]
            result["baseline"] = dict(tests=len(union), seconds=base["seconds"], failed=baseline_failed, tail=base["tail"])
            print(f"#{pr['pr']} baseline {len(union)} tests {base['seconds']}s failed={len(baseline_failed)} {base['tail']}", flush=True)
        for i, f in enumerate(picks):
            ids = [t for t in f.pop("_ids")]
            key = (f["kind"], f["path"], f["line"], f["col"])
            if key in done and done[key]["outcome"] != "timeout":
                kept = done[key]
                kept["failed"] = [t for t in kept["failed"] if t not in baseline_failed]
                if kept["outcome"] == "caught" and not kept["failed"]:
                    kept["outcome"] = "survived"
                result["faults"].append(kept)
                continue
            full = os.path.join(a.tree, f["path"])
            original = open(full, encoding="utf-8").read()
            if not ids:
                f.update(outcome="uncovered", failed=[], seconds=0.0, ran=0)
            else:
                try:
                    mutated = apply_fault(original, f)
                except (SyntaxError, AssertionError) as exc:
                    f.update(outcome="unbuildable", failed=[], seconds=0.0, ran=0, note=str(exc)[:80])
                    result["faults"].append(f)
                    continue
                try:
                    open(full, "w", encoding="utf-8").write(mutated)
                    r = run_pytest(a.tree, a.python, ids, a.workers, [], f"f{i}", a.fault_timeout)
                finally:
                    open(full, "w", encoding="utf-8").write(original)
                failed = [t for t in r["failed"] if t not in baseline_failed]
                # The baseline ran these ids, so a fault run that reports no test at all broke
                # collection (an `import rietx` that raises exits 5, "no tests ran"): a catch.
                outcome = "caught" if failed else ("timeout" if r["exit"] == -9 else ("caught-no-report" if r["ran"] == 0 else "survived"))
                f.update(outcome=outcome, failed=failed, seconds=r["seconds"], ran=r["ran"], tail=r["tail"])
            result["faults"].append(f)
            json.dump(result, open(dest, "w", encoding="utf-8"), indent=1)
            print(f"  #{pr['pr']} {f['outcome']:9s} {f['kind']:10s} {f['path']}:{f['line']} tests={f['covering_tests']} failed={len(f['failed'])} {f['seconds']}s  {f['old']} -> {f['new'][:30]}", flush=True)
        result["seconds"] = round(time.time() - t_pr, 1)
        result["complete"] = True
        json.dump(result, open(dest, "w", encoding="utf-8"), indent=1)
        print(f"#{pr['pr']} done in {result['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
