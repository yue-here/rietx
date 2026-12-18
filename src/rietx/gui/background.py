"""The background curve and the band it may move in (WP-2129).

``GET /api/background`` serves the Background graph tab: the observed pattern
on the fitted channels, the background curve at the working state's values,
and ``band_esd``, the esd of that curve at each channel. The tab draws the band
at a multiple of it. **Nothing is written.**

The band is ``optimize.background_band.background_esd`` with every row of the
residual kept, P-spline penalty rows included; that module has the formula,
its derivation and why a Pawley result records the data-rows-only variant
instead (WP-2368).

Three choices make it the same number the package's esds are.

- **J and the residual are the solver's own** (``least_squares._make_jacobian``
  and ``_make_residual``), on the compile ``gui.preview`` caches per working
  state, so the columns are the analytic ones a fit takes.
- **The free set is the working one** less what the intensity mode force-fixes
  (``refine.mode_fixed_column``, as ``Refinement.suggest`` builds it): the set a
  one-cycle run refines. A held term has no column and so no variance, which
  is what "a held term keeps its value from the previous cycle" means here.
- **Cov is ``statistics.normal_factors``**, the equilibrated guarded solve every
  esd goes through, with χ²_red and f over the data rows as in
  ``least_squares._covariance_and_inflation``.

The answer is absent rather than zero where the chapter's rule says so: with no
free column reaching the background (``band_absent = "no free background
term"``), and where such a column is one the data do not constrain, 1/d = 0
or a direction the covariance discards (``"unmeasured"``, WP-2219). The band
is linearised at the current values, so before a fit converges it describes
the curvature there and nothing more.

The answers are cached per working state on ``gui.preview``'s key, one per
set of pending holds, so a hold, a vary change or a λ edit, each of which moves
the head, recomputes them, and a chip pressed and released costs one band.

``hold`` names paths a person has held and not yet applied (WP-2218): the
rebuilt page's Background graph draws the band the next fit would have while
a "Hold at last fit" chip is pending, as ``/api/preview`` draws the curves at
pending values. Each is held on this call's table alone, which is what the hold
verb would do to the working table (``ParameterTable.set_held``), so the band
is the one the applied hold gives. A hold may be a glob, resolved as
``Refinement.hold`` resolves one, and may name any parameter: a held scale
moves the background's band through the covariance too. A pending *release*
needs no arm: a released parameter comes back fixed (``Refinement.unhold``), so
its band is the held one. A literal path the table does not have is refused,
never ignored, while a glob matching nothing is an empty sweep
(``params.vector.is_literal_path``). The hold verb accepts that glob too and
warns (WP-2303), so the band never refuses a hold that Apply accepts.
"""

from __future__ import annotations

import fnmatch
import threading
import weakref
from typing import Any

import numpy as np

from ..optimize.background_band import background_columns, background_esd
from ..optimize.least_squares import _make_jacobian, _make_residual
from ..optimize.statistics import count_free_parameters
from ..params.vector import is_literal_path
from ..viz.packed import Packed
from . import preview

#: per open ``Project``: the working state's key and its answers, one per set of
#: pending holds, so a release after a press is free (WP-2218)
_CACHE: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_CACHE_LOCK = threading.Lock()


class UnknownHold(ValueError):
    """A pending hold names a literal path the working table does not have."""

    def __init__(self, missing: list[str]):
        super().__init__(f"no parameter to hold: {', '.join(missing)}")
        self.missing = missing


def _free_table(project):
    """The working table with the intensity mode's force-fixed columns dropped."""
    from ..refine import mode_fixed_column
    from ..schemas.common import phase_modes

    table = project.refinement._working_table()
    # per phase: a Pawley phase beside Rietveld ones, or one holding extracted
    # intensities (WP-2321), whose dummy atoms are force-fixed too
    mode = phase_modes(project.refinement.structure, project.doc.mode)
    if any(m != "rietveld" for m in mode):
        reach = table.column_reach()
        fixed = [p for p in table.free_paths
                 if mode_fixed_column(reach.get(p, [p]), mode)]
        if fixed:
            table.set_vary(fixed, False)
    return table


def _terms(project) -> list[dict[str, Any]]:
    """The background's own rows, as ``GET /api/params`` serves them."""
    out = []
    for row in project.parameters():
        if not row.path.startswith("instrument.background."):
            continue
        out.append({"path": row.path, "value": row.value, "esd": row.esd,
                    "vary": row.vary, "held": row.held,
                    "refinable": row.refinable,
                    "held_because": row.held_because})
    return out


