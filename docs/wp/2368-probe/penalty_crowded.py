"""Two real crowded patterns and one with few counts, named in the WP before any was run.

python penalty_crowded.py WORKERS [PLOT_DIR]      (from the repository's root)

- "acridine": acridine form IX, P 2_1/n, 933 A^3, NSLS X16C, 0.6998 A, 2-35 deg, with the
  authors' structure (COD 2242872, in tests/data; Stephens et al. 2019).
- "wo3": the first of the 100 scans of the TOPAS tutorial's WO3 series, P 2_1/n, 423 A^3,
  Cu Ka, 20-150 deg, with its ICSD structure (`tests/local_data.py`, durham-topas/wo3).
- "zrp2o7": the first scan of its ZrP2O7 series with Si and Al2O3 mixed in, a median of 8
  counts a point (durham-topas/zrp2o7), the structures from the tutorial's input.

The last two stay outside the repository, since their page states no licence; a machine
without them skips them.  Each pattern gets a Rietveld fit as reference, a Pawley fit, and
one with `pawley_intensity_penalty=0.3`, all on the same background terms.
"""
import multiprocessing as mp
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.optimize.statistics import _reflection_peaks
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.structure import PreferredOrientation, StephensStrain
from tests.local_data import DEFAULT_ROOT, ROOT_ENV

LOCAL = Path(os.environ.get(ROOT_ENV) or DEFAULT_ROOT) / "durham-topas"
NAMES, W = ("acridine", "wo3", "zrp2o7"), 0.3
P = rx.Parameter
BKG = ["phases.*.scale", "instrument.background.*", "instrument.extra_components.*"]


def loose(phase, size=0.02, strain=0.02):
    phase.scale = P(value=1e-3, min=0.0)
    phase.lor_size, phase.lor_strain = P(value=size, min=0.0), P(value=strain, min=0.0)
    return phase


def atom(label, species, xyz, biso):
    x, y, z = (P(value=v) for v in xyz)
    return rx.Atom(label=label, species=species, x=x, y=y, z=z, occ=P(value=1.0),
                   biso=P(value=biso, min=0.0, max=25.0))


def cell(a, c=None, gamma=90.0):
    return rx.Cell(a=P(value=a), b=P(value=a), c=P(value=c or a), alpha=P(value=90.0),
                   beta=P(value=90.0), gamma=P(value=gamma))


def model(name):
    """Pattern, structure, instrument, fit range, and the shape and structure globs."""
    if name == "acridine":
        from tests.test_acceptance_acridine_ix import FIXTURE, HEAVY, _instrument
        phase = structure_from_cif(str(FIXTURE)).phases[0].model_copy(update={
            "preferred_orientation": PreferredOrientation(
                axis=(1, 0, 0), r=P(value=1.0, min=0.15, max=6.0)),
            "microstrain": StephensStrain.from_values([0.0] * 15)})
        shape = ["phases.*.microstrain.dof.*", "instrument.geometry.axial_sl",
                 "instrument.zero_shift"] + [f"instrument.profile.{k}" for k in "uvwxy"]
        return (rx.read_pattern(FIXTURE), [phase], _instrument(), None, shape,
                ["phases.*.preferred_orientation.r"]
                + [f"phases.0.atoms.{a}.biso" for a in HEAVY])
    ins = rx.Instrument.bragg_brentano()
    ins.source.polarization.value = 1.0 if name == "wo3" else ins.source.polarization.value
    ins.profile.w.value = 0.005
    shape = ["instrument.geometry.sample_displacement", "phases.*.lor_size", "phases.*.lor_strain",
             "instrument.profile.u", "instrument.profile.v", "instrument.profile.w"]
    if name == "wo3":
        data = rx.read_pattern(LOCAL / "wo3" / "d9_02592.raw", scan=0)
        phase = loose(structure_from_cif(LOCAL / "wo3" / "wo3_p21n_80056.cif").phases[0])
        ins.background = BackgroundChebyshev.with_terms(10)
        return data, [phase], ins, (20.0, 150.0), shape, ["phases.*.atoms.*.dof.*",
                                                        "phases.*.atoms.*.biso"]
    ins.source.lines = ins.source.lines[:1]        # Ge(111) incident beam: K-alpha1 alone
    data = rx.read_pattern(LOCAL / "zrp2o7" / "d8_02999.raw", scan=0)
    phases = [
        loose(rx.Phase(name="ZrP2O7", space_group="P a -3", cell=cell(8.24582), atoms=[
            atom("Zr1", "Zr4+", (0, 0, 0), 2.26), atom("P1", "P", (0.39474,) * 3, 1.47),
            atom("O1", "O2-", (0.4446, 0.2263, 0.4235), 5.7),
            atom("O2", "O2-", (0.5, 0.5, 0.5), 7.5)])),
        loose(rx.Phase(name="Si", space_group="F d -3 m:1", cell=cell(5.431294),
                       atoms=[atom("Si1", "Si", (0, 0, 0), 2.58)])),
        loose(rx.Phase(name="Al2O3", space_group="R -3 c:H", cell=cell(4.759083, 12.993709, 120.0),
                       atoms=[atom("Al1", "Al3+", (0, 0, 0.35228), 2.2),
                              atom("O1", "O2-", (0.3064, 0, 0.25), 1.08)]))]
    ins.background = BackgroundChebyshev.with_terms(10)
    return data, phases, ins, (15.0, 90.0), shape, ["phases.*.atoms.*.biso"]


