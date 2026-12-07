"""The three tier-3 Pawley constants on the paths that now reach Pawley unasked.

WP-2062 moved every structure-free site to Pawley: the GUI's Adopt (B1) and
its wizard's typed cell (B2) open a Pawley project, the extinction screen
(A2) fits Pawley throughout, and the skill and manual (C) send agents to a
Pawley fit first.  WP-2011's probe 9 swept the constants on the indexer's
validation (A1) only, before WP-2315 (equal-F² target, lattice-merged
columns) and WP-2317 R10 (the overlap-group re-solve).  This sweeps them on:

- ``fit``: what B1 and B2 run, a ``structure_from_candidate`` scaffold at the
  literature cell fitted ``mode="pawley", plan="mccusker_default"`` (which
  resolves to ``pawley_default``).  Readings: status, wall clock, residual evaluations,
  the cell, zero and widths with their esds, every intensity column with its
  esd, the overlap groups, the ridge's scale and the Pawley codes.
- ``screen``: ``determine_extinction_symbol`` on the extinction suite's
  real and synthetic cases.  Readings: the class order, ``best_or_none``,
  ΔBIC, refutations, status.

Variants patch ``model.forward`` for the duration of one call:
``frac=`` sets ``PAWLEY_OVERLAP_FWHM_FRAC`` (read at call time by
``_overlap_groups``; the peak picker's imported copy is not patched, so the
picker is not swept); ``lam=`` replaces ``build_pawley_restraint``'s bound
default; ``floor=`` sets ``PAWLEY_OFF_DATA_SCALE_FLOOR``; ``scaled`` divides
intensity and σ by the pattern's maximum (the floor binds where the ridge's scale
is under it).  The instrument's declared background start stays in counts, the
confound WP-2311 found, so compare a scaled run only with another scaled run.

Run from the worktree root:
    .venv/bin/python docs/wp/2062-probe/tier3_constants.py fit <case> [variant ...]
    .venv/bin/python docs/wp/2062-probe/tier3_constants.py screen <case> [variant ...]
One JSON line per run on stdout and appended to $WP2062_OUT/<kind>_<case>.jsonl.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))

import rietx as rx  # noqa: E402
import rietx.model.forward as fwd  # noqa: E402
from rietx.indexing.workflow import seed_widths, structure_from_candidate  # noqa: E402
from rietx.refine import Refinement  # noqa: E402
from rietx.schemas.indexing import CellCandidate  # noqa: E402

OUT = Path(os.environ.get("WP2062_OUT", str(Path.home() / ".cache/ghostshift/rietx/wp-2062/tier3")))
OUT.mkdir(parents=True, exist_ok=True)

_BUILD = fwd.CompiledModel.build_pawley_restraint
RIDGE_S: list[float] = []
GROUPED: list[int] = []

HEX = (90.0, 90.0, 120.0)
RIGHT = (90.0, 90.0, 90.0)

VARIANTS = {
    "base": {}, "base2": {},
    "frac0": {"frac": 1e-9}, "frac0.25": {"frac": 0.25}, "frac0.35": {"frac": 0.35},
    "frac1.0": {"frac": 1.0},
    "lam0.01": {"lam": 0.01}, "lam0.1": {"lam": 0.1}, "lam10": {"lam": 10.0},
    "lam100": {"lam": 100.0},
    "floor1e-6": {"floor": 1e-6}, "floor1e3": {"floor": 1e3},
    "scaled": {"scaled": True}, "scaled_floor1e-6": {"scaled": True, "floor": 1e-6},
}


@contextlib.contextmanager
def variant(frac=None, lam=None, floor=None, scaled=False):
    old = (fwd.PAWLEY_OVERLAP_FWHM_FRAC, fwd.PAWLEY_OFF_DATA_SCALE_FLOOR)

    def build(self, lam_=None):
        # one λ for both kinds of row, as when this ran (1.0 then); since
        # WP-2062's split the builder takes the two weights apart
        w = lam if lam is not None else (lam_ if lam_ is not None else 1.0)
        _BUILD(self, overlap=w, ridge=w)
        pb = self.pawley
        if pb is None:
            return
        GROUPED.append(sum(len(g) for g in pb.groups))
        if pb.off_data:
            intens = self.pawley_x0()
            off = np.zeros(pb.n, dtype=bool)
            off[pb.off_data] = True
            for a, b in pb.phase_slices:
                on = intens[a:b][~off[a:b]]
                RIDGE_S.append(float(on.max()) if len(on) else 0.0)

    if frac is not None:
        fwd.PAWLEY_OVERLAP_FWHM_FRAC = frac
    if floor is not None:
        fwd.PAWLEY_OFF_DATA_SCALE_FLOOR = floor
    fwd.CompiledModel.build_pawley_restraint = build
    try:
        yield
    finally:
        fwd.PAWLEY_OVERLAP_FWHM_FRAC, fwd.PAWLEY_OFF_DATA_SCALE_FLOOR = old
        fwd.CompiledModel.build_pawley_restraint = _BUILD


def _scaled(data):
    y = np.asarray(data.intensity, dtype=np.float64)
    top = float(y.max())
    return data.model_copy(update={"intensity": (y / top).tolist(),
                                   "sigma": (np.asarray(data.sig()) / top).tolist()}), top


def _cand(cell, system, centring="P"):
    return CellCandidate(cell=tuple(cell), cell_esd=(0.0,) * 6, system=system,
                         centring=centring)


# ---------------------------------------------------------------- cases
def _qarr(name, cell, system, centring):
    from tests.test_acceptance_qpa_roundrobin import DATA as QARR
    from tests.test_acceptance_qpa_roundrobin import qarr_instrument
    data = rx.read_pattern(QARR / name)
    ins, _ = seed_widths(qarr_instrument(), rx.pick_peaks(data, qarr_instrument()))
    return data, ins, _cand(cell, system, centring), None


def _srm():
    from tests.test_acceptance_srm660c import build_srm_inputs
    data, _s, ins = build_srm_inputs()
    return data, ins, _cand((4.15678,) * 3 + RIGHT, "cubic"), None


def _nac():
    from tests.test_acceptance_nac import build_nac_inputs
    data, _s, ins = build_nac_inputs()
    return data, ins, _cand((10.2510,) * 3 + RIGHT, "cubic", "I"), (2.0, 24.0)


def _nac_pseudo():
    """NAC's cubic I cell described as monoclinic P with β 90.003°: a
    pseudo-symmetric cell whose reflections coincide in near-exact groups,
    the kind of shortlist member that cost 377 s in WP-2011 (probe 11)."""
    data, ins, _c, lim = _nac()
    return data, ins, _cand((10.2510, 10.2510, 10.2510, 90.0, 90.003, 90.0),
                            "monoclinic"), lim


def _fap():
    from tests.test_acceptance_fap import build_fap_inputs
    data, _s, ins = build_fap_inputs()
    return data, ins, _cand((9.3717, 9.3717, 6.8859) + HEX, "hexagonal"), None


def _pbso4():
    from tests.test_extinction_gate import _pbso4_inputs
    data, ins, lim, _pk, cand = _pbso4_inputs()
    return data, ins, cand, lim


def _mono(seed=7):
    """The extinction suite's synthetic P 2₁/c pattern; its generating cell is
    the truth.  ``mono_sN`` draws the Poisson noise with seed N (7 is the
    suite's)."""
    from tests.test_extinction_symbol import MONO_CELL, MONO_RANGE, _mono_models, _pattern
    structure, ins = _mono_models()
    return (_pattern(structure, ins, seed=seed), ins, _cand(MONO_CELL, "monoclinic"),
            MONO_RANGE)


class _Cases(dict):
    def __missing__(self, key):
        if key.startswith("mono_s"):
            return lambda: _mono(int(key[6:]))
        raise KeyError(key)


CASES = _Cases({
    "srm660c": _srm, "nac": _nac, "nac_pseudo": _nac_pseudo, "fap": _fap,
    "pbso4": _pbso4, "mono": _mono,
    "corundum": lambda: _qarr("corundum.prn", (4.7589, 4.7589, 12.991) + HEX, "trigonal", "R"),
    "zircon": lambda: _qarr("zircon.prn", (6.6042, 6.6042, 5.9796) + RIGHT, "tetragonal", "I"),
    "fluorite": lambda: _qarr("fluorite.prn", (5.4630,) * 3 + RIGHT, "cubic", "F"),
})


def fit(case, name, kw):
    data, ins, cand, lim = CASES[case]()
    scaled = kw.pop("scaled", False)
    top = 1.0
    if scaled:
        data, top = _scaled(data)
    ref = Refinement(structure_from_candidate(cand), ins, history=False)
    RIDGE_S.clear()
    GROUPED.clear()
    fit_kw = {"two_theta_limits": lim} if lim is not None else {}
    with variant(**kw):
        t0 = time.perf_counter()
        res = ref.fit(data, mode="pawley", plan="mccusker_default", telemetry=False, **fit_kw)
        secs = time.perf_counter() - t0
    pb = ref._model.pawley
    par = {p.path: (p.value, p.stderr) for p in res.parameters}
    codes = {}
    for d in res.diagnostics:
        codes[d.code] = codes.get(d.code, 0) + 1
    unresolved = sum(len(d.where) for d in res.diagnostics
                     if d.code == "PAWLEY_OVERLAP_UNRESOLVED")
    inten = ref._model.pawley_x0() * top
    err = (pb.stderr * top) if pb.stderr is not None else None
    return dict(
        kind="fit", case=case, variant=name, secs=round(secs, 2), status=res.status,
        n_jac=sum(s.n_iterations for s in res.stages), n_cols=int(pb.n),
        n_groups=len(pb.groups), n_grouped=int(sum(len(g) for g in pb.groups)),
        n_cross=len(pb.cross_groups), n_off=len(pb.off_data),
        groups=[list(map(int, g)) for g in pb.groups],
        grouped_max=(max(GROUPED) if GROUPED else 0),
        ridge_s_min=(min(RIDGE_S) if RIDGE_S else None),
        rwp=res.statistics.rwp, codes=codes, unresolved_paths=unresolved,
        params={k: v for k, v in par.items() if k.startswith("phases.0.cell.")
                or (k.startswith("instrument.") and ".background." not in k)},
        intensity=inten.tolist(), intensity_esd=(err.tolist() if err is not None else None))


def screen(case, name, kw):
    from rietx.indexing.extinction import determine_extinction_symbol
    data, ins, cand, lim = CASES[case]()
    if case == "corundum":
        from tests.test_extinction_symbol import CORUNDUM_CELL, CORUNDUM_RANGE
        cand, lim = _cand(CORUNDUM_CELL, "trigonal", "R"), CORUNDUM_RANGE
    if case == "fap":
        lim = (15.0, 90.0)
    scaled = kw.pop("scaled", False)
    if scaled:
        data, _top = _scaled(data)
    RIDGE_S.clear()
    GROUPED.clear()
    with variant(**kw):
        t0 = time.perf_counter()
        scr = determine_extinction_symbol(data, cand, ins, two_theta_limits=lim)
        secs = time.perf_counter() - t0
    best = scr.best_or_none()
    return dict(
        kind="screen", case=case, variant=name, secs=round(secs, 2), status=scr.status,
        best=(best.symbol if best is not None else None),
        order=[(c.symbol, round(c.delta_bic, 2), c.refuted, c.n_absent, c.n_testable)
               for c in scr.candidates[:6]],
        n_screened=scr.n_screened, reference_rwp=scr.reference_rwp,
        prefit_rwp=scr.prefit_rwp, grouped_max=(max(GROUPED) if GROUPED else 0),
        codes=sorted({d.code for d in scr.diagnostics}))


if __name__ == "__main__":
    kind, case, *names = sys.argv[1:]
    names = names or list(VARIANTS)
    out = OUT / f"{kind}_{case}.jsonl"
    for name in names:
        kw = dict(VARIANTS[name])
        try:
            rec = (fit if kind == "fit" else screen)(case, name, kw)
        except Exception as exc:  # a variant that raises is a reading too
            rec = dict(kind=kind, case=case, variant=name, error=f"{type(exc).__name__}: {exc}")
        line = json.dumps(rec)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        short = {k: v for k, v in rec.items() if k not in ("intensity", "intensity_esd", "groups")}
        print(json.dumps(short), flush=True)
