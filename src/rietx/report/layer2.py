"""FitReport Layer 2: typed suggested actions — **advisory only**.

Layer 1 says *what* is wrong in physical terms (peaks 0.01° low, 5 % weak).
Layer 2 maps that onto a closed, versioned vocabulary of things a refinement
can actually do, each with a confidence, the alternatives it could not rule
out, and a predicted Δχ².  Three rules keep it honest:

1. **The strategy engine holds the veto.**  :func:`apply_strategy_veto` marks
   any action the staged plan already performs or the refinement already frees; a vetoed
   action stays in the report — silently dropping it would hide the reasoning
   — but ``active`` is False and an agent must not execute it.
2. **Ambiguity is reported, never resolved by fiat.**  Over a short 2θ range
   the position templates (zero / displacement / cell) and the width templates
   (size / strain — the Williamson-Hall problem) are collinear.  When Layer 1
   says the templates are not separable, the competing actions all appear in
   ``alternatives`` and confidence is capped.
3. **Predict, then verify.**  ``expected_delta_chi2`` comes from a linear
   model and is optimistic by construction; :func:`predict_then_verify`
   actually runs the stage and rolls back when the measured improvement does
   not materialise, so a wrong suggestion costs time, not correctness.

The actions carry no statistical test of their own.  Whether a freed
parameter paid for itself is :func:`compare_freed`, which prices two fits'
χ² with :func:`delta_bic` at N/f² and puts each freed parameter's t-ratio
beside it (WP-1417).  :func:`hamilton_justified` and :func:`delta_bic` are
the free functions under it; their default N is the raw count, right only
where N counts independent points (the indexing callers).  Until WP-1417
this paragraph said the actions were gated by both tests, and no call in
this module made either.
"""

from __future__ import annotations

import math
from typing import NamedTuple, get_args

import numpy as np

from .._nearmiss import check_choice
from .._writer import ProjectInUseError
from ..model.profiles.caglioti import SCHERRER_K, apparent_size_from_size_coefficient
from ..schemas.common import Diagnostic
from ..schemas.instrument import Geometry
from ..schemas.results import RefinementResult
from ..strategy.staged import BACKGROUND_ABSORPTION_GUARD
from .schemas import (
    COLLECT_DATA_CONFIDENCE,
    IMPURITY_SHIFT_CAP,
    MIN_COEF_SIGNIFICANCE,
    REINDEX_MIN_FAR_FRACTION,
    REINDEX_MIN_FAR_REGIONS,
    SHIFT_PAIR_WINDOW_DEG,
    SHIFT_TICK_PROXIMITY_FWHM,
    VALIDITY_RADIUS_FWHM,
    ActionKind,
    ExchangeFinding,
    FreedComparison,
    FreedParameter,
    RegionAttribution,
    RivalComparison,
    RivalFit,
    SuggestedAction,
    TrendAnalysis,
    UnidentifiedPhase,
    UnmatchedPeak,
    VerificationOutcome,
)

#: template name → (action, parameter path) for position trends, **per
#: geometry**: one shape can have different causes on different instruments,
#: and a cause a geometry does not have must not be suggested there.
#: ``sin_2theta`` is the case that forces the keying — flat-plate transparency
#: on one side of it, the capillary's along-beam displacement (McCusker eq 4)
#: on the other — and the capillary's ``cos_theta`` row is the one that had to
#: go: before WP-1073 it named ``sample_displacement``, which ``ParameterTable``
#: force-fixes outside ``bragg_brentano``, so the suggestion could not be
#: taken.  Keyed by the same geometry names as
#: :data:`~rietx.report.layer1.POSITION_TEMPLATES`, which decides what can
#: reach here at all; the two are checked against each other by test.
#:
#: ``flat_plate_transmission`` maps only the two templates whose parameters
#: its table can free (WP-1003, ratifying 1073): that geometry models no
#: displacement or transparency at all, so ``ParameterTable`` force-fixes
#: both aberration parameters there — the capillary defect class again — and
#: a ``cos_theta``/``sin_2theta`` trend is *reported as a shape with no
#: action* rather than as a suggestion that answers 409.  The templates stay
#: in layer 1 because the diagnosis is right (a flat specimen off the axis);
#: only the advice was wrong.
#:
#: ``unstated`` (WP-2015, the B7 ruling) maps the same two: a cos θ,
#: sin 2θ or cos 2θ trend has a cause on some geometry and a parameter on
#: none of them until the geometry is stated, so it is reported as a shape,
#: and ``GEOMETRY_UNSTATED`` asks for the geometry.
_POSITION_ACTIONS_BY_GEOMETRY: dict[str, dict[str, tuple[ActionKind, str]]] = {
    "unstated": {
        "constant": ("refine_zero_shift", "instrument.zero_shift"),
        "tan_theta": ("refine_cell", "phases.*.cell.*"),
    },
    "bragg_brentano": {
        "constant": ("refine_zero_shift", "instrument.zero_shift"),
        "cos_theta": ("refine_sample_displacement",
                      "instrument.geometry.sample_displacement"),
        "sin_2theta": ("refine_sample_transparency",
                       "instrument.geometry.sample_transparency"),
        "tan_theta": ("refine_cell", "phases.*.cell.*"),
    },
    "debye_scherrer": {
        "constant": ("refine_zero_shift", "instrument.zero_shift"),
        "sin_2theta": ("refine_capillary_offset_along_beam",
                       "instrument.geometry.capillary_offset_along_beam"),
        "cos_2theta": ("refine_capillary_offset_across_beam",
                       "instrument.geometry.capillary_offset_across_beam"),
        "tan_theta": ("refine_cell", "phases.*.cell.*"),
    },
    "flat_plate_transmission": {
        "constant": ("refine_zero_shift", "instrument.zero_shift"),
        "tan_theta": ("refine_cell", "phases.*.cell.*"),
    },
}

#: a suggested path → the path whose freedom vetoes it (:func:`apply_strategy_
#: veto`).  One direction only: the ruling holds the zero where the
#: displacement is freed; whether a plan that frees the zero gains the
#: displacement is #1409 item 8, unruled.
_NOT_FREED_BESIDE: dict[str, str] = {
    "instrument.zero_shift": "instrument.geometry.sample_displacement",
}

#: the map a caller with no geometry in hand gets — the Bragg-Brentano one,
#: which is what every caller got before the keying existed
_POSITION_ACTIONS = _POSITION_ACTIONS_BY_GEOMETRY["bragg_brentano"]
_WIDTH_ACTIONS: dict[str, tuple[ActionKind, str]] = {
    "inv_cos_theta": ("refine_sample_size_broadening", "phases.*.lor_size"),
    "tan_theta": ("refine_sample_strain_broadening", "phases.*.lor_strain"),
}

#: what ``refine_profile_widths`` frees: the instrument's **Gaussian**
#: polynomial only, and that is physics rather than caution.  Instrument and
#: sample Lorentzian FWHMs add, so a Lorentzian instrument width error is
#: column-degenerate with ``phases.*.lor_size``/``…lor_strain`` and the sample
#: actions absorb it exactly; a Gaussian variance deficit is what they
#: provably cannot reach (measured on E3, ``tests/test_report_loop.py``: the
#: accepted sample proxy took χ²_red 15.1 → 4.3 and stalled with the width
#: trend still standing at 7σ).
_INSTRUMENT_WIDTH_PATHS = ["instrument.profile.u", "instrument.profile.v",
                           "instrument.profile.w"]


def _shift_alternatives(geometry: str | None) -> list[ActionKind]:
    """The calibration errors a wrong cell could be mistaken for, per geometry.

    Every row of :data:`_POSITION_ACTIONS_BY_GEOMETRY` but the cell's, so a
    geometry is never offered an aberration it does not model (WP-2004).
    ``None`` keeps the Bragg-Brentano map, as in :func:`suggest_actions`.
    """
    rows = _POSITION_ACTIONS_BY_GEOMETRY.get(geometry or "", _POSITION_ACTIONS)
    return [kind for kind, _path in rows.values() if kind != "refine_cell"]

#: an unmatched observed peak this strong is worth proposing a phase for
IMPURITY_SIGMA = 8.0


def _on_drawn_flank(u: UnmatchedPeak) -> bool:
    """Whether Layer 0 measured ``u`` as unresolved from a drawn peak (WP-1977).

    Such a peak has five readings the data do not choose between: a shape or
    asymmetry misfit, an unmodelled Kα2, a split by lower symmetry, a class of
    lines drawn narrower than it is, and a foreign line
    (:class:`~rietx.report.schemas.FlankEvidence`).  No action here names one
    of them for it.  An ``ActionKind`` is one cause, and three of the five have
    none.  The row and its evidence stay in ``FitReport.unmatched`` for the
    reader to weigh.  A row nobody measured (``flank`` is ``None``) is
    read as before.
    """
    return u.flank is not None and u.flank.on_flank


def _strong_unmatched(unmatched: list[UnmatchedPeak]) -> list[UnmatchedPeak]:
    """The ``unmatched_obs`` rows strong enough to propose a phase for, a
    row on a drawn flank left out (:func:`_on_drawn_flank`)."""
    return [u for u in unmatched
            if u.kind == "unmatched_obs"
            and u.height_over_sigma > IMPURITY_SIGMA
            and not _on_drawn_flank(u)]


