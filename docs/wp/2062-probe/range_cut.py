"""The range cut and the overlap weight across symmetry (WP-2062, 9th session).

Two questions from Yue's 2026-12-04 direction.

A. *The range cut.*  A refiner fitting by Pawley may truncate the upper 2θ
   limit where reflections stop being resolved.  ``census`` reads, at the
   answer of the full-range default fit, which Pawley columns sit in an
   overlap group (``model.forward._overlap_groups``, the restraint's own
   test), as a function of 2θ, and computes a candidate cut: the last column
   before the first run of ``WINDOW`` consecutive columns of which at least
   half are grouped.  ``fit`` then refits on that cut, and on a sweep of
   fixed cuts, so the cell's accuracy (against a truth where one exists) and
   its esd can be read on both sides of the trade.

B. *λ across symmetry.*  The same default Pawley fit at ``PAWLEY_OVERLAP_LAMBDA``
   0, 0.01, 0.1 and 1, on the full range and on the computed cut.

The fit is what a GUI Adopt or typed cell opens (``structure_from_candidate``,
``mode="pawley"``, ``plan="mccusker_default"``), as in ``tier3_constants.py``,
whose real cases and λ patch this reuses.  Synthetic cases cover the six
crystal families with a known generating cell: a Rietveld pattern drawn with
the same profile code, Poisson noise at the seed given, and the fit started
0.05 % long in every length so it has to move.

Run from the worktree root (one process per case keeps a crash local):
    .venv/bin/python docs/wp/2062-probe/range_cut.py run <case> [seed]
    .venv/bin/python docs/wp/2062-probe/range_cut.py split <case> [seed]
``split`` sets the overlap rows' weight apart from the off-data ridge's.
One JSON line per fit on stdout and appended to $WP2062_OUT/range_<case>.jsonl.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.cwd()))
sys.path.insert(0, str(Path(__file__).parent))

import tier3_constants as t3  # noqa: E402

import rietx.model.forward as fwd  # noqa: E402
from rietx.indexing.workflow import structure_from_candidate  # noqa: E402
from rietx.params.vector import ParameterTable  # noqa: E402
from rietx.refine import Refinement  # noqa: E402

OUT = Path(os.environ.get("WP2062_OUT",
                          str(Path.home() / ".cache/ghostshift/rietx/wp-2062-range/out")))
OUT.mkdir(parents=True, exist_ok=True)

WINDOW = 20          # columns in the running census
LAMS = (0.0, 0.01, 0.1, 1.0)
SWEEP = (0.4, 0.55, 0.7, 0.85)   # fixed cuts, as a fraction of the fitted 2θ span

# ---------------------------------------------------------------- synthetic
LAM_CU = 1.5405929
SYN = {
    # family: (space group, cell, atoms as (species, x, y, z))
    "cubic": ("P 21 3", (10.6, 10.6, 10.6, 90, 90, 90),
              [("Ca", .061, .061, .061), ("Si", .312, .312, .312), ("O", .141, .277, .433)]),
    "tetragonal": ("P 42 21 2", (9.7, 9.7, 7.3, 90, 90, 90),
                   [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
    "hexagonal": ("P 63", (10.3, 10.3, 6.9, 90, 90, 120),
                  [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
    "trigonal": ("R 3:H", (11.4, 11.4, 9.1, 90, 90, 120),
                 [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
    "orthorhombic": ("P 21 21 21", (7.6, 9.3, 11.8, 90, 90, 90),
                     [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
    "monoclinic": ("P 1 21/c 1", (9.1, 11.3, 7.9, 90, 103.4, 90),
                   [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
    "triclinic": ("P -1", (6.3, 7.4, 8.9, 84.2, 77.5, 69.8),
                  [("Ca", .117, .231, .089), ("Si", .388, .142, .301), ("O", .253, .407, .176)]),
}
SYN_RANGE = (5.0, 100.0)
SYN_SYSTEM = {"trigonal": ("trigonal", "R")}


def _syn(family, seed):
    from rietx.model.forward import compile_model
    from rietx.schemas.instrument import BackgroundChebyshev, Instrument
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Atom, Cell, Parameter, Phase, Structure

    sg, cell, atoms = SYN[family]
    a, b, c, al, be, ga = cell
    structure = Structure(phases=[Phase(
        name="synthetic", space_group=sg,
        cell=Cell(a=Parameter(value=a, min=0.1), b=Parameter(value=b, min=0.1),
                  c=Parameter(value=c, min=0.1), alpha=Parameter(value=al),
                  beta=Parameter(value=be), gamma=Parameter(value=ga)),
        scale=Parameter(value=1e-3, min=0.0),
        atoms=[Atom(label=f"{s}{i}", species=s, x=Parameter(value=x),
                    y=Parameter(value=y), z=Parameter(value=z),
                    biso=Parameter(value=0.8))
               for i, (s, x, y, z) in enumerate(atoms)])])
    ins = Instrument.debye_scherrer(wavelength=LAM_CU)
    ins.profile.w.value = 1e-2
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (40.0, -6.0, 2.0)])
    tt = np.arange(SYN_RANGE[0], SYN_RANGE[1], 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, ins, blank, mode="rietveld")
    table = ParameterTable(structure, ins)
    y = model.evaluate(table.decode(table.x0()))
    bkg = 40.0
    y = bkg + (y - y.min()) * (2.0e4 / max(float(y.max() - y.min()), 1e-12))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    data = PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())
    system, centring = SYN_SYSTEM.get(family, (_system_of(cell), "P"))
    start = tuple(v * 1.0005 for v in cell[:3]) + tuple(cell[3:])
    return data, ins, t3._cand(start, system, centring), SYN_RANGE, cell


def _system_of(cell):
    a, b, c, al, be, ga = cell
    if ga == 120:
        return "hexagonal"
    if al == be == ga == 90:
        if a == b == c:
            return "cubic"
        return "tetragonal" if a == b else "orthorhombic"
    if al == ga == 90:
        return "monoclinic"
    return "triclinic"


REFERENCE = {
    # an independent measurement: NIST's recomputed cell for this data block
    "srm660c": {"a": 4.156780},
    # a cross-code reference, GSAS's converged refinement (a model's answer)
    "fap": {"a": 9.371724, "c": 6.885867},
    # GSAS-II's joint neutron and X-ray refinement (gsas2_pbso4.gpx, P n m a),
    # axes swapped to the probe's setting: another code's answer, so drift only
    "pbso4": {"a": 6.960131060380091, "b": 5.398619079305052, "c": 8.480442915781959},
}


def load(case, seed):
    if case.startswith("syn_"):
        return _syn(case[4:], seed)
    data, ins, cand, lim = t3.CASES[case]()
    return data, ins, cand, lim, None


# ---------------------------------------------------------------- census
def census(ref, lim, data):
    """Per on-data Pawley column at the answer: its 2θ, FWHM and whether it
    sits in an overlap group, by the restraint's own test (``_overlap_groups``
    on the TCH Γ that ``pawley_layout_at`` reads, under either shape)."""
    model = ref._model
    pb = model.pawley
    values = ParameterTable(ref.structure, ref.instrument).decode(
        ParameterTable(ref.structure, ref.instrument).x0())
    lo, hi = lim if lim is not None else (min(data.two_theta), max(data.two_theta))
    cols_tt, cols_fw = [], []
    for ip, (r0, r1) in enumerate(pb.refl_slices):
        if r1 == r0:                      # a phase fitted from its structure
            continue
        line = model.phase_peaks(ip, values)[0]
        pos = np.asarray(line[0], dtype=np.float64)
        fw = np.asarray(model.peak_gamma_eta(line[1], line[2])[0], dtype=np.float64)
        col = pb.refl_col[r0:r1]
        for c in np.unique(col):
            m = col == c
            cols_tt.append(float(np.mean(pos[m])))
            cols_fw.append(float(np.mean(fw[m])))
    tt = np.asarray(cols_tt)
    fw = np.asarray(cols_fw)
    order = np.argsort(tt)
    tt, fw = tt[order], fw[order]
    on = (tt >= lo) & (tt <= hi)
    tt, fw = tt[on], fw[on]
    grouped = np.zeros(len(tt), dtype=bool)
    for g in fwd._overlap_groups(tt, fw):
        grouped[g] = True
    return tt, fw, grouped


def cut_point(tt, grouped, window=WINDOW):
    """The midpoint between the last column before the first run of ``window``
    consecutive columns at least half of which are grouped and that run's first
    column; ``None`` when no such run exists.  A run starting at the first
    column has no column before it, and the cut is then that column's centre."""
    if len(tt) < window:
        return None
    g = grouped.astype(float)
    run = np.convolve(g, np.ones(window), "valid") / window
    hit = np.flatnonzero(run >= 0.5)
    if not len(hit) or hit[0] == 0:
        return None if not len(hit) else float(tt[0])
    return float(0.5 * (tt[hit[0] - 1] + tt[hit[0]]))


