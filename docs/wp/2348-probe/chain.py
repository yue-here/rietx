"""Do the strain design's peak windows chain the whole pattern?  (#2104's
"no block structure", against the overlap-cluster split WP-1335 plans.)

Counts connected components of the union of per-reflection windows, i.e. the
clusters an overlap split would solve separately.  LaMnO3 substitute, 1.5-50 deg.
"""
import inspect

import numpy as np

import rietx as rx
from rietx.model.forward import compile_model
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev

print("compile_model kwargs:", [p for p in inspect.signature(compile_model).parameters][:12])
s = rx.Structure.from_cif("tests/data/gsas2_bt1_lamno3.cif")
ins = rx.Instrument.debye_scherrer(0.4137)
ins.profile.w.value = (0.6 * 0.009) ** 2
ins.profile.x.value = 0.6 * 0.009
ins.background = BackgroundChebyshev(coefficients=[Parameter(value=v) for v in (200.0, -30.0, 10.0)])
tt = np.arange(1.5, 50.0, 0.001)
pat = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
for tol in (2e-2, 1e-3):
    try:
        m = compile_model(s, ins, pat, mode="rietveld", window_area_tol=tol)
    except TypeError as exc:
        print("tol kwarg refused:", exc)
        break
    cp = m.phases[0]
    win = np.asarray(cp.win)[0]
    ok = win[:, 1] > win[:, 0]
    iv = sorted(map(tuple, win[ok]))
    comps, sizes, end, n = 0, [], -1, 0
    for a, b in iv:
        if a >= end:
            if n:
                sizes.append(n)
            comps, n = comps + 1, 0
        n += 1
        end = max(end, b)
    sizes.append(n)
    width = float(np.mean(win[ok, 1] - win[ok, 0]))
    print(f"tol {tol}: {ok.sum()} windows, {comps} clusters, largest {max(sizes)}, "
          f"mean window {width:.0f} points of {len(tt)}")
