"""Task 1: both checks and both remedies on real public patterns the filing probe did not use.

python real_patterns.py ROOT [PLOT_DIR]

PbSO4 from GSAS-II's CIF tutorial (`tests/data/gsas2_pbso4.gpx`, its laboratory Cu Ka
histogram and its constant-wavelength neutron one), and Ba2FeSbSe5 at 200 K (LLB G4.1,
`tests/data/llb_g41_ba2fesbse5_200K.xy`).  Every curve is compared with rietx's Rietveld fit of
the same pattern, a reference and not a truth.  For PbSO4, GSAS-II's own converged background
(stored in the tutorial file) is a second reference.  "Crowding" is the median count of other
reflections whose primary-line position falls inside a reflection's Altomare interval
(2theta +- 2 FWHM, widened over the doublet), over reflections in the last 10 % of the range.
"""
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import background_band as B
import numpy as np

import rietx as rx
import rietx.model.forward as F
from rietx.io.projects.gsas2 import _read_tree, instprm_factor, read_gsas2_gpx, to_structure
from rietx.optimize.statistics import _reflection_peaks
from rietx.schemas.common import Parameter

DATA = B.ROOT / "tests" / "data"
PLOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
PATTERNS = ("pbso4 xray", "pbso4 neutron", "ba2fesbse5 200K")
ARMS = ("chebyshev 6", "chebyshev 13", "auto p-spline")
W = (0.1, 0.3, 1.0)
#: Wang, Greenfield & Kovnir (2016), as tests/test_magnetic_series.py quotes them
BA_ATOMS = [("Ba1", "Ba", 0.17567, -0.00762, 0.37692, 0.0127),
            ("Sb1", "Sb", 0.02806, 0.25, 0.01240, 0.0133),
            ("Se1", "Se", -0.05782, -0.03987, 0.18326, 0.0133),
            ("Se2", "Se", 0.00716, -0.25, 0.54270, 0.0131),
            ("Se3", "Se", 0.21724, 0.25, 0.11656, 0.0129),
            ("Se4", "Se", 0.27926, 0.25, 0.60793, 0.0129),
            ("Fe1", "Fe", 0.09763, 0.25, 0.66698, 0.0107)]


def _p(v, **kw):
    return Parameter(value=v, **kw)


def pbso4(which):
    path = DATA / "gsas2_pbso4.gpx"
    model = read_gsas2_gpx(path)
    label = {"neutron": "PWDR PBSO4.CWN Bank 1", "xray": "PWDR PBSO4.XRA Bank 1"}[which]
    arr = next(item[0][1][1] for item in _read_tree(path) if item[0][0] == label)
    x, y, w, _, ybkg = (np.asarray(a, float) for a in arr[:5])
    h = next(h for h in model.histograms if h.kind == ("PNC" if which == "neutron" else "PXC"))
    keep = (x >= h.limits[0]) & (x <= h.limits[1]) & (w > 0)
    data = rx.PatternData(two_theta=x[keep].tolist(), intensity=y[keep].tolist(),
                          sigma=(1 / np.sqrt(w[keep])).tolist())
    s = to_structure(model)
    phase = s.phases[0]
    for n in ("a", "b", "c", "alpha", "beta", "gamma"):
        getattr(phase.cell, n).vary = None      # left to the plan (False until WP-2341)
    for atom in phase.atoms:
        for n in ("x", "y", "z", "occ", "biso"):
            getattr(atom, n).vary = None
    phase.scale = _p(1e-3, min=0.0)
    phase.lor_size, phase.lor_strain = _p(0.02, min=0.0), _p(0.02, min=0.0)
    terms = h.by_name()
    if which == "xray":
        ins = rx.Instrument.bragg_brentano()
        ins.source.lines[0].wavelength, ins.source.lines[1].wavelength = h.wavelengths
        ins.source.lines[1].weight.value = terms["I(L2)/I(L1)"].value
        ins.source.polarization.value = terms["Polariz."].value    # GSAS-II's K, rietx's convention
    else:
        ins = rx.Instrument.constant_wavelength_neutron(h.wavelengths[0])
    for k in "uvw":                    # a Gaussian variance in centidegrees² to a FWHM² in degrees²
        getattr(ins.profile, k).value = terms[k.upper()].value / instprm_factor(k.upper())
    return data, s, ins, ybkg[keep]


