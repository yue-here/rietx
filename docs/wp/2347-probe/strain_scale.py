"""WP-2347 probe: the report's strain extraction against the reflection count.

Runs ``report.strain.analyse_strain`` alone on the bench's Nb18W16O93 large
cell (``examples/bench_refinement.py``'s ``_bigcell_*`` builders) at each
2-theta upper limit given, and prints every dense least-squares solve the
extraction makes, with its shape, time and nonzero fraction.

The model is compiled by hand, so at ``compile_model``'s own default window
fraction, ``CLOSING_WINDOW_TOL`` (1e-3). ``report()`` passes the fit's model,
at ``WINDOW_AREA_TOL`` (2e-2) after a plan without a closing stage: the solves
cost the same there, but the design is a few per cent nonzero, not 25-58 %.

    OPENBLAS_NUM_THREADS=1 .venv/bin/python docs/wp/2347-probe/strain_scale.py 50 70 90 120

Single-threaded BLAS is the comparable setting: on a loaded 4-core box the
default threading made one 2250 x 424 solve 70-90x slower (WP-2347 handover).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "examples"), str(ROOT / "tests")]
os.environ.setdefault("RIETX_TELEMETRY", "0")

import bench_refinement as br  # noqa: E402
import rietx as rx  # noqa: E402
from rietx.model.forward import compile_model  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.report import strain as st  # noqa: E402

solves: list[tuple[tuple[int, int], float, float]] = []
_lstsq = st.lapack.lstsq


def _spy(a, b, rcond=None):
    t = time.perf_counter()
    out = _lstsq(a, b, rcond=rcond)
    solves.append((a.shape, time.perf_counter() - t, float((a != 0).mean())))
    return out


st.lapack.lstsq = _spy

for two_theta_max in (float(x) for x in sys.argv[1:]):
    data = br._bigcell_pattern(two_theta_max)
    structure = rx.Structure(phases=[br._bigcell_phase(0.0)])
    instrument = br._bigcell_instrument(truth=False)
    model = compile_model(structure, instrument, data)
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())
    solves.clear()
    t0 = time.perf_counter()
    st.analyse_strain(model, values)
    wall = time.perf_counter() - t0
    print(f"2theta<={two_theta_max:g} npts={len(model.tt)} "
          f"nrefl={len(model.phases[0].reflections)} analyse_strain={wall:.2f}s", flush=True)
    for shape, sec, nz in solves:
        if shape[1] > 6:
            print(f"   lstsq {shape} {sec:.2f}s nonzero={nz:.2f}", flush=True)
