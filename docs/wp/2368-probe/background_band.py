"""WP probe: the background curve's esd in a Pawley fit, and a ridge on the intensities.

Run from a checkout:  python background_band.py ROOT OUT.csv [workers]
Every pattern is simulated (Poisson counts) from public structures in tests/data,
so the true background is known.  The esd is read off the covariance a fit
already keeps (Refinement._answer_covariance), intensities marginalised.
"""
import csv, multiprocessing as mp, sys, time, warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import minimum_filter1d, uniform_filter1d

ROOT = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "tests")]
warnings.simplefilter("ignore")
import rietx as rx  # noqa: E402
import rietx.model.forward as F  # noqa: E402
from rietx.background import arpls, auto_lambda, snip  # noqa: E402
from rietx.model.forward import compile_model  # noqa: E402
from rietx.optimize.least_squares import _pawley_intensity_columns  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.schemas.instrument import (BackgroundChebyshev,  # noqa: E402
                                      BackgroundFixedPlusChebyshev)
from test_large_cell_refinement import NB18W16O93, large_cell_phase  # noqa: E402
from test_schemas import make_lab6  # noqa: E402

assert ROOT in Path(rx.__file__).resolve().parents, rx.__file__
TT = np.arange(3.0, 32.0, 0.01)
BUILD = F.CompiledModel.build_pawley_restraint
#: name: (cell, tanθ width, tallest peak over the mean background, counts in the background)
CASES = {"crowded": ("big", 0.30, 5, 200), "very crowded": ("big", 0.90, 5, 200),
         "tall peaks": ("big", 0.30, 50, 200), "low counts": ("big", 0.30, 5, 15),
         "hump": ("big", 0.30, 5, 200), "few peaks": ("lab6", 0.30, 5, 200)}


def true_background(name, level):
    b = 1.0 + 1.2 * np.exp(-(TT - 3.0) / 7.0)
    if name == "hump":
        b = b + 0.4 * np.exp(-4 * np.log(2) * ((TT - 24.0) / 7.0) ** 2)
    return b * level


def phase(kind, strain, drift=0.0):
    if kind == "big":
        p = large_cell_phase(NB18W16O93, scale=1.0, drift=drift)
    else:
        p = make_lab6().phases[0]
        p.scale.value = 1.0
        for n in "abc":
            getattr(p.cell, n).value *= 1 + drift
    p.lor_size.value, p.lor_strain.value = 0.03, strain
    return p


def instrument(bkg):
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.dispersion = None
    ins.profile.w.value = 0.0016
    ins.background = bkg
    return ins


def simulate(name, seed):
    kind, strain, ratio, level = CASES[name]
    s = rx.Structure(phases=[phase(kind, strain)])
    ins = instrument(BackgroundChebyshev.with_terms(1, vary=False))
    m = compile_model(s, ins, rx.PatternData(two_theta=TT.tolist(), intensity=[1.0] * len(TT)))
    t = ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    pk = pk * ratio * level / pk.max()
    b = true_background(name, level)
    y = np.random.default_rng(seed).poisson(b + pk).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1)).tolist()), b


def ridge(weight, chi2):
    """Wright (2004): weight·χ²·Σ(I/I₀)²-like rows, √(w·χ²/ΣI₀²)·I_k on every on-data intensity."""
    def build(self, overlap=None, ridge=None):
        BUILD(self, overlap, ridge)
        pb = self.pawley
        if pb is None:
            return
        x = self.pawley_x0()
        on = np.ones(pb.n, bool)
        on[pb.off_data] = False
        rows = np.eye(pb.n)[on] * np.sqrt(weight * chi2 / np.sum(x[on] ** 2))
        pb.restraint = rows if pb.restraint is None else np.vstack([pb.restraint, rows])
    return build