def ba2fesbse5():
    data = rx.read_pattern(DATA / "llb_g41_ba2fesbse5_200K.xy").model_copy(
        update={"excluded_regions": [(0.0, 5.2)]})
    phase = rx.Phase(
        name="Ba2FeSbSe5", space_group="P n m a",
        cell=rx.Cell(a=_p(12.650), b=_p(9.140), c=_p(9.170),
                     alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0)),
        atoms=[rx.Atom(label=lab, species=sp, x=_p(x), y=_p(y), z=_p(z), occ=_p(1.0),
                       biso=_p(u * 8 * np.pi ** 2, unit="A^2"))
               for lab, sp, x, y, z, u in BA_ATOMS])
    ins = rx.Instrument.constant_wavelength_neutron(2.426)
    ins.profile.w.value, ins.profile.x.value = 0.0025, 0.0
    return data, rx.Structure(phases=[phase]), ins, None


def inputs(name):
    return ba2fesbse5() if name.startswith("ba2") else pbso4(name.split()[1])


def plan():
    bkg = ["phases.*.scale", "instrument.background.*"]
    cell = bkg + ["instrument.zero_shift", "phases.*.cell.*"]
    width = cell + ["instrument.profile.u", "instrument.profile.v", "instrument.profile.w",
                    "phases.*.lor_size", "phases.*.lor_strain"]
    coords = width + ["phases.*.atoms.*.dof.*"]
    return rx.RefinementPlan(stages=[
        rx.Stage(n, p, max_iter=200) for n, p in (
            ("scale_bkg", bkg), ("cell", cell), ("widths", width), ("coords", coords),
            ("biso", coords + ["phases.*.atoms.*.biso"]))])


def background(arm, data):
    if arm == "auto p-spline":
        return rx.auto_background(data, seed=True).background
    return B.cheb(int(arm.split()[1]), data)


def run(name, mode, arm="chebyshev 6", bkg=None, hold=False):
    data, s, ins, _ = inputs(name)
    ins.background = bkg if bkg is not None else background(arm, data)
    r = rx.Refinement(s, ins, history=False)
    if hold:
        r.hold("instrument.background.*")
    t = time.perf_counter()
    res = r.fit(data, plan=plan(), mode=mode, telemetry=False)
    return r, res, time.perf_counter() - t


def fixed(tt, curve):
    return B.BackgroundFixedPlusChebyshev(
        fixed_two_theta=[float(v) for v in tt], fixed_intensity=[float(v) for v in curve],
        chebyshev=B.BackgroundChebyshev.with_terms(1, vary=False))


def chi2(res):
    return float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())


def crowding(r, res):
    peaks = _reflection_peaks(r._model, r._answer["values"])
    lo = np.array([p[0] for p in peaks])
    hi = np.array([p[1] for p in peaks])
    pos = np.array([p[2][0][0] for p in peaks])
    tt = np.asarray(res.two_theta)
    end = pos >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    n = [int(((pos >= lo[k]) & (pos <= hi[k])).sum()) - 1 for k in np.flatnonzero(end)]
    return float(np.median(n)) if n else 0.0, int(end.sum()), len(pos)


def plot(res, tag):
    if PLOTS is not None:
        PLOTS.mkdir(parents=True, exist_ok=True)
        from rietx.viz.plots import plot_result
        tt = np.asarray(res.two_theta)
        plot_result(res, path=PLOTS / f"{tag}.png")
        plot_result(res, path=PLOTS / f"{tag}_end.png",
                    two_theta_limits=(float(tt[-1] - 0.1 * (tt[-1] - tt[0])), float(tt[-1])))


