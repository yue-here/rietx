"""Schemas for a sequential (in-situ / parametric) refinement series.

A series is N separate refinements, ordered, each warm-started from its
predecessor — not one joint residual (that is the joint path,
``rietx.joint``).  What the user wants back is therefore not N unrelated
results but a **trajectory**: a(T), Biso(t), the weight fractions against the
series coordinate, with esds, and with the per-pattern status of the fit that
produced each point.

Following the history DAG's rule (see :mod:`rietx.schemas.history`), a
:class:`SeriesResult` stores **summaries, not curves**.  Nine 7251-point
patterns' worth of ``y_obs``/``y_calc``/``y_background``/``sigma`` is ~2 MB of
JSON that is already on disk as the input files; the refined values, their
esds, the agreement indices and the diagnostics are what a series is *for*, and
they are a few kB.  The full :class:`~rietx.schemas.results.RefinementResult`
of each pattern stays reachable in memory on the
:class:`~rietx.sequential.SequentialRefinement` that produced it.
"""

from __future__ import annotations

import math
import re
import warnings
from collections import Counter
from pathlib import Path
from typing import ClassVar, Literal

from pydantic import Field, model_validator

from .. import _atom_paths
from .._atom_paths import SEGMENT
from .._nearmiss import check_choice, did_you_mean
from .._norow import HOLD_CODES, no_such_name
from ..report.schemas import MomentEvidence
from .common import Base, Diagnostic, Mode, Provenance
from .results import (
    DELIVERABLES,
    AbsorptionCorrection,
    LowAngleResidual,
    OverlapGroup,
    PhaseAgreement,
    PhaseMicrostructure,
    QuantitativePhaseAnalysis,
    RefinedParameter,
    RefinementResult,
    RestraintReport,
    Statistics,
    _background_alone,
    _diagnostic_lines,
    _parametric_lines,
)


def _pattern_name(index: int, label: str) -> str:
    """The name a series diagnostic gives one pattern in its ``where``.

    The pattern's label, or its index where it has none.  Every series fence
    names its pattern this way, and a reader of ``where`` (the GUI's trace)
    finds the pattern by it, so :class:`SeriesResult` refuses two patterns
    under one name rather than leave that reader to pick one.
    """
    return label or str(index)


def _rejected(fit) -> bool:
    """Whether ``fit`` is a fit the chain reads no value from (WP-2003, C2 q5).

    ``fit`` is anything with ``status`` and ``diagnostics``: a
    :class:`~rietx.schemas.results.RefinementResult` while the ladder is asking
    about its best attempt so far, a :class:`SeriesEntry` everywhere after,
    whose diagnostics are the kept result's copied whole, so a series reloaded
    from JSON derives the same answer as the run that wrote it.  ``True`` is
    two facts, either of them: the solver ``"diverged"``, or a diagnostic
    carries level ``"error"``.  The second is how the package already reads an
    error-level code, "do not read the values, for any purpose"
    (``docs/milestones/generality.md`` § Attention is a cost, clause 2;
    :attr:`~rietx.schemas.results.RefinementResult.usable` is ``False``
    there), and warm-starting a successor reads them: on the path guide's
    jumped ramp (``examples/guides/path.py``) the 800 K pattern kept a
    ``converged`` warm fit at Rwp 0.917 under ``MODEL_FAR_FROM_DATA`` once the
    Rwp fence had gone (C1), and seeded the 900 K pattern into the same
    collapse.
    Settled by Claude 2026-10-26 and ruled by the maintainer 2026-11-03: the
    ladder climbs past such an attempt, and one still rejected after its last
    rung is quarantined, by this one test in both places.  Any ``error``-level
    code a later change adds becomes a ladder and a quarantine trigger the
    day it lands.  That collapse no longer carries a code (WP-2005): the chain
    retries it and steps over it through :func:`_passed_over`, and calls it
    neither rejected nor failed, as the maintainer approved 2026-12-24.

    An expression over the level, never a list of codes, for ``usable``'s
    reason: an error-level code written later counts the day it lands.  It is
    not ``not usable``: ``"max_iter"`` is left out, since an attempt the
    *plan's* own budget stopped can be the closing stage's last iterations at
    a good answer (C2 question 3), and a first rung a caller's WP-1127 bound
    cut short escalates at its own site in ``SequentialRefinement._chain``.
    """
    return (fit.status == "diverged"
            or any(d.level == "error" for d in fit.diagnostics))


class TorsionAngle(Base):
    """One declared torsion's angle on one pattern of a series (WP-1811).

    A row of :attr:`BodyOrientation.torsions`.  The torsion's twist
    (``…torsions.t.twist``) is an increment a commit composes into the
    record ``BodyTorsion.angle`` and zeroes, so its row reads 0.0 on every
    pattern; this is the record.

    Attributes
    ----------
    name
        The torsion's name, as the body declares it.
    angle
        The angle in degrees from the template. It stays continuous along the chain, so
        a torsion turning through 180° reads 179, 181.
    stderr
        The angle's esd in degrees. ``None`` where the last stage did not refine it.
    """

    name: str
    #: degrees from the template, kept **continuous along the chain**: each
    #: pattern's angle is the previous accepted pattern's plus their
    #: difference taken into (−180, 180], so a torsion turning through ±180°
    #: reads 179, 181 rather than 179, −179 (the moment angles' rule, #604).
    #: The first accepted pattern keeps the record's (−180, 180].
    angle: float
    #: the esd (degrees) of the twist the last stage refined, which is the
    #: angle's; ``None`` where the last stage did not free it
    stderr: float | None = None


class BodyOrientation(Base):
    """One rigid body's orientation on one pattern of a series (WP-1811).

    A row of :attr:`SeriesEntry.bodies`, written by
    ``SequentialRefinement._chain`` from the kept fit and completed along the
    chain by ``sequential._orient_along``.  The body's rotation DOFs
    (``…rotation.k``) are increments a commit zeroes, so their rows read 0.0
    on every pattern, and the orientation itself is the body's record
    ``RigidBody.orientation``.  This carries it, with what a reader needs to
    use it across patterns.

    Attributes
    ----------
    path
        The body's dot-path, ``phases.i.rigid_bodies.b``, in the series numbering.
    name
        The body's name.
    quaternion
        The orientation as a unit quaternion (w, x, y, z). Its sign follows the previous
        accepted pattern's, so compare two orientations by ``turn``: q and −q are one.
    covariance
        The 3 × 3 covariance, in rad², of a small turn applied on the left, in the
        Cartesian frame. ``None`` where the last stage measured no rotation.
    reference
        The ``index`` of the pattern the turn is measured from, the first accepted one
        that measured the orientation. ``None`` where no accepted pattern refined it.
    turn
        The smallest angle from the reference's orientation, in degrees and unsigned; for
        a linear body, the angle between the two lines. 0 on the reference. ``None``
        where this pattern measured no orientation.
    turn_esd
        The turn's esd in degrees, from both patterns' covariances. ``None`` on the
        reference, and where either covariance is ``None``.
    torsions
        One :class:`TorsionAngle` per torsion the body declares, in its order. Empty for a
        body with none.
    """

    #: the body's dot-path, ``phases.i.rigid_bodies.b``, in the series
    #: numbering
    path: str
    #: ``RigidBody.name``
    name: str
    #: the orientation as a unit quaternion (w, x, y, z), Hamilton's
    #: convention as ``crystallography.rotation`` keeps it, with its sign
    #: chosen **continuous along the chain**: q · q_prev ≥ 0 against the
    #: previous accepted pattern in series order, the first accepted pattern
    #: keeping the stored canonical sign (w ≥ 0).  q and −q are one rotation,
    #: and the stored form flips every component of a body turning through
    #: w = 0 (a dot of −0.9997 between neighbours 3° apart, WP-1811's rerun).
    quaternion: tuple[float, float, float, float]
    #: the covariance (rad², Cartesian frame) of a turn δω applied on the
    #: left, Exp(δω)·R, the chart the body refines in, read off the last
    #: stage's covariance after the commit re-charted it (WP-1805): for a body
    #: not linear and on no special position the 3 × 3 block of its
    #: ``…rotation.k`` rows, whose esds are its diagonal.  A held turn
    #: direction contributes zero, as every esd is conditional on what was
    #: held.  ``None`` where the last stage freed no rotation DOF or measured
    #: none to a finite esd.
    covariance: list[list[float]] | None = None
    #: the :attr:`SeriesEntry.index` the turn is measured from: the first
    #: accepted pattern of this chain in series order whose
    #: :attr:`covariance` is not ``None`` (a quarantined pattern is never
    #: one).  Where the chain has no such pattern, the first accepted one with
    #: a stage that freed the rotation: an earlier stage refined it and the
    #: last held it.  ``None`` where no accepted pattern refined the rotation
    #: (a Pawley or a scale-only series), or the chain accepted none.
    reference: int | None = None
    #: the angle (degrees) of the smallest rotation taking the reference
    #: pattern's orientation to this one, |Log(R·R_refᵀ)|: unsigned, and with
    #: no axis, so a body that turns out and back reads a rise and a fall.  For a linear body
    #: the angle between the two lines, since a turn about its own line moves
    #: no atom.  0.0 on the reference.  ``None`` where :attr:`reference` is,
    #: and where this pattern did not measure an orientation as its reference
    #: did (its phase is absent, say): the quaternion is then the start
    #: model's or a neighbour's, carried, and no evidence that the body stood
    #: still.
    turn: float | None = None
    #: its esd (degrees): √(uᵀΣu + uᵀΣ_ref u), u the turn's unit axis and Σ,
    #: Σ_ref the two patterns' :attr:`covariance` (two fits of two patterns,
    #: independent).  First order and the same in any chart, since u is fixed
    #: by the left Jacobian of Exp at the turn (Solà et al. 2018, eq. 145) and
    #: by its transpose, the right one (eq. 147).
    #: ``None`` on the reference, whose turn is 0 by definition, and where
    #: either covariance is ``None``.
    turn_esd: float | None = None
    #: each declared torsion's angle, in ``RigidBody.torsions`` order
    torsions: list[TorsionAngle] = Field(default_factory=list)


def _passed_over(fit) -> bool:
    """Whether the chain carries nothing on from ``fit`` (WP-2005).

    A rejected fit (:func:`_rejected`), or one whose phases explain nothing of
    the pattern: its Rwp is no better than the background alone reaches
    (:func:`~rietx.report.layer2._beats_background`).  The second is a fact
    about the pattern and no failure.  A blank frame, a beam dump or a phase
    that has gone all read so, under a right model.  A start the cell of which
    has moved too far reads so too, and that one another start can rescue.  So
    the ladder climbs past either, and one the last rung leaves there seeds no
    successor and joins no median, since it holds no measured cell to start
    from.  Carried on instead, it lost 3 to 7 of 260 frames measured
    (docs/wp/2005-refine-py-codes-and-literals.md).

    ``fit`` is a :class:`~rietx.schemas.results.RefinementResult` while the
    chain runs.  A :class:`SeriesEntry` answers from :attr:`SeriesEntry.carried`,
    what the chain did, or from :func:`_rejected` in a document written before
    that field.
    """
    if _rejected(fit):
        return True
    if isinstance(fit, SeriesEntry):
        return fit.carried is False
    from ..report.layer2 import _beats_background

    return not _beats_background(fit)


