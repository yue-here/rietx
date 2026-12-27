"""Why restrained Pawley distorts NAC's cubic cell described as monoclinic.

The 7th session found that NAC's cubic I cell, offered as monoclinic P with
β 90.003°, lands β 90.065(4)° under restrained Pawley: 14.6 esd from the cubic
90°, with no warning.  This probe tests the candidate mechanisms one reading at
a time.  Every fit is the Pawley fit a GUI Adopt opens (``mode="pawley"``,
``plan="mccusker_default"``) unless a row says otherwise.

Commands (run from the worktree root; one JSON line per fit on stdout and
appended to ``$WP2062_OUT/pseudo_cell.jsonl``):

- ``stages``: the plan cut after its cell stage, after the W stage, and whole.
  A cut plan's last stage converges at the solver's 1e-9 (``stage_ftols``),
  where the whole plan runs that stage at ``intermediate_ftol`` (1e-6).
- ``warm``: the pseudo cell started from the cubic Pawley fit's instrument
  (widths, zero, background), from β 90.003 and 90.000; Le Bail beside it.
- ``synthetic``: data the cubic model fits exactly, the cubic Pawley curve
  plus Gaussian noise at the data's σ (seeds 1-3); Pawley and Le Bail.
- ``starts``: synthetic seed 1 from β 90.000, 90.010 and 90.030.
- ``hold``: synthetic seed 1 with β held at 90.000 and 90.003 (the χ² profile).
- ``lam``: synthetic seed 1 with the overlap restraint at weight 1e-4.
- ``noise``: the cubic curve with no noise, and with noise at 0.1 σ.
- ``caf2``: the real data with the CaF₂ impurity added as a second Pawley phase.
- ``multiplets``: where the distorted fit puts each cubic multiplet's
  intensity (spread and centroid in FWHM, largest member's share).  The
  reference position is the cubic Pawley fit's own drawn position for that
  multiplet (its cell, wavelength and zero shift).
- ``screen``: ``indexing.reduce.bravais_screen`` on the 7th session's fitted
  cells (``tier3_constants``' ``fit_<case>.jsonl``, base variant, read from
  ``$WP2062_TIER3``) and on two
  real monoclinic cells near 90°.  Prints both arms (gemmi's obliquity sweep,
  spglib's symprec sweep) and the screen's verdict, ``system``.

``a_minus_c_esd`` is (a − c) over the larger of the two esds.  It is not
(a − c)/σ(a − c), which needs their covariance.  ``chi2`` is reduced, over
N − P with P each fit's own free count (``n_free``), so a Δχ² between a held
and a free fit is ``chi2·(n_points − n_free)`` differenced, never ``Δchi2``
times one N − P.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(__file__).parent))

import tier3_constants as t  # noqa: E402

from rietx.indexing.workflow import structure_from_candidate  # noqa: E402
from rietx.refine import Refinement  # noqa: E402

OUT = Path(os.environ.get("WP2062_OUT", str(Path.home() / ".cache/ghostshift/rietx/wp-2062-beta")))
OUT.mkdir(parents=True, exist_ok=True)


def pseudo(beta=90.003):
    return t._cand((10.2510, 10.2510, 10.2510, 90.0, beta, 90.0), "monoclinic")


def emit(tag, ref, res, secs):
    p = {r.path: (r.value, r.stderr) for r in res.parameters}
    row = dict(tag=tag, secs=round(secs, 1), status=res.status,
               n_jac=sum(s.n_iterations for s in res.stages), chi2=res.statistics.chi2,
               n_points=res.statistics.n_points, n_free=res.statistics.n_free_parameters,
               codes=sorted({d.code for d in res.diagnostics if d.level != "info"}))
    for k in ("a", "b", "c", "beta"):
        row[k] = p.get(f"phases.0.cell.{k}")
    for k in ("u", "v", "w", "x", "y"):
        row[k] = p.get(f"instrument.profile.{k}",
                       (getattr(ref.instrument.profile, k).value, None))
    be, a, c = row["beta"], row["a"], row["c"]
    if be and be[1]:
        row["beta_esd_from_90"] = round((be[0] - 90.0) / be[1], 2)
    if a and c and a[1] and c[1]:
        row["a_minus_c_esd"] = round((a[0] - c[0]) / max(a[1], c[1]), 2)
    line = json.dumps(row)
    print(line, flush=True)
    with (OUT / "pseudo_cell.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    return row


def fit(tag, structure, ins, data, lim, *, mode="pawley", plan="mccusker_default",
        hold=(), **variant):
    ref = Refinement(structure, ins, history=False)
    if hold:
        ref.hold(list(hold))
    t0 = time.perf_counter()
    with t.variant(**variant):
        res = ref.fit(data, mode=mode, plan=plan, telemetry=False, two_theta_limits=lim)
    emit(tag, ref, res, time.perf_counter() - t0)
    return ref, res


def cubic_fit(data, ins, cubic, lim):
    ref = Refinement(structure_from_candidate(cubic), ins, history=False)
    res = ref.fit(data, mode="pawley", plan="mccusker_default", telemetry=False,
                  two_theta_limits=lim)
    return ref, res


def synthetic(data, res, noise, seed=1):
    """The cubic fit's curve on its own channels, plus noise at ``noise`` × σ."""
    yc, sg = np.asarray(res.y_calc), np.asarray(res.sigma)
    y = yc + noise * np.random.default_rng(seed).normal(size=yc.size) * sg
    return data.model_copy(update={"two_theta": list(res.two_theta),
                                   "intensity": y.tolist(), "sigma": sg.tolist()})


