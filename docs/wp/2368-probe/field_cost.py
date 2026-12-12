"""What the shipped field costs a Pawley fit on the largest cell in tests/data (WP-2368, task 2).

python field_cost.py ROOT

esd_checks.py's case (Nb18W16O93 over 3-32° at 0.005°, a 13-term Chebyshev, one LM
step of a background stage), at three wavelengths for three column counts.  Each
solve's own covariance and the field are timed by wrapping the two functions, so
the numbers are the ones a fit pays.
"""
import sys
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.argv = [sys.argv[0], str(ROOT)]
sys.path[:0] = [str(ROOT / "docs" / "wp" / "2368-probe")]

import background_band as B  # noqa: E402
import numpy as np  # noqa: E402

import rietx as rx  # noqa: E402
import rietx.optimize.least_squares as L  # noqa: E402

SPENT = {"covariance": 0.0, "field": 0.0}


def timed(name, fn):
    def wrap(*a, **k):
        t = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            SPENT[name] += time.perf_counter() - t
    return wrap


L._guarded_covariance = timed("covariance", L._guarded_covariance)
L._data_background_esd = timed("field", L._data_background_esd)


def case(wavelength, stages):
    from test_large_cell_refinement import NB18W16O93, large_cell_phase
    tt = np.arange(3.0, 32.0, 0.005)
    s = rx.Structure(phases=[large_cell_phase(NB18W16O93, scale=1.0)])
    ins = rx.Instrument.debye_scherrer(wavelength=wavelength)
    ins.source.dispersion = None
    ins.profile.w.value = 0.0004
    ins.background = B.BackgroundChebyshev.with_terms(1, vary=False)
    m = B.compile_model(s, ins, rx.PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt)))
    t = B.ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    y = np.random.default_rng(1).poisson(200 * (1 + pk * 5 / pk.max())).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1)).tolist())
    ins.background = B.cheb(13, data)
    r = rx.Refinement(s, ins, history=False)
    for k in SPENT:
        SPENT[k] = 0.0
    t0 = time.perf_counter()
    res = r.fit(data, plan=rx.RefinementPlan(stages=stages), mode="pawley", telemetry=False)
    total = time.perf_counter() - t0
    print(f"lambda {wavelength}: {r._model.pawley.n} intensity columns, {len(tt)} points, "
          f"{len(res.stages)} solves; fit {total:.1f} s, covariance {SPENT['covariance']:.2f} s, "
          f"field {SPENT['field']:.2f} s ({100 * SPENT['field'] / total:.1f} % of the fit); "
          f"field None: {res.y_background_esd is None}", flush=True)


if __name__ == "__main__":
    one = [rx.Stage("bkg", ["instrument.background.*"], max_iter=1)]
    for lam in (0.7, 0.5, 0.4):
        case(lam, one)
