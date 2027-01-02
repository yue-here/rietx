"""What each stop of the shipped test left behind, over any set of tests (WP-2317, #2721).

usage: PYTHONPATH=docs/wp/2317-probe/joint_shift CENSUS=<dir> python -m pytest -p census TESTS

A pytest plugin.  Every solve of the default driver runs as shipped, and its
answer is handed on unchanged.  From the point it stopped at, on the same frozen
model, a second solve goes on with no shift test and ``ftol`` 1e-12.  One JSON
line per solve goes to ``CENSUS/<worker>.jsonl``: every arm's reading at the stop,
the fall in S the linear model predicted there, the fall the second solve found,
and the largest move of a value (in the esds at the end) and of an esd between the
two.  A solve that ended on another test than the shift one is read too, and
followed on only where the predicted fall is over 1e-5 of S.  A second solve is cut
at 90 s and reads ``"cut": true``.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
from scipy import sparse

import rietx.optimize.least_squares as lsq
import rietx.optimize.lm as lm
from rietx.optimize import statistics

OUT = Path(os.environ["CENSUS"])
OUT.mkdir(parents=True, exist_ok=True)
FILE = OUT / f"{os.environ.get('PYTEST_XDIST_WORKER', 'main')}-{os.getpid()}.jsonl"

_minimize, _trial, _shift, _drive = (lm.minimize, lm._trial_step, lm._max_shift_over_esd,
                                     lsq._drive_single)
_now: dict = {"b": None, "rows": None, "paths": None}


class _Cut(Exception):
    pass


def _spy_trial(A, b, *args, **kwargs):
    _now["b"] = b
    return _trial(A, b, *args, **kwargs)


def _spy_shift(A, step, s, *, n_dof):
    single = _shift(A, step, s, n_dof=n_dof)
    if _now["rows"] is not None:
        chi2 = min(s / n_dof, lm._SHIFT_CHI2_CAP) if n_dof > 0 else 1.0
        _now["rows"].append({
            "single": single, "joint": float(np.sqrt(max(float(step @ (A @ step)), 0.0) / chi2)),
            "fall": lm._predicted_fall(A, _now["b"], step), "sparse": bool(sparse.issparse(A))})
    return single


def _spy_drive(model, table, *args, **kwargs):
    _now["paths"] = list(table.free_paths)
    _now["stage"] = kwargs.get("stage")
    try:
        return _drive(model, table, *args, **kwargs)
    finally:
        _now["paths"] = None


def _sigma(J, r, build):
    """sqrt(chi2_red (A+)_ii), as the reported esd without its Berar-Lelann factor."""
    A, _ = build(J, r)
    A = np.asarray(A.toarray() if sparse.issparse(A) else A, dtype=float)
    d = np.sqrt(np.maximum(np.diag(A), 0.0))
    live = d > 0.0
    out = np.full(len(d), np.nan)
    if live.any():
        w, V = np.linalg.eigh(A[np.ix_(live, live)] / np.outer(d[live], d[live]))
        keep = np.abs(w) > statistics.PINV_RCOND * np.abs(w).max()
        out[live] = np.sqrt((V[:, keep] ** 2) @ (1.0 / np.abs(w[keep]))
                            * float(r @ r) / max(len(r) - len(d), 1)) / d[live]
    return out


def _spy_minimize(residual, jacobian, x0, **kwargs):
    paths, stage = _now["paths"], _now.get("stage")
    out = _minimize(residual, jacobian, x0, **kwargs)
    try:
        row = _measure(out, residual, jacobian, kwargs, paths, stage)
    except Exception as err:        # a probe never fails the test it watches
        row = {"error": repr(err)}
    finally:
        _now["rows"] = None
        residual(out.x)             # any buffer a trial wrote is the answer's again
    row["test"] = os.environ.get("PYTEST_CURRENT_TEST", "").split(" ")[0]
    with FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return out


def _measure(out, residual, jacobian, kwargs, paths, stage) -> dict:
    n, p, s = len(out.fun), len(out.x), 2.0 * out.cost
    row = {"stage": stage, "last": kwargs.get("shift_tol") is not None, "n": n, "p": p, "s": s,
           "termination": out.termination, "nfev": out.nfev, "n_outer": out.n_outer}
    if p == 0 or n <= p or not s > 0.0:
        return row
    quiet = {k: v for k, v in kwargs.items() if k not in ("callback", "on_trial", "check",
                                                          "profile_stop")}
    _now["rows"] = rows = []
    _minimize(residual, jacobian, out.x.copy(), **{**quiet, "shift_tol": np.inf, "max_nfev": 2})
    _now["rows"] = None
    if not rows:
        return row
    row.update(rows[0], fall_rel=rows[0]["fall"] / s)
    if not (out.termination == "shift_over_esd" or row["fall_rel"] > 1e-5):
        return row
    limit = time.monotonic() + 90.0

    def check():
        if time.monotonic() > limit:
            raise _Cut

    try:
        end = _minimize(residual, jacobian, out.x.copy(),
                        **{**quiet, "shift_tol": None, "ftol": 1e-12, "max_nfev": 400,
                           "check": check})
    except _Cut:
        return {**row, "cut": True}
    row.update(end_s=2.0 * end.cost, found_rel=1.0 - 2.0 * end.cost / s,
               end_termination=end.termination, end_nfev=end.nfev)
    if p > 600:
        return row
    build = kwargs.get("normal_equations") or lm._normal_equations
    at, to = _sigma(out.jac, out.fun, build), _sigma(end.jac, end.fun, build)
    with np.errstate(all="ignore"):
        esd, val = np.abs(at / to - 1.0), np.abs(out.x - end.x) / to
    for name, v in (("esd_change", esd), ("value_esd", val)):
        if np.isfinite(v).any():
            i = int(np.nanargmax(np.where(np.isfinite(v), v, np.nan)))
            row[name] = float(v[i])
            row[name + "_at"] = paths[i] if paths and i < len(paths) else f"column {i}"
    return row


lm.minimize = _spy_minimize
lm._trial_step = _spy_trial
lm._max_shift_over_esd = _spy_shift
lsq._drive_single = _spy_drive
