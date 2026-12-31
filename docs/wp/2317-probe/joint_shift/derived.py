"""Bond lengths, angles and volumes at the shipped stop against the tight one.

usage: python derived.py KEY [KEY ...]

A test on each parameter alone does not bound a combination of parameters, and a
bond length is one.
"""
from __future__ import annotations

import sys

import arms
import measure

import rietx as rx


def rows(node, path=""):
    """Every (value, esd) pair in a dumped geometry table."""
    if isinstance(node, dict):
        for name in ("value", "distance", "angle", "volume"):
            esd = node.get("stderr", node.get("esd"))
            if isinstance(node.get(name), float) and isinstance(esd, float) and esd > 0.0:
                yield path, node[name], esd
        for k, v in node.items():
            yield from rows(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from rows(v, f"{path}.{i}")


def run(key, arm):
    structure, ins, data, plan, kw, prepare = measure.r6.FIXTURES[key]()
    arms.use(arm)
    ref = rx.Refinement(structure, ins, history=False)
    if prepare is not None:
        prepare(ref)
    ref.fit(data, plan=plan, **kw)
    return {p: (v, e) for p, v, e in rows(ref.geometry().model_dump())}


for key in sys.argv[1:]:
    tight = run(key, "ref")
    for arm in ("shipped", "joint", "joint_p", "fall"):
        got = run(key, arm)
        d = [(abs(got[p][0] - v) / e, p) for p, (v, e) in tight.items() if p in got]
        print(key, arm, len(d), "rows, worst", "none" if not d else
              "%.3f esd at %s" % max(d), flush=True)
