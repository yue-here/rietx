"""Fits behind the WP-2368 decision-5 figures, 2026-12-11.

python decision5_fits.py ROOT OUT.pkl [only-case]

Seven cases, three backgrounds each, a Pawley fit with and without the shift test (ridge w = 0.3),
and a reference background per case: the truth for the three simulated cases, rietx's Rietveld fit
for the real ones, none for lactose (no structure in the tutorial).
"""
import multiprocessing as mp
import os
import pickle
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

if len(sys.argv) > 2:
    os.environ["F2368_ROOT"], os.environ["F2368_OUT"] = sys.argv[1], sys.argv[2]
    os.environ["F2368_ONLY"] = sys.argv[3] if len(sys.argv) > 3 else ""
ROOT = Path(os.environ["F2368_ROOT"]).resolve()
OUT = Path(os.environ["F2368_OUT"])
ONLY = os.environ["F2368_ONLY"] or None
PROBE = ROOT / "docs" / "wp" / "2368-probe"
sys.argv = [sys.argv[0], str(ROOT)]          # background_band reads argv[1]; real_patterns argv[2]
sys.path[:0] = [str(PROBE)]
warnings.simplefilter("ignore")

import background_band as B  # noqa: E402
import numpy as np  # noqa: E402
import real_patterns as R  # noqa: E402

import rietx as rx  # noqa: E402
import rietx.model.forward as F  # noqa: E402
from rietx.io.projects.gsas2 import instprm_factor  # noqa: E402

G2 = Path(os.environ.get("F2368_G2", "g2tut"))   # a sparse clone of AdvancedPhotonSource/GSAS-II-tutorials
SIM = ("crowded", "very crowded", "few peaks")
REAL = ("pbso4 xray", "pbso4 neutron", "ba2fesbse5 200K", "garnet neutron")
SIM_ARMS = ("chebyshev 4", "chebyshev 13", "auto p-spline")
REAL_ARMS = ("chebyshev 6", "chebyshev 13", "auto p-spline")
P = R._p


def garnet():
    data = rx.read_pattern(G2 / "CWNeutron/data/garnet.raw")
    atoms = [("Y1", "Y", 0.125, 0.0, 0.25, 0.4), ("Fe1", "Fe", 0.0, 0.0, 0.0, 0.4),
             ("Al1", "Al", 0.375, 0.0, 0.25, 0.4), ("O1", "O", -0.029, 0.054, 0.150, 0.6)]
    phase = rx.Phase(name="garnet", space_group="I a -3 d",
                     cell=rx.Cell(a=P(12.18), b=P(12.18), c=P(12.18),
                                  alpha=P(90.0), beta=P(90.0), gamma=P(90.0)),
                     atoms=[rx.Atom(label=lab, species=sp, x=P(x), y=P(y), z=P(z), occ=P(1.0),
                                    biso=P(b, unit="A^2")) for lab, sp, x, y, z, b in atoms])
    ins = rx.Instrument.constant_wavelength_neutron(1.909)
    for k, v in zip("uvw", (354.031, -760.404, 651.592)):       # inst_d1a.prm, GSAS type 1
        getattr(ins.profile, k).value = v / instprm_factor(k.upper())
    return data, rx.Structure(phases=[phase]), ins, None


LAMBDA_LACTOSE = float(__import__("os").environ.get("LACTOSE_LAMBDA", "1.148407"))


def lactose():
    data = rx.read_pattern(G2 / "MCsimanneal/data/x3lactos.xye")
    # alpha-lactose monohydrate, P 21 (Fries, Rao & Sundaralingam 1971); a dummy atom, Pawley only
    phase = rx.Phase(name="lactose", space_group="P 1 21 1",
                     cell=rx.Cell(a=P(7.982), b=P(21.562), c=P(4.824),
                                  alpha=P(90.0), beta=P(109.57), gamma=P(90.0)),
                     atoms=[rx.Atom(label="C1", species="C", x=P(0.1), y=P(0.1), z=P(0.1),
                                    occ=P(1.0), biso=P(3.0, unit="A^2"))])
    ins = rx.Instrument.debye_scherrer(wavelength=LAMBDA_LACTOSE)
    ins.source.dispersion = None
    terms = {"U": 5.9840407759, "V": -1.28771353531, "W": 0.118521878603}   # BNL-I/II.instprm
    for k in "uvw":
        getattr(ins.profile, k).value = terms[k.upper()] / instprm_factor(k.upper())
    ins.profile.x.value, ins.profile.y.value = 0.0, 0.044
    return data, rx.Structure(phases=[phase]), ins, None