class SeriesEntry(Base):
    """One pattern's place in the series: what was fitted and how it went.

    ``n_iterations`` lives here, per pattern — a series has no single pooled
    figure, so it is not on :class:`~rietx.schemas.results.Statistics` even
    though ``statistics`` below is one.
    """

    index: int
    label: str = ""
    #: The series coordinate — temperature, time, pressure, composition.
    #: ``None`` when the caller gave none, in which case ``index`` is the axis.
    x: float | None = None

    status: Literal["converged", "max_iter", "diverged"] = "converged"
    statistics: Statistics | None = None
    parameters: list[RefinedParameter] = Field(default_factory=list)
    qpa: QuantitativePhaseAnalysis | None = None
    #: Per-phase Bragg agreement, copied from each pattern's
    #: :attr:`~rietx.schemas.results.RefinementResult.phase_agreement` by
    #: :func:`rietx.sequential._entry_from_result` (the writer — WP-1076's rule).
    #:
    #: Carried because the signal existed on every underlying result and was
    #: dropped at the series boundary, and because a series is where a per-phase
    #: index is worth *iterating*: one pattern's R_B is a value, sixty are a
    #: trajectory, and a trajectory is a shape a single number cannot be read as.
    #:
    #: **It is not the answer to "is this phase real".**  Neither index is
    #: weighted, and I(obs) is the observed pattern partitioned in proportion to
    #: I(calc) — so a phase whose reflections sit under a stronger phase's peaks
    #: receives the intensity it predicted and scores well for having predicted
    #: it.  The bias is in the definition, not in the fit, and in-repo the
    #: arithmetic runs the *other* way to intuition: 11-BM NAC's 1.34 wt% CaF₂
    #: impurity scores R_B 0.377 against the major phase's 0.048, the whole
    #: misfit sitting in four reflections under strong NAC peaks (WP-1069).  A
    #: *low* R_B on a trace phase is therefore as consistent with a fully
    #: overlapped, self-fulfilling partition as with a real phase, and nothing
    #: here separates the two.
    #: :func:`~rietx.optimize.statistics.structure_r_factors` holds the
    #: definitions and the warning.
    #:
    #: The nearer measurement is ``PHASE_UNCONSTRAINED`` — the phase scale's
    #: significance, its value over its esd against counting noise (WP-1523),
    #: reaching an entry through :attr:`diagnostics` and aggregating over the
    #: chain on :attr:`SeriesResult.code_counts`.  It answers "is this phase
    #: real" only while no other phase in the model can produce the same
    #: intensity: with a parent and its subgroup both refined on a one-phase
    #: synthetic Cu pattern, it read low on whichever of the two the start
    #: left weaker, the real parent in two seeds of three, at one Rwp
    #: (issue #219, re-measured after WP-1523).
    #: R_B belongs beside it and
    #: beside the weight with its esd, never in front of either.
    #:
    #: Empty outside Rietveld mode, for the reason it is empty on
    #: ``RefinementResult`` there — in Le Bail the partition *is* the fit and in
    #: Pawley the intensities are parameters, so I(obs) would be compared against
    #: itself.
    phase_agreement: list[PhaseAgreement] = Field(default_factory=list)
    #: The moment arm (WP-1327) for **this pattern**, one row per magnetic
    #: site, written by :meth:`rietx.sequential.SequentialRefinement._chain`
    #: (through ``_moment_evidence``) from the same
    #: :func:`rietx.report.magnetic.analyse_moments` every single-pattern
    #: report uses — never a second reading of it (WP-1076).
    #:
    #: **It is here because a series without it is a trap** (WP-1329).  A
    #: sequential magnetic refinement warm-starts the moment like any other
    #: parameter and hands back a signed ``phases.i.atoms.j.moment.dof0`` row
    #: in :attr:`parameters`; every piece of evidence that stops that number
    #: being misread — ``supported``, the esd the ratio is taken against, the
    #: direction the powder average could not determine, the dipole
    #: approximation in force — lived only on ``Refinement.report().magnetic``,
    #: which a series never built.  A chain of converged fits then hands back
    #: one ``dof0`` value per pattern and no way to tell a supported moment
    #: from an unsupported one, so "|m| against T" plotted from ``dof0`` draws
    #: an unsupported moment as a small one.  That is the whole reason the
    #: field exists.
    #:
    #: Empty for the three reasons ``FitReport.magnetic`` is empty — no phase
    #: declares a moment, no compiled model reached the writer, or the
    #: pattern carries no magnetic term at all — and never "no moment was
    #: found".
    magnetic: list[MomentEvidence] = Field(default_factory=list)
    #: Each rigid body's orientation on **this pattern** (WP-1811), one
    #: :class:`BodyOrientation` per body in ``Phase.rigid_bodies`` order,
    #: phase by phase: the quaternion kept continuous along the chain, the
    #: turn from the chain's first accepted pattern to measure it, and each
    #: torsion's angle.  The body's ``…rotation.k`` and ``…twist`` rows in
    #: :attr:`parameters` are increments a commit zeroes and read 0.0 here,
    #: so this is where the orientation along a series is read.  Empty on a
    #: structure with no body, and in a document written before the field.
    bodies: list[BodyOrientation] = Field(default_factory=list)
    #: Eight records copied from this pattern's own
    #: :class:`~rietx.schemas.results.RefinementResult` by
    #: :func:`rietx.sequential._entry_from_result` (WP-2005).  Each holds the
    #: number a removed warning used to restate, so without them
    #: :func:`~rietx.refine_sequential` returned a series that could not say a
    #: restraint was strained (``restraints.rows[*].deviation_over_sigma``).
    #: Empty for the reasons the result's own field is.
    restraints: RestraintReport | None = None
    absorption: AbsorptionCorrection | None = None
    microstructure: list[PhaseMicrostructure] = Field(default_factory=list)
    air_scatter_chi2_share: float | None = None
    roughness_intensity_decrease: float | None = None
    hump_width_ratios: dict[str, float | None] | None = None
    low_angle_residual: LowAngleResidual | None = None
    overlap_groups: list[OverlapGroup] | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)

    #: Total residual evaluations over **every attempt** on this pattern,
    #: every rung of the escalation ladder included.  The headline warm-start
    #: number: it is what a warm start actually buys, and it is measured rather
    #: than assumed (see WP-0505's acceptance).
    n_iterations: int = 0
    #: True when the warm start was rejected and this pattern was refitted from
    #: the initial models (see ``SEQUENTIAL_RESEED``) — equivalently, when the
    #: ladder ran and ``rung`` came back ``"cold"``.  A reseeded point is
    #: still a good fit — but it is *not* evidence that the trajectory is
    #: continuous there, because its starting point did not come from its
    #: neighbour.  The middle rung does **not** set it: ``"warm_staged"`` is
    #: still a warm start, so the chain is unbroken there.
    reseeded: bool = False
    #: Rwp the **first** (warm) attempt reached, set whenever the ladder
    #: escalated at all.  With ``reseeded`` it says how the escalation ended:
    #: both set means a cold restart rescued the pattern, ``rwp_warm`` alone
    #: means the ladder escalated but a warm attempt was still the best of the
    #: ones tried — worth seeing, since it marks a pattern the series found
    #: hard for a reason no restart could fix.  ``None`` when that first
    #: attempt raised rather than returned: it reached no Rwp, and
    #: :attr:`rungs_raised` says what it raised.
    rwp_warm: float | None = None
    #: Which attempt produced the values on this entry (WP-1051).  The chain
    #: escalates only on failure: ``"warm"`` is the collapsed warm refit
    #: (the default's first rung), ``"warm_staged"`` the full staged plan
    #: from the warm state, ``"cold"`` the full staged plan from the initial
    #: models.  The **first** pattern of a chain is always ``"cold"`` — it has
    #: no predecessor to warm from — which is why this field says where the
    #: numbers came from while ``reseeded`` says whether the chain was *broken*
    #: here; those are different questions and only the second one has a fence.
    rung: Literal["warm", "warm_staged", "cold"] = "warm"
    #: Every rung attempted on this pattern, in ladder order: one entry for a
    #: pattern that fitted first time, up to three when the ladder ran to the
    #: end.  It is what makes the escalation auditable — ``rung`` alone cannot
    #: say whether the winning attempt was the only one, and the cost in
    #: ``n_iterations`` is the sum over exactly these less the ones in
    #: :attr:`rungs_raised`, which report no count to charge.
    rungs_tried: list[str] = Field(default_factory=list)
    #: The rungs of :attr:`rungs_tried` whose fit **raised** rather than
    #: returned, each with ``repr(exc)`` (WP-1333).  A raised rung is a rung
    #: that lost, and the ladder escalates past it exactly as past a diverged
    #: one, so an entry exists only because a later rung returned; a pattern
    #: on which every rung raised has no entry and is a
    #: :class:`SeriesFailure` instead.  The case that made this a ladder
    #: member rather than a failure is issue #224: a neighbour that converged
    #: with a runaway cell hands it to every warm rung, the enumerator
    #: refuses it at compile, and only the cold rung escapes.  Written by
    #: ``SequentialRefinement._chain``; empty — which is true — wherever no
    #: rung raised.
    rungs_raised: dict[str, str] = Field(default_factory=dict)
    #: The kept attempt's Rwp over the median Rwp of the patterns accepted
    #: before it **in walk order** (WP-2003, batch C1), quarantined patterns
    #: never joining that median.  A record with no threshold: the package
    #: escalates on no Rwp comparison by default, and a caller's own
    #: ``reseed_factor`` is a fence on exactly this ratio.  Two readings keep
    #: it from being a verdict.  The first patterns walked are compared
    #: against a median of one or two values, so an early high ratio can be
    #: its neighbour's low Rwp rather than its own high one.  And Rwp tracks
    #: Rexp, so a ratio above 1 can be falling counts under a right model;
    #: :attr:`statistics`' GoF and Rexp against the neighbours' tell them
    #: apart (WP-1469).  ``None`` for the first pattern walked, while nothing
    #: had been accepted, and in a document written before the field.
    #: Written by ``SequentialRefinement._chain``.
    rwp_over_median: float | None = None
    #: The **first** warm attempt's GoF over the GoF of the pattern its warm
    #: start came from (:attr:`seeded_from`), WP-2080: a record, and no
    #: trigger.  Nothing retries a pattern on it (the maintainer's ruling of
    #: 2026-11-16); a high value is a reason to rerun with ``staged=True``.
    #: GoF and not Rwp because it divides the misfit by the pattern's own noise:
    #: issue #1214's first rung sat under the Rwp fence at 2.01 times its seed's
    #: GoF, with a minor phase's ``c`` 0.34 Å off.  Recorded under
    #: ``staged=True`` and ``reseed=False`` too.  ``None`` where there was no
    #: warm start, where the first attempt raised, and in a document written
    #: before the field.  Written by ``SequentialRefinement._chain``.
    warm_gof_over_seed: float | None = None
    #: The series index of the pattern whose fitted state seeded this
    #: pattern's warm rungs (WP-2003): the last pattern accepted before it in
    #: the walk.  That is not the pattern walked just before it when that one
    #: was quarantined (WP-1051) or, under ``on_error="carry"``, raised on
    #: every rung, and this field is the only place the substitution is
    #: recorded.  It says where the warm rungs started whichever rung was
    #: kept; :attr:`rung` and :attr:`reseeded` say whether that start produced
    #: the values.  ``None`` where no warm start existed — the first pattern
    #: walked, the first after an ``on_error="skip"`` failure — and in a
    #: document written before the field.  Written by
    #: ``SequentialRefinement._chain``.
    seeded_from: int | None = None
    #: Whether the chain carried this pattern on: its fit may seed the next
    #: pattern, and its Rwp joins the median :attr:`rwp_over_median` reads
    #: (WP-2005).  ``False`` says the chain stepped over it, for one of two
    #: reasons.  The fit was rejected, which ``SEQUENTIAL_UNRECOVERED`` names.
    #: Or no attempt fitted better than the background alone, by Hamilton's
    #: test at the effective count: a blank frame, or a start too far off, and
    #: ``Statistics.rwp`` beside ``Statistics.rwp_without_phases`` shows it.
    #: That second one is a record and no finding.  A pattern stepped over
    #: also has no row in ``SeriesResult.steps`` and no weight in
    #: ``moved_paths``.  ``None`` in a document written before the field.
    #: Written by ``SequentialRefinement._chain``.
    carried: bool | None = None
    #: The moment modulus paths floored before **the kept attempt** started
    #: (WP-1329's hold along the series): a modulus the pattern it was
    #: warm-started from did not support, scaled to ``MOMENT_FLOOR_MU_B`` with
    #: its direction kept.  Empty when the kept attempt started cold, since a
    #: cold rung starts from the initial models and never saw the floor
    #: (WP-2003, X7), on every chain without a moment, and in a document
    #: written before the field.  A modulus that a narrow ``carry``, a hook or
    #: a tie started elsewhere is left out.  ``SEQUENTIAL_MOMENT_HOLD`` reads
    #: it.  Written by ``SequentialRefinement._chain``.
    floored: list[str] = Field(default_factory=list)
    #: Every path the caller held on this pattern's kept fit
    #: (``Refinement.hold``, through ``constrain``), with the value it was
    #: held at, keyed in the series numbering (WP-2081).  A held parameter
    #: is in no :attr:`parameters` row, so this is where its value along the
    #: series is read.  Every rung holds the last accepted pattern's value,
    #: the cold one included (series rule 6), so a value that differs from
    #: its neighbours' was set for this pattern by a hook, or held here and
    #: free on the pattern before.  A site DOF is left out, being a step from
    #: where the fit began.  ``None`` where nothing was held, and in a
    #: document written before the field.  Written by
    #: ``SequentialRefinement._chain`` through ``sequential._held_values``.
    held_values: dict[str, float] | None = None
    #: How far this pattern's data would move each held path if it were
    #: freed, in esds (WP-2336), keyed by held path in the series numbering
    #: as :attr:`held_values` is, site DOFs included (a shift needs no
    #: anchor).  One
    #: Gauss-Newton step from the kept answer, every free parameter refitted
    #: with it, over the esd the freed fit would quote: the shift/esd of that
    #: fit's first cycle (McCusker et al. 1999 §7), and the signed square root
    #: of Rao's (1948) score statistic over χ²_red.  Signed, so a calibration
    #: that drifts reads as a trend along the series.  Each path is scored
    #: alone, the other held paths still held.  The esd of every free
    #: parameter on this pattern is conditional on the held values, and this
    #: says whether the data agree with them.  Under a right held value it
    #: scatters about zero by about √χ²_red (more on serially correlated
    #: residuals); far beyond that with one sign on every pattern, the data
    #: want it moved, through a calibration that no longer fits or a misfit
    #: elsewhere the held column can imitate.  No threshold and no code (series rule 5).  ``None``
    #: where nothing was held and in a document written before the field; a
    #: path maps to ``None`` where a freed fit could not move it (locked,
    #: tied, force-fixed by the mode), where it has no gradient or only its
    #: column's own error stands outside the free set, or where the probe raised.
    #: Written by
    #: ``SequentialRefinement._chain`` through
    #: ``Refinement._held_shift_over_esd``.
    held_shift_over_esd: dict[str, float | None] | None = None
    #: Each tie and restraint this pattern's kept fit ran without, because
    #: ``prepare`` or ``constrain`` took away what it named, in the words of the
    #: Python warning that says so (WP-2439): ``"the tie
    #: instrument.background.c3 = 1·instrument.background.c1"``.  A tie is named
    #: as declared.  A tie whose target symmetry fixes or ties on this pattern
    #: is here too, a coordinate on a special position among them.  One the
    #: caller's own ``constrain`` took off with ``untie`` is not here.  Empty
    #: where none was dropped; ``None`` in a document written before the field.
    #: Written by ``SequentialRefinement._chain``.
    ties_and_restraints_dropped: list[str] | None = None
    #: This pattern's own dot-path for each path of the entry that the series
    #: numbering names differently, keyed by the series path (WP-1991).  Every
    #: path of the entry reads the series numbering
    #: (:attr:`SeriesResult.phase_names`), which is the pattern's own unless a
    #: ``prepare`` hook added or removed a phase, or moved a rigid body; this
    #: is how to find the parameter in that pattern's model.  ``{}`` where the
    #: two numberings agree.  ``None`` in a document written before the field,
    #: whose paths are the pattern's own: nothing recorded the names to
    #: translate them, so such a document opens as written.  Written by
    #: ``sequential._into_series_numbering``.
    pattern_paths: dict[str, str] | None = None

    #: Where this pattern's own history lives (one tree per pattern — a tree is
    #: pinned to one pattern by its data fingerprint).
    node_id: str | None = None
    tree_id: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_rwp_fence(cls, data: object) -> object:
        """Drop the ``rwp_fence`` key an entry written before WP-2003 carries.

        It held ``reseed_factor`` × the accepted median, the limit of a
        default fence that no longer exists, and the factor that scaled it is
        not on the entry, so nothing maps onto :attr:`rwp_over_median`: that
        entry opens with it ``None``, "not recorded", and its old diagnostics
        stay as written.  Without this the schema's ``extra="forbid"`` refuses
        every series saved before.
        """
        if isinstance(data, dict) and "rwp_fence" in data:
            data = {k: v for k, v in data.items() if k != "rwp_fence"}
        return data

    def value(self, path: str) -> float | None:
        """This pattern's value at the parameter dot-path ``path``, or
        ``None`` where its fit has no such row."""
        for p in self.parameters:
            if p.path == path:
                return p.value
        return None

    def stderr(self, path: str) -> float | None:
        """This pattern's esd at the parameter dot-path ``path``, or
        ``None`` where its fit has no such row."""
        for p in self.parameters:
            if p.path == path:
                return p.stderr
        return None

    def body(self, name: str | None = None) -> BodyOrientation | None:
        """This pattern's orientation row for body ``name``, or ``None``.

        ``name`` is the body's dot-path (``BodyOrientation.path``) or its
        ``RigidBody.name``; ``None`` takes the only body and refuses when
        there is more than one, for :meth:`moment`'s reason.  A name two
        phases' bodies share is refused too, its paths listed.
        """
        if name is None:
            if len(self.bodies) > 1:
                raise ValueError(
                    f"this entry carries {len(self.bodies)} rigid bodies "
                    f"({', '.join(b.name for b in self.bodies)}); name one by "
                    "its path or name")
            return self.bodies[0] if self.bodies else None
        found = [b for b in self.bodies if name in (b.path, b.name)]
        if len(found) > 1:
            raise ValueError(
                f"{len(found)} rigid bodies are named {name!r}; name one by its "
                f"path: {', '.join(b.path for b in found)}")
        return found[0] if found else None

    def moment(self, site: str | None = None) -> MomentEvidence | None:
        """This pattern's moment row for ``site``, or ``None``.

        ``site`` is the modulus dot-path (``MomentEvidence.path``) or the atom
        label; ``None`` takes the only row and refuses when there is more than
        one, because "the moment" is not a well-defined quantity on a structure
        with two magnetic sites and silently picking the first is how a
        two-sublattice answer gets quoted as a one-sublattice one.
        """
        if site is None:
            if len(self.magnetic) > 1:
                raise ValueError(
                    f"this entry carries {len(self.magnetic)} magnetic sites "
                    f"({', '.join(e.atom for e in self.magnetic)}); name one "
                    f"by its path or label")
            return self.magnetic[0] if self.magnetic else None
        for e in self.magnetic:
            if site in (e.path, e.atom):
                return e
        return None