def fit(name, mode, w=None):
    data, phases, ins, limits, shape, atoms = model(name)
    stages = [rx.Stage("scale_bkg", BKG, max_iter=200),
              rx.Stage("cell", BKG + ["phases.*.cell.*"] + shape[:1], max_iter=200,
                       **({"strain_seed": 1000.0} if name == "acridine" else {})),
              rx.Stage("shape", BKG + ["phases.*.cell.*"] + shape, max_iter=300),
              rx.Stage("atoms", BKG + ["phases.*.cell.*"] + shape + atoms, max_iter=300)]
    ref = rx.Refinement(rx.Structure(phases=phases), ins, history=False)
    return ref, ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=stages),
                        two_theta_limits=limits, telemetry=False, pawley_intensity_penalty=w)


def crowding(ref, res):
    peaks = _reflection_peaks(ref._model, ref._answer["values"])
    lo, hi = (np.array([p[k] for p in peaks]) for k in (0, 1))
    pos = np.array([p[2][0][0] for p in peaks])
    tt = np.asarray(res.two_theta)
    end = np.flatnonzero(pos >= tt[-1] - 0.1 * (tt[-1] - tt[0]))
    return float(np.median([((pos >= lo[k]) & (pos <= hi[k])).sum() - 1 for k in end])), len(pos)


def job(a):
    name, plots = a
    if name != "acridine" and not (LOCAL / name).exists():
        return f"{name}: not on this machine"
    runs = {"Rietveld": fit(name, "rietveld"), "no penalty": fit(name, "pawley"),
            f"penalty {W:g}": fit(name, "pawley", W)}
    r, res = runs["no penalty"]
    tt, y = np.asarray(res.two_theta), np.asarray(res.y_obs)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    yr = np.asarray(runs["Rietveld"][1].y_background)
    near, n = crowding(r, res)
    out = [f"{name}: {len(tt)} points, {n} reflections, {near:.0f} others within 2 FWHM of a "
           f"reflection at the end, median {np.median(y):.0f} counts"]
    base = {p.path: p for p in res.parameters}
    for arm, (_, q) in runs.items():
        yb = np.asarray(q.y_background)
        line = (f"  {arm:12s} {q.status:10s} Rwp {100*q.statistics.rwp:5.2f}  background end "
                f"{yb[end].mean():8.1f}, against Rietveld {100*(yb[end]/yr[end]-1).mean():+6.1f}%, "
                f"whole range mean |.| {100*np.mean(abs(yb/yr-1)):5.1f}%")
        if q.y_background_esd is not None:
            e = np.array([np.nan if v is None else v for v in q.y_background_esd])
            line += f", its esd {100*np.nanmean(e[end])/y[end].mean():.1f}% of the counts"
        for p in q.parameters:
            if ".cell." in p.path and p.stderr and p.path in base and arm != "no penalty":
                line += (f"  {p.path[7:].replace('.cell.', ' ')} "
                         f"{(p.value - base[p.path].value) / p.stderr:+.1f} esd")
        out.append(line)
        if plots:
            from rietx.viz.plots import plot_result
            Path(plots).mkdir(parents=True, exist_ok=True)
            tag = f"{name}_{arm.replace(' ', '_')}"
            plot_result(q, path=Path(plots) / f"{tag}.png")
            plot_result(q, path=Path(plots) / f"{tag}_end.png",
                        two_theta_limits=(float(tt[end][0]), float(tt[-1])))
    return "\n".join(out)


if __name__ == "__main__":
    plots = sys.argv[2] if len(sys.argv) > 2 else None
    with ProcessPoolExecutor(int(sys.argv[1]), mp_context=mp.get_context("spawn")) as ex:
        for text in ex.map(job, [(n, plots) for n in NAMES]):
            print(text, flush=True)
