"""WP-2335: which calls read a vary flag a caller set before a fit.

Run from the worktree's top level:

    RIETX_TELEMETRY=0 .venv/bin/python docs/wp/2335-measure/measure.py

Part A is static: for every preset and mode, the paths the plan frees on the
NAC model (``Refinement._plan_frees``, the matcher ``fit`` itself uses to
decide a re-fit), so a ``set_vary(path, False)`` on any of them is undone, and
the refinable paths it never frees, so a ``set_vary(path, True)`` on any of
them is dropped.  Part B runs each call on NAC (11-BM, the manual's example)
and records what the caller sees: whether the path refined, the warnings
raised and the diagnostics on the result.  Output is ``measure.txt`` beside
this file.
"""

from __future__ import annotations

import time
import warnings
from collections import Counter
from pathlib import Path

import rietx as rx
from rietx.strategy.staged import PLAN_INFO, PLAN_PRESETS, resolve_plan

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "tests" / "data"
WAVELENGTH = 0.4139090
LIMITS = (2.0, 24.0)
P = "instrument.zero_shift"
OUT = []


def say(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    OUT.append(line)


def models():
    s = rx.Structure.from_cif(str(DATA / "cod_1000236.cif"))
    s.phases[0].name = "NAC"
    i = rx.Instrument.debye_scherrer(wavelength=WAVELENGTH)
    i.profile.w.value = 2e-5
    i.profile.x.value = 2e-3
    from rietx.schemas.instrument import BackgroundChebyshev
    i.background = BackgroundChebyshev.with_terms(6)
    return s, i


def family(path: str) -> str:
    """A path's family, for a compact listing."""
    parts = path.split(".")
    if parts[0] == "phases":
        rest = [p for p in parts[2:] if not p.isdigit()]
        return "phases.*." + ".".join(rest[:2] if rest[0] == "atoms" else rest[:1])
    return ".".join(parts[:2])


def fams(paths) -> str:
    c = Counter(family(p) for p in paths)
    return ", ".join(f"{k}({v})" if v > 1 else k for k, v in sorted(c.items()))


def captured(fn):
    """Run fn, return (value or exception, warning texts, seconds)."""
    t0 = time.perf_counter()
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            out = fn()
        except Exception as exc:  # noqa: BLE001 - recorded, not hidden
            out = exc
    return out, [str(x.message) for x in w], time.perf_counter() - t0


def mentions(texts, path=P):
    return [t for t in texts if path in t or "set_vary" in t or "vary" in t.split()]


def refined(result, path=P) -> bool:
    """Whether ``path`` was a free column of any stage of ``result``."""
    return any(path in st.freed for st in result.stages) or any(
        r.path == path for r in result.parameters)


def diag_on(result, path=P):
    return [f"{d.code}" for d in result.diagnostics
            if path in (d.where or []) or path in d.message]


# --------------------------------------------------------------------------
say("WP-2335 measurement on", rx.__version__, "— NAC 11-BM, limits", LIMITS)
say()
say("## A. What each preset frees, on the NAC model (static)")
s, i = models()
ref = rx.Refinement(s, i)
rows = ref.parameters()
say(f"table: {len(rows)} entries; vary=True on a fresh model: "
    f"{sum(r.vary for r in rows)}")
for mode in ("rietveld", "lebail", "pawley"):
    rows_m = ref.parameters(mode=mode)
    refinable = {r.path for r in rows_m
                 if not r.locked and r.tie is None and not r.mode_fixed}
    say(f"\n{mode}: {len(refinable)} refinable entries")
    for name in sorted(PLAN_PRESETS):
        if mode not in PLAN_INFO[name].modes:
            continue
        plan = resolve_plan(name, mode)
        frees = set(ref._plan_frees(plan)) & refinable
        never = refinable - frees
        say(f"  {name:22s} frees {len(frees):2d}/{len(refinable)} "
            f"(zero_shift {'yes' if P in frees else 'no'}); "
            f"never frees: {fams(never) or '-'}")
    # the default name resolves per mode
    plan = resolve_plan("mccusker_default", mode)
    say(f"  fit(mode={mode!r}) default plan's stages: {[st.name for st in plan.stages]}")

# --------------------------------------------------------------------------
say()
say("## B. What each call does with set_vary(path, False) set before it")
data = rx.read_pattern(DATA / "11BM_NAC.fxye")

# B0: the call itself, on a fresh model
s, i = models()
ref = rx.Refinement(s, i)
out, warns, _ = captured(lambda: ref.set_vary(P, False))
say(f"\nB0 fresh model, set_vary({P!r}, False) -> returns {out!r}; "
    f"warnings: {len(warns)} {warns[:1]}")

# B1: the WP's case, fit() with the default plan
v0 = ref.instrument.zero_shift.value
res, warns, dt = captured(lambda: ref.fit(data, two_theta_limits=LIMITS))
say(f"B1 set_vary(False) then fit(): status={res.status} Rwp={res.statistics.rwp:.4f} "
    f"{dt:.0f}s; zero_shift refined={refined(res)} "
    f"{v0:+.5f} -> {ref.fitted_instrument.zero_shift.value:+.5f}")
stage = [st.name for st in res.stages if P in st.freed]
say(f"   freed by stage {stage}; warnings naming it: {mentions(warns)}; "
    f"diagnostics naming it: {diag_on(res)}")
say(f"   all diagnostic codes: {sorted({d.code for d in res.diagnostics})}")
row = next(r for r in ref.parameters() if r.path == P)
say(f"   parameters() after: vary={row.vary} held={row.held}")
summ = ref.summary() if hasattr(ref, "summary") else ""
summ = str(summ)
say(f"   summary() lines naming it: "
    f"{[ln.strip() for ln in summ.splitlines() if 'zero_shift' in ln][:3]}")
first_fit = res
zr = res.parameter(P)
ar = res.parameter("phases.0.cell.a")
say(f"   zero_shift {zr.value:+.6f}({zr.stderr:.6f}) deg = {zr.value / zr.stderr:+.1f} esd "
    f"from where set_vary left it; cell a {ar.value:.6f}({ar.stderr:.6f}) A")

# B2: a re-fit of the converged model (WP-2224's one-stage path)
z1 = ref.fitted_instrument.zero_shift.value
out, warns, _ = captured(lambda: ref.set_vary(P, False))
say(f"\nB2 after B1, set_vary(False) -> {out!r}; then fit() again")
res, warns, dt = captured(lambda: ref.fit(data, two_theta_limits=LIMITS))
say(f"   status={res.status} {dt:.0f}s; refit path={getattr(ref, '_refit_how', None)!r}; "
    f"stages={[st.name for st in res.stages]}; zero_shift refined={refined(res)} "
    f"{z1:+.6f} -> {ref.fitted_instrument.zero_shift.value:+.6f}")
say(f"   warnings naming it: {mentions(warns)}; diagnostics naming it: {diag_on(res)}")

# B3: run_stage continues from the working state
out, _, _ = captured(lambda: ref.set_vary(P, False))
say(f"\nB3 after B2, set_vary(False) -> {out!r}")
res, warns, dt = captured(lambda: ref.run_stage(
    data, rx.Stage("profile", ["instrument.profile.*"]), two_theta_limits=LIMITS))
say(f"   run_stage(turn_on=['instrument.profile.*']): zero_shift refined={refined(res)}; "
    f"warnings naming it: {mentions(warns)}")
res, warns, dt = captured(lambda: ref.run_stage(
    data, rx.Stage("instrument", ["instrument.*"]), two_theta_limits=LIMITS))
say(f"   run_stage(turn_on=['instrument.*']):         zero_shift refined={refined(res)}; "
    f"warnings naming it: {mentions(warns)}; diagnostics naming it: {diag_on(res)}")

# B4: run_stage as the first call on a fresh model
s, i = models()
ref = rx.Refinement(s, i)
ref.set_vary(["instrument.*", "phases.*.cell.*"], True)
ref.set_vary(P, False)
res, warns, dt = captured(lambda: ref.run_stage(
    data, rx.Stage("scale", ["phases.*.scale"]), two_theta_limits=LIMITS))
say(f"\nB4 fresh: set_vary(['instrument.*','phases.*.cell.*'], True), "
    f"set_vary({P!r}, False), run_stage(scale): zero_shift refined={refined(res)}; "
    f"free columns={sum(1 for r in res.parameters)}")

# B5: fit(plan=None)
s, i = models()
ref = rx.Refinement(s, i)
out, warns, _ = captured(lambda: ref.fit(data, plan=None, two_theta_limits=LIMITS))
say(f"\nB5 fit(plan=None): {type(out).__name__}: {str(out)[:160]}")

# B6: hold, the verb that does keep it fixed
s, i = models()
ref = rx.Refinement(s, i)
out, _, _ = captured(lambda: ref.hold(P))
res, warns, dt = captured(lambda: ref.fit(data, two_theta_limits=LIMITS))
say(f"\nB6 hold({P!r}) -> {out!r}; fit(): zero_shift refined={refined(res)}; "
    f"blocked_by_hold={[st.blocked_by_hold for st in res.stages if st.blocked_by_hold]}")
say(f"   warnings naming it: {mentions(warns)[:1]}; diagnostics naming it: {diag_on(res)}")
say(f"   Rwp={res.statistics.rwp:.4f} against B1's {first_fit.statistics.rwp:.4f}; "
    f"{dt:.0f}s")
ah = res.parameter("phases.0.cell.a")
say(f"   cell a {ah.value:.6f}({ah.stderr:.6f}) A held vs {ar.value:.6f} refined: "
    f"differ by {(ar.value - ah.value) / ah.stderr:+.1f} esd")

# B7: the other direction, set_vary(True) on a path the plan never frees
s, i = models()
ref = rx.Refinement(s, i)
out, _, _ = captured(lambda: ref.set_vary("phases.*.atoms.*.biso", True))
res, warns, dt = captured(lambda: ref.fit(data, plan="profile_only",
                                          two_theta_limits=LIMITS))
bisos = [p for p in out]
say(f"\nB7 set_vary('phases.*.atoms.*.biso', True) -> {len(out)} paths; "
    f"fit(plan='profile_only'): any biso refined="
    f"{any(refined(res, p) for p in bisos)}; warnings naming biso: "
    f"{[t for t in warns if 'biso' in t]}; diagnostics naming biso: "
    f"{[d.code for d in res.diagnostics if 'biso' in d.message]}")

# B8: a flag on the models (a loaded instrument profile or a foreign project)
s, i = models()
i.zero_shift.vary = False   # as load_instrument_profile and the project readers leave it
ref = rx.Refinement(s, i)
res, warns, dt = captured(lambda: ref.fit(data, two_theta_limits=LIMITS))
say(f"\nB8 models' own zero_shift.vary=False, fit(): zero_shift refined={refined(res)}; "
    f"warnings naming it: {mentions(warns)}")
s, i = models()
i.zero_shift.vary = True
for r in (i.profile.u, i.profile.v, i.profile.w):
    r.vary = True
ref = rx.Refinement(s, i)
res, warns, dt = captured(lambda: ref.fit(data, plan="profile_only",
                                          two_theta_limits=LIMITS))
say(f"   models' own U,V,W,zero vary=True, fit(plan='profile_only'): "
    f"U refined={refined(res, 'instrument.profile.u')}")

# --------------------------------------------------------------------------
say()
say("## C. Who calls set_vary(..., False) before a fit, in the shipped text")
hits = []
for root in ("examples", "docs/docs", "docs/skill", "src/rietx"):
    for f in sorted((ROOT / root).rglob("*")):
        if f.suffix not in {".py", ".md"} or "_build" in f.parts:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if "set_vary(" in line and "False" in line:
                hits.append(f"{f.relative_to(ROOT)}:{n}: {line.strip()[:100]}")
say(f"{len(hits)} lines with set_vary(... False ...):")
for h in hits:
    say("  " + h)

(Path(__file__).parent / "measure.txt").write_text("\n".join(OUT) + "\n",
                                                   encoding="utf-8")
