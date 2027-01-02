"""Minimal staged refinement runner.

Encodes the IUCr-guideline practice of turning parameter groups on
cumulatively in a stable order (McCusker, Von Dreele, Cox, Louër & Scardi,
1999, J. Appl. Cryst. 32, 36): scale + background first, then peak positions
(zero/cell), then profile widths.  Each stage runs the bounded least squares
to convergence before the next group is freed; the reflection list and
evaluation windows are regenerated between stages (the differentiability
invariant — they stay frozen *within* a stage).
"""

from __future__ import annotations

import dataclasses
import fnmatch
import functools
import math
import re
import warnings
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from .._atom_paths import SEGMENT
from .._nearmiss import check_choice, did_you_mean
from ..schemas.common import Mode
from ..schemas.modulation import Q_GLOB
from ..schemas.pattern import is_tof_model

# INTERMEDIATE_FTOL, INTERMEDIATE_LORENTZ_WINDOW_TOL, LEBAIL_PASSES, CORRELATION_GUARD,
# PHASE_SUPPORT_SIGMA, SHIFT_OVER_ESD_TOL and CLOSING_WINDOW_TOL are defined
# beside the mirror because the pydantic fields need them at class-definition
# time and this module is the *upper* layer; they are re-exported here, where
# plan policy is read.
from ..schemas.plan import (
    CLOSING_WINDOW_TOL,  # noqa: F401  re-exported: the opt-in value, the default only where the table frees a magnetic width
    CORRELATION_GUARD,
    INTERMEDIATE_FTOL,
    INTERMEDIATE_LORENTZ_WINDOW_TOL,
    LEBAIL_PASSES,
    MAGNETIC_WIDTH_NAMES,  # noqa: F401  re-exported beside the predicate
    PHASE_SUPPORT_SIGMA,
    PREDICTED_CHI2_REDUCTION_TOL,
    SHIFT_OVER_ESD_TOL,
    PlanSpec,
    TieAxialRatios,
    check_closing_window_tol,
    check_shift_over_esd_tol,
    check_tie_axial_ratios,
    default_closing_window_tol,
    is_magnetic_width_path,  # noqa: F401  re-exported beside the default it serves
)

#: The name of the stage :meth:`RefinementPlan.closing_stage` appends.
CLOSING_STAGE_NAME = "closing"

#: ``phases.i.atoms.j.u11`` … — the stored anisotropic components, grouped by
#: site for the positive-definiteness guard.
_ADP_COMPONENT = re.compile(rf"^(phases\.\d+\.atoms\.{SEGMENT})\.u(11|22|33|12|13|23)$")
_U_ORDER = {"11": 0, "22": 1, "33": 2, "12": 3, "13": 4, "23": 5}

#: The displacement-parameter stage frees whichever representation each site
#: actually uses.  Both globs are always safe: an isotropic site has no
#: ``adp.k`` entries, and an anisotropic one has its ``biso`` locked, so
#: neither can free a parameter that does not reach the model.
_DISPLACEMENT_GLOBS = ["phases.*.atoms.*.biso", "phases.*.atoms.*.adp.*"]
#: What a preset's cell stage frees: the cell, and the free components of a
#: modulated phase's q (WP-2420), which place the satellites as the cell places
#: the main reflections.  ``vary=False`` holds either.  The second glob matches
#: nothing on any other phase.  *(Yue, 2026-12-27, on PR #2528: the presets free
#: q with the cell.)*
_CELL_GLOBS = ("phases.*.cell.*", Q_GLOB)


#: pydantic's *instance* surface — what a caller reaches for on any other object
#: in this package, and the two types here are the exception.
_PYDANTIC_SURFACE = frozenset({
    "model_dump", "model_dump_json", "model_validate", "model_validate_json",
    "model_fields", "model_copy", "model_json_schema", "model_fields_set",
})


def _ask_the_mirror(name: str, owner: str, call: str) -> AttributeError:
    """The AttributeError a dataclass raises when asked for pydantic (WP-1110).

    These two are the package's only **schema-shaped** objects that are not
    pydantic models: unlike ``Refinement`` or ``Project``, which are plainly
    machines, a plan is a record of fields sitting beside ``PlanSpec``, which
    mirrors it one for one.  So ``stage.model_dump()`` is the natural next
    keystroke, and the bare ``'Stage' object has no attribute 'model_dump'``
    says nothing about where serialization actually lives.  An error message is
    the documentation an agent reads: the round behind this WP measured agents
    discovering this package by ``dir()`` and by reading installed source, not
    by opening the chapter that already explains it.
    """
    return AttributeError(
        f"{owner} is a dataclass, not a pydantic model, so it has no "
        f"{name!r} — it is constructed positionally, which is what makes a "
        f"plan pleasant to write. Its serializable mirror is the pydantic "
        f"half of the same fact: {call}. See rietx.schemas.plan.")


#: One cross-class confusion worth naming directly (WP-1302): "free" reads
#: naturally as "what a stage freed", which is on the *result*, not the
#: *declaration* — a ``Stage`` says what it *may* turn on, ``StageResult.freed``
#: says what a solve actually did.
_CROSS_CLASS_HINTS: dict[tuple[str, str], str] = {
    ("Stage", "free"): "what a stage freed is StageResult.freed",
}


def _dataclass_attr_hint(cls: type, name: str) -> AttributeError:
    """A wrong dataclass field name answered with the right one (WP-1302).

    ``Stage``/``RefinementPlan`` are the package's non-pydantic schema-shaped
    types, so they get the ``Base.__getattr__`` treatment (``schemas/common.py``)
    by hand, over ``dataclasses.fields`` rather than ``model_fields``: the
    closest own-field match, or — for these small dataclasses — the field list
    outright.
    """
    fields = [f.name for f in dataclasses.fields(cls)]
    plain = f"{cls.__name__!r} object has no attribute {name!r}"
    hint = did_you_mean(name, fields)
    if hint:
        msg = f"{plain}; {hint}"
    elif len(fields) <= 15:
        msg = f"{plain}; its fields are {fields}"
    else:
        msg = plain
    extra = _CROSS_CLASS_HINTS.get((cls.__name__, name))
    if extra:
        msg = f"{msg}; {extra}"
    return AttributeError(msg)


@dataclass
class Stage:
    """One turn-on group of a staged plan.  It declares what to free and carries no result.

    What a stage *did* comes back as a ``StageResult`` (``StageResult.freed``,
    ``.rwp``, ``.n_iterations``, …) on ``RefinementResult.stages``, never on
    this object, which is unchanged by running it.
    """

    name: str
    turn_on: list[str]  # path globs, e.g. "phases.*.cell.*"
    #: solver iterations this stage may take.  Approximate rather than exact:
    #: both drivers cap *evaluations*, not iterations, so this becomes
    #: ``max_iter x optimize.least_squares.NFEV_PER_ITERATION`` — sized from
    #: the measured worst-case trial-point rejection rate so a stage needing
    #: max_iter genuine iterations is never cut short.  A runaway guard, never
    #: a timer: every converging fit measured stays an order of magnitude
    #: inside it, and a stage that hits it says so in its status.
    max_iter: int = 100
    #: this stage's own ftol (relative cost-decrease termination), overriding
    #: whatever schedule the plan sets.  ``None`` = take it from the plan
    #: (:attr:`RefinementPlan.intermediate_ftol` for every declared stage but
    #: the last, the solver's 1e-9 for the last declared stage and for the
    #: closing stage when the plan has one) — which is why the two cannot be told
    #: apart here and a plan is where the schedule is declared.  Set it to say
    #: that *this* stage is different: an early stage whose seed the next one
    #: is unusually sensitive to, or a one-stage validation fit that must
    #: converge as hard as an endpoint.
    ftol: float | None = None
    #: the most intensity-partitioning cycles run before and after the solve
    #: (lebail mode only; a Newton iteration counts as one)
    lebail_cycles: int = 25000
    #: the share of the Bragg counts a Newton step may still move and end the
    #: partition (``CompiledModel.lebail_update``).  0 runs exactly
    #: ``lebail_cycles`` cycles of an older rule, which drops the counts below
    #: the background and reads intensities high at low counts (#1552).
    lebail_tol: float = 1e-7
    #: start every row this stage frees that sits exactly on a lower bound of
    #: 0 or above at this value, before solving
    #: (``ParameterTable.seed_floored``; recorded in ``StageResult.seeded``).
    #: 0 = no seed.  A row that can go negative is never seeded, and an axial
    #: ratio takes the lift's start instead (``forward.axial_lift_start``).  The
    #: roughness stage is the one shipped stage that seeds, at 0.3.  Suortti
    #: roughness is the identity at b = 0, so the seed says where its solve
    #: starts, near the band where the data see it.  The extinction and
    #: magnetic-width stages seeded too, for the softplus map's slope at zero.
    #: WP-1938 refines every row in its own units.  Dropping those two seeds
    #: then moved χ² by at most 1.8e-13 relative and every value by at most
    #: 2.3e-6 esd.
    seed: float = 0.0
    #: microstrain (ppm of ΔM/M) to put a freed Stephens block on before
    #: solving, with two jobs.  It starts a block that is still all-zero:
    #: ``seed`` cannot serve, the S_HKL DOFs are unbounded below, and their
    #: pathology at zero is the *exploding* gradient of √Σ
    #: (``ParameterTable.seed_stephens``).  And under the default LM driver it
    #: is where a block that starts the stage outside its positivity cone is
    #: moved, LM holding the cone only from a start inside it, at
    #: :data:`STRAIN_SEED_PPM` where this is 0
    #: (``ParameterTable.move_stephens_onto_ray``; the old values go in
    #: ``StageResult.strain_start_moved``).  0 = no seed for an all-zero block.
    #: Recorded in ``StageResult.seeded``, every DOF of the block at its seed.
    strain_seed: float = 0.0
    #: c_w of McCusker eq (7), S = S_y + c_w·S_G: how heavily this stage weights
    #: the geometric 'observations' (every soft restraint the phases declare)
    #: against the diffraction data.  The paper's prescription is a *schedule* —
    #: "set high at the beginning of a refinement when the structure is
    #: incomplete or only approximately correct … then reduced during the course
    #: of the refinement as the structural model improves" — and a stage is what
    #: this package changes a discrete quantity between, so the schedule is one
    #: scalar per stage.  Constant within the stage, applied at its compile:
    #: frozen-per-stage discreteness as designed, not an exception to it.
    #: 1.0 is the identity (every pre-WP-1074 fit); 0.0 keeps the rows in the
    #: layout at zero magnitude rather than removing them, so the row count —
    #: and the statistics exclusion built on it — does not change mid-plan.
    restraint_weight_scale: float = 1.0
    #: absolute slack (°2θ) added to every evaluation-window half-width this
    #: stage compiles, replacing the default ``forward.WINDOW_MIN_DEG``.  The
    #: window has two jobs the WP-1112 area criterion split apart: tail
    #: coverage, which k(η)·Γ handles, and **capture range** — a peak must
    #: stay inside its frozen window wherever the stage's start error puts
    #: it.  The default slack covers ordinary refinement (a cold zero error
    #: is ~0.1°); a fit that *tests a hypothesis it must not walk toward* —
    #: the indexing Pawley validation, whose candidate may be metrically
    #: wrong by design — declares the capture range its verdict needs
    #: (``indexing.workflow.validation_window_slack_deg``).  ``None`` = the
    #: default; frozen at stage compile like every other discrete choice.
    window_slack_deg: float | None = None
    #: path globs this stage **fixes** after it frees ``turn_on`` (WP-2208,
    #: ruled 2026-11-09), so ``turn_on=["phases.*"]`` with
    #: ``turn_off=["phases.*.atoms.*.biso"]`` frees a phase but its
    #: displacements.  Fixing after freeing is the only order in which a
    #: narrow fix inside a broad free does anything.  GSAS-II's scripted
    #: ``set`` and ``clear`` run in the same order (read in its source; its
    #: docs do not state the order; ``docs/practice.md`` § A stage that
    #: fixes a parameter).  The flags carry, so a fix lasts until a later stage's
    #: ``turn_on`` frees the path again, and the closing stage re-solves that
    #: end state (:func:`fixed_at_end`).  Fixing a held, locked or force-fixed
    #: row changes nothing: a fix only ever sets ``vary`` to False.  After the
    #: fields it was added beside, so a stage built positionally reads as it
    #: always did.
    turn_off: list[str] = field(default_factory=list)
    #: **time-of-flight only**: the per-side area fraction of each peak's
    #: *Lorentzian component* this stage's frozen windows may leave outside,
    #: overriding the plan's schedule.  ``None`` = take it from the plan
    #: (:attr:`RefinementPlan.intermediate_lorentz_window_tol` for every
    #: declared stage but the last, ``forward_tof.TOF_WINDOW_AREA_TOL`` for the
    #: last declared stage and for the closing stage when the plan has one).
    #: The exponential wings and the Gaussian extent are never loosened by it,
    #: and a constant-wavelength pattern or a Gaussian-branch bank ignores it.
    #: Frozen at stage compile like every other window input.  After the
    #: fields it was added beside, so a stage built positionally reads as it
    #: always did.
    lorentz_window_tol: float | None = None
    #: ``"auto"``: refine the two FCJ axial ratios as **one number**, H/L
    #: following S/L, from this stage on, where no slit height is declared
    #: (WP-2012).  Not declared is H/L at 0: a receiving slit of no height
    #: passes no signal, so 0 is only ever the default (the maintainer's
    #: ruling of 2026-11-30).  The tie is made only where S/L refines and H/L
    #: is the plan's to move: a ratio the caller fixed, set to refine (H/L),
    #: held or tied keeps what the caller said
    #: (:func:`~rietx.model.forward.axial_tie_fits`).  It then joins the
    #: refinement's own ties, so later stages, a second fit, ``parameters()``
    #: and ``untie`` all see it, and ``StageResult.tied`` records the stage
    #: that made it.  ``False`` leaves the pair as it is.
    #:
    #: Tied, the pair is GSAS-II's single ``SH/L``, which its Fortran splits
    #: into equal halves (``pypowder.for:146`` passes SH/L/2 as both).  Held at
    #: 0 instead, H/L leaves S/L to carry the whole asymmetry with a different
    #: shape: S/L comes out near √2 too large, and the zero, the displacement
    #: and the Lorentzian widths move to cover the rest (#1910).  Last of the
    #: fields, for the positional rule above.
    tie_axial_ratios: TieAxialRatios = False

    def __post_init__(self) -> None:
        # Refused where the stage is built, so before any compile, history
        # write or run directory, and on either driver alike (WP-1947).  Both
        # cap evaluations at max_iter x NFEV_PER_ITERATION, so a budget under
        # one iteration reached them as max_nfev <= 0 and was refused mid-fit
        # in scipy's words, naming neither max_iter nor what the caller wanted.
        if self.max_iter < 1:
            raise ValueError(
                f"Stage {self.name!r}: max_iter={self.max_iter} leaves the "
                "solver no evaluation to make; a stage takes at least one "
                "iteration. To read the model at its current values without "
                "fitting it, call ref.evaluate(data).")
        check_tie_axial_ratios(self.tie_axial_ratios)

    def __getattr__(self, name: str):
        if name in _PYDANTIC_SURFACE:
            raise _ask_the_mirror(name, "Stage",
                                  "rietx.StageSpec.from_stage(stage)")
        raise _dataclass_attr_hint(Stage, name)


def _own(stages: Iterable[Stage]) -> list[Stage]:
    """Copies of stages this module keeps, for a preset to hand out.

    A stage and its glob lists are meant to be edited, so a preset that handed
    out the kept one let a caller's edit reach every later fit of the process.
    """
    return [dataclasses.replace(s, turn_on=list(s.turn_on), turn_off=list(s.turn_off))
            for s in stages]


#: Surface roughness (WP-0502) goes **last** in every plan that carries it.
#: It is the most degenerate correction in the package: a low-angle intensity
#: depression is exactly what an inflated Biso/ADP, a shrunken scale or a
#: flexible background will each happily absorb, and unlike extinction it has no
#: |F|²-dependence to distinguish it.  Letting the structure settle first leaves
#: roughness only its own (θ-only, low-angle-weighted) signature to fit — and
#: ``Identifiability.roughness_absorption`` measures the overlap that is left.
#:
#: The glob matches only instruments that declared a block, so it is safe in
#: any plan (same property as the preferred-orientation stage).  The seed lifts
#: the strength parameter (Suortti ``b``, Pitschke ``c``) off its zero floor;
#: 0.3 is chosen from the measured sensitivity peak of the Suortti model, which
#: sits near b ≈ 0.17 for data from 5° 2θ and b ≈ 0.46 from 20° — not at a
#: token 1e-3, which for ``b`` is a genuinely dead *correction* (see
#: RoughnessSuortti: both b → 0 and b → ∞ are the identity).  The seed reaches
#: every freed row sitting exactly on a floor of 0 or above
#: (``ParameterTable.seed_floored``, WP-1938).  Pitschke's ``tau`` at its 0.05
#: default is above its floor, so it starts where it is (issue #499).
#:
#: The one 0.3 starts both models' strength, and the two are recorded apart
#: (WP-2002, the sixth round's Q3, ruled (c)).  Neither model's answer depends
#: on whether its strength starts at 0.3 or at 0 (``tests/test_seed_invariance.py``,
#: five patterns, three families).  Pitschke's did until WP-2412: at c = 0 the
#: column of ``tau`` is exactly zero and rounding moved it, to its 0.3 bound on
#: CPD corundum.  The ruling's own measurement had CPD zincite land in the
#: model's turned-over regime, which ``ROUGHNESS_OUTSIDE_REGIME`` flags; no run
#: since has reproduced it.  Of the starts measured since, only ``tau`` at 0.3
#: reaches either.  No program
#: supplies a Pitschke start, so 0.3 stays, at tier 3.  A per-model value would
#: need a per-path seed or a second stage, and an inert stage re-solves
#: everything already freed.
ROUGHNESS_SEED = 0.3
_ROUGHNESS_STAGE = (
    Stage("roughness", ["instrument.geometry.surface_roughness.*"],
          seed=ROUGHNESS_SEED),
)

#: λ of the primary line, as ``instrument_calibrate`` lists it.  The other
#: lines are locked to it, so no plan names one.
PRIMARY_WAVELENGTH = "instrument.source.lines.0.wavelength"

#: The microstrain, in ppm of ΔM/M, that ``sample_refine`` puts an all-zero
#: Stephens block at before solving (``Stage.strain_seed``): the width's square
#: root has unbounded slope at zero, so some start is forced.  It is also where
#: a stage that names no ``strain_seed`` moves a block that starts it outside
#: its positivity cone under LM.  1000 ppm is
#: GSAS-II's isotropic microstrain default, on the isotropic ray.  WP-1467
#: compared it with a start at the ``lor_strain`` the phase carried, folded onto
#: the ray: equal on brucite under LM (χ² 7.8943 against 7.8939), and on one
#: two-phase operando pattern lower under LM (1.112 against 1.170, the phase
#: fractions swapped) and higher under TRF (1.476 against 1.156).  The
#: measurements disagree, so the fixed seed stands.
STRAIN_SEED_PPM = 1000.0

#: The specimen's own broadening, freed in one stage by the two presets that
#: hold the instrument's widths (``sample_refine``,
#: ``series_sample_refine``).  The Stephens block is freed here and not after,
#: for the reason ``sample_refine`` states beside its use.
_SAMPLE_PROFILE_GLOBS = ["phases.*.lor_size", "phases.*.lor_strain",
                         "phases.*.gauss_size", "phases.*.gauss_strain",
                         "phases.*.microstrain.dof.*"]


#: Additive background peaks (:class:`~rietx.schemas.instrument.HumpComponent`)
#: are freed **after the profile and before the structure**, in
#: ``mccusker_structural`` only.
#:
#: The glob matches nothing unless the caller declared a peak, so the stage is
#: safe in any plan — the preferred-orientation and roughness property.  What
#: decides *where* is which mistake it is preventing.  A hump the background
#: cannot describe is absorbed by whatever can, and the candidates are the
#: displacement parameters and the scale, so the hump should already be
#: described when ``biso`` opens — which puts this stage before
#: ``coordinates``.  Stated as an ordering argument rather than as a measured
#: effect on purpose: on the BT-1 neutron case
#: (:class:`~rietx.schemas.instrument.HumpComponent` has the table) declaring
#: the peak did **not** move that phase's first Biso back to a physical value,
#: and the stage
#: sits here because this is the order that gives it the chance, not because
#: the chance was measured to be taken.
#:
#: **The stage is not free on an instrument with no peak.**  Staging is
#: cumulative, so an inert stage still re-solves everything already freed and
#: re-emits that solve's guard diagnostics: measured on the P-spline arm of the
#: case above, the answer is unchanged to five figures while the
#: ``HIGH_CORRELATION`` count goes 110 → 145.  The ``_ROUGHNESS_STAGE``
#: precedent above pays the same price for the same reason.
#:
#: Not in ``scale_bkg``, which is stage 1: a free *position* over a pattern
#: whose peaks have not been placed yet is a peak hunting for whatever misfit
#: the wrong zero and cell are producing.  By this stage the widths and
#: positions are settled, which is what makes a broad feature distinguishable
#: from a mis-modelled reflection at all — and a hump's width in instrument
#: widths only means something once the resolution function has been refined.
#:
#: Only ``mccusker_structural``, deliberately.  The profile-only plans have no
#: displacement parameter for a hump to bias, so a stage there would buy a
#: solve for nothing; and the lab plans' users declare their own peaks
#: alongside their own stages.  **No plan ever *adds* a peak** — the glob frees
#: what the caller declared and nothing more, which is the whole safety
#: property of a feature whose parameters would otherwise improve any Rwp.
_EXTRA_COMPONENT_STAGE = (
    Stage("extra_components", ["instrument.extra_components.*"]),
)


#: WP-1343.  **The turn-on order for a magnetic width, as a stage list.**
#: Three steps, and the order is forced: a magnetic broadening term and the
#: moment it belongs to both lower the calculated magnetic peak's *height* —
#: the moment because p²|F_⊥|² goes as m², the width because it spreads the
#: same integrated area over more channels — so freed together from a cold
#: start they trade against each other and the fit converges on whichever pair
#: the first step happened to like.  It is the same degeneracy the package
#: already stages around for nuclear size/strain against scale, and the
#: discipline ``mccusker_structural`` encodes one subject over.
#:
#: 1. the moment, with both widths held at zero (their default, which *is* the
#:    off state — the second frozen family is not even built, so the widths
#:    are not merely fixed but structurally absent from the draw);
#: 2. the widths, freed from their zero floor, **beside** the moment step 1
#:    converged.  Staging is cumulative, so the moment is not held here: it
#:    keeps refining with the widths (issue #609).  What the order buys is the
#:    start, not a hold — the moment enters this stage at its own converged
#:    value rather than cold, so the pair is not freed together from nothing;
#: 3. the same free set again, the plan's last stage, so it converges at the
#:    solver's own ftol rather than the intermediate one.
#:
#: No step seeds.  Until WP-1938, step 2 lifted both widths to 0.05°.  That
#: seed existed for the softplus map's slope of 1e-12 at zero.  Both widths
#: now refine in deg with a lower bound of 0, so their column at zero is the
#: physical one.
#: Measured on the planted MnF₂ setup of ``tests/test_magnetic_width.py`` in
#: four cases (magnetic size 0.22° or 0.6°, magnetic strain 0.25°, no width),
#: seeded and unseeded fits agree in χ² to 1e-14 relative and in both widths
#: and the moment to 2.3e-6 esd.  Their evaluation counts differ by at most
#: one.
#:
#: Holding the moment through step 2 was measured as the alternative (issue
#: #609, MnF₂ with planted widths 0.1°, 0.25° and 0.6° from starts 3.0–5.5
#: μ_B): |m| and the width agree with this order's to within one esd on every
#: case, and Rwp is equal or worse, so the hold would buy nothing here.
#:
#: **Both** width terms are freed, because which of the two carries an excess
#: is a property of the dataset rather than of the physics, so the plan cannot
#: choose: a planted 1/cosθ excess is taken by the size term with the strain
#: term dead, and a pattern whose excess grows with angle the other way
#: round.  Freeing both costs two things and both are reported rather than
#: hidden: the live term's esd inflates, because the two widths are collinear
#: over one pattern's θ range, and the last stage can come back ``max_iter``
#: when one of them is dead, since a flat direction is what TRF walks until it
#: runs out.  ``MAGNETIC_WIDTH_UNMEASURED`` names the dead term, so the status
#: has its explanation in the same result.
MAGNETIC_WIDTH_STAGE_PATHS: tuple[tuple[str, ...], ...] = (
    ("phases.*.atoms.*.moment.dof*", "phases.*.scale",
     "instrument.background.c*"),
    ("phases.*.magnetic_lor_size", "phases.*.magnetic_lor_strain"),
    ("phases.*.atoms.*.moment.dof*", "phases.*.magnetic_lor_size",
     "phases.*.magnetic_lor_strain"),
)


