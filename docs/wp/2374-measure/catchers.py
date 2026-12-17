"""Who caught each planted error: the pull request's classified tests, or older ones.

Prints, per finished pull request, how many caught faults are settled as "not only
own_output" by a classified catcher, and writes the smallest set of older (unclassified)
tests whose classes would settle the rest (greedy cover).

It reads the first run's `caught` rows only.  The catches the confirming pass added are
counted by hand in the WP's handover log.
"""
import collections
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# The run's records are too large for the repository (about 5 MB): they stay in a local folder.
DATA = os.environ.get("WP2374_DATA", os.path.expanduser("~/rietx-local-data/wp2374"))
RUN = DATA + "/cap40"
TESTS = DATA + "/judges/all-tests.json"
EXTRA = HERE + "/rulings/older-tests-classified.json"
OUT = DATA + "/rulings/older-tests-to-classify.json"

cls = {r["test"]: r["class"] for r in json.load(open(TESTS, encoding="utf-8"))}
# PR 2286's 13 tests were classed in the first session: none own_output.
if os.path.exists(EXTRA):
    for r in json.load(open(EXTRA, encoding="utf-8")):
        cls[r["test"]] = r["class"]


def base(t):
    # a parametrised id "file::name[param]" is classed by its function
    return t.split("[", 1)[0]


tot = collections.Counter()
unsettled = []  # (pr, fault index, [older tests])
single = 0
for f in sorted(glob.glob(RUN + "/pr*.json")):
    j = json.load(open(f, encoding="utf-8"))
    if not j.get("complete"):
        print(os.path.basename(f), "not complete, skipped")
        continue
    pr = j["pr"]
    c = collections.Counter()
    for i, x in enumerate(j["faults"]):
        if x["outcome"] != "caught":
            continue
        tests = sorted({base(t) for t in x["failed"]})
        if len(tests) == 1:
            single += 1
        # PR 2286's 13 tests all live in tests/test_exponential_tail.py; the first session's
        # judge found no own_output among them (6 identity, 5 contract, 2 wiring).
        for t in tests:
            if t.startswith("tests/test_exponential_tail.py::") and t not in cls:
                cls[t] = "not_own_output_session1"
        known = [cls[t] for t in tests if t in cls]
        older = [t for t in tests if t not in cls]
        if pr == 2286 and not known and not older:
            c["no-list"] += 1
            continue
        if any(k != "own_output" for k in known):
            c["settled: a classed catcher is not own_output"] += 1
        elif older:
            c["open: only older or own_output catchers"] += 1
            unsettled.append((pr, i, older, bool(known)))
        elif known:
            c["ONLY own_output"] += 1
        else:
            c["no catcher listed"] += 1
    print(pr, dict(c))
    tot.update(c)
print("TOTAL", dict(tot), "caught by exactly one test function:", single)

# greedy cover of the open faults by older tests
need = []
left = list(unsettled)
while left:
    cnt = collections.Counter(t for _, _, older, _ in left for t in older)
    t, n = cnt.most_common(1)[0]
    need.append({"test": t, "settles_faults": n})
    left = [u for u in left if t not in u[2]]
print("open faults:", len(unsettled), "older tests to classify:", len(need))
print("open faults with exactly one older catcher:", sum(1 for u in unsettled if len(u[2]) == 1))
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(need, fh, indent=1)
for r in need[:15]:
    print(" ", r["settles_faults"], r["test"])
