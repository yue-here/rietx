"""WP-2350 probe: does freeing an overlapping candidate deliver its predicted gain?

usage (from the repo root): RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2350-measure/probe_realised.py STANDARD_KEY OUT.json [ABSORPTION_MIN]

1. Fit the standard's own acceptance protocol, then one more stage freeing nothing
   new (the control): both chi2 values below are read against the control's.
2. suggest() there with the three gates opened, so every candidate has a gain.
3. Free each candidate whose absorption is at least ABSORPTION_MIN (default 0.85) alone,
   one stage from the control's state. Record the realised fall in chi2, the freed
   value's step and esd, and the largest move of any already-free parameter in its own esd.
"""
import copy
import json
import sys
import time

import numpy as np

import rietx as rx
import rietx.strategy.suggest as ss
from rietx.refine import Refinement
from rietx.report import compare_freed
from rietx.viz import compare

key, out = sys.argv[1], sys.argv[2]
amin = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
std = compare.STANDARD_BY_KEY[key]
inputs = std.build(compare.default_data_dir())
kw = dict(two_theta_limits=inputs.two_theta_limits)


def chi2(r):
    return float(np.sum(((np.asarray(r.y_obs) - np.asarray(r.y_calc)) / np.asarray(r.sig())) ** 2))


ref = Refinement(inputs.structure, inputs.instrument, history=False)
ref.fit(inputs.data, plan=inputs.plan, **kw)
control = ref.run_stage(inputs.data, rx.Stage("control", []), **kw)
x0 = chi2(control)
before = {p.path: (p.value, p.stderr) for p in control.parameters if p.vary}

saved = (ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2)
ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2 = -1.0, 2.0, 2.0
try:
    s = ref.suggest(inputs.data, top_n=100000, **kw)
finally:
    ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2 = saved
floor = saved[0] * max(s.chi2_red, 1.0)
cands = sorted((m for g in s.groups for m in g.members), key=lambda m: m.absorption)
start = {r.path: r.value for r in ref.parameters()}

rows = []
for m in cands:
    if m.absorption < amin:
        continue
    q = copy.deepcopy(ref)
    row = {"path": m.path, "absorption": m.absorption, "gain": m.gain,
           "gain_unbounded": m.gain_unbounded, "gain_over_floor": m.gain / floor,
           "delta_bic": m.delta_bic, "seeded": m.seeded, "start": start.get(m.path)}
    t0 = time.perf_counter()
    try:
        r = q.run_stage(inputs.data, rx.Stage("one", [m.path]), **kw)
    except Exception as e:  # the record is the point: a refusal is a row
        row["error"] = f"{type(e).__name__}: {e}"[:300]
        rows.append(row)
        continue
    p = next((p for p in r.parameters if p.path == m.path), None)
    moves = sorted(((abs(p2.value - before[p2.path][0]) / before[p2.path][1], p2.path)
                    for p2 in r.parameters if p2.path in before and before[p2.path][1]),
                   reverse=True)[:3]
    try:
        dbic = compare_freed(ref, q).delta_bic
    except ValueError as e:  # the stage held something else, so the pair is not nested
        dbic, row["not_nested"] = None, str(e)[:200]
    row.update(
        status=r.status, realised=x0 - chi2(r), seconds=time.perf_counter() - t0,
        value=None if p is None else p.value, esd=None if p is None else p.stderr,
        at_bound=None if p is None else p.at_bound,
        realised_delta_bic=dbic,
        codes=sorted({d.code for d in r.diagnostics} - {d.code for d in control.diagnostics}),
        moved_most=moves)
    rows.append(row)
json.dump({"standard": key, "chi2": x0, "chi2_red": s.chi2_red, "floor": floor,
           "n_effective": s.n_effective, "n_candidates": len(cands), "rows": rows},
          open(out, "w", encoding="utf-8"), indent=1)
for r in rows:
    print(key, r["path"], f"R2 {r['absorption']:.4f} gain {r['gain']:.4g}",
          r.get("error") or f"realised {r['realised']:.4g} {r['status']} dBIC {r['delta_bic']:.1f}->"
          f"{r['realised_delta_bic']} v {r['start']}->{r['value']} esd {r['esd']} "
          f"bound {r['at_bound']} {r['codes']} {r['moved_most'][:1]}")
