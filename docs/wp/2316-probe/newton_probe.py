"""WP-2316 angle 5 probe: the Le Bail partition's fixed point, by main's cycles
and by a bounded Newton solve, at each frozen stage state of a real fit.

Not package code.  Run with a rietx venv from the worktree root:

    .venv/bin/python -I <this file> CASE MODE

CASE: lamno3 | bigcell-lebail | fap | issue-740 | ...
MODE: states  -- run main's fit, capture every settled partition (tol > 0),
                 then solve each captured state by Newton and compare
      swap    -- run the whole fit with Newton in place of the partition
      main    -- run the whole fit as main does (the wall to compare swap with)

The objective (frozen Ω): f(I) = Σ_i y_i − net_i·log y_i, y = A·I, over I ≥ floor,
where A_ik = Σ_l weight_lk·Ω_lk,i is exactly the y_bragg the partition builds.
Its minimiser is the Richardson-Lucy (EM) fixed point the partition iterates to.
"""
from __future__ import annotations

import dataclasses
import os
import sys
import time
from pathlib import Path

import numpy as np
import scipy.linalg as sla
import scipy.sparse as sp

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "examples"))

import rietx as rx  # noqa: E402
from rietx.model import forward as fwd  # noqa: E402
from rietx.schemas.plan import CLOSING_WINDOW_TOL  # noqa: E402
from rietx.strategy.staged import resolve_plan  # noqa: E402

FLOOR = fwd.LEBAIL_INTENSITY_FLOOR
ORIG = fwd.CompiledModel.lebail_update
DEBUG = bool(os.environ.get("NDEBUG"))


def build_a(model, values):
    """Sparse A (channels × reflections over every phase) and the clipped net."""
    xp = fwd.get_backend()
    net = np.asarray(xp.maximum(
        model.y_obs - model.background(values) - model.extra_peak_curve(values), 0.0))
    terms = model._partition_terms(values)
    sizes = [len(cp.hkl_intensity) for cp in model.phases]
    offs = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    rows, cols, vals = [], [], []
    for off, lines in zip(offs, terms, strict=True):
        for line in lines:
            rows.append(line.channel)
            cols.append(off + line.owner)
            vals.append(line.weight[line.owner] * line.omega)
    n = int(sum(sizes))
    a = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(model.tt.size, n))
    a.sum_duplicates()
    return a, net, sizes


def em_step(a, at, net, x):
    y = a @ x
    ratio = np.divide(net, y, out=np.zeros_like(y), where=y > 1e-12)
    colsum = np.asarray(a.sum(axis=0)).ravel()
    new = np.divide(x * (at @ ratio), colsum, out=x.copy(), where=colsum > 0)
    return np.maximum(new, FLOOR)


def objective(a, net, x):
    y = a @ x
    live = y > 1e-12
    return float(y.sum() - (net[live] * np.log(y[live])).sum())


