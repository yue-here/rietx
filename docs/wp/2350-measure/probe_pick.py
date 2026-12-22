"""WP-2350 probe: what the overlap cut decides once summary() reads no suggestion.

usage (from the repo root): RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2350-measure/probe_pick.py KEY [KEY ...]
Keys: srm660c corundum zincite fluorite brucite lab6_capillary fap nac.

Fits each standard's acceptance protocol, then runs suggest() at the answer with
the cut at several values, and prints best_or_none, the leading group and the
listed and non-separable counts.  Every scored candidate must stay in one list.
"""
import sys

import rietx.strategy.suggest as ss
from rietx.refine import Refinement
from rietx.schemas.pattern import PatternData
from rietx.viz import compare

for key in sys.argv[1:]:
    inputs = compare.STANDARD_BY_KEY[key].build(compare.default_data_dir())
    ref = Refinement(inputs.structure, inputs.instrument, history=False)
    ref.fit(inputs.data, plan=inputs.plan, two_theta_limits=inputs.two_theta_limits)
    m = ref._model
    probe = PatternData(two_theta=m.grid.tolist(), intensity=m.y_obs.tolist(),
                        sigma=m.sigma.tolist())
    for cut in (0.80, 0.90, 0.95, 0.99, 0.998, 1.01):
        ss.SUGGEST_ABSORPTION_MAX = cut
        s = ref.suggest(probe, top_n=10**6)
        best = s.best_or_none()
        lead = s.groups[0] if s.groups else None
        rows = [pc for g in s.groups for pc in g.members]
        rows += s.non_separable + s.bound_limited + s.below_floor
        assert len({pc.path for pc in rows}) == len(rows) == s.n_evaluated
        print(f"{key:15} cut {cut:<5} best {best.path if best else None!s:28} "
              f"lead {[(pc.path, round(pc.absorption, 4)) for pc in lead.members] if lead else None} "
              f"dBIC {lead.delta_bic if lead else float('nan'):+.1f} "
              f"groups {len(s.groups)} nonsep {len(s.non_separable)} of {s.n_evaluated}", flush=True)
