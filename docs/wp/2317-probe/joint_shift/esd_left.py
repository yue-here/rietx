"""How wide an esd reads with a known fraction of chi2 still to come (#2721).

usage: python esd_left.py [KEY ...]     KEY of ``../r6/measure.py``'s fixtures, or nio,
                                        or nio-long (3.2 times the points, all background)

Each fit is solved, then moved off its answer until the linear model says the
next step would lower chi2 by a fraction f, and its esds are read there with no
step taken (a shift test that passes at once).  The move is along the direction
the data determine best for its size in esds, since that is where a large fall
hides under small shifts.  ``shift`` is the largest move of one parameter over
its esd: the 0.1-esd test passes only below 0.1, so above it this case cannot
arise.  ``plain`` is ``stderr_uncorrected``; ``reported`` is ``stderr``, with the
Berar-Lelann factor.  Both are the worst change over the free parameters.

2026-12-31 to 2027-01-01, srm660c gives no usable reading: one esd differs by
over 100 % at every f, 0.001 included, so the fit read there is another one.
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("RIETX_TELEMETRY", "0")

import measure  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402


def nio(first=32.0):
    sys.path.insert(0, str(measure.HERE.parents[3]))
    from rietx.schemas import PatternData
    from tests.test_shift_stop import _CORRELATED, _nio

    tt = np.arange(first, 46.0, 0.01)

    def pattern(y):
        return PatternData(two_theta=tt.tolist(), intensity=np.asarray(y, float).tolist())

    k = 4e6 / (np.max(_nio(1.0, 0.4, 0.6, history=False)
                      .predict(pattern(np.ones(len(tt))))) - 100.0)
    y = np.random.default_rng(3).poisson(_nio(k, 0.4, 0.6, history=False)
                                         .predict(pattern(np.ones(len(tt)))))
    return _nio(k, 0.4, 0.6, history=False), pattern(y), rx.RefinementPlan(stages=[_CORRELATED]), {}


def fixture(key):
    if key.startswith("nio"):
        return nio(1.0 if key == "nio-long" else 32.0)
    structure, ins, data, plan, kw, prepare = measure.r6.FIXTURES[key]()
    ref = rx.Refinement(structure, ins, history=False)
    if prepare is not None:
        prepare(ref)
    return ref, data, plan, kw


def esds(result):
    return {p.path: (p.value, p.stderr, p.stderr_uncorrected) for p in result.parameters
            if p.vary and p.stderr and p.stderr_uncorrected and np.isfinite(p.stderr)}


for key in sys.argv[1:] or ["nio"]:
    ref, data, plan, kw = fixture(key)
    fit = ref.fit(data, plan=plan, telemetry=False, **kw)
    here = {"two_theta_limits": kw["two_theta_limits"]} if "two_theta_limits" in kw else {}
    here["mode"] = kw.get("mode", "rietveld")
    stage = rx.Stage("read", sorted(esds(fit)))
    # solved again as it is read below, so both stand on the same peak windows
    for _ in range(3):
        fit = ref.run_stage(data, stage, shift_over_esd_tol=None, telemetry=False, **here)
    at = esds(fit)
    m = fit.identifiability.correlation
    n = len(m.paths)
    rho = np.zeros((n, n))
    rho[np.tril_indices(n)] = [np.nan if x is None else x for x in m.lower]
    rho = rho + np.tril(rho, -1).T
    keep = [i for i, p in enumerate(m.paths) if p in at and np.isfinite(rho[i]).sum() > 1]
    keep = [i for i in keep if np.isfinite(rho[i, keep]).all()]
    paths = [m.paths[i] for i in keep]
    w, v = np.linalg.eigh(rho[np.ix_(keep, keep)])
    i = int(np.argmin(np.where(w > 1e-9, w, np.inf)))
    dof = fit.statistics.n_points - fit.statistics.n_free_parameters
    start = {p: at[p][0] for p in paths}
    print(f"{key}: {n} free, {dof} points less parameters, chi2_red {fit.statistics.chi2:.4f}, "
          f"esd factor {fit.statistics.esd_inflation:.3f}", flush=True)
    for f in (0.001, 0.005, 0.01, 0.02, 0.05, 0.12):
        # Delta' A Delta / S = (z'z/w)/dof for Delta = esd * z along an eigenvector
        z = v[:, i] * np.sqrt(f / (1.0 - f) * dof * w[i])
        for sign in (1.0, -1.0):
            try:
                ref.set_values({p: start[p] + sign * z[j] * at[p][2] for j, p in enumerate(paths)})
                r = ref.run_stage(data, stage, shift_over_esd_tol=1e9, predicted_chi2_reduction_tol=None,
                                  telemetry=False, **here)
            except Exception as exc:
                print(f"  f {f:.3f} {sign:+.0f}  {type(exc).__name__}: {str(exc)[:110]}")
                continue
            got, s = esds(r), r.stages[-1]
            wid = [(got[p][1] / at[p][1] - 1, got[p][2] / at[p][2] - 1) for p in paths if p in got]
            rep, pln = (max((x[c] for x in wid), key=abs) for c in (0, 1))
            print(f"  f {f:.3f} {sign:+.0f}  shift {np.abs(z).max():.3f}  predicted "
                  f"{s.predicted_chi2_reduction:.4f} steps {s.n_iterations}  chi2_red "
                  f"{r.statistics.chi2:.4f}  reported {rep:+.2%}  plain {pln:+.2%}  "
                  f"factor {r.statistics.esd_inflation / fit.statistics.esd_inflation - 1:+.2%}",
                  flush=True)