def newton(a, net, x0, *, tol=1e-12, maxit=300, tol_report=1e-7):
    """Projected Newton (Bertsekas 1982) on f over I >= FLOOR.

    A variable is held on the floor for the step when a diagonal Newton step
    would put it there (its gradient points out); the rest take the reduced
    Newton step, the held ones a diagonally scaled projected gradient step,
    and an Armijo search runs along the projection arc.  Where the search
    fails, one EM step is taken instead (EM never raises f).  A global scale
    step first puts the intensities at the data's magnitude.

    Returns (x, iterations to share <= tol_report, iterations to share <= tol,
    line-search halvings, EM fallbacks, final active count)."""
    at = a.T.tocsr()
    area = np.asarray(a.sum(axis=0)).ravel()
    dead = area <= 0
    x = np.maximum(x0.astype(np.float64).copy(), FLOOR)
    x[dead] = FLOOR
    # EM is multiplicative and fast while far off; Newton's step on a channel
    # whose y is far below its net only doubles y, so EM carries the start
    warm = 0
    while warm < 500:
        xn = em_step(a, at, net, x)
        xn[dead] = FLOOR
        share = float((area * np.abs(xn - x)).sum()) / float((area * xn).sum())
        x = xn
        warm += 1
        if share <= 1e-3:
            break
    fx = objective(a, net, x)
    it_report = None
    halvings, fallbacks = 0, warm
    nact = 0
    for it in range(1, maxit + 1):
        y = a @ x
        r = np.divide(net, y, out=np.zeros_like(y), where=y > 1e-12)
        g = area - at @ r                       # grad f = A^T (1 - net/y)
        w = np.divide(net, y * y, out=np.zeros_like(y), where=y > 1e-12)
        h = (at @ sp.diags(w) @ a).toarray()    # hess f = A^T diag(net/y^2) A
        dg = np.diag(h).copy()
        pos = dg[dg > 0]
        scale = float(np.median(pos)) if pos.size else 1.0
        dsafe = np.maximum(dg, 1e-8 * scale)
        active = dead | ((g > 0) & (x - g / dsafe <= FLOOR))
        free = ~active
        nact = int(active.sum())
        hf = h[np.ix_(free, free)]
        hf[np.diag_indices_from(hf)] += 1e-10 * dg[free] + (dg[free] <= 1e-14 * scale) * 1e-8 * scale
        d = np.zeros_like(x)
        try:
            c = sla.cho_factor(hf, lower=True, check_finite=False)
            d[free] = -sla.cho_solve(c, g[free], check_finite=False)
        except np.linalg.LinAlgError:
            d[free] = -np.linalg.lstsq(hf, g[free], rcond=None)[0]
        d[active] = -g[active] / dsafe[active]
        d[dead] = 0.0
        decrement = float(-(g[free] @ d[free]))    # Newton decrement squared: twice the predicted fall
        if decrement <= max(2e-9, 64 * np.finfo(float).eps * abs(fx)):
            if it_report is None:
                it_report = it - 1
            return x, it_report, it - 1, halvings, fallbacks, nact
        alpha, ok = 1.0, False
        for _ in range(40):
            xn = np.maximum(x + alpha * d, FLOOR)
            xn[dead] = FLOOR
            fn = objective(a, net, xn)
            if fn <= fx + 1e-4 * float(g @ (xn - x)) and fn <= fx:
                ok = True
                break
            alpha *= 0.5
            halvings += 1
        if not ok:
            xn = em_step(a, at, net, x)
            fn = objective(a, net, xn)
            fallbacks += 1
        share = float((area * np.abs(xn - x)).sum()) / float((area * xn).sum())
        if DEBUG and it < 12:
            near = np.argsort(x)[:3]
            print("  it", it, "dec", decrement, "alpha", alpha, "ok", ok, "nact", nact,
                  "df", fn - fx, "share", share, "low x", x[near], "g", g[near], "d", d[near])
        x, fx = xn, fn
        full = ok and alpha == 1.0
        if it_report is None and share <= tol_report and full:
            it_report = it
        if share <= tol and (full or not ok):
            return x, it_report, it, halvings, fallbacks, nact
    return x, it_report, None, halvings, fallbacks, nact


def case(name):
    if name in ("lamno3", "issue-740", "issue-740-weak", "corundum", "fap", "nac"):
        import test_lebail_cycles as t
        data, structure, ins, limits = t.FAMILIES[name]()
        plan = dataclasses.replace(resolve_plan("profile_only", "lebail"),
                                   closing_window_tol=CLOSING_WINDOW_TOL)
        return data, structure, ins, plan, limits
    import bench_refinement as b
    s = {c.key: c for c in b.CASES}[name].build()
    return s.data, s.structure, s.instrument, s.plan, s.limits


def fit(name):
    data, structure, ins, plan, limits = case(name)
    ref = rx.Refinement(structure.model_copy(deep=True), ins.model_copy(deep=True),
                        history=False)
    t0 = time.perf_counter()
    res = ref.fit(data, mode="lebail", plan=plan, two_theta_limits=limits, telemetry=False)
    wall = time.perf_counter() - t0
    return res, wall


def report_fit(tag, name, res, wall):
    st = " ".join(f"{s.name}:{s.termination}/{s.n_iterations}/{s.lebail_cycles_run}"
                  for s in res.stages)
    vals = {p.path: (p.value, p.stderr) for p in res.parameters}
    cell = " ".join(f"{k.rsplit('.', 1)[-1]}={v[0]:.6f}±{(v[1] or 0):.1g}"
                    for k, v in vals.items() if ".cell." in k)
    print(f"FIT {tag} {name} wall {wall:.1f}s rwp {100 * res.statistics.rwp:.4f}\n"
          f"   {st}\n   {cell}", flush=True)
    return vals