def curve(tt, grouped, lo, hi, nbins=10):
    edges = np.linspace(lo, hi, nbins + 1)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (tt >= a) & (tt < b)
        out.append((round(float(a), 2), int(m.sum()),
                    round(float(grouped[m].mean()), 3) if m.any() else None))
    return out


# ---------------------------------------------------------------- one fit
class split_weight:
    """The overlap rows at weight ``lov`` and the off-data ridge at ``lridge``:
    built at ``lridge``, then the group rows (which come first) rescaled."""

    def __init__(self, lov, lridge):
        self.lov, self.lridge = lov, lridge

    def __enter__(self):
        lov, lridge = self.lov, self.lridge

        def build(model, lam_=fwd.PAWLEY_OVERLAP_LAMBDA):
            t3._BUILD(model, lridge)
            pb = model.pawley
            if pb is None or pb.restraint is None:
                return
            n_group = len(pb.restraint) - len(pb.off_data)
            pb.restraint[:n_group] *= np.sqrt(lov / lridge)

        fwd.CompiledModel.build_pawley_restraint = build

    def __exit__(self, *exc):
        fwd.CompiledModel.build_pawley_restraint = t3._BUILD


def fit(case, seed, data, ins, cand, lim, truth, lam, label, upper):
    ref = Refinement(structure_from_candidate(cand), ins, history=False)
    lo = lim[0] if lim is not None else float(min(data.two_theta))
    kw = {"two_theta_limits": (lo, upper)}
    t3.RIDGE_S.clear()
    t3.GROUPED.clear()
    ctx = split_weight(*lam) if isinstance(lam, tuple) else t3.variant(lam=lam)
    with ctx:
        t0 = time.perf_counter()
        res = ref.fit(data, mode="pawley", plan="mccusker_default", telemetry=False, **kw)
        secs = time.perf_counter() - t0
    pb = ref._model.pawley
    par = {p.path: (p.value, p.stderr) for p in res.parameters}
    cell = {k.split(".")[-1]: v for k, v in par.items() if k.startswith("phases.0.cell.")}
    err = {}
    ref_cell = None
    if truth is not None:
        ref_cell = dict(zip("a b c alpha beta gamma".split(), truth))
    elif case in REFERENCE:
        ref_cell = REFERENCE[case]
    if ref_cell:
        for k, (v, e) in cell.items():
            if k in ref_cell:
                err[k] = dict(d=v - ref_cell[k], esd=e,
                              z=((v - ref_cell[k]) / e) if e else None,
                              ppm=1e6 * (v - ref_cell[k]) / ref_cell[k])
    inten = ref._model.pawley_x0()
    off = np.zeros(pb.n, dtype=bool)
    off[pb.off_data] = True
    on_med = float(np.median(inten[~off])) if (~off).any() else None
    off_max = float(inten[off].max()) if off.any() else None
    codes = {}
    for d in res.diagnostics:
        if d.level in ("warning", "error") or d.code in ("PAWLEY_OVERLAP_UNRESOLVED",
                                                         "FLAT_DIRECTION", "HIGH_CORRELATION"):
            codes[d.code] = codes.get(d.code, 0) + 1
    ds = getattr(res, "data_support", None)
    tt, fw, grouped = census(ref, (lo, upper), data)
    return dict(
        case=case, seed=seed, lam=lam, range=label, upper=round(upper, 4),
        secs=round(secs, 1), status=res.status,
        converged=bool(getattr(res, "converged", res.status == "converged")),
        n_eval=sum(s.n_iterations for s in res.stages), n_cols=int(pb.n),
        n_on=int(len(tt)), n_grouped=int(grouped.sum()), n_off=len(pb.off_data),
        off_over_median=(off_max / on_med if (off_max is not None and on_med) else None),
        rwp=res.statistics.rwp, cell=cell, err=err, codes=codes,
        n_unique=(ds.n_unique_reflections if ds else None),
        n_eff=(ds.n_effective_observations if ds else None),
        zero=par.get("instrument.zero"),
    ), (tt, grouped)


