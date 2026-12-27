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
   actually runs the stage, on a trial of its own, and says whether the
   improvement materialised, so a wrong suggestion costs time, not correctness.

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

import fnmatch
import math
from collections.abc import Collection
from typing import get_args

import numpy as np

from .._atom_paths import refuse_numbered
from .._nearmiss import check_choice
from .._writer import ProjectInUseError
from ..model.profiles.caglioti import SCHERRER_K, apparent_size_from_size_coefficient
from ..schemas.common import Diagnostic
from ..schemas.instrument import Geometry
from ..schemas.results import RefinementResult, one_pattern
from .schemas import (
    MIN_COEF_SIGNIFICANCE,
    TEXTURE_DELTA_BIC,
    ActionKind,
    ExchangeFinding,
    FreedComparison,
    FreedParameter,
    RegionAttribution,
    RivalComparison,
    RivalFit,
    SuggestedAction,
    TrendAnalysis,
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
#: displacement is freed.  On Bragg-Brentano no general preset called by name
#: frees the zero alone (``staged._GEOMETRY_SWAPS``), so the mirror case is a plan
#: or a flag of the caller's own.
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


#: The level of :func:`_beats_background`'s Hamilton test (1965, Acta Cryst. 18,
#: 502): the conventional 0.05, not tuned (WP-2017 group K).
_BACKGROUND_TEST_ALPHA = 0.05


def _beats_background(fit) -> bool:
    """Whether ``fit``'s phases explain any of its pattern (WP-2005).

    ``fit`` is a :class:`~rietx.schemas.results.RefinementResult`.  Hamilton's
    test (:func:`hamilton_justified`) of the fit against the declared
    background alone, at :data:`_BACKGROUND_TEST_ALPHA`, read off
    ``Statistics.rwp`` and ``Statistics.rwp_without_phases``: one pattern and
    one σ, so the squared ratio of the two is the χ² ratio.  The added
    parameters are the free ones that are not background coefficients.

    A series' retry and what it carries on rest on it
    (``schemas.sequential._passed_over``), and no finding.  It counts N/f²
    observations (:func:`~rietx.optimize.statistics.effective_sample_size`),
    as the esds do.  A misfit is serially correlated, and at N a few chance
    overlaps of a wrong phase read as significant: of 30 wrong single-phase
    fits to laboratory patterns 10 passed at N and none at N/f².  The price is
    a right phase over a background held 5 % off, where f is 27 and the fit
    does not pass; a series then spends the retries and starts the next frame
    from an earlier one.

    An exception to DESIGN Rule 4 ("an Rwp comparison is never its evidence"),
    ruled by the maintainer 2026-11-17 for the error this test then raised, at
    the count N: a significance test against a nested model, never a ranking of
    rival fits.  Its use here is approved by the maintainer 2026-12-24
    (WP-2005).  The count N/f² is settled by Claude.

    ``True`` where no background-only number was recorded, since nothing was
    tested.  Where N/f² leaves no degrees of freedom the test is read at N, and
    where N leaves none either, the two Rwp are compared.
    """
    stats = fit.statistics
    alone = None if stats is None else stats.rwp_without_phases
    if alone is None or not stats.rwp > 0.0:
        return True
    from ..optimize.statistics import effective_sample_size

    n_background = sum(1 for p in fit.parameters
                       if p.vary and p.path.startswith("instrument.background."))
    n_added = max(stats.n_free_parameters - n_background, 1)
    counted = (alone ** 2, stats.rwp ** 2, stats.n_points, n_background, n_added)
    n = effective_sample_size(stats.n_points, stats.esd_inflation)
    if _hamilton_f(*counted, n_effective=n) is None:
        n = float(stats.n_points)
        if _hamilton_f(*counted, n_effective=n) is None:
            return stats.rwp < alone
    return hamilton_justified(*counted, alpha=_BACKGROUND_TEST_ALPHA,
                              n_effective=n)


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

    Both χ² are read on the peak windows ``full`` ended on, so
    ``chi2_restricted`` can differ by a few units from the χ² ``restricted``
    reports on its own.  Each is read on its own windows where the two cannot
    share them: a magnetic width (moments without one share), a time-of-flight
    bank, a phase whose space group changed, or peaks too broad for ``full``'s
    (:func:`_chi2_read_beside`).

    Both fits must have ended on one cut, the share of each peak the last
    stage's windows left out (``StageResult.window_area_tol``, and on a
    time-of-flight bank ``StageResult.lorentz_window_tol``).  A closing stage
    on one of them alone moves the χ² difference by about 22 with nothing added
    to the model, and no reading of the two removes it (#2648), so such a pair
    is refused.  It arises without being asked for where ``full`` frees a
    magnetic width, which turns the closing stage on by default, and where a
    closed fit's branch runs a ``run_stage`` at its default.  The message ends
    in the ``run_stage`` call that puts the looser fit on the tighter cut.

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
    absolute in both fits.  A rigid body's turn and a torsion's twist are
    zeroed at every commit, so theirs is read through the body's own record
    (``ParameterTable.turns_since``).  The t-ratio is then right whichever
    model each fit started from.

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
    reflection list changed).  Raises it too for two fits that ended on
    different cuts.  Raises :class:`RuntimeError` for a refinement
    with no fit on hand, a step drawn from its history included (WP-1990),
    and :class:`TypeError` for a result.
    """
    from ..refine import require_refinement

    for name, ref in (("restricted", restricted), ("full", full)):
        require_refinement(ref, "compare_freed", name)
        if ref.result_ is None:
            raise RuntimeError(f"run a fit on the {name} refinement before comparing")
        if ref.result_.stages is None:
            # the charge and the order of the costs are read off the last stage
            raise RuntimeError(
                f"the {name} refinement is at a step of its history, which does "
                "not record what its stage held or its cost. Refine from it "
                "before comparing")
    held = {row.path: row.value for row in restricted.parameters()}
    return _freed_comparison(restricted.result_, held, full, restricted)


def _chi2_read_beside(refinement, other) -> float:
    """``refinement``'s χ² (Σwd²) at its answer, read on ``other``'s peak windows.

    Two fits size their peak windows each at its own answer, and an edge one
    channel apart puts a peak's height at the cut into one χ² and not the
    other.  On synthetic pairs whose added parameter is truly zero, that alone
    moved the difference by 0.1-1.5 rms and by up to 3.7 (#2648); read on one
    fit's windows, the same pairs were 0.02-0.44 rms off.  One
    evaluation, no fit.  Structure-free intensities are extracted again there,
    as a result's own are.

    The result's own χ² where the windows already agree, where the two fits
    dropped different shares of a peak, where either fit has no compiled model
    on hand, where a phase changed its space group (an index
    then names another reflection), and where the peaks do not fit ``other``'s
    windows: past the share of a peak its own compile may drop.
    """
    from ..model.forward import share_windows, window_loss
    from ..optimize.statistics import _chi2_absolute
    from ..refine import _on_answer_windows

    own = _chi2_absolute(refinement.result_.statistics)
    model, answer = refinement._model, refinement._answer
    if model is None or answer is None or other._model is None:
        return own
    if ([p.space_group for p in refinement.structure.phases]
            != [p.space_group for p in other.structure.phases]):
        return own
    shared = share_windows(model, other._model)
    if shared is model:
        return own
    values, stage = answer["values"], refinement._answer_stage
    shared, _ = _on_answer_windows(
        model, shared, values,
        lebail_cycles=0 if stage is None else stage.lebail_cycles,
        lebail_tol=0.0 if stage is None else stage.lebail_tol,
        extract=stage is not None)
    loss = window_loss(shared, values)
    if loss is None or loss > shared.window_area_tol:
        return own
    wd = (shared.y_obs - np.asarray(shared.evaluate(values), dtype=np.float64)) / shared.sigma
    return float(wd @ wd)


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


class _NothingAdded(ValueError):
    """The fuller fit adds no parameter, so there is nothing to price."""


def _refuse_unequal_cuts(restricted, full, *, lorentz: bool = True) -> None:
    """Raise where the two refinements' last stages cut their peaks differently.

    Each answer is the optimum on its own cut, so the drop in χ² measures the
    cut beside the parameters, whichever windows read it.  On twelve synthetic
    pairs whose added parameter is truly zero that was 22 (rms) with each fit on
    its own windows, and with the fuller one closed ΔBIC favoured the parameter
    in 11 (#2648).  The message ends in the call that solves the looser fit
    again on the tighter cut, freeing nothing new (:func:`_refit_call`).

    On a time-of-flight bank χ² is read on the full windows whatever the stage
    was solved on (``Refinement._on_answer_windows``), so a coarse Lorentzian
    cut leaves that fit above its minimum instead.  ``lorentz=False`` lets such
    a pair through, for the caller that restarts a fit it finds unfinished
    (``distortion_block_tests``).
    """
    cuts = _unequal_cuts(restricted.result_, full.result_)
    if cuts is None or (cuts[0] == "lorentz_window_tol" and not lorentz):
        return
    field, *shares = cuts
    looser = shares.index(max(shares))
    name, ref = (("restricted", restricted), ("full", full))[looser]
    label = ("restricted", "fuller")
    of = "peak" if field == "window_area_tol" else "peak's Lorentzian part"
    raise ValueError(
        f"the {label[looser]} fit's last stage left {100 * shares[looser]:g} % of each "
        f"{of} outside its windows and the {label[1 - looser]} fit's "
        f"{100 * shares[1 - looser]:g} %. That alone moves χ², by enough to favour a "
        f"parameter that is truly zero. Solve the {label[looser]} fit again at "
        f"{100 * shares[1 - looser]:g} %, then compare: "
        + _refit_call(ref, "same_cut", called=name, **{field: shares[1 - looser]}))


def _freed_comparison(restricted: RefinementResult, held: dict[str, float],
                      full, start, *, lorentz: bool = True) -> FreedComparison:
    """:func:`compare_freed` on the restricted result, its table's values, and
    the fuller and the restricted :class:`~rietx.Refinement`.  ``lorentz`` is
    :func:`_refuse_unequal_cuts`'s."""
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
        raise _NothingAdded(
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
    _refuse_unequal_cuts(start, full, lorentz=lorentz)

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

    # a body's turn and a torsion's twist read 0 in both fits (WP-2418)
    turns = (table.turns_since(ParameterTable(start.structure, start.instrument))
             if any(p in table.anchored_rotation_paths
                    for p in (*(q.path for q in added), *held_added)) else {})

    def held_at(p) -> float | None:
        if p.path in turns:
            return p.value - turns[p.path]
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
        was = held_at(p)
        t = (None if was is None or not p.stderr
             else (p.value - was) / p.stderr)
        freed.append(FreedParameter(path=p.path, held_at=was, value=p.value,
                                    esd=p.stderr, t_ratio=t,
                                    at_bound=p.at_bound,
                                    t_reason=t_reason(p, was)))
    for path in held_added:
        freed.append(FreedParameter(
            path=path, held_at=held_at(rows[path]), value=values[path],
            t_reason="the fuller fit's last stage held it "
                     "(StageResult.held or cell_reset), so it did not refine"))
    # ``Statistics.chi2`` is reduced, over N − P, and the two P differ by
    # n_added: its ratio would carry (N − P_f)/(N − P_r), about −n_added of
    # ΔBIC at raw N.  delta_bic wants the sums.
    # both on the fuller fit's windows (#2648)
    chi2_r, chi2_f = _chi2_read_beside(start, full), _chi2_absolute(fs)
    n_eff = effective_sample_size(rs.n_points, rs.esd_inflation)
    ordered = _chi2_ordered(restricted, fr, (chi2_r, chi2_f))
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
#: fit's and still count as ordered (WP-2220, ruled by the maintainer
#: 2026-11-20).  The cost is what the solver minimised, the data χ², Σw·Δ²,
#: plus any restraint and penalty rows: the whole sum of squares, twice
#: ``StageResult.cost_final`` (:func:`_minimised_sum`).  The margin is
#: absolute, so it is in the units ΔBIC is read in.  2 is the lower edge of the "positive
#: evidence" band of Kass & Raftery (1995, *J. Am. Stat. Assoc.* **90**, 773),
#: 2 ln B from 2 to 6.  An excess the margin hides is therefore smaller than
#: the weakest difference that band counts as evidence, and cannot change a
#: ΔBIC verdict while χ²_red·f² is near 1 or above: ΔBIC changes by the excess
#: over it.  Measured stopping noise between two converged fits of one
#: nested pair is far smaller: 1.1e-7 relative on issue #1685's fixture, about
#: 0.0006 in χ².  **Known limits:** a converged pair can read unordered near a
#: χ² of 10⁷, since that noise is relative, and where a fit's Gaussian width sits
#: on its floor.  Such fits of the CPD mixtures stopped up to 2.2 above their
#: minimum and read converged (WP-1955).  Rejected:
#: the solver's ``optimize.lm.FTOL``, 1e-9 relative, which sits below the
#: measured noise between independently fitted arms; and GSAS-II's 1e-3
#: relative stop, about 6 in χ² on that fixture, already "strong"
#: evidence, so it could hide a verdict flip.
NESTED_COST_MARGIN = 2.0


def _minimised_sum(result: RefinementResult, chi2: float | None) -> float:
    """The sum of squares ``result``'s last stage minimised, its data part
    replaced by ``chi2``.

    ``StageResult.cost_final`` is half of it, scipy's convention: the data χ²
    on the windows the stage solved on, plus the restraint and penalty rows.
    The stage's Rwp is measured on those windows too, so it gives the data
    part back, rwp²·Σ(y/σ)².
    """
    last = result.stages[-1]
    total = 2.0 * last.cost_final
    if chi2 is None:
        return total
    y = np.asarray(result.y_obs, dtype=np.float64) / np.asarray(result.sig(), dtype=np.float64)
    return chi2 + max(0.0, total - last.rwp ** 2 * float(y @ y))


def _chi2_ordered(restricted: RefinementResult, full: RefinementResult,
                  chi2: tuple[float, float] | None = None) -> bool:
    """Whether a fuller nested fit's cost sits at or below the restricted one's.

    A model that contains another can always reproduce it, so at both optima
    S_full ≤ S_restricted.  S is what the solver minimised, twice the last
    stage's ``StageResult.cost_final``: the data χ² **plus** any restraint and
    penalty rows.  The data χ² alone carries no such guarantee, since a fuller
    model may trade data misfit against a restraint (generality review,
    WP-2220).  The fuller cost may exceed the restricted one by up to
    :data:`NESTED_COST_MARGIN`, an absolute margin in χ², and still read as
    ordered.

    ``chi2`` is the pair's data χ² (restricted, fuller) on one set of peak
    windows, where the caller has it.  Each stage's own cost is on windows of
    its own, and those alone can put a converged pair 2 out of order (#2648).
    """
    from ..optimize.statistics import _chi2_absolute

    if restricted.stages and full.stages:
        of_r, of_f = (None, None) if chi2 is None else chi2
        return (_minimised_sum(full, of_f)
                <= _minimised_sum(restricted, of_r) + NESTED_COST_MARGIN)
    # a hand-built result records no stage: the data sums are all there is
    return (_chi2_absolute(full.statistics)
            <= _chi2_absolute(restricted.statistics) + NESTED_COST_MARGIN)


def _unequal_cuts(restricted: RefinementResult, full: RefinementResult,
                  ) -> tuple[str, float, float] | None:
    """The ``StageResult`` field the two last stages differ in and the share of
    a peak each dropped (restricted, fuller), or ``None`` where they agree.

    ``window_area_tol``, or a time-of-flight bank's ``lorentz_window_tol``,
    whose ``None`` is a peak with no Lorentzian part to drop.  A result with no
    stages (built by hand) records no cut and makes no claim.
    """
    from ..model.forward import recorded_window_tol

    if not (restricted.stages and full.stages):
        return None
    a, b = restricted.stages[-1], full.stages[-1]
    pair = recorded_window_tol(a.window_area_tol), recorded_window_tol(b.window_area_tol)
    if pair[0] != pair[1]:
        return ("window_area_tol", *pair)
    pair = a.lorentz_window_tol, b.lorentz_window_tol
    if None in pair or pair[0] == pair[1]:
        return None
    return ("lorentz_window_tol", *pair)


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
        parts.append(f"the {names[1]} fit ended at a cost more than "
                     f"{NESTED_COST_MARGIN:g} above the {names[0]} fit's "
                     f"(data χ² {chi2_full:.6g} against {chi2_restricted:.6g}), "
                     "and a model that contains another cannot fit worse at its optimum")
    if not parts:
        return None
    return Diagnostic(
        level="warning", code="COMPARISON_UNCONVERGED",
        message=("This comparison rests on a fit short of its optimum: "
                 f"{'; '.join(parts)}. Its ΔBIC and t-ratios then measure where "
                 "the fits stopped, not two optima."),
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


def texture_actions(texture, *, harmonic_phases=frozenset(), at_start=None
                    ) -> list[SuggestedAction]:
    """Actions from the March-Dollase texture diagnostic (the WP-0307 orphan,
    claimed by WP-0602).

    Emitted from :attr:`FitReport.texture` entries with ``detected=True`` —
    in the abstained branch too, because uncorrected texture is a common
    *cause* of an immature fit (the same reasoning that computes the analysis
    before the maturity gate).  ``parameter_paths`` names the phase's March
    coefficient whether or not a ``preferred_orientation`` block is declared:
    the strategy veto marks the declared-and-planned case, and on an
    undeclared phase ``predict_then_verify`` runs no trial and says why —
    the rationale carries the axis and r so the agent knows what block to
    declare first.  A phase in ``harmonic_phases`` carries a
    spherical-harmonics texture, which excludes a March-Dollase block
    (WP-1960), so its rationale names the order instead.  ``at_start``
    (:attr:`FitReport.texture_at_start`) speaks for a phase ``texture`` no
    longer detects, and the rationale says which atoms it was read with.  No
    ``expected_delta_chi2``: the estimate comes from the gated region
    attribution, and this analysis is per-reflection, not per-region.
    """
    from .texture import _R_GRID

    out: list[SuggestedAction] = []
    found = {t.phase_index for t in texture or [] if t.detected}
    hidden = [t for t in at_start or [] if t.phase_index not in found]
    for t in [*(texture or []), *hidden]:
        if not t.detected:
            continue
        confidence = min(0.85, float(t.r2))
        rationale = (f"peak heights of phase {t.phase_index} are wrong the way "
                     "a March-Dollase texture makes them")
        if t.phase_index not in found:
            rationale = ("read with the atoms back where the fit began, since the "
                         "refined atoms may hide it, the " + rationale)
        if t.best_axis is not None:
            axis = "with this axis"
            rationale += (f", along {tuple(t.best_axis)} "
                          f"(r={t.march_coefficient:.3f}, R²={t.r2:.2f}, "
                          f"{t.n_reflections_used} reflections)")
        else:
            axis = "on each of these axes in turn"
            confidence = min(confidence, 0.4)
            alike = [c for c in t.candidates if c.delta_bic < TEXTURE_DELTA_BIC]
            shown = ", ".join(
                f"{tuple(c.axis)} " + (
                    f"no r inside {_R_GRID[0]:g}-{_R_GRID[-1]:g}" if c.march_coefficient is None
                    else f"r={c.march_coefficient:.3f}") + f" R²={c.r2:.2f}"
                for c in alike[:3])
            rationale += (f" ({t.n_reflections_used} reflections), but the pattern does "
                          f"not say along which axis: {shown}")
            if len(alike) > 3:
                rationale += f" and {len(alike) - 3} more fit about as well"
            rationale += ("; the crystals' habit or cleavage can choose between "
                          "them, so do not report an axis as measured")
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
                          f"block, add one {axis} before freeing r")
            if t.phase_index not in found:
                rationale += ", and free r before the atoms"
        out.append(SuggestedAction(
            kind="refine_preferred_orientation",
            confidence=round(confidence, 3), rationale=rationale,
            parameter_paths=[f"phases.{t.phase_index}.preferred_orientation.r"]))
    return out


def _floored_width_kinds(trend: TrendAnalysis,
                         at_floor: Collection[str]) -> list[ActionKind]:
    """The sample-width kinds that a narrowing trend names and cannot be taken."""
    negative = {t.name for t in trend.templates if t.coefficient < 0.0}
    return [kind for name, (kind, path) in _WIDTH_ACTIONS.items()
            if name in negative and path.rsplit(".", 1)[-1] in at_floor]


def _instrument_width_action(trend: TrendAnalysis,
                             peers: list[SuggestedAction],
                             floored: Collection[ActionKind] = ()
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
    widths belong to a calibration standard (``instrument_calibrate``), so on an
    unknown the sample terms are the first reading, and this is the one to
    reach for when they leave the trend standing.

    ``floored`` names the peers :func:`suggest_actions` leaves out because
    their widths are at their lower bound already.  They still set the
    confidence, and with none of the rest left the text does not send the
    reader to them.
    """
    if not peers:
        return []
    top = max(peers, key=lambda a: a.confidence)
    rest = [a for a in peers if a.kind not in floored]
    if rest:
        advice = ("Instrument widths belong to a "
                  "calibration standard, so try the sample terms first — and free "
                  "these when they leave the trend standing: a Lorentzian sample "
                  "FWHM cannot reproduce a Gaussian variance deficit")
    else:
        advice = ("The trend asks for narrower lines, and the sample widths that "
                  "follow it are at their lower bound in every phase already. "
                  "Instrument widths belong to a calibration standard, so check "
                  "the loaded profile against one")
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
            "from sample broadening. " + advice),
        parameter_paths=list(_INSTRUMENT_WIDTH_PATHS),
        alternatives=[a.kind for a in rest])]


def suggest_actions(attributions: list[RegionAttribution],
                    trends: list[TrendAnalysis],
                    *, rwp: float,
                    geometry: str | None = None,
                    wavelength: float | None = None,
                    axial_off: bool = False,
                    capillary_offsets_held: bool = False,
                    widths_at_floor: Collection[str] = (),
                    fixed_by_mode: Collection[str] = ()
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

    ``widths_at_floor`` names the sample widths (``"lor_size"``,
    ``"lor_strain"``) at their lower bound in every phase.  A negative width
    coefficient asks for narrower lines, which such a width cannot give, so its
    action is not emitted: ``axial_off``'s rule for a parameter at its zero.
    The coefficient stays on the trend, and ``refine_profile_widths`` still
    reads it from the instrument's side (WP-2004).

    ``fixed_by_mode`` names which of ``"scale"`` and ``"biso"`` the intensity
    mode fixes in every phase, as Le Bail and Pawley fix both.  Freeing one
    moves nothing, so its action is not emitted and no alternative names it.
    The intensity trend stays on the report (WP-2004).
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
        floored = _floored_width_kinds(by_obs["width"], widths_at_floor)
        width_actions += _instrument_width_action(by_obs["width"],
                                                  width_actions, floored)
        for action in width_actions:
            action.alternatives = [k for k in action.alternatives
                                   if k not in floored]
        actions += [a for a in width_actions if a.kind not in floored]

    # intensity trend vs sin²θ/λ² is the ADP signature; its constant term is
    # a scale error
    intensity = by_obs.get("intensity")
    if intensity is not None and intensity.templates:
        importance = min(1.0, intensity.misfit_share / 0.25)
        best = max(intensity.templates, key=lambda t: t.r2).name
        quality = max(0.0, min(1.0, max(t.r2 for t in intensity.templates)))

        def _conf(name: str) -> float:
            c = quality * importance
            if "sin2_over_lambda2" in (name, best):
                c = min(c, 0.3)    # the inseparable reading's cap, as above
            return round(float(c if name == best else 0.5 * c), 3)

        fixed = {f"refine_{name}" for name in fixed_by_mode}
        adp = _significant(intensity.templates, "sin2_over_lambda2")
        if adp is not None and "refine_biso" not in fixed:
            actions.append(SuggestedAction(
                kind="refine_biso", confidence=_conf("sin2_over_lambda2"),
                rationale=(f"relative intensity error trends with sin²θ/λ² "
                           f"({adp[0]:+.3g} ± {adp[1]:.2g} Å², "
                           f"{intensity.misfit_share:.0%} of χ²), as it would "
                           f"with Biso about {abs(adp[0]) / 2:.2g} Å² too "
                           f"{'high' if adp[0] > 0 else 'low'}. Absorption, "
                           "extinction, a beam wider than the sample at low angle "
                           "and, with X-rays, surface roughness and a wrong "
                           "polarisation K give the same trend, and the pattern "
                           "cannot tell them apart. Rule out those you can from "
                           "the experiment"),
                parameter_paths=["phases.*.atoms.*.biso"],
                alternatives=[k for k in ("increase_background_flexibility",
                                          "refine_scale") if k not in fixed]))
        const = _significant(intensity.templates, "constant")
        if const is not None and "refine_scale" not in fixed:
            actions.append(SuggestedAction(
                kind="refine_scale", confidence=_conf("constant"),
                rationale=(f"intensities are uniformly {const[0]:+.1%} off across "
                           f"the pattern ({intensity.misfit_share:.0%} of χ²) — "
                           "an angle-independent scale error"),
                parameter_paths=["phases.*.scale"],
                alternatives=[k for k in ("refine_biso",) if k not in fixed]))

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
                "stage freeing S/L with tie_axial_ratios='auto' to the plan "
                "and run it again, since the widths and positions fitted "
                "without it have absorbed part of it")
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

    Names are all this function is given, so a plan's glob counts as a
    refined row whether or not the model has the row.  A report has the
    models and asks them (:func:`_veto_by_rows`).

    A third veto keeps a suggestion from freeing what the plan's own choice
    rules out (#1405's review): the zero shift is not freed beside a specimen
    displacement this refinement frees.  On Bragg-Brentano a constant zero
    shift and the displacement's cos θ shift are near-degenerate (Rowles
    2021; McCusker et al. 1999, the comment on ``_GEOMETRY_SWAPS``), so the
    zero stays at the instrument's value; a zero that is wrong is calibrated
    on a standard (``instrument_calibrate``), not freed beside the displacement on
    the sample.  ``geometry`` is the declared ``Geometry.kind``;
    a plan's glob counts only on ``bragg_brentano``, the one geometry whose
    table can free the displacement, while ``free_paths`` is the table's
    own answer and needs no geometry.  A ``geometry`` that is no
    ``Geometry.kind`` is refused before any work, since a misspelt one would
    leave the plan's glob unread in silence.
    """
    if geometry is not None:
        check_choice("geometry", geometry,
                     get_args(Geometry.model_fields["kind"].annotation))

    free = set(free_paths or [])

    def frees(path: str) -> bool:
        return path in free or (geometry == "bragg_brentano" and _planned(plan, path))

    for action in actions:
        for path in action.parameter_paths:
            if _planned(plan, path):
                action.vetoed_by = _BY_PLAN.format(path)
                break
            if any(fnmatch.fnmatchcase(f, path) for f in free):
                action.vetoed_by = _ALREADY_FREE.format(path)
                break
            partner = _NOT_FREED_BESIDE.get(path)
            if partner is not None and frees(partner):
                action.vetoed_by = _BESIDE.format(partner)
                break
    return actions


_BY_PLAN = "already refined by the staged plan ({})"
_ALREADY_FREE = "already free in this refinement ({})"
_HELD_BY_FIT = ("this fit was asked to refine it and held it, because the data "
                "do not determine it ({})")
_BESIDE = ("not freed beside {}, which this refinement "
           "frees: on Bragg-Brentano a constant zero shift and the "
           "displacement's cos θ shift are near-degenerate, so the "
           "zero stays at the instrument's value; if that value is "
           "wrong, calibrate it on a standard (the instrument_calibrate "
           "plan)")


def _planned(plan, path: str) -> bool:
    """Does ``plan`` leave ``path`` free?  The last stage glob to match decides."""
    def matches(globs) -> bool:
        return any(fnmatch.fnmatchcase(g, path) or fnmatch.fnmatchcase(path, g)
                   for g in globs)

    last = False
    for stage in getattr(plan, "stages", []):
        if matches(stage.turn_on):
            last = True
        if matches(getattr(stage, "turn_off", ())):
            last = False
    return last


def _veto_by_rows(actions: list[SuggestedAction], plan, table, *,
                  free_paths: Collection[str] | None,
                  held: Collection[str] = (), ahead: bool = False,
                  ) -> list[SuggestedAction]:
    """:func:`apply_strategy_veto`, asked of the fit's rows and not of globs.

    A glob names rows the model may not have (``preferred_orientation.r`` on a
    phase with no block) and rows the caller fixed, and no plan refines either.
    So an action is "already refined" only where every row it could move was
    refined.  ``table`` is a :class:`~rietx.params.vector.ParameterTable` of the
    models the report reads, ``free_paths`` what the fit left free, a hold of
    its own included, and ``held`` that hold (``StageResult.held``).  A locked
    or tied row counts only through the column that moves it.

    A row the caller fixed (``vary=False``, set in rietx or read with an
    instrument profile) leaves the action active, and its rationale says so.

    ``ahead`` is a report on a plan still running, or on models no fit has
    touched: a row the plan is yet to free then counts as refined.
    """
    reach = table.entry_reach()
    held = set(held)
    moved = {q for p in free_paths or () if p not in held for q in reach.get(p, [p])}
    stopped = {q for p in held for q in reach.get(p, [p])} - moved
    entries = {e.path: e for e in table.entries}

    def refined(path: str) -> bool:
        if path in moved:
            return True
        e = entries.get(path)
        return (ahead and e is not None and not e.locked and e.tie is None
                and table.setting(path) is not False and _planned(plan, path))

    for action in actions:
        done: list[str] = []
        kept: list[str] = []
        fixed: list[str] = []
        left = False
        for glob in action.parameter_paths:
            for path in (p for p in entries if fnmatch.fnmatchcase(p, glob)):
                e = entries[path]
                if refined(path):
                    done.append(glob)
                elif path in stopped:
                    kept.append(glob)
                elif e.locked or e.tie is not None:
                    continue
                elif table.setting(path) is False:
                    fixed.append(path)
                else:
                    left = True
        partner = next((q for p in action.parameter_paths
                        if (q := _NOT_FREED_BESIDE.get(p)) is not None and refined(q)),
                       None)
        if not left and not fixed and done and not kept:
            said = _BY_PLAN if _planned(plan, done[0]) else _ALREADY_FREE
            action.vetoed_by = said.format(done[0])
        elif partner is not None:
            action.vetoed_by = _BESIDE.format(partner)
        elif not left and not fixed and kept:
            action.vetoed_by = _HELD_BY_FIT.format(kept[0])
        elif fixed:
            named = ", ".join(fixed[:3]) + (
                f" and {len(fixed) - 3} more" if len(fixed) > 3 else "")
            action.rationale += (
                f"; held at a fixed value by the refine setting (vary=False): {named}. "
                "No plan frees a fixed row; set_vary(path, None) returns it to the plan")
    return actions


def predict_then_verify(refinement, data, action: SuggestedAction, *,
                        min_improvement: float = 0.01) -> VerificationOutcome:
    """Try an action on a trial fit and say whether χ² improves; ``refinement`` keeps its own fit.

    The trial runs on a branch of the refinement history, or on a copy of the
    models where the history is disabled, so your working state and
    ``refinement.result_`` stay as they were whatever the verdict (WP-2341, A9).
    Where the action is accepted, ``reason`` ends in the ``run_stage`` call that
    makes the same change to ``refinement``.  ``min_improvement`` is the
    fractional χ² reduction required to accept.  Where a fit short of its optimum could
    flip that rule, ``accepted`` is ``None`` and ``reason`` names the fit
    (:func:`_judged`, WP-2220).

    An action none of whose paths can be freed here runs no trial, and
    ``reason`` says why for each: every match is fixed or locked, or the model
    has none.  Beside a path the trial did free, ``reason`` names the pattern
    whose every match the caller fixed, as a plan's ``HOLD_BLOCKED_PLAN`` does.
    A path naming one fixed parameter outright raises, and so does one naming
    an atom by its place.
    """
    from ..refine import require_refinement
    from .apply import tie_axial_ratios_for, unreachable

    require_refinement(refinement, "predict_then_verify")
    if refinement.result_ is None:
        raise RuntimeError("run a fit before verifying an action")
    before = refinement.result_.statistics.chi2
    if not action.parameter_paths:
        return VerificationOutcome(
            kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
            observed_delta_chi2=0.0, accepted=False,
            reason="action carries no refinable parameter paths")

    refuse_numbered(action.parameter_paths, refinement.structure.phases, past_end=False)
    # a row the caller fixed is not freed by the trial, which honours the
    # settings it copies: a literal naming one is refused (WP-2341, A9)
    refinement._refuse_fixed_scan(action.parameter_paths, "a verify trial")
    rows = refinement.parameters()
    blocked = unreachable(action, {row.path: row.held_because for row in rows})
    if len(blocked) == len(set(action.parameter_paths)):
        return VerificationOutcome(
            kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
            observed_delta_chi2=0.0, accepted=False,
            reason="nothing was freed, so no trial ran: "
                   + "; ".join(f"{glob}: {why}" for glob, why in blocked.items()))
    left = "".join(f"; {glob}: {why}" for glob, why in blocked.items()
                   if any(row.held and fnmatch.fnmatchcase(row.path, glob)
                          for row in rows))
    restricted = refinement.result_
    held = {row.path: row.value for row in rows}
    # ``_trial`` is ``branch()`` where there is a history and a copy of the
    # models where there is none, so the caller's working state is never the
    # trial's (WP-2341, A9), and marks the tree as the package's, so its stage
    # computes no automatic profile interval (WP-2002)
    trial = refinement._trial()
    try:
        # under the settings the caller's fit ended on, so the verdict is
        # about the action and not about a window slack, a restraint weight or
        # a hold the trial read differently
        result = trial._run_refit(
            data, f"verify:{action.kind}", action.parameter_paths,
            tie_axial_ratios=tie_axial_ratios_for(action.kind))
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
    comparison = None
    try:
        comparison = _freed_comparison(restricted, held, trial, refinement)
    except _NothingAdded:   # each path was already free or held
        pass
    except ValueError as exc:
        left += f"; no ΔBIC, because {exc}"
    ordered = (_chi2_ordered(restricted, result) if comparison is None
               else comparison.chi2_ordered)
    accepted, short = _judged(passes, restricted.status, result.status, ordered,
                             names=("caller's", "trial"))
    verdict = ("accepted" if accepted else "rejected" if accepted is False
               else f"not judged: {short}")
    keep = ("" if not accepted else "; your refinement still holds its own fit. To keep "
            f"the change, run {_kept_call(refinement, action)}")
    return VerificationOutcome(
        kind=action.kind, predicted_delta_chi2=action.expected_delta_chi2,
        observed_delta_chi2=float(observed), accepted=accepted,
        reason=(f"χ² {before:.4g} → {after:.4g} "
                f"({observed / abs(before):+.2%}); {verdict}{left}{keep}"),
        comparison=comparison)


def _kept_call(refinement, action: SuggestedAction) -> str:
    """The ``run_stage`` line that runs the accepted trial's stage on the
    caller's refinement."""
    from .apply import tie_axial_ratios_for

    return _refit_call(refinement, f"apply:{action.kind}", action.parameter_paths,
                       tie_axial_ratios=tie_axial_ratios_for(action.kind))


def _refit_call(refinement, name: str, turn_on=(), *, called: str = "ref",
                **own) -> str:
    """``Refinement._run_refit``'s stage and settings as the ``run_stage`` line
    that runs them on ``refinement``, spelled ``called``.

    Rendered by ``NodeAction.api_call``, as the history renders a stage.
    ``own`` replaces a field of the stage or a setting of the fit.
    """
    from ..schemas.history import NodeAction
    from ..strategy.staged import REFIT_CARRIES, refit_stage

    settings = {k: own.pop(k, v) for k, v in refinement._plan_settings.items()}
    stage = refit_stage(refinement._answer_stage, name, turn_on, **own)
    call = NodeAction(
        kind="stage", name=stage.name, turn_on=list(stage.turn_on),
        max_iter=stage.max_iter, tie_axial_ratios=stage.tie_axial_ratios,
        **{f: getattr(stage, f) for f in REFIT_CARRIES}, **settings).api_call()
    return called + call.removeprefix("ref")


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
    """Fit each member of an exchange pair alone, the other at its null.

    This is the experiment that settles an exchange, run on demand — the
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
    from ..refine import require_refinement

    require_refinement(refinement, "compare_rivals")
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
        result = trial._run_refit(data, f"rival:{freed}", [freed])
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
    result = one_pattern(result, "estimate_delta_chi2()")
    usable = [a for a in attributions if a.gates_passed]
    if not usable:
        return None
    share = sum(a.chi2_share * max(min(a.r2, 1.0), 0.0) for a in usable)
    return float(share * result.statistics.chi2 * np.clip(result.statistics.n_points, 1, None)
                 / max(result.statistics.n_points, 1))