class Trajectory(Base):
    """One parameter's path across the series, with its per-point esds.

    ``x`` is the series coordinate when one was given and the pattern index
    otherwise; ``x_label`` says which, so a plot axis is never mislabelled.
    ``value``/``stderr`` are aligned with it, and ``stderr`` entries are
    ``None`` wherever that pattern did not estimate one (a parameter that was
    not free in that fit, or a stage that returned no covariance).

    Attributes
    ----------
    path
        What the curve follows: a parameter's dot-path, or a name such as
        ``qpa.<phase>`` for a weight fraction and ``r_bragg.<phase>`` for an R
        factor.
    x
        Where each point sits along the series: the coordinate you gave, in your
        units, or the pattern's index.
    x_label
        What ``x`` is. ``index`` means the pattern's index.
    value
        The value at each point. A parameter is in its own unit, a weight fraction
        is a percentage, an R factor is a fraction and a moment is in µ_B. A pattern
        with no value has no point.
    stderr
        Each value's esd, in the unit of ``value``. ``None`` where that fit gave
        none, on every point of an R factor, and where the data do not support a
        moment.
    labels
        The label of each point's pattern.
    positions
        Where each point's pattern is in ``SeriesResult.entries``, from 0.
    phase
        The name of the phase the curve belongs to. ``None`` where it belongs to
        none, or where the series did not record its phase names.
    atom
        The label of the atom the curve belongs to. ``None`` where it belongs to
        none, or where the series did not record its atom labels.
    pattern_paths
        Each point's dot-path in its own pattern's model. It differs from ``path``
        where a phase or an atom has another number there. Empty for weight
        fractions and R factors.
    """

    path: str
    x: list[float] = Field(default_factory=list)
    x_label: str = "index"
    value: list[float] = Field(default_factory=list)
    stderr: list[float | None] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    #: Which entry of ``SeriesResult.entries`` each point came from, by
    #: **position** (WP-1310).  A trajectory skips the patterns a path is
    #: absent from, so it is a subsequence of the series and nothing else here
    #: says which one: ``x`` can repeat when a caller supplies a coordinate,
    #: and ``label`` defaults to ``""`` for every entry.  ``to_table`` needs
    #: the alignment to put a derived path in a row, and without it would have
    #: to re-resolve the path itself — which is the second resolver this field
    #: exists to remove.  Positional rather than ``SeriesEntry.index``, since
    #: the row being filled is a position.
    positions: list[int] = Field(default_factory=list)
    #: The phase and atom ``path`` follows, by name (WP-1991): a trajectory
    #: is keyed by phase name, atom label and parameter, and ``path`` is that
    #: key in the series numbering (:attr:`SeriesResult.phase_names`).
    #: ``None`` where the path is on no phase (or no atom), and in a series
    #: written before the numbering was recorded.  Filled by
    #: :meth:`SeriesResult.trajectory`, and ``phase`` by every trajectory of
    #: one phase (a weight fraction, an agreement index, a moment).
    phase: str | None = None
    atom: str | None = None
    #: Each point's dot-path in its own pattern's model, aligned with
    #: ``value``: ``path`` itself except where a ``prepare`` hook added or
    #: removed a phase ahead of this one (WP-1991).  Filled by
    #: :meth:`SeriesResult.trajectory` and :meth:`SeriesResult.magnetic_trajectory`;
    #: empty on the trajectories that are not of a dot-path
    #: (:meth:`SeriesResult.qpa_trajectory`,
    #: :meth:`SeriesResult.agreement_trajectory`).
    pattern_paths: list[str] = Field(default_factory=list)

    def __len__(self) -> int:
        return len(self.value)

    def __str__(self) -> str:
        """One row a point: its label, its x and its value with the esd
        (WP-1545). The generic tree printed the values and the esds as two
        separate lists, so a reader paired them by counting."""
        from .._display import table_text, trajectory_sections
        head, header, rows = trajectory_sections(self)
        return "\n".join([head, *table_text(header, rows, "  ")])

    def arrays(self):
        """``(x, value, stderr)`` as float arrays; missing esds become NaN."""
        import numpy as np

        return (np.asarray(self.x, dtype=float),
                np.asarray(self.value, dtype=float),
                np.asarray([np.nan if s is None else s for s in self.stderr],
                           dtype=float))


class QPATrajectory(Trajectory):
    """A phase's weight fraction across the series, with each point's basis.

    A :class:`Trajectory`, so it plots and exports through the same code, with
    the one column a fraction cannot do without: :attr:`unmeasured`, per
    point.  A pattern quotes no fraction for a phase with no reflection in its
    fitted range, or whose scale a stage held, and normalises the others over
    the phases seen (WP-1958).  So when a reflection crosses the range edge
    part-way through a series, the other phases' fractions change basis there:
    on a four-phase series whose middle two patterns lose iron's lines,
    corundum reads 71.55, 72.94, 72.94, 71.55 % with no change in the
    specimen.  ``PHASE_UNCONSTRAINED`` fires on each such pattern; this says
    it on the curve as well (#1103).

    Attributes
    ----------
    unmeasured
        For each point, the phases that pattern gave no fraction for. The point is
        then a fraction of the other phases alone, so do not compare it with a point
        whose list differs.
    support_sigma
        For each point, how many esds from zero the phase's scale is in that
        pattern. ``None`` where no fit measured it.
    conditional_on
        For each point, the phase's dot-paths that the last stage held or left on a
        limit, and its scale where that stage did not refine it. The fraction
        depends on their values. An empty list means there were none. ``None`` means
        nobody looked.
    unconstrained
        For each point, ``True`` where the pattern reported ``PHASE_UNCONSTRAINED``
        for this phase. Read ``conditional_on`` for the values the fraction then
        rests on.
    mole_fraction, mole_fraction_stderr
        For each point, the phase's mole fraction counted in unit cells, and its
        esd. Both are percentages. ``None`` where that pattern has none.
    mole_fraction_formula_unit, mole_fraction_formula_unit_stderr
        For each point, the phase's mole fraction counted in formula units, and its
        esd. Both are percentages. ``None`` where that pattern has none, for the
        reason its ``QuantitativePhaseAnalysis.formula_unit_withheld`` gives.
    weight_fraction_calibration_stderr
        For each point, the part of the weight fraction's esd that comes from
        calibrated cell masses, as a percentage. ``stderr`` leaves it out. It shifts
        the whole curve and adds no scatter. ``None`` for the reasons
        ``PhaseQuantity`` gives.
    cell_mass_calibration
        For each point, the record of the calibration that gave the phase's cell
        mass. ``None`` where the mass comes from the atoms.
    element_counts
        For each point, the number of atoms of each element in the unit cell, at
        that pattern's refined occupancies. Empty for a calibrated phase, which has
        no atoms to count. ``None`` where the pattern did not record it.
    """

    #: per point, the phases that pattern quoted no fraction for
    #: (``QuantitativePhaseAnalysis.unmeasured_phases``), so the point is a
    #: fraction of the other phases only.  Empty where every phase was seen.
    unmeasured: list[list[str]] = Field(default_factory=list)
    #: per point, the phase's ``PhaseQuantity.support_sigma`` in that pattern:
    #: how many esds from zero its scale was.  ``None`` where the pattern's
    #: record carries none (a result stored before WP-2073).  A number, never a
    #: verdict: no threshold is applied and no point is dropped for it.
    support_sigma: list[float | None] = Field(default_factory=list)
    #: per point, the phase's paths that pattern's fraction was conditional on
    #: (``PhaseQuantity.conditional_on``), as the row carries it: its own
    #: ``phases.<i>.scale`` where that pattern did not refine it, ``[]`` where
    #: it lists none, ``None`` where the row made no such measurement (a result
    #: stored before WP-2073, or a replay with neither a guard nor a stage
    #: record).
    conditional_on: list[list[str] | None] = Field(default_factory=list)
    #: per point, whether the pattern carried ``PHASE_UNCONSTRAINED`` on this
    #: phase.  Such a point is **kept**: the hold takes the phase's structure
    #: and leaves its scale free (WP-2073, ruled 2026-11-17), so its fraction is
    #: a measurement conditional on the held values, which the flag says.
    #: Where the caller fixed the scale too, the fraction is no measurement,
    #: and :attr:`conditional_on` names the scale, flagged or not.
    #: The finding is this phase's when a path it names is the phase's own
    #: (``phases.<i>.``, scoped or not) or is on the row's ``conditional_on``,
    #: which places a held ``vars.X`` on the phase whose cell it drives
    #: (``StageResult.held_reach``), where the finding names ``vars.X`` alone.
    unconstrained: list[bool] = Field(default_factory=list)
    #: per point, the phase's mole fraction counted in unit cells and in
    #: formula units, with their esds: ``PhaseQuantity``'s fields of the same
    #: names, **as percentages**, the unit of ``value`` (WP-2073, #1653).
    #: ``None`` where that pattern's row has none; its
    #: ``QuantitativePhaseAnalysis.formula_unit_withheld`` says why.
    mole_fraction: list[float | None] = Field(default_factory=list)
    mole_fraction_stderr: list[float | None] = Field(default_factory=list)
    mole_fraction_formula_unit: list[float | None] = Field(default_factory=list)
    mole_fraction_formula_unit_stderr: list[float | None] = Field(default_factory=list)
    #: per point, the esd the weight fraction takes from calibrated cell
    #: masses, which ``stderr`` leaves out, in ``stderr``'s unit; ``None``
    #: where no calibrated phase was measured or its calibration gave no esd.
    #: The constant is one number for the whole series, so this part does not
    #: scatter from point to point: it moves the curve as a whole.
    weight_fraction_calibration_stderr: list[float | None] = Field(default_factory=list)
    #: per point, the record of the calibration this phase's cell mass came
    #: from (``PhaseQuantity.cell_mass_calibration``); ``None`` where the cell
    #: mass is summed from the atoms.
    cell_mass_calibration: list[str | None] = Field(default_factory=list)
    #: per point, atoms per unit cell by element symbol at that pattern's
    #: refined occupancies (``PhaseQuantity.element_counts``)
    element_counts: list[dict[str, float] | None] = Field(default_factory=list)

    @property
    def basis_changes(self) -> bool:
        """Whether the points are fractions of different sets of phases."""
        return len({tuple(u) for u in self.unmeasured}) > 1

    def __str__(self) -> str:
        text = super().__str__()
        if not any(self.unmeasured) and not any(self.unconstrained):
            return text
        notes = []
        for k, u in enumerate(self.unmeasured):
            if u:
                label = self.labels[k] if k < len(self.labels) else ""
                notes.append(f"  {label or f'point {k}'}: relative to the phases "
                             f"seen; {', '.join(u)} not measured")
        for k, flagged in enumerate(self.unconstrained):
            if flagged:
                label = self.labels[k] if k < len(self.labels) else ""
                paths = (self.conditional_on[k] if k < len(self.conditional_on)
                         else None)
                notes.append(f"  {label or f'point {k}'}: PHASE_UNCONSTRAINED on "
                             f"this phase; the fraction is conditional on "
                             f"{', '.join(paths or ()) or 'held values'}")
        return "\n".join([text, *notes])


#: A phase, and an atom of it, at the start of a dot-path.
_NAMED_PATH = re.compile(rf"^phases\.(\d+)(?:\.atoms\.({SEGMENT}))?(?=\.|$)")

#: A rigid body, and a torsion of it, at the start of a dot-path.
_BODY_PATH = re.compile(
    r"^phases\.\d+\.rigid_bodies\.\d+(?:\.torsions\.(\d+))?(?=\.|$)")
#: The path :meth:`SeriesResult.body_trajectory` returns (WP-1811).
_BODY_TURN_PATH = re.compile(r"^phases\.\d+\.rigid_bodies\.\d+\.turn$")
#: The body rows of ``direction_gaps``, which no refined parameter carries: the
#: orientation, and a torsion's whole angle.
_BODY_GAP_PATH = re.compile(
    r"^(phases\.\d+\.rigid_bodies\.\d+)\.(orientation|torsions\.\d+\.angle)$")


def _body_key(path: str, name: str) -> tuple[str, str]:
    """A body's key across patterns: its phase's series path and its name.

    Its place in ``Phase.rigid_bodies`` is the pattern's own, which a
    ``prepare`` hook can move; a finished entry's :attr:`BodyOrientation.path`
    reads the series numbering (WP-1991), one path per body.
    """
    return path.rsplit(".rigid_bodies.", 1)[0], name


def _own_path(entry: SeriesEntry, path: str) -> str | None:
    """The series path ``path`` as ``entry``'s own diagnostics spell it.

    A diagnostic's ``where`` keeps the pattern's numbering, and
    :attr:`SeriesEntry.pattern_paths` records it only for paths with a row, so
    a path with none is read through a row of the same atom, torsion, rigid
    body or phase.  ``None`` where another phase, body or torsion has the
    number in that pattern,
    or another atom in a series saved before schema 0.64, whose paths count
    atoms.
    """
    moved = entry.pattern_paths or {}
    m = _NAMED_PATH.match(path)
    if m is None:
        return path
    # the torsion's own prefix first, then the atom's or the body's, then the phase's
    body = _BODY_PATH.match(path)
    for depth in ((6, 4, 2) if body and body[1] else
                  (4, 2) if body or m.group(2) is not None else (2,)):
        head, tail = path.split(".")[:depth], path.split(".")[depth:]
        for series_path, own in moved.items():
            if series_path.split(".")[:depth] == head:
                return ".".join([*own.split(".")[:depth], *tail])
        if any(own.split(".")[:depth] == head for own in moved.values()):
            return None
    return path


def _unservable(series: "SeriesResult", path: str) -> str:
    """Why ``path`` reaches no pattern, and what the caller could have meant.

    A typo in a derived path and a typo in a parameter path fail for different
    reasons and want different lists back: a phase name is checked against the
    phases that *carry that kind of curve*, which is not the same set as the
    QPA phases (a phase can have an agreement index and no weight fraction —
    QPA needs Z and a molar mass and a structure R does not).
    """
    from ..help import help_key_for
    from ..params.vector import is_literal_path

    if path.startswith("qpa."):
        known = sorted({r.name for e in series.entries
                        if e.qpa is not None for r in e.qpa.phases})
        what = "carries a weight fraction"
    elif path.startswith("magnetic."):
        sites = series.magnetic_sites()
        site = path[len("magnetic."):]
        return (f"no pattern in this series carries {path!r}: no magnetic "
                f"site {site!r} has a moment row here"
                + (f" (available: {', '.join(sites)})" if sites else
                   " — no pattern of this series carries a moment row at all"))
    elif _BODY_TURN_PATH.match(path):
        bodies = series.body_names()
        if path.removesuffix(".turn") in bodies:
            return (f"no pattern in this series carries {path!r}: no accepted "
                    "fit measured that body's orientation. Its rotation was never "
                    "refined (Pawley and Le Bail refine no atoms), its phase was "
                    "absent, or every fit was rejected")
        return (f"no pattern in this series carries {path!r}: no such rigid body"
                + (f" (available: {', '.join(bodies)})" if bodies else ""))
    elif series.is_derived_path(path):
        known = series.agreement_phases()
        what = "carries an agreement index"
    else:
        known = series.paths()
        held = Counter(d.code for e in series.entries for d in e.diagnostics
                       if d.code in (*HOLD_CODES, "HOLD_BLOCKED_PLAN")
                       and _own_path(e, path) in d.where)
        # a real name's nearest row is another parameter, often another phase's,
        # so only a name that can be wrong is offered one
        real = (is_literal_path(path) and help_key_for(path) not in (None, "vars.*")
                and no_such_name(path, known, len(series.phase_names or ())) is None)
        hint = "" if held or real else did_you_mean(path, known, n=1)
        if series.atom_labels and (why := _atom_paths.refusal([path], series.atom_labels)):
            return f"no pattern in this series carries {path!r}: {why}"
        return (f"no pattern in this series carries {path!r}: it is not a "
                f"refined parameter of any entry (available: "
                f"{', '.join(known[:6])}…)"
                + "".join(f"; {code} names it in {n} of {len(series.entries)} patterns"
                          for code, n in held.items())
                + ("; each fit kept it, or what it is tied to, fixed, or the model "
                   "has no such parameter" if real and not held else "")
                + (f"; {hint}" if hint else ""))
    prefix, _, phase = path.partition(".")
    return (f"no pattern in this series carries {path!r}: no phase named "
            f"{phase!r} {what} here"
            + (f" (available: {', '.join(known)})" if known else
               f" — no phase in this series carries a {prefix!r} curve at all"))


class SeriesStep(Base):
    """One parameter's change between two consecutive patterns (WP-2003).

    A row of :attr:`SeriesResult.steps`, which holds one for every step of
    every refined path, written by ``sequential._series_steps``.  It asserts
    nothing about the step: there is no threshold above which a step is
    called a jump, because what a jump *is* — a transition, a sample shift, a
    beam dump, a wrong model — depends on the sample's history, which no
    pattern records (the help entry of ``SeriesResult.steps`` carries that
    reading).  Until WP-2003 a row existed only for a step the removed
    ``SEQUENTIAL_DISCONTINUITY`` scan flagged (WP-1469).

    The pair is named here, so a caller never parses a message for it, and
    ``fit(verify_steps=k)`` re-measures exactly this pair.

    Attributes
    ----------
    path
        The dot-path of the parameter.
    labels
        The labels of the two patterns, the earlier first.
    indices
        Their positions in the series as you gave it, from 0, the earlier first.
    step
        The later value minus the earlier, in the parameter's own unit. An angle
        that repeats takes the shorter way round.
    size_esd
        ``step`` over the esd of the difference, √(σ₁² + σ₂²). It has the sign of
        ``step``. 0 where the step is no more than rounding. ``None`` where either
        fit gave no esd.
    cold_ratio
        The same step between two fits that each started from the initial models,
        over ``step``. Near 1, the step is in the data. Near 0, the chain of fits
        made it. Negative, the independent fits moved the other way. ``None`` where
        nobody checked, where a refit failed or did not refine the parameter, and
        where the step is no more than rounding.
    """

    path: str
    #: the two patterns' labels, earlier first
    labels: tuple[str, str]
    #: their :attr:`SeriesEntry.index`, earlier first
    indices: tuple[int, int]
    #: later minus earlier, **signed**, and modulo a turn on a moment angle
    #: path: :attr:`cold_ratio` divides by it, and two magnitudes divided
    #: would call a cold pair that stepped the other way a reproduction.
    step: float
    #: :attr:`step` over the two patterns' combined esd of the path,
    #: √(σ₁² + σ₂²), signed.  ``None`` where either esd is ``None`` (a
    #: direction the fit did not measure) or not positive: a step against no
    #: esd has no size in esds, and 0 or ∞ would each read as one.  Written by
    #: ``sequential._series_steps`` on every row; the list sorts ``None``
    #: after every number.
    size_esd: float | None = None
    #: The cold step over :attr:`step`, signed: the same two patterns
    #: refitted cold and independently, no warm start and no neighbour.  Near
    #: 1.0 the step is in the data, near 0 the chain made it, and negative is
    #: a pair that moved the other way, which is neither.  Written only by
    #: ``SequentialRefinement._verify_steps``, on every row of the
    #: ``verify_steps`` pattern pairs with the largest steps; ``None``
    #: everywhere else, and on a verified row whose cold pair raised, did not
    #: determine the path or whose chain step sat under the noise floor —
    #: "not re-measured", never 0.
    cold_ratio: float | None = None