def fit(name, data, bkg, free_background=True):
    kind, strain, _, _ = CASES[name]
    s = rx.Structure(phases=[phase(kind, 0.7 * strain, drift=3e-4)])
    S = rx.Stage
    stages = [S("cell", ["phases.*.cell.*"]),
              S("width", ["phases.*.lor_size", "phases.*.lor_strain"])]
    if free_background:
        stages = [S("bkg", ["instrument.background.*"])] + stages
    r = rx.Refinement(s, instrument(bkg), history=False)
    t = time.perf_counter()
    res = r.fit(data, plan=rx.RefinementPlan(stages=stages), mode="pawley", telemetry=False)
    return r, res, time.perf_counter() - t


def band(r):
    """esd of the background curve at each channel, from the kept covariance."""
    _res, table, _th, se, corr, _disc = r._answer_covariance
    col = {p: i for i, p in enumerate(table.free_paths)}
    m = r._model
    idx = [(i, col[p]) for i, p in enumerate(m.bkg_paths) if p in col]
    if not idx:
        return None, 0
    rows, cols = map(list, zip(*idx))
    B = np.asarray(m.bkg_design)[rows]
    s = np.asarray(se)[cols]
    lost = ~np.isfinite(s)
    s = np.where(lost, 0.0, s)
    C = np.asarray(corr)[np.ix_(cols, cols)] * np.outer(s, s)
    return np.sqrt(np.maximum(np.einsum("ij,ik,kj->j", B, C, B), 0)), int(lost.sum())


def data_band(r, res):
    """The same esd from the data rows alone: no smoothness penalty, no ridge.

    Background and intensity columns only (cell and widths held), the
    intensities projected out; unit-χ² esds.
    """
    m, v = r._model, r._answer["values"]
    table = r._answer_covariance[1]
    free = [i for i, p in enumerate(m.bkg_paths) if p in set(table.free_paths)]
    if not free:
        return None
    sw = 1 / np.asarray(m.sigma)
    bases = m.derivative_bases(v, axial_derivs=False, profile_derivs=False)
    J = np.zeros((len(sw) + (0 if m.pawley.restraint is None else len(m.pawley.restraint)), m.pawley.n))
    _pawley_intensity_columns(m, bases, v, sw, J, 0, len(sw))
    J = J[:len(sw)]
    norm = np.linalg.norm(J, axis=0)
    U, s, _ = np.linalg.svd(J[:, norm > 0] / norm[norm > 0], full_matrices=False)
    U = U[:, s > 1e-6 * s[0]]
    B = np.asarray(m.bkg_design)[free]
    A = (B * sw).T
    Q = A - U @ (U.T @ A)
    C = np.linalg.pinv(Q.T @ Q, rcond=1e-14, hermitian=True)
    return np.sqrt(np.maximum(np.einsum("ij,ik,kj->j", B, C, B), 0))


def held(curve, terms=0):
    return BackgroundFixedPlusChebyshev(
        fixed_two_theta=TT.tolist(), fixed_intensity=[float(v) for v in curve],
        chebyshev=BackgroundChebyshev.with_terms(terms or 1, vary=terms > 0))


def estimate(kind, data):
    """A background read off the pattern alone, 1.5° windows where one is needed."""
    y = np.asarray(data.intensity)
    if kind == "snip":
        return snip(y, 75)
    if kind == "arpls":
        return arpls(y, auto_lambda(y))
    ys = uniform_filter1d(y, 9, mode="nearest")          # "trough": running minimum, then mean
    return uniform_filter1d(minimum_filter1d(ys, 151, mode="nearest"), 151, mode="nearest")


def cheb(n, data):
    b = BackgroundChebyshev.with_terms(n)
    b.coefficients[0].value = float(np.percentile(data.intensity, 10))
    return b


