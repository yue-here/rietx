"""PAWLEY_OVERLAP_LAMBDA on the case its ridge half was built for.

WP-1459 (issue #440): on a warm-started synthetic fluorapatite series whose
data end at 74.99° with (6 0 2) centred at 75.44°, the unridged off-data
intensity ran to 1.1e12.  λ weights that ridge as well as the overlap rows,
so a smaller λ widens it by 1/√λ.  This runs the ten-pattern chain, carried
and warm (``reseed=False``), under each λ and reads per pattern: status, the
largest off-data intensity against the phase median, and the cell's error
against the ramp's generating cell in its own esd.

Run from the worktree root:
    .venv/bin/python docs/wp/2062-probe/lambda_series.py 0.1 1 10
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))

import rietx as rx  # noqa: E402
import rietx.model.forward as fwd  # noqa: E402
from rietx.sequential import SequentialRefinement  # noqa: E402
from tests.test_pawley import FAP_CIF, _fap_instrument, fap_series  # noqa: E402

_BUILD = fwd.CompiledModel.build_pawley_restraint
N = 10


def main(lams):
    patterns = fap_series(N)
    s0 = rx.Structure.from_cif(str(FAP_CIF)).phases[0].cell
    for lam in lams:
        def build(self, lam_=None, lam=lam):
            # λ weighted both kinds of row when this ran; since the split the
            # builder takes them apart, and the ridge is this probe's subject
            _BUILD(self, overlap=lam, ridge=lam)
        fwd.CompiledModel.build_pawley_restraint = build
        refs, calls = {}, {}
        try:
            sr = SequentialRefinement(rx.Structure.from_cif(str(FAP_CIF)),
                                      _fap_instrument(False), carry_hkl_intensities=True)
            series = sr.fit(patterns, mode="pawley", plan="pawley_default", reseed=False,
                            constrain=lambda i, ref: (refs.__setitem__(i, ref),
                                                       calls.__setitem__(i, calls.get(i, 0) + 1)))
        finally:
            fwd.CompiledModel.build_pawley_restraint = _BUILD
        rows = []
        for k, e in enumerate(series.entries):
            f = k / (N - 1)
            p = {r.path: (r.value, r.stderr) for r in e.parameters}
            a, ea = p["phases.0.cell.a"]
            c, ec = p["phases.0.cell.c"]
            za = (a - s0.a.value * (1 + 3e-3 * f)) / ea
            zc = (c - s0.c.value * (1 + 3e-3 * f)) / ec
            ratio = None
            if k in refs and refs[k]._model is not None:
                cp = refs[k]._model.phases[0]
                if cp.off_data is not None and cp.off_data.any():
                    ratio = float(cp.hkl_intensity[cp.off_data].max()
                                  / np.median(cp.hkl_intensity))
            rows.append(dict(k=k, status=e.status, rwp=round(e.statistics.rwp, 5),
                             za=round(za, 2), zc=round(zc, 2),
                             off_over_median=(round(ratio, 3) if ratio is not None else None),
                             hook_calls=calls.get(k, 0)))
        print(json.dumps(dict(lam=lam, codes=[str(c) for c in (series.code_counts or [])],
                              rows=rows)), flush=True)


if __name__ == "__main__":
    main([float(x) for x in sys.argv[1:]])