def hamilton_justified(chi2_restricted: float, chi2_full: float,
                       n_points: int, n_free_restricted: int,
                       n_added: int, *, alpha: float = 0.05,
                       n_effective: float | None = None) -> bool:
    """Hamilton's R-factor ratio test for adding ``n_added`` parameters.

    Hamilton (1965), Acta Cryst. 18, 502: under the null hypothesis that the
    added parameters are unnecessary, ℛ = √(χ²_restricted/χ²_full) follows
    the ℛ-distribution, equivalent to the F test

        F = [(χ²_r − χ²_f)/n_added] / [χ²_f/(N − P_f)]

    compared against F(n_added, N − P_f) at ``alpha``.  Returns True when the
    improvement justifies the parameters.

    Both χ² are the unreduced sums Σw·Δ².  ``Statistics.chi2`` is reduced,
    over N − P, so a caller holding two results multiplies each by its own
    N − P first; the reduced pair biases F by about −1.

    ``n_effective`` is the independent-observation count to test at in place
    of ``n_points`` — :func:`~rietx.optimize.statistics.effective_sample_size`
    of the fit's ``esd_inflation`` (#270).  The statistic is then evaluated
    as if the χ² had come from N_eff independent points (degrees of freedom
    N_eff − P_f, so F ≈ t²/f² for one parameter), which is the same count
    :func:`delta_bic` takes, so the two verdicts are read off one N.
    ``None``, the default, is the raw-channel test it has always been.
    """
    test = _hamilton_f(chi2_restricted, chi2_full, n_points, n_free_restricted,
                       n_added, n_effective=n_effective)
    if test is None or test[0] <= 0:
        return False
    f, dof = test
    from scipy.stats import f as f_dist

    return bool(f > f_dist.ppf(1.0 - alpha, n_added, dof))


def _hamilton_f(chi2_restricted: float, chi2_full: float, n_points: int,
                n_free_restricted: int, n_added: int, *,
                n_effective: float | None = None) -> tuple[float, float] | None:
    """:func:`hamilton_justified`'s F and its denominator degrees of freedom,
    or ``None`` where the test is undefined (no added parameter, no degrees of
    freedom left, or a zero χ²_full).  The one place the statistic is written,
    for a caller that reports F and p beside the verdict."""
    n = float(n_points) if n_effective is None else float(n_effective)
    dof = n - n_free_restricted - n_added
    if n_added <= 0 or dof <= 0 or chi2_full <= 0:
        return None
    # with N_eff the χ²s are read as N_eff independent points' worth: both
    # scale by N_eff/N and cancel in the ratio, leaving the dof to carry it,
    # so F ≈ t²/f² — the parameter's t at its inflated esd, squared
    return ((chi2_restricted - chi2_full) / n_added) / (chi2_full / dof), dof


def delta_bic(chi2_restricted: float, chi2_full: float,
              n_points: int, n_added: int, *,
              n_effective: float | None = None) -> float | None:
    """BIC difference (restricted − full); positive favours the fuller model.

    ΔBIC = N·ln(χ²_r/χ²_f) − n_added·ln(N)  (Schwarz 1978, Gaussian errors).

    Both χ² are the unreduced sums Σw·Δ².  ``Statistics.chi2`` is reduced,
    over N − P, and the reduced pair's ratio carries (N − P_f)/(N − P_r),
    about −n_added of ΔBIC at raw N.  :func:`compare_freed` does the
    conversion for two fits.

    Schwarz's N is a count of **independent** observations.  ``n_effective``
    replaces it in both terms — pass
    :func:`~rietx.optimize.statistics.effective_sample_size` of the fit's
    ``esd_inflation`` — because on a powder pattern the residual is serially
    correlated and raw N lets any χ² improvement outvote the ln N penalty:
    the reporter's four ~49 500-channel synchrotron fits gave ΔBIC +36 to
    +211 for an occupancy each fit's own esd put within 0.76-1.89σ of zero
    (pre-1.6 esds, the run-sum factor #674 replaced),
    and N_eff = N/f² turned all four negative (#270).  ``None``, the default,
    is the raw-N form, kept for the callers whose N *is* a count of
    independent points (a peak list, a reflection set).

    ``None`` where either χ² is not positive: the ratio has no logarithm, and
    a 0.0 would say the data prefer neither model.
    """
    if chi2_full <= 0 or chi2_restricted <= 0:
        return None
    n = float(n_points) if n_effective is None else float(n_effective)
    return n * math.log(chi2_restricted / chi2_full) - n_added * math.log(max(n, 2.0))


def compare_freed(restricted, full) -> FreedComparison:
    """ΔBIC of the parameters ``full`` frees beyond ``restricted``, each one's t beside it.

    Both arguments are :class:`~rietx.Refinement` objects the caller has
    already fitted, on the same pattern and in the same mode, with ``full``
    freeing everything ``restricted`` frees and more.  A branch that ran one
    more stage is the usual shape.  No fit runs here.

    ΔBIC is :func:`delta_bic` at N/f², with f the restricted fit's
    ``esd_inflation`` (:func:`~rietx.optimize.statistics.effective_sample_size`),
    and the raw-N figure rides beside it.  Each freed parameter's t-ratio is
    measured from the value ``restricted`` held it at, which is why the
    arguments are refinements and not results: a result lists only what
    varied, so the held value is in the working table and nowhere else.  The
    table stands where the fit left it, because every verb that moves a value
    drops ``result_``.

    A coordinate DOF is a step from where its own fit began
    (:attr:`~rietx.params.vector.ParameterTable.anchored_dof_paths`), so its
    held value is read through a coordinate row it alone drives, which is
    absolute in both fits.  The t-ratio is then right whichever model each
    fit started from.

    ΔBIC charges the parameters ``full`` adds as stated
    (``FreedComparison.n_charged``), whatever a stage held.  A stage that
    finds a freed column flat holds it (``StageResult.held``) and drops it from
    the solver's count, so charging the count would favour whichever fit held
    a column by ln N_eff (WP-2018, pair C22).  A freed column ``full`` held is
    listed in ``freed`` with no t-ratio.  A held moment component is the
    exception, neither charged nor listed (:func:`_stage_held`).

    Issue #270 is why the pair travels together.  On four ~49 500-channel
    fits of one occupancy, raw-N ΔBIC read +36 to +211 while each fit's own
    esd put the occupancy within 0.76-1.89σ of zero (pre-1.6 esds: the
    run-sum factor, which #674 replaced).

    Raises :class:`ValueError` when the two fits are not nested: different
    channel counts, intensities or modes, a path ``restricted`` frees or held
    that ``full`` neither frees nor held, nothing added, or a free count that
    moved by other than the free paths (a Pawley intensity block whose
    reflection list changed).
    """
    for name, ref in (("restricted", restricted), ("full", full)):
        if ref.result_ is None:
            raise RuntimeError(f"run a fit on the {name} refinement before comparing")
    held = {row.path: row.value for row in restricted.parameters()}
    return _freed_comparison(restricted.result_, held, full)


def _stage_held(result: RefinementResult) -> list[str]:
    """The columns ``result``'s last stage held although they had been freed.

    ``StageResult.held``, and the runaway cell ``StageResult.cell_reset`` put
    back and held for the second solve.  A cell put back after that solve
    stayed free, so it is in the solver's count already and not here.

    A held moment component is left out, so it is not charged.  Most are
    directions no powder pattern determines, such as a uniaxial moment's
    azimuth, and ``solve_magnetic`` does not charge those (WP-2018, Q14 as
    amended on #2273).  It does charge the moment of a phase too weak to see,
    which telling apart here needs that function's rank count.
    """
    if not result.stages:
        return []
    last = result.stages[-1]
    free = {p.path for p in result.parameters if p.vary}
    return [p for p in dict.fromkeys((*last.held, *(last.cell_reset or ())))
            if p not in free and ".moment." not in p]