def row(name, seed, arm, r, res, dt, b):
    tt = np.asarray(res.two_theta)
    yb = np.asarray(res.y_background)
    bt = np.interp(tt, TT, b)
    end = tt >= 29.0
    mid = (tt >= 15.0) & (tt < 29.0)
    err = 100 * (yb / bt - 1)
    e, lost = band(r)
    d = data_band(r, res)
    P = {p.path: p for p in res.parameters}
    true = phase(*CASES[name][:2])
    ppm = [1e6 * (P[f"phases.0.cell.{a}"].value / getattr(true.cell, a).value - 1) for a in "abc"
           if f"phases.0.cell.{a}" in P]
    sig = [P[f"phases.0.cell.{a}"].stderr for a in "abc" if f"phases.0.cell.{a}" in P]
    z = [p * 1e-6 * getattr(true.cell, a).value / x if x else float("nan")
         for a, p, x in zip("abc", ppm, sig)]
    ls = P.get("phases.0.lor_strain")
    return dict(case=name, seed=seed, arm=arm, rwp=round(100 * res.statistics.rwp, 3),
                err_mid=round(err[mid].mean(), 2), err_end=round(err[end].mean(), 2),
                worst=round(err.min(), 1), below_zero=int((yb < 0).sum()),
                esd_end=None if e is None else round(100 * float((e / bt)[end].mean()), 2),
                esd_max=None if e is None else round(100 * float((e / bt).max()), 2),
                data_esd_end=None if d is None else round(100 * float((d / bt)[end].mean()), 2),
                data_esd_max=None if d is None else round(100 * float((d / bt).max()), 2),
                lost=lost, cell_z=" ".join(f"{v:+.2f}" for v in z),
                strain=None if ls is None else round(ls.value, 4),
                strain_esd=None if ls is None or ls.stderr is None else round(ls.stderr, 4),
                strain_true=CASES[name][1], status=res.status, seconds=round(dt, 1),
                codes=" ".join(sorted({d.code for d in res.diagnostics if d.level != "info"})))


def work(job):
    name, seed, arm = job
    out = []
    try:
        data, b = simulate(name, seed)
        if arm == "true, held":
            out.append(row(name, seed, arm, *fit(name, data, held(b), False), b))
        elif arm.startswith("chebyshev"):
            out.append(row(name, seed, arm, *fit(name, data, cheb(int(arm.split()[1]), data)), b))
        elif arm.endswith("+ line"):
            bkg = held(estimate(arm.split()[0], data), 2)
            out.append(row(name, seed, arm, *fit(name, data, bkg), b))
        elif arm == "auto p-spline":
            out.append(row(name, seed, arm,
                           *fit(name, data, rx.auto_background(data, seed=True).background), b))
        else:
            w = float(arm.split()[1])
            _, res, _ = fit(name, data, cheb(13, data))
            chi2 = float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())
            F.CompiledModel.build_pawley_restraint = ridge(w, chi2)
            r, res, dt = fit(name, data, cheb(13, data))
            out.append(row(name, seed, f"ridge {w:g}, kept on", r, res, dt, b))
            F.CompiledModel.build_pawley_restraint = BUILD
            curve = np.interp(TT, np.asarray(res.two_theta), np.asarray(res.y_background))
            out.append(row(name, seed, f"ridge {w:g}, then held", *fit(name, data, held(curve), False), b))
    except Exception as exc:  # noqa: BLE001 - a probe records its failures
        F.CompiledModel.build_pawley_restraint = BUILD
        out.append(dict(case=name, seed=seed, arm=arm, status="FAILED " + repr(exc)[:200]))
    return out


if __name__ == "__main__":
    seeds = range(1, 6)
    arms = ["true, held", "chebyshev 4", "chebyshev 13", "auto p-spline",
            "snip + line", "arpls + line", "trough + line", "ridge 0.01", "ridge 0.1", "ridge 0.3", "ridge 1", "ridge 3"]
    jobs = [(c, s, a) for s in seeds for c in CASES for a in arms]
    fields = list(dict.fromkeys(k for k in (
        "case seed arm rwp err_mid err_end worst below_zero esd_end esd_max data_esd_end data_esd_max lost cell_z strain "
        "strain_esd strain_true status seconds codes").split()))
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    with open(sys.argv[2], "w", newline="", encoding="utf-8") as fh, \
            ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as ex:
        w = csv.DictWriter(fh, fields)
        w.writeheader()
        for got in ex.map(work, jobs):
            w.writerows(got)
            fh.flush()