class DirectionGap(Base):
    """One path's gap between the forward and backward chains at one pattern
    (WP-2003, C5).

    A row of :attr:`SeriesResult.direction_gaps`, written by
    ``sequential._direction_gaps`` under ``direction="both"``.  It asserts
    nothing about the gap.  The removed ``SEQUENTIAL_PATH_DEPENDENT`` called a
    path path-dependent above 3 combined esds, a number no measurement set, and
    a series of n paths and m patterns met that bar by chance.  The help entry
    of ``SeriesResult.direction_gaps`` carries the reading.

    Each walk's kept rung rides beside the gap.  One pattern can be kept cold
    in one walk and warm in the other, and the gap then measures the ladder as
    well as the order.

    Attributes
    ----------
    element
        On a rigid body's orientation row, and on the rows of its atoms it relabelled: the
        symmetry element of the body the comparison used, as a body-frame unit quaternion
        (w, x, y, z). (1, 0, 0, 0) is the identity. ``None`` on every other row.
    backward_path
        The backward chain's path this row was compared against, where that element
        relabelled the atom. ``None`` where both chains were read at ``path``.
    """

    #: a parameter's dot-path, or ``qpa.<phase>`` for a weight fraction, whose
    #: values are percent (:meth:`SeriesResult.qpa_trajectory`)
    path: str
    #: the pattern's label, the key both chains share
    label: str
    #: its :attr:`SeriesEntry.index`
    index: int
    #: the path's value in each chain
    forward: float
    backward: float
    #: forward minus backward, **signed**, and modulo a turn on a moment angle
    #: path, so a moment either side of the azimuth's cut is no gap
    gap: float
    #: :attr:`gap` over the combined esd, √(σ_f² + σ_b²), signed.  ``None``
    #: where either chain measured no esd at this pattern: a gap against one
    #: side's esd is a significance the other side never earned.  ``None`` too
    #: on a weight fraction whose two fits left different phases out of their
    #: sum, which makes two different fractions.  0 under the
    #: trajectory's noise floor (``sequential.NOISE_FLOOR_REL``).  The list
    #: sorts ``None`` after every number.
    gap_esd: float | None = None
    #: :attr:`SeriesEntry.rung` of this pattern in each chain
    forward_rung: Literal["warm", "warm_staged", "cold"]
    backward_rung: Literal["warm", "warm_staged", "cold"]
    #: On a body's orientation row (path ``…rigid_bodies.b.orientation``,
    #: WP-1811) and on the rows of its atoms it relabelled: the element g of
    #: the body's proper point group (``crystallography.bodies.
    #: body_rotations``) the comparison used, as a body-frame unit quaternion
    #: (w, x, y, z), w ≥ 0: (1, 0, 0, 0) is the identity, else a turn by
    #: 2·acos(w) about (x, y, z).  It is the symmetry operation applied to the
    #: backward orientation before measuring, never the difference between the
    #: chains, which is :attr:`gap`.  The orientation row's :attr:`gap` is the
    #: smallest angle (degrees, never negative) between the forward
    #: orientation and the backward one times any element, ``forward`` and
    #: ``backward`` each chain's :attr:`BodyOrientation.turn`, each from its
    #: own reference pattern and so not to be subtracted (0 where a chain
    #: accepted no pattern to measure from), and
    #: :attr:`gap_esd` the gap over √(uᵀ(Σ_f + Σ_b)u) along its axis u.
    #: ``None`` on every other row.
    element: tuple[float, float, float, float] | None = None
    #: The backward chain's path this row compared against, where the element
    #: relabelled a body atom (g maps atom j onto atom perm[j], so the forward
    #: chain's atom j is the backward chain's atom perm[j]).  ``None`` where
    #: the row compared :attr:`path` in both chains.
    backward_path: str | None = None


class DirectionCost(Base):
    """One pattern's least-squares cost in the forward and backward chains.

    WP-1453, option 1, ruled by the maintainer 2026-11-21.

    A row of :attr:`SeriesResult.direction_costs`, written by
    ``sequential._direction_costs`` under ``direction="both"``.  A cost
    belongs to a pattern's fit, not to one path's gap, so there is one row
    per pattern beside the :class:`DirectionGap` rows, never one per path.
    It projects the two entries' :class:`~rietx.schemas.results.Statistics`
    and asserts nothing beyond which is lower and by how much: no threshold,
    no verdict and no code, for the reason :class:`DirectionGap`'s docstring
    gives.

    **The cost is the data term ``S_y`` = Σ w·(y_obs − y_calc)²**, the weighted
    sum of squares the fit minimised, restraint rows excluded, read back as
    ``Statistics.chi2 · max(n_points − n_free_parameters, 1)``, the inverse
    of ``optimize.statistics.compute_statistics``.  It is not Rwp, which
    goes as √``S_y`` at one N: a gap of 39 % of the lower ``S_y`` is one of 18 % in
    Rwp.  Each cost is under the σ its own fit used.  Two fits of one
    pattern use one σ except where a measured background widened it at a
    different background scale (WP-1309), and the two costs then weight the
    residual differently.

    A lower ``S_y`` at the same N and the same number of free parameters is
    the better fit to the data by least squares' own definition.  At a
    different :attr:`forward_n_free` and :attr:`backward_n_free` it is not
    one: WP-1301 holds an unseen phase in one walk and not the other, and
    the walk with more free parameters can reach a lower ``S_y`` with no better
    model (WP-1453 § Context).

    Attributes
    ----------
    label
        The pattern's label.
    index
        Its position in the series as you gave it, from 0.
    forward, backward
        The weighted sum of squares Σ w·(y_obs − y_calc)² of the pattern's fit in
        each chain, without the restraints. ``None`` where that fit has no
        statistics or its χ² is not finite.
    gap
        ``forward`` minus ``backward``. Negative where the forward fit is closer to
        the data. ``None`` where either is missing, or where the two fits used
        different numbers of points.
    gap_over_lower
        ``gap`` over the lower of the two, as a fraction. ``None`` where ``gap`` is,
        or where the lower one is 0.
    lower
        The chain with the lower sum: ``forward``, ``backward`` or ``equal``.
        ``None`` where ``gap`` is. The lower sum is the better fit only where both
        chains refined the same number of parameters.
    forward_n_free, backward_n_free
        How many parameters each fit refined. ``None`` where that fit has no
        statistics.
    forward_rung, backward_rung
        Which attempt each chain kept: ``warm``, ``warm_staged`` or ``cold``.
        ``SeriesEntry.rung`` says what each one is.
    """

    #: the pattern's label, the key both chains share
    label: str
    #: its :attr:`SeriesEntry.index`
    index: int
    #: ``S_y`` of the pattern's fit in each chain; ``None`` where that chain's
    #: entry carries no ``statistics`` or a non-finite χ² — not measured,
    #: never 0
    forward: float | None = None
    backward: float | None = None
    #: :attr:`forward` minus :attr:`backward`, **signed**, in ``S_y``'s own units
    #: (χ², not Rwp): negative where the forward fit is lower.  ``None``
    #: where either cost is, and where the two fits counted different
    #: ``n_points``, since two sums over different channels are not one
    #: quantity
    gap: float | None = None
    #: :attr:`gap` over the lower of the two costs, signed as :attr:`gap`:
    #: −0.05 is a forward ``S_y`` 5 % below the backward one.  ``None`` where
    #: :attr:`gap` is, or where the lower cost is 0
    gap_over_lower: float | None = None
    #: the chain whose ``S_y`` is lower, ``"equal"`` where the two are the same
    #: number, ``None`` where :attr:`gap` is.  The sign of :attr:`gap`, said
    #: in words; it ranks the two fits and picks neither
    lower: Literal["forward", "backward", "equal"] | None = None
    #: ``Statistics.n_free_parameters`` of the pattern's fit in each chain;
    #: ``None`` where that entry carries no ``statistics``
    forward_n_free: int | None = None
    backward_n_free: int | None = None
    #: :attr:`SeriesEntry.rung` of this pattern in each chain: a pattern kept
    #: cold in one walk and warm in the other measures the ladder as well as
    #: the order
    forward_rung: Literal["warm", "warm_staged", "cold"]
    backward_rung: Literal["warm", "warm_staged", "cold"]


class SeriesCodeCount(Base):
    """How many patterns one per-pattern code fired on, at one path (WP-2003).

    A row of :attr:`SeriesResult.code_counts`, written by
    ``sequential._code_counts``.  It counts and judges nothing.  One
    ``BOUND_HIT`` is a pattern that hit a bound.  The same code on most of a
    series is a model whose bound is wrong, and only a count across the
    patterns shows that (WP-1110: 425 unread ``BOUND_HIT`` findings were one
    cell edge pinned in 42 of 68 patterns).  Until WP-2003 a row existed only
    above half the series, as the removed ``SEQUENTIAL_PERSISTENT_FINDING``.

    Attributes
    ----------
    code
        The diagnostic code.
    path
        The dot-path it named, in the series' own numbering of phases and atoms.
        ``None`` where it named no path, or a place in the pattern such as a 2θ
        range.
    count
        How many patterns reported the code at this path.
    n_patterns
        How many patterns of the series have a fit.
    level
        The worst level the code had in any of them: ``info``, ``warning`` or
        ``error``.
    labels
        The labels of the patterns that reported it, in series order. ``None`` in a
        file from a release that did not record them.
    """

    #: the per-pattern diagnostic code
    code: str
    #: one ``where`` path of it, read into the series numbering
    #: (:attr:`SeriesResult.phase_names`); ``None`` where the code named no
    #: path, so a row about the whole fit is never keyed on an empty string,
    #: and where it named a position in its own pattern (a 2θ span, a file line)
    path: str | None = None
    #: the patterns it fired on at this path, each pattern counted once
    count: int
    #: the patterns in the series (``len(entries)``), so a row reads alone
    n_patterns: int
    #: the worst level any occurrence carried
    level: Literal["info", "warning", "error"]
    #: the :attr:`SeriesEntry.label` of each of those patterns, in series
    #: order; ``None`` in a document written before the field
    labels: list[str] | None = None


def _more_paths(rows: list[SeriesCodeCount]) -> str:
    """How many more rows a code has than the one the summary prints."""
    return f" (+{len(rows)} path{'' if len(rows) == 1 else 's'})" if rows else ""


class SeriesFailure(Base):
    """One pattern the chain could not fit at all.

    The cause is an uncaught exception out
    of :meth:`~rietx.refine.Refinement.fit` on **every** rung of the ladder
    (WP-1333: a rung that raises escalates, so a pattern a later rung rescued
    is an entry with ``rungs_raised`` instead), not a converged-but-bad result
    (that is an entry :func:`_rejected` holds for — diverged, or carrying
    an ``error``-level code — a different thing: a fit that ran to
    completion and landed somewhere the ladder rejected).  This is the fit
    never finishing — ``LinAlgError: SVD did not converge``, and anything
    else a solver can raise on a genuinely near-singular Jacobian.

    ``index``/``label``/``x`` place it in the series exactly as
    :class:`SeriesEntry` does, ``x`` being ``None`` where the series was given
    no coordinate and in a document stored before the field; ``exception`` is ``repr(exc)`` (the type and
    message, never the traceback — this is a summary field like the rest of
    this module, not a debugging dump) of the **last** rung's exception,
    captured where ``SequentialRefinement`` caught it.

    Attributes
    ----------
    index
        The pattern's position in the series as you gave it, from 0.
    label
        The pattern's label.
    exception
        The type and message of the error that stopped the last attempt.
    x
        The pattern's series coordinate, in your units. ``None`` where you gave
        none, or where an older release wrote the file.
    """

    index: int
    label: str
    exception: str
    x: float | None = None


class MagneticOnset(Base):
    """Where along the series axis the moment stops being supported (WP-1329).

    **It is a bracket, not a fitted number.**  What the series measures on each
    pattern is a verdict — the modulus is above
    :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` of its own esd, or it is
    not — so what the series can say about the onset is that it lies between
    the last pattern that supported a moment and the first that did not.
    :attr:`x` is the midpoint of that pair and :attr:`x_esd` **half its width**,
    which is the honest uncertainty of a bracket and is set by the *spacing of
    the measurements*: a ramp with 50 K steps cannot place the loss of support
    to better than ±25 K however good each fit is.  It brackets where the moment
    drops below detection, not where it vanishes: for a continuous transition
    the moment shrinks below the support cut before it reaches zero at T_N, so
    the last supported pattern is a lower bound on the ordering temperature,
    not a located T_N.  Quoting it as a critical temperature with a fitted esd would
    be a claim about a curve nothing here fits — the parametric form of m(T) is
    WP-1325's question and this WP's explicit non-goal.

    :attr:`monotone` is the check that makes the bracket meaningful.  A series
    whose ``supported`` flags switch more than once along the axis has no single
    boundary, and then :attr:`x` is ``None`` and :attr:`boundaries` lists every
    switch: an interleaved verdict is a result about the fits (a warm start
    carrying a stale moment, a pattern the ladder rescued) and averaging it into
    one temperature would hide exactly that.
    """

    #: the modulus DOF the onset is about
    path: str = ""
    #: the site's atom label, for a plot title
    atom: str = ""
    #: midpoint of the bracket; ``None`` when there is no single boundary in
    #: the window (every pattern supported, none supported, or not monotone)
    x: float | None = None
    #: half the bracket's width — the measurement spacing, not a fit's esd
    x_esd: float | None = None
    #: ``[x_last_supported, x_first_unsupported]`` ordered along the axis
    bracket: list[float] = Field(default_factory=list)
    #: the two patterns' labels, in the same order as :attr:`bracket`
    bracket_labels: list[str] = Field(default_factory=list)
    #: ``"falls"``: supported at low x and not at high x — the ordinary
    #: temperature ramp.  ``"rises"``: the reverse.  ``"none"``: no boundary.
    sense: Literal["falls", "rises", "none"] = "none"
    #: False when the ``supported`` flags switch more than once along the axis
    monotone: bool = True
    #: every ``(x_low, x_high)`` pair across which the verdict switches
    boundaries: list[list[float]] = Field(default_factory=list)
    n_supported: int = 0
    n_held: int = 0
    #: patterns that carry the site's row and **no verdict**, left out of the
    #: bracket — see :attr:`MagneticTrajectory.measured`
    n_unmeasured: int = 0
    unmeasured_labels: list[str] = Field(default_factory=list)
    #: how many patterns of the window came back other than ``"converged"``
    n_unconverged: int = 0
    #: **Whether neither pattern of the bracket owes its verdict to a fit that
    #: stopped early**, and it is the field that decides whether the bracket
    #: may be quoted at all.  ``supported`` is a ratio |m|/σ against *that*
    #: pattern's own covariance, so a fit cut short at its iteration cap can
    #: hand back a verdict about an intermediate state.
    #:
    #: **The test is asymmetric, and the asymmetry is measured rather than
    #: assumed.**  Only an unconverged fit reporting *supported* is suspect:
    #:
    #: * A modulus **descending to nothing does not terminate.**  |F_m|² ∝ m²,
    #:   so the column vanishes with the moment and the flat direction WP-1327
    #:   holds for the *angles* opens up for the modulus itself once there is
    #:   no moment left.  On the synthetic ramps of
    #:   ``tests/test_magnetic_series.py`` a pattern with no moment can stop at
    #:   its iteration cap, ``"max_iter"``, with the modulus near 10⁻⁶ μ_B.
    #:   That truncation is a property of the answer, not a
    #:   doubt about it, and refusing the bracket for it would refuse every
    #:   ordering transition there is.
    #: * A modulus **climbing out of the floor terminates at once.**  Same
    #:   data, moment seeded *at* the floor against a pattern carrying a real
    #:   4.5 μ_B: ``max_iter=3`` already reaches a supported modulus above
    #:   1 μ_B under the default LM driver, and ``max_iter=1`` under TRF
    #:   (``test_the_ascent_out_of_the_floor_terminates_at_once``).  So a
    #:   truncated fit cannot
    #:   manufacture "unsupported" the way it can manufacture "supported".
    #: * And the failure this catches is real: with ``max_iter=1`` on every
    #:   stage, the modulus above the transition came back **supported** and
    #:   the onset moved to a confident, wrong bracket — while neither the
    #:   ladder nor the floor carry fired, because Rwp was fine and no
    #:   pattern ever came back unsupported
    #:   (``test_a_starved_chain_reports_a_supported_moment_above_the_``
    #:   ``transition_and_is_flagged``).
    #:
    #: ``None`` wherever there is no bracket to judge — no rows, no verdict,
    #: every pattern supported, none supported, or not monotone — so consumers
    #: ask ``is False``: a defaulted ``True`` there would say "verdicts final"
    #: about a bracket that does not exist.
    bracket_verdicts_final: bool | None = None
    note: str = ""

    def __str__(self) -> str:
        if self.x is None:
            return f"onset: not located — {self.note}"
        return (f"onset: {self.x:g} ± {self.x_esd:g} (bracket "
                f"{self.bracket[0]:g} … {self.bracket[1]:g}, {self.sense}), "
                f"{self.n_supported} supported / {self.n_held} held"
                + ("" if self.bracket_verdicts_final is not False else
                   " — NOT QUOTABLE: a bracket pattern's supported verdict "
                   "came from a fit that stopped early"))