def _freed_comparison(restricted: RefinementResult, held: dict[str, float],
                      full) -> FreedComparison:
    """:func:`compare_freed` on the restricted result, its table's values, and
    the fuller :class:`~rietx.Refinement`."""
    from ..optimize.statistics import _chi2_absolute, effective_sample_size
    from ..params.vector import ParameterTable

    fr = full.result_
    rs, fs = restricted.statistics, fr.statistics
    if rs.n_points != fs.n_points:
        raise ValueError(
            f"the fits saw {rs.n_points} and {fs.n_points} channels; ΔBIC "
            "compares two models of one pattern")
    if not np.array_equal(restricted.y_obs, fr.y_obs):
        # two patterns of one series share a channel count
        raise ValueError(
            "the fits saw different intensities; ΔBIC compares two models "
            "of one pattern")
    if restricted.mode != fr.mode:
        raise ValueError(
            f"the fits ran in {restricted.mode!r} and {fr.mode!r} mode, so "
            "neither model is the other with parameters added")
    free_r = {p.path for p in restricted.parameters if p.vary}
    free_f = {p.path for p in fr.parameters if p.vary}
    added = [p for p in fr.parameters if p.vary and p.path not in free_r]
    # each model as stated: its free columns and those its last stage held
    stated_r = free_r.union(_stage_held(restricted))
    held_f = _stage_held(fr)
    held_added = [p for p in held_f if p not in stated_r]
    n_charged = len(free_f - stated_r) + len(held_added)
    # a column the restricted fit held is one it states, so a fuller fit that
    # never freed it is no superset: charging the added paths alone would
    # favour the fit that held by ln N_eff
    dropped = sorted(stated_r - free_f.union(held_f))
    if dropped:
        raise ValueError(
            f"not nested: the restricted fit frees {dropped[0]!r}"
            + (f" and {len(dropped) - 1} more" if len(dropped) > 1 else "")
            + ("" if dropped[0] in free_r else " (its last stage held it)")
            + " and the fuller one does not")
    # the solver's own count, as compare_rivals takes it: ``parameters`` also
    # carries tied rows, which are not free columns
    n_added = fs.n_free_parameters - rs.n_free_parameters
    if n_charged <= 0:
        raise ValueError(
            f"the fuller fit frees {fs.n_free_parameters} parameters against "
            f"{rs.n_free_parameters}, and each one it adds the restricted fit "
            "had freed and held, so there is nothing added to compare"
            if added else
            f"the fuller fit frees {fs.n_free_parameters} parameters against "
            f"{rs.n_free_parameters}, so there is nothing added to compare")
    if n_added != len(free_f) - len(free_r):
        # only an off-table block moves the count without a path: a Pawley
        # intensity set whose reflection list the freed parameter changed
        raise ValueError(
            f"the free count moved by {n_added} while the free paths moved by "
            f"{len(free_f) - len(free_r)}, so an off-table block changed size "
            "between the fits and neither count is the parameters the fuller "
            "model added")

    table = ParameterTable(full.structure, full.instrument)
    relative = table.anchored_dof_paths
    # a coordinate row x = anchor + b·dof, keyed by the one DOF it follows.
    # Candidates are the DOF's own coordinate rows, never any single-term
    # tie naming it: a user tie of another DOF onto this one is relative too
    through = {}
    rows = {row.path: row for row in full.parameters()}
    if any(p in relative for p in (*(q.path for q in added), *held_added)):
        ties = {path: row.tie for path, row in rows.items()}
        for dof in relative:
            for path, _ in table._anchored_dofs[dof]:
                tie = ties.get(path)
                if (tie is not None and len(tie.terms) == 1
                        and tie.terms[0][0] == dof):
                    through.setdefault(dof, (path, tie.terms[0][1]))
    # a held column and its ties are not in the result (WP-1999); the working
    # table stands where the fit left them
    values = {path: row.value for path, row in rows.items()}
    values.update((p.path, p.value) for p in fr.parameters)

    def held_at(p) -> float | None:
        if p.path not in relative:
            return held.get(p.path)
        row, b = through.get(p.path, (None, 0.0))
        if row is None or b == 0.0 or row not in held or row not in values:
            return None
        return p.value - (values[row] - held[row]) / b

    # the authorities that withhold an esd, read off the fuller result: a
    # direction the solve discarded (WP-1535, and WP-2219's None), and a
    # result built with no covariance at all
    discarded = {q for d in fr.diagnostics
                 if d.code == "COVARIANCE_DIRECTION_DISCARDED" for q in d.where}
    no_covariance = all(q.stderr is None for q in fr.parameters)

    def t_reason(p, start) -> str | None:
        if start is None:
            return ("no coordinate row follows this DOF alone, so where the "
                    "restricted fit held it is not known"
                    if p.path in relative else
                    "the restricted model has no such entry")
        if p.stderr:
            return None
        if no_covariance:
            return "the fuller fit carries no covariance, so no esd"
        if p.path in discarded:
            return ("no esd: the parameter lies on a direction the data do "
                    "not determine (COVARIANCE_DIRECTION_DISCARDED)")
        return ("no esd: the data carry no gradient in this column at the "
                "fuller fit's answer")

    freed = []
    for p in added:
        start = held_at(p)
        t = (None if start is None or not p.stderr
             else (p.value - start) / p.stderr)
        freed.append(FreedParameter(path=p.path, held_at=start, value=p.value,
                                    esd=p.stderr, t_ratio=t,
                                    at_bound=p.at_bound,
                                    t_reason=t_reason(p, start)))
    for path in held_added:
        freed.append(FreedParameter(
            path=path, held_at=held_at(rows[path]), value=values[path],
            t_reason="the fuller fit's last stage held it "
                     "(StageResult.held or cell_reset), so it did not refine"))
    # ``Statistics.chi2`` is reduced, over N − P, and the two P differ by
    # n_added: its ratio would carry (N − P_f)/(N − P_r), about −n_added of
    # ΔBIC at raw N.  delta_bic wants the sums.
    chi2_r, chi2_f = _chi2_absolute(rs), _chi2_absolute(fs)
    n_eff = effective_sample_size(rs.n_points, rs.esd_inflation)
    ordered = _chi2_ordered(restricted, fr)
    short = _comparison_unconverged(
        restricted.status, fr.status, chi2_r, chi2_f, ordered,
        where=[p.path for p in freed])
    return FreedComparison(
        freed=freed, n_added=n_added, n_charged=n_charged,
        n_points=rs.n_points,
        chi2_restricted=chi2_r, chi2_full=chi2_f,
        esd_inflation=rs.esd_inflation, n_effective=n_eff,
        delta_bic=delta_bic(chi2_r, chi2_f, rs.n_points, n_charged,
                            n_effective=n_eff),
        delta_bic_raw_n=delta_bic(chi2_r, chi2_f, rs.n_points, n_charged),
        status_restricted=restricted.status, status_full=fr.status,
        chi2_ordered=ordered,
        n_identified=sum(1 for q in freed
                         if q.esd and q.at_bound is not True),
        diagnostics=[] if short is None else [short])


#: How far a fuller nested fit's minimised cost may end above the restricted
#: fit's and still count as ordered, in cost units (WP-2220, ruled by the
#: maintainer 2026-11-20).  The cost is what the solver minimised: the data
#: χ², Σw·Δ², plus any restraint and penalty rows.  The margin is absolute, so
#: it is in the units ΔBIC is read in.  2 is the lower edge of the "positive
#: evidence" band of Kass & Raftery (1995, *J. Am. Stat. Assoc.* **90**, 773),
#: 2 ln B from 2 to 6.  An excess the margin hides is therefore smaller than
#: the weakest difference that band counts as evidence, and cannot change a
#: ΔBIC verdict.  Measured stopping noise between two converged fits of one
#: nested pair is far smaller: 1.1e-7 relative on issue #1685's fixture, about
#: 0.0006 cost units.  **Known limit:** that noise is relative, so it reaches 2
#: near a cost of 10⁷, where a converged pair can read unordered.  Rejected:
#: the solver's ``optimize.lm.FTOL``, 1e-9 relative, which sits below the
#: measured noise between independently fitted arms; and GSAS-II's 1e-3
#: relative stop, about 6 cost units on that fixture, already "strong"
#: evidence, so it could hide a verdict flip.
NESTED_COST_MARGIN = 2.0


def _chi2_ordered(restricted: RefinementResult, full: RefinementResult) -> bool:
    """Whether a fuller nested fit's cost sits at or below the restricted one's.

    A model that contains another can always reproduce it, so at both optima
    S_full ≤ S_restricted.  S is what the solver minimised,
    the last stage's ``StageResult.cost_final``: the data χ² **plus** any restraint and
    penalty rows.  The data χ² alone carries no such guarantee, since a fuller
    model may trade data misfit against a restraint (generality review,
    WP-2220).  The fuller cost may exceed the restricted one by up to
    :data:`NESTED_COST_MARGIN`, an absolute margin in cost units, and still
    read as ordered.
    """
    from ..optimize.statistics import _chi2_absolute

    if restricted.stages and full.stages:
        return (full.stages[-1].cost_final
                <= restricted.stages[-1].cost_final + NESTED_COST_MARGIN)
    # a hand-built result records no stage: the data sums are all there is
    return (_chi2_absolute(full.statistics)
            <= _chi2_absolute(restricted.statistics) + NESTED_COST_MARGIN)


def _comparison_unconverged(status_restricted: str, status_full: str,
                           chi2_restricted: float, chi2_full: float,
                           ordered: bool, *, where: list[str],
                           names: tuple[str, str] = ("restricted", "fuller"),
                           ) -> Diagnostic | None:
    """``COMPARISON_UNCONVERGED`` when a nested comparison rests on a fit short
    of its optimum, else ``None`` (WP-2220, issue #1685).

    Short means a status other than ``"converged"``, or a fuller cost more
    than :data:`NESTED_COST_MARGIN` above the restricted one
    (:func:`_chi2_ordered`).  The second catches what status
    misses: the LM driver calls a slow-descent stop ``converged`` (#222).
    ``names`` are the two fits' names in the message, restricted first.
    """
    parts = [f"the {name} fit stopped with status {status!r}"
             for name, status in zip(names, (status_restricted, status_full),
                                     strict=True)
             if status != "converged"]
    if not ordered:
        parts.append(
            f"the {names[1]} fit ended at a cost more than "
            f"{NESTED_COST_MARGIN:g} above the {names[0]} fit's "
            f"(data χ² {chi2_full:.6g} against {chi2_restricted:.6g}), and a model "
            "that contains another cannot fit worse at its optimum")
    if not parts:
        return None
    return Diagnostic(
        level="warning", code="COMPARISON_UNCONVERGED",
        message=("This comparison rests on a fit short of its optimum: "
                 + "; ".join(parts) + ". Its ΔBIC and t-ratios then measure "
                 "where the fits stopped, not two optima."),
        where=list(where),
        suggestion=("Run the short fit on to convergence, with more iterations "
                    "or from the other fit's values, and compare again before "
                    "quoting ΔBIC."),
        value=chi2_full - chi2_restricted)


def _significant(templates, name: str) -> tuple[float, float] | None:
    for t in templates:
        if t.name == name and t.stderr > 0 and abs(t.coefficient) > MIN_COEF_SIGNIFICANCE * t.stderr:
            return t.coefficient, t.stderr
    return None


#: the one template whose fitted coefficient *is* a 1/cosθ size coefficient in
#: deg 2θ — the same quantity as ``instrument.profile.x + phases.N.lor_size``,
#: and therefore the one this module can read as a crystallite size with no
#: reference angle (``model/profiles/caglioti`` (4)).  ``tan_theta`` is strain
#: and ``constant``/``cos_theta``/… are positions: none of them has a size.
_SIZE_TEMPLATE = "inv_cos_theta"


def _size_clause(name: str, coefficient: float, wavelength: float | None) -> str:
    """The 1/cosθ width deficit as an apparent crystallite size, or ``""``.

    Empty in three cases, each of them "no claim" rather than "no size": a
    template that is not the size term, a caller who passed no wavelength, and
    a **negative** coefficient.  The last is the one worth naming — a negative
    ΔΓ means the model's peaks are too *broad*, and Scherrer read backwards
    would name the size of a crystallite the specimen does not have.  The
    action is still emitted; only this clause is withheld.

    Why the clause exists at all: the coefficient is in degrees, which is not
    transferable between instruments — 0.5 deg is a 15 nm crystallite on Cu and
    a 4 nm one on 11-BM — so the number the reader can act on is the size.
    """
    if name != _SIZE_TEMPLATE or wavelength is None or not coefficient > 0.0:
        return ""
    size_a = apparent_size_from_size_coefficient(coefficient, wavelength)
    return (f"; the coefficient is the 1/cosθ size term, so across the whole "
            f"pattern it reads as the size that would account for the missing "
            f"width — L ≈ {size_a:.0f} Å at λ = {wavelength:.4f} Å (Scherrer, K = "
            f"{SCHERRER_K}, an order-of-magnitude statement: shape moves K by "
            f"10-20 %). Degrees are not transferable between instruments; this "
            f"is the same width in the unit a specimen can be judged in")


