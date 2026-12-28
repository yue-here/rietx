"""Where axial divergence sits among the flag stages, on a comparison standard, whole and halved, from three cells."""
import sys, warnings; warnings.simplefilter("ignore")
import rietx as rx
from pathlib import Path
from rietx.viz import compare as C
from rietx.strategy import staged as S
key = sys.argv[1]; std = next(s for s in C.STANDARDS if s.key == key)
def half(d, k):
    f = d.model_dump(); n = len(d.two_theta)
    return type(d).model_validate({a: (v[k::2] if isinstance(v, list) and len(v) == n else v) for a, v in f.items()})
orig = S._flag_place
def late(rows):
    p = orig(rows); return 7.5 if p == 6 else p
S._FLAG_STAGE_NAMES[7.5] = "lines_axial"
AX = "instrument.geometry.axial_sl"
for cut in ("whole", "half"):
    for f in (1.0, 1.001, 1.003):
        row = []
        for how in ("preset", "now", "late"):
            i = std.build(Path("tests/data"))
            for ph in i.structure.phases:
                for n in "abc": getattr(ph.cell, n).value *= f
            d = i.data if cut == "whole" else half(i.data, 0)
            g = list(dict.fromkeys(x for s in i.plan.stages for x in s.turn_on))
            # axial freed in every row, since the question is where
            if AX not in g:
                g.append(AX); i.plan.stages.append(rx.Stage("axial", [AX]))
            m = rx.Refinement(i.structure, i.instrument); kw = dict(two_theta_limits=i.two_theta_limits, telemetry=False)
            S._flag_place = late if how == "late" else orig
            try:
                if how == "preset": i.plan.closing_window_tol = None; r = m.fit(d, plan=i.plan, **kw)
                else: m.set_vary(g, True); r = m.fit(d, **kw)
                c = r.statistics.gof ** 2; v = next(p.value for p in r.parameters if p.path == AX)
                row.append(f"{how} {c:.4f} ax {v:.4f} nfev {sum(s.n_iterations for s in r.stages)}")
            except Exception as e: row.append(f"{how} {type(e).__name__} {str(e)[:80]}")
        print(f"{key:14s} {cut:5s} x{f:<6}", " | ".join(row), flush=True)
