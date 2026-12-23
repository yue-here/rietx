"""WP-2350 probe: the suggestion gates at a standard's protocol answer.

usage (from the repo root): RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2350-measure/probe_suggest.py STANDARD_KEY OUT.json
Keys run 2026-12-08 and 2026-12-22: srm660c corundum fap nac.

1. Fit the standard's own acceptance protocol (viz.compare's baseline).
2. suggest() at the answer, as Refinement.summary's "next:" line runs it.
3. The same probe ungated (the three gates opened), to see every candidate's
   gain and absorption and every candidate pair's projected rho^2.
4. Injected faults: a free parameter held and moved k plain esds off its
   answer, k in (1, 2, 3, 4, 6); does it clear the floor, and at what gain.
"""
import json
import sys
import time

import numpy as np

import rietx.strategy.suggest as ss
from rietx.refine import Refinement
from rietx.schemas.pattern import PatternData
from rietx.viz import compare

key, out = sys.argv[1], sys.argv[2]
std = compare.STANDARD_BY_KEY[key]
inputs = std.build(compare.default_data_dir())
ref = Refinement(inputs.structure, inputs.instrument, history=False)
t0 = time.perf_counter()
result = ref.fit(inputs.data, plan=inputs.plan, two_theta_limits=inputs.two_theta_limits)
fit_s = time.perf_counter() - t0
model = ref._model
probe = PatternData(two_theta=model.grid.tolist(), intensity=model.y_obs.tolist(),
                    sigma=model.sigma.tolist())


def gated():
    s = ref.suggest(probe, top_n=1000)
    return {
        "chi2_red": s.chi2_red, "noise_floor": s.noise_floor, "n_evaluated": s.n_evaluated,
        "n_effective": s.n_effective,
        "groups": [{"members": [m.path for m in g.members], "gain": g.gain,
                    "gain_over_floor": g.gain / s.noise_floor, "resolved": g.resolved,
                    "delta_bic": g.delta_bic,
                    "absorption": [m.absorption for m in g.members]} for g in s.groups],
        "non_separable": [{"path": m.path, "absorption": m.absorption, "gain": m.gain}
                          for m in s.non_separable],
        "bound_limited": [{"path": m.path, "gain": m.gain, "gain_unbounded": m.gain_unbounded}
                          for m in s.bound_limited],
    }


rec = {"standard": key, "status": result.status, "fit_seconds": fit_s,
       "rwp": result.statistics.rwp, "gof": result.statistics.gof,
       "n_points": result.statistics.n_points,
       "esd_inflation": result.statistics.esd_inflation}
rec["gated"] = gated()

# ungated: every candidate scored, every pair's rho^2 recorded
pairs = []
real_bpr = ss.block_projection_r2


def recording_bpr(jac, cols, targets):
    r = real_bpr(jac, cols, targets)
    if len(cols) == 1 and all(t[1].isdigit() for t in targets):
        pairs.extend(float(v) for v in r.values())
    return r


saved = (ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2)
ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2 = -1.0, 2.0, 2.0
ss.block_projection_r2 = recording_bpr
try:
    s = ref.suggest(probe, top_n=100000)
finally:
    ss.SUGGEST_MIN_GAIN, ss.SUGGEST_ABSORPTION_MAX, ss.SUGGEST_GROUP_R2 = saved
    ss.block_projection_r2 = real_bpr
floor = saved[0] * max(s.chi2_red, 1.0)
cands = [(m.path, m.gain, m.absorption) for g in s.groups for m in g.members]
unbounded = {m.path: m.gain_unbounded for g in s.groups for m in g.members}
rec["ungated"] = {
    # the statistic the 2026-12-08 tables were taken on: the gain with the bounds ignored
    "n_over_floor_unbounded": sum(u > floor for u in unbounded.values()),
    "moved_by_bounds": sorted((p, unbounded[p] / floor, g / floor)
                              for p, g, _ in cands if unbounded[p] != g),
    "n_candidates": len(cands),
    "gain_over_floor_top10": sorted((g / floor for _, g, _ in cands), reverse=True)[:10],
    "n_over_floor": sum(g > floor for _, g, _ in cands),
    "absorption_hist": np.histogram([a for *_, a in cands],
                                    bins=[0, 0.5, 0.8, 0.9, 0.93, 0.95, 0.97, 0.99, 1.0001]
                                    )[0].tolist(),
    "absorption_near_cut": sorted((round(a, 4), p, round(g / floor, 2))
                                  for p, g, a in cands if 0.85 <= a <= 0.99),
    "n_pairs": len(pairs),
    "candidates": sorted(((p, g / floor, a) for p, g, a in cands), key=lambda t: -t[1]),
    "pair_rho2_hist": np.histogram(pairs, bins=[0, 0.5, 0.8, 0.9, 0.93, 0.95, 0.97, 0.99,
                                                1.0001])[0].tolist(),
}

# injected faults
free = [p for p in result.parameters
        if p.vary and p.stderr_uncorrected and not p.path.startswith("instrument.background")]
picks = []
for pref in ("instrument.zero_shift", "phases.0.cell.", "phases.0.atoms.", "phases.0.scale"):
    hit = next((p for p in free if p.path.startswith(pref)), None)
    if hit is not None:
        picks.append(hit)
inj = []
for p in picks:
    for k in (1, 2, 3, 4, 6):
        ref.set_values({p.path: p.value + k * p.stderr_uncorrected})
        ref.set_vary([p.path], False)
        s = ref.suggest(probe, top_n=1000, include=[p.path])
        g = next((grp for grp in s.groups if p.path in [m.path for m in grp.members]), None)
        ns = next((m for m in s.non_separable if m.path == p.path), None)
        inj.append({"path": p.path, "k_plain_esd": k, "listed": g is not None,
                    "gain_over_floor": None if g is None else g.gain / s.noise_floor,
                    "delta_bic": None if g is None else g.delta_bic,
                    "non_separable": ns is not None})
        ref.set_vary([p.path], True)
        ref.set_values({p.path: p.value})
rec["injected"] = inj
json.dump(rec, open(out, "w", encoding="utf-8"), indent=1)
print(key, "done", round(fit_s, 1), "s")
