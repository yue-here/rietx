"""The background curve and the band it may move in (WP-2129).

``GET /api/background`` serves the Background graph tab: the observed pattern
on the fitted channels, the background curve at the working state's values,
and ``band_esd``, the esd of that curve at each channel. Beside them, a manual
background's points, or for any other kind ``manual_seed``, the points a Type
switch to a manual background places (:func:`manual_seed`, WP-2382). The tab draws the band
at a multiple of it. **Nothing is written.**

Which esd it is depends on the fit, and the header's ``band_from`` says which.

**With refined Pawley intensities it is the last fit's own**
(``band_from = "fit"``): ``RefinementResult.y_background_esd``, the esd from the
data rows alone, served and never recomputed (:func:`fitted_band`; the
maintainer's ruling on WP-2368, 2026-12-23). The band below counts a P-spline's
smoothness penalty as evidence, so it stays narrow around a background that has
sunk under crowded peaks. Recomputing the data-rows esd on the working table is
no substitute: that table can free a width the last solve held, which read 248 %
for the fit's 17.6 % on corundum. So the band is there only while the
finished fit still describes the curve: not in a reopened project, after an edit
or an applied hold, at a step drawn again from the history, or after a fit that
was cancelled (``band_absent = "no finished fit"``, :func:`_standing_fit`).

**On every other fit it is computed here** (``band_from = "working state"``):
``optimize.background_band.background_esd`` with every row of the residual kept,
P-spline penalty rows included; that module has the formula and its derivation.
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
or a direction the covariance discards (``"unmeasured"``, WP-2219). A fit's own
band says it per channel: a channel whose esd is undetermined is NaN, and a
band undetermined at every channel is ``"unmeasured"``. The computed band
is linearised at the current values, so before a fit converges it describes
the curvature there and nothing more.

**The curve comes first** (``band=0``, :func:`curve_answer`, WP-2431). The band
needs the compiled model, 50-270 ms on the shipped patterns, and the curve needs
only the background's own block. So the graph asks for the curve alone when it
changes and for the whole answer after it. The two compute the curve through the
same three functions (``forward.compile_background``,
``background_component_paths`` and ``background_curve``) on the same channels, so
they are equal bit for bit. The first answer says ``band_pending`` and carries
none of the band's facts.

The answers are cached per working state on ``gui.preview``'s key, one per
set of pending holds, so a hold, a vary change or a λ edit, each of which moves
the head, recomputes them, and a chip pressed and released costs one band.

``hold`` names paths a person has held and not yet applied (WP-2218): the
rebuilt page's Background graph draws the band the next fit would have while
a "Hold at last fit" chip is pending, as ``/api/preview`` draws the curves at
pending values. Each is held on this call's table alone, which is what the hold
verb would do to the working table (``ParameterTable.set_held``), so the band
is the one the applied hold gives. On a Pawley fit that is no band: applying a
hold drops the finished fit, whose esd was measured with the term free
(``Refinement.hold``). A hold may be a glob, resolved as
``Refinement.hold`` resolves one, and may name any parameter: a held scale
moves the background's band through the covariance too. A pending *release*
needs no arm: a released parameter is not free until a fit's plan frees it
(``Refinement.unhold``), so its band is the held one. A literal path the table does not have is refused,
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

from ..background.models import manual_design_matrix
from ..model.forward import (
    background_component_paths,
    background_curve,
    compile_background,
)
from ..optimize.background_band import background_columns, background_esd
from ..optimize.least_squares import _make_jacobian, _make_residual
from ..optimize.statistics import count_free_parameters
from ..params.vector import is_literal_path
from ..schemas.pattern import require_two_theta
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
                    "vary": row.free, "held": row.held,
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


#: Where a Type switch to a manual background starts placing points: these
#: fractions of the fitted channels, the prototype's five (WP-2382).
SEED_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
#: The most points a seed places: the Terms slider's top, so a seeded manual
#: background is never more flexible than the most flexible Chebyshev the graph
#: offers. A smooth curve stops well short of it (8 points on ``fap``).
SEED_MAX_POINTS = 16


def manual_seed(two_theta: np.ndarray, curve: np.ndarray, sigma: np.ndarray
                ) -> dict[str, list[float]]:
    """The points a switch to a manual background places, and their heights.

    The switch must not move the curve (the maintainer's ruling 6, WP-2382),
    and the five points the prototype places at quarters of the range move a
    steep curve a long way: by 6 σ at most on the fitted ``fap`` example, where
    eight points keep it within 0.63 σ (``nac`` needs only the five). So the
    five are where it starts. A point is then added
    at the channel where the cubic spline through the points departs furthest
    from the curve, in units of that channel's σ, until it departs by less than
    one σ everywhere, which leaves the fit's χ² where the curve had it. This is
    a greedy knot insertion (de Boor, *A Practical Guide to Splines*, 1978,
    ch. XII). The first and last points are the fitted range's own ends, which
    the points must cover (``manual_design_matrix``). A height is rounded to a
    tenth of the smallest σ, so the console's line is readable and moves the
    curve by no more than that. A channel without a weight (σ ≤ 0 or not
    finite) is left out of the test, as it is out of the fit.
    """
    tt = np.asarray(two_theta, dtype=np.float64)
    y = np.asarray(curve, dtype=np.float64)
    n = len(tt)
    if n < 2:
        return {"two_theta": [float(t) for t in tt], "heights": [float(v) for v in y]}
    sig = np.asarray(sigma, dtype=np.float64)
    weighted = np.isfinite(sig) & (sig > 0)
    scale = np.where(weighted, sig, np.inf)
    at = sorted({round(f * (n - 1)) for f in SEED_FRACTIONS})
    while len(at) < min(SEED_MAX_POINTS, n):
        drawn = y[at] @ manual_design_matrix(tt, tt[at], "cubic")
        miss = np.abs(drawn - y) / scale
        worst = int(np.argmax(miss))
        if not miss[worst] > 1.0:
            break
        at = sorted(set(at) | {worst})
    floor = float(sig[weighted].min()) if weighted.any() else 0.0
    places = max(0, int(np.ceil(-np.log10(floor / 10)))) if floor > 0 else 6
    return {"two_theta": [float(tt[i]) for i in at],
            "heights": [round(float(y[i]), places) for i in at]}


def _facts(model, table, band_from: str) -> dict[str, Any]:
    """The header's band fields before anything is measured."""
    n_free = count_free_parameters(model, table)
    n_background = len(background_columns(model, table))
    return {"band_from": band_from, "n_free": n_free,
            "n_background_free": n_background, "n_other_free": n_free - n_background,
            "chi2_red": None, "esd_inflation": None, "band_absent": None}


def _standing_fit(project):
    """The last fit's result while it still describes the working values, or ``None``.

    ``result_`` alone does not say so. A result drawn again from a node
    (a checkout, a watching window) ran no solve and carries no background esd.
    And a later fit that was cancelled keeps the stages it completed *and* the
    result before it, so its curve is not the one at the working values: the
    fit behind the head is then another node than the result's. A fit that
    refined no Pawley intensities measured no such esd either, and it still
    stands after the project's mode is set to Pawley, which moves no value.
    """
    from ..schemas.common import phase_modes

    refinement = project.refinement
    result, live = refinement.result_, refinement._answer_covariance
    if result is None or live is None or live[0] is not result:
        return None
    if "pawley" not in phase_modes(refinement.structure, result.mode):
        return None
    behind = project.history._fit_behind(refinement._head_id)
    return result if behind is not None and behind.id == result.node_id else None


def fitted_band(result, model, table, held: bool = False
                ) -> tuple[np.ndarray | None, dict[str, Any]]:
    """A Pawley fit's own ``y_background_esd`` per channel, and the header's facts.

    ``result`` is :func:`_standing_fit`'s answer. ``held`` says a pending hold
    would change the model, which drops the fit once it is applied. NaN marks a
    channel whose esd the data leave undetermined. A result over other
    channels (the fit range or an excluded region moved since) is no answer
    for the ones on screen.
    """
    facts = _facts(model, table, "fit")
    # what the next Refine changes: a term free now gets a band from it
    until_refine = ("no finished fit" if facts["n_background_free"]
                    else "no free background term")
    if held or result is None or not np.array_equal(result.x(), model.tt):
        facts["band_absent"] = until_refine
        return None, facts
    if result.y_background_esd is None:
        # the fit measured none: nothing in the background was free in it, or
        # it has no covariance
        reads = set(model.bkg_paths).union(*map(set, model.component_paths))
        free = any(p.path in reads for p in result.parameters)
        facts["band_absent"] = "unmeasured" if free else until_refine
        return None, facts
    esd = np.array([np.nan if e is None else e for e in result.y_background_esd],
                   dtype=np.float64)
    if not np.isfinite(esd).any():
        facts["band_absent"] = "unmeasured"
        return None, facts
    return esd, facts


def band_esd(model, table) -> tuple[np.ndarray | None, dict[str, Any]]:
    """σ_b at every fitted channel, and the facts the header reports beside it.

    ``optimize.background_band.background_esd`` with every row kept, at the
    working state's values. Returns ``None`` for the band, with
    ``band_absent`` naming why, where the chapter's absent-rather-than-zero
    rule applies.
    """
    theta = np.asarray(table.x0(), dtype=np.float64)
    facts = _facts(model, table, "working state")
    if not facts["n_background_free"]:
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


def _packed(project, head: str | None, holds: tuple[str, ...],
            arrays: dict[str, np.ndarray], sigma: np.ndarray,
            facts: dict[str, Any]) -> Packed:
    """Either answer: the header's own rows and points round the arrays."""
    terms = _terms(project)
    header = {"head": head, "pending_holds": list(holds),
              **_kind(project.refinement.instrument, terms),
              "terms": terms, **facts}
    if header["kind"] != "manual":
        # what the Type switch sends, so Python owns the construction
        header["manual_seed"] = manual_seed(arrays["two_theta"],
                                            arrays["y_background"], sigma)
    return Packed(header, arrays)


def curve_answer(project, hold: list[str] | None = None) -> Packed:
    """The background curve at the working values, with no compile and no band.

    A pending hold moves no value, so it moves no curve; it is named in the
    answer and checked by the band's.
    """
    data, r = project.data, project.refinement
    require_two_theta(data, "the background curve", instrument=r.instrument)
    mask = project.fitted_mask()
    tt, y_obs, sigma = data.tt()[mask], data.y()[mask], data.sig()[mask]
    if not len(tt):
        raise ValueError("no points remain in the fit range")
    table = _free_table(project)
    paths, design, fixed, _, sigma = compile_background(
        r.instrument.background, tt, float(tt[0]), float(tt[-1]), sigma=sigma)
    y_bkg = background_curve(tt, paths, design, fixed,
                             background_component_paths(r.instrument),
                             table.decode(table.x0()))
    arrays = {"two_theta": np.asarray(tt, dtype=np.float64),
              "y_obs": np.asarray(y_obs, dtype=np.float64),
              "y_background": np.asarray(y_bkg, dtype=np.float64)}
    return _packed(project, r._head_id, tuple(sorted(set(hold or ()))), arrays,
                   np.asarray(sigma, dtype=np.float64),
                   {"band_pending": True, "band_absent": None})


def answer(project, hold: list[str] | None = None) -> Packed:
    """The packed answer to ``GET /api/background``; the module docstring has it."""
    holds = tuple(sorted(set(hold or ())))
    fit = _standing_fit(project)
    # one node holds one fit, so whether it stands is all the key needs of it
    state = (*preview._key(project), fit is not None)
    with _CACHE_LOCK:
        hit = _CACHE.get(project)
        if hit is not None and hit[0] == state and holds in hit[1]:
            return hit[1][holds]
    base = preview._base(project)
    with base.lock:
        model = base.model
        table = _free_table(project)
        changes = False
        if holds:
            known = [e.path for e in table.entries]
            hits = {h: [p for p in known if fnmatch.fnmatchcase(p, h)] for h in holds}
            if missing := [h for h in holds if not hits[h] and is_literal_path(h)]:
                raise UnknownHold(missing)
            paths = sorted({p for found in hits.values() for p in found})
            # as ``Refinement.hold`` counts it: a hold on what is held already,
            # or on a row that takes no setting, changes nothing
            ties = set(project.refinement._applied_ties)
            changes = any(table.takes_setting(p, ties)
                          and table.setting(p) is not False for p in paths)
            table.set_held(paths, True)
        esd, facts = (band_esd(model, table) if model.pawley is None
                      else fitted_band(fit, model, table, changes))
        values = table.decode(table.x0())
        y_bkg = np.asarray(model.background(values), dtype=np.float64)
        sigma = np.asarray(model.sigma, dtype=np.float64)
    arrays = {"two_theta": np.asarray(model.tt, dtype=np.float64),
              "y_obs": np.asarray(model.y_obs, dtype=np.float64),
              "y_background": y_bkg}
    if esd is not None:
        arrays["band_esd"] = esd
    packed = _packed(project, state[0], holds, arrays, sigma, facts)
    with _CACHE_LOCK:
        hit = _CACHE.get(project)
        answers = hit[1] if hit is not None and hit[0] == state else {}
        answers[holds] = packed
        _CACHE[project] = (state, answers)
    return packed
