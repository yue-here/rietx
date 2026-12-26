"""The FitReport: agent-native fit assessment in three gated layers.

``build_report(result)`` alone gives Layer 0 (model-free, always
trustworthy).  Pass the compiled model — most easily via
``Refinement.report()`` — to add Layer 1 (gated linear misfit attribution)
and Layer 2 (typed suggested actions).  See :mod:`.schemas` for the contract
and the pinned thresholds, and docs/DESIGN.md for the design rationale.
"""

from __future__ import annotations

from fnmatch import fnmatchcase

import numpy as np

from ..model.forward import _holding_planes
from ..optimize.least_squares import _main_line_wavelength
from ..schemas.common import phase_modes
from ..schemas.pattern import TOF_NOT_EVALUATED, PatternData
from ..schemas.results import RefinementResult, one_pattern, require_two_theta_grid
from .apply import RECIPES, Recipe, describe_action, recipe, stage_for
from .background import assess_background
from .distortion import (
    block_collinearity,
    block_comparison,
    detectability_amplitude,
    detectability_target,
    distortion_blocks,
)
from .identifiability import (
    assess_identifiability,
)
from .layer0 import (
    LAYER0_PEAK_SIGMA,
    background_clause,
    build_layer0,
    lebail_gap,
    residual_peak_indices,
    too_stiff,
)
from .layer1 import (
    analyse_trends,
    attribute_regions,
    maturity_gate,
)
from .layer2 import (
    _veto_by_rows,
    apply_strategy_veto,
    compare_freed,
    compare_rivals,
    delta_bic,
    estimate_delta_chi2,
    hamilton_justified,
    predict_then_verify,
    suggest_actions,
    texture_actions,
)
from .localisation import (
    cumulative_chi2,
    cumulative_delta_chi2,
    split_localisation,
    weighted_residual,
)
from .magnetic import analyse_moments, flat_rotation_fired
from .residual_structure import background_bulge, replica_scan, structured_residual
from .satellites import analyse_satellites
from .schemas import (
    MATURITY_MAX_RWP,
    THRESHOLDS_VERSION,
    TRAJECTORY_MAX_ACTIONS,
    BackgroundEvidence,
    BasisCoefficient,
    DeltaChi2Profile,
    DeltaChi2Quantile,
    DistortionAmplitudeChange,
    DistortionBlockTest,
    DistortionBlockTests,
    DistortionReducedRetest,
    DistortionRestart,
    DistortionUntested,
    ExchangeFinding,
    FitReport,
    FlankEvidence,
    FreedComparison,
    FreedParameter,
    GateFailure,
    IdentifiabilityEvidence,
    LeBailGap,
    Region,
    RegionAttribution,
    ResidualPeak,
    RivalComparison,
    RivalFit,
    SatelliteCandidate,
    SatelliteEvidence,
    SplitFamily,
    SplitLocalisation,
    SplitSiteTest,
    StageReport,
    StrainAnalysis,
    SuggestedAction,
    TextureAnalysis,
    TOFRegion,
    TOFResidualPeak,
    TrendAnalysis,
    TrendTemplate,
    VerificationOutcome,
)
from .strain import analyse_strain, drawn_phases
from .texture import analyse_texture