def _trend_actions(trend: TrendAnalysis,
                   mapping: dict[str, tuple[ActionKind, str]],
                   unit: str, *, wavelength: float | None = None
                   ) -> list[SuggestedAction]:
    """Turn one trend analysis into actions, capping confidence on ambiguity.

    ``wavelength`` is used only to add :func:`_size_clause` to the width
    observable's size template; ``None`` (the default, and what a caller with no
    instrument in hand gets) leaves every rationale exactly as it was.
    """
    hits = []
    for name, (kind, path) in mapping.items():
        sig = _significant(trend.templates, name)
        if sig is not None:
            hits.append((name, kind, path, sig[0], sig[1]))
    if not hits:
        return []

    quality = max(0.0, min(1.0, max((t.r2 for t in trend.templates), default=0.0)))
    best = max(trend.templates, key=lambda t: t.r2).name
    # importance, not just significance: an observable carrying 2 % of the
    # misfit cannot be a high-confidence call however many σ it stands at
    importance = min(1.0, trend.misfit_share / 0.25)
    peers: list[ActionKind] = [h[1] for h in hits]
    actions: list[SuggestedAction] = []
    for name, kind, path, coef, err in hits:
        alternatives = [k for k in peers if k != kind]
        confidence = (quality * importance
                      * min(1.0, abs(coef) / (MIN_COEF_SIGNIFICANCE * err) / 2.0))
        if name != best:
            confidence *= 0.5      # a runner-up template is not the headline
        rationale = (f"{trend.observable} error follows the {name} template "
                     f"({coef:+.4g} ± {err:.2g} {unit}, R²={quality:.2f}, "
                     f"{trend.misfit_share:.0%} of χ², "
                     f"{trend.n_regions_used} regions)")
        rationale += _size_clause(name, coef, wavelength)
        if not trend.separable:
            # collinear over this range: keep every candidate, trust none
            confidence = min(confidence, 0.3)
            alternatives = [k for k in peers if k != kind]
            rationale += ("; templates are collinear over the 2θ range measured "
                          f"(|r|={trend.max_template_collinearity:.3f}) — this "
                          "attribution is NOT separable from its alternatives")
        actions.append(SuggestedAction(
            kind=kind, confidence=round(float(confidence), 3), rationale=rationale,
            parameter_paths=[path], alternatives=alternatives))
    return actions


class _ImpurityEvidence(NamedTuple):
    """What :func:`layer0_actions` counts before it words an impurity call."""

    strong: list[UnmatchedPeak]     # strong, not inside a shifted region
    foreign: list[UnmatchedPeak]    # of those, not matched by shift evidence
    n_flank: int                    # rows over IMPURITY_SIGMA on a drawn flank
    n_paired: int                   # strong rows paired with an unmatched_calc


def _impurity_evidence(unmatched: list[UnmatchedPeak],
                       attributions: list[RegionAttribution] | None = None,
                       *, ticks: list[float] | None = None
                       ) -> _ImpurityEvidence:
    """The one computation behind ``add_impurity_phase`` (the tests are in
    :func:`layer0_actions`'s docstring); :func:`unidentified_phase` and that
    action both read it, so the numbers and the prose cannot disagree."""
    atts = attributions or []
    shifted_regions = [
        a for a in atts
        if any(c.kind == "position" and c.significant for c in a.coefficients)
    ]
    far_regions = [a for a in atts
                   if any(f.code == "outside_validity_radius"
                          for f in a.gate_failures)]
    fwhms = [a.mean_fwhm for a in atts if a.mean_fwhm > 0]
    fwhm_ref = float(np.median(fwhms)) if fwhms else 0.0
    tick_arr = np.sort(np.asarray(ticks, dtype=float)) if ticks else None
    ucalc = np.sort([u.two_theta for u in unmatched
                     if u.kind == "unmatched_calc"])

    def explained_by_shift(u: UnmatchedPeak) -> bool:
        # a mispositioned peak leaves a derivative-shaped residual whose lobes
        # sit up to ~1 FWHM outside the region, so the region is padded before
        # the containment test
        for a in shifted_regions:
            pad = max(a.mean_fwhm, 0.05)
            if a.two_theta_lo - pad <= u.two_theta <= a.two_theta_hi + pad:
                return True
        return False

    def matches_shift_evidence(u: UnmatchedPeak) -> bool:
        if tick_arr is not None and fwhm_ref > 0 and (
                np.min(np.abs(tick_arr - u.two_theta))
                <= SHIFT_TICK_PROXIMITY_FWHM * fwhm_ref):
            return True
        return bool(far_regions and len(ucalc) and (
            np.min(np.abs(ucalc - u.two_theta)) <= SHIFT_PAIR_WINDOW_DEG))

    strong = [u for u in _strong_unmatched(unmatched)
              if not explained_by_shift(u)]
    n_flank = sum(1 for u in unmatched
                  if u.kind == "unmatched_obs"
                  and u.height_over_sigma > IMPURITY_SIGMA
                  and _on_drawn_flank(u))
    foreign = [u for u in strong if not matches_shift_evidence(u)]
    n_paired = sum(
        1 for u in strong
        if far_regions and len(ucalc)
        and np.min(np.abs(ucalc - u.two_theta)) <= SHIFT_PAIR_WINDOW_DEG)
    return _ImpurityEvidence(strong, foreign, n_flank, n_paired)


def unidentified_phase(unmatched: list[UnmatchedPeak],
                       attributions: list[RegionAttribution] | None = None,
                       *, ticks: list[float] | None = None
                       ) -> UnidentifiedPhase:
    """Layer 0's impurity evidence as numbers (``FitReport.unidentified_phase``).

    A projection of :func:`_impurity_evidence`, the computation
    :func:`layer0_actions` words: ``present`` is exactly whether that
    function emits ``add_impurity_phase`` for the same arguments, and
    ``strongest_two_theta`` is the position its ``two_theta_range`` names.
    """
    ev = _impurity_evidence(unmatched, attributions, ticks=ticks)
    if not ev.strong:
        return UnidentifiedPhase(present=False, n_foreign=0, n_shift_matched=0)
    worst = max(ev.foreign or ev.strong, key=lambda u: u.height_over_sigma)
    return UnidentifiedPhase(
        present=True, n_foreign=len(ev.foreign),
        n_shift_matched=len(ev.strong) - len(ev.foreign),
        strongest_two_theta=worst.two_theta)


def layer0_actions(unmatched: list[UnmatchedPeak],
                   attributions: list[RegionAttribution] | None = None,
                   *, ticks: list[float] | None = None,
                   geometry: str | None = None
                   ) -> list[SuggestedAction]:
    """Actions justified by **model-free** evidence alone.

    These survive a Layer-1 abstention: an unindexed peak is an unindexed
    peak whether or not the rest of the model is mature enough to linearise
    — indeed a missing phase is a common *reason* for immaturity.

    One correction, in three regimes (WP-1054): a peak-position error also
    produces residual peaks with no tick on top of them (the model's peak sits
    beside the observed one), which masquerade as an impurity — and a real
    model consumed exactly that invitation (WP-1053, E7).  A strong unmatched
    observed peak is therefore attributed to the *shift* rather than to a new
    phase when

    * it falls inside a region whose fitted position offset is significant,
      padded by ~1 FWHM (small shifts, the pre-1054 test — these are dropped
      silently, as ever: the position trend actions already name the cause);
    * it lies within :data:`SHIFT_TICK_PROXIMITY_FWHM` pattern-median FWHM of
      a calculated position (broad peaks, where the 0.08° matching tolerance
      is far smaller than the peak itself and every shape-misfit lobe reads
      as "unmatched"); or
    * validity-radius failures exist and an ``unmatched_calc`` partner sits
      within :data:`SHIFT_PAIR_WINDOW_DEG` — a *displaced pair*: the observed
      line and the calculated line it walked away from (large shifts, where
      the saturated linear fit cannot measure the offset but the pairing is
      plain in the model-free lists).

    A peak Layer 0 measured as unresolved from a drawn peak
    (``UnmatchedPeak.flank.on_flank``) is not counted at all (WP-1977,
    :func:`_on_drawn_flank`).  When such peaks exist beside counted ones the
    rationale says how many.

    When such shift-matched peaks exist alongside genuinely foreign ones, the
    call is made on the foreign count and both counts are reported.  When
    *every* strong peak matches the shift evidence the action is still
    emitted — the evidence stays visible — but capped at
    :data:`IMPURITY_SHIFT_CAP` with ``reindex_or_recheck_cell`` first among
    the alternatives: on that evidence a phantom phase is the less likely
    reading (the confident-wrong-singleton rule applied to impurity calls).
    ``geometry`` picks the calibration errors listed after it
    (:func:`_shift_alternatives`).
    """
    ev = _impurity_evidence(unmatched, attributions, ticks=ticks)
    strong, foreign, n_flank = ev.strong, ev.foreign, ev.n_flank
    if not strong:
        return []
    flank_note = (f"  ({n_flank} further unmatched peak(s) sit unresolved on "
                  f"the flank of a calculated peak and are not counted here: "
                  f"see UnmatchedPeak.flank.)" if n_flank else "")
    n_matched = len(strong) - len(foreign)

    if foreign:
        worst = max(foreign, key=lambda u: u.height_over_sigma)
        rationale = (f"{len(foreign)} observed peak(s) have no calculated "
                     f"reflection nearby and are not accounted for by the "
                     f"peak-position evidence, the strongest at "
                     f"{worst.two_theta:.3f}° at {worst.height_over_sigma:.0f}σ.")
        if n_matched:
            rationale += (f"  ({n_matched} further unmatched peak(s) lie where "
                          f"the position-error evidence puts them and are "
                          f"attributed to the shift, not counted here.)")
        rationale += flank_note
        rationale += (
            "  If the extra lines are an unknown phase rather than a wrong "
            "cell, index_pattern finds its lattice — but one phase at a time: "
            "subtract or model the solved phase first (WP-1028 measured that "
            "a Le Bail partition of two phases inflates both without bound)")
        return [SuggestedAction(
            kind="add_impurity_phase",
            confidence=min(0.9, 0.3 + 0.1 * len(foreign)),
            rationale=rationale,
            alternatives=["reindex_or_recheck_cell"],
            two_theta_range=(worst.two_theta, worst.two_theta))]

    worst = max(strong, key=lambda u: u.height_over_sigma)
    n_paired = ev.n_paired
    return [SuggestedAction(
        kind="add_impurity_phase",
        confidence=IMPURITY_SHIFT_CAP,
        rationale=(f"all {len(strong)} unmatched observed peak(s), 0 apart "
                   f"from the position-error evidence: {n_paired} are paired "
                   f"with a missing calculated line within "
                   f"{SHIFT_PAIR_WINDOW_DEG:g}°, the rest sit within "
                   f"~{SHIFT_TICK_PROXIMITY_FWHM:g} FWHM of a calculated "
                   f"position (strongest at {worst.two_theta:.3f}° at "
                   f"{worst.height_over_sigma:.0f}σ).  A wrong cell or a gross "
                   f"zero/displacement error displaces every line and "
                   f"manufactures exactly this signature, so re-check the "
                   f"cell before adding a phase" + flank_note),
        alternatives=["reindex_or_recheck_cell",
                      *_shift_alternatives(geometry)],
        two_theta_range=(worst.two_theta, worst.two_theta))]


