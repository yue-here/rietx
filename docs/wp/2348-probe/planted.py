"""WP-2348 probe: #2105 (the strain arm on a planted anisotropy) and #2104 (one report's cost).

.venv/bin/python docs/wp/2348-probe/planted.py <cif> <hi_deg> <held|free>

The issue used COD 1542181 (Ba2SiO4, Pnma); COD is unreachable from this
sandbox, so the substitute is tests/data/gsas2_bt1_lamno3.cif (LaMnO3, Pnma,
243 A^3).  Same synthesis as the issue's script otherwise.
"""
import sys
import time

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report import strain as strain_mod
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev

CIF, HI, HOLD = sys.argv[1], float(sys.argv[2]), sys.argv[3] == "held"


def models(true):
    s = rx.Structure.from_cif(CIF)
    ph = s.phases[0]
    ph.scale.value = 2e-5 if true else 3e-5
    for at in ph.atoms:
        at.biso.value = 0.5 if true else 0.8
    if true:
        ph.microstrain = rx.StephensStrain.isotropic(800, ph.cell)
        ph.microstrain.s400.value *= 4.0
    ins = rx.Instrument.debye_scherrer(0.4137)
    ins.profile.w.value = (0.6 * 0.009) ** 2
    ins.profile.x.value = 0.6 * 0.009
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (200.0, -30.0, 10.0)])
    return s, ins


s, ins = models(True)
tt = np.arange(1.5, HI, 0.001)
pat = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
m = compile_model(s, ins, pat, mode="rietveld")
tab = ParameterTable(s, ins)
y = np.random.default_rng(7).poisson(
    np.maximum(m.evaluate(tab.decode(tab.x0())), 1.0)).astype(float)
data = rx.PatternData(two_theta=m.tt.tolist(), intensity=y.tolist())
d = np.asarray(m.phases[0].reflections.d, dtype=float)
n_group = len(np.unique(np.round(d, 9)))
print(f"npts {len(tt)}  reflections {len(d)}  groups ~{n_group}", flush=True)

# count the solve's time inside the report
t_solve = [0.0]
orig = strain_mod.lapack.lstsq


def timed(*a, **k):
    t = time.perf_counter()
    try:
        return orig(*a, **k)
    finally:
        t_solve[0] += time.perf_counter() - t


strain_mod.lapack.lstsq = timed

ref = rx.Refinement(*models(False), history=False)
if HOLD:
    ref.hold(["instrument.profile.*"])
t = time.perf_counter()
r = ref.fit(data, plan="mccusker_default")
fit_s = time.perf_counter() - t
t = time.perf_counter()
rep = ref.report()
rep_s = time.perf_counter() - t
print(f"fit {fit_s:.1f} s  report {rep_s:.1f} s  of which lstsq {t_solve[0]:.1f} s  "
      f"Rwp {r.statistics.rwp:.4f}")
for sa in rep.strain:
    print("strain:", sa)