__all__ = [
    "RECIPES",
    "THRESHOLDS_VERSION",
    "TRAJECTORY_MAX_ACTIONS",
    "BackgroundEvidence",
    "BasisCoefficient",
    "DeltaChi2Profile",
    "DeltaChi2Quantile",
    "DistortionAmplitudeChange",
    "DistortionBlockTest",
    "DistortionBlockTests",
    "DistortionReducedRetest",
    "DistortionRestart",
    "DistortionUntested",
    "ExchangeFinding",
    "FitReport",
    "FlankEvidence",
    "FreedComparison",
    "FreedParameter",
    "GateFailure",
    "IdentifiabilityEvidence",
    "LeBailGap",
    "Recipe",
    "Region",
    "RegionAttribution",
    "RivalComparison",
    "RivalFit",
    "SatelliteCandidate",
    "SatelliteEvidence",
    "SplitFamily",
    "SplitLocalisation",
    "SplitSiteTest",
    "StageReport",
    "StrainAnalysis",
    "SuggestedAction",
    "TextureAnalysis",
    "TOFRegion",
    "TOFResidualPeak",
    "TrendAnalysis",
    "TrendTemplate",
    "ResidualPeak",
    "VerificationOutcome",
    "analyse_moments",
    "analyse_satellites",
    "analyse_strain",
    "analyse_texture",
    "analyse_trends",
    "apply_strategy_veto",
    "assess_background",
    "assess_identifiability",
    "attribute_regions",
    "background_bulge",
    "background_clause",
    "block_collinearity",
    "block_comparison",
    "build_layer0",
    "build_report",
    "compare_freed",
    "compare_rivals",
    "cumulative_chi2",
    "cumulative_delta_chi2",
    "delta_bic",
    "describe_action",
    "detectability_amplitude",
    "detectability_target",
    "distortion_blocks",
    "estimate_delta_chi2",
    "hamilton_justified",
    "lebail_gap",
    "maturity_gate",
    "predict_then_verify",
    "recipe",
    "replica_scan",
    "residual_peak_indices",
    "split_localisation",
    "stage_for",
    "structured_residual",
    "suggest_actions",
    "texture_actions",
    "too_stiff",
    "weighted_residual",
]


def _stamped(actions: list[SuggestedAction]) -> list[SuggestedAction]:
    """Sort by confidence and stamp each action's ``execution`` class.

    ``execution`` is quoted from ``RECIPES`` — ``report/apply.py`` stays the
    one authority for how a kind is carried out; the stamp only makes the
    classification travel on the action itself, where before WP-1106 it
    reached the GUI's apply arms and no JSON consumer.
    """
    for action in actions:
        action.execution = RECIPES[action.kind].how
    actions.sort(key=lambda a: -a.confidence)
    return actions


def _attach_separability(report: FitReport) -> None:
    """Copy the width trend's separability verdict onto every phase block.

    One statistic (``TrendAnalysis.separable`` and its
    ``max_template_collinearity``), two readers: the Layer-2 action already
    caps its confidence on it, and a reported domain size carries it.  It reads
    the misfit left over, so it says nothing about the refined terms: their
    marginal esds and correlation do (``PhaseMicrostructure``'s docstring).
    Per *report* rather than per phase because the trend is fitted across
    regions and is not resolved by phase — which is itself worth knowing, and
    is why the field is a caveat rather than a per-phase measurement.

    Leaves ``separable`` at ``None`` when there is no width trend to read: no
    claim made, the ``freeze_strain_cap`` convention.  A trend fitted on
    fewer than three regions is one with no templates, whose ``separable`` and
    collinearity are the schema's defaults (True, 0.0), so it is no trend to
    read either; copied, they told a fit that left no misfit to read
    "separable" (WP-1545, a synthetic CeO₂ fit at GoF 1.00).
    """
    width = next((t for t in report.trends if t.observable == "width"), None)
    if width is None or not width.templates:
        return
    for block in report.microstructure:
        block.separable = width.separable
        block.size_strain_collinearity = width.max_template_collinearity


def _resid_norm(result: RefinementResult) -> np.ndarray:
    """(y_obs − y_calc)/σ on the fitted grid — Layer 0's own residual."""
    return ((np.asarray(result.y_obs) - np.asarray(result.y_calc))
            / result.sig())