_inputs = R.inputs


def inputs(name):
    if name == "garnet neutron":
        return garnet()
    if name == "lactose xray":
        return lactose()
    return _inputs(name)


R.inputs = inputs


def pawley_plan():
    bkg = ["phases.*.scale", "instrument.background.*"]
    cell = bkg + ["instrument.zero_shift", "phases.*.cell.*"]
    width = cell + ["instrument.profile.u", "instrument.profile.v", "instrument.profile.w",
                    "phases.*.lor_size", "phases.*.lor_strain"]
    return rx.RefinementPlan(stages=[rx.Stage(n, p, max_iter=200) for n, p in
                                     (("scale_bkg", bkg), ("cell", cell), ("widths", width))])


def chi2(res):
    return float((((np.asarray(res.y_obs) - np.asarray(res.y_calc)) / np.asarray(res.sigma)) ** 2).sum())


def curves(r, res):
    return dict(tt=np.asarray(res.two_theta), y=np.asarray(res.y_obs), yc=np.asarray(res.y_calc),
                yb=np.asarray(res.y_background), esd=B.data_band(r, res),
                rwp=100 * res.statistics.rwp, status=res.status)


def sim_fit(name, data, arm):
    if arm.startswith("chebyshev"):
        return B.fit(name, data, B.cheb(int(arm.split()[1]), data))
    return B.fit(name, data, rx.auto_background(data, seed=True).background)


def real_fit(name, arm):
    data, s, ins, _ = inputs(name)
    ins.background = R.background(arm, data)
    r = rx.Refinement(s, ins, history=False)
    res = r.fit(data, plan=pawley_plan() if name == "lactose xray" else R.plan(), mode="pawley",
                telemetry=False)
    return r, res, data


def job(args):
    name, arm = args
    try:
        if name in SIM:
            data, truth = B.simulate(name, 1)
            r, res, _ = sim_fit(name, data, arm)
            out = curves(r, res)
            F.CompiledModel.build_pawley_restraint = B.ridge(0.3, chi2(res))
            try:
                _, rres, _ = sim_fit(name, data, arm)
            finally:
                F.CompiledModel.build_pawley_restraint = B.BUILD
        else:
            r, res, _ = real_fit(name, arm)
            out = curves(r, res)
            F.CompiledModel.build_pawley_restraint = B.ridge(0.3, chi2(res))
            try:
                _, rres, _ = real_fit(name, arm)
            finally:
                F.CompiledModel.build_pawley_restraint = B.BUILD
        out["yb_ridge"] = np.asarray(rres.y_background)
        return (name, arm), out
    except Exception as exc:  # noqa: BLE001 - scratch records its failures
        F.CompiledModel.build_pawley_restraint = B.BUILD
        return (name, arm), dict(error=repr(exc)[:300])


def reference(name):
    try:
        if name in SIM:
            data, truth = B.simulate(name, 1)
            r, res, _ = B.fit(name, data, B.held(truth), False)
            return name, dict(kind="truth", tt=np.asarray(B.TT), ref=truth,
                              crowd=R.crowding(r, res)[0])
        if name == "lactose xray":
            r, res, _ = real_fit(name, "chebyshev 13")
            return name, dict(kind=None, crowd=R.crowding(r, res)[0], rwp=100 * res.statistics.rwp)
        r, res, _ = R.run(name, "rietveld", "chebyshev 13")
        return name, dict(kind="Rietveld", tt=np.asarray(res.two_theta), ref=np.asarray(res.y_background),
                          y=np.asarray(res.y_obs), yc=np.asarray(res.y_calc),
                          rwp=100 * res.statistics.rwp, crowd=R.crowding(r, res)[0])
    except Exception as exc:  # noqa: BLE001
        return name, dict(error=repr(exc)[:300])


if __name__ == "__main__":
    names = [n for n in SIM + REAL if ONLY is None or n == ONLY]
    jobs = [(n, a) for n in names for a in (SIM_ARMS if n in SIM else REAL_ARMS)]
    with ProcessPoolExecutor(4, mp_context=mp.get_context("spawn")) as ex:
        refs = dict(ex.map(reference, names))
        fits = dict(ex.map(job, jobs))
    OUT.write_bytes(pickle.dumps(dict(refs=refs, fits=fits)))
    for n, v in refs.items():
        print(n, {k: v[k] for k in v if k in ("kind", "rwp", "crowd", "error")})
    for k, v in fits.items():
        print(k, v.get("error") or f"Rwp {v['rwp']:.2f} {v['status']}")
