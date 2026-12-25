"""WP-1955 task 7: five ways to read the Gaussian width's slope, side by side.

It runs on PR #2397's branch (``wp1955-gaussian-width-floor``), whose
``CompiledModel.gauss_step_widths`` every version but A patches.  Main has no
such method.  From a checkout of that branch, with its own venv:

    RIETX_TELEMETRY=0 .venv/bin/python <this file> lab6 out.jsonl
    RIETX_TELEMETRY=0 .venv/bin/python <this file> series out.jsonl
    RIETX_TELEMETRY=0 .venv/bin/python <this file> others out.jsonl
    .venv/bin/python <this file> summary out.jsonl [out.jsonl ...]

Versions.  ε is the floor on Γ_G² (``caglioti._MIN_GAMMA_G2``, 1e-8 deg²).

    A        main: a forward difference of the widths
    B        the PR: the exact slope, zero under the floor
    C<k>     B with the slope read at max(Γ_G², k·ε); the model is unchanged
    D<k>     the model's own Γ_G follows its tangent below k·ε, so the slope
             C<k> uses is this model's true slope

The handover entry of 2026-12-22 (fourth session) calls D3 "D".  ``lab6``
also takes the gradient at each answer by a central difference of the residual,
which uses no Jacobian of the package.
"""
from __future__ import annotations

import json
import math
import os
import sys
from multiprocessing import get_context
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_name, "1")
sys.path.insert(0, os.getcwd())             # for `tests.`

import numpy as np  # noqa: E402

EPS = 1e-8
VERSIONS = ("A", "B", "C3", "C30", "C300", "D3", "D30")
#: the start of W, multiplied by 1 + this
NUDGES = (0.0, 3e-12, -7e-12, 1e-3, -1e-2, 3e-2, 1e-12, -3e-12, -1e-3, 1e-2, -3e-2, 5e-2)


class Version:
    """Patch the installed package to one version, and record every solve."""

    def __init__(self, name: str):
        self.kind, self.k = name[0], float(name[1:] or 0)
        self.solves: list[tuple[int, int]] = []
        self.last: dict = {}

    def __enter__(self):
        import rietx.model.forward as fwd
        import rietx.model.profiles.caglioti as cag
        import rietx.optimize.least_squares as ls
        import rietx.optimize.lm as lm

        self._undo = []

        def patch(owner, name, value):
            self._undo.append((owner, name, getattr(owner, name)))
            setattr(owner, name, value)

        exact, floor = fwd.CompiledModel.gauss_step_widths, cag.floor_gaussian_fwhm
        minimize, q = lm.minimize, self.k * EPS

        def tangent(g2):
            g = np.maximum(np.asarray(g2, dtype=float), EPS)
            line = math.sqrt(q) + (g - q) / (2.0 * math.sqrt(q))
            return np.where(g < q, line, np.sqrt(np.maximum(g, q)))

        def slope(model, ip, values, values_p, *, component=0):
            out = exact(model, ip, values, values_p, component=component)
            cp = model.phases[ip]
            _d, tts = model._cell_block(cp, model._phase_cell(ip, values),
                                        model.line_lambdas(values))
            rows = []
            for tt, (a, b) in zip(tts, out, strict=True):
                g = np.maximum(np.asarray(
                    model._line_gauss_squared(ip, values, 0.5 * tt, None)), EPS)
                width = tangent(g) if self.kind == "D" else np.sqrt(g)
                f = width / np.sqrt(np.maximum(g, q))
                rows.append((a * f, b * f))
            return rows

        def spy(residual, jacobian, x0, **kw):
            out = minimize(residual, jacobian, x0, **kw)
            self.solves.append((out.nfev, out.njev))
            self.last = dict(residual=residual, out=out, lo=kw["lo"], hi=kw["hi"],
                             ineqs=list(kw.get("inequalities") or []))
            return out

        patch(lm, "minimize", spy)
        if self.kind == "A":
            patch(ls, "_moves_gauss_only", lambda moved: False)
        if self.kind in "CD":
            patch(fwd.CompiledModel, "gauss_step_widths", slope)
        if self.kind == "D":
            for module in (cag, fwd):
                if getattr(module, "floor_gaussian_fwhm", None) is floor:
                    patch(module, "floor_gaussian_fwhm", tangent)
        return self

    def __exit__(self, *exc):
        for owner, name, value in reversed(self._undo):
            setattr(owner, name, value)

    def evaluations(self) -> int:
        return sum(n for n, _ in self.solves)


