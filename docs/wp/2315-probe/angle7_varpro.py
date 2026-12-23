"""WP-2315 Angle 7: what a warm-started bounded intensity solve costs.

A measurement scaffold, not package code.  ``varpro`` replaces ``lm.minimize``
on a sparse Pawley stage by the same driver over the table columns alone, with
the intensities solved to their bounded minimum (warm from the last point's
values and active set) inside every residual evaluation, and the Kaufman Jacobian projected off the
free ones.  ``joint`` times the shipped driver the same way.

    RIETX_ROOT=$PWD RIETX_TELEMETRY=0 VECLIB_MAXIMUM_THREADS=1 \\
        .venv/bin/python docs/wp/2315-probe/angle7_varpro.py ARM CASE

    ARM   joint | varpro
    CASE  a key of examples/bench_refinement.py, or fap | nac (the acceptance
          protocols, mode "pawley")

Prints CPU seconds and, per stage, the evaluations, the factorisations of each
bounded solve (``f``) and how many intensities changed side since the last one
(``dset``).  The varpro arm builds two whole Jacobians per accepted point,
which a real implementation would not.
"""
import dataclasses, os, sys, time
from pathlib import Path
ROOT = Path(os.environ["RIETX_ROOT"]); sys.path[:0] = [str(ROOT), str(ROOT / "examples")]
import numpy as np
from scipy import sparse
import rietx as rx
from rietx.model import compiled
from rietx.optimize import lm, bccg, least_squares as ls
assert compiled.enabled(); assert rx.__file__.startswith(str(ROOT))
arm, case = sys.argv[1], sys.argv[2]
now = time.process_time
C = dict(factor=0, factor_t=0.0, H=0)
_sf = bccg._sparse_factor
def sf(block):
    t = now(); out = _sf(block); C["factor"] += 1; C["factor_t"] += now() - t; return out
bccg._sparse_factor = sf
solves = []          # one per bounded intensity solve / box step
stages = []
_pcg = bccg.projected_cg
def pcg(H, g, lo, hi, **k):
    f0, ft0, t = C["factor"], C["factor_t"], now()
    y, side = _pcg(H, g, lo, hi, **k)
    solves.append(dict(f=C["factor"] - f0, ft=C["factor_t"] - ft0, t=now() - t,
                       held=int(np.count_nonzero(side)), side=side.copy()))
    return y, side
bccg.projected_cg = pcg
_min = lm.minimize
def reduced(residual, jacobian, x0, *, lo, hi, normal_equations=None, inequalities=None,
            callback=None, on_trial=None, **kw):
    m = N[0]
    T = dict(res=0.0, jac=0.0, ne=0.0, solve=0.0, proj=0.0)
    if normal_equations is None:
        s0 = len(solves); t = now()
        out = _min(residual, jacobian, x0, lo=lo, hi=hi, inequalities=inequalities,
                   callback=callback, on_trial=on_trial, **kw)
        stages.append(dict(n=len(x0), m=m, joint_small=True, t=now() - t)); return out
    cache = {}
    last = [np.asarray(x0[m:], float).copy()]
    nfull = [0]
    warm = [None]
    def at(p):
        key = p.tobytes()
        if key in cache: return cache[key]
        x = np.concatenate([p, last[0]])
        t = now(); r = np.asarray(residual(x)); T["res"] += now() - t
        t = now(); J = np.asarray(jacobian(x)).copy(); T["jac"] += now() - t
        t = now(); A, b = normal_equations(J, r); T["ne"] += now() - t
        nfull[0] += 1
        t = now()
        H = A[m:, m:].tocsr(); g = b[m:]
        d = np.sqrt(np.maximum(H.diagonal(), 0)); d = np.where(d > 0, d, 1.0)
        D = sparse.diags(1 / d); Hs = (D @ H @ D).tocsr()
        y, side = bccg.projected_cg(Hs, g / d, (lo[m:] - last[0]) * d, (hi[m:] - last[0]) * d,
                                    start=warm[0] if warm[0] is not None and WARM else None)
        warm[0] = side
        dI = y / d; I = last[0] + dI; I[side < 0] = lo[m:][side < 0]
        dI = I - last[0]
        T["solve"] += now() - t
        r2 = r + J[:, m:] @ dI
        last[0] = I
        cache.clear() if len(cache) > 3 else None
        cache[key] = (r2, J, A, I, side); return cache[key]
    def res(p): return at(p)[0]
    def jac(p):
        r2, J, A, I, side = at(p)
        t = now()
        F = np.flatnonzero(side == 0)
        HF = A[m:, m:].tocsr()[F][:, F].tocsc()
        d = np.sqrt(HF.diagonal()); d = np.where(d > 0, d, 1.0)
        fac = bccg._factor((sparse.diags(1/d) @ HF @ sparse.diags(1/d)).tocsr(), np.ones(len(F), bool))
        x = np.concatenate([p, I])      # J_p depends on I: rebuild at the solved I
        T["proj"] += now() - t
        t = now(); Jx = np.asarray(jacobian(x)); T["jac"] += now() - t
        t = now()
        B = np.asarray(Jx[:, m:][:, F].T @ Jx[:, :m])
        X = fac.solve(B / d[:, None]) / d[:, None]
        out = Jx[:, :m] - Jx[:, m:][:, F] @ X
        T["proj"] += now() - t
        return out
    iq = [dataclasses.replace(q, T=np.asarray(q.T)[:, :m]) for q in inequalities or []]
    cb = None if callback is None else (lambda p, c: callback(np.concatenate([p, at(p)[3]]), c))
    s0, t0 = len(solves), now()
    out = _min(res, jac, np.asarray(x0[:m]).copy(), lo=lo[:m], hi=hi[:m], inequalities=iq, callback=cb, **kw)
    r2, J, A, I, side = at(out.x)
    x = np.concatenate([out.x, I]); r = np.asarray(residual(x)); J = np.asarray(jacobian(x))
    lin = float(np.max(np.abs(r - r2)))
    act = np.zeros(len(x), np.int8); act[:m] = out.active_mask; act[m:] = side
    stages.append(dict(n=len(x), m=m, nfev=out.nfev, njev=out.njev, inner=nfull[0], term=out.termination,
                       cost=out.cost, t=now() - t0, lin=lin, **{k: round(v, 3) for k, v in T.items()}, s0=s0, s1=len(solves)))
    gs = None if out.gauss_newton_step is None else np.concatenate([out.gauss_newton_step, np.zeros(len(I))])
    return dataclasses.replace(out, x=x, fun=r, jac=J, active_mask=act, cost=0.5 * float(r @ r), gauss_newton_step=gs)
