"""The four stopping tests of #2721, patched onto the shipped driver (WP-2317).

``use(arm)`` replaces what ``optimize.lm._max_shift_over_esd`` returns.  The
driver, the plans and every other setting stay as shipped, and the driver goes
on comparing the reading with 0.1.

==========  ===============================================================
``shipped``  the largest |shift|/esd of one parameter (R6)
``joint``    sqrt(D'AD / chi2), the joint shift, as the sparse branch reads it
``joint_p``  ``joint`` / sqrt(p), p the free parameters of the solve
``fall``     ``shipped``, and the step's predicted fall in S under 1e-3 of S
``ref``      no shift test, and the last stage's ``ftol`` at 1e-12
==========  ===============================================================

chi2 is capped at 1 in every arm, as shipped.  1e-3 is the relative change in
chi2 GSAS-II stops on (``docs/practice.md`` § When a fit stops).  An esd goes as
the square root of S, so a fall of 1e-3 left behind widens it by 0.05 %.  The
environment variable ``FALL_REL`` sets another limit.

``TRACE`` holds one row for each reading of the test: every arm's reading at
that point, so a solve under ``ref`` says where each arm would have stopped.
"""
from __future__ import annotations

import os

import numpy as np
from scipy import sparse

import rietx.optimize.lm as lm

FALL_REL = float(os.environ.get("FALL_REL", "1e-3"))
TOL = 0.1
ARMS = ("shipped", "joint", "joint_p", "fall", "ref")

_shift, _trial, _minimize = lm._max_shift_over_esd, lm._trial_step, lm.minimize
_now: dict = {"arm": "shipped", "b": None}
TRACE: list[dict] = []
SOLVES: list[dict] = []


def readings(A, step, b, s, n_dof) -> dict:
    """Every arm's reading of one undamped step."""
    chi2 = min(s / n_dof, lm._SHIFT_CHI2_CAP) if n_dof > 0 else 1.0
    q = max(float(step @ (A @ step)), 0.0)
    joint = float(np.sqrt(q / chi2))
    fall = lm._predicted_fall(A, b, step)
    single = _shift(A, step, s, n_dof=n_dof)
    return {"single": single, "joint": joint, "p": len(step), "fall": fall, "s": s,
            "n_dof": n_dof, "sparse": bool(sparse.issparse(A)),
            "shipped": single, "joint_p": joint / np.sqrt(len(step)),
            "fall_arm": max(single, TOL * fall / (FALL_REL * s))}


def _spy_trial(A, b, *args, **kwargs):
    _now["b"] = b
    return _trial(A, b, *args, **kwargs)


def _read(A, step, s, *, n_dof):
    if _now["arm"] == "shipped" and not _now.get("trace"):
        return _shift(A, step, s, n_dof=n_dof)
    if _now["arm"] in ("joint", "joint_p") and not _now.get("trace"):
        # the arm as it would ship: no eigensolve, so its wall clock is its own
        chi2 = min(s / n_dof, lm._SHIFT_CHI2_CAP)
        joint = float(np.sqrt(max(float(step @ (A @ step)), 0.0) / chi2))
        return joint / np.sqrt(len(step)) if _now["arm"] == "joint_p" else joint
    row = readings(A, step, _now["b"], s, n_dof)
    TRACE.append(row)
    return row[{"fall": "fall_arm", "ref": "single"}.get(_now["arm"], _now["arm"])]


def _spy_minimize(*args, **kwargs):
    if kwargs.get("shift_tol") is not None and _now["arm"] == "ref":
        kwargs.update(shift_tol=-1.0, ftol=1e-12)     # read, never stopped on
    first = len(TRACE)
    out = _minimize(*args, **kwargs)
    SOLVES.append({"last": kwargs.get("shift_tol") is not None, "nfev": out.nfev,
                   "njev": out.njev, "n_outer": out.n_outer, "p": len(out.x),
                   "s": 2.0 * out.cost, "termination": out.termination,
                   "trace": TRACE[first:]})
    return out


def use(arm: str, trace: bool = False) -> None:
    if arm not in ARMS:
        raise ValueError(f"arm {arm!r} is not one of {ARMS}")
    _now.update(arm=arm, trace=trace)
    TRACE.clear()
    SOLVES.clear()
    lm._max_shift_over_esd = _read
    lm._trial_step = _spy_trial
    lm.minimize = _spy_minimize
