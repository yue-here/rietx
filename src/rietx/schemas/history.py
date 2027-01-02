"""Schemas for the refinement history DAG.

A refinement is a walk through parameter space made of discrete, addressable
steps.  Each node records the *state* the refinement was in — enough to
reconstruct it exactly — plus the action that produced it and the agreement
statistics it achieved.  Nodes are immutable; named refs (``head``, tags) are
the mutable pointers into them, the split git uses between objects and refs.

Nodes deliberately store **state, not results**: ``y_calc`` and the agreement
indices are a pure function of ``(state, pattern)`` and are recomputed on
demand.  On the 11-BM NAC acceptance case a state-only node is ~10 kB against
~1.24 MB for one carrying the fitted curves, which is what makes wide
branching (and tree search) affordable.

Branch points sit at stage boundaries because that is where the compiled model
is legitimately regenerated — the frozen-per-stage discreteness invariant (see
``model/forward.py``) forbids changing the reflection list, symmetry-op
subsets, FCJ node counts or window ranges *within* a least-squares run.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import Field, model_validator

from .common import (
    SCHEMA_VERSION,
    Base,
    Diagnostic,
    Mode,
    Parameter,
    read_flags_as_unset,
    stamped_before_setting,
)
from .instrument import Instrument

# ``StageSpec``/``PlanSpec`` used to be *defined* here, in parallel with a second
# copy in ``agent.py`` that had a ``strain_seed`` field this one lacked — so a
# Stephens stage lost its seed on the way through a history tree.  One schema
# lives in ``schemas/plan.py`` (WP-1004); the compat re-export was deleted
# pre-freeze (WP-1003), so import both from there.
from .params import TieSpec
from .plan import (
    CORRELATION_GUARD,
    PHASE_SUPPORT_SIGMA,
    PREDICTED_CHI2_REDUCTION_TOL,
    SHIFT_OVER_ESD_TOL,
    PlanSpec,
)
from .plan import StageSpec as _StageSpec
from .plan import TieAxialRatios as _TieAxialRatios
from .results import SolvedLines, Statistics
from .structure import Structure

#: What produced a node.  **Every member is committed by some verb** — a
#: vocabulary is a claim about what the package does, and one member is not a
#: reservation for later.  It carried a ``"lebail_update"`` until WP-1076 that
#: no code path ever committed: a Le Bail stage refreshes its intensities
#: inside itself, and the refreshed values ride on the ``"stage"`` node's
#: ``ReflectionState``, so a node of that kind had nothing left to record.
NodeKind = Literal["root", "stage", "set_vary", "set_value", "set_tie",
                   "set_variable", "set_hold", "edit_model", "merge"]


class NodeAction(Base):
    """The edge operation that produced a node from its parent or parents.

    For a ``"stage"`` action the fields are the stage's *own* arguments, because
    ``Refinement.cherry_pick`` reconstructs a ``Stage`` from them and re-runs it
    elsewhere — so a field missing here is a stage that replays differently from
    the one recorded.  ``seed``/``strain_seed`` were added in WP-1004 for exactly
    that reason: without them a cherry-picked extinction stage left its
    coefficient on the floor its seed lifts it off, and a Stephens stage started
    from the all-zero block the seed exists to avoid.  Both are additive with a 0.0
    default, which is the no-seed behaviour, so pre-v1.0 nodes replay unchanged.
    ``restraint_weight_scale`` (WP-1074) is the same rule for eq (7)'s c_w: a
    stiff early stage cherry-picked without it would run its restraints at the
    weight the *schedule* had already relaxed to.  Additive with a 1.0 default,
    which is the no-scaling behaviour.

    ``ftol``/``window_slack_deg`` (WP-1123) close the same gap for the two
    fields WP-1113 and WP-1112 added to ``Stage``, and ``ftol`` records the
    tolerance the stage **ran** at rather than the one it declared: under a
    plan's schedule an intermediate stage declares nothing and still stops at
    1e-6, so a node holding ``None`` would replay the one thing the original
    run did not do.  Additive, both defaulting to the solver/compiler default,
    so a pre-WP-1123 node replays exactly as it did.

    ``phase_support_sigma``/``correlation_guard`` (WP-2002, B1) are the two
    plan settings a stage reads, recorded as the stage **ran** them for
    ``ftol``'s reason: they are ``Refinement.run_stage`` keywords rather than
    ``Stage`` fields, so a cherry-pick that rebuilt the ``Stage`` alone would
    replay a stage run with the hold off, or at 5σ, at the default 3σ.  The
    defaults are literals, the 3σ and 0.98 every node written before the
    fields ran under unless a plan set another guard, so an old node loads
    and replays as it always did.  Written on ``"stage"`` nodes only; every
    other kind carries the defaults, which is what ``replay`` reads them at.

    ``shift_over_esd_tol`` (WP-2317 R6) is the shift test the stage stopped
    on, for the same reason: a plan's last stage takes it from
    ``RefinementPlan.shift_over_esd_tol``, so a cherry-pick that rebuilt the
    ``Stage`` alone would replay a stage that stopped at 0.1 esd as one run
    to the solver's 1e-9.  ``None`` is the ftol alone, what every node written
    before the field ran, so an old node replays as it always did.
    ``predicted_chi2_reduction_tol`` (#2721) is the fall in χ² that held that test
    back, a ``run_stage`` keyword for the same reason.  ``None`` is the shift
    test alone, what every node written before the field ran.

    ``window_area_tol`` (WP-2002, the sixth round's Q1 and Q2) is the area
    fraction the stage's windows were compiled to drop, a ``run_stage``
    keyword for the same reason: a plan's closing stage runs at
    ``RefinementPlan.closing_window_tol``, and a cherry-pick or ``replay`` at
    the default would solve or draw a different model.  ``None`` is
    ``forward.WINDOW_AREA_TOL``, what every declared stage and every node
    written before the field ran; ``compile_model``'s own ``None`` is the
    closing stage's fraction, so a reader passes this through
    ``forward.recorded_window_tol`` (the seventh round's Q1).

    ``lorentz_window_tol`` (issue #193) is ``ftol``'s rule for a bank's
    Lorentzian window tolerance: the value the plan's schedule handed the
    stage (``RefinementPlan.stage_lorentz_window_tols``), so a cherry-pick of
    a coarse stage compiles the windows it compiled and ``replay`` re-measures
    it on them.  A ``Stage`` field, so ``api_call`` prints it inside the
    ``Stage``.  ``None`` is the answer tolerance,
    ``forward_tof.TOF_WINDOW_AREA_TOL``, and what every node off a bank and
    every node written before the field carries.

    ``tie_axial_ratios`` (WP-2012) is the ``Stage`` field, so a cherry-pick of a lab
    preset's axial stage ties the pair where that stage would.  Additive, with
    ``False`` the behaviour of every stage written before it.

    ``ties``/``untied`` (WP-1070) are the ``"set_tie"`` action's own arguments,
    additive under the same rule.  They record what the action *did*, not the
    state it left: the whole tie register lives on
    :attr:`RefinementState.ties`, which is what a checkout restores — exactly as
    ``turn_on`` describes a ``set_vary`` whose result is read off ``free_paths``.
    A ``"stage"`` node's ``turn_off`` is the stage's fixes (WP-2208), applied
    after its ``turn_on``; for the closing stage of a plan that fixes, they are
    the model's paths the declared stages left fixed.
    ``held``/``unheld`` (WP-1435) are ``"set_hold"``'s, on that same pattern,
    against :attr:`RefinementState.holds`.  Nothing writes a ``"set_hold"``
    node now: ``Refinement.hold`` writes the refine setting and records a
    ``"set_vary"`` node (WP-2341).  An old one still reads and replays.

    ``lebail_cycles`` and ``lebail_tol`` keep the defaults of the stage a node
    without them ran (WP-1542): three cycles, no test.  The stage's own defaults
    moved, and these must not follow them, or an old node replays what it never
    ran.  Every stage now writes both.

    Attributes
    ----------
    kind
        What made the step: ``root``, ``stage``, ``set_vary``, ``set_value``,
        ``set_tie``, ``set_variable``, ``set_hold``, ``edit_model`` or ``merge``. It
        decides which of the other fields mean anything.
    name
        The stage's name, or the label of an edit or a merge. Empty for the other
        kinds.
    turn_on
        For a stage, the patterns of the parameters it freed. For ``set_vary``, the
        dot-paths it set to refine.
    turn_off
        For a stage, the patterns of the parameters it fixed. For ``set_vary``, the
        dot-paths it fixed.
    unset
        The dot-paths that ``set_vary(paths, None)`` gave back to the plan.
    values
        The new values that ``set_value`` wrote, by dot-path, each in the
        parameter's own unit.
    max_iter
        The stage's iteration budget.
    lebail_cycles
        The most Le Bail cycles before and after each solve.
    lebail_tol
        The share of the Bragg counts that ended the Le Bail cycles. 0 means the
        stage ran exactly ``lebail_cycles`` of them.
    seed
        The value given to a freed parameter that sat on a lower bound of 0 or
        above. 0 means none was given.
    strain_seed
        The microstrain, in ppm, that a Stephens strain block starts from where it
        was all zero, or where its values gave a negative width. 0 means the stage
        named none.
    restraint_weight_scale
        The factor on the weight of the restraints.
    ftol
        The relative change in cost the stage stopped on, which a plan may have set.
        ``None`` means the solver's 1e-9.
    window_slack_deg
        The extra 2θ on each side of every reflection's window, in degrees, where
        the stage named one. ``None`` means 0.3°, or less where ``movement_slack``
        is ``True``.
    window_area_tol
        The fraction of each peak's area that the stage's windows left out. ``None``
        means 2 % on a 2θ pattern. Time of flight does not use it, and is ``None``
        too.
    movement_slack
        ``True`` where each window's extra width was sized from the shifts the stage
        could make. ``False`` where it was the same for every reflection.
    phase_support_sigma
        How many esds from zero a phase's scale had to be for the stage to count the
        phase as seen. ``None`` where that test was off.
    correlation_guard
        The size of a correlation above which the stage reported a pair of
        parameters.
    shift_over_esd_tol
        The stage also stopped once every shift was below this fraction of its esd.
        ``None`` means it stopped on ``ftol`` alone.
    predicted_chi2_reduction_tol
        The stage did not stop on its shifts while its next step was predicted to
        lower χ² by more than this fraction. ``None`` means nothing held that stop
        back.
    lorentz_window_tol
        For time of flight, the fraction of each peak's Lorentzian part that a
        window could leave out on each side. ``None`` means 1e-4. It is ``None`` on
        every 2θ pattern.
    tie_axial_ratios
        ``auto`` where the stage could tie the axial divergence ratio H/L to S/L.
        ``False`` where it could not.
    ties
        The ties that ``set_tie`` made, by the dot-path of the parameter that
        follows.
    untied
        The dot-paths that ``set_tie`` released.
    variables
        The variables that ``set_variable`` added, by name without ``vars.``.
    removed_variables
        The names of the variables that ``set_variable`` removed.
    held, unheld
        The dot-paths that a ``set_hold`` step held and released. Only a log from an
        older release has any, because a hold is now a ``set_vary`` step.
    """

    kind: NodeKind
    name: str = ""
    turn_on: list[str] = Field(default_factory=list)
    turn_off: list[str] = Field(default_factory=list)
    #: a ``"set_vary"`` node's paths returned to the plan,
    #: ``set_vary(paths, None)`` (WP-2341); ``turn_on`` and ``turn_off`` are
    #: its ``True`` and ``False``.  Empty on every node written before it.
    unset: list[str] = Field(default_factory=list)
    values: dict[str, float] = Field(default_factory=dict)
    max_iter: int = 100
    lebail_cycles: int = 3
    lebail_tol: float = 0.0
    seed: float = 0.0
    strain_seed: float = 0.0
    restraint_weight_scale: float = 1.0
    ftol: float | None = None
    window_slack_deg: float | None = None
    #: the area fraction the stage's windows dropped (``None``: the default)
    window_area_tol: float | None = None
    #: whether the stage's windows carried the movement slack sized from what
    #: it frees (WP-2317 R7), which a plan gives a stage a later stage refits
    #: unless the stage started over on the uniform slack;
    #: ``False`` is the uniform slack every node written before the field ran
    movement_slack: bool = False
    #: the absent-phase hold's threshold the stage ran at (``None``: the hold
    #: was off), written by ``Refinement._run_plan`` and ``run_stage``
    phase_support_sigma: float | None = 3.0
    #: the |ρ| the stage's correlation guard reported above, written beside it
    correlation_guard: float = 0.98
    #: the shift test the stage stopped on, in esd (``None``: its ftol alone,
    #: what every node written before the field ran), a ``run_stage``
    #: keyword for ``phase_support_sigma``'s reason (WP-2317 R6)
    shift_over_esd_tol: float | None = None
    #: the predicted fall in χ², as a fraction of it, that held that test back
    #: (``None``: nothing did, what every node written before the field ran),
    #: a ``run_stage`` keyword beside it (#2721)
    predicted_chi2_reduction_tol: float | None = None
    #: the Lorentzian window tolerance the stage compiled a bank at, as the
    #: *input* that ran (``None`` = the answer tolerance), so a cherry-pick of
    #: a coarse stage compiles the windows it compiled.  ``None`` off a bank.
    lorentz_window_tol: float | None = None
    #: the stage's ``tie_axial_ratios`` option, as declared
    tie_axial_ratios: _TieAxialRatios = False
    ties: dict[str, TieSpec] = Field(default_factory=dict)
    untied: list[str] = Field(default_factory=list)
    #: ``"set_variable"``'s own arguments (WP-1119), by the same rule as
    #: ``ties``/``untied``: what the action *did*, with the whole register on
    #: :attr:`RefinementState.variables`, which is what a checkout restores.
    #: Keyed by bare name — ``"A"``, not ``"vars.A"`` — because that is what
    #: ``Refinement.add_variable``/``remove_variable`` take.
    variables: dict[str, Parameter] = Field(default_factory=dict)
    removed_variables: list[str] = Field(default_factory=list)
    #: ``"set_hold"``'s own arguments (WP-1435), by the same rule as
    #: ``ties``/``untied``: the resolved paths the action held and released,
    #: with the whole register on :attr:`RefinementState.holds`.  Read from
    #: documents written before WP-2341, which moved the fix onto the models'
    #: refine setting; nothing writes them now.
    held: list[str] = Field(default_factory=list)
    unheld: list[str] = Field(default_factory=list)

    def api_call(self) -> str:
        """The equivalent public-API call, so a log doubles as a session script.

        Computed rather than stored: a persisted copy would drift out of sync
        with the structured fields it describes.
        """
        if self.kind == "root":
            return "rx.Refinement(structure, instrument)"
        if self.kind == "stage":
            # each extra is printed only when it differs from the Stage default,
            # so a plain stage's line keeps its pre-WP-1004 text exactly
            extras = "".join(
                f", {n}={v!r}" for n, v, off in
                (("seed", self.seed, 0.0),
                 ("strain_seed", self.strain_seed, 0.0),
                 ("restraint_weight_scale", self.restraint_weight_scale, 1.0),
                 ("ftol", self.ftol, None),
                 ("window_slack_deg", self.window_slack_deg, None),
                 # the partition's budget and test, against the Stage's own
                 # defaults, read off its mirror, rather than this class's 3
                 # and 0.0, which are an old node's (WP-1947): a node that ran
                 # other values renders a call that runs them
                 ("lebail_cycles", self.lebail_cycles,
                  _StageSpec.model_fields["lebail_cycles"].default),
                 ("lebail_tol", self.lebail_tol,
                  _StageSpec.model_fields["lebail_tol"].default),
                 ("lorentz_window_tol", self.lorentz_window_tol, None),
                 ("tie_axial_ratios", self.tie_axial_ratios, False),
                 # the stage's fixes (WP-2208), a stage's own as of that WP
                 ("turn_off", list(self.turn_off), []))
                if v != off)
            # the plan settings are run_stage's keywords, not the Stage's, so
            # they follow the Stage's parenthesis, on the same rule.  Compared
            # with run_stage's own defaults, never with this class's literals:
            # a retuned constant must not drop a keyword the line needs.  The
            # window is the fraction the stage ran at, a recorded None being a
            # declared stage's 2 %, and run_stage's own default is that 2 % too
            # since WP-2222 (the closing fraction before it, the seventh round's Q1)
            from ..model.forward import WINDOW_AREA_TOL, recorded_window_tol

            settings = "".join(
                f", {n}={v!r}" for n, v, off in
                (("correlation_guard", self.correlation_guard, CORRELATION_GUARD),
                 ("phase_support_sigma", self.phase_support_sigma,
                  PHASE_SUPPORT_SIGMA),
                 ("window_area_tol", recorded_window_tol(self.window_area_tol),
                  WINDOW_AREA_TOL),
                 # read by run_stage only where the stage declares no ftol
                 ("shift_over_esd_tol", self.shift_over_esd_tol,
                  SHIFT_OVER_ESD_TOL if self.ftol is None else self.shift_over_esd_tol),
                 # read by run_stage only where the stage runs a shift test
                 ("predicted_chi2_reduction_tol", self.predicted_chi2_reduction_tol,
                  PREDICTED_CHI2_REDUCTION_TOL if self.shift_over_esd_tol is not None
                  else self.predicted_chi2_reduction_tol))
                if v != off)
            return (f"ref.run_stage(data, rx.Stage({self.name!r}, {self.turn_on!r}, "
                    f"max_iter={self.max_iter}{extras}){settings})")
        if self.kind == "set_vary":
            parts = []
            if self.turn_on:
                parts.append(f"ref.set_vary({self.turn_on!r}, True)")
            if self.turn_off:
                parts.append(f"ref.set_vary({self.turn_off!r}, False)")
            if self.unset:
                parts.append(f"ref.set_vary({self.unset!r}, None)")
            return "; ".join(parts)
        if self.kind == "set_value":
            return f"ref.set_values({self.values!r})"
        if self.kind == "set_tie":
            parts = []
            for path, spec in self.ties.items():
                if spec.expression is not None:
                    # a formula tie (WP-2118) is declared by the same verb
                    parts.append(f"ref.tie({path!r}, expression={spec.expression!r})")
                    continue
                if not spec.terms:
                    # a derived tie with no sources is not something a verb
                    # declares, so the log says what it is rather than
                    # rendering a call that does not exist
                    parts.append(f"# {path} = {spec.describe()}")
                    continue
                if len(spec.terms) == 1:
                    # the one-source spelling, kept byte for byte: it is what
                    # `ref.tie(path, source, scale=…)` prints, and a log is
                    # read as a session script
                    src, scale = spec.terms[0]
                    args = f"{path!r}, {src!r}"
                    if scale != 1.0:
                        args += f", scale={scale!r}"
                else:
                    # WP-1119 gave `tie` a multi-source form, so this renders a
                    # call that runs rather than the comment it used to
                    args = f"{path!r}, {dict(spec.terms)!r}"
                if spec.const:
                    args += f", offset={spec.const!r}"
                parts.append(f"ref.tie({args})")
            if self.untied:
                parts.append(f"ref.untie({self.untied!r})")
            return "; ".join(parts)
        if self.kind == "set_variable":
            parts = []
            for name, prm in self.variables.items():
                args = f"{name!r}, {prm.value!r}"
                for field, default in (("vary", None), ("min", -math.inf),
                                       ("max", math.inf), ("unit", None)):
                    got = getattr(prm, field)
                    if got != default:
                        args += f", {field}={got!r}"
                parts.append(f"ref.add_variable({args})")
            for name in self.removed_variables:
                parts.append(f"ref.remove_variable({name!r})")
            return "; ".join(parts)
        if self.kind == "set_hold":
            parts = []
            if self.held:
                parts.append(f"ref.hold({self.held!r})")
            if self.unheld:
                parts.append(f"ref.unhold({self.unheld!r})")
            return "; ".join(parts)
        if self.kind == "merge":
            return f"ref.merge(...)  # {self.name}"
        return f"# model edited: {self.name or 'structure/instrument replaced'}"


class MergedGroup(Base):
    """Reflections refined as one Pawley intensity (WP-2315, ruling R5 (b)).

    Their d-spacings agree in every cell the space group allows, such as cubic
    (3 3 3) and (5 1 1), or (h k l) and (k h l) under 4/m, so the pattern
    measures only their sum.  ``intensity`` is that sum and ``stderr`` its esd
    from the fit, ``None`` before one has run and ``inf`` where the data did
    not measure the group: it is centred off the data, or no fitted point lies
    under it.  No member has a measured intensity of its own.

    Attributes
    ----------
    hkl
        The Miller indices of the reflections in the group.
    intensity
        Their summed intensity, which is what the pattern measures.
    stderr
        The esd of that sum. Infinite where the data did not measure the group.
        ``None`` where no fit has given esds.
    """

    hkl: list[list[int]]  # the members, (M, 3)
    intensity: float
    stderr: float | None = None


class ReflectionState(Base):
    """Per-hkl intensities, the state that is *not* in the parameter vector.

    Le Bail (Le Bail, Duroy & Fourquet, 1988, Mater. Res. Bull. 23, 447)
    extracts intensities by iterated partitioning of the observed profile.
    They are seeded flat and refined by a fixed-point loop, so they are
    **path-dependent**: they cannot be recovered from
    ``(structure, instrument, pattern)`` alone, and storing them is a
    correctness requirement for restoring a Le Bail checkpoint, not an
    optimisation.

    Pawley (1981, J. Appl. Cryst. 14, 357) puts the same quantities *into* the
    parameter vector instead.  Both live here, tagged by ``kind``, so that the
    v0.3 Pawley mode does not have to push one dot-path per reflection into
    :attr:`RefinementState.free_paths` on every node.

    Attributes
    ----------
    phase_index
        The phase the reflections belong to, as a place in ``Structure.phases``.
    hkl
        The Miller indices of each reflection. A satellite of a propagation vector
        has those of its parent reflection.
    satellite_order
        For each reflection, how many times the propagation vector is added to
        ``hkl``, with its sign. 0 is no satellite. ``None`` for a phase with no
        propagation vector.
    intensity
        The area of each reflection's peak at the first emission line, in the
        pattern's intensity units times degrees. Multiplicity and the
        Lorentz-polarisation factor are in it. Not every value is measured.
        ``stderr`` marks the others after Pawley, and nothing on the step marks them
        after Le Bail.
    kind
        How the intensities were found: ``lebail_extracted`` or ``pawley_refined``.
    stderr
        The esd of each intensity. Infinite where the data did not measure that
        reflection by itself: it shares a sum in ``merged_groups``, its peak is
        centred off the data, no fitted point lies under it, or it cannot be told
        apart from other parameters, as where two peaks coincide. ``None`` for Le
        Bail, which gives no esds, and where a Pawley step has none.
    varied
        Whether the intensities were refined with the other parameters, as Pawley
        does.
    merged_groups
        The reflections a Pawley fit refined as one intensity because their
        d-spacings always agree, with the sum it measured. Empty where the phase has
        none. ``None`` for Le Bail, and for a step older than the field.
    """

    phase_index: int
    hkl: list[list[int]] = Field(default_factory=list)  # (N, 3)
    #: m of Q = H + m·k per row, for a phase carrying a propagation vector
    #: (WP-1326).  ``None`` — every phase that declares no k — is not the same
    #: as a list of zeros: it says the phase has no satellites, so ``hkl``
    #: alone is a complete key.  With a k it is not: H + k and H − k share one
    #: H.  A node written without satellites is what it was **apart from the
    #: new** ``"satellite_order": null``, as ``stderr`` beside it and every
    #: other optional field in these schemas serialize: none is excluded when
    #: ``None`` (pydantic's ``exclude_if`` postdates the ``pydantic>=2.10.1``
    #: floor), and SCHEMA 0.32's paragraph says so.
    satellite_order: list[int] | None = None
    intensity: list[float] = Field(default_factory=list)  # (N,)
    kind: Literal["lebail_extracted", "pawley_refined"] = "lebail_extracted"
    #: ``inf`` where the data never measured
    #: the row: a merged group's member, a reflection centred off the data,
    #: whose ``intensity`` is the restraint's, or one no fitted point reaches
    #: (an excluded region), whose ``intensity`` is the fit's start.  Both are
    #: kept to seed a restore.
    #: The reflection table leaves such a Le Bail reflection blank
    stderr: list[float] | None = None
    varied: bool = False  # were these free in θ?
    #: Pawley only: the phase's lattice-merged groups (WP-2315), written by
    #: ``refine._extract_reflections``.  A member's own ``intensity`` row is
    #: its share of the group's sum by multiplicity and its ``stderr`` row is
    #: ``inf``; the measured value is here.  ``[]`` when the phase merged
    #: none, which includes a phase whose model reads hkl and so declines
    #: the merge (``model.forward._lattice_merge_groups``), and ``None``
    #: where no merge was examined: Le Bail, and a node written before
    #: WP-2315.
    merged_groups: list[MergedGroup] | None = None


def _is_bank(instrument) -> bool:
    """Whether an instrument, parsed or not, is a time-of-flight bank's."""
    if isinstance(instrument, dict):
        source = instrument.get("source")
        return isinstance(source, dict) and source.get("kind") == "neutron_tof"
    return getattr(getattr(instrument, "source", None), "kind", None) == "neutron_tof"


def window_of(state: RefinementState) -> tuple[float, float] | None:
    """A state's fit window on its pattern's own axis, whichever that is."""
    return state.tof_limits if state.tof_limits is not None else state.two_theta_limits


class RecordedModeAndPlan(Base):
    """The project settings a step was made under that no other field holds.

    The regions and the range are fields of the state, since a fit reads them.

    Attributes
    ----------
    mode
        The project's mode when the step was made: ``rietveld``, ``lebail`` or
        ``pawley``.
    plan
        The plan the project kept then. ``None`` where it kept none.
    """

    #: the project's mode.  An edit's ``RefinementState.mode`` is the last fit's,
    #: which says how its stored intensities are read, and can be another.
    mode: Mode = "rietveld"
    #: the project's stored plan, ``None`` where none was chosen.
    plan: PlanSpec | None = None


class RefinementState(Base):
    """Everything needed to reconstruct a refinement exactly.

    Attributes
    ----------
    solved_lines
        On a time-of-flight bank, the lines past the margin of its data that the
        fit behind these values was solved with. ``None`` on an angle scan, in a
        state written before the field, and where a width, a cell, the space
        group or the calibration changed since the fit: the list is then made
        from the widths.
    """

    structure: Structure
    instrument: Instrument
    mode: Mode = "rietveld"
    # Named scalar parameters only — never one entry per reflection.
    # ``apply_to_models`` writes values but not vary flags, so the free set has
    # to be carried alongside the models.
    free_paths: list[str] = Field(default_factory=list)
    # Whether ``free_paths`` was a declaration, from before the refine setting
    # rode on the models (WP-2341).  Read and ignored: the models' settings
    # and the plan's free set now say everything it did, and nothing writes
    # it.
    free_declared: bool = False
    # The fit window, under the name of its pattern's axis: degrees 2θ of a
    # scan, or µs of a time-of-flight bank (WP-2075).  One at most is set.
    two_theta_limits: tuple[float, float] | None = None
    tof_limits: tuple[float, float] | None = None
    # The 2θ regions left out: a fit's own, and on any other step the ones in
    # force when it was made (WP-1990).  ``[]`` is nothing excluded.  ``None``
    # is a step whose regions are not on record, from before the field.
    excluded_regions: list[tuple[float, float]] | None = None
    # The mode and the plan of the project the step was made in (WP-2140), which
    # going back to the step puts back.
    # ``None`` outside a project, and on a step from before the field.
    settings: RecordedModeAndPlan | None = None
    reflections: list[ReflectionState] = Field(default_factory=list)
    solved_lines: SolvedLines | None = None
    # User constraints (WP-1070), path → the affine dependence declared for it.
    # Carried for the same reason as ``free_paths``: a tie is not a property of
    # the models — ``ParameterTable`` derives the *symmetry* ties from the space
    # group on every build and knows nothing about a user's — so a node that did
    # not carry them would restore a state with the constraints silently gone,
    # and the parameter count with them.
    ties: dict[str, TieSpec] = Field(default_factory=dict)
    # Named variables (WP-1119), bare name → its declaration.  Carried for the
    # reason ``ties`` is, one step further along: a variable is not a property
    # of the models *at all* — it has no field for ``apply_to_models`` to write
    # to — so the document is its only source of truth, and a node that did not
    # carry it would restore a state whose ties reference a parameter that no
    # longer exists.
    variables: dict[str, Parameter] = Field(default_factory=dict)
    # Caller-declared holds (WP-1435), from before the refine setting rode on
    # the models (WP-2341, D3).  Nothing writes it now; a checkout or replay of
    # a state that carries it writes each path's setting ``False`` on the
    # restored models (``Refinement._settle_old_holds``), which is what the
    # hold meant.
    holds: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _bank_window_in_microseconds(cls, data):
        """A bank's state stored before ``tof_limits`` held its µs window under
        ``two_theta_limits``: read under the new name (WP-2075, #2174).

        The instrument's source says which axis the numbers are on, so a scan's
        window is left where it is.
        """
        if (isinstance(data, dict) and data.get("two_theta_limits") is not None
                and _is_bank(data.get("instrument"))):
            data = {**data, "tof_limits": data["two_theta_limits"],
                    "two_theta_limits": None}
        return data

    @model_validator(mode="before")
    @classmethod
    def _variables_flags_as_unset(cls, data):
        """A state stored before the refine setting has its variables' flags read
        as ``None`` (WP-2341, D3).

        A variable's ``vary`` lives on this state rather than on a model, so the
        models' own stamp (``Structure.schema_version``) says which meaning it
        was written under: a state whose structure predates the setting wrote
        ``vary: false`` on every variable declared with the old default, which
        would now fix it.
        """
        if (isinstance(data, dict) and data.get("variables")
                and isinstance(data.get("structure"), dict)
                and stamped_before_setting(data["structure"])):
            data = {**data, "variables": read_flags_as_unset(data["variables"])}
        return data


class NodeMetrics(Base):
    """Cached scalars so queries (``best``, ``compare``) need no recompute.

    These are *as-optimised* values: the agreement the least squares actually
    reached on the model it was minimising, whose reflection list, windows and
    FCJ node counts were frozen at the parameter values the stage *started*
    from.  Recomputing the same state with a fresh compile (``refine.replay``)
    can differ slightly, because the refreshed freeze is built at the values
    the stage *ended* on.

    The gap is itself informative: a large one means the stage travelled far
    enough that its frozen discreteness went stale, which is a reason to split
    the stage rather than a bug.

    Attributes
    ----------
    statistics
        The agreement the stage reached, on the reflection list and peak windows it
        started with. ``None`` where the step ran no fit.
    status
        How the solver stopped: ``converged``, ``max_iter`` or ``diverged``.
        ``None`` where the step ran no fit.
    n_iterations
        How many times the stage evaluated the residual, counting every solve it
        made. It is 0 where the step ran no fit.
    cost_initial, cost_final
        Half the sum of squared weighted residuals, restraints and penalties
        included, where the stage started and where it stopped. ``None`` where the
        step ran no fit.
    stderr
        The esds the stage gave, by dot-path, each in the parameter's own unit. A
        parameter that the data did not measure is missing. Empty where the step
        gave no esds.
    held_scale_phases
        The positions, from 0, of the phases whose scale the stage held. Such a
        phase gets no weight fraction.
    window_loss
        The share of the Bragg intensity that fell outside the stage's peak windows
        at its answer. It is negative where the peaks narrowed. ``None`` where the
        step ran no fit, for time of flight, where the model has no Bragg intensity,
        and in a log from a release that did not record it.
    """

    statistics: Statistics | None = None
    #: the solver's termination, copied from the stage's own ``StageResult``,
    #: so it carries that type's three-value vocabulary and nothing more.
    #: ``None`` is a node that ran no fit — a ``set_vary``, a ``set_value``, a
    #: ``root`` — which is the only extra state there is; the spare
    #: ``"skipped"`` this admitted until WP-1076 had no meaning left to take.
    status: Literal["converged", "max_iter", "diverged"] | None = None
    n_iterations: int = 0
    cost_initial: float | None = None
    cost_final: float | None = None
    stderr: dict[str, float] = Field(default_factory=dict)  # physical esds by path
    #: the phases whose own ``scale`` the stage held (``StageResult.held``,
    #: WP-1958), by index.  A node keeps state, not the stage record, and
    #: ``replay`` has no record to read the held set from: without this it
    #: recounts lines at the end values and quotes a fraction for a scale the
    #: stage held (#1103).  Written by ``Refinement._record`` from the stage
    #: it commits; ``[]`` on every other kind of node and on one written
    #: before the field, which replays by the recount as it always did.
    held_scale_phases: list[int] = Field(default_factory=list)
    #: ``StageResult.window_loss`` of the stage this node commits (WP-2047):
    #: the gap above, measured at the answer as the share of the Bragg
    #: intensity the frozen windows dropped.  Written by ``Refinement._record``;
    #: ``None`` on every other kind of node, on a replay, and on one written
    #: before the field.
    window_loss: float | None = None


class HistoryNode(Base):
    """One immutable checkpoint in the refinement DAG.

    Attributes
    ----------
    id
        The step's id: ``n0000``, ``n0001`` and so on, in the order they were made.
    parents
        The ids of the steps it came from. Empty for the first step, and two for a
        merge.
    action
        What made the step.
    state
        The models and settings that a checkout of the step restores.
    metrics
        The agreement the step reached. Its fields are empty where the step ran no
        fit.
    diagnostics
        What the step reported. The last step of a fit also holds what the fit
        reported as a whole. A step that read a model from a file holds what the
        reader reported.
    label
        A short name that you gave the step. Empty where you gave none.
    created_utc
        When the step was made, in UTC, as ``2026-10-19T23:58:38Z``.
    scores
        Numbers that ``RefinementTree.annotate`` attached to the step, by name.
    notes
        Text attached to the step, by name. rietx writes some itself, such as
        ``call``, which holds the id of the first step of the same fit.
    schema_version
        The version of the data format the step was written in. ``None`` in a log
        from a release that did not record it, where the header's version holds.
    """

    id: str
    # A list, not a scalar: combining branches ("cell from A, background from
    # B") is a genuine refinement move with two parents.  Allowing it in the
    # schema costs nothing now; retrofitting it would be a format break.
    parents: list[str] = Field(default_factory=list)
    action: NodeAction
    state: RefinementState
    metrics: NodeMetrics = Field(default_factory=NodeMetrics)
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    label: str = ""
    created_utc: str = ""
    scores: dict[str, float] = Field(default_factory=dict)  # agent bookkeeping
    notes: dict[str, str] = Field(default_factory=dict)
    #: The :data:`SCHEMA_VERSION` of the release that committed this node,
    #: stamped by :meth:`RefinementTree.add`, its only writer (WP-1321).  The
    #: header's own stamp is the log's *creation* and a log outlives the
    #: release that began it, so a node appended to an old log would otherwise
    #: be read as old — and a caller's explicit choice in it as the defect
    #: ``RefinementTree.load`` repairs.  ``None`` is a node written before this
    #: field, which is read at the header's version: what it was written under.
    schema_version: str | None = None

    @property
    def parent(self) -> str | None:
        return self.parents[0] if self.parents else None

    @property
    def rwp(self) -> float | None:
        return self.metrics.statistics.rwp if self.metrics.statistics else None


class TreeHeader(Base):
    """Identifies the tree and the pattern every node is fitted against.

    Attributes
    ----------
    tree_id
        An id for the tree, made from the pattern. Two trees of one pattern share
        it.
    created_utc
        When the tree was made, in UTC.
    data_fingerprint
        A checksum of the pattern's positions and intensities. It shows whether
        another pattern is the one the tree was fitted to.
    data_source
        The pattern's source file. Empty where the pattern does not name one.
    n_points
        How many points the pattern has.
    plan
        The plan of the fit that made the tree, or the one its project was created
        with. ``None`` where there was none.
    package_version
        The rietx version that made the tree. Empty where nobody gave one.
    schema_version
        The version of the data format the log was started in.
    """

    tree_id: str
    created_utc: str = ""
    data_fingerprint: str = ""  # sha256 of two_theta + intensity bytes
    data_source: str = ""
    n_points: int = 0
    plan: PlanSpec | None = None
    package_version: str = ""
    schema_version: str = SCHEMA_VERSION


class Annotation(Base):
    """An append-only overlay: labels, refs and scores, applied after nodes.

    Attributes
    ----------
    node_id
        The id of the step it is about.
    label
        The step's new label. ``None`` leaves the label as it is.
    refs
        The names it sets, each with the id of the step it points to. ``head`` is
        the current step.
    scores, notes
        Numbers and text to attach to the step, by name. One with a name already
        there replaces it.
    """

    node_id: str = ""
    label: str | None = None
    refs: dict[str, str] = Field(default_factory=dict)  # name → node id
    scores: dict[str, float] = Field(default_factory=dict)
    notes: dict[str, str] = Field(default_factory=dict)


class HistoryRecord(Base):
    """One JSONL line.  Tagged union so the log stays append-only.

    Attributes
    ----------
    record
        What the line holds: ``header``, ``node`` or ``annotation``.
    header, node, annotation
        The content of the line. The one that ``record`` names is set, and the other
        two are ``None``.
    """

    record: Literal["header", "node", "annotation"]
    header: TreeHeader | None = None
    node: HistoryNode | None = None
    annotation: Annotation | None = None