def gradient_left(last: dict) -> float:
    """The undamped step still open at the answer, in joint esd: ‖Uᵀr‖/s after
    the active rows and bounds take their share, with J from a central
    difference.  On an active floor the difference is taken just inside it."""
    from scipy.optimize import nnls

    residual, x = last["residual"], last["out"].x.copy()
    r = residual(x)
    n = len(x)
    s = math.sqrt(r @ r / (len(r) - n))
    scale = np.linalg.norm(np.asarray(last["out"].jac), axis=0)
    scale[scale == 0.0] = 1.0
    T = np.vstack([q.T for q in last["ineqs"]] or [np.zeros((0, n))])
    c = np.concatenate([q.c for q in last["ineqs"]] or [np.zeros(0)])
    width = np.concatenate([np.full(len(q.c), "instrument.profile" in q.label)
                            for q in last["ineqs"]] or [np.zeros(0, dtype=bool)])
    slack = T @ x + c
    active = slack < np.where(width, 1e-11, 1e-9 * max(1.0, np.abs(slack).max(initial=0.0)))
    at = x.copy()
    if (active & width).any():
        A = T[active & width] / scale
        lift = nnls(A @ A.T, np.maximum(1e-4 * EPS - slack[active & width], 0.0))[0]
        at = x + (A.T @ lift) / scale
    J = np.empty((len(r), n))
    for i in range(n):
        h = 1e-4 * s / scale[i]
        reach = np.abs(T[width, i]).max(initial=0.0)
        if reach > 0.0:
            h = min(h, 3e-5 * EPS / reach)
        e = np.zeros(n)
        e[i] = h
        J[:, i] = (residual(at + e) - residual(at - e)) / (2.0 * h)
    norm = np.linalg.norm(J, axis=0)
    live = norm > 1e-12 * norm.max()
    U, S, Vt = np.linalg.svd(J[:, live] / norm[live], full_matrices=False)
    keep = S > 1e-7 * S[0]
    U, S, Vt = U[:, keep], S[keep], Vt[keep]
    g = U.T @ r
    eye = np.eye(n)
    rows = np.vstack([T[active], eye[np.isclose(x, last["lo"])], -eye[np.isclose(x, last["hi"])]])
    W = ((rows[:, live] / norm[live]) @ Vt.T) / S
    size = np.linalg.norm(W, axis=1)
    W = W[size > 0.0] / size[size > 0.0, None]
    if len(W):
        g = g - W.T @ nnls(W.T, g, maxiter=20000)[0]
    return float(np.linalg.norm(g) / s)


def lab6_fit(task):
    """SRM 660c's protocol, or the same data with a Pitschke roughness whose c
    is seeded (first six nudges) or starts at 0 (last six)."""
    import rietx as rx
    from tests import test_seed_invariance as si
    from tests import test_window_domain as w

    case, held, name, i = task
    fit, build = rx.Refinement.fit, si.build_srm_inputs
    nudge = NUDGES[i] if case == "protocol" else NUDGES[i % 6]

    def held_fit(self, *a, **k):
        self.hold(["phases.*.cell.*"])
        return fit(self, *a, **k)

    def nudged():
        data, structure, instrument = build()
        instrument.profile.w.value *= 1.0 + nudge
        return data, structure, instrument

    if held:
        rx.Refinement.fit = held_fit
    try:
        with Version(name) as v:
            if case == "protocol":
                data, st, ins, plan, kw = w._protocol("lab6")
                ins.profile.w.value *= 1.0 + nudge
                res = rx.Refinement(st, ins, history=False).fit(data, plan=plan, **kw)
            else:
                si.build_srm_inputs = nudged
                res = si._pitschke_fit("lab6", None if i < 6 else 0.0)
            left = None
            if name[0] == "D":              # its own model, so inside the patch
                left = gradient_left(v.last)
        if left is None:
            left = gradient_left(v.last)
    finally:
        rx.Refinement.fit, si.build_srm_inputs = fit, build
    return dict(kind="lab6", case=case, held=held, v=name, i=i, chi2=res.statistics.chi2,
                rows=w._rows(res), evals=v.evaluations(), gradient=left)