def joint(residual, jacobian, x0, **kw):
    s0, t0 = len(solves), now()
    T = dict(res=0.0, jac=0.0, ne=0.0)
    def w(f, k):
        def g(*a):
            t = now(); o = f(*a); T[k] += now() - t; return o
        return g
    if kw.get("normal_equations"): kw["normal_equations"] = w(kw["normal_equations"], "ne")
    out = _min(w(residual, "res"), w(jacobian, "jac"), x0, **kw)
    stages.append(dict(n=len(x0), m=N[0], nfev=out.nfev, njev=out.njev, term=out.termination, cost=out.cost,
                       t=now() - t0, s0=s0, s1=len(solves), **{k: round(v, 3) for k, v in T.items()}))
    return out
N = [0]
WARM = True
_ds = ls._drive_single
def ds(*a, **k):
    N[0] = k["n_table"]; return _ds(*a, **k)
ls._drive_single = ds
lm.minimize = reduced if arm == "varpro" else joint
def setup():
    if case == "fap":
        from tests.test_acceptance_fap import build_fap_inputs
        d, s, i = build_fap_inputs(); return d, s, i, dict(plan="mccusker_default")
    if case == "nac":
        from tests.test_acceptance_nac import build_nac_inputs
        d, s, i = build_nac_inputs(); return d, s, i, dict(plan="mccusker_default")
    import bench_refinement as b
    S = next(c for c in b.CASES if c.key == case).build()
    return S.data, S.structure, S.instrument, dict(plan=S.plan, two_theta_limits=S.limits)
d, s, i, kw = setup(); solves.clear(); stages.clear(); C.update(factor=0, factor_t=0.0)
t = now(); w = time.perf_counter()
R = rx.Refinement(s, i, history=False).fit(d, mode="pawley", telemetry=False, **kw)
t = now() - t; w = time.perf_counter() - w
print(f"{arm} {case} cpu {t:.2f} wall {w:.2f} Rwp {R.statistics.rwp:.8f} solves {len(solves)} factor {C['factor']} ({C['factor_t']:.2f}s) solve_t {sum(q['t'] for q in solves):.2f}")
for g in stages:
    if "s0" in g:
        q = solves[g.pop("s0"):g.pop("s1")]
        g["solves"] = len(q); g["f"] = [k["f"] for k in q]; g["solve_cpu"] = round(sum(k["t"] for k in q), 2)
        same = [k for k in range(1, len(q)) if len(q[k]["side"]) == len(q[k-1]["side"])]
        g["dset"] = [int(np.count_nonzero(q[k]["side"] != q[k-1]["side"])) for k in same]
    g["t"] = round(g["t"], 2)
    print(" ", g)
