"""#2721's own fit under each arm.

usage: python issue2721.py
"""
from __future__ import annotations

import os

os.environ.setdefault("RIETX_TELEMETRY", "0")

import arms  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
from rietx.schemas import PatternData  # noqa: E402
from rietx.schemas.common import Parameter as P  # noqa: E402
from rietx.schemas.instrument import (  # noqa: E402
    BackgroundChebyshev,
    Dispersion,
    EmissionLine,
)

tt = np.arange(32.0, 46.0, 0.01)
ins = rx.Instrument.bragg_brentano(radiation="CuKa")
ins.source.dispersion = Dispersion()
ins.source.lines.append(EmissionLine(wavelength=1.39222, weight=P(value=0.2, min=0.0)))
ins.profile.w.value, ins.profile.x.value, ins.profile.y.value = 0.02, 0.0, 0.0
ins.background = BackgroundChebyshev(coefficients=[P(value=100.0)])


def model(scale, b_ni, b_o):
    def atom(el, at, b):
        return rx.Atom(label=el, species=el, x=P(value=at), y=P(value=at), z=P(value=at),
                       biso=P(value=b, min=-np.inf, max=np.inf))
    a, right = P(value=4.1771), P(value=90.0)
    phase = rx.Phase(name="NiO", space_group="F m -3 m", scale=P(value=scale, min=0.0),
                     cell=rx.Cell(a=a, b=a, c=a, alpha=right, beta=right, gamma=right),
                     atoms=[atom("Ni", 0.0, b_ni), atom("O", 0.5, b_o)])
    return rx.Refinement(rx.Structure(phases=[phase]), ins, history=False)


def pattern(y):
    return PatternData(two_theta=tt.tolist(), intensity=np.asarray(y, float).tolist())


blank = pattern(np.ones(len(tt)))
k = 4e6 / (np.max(model(1.0, 0.4, 0.6).predict(blank)) - 100.0)
data = pattern(np.random.default_rng(3).poisson(model(k, 0.4, 0.6).predict(blank)))
plan = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale"]),
    rx.Stage("b", ["phases.*.scale", "phases.*.atoms.*.biso"])])
for start, name in (((k, 0.7, 0.7), "B = 0.7"), ((k, 0.4, 0.6), "truth")):
    for arm in arms.ARMS:
        arms.use(arm)
        r = model(*start).fit(data, plan=plan, telemetry=False)
        vals = "  ".join(f"{p.path.split('.', 2)[2]} {p.value:.4f}({p.stderr:.4f})"
                         for p in r.parameters if p.vary)
        print(f"{name:8s} {arm:8s} {r.status:10s} chi2_red {r.statistics.chi2:.4f} "
              f"iterations {r.stages[-1].n_iterations:3d} "
              f"evaluations {sum(s['nfev'] for s in arms.SOLVES):3d}  {vals}")