#: The :class:`Stage` fields a refit takes from the stage the fit it follows
#: ended on (:func:`refit_stage`): what decides the channels, the weights and
#: the partition a χ² is measured with, and where the solve stops.
REFIT_CARRIES = ("ftol", "lebail_cycles", "lebail_tol", "restraint_weight_scale",
                 "window_slack_deg", "lorentz_window_tol")


def refit_stage(ran: Stage | None, name: str, turn_on: Iterable[str] = (), *,
                to_minimum: bool = False, **own) -> Stage:
    """The one stage of a refit the package runs after a fit and reads against it.

    ``ran`` is the stage that fit ended on (``Refinement._answer_stage``, or
    the last of :meth:`RefinementPlan.run_stages`), ``None`` for the default
    stage.  The refit takes its :data:`REFIT_CARRIES`, so its χ² is measured
    on the same windows and under the same objective as the fit's.  On the
    default slack a refit of a fit at ``window_slack_deg=0.1`` differed from
    it by 224 in χ² with nothing changed, and that difference was read as the
    parameter's (#2607).

    Every other field is the refit's own, given in ``own`` or left at its
    default.  A refit starts at an answer, so it seeds nothing; it frees what
    it names; and it has the default iteration cap, a runaway guard that a fit
    stopped on purpose by a small one does not pass on.

    ``to_minimum`` drops the fit's ``ftol`` for the solver's 1e-9, for a
    profile that reads χ² finer than the fit's own stop.
    """
    carried = {} if ran is None else {f: getattr(ran, f) for f in REFIT_CARRIES}
    if to_minimum:
        carried["ftol"] = None
    return Stage(name, list(turn_on), **{**carried, **own})


def fixed_at_end(stages: Iterable[Stage],
                 paths: Iterable[str | tuple[str, ...]]) -> list[str]:
    """The paths a run of ``stages`` leaves fixed by a ``turn_off``, in ``paths`` order.

    Read stage by stage as the runner applies them: ``turn_on`` frees, then
    ``turn_off`` fixes, and the flags carry (WP-2208).  A path is in the answer
    when the last glob to match it, in that order, is a ``turn_off``; a path a
    later ``turn_on`` freed again is not.  Matching is ``set_vary``'s fnmatch
    on the path, and nothing else: whether a row is tied, locked or held is
    the table's to decide when the closing stage fixes these.

    A tuple is one row under several names, the joint table's scoped and bare
    spellings (``MultiParameterTable.set_vary`` matches either); a glob
    matching any of them matches the row, and the first is the one returned.
    """
    stages = list(stages)
    out = []
    for path in paths:
        names = (path,) if isinstance(path, str) else tuple(path)
        last = None
        for stage in stages:
            if any(fnmatch.fnmatchcase(n, g) for n in names for g in stage.turn_on):
                last = True
            if any(fnmatch.fnmatchcase(n, g) for n in names for g in stage.turn_off):
                last = False
        if last is False:
            out.append(names[0])
    return out


def _is_auto(value) -> bool:
    """Whether ``value`` is ``"auto"``, the unset ``closing_window_tol`` (#1854).

    By ``isinstance`` first, so a number or an array never meets ``==`` with a
    string.
    """
    return isinstance(value, str) and value == "auto"


def refit_later(path: str, later: Iterable[Stage]) -> bool:
    """Whether a path free now is free again in one of the ``later`` stages.

    Read as :func:`fixed_at_end` reads a plan: the flags carry, ``turn_on``
    frees and then ``turn_off`` fixes, so a free path stays free into the next
    stage unless that stage's ``turn_off`` matches it.  This is the test of
    "a later stage refits this stage's answer" that sizes a stage's window
    slack (WP-2317 R7): a stage whose free path no later stage refits has a
    final answer for it, and keeps the uniform slack.
    """
    free = True
    for stage in later:
        if any(fnmatch.fnmatchcase(path, g) for g in stage.turn_on):
            free = True
        if any(fnmatch.fnmatchcase(path, g) for g in stage.turn_off):
            free = False
        if free:
            return True
    return False


