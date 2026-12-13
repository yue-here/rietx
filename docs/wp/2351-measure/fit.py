"""Fit tailed and untailed synthetic patterns without a tail; print each
read quantity's offset from the truth in units of the fit's own esd."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from draw import draw, truth  # noqa: E402

import rietx as rx  # noqa: E402

PLAN = sys.argv[1] if len(sys.argv) > 1 else "mccusker_structural"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 11
CASES = {
    "none": None,
    "m=-0.1": lambda x: -0.1 + 0 * x,
    "m=-0.3": lambda x: -0.3 + 0 * x,
    "m=-0.6": lambda x: -0.6 + 0 * x,
    "m=-0.5sin2t": lambda x: -0.5 * np.sin(np.radians(x)),
    "m=-0.175/sin": lambda x: -0.175 / np.sin(np.radians(x / 2)),
}
out = {}
for name, m_of in CASES.items():
    data, _ = draw(m_of, seed=SEED)
    s, ins = truth()
    ref = rx.Refinement(s, ins)
    res = ref.fit(data, plan=PLAN)
    row = {"status": res.status, "rwp": res.statistics.rwp,
           "gof": res.statistics.gof, "infl": res.statistics.esd_inflation}
    st, it = truth()
    from rietx.params.vector import ParameterTable
    _t = ParameterTable(st, it)
    tdict = _t.decode(_t.x0())
    for p in res.parameters:
        path = p.path
        if not any(k in path for k in ("biso", "scale", "cell.a", "cell.c",
                                       "zero_shift", "displacement", ".dof.")):
            continue
        t = tdict.get(path)
        row[path] = (p.value, p.stderr, t)
    if res.qpa is not None:
        row["qpa"] = [(q.name, q.weight_fraction, q.weight_fraction_stderr)
                      for q in res.qpa.phases]
    out[name] = row
    print(name, json.dumps(row, default=str), flush=True)
json.dump(out, open(HERE / f"fit_{PLAN}_{SEED}.json", "w", encoding="utf-8"),
          default=str, indent=1)