def _reading_models(model, structure, instrument):
    """The two models Layer 1 and the texture screen read (WP-2002, the eighth
    round's item 1): ``(misfit, shapes)``.

    The misfit comes from a model at the closing stage's precision
    (``CLOSING_WINDOW_TOL`` and the closing FCJ rule), and the shapes it is
    fitted with (the derivative bases, and the windows the texture screen
    shares a point's misfit over) from one at the declared stages'
    (``WINDOW_AREA_TOL``).  Whichever ``model`` is not is compiled here on
    its grid, once per report, about 2 % of a report's time.

    Both halves were measured.  Shapes at the closing precision misread two
    ways: windows ±20° wide on a lab Lorentzian share an impurity line's
    misfit with distant reflections, which the texture screen read as
    preferred orientation (0.35 on ``tests/test_fitreport_layers.py``'s doped
    pattern); and the closing rule computes an asymmetry shape for every
    reflection over 3e-4 of its width, which near 90° runs within |cos|
    0.9986 of the position shape and, scaled to unit length, fails the
    Gram gate, so a zero shift and a displacement could no longer be told
    apart.  A misfit at the declared precision misreads too: that FCJ rule
    leaves up to 5.6e-3 of a peak's maximum against data with exact
    asymmetry, and on a displaced specimen the report ranked axial asymmetry
    first.  Read this way the displaced specimen ranks the displacement first
    at 0.995.

    The texture screen takes ``shapes`` alone, so its misfit is read at the
    declared precision too: it shares a point's misfit over that model's
    windows, and the two must come from one compile.

    For a model with a Pawley block (a Pawley fit, or a Pawley phase beside
    Rietveld ones, WP-2321: the block is the solve's), or one built by
    hand that records no window fraction, both are ``model``.
    :func:`build_report` refuses a non-Pawley ``model`` without ``structure``
    and ``instrument``, so both are always given here.
    """
    if model.pawley is not None or model.window_area_tol is None:
        return model, model
    from ..model.forward import CLOSING_WINDOW_TOL, WINDOW_AREA_TOL
    misfit = (model if model.window_area_tol <= CLOSING_WINDOW_TOL
              else _twin(model, structure, instrument, CLOSING_WINDOW_TOL))
    shapes = (model if model.window_area_tol >= WINDOW_AREA_TOL
              else _twin(model, structure, instrument, WINDOW_AREA_TOL))
    return misfit, shapes


#: The axial aperture S/L = H/L at which the report borrows its asymmetry
#: column when a fit declares both apertures 0 (WP-2054, :func:`_nominal_axial`).
#: It shapes only that borrowed ∂Ω/∂(S/L) column.  The misfit, the fit's own
#: four columns and every fitted value are untouched.  0.02 is a typical lab
#: axial ratio, and on the two real families measured it sits inside the range
#: where the reading holds: on SRM 660c the action fired at 0.005, 0.01 and
#: 0.02, and on cpd-1c at 0.01 to 0.03.  At 0.05, above those data's own
#: apertures (about 0.03 and 0.04 when refined), the low-angle coefficients
#: fell insignificant and the report went silent.  The number is the same as
#: :data:`~rietx.model.forward.AXIAL_SIZING_FLOOR` and is kept apart on
#: purpose, so that retuning the FCJ quadrature floor cannot move the report
#: (ruled 2026-11-03).
NOMINAL_AXIAL_APERTURE = 0.02


def _nominal_axial(shapes, structure, instrument, values):
    """Bases drawn at the nominal axial aperture, or ``None`` (WP-2054).

    Given only when the fit's apertures are both zero, where the model draws
    no asymmetry and Layer 1 has no column of its own to read one with
    (:func:`.layer1.nominal_axial_columns`).  ``shapes`` is compiled again with
    S/L = H/L = :data:`NOMINAL_AXIAL_APERTURE` on its own grid and precision,
    and its bases are taken at the fit's values with those two apertures.
    Only the ∂Ω/∂(S/L) planes are read; the misfit and every other column stay
    the fit's own.  A Pawley model and one built by hand are ``None``, for the
    reason :func:`_reading_models` gives.

    The value decides the reading.  Layer 1 keeps only the part of the column
    the fit's own four cannot draw, and a tangent taken above the data's own
    aperture points elsewhere.  The constant's comment gives the measured
    range, and WP-2054's handover has the sweep.
    """
    from ..model.profiles.fcj import fcj_live

    if (shapes.pawley is not None or shapes.window_area_tol is None
            or fcj_live(values["instrument.geometry.axial_sl"],
                        values["instrument.geometry.axial_hl"])):
        return None
    nominal = instrument.model_copy(deep=True)
    nominal.geometry.axial_sl.value = NOMINAL_AXIAL_APERTURE
    nominal.geometry.axial_hl.value = NOMINAL_AXIAL_APERTURE
    twin = _twin(shapes, structure, nominal, shapes.window_area_tol)
    at = dict(values)
    at["instrument.geometry.axial_sl"] = NOMINAL_AXIAL_APERTURE
    at["instrument.geometry.axial_hl"] = NOMINAL_AXIAL_APERTURE
    return twin.derivative_bases(at)


