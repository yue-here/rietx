"""What the peak picker finds when one of its numbers is halved or doubled (WP-2007, 2026-12-26).

    .venv/bin/python docs/wp/2007-batch/pick_sweep.py KEY [OUT.json]

KEY is one of `PATTERNS`: eleven measured patterns of known structure from seven instruments.
The structure is refined first, under the pattern's own acceptance protocol, and its line
positions are the reference. Each number is then changed alone and the pattern is picked
again. A usable line is *true* when it lies within 0.35 of its own FWHM of a primary line of
the fit (never under 0.02 deg, or 0.004 deg at 11-BM), *kalpha2* when only a second emission
line is that near, and *other* when no line is: an axial tail, an impurity or noise.
README.md § The picker sweep holds the run's counts.

About a minute a pattern; `fap` and `lamno3` take six to ten.
"""
from __future__ import annotations

import ast
import importlib
import inspect
import json
import os
import sys
from collections import Counter
from pathlib import Path

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "RIETX_KERNEL_THREADS"):
    os.environ.setdefault(_v, "1")
os.environ.setdefault("RIETX_TELEMETRY", "0")
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402  (after the thread counts)

DATA = ROOT / "tests" / "data"
#: key → (instrument, 2θ window picked in; None = the protocol's own)
PATTERNS = {
    "srm660c": ("NIST laboratory", None), "corundum": ("CPD round robin", None),
    "zincite": ("CPD round robin", None), "brucite": ("CPD round robin", None),
    "fluorite": ("CPD round robin", None), "xpert": ("X'Pert laboratory", None),
    "fap": ("GSAS-II laboratory", (20.0, 75.0)), "nac": ("APS 11-BM", None),
    "lab6_capillary": ("APS 11-BM", None), "lamno3": ("NCNR BT-1, neutrons", (10.0, 90.0)),
    "cr2wo6": ("HFIR HB-2A, neutrons", None)}
SWEEP = {
    "PEAK_MIN_HEIGHT_SIGMA": (2.5, 10.0), "PEAK_MIN_PROMINENCE_SIGMA": (1.5, 6.0),
    "PEAK_SHOULDER_MIN_SIGMA": (2.5, 10.0), "PEAK_DETECT_SEPARATION_FWHM_FRAC": (0.125, 0.5),
    "PEAK_ALIAS_TOL_FWHM_FRAC": (0.15, 0.6), "PEAK_ALIAS_RATIO_RANGE": ((0.5, 2.0), (0.125, 8.0)),
    "PEAK_WIDTH_CENSUS_N": (6, 24), "PEAK_POSITION_BOUND_FWHM": (0.25, 1.0),
    "PEAK_WIDTH_BOUND_FACTORS": ((1e-4, 2.5), (1e-4, 10.0)), "PEAK_WINDOW_FWHM_MULT": (2.0, 8.0),
    "PEAK_WIDTH_SCALE_BOUNDS": ((1.0, 25.0), (0.25, 100.0)), "PEAK_MAX_RESEED_PASSES": (1, 4),
    "PEAK_ASYMMETRY_MIN_SIGMA": (2.0, 8.0), "PEAK_NO_INTENSITY_SIGMA": (0.5, 2.0),
    "PEAK_FDR_Q": (0.005, 0.02), "PEAK_AXIAL_TAIL_MAX_FWHM": (1.75, 7.0),
    "PEAK_REFUTED_SIGMA": (1.5, 6.0), "PEAK_SATELLITE_NEAR_FWHM": (0.75, 3.0),
    "PEAK_SATELLITE_MAX_RATIO": (0.125, 0.5), "WIDTH_MISMATCH_RATIO": (1.5, 6.0),
    "PEAK_MIN_USABLE_LINES": (10, 40)}
MODULES = [importlib.import_module(m) for m in (
    "rietx.schemas.indexing", *("rietx.indexing." + n for n in (
        "peaks", "peakfit", "pick", "diagnostics", "quality", "fom", "workflow")))]


def known(key: str):
    """``(data, instrument as declared, 2θ window, refined result)``."""
    import rietx as rx
    from rietx.crystallography.cif import structure_from_cif

    if key == "xpert":
        from tests import test_acceptance_srm1976a_texture as t
        return rx.read_pattern(t.PATTERN), t._instrument(), t.LIMITS, t._refine(True)
    if key == "lamno3":
        from tests import test_acceptance_magnetic_lamno3 as t
        data = rx.read_pattern(DATA / "gsas2_bt1_lamno3_50K.gsas").model_copy(
            update={"excluded_regions": [t.CONTAMINANT]})
        return data, t._instrument(), None, t._fit(
            structure_from_cif(DATA / "gsas2_bt1_lamno3.cif"), t._instrument(), data,
            t.NUCLEAR_STAGES)[1]
    if key == "cr2wo6":
        from tests import test_acceptance_magnetic as t
        data = rx.read_pattern(DATA / "gsas2_hb2a_cr2wo6_150K.dat")
        return data, t._instrument(), None, t._fit(
            t._trirutile(), t._instrument(), data, t.NUCLEAR_STAGES, closing_window_tol=None)[1]
    from rietx.viz.compare import STANDARD_BY_KEY
    ready = STANDARD_BY_KEY[key].build(DATA)
    start = ready.instrument.model_copy(deep=True)
    fit = rx.Refinement(ready.structure, ready.instrument, history=False).fit(
        ready.data, plan=ready.plan, two_theta_limits=ready.two_theta_limits)
    return ready.data, start, ready.two_theta_limits, fit