def pawley_arm(job):
    name, arm = job
    rr, rres, _ = run(name, "rietveld")
    ref = np.asarray(rres.y_background)
    tt = np.asarray(rres.two_theta)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    r, res, s = run(name, "pawley", arm)
    plot(res, f"{name.replace(' ', '_')}_pawley_{arm.replace(' ', '_')}")
    yb = np.asarray(res.y_background)
    t = time.perf_counter()
    d = B.data_band(r, res)
    ms = 1e3 * (time.perf_counter() - t)
    k, _ = B.band(r)
    c0 = chi2(res)
    out = dict(err=100 * (yb / ref - 1)[end].mean(), rwp=100 * res.statistics.rwp,
               kept=100 * (k / ref)[end].mean(), data=100 * (d / ref)[end].mean(),
               data_max=100 * (d / ref).max(), fit_s=s, esd_ms=ms, shift={}, held={})
    for w in W:
        F.CompiledModel.build_pawley_restraint = B.ridge(w, c0)
        try:
            _, pres, _ = run(name, "pawley", arm)
        finally:
            F.CompiledModel.build_pawley_restraint = B.BUILD
        pb = np.asarray(pres.y_background)
        out["shift"][w] = 100 * ((pb - yb) / ref)[end].mean()
        _, hres, _ = run(name, "pawley", bkg=fixed(pres.two_theta, pb), hold=True)
        out["held"][w] = (100 * (np.asarray(hres.y_background) / ref - 1)[end].mean(),
                          100 * hres.statistics.rwp)
    return job, out


def rietveld(name):
    r, res, s = run(name, "rietveld")
    plot(res, f"{name.replace(' ', '_')}_rietveld")
    _, _, _, gsas = inputs(name)
    tt = np.asarray(res.two_theta)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    assert gsas is None or len(gsas) == len(tt), (len(gsas), len(tt))      # one grid, or no comparison
    vs_gsas = None if gsas is None else 100 * (np.asarray(res.y_background) / gsas - 1)[end].mean()
    y = np.asarray(res.y_obs)
    yb = np.asarray(res.y_background)
    data, *_ = inputs(name)
    _, a, _ = run(name, "pawley", bkg=fixed(data.two_theta, B.estimate("arpls", data)), hold=True)
    arpls_end = 100 * (np.asarray(a.y_background) / yb - 1)[end].mean()
    return name, dict(rwp=100 * res.statistics.rwp, crowd=crowding(r, res), vs_gsas=vs_gsas,
                      counts_end=float(np.median(yb[end])), peak_over_bkg=float((y - yb).max() / np.median(yb)),
                      arpls=arpls_end, arpls_rwp=100 * a.statistics.rwp, fit_s=s)


def probe_crowding(name):
    data, b = B.simulate(name, 1)
    r, res, _ = B.fit(name, data, B.held(b), False)
    return name, crowding(r, res)


if __name__ == "__main__":
    with ProcessPoolExecutor(6, mp_context=mp.get_context("spawn")) as ex:
        sims = list(ex.map(probe_crowding, ("crowded", "very crowded", "few peaks")))
        riet = list(ex.map(rietveld, PATTERNS))
        arms = list(ex.map(pawley_arm, [(n, a) for n in PATTERNS for a in ARMS]))
    for name, (c, n_end, n) in sims:
        print(f"probe {name:15s} crowding {c:5.1f} over {n_end} end reflections of {n}")
    for name, v in riet:
        c, n_end, n = v["crowd"]
        print(f"{name:16s} Rietveld Rwp {v['rwp']:5.2f}  crowding {c:5.1f} over {n_end} end reflections of {n}"
              f"  end background {v['counts_end']:.0f} counts, tallest peak {v['peak_over_bkg']:.0f}x"
              + ("" if v["vs_gsas"] is None else f"  rietx vs GSAS-II background at the end {v['vs_gsas']:+.1f}%")
              + f"  arPLS held: end {v['arpls']:+.1f}% Rwp {v['arpls_rwp']:.2f}  ({v['fit_s']:.1f} s)")
    for (name, arm), v in arms:
        print(f"{name:16s} {arm:14s} Rwp {v['rwp']:5.2f} end {v['err']:+7.1f}%  kept esd {v['kept']:6.2f}%"
              f"  data-only {v['data']:7.2f}% (max {v['data_max']:7.2f}%)  fit {v['fit_s']:.1f} s esd {v['esd_ms']:.0f} ms")
        print("    shift " + "  ".join(f"w {w}: {s:+6.2f}%" for w, s in v["shift"].items())
              + "  | then held: " + "  ".join(f"w {w}: end {e:+6.1f}% Rwp {q:.2f}" for w, (e, q) in v["held"].items()))
