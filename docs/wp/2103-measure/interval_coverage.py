"""How often ``JointRefinement.profile_interval`` holds the truth (#1649).

    python docs/wp/2103-measure/interval_coverage.py CASE [SEEDS]

A simulated rutile pair, X-ray and neutron, with counting noise and a known
structure.  Each seed is one fit, one refit and six intervals, about 8 s.  The
table in the manual's interval guide is these cases at 100 seeds from 100 on:

- ``equal``: every sigma as stated, truth of ``lor_size`` on its floor;
- ``near``: the same, with ``lor_size`` about one esd above its floor;
- ``understated``: the X-ray sigma stated at half its true size;
- ``balanced``: that pair with ``weights`` of (1/4, 1);
- ``weighted``: the first pair with ``weights`` of (1, 4);
- ``predict``: no interval, the sandwich's true sd over the esd without f.
"""

from __future__ import annotations

import copy
import sys
import warnings

import numpy as np

import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev

warnings.simplefilter("ignore")
TRUE = {"a": 4.594, "c": 2.959, "x": 0.3053, "bti": 0.45, "bo": 0.65, "size": 0.0,
        "zeros": (0.01, -0.02)}
GRIDS = (np.arange(20, 120, 0.04), np.arange(20, 140, 0.08))
PEAKS, LEVELS = (8e3, 3e3), (200.0, 100.0)
FREE = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
        "instrument.zero_shift", "phases.*.atoms.*.biso", "phases.*.atoms.*.dof.*",
        "phases.*.lor_size"]
CASES = {"equal": {}, "near": {"size": 0.0004}, "understated": {"noise": (2.0, 1.0)},
         "balanced": {"noise": (2.0, 1.0), "weights": [0.25, 1.0]},
         "weighted": {"weights": [1.0, 4.0]}}
# (weights, true variance over stated), for ``predict``
SANDWICH = {"equal": ((1, 1), (1, 1)), "understated": ((1, 1), (4, 1)),
            "balanced": ((0.25, 1), (4, 1)), "weighted": ((1, 4), (1, 1))}


def P(v):
    return rx.Parameter(value=float(v))


def structure(t, start=False):
    k, d = (1.0005, 0.002) if start else (1.0, 0.0)
    phase = rx.Phase(
        name="rutile", space_group="P 42/m n m",
        cell=rx.Cell(a=P(t["a"] * k), b=P(t["a"] * k), c=P(t["c"] * k),
                     alpha=P(90), beta=P(90), gamma=P(90)),
        atoms=[rx.Atom(label="Ti", species="Ti", x=P(0), y=P(0), z=P(0), biso=P(t["bti"])),
               rx.Atom(label="O", species="O", x=P(t["x"] + d), y=P(t["x"] + d), z=P(0),
                       biso=P(t["bo"]))])
    phase.lor_size.value = 0.02 if start else t["size"]
    return rx.Structure(phases=[phase])


def instruments(t, start=False):
    xray = rx.Instrument.debye_scherrer(wavelength=1.5406)
    for name, value in (("u", 0.0), ("v", 0.0), ("w", 0.015), ("x", 0.03)):
        getattr(xray.profile, name).value = value
    both = [xray, rx.Instrument.constant_wavelength_neutron(1.594, fwhm_deg=0.35)]
    for ins, zero, level in zip(both, t["zeros"], LEVELS, strict=True):
        ins.zero_shift.value = 0.0 if start else zero
        ins.background = BackgroundChebyshev(coefficients=[P(level if start else 0), P(0)])
    return both


def truth(t):
    curves, scales = [], []
    for ins, grid, peak, level in zip(instruments(t), GRIDS, PEAKS, LEVELS, strict=True):
        s = structure(t)
        s.phases[0].scale.value = 1e-3
        y = np.asarray(rx.Refinement(s, ins, history=False).predict(grid))
        curves.append(y * peak / y.max() + level)
        scales.append(1e-3 * peak / y.max())
    return curves, scales


def fit(seed, t, curves, scales, noise=(1.0, 1.0), weights=None):
    rng, data = np.random.default_rng(seed), []
    for y, grid, g in zip(curves, GRIDS, noise, strict=True):
        s = np.sqrt(y)
        data.append(rx.PatternData(two_theta=grid.tolist(), sigma=s.tolist(),
                                   intensity=(y + g * s * rng.normal(size=len(y))).tolist()))
    models = [structure(t, True) for _ in data]
    for s, v in zip(models, scales, strict=True):
        s.phases[0].scale.value = v * 1.05
    joint = rx.JointRefinement(models, instruments(t, True))
    joint.fit(data, weights=weights, telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("cell", FREE[:4]), rx.Stage("all", FREE)]))
    return joint, joint.refit(data, telemetry=False), data


def rows(t):
    return {"phases.0.cell.a": t["a"], "phases.0.atoms.1.biso": t["bo"],
            "phases.0.atoms.1.dof.0": -0.002,     # the start stands 0.002 off
            "pattern.0.instrument.zero_shift": t["zeros"][0],
            "pattern.1.instrument.zero_shift": t["zeros"][1],
            "phases.0.lor_size": t["size"]}


def coverage(case, seeds):
    kw = dict(CASES[case])
    t = {**TRUE, "size": kw.pop("size", 0.0)}
    curves, scales = truth(t)
    seen = {p: [] for p in rows(t)}
    for seed in range(100, 100 + seeds):
        joint, _, data = fit(seed, t, curves, scales, **kw)
        for path, value in rows(t).items():
            i = joint.profile_interval(data, path)
            seen[path].append((i.lower - 1e-12 <= value <= i.upper + 1e-12,
                               (i.value - value) / i.stderr, i.n_refits))
    for path, got in seen.items():
        held, pull, refits = np.array(got, dtype=float).T
        print(f"{case:12s} {path:34s} holds the truth {held.mean():.1%}  "
              f"sd of (value - truth)/esd {pull.std():.2f}  refits {refits.mean():.0f}")


def predict():
    t = TRUE
    joint, result, _ = fit(1, t, *truth(t))
    paths = [p.path for p in result.parameters if p.vary]
    J = ([], [])
    for path in paths:
        row = result.parameter(path)
        ends = []
        for step in (0.1, 0.2):         # up only: a width may stand on its floor
            mt = copy.deepcopy(joint.mtable)
            mt.set_values({path: row.value + step * row.stderr})
            ends.append([np.asarray(m.evaluate(tab.decode(tab.x0()))) / np.asarray(m.sigma)
                         for m, tab in zip(joint._models, mt.tables, strict=True)])
        for h in (0, 1):
            J[h].append((ends[1][h] - ends[0][h]) / 0.1)
    J = [np.array(j).T for j in J]
    n = [len(j) for j in J]
    for case, (w, g2) in SANDWICH.items():
        A = sum(w[h] * J[h].T @ J[h] for h in (0, 1))
        B = sum(w[h] ** 2 * g2[h] * J[h].T @ J[h] for h in (0, 1))
        inverse = np.linalg.inv(A)
        ratio = np.diag(inverse @ B @ inverse) / np.diag(inverse)
        pooled = sum(w[h] * g2[h] * n[h] for h in (0, 1)) / sum(n)
        for path in rows(t):
            print(f"{case:12s} {path:34s} {np.sqrt(ratio[paths.index(path)] / pooled):.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "predict":
        predict()
    else:
        coverage(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100)