def series_fit(task):
    """Five patterns 100 K apart, the last with a cell ``jump`` % larger."""
    import tempfile

    import rietx as rx
    from tests import test_instrument_hold_noise as h

    jump, seed, name = task
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "LaB6.cif"
        path.write_text(h.CIF, encoding="utf-8")
        lab6 = rx.Structure.from_cif(path)
    cells = [4.1566 * (1 + 5e-6 * 100 * i) for i in range(5)]
    cells[4] *= 1 + jump / 100.0
    patterns = [h._pattern(lab6, a, seed=seed + i) for i, a in enumerate(cells)]
    with Version(name) as v:
        series = rx.refine_sequential(
            patterns, h._with_cell(lab6, 4.1566 * 1.001), h._start_instrument(),
            plan="mccusker_default", x=[300, 400, 500, 600, 700], x_label="T (K)")
    last = series.entries[4]
    return dict(kind="series", jump=jump, seed=seed, v=name, rung=last.rung,
                ok=bool(last.statistics.rwp < 0.06), evals=v.evaluations())


def other_fit(task):
    import rietx as rx
    from tests import test_window_domain as w

    family, name = task
    data, st, ins, plan, kw = w._protocol(family)
    with Version(name) as v:
        res = rx.Refinement(st, ins, history=False).fit(data, plan=plan, **kw)
    return dict(kind="others", family=family, v=name, chi2=res.statistics.chi2,
                rows=w._rows(res), evals=v.evaluations())


TASKS = {
    "lab6": (lab6_fit, [(c, h, v, i) for h in (True, False) for c in ("protocol", "pitschke")
                        for i in range(12) for v in VERSIONS]),
    "series": (series_fit, [(j, s, v) for j in (2.0, 2.25, 2.5) for s in range(101, 201)
                            for v in VERSIONS]),
    "others": (other_fit, [(f, v) for f in ("nac", "fap", "cpd1a") for v in VERSIONS]),
}


def summary(rows):
    from tests.test_window_domain import _shift

    for held in (True, False):
        for case in ("protocol", "pitschke"):
            sel = [r for r in rows if r["kind"] == "lab6"
                   and (r["held"], r["case"]) == (held, case)]
            if not sel:
                continue
            best = min((r for r in sel if r["v"][0] != "D"), key=lambda r: r["chi2"])
            print(f"\nLaB6 {case}, cell {'held' if held else 'free'}")
            for v in VERSIONS:
                q = [r for r in sel if r["v"] == v]
                if not q:
                    continue
                moves = [_shift(r["rows"], best["rows"], background=False) for r in q]
                worst = max(moves, key=lambda m: m[0])
                print(f"  {v:5s} furthest {worst[0]:.3f} esd {worst[1]}, chi2 excess "
                      f"{max(r['chi2'] for r in q) - best['chi2']:.1e}, within 0.05 esd "
                      f"{sum(m[0] < 0.05 for m in moves)}/{len(q)}, evaluations "
                      f"{np.mean([r['evals'] for r in q]):.0f}, gradient left "
                      f"{np.median([r['gradient'] for r in q]):.3f} "
                      f"(at most {max(r['gradient'] for r in q):.3f}) joint esd")
    for jump in (2.0, 2.25, 2.5):
        for v in VERSIONS:
            q = [r for r in rows if r["kind"] == "series" and (r["jump"], r["v"]) == (jump, v)]
            if q:
                first = sum(r["ok"] and r["rung"] == "warm" for r in q)
                second = sum(r["ok"] and r["rung"] in ("warm", "warm_staged") for r in q)
                print(f"jump {jump} % {v:5s} first {first} second {second} any "
                      f"{sum(r['ok'] for r in q)} of {len(q)}, evaluations "
                      f"{np.mean([r['evals'] for r in q]):.0f}")
    for r in (r for r in rows if r["kind"] == "others"):
        main = next(q for q in rows if q["kind"] == "others"
                    and (q["family"], q["v"]) == (r["family"], "A"))
        move = _shift(r["rows"], main["rows"], background=False)
        print(f"{r['family']} {r['v']:5s} chi2 {r['chi2']:.9f} from main {move[0]:.1e} esd, "
              f"evaluations {r['evals']}")


if __name__ == "__main__":
    command, *paths = sys.argv[1:]
    if command == "summary":
        summary([json.loads(line) for p in paths
                 for line in Path(p).read_text(encoding="utf-8").splitlines()])
    else:
        run, tasks = TASKS[command]
        with get_context("spawn").Pool(3) as pool, open(paths[0], "w", encoding="utf-8") as out:
            for row in pool.imap_unordered(run, tasks):
                out.write(json.dumps(row) + "\n")
                out.flush()