def emit(rec, case):
    with (OUT / f"range_{case}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(json.dumps({k: v for k, v in rec.items() if k not in ("curve",)}), flush=True)


def run(case, seed=1):
    data, ins, cand, lim, truth = load(case, seed)
    lo = lim[0] if lim is not None else float(min(data.two_theta))
    hi = lim[1] if lim is not None else float(max(data.two_theta))
    done = {}

    def one(lam, label, upper):
        key = (lam, round(upper, 4))
        if key in done and done[key]["range"] == label:
            return done[key]              # already emitted under this label
        if key in done:
            rec = dict(done[key], range=label)
        else:
            try:
                rec, cen = fit(case, seed, data, ins, cand, lim, truth, lam, label, upper)
            except Exception as exc:
                rec, cen = dict(case=case, seed=seed, lam=lam, range=label, upper=upper,
                                error=f"{type(exc).__name__}: {exc}"), None
            done[key] = rec
            rec = dict(rec)
            rec["_cen"] = cen
        emit({k: v for k, v in rec.items() if k != "_cen"}, case)
        return rec

    base = one(1.0, "full", hi)
    cen = base.get("_cen")
    cut = None
    if cen is not None:
        tt, grouped = cen
        cut = cut_point(tt, grouped)
        emit(dict(case=case, seed=seed, kind="census", lo=lo, hi=hi, cut=cut,
                  n_on=int(len(tt)), frac_grouped=float(grouped.mean()) if len(tt) else None,
                  curve=curve(tt, grouped, lo, hi)), case)
    upper_cut = cut if (cut is not None and cut < hi - 1e-6) else hi
    for lam in LAMS:
        one(lam, "full", hi)
        one(lam, "cut", upper_cut)
    for f in SWEEP:
        one(1.0, f"sweep{f}", lo + f * (hi - lo))


def split(case, seed=1):
    """The overlap weight apart from the ridge's: overlap 0, 0.01 and 0.1
    with the ridge held at 1, on the full range."""
    data, ins, cand, lim, truth = load(case, seed)
    hi = lim[1] if lim is not None else float(max(data.two_theta))
    for lov in (0.0, 0.01, 0.1):
        rec, _cen = fit(case, seed, data, ins, cand, lim, truth, (lov, 1.0), "full", hi)
        rec["lam"] = f"overlap{lov}_ridge1"
        emit(rec, case)


if __name__ == "__main__":
    cmd, case, *rest = sys.argv[1:]
    {"run": run, "split": split}[cmd](case, int(rest[0]) if rest else 1)