def _fixed_by_mode(structure, mode) -> frozenset[str]:
    """Which of ``"scale"`` and ``"biso"`` no phase can refine in this mode.

    Read per phase, so a Pawley phase beside a Rietveld one names neither, and
    a pattern of extracted-|F|² phases (PONKCS) names ``biso`` alone
    (:func:`rietx.refine.mode_fixed_path`).
    """
    from ..refine import mode_fixed_path

    if structure is None or not structure.phases:
        return frozenset()
    modes = phase_modes(structure, mode)
    path = {"scale": "phases.{}.scale", "biso": "phases.{}.atoms.*.biso"}
    return frozenset(name for name, spelling in path.items()
                     if all(mode_fixed_path(spelling.format(i), modes)
                            for i in range(len(modes))))


def _widths_at_floor(structure, values) -> frozenset[str]:
    """The sample widths no phase can make any smaller.

    A phase with a Stephens block is left out for ``lor_strain``: the block
    replaces that width, so the stored value draws nothing.  With no phase left
    to ask, nothing is claimed.
    """
    if structure is None:
        return frozenset()
    out = set()
    for name in ("lor_size", "lor_strain"):
        room = [values[f"phases.{i}.{name}"] > getattr(phase, name).min
                for i, phase in enumerate(structure.phases)
                if not (name == "lor_strain" and phase.microstrain is not None)]
        if room and not any(room):
            out.add(name)
    return frozenset(out)


def _twin(model, structure, instrument, window_area_tol):
    """``model`` compiled again at ``window_area_tol`` on its own grid: the
    same channels, σ, moment frames and orbit split (WP-2052), and its Le Bail
    intensities."""
    from ..model.forward import compile_model, orbit_split_of
    from ..refine import _carry_lebail, _draw_without_atoms

    grid = PatternData(two_theta=model.tt.tolist(), intensity=model.y_obs.tolist(),
                       sigma=model.sigma.tolist())
    twin = compile_model(structure, instrument, grid, mode=model.mode,
                         window_area_tol=window_area_tol,
                         orbit_split=orbit_split_of(model))
    # the model's σ, which a measured background widened once already
    twin.sigma = model.sigma
    for cp, twin_cp in zip(model.phases, twin.phases, strict=True):
        if cp.magnetic is not None and twin_cp.magnetic is not None:
            twin_cp.magnetic.frames = list(cp.magnetic.frames)
    if model.mode == "lebail":
        _carry_lebail(model, twin)
    _draw_without_atoms(twin, structure)
    return twin


