"""Tally one pull request's fault run, or slim its record for the repository.

    python3 docs/wp/2374-measure/summarise.py <prNNNN.json>            # the tally
    python3 docs/wp/2374-measure/summarise.py <prNNNN.json> <slim.json>  # and the slim copy

The slim copy keeps each fault with the test functions that failed on it,
parameter ids dropped.  A survivor's ruling (equivalent or real) is a reading
of the code and lives in the WP's handover log.
"""
from __future__ import annotations

import collections
import json
import math
import sys


def function(test_id: str) -> str:
    return test_id.split("::")[0] + "::" + test_id.split("::")[-1].split("[")[0]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson score interval for k of n, in per cent."""
    if not n:
        return (0.0, 100.0)
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (mid - half), 1), round(100 * (mid + half), 1)


def main() -> None:
    r = json.load(open(sys.argv[1], encoding="utf-8"))
    new = set(r["new_tests"])
    outcomes = collections.Counter(f["outcome"] for f in r["faults"])
    by_kind = collections.Counter((f["kind"], f["outcome"]) for f in r["faults"])
    caught_by = collections.Counter()
    only_new = only_old = both = single = crashed = capped = 0
    for f in r["faults"]:
        f["failed"] = sorted({function(t) for t in f["failed"]})
        if f["outcome"] != "caught":
            crashed += f["outcome"] == "caught-no-report"
            capped += f["outcome"] == "survived" and bool(f.get("capped"))
            continue
        fresh = [t for t in f["failed"] if t in new]
        old = [t for t in f["failed"] if t not in new]
        only_new += bool(fresh and not old)
        only_old += bool(old and not fresh)
        both += bool(fresh and old)
        single += len(f["failed"]) == 1
        caught_by.update(fresh)
    n = len(r["faults"])
    if r.get("error"):
        print(f"#{r['pr']}: {r['error']}")
    print(f"#{r['pr']}: {n} faults, {dict(outcomes)}")
    for key in sorted(by_kind):
        print(f"  {key[0]:10s} {key[1]:9s} {by_kind[key]}")
    k = outcomes["survived"]
    ran = k + outcomes["caught"] + crashed
    print(f"  survived {k}/{ran} that ran, interval {wilson(k, ran)} %, before any ruling on equivalence")
    print(f"  crashed the run before any report (a catch with no named test) {crashed};"
          f" survivors run against a sample of their tests {capped}")
    print(f"  caught by the pull request's tests only {only_new}, by older tests only {only_old}, by both {both}")
    print(f"  caught by exactly one test function {single}")
    for t in r["new_tests"]:
        print(f"  {caught_by.get(t, 0):3d}  {t}")
    secs = sorted(f["seconds"] for f in r["faults"] if f["seconds"])
    if secs:
        print(f"  seconds a fault: median {secs[len(secs) // 2]}, max {secs[-1]}, sum {round(sum(secs))};"
              f" baseline {r['baseline']['seconds']} over {r['baseline']['tests']} tests")
    if len(sys.argv) > 2:
        json.dump(r, open(sys.argv[2], "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
