"""The shipped field against the probe's number, on every case task 1 ran (WP-2368, task 2).

python field_check.py ROOT [workers]

``RefinementResult.y_background_esd`` marginalises every free column (cell, widths,
zero, scale) where ``background_band.data_band`` held the cell and widths, and it
carries χ²_red and the Bérar-Lelann factor where the probe used unit χ².  This
reruns the simulated cases (six, three backgrounds, five seeds), the three real
patterns and the seven standards, and prints both numbers over the last tenth of
the range as a % of the observed intensity, the level task 1 settled.
"""
import multiprocessing as mp
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
PROBE = ROOT / "docs" / "wp" / "2368-probe"
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 4
sys.argv = [sys.argv[0], str(ROOT)]          # background_band reads argv[1]
sys.path[:0] = [str(PROBE)]
warnings.simplefilter("ignore")

import background_band as B  # noqa: E402
import numpy as np  # noqa: E402
import real_patterns as R  # noqa: E402
import standards_band as S  # noqa: E402

import rietx as rx  # noqa: E402

SIM_ARMS = ("chebyshev 4", "chebyshev 13", "auto p-spline")


def reading(r, res, ref=None):
    tt, y = np.asarray(res.two_theta), np.asarray(res.y_obs)
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    field = res.y_background_esd
    out = dict(rwp=100 * res.statistics.rwp, status=res.status)
    if field is None:
        out.update(field=None, undet=None)
    else:
        f = np.array([np.nan if e is None else e for e in field])
        out.update(field=100 * np.nanmean((f / y)[end]) if np.isfinite(f[end]).any() else np.inf,
                   undet=int(np.isnan(f).sum()), undet_end=int(np.isnan(f[end]).sum()))
    d = B.data_band(r, res)
    out["probe"] = None if d is None else 100 * float((d / y)[end].mean())
    if ref is not None:
        out["err"] = 100 * float((np.asarray(res.y_background) / ref - 1)[end].mean())
    return out


def simulated(job):
    name, seed, arm = job
    try:
        data, truth = B.simulate(name, seed)
        bkg = (B.cheb(int(arm.split()[1]), data) if arm.startswith("chebyshev")
               else rx.auto_background(data, seed=True).background)
        r, res, dt = B.fit(name, data, bkg)
        ref = np.interp(np.asarray(res.two_theta), B.TT, truth)
        return ("sim", name, seed, arm), dict(reading(r, res, ref), seconds=dt)
    except Exception as exc:  # noqa: BLE001 - a probe records its failures
        return ("sim", name, seed, arm), dict(error=repr(exc)[:200])


def real(job):
    name, arm = job
    try:
        _, ref_res, _ = R.run(name, "rietveld", "chebyshev 13")
        t = time.perf_counter()
        r, res, _ = R.run(name, "pawley", arm)
        dt = time.perf_counter() - t
        return ("real", name, 0, arm), dict(reading(r, res, np.asarray(ref_res.y_background)),
                                            seconds=dt)
    except Exception as exc:  # noqa: BLE001
        return ("real", name, 0, arm), dict(error=repr(exc)[:200])


def standard(job):
    key, arm = job
    try:
        _, ref_res, _ = S.run(key, "rietveld")
        bg = None if arm == "recipe" else (lambda d: rx.auto_background(d, seed=True).background)
        r, res, dt = S.run(key, "pawley", bg)
        return ("std", key, 0, arm), dict(reading(r, res, np.asarray(ref_res.y_background)),
                                          seconds=dt)
    except Exception as exc:  # noqa: BLE001
        return ("std", key, 0, arm), dict(error=repr(exc)[:200])


def fmt(v):
    return "  none " if v is None else ("  undet" if not np.isfinite(v) else f"{v:7.1f}")


if __name__ == "__main__":
    print(f"field_check.py at {ROOT.name}, {rx.__version__}", flush=True)
    jobs = ([(simulated, (c, s, a)) for c in B.CASES for a in SIM_ARMS for s in range(1, 6)]
            + [(real, (n, a)) for n in R.PATTERNS for a in R.ARMS]
            + [(standard, (k, a)) for k in S.KEYS for a in ("recipe", "auto p-spline")])
    with ProcessPoolExecutor(WORKERS, mp_context=mp.get_context("spawn")) as ex:
        futs = [ex.submit(f, j) for f, j in jobs]
        for fu in futs:
            (kind, name, seed, arm), v = fu.result()
            if "error" in v:
                print(f"{kind:4s} {name:15s} {seed} {arm:14s} ERROR {v['error']}", flush=True)
                continue
            und = "" if v.get("undet") is None else f" undet {v['undet']:4d} (end {v['undet_end']:3d})"
            print(f"{kind:4s} {name:15s} {seed} {arm:14s} err {v.get('err', float('nan')):+8.1f}"
                  f"  field/obs {fmt(v['field'])}  probe/obs {fmt(v['probe'])}{und}"
                  f"  Rwp {v['rwp']:5.2f} {v['status']} {v['seconds']:.1f} s", flush=True)
