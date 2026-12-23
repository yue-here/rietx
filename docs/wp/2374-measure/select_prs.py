"""Choose the pull requests stage 1 measures, and the source lines each still owns.

A pull request qualifies when its merge added at least MIN_SRC code lines under
``src/rietx`` and at least one new test function: source and tests landing
together, which is where a test written to fit the code would occur.  The
population is the most recent WANT such merges that are ancestors of the
evaluation commit.

For each one the script records the lines of the evaluation tree that
``git blame`` still gives to the pull request's own commits.  Faults go into
those lines only, so every pull request is measured on one tree with one
coverage map.

    python3 docs/wp/2374-measure/select_prs.py <evaluation-commit> <want> <out.json>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

MIN_SRC = 30
SCAN = 400


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True, errors="replace").stdout


def code_line(text: str) -> bool:
    s = text.strip()
    return bool(s) and not s.startswith("#")


def merge_summary(merge: str) -> dict | None:
    diff = git("diff", "--unified=0", f"{merge}^1", merge, "--", "src/rietx", "tests")
    src_added = 0
    src_files: set[str] = set()
    new_tests: list[str] = []
    removed_tests: set[str] = set()
    edited_test_files: set[str] = set()
    cur = ""
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:]
            continue
        if line.startswith("+++") or line.startswith("---"):
            continue
        if cur.startswith("src/rietx/") and cur.endswith(".py"):
            if line.startswith("+") and code_line(line[1:]):
                src_added += 1
                src_files.add(cur)
        elif re.match(r"tests/test_\w+\.py$", cur):
            m = re.match(r"\+\s*(?:async\s+)?def (test\w+)\(", line)
            if m:
                new_tests.append(f"{cur}::{m.group(1)}")
            m = re.match(r"-\s*(?:async\s+)?def (test\w+)\(", line)
            if m:
                removed_tests.add(f"{cur}::{m.group(1)}")
            if line.startswith("-") and code_line(line[1:]):
                edited_test_files.add(cur)
    new_tests = [t for t in new_tests if t not in removed_tests]
    if src_added < MIN_SRC or not new_tests:
        return None
    return {
        "src_added": src_added,
        "src_files": sorted(src_files),
        "new_tests": new_tests,
        "removed_tests": sorted(removed_tests - set(new_tests)),
        "test_files_with_removed_lines": sorted(edited_test_files),
    }


def owned_lines(evaluation: str, merge: str, files: list[str]) -> dict[str, list[int]]:
    commits = set(git("rev-list", f"{merge}^1..{merge}").split())
    out: dict[str, list[int]] = {}
    for path in files:
        try:
            blame = git("blame", "--line-porcelain", evaluation, "--", path)
        except subprocess.CalledProcessError:
            continue  # the file is gone from the evaluation tree
        lines: list[int] = []
        sha, final = "", 0
        for row in blame.splitlines():
            m = re.match(r"([0-9a-f]{40}) \d+ (\d+)", row)
            if m:
                sha, final = m.group(1), int(m.group(2))
            elif row.startswith("\t"):
                if sha in commits and code_line(row[1:]):
                    lines.append(final)
        if lines:
            out[path] = lines
    return out


def main() -> None:
    evaluation, want, dest = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    log = git("log", "--first-parent", "--merges", f"-n{SCAN}", "--format=%H\t%ad\t%s", "--date=short", evaluation)
    chosen = []
    seen = 0
    for row in log.splitlines():
        merge, date, subject = row.split("\t", 2)
        seen += 1
        summary = merge_summary(merge)
        if summary is None:
            continue
        m = re.search(r"#(\d+)", subject)
        summary.update(
            merge=merge,
            date=date,
            pr=int(m.group(1)) if m else None,
            branch=subject.split(" from ")[-1],
            commit_subjects=git("log", "--no-merges", "--format=%s", f"{merge}^1..{merge}").splitlines()[:40],
            authors=sorted(set(re.findall(r"Co-Authored-By: ([^<\n]+)", git("log", "--no-merges", "--format=%b", f"{merge}^1..{merge}")))),
        )
        summary["owned"] = owned_lines(evaluation, merge, summary["src_files"])
        summary["owned_count"] = sum(len(v) for v in summary["owned"].values())
        chosen.append(summary)
        print(f"#{summary['pr']} {date} src+{summary['src_added']} owned={summary['owned_count']} tests+{len(summary['new_tests'])} {summary['branch'][:50]}", flush=True)
        if len(chosen) >= want:
            break
    json.dump({"evaluation": evaluation, "merges_scanned": seen, "prs": chosen}, open(dest, "w", encoding="utf-8"), indent=1)
    print(f"scanned {seen} merges for {len(chosen)} qualifying pull requests")


if __name__ == "__main__":
    main()
