"""Write the survivor lists for the Opus ruling judges, from finished pull requests only."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# The run's records are too large for the repository (about 5 MB): they stay in a local folder.
DATA = os.environ.get("WP2374_DATA", os.path.expanduser("~/rietx-local-data/wp2374"))
RUN = DATA + "/cap40"
OUT = DATA + "/rulings"
PRS = HERE + "/prs.json"

GROUPS = {
    "A": [2278, 2244, 2250, 2251, 1640, 1644],
    "B": [1806, 2218, 2011],
    "C": [1477, 2025, 2188],
    "D": [1480],
    "E": [1482, 1607, 2058, 2102],
    "F": [1998, 2200, 2202, 1598],
}

os.makedirs(OUT, exist_ok=True)
titles = {}
for p in json.load(open(PRS, encoding="utf-8"))["prs"]:
    titles[p.get("pr") or p.get("number")] = p.get("title", "")

for name, prs in GROUPS.items():
    rows = []
    for pr in prs:
        j = json.load(open(f"{RUN}/pr{pr}.json", encoding="utf-8"))
        if not j.get("complete"):
            sys.exit(f"pr{pr} is not complete")
        k = 0
        for f in j["faults"]:
            if f["outcome"] != "survived":
                continue
            k += 1
            rows.append({
                "id": f"{pr}-{k:02d}",
                "pr": pr,
                "pr_title": titles.get(pr, ""),
                "merge": j.get("merge"),
                "path": f["path"],
                "line": f["line"],
                "col": f["col"],
                "kind": f["kind"],
                "old": f["old"],
                "new": f["new"],
                "line_text": f["text"],
                "tests_run_against_it": f.get("ran"),
                "tests_covering_the_line": f.get("covering_tests"),
            })
    with open(f"{OUT}/survivors-{name}.json", "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1)
    print(name, len(rows), [r["id"] for r in rows])