#: a runner-up axis explaining at least this fraction of the best axis's R²
#: means the axis is not cleanly resolved — the action is still worth taking
#: (the *presence* of texture is established) but its confidence is capped and
#: both axes are named, per the never-a-confident-wrong-singleton rule
TEXTURE_AXIS_AMBIGUITY = 0.8


def texture_actions(texture, *, harmonic_phases=frozenset()
                    ) -> list[SuggestedAction]:
    """Actions from the March-Dollase texture diagnostic (the WP-0307 orphan,
    claimed by WP-0602).

    Emitted from :attr:`FitReport.texture` entries with ``detected=True`` —
    in the abstained branch too, because uncorrected texture is a common
    *cause* of an immature fit (the same reasoning that computes the analysis
    before the maturity gate).  ``parameter_paths`` names the phase's March
    coefficient whether or not a ``preferred_orientation`` block is declared:
    the strategy veto marks the declared-and-planned case, and on an
    undeclared phase ``predict_then_verify`` frees nothing and rolls back —
    the rationale carries the axis and r so the agent knows what block to
    declare first.  A phase in ``harmonic_phases`` carries a
    spherical-harmonics texture, which excludes a March-Dollase block
    (WP-1960), so its rationale names the order instead.  No
    ``expected_delta_chi2``: the estimate comes from the gated region
    attribution, and this analysis is per-reflection, not per-region.
    """
    out: list[SuggestedAction] = []
    for t in texture or []:
        if not t.detected or t.best_axis is None:
            continue
        axis = tuple(int(v) for v in t.best_axis)
        ambiguous = (t.runner_up_axis is not None
                     and t.runner_up_r2 >= TEXTURE_AXIS_AMBIGUITY * t.r2)
        confidence = min(0.85, float(t.r2))
        rationale = (f"per-reflection intensity corrections of phase "
                     f"{t.phase_index} follow a March-Dollase model along "
                     f"{axis} (r={t.march_coefficient:.3f}, R²={t.r2:.2f}, "
                     f"{t.n_reflections_used} reflections)")
        if ambiguous:
            confidence = min(confidence, 0.4)
            runner = tuple(int(v) for v in t.runner_up_axis)
            rationale += (f"; the axis is not cleanly resolved — {runner} "
                          f"fits R²={t.runner_up_r2:.2f}, so refine r but do "
                          "not report the axis as measured")
            if t.phase_index not in harmonic_phases:
                # the opt-in that needs no single axis, named where the
                # evidence says one axis does not fit (WP-1944 ruling 2)
                rationale += ("; a texture with no single fibre axis takes "
                              "Phase.texture = SphericalHarmonicTexture(order=4) "
                              "instead")
        if t.phase_index in harmonic_phases:
            rationale += ("; the phase carries a spherical-harmonics texture, "
                          "which excludes a preferred_orientation block, so "
                          "raise its order rather than adding one")
        else:
            rationale += ("; if the phase declares no preferred_orientation "
                          "block, add one with this axis before freeing r")
        out.append(SuggestedAction(
            kind="refine_preferred_orientation",
            confidence=round(confidence, 3), rationale=rationale,
            parameter_paths=[f"phases.{t.phase_index}.preferred_orientation.r"]))
    return out


#: ``increase_background_flexibility`` is capped here however strong the
#: evidence.  The same off-region signature is produced by a background that
#: is too stiff, by an amorphous hump, by an un-modelled broad crystalline
#: phase, and by line tails broader than the drawn profile — and bending the
#: background over any of the last three *hides* it while improving every
#: statistic.  The evidence cannot separate them, so
#: this direction is never a confident call (the never-a-confident-wrong-
#: singleton rule; ``add_impurity_phase`` rides in ``alternatives``, and so do
#: the two sample-width kinds, since a Lorentzian width is theirs to carry:
#: ``refine_profile_widths`` frees the Gaussian U, V, W only).
BACKGROUND_INCREASE_CAP = 0.6


def background_actions(background) -> list[SuggestedAction]:
    """The two background-flexibility hypotheses, finally emitted (WP-1055).

    Both kinds have been in ``ActionKind`` since v0.2 and were emitted
    **nowhere**: they existed only as :data:`~rietx.report.apply.RECIPES`
    advice and as an ``alternatives`` member on ``refine_biso``.  The recipe
    notes were already the right words — they name the ADP/QPA-bias trap and
    the statistic to read — and had no action to travel on.

    Emitted from :attr:`FitReport.background`, on both sides of the maturity
    gate: the evidence is model-free (plus one fit-time projection), and a
    background failure is a common *cause* of an immature fit, the same
    reasoning that puts texture and strain before the gate.

    Both stay ``how="advice"``.  Changing what a background can absorb is not
    a stage over parameters, and — the reason that matters — the cost of
    getting it wrong is invisible in the evidence that proposes it, so a
    one-click version would be a button whose own report cannot see what it
    did.  ``parameter_paths`` is therefore **empty** rather than
    ``instrument.background.*``: that glob would read as "free the background"
    (which every plan already does, so the strategy veto would grey out the
    suggestion for the wrong reason) when the edit being proposed is to the
    background's *shape*, not to its free set.

    Confidence follows the Layer-2 importance × quality shape, with the
    directions weighted differently because their evidence differs in kind.
    For the decrease direction there is no χ²-share importance term **by
    construction** — the whole signature of an over-flexible background is
    that it does not show up in χ² — so the projection R² carries both roles:
    how much of the parameter the background can reproduce *is* how much of it
    is at risk.  For the increase direction the misfit is real χ², so the
    off-region share is a genuine importance weight (it is a poor *detector*,
    tracking channel count, but a sound measure of how much of the misfit the
    edit would address), and the quality term is how far the off-region
    Durbin-Watson sits below 2.
    """
    if background is None:
        return []
    from .layer0 import too_flexible, too_stiff

    out: list[SuggestedAction] = []
    if too_flexible(background):
        over = sum(1 for r2 in (background.absorption or {}).values()
                   if r2 >= BACKGROUND_ABSORPTION_GUARD)
        out.append(SuggestedAction(
            kind="decrease_background_flexibility",
            confidence=round(min(0.85, float(background.worst_absorption)), 3),
            rationale=(
                f"the background column span reproduces "
                f"{background.worst_absorption:.0%} of "
                f"{background.worst_absorption_path} "
                f"({over} of {len(background.absorption or {})} screened "
                f"structural parameters over "
                f"{BACKGROUND_ABSORPTION_GUARD:.0%}), so that parameter is "
                f"substitutable with the background rather than measured "
                f"against it.  This is the failure mode that improves every "
                f"statistic while it biases: ADPs up, scales and hence QPA "
                f"fractions down, Rwp down.  Expect Rwp to get *worse* when "
                f"you stiffen it — that is the cost, and an unbiased ADP is "
                f"what it buys"),
            alternatives=[]))
    if too_stiff(background):
        d = float(background.off_region_durbin_watson)
        quality = float(np.clip(1.0 - d / 2.0, 0.0, 1.0))
        importance = min(1.0, background.off_region_chi2_share / 0.25)
        out.append(SuggestedAction(
            kind="increase_background_flexibility",
            confidence=round(min(BACKGROUND_INCREASE_CAP,
                                 quality * importance), 3),
            rationale=(
                f"between the peak regions the residual is systematic rather "
                f"than noise: χ²_red={background.off_region_chi2_reduced:.1f} "
                f"over {background.off_region_points} channels "
                f"({background.off_region_chi2_share:.0%} of total χ²) at "
                f"Durbin-Watson d={d:.2f} (2 = uncorrelated).  Layer 0's "
                f"regions are peak clusters, so this misfit sits in no region "
                f"entry and no attribution can reach it.  An amorphous hump, "
                f"an un-modelled broad crystalline phase, or line tails "
                f"broader than the drawn profile produce exactly this "
                f"signature, and a background bent over any of them *hides* "
                f"it while improving every statistic — so check the "
                f"between-peak shape before adding flexibility.  A misfit "
                f"that decays away from each line, on both sides, is line "
                f"tails, and points at the profile's Lorentzian width, which "
                f"the sample size and strain terms carry; a hump is broad and "
                f"ignores where the lines are.  A hump is "
                f"declared as instrument.extra_components = "
                f"[HumpComponent(...)], which the plans then free; if you "
                f"add it anyway, read any QPA from the result as fractions of "
                f"the crystalline content you did model"),
            alternatives=["add_impurity_phase",
                          "refine_sample_size_broadening",
                          "refine_sample_strain_broadening"]))
    return out