def _n_sq(cp):
    return (np.asarray(cp.reflections.hklm)[:, :3] ** 2).sum(axis=1)


def cubic_positions(cref):
    """h² + k² + l² → the cubic fit's drawn 2θ for that multiplet.

    ``tt_primary`` is compiled at the last stage's start, after the cell and
    zero stages, so it carries the fit's own cell, wavelength and zero shift.
    """
    cp = cref._model.phases[0]
    return dict(zip(_n_sq(cp).tolist(), np.asarray(cp.tt_primary).tolist(), strict=True))


def multiplets(tag, ref, lim, ref_tt):
    cp, pb = ref._model.phases[0], ref._model.pawley
    n_sq = _n_sq(cp)
    tt, fw, inten = (np.asarray(cp.tt_primary), np.asarray(cp.fwhm_primary),
                     np.clip(np.asarray(cp.hkl_intensity), 0, None))
    tt0 = np.array([ref_tt.get(int(n), np.nan) for n in n_sq])
    on = (tt > lim[0]) & (tt < lim[1]) & np.isfinite(tt0)
    rows = []
    for n in np.unique(n_sq[on & (n_sq % 2 == 0)]):
        sel = on & (n_sq == n)
        if sel.sum() < 2 or inten[sel].sum() <= 0:
            continue
        d = (tt[sel] - tt0[sel]) / fw[sel]
        w = inten[sel]
        rows.append((float(d.max() - d.min()), float((w * d).sum() / w.sum()),
                     float(w.max() / w.sum()), float(w.sum())))
    sp, ce, mx, w = (np.array(c) for c in zip(*rows, strict=True))
    line = json.dumps(dict(
        tag=tag, n_multiplets=len(rows), spread_fwhm_median=float(np.median(sp)),
        spread_fwhm_max=float(sp.max()), over_1_fwhm=int((sp > 1).sum()),
        centroid_fwhm_weighted=float(np.average(ce, weights=w)),
        centroid_fwhm_max=float(np.abs(ce).max()),
        largest_share_median=float(np.median(mx)), columns=int(pb.n)))
    print(line, flush=True)
    with (OUT / "pseudo_cell.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


#: case → (centring, the angle a fit does not refine: γ for a hexagonal axis set)
SCREEN_CASES = {"fap": ("P", 120.0), "corundum": ("R", 120.0), "zircon": ("I", 90.0),
                "fluorite": ("F", 90.0), "nac": ("I", 90.0), "pbso4": ("P", 90.0),
                "mono": ("P", 90.0), "nac_pseudo": ("P", 90.0)}
#: two real monoclinic cells near 90° (``tests/data/README.md``)
SCREEN_REAL = {"bethanechol": (8.875, 16.408, 7.137, 90.0, 93.84, 90.0),
               "perhydropyrene": (14.3334, 5.56223, 8.53021, 90.0, 92.0219, 90.0)}


def screen():
    """``$WP2062_TIER3`` names the 7th session's output directory; not
    ``t.OUT``, which follows ``$WP2062_OUT`` to this probe's own directory."""
    from rietx.indexing.reduce import bravais_screen
    tier3 = Path(os.environ.get("WP2062_TIER3",
                                str(Path.home() / ".cache/ghostshift/rietx/wp-2062/tier3")))
    cells = {}
    for case, (cen, gamma) in SCREEN_CASES.items():
        rows = [json.loads(line) for line in
                (tier3 / f"fit_{case}.jsonl").open(encoding="utf-8")]
        p = {k.split(".")[-1]: v[0]
             for k, v in next(r for r in rows if r.get("variant") == "base")["params"].items()
             if k.startswith("phases.0.cell.")}
        cells[case] = (cen, (p["a"], p.get("b", p["a"]), p.get("c", p["a"]),
                             p.get("alpha", 90.0), p.get("beta", 90.0), p.get("gamma", gamma)))
    cells.update({k: ("P", v) for k, v in SCREEN_REAL.items()})
    for case, (cen, cell) in cells.items():
        sc = bravais_screen(cell, cen)
        line = json.dumps(dict(tag=f"screen {case}", cell=cell,
                               by_obliquity=sc.by_obliquity, system_spglib=sc.system_spglib,
                               system=sc.system, system_loosest=sc.system_loosest))
        print(line, flush=True)
        with (OUT / "pseudo_cell.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


if __name__ == "__main__":
    from rietx.strategy.staged import RefinementPlan
    data, ins, cubic, lim = t._nac()
    which = set(sys.argv[1:])
    s = structure_from_candidate
    if "stages" in which:
        full = RefinementPlan.pawley_default().stages
        for n in (3, 4, 5):
            fit(f"plan cut after stage {n}", s(pseudo()), ins, data, lim,
                plan=RefinementPlan(stages=full[:n]))
    if "warm" in which:
        cref, _ = cubic_fit(data, ins, cubic, lim)
        for beta in (90.003, 90.0):
            fit(f"warm pawley from {beta}", s(pseudo(beta)), cref.instrument, data, lim)
        fit("warm lebail from 90.003", s(pseudo()), cref.instrument, data, lim, mode="lebail")
    need_syn = which & {"synthetic", "starts", "hold", "lam", "noise"}
    if need_syn:
        _cref, cres = cubic_fit(data, ins, cubic, lim)
    if "synthetic" in which:
        for seed in (1, 2, 3):
            syn = synthetic(data, cres, 1.0, seed)
            fit(f"synthetic s{seed} pawley", s(pseudo()), ins, syn, lim)
            fit(f"synthetic s{seed} lebail", s(pseudo()), ins, syn, lim, mode="lebail")
    if "starts" in which:
        for beta in (90.0, 90.01, 90.03):
            fit(f"synthetic s1 pawley from {beta}", s(pseudo(beta)), ins,
                synthetic(data, cres, 1.0), lim)
    if "hold" in which:
        for beta in (90.0, 90.003):
            fit(f"synthetic s1 pawley beta held {beta}", s(pseudo(beta)), ins,
                synthetic(data, cres, 1.0), lim, hold=("phases.0.cell.beta",))
    if "lam" in which:
        fit("synthetic s1 pawley restraint weight 1e-4", s(pseudo()), ins,
            synthetic(data, cres, 1.0), lim, lam=1e-4)
    if "noise" in which:
        for beta in (90.01, 90.0):
            fit(f"noiseless pawley from {beta}", s(pseudo(beta)), ins,
                synthetic(data, cres, 0.0), lim)
        fit("noise 0.1 sigma pawley from 90.01", s(pseudo(90.01)), ins,
            synthetic(data, cres, 0.1), lim)
    if "caf2" in which:
        from tests.test_acceptance_nac import _caf2_phase
        for name, cand in (("pseudo", pseudo()), ("cubic", cubic)):
            st = s(cand)
            st = st.model_copy(update={"phases": [*st.phases, _caf2_phase()]})
            fit(f"{name} + CaF2 pawley", st, ins, data, lim)
    if "multiplets" in which:
        ref_tt = cubic_positions(cubic_fit(data, ins, cubic, lim)[0])
        for beta in (90.003, 90.0):
            ref, _res = fit(f"pseudo pawley from {beta}", s(pseudo(beta)), ins, data, lim)
            multiplets(f"multiplets, start {beta}", ref, lim, ref_tt)
    if "screen" in which:
        screen()