def _kind(instrument, terms: list[dict[str, Any]]) -> dict[str, Any]:
    """What the graph needs to draw the background's own controls, by kind.

    A manual background (WP-2382) serves its curve and its points: each
    point's path, 2θ and height at the working values, and whether the hold
    register holds it, read off ``terms`` so the two never disagree. A
    Chebyshev's terms and a P-spline's coefficients are ``terms`` alone. Every
    kind of ``Background`` is named here, so a new kind fails
    ``test_every_background_kind_is_served`` until it is given its branch.
    """
    bkg = instrument.background
    info: dict[str, Any] = {"kind": bkg.kind}
    if bkg.kind == "pspline":
        info["lambda_smooth"] = bkg.lambda_smooth
        info["lambda_units"] = bkg.lambda_units
    elif bkg.kind == "manual":
        held = {t["path"]: t["held"] for t in terms}
        info["curve"] = bkg.curve
        info["points"] = [
            {"path": f"instrument.background.h{k}", "two_theta": tt,
             "height": h.value, "held": held.get(f"instrument.background.h{k}", False)}
            for k, (tt, h) in enumerate(zip(bkg.two_theta, bkg.heights))]
    elif bkg.kind not in ("chebyshev", "fixed_plus_chebyshev"):
        raise ValueError(f"the Background graph has no controls for a {bkg.kind!r} "
                         "background")
    return info


def band_esd(model, table) -> tuple[np.ndarray | None, dict[str, Any]]:
    """σ_b at every fitted channel, and the facts the header reports beside it.

    ``optimize.background_band.background_esd`` with every row kept, at the
    working state's values. Returns ``None`` for the band, with
    ``band_absent`` naming why, where the chapter's absent-rather-than-zero
    rule applies.
    """
    theta = np.asarray(table.x0(), dtype=np.float64)
    if model.pawley is not None:
        theta = np.concatenate([theta, model.pawley_x0()])
    n_free = count_free_parameters(model, table)
    facts: dict[str, Any] = {"n_free": n_free, "n_background_free": 0,
                             "n_other_free": n_free,
                             "chi2_red": None, "esd_inflation": None,
                             "band_absent": None}
    if not background_columns(model, table):
        facts["band_absent"] = "no free background term"
        return None, facts
    resid = np.asarray(_make_residual(model, table)(theta), dtype=np.float64)
    jac = np.asarray(_make_jacobian(model, table)(theta), dtype=np.float64)
    curve = background_esd(model, table, theta, jac, resid, data_rows_only=False)
    facts.update(n_background_free=curve.n_background_free,
                 n_other_free=curve.n_free - curve.n_background_free,
                 chi2_red=curve.chi2_red, esd_inflation=curve.factor)
    if curve.column_unmeasured:
        facts["band_absent"] = "unmeasured"
        return None, facts
    return curve.esd, facts


def answer(project, hold: list[str] | None = None) -> Packed:
    """The packed answer to ``GET /api/background``; the module docstring has it."""
    holds = tuple(sorted(set(hold or ())))
    state = preview._key(project)
    with _CACHE_LOCK:
        hit = _CACHE.get(project)
        if hit is not None and hit[0] == state and holds in hit[1]:
            return hit[1][holds]
    base = preview._base(project)
    with base.lock:
        model = base.model
        table = _free_table(project)
        if holds:
            known = [e.path for e in table.entries]
            hits = {h: [p for p in known if fnmatch.fnmatchcase(p, h)] for h in holds}
            if missing := [h for h in holds if not hits[h] and is_literal_path(h)]:
                raise UnknownHold(missing)
            table.set_held(sorted({p for found in hits.values() for p in found}), True)
        esd, facts = band_esd(model, table)
        values = table.decode(table.x0())
        y_bkg = np.asarray(model.background(values), dtype=np.float64)
    arrays = {"two_theta": np.asarray(model.tt, dtype=np.float64),
              "y_obs": np.asarray(model.y_obs, dtype=np.float64),
              "y_background": y_bkg}
    if esd is not None:
        arrays["band_esd"] = esd
    terms = _terms(project)
    header = {"head": state[0], "pending_holds": list(holds),
              **_kind(project.refinement.instrument, terms),
              "terms": terms, **facts}
    packed = Packed(header, arrays)
    with _CACHE_LOCK:
        hit = _CACHE.get(project)
        answers = hit[1] if hit is not None and hit[0] == state else {}
        answers[holds] = packed
        _CACHE[project] = (state, answers)
    return packed
