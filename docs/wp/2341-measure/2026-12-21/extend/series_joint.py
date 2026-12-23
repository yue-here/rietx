"""Series and joint fits: the preset against the same rows as flags, on a comparison standard."""
import sys, warnings; warnings.simplefilter("ignore")
import numpy as np, rietx as rx
from pathlib import Path
from rietx.viz import compare as C
key, what = sys.argv[1:3]
std = next(s for s in C.STANDARDS if s.key == key)
def inp():
    i = std.build(Path("tests/data"))
    for ph in i.structure.phases:
        for n in "abc": getattr(ph.cell, n).value *= 1.001
    return i
def split(d):   # one scan as two interleaved ones, so no second dataset is needed
    def take(k):
        f = d.model_dump(); n = len(d.two_theta)
        return type(d).model_validate({a: (v[k::2] if isinstance(v, list) and len(v) == n else v) for a, v in f.items()})
    return [take(0), take(1)]
for how in ("plan", "flags"):
    i = inp(); pats = split(i.data); globs = list(dict.fromkeys(g for s in i.plan.stages for g in s.turn_on))
    kw = dict(two_theta_limits=i.two_theta_limits)
    if what == "series":
        if how == "flags":
            m = rx.Refinement(i.structure, i.instrument); m.set_vary(globs, True); S, I = m.structure, m.instrument
        else: S, I = i.structure, i.instrument
        r = rx.SequentialRefinement(S, I).fit(pats, plan=i.plan if how == "plan" else None, telemetry=False, **kw)
        for e in r.entries:
            q = e.parameters; q = q.values() if isinstance(q, dict) else q
            print(key, what, how, e.status, "Rwp %.5f" % e.statistics.rwp, "n", sum(bool(p.vary) for p in q), [(p.path, round(p.value, 6), p.stderr and float("%.1g" % p.stderr)) for p in q if p.path.endswith(("cell.a", "cell.c")) and p.vary], flush=True)
    else:
        j = rx.JointRefinement(i.structure, [i.instrument, i.instrument.model_copy(deep=True)])
        if how == "flags": j.set_vary(globs + ["pattern.*." + g for g in globs], True)
        r = j.fit(pats, plan=i.plan if how == "plan" else None, two_theta_limits=i.two_theta_limits, telemetry=False)
        print(key, what, how, getattr(r, "status", None), [(p.path, round(p.value, 6), float("%.1g" % p.stderr)) for p in r.parameters if p.vary and p.path.endswith("cell.a")], "n", sum(p.vary for p in r.parameters), r.statistics.rwp if hasattr(r, "statistics") else None, flush=True)