def mode_states(name):
    calls = []

    def recording(self, values, n_cycles=1, *, tol=0.0, check=None):
        x_in = np.concatenate([np.asarray(cp.hkl_intensity, float) for cp in self.phases])
        t0 = time.perf_counter()
        out = ORIG(self, values, n_cycles, tol=tol, check=check)
        dt = time.perf_counter() - t0
        if tol > 0.0:
            x_out = np.concatenate([np.asarray(cp.hkl_intensity, float) for cp in self.phases])
            calls.append(dict(model=self, values=dict(values), x_in=x_in, x_out=x_out,
                              run=out[0], settled=out[1], wall=dt, tol=tol, cap=n_cycles))
        return out

    fwd.CompiledModel.lebail_update = recording
    try:
        res, wall = fit(name)
    finally:
        fwd.CompiledModel.lebail_update = ORIG
    report_fit("main", name, res, wall)
    tot_main = tot_newton = 0.0
    worst_dy = worst_di = 0.0
    for i, c in enumerate(calls):
        model, values = c["model"], c["values"]
        t0 = time.perf_counter()
        a, net, sizes = build_a(model, values)
        t_build = time.perf_counter() - t0
        # the formulation check: one EM step on A against one model cycle
        ends = np.cumsum(sizes)[:-1]
        for cp, v in zip(model.phases, np.split(c["x_in"], ends), strict=True):
            cp.hkl_intensity = v.copy()
        ORIG(model, values, 1, tol=0.0)
        one = np.concatenate([np.asarray(cp.hkl_intensity, float) for cp in model.phases])
        mine = em_step(a, a.T.tocsr(), net, c["x_in"])
        em_err = float(np.max(np.abs(one - mine) / np.maximum(np.abs(one), 1e-300)))
        t0 = time.perf_counter()
        xn, it7, it12, halv, fb, nact = newton(a, net, c["x_in"])
        t_newton = time.perf_counter() - t0 + t_build
        # the answers' curves
        def curve(x):
            for cp, v in zip(model.phases, np.split(x, ends), strict=True):
                cp.hkl_intensity = v.copy()
            return np.asarray(model.evaluate(values))
        y_main, y_newt = curve(c["x_out"]), curve(xn)
        sig = np.asarray(model.sigma)
        dy = float(np.max(np.abs(y_main - y_newt) / sig))
        # conditional esd of each intensity, 1/sqrt(Fisher_kk) with the fit's weights
        fisher_diag = np.asarray((a.multiply(a)).T @ (1.0 / sig ** 2)).ravel()
        sig_i = np.divide(1.0, np.sqrt(fisher_diag), out=np.full_like(fisher_diag, np.inf),
                          where=fisher_diag > 0)
        di = np.abs(c["x_out"] - xn) / sig_i
        k = int(np.argmax(di))
        f_main, f_newt = objective(a, net, c["x_out"]), objective(a, net, xn)
        floor_main = int((c["x_out"] <= FLOOR * 1.0001).sum())
        floor_n = int((xn <= FLOOR * 1.0001).sum())
        tot_main += c["wall"]
        tot_newton += t_newton
        worst_dy, worst_di = max(worst_dy, dy), max(worst_di, float(di[k]))
        print(f"STATE {name} #{i} n={xn.size} main: cycles {c['run']} settled {c['settled']} "
              f"{c['wall']:.3f}s | newton: it(1e-7) {it7} it(1e-12) {it12} halvings {halv} em-cycles {fb} "
              f"{t_newton:.3f}s (A build {t_build:.3f}s) | max|dy|/sig {dy:.4f} "
              f"max|dI|/sig_cond {di[k]:.3g} at k={k} (I {c['x_out'][k]:.4g} vs {xn[k]:.4g}) "
              f"| f_main-f_newton {f_main - f_newt:.4g} | floor main {floor_main} newton {floor_n}"
              f" active {nact} | em-check {em_err:.2g}", flush=True)
        # restore what main left, so a later state is not disturbed
        curve(c["x_out"])
    print(f"SUM {name} states {len(calls)} main {tot_main:.2f}s newton {tot_newton:.2f}s "
          f"worst dy {worst_dy:.4f} worst dI/sig {worst_di:.3g}", flush=True)


def mode_swap(name):
    stats = []

    def newton_update(self, values, n_cycles=1, *, tol=0.0, check=None):
        if tol <= 0.0:
            return ORIG(self, values, n_cycles, tol=tol, check=check)
        if check is not None:
            check()
        a, net, sizes = build_a(self, values)
        x0 = np.concatenate([np.asarray(cp.hkl_intensity, float) for cp in self.phases])
        x, it7, it12, _, _, _ = newton(a, net, x0)
        for cp, v in zip(self.phases, np.split(x, np.cumsum(sizes)[:-1]), strict=True):
            cp.hkl_intensity = v
        stats.append(it12)
        return (300 if it12 is None else it12), it12 is not None

    fwd.CompiledModel.lebail_update = newton_update
    try:
        res, wall = fit(name)
    finally:
        fwd.CompiledModel.lebail_update = ORIG
    report_fit("swap", name, res, wall)
    print(f"SWAP {name} newton iterations per partition {stats}", flush=True)


def mode_main(name):
    res, wall = fit(name)
    report_fit("main", name, res, wall)


if __name__ == "__main__":
    {"states": mode_states, "swap": mode_swap, "main": mode_main}[sys.argv[2]](sys.argv[1])
