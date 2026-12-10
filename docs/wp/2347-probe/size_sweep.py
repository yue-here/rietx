"""WP-2347 probe: compile, fit and report time against the atom count.

A P1 cell with N atoms at seeded random positions and V = 12 N A^3, on a
4 250-point pattern simulated from it. One stage of four iterations frees
scale, background, coordinates and Biso from a 0.002-jittered start. Each N
prints the wall time of compile, fit and report.

    .venv/bin/python docs/wp/2347-probe/size_sweep.py 4,12,24,48,96 [profile]

The first size is a warm-up. A trailing argument cProfiles the last size's
report. Run it on an idle box: under load the report column stopped ordering
by size (WP-2347 handover).
"""
import os
import sys
import time
import cProfile
import pstats

os.environ.setdefault("RIETX_TELEMETRY", "0")
import numpy as np
import rietx as rx
from rietx.schemas.structure import Atom, Cell, Phase
from rietx.schemas.common import Parameter
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.strategy.staged import RefinementPlan, Stage


def phase(n, rng, jitter=0.0):
    a = (12.0 * n) ** (1 / 3)
    atoms = []
    for i in range(n):
        x, y, z = rng.random(3) + jitter * rng.normal(size=3)
        el = "O" if i % 3 else "Ti"
        atoms.append(Atom(label=f"{el}{i}", species=el, x=Parameter(value=x),
                          y=Parameter(value=y), z=Parameter(value=z),
                          biso=Parameter(value=0.5, min=0.0, max=10.0)))
    cell = Cell(**{k: Parameter(value=v) for k, v in
                   zip(("a", "b", "c", "alpha", "beta", "gamma"),
                       (a, a * 1.01, a * 0.99, 90.0, 91.0, 92.0))})
    return Phase(name="p", space_group="P 1", cell=cell, atoms=atoms,
                 scale=Parameter(value=1e-3, min=0.0),
                 lor_size=Parameter(value=0.03, min=0.0))


def inst():
    from rietx.schemas.instrument import BackgroundChebyshev
    ins = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=250.0)
    ins.background = BackgroundChebyshev.with_terms(6)
    ins.background.coefficients[0].value = 100.0
    ins.source.dispersion = None
    return ins


TT = np.arange(5.0, 90.0, 0.02)


def build(n):
    rng = np.random.default_rng(n)
    truth = phase(n, rng)
    blank = rx.PatternData(two_theta=TT.tolist(), intensity=np.ones_like(TT).tolist())
    st = rx.Structure(phases=[truth])
    ins = inst()
    t0 = time.perf_counter()
    model = compile_model(st, ins, blank)
    tc = time.perf_counter() - t0
    table = ParameterTable(st, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    k = 2e4 / max(y.max() - 100.0, 1e-30)
    truth.scale.value *= k
    model = compile_model(st, ins, blank)
    table = ParameterTable(st, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    counts = np.random.default_rng(1).poisson(np.clip(y, 1.0, None)).astype(float)
    data = rx.PatternData(two_theta=TT.tolist(), intensity=counts.tolist())
    start = phase(n, np.random.default_rng(n), jitter=0.002)
    start.scale.value = truth.scale.value
    nref = len(model.phases[0].reflections)
    return data, rx.Structure(phases=[start]), inst(), tc, nref


def run(n, prof=False, iters=4):
    data, st, ins, tc, nref = build(n)
    plan = RefinementPlan(stages=[Stage("all", ["phases.*.scale", "instrument.background.*",
                                               "phases.*.atoms.*.dof.*",
                                               "phases.*.atoms.*.biso"], max_iter=iters)])
    ref = rx.Refinement(st, ins, history=False)
    t0 = time.perf_counter()
    res = ref.fit(data, plan=plan)
    tf = time.perf_counter() - t0
    pr = cProfile.Profile() if prof else None
    t0 = time.perf_counter()
    if pr:
        pr.enable()
    ref.report()
    if pr:
        pr.disable()
    tr = time.perf_counter() - t0
    print(f"N={n:4d} refl={nref} free={len(res.parameters)} compile={tc:.2f}s "
          f"fit={tf:.2f}s report={tr:.2f}s", flush=True)
    if pr:
        pstats.Stats(pr).sort_stats("cumulative").print_stats(40)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sizes = [int(s) for s in sys.argv[1].split(",")]
    prof = len(sys.argv) > 2
    for n in sizes:
        run(n, prof=prof and n == sizes[-1])
