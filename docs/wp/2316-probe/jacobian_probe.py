"""WP-2316 synthesis probe: what a frozen-intensity Jacobian misses when the
intensities are re-solved to their partition fixed point at every θ.

At main's final answer (θ0, the last stage's free set), on the result's own
compile (frozen windows):
  I*(θ)  = the partition's fixed point at θ, by the Newton solve of newton_probe
  r(θ,I) = (y_obs − y_calc(θ, I))/σ
  J_p    = ∂r/∂θ at I fixed at I*(θ0)          (what Le Bail practice's LM uses)
  J_t    = d r(θ, I*(θ))/dθ                     (the reduced function's Jacobian)
both by central differences.  Restraint rows are left out, so a P-spline
background (#740) is outside it.  Reports, per refined parameter, the column-norm
ratio |J_t|/|J_p| and one Gauss-Newton step on each from θ0, in esds (esd from
J_p, χ²-scaled).  A J_p step near zero says main sits at the joint fixed point;
the J_t step estimates how far the minimiser of the reduced χ² lies from it.

    .venv/bin/python -I <this file> CASE
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import newton_probe as P  # noqa: E402

from rietx.params.vector import ParameterTable  # noqa: E402


def main(name):
    data, structure, ins, plan, limits = P.case(name)
    ref = P.rx.Refinement(structure.model_copy(deep=True), ins.model_copy(deep=True),
                          history=False)
    t0 = time.perf_counter()
    res = ref.fit(data, mode="lebail", plan=plan, two_theta_limits=limits, telemetry=False)
    print(f"FIT {name} wall {time.perf_counter() - t0:.1f}s rwp {100 * res.statistics.rwp:.4f}",
          flush=True)
    model = ref._model
    table = ParameterTable(ref.structure, ref.instrument)
    v0 = dict(table.decode(table.x0()))
    rows = [p for p in res.parameters if p.path in v0 and p.stderr]
    paths = [p.path for p in rows]
    sizes = [len(cp.hkl_intensity) for cp in model.phases]
    ends = np.cumsum(sizes)[:-1]
    sig = np.asarray(model.sigma)
    yobs = np.asarray(model.y_obs)

    def put(x):
        for cp, v in zip(model.phases, np.split(x, ends), strict=True):
            cp.hkl_intensity = v.copy()

    def istar(values, start):
        a, net, _ = P.build_a(model, values)
        x, *_ = P.newton(a, net, start)
        return x

    def resid(values, x):
        put(x)
        return (yobs - np.asarray(model.evaluate(values))) / sig

    x0 = np.concatenate([np.asarray(cp.hkl_intensity, float) for cp in model.phases])
    x0 = istar(v0, x0)
    r0 = resid(v0, x0)
    n = len(paths)
    jp = np.empty((r0.size, n))
    jt = np.empty((r0.size, n))
    for j, path in enumerate(paths):
        h = 1e-3 * rows[j].stderr
        vp, vm = dict(v0), dict(v0)
        vp[path] += h
        vm[path] -= h
        jp[:, j] = (resid(vp, x0) - resid(vm, x0)) / (2 * h)
        jt[:, j] = (resid(vp, istar(vp, x0)) - resid(vm, istar(vm, x0))) / (2 * h)
    dof = max(r0.size - n, 1)
    chi2 = float(r0 @ r0) / dof
    cov = np.linalg.pinv(jp.T @ jp) * chi2
    esd = np.sqrt(np.diag(cov))
    step_p = -np.linalg.lstsq(jp, r0, rcond=None)[0]
    step_t = -np.linalg.lstsq(jt, r0, rcond=None)[0]
    # does the reduced step actually lower the reduced χ²?
    vt = dict(v0)
    for j, path in enumerate(paths):
        vt[path] += step_t[j]
    rt = resid(vt, istar(vt, x0))
    print(f"CASE {name} n_params {n} chi2_red {chi2:.4f} S0 {r0 @ r0:.6g} "
          f"S after reduced step {rt @ rt:.6g}", flush=True)
    for j, path in enumerate(paths):
        ratio = np.linalg.norm(jt[:, j]) / max(np.linalg.norm(jp[:, j]), 1e-300)
        cosang = float(jt[:, j] @ jp[:, j]) / max(np.linalg.norm(jt[:, j]) * np.linalg.norm(jp[:, j]), 1e-300)
        print(f"  {path:45s} esd {esd[j]:.3g} (fit {rows[j].stderr:.3g}) |Jt|/|Jp| {ratio:.3f} "
              f"cos {cosang:.3f} step_p/esd {step_p[j] / esd[j]:+.3f} step_t/esd {step_t[j] / esd[j]:+.3f}",
              flush=True)
    # the esds a reduced-Jacobian fit would quote
    cov_t = np.linalg.pinv(jt.T @ jt) * chi2
    esd_t = np.sqrt(np.diag(cov_t))
    print("  esd_t/esd_p " + " ".join(f"{p.rsplit('.', 1)[-1]}:{et / ep:.2f}"
                                       for p, et, ep in zip(paths, esd_t, esd, strict=True)))


if __name__ == "__main__":
    main(sys.argv[1])