def resolution_limited_action(abstained_kind: str | None
                              ) -> list[SuggestedAction]:
    """``collect_better_data``: the one state whose remedy is not a parameter.

    Emitted exactly when the abstention classifier read the fit as
    **resolution-limited** (WP-1106): Gram-dominated gate failures at high
    local R², the state where alternative models are indistinguishable *in
    this pattern* — so the data, not the model, is what the report ran out
    of.  The evidence tally is already composed in ``abstained_reason``
    (one authority); the rationale carries the fork that evidence cannot
    resolve: instrumental breadth means better data exists, specimen breadth
    (nanocrystalline broadening) means no re-measurement sharpens it and the
    remedy is fewer free parameters and restraints.  Separating the two
    takes a standard's instrument profile, which this report does not have —
    hence :data:`~rietx.report.schemas.COLLECT_DATA_CONFIDENCE` rather than
    a number pretending to know which side the specimen is on.

    ``PATTERN_UNDERSAMPLED`` was measured for this role and **rejected**:
    every bundled synthetic fixture trips it beside converged GoF ≈ 1.01
    fits (2026-08-19, both the report-loop truth and the round-trip
    fixture), so conditioning on it would stamp this action onto reports
    whose data supported the whole refinement — and the diagnostic already
    carries the re-collect advice with the step-size number.  The E2 loop
    test's ``suggested_actions == []`` on a converged undersampled fixture
    is the standing pin.
    """
    if abstained_kind != "resolution_limited":
        return []
    return [SuggestedAction(
        kind="collect_better_data", confidence=COLLECT_DATA_CONFIDENCE,
        rationale=(
            "the report abstained because the data's resolution, not the "
            "model, is the limit: the gate failures are collinearity on "
            "merged peaks, with the shape basis explaining the misfit it can "
            "reach (abstained_reason has the tally). One fork this pattern "
            "cannot resolve: if the breadth is instrumental, better data "
            "exists — a narrower receiving slit, finer optics, longer "
            "counting; if it is the specimen's (nanocrystalline size "
            "broadening), no re-measurement sharpens it, and the remedy is "
            "fewer free parameters and restraints. A standard's instrument "
            "profile (lab_calibrate) is what separates the two"),
        parameter_paths=[])]


def note_background_crosstalk(actions: list[SuggestedAction], background
                              ) -> list[SuggestedAction]:
    """Name the background as a rival explanation for unmatched peaks.

    Measured on the too-stiff fixture (a Gaussian hump fitted with a 2-term
    Chebyshev): the residual runs 12σ over hundreds of channels, noise on top
    of it clears the 5σ peak-detection floor in 146 places, and
    ``add_impurity_phase`` is emitted at 0.90 — above the background call at
    0.60 — on a specimen with no impurity in it.

    Deliberately **not** a confidence cap, unlike
    :func:`cap_texture_crosstalk`.  There the impurity was the plausible
    *cause* of the texture signature, measured on the same reflections.  Here
    the two findings are about disjoint channels by construction — Layer 0
    segments a region around every residual peak, so an unmatched peak is
    never off-region — and both statements can be true at once.  What the
    evidence does not support is treating them as unrelated, so the rival
    rides in ``alternatives`` and the ranking is left alone (rule 2 of this
    module: ambiguity is reported, never resolved by fiat).
    """
    from .layer0 import too_stiff

    if background is None or not too_stiff(background):
        return actions
    for action in actions:
        if (action.kind == "add_impurity_phase"
                and "increase_background_flexibility" not in action.alternatives):
            action.alternatives = list(action.alternatives) + [
                "increase_background_flexibility"]
            action.rationale += (
                f"; note the background is also under-flexible here "
                f"(off-region χ²_red="
                f"{background.off_region_chi2_reduced:.1f} at d="
                f"{background.off_region_durbin_watson:.2f}), and a residual "
                f"riding that high clears the peak-detection floor on noise "
                f"alone — check the between-peak shape before naming a phase")
    return actions


def reindex_action(attributions: list[RegionAttribution],
                   *, geometry: str | None = None) -> SuggestedAction | None:
    """The position-family pointer, emitted on widespread validity failure.

    One emitter for both branches (WP-1054): before it, the condition lived in
    :func:`suggest_actions` as ``far and rwp > 0.2``, which made the action
    structurally unreachable exactly when the cell is most wrong — an abstained
    report never ran that code, so the one state that most needs the indexing
    pointer surfaced only ``add_impurity_phase`` (and a real model quoted it as
    grounds for a phantom phase, WP-1053 E7).  The condition is now that the
    validity failures are *widespread* — a count fraction of the misfitting
    regions (:data:`REINDEX_MIN_FAR_FRACTION`, floored by
    :data:`REINDEX_MIN_FAR_REGIONS`; the schema comment holds the measured
    separation, including why a χ² share was rejected) — which also reaches
    mature fits the old Rwp arm missed (measured: Rwp 0.14 on broad-peak data
    with 60 % of misfitting regions beyond the radius).

    Two rules from the WP bound what this emitter may say.  The evidence
    consulted is the *gate failure* — its kind, its |Δ2θ|-vs-FWHM magnitude,
    its χ² share — never the failed coefficients as causes; and the offset is
    quoted as a lower bound, because a linearisation pushed past its radius
    saturates (measured: 0.03° fitted where the true displacement is 0.18°).
    And the same signature is produced by a wrong cell *and* by a gross
    zero/displacement error, so the action carries the whole family — the
    calibration candidates of ``geometry`` ride in ``alternatives``
    (:func:`_shift_alternatives`) and the rationale says the
    data has not chosen.  Re-indexing is still the safe *first* member:
    ``index_pattern`` searches under its own shift allowance
    (``INDEX_SHIFT_ALLOWANCE``), so a calibration offset does not poison it.
    """
    far = [a for a in attributions
           if any(f.code == "outside_validity_radius"
                  for f in a.gate_failures)]
    misfitting = [a for a in attributions if a.has_significant_misfit]
    if (len(far) < REINDEX_MIN_FAR_REGIONS
            or len(far) < REINDEX_MIN_FAR_FRACTION * len(misfitting)):
        return None
    share = sum(a.chi2_share for a in far)
    ratios = [abs(next((c.value for c in a.coefficients
                        if c.kind == "position"), 0.0)) / a.mean_fwhm
              for a in far if a.mean_fwhm > 0]
    worst_ratio = max(ratios, default=0.0)
    return SuggestedAction(
        kind="reindex_or_recheck_cell", confidence=0.4,
        rationale=(
            f"{len(far)} of {len(misfitting)} misfitting region(s), carrying "
            f"{share:.0%} of χ², have peak offsets beyond the linearisation "
            f"radius "
            f"({VALIDITY_RADIUS_FWHM:g}·FWHM; the worst measures "
            f"≥{worst_ratio:.1f}×FWHM — a lower bound, the saturated linear "
            f"fit cannot see further), so shift-based corrections do not "
            f"apply.  A wrong cell and a grossly wrong zero/displacement "
            f"calibration both produce this signature and these data have "
            f"not chosen between them; re-indexing is the safe first move "
            f"(index_pattern searches under its own shift allowance, so a "
            f"calibration offset does not poison it).  Re-determine the cell "
            f"from the data: pick_peaks(data, instrument) then "
            f"index_pattern(peaks, data=data, instrument=instrument), and "
            f"read best_or_none() — it returns None rather than a cell "
            f"whenever the evidence does not choose one (the agent skill §7d)"),
        parameter_paths=["phases.*.cell.*"],
        alternatives=_shift_alternatives(geometry))


def cap_texture_crosstalk(actions: list[SuggestedAction],
                          texture, unmatched: list[UnmatchedPeak]
                          ) -> list[SuggestedAction]:
    """Impurity ↔ texture cross-talk (WP-1054, third sighting).

    The per-reflection extraction behind :func:`.texture.analyse_texture`
    partitions ``y_obs − background`` by *calculated* share, so a peak the
    model does not predict is partitioned onto its calculated neighbours — a
    pure impurity injection measurably manufactured a (1,0,1) detection at
    R²=0.66 that outranked the impurity call at 0.40.  When strong unmatched
    observed peaks coexist with a texture detection, the detection therefore
    cannot outrank the impurity action that likely feeds it: its confidence is
    capped at the impurity call's, and the tie keeps the emission order, which
    puts the impurity first (``report._stamped`` sorts stably).  The
    mechanism is stated in the rationale, and the analysis itself is annotated
    (``TextureAnalysis.caveat``).  The evidence — axis, r, R² — is preserved
    untouched; only the verdict layer moves.
    """
    strong = _strong_unmatched(unmatched)
    impurity = next((a for a in actions if a.kind == "add_impurity_phase"),
                    None)
    detected = [t for t in (texture or []) if t.detected]
    if not strong or impurity is None or not detected:
        return actions
    worst = max(strong, key=lambda u: u.height_over_sigma)
    note = (f"{len(strong)} unmatched observed peak(s) (strongest "
            f"{worst.height_over_sigma:.0f}σ at {worst.two_theta:.3f}°) are "
            f"un-modelled intensity, and the per-reflection extraction "
            f"partitions a foreign peak onto its calculated neighbours — an "
            f"impurity can manufacture exactly this texture signature")
    for t in detected:
        t.caveat = note
    cap = impurity.confidence
    for action in actions:
        if action.kind == "refine_preferred_orientation" and action.confidence >= cap:
            action.confidence = cap
            action.rationale += ("; ranked after add_impurity_phase — " + note)
            if "add_impurity_phase" not in action.alternatives:
                action.alternatives = (["add_impurity_phase"]
                                       + list(action.alternatives))
    return actions


def _instrument_width_action(trend: TrendAnalysis,
                             peers: list[SuggestedAction]
                             ) -> list[SuggestedAction]:
    """``refine_profile_widths``: the instrument-side reading of a width trend.

    Emitted as a peer alternative whenever a width template is significant
    (``peers`` non-empty), because the trend evidence cannot separate the two
    sides: the instrument's Gaussian polynomial U·tan²θ + V·tanθ + W spans the
    same shapes over any realistic 2θ range, and Toby (2024) §4's example of a
    misleading largest derivative is exactly an instrument width standing in
    for the sample term (the U/V/W case WP-1050 measured from the other side).
    The paths are :data:`_INSTRUMENT_WIDTH_PATHS` — the Gaussian half only,
    for the reason on that constant.

    Confidence is half the leading sample action's — the same runner-up
    discount ``_trend_actions`` applies — for a protocol reason: instrument
    widths belong to a calibration standard (``lab_calibrate``), so on an
    unknown the sample terms are the first reading, and this is the one to
    reach for when they leave the trend standing.
    """
    if not peers:
        return []
    top = max(peers, key=lambda a: a.confidence)
    for peer in peers:
        peer.alternatives = list(peer.alternatives) + ["refine_profile_widths"]
    return [SuggestedAction(
        kind="refine_profile_widths",
        confidence=round(0.5 * top.confidence, 3),
        rationale=(
            f"the same width trend read from the instrument side "
            f"({trend.misfit_share:.0%} of χ²): the Gaussian polynomial "
            "U·tan²θ + V·tanθ + W spans the sample templates' shapes over "
            "this range, so a width trend alone cannot separate instrument "
            "from sample broadening. Instrument widths belong to a "
            "calibration standard, so try the sample terms first — and free "
            "these when they leave the trend standing: a Lorentzian sample "
            "FWHM cannot reproduce a Gaussian variance deficit"),
        parameter_paths=list(_INSTRUMENT_WIDTH_PATHS),
        alternatives=[a.kind for a in peers])]


