"""Task 2's measurements of the data-only esd, made before any surface exists.

python esd_checks.py ROOT

1. Identity: `background_band.data_band` projects the intensities out with an SVD.  Here the same
   number comes from a brute-force inverse of the data rows' whole normal matrix (background and
   intensity columns), the background block read off it.
2. Coverage: over 40 noise seeds, the esd against the seed-to-seed scatter of the fitted
   background.  Reported for all seeds, and for the seeds where no on-data intensity sits on its
   zero bound.
3. Cost: one data-only esd on the largest cell in tests/data, at wavelengths that put from
   several hundred to several thousand reflections on the pattern.
"""
import multiprocessing as mp
import time
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import numpy as np

import rietx as rx
from rietx.optimize.least_squares import _pawley_intensity_columns

SEEDS = range(1, 41)


def brute(r, res):
    """The background esd from inv([B·w | J_I]ᵀ[B·w | J_I]), data rows only, unit χ²."""
    m, v = r._model, r._answer["values"]
    table = r._answer_covariance[1]
    free = [i for i, p in enumerate(m.bkg_paths) if p in set(table.free_paths)]
    sw = 1 / np.asarray(m.sigma)
    bases = m.derivative_bases(v, axial_derivs=False, profile_derivs=False)
    J = np.zeros((len(sw) + (0 if m.pawley.restraint is None else len(m.pawley.restraint)), m.pawley.n))
    _pawley_intensity_columns(m, bases, v, sw, J, 0, len(sw))
    J = J[:len(sw)]
    J = J[:, np.linalg.norm(J, axis=0) > 0]
    Bd = np.asarray(m.bkg_design)[free]
    M = np.hstack([(Bd * sw).T, J])
    d = 1 / np.linalg.norm(M, axis=0)                   # Jacobi equilibration, then a plain inverse
    N = (M * d).T @ (M * d)
    C = np.linalg.inv(N) * np.outer(d, d)
    nb = len(free)
    Cb = C[:nb, :nb]
    return np.sqrt(np.maximum(np.einsum("ij,ik,kj->j", Bd, Cb, Bd), 0)), float(np.linalg.cond(N))


def on_bound(r):
    pb = r._model.pawley
    x = r._model.pawley_x0()
    on = np.ones(pb.n, bool)
    on[pb.off_data] = False
    return int((x[on] <= 1e-9 * x[on].max()).sum())


def identity(job):
    name, arm = job
    data, b = B.simulate(name, 1)
    r, res, _ = B.fit(name, data, B.cheb(int(arm.split()[1]), data))
    d = B.data_band(r, res)
    e, cond = brute(r, res)
    return job, float(np.max(np.abs(d / e - 1))), cond


def coverage(job):
    name, arm, seed = job
    data, b = B.simulate(name, seed)
    r, res, _ = B.fit(name, data, B.cheb(int(arm.split()[1]), data))
    return job, np.asarray(res.two_theta), np.asarray(res.y_background), B.data_band(r, res), on_bound(r)


def cost(wavelength):
    """The largest cell in tests/data over 3-32°: how many columns, and what one esd costs.

    The fit is one LM step of a background-only stage, since the esd's cost does not depend on
    convergence and a converged Pawley fit on several thousand reflections runs for tens of
    minutes here (measured: still running after 25 min at 0.4 Å).
    """
    from test_large_cell_refinement import NB18W16O93, large_cell_phase
    tt = np.arange(3.0, 32.0, 0.005)
    p = large_cell_phase(NB18W16O93, scale=1.0)
    s = rx.Structure(phases=[p])
    ins = rx.Instrument.debye_scherrer(wavelength=wavelength)
    ins.source.dispersion = None
    ins.profile.w.value = 0.0004
    ins.background = B.BackgroundChebyshev.with_terms(1, vary=False)
    m = B.compile_model(s, ins, rx.PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt)))
    t = B.ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    y = np.random.default_rng(1).poisson(200 * (1 + pk * 5 / pk.max())).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(), sigma=np.sqrt(np.maximum(y, 1)).tolist())
    ins.background = B.cheb(13, data)
    r = rx.Refinement(s, ins, history=False)
    t0 = time.perf_counter()
    res = r.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("bkg", ["instrument.background.*"], max_iter=1)]),
                mode="pawley", telemetry=False)
    fit_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    B.data_band(r, res)
    return wavelength, r._model.pawley.n, len(tt), fit_s, time.perf_counter() - t0


if __name__ == "__main__":
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        for (name, arm), worst, cond in ex.map(identity, [(n, a) for n in ("few peaks", "crowded")
                                                         for a in ("chebyshev 4", "chebyshev 13")]):
            print(f"identity {name:10s} {arm:13s} max |SVD/inverse - 1| {worst:.1e}  cond(N) {cond:.1e}", flush=True)
        jobs = [(n, a, s) for n in ("few peaks", "crowded") for a in ("chebyshev 4", "chebyshev 13") for s in SEEDS]
        got = {}
        for (name, arm, _), tt, yb, d, nb in ex.map(coverage, jobs):
            got.setdefault((name, arm), []).append((tt, yb, d, nb))
        for (name, arm), runs in got.items():
            tt = runs[0][0]
            for label, keep in (("all seeds", runs), ("no bound", [x for x in runs if x[3] == 0])):
                if len(keep) < 5:
                    print(f"coverage {name:10s} {arm:13s} {label:9s} only {len(keep)} seeds", flush=True)
                    continue
                yb = np.array([x[1] for x in keep])
                d = np.median([x[2] for x in keep], axis=0)
                ratio = d / yb.std(axis=0, ddof=1)
                end = tt >= 29.0
                print(f"coverage {name:10s} {arm:13s} {label:9s} {len(keep):2d} seeds: esd / scatter "
                      f"median {np.median(ratio):.2f} [{np.percentile(ratio, 5):.2f}, {np.percentile(ratio, 95):.2f}]"
                      f" end {np.median(ratio[end]):.2f}; intensities on the bound per fit, median "
                      f"{np.median([x[3] for x in runs]):.0f}", flush=True)
    for lam in (0.7, 0.55, 0.45):          # one at a time, so the timings do not share the cores
        lam, n, npts, fit_s, esd_s = cost(lam)
        print(f"cost at {lam} A: {n} intensity columns, {npts} points: one-step Pawley fit {fit_s:.1f} s,"
              f" data-only esd {esd_s:.2f} s", flush=True)