def build_report(result: RefinementResult, *, model=None, values=None,
                 plan=None, free_paths: list[str] | None = None,
                 structure=None, instrument=None, held: list[str] | None = None,
                 top_n: int = 15,
                 min_peak_sigma: float = LAYER0_PEAK_SIGMA,
                 covariance: tuple | None = None,
                 instrument_y_refined: bool | None = None,
                 position_nulls=None) -> FitReport:
    """Build the report as deep as the inputs allow.

    Parameters
    ----------
    result
        The refinement result.  With nothing else the report is Layer 0.
    model
        The :class:`~rietx.model.forward.CompiledModel` the fit ran on.  With
        ``values`` it enables Layers 1-2, except for a time-of-flight fit; unless
        it is Pawley it also needs ``structure`` and ``instrument``, and raises
        without them.  ``Refinement.report()`` fills all four in for you.
    values
        The parameter value dict to read ``model`` at.  Without it the report
        is Layer 0.
    plan
        The plan the fit ran: a plan, its ``PlanSpec`` or a preset name, read
        for ``result.mode`` as the fit read it.  With ``free_paths`` it only
        words the reason a suggested action is inactive.  Without them, an
        action whose rows the plan would refine is inactive.  ``None`` checks
        no plan.
    free_paths
        The parameter paths free in this fit.  A suggested action is marked
        inactive where every parameter it could move is among them.  ``None``
        checks no paths.
    structure
        The :class:`~rietx.schemas.structure.Structure` the model was compiled
        from, required with ``model`` unless that is Pawley.  It gives
        ``FitReport.magnetic`` its atom labels and ``FitReport.satellites`` the
        propagation vector each phase already declares.
    instrument
        The :class:`~rietx.schemas.instrument.Instrument` the model was
        compiled from, required with ``model`` unless that is Pawley.  With
        ``structure``, Layer 1 and the texture screen
        read the misfit at the closing stage's precision and fit it with the
        peak shapes of the declared stages.
    held
        The last stage's hold list (``StageResult.held``), so the directions
        ``FitReport.magnetic`` calls unmeasured are the refinement's answer
        rather than a second opinion about it.  ``None`` states no holds.
    covariance
        The live covariance of the fit that produced ``result``, which
        ``Refinement.report()`` passes and nothing serializes.  With it, a
        powder-degenerate moment pair whose moduli lie on a discarded
        direction still folds into its quadrature sum when the data determine
        that sum, and the moment arm propagates the esd of a
        mixed-occupancy position's moment through it.  Without
        it such a pair is left unfolded and the position is named on its rows
        with no esd.
    instrument_y_refined
        Whether the ``instrument.profile.y`` in ``values`` was refined on this
        pattern, copied to each :class:`~rietx.report.schemas.StrainAnalysis`.
        ``Refinement.report()`` reads it off the stages that ran.
    position_nulls
        The fit's zero-moment refit of each mixed-occupancy position
        (``report.magnetic.PositionNull``), which ``Refinement.report()``
        passes and nothing serializes.  A co-sited row's ``supported`` is read
        on it; without it the row says the position was not tested.

    Notes
    -----
    A preset name in ``plan`` is resolved by ``strategy.staged.resolve_plan``
    (WP-2102).  ``structure`` serves the moment arm (WP-1327) and the
    satellite arm (WP-1326); ``structure`` with ``instrument`` serves
    :func:`_reading_models`; ``covariance`` serves the moment pairs of WP-2230
    and the mixed-occupancy positions of issue #1692.

    ``model`` without ``structure`` and ``instrument`` is refused, except for a
    Pawley model, whose intensity block is the solve's and is read as it is.
    Read from one model, Layer 1 takes both its misfit and its shapes at one
    precision, and each precision alone misreads a measured case
    (:func:`_reading_models`), so the report would be wrong without saying so.
    """
    return _built(result, rung=False, model=model, values=values, plan=plan,
                  free_paths=free_paths, structure=structure,
                  instrument=instrument, held=held, top_n=top_n,
                  min_peak_sigma=min_peak_sigma, covariance=covariance,
                  instrument_y_refined=instrument_y_refined,
                  position_nulls=position_nulls)


