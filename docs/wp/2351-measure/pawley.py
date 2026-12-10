"""Pawley intensities of tailed vs untailed synthetic patterns (no tail in
the model): each reflection's shift in its own esd, by neighbour distance."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from draw import draw, truth  # noqa: E402

import rietx as rx  # noqa: E402

LIM = (20.0, 130.0)
CASES = {
    "none": None,
    "m=-0.3": lambda x: -0.3 + 0 * x,
    "m=-0.6": lambda x: -0.6 + 0 * x,
    "m=-0.175/sin": lambda x: -0.175 / np.sin(np.radians(x / 2)),
}
out = {}
for name, m_of in CASES.items():
    data, _ = draw(m_of, seed=11)
    s, ins = truth()
    ref = rx.Refinement(s, ins)
    res = ref.fit(data, mode="pawley", plan="pawley_default", two_theta_limits=LIM)
    from rietx.refine import _extract_reflections
    names = [p.name for p in s.phases]
    rows = []
    for st in _extract_reflections(ref._model):
        for hkl, i, e in zip(st.hkl, st.intensity, st.stderr or []):
            rows.append((names[st.phase_index], *hkl, i, e))
    tab = [(r.phase, r.h, r.k, r.l, r.two_theta, r.intensity) for r in ref.reflection_table()
           if r.line == 0]
    out[name] = {"status": res.status, "rwp": res.statistics.rwp,
                 "infl": res.statistics.esd_inflation, "rows": rows, "tab": tab,
                 "codes": [d.code for d in res.diagnostics]}
    print(name, res.status, round(res.statistics.rwp, 4), len(rows), len(tab), flush=True)
json.dump(out, open(HERE / "pawley_11.json", "w", encoding="utf-8"),
          default=str)