def suggest_actions(attributions: list[RegionAttribution],
                    trends: list[TrendAnalysis],
                    unmatched: list[UnmatchedPeak],
                    *, rwp: float,
                    ticks: list[float] | None = None,
                    geometry: str | None = None,
                    wavelength: float | None = None,
                    axial_off: bool = False,
                    capillary_offsets_held: bool = False
                    ) -> list[SuggestedAction]:
    """Build the typed action list from Layers 0-1.

    ``geometry`` picks the position-action map (:data:`_POSITION_ACTIONS_BY_
    GEOMETRY`); ``None`` keeps the Bragg-Brentano one every caller got before
    the map was keyed.  A template the chosen map has no entry for yields no
    action.  For a capillary such a template cannot even be offered
    (``POSITION_TEMPLATES``); on ``flat_plate_transmission`` it *is* offered
    and deliberately maps to nothing — the trend reports the shape, and there
    is no parameter the suggestion could legally free (WP-1003).

    ``wavelength`` lets the width size template's rationale quote the width as
    an apparent crystallite size (:func:`_size_clause`); ``None`` is *no claim*
    and leaves the text as it was, which is what a caller with no instrument in
    hand gets.

    ``axial_off`` says both axial apertures are 0, so the ``asymmetry``
    coefficients were read off the column at the nominal aperture
    (:func:`.layer1.nominal_axial_columns`, WP-2054).  Only a positive one then
    counts, since a negative one asks for less asymmetry than a model that
    draws none, and the rationale says the apertures are 0.

    ``capillary_offsets_held`` says the capillary states no goniometer radius,
    so its two offsets are locked.  The offset is still a possible cause and
    one stated number opens it, so the action stands and its rationale names
    the field (WP-2004).
    """
    actions: list[SuggestedAction] = []
    by_obs = {t.observable: t for t in trends}
    position_actions = _POSITION_ACTIONS_BY_GEOMETRY.get(geometry or "",
                                                         _POSITION_ACTIONS)

    if "position" in by_obs:
        actions += _trend_actions(by_obs["position"], position_actions, "deg")
        if capillary_offsets_held:
            for action in actions:
                if action.kind in ("refine_capillary_offset_along_beam",
                                   "refine_capillary_offset_across_beam"):
                    action.rationale += (
                        "; held until instrument.geometry.goniometer_radius_mm "
                        "is set, so set it if you know the diffractometer's")
    if "width" in by_obs:
        width_actions = _trend_actions(by_obs["width"], _WIDTH_ACTIONS, "deg",
                                       wavelength=wavelength)
        actions += width_actions
        actions += _instrument_width_action(by_obs["width"], width_actions)

    # intensity trend vs sin²θ/λ² is the ADP signature; its constant term is
    # a scale error
    intensity = by_obs.get("intensity")
    if intensity is not None and intensity.templates:
        importance = min(1.0, intensity.misfit_share / 0.25)
        best = max(intensity.templates, key=lambda t: t.r2).name
        quality = max(0.0, min(1.0, max(t.r2 for t in intensity.templates)))

        def _conf(name: str) -> float:
            c = quality * importance
            return round(float(c if name == best else 0.5 * c), 3)

        adp = _significant(intensity.templates, "sin2_over_lambda2")
        if adp is not None:
            actions.append(SuggestedAction(
                kind="refine_biso", confidence=_conf("sin2_over_lambda2"),
                rationale=(f"relative intensity error trends with sin²θ/λ² "
                           f"({adp[0]:+.3g} ± {adp[1]:.2g} Å⁻²·rel, "
                           f"{intensity.misfit_share:.0%} of χ²) — the atomic "
                           "displacement-parameter signature"),
                parameter_paths=["phases.*.atoms.*.biso"],
                alternatives=["increase_background_flexibility", "refine_scale"]))
        const = _significant(intensity.templates, "constant")
        if const is not None:
            actions.append(SuggestedAction(
                kind="refine_scale", confidence=_conf("constant"),
                rationale=(f"intensities are uniformly {const[0]:+.1%} off across "
                           f"the pattern ({intensity.misfit_share:.0%} of χ²) — "
                           "an angle-independent scale error"),
                parameter_paths=["phases.*.scale"],
                alternatives=["refine_biso"]))

    # asymmetry: a significant coefficient in the low-angle regions
    low = [a for a in attributions if a.gates_passed and a.mean_two_theta < 40.0]
    asym = [c for a in low for c in a.coefficients
            if c.kind == "asymmetry" and c.significant
            and (c.value > 0.0 or not axial_off)]
    if asym:
        rationale = (f"axial-divergence shape term is significant in "
                     f"{len(asym)} low-angle region(s)")
        if axial_off:
            rationale += (
                " while both axial apertures are 0, so the model draws no "
                "asymmetry: take S/L from a standard's calibration, or add a "
                "stage freeing S/L to the plan and run it again, since the "
                "widths and positions fitted without it have absorbed part "
                "of it")
        actions.append(SuggestedAction(
            kind="refine_axial_asymmetry", confidence=0.5,
            rationale=rationale,
            # S/L alone: the FCJ weight is symmetric under S/L <-> H/L, so
            # freeing both reaches one of two mirrored minima (WP-2012).  The
            # stage ties H/L to it where no slit height is declared
            # (``apply.stage_for``), as the lab presets' stage does.
            parameter_paths=["instrument.geometry.axial_sl"],
            two_theta_range=(min(a.two_theta_lo for a in low),
                             max(a.two_theta_hi for a in low))))

    actions += layer0_actions(unmatched, attributions, ticks=ticks,
                              geometry=geometry)

    # regions that failed the validity radius: the model is far enough off that
    # linearising is wrong — say so instead of proposing a small correction.
    # One emitter with the abstained branch (WP-1054; the shared condition and
    # its history are in reindex_action's docstring).
    reindex = reindex_action(attributions, geometry=geometry)
    if reindex is not None:
        actions.append(reindex)

    actions.sort(key=lambda a: -a.confidence)
    return actions


def apply_strategy_veto(actions: list[SuggestedAction], plan, *,
                        free_paths: list[str] | None = None,
                        geometry: str | None = None
                        ) -> list[SuggestedAction]:
    """Mark actions the staged plan already covers.  **The engine wins.**

    An action whose parameters the plan refines (in any stage) is redundant;
    one whose parameters are already free in the current fit is likewise not
    news.  Both are annotated rather than removed, so the report still shows
    *why* the engine thinks the misfit is explained.  A path the plan frees
    and a ``turn_off`` then fixes (WP-2208) is not refined by it: the last
    stage glob to match decides, the order ``staged.fixed_at_end`` reads.

    A third veto keeps a suggestion from freeing what the plan's own choice
    rules out (#1405's review): the zero shift is not freed beside a specimen
    displacement this refinement frees.  On Bragg-Brentano a constant zero
    shift and the displacement's cos θ shift are near-degenerate (Rowles
    2021; McCusker et al. 1999, the comment on ``_GEOMETRY_SWAPS``), so the
    zero stays at the instrument's value; a zero that is wrong is calibrated
    on a standard (``lab_calibrate``), not freed beside the displacement on
    the sample.  ``geometry`` is the declared ``Geometry.kind``;
    a plan's glob counts only on ``bragg_brentano``, the one geometry whose
    table can free the displacement, while ``free_paths`` is the table's
    own answer and needs no geometry.  A ``geometry`` that is no
    ``Geometry.kind`` is refused before any work, since a misspelt one would
    leave the plan's glob unread in silence.
    """
    import fnmatch

    if geometry is not None:
        check_choice("geometry", geometry,
                     get_args(Geometry.model_fields["kind"].annotation))

    stages = list(getattr(plan, "stages", []))
    free = set(free_paths or [])

    def matches(path: str, globs) -> bool:
        return any(fnmatch.fnmatchcase(g, path) or fnmatch.fnmatchcase(path, g)
                   for g in globs)

    def planned(path: str) -> bool:
        last = False
        for stage in stages:
            if matches(path, stage.turn_on):
                last = True
            if matches(path, getattr(stage, "turn_off", ())):
                last = False
        return last

    def frees(path: str) -> bool:
        return path in free or (geometry == "bragg_brentano" and planned(path))

    for action in actions:
        for path in action.parameter_paths:
            if planned(path):
                action.vetoed_by = f"already refined by the staged plan ({path})"
                break
            if any(fnmatch.fnmatchcase(f, path) for f in free):
                action.vetoed_by = f"already free in this refinement ({path})"
                break
            partner = _NOT_FREED_BESIDE.get(path)
            if partner is not None and frees(partner):
                action.vetoed_by = (
                    f"not freed beside {partner}, which this refinement "
                    "frees: on Bragg-Brentano a constant zero shift and the "
                    "displacement's cos θ shift are near-degenerate, so the "
                    "zero stays at the instrument's value; if that value is "
                    "wrong, calibrate it on a standard (the lab_calibrate "
                    "plan)")
                break
    return actions