class MagneticTrajectory(Trajectory):
    """|m| against the series axis, with the held patterns marked as held.

    A :class:`Trajectory` — so it plots, exports and pairs with a cell edge
    through exactly the same code — with the one column a moment trajectory
    cannot do without: :attr:`supported`, per point.

    **The held points keep their value and lose their esd**, and both halves of
    that are deliberate (WP-1329's acceptance).  The value is what the fit
    landed on and it is the numerator of the ratio that called the point
    unsupported, so deleting it would delete the evidence; the esd is withheld
    because an error bar on a number the data does not support reads as a
    small measured moment, which is the single misreading this whole arm
    exists to prevent.  ``arrays()`` therefore hands a plotter NaN there, and
    an errorbar draws nothing.

    A held point is **not zero**.  ``value`` is the modulus the fit reached —
    on the Cr₂WO₆ 150 K pattern a few hundredths of a μ_B against an esd
    larger than itself — and plotting it as zero would claim a measurement of
    zero that no fit made.
    """

    #: per point, whether that pattern's modulus cleared
    #: :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` of its own esd
    supported: list[bool] = Field(default_factory=list)
    #: per point, whether that pattern gave a verdict **at all**.  False where
    #: the row has no esd to take the ratio against — the modulus was stated
    #: and held, or the pattern did not see the phase and WP-1301 held its
    #: structural paths for the stage, a closed-shutter frame being the plain
    #: case — and where the fit was quarantined (diverged, or carrying an
    #: ``error``-level code: :func:`_rejected`, WP-2003 C2 q5).  **Not**
    #: where the kept fit's Rwp sat high over the chain's accepted median
    #: (:attr:`SeriesEntry.rwp_over_median`): that ratio is a record and not a
    #: verdict (WP-1469, WP-2003), and on the starved-chain ramp of
    #: ``tests/test_magnetic_series.py``, fed 20 iterations, it is high on a
    #: converged, correct pattern — the first above the transition, Rwp 0.0166
    #: against 0.0121 on the one ordered pattern before it, a ratio of 1.37.
    #: Withholding that verdict widened the right bracket, 10 → 70 K, to
    #: 10 → 80 K.  A bad frame that still sees its phase keeps a verdict
    #: against its own covariance.  Such a
    #: point is neither released nor held by the data: it is plotted, its
    #: ``supported`` is False and its esd ``None``, and :func:`locate_onset`
    #: leaves it out.  Counting it as held put a confident bracket one
    #: pattern early on a ramp with a blank frame beside the transition.
    measured: list[bool] = Field(default_factory=list)
    #: per point, that pattern's fit status — carried because ``supported`` is
    #: a ratio against a covariance and a fit that stopped at its cap does not
    #: have one worth taking a ratio against.  See
    #: :attr:`MagneticOnset.bracket_verdicts_final`.
    status: list[str] = Field(default_factory=list)
    #: the site's atom label and form-factor ion, for a title and a caption
    atom: str = ""
    ion: str = ""
    #: the onset read off :attr:`supported`, never off :attr:`value`
    onset: MagneticOnset | None = None

    @property
    def held(self) -> list[bool]:
        """The complement of :attr:`supported`, spelled the way the WP does."""
        return [not s for s in self.supported]

    def __str__(self) -> str:
        head = (f"MagneticTrajectory {self.atom or self.path} "
                f"({len(self.value)} pattern(s), {self.x_label})")
        rows = []
        measured_col = self.measured or [True] * len(self.value)
        for xv, v, sd, ok, measured, st, lab in zip(
                self.x, self.value, self.stderr, self.supported, measured_col,
                self.status, self.labels, strict=True):
            esd = "held" if sd is None else f"± {sd:.4g}"
            verdict = ("released" if ok else "HELD") if measured else \
                "NO VERDICT"
            rows.append(f"  x={xv:g} |m|={v:.4g} {esd} {verdict}"
                        f"{'' if st == 'converged' else f' [{st}]'}  {lab}")
        if self.onset is not None:
            rows.append(f"  {self.onset}")
        return "\n".join([head, *rows])


def locate_onset(traj: MagneticTrajectory) -> MagneticOnset:
    """The onset of a moment along one trajectory, read off ``supported``.

    The one authority for turning a column of per-pattern verdicts into a
    bracket, and it reads **only** :attr:`MagneticTrajectory.supported` — never
    :attr:`~MagneticTrajectory.value`.  That is the WP's rule and it is not a
    stylistic one: a warm start carries each pattern's modulus into the next,
    so the |m| column of a chain is smooth by construction wherever the fits
    struggle, and an onset read off the values is a reading of the chain while
    an onset read off the verdicts is a reading of the data
    (``test_the_onset_is_read_off_the_verdicts_and_not_off_the_values``).

    Ordering is by the **axis**, not by the walk: a chain refined from high
    temperature down still reports its onset on the temperature axis, so the
    number is comparable between a warming and a cooling pass.  Ties in x keep
    series order.
    """
    status = list(traj.status) or ["converged"] * len(traj.supported)
    measured = list(traj.measured) or [True] * len(traj.supported)
    if not traj.supported:
        onset = MagneticOnset(path=traj.path, atom=traj.atom)
        onset.note = ("no pattern of the series carries a moment row: no "
                      "phase declared one, or no magnetic term was computed")
        return onset
    # A point with no verdict is not evidence either way, so it is left out
    # of the bracket rather than read as held; the bracket then spans it,
    # which is the honest width (the unmeasured labels ride on the onset).
    keep = [i for i in range(len(traj.supported)) if measured[i]]
    onset = MagneticOnset(
        path=traj.path, atom=traj.atom,
        n_supported=sum(1 for i in keep if traj.supported[i]),
        n_held=sum(1 for i in keep if not traj.supported[i]),
        n_unconverged=sum(1 for i in keep if status[i] != "converged"),
        n_unmeasured=len(traj.supported) - len(keep),
        unmeasured_labels=[traj.labels[i]
                           for i in range(len(traj.supported))
                           if not measured[i]])
    n = len(keep)
    if n == 0:
        onset.note = (
            f"none of the {onset.n_unmeasured} pattern(s) gives a verdict on "
            f"the moment — each was held, or diverged — so there is no onset "
            f"to locate")
        return onset
    order = sorted(keep, key=lambda i: (traj.x[i], i))
    xs = [traj.x[i] for i in order]
    ok = [traj.supported[i] for i in order]
    labels = [traj.labels[i] for i in order]
    states = [status[i] for i in order]
    if all(ok):
        onset.note = (
            f"every one of the {n} pattern(s) supports a moment: the onset is "
            f"outside the measured window, above x = {max(xs):g}")
        return onset
    if not any(ok):
        onset.note = (
            f"not one of the {n} pattern(s) supports a moment, so there is no "
            f"onset to locate — the moment is unsupported across the whole "
            f"window, which is a result about the window and not about the "
            f"specimen")
        return onset
    switches = [i for i in range(n - 1) if ok[i] != ok[i + 1]]
    onset.boundaries = [[xs[i], xs[i + 1]] for i in switches]
    if len(switches) > 1:
        onset.monotone = False
        onset.note = (
            f"the supported/held verdict switches {len(switches)} times along "
            f"the axis ({', '.join(f'{a:g}–{b:g}' for a, b in onset.boundaries)}"
            f"), so the series has no single onset. An interleaved verdict is a "
            f"statement about the fits — a warm start carrying a stale moment, "
            f"a pattern the ladder rescued cold, a specimen that changed — and "
            f"the bracket a monotone series would give is withheld rather than "
            f"averaged over them")
        return onset
    i = switches[0]
    onset.bracket = [xs[i], xs[i + 1]]
    onset.bracket_labels = [labels[i], labels[i + 1]]
    onset.sense = "falls" if ok[i] else "rises"
    onset.x = 0.5 * (xs[i] + xs[i + 1])
    onset.x_esd = 0.5 * abs(xs[i + 1] - xs[i])
    released, held = ((labels[i], labels[i + 1]) if ok[i]
                      else (labels[i + 1], labels[i]))
    # the asymmetric test the field documents: a *supported* verdict from a
    # fit that stopped early is the one that can be an artefact of the stop
    onset.bracket_verdicts_final = not any(
        ok[j] and states[j] != "converged" for j in (i, i + 1))
    onset.note = (
        f"the moment is supported on {released} and not on {held}, so the "
        f"onset lies between x = {xs[i]:g} and {xs[i + 1]:g}. The ± is half "
        f"that gap — the spacing of the measurements — and not a fitted esd: "
        f"nothing here fits a form for |m|(x), which is WP-1325's question")
    inside = [traj.labels[j] for j in range(len(traj.supported))
              if not measured[j] and xs[i] <= traj.x[j] <= xs[i + 1]]
    if inside:
        onset.note += (
            f". The bracket spans {', '.join(inside)}, which gives no verdict "
            f"(held or diverged) and is left out rather than read as held")
    if onset.bracket_verdicts_final is False:
        bad = [labels[j] for j in (i, i + 1)
               if ok[j] and states[j] != "converged"]
        onset.note += (
            f". Do not quote it: {' and '.join(bad)} reports a *supported* "
            f"moment from a fit that stopped early, and 'supported' is |m| "
            f"against that pattern's own esd — a modulus that has not "
            f"finished falling is exactly how a moment above the transition "
            f"survives as a small confident number")
    return onset


def _arc_spread(angles: list[float], turn: float = 2.0 * math.pi) -> float:
    """The shortest arc covering every angle in ``angles``, in radians (or
    degrees with ``turn=360.0``, a Z-matrix dihedral's, WP-1814).

    A turn less the widest empty gap between neighbours on the circle — the
    spread :meth:`SeriesResult.moved_paths` takes of an angle path, for the
    reason ``sequential._angle_difference`` takes a step modulo a turn (#604).
    """
    points = sorted(a % turn for a in angles)
    gaps = [b - a for a, b in zip(points, points[1:])]
    gaps.append(points[0] + turn - points[-1])
    return turn - max(gaps)


def _clause(message: str) -> str:
    """A diagnostic's one-sentence message, as a clause inside another sentence."""
    return message[:1].lower() + message[1:].rstrip(".")