def change(name: str, value):
    """Set ``name`` in every module that holds it, and in every default bound to it at import.
    Returns the undo."""
    undo = []
    for m in MODULES:
        if hasattr(m, name):
            undo.append((m, name, getattr(m, name)))
            setattr(m, name, value)
        for f in ast.walk(ast.parse(Path(m.__file__).read_text(encoding="utf-8"))):
            fn = getattr(m, f.name, None) if isinstance(f, ast.FunctionDef) else None
            if not inspect.isfunction(fn):
                continue
            tail = (f.args.posonlyargs + f.args.args)[len(f.args.posonlyargs + f.args.args)
                                                      - len(f.args.defaults):]
            hit = [i for i, (_a, d) in enumerate(zip(tail, f.args.defaults))
                   if isinstance(d, ast.Name) and d.id == name]
            if hit:
                undo.append((fn, "__defaults__", fn.__defaults__))
                fn.__defaults__ = tuple(value if i in hit else d
                                        for i, d in enumerate(fn.__defaults__))
            keyed = [a.arg for a, d in zip(f.args.kwonlyargs, f.args.kw_defaults)
                     if isinstance(d, ast.Name) and d.id == name]
            if keyed:
                undo.append((fn, "__kwdefaults__", fn.__kwdefaults__))
                fn.__kwdefaults__ = {**fn.__kwdefaults__, **dict.fromkeys(keyed, value)}
    if not undo:
        raise AttributeError(name)

    def back() -> None:
        for owner, attribute, old in reversed(undo):
            setattr(owner, attribute, old)
    return back


def pick(data, instrument, limits, primary, ticks, floor: float) -> dict:
    from rietx.indexing.pick import pick_peaks

    peaks = pick_peaks(data, instrument.model_copy(deep=True), two_theta_limits=limits)
    seen, second, other = set(), 0, 0
    for p in peaks.usable():
        reach = max(0.35 * p.fwhm, floor)
        nearest = int(np.argmin(np.abs(primary - p.two_theta)))
        if abs(primary[nearest] - p.two_theta) <= reach:
            seen.add(nearest)
        elif np.min(np.abs(ticks - p.two_theta)) <= reach:
            second += 1
        else:
            other += 1
    return {"usable": len(peaks.usable()), "true": len(seen), "kalpha2": second, "other": other,
            "flags": dict(Counter(f for p in peaks.peaks for f in p.flags)),
            "codes": sorted({d.code for d in peaks.diagnostics})}


def main(key: str, out: str | None = None) -> None:
    where, window = PATTERNS[key]
    data, instrument, limits, fit = known(key)
    ticks = np.sort(np.concatenate([np.asarray(v, float) for v in fit.ticks.values()]))
    first: dict = {}
    for phase, positions in fit.ticks.items():
        for hkl, t in zip(fit.tick_hkl[phase], positions):
            first[phase, tuple(hkl)] = min(t, first.get((phase, tuple(hkl)), t))
    args = (data, instrument, window or limits, np.sort(np.array(list(first.values()))), ticks,
            0.004 if where == "APS 11-BM" else 0.02)
    base = pick(*args)
    print(key, where, f"Rwp {fit.statistics.rwp:.3f}", {k: base[k] for k in
                                                       ("usable", "true", "kalpha2", "other")})
    rows = {"base": base}
    for name, values in SWEEP.items():
        for value in values:
            back = change(name, value)
            try:
                got = rows[f"{name}={value}"] = pick(*args)
            finally:
                back()
            moved = {k: got[k] - base[k] for k in ("true", "kalpha2", "other") if got[k] != base[k]}
            flags = {f: d for f in sorted({*got["flags"], *base["flags"]})
                     if (d := got["flags"].get(f, 0) - base["flags"].get(f, 0))}
            codes = [("+" if c in got["codes"] else "-") + c
                     for c in sorted({*got["codes"]} ^ {*base["codes"]})]
            print(f"  {name}={value}", moved, flags, *codes)
    if out:
        Path(out).write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
