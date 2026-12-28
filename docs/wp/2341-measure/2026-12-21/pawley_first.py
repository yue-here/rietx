"""The skill's worked default, as plans and as flags, on NAC (11-BM)."""
import warnings; warnings.simplefilter("ignore")
import sys; sys.path.insert(0, "tests")
import rietx as rx
from test_fit_from_flags import _ref, LIMITS, DATA
data = rx.read_pattern(DATA / "11BM_NAC.fxye"); HELD = ["instrument.profile.*", "instrument.zero_shift"]
kw = dict(two_theta_limits=LIMITS, telemetry=False)
for how in ("plans", "flags"):
    ref = _ref()
    if how == "flags": ref.use_preset("mccusker_structural")
    p = ref.fit(data, mode="pawley", **({} if how == "flags" else {"plan": "mccusker_default"}), **kw)
    ref.set_vary(HELD, False)
    r = ref.fit(data, **({} if how == "flags" else {"plan": "mccusker_structural"}), **kw)
    a = next(q for q in r.parameters if q.path == "phases.0.cell.a")
    print(f"{how:6s} pawley Rwp {p.statistics.rwp:.6f}  rietveld Rwp {r.statistics.rwp:.6f} n={sum(q.vary for q in r.parameters)} a={a.value:.6f}({a.stderr:.6f})", [s.name for s in r.stages])