class SeriesResult(Base):
    """The result of a sequential refinement over an ordered set of patterns.

    Iterating it yields :class:`SeriesEntry` in series order.  Series-level
    diagnostics (path dependence, reseeds) sit on :attr:`diagnostics`;
    per-pattern ones stay on their entry, and every step between consecutive
    patterns on :attr:`steps`.
    """

    mode: Mode = "rietveld"
    entries: list[SeriesEntry] = Field(default_factory=list)
    x_label: str = "index"
    #: ``"forward"``/``"backward"``: the chain direction whose fits are
    #: reported in :attr:`entries`.  ``"both"`` means the series was run twice
    #: and the two trajectories compared — the reported entries are the forward
    #: ones, and the comparison is in :attr:`direction_gaps`.
    direction: Literal["forward", "backward", "both"] = "forward"
    #: the reverse chain, present iff ``direction == "both"`` (WP-1076).
    #: Its own ``backward`` is always ``None``: it is one extra level, not a
    #: cycle.  Without it a caller of :func:`~rietx.refine_sequential` received
    #: the comparison and had no way to reach the trajectory it is about: that
    #: trajectory was reachable only from ``SequentialRefinement.backward_``,
    #: which the one-shot API never returns.
    backward: "SeriesResult | None" = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    #: Every refined path's change between consecutive patterns, as a
    #: :class:`SeriesStep`, largest :attr:`SeriesStep.size_esd` in magnitude
    #: first and the rows with no size last (WP-2003).  No threshold and no
    #: diagnostic: the help entry carries the reading.  A step into or out of
    #: a pattern the chain stepped over (:func:`_passed_over`) is not a row, and neither is a
    #: relative path (:attr:`relative_paths`).
    #: Written by ``SequentialRefinement.fit`` on the reported chain and on
    #: :attr:`backward`; ``None`` in a document written before the field —
    #: "not recorded", never "no step"; ``[]`` on a series of one pattern.
    steps: list[SeriesStep] | None = None
    #: Every per-pattern code and ``where`` path the series' entries carry,
    #: with the number of patterns it fired on and its worst level, as a
    #: :class:`SeriesCodeCount`, largest count first (WP-2003, ruled by the
    #: maintainer 2026-11-03).  No threshold and no diagnostic: the help entry
    #: carries the reading.  ``sequential.NOT_A_SERIES_FINDING``'s codes are
    #: not counted.  Written by ``SequentialRefinement.fit`` on the reported
    #: chain and on :attr:`backward`; ``None`` in a document written before
    #: the field, "not recorded", never "nothing recurred"; ``[]`` on a series
    #: whose entries carry no counted code.
    code_counts: list[SeriesCodeCount] | None = None
    #: Under ``direction="both"``, every path's gap between the forward and
    #: backward chains at every pattern both fitted, in combined esds, as a
    #: :class:`DirectionGap` with each walk's kept rung, largest
    #: :attr:`DirectionGap.gap_esd` in magnitude first and the rows with no
    #: size last (WP-2003, C5).  No threshold and no diagnostic: the help
    #: entry carries the reading.  A relative path
    #: (:attr:`relative_paths`) is not a row.  Written by
    #: ``SequentialRefinement.fit`` when both chains completed; ``None`` when
    #: the comparison did not run (a one-way chain, a cancel, a backward chain
    #: that raised) and in a document written before the field.
    direction_gaps: list[DirectionGap] | None = None
    #: Under ``direction="both"``, one :class:`DirectionCost` per pattern both
    #: chains fitted, paired by label: each chain's least-squares cost ``S_y``,
    #: which is lower and by how much, with each walk's free-parameter count
    #: and kept rung, largest :attr:`DirectionCost.gap_over_lower` in
    #: magnitude first and the rows with no size last (WP-1453, option 1,
    #: ruled by the maintainer 2026-11-21).  No threshold and no diagnostic:
    #: the help entry carries the reading.  A projection of the two chains'
    #: ``SeriesEntry.statistics``, so :attr:`backward` already holds every
    #: number in it.  Written by ``SequentialRefinement.fit`` beside
    #: :attr:`direction_gaps`, when both chains completed; ``None`` when the
    #: comparison did not run and in a document written before the field.
    direction_costs: list[DirectionCost] | None = None
    #: The paths whose values are **steps, not positions** (WP-1317): a
    #: coordinate DOF measured from where its fit began, a rigid body's
    #: rotation DOF (``sequential._relative_paths``, WP-1333).  Nothing in an
    #: entry says which a path is, and the run knows from its models, so it
    #: writes them here for every judgement across patterns made outside it
    #: (:meth:`moved_paths`).  ``None`` in a document written before the field
    #: — "not recorded", never "none"; ``[]`` on a series that has none.
    relative_paths: list[str] | None = None
    #: The moment angle DOFs, whose differences are taken modulo a turn
    #: (``sequential._angle_paths``, #604).  Written and read as
    #: :attr:`relative_paths` is.
    angle_paths: list[str] | None = None
    #: The Z-matrix dihedrals (degrees), whose differences are taken modulo
    #: 360° (``sequential._dihedral_paths``, WP-1814): :attr:`angle_paths`'
    #: sibling, written and read as it is.
    dihedral_paths: list[str] | None = None
    #: every pattern on which every rung of the ladder raised, so the chain
    #: has no entry for it — see :class:`SeriesFailure`.  Populated under the
    #: default ``on_error="carry"`` and under ``"skip"``; under ``"raise"``
    #: ``SequentialRefinement.fit`` never returns, and the same list is on
    #: ``SequentialRefinement.failures_`` and the exception.  Empty — which is
    #: true — on a chain where every pattern returned a fit.  On
    #: :attr:`backward` it is the verification chain's own, which costs the
    #: path-dependence comparison those patterns and nothing else.
    failures: list[SeriesFailure] = Field(default_factory=list)
    #: ``len(failures)``, carried as its own field because a consumer
    #: checking "did every pattern fit" wants a number, not a list to count —
    #: the same reason ``StageResult.n_degenerate_cell_probes`` sits beside a
    #: guard that could otherwise only be read by counting diagnostics.
    n_failed: int = 0
    #: The series numbering every path of :attr:`entries` reads (WP-1991,
    #: Yue's ruling of 2026-11-01): phase ``i`` of a path is
    #: ``phase_names[i]``, whose atoms are ``atom_labels[i]``.  It is
    #: the series' own structure's numbering, extended by each phase or atom
    #: a ``prepare`` hook added, in the order the walk met them, so a
    #: trajectory follows one phase by name whatever each pattern's model
    #: numbers it.  A series saved before schema 0.64 counts atoms too: its
    #: atom ``j`` is ``atom_labels[i][j]``.  ``None`` in a document written before the fields.  Written
    #: by ``SequentialRefinement.fit``.
    phase_names: list[str] | None = None
    atom_labels: list[list[str]] | None = None
    provenance: Provenance | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_discontinuities(cls, data: object) -> object:
        """Drop the ``discontinuities`` key a document written before WP-2003
        carries.

        It held the pairs the removed ``SEQUENTIAL_DISCONTINUITY`` scan
        flagged, a projection of a threshold that no longer exists, so nothing
        maps onto :attr:`steps`: that document opens with ``steps=None``, "not
        recorded", and its old diagnostics stay as written.  Without this the
        schema's ``extra="forbid"`` refuses every series saved before.
        """
        if isinstance(data, dict) and "discontinuities" in data:
            data = {k: v for k, v in data.items() if k != "discontinuities"}
        return data

    @model_validator(mode="after")
    def _one_name_per_pattern(self) -> SeriesResult:
        """Refuse two patterns under one name (#1395's review).

        A series diagnostic names its pattern only by
        :func:`_pattern_name`, so two patterns sharing one would leave its
        ``where`` naming either and a mark landing on the wrong point.
        :func:`rietx.sequential.unique_labels` keeps a run from writing such
        a series; this refuses one built or edited by hand.
        """
        seen: dict[str, tuple[str, int]] = {}
        rows = [("entries", i, p) for i, p in enumerate(self.entries)]
        rows += [("failures", i, p) for i, p in enumerate(self.failures)]
        for field, i, p in rows:
            name = _pattern_name(p.index, p.label)
            first = seen.setdefault(name, (f"{field}[{i}]", p.index))
            if first[1] != p.index:
                raise ValueError(
                    f"two patterns are both named {name!r}: {first[0]} (pattern "
                    f"{first[1]}) and {field}[{i}] (pattern {p.index}). A series "
                    f"diagnostic names its pattern by its label (its index where "
                    f"the label is empty), so it could mean either. Give each "
                    f"pattern its own label; rietx.sequential.unique_labels "
                    f"makes a list of labels distinct.")
        return self

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self):  # type: ignore[override]
        return iter(self.entries)

    def __getitem__(self, i: int) -> SeriesEntry:
        return self.entries[i]

    @property
    def labels(self) -> list[str]:
        return [e.label for e in self.entries]

    @property
    def x(self) -> list[float]:
        """The series axis: the given coordinate, or the pattern index."""
        return [float(e.index) if e.x is None else e.x for e in self.entries]

    @property
    def rwp(self) -> list[float]:
        return [e.statistics.rwp if e.statistics else float("nan")
                for e in self.entries]

    @property
    def n_iterations(self) -> int:
        """Residual evaluations over the chain this result *reports*.

        That is :attr:`entries`, so under ``direction="both"`` it is the
        forward chain only and **not what the run cost** — the reverse chain is
        a second complete set of fits, and its own count is
        ``result.backward.n_iterations`` (WP-1076; the docstring said "over the
        whole series", which was true of a one-directional run and false of
        this one).  Measured on the eight-mixture round robin: 816 either way,
        against a wall clock of 33.7 s forward and 83.7 s for ``"both"``.
        """
        return sum(e.n_iterations for e in self.entries)

    def trajectory(self, path: str) -> Trajectory:
        """One parameter's trajectory across the series.

        Parameters
        ----------
        path
            The parameter's dot-path, as :meth:`paths` lists it. A phase or atom keeps
            its number through the whole series. A path that names no parameter raises
            ``KeyError``, and so does a derived curve such as ``qpa.<phase>``, which
            :meth:`resolve_trajectory` reads. A parameter that no pattern refined gives
            an empty trajectory with a warning.

        Notes
        -----
        ``path`` is a parameter dot-path read in the series numbering (:attr:`phase_names`), so the
        trajectory follows one phase and one atom by name, and each point
        carries the path that pattern's own model gives it
        (:attr:`Trajectory.pattern_paths`, WP-1991).

        Patterns where the path is absent are skipped rather than filled — a
        gap in a trajectory is a real thing (a phase that was not in the model
        yet, a stage that did not run) and inventing a value for it would be
        exactly the confident-wrong-singleton failure the FitReport gates
        against.  A parameter no pattern has a row for gives an empty
        trajectory and a ``UserWarning`` saying why.  A path that names no
        parameter raises ``KeyError`` with the nearest one (WP-2422).
        """
        return self._lookup(path)

    def _lookup(self, path: str) -> Trajectory:
        """:meth:`trajectory`'s body, called by both public verbs so the
        warning points at the line that called either."""
        traj = self._points(path)
        if traj.positions or not self.entries:
            return traj
        if self.is_derived_path(path):
            raise KeyError(f"{path!r} names a derived curve, which "
                           "SeriesResult.resolve_trajectory() reads.")
        if row := _BODY_GAP_PATH.match(path):
            raise KeyError(f"{path!r} names a rigid body's row in direction_gaps, "
                           "not a refined parameter. SeriesEntry.bodies holds the "
                           "body's orientation and torsion angles on each pattern, and "
                           f"SeriesResult.body_trajectory({row[1]!r}) its turn.")
        if wrong := no_such_name(path, self.paths(), len(self.phase_names or ())):
            raise KeyError(wrong)
        warnings.warn(_unservable(self, path), UserWarning, stacklevel=3)
        return traj

    def _points(self, path: str) -> Trajectory:
        """:meth:`trajectory` without its warning, for a caller that judges an
        empty one itself."""
        traj = Trajectory(path=path, x_label=self.x_label)
        traj.phase, traj.atom = self._names_of(path)
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            found = next((p for p in e.parameters if p.path == path), None)
            if found is None:
                continue
            traj.x.append(xv)
            traj.value.append(found.value)
            traj.stderr.append(found.stderr)
            traj.labels.append(e.label)
            traj.positions.append(i)
            traj.pattern_paths.append((e.pattern_paths or {}).get(path, path))
        return traj

    def _names_of(self, path: str) -> tuple[str | None, str | None]:
        """The phase name and atom label a series path names, where recorded."""
        m = _NAMED_PATH.match(path)
        if m is None or self.phase_names is None:
            return None, None
        i = int(m.group(1))
        if i >= len(self.phase_names):
            return None, None
        if m.group(2) is None or self.atom_labels is None:
            return self.phase_names[i], None
        labels = self.atom_labels[i] if i < len(self.atom_labels) else []
        j = _atom_paths.place_as_saved(m.group(2), labels)
        return self.phase_names[i], None if j is None else labels[j]

    def paths(self, *, varied_only: bool = False) -> list[str]:
        """Every parameter path present in the series, in first-seen order.

        A :class:`~rietx.schemas.results.RefinementResult` records the
        parameters the fit *determined* — free ones and the tied ones that
        follow them (a hexagonal ``cell.b`` is not free but is every bit as
        measured as ``cell.a``), so the default keeps both.  ``varied_only``
        drops the tied ones.
        """
        out: list[str] = []
        seen: set[str] = set()
        for e in self.entries:
            for p in e.parameters:
                if varied_only and not p.vary:
                    continue
                if p.path not in seen:
                    seen.add(p.path)
                    out.append(p.path)
        return out

    def qpa_trajectory(self, phase: str) -> QPATrajectory:
        """A phase's weight fraction (as a percentage) across the series,
        with the phases each point leaves out of its basis
        (:attr:`QPATrajectory.unmeasured`) and what each point rests on
        (:attr:`QPATrajectory.support_sigma`, ``conditional_on`` and
        ``unconstrained``: a point whose pattern held the phase's structure is
        kept and marked)."""
        traj = QPATrajectory(path=f"qpa.{phase}", x_label=self.x_label, phase=phase)
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            if e.qpa is None:
                continue
            row = next((r for r in e.qpa.phases if r.name == phase), None)
            # no fraction where no reflection of the phase lay in range (WP-1958)
            if row is None or row.weight_fraction is None:
                continue
            traj.x.append(xv)
            traj.value.append(100.0 * row.weight_fraction)
            traj.stderr.append(None if row.weight_fraction_stderr is None
                               else 100.0 * row.weight_fraction_stderr)
            traj.labels.append(e.label)
            traj.positions.append(i)
            traj.unmeasured.append(list(e.qpa.unmeasured_phases))
            traj.support_sigma.append(row.support_sigma)
            # as the row carries it: ``None`` (no measurement) is not ``[]``
            traj.conditional_on.append(None if row.conditional_on is None
                                       else list(row.conditional_on))
            for name in ("mole_fraction", "mole_fraction_stderr",
                         "mole_fraction_formula_unit",
                         "mole_fraction_formula_unit_stderr",
                         "weight_fraction_calibration_stderr"):
                v = getattr(row, name)
                getattr(traj, name).append(None if v is None else 100.0 * v)
            traj.cell_mass_calibration.append(row.cell_mass_calibration)
            traj.element_counts.append(None if row.element_counts is None
                                       else dict(row.element_counts))
            ip = next(k for k, r in enumerate(e.qpa.phases) if r.name == phase)
            own = set(row.conditional_on or ())
            traj.unconstrained.append(any(
                d.code == "PHASE_UNCONSTRAINED"
                and any(f"phases.{ip}." in w or w in own for w in d.where)
                for d in e.diagnostics))
        return traj

    def agreement_trajectory(self, phase: str, *,
                             metric: str = "r_bragg") -> Trajectory:
        """A phase's structure agreement index across the series.

        ``qpa_trajectory``'s shape, over the ``phase_agreement`` each entry now
        carries.  ``metric`` is ``"r_bragg"`` (McCusker et al. 1999 eq 14) or
        ``"r_f"`` (eq 13); a fit quotes at least one of them, and *which* is a
        reader's convention rather than something this method should choose.

        **Every ``stderr`` is ``None``, and that is a fact rather than a gap.**
        A residual is not a fitted parameter: R_Bragg has no covariance entry
        to propagate from, so unlike :meth:`trajectory` and
        :meth:`qpa_trajectory` — where a ``None`` means *this* pattern did not
        estimate one — the whole column is empty for every series. Kept as a
        ``Trajectory`` anyway so plotting and export need no second shape, and
        :meth:`Trajectory.arrays` turns it into the NaNs an errorbar ignores.

        Absent for cause outside Rietveld mode: in Le Bail the partition *is*
        the fit and in Pawley the intensities are refined, so ``refine`` leaves
        ``phase_agreement`` empty there and the trajectory is legitimately
        empty rather than zero.  Patterns missing the phase are skipped, not
        filled, for :meth:`trajectory`'s reason.
        """
        check_choice("metric", metric, ("r_bragg", "r_f"))
        traj = Trajectory(path=f"{metric}.{phase}", x_label=self.x_label,
                          phase=phase)
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            row = next((r for r in e.phase_agreement if r.name == phase), None)
            if row is None:
                continue
            value = getattr(row, metric)
            # ``None`` only for a phase with no partitionable scattering power
            # at all — a real absence, so it is skipped like a missing phase
            # rather than carried as a hole in an otherwise aligned column.
            if value is None:
                continue
            traj.x.append(xv)
            traj.value.append(value)
            traj.stderr.append(None)
            traj.labels.append(e.label)
            traj.positions.append(i)
        return traj

    # -- the moment arm (WP-1329) --------------------------------------
    def body_names(self) -> list[str]:
        """Rigid-body dot-paths carrying an orientation row, in first-seen
        order (WP-1811); the peer of :meth:`magnetic_sites`."""
        out: list[str] = []
        for e in self.entries:
            for row in e.bodies:
                if row.path not in out:
                    out.append(row.path)
        return out

    def body_trajectory(self, name: str | None = None) -> Trajectory:
        """A body's turn (degrees) against the series axis, with its esds (WP-1811).

        ``name`` is the body's dot-path or ``RigidBody.name``; ``None`` takes
        the only body and refuses when there is more than one.  A body is
        followed by its phase and name, whatever place a ``prepare`` hook gives
        it; a name that two bodies of the series
        answer to is refused, and the message lists them.  Each point is
        :attr:`BodyOrientation.turn` and its ``turn_esd``, copied, never
        recomputed.  The path is ``<body>.turn``, and
        :meth:`resolve_trajectory` takes it.  Patterns with no row or no
        turn are skipped, for :meth:`trajectory`'s reason.  A name or path no
        body of the series has raises ``KeyError``, which lists the bodies.
        """
        traj, known = self._body_points(name)
        if name is not None and known is not None:
            raise KeyError(f"no rigid body {name!r} in this series"
                           + (f" (available: {known})" if known else
                              ": no pattern carries a rigid body"))
        return traj

    def _body_points(self, name: str | None) -> tuple[Trajectory, str | None]:
        """:meth:`body_trajectory`'s points, and the bodies listed where none is
        ``name`` (``None`` where one is, or the series has no entry), for
        :meth:`to_table`, whose own refusal says why a curve is empty."""
        # (phase path, body name) -> the paths it held, in first-seen order
        bodies: dict[tuple[str, str], list[str]] = {}
        for e in self.entries:
            for row in e.bodies:
                held = bodies.setdefault(_body_key(row.path, row.name), [])
                if row.path not in held:
                    held.append(row.path)
        found = [key for key, held in bodies.items()
                 if name is None or name == key[1] or name in held]
        if len(found) > 1:
            listed = ", ".join(f"{key[1]!r} at {bodies[key][0]}" for key in found)
            which = "this series carries" if name is None else f"{name!r} answers to"
            raise ValueError(f"{which} {len(found)} rigid bodies ({listed}); name "
                             "one by a path or name no other has")
        path = bodies[found[0]][0] if found else name or ""
        traj = Trajectory(path=f"{path}.turn", x_label=self.x_label)
        traj.phase, traj.atom = self._names_of(path)
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            row = next((r for r in e.bodies if found and _body_key(r.path, r.name) == found[0]), None)
            if row is None or row.turn is None:
                continue
            traj.x.append(xv)
            traj.value.append(float(row.turn))
            traj.stderr.append(row.turn_esd)
            traj.labels.append(e.label)
            traj.positions.append(i)
            traj.pattern_paths.append(f"{(e.pattern_paths or {}).get(row.path, row.path)}.turn")
        known = ", ".join(f"{key[1]!r} at {held[0]}" for key, held in bodies.items())
        return traj, None if found or not self.entries else known

    def magnetic_sites(self) -> list[str]:
        """Modulus dot-paths carrying a moment row, in first-seen order.

        The peer of :meth:`agreement_phases`: a site that appears on one
        pattern of the series appears here, so a chain where the moment block
        was added part-way through still names it.
        """
        out: list[str] = []
        for e in self.entries:
            for row in e.magnetic:
                if row.path not in out:
                    out.append(row.path)
        return out

    def magnetic_trajectory(self, site: str | None = None
                            ) -> "MagneticTrajectory":
        """|m| against the series axis for one magnetic site (WP-1329).

        ``site`` is the modulus dot-path or the atom label; ``None`` takes the
        only site and refuses when the structure carries more than one, for
        :meth:`SeriesEntry.moment`'s reason.

        The **esd is withheld on every unsupported point** and the point is
        still plotted, which is the shape the WP asks for: a held pattern is a
        measurement that came back "not distinguishable from none", and it is
        neither a gap in the ramp nor a zero with an error bar.  The magnitude
        and its esd both come from that pattern's own
        :class:`~rietx.report.schemas.MomentEvidence` — this method copies,
        never recomputes, and in particular never re-decides ``supported``.

        Patterns with no row for the site are skipped rather than filled, for
        :meth:`trajectory`'s reason.
        """
        sites = self.magnetic_sites()
        if site is None:
            if len(sites) > 1:
                raise ValueError(
                    f"this series carries {len(sites)} magnetic sites "
                    f"({', '.join(sites)}); name one by its path or label")
            site = sites[0] if sites else ""
        traj = MagneticTrajectory(path=site, x_label=self.x_label)
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            row = e.moment(site) if site else None
            if row is None:
                continue
            traj.path = row.path or site
            traj.phase, traj.atom, traj.ion = row.phase, row.atom, row.ion
            traj.x.append(xv)
            traj.value.append(float(row.magnitude))
            measured = row.supported is not None and not _passed_over(e)
            traj.stderr.append(row.magnitude_esd
                               if measured and row.supported else None)
            traj.supported.append(bool(row.supported) and measured)
            traj.measured.append(measured)
            traj.status.append(e.status)
            traj.labels.append(e.label)
            traj.positions.append(i)
            traj.pattern_paths.append((e.pattern_paths or {}).get(row.path, row.path))
        traj.onset = locate_onset(traj)
        return traj

    #: Prefixes :meth:`resolve_trajectory` dispatches on, longest first so a
    #: future dotted sub-namespace like ``qpa.sub.`` could not be swallowed by
    #: ``qpa.``.  The trailing dot already rules out an underscore sibling like
    #: ``qpa_x.`` — it never starts with ``qpa.`` — so the ordering guards a
    #: nested namespace, not that.
    _TRAJECTORY_PREFIXES: ClassVar[tuple[str, ...]] = (
        "r_bragg.", "r_f.", "qpa.", "magnetic.")

    #: Prefixes whose trajectories carry no esd **by construction**, as
    #: distinct from one whose esd a given fit happened not to estimate
    #: (WP-1310).  An agreement index is a residual rather than a fitted
    #: parameter, so it has no covariance entry to propagate from and every
    #: ``stderr`` is ``None`` for every series — see
    #: :meth:`agreement_trajectory`.  ``to_table`` reads this to leave the
    #: ``_esd`` column out rather than emit one that is blank in every row,
    #: which is the ambiguity WP-1076 exists to prevent: a reader cannot tell
    #: a blank meaning "zero" from one meaning "never defined".
    _ESDLESS_PREFIXES: ClassVar[tuple[str, ...]] = ("r_bragg.", "r_f.")

    def resolve_trajectory(self, path: str) -> Trajectory:
        """The trajectory a *prefixed* path names, whichever kind it is.

        The one authority for turning a display path into a curve.  Before
        this, ``viz/plots.py`` and ``gui/series.py`` each carried their own
        copy of the same two-branch conditional, so a third kind meant editing
        both and a reader had to check they still agreed — the shape this
        repo's "one authority per fact" rule exists to remove.

        An unprefixed path is an ordinary parameter dot-path and goes to
        :meth:`trajectory`, which is what makes this safe to call
        unconditionally: ``instrument.zero_shift`` contains no prefix and
        cannot be mistaken for one.
        """
        if _BODY_TURN_PATH.match(path):
            return self.body_trajectory(path.removesuffix(".turn"))
        for prefix in self._TRAJECTORY_PREFIXES:
            if path.startswith(prefix):
                name = path[len(prefix):]
                if prefix == "qpa.":
                    return self.qpa_trajectory(name)
                if prefix == "magnetic.":
                    # ``"magnetic."`` alone names the only site, which is what
                    # a one-sublattice structure has and what a plot of it
                    # should not have to spell out
                    return self.magnetic_trajectory(name or None)
                return self.agreement_trajectory(name,
                                                 metric=prefix.rstrip("."))
        return self._lookup(path)

    def is_derived_path(self, path: str) -> bool:
        """Whether the dot-path ``path`` names a *derived* curve rather than a refined
        parameter: a weight fraction, a McCusker agreement index, a moment,
        or a rigid body's turn, which each chain measures from its own reference.

        The one question a caller needs to put to the prefix set, asked here
        rather than by reading :attr:`_TRAJECTORY_PREFIXES`, so the tuple stays
        a private detail of the dispatch.  It says nothing of an esd: a weight
        fraction and a moment carry a propagated one, an agreement index has
        none by construction.
        """
        return (path.startswith(self._TRAJECTORY_PREFIXES)
                or _BODY_TURN_PATH.match(path) is not None)

    def agreement_phases(self) -> list[str]:
        """Phase names carrying an agreement index, in first-seen order.

        The peer of ``_qpa_phases``; a series
        may report agreement for a phase that has no QPA at all, since QPA
        needs Z and a molar mass and a structure R does not.
        """
        out: list[str] = []
        for e in self.entries:
            for row in e.phase_agreement:
                if row.name not in out:
                    out.append(row.name)
        return out

    def _qpa_phases(self) -> list[str]:
        """Phase names with a weight fraction on some pattern, in first-seen order."""
        out: list[str] = []
        for e in self.entries:
            for row in (e.qpa.phases if e.qpa is not None else []):
                if row.weight_fraction is not None and row.name not in out:
                    out.append(row.name)
        return out

    def moved_paths(self, n: int = 6, min_sigma: float = 3.0) -> list[str]:
        """The paths that moved most across the series, against their own esds.

        Returns at most ``n`` display paths, largest movement first, each one a
        name :meth:`resolve_trajectory` and ``plot_trajectory`` take, so
        ``series.plot(series.moved_paths())`` answers "what is this series
        doing" in one line (issue #218).

        **Movement** is a path's peak-to-peak spread over the series divided by
        the median of its esds, both over the points that are measurements: a
        point with an esd, on a pattern the chain did not step over
        (:attr:`SeriesEntry.carried` ``False``, whose values are not a
        measurement of the phases).  Measured in its own
        esd, a cell edge moving 0.002 Å on 1e-4 Å (20σ) ranks above a scale
        moving 2 % on an esd of 0.2 % (10σ), whatever their units.  A path
        ranks only if it moved at least ``min_sigma`` esds.

        Candidates are every refined parameter path (:meth:`paths`) and each
        phase's weight fraction (``qpa.<phase>``, which carries a propagated
        esd).  Three are never ranked, each for a stated reason rather than a
        silent zero:

        - a path with **no esd** at any measured point has no scale to be
          ranked on — an agreement index (``r_bragg.``/``r_f.``, every
          ``stderr`` ``None`` by construction) is not a candidate at all;
        - a **step** path (:attr:`relative_paths`) is a fit's displacement from
          where it began, so its spread is not a movement; the coordinate rows
          it drives are candidates instead (WP-1333's "chart a coordinate,
          never its DOF");
        - a tied path whose measured values and esds repeat an earlier
          candidate's exactly (a cubic ``cell.b`` beside ``cell.a``) is the
          same curve, and ``n`` is for different ones.

        An angle path (:attr:`angle_paths`) is spread over the shortest arc
        that covers its values, so a moment at +3.13 then −3.14 rad moved
        0.01 rad (#604).  On a document from before those two fields
        (``None``) no path is treated as a step or an angle.
        """
        if n < 1:
            raise ValueError(f"n must be at least 1, got {n}")
        if not min_sigma >= 0.0:
            raise ValueError(f"min_sigma must be ≥ 0, got {min_sigma}")
        relative = set(self.relative_paths or ())
        angles = set(self.angle_paths or ())
        dihedrals = set(self.dihedral_paths or ())
        phases: list[str] = []
        for e in self.entries:
            for row in (e.qpa.phases if e.qpa is not None else []):
                if row.name not in phases:
                    phases.append(row.name)
        candidates = [p for p in self.paths() if p not in relative]
        candidates += [f"qpa.{name}" for name in phases]

        ranked: list[tuple[float, str]] = []
        curves: set[tuple] = set()
        for path in candidates:
            traj = self.resolve_trajectory(path)
            points = [(v, s) for v, s, i in zip(traj.value, traj.stderr,
                                                 traj.positions, strict=True)
                      if s is not None and math.isfinite(s) and s > 0.0
                      and math.isfinite(v)
                      and not _passed_over(self.entries[i])]
            if not points:
                continue
            curve = tuple(points)
            if curve in curves:
                continue
            curves.add(curve)
            values = [v for v, _ in points]
            spread = (_arc_spread(values) if path in angles
                      else _arc_spread(values, 360.0) if path in dihedrals
                      else max(values) - min(values))
            esds = sorted(s for _, s in points)
            mid = len(esds) // 2
            median = (esds[mid] if len(esds) % 2
                      else 0.5 * (esds[mid - 1] + esds[mid]))
            score = spread / median
            if score >= min_sigma:
                ranked.append((score, path))
        # equal movements keep first-seen order
        from ..sequential import _largest_first

        ranked = _largest_first(ranked, [score for score, _ in ranked])
        return [path for _, path in ranked[:n]]

    # -- tabular export ------------------------------------------------
    def to_table(self, *, paths: list[str] | None = None
                 ) -> tuple[list[str], list[list]]:
        """``(header, rows)``: one row per pattern attempted, a column per path
        (+ esd where that kind of path has one).

        Parameters
        ----------
        paths
            The dot-paths to give a column each, derived curves such as ``qpa.<phase>``
            and ``r_bragg.<phase>`` included. A path that no pattern has a value for
            raises ``ValueError``. ``None`` gives every parameter that a fit of the
            series refined, with those tied to one, and no derived curve.

        Notes
        -----
        The wide form is what gets plotted or pasted into a paper; the columns
        are ``index, label, x, status, rung, rwp, gof, <path>, <path>_esd, …``.
        ``rung`` travels beside ``status`` because it is the other half of "how
        much should I trust this point": a rescued point is a good fit whose
        starting values did not come from its neighbour, and a table that hides
        that reads as a continuous trajectory.

        **A pattern on which every attempt raised is a row too**, in index
        order, from :attr:`failures`: its status is ``failed`` and every number
        but its place is blank.  Without it the pattern would read as one never
        measured.  So a series with failures has more rows than
        :attr:`entries`: key a row by its ``index``.  A pattern a cancelled run
        never reached is in no list here and has no row:
        ``SEQUENTIAL_CANCELLED``'s message names the first and the last.

        **A path is resolved by** :meth:`resolve_trajectory`, **the same one
        authority the plots and the GUI use** (WP-1310, issue #162), so a
        derived path — ``qpa.<phase>``, ``r_bragg.<phase>``, ``r_f.<phase>`` —
        exports its curve rather than a column of blanks.  Two consequences.
        A path **no entry in the series carries raises**, naming it: an empty
        column is indistinguishable from a measured absence, which is the
        confident-wrong-empty-state WP-1076 is about.  And a kind with no esd
        **by construction** gets no ``_esd`` column at all
        (:attr:`_ESDLESS_PREFIXES`) rather than one blank in every row; a kind
        that *has* esds keeps its column even when this series estimated none,
        because there the blank carries information.

        **The** ``carried`` **column is** :attr:`SeriesEntry.carried`: a blank
        frame converges and is not carried.  It is ``None`` for a failed
        pattern and in a document written before the field.

        **The axis column takes** :attr:`x_label`, **unless that name is
        already a column**, in which case it is ``x`` (WP-1076).  ``x_label``
        defaults to ``"index"`` — it is a human label, and it is the right axis
        title for a series with no coordinate — so before that rule the default
        header carried ``index`` twice, and anything keying by name collided
        (pandas silently renames the second to ``index.1``).  The column count,
        order and meaning are unchanged, so a consumer keying by position never
        saw it either way.
        """
        paths = self.paths() if paths is None else list(paths)
        fixed = ["index", "label", "status", "rung", "rwp", "gof", "carried"]
        x_col = "x" if self.x_label in fixed else self.x_label
        header = ["index", "label", x_col, "status", "rung", "rwp", "gof", "carried"]

        # One resolver, not two (WP-1310, issue #162).  Before this, the loop
        # below called ``SeriesEntry.value``, which scans ``parameters`` only —
        # so every derived path produced a well-formed column of ``None``
        # rather than the curve or a refusal.
        resolved: dict[str, dict[int, tuple[float, float | None]]] = {}
        with_esd: list[bool] = []
        for p in paths:
            traj = (self._body_points(p.removesuffix(".turn"))[0]
                    if _BODY_TURN_PATH.match(p) else
                    self.resolve_trajectory(p) if self.is_derived_path(p)
                    else self._points(p))
            if not traj.positions and self.entries:
                raise ValueError(_unservable(self, p))
            resolved[p] = {pos: (v, s) for pos, v, s
                           in zip(traj.positions, traj.value, traj.stderr,
                                  strict=True)}
            # an esd-less *kind* loses the column; a kind that has esds keeps
            # it even when this particular series estimated none, because there
            # the blank means "not estimated here" and that is a fact
            with_esd.append(not p.startswith(self._ESDLESS_PREFIXES))

        for p, esd in zip(paths, with_esd, strict=True):
            header += [p, f"{p}_esd"] if esd else [p]

        rows: list[list] = []
        for i, (e, xv) in enumerate(zip(self.entries, self.x, strict=True)):
            row: list = [e.index, e.label, xv, e.status, e.rung,
                         e.statistics.rwp if e.statistics else None,
                         e.statistics.gof if e.statistics else None,
                         e.carried]
            for p, esd in zip(paths, with_esd, strict=True):
                value, stderr = resolved[p].get(i, (None, None))
                row += [value, stderr] if esd else [value]
            rows.append(row)
        # the axis falls back to the index as ``x`` does, and only where the
        # series has no coordinate: an older document's failure lost its own
        no_axis = all(e.x is None for e in self.entries)
        for f in self.failures:
            xv = float(f.index) if f.x is None and no_axis else f.x
            row = [f.index, f.label, xv, "failed"]
            rows.append(row + [None] * (len(header) - len(row)))
        rows.sort(key=lambda row: row[0])
        return header, rows

    def write_csv(self, path: str | Path, *, delimiter: str | None = None,
                  paths: list[str] | None = None) -> None:
        """Write :meth:`to_table` to the file ``path``, CSV or TSV by its suffix.

        Parameters
        ----------
        path
            The file to write. An existing one is overwritten.
        delimiter
            The character between columns. ``None`` is a tab for a ``.tsv`` or ``.tab``
            file and a comma for any other.
        paths
            The dot-paths to write, as in :meth:`to_table`. ``None`` writes every
            parameter that a fit of the series refined, with those tied to one.
        """
        import csv
        from pathlib import Path as _Path

        p = _Path(path)
        if delimiter is None:
            delimiter = "\t" if p.suffix.lower() in (".tsv", ".tab") else ","
        header, rows = self.to_table(paths=paths)
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=delimiter)
            w.writerow(header)
            for row in rows:
                w.writerow(["" if v is None else v for v in row])

    def plot(self, paths: list[str] | str, *, path: str | Path | None = None, **kw):
        """Plot the trajectories at the parameter dot-paths ``paths`` against
        the series axis, writing the figure to the file ``path`` when given."""
        from ..viz.plots import plot_trajectory

        return plot_trajectory(self, paths, path=path, **kw)

    def __str__(self) -> str:
        return self.summary()

    def summary(self, *, max_entries: int = 5,
                deliverable: str | None = None,
                parametric: RefinementResult | None = None,
                levels: dict[str, str] | None = None) -> str:
        """The series termination view (WP-1302): the trajectory table, the
        ``SEQUENTIAL_*`` rows, first and last ``max_entries`` with the
        count and the Rwp range of the rest.

        Parameters
        ----------
        max_entries
            How many patterns are listed at each end of the series. The ones between are
            one line, with their count and Rwp range. A series of up to twice this many
            is listed whole.
        deliverable
            ``"series"`` adds the rows that decide whether the trajectory can be used.
            Any other purpose is decided on one pattern's own fit and is refused.
            ``None`` prints no such rows, and of the series diagnostics only the errors
            in full.
        parametric
            The result of a :func:`refine_joint` fit of the same patterns with
            parametric equations. Its coefficients print after the trajectory. A result
            with none is refused. ``None`` prints none.
        levels
            Per-code overrides, ``{code: "allow" | "warn" | "deny"}``, which replace the
            audited level but never lower an error. ``None`` overrides nothing.

        Notes
        -----
        A per-entry ``RefinementResult.__str__`` is not repeated here — a
        60-pattern series printing 60 nested reports is not a summary — so
        this reads each entry's own :attr:`SeriesEntry.status`/``rwp`` and
        leaves the full termination view to ``result.entries[i]`` (which is
        not a ``RefinementResult`` and carries no ``__str__`` of its own for
        exactly that reason: it is the row, not the fit).

        ``deliverable="series"`` adds the skill's §9b deliverable — a parameter
        as a function of the series variable — as its deciding rows, printed
        **after** the trajectory: the table is the answer, and these are what
        would have to be wrong for it to be wrong (WP-1305).  Every other
        purpose in :data:`~rietx.schemas.results.DELIVERABLES` — phase ID, QPA,
        structure, cell, microstructure, calibration, magnetic — is decided on
        one pattern's own fit and is refused here by naming
        ``Refinement.summary``.  The diagnostics print as
        :func:`~rietx.schemas.results.diagnostic_view` gives them under that
        deliverable, or without one when none is given (WP-2037).

        ``parametric`` is a joint fit of the same patterns with parametric
        declarations (``refine_joint(..., coordinates=, declare=Declaration(parametric=[...]))``,
        WP-1325): its coefficients print after the trajectory, beside the
        curve they describe, and the deliverable's functional-form row reads
        them.  A chain has no coefficients of its own, so without one that
        row says the form was not measured.

        ``levels`` is the caller's per-code override,
        ``{code: "allow" | "warn" | "deny"}`` (WP-2037 clause 4,
        :func:`~rietx.schemas.results.diagnostic_view`).
        """
        n = len(self.entries)
        lines = [f"SeriesResult: {n} pattern(s), {self.mode}, "
                 f"direction={self.direction}"]
        # the same renderer RefinementResult.__str__ calls (schemas/results.py)
        # — one diagnostics-line format for the whole package, never a second
        # copy that a future change to it would not know to keep in step with.
        # A series has one deliverable of its own; any other is refused below,
        # by _deliverable_lines, naming where it is decided
        own = _diagnostic_lines(self.diagnostics,
                                "series" if deliverable == "series" else None,
                                levels=levels, label="series diagnostics")
        if self.code_counts:
            # "none" here says nothing of the patterns' own findings (WP-2003)
            own[0] += "; each pattern's own are counted below"
        lines += own
        lines.append(f"  trajectory ({self.x_label}):")
        # the steps' one line (WP-2003): read off the field, which is sorted
        # largest first, so this is its first numbered row and nothing else
        largest = next((s for s in self.steps or [] if s.size_esd is not None),
                       None)
        if largest is not None:
            lines.append(f"    largest step {largest.path} {largest.size_esd:.1f}σ "
                         f"at {largest.labels[0]}→{largest.labels[1]} "
                         f"(series.steps)")
        # the forward-backward gaps' one line (WP-2003, C5): the largest gap
        # of each of the three paths that lead the field
        named: list[DirectionGap] = []
        for g in self.direction_gaps or []:
            if g.gap_esd is None or len(named) == 3:
                break
            if all(g.path != n.path for n in named):
                named.append(g)
        if named:
            top = ", ".join(f"{g.path} {abs(g.gap_esd):.1f}σ at {g.label} "
                            f"({g.forward_rung}/{g.backward_rung})"
                            for g in named)
            lines.append(f"    largest forward-backward gaps: {top} "
                         f"(series.direction_gaps)")
        # the costs' one line (WP-1453): the field's first row, which is
        # sorted largest first, with both free-parameter counts where they
        # differ, since a lower cost at another count is not a better fit
        cost = next((c for c in self.direction_costs or []
                     if c.gap_over_lower is not None), None)
        if cost is not None:
            counts = ("" if cost.forward_n_free == cost.backward_n_free else
                      f", {cost.forward_n_free}/{cost.backward_n_free} free")
            size = ("equal S_y" if cost.lower == "equal" else
                    f"{cost.lower} lower by {abs(cost.gap_over_lower):.2%} "
                    "of its S_y")
            lines.append(f"    largest forward-backward cost gap: {cost.label} "
                         f"{size}{counts} (series.direction_costs)")
        # and the counts' one line (WP-2003, C6): the worst level first, and
        # the field's order, largest first, within a level.  By count alone an
        # info code on every pattern hid a BOUND_HIT on one of them.  A code
        # prints its first row and how many more paths it has, or the paths of
        # one unseen phase take every place.
        if self.code_counts:
            order = ("error", "warning", "info")
            by_code: dict[str, list[SeriesCodeCount]] = {}
            for c in sorted(self.code_counts, key=lambda c: order.index(c.level)):
                by_code.setdefault(c.code, []).append(c)
            top = ", ".join(
                f"{c.code}{'' if c.path is None else ' on ' + c.path} "
                f"{c.count} of {c.n_patterns}{_more_paths(rest)}"
                for c, *rest in list(by_code.values())[:3])
            lines.append(f"    per-pattern codes, worst level first: {top}"
                         f"{', …' if len(by_code) > 3 else ''} "
                         f"(series.code_counts)")
        shown = (list(range(n)) if n <= 2 * max_entries else
                [*range(max_entries), None, *range(n - max_entries, n)])
        for i in shown:
            if i is None:
                hidden = [e.statistics.rwp if e.statistics else math.nan
                          for e in self.entries[max_entries:n - max_entries]]
                rwps = [r for r in hidden if math.isfinite(r)]
                # as printed, so one number stands where the ends round alike
                ends = list(dict.fromkeys(f"{r:.4f}" for r in (
                    min(rwps), max(rwps)))) if rwps else []
                lost = len(hidden) - len(rwps)
                lines.append(", ".join([
                    f"    … {len(hidden)} more",
                    *([f"Rwp {' to '.join(ends)}"] if ends else []),
                    *([f"{lost} with no Rwp"] if lost else [])]) + " …")
                continue
            e = self.entries[i]
            rwp = (f"{e.statistics.rwp:.4f}{_background_alone(e.statistics)}"
                   if e.statistics else "n/a")
            carried = ("" if e.carried is None else
                       f" carried={'yes' if e.carried else 'no'}")
            lines.append(f"    [{i + 1}/{n}] {e.label} x={self.x[i]:g} "
                         f"{e.status}{carried} Rwp={rwp}")
        if parametric is not None:
            if parametric.parametric is None:
                raise ValueError(
                    "parametric= takes a joint fit with parametric declarations "
                    "(refine_joint(..., coordinates=, declare=rx.Declaration(parametric=[...]))); this "
                    "result declared none, so it has no coefficients to print")
            lines += _parametric_lines(parametric.parametric, parametric.parametric_form,
                                       parametric.parametric_form_joint)
        if deliverable is not None:
            lines += self._deliverable_lines(deliverable, parametric)
        return "\n".join(lines)

    def _deliverable_lines(self, deliverable: str,
                           parametric: RefinementResult | None = None) -> list[str]:
        """the skill's §9b deliverable: the rows that decide a trajectory.

        Four of them are diagnostics this class already carries, read as
        stopping criteria rather than as messages; the last two are the ones
        **no diagnostic can supply**, because nothing in a pattern file records
        them — what pins the 2θ scale, and which of precision and accuracy the
        esds are about.  They print as an instruction to state them, since a
        blank there is exactly how an unanchored absolute gets quoted.
        """
        if deliverable in DELIVERABLES and deliverable != "series":
            raise ValueError(
                f"{deliverable!r} is decided on one pattern's own fit, not on "
                f"a series: print it from that pattern's "
                f"Refinement.summary(deliverable={deliverable!r}) — the series' "
                f"own deliverable is 'series'")
        if deliverable != "series":
            raise ValueError(
                f"unknown deliverable {deliverable!r}; one of "
                f"{', '.join(repr(d) for d in DELIVERABLES)}")

        by_code: dict[str, list[Diagnostic]] = {}
        for d in self.diagnostics:
            by_code.setdefault(d.code, []).append(d)
        lines = ["  deliverable: series (a parameter against the series axis)"]

        # `direction` is what was *asked for*; the comparison exists only when
        # the reverse chain actually completed.  A cancel takes the backward
        # pass out (forward-cancelled: it is never started, so `backward` stays
        # None despite direction="both"; backward-cancelled: the pass is
        # recorded but `_direction_gaps` is not run), and a row reading
        # "measured" would then be the confident wrong answer this row exists
        # to avoid.
        interrupted = any(d.code == "SEQUENTIAL_CANCELLED"
                          for d in self.diagnostics)
        # WP-1333's record of the comparison, which is the authority where it
        # exists: SEQUENTIAL_PATH_CHECK_NOT_RUN says why it did not run (a
        # backward pass that *raised* is not a cancel, and the row must not
        # call it one), SEQUENTIAL_PATH_CHECK_INCOMPLETE that it ran on less
        # than the series.  Before WP-2003 split them, one code carried both
        # at two levels, so a stored series' INCOMPLETE at ``warning`` is a
        # NOT_RUN.  A series stored before schema 0.25 carries neither, and
        # the cancel test above still speaks.
        incomplete = by_code.get("SEQUENTIAL_PATH_CHECK_INCOMPLETE", [])
        not_run = by_code.get("SEQUENTIAL_PATH_CHECK_NOT_RUN", []) + [
            d for d in incomplete if d.level == "warning"]
        partial = [d for d in incomplete if d.level != "warning"]
        if self.direction == "both" and self.backward is not None \
                and not interrupted and not not_run:
            largest = next((g for g in self.direction_gaps or []
                            if g.gap_esd is not None), None)
            if self.direction_gaps is None:
                # a series written before the field: its diagnostics carry
                # the removed 3σ verdicts, as written
                depend = by_code.get("SEQUENTIAL_PATH_DEPENDENT", [])
                lines.append(f"    ordering artefact: measured both ways, "
                             f"before SeriesResult.direction_gaps; "
                             f"{len(depend)} parameter(s) past the removed "
                             f"3σ test")
            elif largest is None:
                lines.append("    ordering artefact: measured both ways, and "
                             "no pattern has an esd in both chains for any "
                             "path (series.direction_gaps)")
            else:
                lines.append(f"    ordering artefact: measured both ways, "
                             f"largest gap {largest.path} "
                             f"{abs(largest.gap_esd):.1f}σ at {largest.label} "
                             f"(series.direction_gaps)")
            # a message is a sentence of its own (WP-1985): spliced into this
            # one, it loses its capital and its full stop
            for d in partial:
                lines.append(f"      but {_clause(d.message)}")
        elif self.direction == "both":
            why = (_clause(not_run[0].message) if not_run else
                   "direction='both' was asked for but the chain was "
                   "cancelled before the two directions could be compared")
            lines.append(f"    ordering artefact: NOT measured — {why}, so "
                         f"no gap was measured")
        else:
            lines.append(f"    ordering artefact: NOT measured — this chain ran "
                         f"{self.direction} only, and direction='both' is the "
                         f"one check that separates a trajectory from the order "
                         f"it was refined in")

        # the form itself (WP-1325): a chain measures points, and a line drawn
        # through them afterwards weights each by an esd conditional on its
        # own pattern; a joint parametric fit measures the coefficients
        if parametric is not None:
            names = sorted({c.equation for c in parametric.parametric or []})
            refused = [t.equation for t in parametric.parametric_form or [] if t.rejected]
            line = (f"    functional form: measured jointly "
                    f"({', '.join(names)}; coefficients above)")
            joint = parametric.parametric_form_joint
            if refused:
                line += f"; REJECTED by its data: {', '.join(refused)}"
            elif joint is not None and joint.rejected:
                line += "; REJECTED by its data jointly, though no equation alone"
            lines.append(line)
        else:
            lines.append("    functional form: NOT measured — a chain measures "
                         "points; refine_joint(..., coordinates=, declare=rx.Declaration(parametric=[...])) "
                         "refines the coefficients with a joint esd, and "
                         "summary(parametric=that result) prints them here")

        # the steps (WP-2003): no step is called a jump, so the row says which
        # were re-measured cold and what each reproduced, read off the field
        if self.steps is None:
            lines.append("    steps: NOT recorded — this series was written "
                         "before SeriesResult.steps")
        else:
            verified = [s for s in self.steps if s.cold_ratio is not None]
            if not verified:
                # no cold_ratio covers two cases and the row must not pick
                # one: the check was never asked for, and it ran and the cold
                # pair did not determine the path.  Naming only the first
                # tells a caller who already ran it to run it again.
                lines.append("    steps: none re-measured cold — "
                             "fit(verify_steps=k) refits the k largest pairs, or "
                             "their cold pair did not determine the path")
            else:
                lines.append(f"    steps: {len(verified)} re-measured cold")
            for s in verified:
                lines.append(f"      {s.path} {s.labels[0]}→{s.labels[1]}: an "
                             f"independent cold pair reproduces "
                             f"{s.cold_ratio:.2f}× of it")

        # PHASE_UNCONSTRAINED's ``where`` names the paths it held and the
        # paths of the findings it absorbed, a scale on its floor among them.
        # A floored value is a limit the fit reached, not one handed in, so
        # it is told apart by its row's ``at_bound``, the bound findings'
        # projection, rather than listed as held
        held_by: dict[str, set[int]] = {}
        bound_by: dict[str, set[int]] = {}
        for i, e in enumerate(self.entries):
            on_bound = {r.path for r in e.parameters if r.at_bound}
            for d in e.diagnostics:
                if d.code != "PHASE_UNCONSTRAINED":
                    continue
                for p in d.where:
                    (bound_by if p in on_bound else held_by).setdefault(
                        p, set()).add(i)
        held = sorted(held_by)
        bound = sorted(bound_by)
        n_held = len(set().union(*held_by.values()))
        n_bound = len(set().union(*bound_by.values()))
        if held:
            lines.append(f"    phase support: held in {n_held} of "
                         f"{len(self.entries)} patterns ({', '.join(held[:4])}"
                         f"{' …' if len(held) > 4 else ''}) — a held value is "
                         f"the one you handed in, not a measurement, so it is "
                         f"not a point on a trajectory either")
        if bound:
            lines.append(f"    phase support: on a bound in {n_bound} of "
                         f"{len(self.entries)} patterns ({', '.join(bound[:4])}"
                         f"{' …' if len(bound) > 4 else ''}) — of a phase the "
                         f"data cannot see, so the value is the limit, not a "
                         f"measurement")
        if not (held or bound):
            lines.append("    phase support: every phase carried the data in "
                         "every pattern (no PHASE_UNCONSTRAINED)")

        lines.append("    2θ-scale anchor: state it — an internal standard, a "
                     "calibrant, or none. Nothing in this result knows")
        lines.append("    precision vs accuracy: the esds are precision on the "
                     "*shape*; without an anchor there is no accuracy claim on "
                     "the absolute")
        lines.append("    good enough: when every number you quote names the "
                     "one thing that would have to be wrong for it to be wrong, "
                     "and that thing has been checked")
        return lines
