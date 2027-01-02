"""Read a census directory: what the shipped test left behind.

usage: python tally.py CENSUS_DIR [HITS]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

rows = [json.loads(line) for f in sorted(Path(sys.argv[1]).glob("*.jsonl"))
        for line in f.read_text(encoding="utf-8").splitlines()]
hits = int(sys.argv[2]) if len(sys.argv) > 2 else 12
print(len(rows), "solves,", sum("error" in r for r in rows), "probe errors,",
      sum(r.get("cut", False) for r in rows), "second solves cut,",
      len({r["test"] for r in rows}), "tests")
stops = [r for r in rows if r.get("termination") == "shift_over_esd" and "joint" in r]
print(len(stops), "ended on the shift test, in", len({r["test"] for r in stops}), "tests;",
      sum(r["sparse"] for r in stops), "on a sparse matrix")
print("what ended the last stages:",
      dict(Counter(r["termination"] for r in rows if r.get("last"))))


def q(name, values):
    v = np.array([x for x in values if x is not None and np.isfinite(x)])
    print(f"{name:34s} n {len(v):5d}  median {np.median(v):.2e}  90 % {np.quantile(v, .9):.2e}"
          f"  99 % {np.quantile(v, .99):.2e}  max {v.max():.2e}")


q("predicted fall / S", [r["fall"] / r["s"] for r in stops])
q("found fall / S", [r.get("found_rel") for r in stops])
q("predicted fall in S", [r["fall"] for r in stops])
# the part of an esd's change that chi2 carries, the same for every parameter
q("esd change through chi2", [(1.0 - r["found_rel"]) ** -0.5 - 1.0 for r in stops
                              if r.get("found_rel") is not None])
q("largest esd change", [r.get("esd_change") for r in stops])
q("value move / esd", [r.get("value_esd") for r in stops])
for name, test in (("joint", lambda r: r["joint"] >= 0.1),
                   ("joint / sqrt(p)", lambda r: r["joint"] / np.sqrt(r["p"]) >= 0.1),
                   ("fall > 1e-2 S", lambda r: r["fall"] >= 1e-2 * r["s"]),
                   ("fall > 1e-3 S", lambda r: r["fall"] >= 1e-3 * r["s"]),
                   ("fall > 1e-4 S", lambda r: r["fall"] >= 1e-4 * r["s"]),
                   ("fall > 1", lambda r: r["fall"] >= 1.0),
                   ("found fall > 1e-3 S", lambda r: r.get("found_rel", 0) >= 1e-3),
                   ("found fall > 1e-2 S", lambda r: r.get("found_rel", 0) >= 1e-2),
                   ("esd over 1 % off", lambda r: r.get("esd_change", 0) >= 0.01),
                   ("esd over 10 % off", lambda r: r.get("esd_change", 0) >= 0.1),
                   ("value over 0.1 esd off", lambda r: r.get("value_esd", 0) >= 0.1)):
    got = [r for r in stops if test(r)]
    print(f"  {name:24s} {len(got):5d} stops in {len({r['test'] for r in got})} tests")
for key in ("found_rel", "esd_change", "value_esd"):
    print("largest", key)
    for r in sorted(stops, key=lambda r: -(r.get(key) or 0))[:hits]:
        print(f"  {r.get(key) or 0:.2e} pred {r['fall'] / r['s']:.1e} single {r['single']:.3f} "
              f"joint {r['joint']:.3f} p {r['p']} chi2 {r['s'] / (r['n'] - r['p']):.2f} "
              f"esd {r.get('esd_change', 0):.3f}@{r.get('esd_change_at')} "
              f"val {r.get('value_esd', 0):.3f}@{r.get('value_esd_at')} "
              f"{r['stage']} {r['test'].removeprefix('tests/')}")