def predict_then_verify(refinement, data, action: SuggestedAction, *,
                        min_improvement: float = 0.01) -> VerificationOutcome:
    """Try an action on a branch, keep it only if χ² actually improves.

    Runs on a *branch* of the refinement history when one is available, so a
    rejected action leaves no trace in the working state — the rollback is
    structural, not a manual undo.  ``min_improvement`` is the fractional χ²
    reduction required to accept.  Where a fit short of its optimum could
    flip that rule, ``accepted`` is ``None`` and ``reason`` names the fit
    (:func:`_judged`, WP-2220).
    """
    from ..strategy.staged import Stage
    from .apply import tie_axial_ratios_for

    if refinement.result_ is None:
        raise RuntimeError("run a fit before verifying an action")
    before = refinement.result_.statistics.chi2
    if not action.parameter_paths:
        return VerificationOutcome(
            kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
            observed_delta_chi2=0.0, accepted=False,
            reason="action carries no refinable parameter paths")

    # a row the caller fixed is not freed by the trial, which honours the
    # settings it copies: a literal naming one is refused (WP-2341, A9)
    refinement._refuse_fixed_scan(action.parameter_paths, "a verify trial")
    restricted = refinement.result_
    held = {row.path: row.value for row in refinement.parameters()}
    # ``_trial`` is ``branch()`` where there is a history and a copy of the
    # models where there is none, so the caller's working state is never the
    # trial's (WP-2341, A9), and marks the tree as the package's, so its stage
    # computes no automatic profile interval (WP-2002)
    trial = refinement._trial()
    stage = Stage(f"verify:{action.kind}", list(action.parameter_paths),
                  tie_axial_ratios=tie_axial_ratios_for(action.kind))
    try:
        # ``telemetry=False``: this is a trial the *package* runs, one per
        # candidate action, and a recorder here writes a run directory for each
        # — the same "sixty directories for one job" a series declines
        # (WP-1403).  The run the caller asked about is the fit they started.
        # and under the plan settings the caller's fit ran with, so the
        # verdict is about the action and not about a hold the caller had
        # switched off (``Refinement._plan_settings``, WP-2002 B1)
        result = trial.run_stage(data, stage, telemetry=False,
                                 **trial._plan_settings)
    except ProjectInUseError:
        raise                 # nothing was tried, so nothing is rejected
    except Exception as exc:  # a failed trial is a rejection, not a crash
        return VerificationOutcome(
            kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
            observed_delta_chi2=0.0, accepted=False,
            reason=f"trial refinement failed: {exc}")

    after = result.statistics.chi2
    observed = before - after
    passes = observed > min_improvement * abs(before)
    try:
        comparison = _freed_comparison(restricted, held, trial)
    except ValueError:      # nothing added: each path was already free or held
        comparison = None
    ordered = _chi2_ordered(restricted, result)
    accepted, short = _judged(passes, restricted.status, result.status, ordered,
                             names=("caller's", "trial"))
    verdict = ("accepted" if accepted else "rolled back" if accepted is False
               else f"rolled back, not judged: {short}")
    return VerificationOutcome(
        kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
        observed_delta_chi2=float(observed), accepted=accepted,
        reason=(f"χ² {before:.4g} → {after:.4g} "
                f"({observed / abs(before):+.2%}); {verdict}"),
        comparison=comparison)


def _judged(passes: bool, status_restricted: str, status_full: str,
           ordered: bool, *, names: tuple[str, str] = ("restricted", "fuller"),
           ) -> tuple[bool | None, str | None]:
    """A nested test's verdict, or ``None`` where a short fit could flip it.

    Returns ``(verdict, why)``.  The direction of the bias decides (WP-2220).
    A fuller fit short of its optimum (status, or a χ² above the restricted
    one) understates the gain, so a pass stands and a fail is not judged.  A
    restricted fit short of its optimum overstates it, so a fail stands and a
    pass is not judged.  ``why`` names the short fit where the verdict is
    ``None``.  A fuller fit that ``"diverged"`` is a failed trial, not a
    budget stop: the solver handed back its start, and more iterations would
    not continue it, so its fail stands.
    """
    full_short = status_full == "max_iter" or (status_full == "converged"
                                               and not ordered)
    if passes and status_restricted != "converged":
        return None, (f"the {names[0]} fit stopped with status "
                      f"{status_restricted!r}, so the gain may be it continuing")
    if not passes and full_short:
        why = (f"stopped with status {status_full!r}" if status_full != "converged"
               else "ended above the fit it contains")
        return None, f"the {names[1]} fit {why}, so more iterations could still gain"
    return passes, None


def _rival_trial(refinement):
    """A private working tree for one rival fit — never the caller's own.

    :meth:`~rietx.refine.Refinement._trial`: ``branch()`` where there is a
    history to branch (the default once a fit has run), and a fresh
    ``Refinement`` over copies of the same models, carrying the same ties,
    variables and settings, where the caller disabled history.  Two rivals
    run in place would start the second from the first's converged state and
    leave the caller standing on it.
    """
    return refinement._trial()


def _rival_pair(finding) -> tuple[str, str]:
    """``(held, partner)`` from a finding or a bare pair of paths."""
    if isinstance(finding, ExchangeFinding):
        if finding.partner is None:
            raise ValueError(
                f"the exchange row for {finding.held!r} names no partner with "
                "a null identity, so there is no swap to run: its loadings "
                f"are {sorted(finding.partners)}")
        return finding.held, finding.partner
    held, partner = finding
    return str(held), str(partner)


def compare_rivals(refinement, data, finding: "ExchangeFinding | tuple[str, str]",
                   ) -> RivalComparison:
    """Fit each member of an exchangeable pair alone, the other at its null.

    This is the experiment the exchange clause names, run on demand — the
    on-branch, solve-bearing peer of :func:`predict_then_verify`, and like it
    a *pull*: nothing in :func:`~rietx.report.build_report` calls it, so
    building a report still performs no fits.

    Why it exists.  The report's exchange finding is built from an R², which is
    a **geometric** measure of how far a held parameter's column lies inside
    the fitted span — it says the two parameters are hard to tell apart in the
    design matrix, and nothing whatever about whether the counting statistics
    in hand can tell them apart.  On real SRM 660c they can: at R² = 0.9977 the
    zero-only fit lands at Rwp 0.09361 / χ² 4.0752 against the
    displacement-only 0.08661 / 3.4890 on 5332 points, and the zero-only model
    biases *a* by +100 ppm (4.157310 against the certified-protocol 4.156895).
    Two warm bounded fits cost seconds; the round that assumed the answer
    instead cost 1.7 M tokens (``tests/CLAUDE.md`` § "An eval's expected answer
    is a measurement").

    **The rest of the free set is unchanged in both fits**, so the two differ
    by *which* member of the pair is free and never by how many parameters are.
    That is what makes the raw χ² comparison fair without an information
    criterion, and ``RivalFit.n_free`` publishes it so the claim can be
    checked.

    A pair member with **no null identity** is refused by name rather than
    by a quiet empty answer: a cell edge or a scale has no value the data
    could be accused of failing to distinguish it from, so there is no "held
    at its null" to run.  Such a pair is resolved by protocol instead: fix
    the zero on a calibrant, widen the window, or measure a standard.

    **In Pawley mode both rivals refit the intensity block** (WP-2062), as
    every Pawley stage does, so the two fits still differ only in which
    member of the pair is free, and :func:`.optimize.identifiability
    .exchangeability_scan` measures the exchange against that same span.

    The answer carries no verdict (:class:`RivalComparison`).
    """
    from ..optimize.identifiability import NULL_IDENTITY
    from ..strategy.staged import Stage

    if refinement.result_ is None:
        raise RuntimeError("run a fit before comparing rivals")
    pair = _rival_pair(finding)
    for path in pair:
        if path not in NULL_IDENTITY:
            raise ValueError(
                f"{path!r} has no null identity, so it has no 'held at its "
                "null' fit: this pair is resolved by protocol (fix the zero "
                "on a calibrant, widen the window, measure a standard), not "
                f"by a swap; nulls are defined for {sorted(NULL_IDENTITY)}")

    # each member is freed in one fit and set at its null in the other, so a
    # member the caller fixed cannot take part (WP-2341, A9)
    refinement._refuse_fixed_scan(pair, "a rival comparison")
    fits = []
    for freed, other in (pair, pair[::-1]):
        trial = _rival_trial(refinement)
        # pinned on its own row, never by the setting the models carry, and
        # the stage frees ``freed`` as any stage frees a row left to the plan
        trial._pin([other])
        trial.set_values({other: NULL_IDENTITY[other]})
        result = trial.run_stage(data, Stage(f"rival:{freed}", [freed]),
                                 telemetry=False,   # a trial, not a run
                                 # the caller's fit's plan settings (WP-2002)
                                 **trial._plan_settings)
        row = next((p for p in result.parameters if p.path == freed), None)
        fits.append(RivalFit(
            freed_path=freed, held_path=other, held_at=NULL_IDENTITY[other],
            chi2=result.statistics.chi2, rwp=result.statistics.rwp,
            n_points=result.statistics.n_points,
            # the solver's own count: ``result.parameters`` also carries tied
            # entries, which are not free parameters
            n_free=result.statistics.n_free_parameters,
            freed_value=row.value if row else None,
            freed_esd=row.stderr if row else None,
            node_id=result.node_id))
    return RivalComparison(rivals=fits,
                           chi2_ratio=float(fits[0].chi2 / fits[1].chi2))


def estimate_delta_chi2(result: RefinementResult,
                        attributions: list[RegionAttribution]) -> float | None:
    """Optimistic χ² reduction if every gated region's misfit were removed.

    Optimistic *within the gated regions* — it assumes the linear model is exact
    and the corrections mutually compatible.  It is **not** a bound on what
    applying an action achieves: a refinement also improves regions that failed a
    gate and stretches of pattern no region entry covers, and WP-1012 measured the
    observed reduction exceeding this estimate by 0.9 % on a cell correction
    (16.16 predicted, 16.30 observed, re-measured 2026-11-02).  It is also one
    number for the whole report, which ``build_report`` stamps on every action,
    so it ranks nothing — see :class:`~rietx.report.schemas.SuggestedAction`.
    """
    usable = [a for a in attributions if a.gates_passed]
    if not usable:
        return None
    share = sum(a.chi2_share * max(min(a.r2, 1.0), 0.0) for a in usable)
    return float(share * result.statistics.chi2 * np.clip(result.statistics.n_points, 1, None)
                 / max(result.statistics.n_points, 1))