def _built(result: RefinementResult, *, rung: bool, model=None, values=None,
           plan=None, free_paths: list[str] | None = None,
           structure=None, instrument=None, held: list[str] | None = None,
           top_n: int = 15, min_peak_sigma: float = LAYER0_PEAK_SIGMA,
           covariance: tuple | None = None,
           instrument_y_refined: bool | None = None,
           position_nulls=None) -> FitReport:
    """:func:`build_report`'s own work.

    ``rung`` builds the report a stage trajectory projects
    (:meth:`~.schemas.FitReport.for_stage`) without the strain and satellite
    arms.  No ``StageReport`` field, action or summary line reads either, and
    they are more than half of what a report costs.
    """
    result = one_pattern(result, "build_report()")
    if (model is not None and model.mode != "pawley"
            and (structure is None or instrument is None)):
        missing = " and ".join(name for name, arg in (("structure=", structure),
                                                      ("instrument=", instrument))
                               if arg is None)
        raise TypeError(
            f"build_report(model=...) needs {missing}: the Structure and "
            f"Instrument the model was compiled from, because Layer 1 reads its "
            f"misfit and its shapes from two compiles of them.  "
            f"Refinement.report() passes all three")
    if plan is not None:
        # the mirror's one outbound crossing, never a read by shape: a name
        # reached the veto as a string with no stages and vetoed nothing
        from ..strategy.staged import resolve_plan

        plan = resolve_plan(plan, result.mode,
                            model.geometry_kind if model is not None else None)
    # the drawn widths a residual peak's distance is counted in are the
    # model's, and a bank's regions are cut around its drawn lines (#1978)
    report = build_layer0(result, top_n=top_n, min_peak_sigma=min_peak_sigma,
                          model=model, values=values)
    # Soft-restraint deviations are model-free (carried from the result), so they
    # surface even at Layer 0 — a restraint fighting the data is worth reporting
    # regardless of whether the fit is mature enough to linearise.
    report.restraints = result.restraints
    # Bonding geometry rides through on the same terms and for the same reason
    # (WP-1072): it is measured against the structure, not against the fit's
    # maturity, and "are these distances chemically sensible" is exactly the
    # question a reader asks first when Layer 1 abstains.
    report.geometry = result.geometry
    # The microstructure block rides through on exactly those terms (WP-1131):
    # a width is a width whether or not the fit is mature enough to linearise,
    # and "how big are the domains" is the question a reader asks of a broad
    # pattern first.  Its separability caveat is the part that needs Layer 1
    # and is attached below, so a block read from the abstained branch says
    # ``separable=None`` — no claim made — rather than claiming separability
    # nothing measured.
    # Copied, not aliased: ``_attach_separability`` writes into these blocks,
    # and a shared instance would leave the *result* carrying a verdict it
    # never computed — and would let a second, abstaining report inherit the
    # first one's ``separable`` instead of the ``None`` it promises.
    report.microstructure = [b.model_copy(deep=True)
                             for b in result.microstructure]
    # The identifiability section (WP-1056) is likewise read from the stored
    # result plus what the fit screened at Jacobian time, never linearised —
    # and a held parameter the free ones could absorb is evidence a *converged*
    # report must not withhold, so it speaks on every branch, abstention
    # included.
    report.identifiability = assess_identifiability(result)
    if model is None or values is None:
        return report
    # The moment arm (WP-1327) is computed **above** the Layer-1 gate, because
    # it is axis-free in the strong sense: every number in a
    # :class:`~rietx.report.schemas.MomentEvidence` row — the modulus, its esd,
    # the crystal-axis components, the form-factor approximation, the free and
    # unmeasured directions — is a function of the moment DOFs, the cell and
    # the magnetic operator list, and not one of them is a function of the
    # abscissa.  No field of the row names an angle.  It needs no regions, no
    # regression template and no analytic derivative bases, so it speaks
    # wherever Layer 1 abstains: a moment is the *deliverable* of a magnetic
    # refinement rather than a diagnostic that something is wrong, and a fit
    # that measured one and then declined to print it would be the silent drop
    # this whole arm is written against.  ``held`` is the stage's own hold
    # list, so "unmeasured" here is the refinement's answer rather than a
    # second opinion about it.
    report.magnetic = analyse_moments(
        model, values, structure, held=held,
        held_reach=(result.stages[-1].held_reach if result.stages else None),
        # the esds the fit measured, copied rather than recomputed (WP-1076:
        # one writer per number) — ``supported`` is a ratio against them
        esd={p.path: p.stderr for p in result.parameters
             if p.stderr is not None},
        # Q5: the fit's own worst-|rho| list, the one place the covariance
        # survives past fit time — folds a powder-degenerate moment pair into
        # one quadrature number instead of two independently-quoted moduli.
        correlations=(result.identifiability.top_correlations
                     if result.identifiability is not None else None),
        # #599: which sites the last stage held as a flat combination, and
        # turned, read off its own record — the note is a projection of
        # that, never a fresh probe (review of #624, item 2)
        flat_axes=(result.stages[-1].moment_flat_axes if result.stages
                   else None),
        turned=(result.stages[-1].moment_turned if result.stages else None),
        # #1576 Q6: the sites whose stationary-angle round the flat-rotation
        # guard flagged, read off the same record
        conditional=flat_rotation_fired(result.stages[-1] if result.stages
                                        else None),
        # the pair fold (WP-2230) and a mixed-occupancy position's moment
        # (#1692) both take their esd from the answer's own covariance
        covariance=covariance,
        # the #1725 build (#1725): a co-sited verdict reads its zero-moment refit
        nulls=position_nulls)
    if result.axis == "tof":
        # **Layer 1 and Layer 2 do not run on a flight-time fit, and the
        # report says so rather than returning an empty action list.**  Two
        # independent reasons, each fatal on its own, and none of them is that
        # the physics is missing:
        #
        # * Layer 1 attributes a region's misfit against six regression
        #   *templates in 2θ* (``layer1.py``'s ``theta = radians(two_theta/2)``
        #   and the sinθ/tanθ/cosθ shapes built from it).  A flight time has no
        #   such expansion — the flight-time forms of those aberrations are
        #   different functions, not the same ones read on another axis.
        # * It builds them from ``model.derivative_bases``, which a bank
        #   refuses by name: its Jacobian is finite-difference.
        #
        # Layer 0's regions are in ``tof_regions``, in µs, which neither of
        # those can read (#1978).
        #
        # Layer 2's actions are projections of Layer 1's evidence, so they go
        # with it; ``POSITION_TEMPLATES`` would raise on this arm's
        # ``geometry_kind`` in any case, which is that table's own guard
        # working exactly as it was built to.  The texture and strain sections are Layer-1-adjacent
        # and equally 2θ-shaped, and ``compile_tof_model`` refuses a declared
        # texture or Stephens block outright, so there is nothing for them to
        # find either.
        # A summary can already end in a full stop (a density bank with a
        # correlated pair does), and "; " after one printed "independent.;
        # Layer 1" (#1548 round 5, item 3): a sentence then gets a sentence.
        clause = "Layer 1 and Layer 2 are " + TOF_NOT_EVALUATED
        base = report.summary.rstrip()
        report.summary = base + (" " + clause + "." if base.endswith(".")
                                 else "; " + clause)
        return report

    misfit, shapes = _reading_models(model, structure, instrument)
    nominal_axial = _nominal_axial(shapes, structure, instrument, values)
    # ``model`` is evaluated up to four times at these values, below and in
    # the Le Bail gap: its profiles are drawn for the first and kept
    with _holding_planes(model):
        attributions = attribute_regions(misfit, values, report.regions,
                                         shapes=shapes, axial_bases=nominal_axial)
        report.attribution = attributions
        # March-Dollase texture and Stephens anisotropic strain are computed
        # before the maturity gate: an uncorrected intensity or width
        # *direction* is a common *cause* of an immature fit, so these must
        # still speak when the rest of Layer 1 abstains.  The two share one
        # drawing where they read one model
        shared = shapes is model and not rung
        drawn = drawn_phases(shapes, values, heights_only=not shared)
        report.texture = analyse_texture(shapes, values, drawn=drawn)
        if not rung:
            report.strain = analyse_strain(
                model, values, instrument_y_refined=instrument_y_refined,
                drawn=drawn if shared else None)
        # The Le Bail gap is measured, never linearised, so it too speaks on
        # both branches (None outside Rietveld mode — absent for cause).
        report.lebail_gap = lebail_gap(model, values,
                                       rwp_rietveld=result.statistics.rwp)
    # phases carrying the spherical-harmonics texture (WP-1960), whose
    # remedy for a leftover single-axis signature is the order, never a
    # March-Dollase block the schema would refuse beside it
    harmonic = frozenset(ip for ip, cp in enumerate(model.phases)
                         if cp.tex_basis is not None)
    if not rung:
        # The satellite arm (WP-1326) is computed here, on the same terms and
        # for the same reason as texture and strain: intensity the model puts
        # nowhere is a *cause* of an immature fit, so the arm must still speak
        # when the rest of Layer 1 abstains — and "might this be magnetic?" is
        # precisely the question a reader asks of a neutron pattern with
        # unindexed low-angle peaks.  It is model-free in the same sense they
        # are: positions only.
        sat_ticks = np.asarray([t for positions in result.ticks.values()
                                for t in positions], dtype=np.float64)
        # every positive residual peak by height alone, not Layer 0's list: the
        # arm sorts them itself so one radius decides both the tick test and the
        # satellite test (``report/satellites.py``'s docstring has the measurement)
        tt_res = require_two_theta_grid(result, "build_report()")
        resid = _resid_norm(result)
        peak_idx = residual_peak_indices(resid, min_peak_sigma=min_peak_sigma)
        report.satellites = analyse_satellites(
            model, values, residual_two_theta=tt_res[peak_idx], ticks=sat_ticks,
            structure=structure, residual_height_over_sigma=resid[peak_idx])

    def veto(actions):
        """The strategy veto, on the models' own rows where they are here."""
        if structure is None or instrument is None:
            return apply_strategy_veto(actions, plan, free_paths=free_paths,
                                       geometry=model.geometry_kind)
        from ..params.vector import ParameterTable

        return _veto_by_rows(actions, plan, ParameterTable(structure, instrument),
                             free_paths=free_paths, held=held or (),
                             ahead=rung or free_paths is None)

    reason = maturity_gate(result.statistics.rwp, attributions)
    if reason is not None:
        # Abstain from *parameter-level* statements: keep the per-region
        # evidence, publish no trends.  The texture suggestion rests on no
        # linearisation, so it still stands, and the veto still applies to it.
        kind = ("immature" if result.statistics.rwp > MATURITY_MAX_RWP
                else "unreadable")
        report.abstained_reason = reason
        report.abstained_kind = kind
        actions = texture_actions(report.texture, harmonic_phases=harmonic)
        if plan is not None or free_paths is not None:
            actions = veto(actions)
        report.suggested_actions = _stamped(actions)
        report.summary += f"\nLayer 1 abstained ({kind}). {reason}"
        return report

    report.layer1_available = True
    report.trends = analyse_trends(
        attributions, model.wavelength, model.geometry_kind,
        scale_free=any(fnmatchcase(p, "phases.*.scale") for p in free_paths or ()))
    # The size/strain separability caveat, carried **beside the number**
    # (WP-1131): over a narrow 2θ range 1/cosθ and tanθ are collinear, and a
    # domain size quoted without saying so is the confident wrong singleton
    # this report exists to refuse.  Read off the width trend's own verdict
    # rather than recomputed — one statistic, two readers.
    _attach_separability(report)
    actions = suggest_actions(attributions, report.trends,
                              rwp=result.statistics.rwp,
                              geometry=model.geometry_kind,
                              wavelength=_main_line_wavelength(model, values),
                              axial_off=nominal_axial is not None,
                              capillary_offsets_held=(
                                  model.geometry_kind == "debye_scherrer"
                                  and not model.radius_mm),
                              widths_at_floor=_widths_at_floor(structure, values),
                              fixed_by_mode=_fixed_by_mode(structure, model.mode))
    predicted = estimate_delta_chi2(result, attributions)
    for action in actions:
        action.expected_delta_chi2 = predicted
    # texture and background actions join after the Δχ² stamp: their evidence
    # is per-reflection or whole-pattern, not the gated region attribution the
    # estimate covers
    actions += texture_actions(report.texture, harmonic_phases=harmonic)
    if plan is not None or free_paths is not None:
        actions = veto(actions)
    report.suggested_actions = _stamped(actions)

    n_active = sum(1 for a in actions if a.active)
    report.summary += (f"\nLayer 1 read {len([a for a in attributions if a.gates_passed])}"
                       f" of {len(attributions)} regions.\n"
                       f"{n_active} suggestion(s) are active.")
    return report