@dataclass
class RefinementPlan:
    """The stages of a fit, in order, with the settings that apply to all of them.

    Attributes
    ----------
    stages
        The stages, in the order they run. Each frees or fixes parameters and then
        refines.
    correlation_guard
        The size of a correlation coefficient above which a fit reports the pair of
        parameters as ``HIGH_CORRELATION``.
    intermediate_ftol
        The relative fall in the cost at which every stage but the last stops,
        unless the stage sets its own ``ftol``. ``None`` uses the solver's 1e-9 in
        every stage.
    lebail_passes
        The most times a Le Bail fit runs the plan. It stops at the first pass that
        does not lower Rwp, and keeps the best. Other modes ignore it.
    phase_support_sigma
        How many esds a phase's scale must lie above zero for the data to count as
        showing the phase. Below that, a stage holds everything of the phase but its
        scale. ``None`` turns the test off.
    closing_window_tol
        The share of each peak's area that may fall outside its window in the
        closing stage, a last refinement added after the plan's own. ``auto`` adds
        the stage only where a magnetic peak width is refined, and ``None`` never
        adds it.
    shift_over_esd_tol
        The last stage stops once every parameter's next step is below this fraction
        of its esd. A stage that sets its own ``ftol`` stops on that alone. ``None``
        leaves the solver's own tolerance to stop it.
    intermediate_lorentz_window_tol
        The share of a time-of-flight peak's Lorentzian area that may fall outside
        its window on each side, in every stage but the last, unless the stage sets
        its own ``lorentz_window_tol``. Coarser windows are faster. ``None`` uses
        1e-4, the last stage's default, throughout.
    """

    stages: list[Stage]
    correlation_guard: float = CORRELATION_GUARD
    #: the tolerance every declared stage but the last runs at, unless that stage
    #: declares its own :attr:`Stage.ftol`.  ``None`` = the solver default
    #: (1e-9) everywhere, which is what every fit before WP-1123 did and what
    #: it still does, bit for bit.  See :meth:`stage_ftols` for the rule and
    #: :data:`INTERMEDIATE_FTOL` for what the number is and costs.
    intermediate_ftol: float | None = INTERMEDIATE_FTOL
    #: the cap on Le Bail passes (WP-1323).  A pass is one whole run of the plan;
    #: extracted intensities are frozen inside a run, so intensities and profile
    #: converge only by alternating.  ``1`` is a single run, the default until
    #: 1.15 (:data:`~rietx.schemas.plan.LEBAIL_PASSES`).  Above 1 under
    #: ``mode="lebail"``, ``Refinement.fit`` repeats the plan, keeps the best
    #: pass and records why it stopped (``LEBAIL_ALTERNATION_STOPPED``).
    #: Ignored in every other mode, where there is nothing to alternate.
    lebail_passes: int = LEBAIL_PASSES
    #: the absent-phase hold's threshold, in esds of the phase's scale against
    #: the counting noise (WP-1301, WP-1523; a caller's option since WP-2002
    #: B1, ruled 2026-10-19).  At each stage start a phase under it has every
    #: free structural column held, its scale left free; at the answer a held
    #: phase now above it is released and one that fell under it is put back
    #: where the stage found it and held, with one more solve.
    #: Read by ``Refinement._run_stage`` through ``fit``,
    #: ``JointRefinement.fit`` and a series, each through
    #: :func:`~rietx.schemas.plan.check_phase_support_sigma`.  ``None`` switches
    #: all of that off: no stage holds, releases or restores a phase for
    #: support.  ``PHASE_UNCONSTRAINED`` still reports
    #: a phase under :data:`PHASE_SUPPORT_SIGMA`, whose structural parameters
    #: then refined without signal.  The default reproduces every fit before
    #: the field, bit for bit.  A phase with no reflection in the fitted range
    #: is held whole, scale included, at any value here, ``None`` too
    #: (WP-1958): that is a count, not a significance call.
    phase_support_sigma: float | None = PHASE_SUPPORT_SIGMA
    #: the area fraction the closing stage's peak windows may drop (WP-2002,
    #: the sixth round's Q1 and Q2).  After the declared stages, one more
    #: recompiles at the answer with these windows and solves with every glob
    #: the plan freed (:meth:`closing_stage`); :data:`CLOSING_WINDOW_TOL` says
    #: what it fixes, what it costs and what other programs do.  ``None`` runs
    #: the declared stages alone, which reproduces every fit before the field,
    #: bit for bit; :data:`CLOSING_WINDOW_TOL` is the opt-in for an answer to
    #: publish.  ``"auto"``, the default, **follows the table**: a fit settles it
    #: where it holds its parameter table (:meth:`_settled_for`,
    #: :func:`~rietx.schemas.plan.default_closing_window_tol`), to
    #: :data:`CLOSING_WINDOW_TOL` when the table frees a magnetic width (#1708's
    #: ruling, 2026-11-19; #1850; the table and never the text of a glob,
    #: Yue 2026-12-07), ``None`` otherwise (WP-2222).  An explicit ``None``
    #: declines it either way.  ``"auto"`` is the spelling
    #: :class:`~rietx.schemas.plan.PlanSpec` and the text document use too, so a
    #: plan and its mirror carry one value (#1854), and a copy of the plan keeps
    #: it until a fit settles it.  A plan nobody has settled reads ``"auto"``
    #: here: compare with ``"auto"``, never with ``None`` or by truth value.
    closing_window_tol: float | None | Literal["auto"] = "auto"
    #: where the last declared stage and the closing stage stop, in esd: at
    #: the first point where no free parameter's undamped Gauss-Newton shift
    #: reaches this fraction of its esd, the 1e-9 change in χ² still the
    #: backstop (WP-2317 R6).  :data:`SHIFT_OVER_ESD_TOL` says what 0.1 is,
    #: costs and buys, and :data:`.schemas.plan.PREDICTED_CHI2_REDUCTION_TOL` what
    #: holds the stop back (#2721).  A stage declaring its own :attr:`Stage.ftol` stops on
    #: that alone.  ``None`` stops every stage on its ftol, which reproduces
    #: every fit before the field bit for bit.  :meth:`stage_shift_tols`
    #: applies it.
    shift_over_esd_tol: float | None = SHIFT_OVER_ESD_TOL
    #: the Lorentzian-component window tolerance every declared stage but the
    #: last compiles a time-of-flight bank at, unless that stage declares its
    #: own :attr:`Stage.lorentz_window_tol` (issue #193).  ``None`` = the
    #: answer tolerance in every stage, bit for bit the windows before the
    #: schedule existed.  See :meth:`stage_lorentz_window_tols` for the rule
    #: and :data:`INTERMEDIATE_LORENTZ_WINDOW_TOL` for what the number is and
    #: buys.
    intermediate_lorentz_window_tol: float | None = INTERMEDIATE_LORENTZ_WINDOW_TOL

    @property
    def _settled_closing_tol(self) -> float | None:
        """:attr:`closing_window_tol` as a number or ``None``: ``None`` while ``"auto"``.

        What the closing stage would run at if no table settled the default,
        which is what a reader without a table (a preview, a stored document)
        can say.  A fit settles the field first (:meth:`_settled_for`), so after
        one this is the tolerance the closing stage ran at.
        """
        value = self.closing_window_tol
        if isinstance(value, str) and not _is_auto(value):
            # a dataclass validates nothing, so a misspelling is refused here,
            # naming the three values the field takes
            raise ValueError(
                f"closing_window_tol is a number strictly between 0 and 1, None "
                f"for no closing stage, or 'auto' for the fit's parameter table "
                f"to decide (1e-3 where it frees a magnetic width); got {value!r}")
        return None if _is_auto(value) else value

    def _stage_globs(self) -> list[str]:
        """Every glob any declared stage frees, in first-seen order."""
        return list(dict.fromkeys(g for s in self.stages for g in s.turn_on))

    def _settled_for(self, freed: Iterable[str]) -> "RefinementPlan":
        """This plan with an ``"auto"`` :attr:`closing_window_tol` settled from the table.

        ``freed`` is the table paths the stages' globs would free:
        ``table.would_free(plan._stage_globs())``, ``set_vary``'s own matcher, so
        a tied, locked or held row and a force-fixed magnetic width do not
        count.  :func:`~rietx.schemas.plan.default_closing_window_tol` reads
        them (Yue's ruling, #1854, 2026-12-07: the table, never the text of a
        glob).  A value the caller set, ``None`` included, is returned as it
        is (the same plan); a fit records the plan this returns, so the record
        says what the closing stage ran at.
        """
        if not _is_auto(self.closing_window_tol):
            # a value no stage can run at is refused here, before any stage runs
            check_closing_window_tol(self._settled_closing_tol)
            return self
        return dataclasses.replace(self, closing_window_tol=default_closing_window_tol(freed))

    def closing_stage(self, paths: Iterable[str | tuple[str, ...]] | None = None) -> Stage | None:
        """The stage a fit runs after the declared ones, or ``None``.

        It frees every glob any declared stage freed, in first-seen order,
        and takes the last declared stage's discrete settings (iterations, Le
        Bail cycles, c_w, window slack, its own ``ftol``), so a schedule's end
        state is what it re-solves.  A tie of the axial pair needs no carrying
        over, since the stage that made it left it on the table
        (``Stage.tie_axial_ratios``).  It seeds nothing: a row back on its floor
        at the answer is where the data put it.  Its window fraction is
        :attr:`closing_window_tol`, which :meth:`stage_window_tols` carries.
        It does **not** take the last stage's ``lorentz_window_tol``: the
        closing stage computes the answer, so a bank's Lorentzian windows are
        sized at the answer tolerance there whatever a declared stage asked
        for (:meth:`stage_lorentz_window_tols`).
        ``None`` when that is ``None`` or the plan declares no stage.

        **A plan that fixes** (``Stage.turn_off``, WP-2208) leaves some freed
        paths fixed at its end, and the closing stage fixes them again after
        its frees: :func:`fixed_at_end` over ``paths``, the model's parameter
        paths, as literals.  Two globs that overlap cannot be compared without
        the paths, so a runner passes its table's.  Without ``paths`` the
        closing stage's ``turn_off`` is every glob a declared stage fixed,
        which is the end state while no later stage frees again what an
        earlier one fixed; that reading serves callers that use the stage's
        name or frees alone.  A plan with no ``turn_off`` builds the closing
        stage it built before the field, whatever ``paths`` is.
        """
        if check_closing_window_tol(self._settled_closing_tol) is None or not self.stages:
            return None
        last = self.stages[-1]
        globs = list(dict.fromkeys(g for s in self.stages for g in s.turn_on))
        fixes: list[str] = []
        if any(s.turn_off for s in self.stages):
            fixes = (fixed_at_end(self.stages, paths) if paths is not None
                     else list(dict.fromkeys(g for s in self.stages for g in s.turn_off)))
        return Stage(CLOSING_STAGE_NAME, globs, max_iter=last.max_iter, ftol=last.ftol,
                     lebail_cycles=last.lebail_cycles, lebail_tol=last.lebail_tol,
                     restraint_weight_scale=last.restraint_weight_scale,
                     window_slack_deg=last.window_slack_deg, turn_off=fixes)

    def run_stages(self, paths: Iterable[str | tuple[str, ...]] | None = None) -> list[Stage]:
        """The stages a fit runs, in order: the declared ones, then :meth:`closing_stage`.

        Every runner iterates this, never :attr:`stages`, together with
        :meth:`stage_ftols`, :meth:`stage_window_tols` and
        :meth:`stage_lorentz_window_tols`, which are parallel to it.  A runner
        passes its table's ``paths``, which the closing stage of a plan that
        fixes needs (:meth:`closing_stage`).
        """
        closing = self.closing_stage(paths)
        return [*self.stages, closing] if closing is not None else list(self.stages)

    def stage_window_tols(self) -> list[float | None]:
        """The window area fraction each of :meth:`run_stages` compiles at.

        ``None`` for a declared stage, which takes ``forward.WINDOW_AREA_TOL``,
        and :attr:`closing_window_tol` for the closing stage.
        """
        tols: list[float | None] = [None] * len(self.stages)
        if self.closing_stage() is not None:
            tols.append(self._settled_closing_tol)
        return tols

    def stage_lorentz_window_tols(self) -> list[float | None]:
        """The Lorentzian window tolerance each of :meth:`run_stages` compiles at.

        :meth:`stage_ftols`' rule, endpoints included, for a time-of-flight
        bank's own schedule, and here for the same reason: only the plan knows
        which stage is last.  A stage's own ``lorentz_window_tol`` wins;
        the last declared stage and the closing stage take ``None`` —
        ``forward_tof.TOF_WINDOW_AREA_TOL``, one rule for every component —
        because they produce the answer; every other stage takes
        :attr:`intermediate_lorentz_window_tol`.  A one-stage plan is all
        endpoint and nothing is loosened.  The closing stage declares no
        ``lorentz_window_tol`` of its own (:meth:`closing_stage`), so it is
        always ``None`` here.
        """
        stages = self.run_stages()
        endpoints = {len(self.stages) - 1, len(stages) - 1}
        return [s.lorentz_window_tol if s.lorentz_window_tol is not None
                else (None if i in endpoints else self.intermediate_lorentz_window_tol)
                for i, s in enumerate(stages)]

    def stage_ftols(self) -> list[float | None]:
        """The tolerance each stage runs at, in order — the one authority.

        Both runners ask this rather than reading ``stage.ftol``
        (``Refinement._run_stage`` through ``fit``, ``JointRefinement.fit``),
        because the answer needs a fact no stage has: **whether it is the
        last**.  A plan is the only object that knows, so the rule lives here
        and is applied once per fit instead of restated per call site.

        Three inputs, in precedence order: a stage's own ``ftol`` wins; the
        last declared stage takes the solver default, because it produces the
        answer, and so does the closing stage after it; everything else takes
        :attr:`intermediate_ftol`.  The list is parallel to
        :meth:`run_stages`.

        **The last declared stage converges even with a closing stage
        following it** (WP-2045, ruled 2026-10-24).  The closing stage
        recompiles at whatever it is handed, and a stage stopped at 1e-6 can
        stop on a plateau of its own frozen windows: on the hostile series'
        cpd-1b the warm stage ended at ``axial_sl`` 555 under 1e-6, with the
        windows dropping 73 % of the Bragg intensity a fresh compile computes,
        and at 0.0139 under 1e-9.  The closing compile at 555 held 1 608× the
        warm stage's point-nodes and ran for tens of minutes.  On the four
        acceptance protocols converging this stage costs 1.04-1.07× the
        evaluations and moves no answer by 0.001 esd
        (``docs/wp/2045-batch/probe6.py``).

        A single-stage plan is therefore all endpoint and nothing is
        loosened, with or without a closing stage: the indexing validation fit
        and a series' collapsed warm refit both read it that way.
        """
        stages = self.run_stages()
        endpoints = {len(self.stages) - 1, len(stages) - 1}
        return [s.ftol if s.ftol is not None
                else (None if i in endpoints else self.intermediate_ftol)
                for i, s in enumerate(stages)]

    def stage_shift_tols(self) -> list[float | None]:
        """The shift test each stage runs, in esd, in order (WP-2317 R6).

        Parallel to :meth:`run_stages` and :meth:`stage_ftols`, and for the
        same reason a plan answers it: only the plan knows which stage is
        last.  The last declared stage and the closing stage take
        :attr:`shift_over_esd_tol`, unless the stage declares its own
        :attr:`Stage.ftol`, which it then stops on alone.  Every other stage
        takes ``None`` and stops on its ftol, since an intermediate stage's
        job is to seed the next.
        """
        tol = check_shift_over_esd_tol(self.shift_over_esd_tol)
        stages = self.run_stages()
        endpoints = {len(self.stages) - 1, len(stages) - 1}
        return [tol if i in endpoints and s.ftol is None else None
                for i, s in enumerate(stages)]

    def _fall_tol(self) -> float | None:
        """The predicted fall in χ² that holds the shift test back (#2721).

        Read only beside a shift test.  A plan has no setting for it;
        ``refit._RestartPlan`` answers with the fit's it is read against.
        """
        return PREDICTED_CHI2_REDUCTION_TOL

    def __getattr__(self, name: str):
        if name in _PYDANTIC_SURFACE:
            raise _ask_the_mirror(name, "RefinementPlan",
                                  "rietx.PlanSpec.from_plan(plan)")
        raise _dataclass_attr_hint(RefinementPlan, name)

    @classmethod
    def mccusker_default(cls) -> "RefinementPlan":
        """Default staged plan for a Rietveld run (McCusker et al., 1999)."""
        return cls(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("zero", ["instrument.zero_shift"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
        ])

    @classmethod
    def mccusker_structural(cls) -> "RefinementPlan":
        """The McCusker order continued into the structural parameters:
        atomic coordinates once the profile is stable, then displacement
        parameters.  Coordinates refine as site-symmetry DOFs
        (``phases.*.atoms.*.dof.*`` — WP-0301 constraint block; a special
        position contributes only its allowed directions, a fully fixed one
        contributes none, so the glob is always safe).  The displacement
        stage frees ``biso`` on isotropic sites and the ``adp.*`` patterns on
        anisotropic ones, whichever each site declares.  A child stated on
        mode amplitudes (``Phase.distortion_modes``, WP-1419) frees its
        amplitudes in the coordinates stage, since they are its coordinates.  Kept separate from
        :meth:`mccusker_default` so profile-only workflows never free
        structural parameters by accident."""
        return cls(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("zero", ["instrument.zero_shift"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
            *_own(_EXTRA_COMPONENT_STAGE),
            # a child stated on mode amplitudes (WP-1419) refines them here:
            # they reparametrise its coordinates, so this is the same stage
            Stage("coordinates", ["phases.*.atoms.*.dof.*",
                                  "phases.*.distortion_modes.modes.*.amplitude"]),
            Stage("biso", list(_DISPLACEMENT_GLOBS)),
            # March-Dollase preferred orientation (WP-0307) turns on *after* the
            # displacement stage: r, occupancies and ADPs all rescale intensity
            # in Q-dependent ways, so letting the structure settle first leaves
            # PO with its own axis-angle signature to fit.  The glob matches only
            # phases that declared a PO block; r ≡ 1 is the identity, so a start
            # from 1.0 perturbs nothing until the data pull it off.  In a cubic
            # phase they cannot: the pattern does not change with r there to
            # first order, and the fit says so (:func:`check_march_flat`).  The
            # spherical-harmonics texture (WP-1960) is the same effect and
            # frees here too: its glob matches only a declared block, and
            # C = 0 is its identity.
            Stage("preferred_orientation", ["phases.*.preferred_orientation.r",
                                            "phases.*.texture.*"]),
            # primary extinction (WP-0506, named secondary until WP-1451)
            # frees only a phase that declares it (``Phase.extinction``,
            # opt-in since WP-1944, as PO and roughness are).  It comes
            # *after* the displacement stage on purpose: ext, Biso and
            # the ADPs all attenuate high-Q intensity, so letting the
            # structure/ADPs settle first leaves extinction with only its
            # (different, low-angle-weighted) signature to fit.  The
            # coefficient starts at exactly 0, its floor, and its column there
            # is the physical one, so the stage carries no seed.  The 1e-3
            # seed it had was for the softplus map's dead slope at 0.  Measured
            # on BT-1 X-ray and neutron, the only acceptance fits where it
            # fired, dropping it moved χ² by at most 1.8e-13 relative and
            # every refined value by at most 3.4e-8 esd (WP-1938).
            Stage("extinction", ["phases.*.extinction"]),
            *_own(_ROUGHNESS_STAGE),
        ])

    @classmethod
    def magnetic_structural(cls) -> "RefinementPlan":
        """:meth:`mccusker_structural` with the magnetic moments refined from
        its second stage on (WP-1418, issue #1082).

        After the scale and background, the moment **moduli** refine alone
        (``…moment.dof0``), then every moment DOF, moduli and angles; the
        zero, cell, widths, coordinates and displacement parameters follow in
        :meth:`mccusker_structural`'s order.  Staging is cumulative, so the
        moments stay free in every later stage and the closing stage.  The
        precedent for each part:

        - **the nuclear order** is McCusker, Von Dreele, Cox, Louër & Scardi
          (1999), *J. Appl. Cryst.* **32**, 36, as in
          :meth:`mccusker_structural` (no program ships it as a default);
        - **the moduli before the angles** is the order
          ``strategy.magnetic.SOLVE_STAGE_PATHS`` refines a trial in, for
          WP-1938 D12's measurement there: an angle's column scales with its
          modulus, and freed together from a small modulus LM stopped at χ²
          454 660 against 2556.06.  Measured for this preset on that two-site
          P n m a set (WP-1418, macOS arm64): from moduli 20 % high the stage
          changes no value beyond 1e-6 μ_B; from 0.1 μ_B with the directions
          0.4 rad off, this preset and the same plan without the
          ``moment_moduli`` stage (every moment DOF freed together) both
          converge.  That is start dependence, not an effect of the order:
          from this cold start the fit can reach either of two minima tied in
          χ² (planted 3.50 / 0.70 μ_B, or 3.34 / 1.25 at a χ² 0.07 lower),
          and the moduli stage reached the planted one here.  Freeing every
          moment DOF together reaches the planted values from another start
          (``docs/skill/rietx/references/magnetic.md``, WP-1938 and WP-1953).
          The tie itself is an identifiability finding about the model, not
          the plan (WP-1418's follow-ups);
        - **the moments before the coordinates** is the solve's order too
          (moment, scale and background before anything nuclear).  The reason
          is the confound the solve leaves coordinates out for: with the
          moment held, a coordinate or a Biso freed later absorbs the
          magnetic intensity the held moment misplaces.  Measured on a
          synthetic k = (0, 0, ½) child, moment started 20 % high and every
          Biso 0.3 Å² high: under :meth:`mccusker_structural` the moment
          stays at 3.6 μ_B and the O Biso falls to 0.33 Å² (planted 0.6, esd
          770); under this plan the moment returns 2.997 ± 0.005 μ_B
          (planted 3.0) and each Biso is within 1.0 esd of its planted
          value.

        The last two are rietx's own order.  A refiner may dissent on it,
        refining the structure first and the moments after; that sequence was
        not measured, so nothing above is evidence for or against it.  This is
        a preset a caller chooses and never a default.  The two moment stages
        free nothing on a phase without a moment.
        """
        first, *rest = cls.mccusker_structural().stages
        return cls(stages=[
            first,
            Stage("moment_moduli", ["phases.*.atoms.*.moment.dof0"]),
            Stage("moments", ["phases.*.atoms.*.moment.dof*"]),
            *rest,
        ])

    @classmethod
    def lab_bragg_brentano(cls) -> "RefinementPlan":
        """Lab flat-plate plan: adds sample displacement (with zero), then the
        Kα2/Kα1 intensity ratio and the FCJ axial ratio S/L last — the
        McCusker ordering extended by the v0.2 lab-instrument physics.
        Sample transparency stays fixed (free it explicitly for low-absorbing
        samples).

        **The axial pair refines as one number** (WP-2012).  The FCJ weight is
        symmetric under S/L ↔ H/L, so two free ratios have two mirrored
        minima and a fit reports whichever it reached as two measurements.
        Where no receiving-slit height is declared (H/L at 0), H/L follows
        S/L, as GSAS-II's single SH/L does (``Stage.tie_axial_ratios``, the
        maintainer's ruling of 2026-11-30).  A declared H/L stays at its value
        and S/L refines alone."""
        return cls(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("zero_disp", ["instrument.zero_shift",
                                "instrument.geometry.sample_displacement"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
            Stage("lines_axial", ["instrument.source.lines.*.weight",
                                  "instrument.geometry.axial_sl"],
                  tie_axial_ratios="auto"),
            *_own(_ROUGHNESS_STAGE),
        ])

    @classmethod
    def instrument_calibrate(cls) -> "RefinementPlan":
        """Calibrate the instrument on a **certified standard**, any radiation.

        The standard's certified cell is *held fixed* — that is what pins the
        dispersion axis and decorrelates the otherwise-sloppy {zero (const),
        displacement (cosθ), cell (tanθ)} triple — while zero, displacement,
        the resolution function, the Kα2 ratio and the axial ratio S/L refine.
        ``rx.Structure.from_standard("SRM 660c")`` builds one that way.
        Export the result with ``save_instrument_profile``; refine unknowns
        against it with the ``sample_refine`` plan.

        **The wavelength refines beside the zero where a monochromator set
        it.**  It stays where the instrument fixes it, as an anode's name
        does.  It also stays where a phase's cell is not fixed, and in a joint
        fit unless its own ``vary`` is ``True`` (``WAVELENGTH_HELD``).  A
        refined one is reported as ``WAVELENGTH_CALIBRATION``.  A copy of this
        plan with another ``max_iter`` or tolerance decides the same way; one
        whose stages free something else is your own plan and runs as given
        (:func:`~rietx.strategy.calibration.settle_wavelength`).

        **A declared H/L stays at its value**, half the receiving slit's
        height over the goniometer radius (WP-2012, the maintainer's ruling of
        2026-11-01).  The FCJ weight is symmetric under S/L ↔ H/L, so a
        pattern cannot tell the two apart.  With none declared (H/L at 0),
        H/L follows S/L and one number refines (``Stage.tie_axial_ratios``, his
        ruling of 2026-11-30).  That is GSAS-II's model: its single SH/L goes
        to its FCJ routine as two equal halves (``pypowder.for:146``).  H/L
        held at 0 is not: it puts S/L near √2 too large, and the zero, the
        displacement and the Lorentzian widths move to cover the rest.

        **No roughness stage here, deliberately.**  A certified line-profile
        standard is a carefully prepared specimen, and this plan's job is to
        measure the *goniometer*; freeing a mount property against a fixed
        certified cell would let specimen preparation contaminate the
        calibration that every later sample inherits.  ``save_instrument_profile``
        strips any roughness block for the same reason.

        **It runs the closing stage** (:data:`CLOSING_WINDOW_TOL`), which
        other plans leave off since WP-2222.  Every later fit holds this
        result fixed, so its error reaches all of them.  On the simulated
        pair of ``examples/guides/calibrate.py`` the sample's size and strain
        land 2.9 and 2.4 esd from the truth with no closing stage anywhere,
        1.3 and 0.8 esd with it in the calibration alone, and 0.3 and 0.4
        esd with it in the sample fit too (WP-2222, ruled 2026-11-19).
        For the same reason its stages stop on the solver's 1e-9 rather than
        the shift test (``shift_over_esd_tol=None``, WP-2317 R6)."""
        return cls(closing_window_tol=CLOSING_WINDOW_TOL, shift_over_esd_tol=None, stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("zero_disp", ["instrument.zero_shift",
                                "instrument.geometry.sample_displacement",
                                PRIMARY_WAVELENGTH]),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
            Stage("lines_axial", ["instrument.source.lines.*.weight",
                                  "instrument.geometry.axial_sl"],
                  tie_axial_ratios="auto"),
            Stage("biso", list(_DISPLACEMENT_GLOBS)),
        ])

    @classmethod
    def lab_sample_refine(cls) -> "RefinementPlan":
        """The old name of :meth:`sample_refine`, which it raises naming (WP-2358)."""
        return PLAN_PRESETS[current_preset("lab_sample_refine")]()

    @classmethod
    def lab_calibrate(cls) -> "RefinementPlan":
        """The old name of :meth:`instrument_calibrate`, which it returns (WP-2358).

        It warns (:data:`DEPRECATED_PRESETS`).
        """
        _warn_deprecated("lab_calibrate")
        return cls.instrument_calibrate()

    @classmethod
    def sample_refine(cls) -> "RefinementPlan":
        """Refine a *sample* against a **calibrated, frozen instrument**
        (the calibrate-on-standard → freeze → refine-sample workflow; see
        ``rietx.io.instrument_profile``).

        Only sample-side parameters move: scale/background, specimen
        displacement (a property of the mount, not the instrument), cell,
        the four sample broadening terms (Lorentzian + Gaussian size/strain
        — the instrument U V W X Y stay at their calibrated values), then
        Biso.  Never frees zero, axial ratios or emission-line weights."""
        return cls(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("disp", ["instrument.geometry.sample_displacement"]),
            Stage("cell", list(_CELL_GLOBS)),
            # Stephens anisotropic strain (WP-0503) is freed *in* the
            # sample-broadening stage, not after it.  A microstrain block locks
            # lor_strain — its isotropic direction is that same column — so a
            # later stage would leave the isotropic width unrefined right up to
            # the moment four correlated patterns are turned on at once, which
            # is the worst possible starting point.  The glob matches only
            # phases that declared a block, and the seed puts an all-zero one
            # on the isotropic ray (Λ ∝ √Σ has unbounded slope at Σ = 0).
            Stage("sample_profile", list(_SAMPLE_PROFILE_GLOBS),
                  strain_seed=STRAIN_SEED_PPM),
            Stage("biso", list(_DISPLACEMENT_GLOBS)),
            *_own(_ROUGHNESS_STAGE),
        ])

    @classmethod
    def series_sample_refine(cls) -> "RefinementPlan":
        """The typical temperature series: each pattern's specimen refined
        against an instrument **calibrated once and held** (WP-2301; the
        name is the maintainer's, 2026-12-05).

        It frees the scale and background, the specimen displacement, the
        cell, then the specimen's own broadening (``sample_refine``'s
        ``disp`` and ``sample_profile`` stages).  It frees no other
        ``instrument.`` path: not the zero shift, the five profile terms, the
        axial ratios or the emission-line weights.  A path no stage frees
        keeps the value the caller's models carry on every pattern of a
        series and on every rung of its ladder (series rule 6), so the
        instrument stays where the calibration put it.

        The displacement is freed because it is a property of the mount, not
        the instrument (``sample_refine``'s reason): a calibration on a
        standard measured the standard's mount, and a heating stage moves the
        specimen's height with temperature.  On a capillary the glob matches
        nothing, since the capillary geometry locks it.  No displacement
        parameter (Biso) and no roughness stage: the series default frees no
        structural parameter either, so the preset differs from it only in
        which widths belong to the instrument.  A caller who wants Biso per
        pattern writes a plan with that stage.

        The practice it follows: each program surveyed calibrates the setup
        and keeps a fixed parameter fixed across a series
        (``docs/practice.md`` § Sequential refinement).  The widths stay
        free because a change in the specimen with temperature (a growing
        strain, a small distortion first seen as broadening) needs somewhere
        to go: on WP-2081's CuCr₂O₄ ramp, routes holding every width moved
        the transition, and routes freeing the sample widths did not
        (development data, so evidence against a route and never proof of
        one).

        A preset the caller chooses, never a default: whether the setup
        held still through the experiment is a fact outside the pattern
        (series rule 4).  The esds it reports are conditional on the held
        instrument, as every fit's are on what it holds.

        Its likeliest misuse is ``declare="series_sample_refine"``, since
        series rule 4 calls a preset a bundle of declarations: the series and
        joint calls refuse it and name ``plan=``.  An uncalibrated instrument
        passed in is held all the same, so calibrate first."""
        return cls(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("disp", ["instrument.geometry.sample_displacement"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("sample_profile", list(_SAMPLE_PROFILE_GLOBS),
                  strain_seed=STRAIN_SEED_PPM),
        ])

    @classmethod
    def profile_only(cls) -> "RefinementPlan":
        """Cell and profile with no structural parameter: the Le Bail plan.

        The first stage frees each phase's scale beside the background.
        In Rietveld mode the scale carries every peak's height, so the
        profile cannot be refined without it (ruled by the maintainer,
        2026-12-07, WP-2320).  Le Bail and Pawley force-fix the scale
        (``refine.mode_fixed_path``), so the runner drops it there and those
        fits are unchanged.  The stage keeps its name for that reason."""
        return cls(stages=[
            Stage("bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("zero", ["instrument.zero_shift"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
        ])

    @classmethod
    def magnetic_width(cls) -> "RefinementPlan":
        """The three-step order for a **magnetic** broadening term (WP-1343).

        The moment with the widths held, then the widths freed beside the
        converged moment (staging is cumulative, so the moment keeps
        refining; it is not held), then the same set as the last stage.  The
        stage list itself is :data:`MAGNETIC_WIDTH_STAGE_PATHS`.  The moment
        is fitted twice, with the widths held and with them free, and
        ``RefinementResult.magnetic_width_rungs`` keeps both fits, with no
        verdict.

        Continues from a converged nuclear fit rather than replacing one: it
        frees no cell, no coordinate and no instrument width, because the
        confound this order exists to avoid is between the moment and the
        magnetic width and adding a third competitor for the same peak height
        would not be staging.

        Steps 2 and 3 free **both** width terms — see
        ``MAGNETIC_WIDTH_STAGE_PATHS`` for why and for what freeing both
        costs.

        **It ends with the closing stage** (:data:`CLOSING_WINDOW_TOL`), as
        every fit whose table frees a magnetic width does unless its caller sets
        ``closing_window_tol=None`` (#1708's ruling, 2026-11-19; #1850).  Step
        2 frees the widths from zero, so their windows are sized at
        ``MAGNETIC_SIZING_FLOOR``, and only a recompile at the width reached
        takes the clipping back out: on #1850's MnF₂ repro the moment lands
        0.12 plain esd from the closing-stage answer without it, and a
        one-stage plan freeing the same globs 0.25; with it the two agree to
        0.000 (``tests/test_magnetic_width_closing.py``).
        """
        names = ("moment", "magnetic_width", "moment_and_width")
        # no step seeds: step 2 frees the widths from their zero floor, where
        # their column is the physical one (``MAGNETIC_WIDTH_STAGE_PATHS``
        # has the measurement that retired the 0.05° seed, WP-1938)
        return cls(stages=[Stage(name, list(paths))
                           for name, paths
                           in zip(names, MAGNETIC_WIDTH_STAGE_PATHS,
                                  strict=True)])

    @classmethod
    def pawley_default(cls) -> "RefinementPlan":
        """Pawley whole-pattern plan: cell + profile, same order as
        :meth:`profile_only`.  The per-hkl intensities are *not* named globs —
        they are refined as an implicit block every stage (see
        ``model.forward.PawleyBlock``), so no ``turn_on`` frees them."""
        return cls(stages=[
            Stage("bkg", ["instrument.background.*"]),
            Stage("zero", ["instrument.zero_shift"]),
            Stage("cell", list(_CELL_GLOBS)),
            Stage("profile_w", ["instrument.profile.w"]),
            Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                              "instrument.profile.x", "instrument.profile.y"]),
        ])


class _PlanFactory:
    """One entry of :data:`PLAN_PRESETS`: the builder, and ``.stages`` refusing.

    The registry maps a name to the function that *builds* the plan, never to a
    plan, because :class:`RefinementPlan` is a mutable dataclass meant to be
    edited — a shared instance in a module-level dict would let one caller's
    edit reach every later caller.  That is the right trade and it has a cost:
    ``PLAN_PRESETS["mccusker_default"].stages`` is the obvious keystroke and it
    answered ``'function' object has no attribute 'stages'``, which names
    neither the registry nor the call (WP-1110 item 4).

    So the value is a callable that says so.  ``functools.update_wrapper``
    carries the builder's ``__name__``, ``__doc__``, ``__module__`` and
    ``__wrapped__``, so ``help()``, ``inspect.signature`` and ``inspect.getdoc``
    reach the classmethod exactly as before — the round behind this WP had an
    agent leave for the source because a wrapper *without* ``wraps`` showed it
    the wrapper instead of the thing.
    """

    def __init__(self, build):
        functools.update_wrapper(self, build)
        self._build = build

    def __call__(self) -> RefinementPlan:
        return self._build()

    def __repr__(self) -> str:
        return f"<plan preset {self.__name__!r}: call it to build a RefinementPlan>"

    def __getattr__(self, name: str):
        if name in {f.name for f in dataclasses.fields(RefinementPlan)}:
            raise AttributeError(
                f"PLAN_PRESETS[{self.__name__!r}] is the function that builds "
                f"the plan, not the plan, so it has no {name!r}: call it — "
                f"PLAN_PRESETS[{self.__name__!r}]() — and read .{name} off "
                "what comes back. Each call returns a fresh RefinementPlan, "
                "because a plan is a mutable dataclass you are meant to edit.")
        raise AttributeError(name)


PLAN_PRESETS = {
    name: _PlanFactory(build) for name, build in {
        "mccusker_default": RefinementPlan.mccusker_default,
        "mccusker_structural": RefinementPlan.mccusker_structural,
        "magnetic_structural": RefinementPlan.magnetic_structural,
        "lab_bragg_brentano": RefinementPlan.lab_bragg_brentano,
        "instrument_calibrate": RefinementPlan.instrument_calibrate,
        "sample_refine": RefinementPlan.sample_refine,
        "series_sample_refine": RefinementPlan.series_sample_refine,
        "profile_only": RefinementPlan.profile_only,
        "pawley_default": RefinementPlan.pawley_default,
        "magnetic_width": RefinementPlan.magnetic_width,
    }.items()
}

#: A preset's old name -> the name it runs as, with a warning (WP-2358 R2).
#: Not in :data:`PLAN_PRESETS`, so no menu or ``capabilities()`` offers it.
DEPRECATED_PRESETS: dict[str, str] = {"lab_calibrate": "instrument_calibrate"}

#: A preset's old name -> the name to write.  It is refused, naming that one
#: (WP-2358 R4, by the ruling of 2026-11-23 on renames).
RENAMED_PRESETS: dict[str, str] = {"lab_sample_refine": "sample_refine"}

#: Both, for a stored document, which always opens: a reader maps an old name
#: and says nothing, since nobody is writing it now.
STORED_PRESET_NAMES: dict[str, str] = {**DEPRECATED_PRESETS, **RENAMED_PRESETS}


def _warn_deprecated(name: str) -> None:
    warnings.warn(f"the plan preset {name!r} is now "
                  f"{DEPRECATED_PRESETS[name]!r}, which this call runs; the old "
                  "name will be removed", FutureWarning, stacklevel=3)


def current_preset(name: str) -> str:
    """The preset ``name`` stands for today: itself, unless it is an old name.

    An old name in :data:`DEPRECATED_PRESETS` warns, and one in
    :data:`RENAMED_PRESETS` is refused.  Every verb that takes a preset's name
    reads it through here.
    """
    if name in RENAMED_PRESETS:
        raise ValueError(f"the plan preset {name!r} is renamed: write "
                         f"{RENAMED_PRESETS[name]!r}")
    if name in DEPRECATED_PRESETS:
        _warn_deprecated(name)
        return DEPRECATED_PRESETS[name]
    return name


#: (preset name, mode) -> the preset :func:`resolve_plan` runs in its place.
#: Data, so the manual's plan page can say what each name runs as without a
#: second copy of the mapping (WP-1981).
_MODE_SUBSTITUTES: dict[tuple[str, str], str] = {
    ("mccusker_default", "lebail"): "profile_only",
    ("mccusker_default", "pawley"): "pawley_default",
}

#: (preset name, geometry kind) -> (globs freed, globs held) in the stage that
#: frees the zero, under every mode the name runs as (WP-2015; Yue's ruling of
#: 2026-11-16 on question 7 replaced the maintainer's B7 of 2026-10-19, which
#: freed both).  Data for the same reason as :data:`_MODE_SUBSTITUTES`: the
#: plan page says what each name runs as.
#:
#: A Bragg-Brentano specimen's displacement moves every peak by -(2s/R)*cos(theta)
#: (Wilson 1963), the dominant lab-goniometer error, and the zero is a constant
#: shift that, refined with it, is a near-exact degeneracy (Rowles 2021,
#: J. Appl. Cryst. 54, §3.4.1; McCusker et al. 1999, §5): on SRM 660c the pair
#: gave the cell a 2.7x larger esd and ``HIGH_CORRELATION``, on fluorapatite and
#: SRM 1976a 11-13x and ``FLAT_DIRECTION``.  So the default frees the
#: displacement *in place of* the zero, which stays at the instrument's stated
#: value (a calibrated zero is measured outside the sample, Cline et al. 2015,
#: J. Res. NIST 120, §6), and never both.  Nothing else of
#: ``lab_bragg_brentano`` comes with it: the Ka2 ratio and the axial ratios
#: stay at the caller's values.  An unstated geometry, a capillary and a
#: transmission plate swap nothing, so they run the name as it stands.
#:
#: That ruling names ``mccusker_default``.  Yue widened it to the three names
#: after it on 2026-12-26 (issue #1409 item 8, WP-2369), so that a cell does
#: not depend on which general preset was typed.  The two presets that free
#: both offsets are absent: ``instrument_calibrate`` holds a
#: certified cell, which is what separates the pair, and ``lab_bragg_brentano``
#: is for an offset pinned outside the fit.
_GEOMETRY_SWAPS: dict[tuple[str, str], tuple[tuple[str, ...], tuple[str, ...]]] = {
    (name, "bragg_brentano"): (
        ("instrument.geometry.sample_displacement",), ("instrument.zero_shift",))
    for name in ("mccusker_default", "mccusker_structural", "profile_only",
                 "pawley_default")
}

#: The glob naming the stage a geometry's swap acts in.
_ZERO_GLOB = "instrument.zero_shift"


def _with_geometry_swap(plan: RefinementPlan, freed: tuple[str, ...],
                        held: tuple[str, ...]) -> RefinementPlan:
    """``plan`` with ``freed`` in the stage that frees the zero and ``held`` out.

    The stage is renamed ``displacement`` once the zero has left it.  Every
    preset a name in :data:`_GEOMETRY_SWAPS` runs as frees the zero in a stage
    of its own, and a test holds each of them to it, so a preset without one
    is a ``ValueError`` here rather than a swap that went nowhere.
    """
    for i, stage in enumerate(plan.stages):
        if _ZERO_GLOB in stage.turn_on:
            stages = list(plan.stages)
            turn_on = [g for g in stage.turn_on if g not in held]
            turn_on += [g for g in freed if g not in turn_on]
            stages[i] = dataclasses.replace(
                stage, name="displacement", turn_on=turn_on)
            return dataclasses.replace(plan, stages=stages)
    raise ValueError(f"no stage of this plan frees {_ZERO_GLOB!r}, so the "
                     f"geometry's {list(freed)} has no stage to join")


def resolve_plan(plan: "RefinementPlan | PlanSpec | str", mode: Mode,
                 geometry: str | None = None) -> RefinementPlan:
    """A preset name, a plan or its serializable mirror, as a concrete plan.

    ``"mccusker_default"`` is the name every caller passes without thinking, and
    it means something different per mode: Le Bail has no structure to refine so
    it becomes ``profile_only``, and Pawley refines its intensities off-table so
    it becomes ``pawley_default``.  That mapping decides what actually ran, so it
    lives here beside the registry rather than in each caller — four now want it
    (``Refinement.fit``, ``sequential``, ``agent``, and the GUI, which must show
    a user the stages that a run *will* have before it starts).

    **A ``PlanSpec`` is converted here rather than tolerated** (WP-1110 item 15).
    It is what a project file, a history header and an agent request each hold,
    so a caller reading one back and passing it to ``fit`` is the ordinary
    thing to do — and until this line it *appeared to work*, because
    ``PlanSpec``/``StageSpec`` share every field name with the dataclasses and
    the plan is only ever read.  Measured on this tree: a five-stage
    ``profile_only`` fit driven by a ``PlanSpec`` returned a bit-identical
    answer to the same fit driven by the plan.  That is an accident of two
    types agreeing, not a contract, and it ends the first time a stage grows a
    field or a consumer calls a method; converting states it instead.
    ``PlanSpec._accept_the_dataclass`` is this crossing in the other direction.

    **The declared geometry picks too** (WP-2015).  ``geometry`` is the
    instrument's ``Geometry.kind``; a name in :data:`_GEOMETRY_SWAPS`
    under that kind frees its globs in the zero's stage *in place of* the
    zero, after the mode's substitution, so a Le Bail or Pawley run of
    ``"mccusker_default"`` swaps too, and ends on the plan ``profile_only``
    or ``pawley_default`` runs under that geometry.  ``None`` makes no claim and swaps nothing, which is what a
    caller without an instrument passes.  A plan object or a ``PlanSpec`` is
    run as given: only a name is resolved.
    """
    if isinstance(plan, PlanSpec):
        return plan.to_plan()
    if isinstance(plan, RefinementPlan):
        return plan
    if not isinstance(plan, str):
        # refused here, before any work, for every caller at once (WP-2335,
        # carried by WP-2341): ``fit(plan=None)`` reached the first stage loop
        # as an AttributeError naming ``.stages``, which says nothing of the fix
        raise TypeError(
            f"plan={plan!r} is not a plan; plan takes a preset name "
            f"({', '.join(repr(n) for n in sorted(PLAN_PRESETS))}), a "
            "RefinementPlan or a PlanSpec. To run one stage of your own "
            "without a plan, call ref.run_stage(data, rx.Stage('mine', [...])).")
    plan = current_preset(plan)
    name = _MODE_SUBSTITUTES.get((plan, mode), plan)
    try:
        built = PLAN_PRESETS[name]()
    except KeyError:
        raise ValueError(f"unknown plan preset {plan!r}; "
                         f"available: {sorted(PLAN_PRESETS)}") from None
    swap = _GEOMETRY_SWAPS.get((plan, geometry)) if geometry else None
    return _with_geometry_swap(built, *swap) if swap else built


@dataclass(frozen=True)
class PlanInfo:
    """What a preset is for, in the words a chooser needs.

    Beside the registry rather than in a UI, a docs page or a capabilities
    module, because every one of those consumers needs the same four facts and
    the presets are what they describe: a preset added without a row here is a
    preset nobody can be told when to use.  ``tests/test_params_surface.py``
    fails on a missing or extra key (the WP-0602 registry-meta-test pattern).

    ``modes`` is plural
    because ``profile_only`` is both the Le Bail plan and the way to fit a
    profile in Rietveld mode without touching the structure.

    Attributes
    ----------
    title
        The preset's name in plain words.
    description
        What the preset does.
    modes
        The modes of a fit it suits, such as ``rietveld`` or ``lebail``.
    when_to_use
        When to choose it.
    """

    title: str
    description: str
    modes: tuple[Mode, ...]
    when_to_use: str


#: Per-preset guidance.  Keys are held in bijection with PLAN_PRESETS by a test.
PLAN_INFO: dict[str, PlanInfo] = {
    "mccusker_default": PlanInfo(
        title="Standard (profile only)",
        description=(
            "The IUCr guideline's turn-on order (McCusker et al., 1999). It "
            "frees the scale and background, then the zero shift, then the "
            "lattice parameters, then the profile widths. Every structural "
            "parameter stays fixed. On a stated Bragg-Brentano geometry the "
            "specimen displacement refines in place of the zero shift."),
        modes=("rietveld",),
        when_to_use=(
            "A known structure after a Pawley fit of the same data has set "
            "the profile. Hold that profile with `Refinement.hold`, or this "
            "plan frees its widths and peak offset again. On a calibrated "
            "instrument, use `sample_refine` instead. Return to this plan "
            "whenever a structural refinement has gone wrong, because it "
            "converges the parameters everything else depends on. In a "
            "mixture it gives every phase the same peak widths. For weight "
            "fractions, choose the background first, then free a size "
            "(`lor_size`) for each main phase as the quantification guide "
            "shows."),
    ),
    "mccusker_structural": PlanInfo(
        title="Standard + structure",
        description=(
            "The standard order continued into the structure. It frees the "
            "atomic coordinates along the directions the site symmetry leaves "
            "free. Displacement parameters follow (Biso, or the anisotropic "
            "tensor each site declares). Then come preferred orientation "
            "(March-Dollase or spherical-harmonics texture), extinction and "
            "surface roughness, where the structure declares them. On a stated "
            "Bragg-Brentano geometry the specimen displacement refines in "
            "place of the zero shift."),
        modes=("rietveld",),
        when_to_use=(
            "A structure worth refining against data good enough to carry it. "
            "Set and hold the profile first, as for `mccusker_default`."),
    ),
    "magnetic_structural": PlanInfo(
        title="Standard + structure + magnetic moments",
        description=(
            "The structural order with the magnetic moments refined from the "
            "start. After the scale and background, the moment moduli refine "
            "alone, then every moment degree of freedom, moduli and "
            "directions. The zero shift, lattice parameters, widths, "
            "coordinates and displacement parameters follow as in "
            "`mccusker_structural`. The moments keep refining in every later "
            "stage, because staging is cumulative."),
        modes=("rietveld",),
        when_to_use=(
            "A magnetic phase refined together with its nuclear structure: "
            "the final joint fit of a stated magnetic structure, or a nuclear "
            "model that has not converged with the moment present. Freeing "
            "the moments before the coordinates keeps a coordinate or a "
            "displacement parameter from absorbing magnetic intensity a held "
            "moment leaves unexplained. Declare the moments and their symmetry "
            "first; a supercell statement needs its anti-translation ties."),
    ),
    "lab_bragg_brentano": PlanInfo(
        title="Lab diffractometer (one pass)",
        description=(
            "Bragg-Brentano flat-plate order. The specimen displacement joins "
            "the zero shift. The transparency stays fixed. The axial "
            "(Finger-Cox-Jephcoat) ratio S/L refines with the emission-line "
            "weights. Swapping S/L and H/L leaves the pattern unchanged, so "
            "only one number refines. Where H/L is 0 it follows S/L. An H/L "
            "you set stays at its value."),
        modes=("rietveld",),
        when_to_use=(
            "A lab pattern where something outside the fit pins the zero shift "
            "or the specimen displacement, such as a calibrated goniometer or "
            "an internal standard. This plan frees both in one stage. Unpinned, "
            "they are collinear with the lattice parameters. "
            "`mccusker_default` and `mccusker_structural` free the zero shift, "
            "and on a stated "
            "Bragg-Brentano geometry the specimen displacement in its place, "
            "never both and never the emission-line weights or S/L. This plan "
            "refines specimen and instrument effects together, so read the "
            "correlation guards before quoting a width."),
    ),
    "instrument_calibrate": PlanInfo(
        title="Calibrate the instrument on a standard",
        description=(
            "Step 1 of two: calibrate, then refine samples. It refines the zero "
            "shift, the specimen displacement and the instrument's peak widths "
            "on a standard whose certified cell you fixed, as "
            "`Structure.from_standard` does. With a custom wavelength it "
            "refines that too, against the fixed cell. A tube's wavelength "
            "stays put. So does one beside a cell you left unfixed, and the "
            "result says so. Swapping the axial ratios S/L and H/L leaves the "
            "pattern unchanged, so only one number refines. If you know the "
            "receiving slit's height, set H/L to half of it over the goniometer radius "
            "first, and S/L refines alone. Where H/L is 0 it follows S/L. It ends "
            "with the closing stage, because every later fit inherits the "
            "calibration's error."),
        modes=("rietveld", "pawley"),
        when_to_use=(
            "A standard (LaB6, Si or corundum), once per instrument "
            "configuration, in the laboratory or on a synchrotron. For a "
            "standard whose atoms you do not know, use Pawley mode. Follow it "
            "with `save_instrument_profile`."),
    ),
    "sample_refine": PlanInfo(
        title="Refine a sample on a calibrated instrument",
        description=(
            "Step 2 of two, after a calibration. The instrument profile stays "
            "at its calibrated values. Only the specimen's own broadening "
            "refines (size and strain, isotropic or Stephens-anisotropic). It "
            "combines with the instrument's by adding Gaussian variances and "
            "Lorentzian widths."),
        modes=("rietveld",),
        when_to_use=(
            "Any specimen measured on a calibrated instrument. This is the "
            "only plan whose size and strain values mean what they say, "
            "because an uncalibrated fit absorbs the instrument into them."),
    ),
    "series_sample_refine": PlanInfo(
        title="Series: refine each specimen",
        description=(
            "The typical temperature series. The instrument stays where its "
            "calibration put it on every pattern: the zero shift, the five "
            "profile terms, the axial ratios and the emission-line weights. "
            "Each pattern refines its scale and background, the specimen "
            "displacement on a flat plate, then its lattice parameters, then "
            "the specimen's own broadening (size and strain, isotropic or "
            "Stephens-anisotropic)."),
        modes=("rietveld", "lebail", "pawley"),
        when_to_use=(
            "A series measured on an unchanged instrument, such as a "
            "temperature ramp. Calibrate the "
            "instrument first, on a standard with `instrument_calibrate` or on chosen "
            "patterns of the series, and pass the calibrated instrument to "
            "`refine_sequential`. The widths stay free so that a change in the "
            "specimen has somewhere to go. The esds are conditional on the "
            "held instrument."),
    ),
    "profile_only": PlanInfo(
        title="Cell + profile, no structure",
        description=(
            "Background, zero shift, lattice parameters and widths. On a "
            "stated Bragg-Brentano geometry the specimen displacement refines "
            "in place of the zero shift. Every "
            "structural parameter stays fixed. In Rietveld mode the first "
            "stage also refines each phase's scale. In Le Bail mode, the "
            "plan extracts the per-hkl intensities by "
            "iterated partitioning instead of computing them from a "
            "structure."),
        modes=("lebail", "rietveld"),
        when_to_use=(
            "A known lattice with an unknown structure, or one you do not trust. Use it "
            "for indexing checks, for intensities to feed structure solution, "
            "or for a lattice parameter and width measurement that does not "
            "depend on any structural model. Le Bail mode needs a cell and peak "
            "widths near the answer. From any other start use `pawley_default`."),
    ),
    "pawley_default": PlanInfo(
        title="Pawley whole-pattern",
        description=(
            "The same order as the Le Bail plan, with the same choice of zero "
            "shift or specimen displacement. The per-hkl intensities "
            "refine inside the least squares, so they carry esds. No "
            "restraint splits an overlapped group, and its members' esds say "
            "how well the data split it. The plan frees no axial divergence, "
            "which pulls the low-angle peaks down in 2θ."),
        modes=("pawley",),
        when_to_use=(
            "The first fit without a structure, for a cell or widths from a "
            "rough start. Also intensities that need uncertainties, for "
            "structure solution or a peak-shape study. `RefinementResult.overlap_groups` lists the "
            "reflections too close to measure apart, with each group's summed "
            "intensity and its esd. For an accurate cell, give the instrument "
            "its calibrated axial divergence first, or ask `Refinement.suggest` "
            "whether the data call for `instrument.geometry.axial_sl`."),
    ),
    "magnetic_width": PlanInfo(
        title="Magnetic broadening (three steps)",
        description=(
            "The turn-on order for a phase whose magnetic peaks are broader "
            "than its nuclear peaks. The first stage refines the moment with "
            "the magnetic widths held. The second frees the widths "
            "beside the converged moment, and the moment keeps refining "
            "because staging is cumulative. The third frees both together and "
            "runs to the final tolerance. The plan frees nothing else. The "
            "moment and the width confound each other, since both lower the "
            "calculated magnetic peak's height. This order brings the moment "
            "into the width stage already converged. It ends with the closing "
            "stage, because a width freed from zero is drawn on windows sized "
            "for a narrower peak. Any fit whose table frees a magnetic width "
            "does, unless the plan sets `closing_window_tol=None`."),
        modes=("rietveld",),
        when_to_use=(
            "After a magnetic structure has converged and "
            "`MAGNETIC_WIDTH_UNMODELLED` says its magnetic reflections fit too "
            "narrow. The plan frees both width terms, because the dataset "
            "decides which of the two carries the effect. Expect the other "
            "term back unmeasured. Expect the last stage to report `max_iter` "
            "in that case, since the solver keeps walking a direction the data "
            "cannot constrain. The moment is fitted with the widths held and "
            "again with them free, and `RefinementResult.magnetic_width_rungs` "
            "holds both fits."),
    ),
}


@dataclass(frozen=True)
class ParameterFamily:
    """One family of parameters and where the presets free it.

    ``globs`` are :data:`rietx.help.PARAMETER_HELP` keys, so a family says
    nothing about a name that the help entries do not already define, and
    ``tests/test_params_surface.py`` holds the families to a partition of those
    keys.  ``place`` is the family's rank in the order every preset frees its
    families in, counted from 1.  McCusker, Von Dreele, Cox, Louër & Scardi
    (1999, J. Appl. Cryst. 32, 36-50, §§ 5 and 7) give the outline: scale, then
    cell and 2θ correction together, peak width, asymmetry, positions, thermal
    parameters.  The finer steps are rietx's.  Two families share a place where
    no preset frees both.  No preset frees both the axial terms and the sample
    broadening either, and that order (6 before 7) is rietx's too, against the
    paper's width before asymmetry.  ``None`` means no
    preset frees the family in a staged order, so it has no established place.

    ``joins`` is where :func:`plan_from_flags` frees such a family when a caller
    flags it: the place of the families it acts beside (a capillary offset moves
    peaks, so it joins the zero shift).  ``None`` there puts it after every
    placed family.  It is rietx's own grouping and no source states it.
    """

    name: str
    globs: tuple[str, ...]
    place: int | None
    source: str
    joins: float | None = None


_PRESETS = "the presets' stage order"
_UNPLACED = "freed by no preset"

#: The order the presets free each parameter family in (WP-2341 task A6).  A
#: fit with no plan named frees the flagged rows in it (:func:`plan_from_flags`).
#: Under a plan the caller named it is advice only (ruled 2026-12-07): a row set
#: to refine that such a plan never frees is refused, never slotted into a stage.
PARAMETER_FAMILY_ORDER: tuple[ParameterFamily, ...] = (
    ParameterFamily("scale and background",
                    ("phases.*.scale", "instrument.background.c*",
                     "instrument.background.h*",
                     "instrument.background.scale", "instrument.background.air"),
                    1, _PRESETS),
    ParameterFamily("zero shift and specimen displacement",
                    ("instrument.zero_shift",
                     "instrument.geometry.sample_displacement"),
                    2, _PRESETS),
    ParameterFamily("lattice parameters",
                    ("phases.*.cell.a", "phases.*.cell.b", "phases.*.cell.c",
                     "phases.*.cell.alpha", "phases.*.cell.beta",
                     "phases.*.cell.gamma"),
                    3, _PRESETS),
    ParameterFamily("modulation vector",
                    ("phases.*.modulation.vectors.*.q*",), 3, _PRESETS),
    ParameterFamily("Caglioti W", ("instrument.profile.w",), 4, _PRESETS),
    ParameterFamily("peak width and shape",
                    ("instrument.profile.u", "instrument.profile.v",
                     "instrument.profile.x", "instrument.profile.y"),
                    5, _PRESETS),
    ParameterFamily("emission-line weights and axial divergence",
                    ("instrument.source.lines.*.weight", "instrument.geometry.axial_sl"),
                    6, _PRESETS),
    ParameterFamily("additive non-Bragg components",
                    ("instrument.extra_components.*.position",
                     "instrument.extra_components.*.height",
                     "instrument.extra_components.*.fwhm",
                     "instrument.extra_components.*.center",
                     "instrument.extra_components.*.area",
                     "instrument.extra_components.*.eta"),
                    6, _PRESETS),
    ParameterFamily("sample broadening",
                    ("phases.*.lor_size", "phases.*.lor_strain",
                     "phases.*.gauss_size", "phases.*.gauss_strain",
                     "phases.*.microstrain.s*", "phases.*.microstrain.dof.*"),
                    7, _PRESETS),
    ParameterFamily("atomic coordinates",
                    ("phases.*.atoms.*.x", "phases.*.atoms.*.y", "phases.*.atoms.*.z",
                     "phases.*.atoms.*.dof.*",
                     "phases.*.distortion_modes.modes.*.amplitude"),
                    8, _PRESETS),
    ParameterFamily("displacement parameters",
                    ("phases.*.atoms.*.biso", "phases.*.atoms.*.u11",
                     "phases.*.atoms.*.u22", "phases.*.atoms.*.u33",
                     "phases.*.atoms.*.u12", "phases.*.atoms.*.u13",
                     "phases.*.atoms.*.u23", "phases.*.atoms.*.adp.*"),
                    9, _PRESETS),
    ParameterFamily("preferred orientation and texture",
                    ("phases.*.preferred_orientation.r", "phases.*.texture.*"),
                    10, _PRESETS),
    ParameterFamily("extinction", ("phases.*.extinction",), 11, _PRESETS),
    ParameterFamily("surface roughness",
                    ("instrument.geometry.surface_roughness.a",
                     "instrument.geometry.surface_roughness.b",
                     "instrument.geometry.surface_roughness.c",
                     "instrument.geometry.surface_roughness.tau"),
                    12, _PRESETS),
    ParameterFamily("magnetic moments",
                    ("phases.*.atoms.*.moment.crystalaxis_*",
                     "phases.*.atoms.*.moment.dof*"),
                    None, "the two magnetic presets free them in orders of their own",
                    joins=1.5),
    ParameterFamily("magnetic broadening",
                    ("phases.*.magnetic_lor_size", "phases.*.magnetic_lor_strain"),
                    None, "the `magnetic_width` preset frees them after the moments",
                    joins=7),
    ParameterFamily("site occupancy", ("phases.*.atoms.*.occ",), None, _UNPLACED),
    ParameterFamily("wavelength", ("instrument.source.lines.*.wavelength",),
                    None, _UNPLACED, joins=3),
    ParameterFamily("polarisation", ("instrument.polarization",), None, _UNPLACED),
    ParameterFamily("other peak-position corrections",
                    ("instrument.geometry.sample_transparency",
                     "instrument.geometry.capillary_offset_along_beam",
                     "instrument.geometry.capillary_offset_across_beam"),
                    None, _UNPLACED, joins=2),
    ParameterFamily("axial divergence, second term", ("instrument.geometry.axial_hl",),
                    None, _UNPLACED, joins=6),
    ParameterFamily("monochromator box",
                    ("instrument.profile.box_a", "instrument.profile.box_b"),
                    None, _UNPLACED, joins=5),
    ParameterFamily("time-of-flight calibration",
                    ("instrument.source.difc", "instrument.source.difa",
                     "instrument.source.tzero", "instrument.source.difb"),
                    None, _UNPLACED, joins=2),
    ParameterFamily("time-of-flight peak profile",
                    ("instrument.source.profile_tof.alpha0",
                     "instrument.source.profile_tof.alpha1",
                     "instrument.source.profile_tof.beta0",
                     "instrument.source.profile_tof.beta1",
                     "instrument.source.profile_tof.sig0",
                     "instrument.source.profile_tof.sig1",
                     "instrument.source.profile_tof.sig2",
                     "instrument.source.profile_tof.gam0",
                     "instrument.source.profile_tof.gam1",
                     "instrument.source.profile_tof.gam2"),
                    None, _UNPLACED, joins=5),
    ParameterFamily("incident spectrum", ("instrument.source.incident_spectrum.p*",),
                    None, _UNPLACED, joins=1),
    ParameterFamily("peak equations",
                    ("instrument.peak_equations.*.*", "phases.*.peak_equations.*.*"),
                    None, _UNPLACED),
    ParameterFamily("parent-cell strain", ("phases.*.parent_cell.strain.*",),
                    None, _UNPLACED, joins=3),
    ParameterFamily("rigid bodies",
                    ("phases.*.rigid_bodies.*.origin.x", "phases.*.rigid_bodies.*.origin.y",
                     "phases.*.rigid_bodies.*.origin.z",
                     "phases.*.rigid_bodies.*.origin.dof.*",
                     "phases.*.rigid_bodies.*.rotation.*",
                     "phases.*.rigid_bodies.*.torsions.*.twist",
                     "phases.*.rigid_bodies.*.zmatrix.*.r",
                     "phases.*.rigid_bodies.*.zmatrix.*.angle",
                     "phases.*.rigid_bodies.*.zmatrix.*.dihedral"),
                    None, _UNPLACED, joins=8),
    ParameterFamily("named variables", ("vars.*",), None, _UNPLACED),
)


#: What a flag-driven stage is called, by the place it frees.
_FLAG_STAGE_NAMES: dict[float, str] = {
    1: "scale_bkg", 1.5: "moments", 2: "positions", 3: "cell", 4: "profile_w",
    5: "profile", 6: "lines_axial", 7: "sample_profile", 8: "coordinates",
    9: "displacement", 10: "preferred_orientation", 11: "extinction",
    12: "roughness", math.inf: "others"}


def _flag_place(rows: Iterable[str]) -> float:
    """The earliest place among ``rows``, last where no family places any."""
    places = [math.inf]
    for row in rows:
        family = next((f for f in PARAMETER_FAMILY_ORDER
                       if any(fnmatch.fnmatchcase(row, g) for g in f.globs)), None)
        if family is not None and (place := family.place or family.joins):
            places.append(place)
    return min(places)


def plan_from_flags(paths: Iterable[str],
                    reach: Mapping[str, Sequence[str]] | None = None
                    ) -> RefinementPlan:
    """The stages that free exactly ``paths``, in :data:`PARAMETER_FAMILY_ORDER`.

    What ``Refinement.fit`` runs when no plan is named (WP-2341): the caller's
    flags say *which* parameters refine and this says only *when*.  Every path
    lands in one stage as a literal, so nothing else is freed and nothing is
    dropped; one no family names goes last.  Stages are cumulative, as a
    preset's are (McCusker et al., 1999, J. Appl. Cryst. 32, 36).

    ``reach`` gives the rows each path moves (``ParameterTable.entry_reach``),
    and a path is placed by the earliest of them.  A named variable a scale
    follows is a scale: freed last, it left the scale where it started while
    every other parameter refined, and three standards converged there.
    Without ``reach`` a path is placed by its own name.

    A plan of two stages or more ends with a ``final`` one that frees nothing
    more.  The stage before it solved on peak windows cut at the widths it
    started from, so the answer is solved once more on windows cut at the
    widths it found, as the presets' own last stage does where the model has
    nothing for it to free.  It also starts an axial ratio S/L that stands at
    zero off it again, where the lift would (its ``seed`` asks for a start, and
    :func:`~rietx.model.forward.axial_lift_start` gives the number).  A stage that frees S/L before the sample's
    widths can drive it to zero, where its column vanishes and no later stage
    moves it (:func:`~rietx.model.forward.apertures_to_lift`).  Half of the
    fluorapatite standard's points ended there, the cell 2.5 esd off.  Where the
    data want zero, as corundum's do, the solve returns to it.

    A stage carries what the presets give the same family: the surface-roughness
    seed, the Stephens strain seed, and the moment moduli freed before the
    angles (:meth:`RefinementPlan.magnetic_structural`).
    """
    by_place: dict[float, list[str]] = {}
    moved: dict[str, Sequence[str]] = {}
    for path in paths:
        moved[path] = [path] if reach is None else reach.get(path, [path])
        by_place.setdefault(_flag_place(moved[path]), []).append(path)
    options = {7: {"strain_seed": STRAIN_SEED_PPM}, 12: {"seed": ROUGHNESS_SEED}}
    stages: list[Stage] = []
    for place in sorted(by_place):
        group = by_place[place]
        if place == 1.5 and (moduli := [
                p for p in group
                if any(r.endswith(".moment.dof0") for r in moved[p])]):
            stages.append(Stage("moment_moduli", moduli))
            group = [p for p in group if p not in moduli]
        if group:
            stages.append(Stage(_FLAG_STAGE_NAMES[place], group,
                                **options.get(place, {})))
    if len(stages) > 1:
        from ..model.forward import AXIAL_SL_START

        axial = [p for p in moved if p.endswith(".axial_sl")]
        stages.append(Stage("final", axial, seed=AXIAL_SL_START if axial else 0.0))
    return RefinementPlan(stages=stages)


def _at_zero_floor(limit: tuple[str, float] | None) -> bool:
    """Whether a bound finding's limit is a floor no wider bound can lower.

    A lower limit of exactly 0, and Caglioti W's floor at the Γ_G² clamp
    (``caglioti._MIN_GAMMA_G2``, WP-1938 D7): ``ProfileTCHZ`` raises any W
    bound under the clamp back to it, so "widen the bound" cannot be acted on
    there either.  Such a finding is ``FLOOR_HIT`` (WP-1929).
    """
    from ..model.profiles.caglioti import _MIN_GAMMA_G2

    return (limit is not None and limit[0] == "lower"
            and 0.0 <= limit[1] <= _MIN_GAMMA_G2)


#: what ``FLAT_DIRECTION`` says of a pair and of a group alike
_FLAT_CLAIM = "; the data does not separate them"


@dataclass(frozen=True)
class GuardFinding:
    """One guard hit, as data: which parameters, which number, which code.

    Until v1.0 these were formatted strings, and every consumer that needed a
    part of one had to take it apart again — ``refine._guard_diagnostics`` did
    ``msg.split(" ")[0]`` to recover a path, which silently produced *nothing*
    for a correlation (two paths, no leading one) and so left
    ``Diagnostic.where`` empty on the one finding a client most wants to click.
    A GUI panel reads :attr:`paths` and :attr:`value`; nobody regexes prose.

    ``__str__`` is today's formatted text, byte for byte, because the rendered
    string is what the diagnostics' messages are built from and those are a
    published surface.  Every format string that used to be written at three
    different call sites now lives in one constructor here.

    ``code`` is an **open** vocabulary of strings, deliberately not a ``Literal``
    closed over today's six: WP-1028 adds guards (a stage returning ``converged``
    at Rwp = 7225 %, a ``max_iter`` outcome, an hkl-range refusal), and a closed
    type would have to be reopened for each.  It is the *same* vocabulary as
    ``Diagnostic.code`` rather than a second one — the finding now carries the
    code, so the mapping from guard to diagnostic is data instead of six
    hand-written loops.

    Attributes
    ----------
    code
        Which check fired. It is the same code as the ``Diagnostic`` made from it.
    paths
        The parameters it concerns, by dot-path. For a set of coefficients judged
        together it is the path of what holds them: the atom of a displacement
        tensor, or a phase's ``microstrain`` or ``texture``.
    value
        The number the check read, whose meaning follows from ``code``. It is the
        correlation coefficient for a pair, and the worst width or tensor eigenvalue
        for one that is not physical. A Gaussian width is given squared, in degrees
        squared, and a Lorentzian one in degrees. An anisotropic strain is given as
        its variance σ²(M). ``message`` says which. For a parameter at a bound it is
        the cosine of the angle between the residual and that parameter's column.
        ``None`` where the check has no number.
    message
        The finding as text, which ``str()`` also gives: the parameters it concerns,
        most often with the numbers in brackets. For a parameter at a bound it is the
        dot-path alone. The ``Diagnostic`` made from it has the full sentence.
    detail
        A clause with further evidence, for the diagnostic's own text. Empty for
        most codes.
    limit
        For a parameter at a bound, which bound and its value: ``("lower", 0.0)``.
        ``None`` on every other finding.
    bank
        ``True`` where the finding is in the units of a time-of-flight bank.
        ``None`` elsewhere.
    """

    code: str
    paths: tuple[str, ...]
    value: float | None
    #: identical to the pre-v1.0 list entry
    message: str
    #: Five writers, each read only where its own code builds the
    #: ``Diagnostic`` (WP-1076 wants both ends of a field named):
    #: :meth:`at_bound` and :meth:`tied_at_bound`, read by ``BOUND_HIT`` and
    #: ``FLOOR_HIT`` (WP-1434 gives that finding evidence to carry, WP-1325 a
    #: tied value's), :meth:`nonpositive_strain`, read by
    #: ``STEPHENS_STRAIN_NOT_POSITIVE`` (the intensity share, WP-1467),
    #: :func:`name_floating_origins`, read by ``FLAT_DIRECTION`` and
    #: ``COVARIANCE_DIRECTION_DISCARDED`` (a polar group's origin, WP-2029), and
    #: :meth:`narrow_hump`, read by ``HUMP_TOO_NARROW`` (a bank's hump at
    #: the schema's default width, #1548 round 6).  It
    #: is deliberately not part of :meth:`__str__`, which is the pre-v1.0 text
    #: byte for byte and is what the other diagnostics are built from.
    detail: str = ""
    #: Written by :meth:`at_bound` and :meth:`tied_at_bound`, from
    #: the limit :func:`bound_findings` found the row on, and read there to
    #: pick the code: a floor (:func:`_at_zero_floor`) is ``FLOOR_HIT``,
    #: because a scale or width that cannot go negative is no bound to widen
    #: (WP-1938, WP-1929).
    limit: tuple[str, float] | None = None
    #: Written
    #: only by :meth:`narrow_hump`, always ``True``: since WP-2004 a scan's
    #: hump makes no finding.  ``None`` on every other finding, which never
    #: asked (a bound or a correlation is no "bank" claim).
    bank: bool | None = None

    def __str__(self) -> str:
        return self.message

    # -- constructors: one place per format string ----------------------
    @classmethod
    def correlation(cls, a: str, b: str, rho: float) -> "GuardFinding":
        return cls("HIGH_CORRELATION", (a, b), float(rho),
                   f"{a} ~ {b} (ρ={rho:+.3f})")

    @classmethod
    def _group(cls, code: str, paths: Sequence[str], rho: float, weakest: float,
               claim: str = "") -> "GuardFinding":
        """:meth:`correlation` or :meth:`flat_direction` over three or more
        parameters, joined by pairs past the code's |ρ| (WP-1460).

        ``rho`` is the strongest pair's, signed, and ``weakest`` the smallest
        |ρ| between any two members.  The text gives both, because two members
        can be joined through a third and not to each other.  It spells the
        members as a printed ``where`` does."""
        from ..schemas.results import _compress_paths

        low, high = f"{abs(weakest):.3f}", f"{abs(rho):.3f}"
        span = high if low == high else f"{low} to {high}"
        return cls(code, tuple(paths), float(rho),
                   f"{_compress_paths(list(paths))} ({len(paths)} parameters, "
                   f"|ρ| {span} between any two{claim})")

    @classmethod
    def at_bound(cls, path: str, cos: float | None = None,
                 gap_over_esd: float | None = None, *,
                 limit: tuple[str, float] | None = None) -> "GuardFinding":
        """``cos`` is the evidence that the limit carried load, not that the
        value sits near one — see :func:`bound_findings`.  Both are ``None``
        on the fallback path, where no solve stood behind the test, and the
        finding then renders exactly as it did before WP-1434.
        ``gap_over_esd`` is ``None`` on the active-set path too, where the
        row sits on the limit.  ``limit`` is which limit that was.  It picks
        the code and changes no rendered text: a floor is ``FLOOR_HIT``,
        every other limit ``BOUND_HIT`` (WP-1929).  The finding carries the
        code the diagnostic will, so the two stay one vocabulary.
        """
        code = "FLOOR_HIT" if _at_zero_floor(limit) else "BOUND_HIT"
        if cos is None:
            return cls(code, (path,), None, path, limit=limit)
        gap = ("" if gap_over_esd is None
               else f", {gap_over_esd:.1e} esd from the limit")
        return cls(code, (path,), float(cos), path,
                   detail=f" (ρ={cos:+.3f}{gap})", limit=limit)

    @classmethod
    def constraint_active(cls, label: str, paths: tuple[str, ...]
                          ) -> "GuardFinding":
        """The free columns an inequality block's rows hold at the answer
        (:func:`row_findings`, WP-2018 Q4).  ``label`` is the block's
        (``"instrument.profile (phases.0)"`` for the Γ_G² floor).  It sits in
        ``GuardReport.at_bounds`` beside the box's findings, so ``at_bound``
        reads it, and its code is ``CONSTRAINT_ACTIVE``, the diagnostic that
        reports the block and whose message names these paths."""
        return cls("CONSTRAINT_ACTIVE", tuple(paths), None, label)

    @classmethod
    def tied_at_bound(cls, path: str, gap_over_esd: float, *,
                      limit: tuple[str, float]) -> "GuardFinding":
        """A tied value held on its own limit by the row the LM step keeps
        (:func:`tied_bound_findings`, WP-1325).  The code follows the limit as
        :meth:`at_bound`'s does, and ``detail`` says the value is tied, since
        "stopped on a limit" alone reads as a free column."""
        code = "FLOOR_HIT" if _at_zero_floor(limit) else "BOUND_HIT"
        return cls(code, (path,), None, path,
                   detail=(f" (a tied value, held there inside the step, "
                           f"{gap_over_esd:.1e} esd from the limit)"),
                   limit=limit)

    @classmethod
    def nonpositive_adp(cls, site: str, min_eigenvalue: float) -> "GuardFinding":
        return cls("ADP_NOT_POSITIVE_DEFINITE", (site,), float(min_eigenvalue),
                   f"{site} (min eigenvalue {min_eigenvalue:+.2e} Å²)")

    @classmethod
    def nonpositive_strain(cls, path: str, n_bad: int, n_total: int,
                           worst: float, hkl: str,
                           share: float | None = None) -> "GuardFinding":
        """``share`` is the fraction of the phase's m·|F|² (no Lp, absorption
        or texture) over the reflections in the fitted range that sits in the reflections the clamp left with no strain width
        (:func:`stephens_clamp_share`, WP-1467).  It rides in ``detail``, so
        the rendered finding is the pre-v1.0 text byte for byte."""
        detail = ("" if share is None else
                  f" The width law gives those reflections no strain width, "
                  f"and they carry {100.0 * share:.3g} % of the phase's "
                  f"m·|F|² over the reflections in the fitted range.")
        return cls("STEPHENS_STRAIN_NOT_POSITIVE", (path,), float(worst),
                   f"{path} ({n_bad} of {n_total} reflections, "
                   f"worst σ²(M) {worst:+.2e} at {hkl})", detail=detail)

    @classmethod
    def nonpositive_texture(cls, path: str, n_bad: int, n_total: int,
                            on_reflections: float, on_sphere: float) -> "GuardFinding":
        return cls("TEXTURE_NOT_POSITIVE", (path,), float(on_sphere),
                   f"{path} (P below zero at {n_bad} of {n_total} reflections; "
                   f"lowest {on_reflections:+.3f} there and {on_sphere:+.3f} "
                   f"over the sphere)")

    @classmethod
    def nonpositive_peak_width(cls, paths: tuple[str, ...], component: str,
                               n_bad: int, n_total: int, worst: float, unit: str,
                               hkl: str) -> "GuardFinding":
        """A phase's width equations (``paths``, one per equation) driving
        ``component`` (Γ_G² or Γ_L) below zero at ``n_bad`` of its ``n_total``
        fitted reflections (WP-2107, :func:`check_peak_width_positive`)."""
        return cls("PEAK_WIDTH_NOT_POSITIVE", tuple(paths), float(worst),
                   f"{' and '.join(paths)} ({component} below zero at {n_bad} of {n_total} "
                   f"reflections, worst {worst:+.2e} {unit} at {hkl})")

    @classmethod
    def unsupported_resolution(cls, freed: tuple[str, ...], share: float,
                               n_lorentzian: int, n_total: int) -> "GuardFinding":
        names = ", ".join(path.rsplit(".", 1)[1].upper() for path in freed)
        return cls("RESOLUTION_UNCONSTRAINED", freed, float(share),
                   f"{names} refined on a predominantly Lorentzian pattern "
                   f"(Γ_L exceeds Γ_G at {n_lorentzian} of {n_total} fitted "
                   f"points; the Gaussian carries {share:.0%} of the width)")

    @classmethod
    def flat_direction(cls, a: str, b: str, rho: float) -> "GuardFinding":
        return cls("FLAT_DIRECTION", (a, b), float(rho),
                   f"{a} ~ {b} (ρ={rho:+.3f}{_FLAT_CLAIM})")

    @classmethod
    def march_flat(cls, path: str) -> "GuardFinding":
        """A March coefficient on r = 1 in a cubic phase
        (:func:`check_march_flat`).  One parameter has no ρ, so ``value`` is
        ``None``."""
        return cls("FLAT_DIRECTION", (path,), None,
                   f"{path} (at r = 1 the pattern of a cubic phase does not "
                   f"change with r to first order, so the data cannot move "
                   f"it and give it no esd)")

    @classmethod
    def discarded_direction(cls, paths: tuple[str, ...],
                            n_discarded: int) -> "GuardFinding":
        return cls("COVARIANCE_DIRECTION_DISCARDED", tuple(paths),
                   float(n_discarded),
                   f"{', '.join(paths)} lie in or beside "
                   f"{n_discarded} direction(s) the covariance solve discards")

    @classmethod
    def large_biso(cls, path: str, biso: float, b_melt: float) -> "GuardFinding":
        return cls("BISO_UNUSUALLY_LARGE", (path,), float(biso),
                   f"{path} (B = {biso:.2f} Å², {biso / b_melt:.1f}× the "
                   f"{b_melt:.2f} Å² Lindemann melting bound for this cell)")

    @classmethod
    def negative_biso(cls, path: str, biso: float) -> "GuardFinding":
        return cls("BISO_NEGATIVE", (path,), float(biso),
                   f"{path} (B = {biso:.3g} Å²)")

    @classmethod
    def nonpositive_resolution(cls, n_bad: int, n_total: int, worst: float,
                               two_theta: float, *,
                               width: Literal["gaussian", "lorentzian"] = "gaussian"
                               ) -> "GuardFinding":
        """``width="lorentzian"`` is Γ_L's finding: one code for both widths,
        since the action is the same for either (WP-2002)."""
        check_choice("width", width, ("gaussian", "lorentzian"))
        if width == "lorentzian":
            return cls("RESOLUTION_NOT_POSITIVE",
                       ("instrument.profile.x", "instrument.profile.y"),
                       float(worst),
                       f"the Lorentzian instrument width ({n_bad} of {n_total} "
                       f"fitted points, worst Γ_L {worst:+.2e}° at "
                       f"{two_theta:.3f}° 2θ)")
        return cls("RESOLUTION_NOT_POSITIVE",
                   ("instrument.profile.u", "instrument.profile.v",
                    "instrument.profile.w"),
                   float(worst),
                   f"the Caglioti resolution function ({n_bad} of {n_total} "
                   f"fitted points, worst Γ_G² {worst:+.2e} deg² at "
                   f"{two_theta:.3f}° 2θ)")

    @classmethod
    def narrow_hump(cls, path: str, fwhm: float, gamma_inst: float,
                    position: float, *,
                    default_width: bool = False) -> "GuardFinding":
        """A time-of-flight bank's declared hump narrower than
        ``HUMP_MIN_WIDTH_MULT`` instrument widths, the widths and the position
        in µs.  ``default_width`` writes :attr:`detail`, the clause
        ``HUMP_TOO_NARROW`` says instead of "has narrowed": the width sits at
        :class:`~rietx.schemas.instrument.HumpComponent`'s default, which a
        bank reads as µs (#1548 round 6, follow-up 2)."""
        ratio = fwhm / gamma_inst if gamma_inst > 0.0 else float("inf")
        detail = (f"sits at HumpComponent's default width, {fwhm!r}, which a "
                  f"time-of-flight bank reads as {fwhm:g} µs"
                  if default_width else "")
        return cls("HUMP_TOO_NARROW", (path,), float(ratio),
                   f"{path} (FWHM {fwhm:.1f} µs = {ratio:.2g}× the "
                   f"instrumental {gamma_inst:.1f} µs at {position:.1f} µs)",
                   detail=detail, bank=True)


@dataclass
class GuardReport:
    """The guards a stage tripped, grouped by kind — see :class:`GuardFinding`.

    The six *finding* field names from v0.2 are unchanged; what they hold is
    findings rather than strings.  ``str(finding)`` is the old entry, so a
    consumer that only ever printed them needs no change.
    ``nonpositive_resolution``, ``large_biso``, ``unsupported_resolution`` and
    ``flat_directions`` are the eighth to eleventh — ``narrow_humps`` (WP-1103)
    is the seventh — added by WP-1311; their
    writers are :func:`check_resolution_positive`, :func:`check_biso_plausible`,
    :func:`check_resolution_supported` and the correlation loop in
    :func:`check_guards`.  ``negative_biso`` is the twelfth, written by
    :func:`check_biso_negative` since PR #663 let a reader keep a file's B < 0.
    ``nonpositive_texture`` is written by :func:`check_texture_positive`
    (WP-1960).

    The ``measured_*`` fields are **not** findings.
    ``measured_background_absorption`` carries every screened (path, R²) pair
    the block projection produced (WP-1055), and
    :class:`~rietx.schemas.results.Identifiability` carries them onto the
    result.  No threshold reads them: a code that did fired on 1 of 18 public
    fits and stayed silent on two backgrounds far too flexible (WP-2005).

    The three last ``measured_*`` fields (WP-1056) are the parameter-space
    evidence: ``measured_top_correlations``
    is read from the same matrix in the same call as ``high_correlations``,
    ``measured_soft_modes`` from the same final Jacobian, and
    ``measured_exchangeability`` from one extra evaluate-only Jacobian at the
    converged values (built only on the answer-producing stage — the caller
    passes ``scan_exchangeability``).  They hold the
    :mod:`~rietx.schemas.results` rows verbatim; no guard thresholds them,
    the report does.
    """

    high_correlations: list[GuardFinding] = field(default_factory=list)
    at_bounds: list[GuardFinding] = field(default_factory=list)
    # not findings: free paths on a limit whose load is not known, which
    # ``RefinedParameter.at_bound`` reports as None (:func:`undetermined_bounds`)
    undetermined_bounds: list[str] = field(default_factory=list)
    # anisotropic displacement tensors that are no longer ellipsoids
    nonpositive_adps: list[GuardFinding] = field(default_factory=list)
    # phases whose Stephens strain coefficients have left the physical cone
    nonpositive_strain: list[GuardFinding] = field(default_factory=list)
    # phases whose spherical-harmonics pole density dips below zero on the
    # sphere (WP-1960, see check_texture_positive)
    nonpositive_texture: list[GuardFinding] = field(default_factory=list)
    # phases whose width peak equations take Γ_G² or Γ_L below zero at a
    # fitted reflection (WP-2107, see check_peak_width_positive)
    nonpositive_peak_width: list[GuardFinding] = field(default_factory=list)
    # the instrument resolution function dipping below zero somewhere in the
    # fitted range — a variance the forward model then clamps to a floor
    # (see check_resolution_positive)
    nonpositive_resolution: list[GuardFinding] = field(default_factory=list)
    # isotropic displacement parameters past the Lindemann melting bound for
    # their own cell (see check_biso_plausible)
    large_biso: list[GuardFinding] = field(default_factory=list)
    # isotropic displacement parameters below zero — reachable only where a
    # reader widened the floor to hold a file's value (see check_biso_negative)
    negative_biso: list[GuardFinding] = field(default_factory=list)
    # the Gaussian resolution terms refined on a pattern whose peaks are
    # predominantly Lorentzian, where they are not determined
    # (see check_resolution_supported)
    unsupported_resolution: list[GuardFinding] = field(default_factory=list)
    # pairs, or groups joined by pairs, whose |ρ| is 1.000 to the precision the
    # report states it in — a rank statement about the data, reported beside
    # the correlation rather than instead of it (see FLAT_DIRECTION_RHO)
    flat_directions: list[GuardFinding] = field(default_factory=list)
    # parameters sharing a direction the covariance solve discards (WP-1535):
    # a combination of columns, which no pairwise ρ reaches
    discarded_directions: list[GuardFinding] = field(default_factory=list)
    # a time-of-flight bank's humps that no longer describe a *broad* feature
    # — a fitted width approaching the instrumental resolution is a reflection
    # being eaten, not diffuse scattering (see check_hump_width)
    narrow_humps: list[GuardFinding] = field(default_factory=list)
    # not findings: R² of each structural column on the background block's
    # span, a multiple correlation rather than a pairwise ρ (class docstring)
    measured_background_absorption: dict[str, float] = field(default_factory=dict)
    #: R^2 of each structural column on the span of the **declared sharp
    #: peaks** (WP-1103) — the same statistic as the field above, asked of
    #: the seam's other member.  Reported, never thresholded.  Empty when no
    #: peak component is declared or freed.
    measured_extra_peak_absorption: dict[str, float] = field(default_factory=dict)
    #: R² between surface roughness and the displacement parameters, both ways
    #: (WP-0502).  Reported, never thresholded (WP-2005): at 0.9 a code fired
    #: as often on fits that recovered the roughness as on fits that could
    #: not, and the esd told the two apart.  Empty with no roughness free.
    measured_roughness_absorption: dict[str, float] = field(default_factory=dict)
    # not findings either (WP-1056): the parameter-space evidence, as
    # schemas.results rows — CorrelationPair / SoftMode / ExchangeRow
    measured_top_correlations: list = field(default_factory=list)
    measured_soft_modes: list = field(default_factory=list)
    measured_exchangeability: list = field(default_factory=list)
    #: the whole matrix ``measured_top_correlations`` is cut from, packed as
    #: a :class:`~rietx.schemas.results.CorrelationMatrix` (WP-1990); ``None``
    #: where no correlation was formed
    measured_correlation: object = None

    def findings(self) -> list[GuardFinding]:
        """Every finding, in the order the diagnostics are emitted in
        (``refine._guard_diagnostics``).

        **Every** ``list[GuardFinding]`` field reaches this list, which
        ``tests/test_capabilities.py`` holds true by ``dataclasses.fields``
        rather than by a second hand-written order: a new field that a writer
        fills and this method drops is invisible — the report carries it, the
        diagnostics carry it, and only this projection is empty (WP-1076's
        rule, since a declared name whose reader is missing fails no test)."""
        return [*self.high_correlations, *self.at_bounds, *self.nonpositive_adps,
                *self.nonpositive_strain, *self.nonpositive_texture,
                *self.nonpositive_peak_width, *self.unsupported_resolution,
                *self.flat_directions, *self.discarded_directions,
                *self.large_biso, *self.negative_biso,
                *self.nonpositive_resolution, *self.narrow_humps]


#: The multiple of the **instrumental** FWHM at its own position below which a
#: declared background peak is reported as not describing a background feature
#: (:func:`check_hump_width`, on a time-of-flight bank), and which
#: ``indexing.extinction`` and ``report.residual_structure`` read as the
#: narrowest background width.  A scan's hump is no finding: its width over the
#: instrument's is ``RefinementResult.hump_width_ratios`` (WP-2004).
#:
#: This is the physical content of :class:`~rietx.schemas.instrument.HumpComponent`,
#: not a numerical guard.  A free position, height and width *is* a Bragg peak
#: with no cell and no structure factor behind it, and three of those will
#: improve any Rwp — which this package's own rule ("a new correction ships with
#: a record field or a diagnostic that states what it changed, never an Rwp
#: comparison as its evidence") says is no evidence at all.  What makes the term
#: a background term is that its width comes from *disorder* rather than from
#: the goniometer, and disorder is many times the resolution.
#:
#: 4 is chosen from the corpus rather than from taste.  The measured case this
#: feature exists for is a 5.81° FWHM feature at 14.4° 2θ on NIST BT-1, where
#: the instrumental lines are 0.25-0.30° — a factor of ~20, so 4 leaves a
#: margin of 5× to the real thing while still excluding everything
#: resolution-limited by a wide margin of its own.  1.5 would not: TCH mixing
#: alone moves the total FWHM by tens of percent, so a 1.5× "hump" is a
#: reflection.
#:
#: **It rests on one case, and that is the weakest joint here** (WP-1102).  No
#: paper states a width ratio separating a diffuse feature from a reflection, so
#: this is a measurement rather than a quotation — of a single specimen.  The
#: repo's rule is that a threshold is quoted or measured and never *tuned*, and
#: this one is measured, but a sample of one cannot say where inside the 3-5
#: band the boundary really sits, only that ~20 is comfortably above it and 1.5
#: is below.  What would move it is a width ladder over several specimens
#: carrying known diffuse features, which has not been run; what would settle it
#: is a published ratio, which does not appear to exist.  Read a firing
#: accordingly: at 4.3× it is a weak statement and at 1.2× a strong one, and the
#: diagnostic carries ``value`` as the measured multiple so a reader can make
#: that distinction rather than taking the boundary as sharp.
#:
#: **On a time-of-flight bank it is applied unmeasured** (#1548 round 5,
#: follow-up 4): the multiple is taken over unchanged against the bank's own
#: instrument width in µs, since the question (is this width a reflection's?)
#: is the same, but no bank carrying a known diffuse feature has been fitted.
#:
#: **Why a guard and not a bound.** The threshold is a function of the bank's width
#: terms *and* of the peak's own position, so it is not a box the solver can be handed
#: — the :data:`STEPHENS_CONE_TOL` situation, and resolved the same way: report,
#: never refuse.  A firing means "these background peaks are not quotable", and
#: the honest fix is a model change (a second phase, a size-broadened phase) not
#: a tighter number.  The static half of the pair is
#: :data:`~rietx.schemas.instrument.HUMP_FWHM_MIN`, which is a
#: ``MARCH_R_MIN``-style pole floor and nothing more — it cannot express this
#: bound, because a schema cannot see the resolution function.
HUMP_MIN_WIDTH_MULT = 4.0


def check_hump_width(table, model) -> list[GuardFinding]:
    """A time-of-flight bank's declared humps whose fitted width is not a
    *background* width.

    Reports every hump with

        Γ_hump  <  HUMP_MIN_WIDTH_MULT · Γ_instrument(t₀)

    in µs (#1548 round 5, follow-up 4).  Γ_instrument is
    :meth:`~rietx.model.forward_tof.CompiledTOFModel.instrument_fwhm_us`: the
    bank's own instrument peak, the back-to-back exponential pair convoluted
    with σ(d) and γ(d), at the d the hump's flight time maps to, with no
    phase's size or strain, because the question is how narrow a *real*
    reflection can be there.  The exponentials are in it because a real
    reflection on a bank carries them: leaving them out would under-read that
    width (by up to 8 % on the suite's synthetic bank, more where σ is small).

    A bank's hump given no width keeps the schema's 5.0, read as 5 µs, often
    narrower than one channel (round 6, follow-up 2).  That case needs no
    guard of its own: 5 µs is under four instrument widths wherever the bank's
    width exceeds 1.25 µs, and this guard reports it.  The finding then says
    the width is the default (``detail``), since "has narrowed" would describe
    a width nobody gave.

    **An angle-scanned pattern gives no finding** (WP-2004).  A real feature
    three peak widths wide is a background feature to a refiner who knows the
    specimen, so the package states the ratio
    (``RefinementResult.hump_width_ratios``) and the reader weighs it.

    Evidence, never refusal, and never a seed: nothing in this package adds a
    background peak on its own.  Needs the compiled model for the frozen hump
    paths, so it returns ``[]`` without one, the ``check_stephens_positive``
    convention one function up.  Abstains where the width is not evaluable: a
    flight time the calibration does not reach, a non-positive d, or the
    ``nan`` ``instrument_fwhm_us`` returns where α or β is at the compile's
    rate floor.
    """
    import math

    from ..schemas.instrument import HumpComponent

    if model is None or not model.component_paths or not is_tof_model(model):
        return []
    values = {e.path: e.value for e in table.entries}
    default = HumpComponent.model_fields["fwhm"].default_factory().value
    # "Nobody gave a width" is the component's own record, not the value: a
    # caller who typed the default is told the width narrowed.  The value is
    # still read, because a width nobody gave that a stage has since moved no
    # longer "sits at" the default (#2016 round 2, item 2).
    out: list[GuardFinding] = []
    given = getattr(model, "hump_width_given", ())
    for k, (pos_path, _height_path, fwhm_path) in enumerate(
            model.component_paths):
        position = values.get(pos_path)
        fwhm = values.get(fwhm_path)
        if position is None or fwhm is None:
            continue
        try:
            gamma = float(model.instrument_fwhm_us(position, values))
        except ValueError:
            # the calibration does not reach this flight time, or d <= 0
            continue
        if not math.isfinite(gamma) or gamma <= 0.0:
            continue  # not evaluable here: abstain, do not endorse
        if fwhm < HUMP_MIN_WIDTH_MULT * gamma:
            out.append(GuardFinding.narrow_hump(
                fwhm_path, float(fwhm), gamma, float(position),
                default_width=(k < len(given) and not given[k]
                              and float(fwhm) == default)))
    return out


def _reads_atoms(cp) -> bool:
    """Do this compiled phase's intensities come from its atoms?

    A Le Bail or Pawley phase, and one holding an extracted table, takes them
    from the data, so its atoms' B and U enter no curve and a guard on them
    would report a value the fit never read.
    """
    return cp.mode == "rietveld" and cp.f2_table is None


def check_adp_positive_definite(table, model=None) -> list[GuardFinding]:
    """Anisotropic sites whose U tensor is not positive definite.

    An unconstrained U can leave the physical cone, and the resulting
    Debye-Waller factor *grows* without bound along the offending direction
    as |h| increases — the fit does not merely become wrong, it diverges at
    high Q.  The test runs on the stored CIF U^ij matrix rather than on
    U_cart: the two are related by a congruence, so by Sylvester's law of
    inertia the eigenvalue *signs* are the same and no cell is needed here
    (magnitudes would need one — see ``crystallography.adp``).

    With ``model``, a phase whose intensities do not come from its atoms is
    left out (:func:`_reads_atoms`).
    """
    import numpy as np

    from ..crystallography.adp import min_eigenvalue

    values = {e.path: e.value for e in table.entries}
    unread = set() if model is None else {
        base for cp in model.phases if not _reads_atoms(cp) for base in cp.atom_bases}
    sites: dict[str, list[float]] = {}
    for e in table.entries:
        m = _ADP_COMPONENT.match(e.path)
        if m and m.group(1) not in unread:
            sites.setdefault(m.group(1), [np.nan] * 6)
            sites[m.group(1)][_U_ORDER[m.group(2)]] = values[e.path]
    out = []
    for base, u6 in sorted(sites.items()):
        if not np.isnan(u6).any() and min_eigenvalue(u6) <= 0.0:
            out.append(GuardFinding.nonpositive_adp(base, min_eigenvalue(u6)))
    return out


#: relative tolerance below which a σ²(M) counts as *on* the cone rather than
#: outside it (WP-0601).  The boundary is part of the physical set — σ² = 0 is
#: a direction with no strain broadening, not an impossible variance — and two
#: legitimate states land exactly there: the all-zero block (documented as the
#: exact no-broadening identity) and the optimum of an inequality-constrained
#: solve, which the bounded-LM driver drives onto the face by construction.
#: The tolerance is relative to the largest σ² in the same phase, because the
#: constrained solve and this guard reach σ² by different association orders
#: and disagree in the last bits.
STEPHENS_CONE_TOL = 1e-9


def check_stephens_positive(table, model) -> list[GuardFinding]:
    """Phases whose Stephens σ²(M) is **negative** on some fitted reflection.

    σ² is a variance, so a negative value is not a large anisotropy but an
    unphysical set of coefficients — the width law's √ has nothing to take and
    the model quietly reports zero broadening for that direction.  The
    constraint is a *cone* coupling all fifteen coefficients (like ADP positive
    definiteness), which is why it cannot be a box bound.  The default LM
    driver carries it as a linear inequality (``optimize/lm.py``), and then
    this guard falls silent because there is nothing left to report.  It is
    the only check under ``solver="trf"``.  A joint fit's LM step holds one
    cone per pattern (``_joint_positivity_inequalities``, WP-2239).

    Zero is *inside* the physical set, and the test is one-sided for that
    reason: an all-zero block is the exact no-broadening identity, and a
    constrained optimum sits on the face by construction.  Before WP-0601 the
    test read ``σ² ≤ 0``, so an inert all-zero block reported itself as
    unphysical in every stage before the one that frees it.

    Tested on the frozen reflection list rather than over all integer hkl: the
    cone condition off the measured directions is unobservable, and flagging it
    would be a claim the data cannot support.  Needs the compiled model for
    that list, so it returns ``[]`` when none is supplied.

    **The finding carries the share of intensity the clamp zeroed** (WP-1467),
    in ``detail``: the reflections outside the cone get no strain width at all,
    so a solver can lean on that set as a free hinge, and the count alone
    cannot say whether it did.  29 of 96 and 1 of 463 fired at one level on
    one pattern, carrying 25 % and 0.5 % of their phases' intensity.  The share
    is :func:`stephens_clamp_share`'s, over the reflections whose frozen window
    reaches the fitted data.  ``str(finding)`` is unchanged.
    """
    import numpy as np

    from ..crystallography.stephens import S_NAMES, sigma2_m
    from ..crystallography.symmetry import reflection_label

    if model is None:
        return []
    values = {e.path: e.value for e in table.entries}
    out: list[GuardFinding] = []
    for ip, cp in enumerate(model.phases):
        if cp.strain_monomials is None:
            continue
        base = f"phases.{ip}.microstrain"
        s = np.array([values.get(f"{base}.{n}", 0.0) for n in S_NAMES])
        sigma2 = np.asarray(sigma2_m(cp.strain_monomials, s))
        scale = max(float(np.max(np.abs(sigma2))), 1.0)
        bad = sigma2 < -STEPHENS_CONE_TOL * scale
        if bad.any():
            k = int(np.argmin(sigma2))
            hkl = reflection_label(cp.reflections.hklm[k])
            out.append(GuardFinding.nonpositive_strain(
                base, int(bad.sum()), len(sigma2), float(sigma2[k]), hkl,
                share=stephens_clamp_share(model, ip, table, bad)))
    return out


def stephens_clamp_share(model, ip: int, table, bad) -> float | None:
    """Phase ip's share of intensity in the reflections ``bad`` marks (WP-1467).

    The weight of a reflection is its own integrated intensity with the scale
    and every angle-dependent correction left out: m·|F|² in Rietveld mode,
    the same I_calc :meth:`~rietx.model.forward.CompiledModel.structure_intensity_partition`
    returns, and the extracted per-hkl intensity (``hkl_intensity``) under Le
    Bail and Pawley, where no structure factor exists.  By the phase's mode,
    since a Pawley phase can stand beside Rietveld ones.  Summed over the
    reflections whose frozen window reaches the fitted data, so a reflection
    the pattern does not show weighs nothing.

    ``None`` where the phase carries no intensity on the data at all, since a
    share of nothing is not zero.
    """
    import numpy as np

    from ..crystallography.lattice import d_spacings

    cp = model.phases[ip]
    on = (np.asarray(cp.win[..., 1]) > np.asarray(cp.win[..., 0])).any(axis=0)
    if cp.mode == "rietveld":
        values = table.decode(table.x0())
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(cp.reflections.index, *cell)
        f2 = np.asarray(model._total_f2(ip, d, values, cell), dtype=np.float64)
        weight = np.asarray(cp.reflections.multiplicity, dtype=np.float64) * f2
    else:
        weight = np.asarray(cp.hkl_intensity, dtype=np.float64)
    weight = np.where(on, np.abs(weight), 0.0)
    total = float(weight.sum())
    if not total > 0.0:
        return None
    return float(weight[np.asarray(bad, dtype=bool)].sum()) / total


def check_texture_positive(table, model) -> list[GuardFinding]:
    """Phases whose spherical-harmonics P is **negative** somewhere (WP-1960 D4).

    P is a pole density, so a negative value is not a strong texture but a
    truncated series that has left the physical set.  The bounded-LM driver
    holds P ≥ 0 at the stage's reflections as a linear inequality, built at
    the stage's starting cell, so a stage that also frees the cell holds it to
    first order only.  Between reflections nothing holds it.  So this samples
    P over the sphere at the answer and fires under any driver.

    Zero is a legal density, so the test is one-sided at
    :data:`~rietx.model.preferred_orientation.TEXTURE_POSITIVITY_TOL`.  It
    says the coefficients are not quotable as a pole density.  It says
    nothing about whether the specimen is textured.
    """
    import numpy as np

    from ..model.preferred_orientation import TEXTURE_POSITIVITY_TOL

    if model is None:
        return []
    values = {e.path: e.value for e in table.entries}
    out: list[GuardFinding] = []
    for ip, cp in enumerate(model.phases):
        summary = model.texture_summary(ip, values)
        if summary is None:
            continue
        _j, on_reflections, on_sphere = summary
        if on_sphere < -TEXTURE_POSITIVITY_TOL:
            p = np.asarray(model._texture_factors(ip, values, tuple(
                values[f"phases.{ip}.cell.{k}"]
                for k in ("a", "b", "c", "alpha", "beta", "gamma"))))
            out.append(GuardFinding.nonpositive_texture(
                f"phases.{ip}.texture", int((p < -TEXTURE_POSITIVITY_TOL).sum()),
                len(p), on_reflections, on_sphere))
    return out


def check_peak_width_positive(table, model) -> list[GuardFinding]:
    """Phases whose width peak equations take a width below zero (WP-2107).

    A peak equation's Gaussian term adds to Γ_G² and its Lorentzian term to
    Γ_L, and either may be negative: Stinton & Evans's per-phase TCHZ stores a
    negative v and w.  The total is what must stay positive, and it couples
    every coefficient with the instrument's and the phase's own terms, so it
    cannot be a box bound.  The forward model floors Γ_G² at
    ``caglioti._MIN_GAMMA_G2``, and a negative Γ_L is no peak shape, so below
    zero the reflection's width is no longer the equation's.

    Tested at the answer on the primary emission line, over the frozen
    reflections whose Bragg 2θ lies in the fitted range.  Γ_G² is the built-in
    terms' floored value plus the equation's, so a dip the instrument's own
    U, V and W cause stays ``RESOLUTION_NOT_POSITIVE``'s.  Zero is a legal Γ_L,
    so that test is one-sided.  A phase with no width equation is skipped.

    Under the default LM driver the total, the equation's term included, is
    held inside the step wherever that term is exact at the stage's frozen
    angles (WP-2153).  So there this fires on a term that function leaves
    out (``optimize.least_squares._equation_width_rows`` lists the cases), on
    a start already below zero, which no row can restore, and on what a
    moving cell or zero shift does between the frozen angles and the answer.
    Under TRF it is the only check.
    """
    import numpy as np

    from ..crystallography.symmetry import reflection_label
    from ..model.peak_equations import WIDTH_TARGETS
    from ..model.profiles.caglioti import gaussian_fwhm

    if model is None:
        return []
    # nothing to test, and a flight-time bank has no 2θ grid to read: ``model.tt``
    # raises on one (issue #193), so look before reading it
    if not any(cp.peq is not None and cp.peq.has(*WIDTH_TARGETS)
               for cp in model.phases):
        return []
    values = {e.path: e.value for e in table.entries}
    lo, hi = float(np.min(model.tt)), float(np.max(model.tt))
    out: list[GuardFinding] = []
    for ip, cp in enumerate(model.phases):
        if cp.peq is None or not cp.peq.has(*WIDTH_TARGETS):
            continue
        cell = model._phase_cell(ip, values)
        d, tt_lines = model._cell_block(cp, cell, model.line_lambdas(values),
                                        values=values)
        tt = np.asarray(tt_lines[0], dtype=np.float64)
        on = np.isfinite(tt) & (tt >= lo) & (tt <= hi)
        if not on.any():
            continue
        aniso = model.strain_width(ip, values, d)
        extra_g2, _ = model._width_terms(ip, values, tt_lines[0], d)
        _g, gam_l = model._line_fwhms(ip, values, tt_lines[0], aniso, d=d)
        eqs = cp.peq.equations
        checks = []
        if "lor_fwhm" in eqs:
            checks.append(("Γ_L", "deg", (eqs["lor_fwhm"].prefix,),
                           np.asarray(gam_l, dtype=np.float64)))
        if extra_g2 is not None:
            base = np.asarray(gaussian_fwhm(
                0.5 * tt, values["instrument.profile.u"],
                values["instrument.profile.v"], values["instrument.profile.w"],
                values[f"phases.{ip}.gauss_size"],
                values[f"phases.{ip}.gauss_strain"]), dtype=np.float64)
            checks.insert(0, ("Γ_G²", "deg²",
                              tuple(eqs[t].prefix for t in ("gauss_fwhm",
                                                            "gauss_fwhm_squared")
                                    if t in eqs),
                              base * base + np.asarray(extra_g2, dtype=np.float64)))
        for component, unit, paths, total in checks:
            total = np.broadcast_to(total, tt.shape)
            bad = on & (total < 0.0)
            if bad.any():
                k = int(np.argmin(np.where(on, total, np.inf)))
                out.append(GuardFinding.nonpositive_peak_width(
                    paths, component, int(bad.sum()),
                    int(on.sum()), float(total[k]), unit,
                    reflection_label(cp.reflections.hklm[k])))
    return out


#: The three Gaussian resolution terms, in the order a message names them.
#: Data rather than three literals, because the guard below, its message and
#: its test all have to mean the same three.
GAUSSIAN_RESOLUTION_PATHS = ("instrument.profile.u", "instrument.profile.v",
                             "instrument.profile.w")


#: The share of fitted points at which the pattern is "predominantly
#: Lorentzian" for :func:`check_resolution_supported`: more than this fraction
#: of the points have Γ_L > Γ_G.  McCusker et al. (1999) print no number, so
#: the half (a majority) is rietx's reading of "predominantly"; the maintainer
#: approved it at tier 3 on 2026-12-12.  The named alternative is the
#: pseudo-Voigt fraction η > 0.5, which would warn on 4 of the 8 ``rietx
#: compare`` reference fits instead of 1, NAC among them, where U, V and W come
#: out physical.  *(Chosen: WP-2005, 2026-12-12 — the majority reading.)*
RESOLUTION_LORENTZIAN_MAJORITY = 0.5


def check_resolution_supported(table, model) -> list[GuardFinding]:
    """U, V, W refined on a pattern whose peaks are predominantly Lorentzian.

    McCusker et al. (1999, J. Appl. Cryst. 32, 36) § Synchrotron states both
    the failure and its remedy: "because of the predominantly Lorentzian
    character of high-resolution data, refinement of the Lorentzian half-width
    parameters X and Y is usually straightforward, but unconstrained refinement
    of the Gaussian parameters U, V and W may lead to nonphysical results, or
    at worst, complete failure of the refinement.  In such cases, some kind of
    constraint function should be applied, or the parameters fixed at the
    instrumental values."

    So the question this asks is **not how wide the widths are**.  A size test
    would need a number, and the same paper rules one out in the next
    paragraph: for constant-wavelength neutron data the instrument dominates
    the profile and "U, V and W are easily determined by Rietveld refinement",
    so one threshold would have to be wrong for one technique or the other.
    What the paper makes testable is *character*, and "predominantly" is a
    comparison rather than a constant: the pattern is predominantly Lorentzian
    where Γ_L exceeds Γ_G, and predominantly so where that holds at more than
    half the fitted points.  One constant enters, the half
    (:data:`RESOLUTION_LORENTZIAN_MAJORITY`): the paper prints no number, so
    "predominantly" read as a majority of the points is rietx's own reading,
    approved at tier 3 on 2026-12-12.

    Fires only on terms this table can actually **move**.  Held at a measured
    instrumental profile they are exactly what the paper prescribes, so
    reporting them would flag the remedy as the fault (the WP-1073 lesson: a
    map that suggests a force-fixed parameter is reporting its own blindness).

    ``moving_paths`` rather than ``free_paths``, which is the root CLAUDE.md
    rule and not a detail here.  A tie carries its coefficient on the free
    column it follows, so a ``U`` reaching the fit through
    :meth:`~rietx.refine.Refinement.tie` is refined on this pattern without
    ever being a column of θ.  It is exactly as undetermined as a free one and
    exactly as unquotable, so asking which entries are *columns* would let a
    tie buy silence.

    The instrument terms alone, no phase size or strain, for the reason
    ``CompiledModel.instrument_fwhm_deg`` gives.  Needs the compiled model for
    the fitted axis, so it returns ``[]`` without one.
    """
    import numpy as np

    from ..model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm

    if model is None:
        return []
    if is_tof_model(model):
        return []  # a bank's resolution is ProfileTOF's, not Caglioti's
    moving = set(table.moving_paths)
    freed = tuple(p for p in GAUSSIAN_RESOLUTION_PATHS if p in moving)
    if not freed:
        return []
    tt = np.asarray(model.tt, dtype=np.float64)
    if tt.size == 0:
        return []
    values = {e.path: e.value for e in table.entries}
    try:
        theta = 0.5 * tt
        g = np.asarray(gaussian_fwhm(theta, values["instrument.profile.u"],
                                     values["instrument.profile.v"],
                                     values["instrument.profile.w"]))
        lo = np.asarray(lorentzian_fwhm(theta, values["instrument.profile.x"],
                                        values["instrument.profile.y"]))
    except KeyError:
        return []

    lorentzian = lo > g
    if lorentzian.sum() <= RESOLUTION_LORENTZIAN_MAJORITY * tt.size:  # not predominantly, so no claim
        return []
    share = float(np.median(g / (g + lo))) if np.all(g + lo > 0.0) else 0.0
    return [GuardFinding.unsupported_resolution(
        freed, share, int(lorentzian.sum()), int(tt.size))]


#: |ρ| at or above which a correlated pair is reported as a **flat direction**
#: as well as a high correlation (WP-1311, issue #106).
#:
#: Derived from the report rather than chosen.  ``GuardFinding.correlation``
#: renders ρ to three decimals, so 0.9995 and 1.0 are the same number as far as
#: anything downstream can see, and 1 − 5e-4 is exactly the half-width of that
#: rounding.  The claim the finding makes is therefore one the report can
#: actually support: "ρ is 1.000 to the precision this message states it in".
#: A tighter bar would assert a distinction the message cannot print, a looser
#: one would call a genuine 0.997 degenerate.
FLAT_DIRECTION_RHO = 1.0 - 5e-4


#: Lindemann critical ratio ρ = √⟨u²⟩ / r, the fraction of the nearest-neighbour
#: distance the root-mean-square vibration amplitude reaches at melting
#: (Gilvarry, J. J., 1956, Phys. Rev. 102, 308, eq 8).  **The most generous of
#: the four ratios that paper quotes**, so a finding is past *every* criterion
#: in the source rather than past one reading of it: Gilvarry's own averages
#: are 0.072 and 0.076 (his Table III), and he calls those "significantly
#: below" the 0.085 and "somewhat less than" 0.105 he attributes to Grüneisen.
#: Picking the loosest is what keeps this a flag with no tuned constant in it.
LINDEMANN_RHO = 0.105


def biso_melting_bound(volume_a3: float, n_atoms: float) -> float:
    """Isotropic B at which an atom in this cell reaches the Lindemann bound.

    Three equations from Gilvarry (1956), and no fourth.  Eq (1) writes the
    Debye-Waller exponent as ``M = 8π²(sinθ/λ)²⟨u²⟩`` with ⟨u²⟩ "the
    mean-square amplitude, **normal to the plane of reflection**" — which is
    the crystallographic ``B = 8π²·Uiso`` exactly, the same one-dimensional
    quantity this package stores, so no convention is being converted here.
    Eq (8) is the criterion, ⟨u²⟩ = ρ²r² at fusion with r the
    nearest-neighbour distance.  Eq (9) gets r from the volume per atom,
    ``v = r³/√2``, stated for close-packed lattices with the paper's own
    licence to use it more widely: "for other lattice types, the variation of
    v/r³ from the close-packed value is too small to consider here".

    Together: ``B_melt = 8π²ρ²(√2·v)^(2/3)``.

    **The domain is stated in the source and it is narrower than this
    package's**: Gilvarry restricts to isotropic monatomic solids and says the
    theory "is not directly applicable to elements with complex lattices",
    where ρ may itself depend on lattice type.  Extrapolating it to an
    arbitrary crystal is why this reports and never bounds — a cap resting on
    an extrapolation would refuse fits the source cannot speak about.

    Measured at :data:`LINDEMANN_RHO` on ordinary inorganic solids (WP-1311):
    corundum 4.6, LaB₆ 5.2, fluorapatite 5.9, Si 8.1, NaCl 8.7 Å², over
    8.5-22.4 Å³ per atom.  Two consequences worth carrying.  ``help.py``'s
    long-standing "a refined B above about 5 Å² for a heavy atom usually means
    an absorption or background error" sits inside that band, which is an
    independent line arriving at the same place.  And ``Atom.biso`` has no
    default ceiling (WP-1534; the 25 Å² one it carried before needed
    109-338 Å³ per atom to be reachable below melting, five to twenty times
    any ordinary packing), so this guard is what speaks on a large B.
    """
    import numpy as np

    if volume_a3 <= 0.0 or n_atoms <= 0:
        return float("inf")
    v = volume_a3 / n_atoms
    r_squared = (np.sqrt(2.0) * v) ** (2.0 / 3.0)
    return float(8.0 * np.pi ** 2 * LINDEMANN_RHO ** 2 * r_squared)


def check_biso_plausible(table, model) -> list[GuardFinding]:
    """Isotropic B values past the Lindemann melting bound for their own cell.

    A flag and never a cap, which is what the IUCr round robin asked for:
    "it may also be possible to build more 'intelligence' into Rietveld codes
    and issue more warnings for potentially serious errors — (a) atom and
    overall thermal parameters which are physically unrealistic (negative,
    zero or large positive values)" (Madsen et al., 2001, J. Appl. Cryst. 34,
    409, § 6.2).  The other two warnings named there are already built:
    non-standard settings (``SPACE_GROUP_SETTING_ASSUMED``) and the
    occupancy/ZMV check.  Why a warning rather than a bound is Watkin
    (2008, J. Appl. Cryst. 41, 491): a false atom's "ADP will rise to a very large
    value, indicating that it should be removed from the model", so the number
    is *evidence about the model* and clamping it destroys the evidence.

    The threshold is computed per phase from that phase's own cell rather than
    fixed, because :func:`biso_melting_bound` moves by a factor 4.5 across
    ordinary packing densities and one constant would be wrong at one end.
    The low side is :func:`check_biso_negative`.

    Anisotropic sites are skipped.  Their ``biso`` is an inert record of the
    starting estimate (``schemas.structure.Atom``), so testing it would report
    a number no stage can move.

    Needs the compiled model for the site multiplicities, so it returns ``[]``
    without one — the ``check_stephens_positive`` convention.  The atom count
    those multiplicities feed is weighted by occupancy, since the bound is per
    atom rather than per site.
    """
    return [GuardFinding.large_biso(p, b, bound)
            for p, b, bound in biso_over_bound(table, model)]


def biso_over_bound(table, model) -> list[tuple[str, float, float]]:
    """``(path, B, bound)`` for each isotropic B past its cell's Lindemann
    bound: the numbers :func:`check_biso_plausible` words, kept apart so a
    joint fit can set one B against several cells' bounds (WP-2028)."""
    from ..crystallography.lattice import cell_volume

    if model is None:
        return []
    values = {e.path: e.value for e in table.entries}
    out: list[tuple[str, float, float]] = []
    for ip, cp in enumerate(model.phases):
        if not _reads_atoms(cp):
            continue
        base = f"phases.{ip}"
        try:
            volume = cell_volume(
                values[f"{base}.cell.a"], values[f"{base}.cell.b"],
                values[f"{base}.cell.c"], values[f"{base}.cell.alpha"],
                values[f"{base}.cell.beta"], values[f"{base}.cell.gamma"])
        except KeyError:  # defensive: every phase carries all six cell entries
            continue
        # occupancy-weighted, because the bound divides the cell volume by the
        # number of *atoms* in it and not by the number of sites.  A site at
        # occ = 0.25 — a cavity cation, a disordered water — puts a quarter of
        # an atom in the cell, and counting it whole shrinks v and so the
        # bound, which is the one direction this guard must not err in (its
        # whole design is the loosest criterion the source quotes).
        n_atoms = sum(values.get(f"{site}.occ", 1.0) * len(rot) for site, (rot, _tran)
                      in zip(cp.atom_bases, cp.sites.ops, strict=True))
        bound = biso_melting_bound(volume, n_atoms)
        for j, is_aniso in enumerate(cp.sites.aniso):
            if is_aniso:
                continue
            path = f"{cp.atom_bases[j]}.biso"
            biso = values.get(path)
            if biso is not None and biso > bound:
                out.append((path, float(biso), bound))
    return out


def check_biso_negative(table, model) -> list[GuardFinding]:
    """Isotropic B values below zero.

    The low side of :func:`check_biso_plausible`'s warning, and the first item
    on the IUCr round robin's list: "atom and overall thermal parameters which
    are physically unrealistic (negative, zero or large positive values)"
    (Madsen et al., 2001, J. Appl. Cryst. 34, 409, § 6.2).  ``Atom.biso`` has
    no default bound (WP-1534), so this warning is what a negative B meets.
    It is a flag and never a refusal, for the reason Watkin (2008) gives for
    the high side.  Anisotropic sites are skipped, as there.
    """
    if model is None:
        return []
    values = {e.path: e.value for e in table.entries}
    out: list[GuardFinding] = []
    for cp in model.phases:
        if not _reads_atoms(cp):
            continue
        for j, is_aniso in enumerate(cp.sites.aniso):
            path = f"{cp.atom_bases[j]}.biso"
            biso = values.get(path)
            if not is_aniso and biso is not None and biso < 0.0:
                out.append(GuardFinding.negative_biso(path, biso))
    return out


#: relative tolerance below which a Γ_G² counts as *on* zero rather than below
#: it (WP-1311) — the :data:`STEPHENS_CONE_TOL` situation one seam over, and
#: resolved the same way.  Zero is inside the physical set: U = V = 0 with W
#: on its floor, the clamp itself (WP-1938), is an instrument with almost no
#: Gaussian broadening, and a fit can stop there.  Relative to
#: the largest |Γ_G²| over the same fitted range, because the quadratic is
#: evaluated here and inside ``gaussian_fwhm`` in different association orders
#: and the two disagree in the last bits.
RESOLUTION_CONE_TOL = 1e-9


def check_resolution_positive(table, model) -> list[GuardFinding]:
    """An instrument width going below zero in the fitted range.

    Two widths, one finding each.  The Gaussian one is below.  The Lorentzian
    one, Γ_L = X/cosθ + Y·tanθ, is a FWHM and must not go negative either.
    Y has no floor of its own since 2026-10-23 (WP-2002), so a negative Y can
    take Γ_L below zero at high angle once X is too small to carry it.  The
    model refuses nothing there: the TCH mixing gives a negative η.  Tested
    the same way as Γ_G², over the fitted axis, on the instrument alone, at
    the same relative tolerance.

    Γ_G² = U·tan²θ + V·tanθ + W is a **variance**, so the physical constraint
    is on the quadratic as a whole and not on its three coefficients: U, V and
    W each legitimately go negative on real instruments (Caglioti et al., 1958;
    a negative V is the usual sign of a focusing geometry), and the schema
    bounds allow that.  What cannot happen is the sum going negative somewhere
    a peak is actually being fitted.

    When it does, nothing raises.  ``gaussian_fwhm`` clamps Γ_G² to
    ``caglioti._MIN_GAMMA_G2`` (≈ (1e-4°)²) to keep its √ real, so the forward
    model reports a resolution four orders finer than any real goniometer and
    the fit carries on converging.  ``check_hump_width`` already meets the
    consequence and abstains rather than endorsing a peak it cannot judge; its
    docstring says the instrument being unphysical there "is a separate, more
    fundamental defect and not this guard's to name".  This is the guard that
    names it.

    Measured on the motivating configuration (WP-1311, from PR #115's review):
    schema-legal U = 0.05, V = −0.5, W = 0.001 puts the two roots of the
    quadratic at 0.229° and 168.577° 2θ, so Γ_G² is negative across **every**
    point of an ordinary scan and Γ_G is reported as the 1e-4° floor
    throughout — not, as the issue had it, only at the high-angle end.

    Tested over the frozen fitted axis rather than over all θ: a dip outside
    the measured range is unobservable, and flagging it would be a claim the
    data cannot support (the ``check_stephens_positive`` convention).  Needs
    the compiled model for that axis, so it returns ``[]`` without one.

    The **instrument** quadratic alone, with no phase size or strain term, for
    the reason ``CompiledModel.instrument_fwhm_deg`` gives: the question is
    about the goniometer, and its answer must not depend on which phase one
    happens to ask about.  A sample term large enough to lift the total back
    over zero does not make U, V, W quotable.  Read a firing as "this
    resolution function is not quotable", never as a verdict on the sample.

    This is TRF's guard.  The LM driver, on a single pattern and on each
    pattern of a joint fit, also holds the **total** Γ_G², each phase's
    Gaussian size and strain included, and a width peak equation's term where
    that term is exact (WP-2153), at or above ``caglioti._MIN_GAMMA_G2`` at every
    reflection, as a linear inequality (WP-1938 D7,
    ``optimize.least_squares.gaussian_width_inequalities``), and the total
    Γ_L at or above zero (``lorentzian_width_inequalities``).  That keeps the
    width columns alive, and it does not make this guard redundant.  A phase
    term can carry the total while the instrument quadratic is negative, the
    points between reflections are not held, and a stage that starts under
    the floor builds no rows there.  So the guard can still fire under LM.
    """
    import numpy as np

    if model is None:
        return []
    if is_tof_model(model):
        return []  # a bank's resolution is ProfileTOF's, not Caglioti's
    tt = np.asarray(model.tt, dtype=np.float64)
    if tt.size == 0:
        return []
    values = {e.path: e.value for e in table.entries}
    try:
        u = values["instrument.profile.u"]
        v = values["instrument.profile.v"]
        w = values["instrument.profile.w"]
    except KeyError:  # defensive: ParameterTable always adds the five profile
        return []     # entries, so nothing in-tree reaches this

    th = np.radians(0.5 * tt)
    tan = np.tan(th)
    out: list[GuardFinding] = []
    g2 = u * tan * tan + v * tan + w
    scale = max(float(np.max(np.abs(g2))), 1.0)
    bad = g2 < -RESOLUTION_CONE_TOL * scale
    if bad.any():
        k = int(np.argmin(g2))
        out.append(GuardFinding.nonpositive_resolution(
            int(bad.sum()), int(g2.size), float(g2[k]), float(tt[k])))
    x, y = values.get("instrument.profile.x"), values.get("instrument.profile.y")
    if x is not None and y is not None:
        gl = x / np.cos(th) + y * tan
        scale = max(float(np.max(np.abs(gl))), 1.0)
        bad = gl < -RESOLUTION_CONE_TOL * scale
        if bad.any():
            k = int(np.argmin(gl))
            out.append(GuardFinding.nonpositive_resolution(
                int(bad.sum()), int(gl.size), float(gl[k]), float(tt[k]),
                width="lorentzian"))
    return out


#: a free column counts as "on its bound" within this fraction of **the closest
#: bound's own magnitude**, floored at 1 — scipy's ``rtol`` from
#: ``scipy.optimize._lsq.common.find_active_constraints``, which is the test TRF
#: itself uses to fill ``OptimizeResult.active_mask``.  Quoted rather than
#: chosen: the diagnostic and the solver then cannot hold different opinions
#: about the same column, and the value is calibrated to how far
#: ``make_strictly_feasible`` pushes an iterate off a bound it is sitting on.
#:
#: Relative it must be, because the free vector mixes units: a width in deg²
#: and a cell edge in Å share no scale.  Relative to the **span**
#: — what this was until WP-1110 — is the version that misfires, and widely: a
#: caller's ``Parameter(min=1e-14, max=1e14)`` scale gives a span of 1e14, hence
#: a tolerance of 1e6, so a scale of 1.0 sitting fourteen orders of magnitude
#: from either bound reports ``BOUND_HIT`` at every stage.  The magnitude of the
#: bound the value is near is the quantity that does not grow with how generous
#: the *other* bound was.
BOUND_HIT_RTOL = 1e-10

#: the **loose** half of WP-1434's conjunction: how close to its limit a value
#: must sit, as a fraction of that parameter's own esd.  A distance is
#: meaningless on its own — TRF keeps its iterates strictly feasible, so where
#: a boundary solution lands is a function of when the solver stopped — but it
#: is what separates a bound that is carrying load from a stage that simply
#: stopped early while still heading towards one, which the gradient cannot do
#: (both push outward).  Measured: over 32 genuinely-binding cases on FAP and
#: Si SRM 640c, with ``ftol`` swept 1e-9 … 1e-3, the largest gap was 7.7e-4
#: esd; the early-stopped row of the WP's ``make_lab6`` sweep sits at 2.36 esd
#: and a free optimum at 2.4e+3.  1e-2 is inside that window with 13x margin
#: below and 236x above, and it reads as the physical statement it is: the
#: limit and the value are the same number to a hundredth of an esd.
BOUND_HIT_ESD_FRAC = 1e-2

#: the **binding** half: how far the residual must be from orthogonal to a
#: column before the limit holding it is called active
#: (:attr:`~rietx.optimize.least_squares.LSQOutcome.residual_cosine`).  The
#: sign alone does not discriminate, because at a free optimum the gradient is
#: small and its direction arbitrary — measured, "pushes outward" reads true
#: there too.  Measured: 1.5e-2 … 2.1e-1 over the 32 binding cases against
#: 5.0e-10 at a free optimum, so 1e-4 sits 145x below the weakest binding case
#: and 2e+5 above the free one.
BOUND_HIT_COS_MIN = 1e-4


def _exact_active_bounds(outcome):
    """The driver's active set where it is exact, else ``None`` (WP-1929).

    :attr:`~rietx.optimize.least_squares.LSQOutcome.active_bounds` is exact
    under the ``lm`` driver while its step is solved by BVLS, which is while
    the columns it solves, the table's plus a Pawley block's
    (:attr:`~rietx.optimize.least_squares.LSQOutcome.n_aux`), number at most
    :data:`~rietx.optimize.lm.BVLS_MAX_COLUMNS`.  A row in it sits exactly on
    its bound with the gradient there pointing outward (WP-1937).  Above the
    cut the step is projected CG's, whose budgeted solve can stop short of a
    bound the exact one would reach (WP-1953), and
    TRF's set is scipy's mask, set within ``XTOL`` whatever the gradient.
    Neither is the multiplier test, so both return ``None`` and
    :func:`bound_findings` takes its conjunction instead.
    """
    from ..optimize.lm import BVLS_MAX_COLUMNS

    active = getattr(outcome, "active_bounds", None)
    if active is None or getattr(outcome, "solver", None) != "lm":
        return None
    if len(outcome.theta) + getattr(outcome, "n_aux", 0) > BVLS_MAX_COLUMNS:
        return None
    return active


def solved_bounds(outcome, bounds):
    """The box ``outcome``'s solve held, where it recorded one, else ``bounds``.

    ``bounds`` is the table's own ``bounds()`` now.  The two can differ where a
    limit depends on a value the commit has since moved, as the strain and
    size caps do: a limit re-read there can call an answer interior although
    the solver stopped on it (WP-2018 C3a, Q13).  So the bound
    test reads the limits the solver used (:attr:`~rietx.optimize.
    least_squares.LSQOutcome.bounds`), and the table's only on a column a
    chart change moved, which the record marks ``nan``, or where no solve
    recorded a box.
    """
    import numpy as np

    used = getattr(outcome, "bounds", None)
    lo, hi = (np.asarray(b, dtype=np.float64) for b in bounds)
    if used is None or len(used[0]) != len(lo):
        return lo, hi
    ulo, uhi = (np.asarray(b, dtype=np.float64) for b in used)
    return (np.where(np.isnan(ulo), lo, ulo), np.where(np.isnan(uhi), hi, uhi))


def undetermined_bounds(outcome, free: list[str]) -> list[str]:
    """The free paths on a limit nobody can say holds the answer (#2507).

    More limits meet at such a value than the gradient can tell apart
    (:attr:`~rietx.optimize.least_squares.LSQOutcome.active_undetermined`):
    some split of the load has this limit carrying part of it, and another has
    it carrying none.  :func:`bound_findings` skips them, and
    ``RefinedParameter.at_bound`` reads ``None`` there, never a guessed bit.
    """
    mask = getattr(outcome, "active_undetermined", None)
    if mask is None:
        return []
    return [p for p, m in zip(free, mask, strict=False) if m]


def bound_findings(bounds, free: list[str], theta, *,
                   cos=None, esd=None, active=None,
                   undetermined=()) -> list[GuardFinding]:
    """Free paths whose bound **carried load** — the one place this happens.

    ``bounds`` is the ``(lo, hi)`` pair from a
    :class:`~rietx.params.vector.ParameterTable` or a
    :class:`~rietx.params.multi.MultiParameterTable`, ``free`` its free paths
    in column order, ``theta`` the solved internal vector.

    Two consumers, and they must not be able to disagree: the ``BOUND_HIT``
    and ``FLOOR_HIT`` diagnostics built from these findings, and
    :attr:`~rietx.schemas.results.RefinedParameter.at_bound`, which is the same
    list projected onto the result rows (WP-1076).  Before that WP the loop was
    written out twice — here and in ``joint.py`` — which is a duplicate a joint
    refinement would have had to keep in step by hand.

    Only *free* paths are testable.  A tied path is not in ``theta`` and is
    never seen here, so a consumer must report it as unmeasured rather than as
    not-at-a-bound; that is what the flag's third state is for.
    ``undetermined`` (:func:`undetermined_bounds`) names the free paths that
    take the same third state, and none of them is a finding.

    **The question is "did the limit change the answer", never "is the value
    near the limit"** (WP-1434, issue #273).  An active set is identified by
    the multiplier, never by proximity (Nocedal & Wright, *Numerical
    Optimization* 2nd ed. ch. 12, 16).  Two paths ask it, and which one runs
    depends on what the driver can say.

    **Where the driver's active set is exact, it is the answer** (``active``,
    WP-1929).  The LM driver lands a row exactly on its bound, and its set
    holds a row only while the gradient there points outward (WP-1937), so
    the set is the multiplier test itself.  :func:`_exact_active_bounds` is
    the one place that decides where it is exact, and it passes ``None``
    elsewhere.  A row is at its bound iff ``active[k]`` is nonzero and
    ``theta[k]`` still sits on that limit, and the sign names the limit: −1
    the lower, +1 the upper.  The second clause is no threshold: it asks only
    whether a writer moved θ after the solve (a chart change, the
    cell-runaway clamp), to :data:`BOUND_HIT_RTOL`.  No esd window or angle
    is read on this path.  The finding still carries ``cos[k]`` as its
    evidence, and no esd gap, since the row sits on the limit.  Beside an
    inequality row on its face both are the limit's own, the row's share of
    the gradient taken out (``lm._limits_holding``, issue #2507), so the sign
    of ``cos[k]`` always names the finding's limit.

    **Elsewhere the test is a conjunction**: under TRF, and under LM above
    ``lm.BVLS_MAX_COLUMNS``.  TRF keeps its iterates strictly feasible, so
    how close a boundary solution lands is a function of the stage's
    ``ftol``: on the issue's own fixtures nine of 32 genuinely-binding cases
    ended 1e-10 to 1.6e-6 inside their limit, ``converged``, with ordinary
    esds and no flag.  No tolerance fixes that, because the distance it would
    have to admit is four orders wide across one set of fixtures.  So each
    half covers what the other cannot.  *Near the limit*, measured in the
    parameter's own esd (:data:`BOUND_HIT_ESD_FRAC`) — this is what keeps a
    stage that stopped early while still travelling towards a bound from
    being reported as having reached one.  *And still pushed into it*: the
    residual is not orthogonal to that column (:data:`BOUND_HIT_COS_MIN`) and
    the sign says the solver would leave the feasible set if it could.  At an
    unconstrained stationary point the normal equations force orthogonality
    on every free column, so a column that keeps an angle is being held by
    something, and at a limit that something is the limit.

    **The esd window is why the exact set wins where it exists.**  It is the
    loose half, and a parameter the data barely measure carries a window wide
    enough to reach a limit it is nowhere near: brucite's
    ``instrument.profile.u`` refined to −0.0016 ± 2359 and was flagged at its
    bound of −0.05.  An exact set cannot make that claim, so the window is
    kept only where no driver gives one.

    ``cos`` is
    :attr:`~rietx.optimize.least_squares.LSQOutcome.residual_cosine` and
    ``esd`` its ``stderr_internal``, both in the same column order as
    ``free``.  **Both are optional and the fallback is the pre-WP-1434 test**,
    a bare distance against :data:`BOUND_HIT_RTOL`: a caller with no solve
    behind it (or a stage whose covariance was not computed) still gets an
    answer, and the same answer it used to get.  A non-finite or non-positive
    esd falls back per column, which is what a direction the data cannot
    measure has (``ParameterTable.unmeasured_rows``); its cosine is ~0, so the
    conjunction declines it either way.

    Both distance paths keep the clause making a bound active only when it is
    the **nearer** of the two: on a narrow interval both thresholds can cover
    the whole span, and without it which bound gets reported is decided by
    the order the branches are written in rather than by where the value
    sits.

    **A floor is an ordinary bound** (WP-1938).  Every entry is refined in
    its own units, so a scale or width declared ``min=0`` has a finite lower
    limit of 0 and is tested like any other.  Each finding carries the limit
    it was found against (:attr:`GuardFinding.limit`), and a floor's finding
    is ``FLOOR_HIT`` (WP-1929), so the diagnostic can tell a quantity that
    cannot go negative from a bound a caller could widen.
    """
    import numpy as np

    lo, hi = bounds
    out: list[GuardFinding] = []
    if active is not None:
        for k, path in enumerate(free):
            if active[k] == 0 or path in undetermined:
                continue
            side, limit = ("lower", lo[k]) if active[k] < 0 else ("upper", hi[k])
            # a set read in another chart (``rechart_outcome`` carries it
            # unchanged) could name a side the table leaves unbounded
            if not np.isfinite(limit):
                continue
            # the set describes the point the driver returned; a writer that
            # moved θ after the solve (a chart change, the cell-runaway clamp)
            # leaves it describing a value the row no longer holds
            if abs(theta[k] - limit) > BOUND_HIT_RTOL * max(1.0, abs(limit)):
                continue
            c = None if cos is None else float(cos[k])
            out.append(GuardFinding.at_bound(path, c,
                                             limit=(side, float(limit))))
        return out

    for k, path in enumerate(free):
        t = theta[k]
        below, above = t - lo[k], hi[k] - t
        # the nearer limit is the only candidate; ``None`` where it is infinite
        if below <= above:
            gap, limit, sign, side = below, lo[k], +1.0, "lower"
        else:
            gap, limit, sign, side = above, hi[k], -1.0, "upper"
        if not np.isfinite(limit) or path in undetermined:
            continue

        e = None if esd is None else esd[k]
        # the esd window is the *loose* half and is only ever evaluated as
        # half of the conjunction: without ``cos`` there is nothing to pair it
        # with, so the fallback is the pre-WP-1434 distance, exactly as this
        # docstring promises.  Widening the window without the binding test
        # would report every column within a hundredth of an esd of a limit.
        if cos is not None and e is not None and np.isfinite(e) and e > 0.0:
            near, scaled = gap <= BOUND_HIT_ESD_FRAC * e, gap / e
        else:
            near, scaled = gap <= BOUND_HIT_RTOL * max(1.0, abs(limit)), None
        if not near:
            continue

        which = (side, float(limit))
        if cos is None:
            out.append(GuardFinding.at_bound(path, limit=which))
            continue
        c = float(cos[k])
        # ``sign`` is +1 at a lower limit, where a solver still pressing
        # outward would be *lowering* θ, i.e. g > 0; −1 at an upper one
        if sign * c > 0.0 and abs(c) >= BOUND_HIT_COS_MIN:
            out.append(GuardFinding.at_bound(path, c, scaled, limit=which))
    return out


def row_findings(outcome, free: list[str]) -> list[GuardFinding]:
    """The inequality rows that hold the answer, one finding per block, as
    :func:`bound_findings` takes the box (WP-2018 Q4).

    WP-1929 keeps a row on its bound in the matrix and flags it
    ``at_bound``.  A Γ_G² row is that bound on a combination of columns:
    where the data ask for no Gaussian width at a reflection, the row holds
    U, V, W and the phase's Gaussian terms together, and before this they
    read ``at_bound`` False beside free-fit esds, with the only record a
    ``CONSTRAINT_ACTIVE`` naming no path.  So every free column a holding
    row reaches is reported, read off the driver's own test
    (:attr:`~rietx.optimize.least_squares.LSQOutcome.active_rows`: on the
    face, positive multiplier) where its box set is exact
    (:func:`_exact_active_bounds`), and nowhere else.

    A tied entry's own bound rows are left out: :func:`tied_bound_findings`
    reports the tied value, which is the row's meaning, and its source
    columns are not the thing held.
    """
    rows = getattr(outcome, "active_rows", None)
    if not rows or _exact_active_bounds(outcome) is None:
        return []
    out: list[GuardFinding] = []
    for label in sorted(rows):
        if pressed_tied_paths({label: 1}):
            continue
        mask = rows[label]
        paths = tuple(p for p, m in zip(free, mask, strict=False) if m)
        if paths:
            out.append(GuardFinding.constraint_active(label, paths))
    return out


def pressed_blocks(outcome) -> dict[str, int]:
    """The inequality blocks that shaped a step and that the answer sits on,
    with their step counts.

    :attr:`~rietx.optimize.least_squares.LSQOutcome.truncated_by` is the
    search's record.  A trial that was rejected, a crossing the fit later left,
    and a rounding at a box face a row coincides with all count there, so a
    statement about the answer reads this instead (WP-2018).  An outcome that
    did not record its faces withdraws nothing.
    """
    by = getattr(outcome, "truncated_by", None) or {}
    face = getattr(outcome, "blocks_on_face", None)
    return dict(by) if face is None else {k: n for k, n in by.items() if k in face}


def pressed_tied_paths(truncated_by) -> set[str]:
    """The tied entries whose bound rows shaped a step, read off the labels
    :func:`~rietx.optimize.least_squares.tied_bound_inequalities` writes
    (``"<path> bounds"``, a joint fit's ``"pattern.<h> <path> bounds"`` and
    ``"parametric equation '<name>' (<target> bounds)"``).  A label of any
    other block (the Stephens cone, the width floors) names no tied entry."""
    out: set[str] = set()
    for label, n in (truncated_by or {}).items():
        if not n:
            continue
        m = (re.search(r"\((\S+) bounds\)$", label)
             or re.fullmatch(r"(?:pattern\.\d+ )?(\S+) bounds", label))
        if m:
            out.add(m.group(1))
    return out


def tied_bound_findings(table, pressed: set[str], esd: dict[str, float], *,
                        scope: str = "") -> list[GuardFinding]:
    """Tied values held on their own limit at the answer (WP-1325).

    :func:`bound_findings` tests free columns only.  A tied entry with a finite
    bound gets an LM row instead
    (:func:`~rietx.optimize.least_squares.tied_bound_inequalities`), and the
    step holds the value on it.  This is that entry's half of the one bound
    test, so ``BOUND_HIT``/``FLOOR_HIT`` and ``RefinedParameter.at_bound``
    report a held tied value as they report a free column on its bound
    (settled by Claude 2026-11-09 under that rule and the guard rule that
    every diagnostic carries its paths in ``where``).

    It is :func:`bound_findings`' conjunction, read for a row.  *Pushed into
    the limit*: the row shaped at least one step of the stage and the answer
    is on its face (``pressed``, from :func:`pressed_tied_paths` over
    :func:`pressed_blocks`), the driver's own record that the limit
    carried load.  *And still on it at the answer*: the value sits within
    :data:`BOUND_HIT_ESD_FRAC` of its own esd of the nearer limit.  The face
    is :data:`~rietx.optimize.least_squares.TIED_BOUND_MARGIN` of the row's
    scale inside the bound, far under that window.  A row that pressed and let
    go leaves the value an ordinary distance away, and no finding.  No esd
    (no covariance, or a row on a column that measured nothing) declines the
    entry: a distance alone is the test WP-1434 retired.

    ``esd`` is :meth:`~rietx.params.vector.ParameterTable.stderr_physical`'s
    map for this table.  ``scope`` prefixes each finding's path, as a joint
    fit spells a per-pattern row (``"pattern.1."``); a joint caller passes
    ``""`` for a shared entry.
    """
    import math

    out: list[GuardFinding] = []
    if not pressed:
        return out
    free = set(table.free_paths)
    for e in table.entries:
        if e.path not in pressed or e.path in free:
            continue
        below, above = e.value - e.lo, e.hi - e.value
        side, limit, gap = (("lower", e.lo, below) if below <= above
                            else ("upper", e.hi, above))
        if not math.isfinite(limit):
            continue
        sd = esd.get(e.path)
        if sd is None or not math.isfinite(sd) or sd <= 0.0:
            continue
        if abs(gap) <= BOUND_HIT_ESD_FRAC * sd:
            out.append(GuardFinding.tied_at_bound(
                scope + e.path, abs(gap) / sd, limit=(side, float(limit))))
    return out


def check_discarded_directions(jac, free: list[str],
                               flat: list[GuardFinding],
                               basis=None) -> list[GuardFinding]:
    """``COVARIANCE_DIRECTION_DISCARDED``: the parameters a direction the solve
    discards reaches, one finding for the solve (WP-1535).

    One pair already inside a ``FLAT_DIRECTION`` finding adds nothing, since
    that finding says the same thing about the same two paths.  A set of three
    or more is always reported, since only this code says that none of them has
    an esd.  The statistic and the derivation of *touched* are
    :func:`~rietx.optimize.statistics.discarded_directions`'.  ``basis`` is
    the solve's ``LSQOutcome.flat_basis``.
    """
    from ..optimize.statistics import discarded_directions

    if jac.shape[1] != len(free):  # ``soft_modes``' guard: names must match columns
        return []
    n, touched = discarded_directions(jac, flat=basis)
    if n == 0:
        return []
    paths = tuple(free[i] for i in touched)
    if len(paths) <= 2 and any(set(paths) <= set(f.paths) for f in flat):
        return []
    return [GuardFinding.discarded_direction(paths, n)]


def check_march_flat(table, model) -> list[GuardFinding]:
    """A refined March-Dollase r that stands at 1 in a cubic phase.

    The orbit mean of cos²α is 1/3 there whatever the axis
    (``preferred_orientation.march_flat_at_one``, an integer count), so the
    data give r no gradient, and a fit that starts r at its default 1 ends
    there on any pattern.  The columns are the ones the solve wrote as zeros
    (``least_squares.flat_march_columns``), so the finding and the missing esd
    are one statement.  ``r`` anywhere else is a value the data moved.
    """
    from ..optimize.least_squares import flat_march_columns

    if model is None or not table.free_paths:
        return []
    return [GuardFinding.march_flat(p) for paths in
            flat_march_columns(model, table, table.x0()).values() for p in paths]


def name_floating_origins(findings: list[GuardFinding], tables,
                          unscoped=lambda p: p) -> list[GuardFinding]:
    """``findings`` with a polar group's walking origin named in ``detail``.

    A flat pair or a discarded direction says the data fix only a combination
    of its parameters.  Where that combination is a phase of a polar group
    sliding along its axis, the advice both codes give (a wider range, a value
    known independently) cannot help, because no pattern fixes an origin that
    is a convention.  The table answers whether the free columns slide the
    phase (``ParameterTable.undeclared_slides``), so nothing is read off the
    names.  A pair is said so only where both of its members move along the
    direction.  A joint fit passes every pattern's table, and a slide counts
    where each of them allows it; ``unscoped`` turns its names into a table's.
    """
    out = []
    for finding in findings:
        paths = [unscoped(p) for p in finding.paths]
        asked = [t.undeclared_slides(paths) for t in tables]
        slides = [s for s in asked[0] if all(s in a for a in asked[1:])] if asked else []
        if finding.code == "FLAT_DIRECTION":
            slides = [s for s in slides
                      if all(s in tables[0].undeclared_slides([p]) for p in paths)]
        text = " ".join(
            f"Phase {ip} ({sg}) has a floating origin along {list(f)}: its free "
            f"coordinates can slide along it together and change no intensity."
            for ip, sg, f in slides)
        out.append(dataclasses.replace(finding, detail=text) if text else finding)
    return out


def outcome_discarded_directions(outcome, free: list[str],
                                 flat: list[GuardFinding]) -> list[GuardFinding]:
    """:func:`check_discarded_directions` on the directions the solve's own
    covariance discarded (``LSQOutcome.discarded``, WP-2219).

    Those are the columns whose esds the solve left absent, so the finding
    and the missing esds name one set.  The test ran on the matrix the
    covariance cut, a Pawley intensity block and a joint fit's penalty rows
    included.  Only table paths are named: a touched intensity has no path,
    and is read from ``RefinementResult.overlap_groups`` and the off-data
    note.  An outcome without the record (a chart matrix moved its columns)
    is read off its Jacobian as before, which a Pawley solve's omits.
    """
    disc = getattr(outcome, "discarded", None)
    if disc is None or len(outcome.theta) != len(free):
        if getattr(outcome, "n_aux", 0) or outcome.jac is None:
            return []
        from ..optimize.least_squares import covariance_jacobian

        return check_discarded_directions(covariance_jacobian(outcome, free),
                                          free, flat,
                                          getattr(outcome, "flat_basis", None))
    n, touched = disc
    paths = tuple(free[i] for i in touched if i < len(free))
    if n == 0 or not paths:
        return []
    if len(paths) <= 2 and any(set(paths) <= set(f.paths) for f in flat):
        return []
    return [GuardFinding.discarded_direction(paths, n)]


def _correlation_findings(corr, free: list[str], threshold: float
                          ) -> tuple[list["GuardFinding"], list["GuardFinding"]]:
    """``high_correlations`` and ``flat_directions`` off one correlation matrix.

    One function for both runners, :func:`check_guards` and the joint fit's
    ``_top_diagnostics`` (WP-2028 task 7).  The pairs above ``threshold`` are
    joined into groups and each group is one finding (WP-1460: one degeneracy
    across n parameters was n(n-1)/2 rows).  The pairs at or above
    ``FLAT_DIRECTION_RHO`` are grouped the same way into flat directions.  Every
    pair's own ρ stays in ``Identifiability.correlation``, ``None`` where a member
    has no esd (:func:`quoted_correlation`).

    **A group is a connected component**, so a member is above the threshold
    against at least one other and not always against all of them.  It is no
    count of directions: a group can hold two, and the eigenvalues of its own
    correlations do not say so (brucite's six members read as one, and two of
    them must be held before no pair is above 0.98).  So the text claims a group
    and gives the weakest |ρ| inside it.

    The pairs are thresholded as one mask over the upper triangle (WP-2356),
    which a ``nan`` pair fails.  Groups come in the order of their first member.
    """
    import numpy as np

    n = len(free)
    corr = np.asarray(corr)
    if n < 2:
        return [], []
    upper = np.abs(corr[:n, :n])
    with np.errstate(invalid="ignore"):
        over = np.triu(upper > threshold, 1)
        flat = over & (upper >= FLAT_DIRECTION_RHO)
    # |ρ| = 1.000 is a rank statement, not a strong correlation, and saying so
    # in the same vocabulary as ρ = 0.96 undersells it.  Reported *beside* the
    # correlation rather than instead of it: the series code-count precedent
    # (WP-1110), where the sharper finding rides alongside the ones it sharpens,
    # so no existing consumer loses a row it counts on.
    return (_group_findings(corr, over, free, GuardFinding.correlation),
            _group_findings(corr, flat, free, GuardFinding.flat_direction, _FLAT_CLAIM))


def _group_findings(corr, linked, free: list[str], pair,
                    claim: str = "") -> list["GuardFinding"]:
    """One finding per connected component of ``linked``, an upper-triangle
    mask: ``pair(a, b, ρ)`` for two members, and the same code's group for more."""
    import numpy as np
    from scipy.sparse import coo_array
    from scipy.sparse.csgraph import connected_components

    rows, cols = np.nonzero(linked)
    if not len(rows):
        return []
    # the linked columns alone, so an unlinked one is no component to walk
    members, at = np.unique(np.concatenate([rows, cols]), return_inverse=True)
    graph = coo_array((np.ones(len(rows), dtype=np.int8),
                       (at[:len(rows)], at[len(rows):])),
                      shape=(len(members), len(members)))
    _, label = connected_components(graph, directed=False)
    order = np.argsort(label, kind="stable")
    groups = np.split(members[order], np.flatnonzero(np.diff(label[order])) + 1)
    out = []
    for idx in sorted(groups, key=lambda g: g[0]):
        i, j = np.triu_indices(len(idx), 1)
        # the upper half, which ``CorrelationMatrix`` packs: a quoted ρ is its entry
        rho = corr[idx[i], idx[j]]
        mag = np.abs(rho)
        found = pair(free[idx[0]], free[idx[-1]], rho[np.nanargmax(mag)])
        if len(idx) > 2:
            found = GuardFinding._group(found.code, [free[k] for k in idx],
                                        found.value, np.nanmin(mag), claim)
        out.append(found)
    return out


def answer_correlation(outcome, free: list[str], *, col_maps=None,
                       withheld: Iterable[str] = ()):
    """The correlation matrix the guards threshold and a result carries, for
    both runners (WP-1990), ``None`` where the solve formed none.

    A ρ against a direction the Jacobian cannot resolve is rounding
    (:func:`~rietx.optimize.statistics.resolved_correlation`, WP-2050), so such
    a pair is ``nan`` and never crosses a threshold.  It is not shown to a user;
    the unresolved mask is the developer's signal, asserted by a nightly test
    (ruled 2026-11-01).  A joint fit gives ``col_maps``, each pattern's columns
    (``MultiParameterTable.col_map``), which keep that cut from growing with the
    patterns.  A direction only a restraint or a penalty fixes stays determined,
    because every row the covariance held is read.

    **A free parameter whose esd the result withholds has no ρ either**: a
    column that moved nothing, a Stephens coefficient whose esd the strain
    tangent's floor sets (``face_esd_ratios``), and the paths in ``withheld``,
    which the caller names because only the runner knows a cell was put back
    after the last solve (``StageResult.cell_reset``).

    A Pawley solve resolved its own matrix, whose intensity columns are not on
    the outcome (``LSQOutcome.resolved``).
    """
    import numpy as np

    from ..optimize.least_squares import covariance_jacobian, floor_sets_esd
    from ..optimize.statistics import blank_unmeasured_pairs, resolved_correlation

    if outcome.correlation is None:
        return None
    corr = np.asarray(outcome.correlation)
    if getattr(outcome, "resolved", None) is not None:
        corr = np.asarray(outcome.resolved.rho)
    elif outcome.jac is not None and not outcome.n_aux and len(free) > 1:
        try:
            corr, _ = resolved_correlation(
                corr, covariance_jacobian(outcome, free), col_maps)
        except np.linalg.LinAlgError:
            # ``soft_modes``' rule: the stage's ``COVARIANCE_UNAVAILABLE``
            # already said so
            if getattr(outcome, "covariance_error", None) is None:
                raise
    gone = {p for p, r in (getattr(outcome, "face_esd_ratios", None) or {}).items()
            if floor_sets_esd(r)}
    gone.update(withheld)
    return blank_unmeasured_pairs(corr, getattr(outcome, "stderr_internal", None),
                                  [i for i, p in enumerate(free) if p in gone])


def quoted_correlation(corr, outcome, free: list[str]):
    """:func:`answer_correlation`'s matrix as the result quotes it: ``nan`` too
    for every pair of a parameter with no esd (WP-1990).

    What is left of those lie on a direction the covariance solve discarded
    (WP-2219).  The pseudo-inverse gives such a parameter the spread along the
    directions it kept, and its ρ rests on that spread: 0.85, −0.58 and −0.06
    inside one fluorite triple, and +1.000 for two scales that can only trade
    against each other.  That is no measurement of ρ.  The guards
    still threshold the number, since a |ρ| near 1 is how ``FLAT_DIRECTION``
    names an exact pair, and ``COVARIANCE_DIRECTION_DISCARDED`` leaves such a
    pair to it.

    A pair holding a moment keeps its number.
    ``report.magnetic._pair_degenerate_moments`` finds two moments the powder
    measures only together by their row in ``top_correlations``, on both esds
    being absent.  It reads pairs of moments alone, and the exception covers a
    moment's other pairs too, because what a magnetic fit prints is the magnetic
    path's owner's to change (#1075).
    """
    import numpy as np

    stderr = getattr(outcome, "stderr_internal", None)
    if corr is None or stderr is None or np.shape(stderr) != np.shape(corr)[:1]:
        return corr
    moment = np.array([".moment." in p for p in free], dtype=bool)
    gone = ~np.isfinite(np.asarray(stderr, dtype=float)) & ~moment
    if not gone.any():
        return corr
    out = np.array(corr, dtype=float)
    out[(gone[:, None] | gone) & ~(moment[:, None] | moment)] = np.nan
    np.fill_diagonal(out, np.diag(corr))
    return out


def measure_screens(report: GuardReport, table, outcome, model=None, *,
                    scan_exchangeability: bool = False, absent: Sequence[str] = (),
                    withheld: Iterable[str] = ()):
    """Fill ``report``'s ``measured_*`` fields and return the correlation they read.

    The one writer of those fields: :func:`check_guards` calls it on a solve's
    outcome, and a history step on its Jacobian taken again (WP-1990).  The
    matrix returned is the resolved one the guards threshold, ``None`` where
    there is none.

    ``absent`` names free columns the caller cannot vouch for.  An R² of one,
    or on a block that holds one, is left out, by the rule
    :func:`~rietx.optimize.statistics.block_projection_r2` has for a ``nan``
    column.  The worst pairs, the soft modes and the exchange scan rank or
    span every column, so any absent column leaves all three empty, and the
    whole matrix they are cut from ``None``.

    ``withheld`` names the paths whose esds the result withholds, and is
    :func:`answer_correlation`'s.
    """
    import numpy as np

    from ..optimize.identifiability import exchangeability_scan, soft_modes, top_correlations
    from ..optimize.statistics import (
        background_absorption,
        extra_peak_absorption,
        roughness_absorption,
    )
    from ..schemas.results import CorrelationMatrix

    free = table.free_paths
    if len(free) < 2:
        return None
    gone = [i for i, p in enumerate(free) if p in absent]
    corr = answer_correlation(outcome, free, withheld=withheld)
    # measured once (WP-1056): the matrix the guards threshold, less the pairs
    # of a parameter with no esd
    if corr is not None and not gone:
        quoted = quoted_correlation(corr, outcome, free)
        report.measured_top_correlations = top_correlations(quoted, free)
        if quoted.shape == (len(free), len(free)):
            # and the whole of it, which top_correlations cuts to five (WP-1990)
            report.measured_correlation = CorrelationMatrix.from_square(free, quoted)

    if outcome.jac is not None:
        jac = outcome.jac
        if gone:
            jac = np.array(jac, dtype=np.float64)
            jac[:, gone] = np.nan
        # the screened table travels to the result whole (WP-1055)
        peak_prefixes = (model.peak_component_prefixes() if model is not None
                         else frozenset())
        report.measured_background_absorption = background_absorption(
            jac, free, peak_prefixes)
        report.measured_extra_peak_absorption = extra_peak_absorption(
            jac, free, peak_prefixes)
        report.measured_roughness_absorption = roughness_absorption(
            jac, free, peak_prefixes)
        if gone:
            return corr
        try:
            report.measured_soft_modes = soft_modes(jac, free)
        except np.linalg.LinAlgError:
            # the unit-column Gram is the matrix the esd computation already
            # failed to eigensolve (WP-1333, issue #225): the stage has said so
            # through ``COVARIANCE_UNAVAILABLE``, and a second raise of the
            # same failure here would discard the answer that guard kept.
            # Anywhere the covariance *did* form, this stays loud.
            if getattr(outcome, "covariance_error", None) is None:
                raise
        if scan_exchangeability and model is not None:
            report.measured_exchangeability = exchangeability_scan(model, table)
    return corr


def check_guards(table, outcome, threshold: float,
                 model=None, scan_exchangeability: bool = False,
                 withheld: Iterable[str] = ()) -> GuardReport:
    """Correlation, bound, ADP-, strain- and
    resolution-shape guards.

    ``scan_exchangeability`` additionally runs the WP-1056 held-parameter
    scan (one extra evaluate-only Jacobian), which only the answer-producing
    stage should pay for — ``_run_stage`` passes ``stage_index == n_stages``.
    ``withheld`` is :func:`answer_correlation`'s.
    """
    import numpy as np

    report = GuardReport()
    report.nonpositive_adps = check_adp_positive_definite(table, model)
    report.nonpositive_strain = check_stephens_positive(table, model)
    report.nonpositive_texture = check_texture_positive(table, model)
    report.nonpositive_peak_width = check_peak_width_positive(table, model)
    report.nonpositive_resolution = check_resolution_positive(table, model)
    report.large_biso = check_biso_plausible(table, model)
    report.negative_biso = check_biso_negative(table, model)
    report.unsupported_resolution = check_resolution_supported(table, model)
    report.narrow_humps = check_hump_width(table, model)
    free = table.free_paths

    corr = measure_screens(report, table, outcome, model,
                           scan_exchangeability=scan_exchangeability,
                           withheld=withheld)
    if corr is not None:
        report.high_correlations, report.flat_directions = (
            _correlation_findings(corr, free, threshold))
        report.flat_directions = name_floating_origins(
            report.flat_directions, [table])
    report.flat_directions += check_march_flat(table, model)

    if outcome.jac is not None and len(free) > 1:
        try:
            # no esds, nothing to qualify.  The matrix is the one the
            # covariance cut: a moment angle the stationary test left out
            # (WP-1929) is a zero column here too, and a Pawley solve's
            # intensity block, which ``outcome.jac`` omits, is in it (WP-2219)
            if outcome.correlation is not None:
                report.discarded_directions = name_floating_origins(
                    outcome_discarded_directions(
                        outcome, free, report.flat_directions), [table])
        except np.linalg.LinAlgError:
            # ``soft_modes``' rule above: the stage already said so
            if getattr(outcome, "covariance_error", None) is None:
                raise

    report.undetermined_bounds = undetermined_bounds(outcome, free)
    report.at_bounds = bound_findings(
        solved_bounds(outcome, table.bounds()), free, outcome.theta,
        cos=getattr(outcome, "residual_cosine", None),
        esd=getattr(outcome, "stderr_internal", None),
        active=_exact_active_bounds(outcome),
        undetermined=report.undetermined_bounds)
    # the rows an LM inequality block holds at the answer, taken as the box
    # is (WP-2018 Q4): ``at_bound`` projects them, ``CONSTRAINT_ACTIVE`` names
    # them, and ``refine._guard_diagnostics`` leaves them to that finding
    report.at_bounds += row_findings(outcome, free)
    # a tied value the LM step held on its own limit (WP-1325): the esds are
    # built only when a tied bound row pressed, which a default table never has
    pressed = pressed_tied_paths(pressed_blocks(outcome))
    sd_internal = getattr(outcome, "stderr_internal", None)
    if pressed and sd_internal is not None:
        report.at_bounds += tied_bound_findings(
            table, pressed,
            # the result's own esds, a tie the data determine included
            # (WP-2230), as the joint fit's per-pattern build reads them
            table.stderr_physical(
                outcome.theta, sd_internal, outcome.correlation,
                discarded=getattr(outcome, "discarded_subspace", None)))
    return report
