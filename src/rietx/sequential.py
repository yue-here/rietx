"""Sequential refinement of an ordered series of patterns (WP-0505).

An in-situ ramp, a parametric sweep, a tray of related specimens: N patterns
refined one at a time, each warm-started from its predecessor's converged
state.  **Not** one joint residual — that is :mod:`rietx.joint`, which stacks
patterns that *share* structural parameters.  Here nothing is shared; the
only thing that crosses a pattern boundary is the starting point.

Two consequences shape this module.

*The output is a trajectory.*  a(T), Biso(t), the weight fractions against the
series coordinate — with esds, and with the per-pattern fit status that
produced each point.  :class:`~rietx.schemas.sequential.SeriesResult` is that
object; a ``list[RefinementResult]`` is not, because it leaves the user to
re-derive the axis, the esds and the status by hand.

*A sequential fit is path-dependent by construction.*  Every pattern's answer
depends on its neighbour's, so the method can imprint a trend the data do not
carry: one bad pattern's error is inherited by all its successors, and the
result is a smooth-looking curve.  That is the same failure mode the FitReport
gates exist to prevent, and it gets the same treatment here — fences,
none of which alters a fitted value:

``SEQUENTIAL_RESEED``
    the warm start was rejected (it diverged, carried an ``error``-level code
    or raised, or Rwp passed a fence the caller set) and the pattern was
    refitted cold, so the chain cannot be poisoned silently.  Not raised on a
    pattern the chain stepped over.
``SEQUENTIAL_UNRECOVERED``
    the pattern's kept fit was still rejected — diverged, or carrying an
    ``error``-level code — after every rung of the ladder below; it is
    reported, but it seeded no successor and joined no median.
``SEQUENTIAL_PATH_CHECK_NOT_RUN``
    ``direction="both"`` was asked for and the comparison of the two chains
    did not run, so no gap in ``SeriesResult.direction_gaps`` was measured.

**A step is a record, never a fence** (WP-2003).  ``SeriesResult.steps``
lists every refined path's change between consecutive patterns in combined
esds of the two fits, largest first, with no threshold: a jump may be a transition, a
sample shift, a beam dump or a wrong model, and only the sample's history can
say which, so the package names none (the ``SEQUENTIAL_DISCONTINUITY`` scan it
replaces did, from a 5×-median-and-3σ threshold no measurement set).  The same
holds for ``SeriesResult.direction_gaps`` under ``direction="both"``: every
path's forward-backward gap in combined esds, largest first, with no 3σ
verdict (the removed ``SEQUENTIAL_PATH_DEPENDENT``).
``fit(..., verify_steps=k)`` re-measures the k pattern pairs with the
largest steps by refitting each pair's two patterns cold and
independently, and writes what the pair reproduces as
``SeriesStep.cold_ratio`` on each of its rows (WP-1305's check; pairs,
not rows, since issue #1590).

Four more belong to the magnetic arm (WP-1329), and they are fences of exactly
the same kind — a series through an ordering transition is a series whose
answer *changes character* part-way along, and warm-starting is how that gets
hidden:

``SEQUENTIAL_MOMENT_HOLD``
    on how many patterns the moment came back unsupported (WP-1327's ratio,
    |m| below :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` of its own
    esd), and on which of them the successor's modulus was therefore reseeded
    to its floor instead of warm-started from the value before it.  A moment a
    pattern does not support must not become the *starting point* of the next
    pattern, because |F_m|² ∝ m² makes a stale modulus a local minimum the
    next fit has no gradient to leave.  It fires only where a pattern came
    back unsupported, never on patterns that gave no verdict alone, and names
    up to four labels per list, the record naming each (#1411 items 1, 10).
``SEQUENTIAL_MOMENT_ONSET``
    where along the axis the moment stops being supported, as a bracket
    between the last released pattern and the first held one — read off the
    per-pattern verdicts and never off the |m| column, which a warm-started
    chain smooths straight through the transition.  Always ``info``: it
    states the bracket, and the reasons not to quote it are the next code's.
    Under ``direction="both"`` it carries the other chain's bracket when the
    two agree, and once the comparison has run no row of either chain asks
    for it again.
``SEQUENTIAL_MOMENT_ONSET_UNRESOLVED``
    every reason the onset is not quotable, at ``warning`` (WP-2003 C8 split
    it off the bracket, which used to raise at a level computed between the
    two): the supported side of the bracket stopped early, the verdicts switch
    back and forth so there is no single bracket (the message gives the
    switches' envelope), or under ``direction="both"`` the two chains
    disagree.  Disagreement is the signature of a chain that carried a moment
    across the transition in one direction and not the other, which is the
    one thing a single chain cannot see.
``SEQUENTIAL_MOMENT_ONSET_UNCHECKED``
    under ``direction="both"``, a chain that gave no verdict on any pattern,
    so the other chain's reading went unchecked: ``info``, the shape of
    ``SEQUENTIAL_PATH_CHECK_INCOMPLETE``, since a check that could not run
    must leave the reader no worse off than not asking for it (#1411 item 8).

**The fallback is a ladder, and a pattern it cannot rescue is quarantined**
(WP-1051).  A rejected warm fit escalates one rung at a time — collapsed warm
refit → the full staged plan *from the warm state* → the full staged plan cold
(:func:`_ladder`) — each rung run only when the trigger still fires on the best
attempt so far, and the best attempt kept whichever rung produced it.  The
middle rung is what the chain used to skip: throwing the warm start away costs
roughly triple (838-904 iterations warm-collapsed, 1623 warm-staged, 2863 cold
on the round-robin series), and it was being paid for a starting point that had
not been shown to be the problem.

Quarantine is the other half, and it is about what the chain *carries* rather
than about what it reports: a fit still rejected after the last rung is not a
starting point and not a scale, so the successor warm-starts from the last
**accepted** pattern and the accepted median (what ``rwp_over_median`` and a
caller's ``reseed_factor`` read) never sees the failure.  *Rejected* is one
test, :func:`~rietx.schemas.sequential._rejected`, asked by the ladder of its
best attempt and by the quarantine of the kept one: ``"diverged"``, or a
diagnostic at level ``error``, the package's own "do not read the values, for
any purpose", which a warm start does (WP-2003, C2 q5, ruled 2026-10-26).
Before it a ``converged`` fit that had collapsed seeded its successor into the
same collapse, and only the Rwp fence C1 removed had been catching it.  Such a
collapse carries no code since WP-2005.  The chain treats it the same way,
through :func:`~rietx.schemas.sequential._passed_over`: a fit no better than
the background alone climbs the ladder, and left there it seeds nothing and
joins no median.  It is no failure, since a blank frame reads the same, so
``SEQUENTIAL_UNRECOVERED`` does not name it.  ``SeriesEntry.carried`` records
what the chain did.  Before WP-1051 a doubly-failed pattern did both — it seeded its
neighbour with garbage and dragged the median that then decided every later
trigger, so one failure could quietly raise the bar for the rest of the series.

**What triggers the ladder is deliberately narrow: a warm rung that was
rejected, raised, or fitted no better than the background alone** (:func:`_reseed_needed`, and the raise at its own site in
:meth:`SequentialRefinement._chain`).  Each is a fact about that pattern's own
fit that another start could change; ``"max_iter"`` is not one, the plan's own budget being
able to stop a closing stage at a good answer.  **Rwp is not a default
trigger** (WP-2003, batch C1):
``reseed_factor`` is the caller's own fence, ``None`` by default, and
:attr:`~rietx.schemas.sequential.SeriesEntry.rwp_over_median` records each
pattern's Rwp over the median of those accepted before it with no threshold.
A default action's evidence is never an Rwp comparison (DESIGN.md § Rules, 4),
and the fence that compared one pattern's Rwp with the median of its
neighbours' bought nothing measured: on ``main`` after WP-2045 its 116
escalations moved no value past 7.2e-4 esd, and on the planted series it
climbed every pattern from T134, where an unmodelled phase appears, for 4.1×
the evaluations.  Rwp tracks Rexp, so it rose on falling counts under a right
model as readily as on a wrong one (WP-1469).

**No GoF step retries a pattern** (WP-2080, the maintainer's ruling of
2026-11-16).  A collapsed warm rung that converged clean can still stop in a
wrong basin: on issue #1214's two-phase chain it kept a minor phase's ``c``
0.34 Å off at twice its seed pattern's GoF, under the Rwp fence, while the
staged plan from the same start found the truth.  Whether to rerun such a
pattern is the caller's call, because two refiners would act differently on
the same ratio (DESIGN.md § Rules, 1) and GoF is Rwp over its expected value
(§ Rules, 4).  So the ratio is a record and no trigger:
``SeriesEntry.warm_gof_over_seed`` is the first warm attempt's GoF over the GoF
of the pattern its warm start came from, written on every warm pattern, and
``staged=True`` is the rerun.
Two candidates were considered and rejected, and the reasons are the rule a new
trigger has to satisfy.  *Guard findings* (``HIGH_CORRELATION``, at-bounds) fire
legitimately on perfectly converged patterns: a correlated pair is a property of
the model and the data, and no rung of this ladder changes either — it would
re-fit every pattern of the series, at triple cost, to reach the same minimum.
*A discontinuity* is a post-hoc property of the whole trajectory (what counts
as a large step is not defined until the series has been walked), so making it
a trigger would mean re-walking a finished chain — a different algorithm, with
no guaranteed fixpoint.  What the accepted triggers share: each is a property of *this
pattern's own fit*, readable the moment it finishes, and each is something a
different starting point could plausibly fix.

**Telemetry and cancellation are per pattern, stamped with the pattern**
(WP-1016).  ``fit(events=, cancel=)`` reach every pattern's own
:meth:`Refinement.fit`, and each pattern's events are forwarded through
:class:`_SeriesStream`, which adds ``series_index``/``series_label``/
``series_n``/``series_pass`` (and, on a restart, ``series_rung`` plus the
``series_cold`` it has always carried) to the event's ``data``.  Those are
*added fields on existing kinds*, so
:data:`~rietx.history.events.EVENT_SCHEMA_VERSION` does not move — the rule is
in that module, and a series needs nothing more, because "pattern k of N" is
readable off ``fit_start`` and a consumer reads ``data`` with ``.get``.

Cancelling a series **returns** what completed rather than raising, and that is
not the exception to WP-1006's rule but the rule applied one level up: a series
is N *separate* refinements, so the pattern in flight is abandoned by
``Refinement.fit`` itself (no node, no commit, models restored) while patterns
already walked are finished fits with committed nodes.  Raising would throw
those away.  ``SEQUENTIAL_CANCELLED`` says how many were reached and which were
not, so
a short ``entries`` list is never mistaken for a short series.

Constraining a parameter to a functional form of T across the whole series —
parametric refinement, Stinton & Evans (2007) J. Appl. Cryst. 40, 87 — is a
*joint* fit over the series and is deliberately out of scope; these fences
exist partly so a sequential trajectory is never mistaken for one.
"""

from __future__ import annotations

import fnmatch
import math
import numbers
import re
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations
from pathlib import Path
from typing import Any, Literal, NamedTuple

import numpy as np

from . import _atom_paths, runs
from ._filename import why_not
from ._nearmiss import check_choice, refuse_retired
from .backend.api import backend_dtype_note
from .crystallography import rotation
from .crystallography.adp import U_NAMES
from .crystallography.structure_factor import phase_orbit_split
from .crystallography.symmetry import (
    _order_with_ties,
    resolve_group,
    site_stabilizer_indices,
    site_twin_merge,
)
from .crystallography.twins import (
    _ATOM_PATH,
    HookedEntries,
    _fixed_by_symmetry,
    atom_moves,
    body_moves,
    body_partners,
    body_sites_kept,
    carry_body_sites,
    carry_displacement_fix,
    carry_restraints,
    constraints_followed_message,
    entry_moves,
    handed_over,
    instrument_lists,
    keep_landed_tensors,
    merge_site_twins,
    numbering_moves,
    refuse_unplaced,
    renumber_entry,
    renumber_path,
    restraint_images_moved,
    restraint_images_moved_message,
    restraints_dropped_message,
    through_entries,
    unplaced_items,
    value_moves,
)
from .crystallography.wyckoff import (
    adp_basis,
    adp_projection,
    coordinate_basis,
    stabilizer_rotations,
)
from .history.events import EventStream, _attach_progress, as_event_stream
from .history.store import holds_a_log
from .history.tree import RefinementTree
from .model.forward import AXIAL_PATHS
from .optimize import lapack
from .optimize.cancel import RefinementCancelled
from .optimize.least_squares import DEFAULT_SOLVER, NFEV_PER_ITERATION, SOLVERS
from .params.vector import VAR_PREFIX, ParameterTable, is_variable_path
from .refine import (
    _NO_ENTRY,
    _VERSION,
    Refinement,
    _check_declaration,
    _counts_follow_bodies,
    _declared_wavelengths,
    _empty_match_findings,
    _extract_reflections,
    _judge_magnetic_groups,
    _kept_split,
    _on_their_phases,
    _refined_state,
    _refuse_modulation_outside_pawley,
    _refuse_unstated_texture,
    _refuse_without_atoms,
    _refuse_without_phases,
    _site_of,
    _utcnow,
    refuse_numbered_stages,
)
from .report.schemas import THRESHOLDS_VERSION, MomentEvidence
from .schemas.common import Diagnostic, Mode, Parameter, Provenance, check_mode
from .schemas.declaration import Declaration, _not_a_declaration
from .schemas.history import ReflectionState
from .schemas.instrument import Instrument
from .schemas.pattern import PatternData, fit_window, require_two_theta
from .schemas.plan import CLOSING_WINDOW_TOL, PlanSpec
from .schemas.results import RefinementResult
from .schemas.sequential import (
    BodyOrientation,
    DirectionCost,
    DirectionGap,
    SeriesCodeCount,
    SeriesEntry,
    SeriesFailure,
    SeriesResult,
    SeriesStep,
    TorsionAngle,
    _body_key,
    _passed_over,
    _pattern_name,
    _rejected,
)
from .schemas.structure import (
    MOMENT_COMPONENTS,
    MOMENT_FLOOR_MU_B,
    Atom,
    Phase,
    RigidBody,
    Structure,
    repeated_labels,
)
from .strategy.calibration import settle_wavelength
from .strategy.parameter_interval import attach_stationary_intervals
from .strategy.refit import (
    RETIRED_FIT_KEYWORDS,
    _all_at_once,
    _collapse,
    _unseeded,
    check_staged,
)
from .strategy.staged import CLOSING_STAGE_NAME, RefinementPlan, Stage, resolve_plan

#: Converged first rungs needed before a caller's ``first_rung_factor`` bounds
#: anything (WP-1127); read only once a factor is passed, the bound being off
#: by default (WP-2003, batch C3).  One sample is not a spread, and the
#: running maximum of a *short* sample is set by whichever pattern happened to
#: be cheapest.  It was measured the expensive way: at one sample the bound went 2 × 8 = 16
#: evaluations on the thermal-ramp chain and its third pattern legitimately
#: wanted **17**, a one-evaluation margin that darwin cleared and Linux did not.
FIRST_RUNG_SAMPLES = 3

#: :attr:`DirectionGap.gap_esd` and :attr:`SeriesStep.size_esd` are both
#: *ratios*, and a ratio is meaningless once its
#: denominator is floating-point noise.  A parameter the data do not constrain
#: at all is where this bites, and before WP-1938 a coefficient sitting on its
#: floor was one: its slope there went to zero, so its esd collapsed
#: **alongside** its value and the significance leg inverted instead of
#: protecting.  Measured on the synthetic ramp then: an unrefinable ``instrument.profile.y`` came back with a median step of
#: 4e-16, one step of 1.3e-11 (29 000× the median) and σ ≈ 4e-55, and the
#: forward/backward chains "disagreed" at 1e16 σ over 1e-60 and 1e-74.  So a
#: step or a between-chain difference is also required to be this large a
#: fraction of the parameter's own magnitude (and never below 1e-9 absolute):
#: below that the trajectory is a constant, whatever the ratios say, and a
#: step's ``size_esd`` is 0 (``_series_steps``).
NOISE_FLOOR_REL = 1e-9

#: Per-pattern codes :func:`_code_counts` never counts, because they are about
#: how the package *measured* a pattern rather than about the model, so a count
#: of them across the series says nothing about the series.  The rule for a
#: member: the code would read the same on a series whose model is right.
#: ``STAGE_WINDOWS_STALE`` (WP-2047): a stage outgrowing the windows it was
#: solved on is about where it started, not the model.
NOT_A_SERIES_FINDING = frozenset({"STAGE_WINDOWS_STALE"})

#: Per-pattern codes :func:`_code_counts` counts on no path.  The rule for a
#: member: its ``where`` says *where in that one pattern* the affected points
#: sit (a 2θ or flight-time span, or a line of the file) and names no
#: parameter.  Such a position usually differs from file to file, so counted on
#: it, one property of every file (a background subtracted before export, say)
#: splits into rows of "1 of N".  The positions stay on each entry's own
#: diagnostic, which is where to read a gap that every pattern shares, such as
#: a dead detector module.  A code whose ``where`` names a column of the file is
#: no member, since the column is the same in every file, and
#: ``PATTERN_SIGMA_NONPOSITIVE`` on ``sigma`` (no σ in the file is usable) keeps
#: that path, apart from the points it excludes.
PLACED_IN_ITS_PATTERN = frozenset({
    "GSAS_BANK_COMMENTED", "PATTERN_DEAD_CHANNELS", "PATTERN_INTENSITY_NOT_COUNTS",
    "PATTERN_ROWS_DROPPED", "PATTERN_SIGMA_NONPOSITIVE", "PATTERN_X_AXIS_IMPLAUSIBLE"})

#: ``Diagnostic.level`` as an ordering, so a summary of many occurrences can
#: carry the worst one rather than a fixed level of its own.
_LEVEL_RANK = {"info": 0, "warning": 1, "error": 2}

#: What ``direction=`` accepts, as data, so the GUI's menu and this check agree
DIRECTIONS = ("forward", "backward", "both")

#: How ``SequentialRefinement.fit`` reacts to a pattern on which **every
#: rung** of the ladder raised — an uncaught exception out of
#: ``Refinement.fit`` on each attempt, not a fit that returned somewhere the
#: ladder rejected (diverged, or carrying an ``error``-level code: that is
#: ``schemas.sequential._rejected``, handled by the quarantine below with no
#: policy).  A rung that raises is a rung that
#: lost and the ladder escalates past it (WP-1333), so by the time a policy is
#: consulted the last rung tried was a **cold** fit from the initial models —
#: unless ``reseed=False`` or the pattern was the first walked, which have no
#: ladder — and what failed is the pattern rather than its neighbour's state.
#:
#: ``"carry"`` is the default (WP-1333; ``"raise"`` was, PR #386): the pattern
#: is recorded in ``SeriesResult.failures`` with ``SERIES_PATTERN_FAILED`` and
#: its successor warm-starts from the **last accepted** state, exactly as the
#: WP-1051 quarantine treats a rejected fit — a series is N separate
#: refinements, and one that cannot be fitted is no reason to throw away the
#: others, the same argument that makes a cancelled series *return*.
#: ``"skip"`` records it the same way but fits the successor **cold**, for a
#: caller who reads the failure as evidence against the warm state too.  A
#: path the caller held keeps the last accepted pattern's value there, as on
#: any cold rung (WP-2081): a held value is the caller's, not the warm state's.
#: ``"raise"`` ends the chain in the last rung's exception, with the partial
#: results kept: ``SequentialRefinement.results_``/``.failures_`` and the
#: exception's own ``series_results``/``series_failures``/``series_failed``.
#:
#: **A series that measured nothing raises under every policy**: if the
#: reported chain ends with no entry and at least one failure, the last
#: exception is raised with ``series_failures`` attached, because an empty
#: ``SeriesResult`` is not an answer and "a failure raises" is the package's
#: contract.  A cancelled chain is exempt (it *returns*, WP-1016), and so is the
#: ``direction="both"`` backward pass, whose failures cost only the comparison.
ON_ERROR_POLICIES = ("raise", "skip", "carry")

#: The escalation ladder in order, as names (WP-1051).  ``"warm"`` is the
#: collapsed warm refit, ``"warm_staged"`` the full staged plan from the warm
#: state, ``"cold"`` the full staged plan from the initial models — which is
#: also what the *first* pattern of every chain runs, having no predecessor.
RUNGS = ("warm", "warm_staged", "cold")


class _PatternRaised(Exception):
    """A pattern's own :meth:`Refinement.fit` raised; ``original`` is what.

    The wrapper exists to draw one line: **the fit is guarded, the caller's
    hooks are not** (WP-1333).  :meth:`SequentialRefinement._fit_one` runs
    ``prepare`` and ``constrain`` and then the fit, and only the last is a
    rung that can lose.  Before this the ``except Exception`` sat around all
    three, so under ``on_error="skip"``/``"carry"`` a typo in a caller's hook
    was swallowed once per pattern and the series came back empty, while the
    ``constrain`` docstring said a raise there ends the series.  Wrapping at
    the fit, rather than catching the hooks separately, keeps that the
    default: an exception that is not this type is the caller's, and it
    propagates untouched.
    """

    def __init__(self, original: Exception) -> None:
        super().__init__(repr(original))
        self.original = original


class _SeriesStream(EventStream):
    """One pattern's event stream, stamped with its place in the series.

    A subclass rather than a callable because ``Refinement.fit`` normalises its
    ``events=`` argument through
    :func:`~rietx.history.events.as_event_stream`, which passes an
    :class:`EventStream` through untouched — and *that* is what keeps
    ``stream is events`` true inside ``fit``, so the pattern's fit does not close
    the stream the series owns.  It writes no file and holds no callback of its
    own: every event goes to the caller's stream, which is where the path and the
    callback live, so a series run appends to exactly one log.

    The stamp is five added ``data`` keys on existing kinds, never a new kind
    (``history/events.py``'s additivity rule): ``series_index`` is the pattern's
    place in **series** order, not in walk order, so a backward chain's frames
    carry the same index as the forward chain's for the same pattern, and
    ``series_pass`` is what distinguishes them — ``"forward"``, ``"backward"``,
    or ``"verify"`` for a post-walk ``verify_steps`` refit (WP-1305), a new *value*
    of an existing key and so not a schema move either.
    """

    def __init__(self, inner: EventStream, **stamp: Any) -> None:
        super().__init__()          # no path, no callback: the inner one has both
        self._inner = inner
        self._stamp = stamp
        # the solvers ask the stream they are handed, which is this one
        self._preview = getattr(inner, "preview", False)
        # Forwarded by *assignment* rather than by a method, so that
        # ``refine._snapshot_sinks``'s ``hasattr`` test keeps telling the truth:
        # a plain ``EventStream`` inner takes no snapshot, and a wrapper that
        # advertised one anyway would hand it a call it cannot answer.  One
        # snapshot file per series, rewritten as the chain walks, which is what
        # makes ``rietx watch`` show the pattern being fitted right now.
        #
        # The recorder counts as a second place to look, because a caller who
        # passed ``events=`` of their own leaves it *chained* onto that stream
        # rather than being it — and a plain ``EventStream`` inner then answered
        # ``hasattr`` with a no, so a GUI series, and every series with an
        # ``events=`` path, recorded a run with no picture in it.
        target = (inner if hasattr(inner, "write_snapshot")
                  else runs.recorder_of(inner))
        if target is not None:
            self.write_snapshot = target.write_snapshot

    def emit(self, kind: str, *, preview: dict | None = None,
             **data: Any) -> None:
        # the stamp first, so a future event field named ``series_*`` would
        # override it rather than be silently dropped
        if preview is None:
            self._inner.emit(kind, **{**self._stamp, **data})
        else:
            self._inner.emit(kind, preview=preview, **{**self._stamp, **data})
        self.n_written += 1


def unique_labels(names: Sequence[str]) -> list[str]:
    """Disambiguate repeated names by their position, in order.

    Split out of :func:`_labels_for` because a caller that *offers* the labels
    before the run needs to show the ones that will actually be used — two files
    with the same basename from two directories is an ordinary series, and a
    panel whose list disagrees with the result's ``entry.label`` would be showing
    a name that names nothing (WP-1016).

    Every name returned is distinct, a generated one included: in
    ``["a", "a", "a_1"]`` the second ``a`` becomes ``a_1``, so the third is
    suffixed in turn (``a_1_2``) rather than left sharing it.  A series
    diagnostic finds its pattern by this name, and
    :class:`~rietx.schemas.sequential.SeriesResult` refuses two patterns under
    one (#1395's review).
    """
    seen: set[str] = set()
    unique = []
    for i, name in enumerate(names):
        while name in seen:
            name = f"{name}_{i}"
        seen.add(name)
        unique.append(name)
    return unique


def _labels_for(patterns: Sequence[PatternData],
                labels: Sequence[str] | None) -> list[str]:
    """Per-pattern names, unique — they become history file names."""
    if labels is not None:
        out = [str(v) for v in labels]
        if len(out) != len(patterns):
            raise ValueError(f"labels has {len(out)} entries for "
                             f"{len(patterns)} patterns")
        # an empty label is no name: the series diagnostics would fall back
        # to the index, which another pattern's label may already be
        out = [v or f"p{i:03d}" for i, v in enumerate(out)]
    else:
        out = []
        for i, d in enumerate(patterns):
            src = str(d.metadata.get("source_file", "") or "")
            out.append(Path(src).stem if src else f"p{i:03d}")
    return unique_labels(out)


@dataclass(frozen=True)
class _FlagPlan:
    """A series' plan where the caller named none: each pattern's own flags.

    Built per pattern and not once, because ``prepare`` and ``constrain`` can
    add a phase, a tie or a variable to one (WP-2341).  ``edits`` are what the
    ladder does to a named plan, applied in order to the one just built.
    """

    edits: tuple[Callable[[RefinementPlan], RefinementPlan], ...] = ()
    #: the stages the series' own models give, ``None`` where a hook decides
    n_stages: int | None = None

    def then(self, edit: Callable[[RefinementPlan], RefinementPlan]) -> "_FlagPlan":
        return replace(self, edits=(*self.edits, edit))

    def build(self, ref: Refinement, mode: Mode) -> RefinementPlan:
        """``ref``'s plan, or the refusal :meth:`Refinement.fit` would raise."""
        plan = ref._plan_from_flags(mode)
        ref._refuse_unhonoured_settings(plan, mode)
        for edit in self.edits:
            plan = edit(plan)
        return plan


def _edited(plan: "RefinementPlan | _FlagPlan",
            edit: Callable[[RefinementPlan], RefinementPlan]
            ) -> "RefinementPlan | _FlagPlan":
    return plan.then(edit) if isinstance(plan, _FlagPlan) else edit(plan)


def _ladder(base_plan: RefinementPlan | _FlagPlan, warm_plan: RefinementPlan | _FlagPlan, *,
            staged: bool) -> list[tuple[str, RefinementPlan | _FlagPlan, bool]]:
    """``(rung, plan, warm)`` for one warm-startable pattern, in ladder order.

    Three rungs by default — the collapsed warm refit,
    the full staged plan from the warm state, the full staged plan cold — and
    **two** under ``staged=True``, where the first rung already *is* the
    staged warm fit: re-running an identical plan from an identical starting
    point is a deterministic repeat, and charging the series an extra fit for it
    would make ``staged=True`` cost more than the default for nothing.

    The middle rung is what this ladder exists for.  Measured on the round-robin
    sample-1 series and quoted by :func:`_collapse` and
    :meth:`SequentialRefinement.fit`: 838-904 iterations warm-collapsed, 1623
    warm-staged, 2863 cold.  So the pre-WP-1051 fallback — straight from the
    first rung to the last — paid roughly triple to discard a starting point
    that had not been shown to be the problem.  A rung is reached only when the
    trigger still fires on the *best attempt so far* (:func:`_reseed_needed`),
    which is what makes the escalation stop at the first one that works:
    :func:`_prefer` ranks an attempt the quarantine accepts above a rejected
    one, so once any attempt clears the trigger the best one does too.
    """
    first = "warm_staged" if staged else "warm"
    rungs: list[tuple[str, RefinementPlan | _FlagPlan, bool]] = [(first, warm_plan, True)]
    if not staged:
        rungs.append(("warm_staged", _edited(base_plan, _unseeded), True))
    rungs.append(("cold", base_plan, False))
    return rungs


def _first_rung_budget(accepted_first: list[int],
                       factor: float | None) -> int | None:
    """Evaluations each stage of the collapsed first rung may spend, or ``None``.

    ``factor`` — the caller's ``first_rung_factor``, ``None`` by default and
    then no bound at all (WP-2003, batch C3) — times the most expensive first
    rung **this chain has already converged**, once :data:`FIRST_RUNG_SAMPLES`
    of them are in hand: the only evidence there is about what a working first
    rung on this model costs, and a short sample of it is set by whichever
    pattern happened to be cheapest.

    **The cap and the sample are one quantity: a stage's evaluations.**  What
    :func:`_bounded_plan` can cap is ``Stage.max_iter``, which is per stage,
    and :meth:`RefinementPlan.closing_stage` copies the last declared stage's,
    so the cap reaches the closing stage too.  That one cannot be exempted: it
    frees every glob the plan freed, the collapsed rung's whole set, so a
    capped warm stage before an uncapped closing stage would let a losing bet
    spend the plan's full budget in its second solve.  So each sample is the
    dearest *stage* of a converged first rung (:func:`_stage_peak`), never the
    rung's sum: the sum (the warm and closing stages together, until WP-2003)
    set a budget a stage-sized cap then applied once per stage.  A stage that
    held a collapsed phase and solved again (WP-1301) reports both solves, so
    its peak can exceed one solve's cap; it is what that stage spent.

    "Worked" is convergence, not survival, and both halves of that earn their
    keep.  A rung that *escalated* says nothing about what a working one costs,
    and letting it in would raise the bound by exactly the failure the bound
    exists to cut short.  A rung that was *kept* at the plan's own cap reports
    ``"max_iter"``, and letting it in at full budget would raise the bound to
    twice that cap and switch the whole thing off from there on.

    **The cold fit is not evidence here, and WP-1127 measured that rather than
    assuming it.**  "A warm refit that costs more than the cold fit it started
    from is not a warm refit" is a tempting second bound, needing no constant
    and — unlike this one — available to the first warm pattern.  It is false:
    :func:`_collapse` of a *one-stage* plan is that plan, so the two are then
    the same problem from different starting points, and a warm start from a
    neighbouring pattern can legitimately want more evaluations than a cold
    start from the initial model.  Measured on the test suite's own cheap plan:
    cold **9** evaluations, warm **14**, so the cold bound cut a rung that was
    about to succeed.  It survived both real harness cases only because a
    multi-stage cold fit sums to several times a collapsed rung (252 against
    25-107), which is a property of those plans and not of the rule.
    """
    if factor is None or len(accepted_first) < FIRST_RUNG_SAMPLES:
        return None
    return int(factor * max(accepted_first))


def _stage_peak(result: RefinementResult) -> int:
    """The evaluations of ``result``'s dearest stage, the closing one included.

    The quantity :func:`_first_rung_budget` samples and :func:`_bounded_plan`
    caps (WP-2003, batch C3).
    """
    return max((s.n_iterations for s in result.stages), default=0)


def _bounded_plan(plan: "RefinementPlan | _FlagPlan", budget_nfev: int | None
                  ) -> "RefinementPlan | _FlagPlan":
    """``plan`` with each stage's evaluation budget capped at ``budget_nfev``.

    ``Stage.max_iter`` is in *iterations* and the solver caps *evaluations* at
    ``max_iter × NFEV_PER_ITERATION``, so the budget divides before it is
    applied.  The closing stage takes the last declared stage's ``max_iter``,
    so it is capped with it (:func:`_first_rung_budget` says why that is the
    quantity).  Never raises a stage's budget: ``min`` with what the stage
    already declared, so a plan whose stages are already tighter than the bound
    is returned unchanged, as the *same object*.
    """
    if budget_nfev is None:
        return plan
    cap = max(1, -(-budget_nfev // NFEV_PER_ITERATION))
    if isinstance(plan, _FlagPlan):
        # every stage it builds carries the default cap
        return (plan if cap >= Stage("", []).max_iter
                else plan.then(lambda built: _bounded_plan(built, budget_nfev)))
    stages = [replace(s, max_iter=min(s.max_iter, cap)) for s in plan.stages]
    if all(new.max_iter == old.max_iter
           for new, old in zip(stages, plan.stages, strict=True)):
        return plan
    return replace(plan, stages=stages)


def _cut_by_bound(result: RefinementResult, plan: "RefinementPlan | _FlagPlan",
                  bounded: "RefinementPlan | _FlagPlan") -> bool:
    """Did the first-rung bound stop any stage of ``result`` (WP-2003, C3)?

    Read off the rung's **own stages**, never ``result.status``: that is the
    last stage's verdict, the closing stage's, so a warm stage the cap
    stopped and the closing stage then converged read ``"converged"`` and was
    kept, unescalated and ranked by :func:`_prefer` as complete (at a factor of
    0.5 on the thermal ramp, three patterns within 8e-4 esd of the unbounded
    chain; WP-2003's clash X1).  A stage counts only where the bound lowered
    its ``max_iter`` (the closing stage with the last declared one), since a
    stage that ran out of the *plan's* own budget is no truncation of this
    ladder's.
    """
    if bounded is plan:
        return False
    if isinstance(plan, _FlagPlan):       # the bound lowered every stage's cap
        return any(s.status == "max_iter" for s in result.stages)
    capped = {new.name for new, old in zip(bounded.stages, plan.stages, strict=True)
              if new.max_iter < old.max_iter}
    if bounded.stages and bounded.stages[-1].name in capped:
        capped.add(CLOSING_STAGE_NAME)
    return any(s.status == "max_iter" and s.name in capped for s in result.stages)


def _rung_stamp(rung: str, *, escalation: bool) -> dict[str, Any]:
    """The ladder's event-stamp keys — present only on a **restart**.

    ``series_rung`` names the rung that is running; ``series_cold`` keeps
    exactly the meaning WP-1016 gave it (present, and true, on a cold restart)
    because dropping it would be a *removed field*, which is an
    ``EVENT_SCHEMA_VERSION`` bump — see ``history/events.py``'s additivity rule.
    So the wire carries the fact twice while the code decides it once, here.

    Neither key appears on a pattern's first attempt, and that is the load-
    bearing part: the first pattern of a chain runs the cold rung *without being
    a restart*, so stamping it would relabel an ordinary cold start as a rescue
    — changing what ``series_cold`` means, which is the same version bump by
    another route.  "Was there a restart here?" therefore stays one ``.get``.
    """
    if not escalation:
        return {}
    stamp: dict[str, Any] = {"series_rung": rung}
    if rung == "cold":
        stamp["series_cold"] = True
    return stamp


def _refuse_duplicate_names(structure: Structure, where: str) -> None:
    """Refuse a structure a series could not follow by name (Yue's ruling, 2026-11-01).

    A series keys each trajectory by phase name, atom label and parameter
    (:class:`_SeriesNumbering`), so a phase name used twice, or an atom label
    used twice within a phase, names two things with one key.  It is refused
    here rather than guessed at.
    """
    names = [ph.name for ph in structure.phases]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise ValueError(
            f"{where}: the phase name(s) {twice} are used more than once. A series "
            f"follows each phase by its name, so give every phase its own name.")
    for ph in structure.phases:
        # a phase refuses this at construction (WP-2140); a label changed in
        # place since, or a stored structure read as it was, reaches here
        twice = repeated_labels(a.label for a in ph.atoms)
        if twice:
            raise ValueError(
                f"{where}: phase {ph.name!r} uses the atom label(s) {twice} more than "
                f"once. A series follows each atom by its label, so give every atom "
                f"of a phase its own label.")
        # refused at construction too, and by the same in-place change missed
        for what, held in [("rigid-body name", ph.rigid_bodies),
                           *((f"torsion name of rigid body {b.name!r}", b.torsions)
                             for b in ph.rigid_bodies)]:
            if twice := repeated_labels(x.name for x in held):
                raise ValueError(
                    f"{where}: phase {ph.name!r} uses the {what} {twice} more than "
                    f"once. A series follows each rigid body and torsion by its "
                    f"name, so give each its own.")


class _SeriesNumbering:
    """The one numbering of phases a series reports in (WP-1991).

    A dot-path names a phase by index and an atom by label, and a ``prepare``
    hook may add or remove a phase part-way through a series, so
    ``phases.1.atoms.O3`` can name two atoms in two patterns.  Yue ruled on 2026-11-01 that a
    trajectory is keyed by phase name, atom label and parameter.  This is that
    key written as a path: the declared structure's own numbering, which is
    the one a caller's script and ``constrain`` hook already name, extended
    by each phase no earlier pattern held, in the order the walk meets
    them.  One object serves both chains of ``direction="both"``, so the
    reverse chain reads the forward chain's numbering.  Matching is by name
    alone, since :func:`_refuse_duplicate_names` has refused a repeat.  Each
    phase's atom labels are listed for
    :attr:`~.schemas.sequential.SeriesResult.atom_labels`; no path counts them.
    A path does count a phase's rigid bodies and a body's torsions, so each is
    numbered as the phases are, by name within what holds it (WP-1811).
    ``built`` lists the declared structure and each later one that held a name
    new to this numbering, for :meth:`paths`.
    """

    def __init__(self, structure: Structure) -> None:
        self.phases: list[tuple[str, list[str]]] = [
            (ph.name, [a.label for a in ph.atoms]) for ph in structure.phases]
        # phase name -> its bodies' names; (phase, body) -> its torsions'
        self.bodies: dict[str, list[str]] = {
            ph.name: [b.name for b in ph.rigid_bodies] for ph in structure.phases}
        self.torsions: dict[tuple[str, str], list[str]] = {
            (ph.name, b.name): [t.name for t in b.torsions]
            for ph in structure.phases for b in ph.rigid_bodies}
        self.built = [structure]

    def stamp(self) -> dict[str, list]:
        """The numbering as ``SeriesResult`` carries it."""
        return {"phase_names": [name for name, _ in self.phases],
                "atom_labels": [list(labels) for _, labels in self.phases]}

    def moves(self, built: Structure) -> dict[str, str | None]:
        """``{phases.i: phases.k}`` for each phase of ``built`` numbered otherwise
        here, for :func:`~.crystallography.twins.renumber_entry`, first adding
        what this numbering lacks.  A torsion or a rigid body numbered otherwise
        has its own key, a torsion's ahead of its body's and a body's ahead of
        the phases', since the first key met is taken."""
        grown = False

        def add(known: list[str], names: Iterable[str]) -> list[str]:
            nonlocal grown
            new = [n for n in names if n not in known]
            known.extend(new)
            grown = grown or bool(new)
            return known

        at = {name: i for i, (name, _) in enumerate(self.phases)}
        for ph in built.phases:
            if ph.name not in at:
                at[ph.name] = len(self.phases)
                self.phases.append((ph.name, []))
                grown = True
            add(self.phases[at[ph.name]][1], (a.label for a in ph.atoms))
        out: dict[str, str | None] = {}
        for i, ph in enumerate(built.phases):
            bodies = add(self.bodies.setdefault(ph.name, []),
                         (b.name for b in ph.rigid_bodies))
            for b, body in enumerate(ph.rigid_bodies):
                k = bodies.index(body.name)
                own = f"phases.{i}.rigid_bodies.{b}"
                here = f"phases.{at[ph.name]}.rigid_bodies.{k}"
                torsions = add(self.torsions.setdefault((ph.name, body.name), []),
                               (t.name for t in body.torsions))
                out |= {f"{own}.torsions.{t}": f"{here}.torsions.{m}"
                        for t, torsion in enumerate(body.torsions)
                        if (m := torsions.index(torsion.name)) != t}
                if k != b:
                    out[own] = here
        if grown:
            self.built.append(built)
        return out | {f"phases.{i}": f"phases.{at[ph.name]}"
                      for i, ph in enumerate(built.phases) if at[ph.name] != i}

    def paths(self, instrument: Instrument
              ) -> tuple[frozenset[str], frozenset[str], frozenset[str]]:
        """:func:`_series_paths` of every structure in ``built``, in this numbering.

        The declared structure alone lacks the phases, atoms and bodies a
        ``prepare`` hook brought or renamed, whose displacement DOFs would then
        be compared across patterns as positions are.
        """
        sets: tuple[set[str], set[str], set[str]] = (set(), set(), set())
        for built in list(self.built):
            moves = self.moves(built)
            for known, paths in zip(sets, _series_paths(built, instrument), strict=True):
                known.update(renumber_entry(p, moves) for p in paths)
        return frozenset(sets[0]), frozenset(sets[1]), frozenset(sets[2])


def _into_series_numbering(entry: SeriesEntry, moves: dict[str, str | None]) -> None:
    """Rewrite ``entry``'s paths into the series numbering, in place (WP-1991).

    The parameter rows and the moment rows take the series path, and
    :attr:`SeriesEntry.pattern_paths` records the pattern's own path for each
    that changed, and for each torsion's angle.  Every reader of the entries (trajectories, steps, fences,
    the table) then joins patterns by phase name, atom label and rigid-body
    name without knowing that it does.  :attr:`SeriesEntry.floored` is left alone: the
    chain writes it in the series numbering itself.
    """
    mapping: dict[str, str] = {}
    for body in entry.bodies:
        # a torsion has no path of its own on the record, and no row where held
        for t in range(len(body.torsions)):
            own = f"{body.path}.torsions.{t}.angle"
            if (new := renumber_entry(own, moves)) != own:
                mapping[new] = own
    for row in [*entry.parameters, *entry.magnetic, *entry.bodies]:
        new = renumber_entry(row.path, moves)
        if new != row.path:
            mapping[new] = row.path
            row.path = new
    entry.pattern_paths = mapping


class _Source(NamedTuple):
    """A pattern's fitted models, for the next pattern to start from."""

    structure: Structure
    instrument: Instrument
    #: where each path was in the declared structure, before ``prepare``
    #: (:func:`~.crystallography.twins.value_moves`); ``None`` with no hook
    declared: Mapping[str, str | None] | None = None
    #: the same for the entries of its instrument's lists
    entries: HookedEntries = HookedEntries()


def _onto(source: tuple, hooked: Mapping[str, str | None] | None
          ) -> dict[str, str | None] | None:
    """Each path of ``source`` in a pattern whose own ``prepare`` moved the declared
    paths to ``hooked``, or ``None`` where neither pattern's hook ran."""
    back = getattr(source, "declared", None)
    if back is None or hooked is None:
        return hooked if back is None else dict(back)
    return {path: None if now is None else renumber_path(now, hooked)
            for path, now in back.items()}


def _phases_onto(source: tuple, structure: Structure,
                 hooked: Mapping[str, str | None] | None) -> dict[str, str | None]:
    """Where each phase of ``source`` is in ``structure``, for its extracted intensities.

    A phase that ``prepare`` adds to both patterns is in no declared structure,
    so :func:`_onto` has no answer for it, and its name says which it is.
    """
    out = atom_moves(source[0], structure, placed=False, through=_onto(source, hooked))
    back = getattr(source, "declared", None)
    if back is not None and hooked is not None:
        placed = set(hooked.values())
        added = {p.name: path for i, p in enumerate(structure.phases)
                 if (path := f"phases.{i}") not in placed}
        out.update({path: added[p.name] for i, p in enumerate(source[0].phases)
                    if back.get(path := f"phases.{i}") is None and p.name in added})
    return out


def _values_onto(source: tuple[Structure, Instrument], structure: Structure,
                 hooked: Mapping[str, str | None] | None = None,
                 entries: HookedEntries = HookedEntries()) -> dict[str, float]:
    """Every entry value of ``source``'s table, keyed by ``structure``'s paths.

    The source is a pattern's model *as built*, after its ``prepare``; a
    phase or a rigid body that hook removed or reordered has another number in
    ``structure``, so each value is read onto the atom or the body it belongs to,
    and a value on one ``structure`` lacks is left out (#1264).  Which that is, ``source`` says
    of its own ``prepare`` (:class:`_Source`) and ``hooked`` of ``structure``'s;
    else its label and its phase's name do, never its place.  An entry of the
    instrument's lists is read the same way, through ``source``'s own hook and then
    ``entries``, this pattern's (WP-2439).  A tensor's DOFs are numbered by
    its site symmetry, so one the fit landed on a mirror is read onto
    ``structure``'s numbering from its six components (WP-2418): there
    ``adp.3`` is U13, and off the mirror it is U12.
    """
    through = _onto(source, hooked)
    atoms = {**atom_moves(source[0], structure, placed=False, through=through),
             **body_moves(source[0], structure, through)}
    came = (*getattr(source, "entries", HookedEntries()).back, *entries.there)
    out = {new: e.value for e in ParameterTable(*source[:2]).entries
           if (new := through_entries(renumber_path(e.path, atoms), came)) is not None}
    placed = {path: (phase, atom) for ip, phase in enumerate(structure.phases)
              for path, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms,
                                    strict=True) if atom.aniso is not None}
    for ip, phase in enumerate(source[0].phases):
        for was, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms, strict=True):
            path = renumber_path(was, atoms)
            if atom.aniso is None or path not in placed:
                continue
            old, new = _tensor_basis(phase, atom), _tensor_basis(*placed[path])
            if np.array_equal(old, new):
                continue
            for k in range(len(old)):
                del out[f"{path}.adp.{k}"]
            coef, *_ = adp_projection(new, np.array(atom.aniso.values()))
            out.update({f"{path}.adp.{k}": float(c) for k, c in enumerate(coef)})
    return out


def _tensor_basis(phase: Phase, atom: Atom) -> np.ndarray:
    """The patterns ``atom``'s position allows its tensor, in their DOF order."""
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    return adp_basis(stabilizer_rotations(
        group, np.array([atom.x.value, atom.y.value, atom.z.value])))


def _counts_carried(split: Mapping[str, tuple], source: Structure, structure: Structure,
                    through: Mapping[str, str | None] | None = None) -> dict[str, tuple]:
    """The last answer's site counts for the sites ``structure`` took from it.

    ``split`` is that fit's (``Refinement._answer_split``) and ``source`` its
    structure.  A carried coordinate is solved for, so it may differ from the
    fitted one by rounding, and a site further away is counted afresh: a
    narrow ``carry`` or the ``prepare`` hook put it there (WP-2418).
    """
    atoms = atom_moves(source, structure, through=through)
    sites = {path: _site_of(phase, atom) for ip, phase in enumerate(structure.phases)
             for path, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms,
                                   strict=True)}
    moved = _counts_follow_bodies(
        {path: kept for was, kept in split.items()
         if (path := renumber_path(was, atoms)) is not None}, source, structure, _HELD_TOL)
    return {path: (ops, here) for path, (ops, at) in moved.items()
            if (here := sites.get(path)) is not None
            and here[4:] == at[4:]
            and max(abs(a - b) for a, b in zip(here[:4], at[:4], strict=True)) <= _HELD_TOL}


def _counts_began(ref: Refinement, declared: Structure,
                  hooked: Mapping[str, str | None] | None = None) -> dict[str, tuple]:
    """Where ``declared`` states each site ``ref`` counts by the last answer.

    For the root of this pattern's history (``Refinement._where_counts_began``).
    A site declared where another count holds is left out.
    """
    atoms = atom_moves(declared, ref.structure, through=hooked)
    fresh = [phase_orbit_split(p) for p in ref.structure.phases]
    kept = {_atom_paths.base(ip, phase.atoms, j): len(ops[0])
            for ip, (phase, splits) in enumerate(zip(ref.structure.phases,
                                                     ref._split_now(), strict=True))
            for j, ops in enumerate(splits) if len(ops[0]) > len(fresh[ip][j][0])}
    out = {}
    for ip, phase in enumerate(declared.phases if kept else ()):
        for j, ops in enumerate(phase_orbit_split(phase)):
            path = renumber_path(_atom_paths.base(ip, phase.atoms, j), atoms)
            if kept.get(path) == len(ops[0]):
                a = phase.atoms[j]
                out[path] = (a.x.value, a.y.value, a.z.value)
    return out


def _bodies_began(ref: Refinement, declared: Structure,
                  hooked: Mapping[str, str | None] | None = None
                  ) -> dict[tuple[int, int], RigidBody]:
    """``declared``'s pose of each body ``ref`` starts from on a symmetry element
    the declaration has it off, for the root of this pattern's history."""
    landed = body_sites_kept(ref.structure)
    out = {}
    partners = body_partners(declared, ref.structure, hooked) if landed else {}
    for (i, b), (io, bo) in partners.items():
        phase, was = ref.structure.phases[i], declared.phases[io]
        body, before = phase.rigid_bodies[b], was.rigid_bodies[bo]
        if (f"phases.{i}.rigid_bodies.{b}.origin" not in landed
                or body.atoms != before.atoms):
            continue
        sg = resolve_group(phase.space_group, phase.symmetry_operations)
        at, stated = ({a.label: (a.x.value, a.y.value, a.z.value) for a in p.atoms}
                      for p in (phase, was))
        if any(set(site_stabilizer_indices(sg, y)) < set(site_stabilizer_indices(sg, x))
               for x, y in [(body.origin.values(), before.origin.values()),
                            *((at[lab], stated[lab]) for lab in body.atoms)]):
            out[i, b] = before
    return out


def _carried(path: str, carry: Sequence[str]) -> bool:
    """Whether a ``carry`` glob names ``path``."""
    return any(fnmatch.fnmatchcase(path, g) for g in carry)


def _carry_into(structure: Structure, instrument: Instrument,
                source: tuple[Structure, Instrument],
                carry: Sequence[str],
                opened: dict[str, tuple[float, float]] | None = None) -> list[str]:
    """Overwrite ``structure``/``instrument`` values from a fitted pair, in place.

    Only paths matching one of the ``carry`` globs move; everything else keeps
    the value it came in with (the *initial* model, when this is called from the
    chain).

    **A refined coordinate is carried as its site's displacement**, because
    copying the entry carries nothing (WP-1333).  A coordinate is a row
    x = x_stored + Σ Bₖθₖ whose DOF every build rederives to zero, so the DOF
    read off the fitted pair is 0.0 wherever the fit left the atom, and the
    re-derivation below then put the coordinate back at *this* model's stored
    value — while ``cell.a`` beside it carried, and ``carry=["*"]`` said the
    coordinate had too.  :meth:`ParameterTable.displace_anchored_dofs` solves
    for the displacement that reaches the fitted coordinates instead, a site
    at a time, so a glob naming only ``x`` still moves every row the site
    ties to it.  Returns the DOF paths it displaced, which
    :func:`_reanchor_carried` needs once the caller's hook has tied any of
    them.  ``opened`` takes the limits of the placed rows the carried answer is
    past (``ParameterTable.opened_limits``), for this pattern's fit to read.

    The knob is a control, not a tuning parameter — and the measurement says
    so.  It was built expecting that chaining a phase scale across mixtures
    whose composition swings from 1 to 94 wt % would start the next fit further
    from its answer than a cold start; on the round-robin sample-1 series that
    is **not** what happens.  Carrying everything costs 838 iterations against
    904 for a carry that excludes the scales and re-seeds them per pattern,
    with identical Rwp (0.1278) and identical weight fractions.  What matters
    is chaining at all (2863 unchained).  So: default to carrying everything,
    and reach for a narrower glob when a parameter must provably not be chained
    — not on the assumption that a big jump needs one.
    """
    previous = _values_onto(source, structure)
    table = ParameterTable(structure, instrument)
    # a certified standard's size is written for each pattern's own wavelength
    # when its ``Refinement`` is built, so the last pattern's is not carried.
    # One the caller's ``constrain`` hook freed or set there is the caller's,
    # and carries as any other value does
    back = getattr(source, "declared", None)
    at = atom_moves(source[0], structure, placed=False, through=back)
    sized = {renumber_path(f"phases.{ip}.lor_size", at)
             for ip, p in enumerate(source[0].phases)
             if p._own_width is not None and p._own_width.stands_on(p)}
    certified = {path for ip, p in enumerate(structure.phases)
                 if (path := f"phases.{ip}.lor_size") in sized
                 and p._own_width is not None and p._own_width.stands_on(p)}

    def named(path: str) -> bool:
        return path not in certified and _carried(path, carry)

    for e in table.entries:
        value = previous.get(e.path)
        if value is not None and named(e.path):
            e.value = value
    # the certificate goes with the size it no longer sets: beside a carried
    # zero it would read as a size still to be written
    for ip, phase in enumerate(structure.phases):
        path = f"phases.{ip}.lor_size"
        if path in previous and named(path):
            phase._own_width = None
    # a rigid body carries its record, the quaternion and the origin, never
    # its increment (WP-1805): the increment reads zero on a fresh table
    bodies = {f"phases.{ip}.rigid_bodies.{b}": source[0].phases[io].rigid_bodies[bo]
              for (ip, b), (io, bo) in body_partners(source[0], structure, back).items()}
    orientations = {path: body.orientation for path, body in bodies.items()}
    # …and its torsions' angles, the same kind about one axis each (WP-1808);
    # one the source's body lacks keeps the declared angle
    onto = body_moves(source[0], structure, back)
    angles = {onto[path]: torsion.angle for ip, phase in enumerate(source[0].phases)
              for b, body in enumerate(phase.rigid_bodies)
              for t, torsion in enumerate(body.torsions)
              if (path := f"phases.{ip}.rigid_bodies.{b}.torsions.{t}") in onto}
    torsions = {path: [angles.get(f"{path}.torsions.{t}", torsion.angle)
                       for t, torsion in enumerate(body.torsions)]
                for ip, phase in enumerate(structure.phases)
                for b, body in enumerate(phase.rigid_bodies)
                if (path := f"phases.{ip}.rigid_bodies.{b}") in bodies}
    displaced = table.displace_anchored_dofs(previous, named, orientations, torsions)
    # Hold everything, then read the affine map back: tied entries (crystal-
    # system cell ties, Wyckoff coordinate DOFs, site-symmetry ADP patterns)
    # are re-derived from whatever their sources now hold, so a narrow carry
    # glob can never leave a tie inconsistent with its source.
    table.set_vary(["*"], False)
    resolved = table.decode(np.zeros(0))
    for e in table.entries:
        e.value = table._landed(e, resolved[e.path], resolved)
    # the values are the last answer's, which may hold a placed row past a
    # limit declared here (``ParameterTable.crossed_limits``)
    table.holds_answer = True
    table.apply_to_models(structure, instrument)
    if opened is not None:
        opened.update(table.opened_limits())
    return displaced


#: An atom's fields its site symmetry constrains: what decides its DOF numbering.
_SITE_FIELDS = ("x", "y", "z", "aniso")


def _with_site_fields(structure: Structure,
                      fields: dict[tuple[int, str], dict[str, Any]]) -> Structure:
    """``structure`` with the named atoms' :data:`_SITE_FIELDS` replaced, unvalidated.

    Keyed by (phase index, atom label).  ``model_copy`` for
    ``merge_site_twins``' reason: the swap is a numbering device, and an
    assignment would re-run every validator of the phase.
    """
    if not fields:
        return structure
    phases = list(structure.phases)
    for i, phase in enumerate(phases):
        mine = {label: f for (ip, label), f in fields.items() if ip == i}
        if mine:
            phases[i] = phase.model_copy(update={"atoms": [
                a.model_copy(update=mine[a.label]) if a.label in mine else a
                for a in phase.atoms]})
    return structure.model_copy(update={"phases": phases})


def _constrain_in_declared_numbering(ref: Refinement, declared: Structure,
                                     constrain, index: int,
                                     hooked_paths: Mapping[str, str | None] | None = None
                                     ) -> None:
    """Run the ``constrain`` hook against the DOF numbering of the series' own structure.

    A hook is written once and names DOFs as the declared structure numbers
    them (``phases.0.atoms.O5.dof.2``, z on the general position).  But a
    coordinate DOF's number is the site symmetry's, and pattern n starts
    from pattern n-1's fit: a site that fit left within reach of a special
    position is merged onto it when pattern n's ``Refinement`` is built, and
    its DOFs renumber (on PbSO₄'s y = ¼ mirror, z is ``dof.1`` and
    ``dof.2`` does not exist).  The hook's literal paths would then refuse,
    or name another direction in silence (#1014, round 5).

    So where a site's numbering differs from the declared one, the hook is
    lent that site at a position numbered as declared (:func:`_lent_site`),
    merged as pattern one's construction merges it, and the pattern's own
    position is put back after it.  A tie the hook declared is carried through
    the renumbering exactly as every ``Refinement`` verb carries it
    (``Refinement._carry_twin_moves``), and one that cannot follow is named on
    the site's ``SITE_TWINS_MERGED`` (or ``SITE_DOFS_RENUMBERED``) finding.
    Where nothing renumbered the hook runs on the model as built, as it always
    did.

    **The hook is lent copies, and only what it changed is taken back.**  A
    refine setting lives on the ``Parameter`` (WP-2341), and the verbs write
    values and settings into it in place.  Putting the warm objects back whole
    dropped the hook's fix, so a held coordinate refined with nothing saying
    so; and lending the declared objects themselves wrote the hook's fix into
    the series' own structure, for every later pattern.  So the hook sees this
    pattern's own settings, and :func:`_as_hook_left` puts what it set on the
    warm site.

    **A value the hook wrote wins**, as one written anywhere else in a series
    does (:func:`_keep_held_values`), whichever route wrote it: the coordinate
    or U^ij that reads differently after the hook is taken to the warm site,
    and the others keep their warm values.  One the site's position does not
    allow is dropped and named on the site's finding, never raised, since a
    raise in the hook ends the series.  A ``dof.k`` is a step from the
    coordinate the hook reads on ``ref``, here as in every ``set_values``, and
    the hook is lent the warm coordinates wherever the declared numbering
    allows, so a step along z on a site merged onto a y mirror starts from
    this pattern's own z.  A coordinate that had to read as declared starts
    from there.  What a tie adds to a coordinate is not a value
    the hook wrote: the tie adds it again on the warm site, and
    :func:`_reanchor_carried` settles where that starts.
    """
    declared = merge_site_twins(declared)
    moves = numbering_moves(declared, ref.structure, placed=False, through=hooked_paths)
    if not moves:
        constrain(index, ref)
        return
    warm = ref.structure
    sites: dict[tuple[int, str], tuple[Atom, Atom]] = {}       # as lent, warm
    lent: dict[tuple[int, str], dict[str, Any]] = {}
    for old_site, new_site in moves.sites.items():
        io, jo = _atom_paths.locate(old_site, declared.phases)
        i, jn = _atom_paths.locate(new_site, warm.phases)
        w_atom = warm.phases[i].atoms[jn]
        was = _lent_site(declared.phases[io], jo, w_atom)
        sites[i, w_atom.label] = (was, w_atom)
        own = was.model_copy(deep=True)
        lent[i, w_atom.label] = {f: getattr(own, f) for f in _SITE_FIELDS}
    ref.structure = _with_site_fields(warm, lent)
    constrain(index, ref)
    hooked = ref.structure
    back: dict[tuple[int, str], dict[str, Any]] = {}
    said: dict[str, list[str]] = {}
    for (i, label), (was, w_atom) in sites.items():
        phase = hooked.phases[i]
        at = [j for j, a in enumerate(phase.atoms) if a.label == label]
        if len(at) != 1:
            continue
        now, site = phase.atoms[at[0]], _atom_paths.base(i, phase.atoms, at[0])
        notes: list[str] = []
        back[i, label] = _as_hook_left(phase, now, was, w_atom,
                                       _added_by_ties(ref, site), notes)
        if notes:
            said[site] = notes
    ref.structure = _with_site_fields(hooked, back)
    ref._carry_twin_moves(numbering_moves(hooked, ref.structure), ref._twin_findings, {})
    for site, notes in said.items():
        ref._say_on_site(site, notes, ref._twin_findings)


def _site_values(atom: Atom) -> dict[str, float]:
    """``atom``'s x, y, z and, where it has a tensor, its U^ij, by field name."""
    out = {c: getattr(atom, c).value for c in "xyz"}
    if atom.aniso is not None:
        out.update(zip(U_NAMES, atom.aniso.values(), strict=True))
    return out


def _lent_site(phase: Phase, j: int, warm: Atom) -> Atom:
    """A copy of ``warm`` whose DOFs number as those of declared atom ``j``, for the hook.

    It keeps the warm coordinates but for the fewest that must read as
    declared to give the site its declared symmetry: PbSO₄'s O5 merged onto
    y = ¼ is lent its warm x and z with the declared y.  The tensor is the
    warm one, projected where the declared position allows less, and a setting
    that position cannot take (``vary=True`` where symmetry allows no freedom)
    is cleared on the copy, or its table would refuse.
    """
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    cell = phase.cell.lengths_angles()
    stated = np.array([getattr(phase.atoms[j], c).value for c in "xyz"])
    symmetry = site_stabilizer_indices(group, stated)
    lent = stated
    for swapped in (list(c) for n in (1, 2) for c in combinations(range(3), n)):
        xyz = np.array([getattr(warm, c).value for c in "xyz"])
        xyz[swapped] = stated[swapped]
        if (site_stabilizer_indices(group, xyz) == symmetry
                and site_twin_merge(group, cell, xyz) is None):
            lent = xyz
            break
    atom = warm.model_copy(deep=True)
    for c, v in zip("xyz", lent, strict=True):
        getattr(atom, c).value = float(v)
    return _on_its_position(phase, atom, [])


def _added_by_ties(ref: Refinement, site: str) -> dict[str, float | None]:
    """What the user's ties put on each coordinate and U^ij of ``site``, by field name.

    A coordinate's is a displacement, since its DOF is a step; a U^ij's is
    ``None``, since its DOF is absolute and the tie writes the whole value.
    """
    tied = [p for p in ref._ties if p.startswith((f"{site}.dof.", f"{site}.adp."))]
    if not tied:
        return {}
    table = ref._working_table()
    value = {e.path: e.value for e in table.entries}
    out: dict[str, float | None] = {}
    for path in tied:
        if path in table.anchored_dof_paths:
            for coord, coeff in table._anchored_dofs[path]:
                name = coord.rpartition(".")[2]
                out[name] = (out.get(name) or 0.0) + coeff * value[path]
        else:
            out.update((u.rpartition(".")[2], None)
                       for u in table._setting_sources.get(path, ()))
    return out


def _as_hook_left(phase: Phase, now: Atom, was: Atom, warm: Atom,
                  tied: Mapping[str, float | None], notes: list[str]) -> dict[str, Any]:
    """``warm``'s :data:`_SITE_FIELDS` with what the hook set on the lent site.

    ``was`` is the lent site before the hook and ``now`` after it.  Every
    ``Parameter`` field the hook changed (the value, the refine setting, a
    bound) is taken over, and a site it left alone goes back as it was, bit
    for bit.  ``tied`` is :func:`_added_by_ties`', which is not the hook's
    writing.  A value or a setting the warm position cannot take is dropped
    or cleared, and said in ``notes``.
    """
    old, new = _site_values(was), _site_values(now)
    wrote = {n: v for n, v in new.items() if n in old
             and (added := tied.get(n, 0.0)) is not None
             and abs(v - added - old[n]) > _HELD_TOL}
    value = _site_values(warm)
    if wrote:
        group = resolve_group(phase.space_group, phase.symmetry_operations)
        rotations = stabilizer_rotations(group, [value[c] for c in "xyz"])
        lost: list[str] = []
        for names, basis in ((tuple("xyz"), coordinate_basis), (U_NAMES, adp_basis)):
            if any(n in wrote for n in names):
                lost += _take_written(value, names, basis(rotations), wrote)
        if lost:
            gave = ", ".join(f"{n} = {wrote[n]:.6g}" for n in lost)
            notes.append(f"the constrain hook's {gave} was not kept, because the "
                         f"site's position does not allow it")

    def carried(new: Parameter, old: Parameter, onto: Parameter, value: float) -> Parameter:
        diff = {f: getattr(new, f) for f in Parameter.model_fields
                if f != "value" and getattr(new, f) != getattr(old, f)}
        if value != onto.value:
            diff["value"] = value
        return onto.model_copy(update=diff) if diff else onto

    update: dict[str, Any] = {
        c: carried(getattr(now, c), getattr(was, c), getattr(warm, c), value[c])
        for c in "xyz"}
    if (now.aniso is None) != (was.aniso is None):
        update["aniso"] = now.aniso
    elif now.aniso is not None:
        update["aniso"] = warm.aniso.model_copy(update={
            u: carried(getattr(now.aniso, u), getattr(was.aniso, u),
                       getattr(warm.aniso, u), value[u])
            for u in U_NAMES})
    atom = warm.model_copy(update=update)
    if any(getattr(atom, f) != getattr(warm, f) for f in _SITE_FIELDS):
        atom = _on_its_position(phase, atom, notes)
    return {f: getattr(atom, f) for f in _SITE_FIELDS}


#: What two coordinates, or two U^ij (Å²), may differ by and be one value here:
#: the rounding of a table's decode, far under what any refinement resolves.
_HELD_TOL = 1e-9


def _take_written(value: dict[str, float], names: Sequence[str], basis: np.ndarray,
                  wrote: Mapping[str, float]) -> list[str]:
    """Move ``value`` along ``basis`` onto what the hook ``wrote``; returns what it cannot hold.

    ``basis`` is the site symmetry's allowed directions over ``names``.  A
    name the symmetry couples to a written one follows it (y with x on
    (x, 2x, z)), and every other keeps its value exactly.  Of two written
    values the position cannot hold together, the first in ``names`` is kept.
    """
    directions = np.asarray(basis, dtype=np.float64).reshape(-1, len(names))
    start = np.array([value[n] for n in names])
    step = np.zeros(len(names))
    held: list[int] = []
    lost: list[str] = []
    for i, n in enumerate(names):
        if n not in wrote:
            continue
        rows = [*held, i]
        want = np.array([wrote[names[r]] for r in rows]) - start[rows]
        trial = np.zeros(len(names))
        if len(directions):
            theta = lapack.lstsq(directions[:, rows].T, want)[0]
            trial = theta @ directions
        if np.max(np.abs(trial[rows] - want)) <= _HELD_TOL:
            held, step = rows, trial
        else:
            lost.append(n)
    for i, n in enumerate(names):
        if i in held:
            value[n] = wrote[n]
        elif abs(step[i]) > _HELD_TOL:
            value[n] = float(start[i] + step[i])
    return lost


def _on_its_position(phase: Phase, atom: Atom, notes: list[str]) -> Atom:
    """``atom`` with only the settings and the tensor its position in ``phase`` allows."""
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
    return atom.model_copy(update=_fixed_by_symmetry(atom, group, xyz, notes))


def _displaced_as_built(displaced: Sequence[str], moves,
                        paths: Mapping[str, str | None]) -> list[str]:
    """``displaced`` (the carry's DOF paths, declared numbering) in the built numbering.

    A DOF the site's renumbering moves follows it (:class:`~.DofMove`'s
    ``path``); one with no parallel direction on the new position is gone and
    drops out, since nothing can tie it there.  A path of a site that did not
    renumber still follows its atom, whose path changes when ``prepare``
    renamed it or gave its phase another number, and drops out with an atom that
    hook removed (#1264).  ``paths`` is ``moves.atoms`` with the rigid bodies'
    (:func:`~.crystallography.twins.body_moves`): one left behind kept the
    origin of a body tied to a variable from being rebased (WP-1811).
    """
    out: list[str] = []
    for path in displaced:
        move = moves.get(path)
        new = renumber_path(path, paths) if move is None else move.path
        if new is not None:
            out.append(new)
    return out


def _reanchor_carried(ref: Refinement, displaced: Sequence[str],
                      source: tuple[Structure, Instrument],
                      previous_vars: dict[str, float],
                      hooked: Mapping[str, str | None] | None = None) -> None:
    """Keep a carried coordinate where it was when the hook ties its DOF.

    :func:`_carry_into`'s coordinate carry meets the ``constrain`` hook here.
    A hook that ties a displacement DOF to a named variable re-declares the
    variable at its start value, and the build that applies the tie rebases
    the anchor on that value (WP-1432).  But the carried coordinate was
    written with the variable at the previous pattern's *fitted* value, so it
    already holds that displacement, and :func:`_carry_variables` warming the
    variable adds it again, once per pattern.  Before the coordinate carried,
    the hook's tie gave the right start by accident, from an anchor the carry
    had never moved; that is why the carry could not land without this.

    So the anchor is rebased against what the source held
    (:meth:`ParameterTable.reanchor_dofs`), and the tied coordinate becomes
    the source's anchor plus whatever the variable starts at.  The variable
    warm-started gives the fitted coordinate exactly.  The variable excluded
    from ``carry`` restarts the coordinate with it, as a narrow glob restarts
    every tie's source.  Runs between the hook and the variable carry, the one
    order in which both the tie and the start value exist.  A DOF the hook
    ties to another DOF contributes zero at both ends, and a hook that ties
    nothing costs one membership test.
    """
    tied = [p for p in displaced if p in ref._ties]
    if not tied:
        return
    # on this pattern's own paths, as ``displaced`` already is (#1264)
    absorbed = _values_onto(source, ref.structure, hooked, ref._entries_from_declared)
    absorbed.update({f"{VAR_PREFIX}{name}": value
                     for name, value in previous_vars.items()})
    table = ref._working_table()
    if table.reanchor_dofs(tied, absorbed):
        ref._write_back(table)


def _carry_findings(structure: Structure, instrument: Instrument,
                    carry: Sequence[str]) -> list[str]:
    """What ``fit`` warns for each ``carry`` pattern matching no parameter (WP-2303).

    Rule 4's empty match, as the glob verbs judge it: a misspelt ``carry``
    glob carries nothing, and every parameter it meant restarts from the
    initial models on every pattern.  Literals are judged too, since
    ``carry`` never raised on an unknown one.  ``known`` is both numberings,
    the declared one :func:`_carry_into` matches and the twin-merged one the
    ``constrain`` hook runs in, so neither warns on a path the other carries.

    A ``vars.`` pattern is left out, because a series declares a variable
    in its hook, after this check, and :func:`~rietx.refine._check_declaration`
    leaves the same patterns for the same reason.  A variable is carried
    under its ``vars.`` name, so a pattern reaching one only through a
    leading ``*`` (``*B_site``) is judged against the model and warns.
    """
    _atom_paths.refuse_numbered(carry, structure.phases)
    known = {e.path for model in (structure, merge_site_twins(structure))
             for e in ParameterTable(model, instrument).entries}
    return _empty_match_findings(
        "carry moved", [g for g in carry if not is_variable_path(g)], known,
        lists="Refinement(structure, instrument).parameters()", literals=True,
        instrument=instrument)


def _carry_variables(ref: Refinement, previous: dict[str, float],
                     carry: Sequence[str]) -> None:
    """Warm this pattern's named variables from the last accepted one.

    :func:`_carry_into`'s other half, and it has to be a second function
    because a variable is reachable by neither of that one's arguments: there
    is no field of ``Structure`` or ``Instrument`` holding one, so the
    ``ParameterTable`` built from a fitted pair has never heard of it.  The
    register on the ``Refinement`` is the variable's only model (WP-1119), and
    a fresh ``Refinement`` per pattern starts that register wherever the
    ``constrain`` hook declared it.  Left alone, a variable would be the one
    parameter ``carry=["*"]`` did not carry (WP-1441, issue #376).

    Runs **after** the hook, which is the only order available: the value
    cannot be written before the name exists.  ``carry`` is matched against
    ``vars.<name>``, the ordinary dot-path the table, ``set_vary`` and
    ``parameters()`` all know it by, so ``carry=["phases.*", "vars.*"]``
    reads the way it looks.

    :meth:`~rietx.refine.Refinement.set_values` rather than a write to the
    register: it refreshes the ties that follow the variable and writes the
    models through, so the stage that compiles next sees a structure agreeing
    with θ.  It records no node here — the pattern's history tree does not
    exist until its ``fit`` fingerprints the data — so the warm start stays a
    starting point rather than an edit, exactly as ``_carry_into`` is.  Its
    refusals come with it: a hook that narrows a variable's bounds per pattern
    until the carried value falls outside them raises here, naming the path and
    the bounds, because a starting point the bounded solver cannot use is the
    caller's to fix and not this function's to clamp.

    One refusal is *not* the caller's, and is why the tied variables are
    dropped rather than offered: a variable may itself be tied to others
    (``tie("vars.total", {"vars.a": 1.0, "vars.b": 1.0})``, the multi-source
    form the manual documents), and ``set_values`` refuses a tied path by
    design.  Carrying one is meaningless anyway — it follows its sources, which
    are carried — so excluding it is the same decision ``_carry_into`` makes
    when it resolves the ties rather than writing through them.
    """
    if not previous:
        return
    values: dict[str, float] = {}
    for name, value in previous.items():
        path = f"{VAR_PREFIX}{name}"
        # a name the hook did not declare on *this* pattern has nothing to be
        # carried into, and ``set_values`` would refuse the whole dict for it;
        # a variable the hook tied to others follows them and is refused too
        if (name in ref._variables and path not in ref._ties
                and _carried(path, carry)):
            values[path] = value
    if values:
        # an answer that left a formula's row past its limit is still where
        # the next pattern starts, and that pattern's own result says so
        ref._set_values(values, past_limits=True)


def _keep_held_values(ref: Refinement, source: tuple[Structure, Instrument] | None,
                      source_vars: dict[str, float],
                      declared: tuple[Structure, Instrument],
                      carry: Sequence[str],
                      hooked: Mapping[str, str | None] | None = None) -> None:
    """Give each path held on a cold fit the value ``source`` gave it (WP-2081).

    A hold fixes whatever value reaches the fit (``Refinement.hold``).  A warm
    rung receives the last accepted pattern's values through
    :func:`_carry_into`, but a cold rung and a ``verify_steps`` refit start
    from the initial models, so a hold there fixed the *caller's* value: on
    WP-2081's LaB6 ramp a zero shift held at 0.00797° read 0.0 on the
    restarted pattern, its cell 546 ppm off, and the next pattern carried it.
    Series rule 6 says a retry does not change what value a fixed parameter
    has, so this writes ``source``'s value onto every path the ``constrain``
    hook held, after the hook, the order :func:`_carry_variables` uses.

    ``source`` is the last accepted pattern's fitted models on a cold rung and
    the pattern's own on a verify refit, so the hold reads what it would have
    read warm.  Limited by ``carry`` as the warm start is.  A value a hook set
    for this pattern on purpose wins: a held path whose value no longer equals
    ``declared``'s (the caller's models) was moved by ``prepare`` or by
    ``constrain``, and is left alone.  A hook that writes the caller's own
    value cannot be told from one that wrote nothing, so that value is
    replaced as if no hook had run.  A named variable has no declared value
    to compare, so a held one takes ``source_vars``' value, as a warm rung's
    does.  A site DOF is a step from where its fit began and a tied or locked
    path follows something else, so neither is written.
    """
    if source is None and not source_vars:
        return
    table = ref._working_table()
    holds = _fixed_by_setting(table)
    if not holds:
        return
    anchored = table.anchored_dof_paths
    by_path = {e.path: e for e in table.entries}
    entries = ref._entries_from_declared
    kept = _values_onto(source, ref.structure, hooked, entries) if source is not None else {}
    kept.update({f"{VAR_PREFIX}{name}": v for name, v in source_vars.items()})
    caller = _values_onto(declared, ref.structure, hooked, entries)
    values: dict[str, float] = {}
    for path in sorted(holds):
        e = by_path.get(path)
        if (e is None or path not in kept or path in anchored or e.locked
                or e.tie is not None
                or not _carried(path, carry)):
            continue
        if not is_variable_path(path) and e.value != caller.get(path):
            continue
        if e.value != kept[path]:
            values[path] = kept[path]
    if values:
        ref.set_values(values)


def _fixed_by_setting(table: ParameterTable) -> set[str]:
    """The rows the caller fixed through the refine setting (WP-2341).

    What the hold register held before the setting replaced it: a row set
    ``False`` that a stage's glob cannot free (``ParameterTable.held_by_setting``),
    with a coordinate, U^ij or S_HKL set ``False`` among them, whose DOFs are the
    rows that hold.
    """
    return {e.path for e in table.entries
            if table.held_by_setting(e.path)
            or (table.setting(e.path) is False and table.takes_setting(e.path))}


def _held_values(ref: Refinement, moves: dict[str, str | None]) -> dict[str, float] | None:
    """Every path ``ref``'s caller held, at its value, in the series numbering.

    The writer of :attr:`SeriesEntry.held_values`.  ``None`` where nothing was
    held.  A site DOF is left out, since its value is a step from where the fit
    began (WP-1333).
    """
    table = ref._working_table()
    holds = _fixed_by_setting(table)
    if not holds:
        return None
    anchored = table.anchored_dof_paths
    return {renumber_entry(e.path, moves): float(e.value)
            for e in table.entries if e.path in holds and e.path not in anchored}


def _held_shift_over_esd(ref: Refinement, data: PatternData,
                         moves: dict[str, str | None]
                         ) -> dict[str, float | None] | None:
    """Each held path's shift/esd were it freed, in the series numbering.

    The writer of :attr:`SeriesEntry.held_shift_over_esd` (WP-2336): the
    pattern's own :meth:`~rietx.refine.Refinement._held_shift_over_esd` at its
    kept answer, renumbered as :func:`_held_values` renumbers.  The fit is
    finished, so a probe the model refuses (a ``ValueError``, which a singular
    solve's ``LinAlgError`` is) costs the pattern nothing: each held path in
    the model then reads ``None``, unmeasured, and a warning names the
    exception, as
    :func:`~rietx.strategy.parameter_interval.attach_stationary_intervals`
    catches the same class and says no interval was computed.  Anything else
    is a defect and raises.
    """
    try:
        shifts = ref._held_shift_over_esd(data)
    except ValueError as exc:
        # the paths the measurement would have keyed: the rows the model
        # fixes (WP-2341)
        table = ref._working_table()
        present = sorted(_fixed_by_setting(table))
        warnings.warn(
            f"held_shift_over_esd was not measured on this pattern ({exc!r}); "
            f"its {len(present)} held path(s) read None.", UserWarning, stacklevel=2)
        shifts = dict.fromkeys(present) if present else None
    if shifts is None:
        return None
    return {renumber_entry(path, moves): v for path, v in shifts.items()}


def _value_of(result: RefinementResult, path: str) -> float | None:
    """One path's fitted value on a result, or ``None`` where it has none.

    :meth:`~rietx.schemas.sequential.SeriesEntry.value` for the object an entry
    is built *from*: a result records the parameters the fit determined, so an
    absent path means this fit measured nothing for it (held, or never freed).
    """
    for p in result.parameters:
        if p.path == path:
            return p.value
    return None


#: The modulus DOF of a moment block, which is the only moment path this
#: module reaches: the angles are WP-1327's business (held when the powder
#: average cannot see them, and never carried across a pattern boundary by
#: anything here), and the modulus is the one the series has an opinion about.
_MOMENT_DOF0 = re.compile(rf"^{_atom_paths.BASE}\.moment\.dof0$")


def _moment_evidence(ref, result: RefinementResult) -> list[MomentEvidence]:
    """This pattern's moment arm, or ``[]`` when the model carries none.

    :func:`rietx.report.magnetic.analyse_moments` rather than
    ``ref.report()``: a whole Layer-0/1/2 report per pattern would cost more
    than the fits do on a long chain, and this is the one arm a series needs.
    WP-1327's own writer either way — nothing here re-decides ``supported``,
    re-derives the crystal-axis components or re-reads an esd (WP-1076).

    The guard is the compiled model's own frozen magnetic block, so a
    non-magnetic series pays one ``any()`` over the phases and never builds a
    :class:`~rietx.params.vector.ParameterTable` at all.
    """
    model = getattr(ref, "_model", None)
    if model is None or not any(getattr(cp, "magnetic", None) is not None
                                for cp in model.phases):
        return []
    from .report.magnetic import analyse_moments, flat_rotation_fired
    from .strategy.cosited_support import live_position_nulls
    from .strategy.magnetic import _live_covariance

    table = ParameterTable(ref.structure, ref.instrument)
    # the model reads the moment DOFs in the last stage's frames (#598)
    table.pull_moment_frames(model)
    return analyse_moments(
        model, table.decode(table.x0()), ref.structure,
        held=list(result.stages[-1].held) if result.stages else [],
        held_reach=(result.stages[-1].held_reach if result.stages else None),
        esd={p.path: p.stderr for p in result.parameters
             if p.stderr is not None},
        # the same worst-|rho| list ``build_report`` hands it, so a powder-
        # degenerate pair is folded here exactly as on a single pattern
        correlations=(result.identifiability.top_correlations
                      if result.identifiability is not None else None),
        flat_axes=(result.stages[-1].moment_flat_axes if result.stages
                   else None),
        turned=(result.stages[-1].moment_turned if result.stages else None),
        conditional=flat_rotation_fired(result.stages[-1] if result.stages
                                        else None),
        # the pattern's own live covariance, so a pair on a discarded
        # direction folds as on a single pattern (WP-2230)
        covariance=_live_covariance(ref, result),
        nulls=live_position_nulls(ref, result))


def _body_orientations(ref, result: RefinementResult) -> list[BodyOrientation]:
    """This pattern's rigid-body orientation rows, before the chain completes them (WP-1811).

    The quaternion as the body stores it (canonical, w ≥ 0) and each
    torsion's record, read off the fitted model; the rotation covariance off
    the last stage's, which the commit re-charted into the tangent at that
    orientation (WP-1805), so it is the covariance of the record the model
    holds.  :func:`_orient_along` then sets the sign, the reference, the
    turn and its esd once the chain is complete.  ``[]`` on a model with no
    body, which never builds a table.
    """
    structure = getattr(ref, "fitted_structure", None)
    if structure is None or not any(ph.rigid_bodies for ph in structure.phases):
        return []
    kept = getattr(ref, "_answer_covariance", None)
    live = kept is not None and kept[0] is result and kept[3] is not None
    blocks = {}
    if live:
        _result, table, theta, stderr_internal, correlation, _disc = kept
        blocks = {base: block for base, _, block in table._bodies}
    esd = {p.path: p.stderr for p in result.parameters}
    out: list[BodyOrientation] = []
    for i, phase in enumerate(structure.phases):
        for b, body in enumerate(phase.rigid_bodies):
            base = f"phases.{i}.rigid_bodies.{b}"
            cov = None
            block = blocks.get(base)
            if block is not None and block.n_rot:
                paths = list(block.rotation_paths(base))
                k = table.physical_covariance(theta, stderr_internal, correlation, paths)
                c3 = block.axes @ k @ block.axes.T
                if np.all(np.isfinite(c3)) and np.any(c3 != 0.0):
                    cov = [[float(v) for v in row] for row in c3]
            out.append(BodyOrientation(
                path=base, name=body.name,
                quaternion=tuple(float(v) for v in body.orientation),
                covariance=cov,
                torsions=[TorsionAngle(name=t.name, angle=float(t.angle),
                                       stderr=esd.get(f"{base}.torsions.{j}.twist"))
                          for j, t in enumerate(body.torsions)]))
    return out


def _increment_refined(ref, result: RefinementResult, increment: str) -> bool:
    """Whether any stage of this fit freed a body's ``increment`` (its dot-path
    prefix: ``….rotation.``, or one torsion's ``….twist``).

    Read off :attr:`StageResult.freed`, which leaves out what the stage held,
    so it tells a turn an early stage refined and the last one held, which has
    no covariance, from a turn nothing refined.  An absent phase's body is held
    in a stage that refines the phase's scale; an earlier stage with the scale
    fixed frees it, fits it to noise and counts here.  A rotation tied to
    another body's is freed under that body's path, so the ties are followed to
    their sources.
    """
    freed = {p for stage in result.stages for p in stage.freed}
    seen: set[str] = set()
    todo = [p for p in {*freed, *ref._ties} if p.startswith(increment)]
    while todo:
        path = todo.pop()
        if path in freed:
            return True
        if path not in seen:
            seen.add(path)
            todo += [src for src, _ in ref._ties[path].terms] if path in ref._ties else []
    return False


def _refined_increments(ref, result: RefinementResult, entry: SeriesEntry) -> set[tuple]:
    """What this pattern's fit refined of each body, in any stage: a body's
    :func:`_body_key` for its rotation, and the key with a torsion's name for
    that twist (WP-1811)."""
    out: set[tuple] = set()
    for row in entry.bodies:
        key = _body_key(row.path, row.name)
        base = (entry.pattern_paths or {}).get(row.path, row.path)
        if _increment_refined(ref, result, f"{base}.rotation."):
            out.add(key)
        out |= {(*key, t.name) for j, t in enumerate(row.torsions)
                if _increment_refined(ref, result, f"{base}.torsions.{j}.twist")}
    return out


def _body_lines(structure: Structure) -> dict[tuple[str, str], np.ndarray | None]:
    """Each declared body's line direction (body frame) where it is linear,
    keyed by :func:`_body_key`.  A body a ``prepare`` hook adds has no row, and
    is measured as a body that is not linear."""
    from .crystallography.bodies import body_line

    return {(f"phases.{i}", body.name): body_line(body)
            for i, ph in enumerate(structure.phases) for body in ph.rigid_bodies}


def _turn_between(qa, qb, line: np.ndarray | None = None,
                  g: np.ndarray | None = None) -> np.ndarray:
    """The rotation vector (rad, Cartesian) of the smallest turn taking
    orientation ``qb``·``g`` to ``qa`` (WP-1811).

    Log(R_a·(R_b·g)ᵀ), the geodesic between the two on SO(3) (Solà et al.
    2018, eq. 133); for a linear body (``line`` its body-frame direction) the
    smallest turn taking one line onto the other, since a turn about the line
    moves no atom.  ``g`` is an element of the body's point group in the body
    frame (the identity by default).
    """
    ra = np.asarray(rotation.matrix_from_quaternion(np.asarray(qa, dtype=np.float64)))
    rb = np.asarray(rotation.matrix_from_quaternion(np.asarray(qb, dtype=np.float64)))
    if g is not None:
        rb = rb @ g
    if line is None:
        return np.asarray(rotation.vector_from_matrix(ra @ rb.T), dtype=np.float64)
    la, lb = ra @ line, rb @ line
    axis = np.cross(lb, la)
    s, c = float(np.linalg.norm(axis)), float(lb @ la)
    if s == 0.0:
        if c > 0.0:
            return np.zeros(3)
        # antiparallel: a half turn about any axis perpendicular to the line
        axis = np.cross(lb, np.eye(3)[int(np.argmin(np.abs(lb)))])
        return math.pi * axis / float(np.linalg.norm(axis))
    return math.atan2(s, c) * axis / s


def _turn_esd(phi: np.ndarray, *covariances) -> float | None:
    """√(Σ uᵀΣu) (rad) for the turn ``phi`` between independent fits, or ``None``.

    u = phi/|phi|; ``None`` at phi = 0 (no axis) and where any covariance is
    ``None``.  A left perturbation δ on either orientation moves |phi| by
    ±uᵀδ to first order, since u is fixed by J_l(phi) (Solà et al. 2018,
    eq. 145) and by J_r(phi) = J_l(phi)ᵀ (eq. 147) alike.
    """
    theta = float(np.linalg.norm(phi))
    if theta == 0.0 or any(c is None for c in covariances):
        return None
    u = phi / theta
    var = sum(float(u @ np.asarray(c) @ u) for c in covariances)
    return math.sqrt(var) if var > 0.0 else None


def _orient_along(entries: Sequence[SeriesEntry],
                  lines: dict[tuple[str, str], np.ndarray | None],
                  refined: Mapping[int, set[tuple]]) -> None:
    """Complete every body row of one chain along it, in place (WP-1811).

    In series order, whichever way the chain walked: the first accepted
    pattern (``_passed_over`` false) keeps the stored sign; every later row's
    quaternion takes the sign with q · q_prev ≥ 0 against the previous
    accepted pattern, and each torsion angle the representative nearest the
    previous accepted one.  A pattern the chain passed over gets its sign, and
    is no one's previous.

    The reference is the first accepted pattern that measured the orientation
    (:attr:`BodyOrientation.covariance` not ``None``), and only a pattern that
    measured it gets a turn: a body whose phase the pattern does not show
    holds the start model's orientation, or a neighbour's.  In a chain that
    measured it on no accepted pattern, ``refined`` stands in for the
    covariance: per pattern index, the bodies whose rotation some stage of its
    fit freed (:func:`_refined_increments`), so a turn
    refined early and held in the last stage is read, without an esd.  A body
    whose rotation no accepted pattern refined has no reference and no turn.
    """
    ordered = sorted(entries, key=lambda e: e.index)

    def row_of(e: SeriesEntry, key: tuple[str, str]) -> BodyOrientation | None:
        return next((r for r in e.bodies if _body_key(r.path, r.name) == key), None)

    for key in dict.fromkeys(_body_key(r.path, r.name) for e in ordered for r in e.bodies):
        rows = [(e, row_of(e, key)) for e in ordered if row_of(e, key) is not None]
        accepted = [(e, r) for e, r in rows if not _passed_over(e)]
        by_covariance = any(r.covariance is not None for _, r in accepted)
        # the patterns whose orientation is their own fit's, not carried or declared
        own = {e.index for e, r in rows if (
            r.covariance is not None if by_covariance
            else key in refined.get(e.index, ()))}
        ref = next((er for er in accepted if er[0].index in own), None)
        prev_q, prev_t = None, {}
        for e, r in rows:
            q = np.asarray(r.quaternion, dtype=np.float64)
            if prev_q is not None and float(q @ prev_q) < 0.0:
                q = -q
            r.quaternion = tuple(float(v) for v in q)
            for t in r.torsions:
                if t.name in prev_t:
                    t.angle = prev_t[t.name] + float(
                        _angle_difference(t.angle - prev_t[t.name], 360.0))
            if not _passed_over(e):
                prev_q = q
                # one this pattern's body lacks keeps its last angle, as prev_q does
                prev_t |= {t.name: t.angle for t in r.torsions}
            if ref is None:
                continue
            r.reference = ref[0].index
            if e is ref[0]:
                # 0 by definition, never Log(R·Rᵀ)'s rounding
                r.turn, r.turn_esd = 0.0, None
                continue
            if e.index not in own:
                continue
            phi = _turn_between(r.quaternion, ref[1].quaternion, lines.get(key))
            r.turn = math.degrees(float(np.linalg.norm(phi)))
            esd = _turn_esd(phi, r.covariance, ref[1].covariance)
            r.turn_esd = None if esd is None else math.degrees(esd)


def _body_elements(structure: Structure) -> dict[tuple[str, str], tuple]:
    """Per body (:func:`_body_key`): its line, its point group's elements, its
    atoms' paths, each atom's declared ``occ`` and ``biso``, and how it is
    :func:`_built`.

    The elements are ``crystallography.bodies.body_rotations``'s, each with
    its body-frame quaternion; the atom paths ``phases.i.atoms.O1`` in the
    declared structure's numbering, which is where the series numbering
    starts (WP-1991), in the body's atom order.  A body with an atom that
    carries an anisotropic tensor or a moment keeps the identity alone: an
    element turns those too, and nothing here compares them turned.
    """
    out = {}
    for i, ph in enumerate(structure.phases):
        where = {a.label: j for j, a in enumerate(ph.atoms)}
        for body in ph.rigid_bodies:
            atoms = [ph.atoms[where[lab]] for lab in body.atoms]
            out[(f"phases.{i}", body.name)] = (
                *_line_and_elements(ph, body),
                [_atom_paths.base(i, ph.atoms, where[lab]) for lab in body.atoms],
                [{"occ": a.occ.value, "biso": a.biso.value} for a in atoms],
                _built(body, atoms))
    return out


def _line_and_elements(phase: Phase, body: RigidBody) -> tuple:
    """A body's line and its point group's elements, for :func:`_body_elements`."""
    from .crystallography.bodies import body_line, body_rotations

    elements = [(g, perm, tuple(float(v) for v in rotation.canonical_quaternion(
                    rotation.quaternion_from_matrix(g))))
                for g, perm in body_rotations(phase, body)]
    if any(a.aniso is not None or a.moment is not None
           for a in phase.atoms if a.label in body.atoms):
        elements = elements[:1]
    return body_line(body), elements


def _built(body: RigidBody, atoms: Sequence[Atom]) -> tuple:
    """What a body's symmetry elements are found from: its atoms in order, their
    species, and the template (WP-1811)."""
    return (tuple(body.atoms), tuple(a.species for a in atoms),
            np.asarray(body.template, dtype=np.float64).tolist())


def _fitted_body(structure: Structure, entry: SeriesEntry,
                 row: BodyOrientation) -> tuple[Phase, RigidBody, list[Atom]]:
    """``row``'s phase and body in the pattern's own fitted ``structure``, and
    the body's atoms in its atom order (WP-1811)."""
    path = (entry.pattern_paths or {}).get(row.path, row.path)
    phase = structure.phases[int(path.split(".")[1])]
    body = next(b for b in phase.rigid_bodies if b.name == row.name)
    by_label = {a.label: a for a in phase.atoms}
    return phase, body, [by_label[label] for label in body.atoms]


def _swaps_like_atoms(perm: Sequence[int], atoms: list[str],
                      held: tuple[list[dict], list[dict]],
                      forward: SeriesEntry, backward: SeriesEntry) -> bool:
    """Whether every atom pair an element swaps is one atom twice (WP-1811).

    ``body_rotations`` matches species and place, and two carbons at
    different occupancies are not one atom: swapping them makes another
    crystal.  A quantity both chains report for both atoms is compared by the
    relabelled atom rows; one no fit reports stands at the value each chain's
    model ``held`` (forward, backward), and the forward chain's atom j has to
    agree with the backward chain's atom perm[j] to rounding; one reported for
    some of the four is compared by no row, so the element is refused.  A value
    refined early and held in the last stage is reported by no row and agrees
    only to the convergence, so the element is refused there too and equal
    arrangements read a turn apart: measured on two chains at one Rwp, 5.5e-8
    between their occupancies and an orientation row of 180°.
    """
    for j, k in enumerate(perm):
        if j == k:
            continue
        for name, value in held[0][j].items():
            reported = [e.value(f"{atoms[a]}.{name}") is not None
                        for e in (forward, backward) for a in (j, k)]
            if all(reported):
                continue
            if any(reported) or not math.isclose(value, held[1][k][name]):
                return False
    return True


def _orientation_gaps(forward: SeriesResult, backward: SeriesResult,
                      bodies: dict[tuple[str, str], tuple],
                      models: tuple[dict[int, Structure], dict[int, Structure]] | None = None,
                      refined: tuple[Mapping[int, set[tuple]], Mapping[int, set[tuple]]]
                      = ({}, {})) -> tuple[list[DirectionGap], dict[int, dict[str, tuple[str, tuple]]]]:
    """Each body's orientation and torsion rows of ``direction_gaps`` (WP-1811).

    Per pattern both chains fitted, the element g of the body's proper point
    group minimising the angle between the forward orientation and the
    backward one times g (:func:`_turn_between`), ±q being one rotation; the
    first such element wins a tie, so the identity wins one.  An element that
    swaps two atoms the model tells apart is left out
    (:func:`_swaps_like_atoms`), read off ``models``, each chain's fitted
    structures by pattern index, since a ``prepare`` hook or an earlier stage
    can move a value the declared structure still holds; without them the
    declared values stand.  A body whose atoms, species or template a hook
    changed has the elements of the body the chains fitted, and the identity
    alone where the two chains' differ.  The row's gap is that angle in degrees, never
    negative, its size the gap over its esd along
    the turn's axis (:func:`_turn_esd`), 0 where the gap is exactly 0 and both
    chains measured a covariance.  Each
    torsion gets a row on ``…torsions.t.angle``, taken modulo 360°, since an
    element fixes every torsion (``body_rotations``).  A pattern on which a
    chain did not measure the orientation (:func:`_orient_along` gave it no
    turn) gets no orientation row, nor one for a torsion unless both chains'
    fits refined its twist (``refined``, :func:`_refined_increments` by
    pattern index).

    The second return is, per pattern index, the atom prefixes the element
    relabels, the path of its atom ``j`` → (that of ``perm[j]``, the
    element's quaternion), for :func:`_direction_gaps` to compare those atom
    rows under it: the same arrangement of atoms is reached with other labels.
    """
    rows: list[DirectionGap] = []
    relabel: dict[int, dict[str, tuple[str, tuple]]] = {}
    back = {e.index: e for e in backward.entries}
    for fe in forward.entries:
        be = back.get(fe.index)
        if be is None:
            continue
        for fr in fe.bodies:
            key = _body_key(fr.path, fr.name)
            br = next((r for r in be.bodies if _body_key(r.path, r.name) == key), None)
            if br is None:
                continue
            # a body the declared structure lacks (a ``prepare`` hook's) is
            # compared by the identity alone, its atoms unrelabelled
            line, elements, atoms, declared, built = bodies.get(
                key, (None, [(np.eye(3), (), (1.0, 0.0, 0.0, 0.0))], [], [], None))
            held = (declared, declared)
            if models is not None and atoms:
                fitted = [_fitted_body(m[e.index], e, r) for m, e, r in
                          ((models[0], fe, fr), (models[1], be, br))]
                held = tuple([{"occ": a.occ.value, "biso": a.biso.value} for a in side]
                             for *_, side in fitted)
                shape, other = (_built(body, side) for _, body, side in fitted)
                paths = dict(zip(built[0], atoms, strict=True))
                if shape == other != built and set(shape[0]) <= set(paths):
                    # a hook built this body another way, the same in both chains
                    line, elements = _line_and_elements(*fitted[0][:2])
                    atoms = [paths[label] for label in shape[0]]
                if shape != other or not set(shape[0]) <= set(paths) or any(
                        a.aniso is not None or a.moment is not None
                        for *_, side in fitted for a in side):
                    elements = elements[:1]
            best = None
            for g, perm, gq in elements:
                if not _swaps_like_atoms(perm, atoms, held, fe, be):
                    continue
                phi = _turn_between(fr.quaternion, br.quaternion, line, g)
                theta = float(np.linalg.norm(phi))
                if best is None or theta < best[0] - 1e-12:
                    best = (theta, phi, perm, gq)
            theta, phi, perm, gq = best
            esd = _turn_esd(phi, fr.covariance, br.covariance)
            # no size without both esds, a gap of exactly 0 included
            size = (None if fr.covariance is None or br.covariance is None else
                    0.0 if theta == 0.0 else None if esd is None else theta / esd)
            by_fit = [chain.get(fe.index, set()) for chain in refined]
            # a chain with no accepted pattern has no turn, and its rejected
            # patterns' own orientations are still compared
            measured = all(r.turn is not None or (r.reference is None and (
                               r.covariance is not None or key in own))
                           for r, own in zip((fr, br), by_fit, strict=True))
            if measured:
                rows.append(DirectionGap(
                    path=f"{fr.path}.orientation", label=fe.label, index=fe.index,
                    forward=fr.turn if fr.turn is not None else 0.0,
                    backward=br.turn if br.turn is not None else 0.0,
                    gap=math.degrees(theta), gap_esd=size,
                    forward_rung=fe.rung, backward_rung=be.rung, element=gq))
            if any(j != k for j, k in enumerate(perm)):
                relabel.setdefault(fe.index, {}).update(
                    {atoms[j]: (atoms[k], gq) for j, k in enumerate(perm) if j != k})
            tb = {t.name: t for t in br.torsions}
            own_body = (fe.pattern_paths or {}).get(fr.path, fr.path)
            for j, tf in enumerate(fr.torsions):
                t = tb.get(tf.name)
                if t is None or not (measured or (tf.stderr and t.stderr) or all(
                        (*key, tf.name) in own for own in by_fit)):
                    continue
                gap = float(_angle_difference(tf.angle - t.angle, 360.0))
                both = (None if tf.stderr is None or t.stderr is None
                        else math.hypot(tf.stderr, t.stderr))
                rows.append(DirectionGap(
                    path=_where_in_series_numbering(
                        fe, f"{own_body}.torsions.{j}.angle"), label=fe.label,
                    index=fe.index, forward=tf.angle, backward=t.angle, gap=gap,
                    gap_esd=gap / both if both else None,
                    forward_rung=fe.rung, backward_rung=be.rung))
    return rows, relabel


def _floor_unsupported_moments(structure: Structure,
                               evidence: Sequence[MomentEvidence]
                               ) -> tuple[Structure, list[str]]:
    """The carry source with every **unsupported** modulus back at its floor.

    WP-1301's rule along the series (WP-1329).  A pattern whose moment came
    back below :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA` of its own
    esd measured *no* moment, and handing that value to the next pattern as a
    starting point is how an unsupported moment becomes a small confident one:
    |F_m|² ∝ m², so a modulus sitting at a stale 2.5 μ_B is a place the next
    fit can stay, and a warm-started chain then prints a smooth |m| column
    straight through an ordering transition.

    **What moves is the starting point, not the answer.**  The pattern's own
    entry keeps the modulus the fit reached and the esd it was judged against
    — that ratio *is* the evidence, and overwriting it with the floor would
    delete the number a reader checks the verdict with.  The floor is applied
    to a copy handed to the successor's warm start.

    **The direction is preserved and the modulus stays free.**  The components
    are scaled, not zeroed, so the angle DOFs the site allows are untouched;
    and nothing here fixes the modulus, because it is the one direction that is
    not flat and it is how a moment legitimately climbs back out on a cooling
    ramp (the argument :func:`rietx.refine._flat_moment_paths` makes for never
    holding it).  Returns the structure unchanged, and no copy, when every site
    is supported.

    **A modulus under the floor is raised to it.**  Above a transition the noise
    asks for a negative m² on about half the patterns, and each such fit drives
    the modulus closer to zero.  Carried on as fitted, it shrinks from pattern
    to pattern.  The modulus's column shrinks with it, so the first step out is
    about m*²/2m for a best moment m*, and the solver has to damp it by that
    much.  Under about 1e-12 μ_B the damped step promises less than the solver
    resolves, so the fit stops where it started, reads "converged", and every
    later pattern does the same, whatever moment it carries.  A chain refined
    downwards from above the transition lost a 3.3 μ_B moment on every pattern
    that way.  A modulus tied to a named variable still can: it follows the
    value :func:`_carry_variables` hands on, which no floor reaches.
    """
    from .crystallography.magnetic.operators import moment_magnitude

    # The scan runs on the *incoming* models and decides before anything is
    # copied, so a chain whose every site is supported pays one pass over the
    # evidence and no deep copy at all.
    scales: list[tuple[str, int, int, float]] = []
    for row in evidence:
        # only a *measured* absence: ``None`` is no verdict — a modulus the
        # caller stated and held, or one WP-1301 held with an unseen phase —
        # and flooring it would overwrite a value no fit judged
        if row.supported is not False or not row.path:
            continue
        at = _atom_paths.locate(row.path, structure.phases)
        if at is None or not _MOMENT_DOF0.match(row.path):  # pragma: no cover - shape
            continue
        ip, ja = at
        atom = structure.phases[ip].atoms[ja]
        if atom.moment is None:
            continue
        magnitude = float(moment_magnitude(
            atom.moment.values(), structure.phases[ip].cell.lengths_angles()))
        # a moment of exactly nothing has no direction to preserve
        if magnitude == 0.0:
            continue
        scales.append((row.path, ip, ja, MOMENT_FLOOR_MU_B / magnitude))
    if not scales:
        return structure, []
    out = structure.model_copy(deep=True)
    for _path, ip, ja, scale in scales:
        moment = out.phases[ip].atoms[ja].moment
        for name in MOMENT_COMPONENTS:
            par = getattr(moment, name)
            par.value = float(par.value) * scale
    return out, [path for path, *_rest in scales]


def _started_at_floor(ref: Refinement, source: tuple[Structure, Instrument],
                      floored: Sequence[str],
                      hooked: Mapping[str, str | None] | None = None) -> list[str]:
    """Which of ``source``'s ``floored`` moduli ``ref`` starts at the floor.

    A narrow ``carry``, a hook or a tie can put a modulus elsewhere, so the
    start is read off ``ref``'s own table, as every tie leaves it.  The paths
    are ``ref``'s, each site followed as :func:`_values_onto` follows it.
    """
    if not floored:
        return []
    atoms = atom_moves(source[0], ref.structure, placed=False,
                       through=_onto(source, hooked))
    start = {e.path: e.value for e in ref._working_table().entries}
    return [new for p in floored
            if (new := renumber_path(p, atoms)) in start
            and math.isclose(abs(start[new]), MOMENT_FLOOR_MU_B, rel_tol=1e-3)]


def _unseen_phases(diagnostics: Sequence[Diagnostic]) -> set[int]:
    """The phases a pattern's ``PHASE_UNCONSTRAINED`` findings name, by number."""
    return {int(p.split(".")[1]) for d in diagnostics
            if d.code == "PHASE_UNCONSTRAINED"
            for p in d.where if p.startswith("phases.")}


def _number_in(handed_in: Structure, structure: Structure, ip: int,
               onto: Mapping[str, str | None] | None) -> int | None:
    """Which phase of ``handed_in`` phase ``ip`` of ``structure`` is, ``None`` for none.

    As ``onto`` (:func:`_onto`) says, where ``handed_in`` is another pattern's model.
    Else by name among the phases it places nowhere, its own number first, since
    two phases may share a name.
    """
    placed = {was: now for was, now in (onto or {}).items()
              if now is not None and was.count(".") == 1}
    n = len(handed_in.phases)
    here = [i for i in range(n) if placed.get(f"phases.{i}") == f"phases.{ip}"]
    return next(iter(here), None) if here else next(
        (i for i in (ip, *range(n)) if i < n and f"phases.{i}" not in placed
         and handed_in.phases[i].name == structure.phases[ip].name), None)


def _unseen_as_handed_in(structure: Structure, handed_in: Structure,
                         diagnostics: Sequence[Diagnostic],
                         onto: Mapping[str, str | None] | None = None
                         ) -> tuple[Structure, set[int]]:
    """The carry source with every phase this pattern could not see as it
    was handed in, its scale apart (WP-1301's rule along the series).

    A chain carries what was last measured.  The fit puts back what it held, and
    a phase that falls out of sight in the last solve ends free, with its cell and
    widths where the noise left them.  The pattern's own entry keeps them, as
    :func:`_floor_unsupported_moments` keeps a modulus.
    So along a chain the successor looks for the phase at the cell it had when
    last seen, or at the declared one.  The scale is carried as fitted: it is
    the one number the pattern did measure.  ``onto`` is :func:`_number_in`'s.
    Returns the structure and the
    phases put back, which :func:`_say_next_start` reports; the structure is
    unchanged, and no copy, where every phase is seen.
    """
    out = structure
    put_back: set[int] = set()
    for ip in sorted(_unseen_phases(diagnostics)):
        name = structure.phases[ip].name
        io = _number_in(handed_in, structure, ip, onto)
        began = None if io is None else handed_in.phases[io]
        # a site the fit merged is another numbering, so that phase is left
        if began is None or ([a.label for a in began.atoms]
                             != [a.label for a in structure.phases[ip].atoms]):
            continue
        if out is structure:
            out = structure.model_copy(deep=True)
        phase = began.model_copy(deep=True)
        phase.scale.value = structure.phases[ip].scale.value
        if phase.name != name:
            phase.name = name
        out.phases[ip] = phase
        put_back.add(ip)
    return out, put_back


def _declared_as_put_back(source: _Source, last: _Source, put_back: Mapping[int, int]
                          ) -> Mapping[str, str | None] | None:
    """``source``'s ``declared`` once each phase ``put_back`` gives is ``last``'s own,
    under its number there (:func:`_number_in`).

    Such a phase lists its rigid bodies, and what is in them, as ``last``'s
    ``prepare`` left them, so its paths are read as ``last`` reads them.
    """
    if source.declared is None or last.declared is None:
        return source.declared
    out = {path: was for path, was in source.declared.items()
           if int(path.split(".")[1]) not in put_back}
    for ip, io in put_back.items():
        out.update({".".join(("phases", str(ip), *rest)): was
                    for path, was in last.declared.items()
                    for _, i, *rest in [path.split(".")] if int(i) == io})
    return out


def _say_next_start(diagnostics: Sequence[Diagnostic], carried: Structure,
                    declared: Structure, put_back: set[int],
                    seen: Mapping[str, tuple[str, float]]) -> list[Diagnostic]:
    """``diagnostics`` with each ``PHASE_UNCONSTRAINED`` about a phase in
    ``put_back`` saying where the next pattern starts it (WP-2003).

    ``carried`` is what the successor is handed, and the sentence quotes its
    ``a``.  ``seen`` gives, per phase name, the last pattern of the chain that
    saw it and the ``a`` it fitted.  Where the number came from is read by
    comparing values, since a ``prepare`` hook or a cold start can put another
    one there.
    """
    out = []
    for d in diagnostics:
        about = sorted(_unseen_phases([d]) & put_back)
        if about:
            phase = carried.phases[about[0]]
            a = phase.cell.a.value
            label, last = seen.get(phase.name, ("", math.nan))
            if math.isclose(a, last, rel_tol=1e-9):
                source = f"last seen in {label}"
                other = ("Leave its cell out of `carry=` to start from the declared "
                         "one, or set one in `prepare=`.")
            else:
                source = ("declared" if any(
                    p.name == phase.name and math.isclose(a, p.cell.a.value, rel_tol=1e-9)
                    for p in declared.phases) else "the start this pattern was given")
                other = "Set another in `prepare=`."
            d = d.model_copy(update={"message": (
                f"{d.message} The next pattern starts this phase from a = {a:.4f} Å, "
                f"{source}, with the scale fitted here. {other}")})
        out.append(d)
    return out


def _entry_from_result(index: int, label: str, x: float | None,
                       result: RefinementResult) -> SeriesEntry:
    def copied(record):
        return None if record is None else record.model_copy(deep=True)

    return SeriesEntry(
        index=index, label=label, x=x,
        status=result.status,
        statistics=result.statistics.model_copy(deep=True),
        parameters=[p.model_copy(deep=True) for p in result.parameters],
        qpa=result.qpa.model_copy(deep=True) if result.qpa is not None else None,
        phase_agreement=[a.model_copy(deep=True) for a in result.phase_agreement],
        restraints=copied(result.restraints),
        absorption=copied(result.absorption),
        microstructure=[m.model_copy(deep=True) for m in result.microstructure],
        air_scatter_chi2_share=result.air_scatter_chi2_share,
        roughness_intensity_decrease=result.roughness_intensity_decrease,
        hump_width_ratios=(None if result.hump_width_ratios is None else
                           dict(result.hump_width_ratios)),
        low_angle_residual=copied(result.low_angle_residual),
        overlap_groups=(None if result.overlap_groups is None else
                        [copied(g) for g in result.overlap_groups]),
        diagnostics=list(result.diagnostics),
        n_iterations=sum(s.n_iterations for s in result.stages),
        node_id=result.node_id, tree_id=result.tree_id)


def _starting_fit(start: "Structure | Refinement", instrument: Instrument | None,
                  call: str) -> tuple[Structure, Instrument, Callable | None]:
    """The models a series starts from, and the hook that declares what they do
    not hold (:func:`_constraints_of`; ``None`` beside a plain ``Structure``).

    A result in place of the ``Refinement`` that ran the fit is the likeliest
    mistake, since ``fit`` returns it, so it is named here (WP-2004's reading,
    ``refine.require_refinement``).
    """
    if isinstance(start, Refinement):
        if instrument is not None:
            raise TypeError(
                f"{call} got a Refinement and an instrument. A Refinement brings "
                "its own instrument: leave the argument out, or change it first "
                "with ref.edit(instrument=...)")
        # a tie follows no phase list changed in place, here as in a fit (WP-2429)
        start._settle_phases()
        return start.structure, start.instrument, _constraints_of(start)
    if not isinstance(start, Structure):
        raise TypeError(
            f"{call} got {type(start).__name__}: pass a Structure and an Instrument, "
            "or the Refinement that ran a fit (ref, not the result ref.fit() returned)")
    if instrument is None:
        raise TypeError(f"{call} needs an instrument beside a Structure. Only a "
                        "Refinement brings its own")
    return start, instrument, None


def _constraints_of(ref: Refinement) -> Callable[[int, Refinement], None] | None:
    """What ``ref`` was told and its models do not hold, as a series'
    ``constrain`` hook (WP-2430).

    A tie lives on ``Refinement._ties`` and a named variable on
    ``Refinement._variables``, so a series built from ``ref.structure`` and
    ``ref.instrument`` refines a tied scale freely and says nothing.  The hook
    declares both again on each fit's own ``Refinement`` (WP-1441), variables
    first since a tie may name one.  A fixed value needs no hook: it is
    ``Parameter.vary`` on the models (WP-2341), or on the variable.

    Two more facts come along where they apply: the site counts of a split pair
    the last fit left on its special position (WP-2418), which
    ``refine._kept_split`` uses only while a site still stands there, and the
    wavelengths first declared, which ``WAVELENGTH_CALIBRATION`` measures from.
    ``None`` where ``ref`` holds none of the four, so an unconstrained series
    makes the call it always did.

    The registers are copied here and per fit, so the caller may edit ``ref``
    while the series runs.  They are written straight onto the fit's own
    ``Refinement`` and not through ``tie`` and ``add_variable``: a coordinate
    ``ref`` stores already holds what a tie onto its displacement adds, and
    ``_apply_ties`` rebases the anchor on that, as a checkout does.  Their
    paths are ``ref``'s, so they are read onto the fit's own numbering first
    (``Refinement._carry_twin_moves``): a ``prepare`` that adds a phase ahead
    of a tied one would otherwise tie the wrong pair.  So would one that puts a
    background point or a component ahead of a tied one
    (``Refinement._entries_from_declared``, WP-2439).
    """
    # the site counts of a reopened project are looked up with its pattern
    ref._settle_split(None if ref._project is None else ref._project.data)
    ties = {p: t.model_copy(deep=True) for p, t in ref._ties.items()}
    variables = {n: v.model_copy(deep=True) for n, v in ref._variables.items()}
    kept = _kept_counts(ref)
    counts = dict(ref._answer_split) if kept else {}
    began = _where_kept_counts_began(ref) if kept else {}
    declared = list(ref._declared_wavelengths)
    if declared == _declared_wavelengths(ref.instrument):
        declared = []
    if not (ties or variables or counts or declared):
        return None
    told_on = ref.structure.model_copy(deep=True)

    def constrain(index: int, member: Refinement) -> None:
        moves = numbering_moves(told_on, member.structure, placed=False,
                                through=member._from_declared[0])
        member._variables = {n: v.model_copy(deep=True) for n, v in variables.items()}
        member._ties = {p: t.model_copy(deep=True) for p, t in ties.items()}
        for p, t in member._ties.items():
            t._declared = f"the tie {p} = {t.describe()}"
        member._carry_twin_moves(moves, member._twin_findings, {})
        entries = member._entries_from_declared.told
        if entries:
            member._renumber_registers(lambda p: renumber_entry(p, entries), _NO_ENTRY)
        if counts:
            if member._answer_split is None:    # a warm start brings its own
                member._answer_split = {now: at for p, at in counts.items()
                                        if (now := moves.renumber(p)) is not None}
            now_kept = _kept_counts(member)
            member._sites_began = {
                **{now: at for p, at in began.items()
                   if (now := moves.renumber(p)) in now_kept},
                **member._sites_began}
        if len(declared) == len(member._declared_wavelengths):
            member._declared_wavelengths = list(declared)
        # a follower starts where its source stands on this pattern
        table = member._working_table()
        table.refresh_ties()
        member._write_back(table)

    return constrain


def _kept_counts(ref: Refinement) -> set[str]:
    """The atoms ``ref`` counts more often than their coordinates say, since
    the last fit refined them as a split pair (``refine._kept_split``)."""
    answer = ref._answer_split
    if not isinstance(answer, dict):
        return set()
    return {_atom_paths.base(ip, phase.atoms, j)
            for ip, (phase, split) in enumerate(zip(
                ref.structure.phases, _kept_split(ref.structure, answer), strict=True))
            for j, (was, now) in enumerate(zip(split, phase_orbit_split(phase),
                                               strict=True))
            if len(was[0]) > len(now[0])}


def _where_kept_counts_began(ref: Refinement) -> dict[str, tuple[float, float, float]]:
    """The last place each of those atoms stood at that count, off ``ref``'s
    own history: a pattern's log starts there, so its steps are drawn at the
    count they were fitted at (``Refinement._where_counts_began``).  An atom a
    rigid body places is left out, since the body's pose says where it is."""
    if ref.history is None:
        return {}
    placed = {_atom_paths.base(ip, phase.atoms, j)
              for ip, phase in enumerate(ref.structure.phases)
              for j, atom in enumerate(phase.atoms)
              if any(atom.label in body.atoms for body in phase.rigid_bodies)}
    out: dict[str, tuple[float, float, float]] = {}
    for node in reversed(ref.history.lineage(ref._head_id)):
        for path, at in _counts_began(ref, node.state.structure).items():
            if path not in placed:
                out.setdefault(path, at)
    return out


def _told_first(told: Callable | None, constrain: Callable | None) -> Callable | None:
    """The one ``constrain`` hook of a series started from a ``Refinement``:
    what it was told, then the caller's own hook, so neither is lost.

    A variable or a tie the caller's hook declares again raises in the verb
    itself, before any fit, and the note says why it is already there.
    """
    if told is None or constrain is None:
        return told or constrain

    def both(index: int, ref: Refinement) -> None:
        told(index, ref)
        try:
            constrain(index, ref)
        except ValueError as exc:
            exc.add_note("This series was started from a Refinement, so its ties and "
                         "variables are declared on every pattern before constrain "
                         "runs. Leave them out of constrain.")
            raise

    return both


class SequentialRefinement:
    """Refine an ordered series of patterns, each warm-started from the last.

    Parameters
    ----------
    structure
        The phases the first pattern starts from, or the :class:`Refinement` of a finished
        fit, whose ties and named variables then hold on every pattern. It is copied, so
        the object passed in never changes; ``fitted_structures`` holds each pattern's
        refined copy.
    instrument
        The instrument every pattern was measured on, copied the same way; the refined
        copies are ``fitted_instruments``. Left out beside a ``Refinement``, which brings
        its own.
    backend
        What computes the derivatives, as for :class:`Refinement`.
    solver
        The driver, ``"lm"`` or ``"trf"``, as for :class:`Refinement`.
    carry
        Globs over the parameter dot-paths naming the values that pass from one
        pattern's answer to the next one's start. A parameter that none matches starts
        every pattern at the value in ``structure`` or ``instrument``. The default
        passes them all.
    carry_hkl_intensities
        ``True`` starts each Le Bail or Pawley pattern from the last accepted pattern's
        reflection intensities. ``False`` extracts them afresh. It does nothing in a
        Rietveld fit.
    history
        Where each pattern's stage history is kept: ``False`` keeps none, ``True`` keeps
        it in memory on ``trees_``, and a directory also writes one ``<label>.jsonl``
        per fit there. A directory that already holds a log this series would write is
        refused before the first fit.

    Notes
    -----
    **Starting from a finished fit** (WP-2430)::

        ref = rx.Refinement(structure, instrument)
        ref.tie("phases.1.scale", "phases.0.scale", scale=0.1)
        ref.fit(patterns[0])
        series = rx.SequentialRefinement(ref).fit(patterns, x=temperatures)

    A tie and a named variable live on the ``Refinement`` and in neither
    model, so ``SequentialRefinement(ref.structure, ref.instrument)`` starts
    from the same values and refines the tied scale freely.  From ``ref``
    itself the series takes, copied when it is built:

    * the structure and the instrument with their fitted values, and with them
      each fixed or refined setting, the limits, the restraints and the
      background;
    * the ties, formulas included, and the named variables with their limits
      and settings, declared on every fit of the series before the caller's
      own ``constrain``: each rung of the ladder, the backward chain and the
      ``verify_steps`` refits;
    * the site count of a split pair the fit left on its special position,
      and the wavelengths first declared, which ``WAVELENGTH_CALIBRATION``
      measures from.

    It does not take the plan, the mode or the fit range, which are arguments
    of :meth:`fit`, nor ``backend`` and ``solver``, which are arguments here.
    The fit's Le Bail or Pawley intensities stay behind too: the first pattern
    extracts its own.

    ``carry`` is a list of dot-path globs (fnmatch, the ``set_vary``
    convention) naming which parameters cross the pattern boundary; the default
    ``["*"]`` carries everything, and anything excluded restarts from the
    *initial* models on every pattern.  A pattern matching no parameter warns
    before the first fit, except a ``vars.`` one, which the ``constrain`` hook
    declares later (WP-2303).

    ``carry_hkl_intensities`` decides the same thing for the state a glob
    cannot name: a Le Bail or Pawley pattern's per-hkl intensities, which live
    outside θ.  ``True`` (default) seeds each warm pattern from the last
    accepted pattern's intensities, matched by hkl; ``False`` starts every
    pattern's extraction afresh, exactly as the first pattern's (WP-1459,
    issue #440 — until then the only way was clearing a private attribute in a
    ``constrain`` hook).  No effect in Rietveld mode, which extracts none.

    ``history`` accepts ``False`` (default — a long series makes a lot of
    trees), ``True`` for in-memory trees, or a **directory** path, in which case
    each pattern's history is written to ``<dir>/<label>.jsonl``.  A directory
    already holding a log this run would write raises ``FileExistsError`` before
    the first fit, since a log holds one tree (WP-2031).  There is one
    tree per pattern, never one for the series: a tree is pinned to its pattern
    by ``TreeHeader.data_fingerprint``, and that check is what stops a node
    being replayed against the wrong data.  The chain is recorded instead as
    annotation notes on each tree's root node.

    After :meth:`fit`, :attr:`results_` holds the full per-pattern
    :class:`~rietx.schemas.results.RefinementResult` objects (with curves,
    for plotting) and :attr:`trees_` the per-pattern histories; the returned
    :class:`~rietx.schemas.sequential.SeriesResult` carries the summaries and
    is the serializable one.
    """

    def __init__(self, structure: Structure | Refinement,
                 instrument: Instrument | None = None, *,
                 backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                 carry: Sequence[str] = ("*",),
                 carry_hkl_intensities: bool = True,
                 history: bool | str | Path = False):
        from .backend.api import check_backend

        check_backend(backend)
        check_choice("solver", solver, SOLVERS)
        self._backend = backend
        self._solver = solver
        stated = isinstance(structure, Structure)
        told_ties = structure._ties if isinstance(structure, Refinement) else {}
        #: declares what the ``Refinement`` it starts from was told, on every
        #: pattern before the caller's own ``constrain`` (WP-2430)
        structure, instrument, self._told = _starting_fit(
            structure, instrument, "SequentialRefinement")
        #: its ties, asked after each ``prepare`` whether what they name is still there
        self._told_ties = {p: t.model_copy(deep=True) for p, t in told_ties.items()}
        # the caller's statement is judged once, here; each pattern's
        # ``Refinement`` is built from carried (refined) values and is not,
        # nor is one a ``Refinement`` already judged
        if stated:
            _judge_magnetic_groups(structure)
        self.structure = structure.model_copy(deep=True)
        self.instrument = instrument.model_copy(deep=True)
        # a bare string is one pattern: split into characters, its ``*``
        # carried everything whatever the caller narrowed it to
        self.carry = [carry] if isinstance(carry, str) else list(carry)
        self.carry_hkl_intensities = bool(carry_hkl_intensities)
        self._history = history
        self.results_: list[RefinementResult] = []
        self.trees_: list[RefinementTree | None] = []
        self.result_: SeriesResult | None = None
        self.backward_: SeriesResult | None = None
        # the series numbering, rebuilt by each run from ``structure`` (WP-1991)
        self._numbering = _SeriesNumbering(self.structure)
        #: the forward chain's ``SeriesResult`` under ``direction="both"``,
        #: published once that chain is complete and **before** the backward
        #: walk starts (issue #218, WP-1317), so a caller watching the run — an
        #: ``events=`` callback, a GUI poll — can judge the trajectory at the
        #: halfway point.  Its ``direction`` is ``"forward"``, its ``backward``
        #: ``None``, and it carries every diagnostic of the forward chain and
        #: none of the comparison's, which cannot exist yet; it is not rewritten
        #: when the run finishes.  ``None`` on a one-direction run, which has no
        #: halfway point — the peer of :attr:`backward_`.
        self.forward_: SeriesResult | None = None
        self._structures: dict[int, Structure] = {}
        self._instruments: dict[int, Instrument] = {}
        self._back_structures: dict[int, Structure] | None = None
        self._back_instruments: dict[int, Instrument] | None = None
        #: every pattern on which every rung raised, populated whether
        #: ``fit`` returns normally or raises (see ``ON_ERROR_POLICIES``) —
        #: read this after catching an exception from ``fit()`` under
        #: ``on_error="raise"``, or from a chain that fitted nothing.
        self.failures_: list[SeriesFailure] = []

    # ------------------------------------------------------------------
    def fit(self, patterns: Sequence[PatternData], *,
            x: Sequence[float] | None = None,
            x_label: str = "index",
            labels: Sequence[str] | None = None,
            mode: Mode = "rietveld",
            plan: RefinementPlan | PlanSpec | str | None = None,
            staged: bool | None = None,
            two_theta_limits: tuple[float, float] | None = None,
            d_limits: tuple[float, float] | None = None,
            direction: str = "forward",
            reseed: bool = True,
            reseed_factor: float | None = None,
            first_rung_factor: float | None = None,
            verify_steps: int = 0,
            declare: Declaration | None = None,
            prepare: Callable[[int, PatternData, Structure, Instrument],
                              None] | None = None,
            constrain: Callable[[int, Refinement], None] | None = None,
            on_result: Callable[[int, RefinementResult], None] | None = None,
            on_error: Literal["raise", "skip", "carry"] = "carry",
            events=None, cancel=None, progress=None, telemetry=None,
            label: str | None = None,
            **retired) -> SeriesResult:
        """Run the series.

        Parameters
        ----------
        patterns:
            The series, in order.  Each keeps its own σ (file esds when
            present, Poisson fallback); patterns are never pooled.  Every one
            must be in 2θ: an in-situ TOF reel is refused by pattern index,
            since a mixed reel would otherwise fail at whichever rung reached
            the trigonometry first.
        x, x_label:
            The series coordinate (temperature, time, pressure …) and its name.
            Without one the pattern index is the axis, and ``x_label`` says so.
        plan, staged:
            Without a ``plan``, every pattern refines the parameters set to
            refine on the models the series was built with, as
            :meth:`Refinement.fit <rietx.refine.Refinement.fit>` does, and is
            refused before the first fit when that leaves a choice open.
            ``prepare`` and ``constrain`` may set more on a pattern.  A named
            plan is the same for every pattern.
            The plan runs on the first pattern (cold) and on any reseeded one.
            By default every later pattern frees the same set in one stage.
            ``staged=True`` re-walks the whole staged plan from the warm state,
            and so does a plan with a ``turn_off`` (WP-2208).  ``staged=False``
            frees everything at once on the first pattern too, and a pattern
            that fails warm is tried again cold, still in one stage.  Measured on
            the eight round-robin sample-1 mixtures (WP-0505 acceptance): 904
            iterations against 1623 staged and 2863 unchained, with the QPA
            error identical to three decimals (RMS |ΔW| 2.26 vs 2.27 wt %).
            The staged order exists to keep early stages well conditioned from
            a *poor* starting model, and a converged neighbour is not one —
            when the warm fit diverges or raises, the ladder escalates one rung
            at a time (:func:`_ladder`), re-walking the staged plan from the
            warm state before giving the warm state up.  ``staged`` therefore
            sets the ladder's *first* rung, not the only plan a pattern can be
            fitted with.  **A collapse every pattern shares is not caught**,
            and would not be by an Rwp fence either, since the median rises
            with it: under a plan freeing U, V and W the round-robin chain sat
            1.04-1.29× above ``staged=True`` with no reseed, and what named it was
            ``RESOLUTION_UNCONSTRAINED`` on U, V and W in most patterns, now
            counted on ``SeriesResult.code_counts`` (issue #475, WP-1469).
        two_theta_limits, d_limits:
            The fit range of every pattern, ``(low, high)`` in degrees 2θ or in
            Å; one at most.  ``d_limits`` becomes degrees once, for the whole
            series, at the primary wavelength of the instrument it was built
            with (:func:`~rietx.schemas.pattern.fit_window`).
        direction:
            ``"forward"``, ``"backward"`` (chain from the last pattern), or
            ``"both"``, which runs it each way and records every path's gap
            between the two chains in combined esds
            (``SeriesResult.direction_gaps``).  The reported entries are the
            forward ones.
        reseed:
            Escalate the ladder when a warm-started fit is rejected (diverged,
            or carrying an ``error``-level code) or raises (or passes the
            caller's ``reseed_factor``), and keep the best attempt.
            Switching it off leaves each pattern with its first rung, uncut
            (no ``first_rung_factor`` budget applies) — but
            **not** without the quarantine: a rejected fit still seeds nothing
            and joins no median, because that is about what the chain carries
            rather than about how hard it tried.
        reseed_factor:
            The caller's own Rwp fence, ``None`` (the default) for none: a
            factor escalates a warm fit whose best attempt so far lands above
            ``reseed_factor`` × the median Rwp of the patterns accepted before
            it, a finite positive number or a ``ValueError``.  The package sets
            no default fence (WP-2003, batch C1), because a default action's
            evidence is never an Rwp comparison (DESIGN.md § Rules, 4) and
            this one bought nothing measured: on ``main`` after WP-2045 the
            1.25 fence's 116 escalations moved no value past 7.2e-4 esd, and on
            the planted series it climbed every pattern from T134, where an
            unmodelled phase appears, for 4.1× the evaluations.  The ratio it
            would compare is recorded either way, as
            :attr:`SeriesEntry.rwp_over_median`; for the first patterns that
            median is of one or two values.
        first_rung_factor:
            The caller's bound on the *collapsed* first rung, ``None`` (the
            default) for none: the first rung runs to the plan's own budget, as
            every fit before WP-1127 did.  The package bounds nothing by default
            (WP-2003, batch C3) because the bound is an efficiency bet that moved
            an accepted value: on the planted ramp at 3.0 it cut T087's winning
            first rung, 108 evaluations against a running maximum of 11, and the
            unbounded answer's zero shift sits 6.06 esd from the bounded one.
            So it is neither invariant nor an act every refiner would take, no
            program truncates a first rung, and its saving on ``main`` was 49
            evaluations of 13 083 on that one family and none on three others.

            A factor, a finite positive number or a ``ValueError``, lets each
            stage of the collapsed first rung (the closing stage included)
            spend that multiple of the dearest stage of the first rungs the chain
            has already **converged**, once :data:`FIRST_RUNG_SAMPLES` have
            (:func:`_first_rung_budget`).  A rung any stage of which the bound
            stopped is truncated, whatever the closing stage then reported
            (:func:`_cut_by_bound`): it escalates to the full staged plan from
            the same warm state, and :func:`_prefer` keeps any completed
            attempt over it.  A bound that bites a *winning* rung therefore
            keeps the next rung's answer instead.  Inert under
            ``staged=True``, where the first rung is the answer plan rather
            than a bet, and under ``reseed=False``, where a bitten rung could
            only escalate against the switch or be kept truncated.
        verify_steps:
            How many pattern pairs of ``SeriesResult.steps`` to re-measure, an
            ``int`` ≥ 0: the first ``verify_steps`` distinct pairs in its order,
            which are the largest in esds, each have their two patterns refitted
            **cold and independently** — no warm start, no neighbour — and what
            that pair reproduces is written as each of its rows' ``cold_ratio``
            (pairs, not rows, so a cubic cell's tied a, b and c spend one of k;
            issue #1590): the cold step over the chain's,
            **signed**.  Near 1.0 the step is in the data; near 0 the chain
            made it; negative is a pair that moved the other way, which is
            neither.  The count is the caller's (WP-2003): nothing here decides
            which steps are worth the check, and a bool is refused, since
            ``verify_discontinuities=True`` meant the pairs a removed threshold
            flagged.

            **Off by default because it is not cheap**, and the count exists so
            the cost is the caller's decision rather than a surprise: a cold fit
            is the full staged plan from the initial models, roughly triple a
            warm one, and k pairs pay up to 2k of them (once per pattern, so two
            pairs sharing a pattern share its refit).  Measured
            on the 68-pattern thermal ramp, four steps over four patterns, the
            check adds ~5 %: WP-1305's handover has the ranges.

            It is a **post-walk check and never a ladder trigger** — the module
            docstring says why one cannot be: the refits are separate
            :class:`~rietx.refine.Refinement` runs writing to their own
            ``<label>.verify`` histories, and no fitted value, entry, ``rung``
            or median in the reported chain moves because of one.
        declare:
            A :class:`~rietx.schemas.declaration.Declaration` of each
            parameter's kind, by glob (WP-2300, series rule 1).  A series
            honours two kinds.  Every parameter is refined on each pattern
            unless declared otherwise, so ``per_pattern`` changes nothing.
            ``held`` holds its paths on every pattern at the value the models
            passed in carry, through every rung, the cold one included::

                instrument.zero_shift.value = 0.00797   # from a calibration
                series.fit(patterns, declare=rx.Declaration(
                    held=["instrument.zero_shift"]))

            ``SeriesEntry.held_values`` records each held value on each
            pattern.  ``shared`` and ``parametric`` raise before any fit,
            naming :func:`rietx.refine_joint`, which takes the same object:
            a series cannot refine one value across the patterns, and does
            not stand in for one by holding a single pattern's (series
            rule 2).  An unknown literal path raises, and a glob matching no
            parameter warns.  A hold declared here is the ``constrain``
            hook's ``ref.hold`` on every pattern, so the hook is for what the
            declaration cannot say: ties, named variables, a hold from some
            patterns on.
        prepare:
            ``(index, data, structure, instrument) -> None``, called on the
            warmed models just before each pattern's fit.  The hook exists for
            what a `carry` glob cannot express: a parameter that must be
            re-estimated *from this pattern* rather than either carried or left
            at its initial value — a phase scale on a series of different
            mixtures being the case that forced it.  Excluding scales from
            `carry` alone would only fall back to the first pattern's guess.
        constrain:
            ``(index, ref) -> None``, called on each pattern's
            :class:`~rietx.refine.Refinement` once it is built and warmed,
            just before its fit.  Where a user constraint is declared
            (WP-1441, issue #376)::

                def constrain(index, ref):
                    ref.add_variable("B_site", 0.5, min=0.0, max=5.0)
                    ref.tie_equal(["phases.0.atoms.O1.biso",
                                   "phases.0.atoms.O2.biso"],
                                  source="vars.B_site")
                    ref.set_vary("phases.0.cell.*", False)

                series.fit(patterns, plan=plan, constrain=constrain)

            A series started from a ``Refinement`` declares that fit's ties
            and variables first and then calls this, so the hook adds to them.
            One it declares again raises before the first fit.

            A tie and a named variable are facts of a refinement that live in
            no model (``Refinement._ties`` and ``._variables`` are the one
            authority for each), so `carry`, which moves values between
            ``Structure``/``Instrument`` pairs, cannot reach either, and
            `prepare` runs one line before the ``Refinement`` exists.  Without
            this hook there is no object to declare a constraint on for any
            pattern after the first.  A refine setting does live on the models
            (WP-2341), so one set on the series' own models holds on every
            pattern, and the hook sets one for some patterns only.

            It is a hook rather than a list of ties because a tie is a verb
            call against a live :class:`~rietx.params.vector.ParameterTable`:
            :meth:`~rietx.refine.Refinement.tie_equal` resolves its globs there
            and nominates the first match in table order as the source.  Each
            pattern has its own table, so re-declaring against it is the only
            spelling that means the same thing on every pattern.

            A coordinate DOF (``phases.0.atoms.O5.dof.2``) is named as the
            series' own structure numbers it, on every pattern.  Its number
            is the site symmetry's, and a site a fit left within reach of a
            special position is merged onto it when the next pattern's
            ``Refinement`` is built, which renumbers its DOFs; the hook still
            runs against the declared numbering, and what it declared follows
            the renumbering as every verb's constraints do (a finding names
            what moved or was dropped; #1014, round 5).  A coordinate or U^ij
            the hook writes there wins over the warm start, by ``set_values``
            or by ``edit``, and a ``dof.k`` is a step from the coordinate the
            hook reads on ``ref``.  One the merged position does not allow is
            dropped and named on the same finding.  The *phase* number is
            the built model's: a `prepare` that adds or removes a phase
            changes it.  The carry itself follows each phase by name across
            that change (#1264).

            Every rung of the ladder is a fresh ``Refinement`` and gets the
            hook, as do the cold refits `verify_steps` runs — a
            verification fit that dropped the constraint would not be
            comparing like with like.  The hook is the caller's code and runs
            outside every guard, so a raise in it ends the series, the way a
            raise in `prepare` does.

            A variable's **value** is carried between patterns like any other
            parameter, under the same `carry` globs — ``vars.B_site`` is an
            ordinary dot-path — so a variable declared here warm-starts from
            the last accepted pattern rather than from its declaration.
        on_error:
            What a pattern on which every rung of the ladder raised does to
            the rest of the chain — see :data:`ON_ERROR_POLICIES`.  A rung that
            raises escalates like a diverged one first, so this is consulted
            only once the cold rung has raised too.  The default ``"carry"``
            records the pattern on ``SeriesResult.failures`` (and this
            instance's ``.failures_``) with ``SERIES_PATTERN_FAILED`` and
            warm-starts its successor from the last accepted pattern;
            ``"skip"`` starts the successor cold, each held path still at the
            last accepted pattern's value; ``"raise"`` ends the chain in
            the exception, keeping what completed on ``.results_``/``.trees_``
            and on the exception.  A chain that fitted no pattern at all raises
            whichever is chosen.  The caller's own ``prepare``/``constrain``
            are never guarded: a raise there is the caller's and ends the
            series as itself.
        events, cancel:
            What they mean on :meth:`Refinement.fit`, per pattern: every event a
            pattern's fit emits is forwarded with its place in the series stamped
            on (see :class:`_SeriesStream`), and a set token stops the chain
            *between* patterns as well as inside the one in flight.  A cancelled
            series **returns** the entries that completed and reports
            ``SEQUENTIAL_CANCELLED`` — see the module docstring for why that is
            WP-1006's rule rather than an exception to it.
        progress:
            A text stream or path — one line per stage boundary per pattern
            (``[series 7/13] 250C stage cell converged Rwp 0.0812 12s``), the
            series stamp making it read one line per pattern here rather than
            per fit.  Same mechanism as ``Refinement.fit``'s ``progress``,
            combining freely with ``events``.
        label:
            What the *job* is called (WP-1431).  A series is one run directory
            however many patterns it walks, so this names the chain — the ramp,
            the tray, the sweep — and never a pattern.  A pattern is named by
            ``labels`` above, and ``rietx watch`` prefers that in a row, so the
            job's name is what the row's tooltip and the strip's label slot
            carry.  One letter apart and not interchangeable: passing a
            sequence here raises rather than writing a record that reads back
            as unnamed.
        """
        # Refused here rather than pattern by pattern: every member fit would
        # raise identically, and the ladder would read the first raise as a
        # divergence to escalate against.
        _refuse_without_phases(self.structure, "refine_sequential")
        refuse_retired("SequentialRefinement.fit()", retired, RETIRED_FIT_KEYWORDS)
        patterns = list(patterns)
        if not patterns:
            raise ValueError("a sequential refinement needs at least one pattern")
        # Same reasoning one line up, for the axis: the whole reel is checked
        # before the first fit, and the refusal names the pattern's place in
        # the series rather than leaving the caller to find which one it was.
        for i, pat in enumerate(patterns):
            require_two_theta(pat, f"refine_sequential(), pattern {i} of "
                                   f"{len(patterns)}", instrument=self.instrument)
        # one window for the whole series, and in degrees from here
        two_theta_limits = fit_window(
            patterns[0], "refine_sequential()", instrument=self.instrument,
            two_theta_limits=two_theta_limits, d_limits=d_limits, reaches=False)
        check_mode(mode)
        self.structure._refuse_unstated_moment_ions()
        if prepare is None and constrain is None and declare is None:
            # a hook may supply the atoms or the geometry or mark a phase Pawley and a
            # declaration fix the scale, and then each pattern's fit asks
            _refuse_modulation_outside_pawley(self.structure, mode, "refine_sequential")
            _refuse_without_atoms(self.structure, mode, "refine_sequential()")
            _refuse_unstated_texture(self.structure, self.instrument, mode,
                                     "refine_sequential()")
        check_staged(staged)
        check_choice("direction", direction, DIRECTIONS)
        check_choice("on_error", on_error, ON_ERROR_POLICIES)
        _check_verify_steps(verify_steps)
        if declare is not None:
            constrain = self._declared(declare, constrain)
        for message in _carry_findings(self.structure, self.instrument, self.carry):
            warnings.warn(f"refine_sequential: {message}", UserWarning, stacklevel=2)
        _check_factor("reseed_factor", reseed_factor,
                      "the caller's Rwp fence, a multiple of the accepted median",
                      "fence")
        _check_factor("first_rung_factor", first_rung_factor,
                      "the caller's bound on the first rung, a multiple of the "
                      "dearest converged one", "bound")
        if x is not None and len(x) != len(patterns):
            raise ValueError(f"x has {len(x)} entries for {len(patterns)} patterns")
        names = _labels_for(patterns, labels)
        self._refuse_unusable_labels(names)
        self._refuse_a_reused_history(names)
        xs = [None] * len(patterns) if x is None else [float(v) for v in x]
        if x is not None and x_label == "index":
            x_label = "x"
        base_plan: RefinementPlan | _FlagPlan
        self._wavelength_note = None
        if plan is not None:
            base_plan = resolve_plan(plan, mode, self.instrument.geometry.kind)
            refuse_numbered_stages(base_plan.stages, self.structure)
            # asked once, of the models every pattern starts from, so the series
            # says it once and every pattern runs one plan
            # (a tube's fixed line stays in the plan, and each pattern's own fit
            # settles what it says of it)
            base_plan, self._wavelength_note, _ = settle_wavelength(
                base_plan, ParameterTable(self.structure, self.instrument),
                self.instrument)
            check_staged(staged, base_plan)
        else:
            base_plan = _FlagPlan()
            if prepare is None and constrain is None:
                # the models are every pattern's, so what the first would
                # refuse is refused here, before a run is recorded.  A hook
                # can settle it, so with one the first pattern is asked.
                with _refined_state():
                    first = Refinement(self.structure, self.instrument)
                if self._told is not None:
                    self._told(0, first)
                built = base_plan.build(first, mode)
                base_plan = replace(base_plan, n_stages=len(built.stages))
        pawley_any = mode == "pawley" or any(
            ph.intensities == "pawley" for ph in self.structure.phases)
        if (pawley_any and self.carry_hkl_intensities
                and getattr(base_plan, "_settled_closing_tol", None) is None):
            # Ruled 2026-11-19 (WP-2222) on a drift along a carried chain:
            # on the ten-pattern ramp of tests/test_pawley.fap_series, Rwp
            # rose to 0.0407 at pattern 5 against about 0.034 with the
            # closing stage, and the cell moved up to 0.77 esd, recovering
            # by pattern 7.  Its cause is the range end, not the carrying
            # (WP-2228): (6 0 2), centred 0.4 deg past the data, has a 2 %
            # window that reaches no channel, so its tail in the data goes
            # unmodelled.  Cut the data at 72 deg and the carried chain
            # without the closing stage lands within 0.05 esd.  WP-2228's
            # fix replaces this rule.  The test reads ``_settled_closing_tol``,
            # which gives an explicit None and an unsettled ``"auto"`` alike
            # as None (a Pawley table has no magnetic width to settle it), so
            # the way out is carry_hkl_intensities=False.  The
            # same chain keeps the solver's 1e-9 stop rather than the shift
            # test, for the same reason (WP-2317 R6): what one pattern leaves
            # in its intensities, the next one inherits.
            base_plan = _edited(base_plan, lambda p: replace(
                p, closing_window_tol=CLOSING_WINDOW_TOL, shift_over_esd_tol=None))
        # A plan that fixes is refit stage by stage (WP-2208): one stage cannot
        # replay a fix a later stage undoes, so the collapse would free what
        # the plan left fixed.  The entry's ``rung`` reads "warm_staged".
        if staged is False:
            base_plan = _edited(base_plan, _all_at_once)
            if isinstance(base_plan, _FlagPlan) and base_plan.n_stages is not None:
                base_plan = replace(base_plan, n_stages=1)
        in_stages = bool(staged) or (isinstance(base_plan, RefinementPlan)
                                     and any(s.turn_off for s in base_plan.stages))
        warm_plan = _edited(base_plan, _unseeded if in_stages else _collapse)
        ladder = _ladder(base_plan, warm_plan, staged=in_stages)
        if staged is False:
            # the staged rung would repeat the first one from the same start
            ladder = [rung for rung in ladder if rung[0] != "warm_staged"]

        # after every check above that a hook of the caller's own switches off
        constrain = _told_first(self._told, constrain)

        order = list(range(len(patterns)))
        if direction == "backward":
            order.reverse()
        stream = _attach_progress(as_event_stream(events), progress)
        # **At this level, once.**  A 60-pattern series runs 60 fits, and each
        # gets a fresh ``_SeriesStream`` wrapper — so a recorder attached per
        # fit would make 60 run directories for one job.  ``runs.attach`` looks
        # for its stamp through the ``_inner`` chain, which is what makes every
        # fit below this one decline.
        # ``label`` names the *job* — one series is one run directory, so the
        # name is the chain's, never a pattern's.  A member is named by
        # ``series_label``, which the page prefers over this in a row.
        recorder = runs.attach(stream, events, telemetry=telemetry, label=label)
        if recorder is not None and stream is None:
            stream = recorder
        # The chain's own token, not only each pattern's (WP-1405): ``_run``
        # reads ``bool(cancel)`` to decide the walk ended, so a stop that
        # reached one pattern's ``fit`` and not this variable would abandon that
        # pattern and start the next one.
        # ``recorder_of`` and not ``recorder``, for ``fit``'s reason: ``attach``
        # answers ``None`` when the caller's stream already carries one, and
        # the chain would then never compose a token at all — with ``cancel``
        # unpassed that leaves ``bool(cancel)`` false for the whole walk, which
        # is exactly the failure this line exists to prevent.
        cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
        try:
            return self._run(
                patterns, names, xs, order, mode, base_plan, ladder,
                two_theta_limits, reseed, reseed_factor, prepare, constrain,
                on_result, stream, cancel, direction, x_label,
                first_rung_factor, verify_steps, recorder, on_error)
        except BaseException:
            if recorder is not None:
                recorder.close("failed")
            raise
        finally:
            if recorder is not None:
                recorder.close()

    def _run(self, patterns, names, xs, order, mode, base_plan, ladder,
             two_theta_limits, reseed, reseed_factor, prepare, constrain,
             on_result, stream, cancel, direction, x_label, first_rung_factor,
             verify_steps, recorder, on_error: str = "raise"):
        """The chain, split out of :meth:`fit` so the recorder has one exit.

        Exactly :meth:`fit`'s body from the first ``_chain`` call onwards, moved
        rather than changed: the recorder's lifetime is a ``try/finally`` beside
        the run, and wrapping the body in place would have re-indented all of it
        for nothing.
        """
        # this run's, or nothing: a chain that raises must not leave a previous
        # fit's answer beside its own partial ``results_``
        self.result_ = None
        self.backward_ = None
        self.forward_ = None
        self._back_structures = self._back_instruments = None
        _refuse_duplicate_names(self.structure, "the series' structure")
        self._numbering = _SeriesNumbering(self.structure)
        # what a window in another process draws a series from (WP-2391)
        record = runs.recorder_of(stream)
        if record is not None:
            header_relative, header_angles, _ = _series_paths(self.structure,
                                                              self.instrument)
            record.write_series(
                "header", patterns=patterns, labels=names, xs=xs, x_label=x_label,
                direction=direction, mode=mode, carry=self.carry,
                n_stages=(base_plan.n_stages if isinstance(base_plan, _FlagPlan)
                          else len(base_plan.stages)), limits=two_theta_limits,
                relative=header_relative,
                angles=header_angles,
                **self._numbering.stamp())
        entries, results, trees, models, failures, refined, _ = self._chain(
            order, patterns, names, xs, mode, base_plan, ladder,
            two_theta_limits, reseed, reseed_factor, prepare, constrain,
            on_result, stream=stream, cancel=cancel,
            pass_name="backward" if direction == "backward" else "forward",
            first_rung_factor=first_rung_factor, on_error=on_error)
        # The reported chain is final here, so it is published *before* any
        # pass that starts new fits — the ``verify_steps`` refits and the
        # backward chain — since nothing either does can take it.  Issue
        # #224's series C is the case — all 125 forward patterns in hand, and
        # a raise in the backward pass that, under on_error="raise",
        # overwrote these attributes with the backward chain's partial state.
        self.results_ = results
        self.trees_ = trees
        # keyed by the pattern's series index, never by list position: a
        # pattern that raised has no model, and a list shifted every later one
        # (WP-1811)
        self._structures = {e.index: m[0] for e, m in zip(entries, models, strict=True)}
        self._instruments = {e.index: m[1] for e, m in zip(entries, models, strict=True)}
        self._back_structures = self._back_instruments = None
        self.failures_ = failures
        # each body's orientation along the chain (WP-1811)
        lines = _body_lines(self.structure)
        _orient_along(entries, lines, refined)

        # ``entries`` is in series order; the quarantine's successor is the
        # next pattern *walked*, which a backward chain walks the other way
        walk = sorted(entries, key=lambda e: e.index,
                      reverse=direction == "backward")
        diagnostics = [d for e in entries
                       for d in (_reseed_diagnostics(e) + _unrecovered_diagnostics(e, walk))]
        diagnostics += [_series_pattern_failed_diagnostic(f) for f in failures]
        if self._wavelength_note is not None:
            diagnostics.append(self._wavelength_note)
        cancelled = cancel is not None and bool(cancel)
        if cancelled:
            left = _unreached(names, entries, failures)
            diagnostics.append(_cancelled_diagnostic(
                left, names,
                pass_name="backward" if direction == "backward" else "forward"))
            if record is not None:
                record.stopped()    # no event says a stop between two patterns
        series = SeriesResult(
            mode=mode, entries=entries, x_label=x_label,
            direction=direction,  # type: ignore[arg-type]
            failures=failures, n_failed=len(failures),
            provenance=Provenance(package_version=_VERSION, created_utc=_utcnow(),
                                  backend=self._backend, solver=self._solver,
                                  dtype=backend_dtype_note(self._backend),
                                  report_thresholds_version=THRESHOLDS_VERSION))
        relative, angles, dihedrals = self._numbering.paths(self.instrument)
        n_built = len(self._numbering.built)
        # recorded, so a judgement across patterns made outside this run
        # (``SeriesResult.moved_paths``) skips and wraps what the fences do
        series.relative_paths = sorted(relative)
        series.angle_paths = sorted(angles)
        series.dihedral_paths = sorted(dihedrals)
        # every step, largest first, and no threshold (WP-2003)
        series.steps = _series_steps(series, relative, angles, dihedrals)
        # WP-1305 (c): the cold re-measurement, on the caller's k largest.  A
        # cancelled chain gets none — it starts new fits, and a chain that
        # stopped early is not the trajectory the steps were measured on.
        if verify_steps and series.steps and not cancelled:
            self._verify_steps(
                _rows_of_first_pairs(series.steps, verify_steps), patterns, names,
                mode, base_plan,
                two_theta_limits, prepare, constrain, stream=stream,
                cancel=cancel,
                fitted={e.index: m for e, m in zip(entries, models)},
                fitted_vars={e.index: {p[len(VAR_PREFIX):]: v
                                       for p, v in (e.held_values or {}).items()
                                       if is_variable_path(p)}
                             for e in entries})
        # what the per-pattern diagnostics could not say: "42 of 68" (WP-1110),
        # every count and no threshold (WP-2003, C6)
        series.code_counts = _code_counts(series)
        # the moment along the chain: the hold, and the onset it locates.
        # Empty on any series whose entries carry no moment row at all, which
        # is every non-magnetic one (WP-1329).
        diagnostics += _moment_diagnostics(series)

        if direction == "both" and cancelled:
            # a cancelled forward chain gets no verification pass: the
            # comparison is between two *complete* chains, and half of one says
            # nothing — and the result says it did not run, because an
            # absent comparison must not read as a clean one (WP-1333)
            diagnostics.append(_path_check_not_run(
                f"the forward chain was cancelled after "
                f"{len(patterns) - len(left)} of "
                f"{len(patterns)} patterns, so the backward chain was never "
                "started"))
        elif direction == "both":
            # The halfway point (#218), on WP-1333's early-publication point:
            # the forward chain is final, and everything the backward walk
            # adds goes onto ``series``, never onto this copy.
            self._stamp_numbering(series)
            self.forward_ = series.model_copy(update={
                "direction": "forward", "diagnostics": list(diagnostics)})
            try:
                (back_entries, _, _, back_models, back_failures, back_refined,
                 back_stop) = self._chain(
                    list(reversed(order)), patterns, names, xs, mode, base_plan,
                    ladder, two_theta_limits, reseed, reseed_factor, prepare,
                    constrain, None, history_suffix=".backward",
                    stream=stream, cancel=cancel,
                    pass_name="backward", first_rung_factor=first_rung_factor,
                    on_error=on_error, publish=False)
            except Exception as exc:
                # on_error="raise", or a caller's hook: the verification pass
                # died, and the complete forward chain goes out with the
                # exception rather than being lost to it
                failed = getattr(exc, "series_failed", None)
                where = ("" if failed is None else
                         f" on pattern {failed.index} ({failed.label})")
                diagnostics.append(_path_check_not_run(
                    f"the backward chain raised {exc!r}{where}"))
                series.diagnostics = diagnostics
                self.result_ = series
                exc.series_result = series
                exc.series_results = self.results_
                exc.series_failures = self.failures_
                raise
            _orient_along(back_entries, lines, back_refined)
            self._back_structures = {e.index: m[0] for e, m in
                                     zip(back_entries, back_models, strict=True)}
            self._back_instruments = {e.index: m[1] for e, m in
                                      zip(back_entries, back_models, strict=True)}
            if len(self._numbering.built) > n_built:
                # the reverse chain met a name the forward one did not
                relative, angles, dihedrals = self._numbering.paths(self.instrument)
                series.relative_paths = sorted(relative)
                series.angle_paths = sorted(angles)
                series.dihedral_paths = sorted(dihedrals)
            back = SeriesResult(mode=mode, entries=back_entries, x_label=x_label,
                                direction="backward", failures=back_failures,
                                n_failed=len(back_failures),
                                relative_paths=sorted(relative),
                                angle_paths=sorted(angles),
                                dihedral_paths=sorted(dihedrals))
            diagnostics += [_series_pattern_failed_diagnostic(f, pass_name="backward")
                            for f in back_failures]
            back.diagnostics = _moment_diagnostics(back)
            # the reverse chain's own steps, measured as the reported chain's
            # are; never verified, as the reverse chain is itself the check
            back.steps = _series_steps(back, relative, angles, dihedrals)
            back.code_counts = _code_counts(back)
            if cancel is not None and bool(cancel):
                left = _unreached(names, back_entries, back_failures)
                diagnostics.append(
                    _cancelled_diagnostic(left, names, pass_name="backward"))
                if record is not None:
                    record.stopped()
                in_flight = ("" if back_stop is None else
                             f", in flight on pattern {back_stop} "
                             f"({names[back_stop]})")
                diagnostics.append(_path_check_not_run(
                    f"the backward chain was cancelled after "
                    f"{len(patterns) - len(left)} of {len(patterns)} patterns"
                    f"{in_flight}"))
            else:
                series.direction_gaps, coverage = _direction_gaps(
                    series, back, relative, angles, dihedrals,
                    bodies=_body_elements(self.structure),
                    models=(self._structures, self._back_structures),
                    refined=(refined, back_refined))
                # and each pattern's two costs, once per pattern beside the
                # gaps (WP-1453, option 1)
                series.direction_costs = _direction_costs(series, back)
                diagnostics += coverage
                # the onset in *each direction of the chain*, compared: the one
                # reading a single pass cannot produce (WP-1329)
                diagnostics = _with_onset_agreement(diagnostics, series, back)
                back.diagnostics = _as_reverse_chain(back.diagnostics)
            self.backward_ = back
            # …and on the result, so `refine_sequential` — the one-shot API the
            # manual recommends — hands back the trajectory its
            # direction_gaps are about (WP-1076)
            series.backward = back

        series.diagnostics = diagnostics
        # the numbering every path above reads, complete only now: the reverse
        # chain may have met a name the forward chain did not (WP-1991)
        for result in (series, series.backward):
            if result is not None:
                self._stamp_numbering(result)
        self.result_ = series
        if recorder is not None:
            # a series has no single ``RefinementResult``; its termination view
            # is the ``SeriesResult``, and ``str`` of it is the same projection
            # rule ``fit`` follows — never ``summary()``, which builds reports
            recorder.write_summary(series)
        if record is not None:
            record.write_series("result", series)
        return series

    def _stamp_numbering(self, result: SeriesResult) -> None:
        """Write the series numbering as it stands onto ``result`` (WP-1991)."""
        for field, value in self._numbering.stamp().items():
            setattr(result, field, value)

    # ------------------------------------------------------------------
    def _chain(self, order, patterns, names, xs, mode, base_plan, ladder,
               two_theta_limits, reseed, reseed_factor, prepare, constrain,
               on_result, history_suffix: str = "",
               stream: EventStream | None = None,
               cancel=None, pass_name: str = "forward",
               first_rung_factor: float | None = None,
               on_error: str = "raise", publish: bool = True):
        """Walk ``order``, warm-starting each fit from the previous accepted one.

        Returns entries in **series** order regardless of the walk direction, so
        a backward chain's trajectory is directly comparable with a forward
        one's.

        Each pattern climbs ``ladder`` (:func:`_ladder`) until an attempt clears
        :func:`_reseed_needed`, and keeps the best attempt by :func:`_prefer` whichever
        rung produced it; ``previous`` is the last **accepted** pattern, which is
        not always the last one walked (see the quarantine below).

        A cancelled pattern ends the walk.  Cancelled on its *first* attempt it
        is dropped entirely rather than recorded as a half-fit —
        :meth:`Refinement.fit` has already abandoned the stage — while a cancel
        on a later rung keeps the best complete attempt, because a rung that
        never finished cannot be evidence against the one that did.

        A rung whose fit raises anything else is a rung that **lost**, and the
        ladder escalates past it as past a diverged one (WP-1333): its
        ``repr`` lands on ``SeriesEntry.rungs_raised``, and the pattern is kept
        if any later rung returns.  Only a pattern on which **every** rung
        raised is a failure, and what the chain does then is ``on_error``'s
        to decide (:data:`ON_ERROR_POLICIES`).  Under ``"raise"`` the last
        rung's exception is re-raised carrying ``series_failed`` (its
        :class:`SeriesFailure`); with ``publish`` — the reported chain, never
        the backward verification pass — the partial ``results``/``trees``/
        ``models``/``failures`` are also written straight onto ``self``, the
        same attributes :meth:`_run` would otherwise set on a normal return,
        because a caller catching the exception has no other way to reach
        what already converged.

        Returns entries, results, trees, models and failures in series order,
        what each pattern's fit refined of its bodies
        (:func:`_refined_increments`),
        and ``stopped_at``: the series index of the pattern in flight when a
        cancel ended the walk, ``None`` when it ran to the end.  Which pattern
        seeded each warm start, and which moments it floored first, ride on
        the entries (``seeded_from``, ``floored``).
        """
        entries: dict[int, SeriesEntry] = {}
        results: dict[int, RefinementResult] = {}
        trees: dict[int, RefinementTree | None] = {}
        models: dict[int, tuple[Structure, Instrument]] = {}
        failures: dict[int, SeriesFailure] = {}
        refined: dict[int, set[tuple]] = {}
        #: modulus paths the next warm start receives at the floor rather than
        #: at ``previous``'s unsupported value (WP-1329's hold).  Set where
        #: ``previous`` is, so a quarantined pattern in between cannot make it
        #: look as though the reseed came from its neighbour.
        pending_floor: list[str] = []
        previous: tuple[Structure, Instrument] | None = None
        #: the series index ``previous`` was fitted on: ``SeriesEntry.seeded_from``
        previous_index: int | None = None
        #: that pattern's GoF, the reference of the GoF step (WP-2080)
        previous_gof: float | None = None
        previous_hkl: list = []
        #: the last accepted pattern's named-variable values, by bare name.
        #: Beside ``previous_hkl`` and for its reason: a variable lives outside
        #: the models, so ``_carry_into`` — which reads a ``ParameterTable``
        #: built from a fitted ``Structure``/``Instrument`` pair — cannot see
        #: one, and ``carry``'s default ``["*"]`` would be a claim nothing kept
        #: (WP-1441).
        previous_vars: dict[str, float] = {}
        #: whether that pattern ended with H/L tied to S/L, so the H/L it
        #: hands over declares no slit height (WP-2012, ``_fit_one``)
        previous_axial_tied = False
        #: that fit's site counts (``Refinement._answer_split``), so a split pair
        #: it collapsed is not counted afresh by the next pattern (WP-2418)
        previous_split: dict[str, tuple] | None = None
        #: per phase name, the last pattern of this chain that saw it and the
        #: ``a`` it fitted (_say_next_start)
        seen_phases: dict[str, tuple[str, float]] = {}
        #: the last accepted pattern's carry source (``previous``, moments
        #: floored) and variables, where a cold rung's held paths read their
        #: values, so they read what a warm rung would (WP-2081, rule 6).
        #: Beside ``previous`` and unlike it never cleared by
        #: ``on_error="skip"``, since a skip stops a warm start and leaves a
        #: fixed value fixed
        hold_source: tuple[Structure, Instrument] | None = None
        hold_vars: dict[str, float] = {}
        previous_tag: tuple[str | None, str | None] = (None, None)
        accepted_rwp: list[float] = []
        # WP-1127's sample: the dearest stage of every first rung that was
        # *kept without escalating* and converged.  Read only by
        # _first_rung_budget, which bounds nothing unless a factor was asked for.
        accepted_first: list[int] = []
        #: the series index of the pattern in flight when a cancel ended the
        #: walk, ``None`` when it ran to the end — what
        #: ``SEQUENTIAL_PATH_CHECK_NOT_RUN`` names as "the pattern it died on"
        stopped_at: int | None = None
        #: the last exception a failed pattern raised, for the one case a
        #: non-raising policy still raises: a chain that fitted nothing
        chain_raise: Exception | None = None

        n = len(patterns)
        for position, k in enumerate(order):
            data = patterns[k]
            warm = previous is not None
            stamp = {"series_index": k, "series_label": names[k],
                     "series_n": n, "series_pass": pass_name}
            attempts = ladder if warm else [("cold", base_plan, False)]
            # the bound applies to the *collapsed* first rung only: under
            # staged=True the first rung already is the answer plan, and
            # capping that would truncate the fit rather than the bet.  Nor
            # under reseed=False: a bitten rung could then only escalate
            # against the switch or be kept truncated (WP-2003, clash X2)
            budget = (_first_rung_budget(accepted_first, first_rung_factor)
                      if warm and reseed and attempts[0][0] == "warm" else None)
            best_ref = best = None
            best_rung = ""
            best_truncated = False
            #: the first returned attempt's GoF over the seed's, a record
            #: that triggers nothing (WP-2080)
            gof_ratio: float | None = None
            tried: list[str] = []
            rwp_of: dict[str, float] = {}
            #: every rung that raised rather than returned, with ``repr(exc)``
            #: — the ladder's member for "this rung raised" (WP-1333)
            raised: dict[str, str] = {}
            last_raise: Exception | None = None
            #: each returned rung's dearest stage, what the bound samples
            rung_peak: list[int] = []
            iterations = 0
            bound_hit = False
            cancelled = False

            for rung, rung_plan, rung_warm in attempts:
                # the trigger is asked about the *best* attempt, not the last
                # one: a rung that came back worse has not made the pattern
                # worse.  A bounded first rung that spent its bound escalates
                # whatever the trigger says: a stage of it ended "max_iter",
                # which _rejected leaves out and the closing stage can hide
                # behind "converged", so without this the ladder could
                # *accept* a fit that was cut short (WP-1127, WP-2003 C3).
                forced = bound_hit and len(tried) == 1
                if tried:
                    if best is None:
                        # every rung so far raised, so there is nothing to
                        # keep and the next rung is the only move — declined,
                        # like any escalation, when the caller asked for none
                        if not reseed:
                            break
                    elif not forced and not (reseed and _reseed_needed(
                            best, accepted_rwp, reseed_factor)):
                        break
                unbounded_plan = rung_plan
                if not tried and budget is not None:
                    rung_plan = _bounded_plan(rung_plan, budget)
                try:
                    ref, result = self._fit_one(
                        data, names[k], previous if rung_warm else None,
                        previous_hkl if rung_warm else [], rung_plan, mode,
                        two_theta_limits, position, previous_tag, prepare,
                        constrain, k,
                        history_suffix + ("" if not tried else f".{rung}"),
                        previous_vars=previous_vars if rung_warm else {},
                        stream=stream, cancel=cancel,
                        stamp={**stamp,
                               **_rung_stamp(rung, escalation=bool(tried))},
                        hold_source=None if rung_warm else hold_source,
                        hold_vars=None if rung_warm else hold_vars,
                        previous_axial_tied=previous_axial_tied and rung_warm,
                        previous_split=previous_split if rung_warm else None,
                        floored=pending_floor if rung_warm else ())
                except RefinementCancelled:
                    cancelled = True
                    break
                except _PatternRaised as exc:
                    # A rung that raised is a rung that **lost** (WP-1333):
                    # the ladder escalates past it exactly as past a
                    # diverged one.  The case that forced this is issue
                    # #224's — a neighbour that *converged* with a runaway
                    # cell, so every warm rung inherits the cell and the
                    # enumerator refuses it at compile, while the cold rung
                    # starts from the initial models and never sees it.
                    # Abandoning every rung together (PR #386) turned one
                    # bad neighbour into a failure of every successor.
                    tried.append(rung)
                    raised[rung] = repr(exc.original)
                    last_raise = exc.original
                    continue
                spent = sum(s.n_iterations for s in result.stages)
                truncated = (not tried and budget is not None
                             and _cut_by_bound(result, unbounded_plan, rung_plan))
                bound_hit = bound_hit or truncated
                if warm and not tried:
                    gof_ratio = _gof_over_seed(result, previous_gof)
                tried.append(rung)
                rwp_of[rung] = result.statistics.rwp
                rung_peak.append(_stage_peak(result))
                iterations += spent
                if _prefer(result, truncated, best, best_truncated, data):
                    best, best_ref, best_rung = result, ref, rung
                    best_truncated = truncated

            if best is None and raised and not cancelled:
                # Every rung the chain tried raised: the pattern never returned
                # a fit at all — a different failure from a rejected one, which
                # is a *result*, handled by the quarantine below with no policy.
                failure = SeriesFailure(index=k, label=names[k], x=xs[k],
                                        exception=raised[tried[-1]])
                if on_error == "raise":
                    last_raise.series_failed = failure
                    if publish:
                        keys = sorted(entries)
                        # Written directly onto ``self`` — the same attributes
                        # ``_run`` sets on a normal return — because this
                        # method is about to raise rather than return, and a
                        # caller catching the exception has no other way to
                        # reach what already converged.
                        self.results_ = [results[i] for i in keys]
                        self.trees_ = [trees[i] for i in keys]
                        self._structures = {i: models[i][0] for i in keys}
                        self._instruments = {i: models[i][1] for i in keys}
                        self.failures_ = list(failures.values()) + [failure]
                        last_raise.series_results = self.results_
                        last_raise.series_failures = self.failures_
                    raise last_raise
                failures[k] = failure
                chain_raise = last_raise
                if on_error == "skip":
                    # No warm start at all for the next pattern: a fit that
                    # never returned is not evidence the *next* one's warm
                    # state is trustworthy either.
                    previous = None
                    seen_phases.clear()
                    previous_index = None
                    previous_hkl = []
                    previous_tag = (None, None)
                    # and no floored moment either: the next pattern is cold
                    pending_floor = []
                # "carry" leaves ``previous``/``previous_hkl``/``previous_tag``
                # exactly as they were — the next pattern warm-starts from the
                # last good state, precisely the WP-1051 quarantine's own
                # treatment of a rejected fit.  The cold rung has already
                # raised on this pattern, so the state it would carry past is
                # not what failed.
                continue

            if best is None:      # cancelled on the first attempt: no half-fits
                stopped_at = k
                break
            if not cancelled:
                # the interval the rungs declined (_fit_one), on the one kept:
                # it moves no value, so the ladder's choice is unchanged, and it
                # lands before the entry copies the rows.  Its failure costs the
                # pattern nothing: the fit is finished, so a modulus it did not
                # reach keeps no interval and the finding says none was
                # computed, as attach_stationary_intervals does per modulus
                try:
                    attach_stationary_intervals(best_ref, data, cancel=cancel)
                except Exception:   # noqa: BLE001 - the package's own extra
                    pass
                # a stop it read ends the walk here, as a cancel on a later
                # rung does: the pattern is kept, and none starts after it
                cancelled = cancel is not None and bool(cancel)
            entry = _entry_from_result(k, names[k], xs[k], best)
            # WP-1329: the moment arm, per pattern, from the fit that produced
            # the values — the one place the compiled model and the fitted
            # state are both in hand.  Empty and free on a non-magnetic chain.
            entry.magnetic = _moment_evidence(best_ref, best)
            # WP-1811: each body's orientation from the same kept fit; the
            # chain's sign, reference and turn are set once it is complete
            entry.bodies = _body_orientations(best_ref, best)
            # every rung that returned is charged to the pattern, not only the
            # one kept; a rung that raised reports no count to charge
            entry.n_iterations = iterations
            entry.rung = best_rung
            entry.rungs_tried = list(tried)
            entry.rungs_raised = dict(raised)
            entry.seeded_from = previous_index if warm else None
            # every path now in the series numbering, so a pattern whose
            # ``prepare`` added or removed a phase, an atom or a body joins each
            # trajectory by name (WP-1991)
            moves = self._numbering.moves(best_ref.structure)
            _into_series_numbering(entry, moves)
            entry.floored = [renumber_path(p, moves) or p for p in best_ref._floored]
            refined[k] = _refined_increments(best_ref, best, entry)
            entry.held_values = _held_values(best_ref, moves)
            entry.ties_and_restraints_dropped = [*best_ref._dropped,
                                                 *best_ref._ties_not_applied()]
            entry.held_shift_over_esd = _held_shift_over_esd(best_ref, data, moves)
            if len(tried) > 1:
                entry.rwp_warm = rwp_of.get(tried[0])
                # only the *cold* rung breaks the chain — a staged refit from
                # the warm state still started at the neighbour's answer
                entry.reseeded = best_rung == "cold"
            # the kept attempt's Rwp over the accepted median it would have
            # been fenced against, a record with no threshold (WP-2003, C1)
            entry.rwp_over_median = _rwp_over_median(best, accepted_rwp)
            entry.warm_gof_over_seed = gof_ratio
            # asked of the result, whose rows are its own model's; the entry
            # keeps the answer, so a reloaded series steps over the same ones
            entry.carried = not _passed_over(best)

            entries[k] = entry
            results[k] = best
            trees[k] = best_ref.history
            models[k] = _Source(best_ref.fitted_structure, best_ref.fitted_instrument,
                                getattr(best_ref, "_from_declared", (None, None))[1],
                                getattr(best_ref, "_entries_from_declared",
                                        HookedEntries()))
            # Quarantine (WP-1051): a fit still rejected after its last rung is
            # reported — the pattern was measured — but it is neither a
            # starting point nor a scale, so the chain steps over it.  Its
            # successor warm-starts from the last accepted pattern and the
            # median that decides every later trigger never sees it.
            # "Rejected" is the ladder's own test (_rejected): diverged, or
            # carrying an error-level diagnostic, whose values the package
            # says not to read for any purpose, a warm start included
            # (WP-2003, C2 q5, ruled 2026-10-26).  A fit no better than the
            # background alone is stepped over too and called no failure
            # (_passed_over, WP-2005).
            # Never an Rwp high against the chain's median: Rwp cannot tell a
            # blank frame from a lasting change, and quarantine is the wrong
            # answer for the second (WP-1469).  Measured on a 24-pattern ramp whose counts
            # fall 4× at pattern 6, the model right: quarantining the patterns
            # over a 1.25× median fence kept the median from following the
            # drop, and every later pattern climbed the ladder (+55 %
            # iterations); an unmodelled phase from pattern 6, +107 %.  So a
            # caller's ``reseed_factor`` decides an escalation and never what
            # the chain carries.
            if entry.carried:
                # WP-1329's hold along the series: a modulus this pattern did
                # not support is reseeded to its floor before it becomes the
                # next pattern's starting point.  ``models[k]`` — what the
                # caller reads back as ``fitted_structures()`` — keeps the
                # fitted value; only the *carry source* is floored, and on a
                # chain with no unsupported moment it is the same object.
                # the floor is applied to this pattern's own model, so it reads
                # the moment rows in that model's numbering (WP-1991)
                own = entry.pattern_paths or {}
                # a pattern kept from the cold rung began at the declared
                # model, and the last pattern that saw the phase is nearer
                fitted = models[k][0]
                last = previous if best_rung == "cold" and previous else None
                onto = _onto(last, best_ref._from_declared[0]) if last else None
                carried, put_back = _unseen_as_handed_in(
                    fitted, last[0] if last else best_ref._handed_in, best.diagnostics,
                    onto)
                numbers = {ip: _number_in(last[0], fitted, ip, onto)
                           for ip in put_back} if last else {}
                # a phase this pattern's hook renamed was seen under its old name
                seen_as = {fitted.phases[ip].name: seen_phases[was]
                           for ip, io in numbers.items()
                           if (was := last[0].phases[io].name) in seen_phases}
                if not cancelled and position + 1 < n:
                    # a narrow ``carry`` hands on neither, so nothing is said
                    entry.diagnostics = _say_next_start(
                        entry.diagnostics, carried, self.structure,
                        {ip for ip in put_back if all(
                            _carried(renumber_entry(p, moves), self.carry)
                            for p in (f"phases.{ip}.cell.a", f"phases.{ip}.scale"))},
                        seen_phases | seen_as)
                unseen = _unseen_phases(best.diagnostics)
                seen_phases.update({p.name: (names[k], p.cell.a.value)
                                    for ip, p in enumerate(fitted.phases)
                                    if ip not in unseen})
                carried, pending_floor = _floor_unsupported_moments(
                    carried,
                    [r.model_copy(update={"path": own.get(r.path, r.path)})
                     for r in entry.magnetic])
                previous = models[k]._replace(
                    structure=carried, declared=_declared_as_put_back(
                        models[k], last, numbers) if last else models[k].declared)
                previous_split = getattr(best_ref, "_answer_split", None)
                # the register, never ``StageResult.tied``: a kept Le Bail
                # pass after the first found the tie standing and records none
                axial_tie = best_ref._ties.get(AXIAL_PATHS[1])
                previous_axial_tied = (
                    axial_tie is not None and axial_tie.const == 0.0
                    and list(axial_tie.terms) == [(AXIAL_PATHS[0], 1.0)])
                previous_index = k
                previous_gof = (entry.statistics.gof
                                if entry.statistics is not None else None)
                previous_hkl = _extract_reflections(best_ref._model)
                previous_vars = {name: prm.value
                                 for name, prm in best_ref._variables.items()}
                hold_source, hold_vars = previous, dict(previous_vars)
                previous_tag = (entry.tree_id, entry.node_id)
                if entry.statistics is not None:
                    accepted_rwp.append(entry.statistics.rwp)
                # The sample the first-rung bound is derived from, taken where
                # the quarantine is: a pattern the chain steps over is not
                # evidence about what a working rung costs either (WP-1127).
                # "Worked" is convergence, not survival — a first rung kept at
                # the *plan's* own cap reports "max_iter", and letting it in at
                # full budget would raise the bound to twice the cap and switch
                # the whole thing off from then on.  Read off every stage, as
                # the truncation is (_cut_by_bound): a warm stage at its cap
                # under a converged closing stage reads "converged" (WP-2003 C3).
                # The sample is the rung's dearest stage, the quantity the cap
                # bounds (_first_rung_budget).
                if (warm and len(tried) == 1 and rung_peak
                        and not best_truncated and best.status == "converged"
                        and all(s.status == "converged" for s in best.stages)):
                    accepted_first.append(rung_peak[0])
            record = runs.recorder_of(stream) if publish else None
            if record is not None:
                record.write_series("member", k, entry, best, data,
                                    **self._numbering.stamp())
            if on_result is not None:
                on_result(k, best)
            if cancelled:
                stopped_at = k
                break

        if (publish and not entries and failures and stopped_at is None
                and chain_raise is not None):
            # A series that measured nothing has no answer to return: the
            # empty SeriesResult a policy would hand back reads as a short
            # series, and "a failure raises" is the contract (ON_ERROR_POLICIES).
            self.results_, self.trees_ = [], []
            self._structures, self._instruments = {}, {}
            self.failures_ = [failures[i] for i in sorted(failures)]
            chain_raise.series_results = self.results_
            chain_raise.series_failures = self.failures_
            raise chain_raise

        keys = sorted(entries)
        return ([entries[k] for k in keys], [results[k] for k in keys],
                [trees[k] for k in keys], [models[k] for k in keys],
                [failures[k] for k in sorted(failures)], refined, stopped_at)

    def _fit_one(self, data: PatternData, label: str,
                 previous: tuple[Structure, Instrument] | None,
                 previous_hkl: list[ReflectionState],
                 plan: RefinementPlan, mode: Mode, two_theta_limits,
                 position: int, previous_tag: tuple[str | None, str | None],
                 prepare, constrain, index: int, history_suffix: str = "", *,
                 previous_vars: dict[str, float] | None = None,
                 stream: EventStream | None = None,
                 stamp: dict | None = None, cancel=None,
                 hold_source: tuple[Structure, Instrument] | None = None,
                 hold_vars: dict[str, float] | None = None,
                 previous_axial_tied: bool = False,
                 previous_split: Mapping[str, tuple] | None = None,
                 floored: Sequence[str] = ()):
        """One pattern: warm the models from ``previous``, then run ``plan``.

        ``previous_axial_tied`` says the fit ``previous`` came from ended with
        H/L tied to S/L (``Stage.tie_axial_ratios``), so the H/L it hands over is
        that fit's S/L and declares no slit height.

        ``previous_split`` is that fit's site counts (:func:`_counts_carried`).

        ``floored`` names the moduli of ``previous`` that
        :func:`_floor_unsupported_moments` put at the floor, in its numbering.

        ``hold_source`` and ``hold_vars`` are where a cold fit's held paths
        read their values (:func:`_keep_held_values`); ``None`` leaves each
        hold at the value the models brought.
        """
        structure = self.structure.model_copy(deep=True)
        instrument = self.instrument.model_copy(deep=True)
        dropped: list[str] = []
        displaced: list[str] = []
        opened: dict[str, tuple[float, float]] = {}
        # the declared paths in this pattern's structure and back, past ``prepare``
        hooked = unhooked = None
        entries = HookedEntries()
        if previous is not None:
            displaced = _carry_into(structure, instrument, previous, self.carry,
                                    opened)
            keep_landed_tensors(structure)
            carry_body_sites(previous[0], structure, _HELD_TOL,
                             getattr(previous, "declared", None))
        if prepare is not None:
            # the images are judged against the warm start, so a site the
            # previous fit landed on a mirror is not blamed on the hook
            warm = structure.model_copy(deep=True)
            handed = handed_over(structure)
            warm_instrument = instrument.model_copy(deep=True)
            lists = instrument_lists(instrument)
            prepare(index, data, structure, instrument)
            _refuse_duplicate_names(
                structure, f"pattern {index} ({label!r}), after prepare")
            hooked, unhooked = value_moves(warm, structure, handed)
            # the hook edits a copy of the declared structure, whose restraints
            # still name its atoms as declared (WP-2140), at the warm values, so
            # it is compared with those: an atom it renamed is otherwise
            # unchanged.  The message names
            # no pattern, so a hook that does this to every pattern warns once
            # and then the checks a list changed in place skipped, as
            # ``Refinement.edit`` runs them, so a broken hook is named here
            carry_displacement_fix(warm, structure, hooked)
            named, told = (entry_moves(warm, structure, warm_instrument, instrument,
                                       handed=lists, through=at) for at in (None, hooked))
            entries = HookedEntries(named, told=told).then(
                lists, instrument_lists(instrument), replaced=True)
            try:
                unplaced = unplaced_items(warm, structure) if self._told_ties else {}
                # its atoms and phases alone: ``entries`` reads the bodies
                atoms = atom_moves(warm, structure, placed=False, through=hooked)
                for path, spec in self._told_ties.items():
                    refuse_unplaced(unplaced, [path, *spec.sources],
                                    f"the tie {path} = {spec.describe()}")
                    entries.told.refuse(
                        [renumber_path(p, atoms) or "" for p in (path, *spec.sources)],
                        "untie it on the Refinement the series starts from")
                structure, dropped, followed = carry_restraints(
                    warm, structure, entries.named)
                structure._check_atom_references()
                moved = restraint_images_moved(warm, structure)
                if moved:
                    raise ValueError(restraint_images_moved_message(moved))
            except ValueError as exc:
                raise ValueError(
                    f"pattern {index} ({label!r}), after prepare: {exc}") from None
            if dropped:
                warnings.warn("after prepare: " + restraints_dropped_message(dropped),
                              UserWarning, stacklevel=2)
            if followed:
                warnings.warn("after prepare: " + constraints_followed_message(followed),
                              UserWarning, stacklevel=2)
        with _refined_state():
            ref = Refinement(structure, instrument, backend=self._backend,
                             solver=self._solver,
                             history=self._history_spec(label + history_suffix))
        ref._from_declared = (hooked, unhooked)
        ref._entries_from_declared = entries
        ref._dropped = list(dropped)
        if previous is not None and previous_split:
            ref._answer_split = _counts_carried(previous_split, previous[0], ref.structure,
                                                _onto(previous, hooked))
            ref._sites_began = _counts_began(ref, self.structure, hooked)
        ref._bodies_began = _bodies_began(ref, self.structure, hooked)
        # in the atom numbering ``ref`` was built with, as its table reads it
        moves = numbering_moves(self.structure, ref.structure, placed=False, through=hooked)
        paths = {**moves.atoms, **body_moves(self.structure, ref.structure, hooked)}
        ref._opened_limits = {new: lim for p, lim in opened.items()
                              if (new := renumber_path(p, paths)) is not None}
        # A tie never crosses a pattern, and this pattern's own stage makes it
        # again.  Told apart from a height the caller declares, which
        # ``prepare`` may just have done, by where the value came from (WP-2012)
        if previous is not None and previous_axial_tied:
            carried = previous[1].geometry.axial_hl.value
            if instrument.geometry.axial_hl.value == carried:
                ref._carried_axial_hl = carried
        # A rung is a bet the ladder may discard, and a verify refit is read
        # for one value: neither pays a moment modulus's profile
        # interval, 22-36 refits each.  The chain attaches it once, to the attempt
        # it keeps (WP-2003, X10).
        ref._auto_intervals = False
        # The wavelength is a property of the beamline, declared once for the
        # whole series — but ``_carry_into`` warm-starts pattern n from pattern
        # n-1's *refined* λ, so the ``Refinement`` just built would snapshot that
        # refined value as its declared reference and its WAVELENGTH_CALIBRATION
        # would report the pattern-to-pattern drift (~0 ppm) instead of the
        # cumulative move from what the beamline actually stated.  The carried
        # value stays the warm start (no fit number moves); only the diagnostic's
        # reference is threaded from the series root, exactly as ``branch()``
        # inherits the root declaration rather than re-declaring a refined λ
        # (WP-1134).  Guarded on the line count so a ``prepare`` hook that swaps
        # the anode (a genuine per-pattern re-declaration) keeps its own snapshot.
        root_declared = _declared_wavelengths(self.instrument)
        if len(root_declared) == len(ref._declared_wavelengths):
            ref._declared_wavelengths = list(root_declared)
        # a Pawley phase beside Rietveld ones carries its intensities too
        # (WP-2321); ``previous_hkl`` holds only structure-free phases
        if previous_hkl and self.carry_hkl_intensities:
            # Le Bail/Pawley per-hkl intensities are path-dependent state that
            # lives *outside* θ, so `_carry_into` cannot reach them — and a flat
            # re-seed would throw away everything the previous pattern learned,
            # which for an extraction is most of what there is to learn.  This
            # is the same channel a checkout uses to restore a node's
            # ReflectionState, matched by hkl at the first stage's compile.
            ref._pending_reflections = _on_their_phases(
                previous_hkl, _phases_onto(previous, ref.structure, hooked), ref.structure)
        if constrain is not None:
            # ``displaced`` reads the declared numbering and ``ref`` the built
            # one, which the warm start's merge (or a site leaving its
            # position) renumbered; read before the hook, whose ties follow
            # the build
            displaced = _displaced_as_built(displaced, moves, paths)
            if hooked is not None:
                built = ref.structure.model_copy(deep=True)
                handed = handed_over(ref.structure)
            lists = instrument_lists(ref.instrument)
            _constrain_in_declared_numbering(ref, self.structure, constrain, index, hooked)
            # this hook may edit the instrument too
            ref._entries_from_declared = entries.then(lists, instrument_lists(ref.instrument))
            if hooked is not None:
                # this hook may edit the structure too
                there, back = value_moves(built, ref.structure, handed)
                hooked = {p: None if q is None else renumber_path(q, there)
                          for p, q in hooked.items()}
                unhooked = {p: None if q is None else unhooked.get(q)
                            for p, q in back.items()}
                ref._from_declared = (hooked, unhooked)
            if previous is not None:
                _reanchor_carried(ref, displaced, previous, previous_vars or {}, hooked)
            if hold_source is not None or hold_vars:
                _keep_held_values(ref, hold_source, hold_vars or {},
                                  (self.structure, self.instrument), self.carry, hooked)
        _carry_variables(ref, previous_vars or {}, self.carry)
        # what a phase this pattern cannot see hands on (_unseen_as_handed_in)
        ref._handed_in = ref.structure.model_copy(deep=True)
        # a cold fit has no ``previous`` and starts nothing at the floor
        ref._floored = (_started_at_floor(ref, previous, floored, hooked)
                        if previous is not None else [])
        if isinstance(plan, _FlagPlan):
            # outside the guard below: a setting nobody made is the caller's
            # to answer, never a rung that lost
            try:
                plan = plan.build(ref, mode)
            except ValueError as exc:
                raise ValueError(f"pattern {index} ({label!r}): {exc}") from None
        try:
            result = ref.fit(data, mode=mode, plan=plan,
                             two_theta_limits=two_theta_limits,
                             events=(None if stream is None
                                     else _SeriesStream(stream, **(stamp or {}))),
                             # the series is the run, recorded on ``stream`` or
                             # declined for it; a pattern never records its own
                             telemetry=False,
                             cancel=cancel)
        except RefinementCancelled:
            raise
        except Exception as exc:
            # the fit is the rung; everything above this line is the caller's
            # and propagates as itself (see _PatternRaised)
            raise _PatternRaised(exc) from exc
        _link_history(ref, position, label, previous_tag)
        return ref, result

    def _verify_steps(self, steps: list[SeriesStep], patterns,
                      names, mode, base_plan, two_theta_limits,
                      prepare, constrain, *,
                      stream: EventStream | None = None,
                      cancel=None,
                      fitted: dict[int, tuple[Structure, Instrument]] | None = None,
                      fitted_vars: dict[int, dict[str, float]] | None = None,
                      ) -> None:
        """Refit each given step's two patterns cold, and record the ratio.

        ``steps`` are every row of the first ``verify_steps`` pattern pairs
        of ``SeriesResult.steps`` (:func:`_rows_of_first_pairs`; WP-2003, and
        until then the pairs ``SEQUENTIAL_DISCONTINUITY`` flagged), and each
        gets its
        :attr:`~rietx.schemas.sequential.SeriesStep.cold_ratio` written in
        place.  The measurement the ramp agent ran by hand: a step that
        survives two *independent* fits is in the specimen, and one that does
        not was made by the chain.  Both fits go through :meth:`_fit_one` with
        no ``previous``, which is exactly the ``"cold"`` rung — the same plan
        from the same initial models — so the comparison is against a fit the
        runner already knows how to produce rather than a special one written
        here.

        Each pattern is refitted **once** however many of the given steps
        touch it, and ``cold_ratio`` is left ``None`` when a cold fit raised or
        does not determine the path (a held phase, a stage that returned
        nothing for it), or the chain's step is exactly 0 or under the noise
        floor (``size_esd == 0.0``, which a pair's rows can carry beside its
        large step): a ratio needs both ends, an absent one is not a zero, and
        a rounding-level step divided into a cold one is a number about the
        rounding.

        ``prepare`` and ``constrain`` are threaded through for the same reason
        the plan and the models are: a cold refit that dropped the caller's own
        constraints would be a different model, and the ratio it reports
        compares the step against a fit nobody asked for.

        ``cancel`` is the chain's own token, threaded through because these are
        ordinary fits and up to ``2k`` of them: a caller who can stop the walk
        must be able to stop the check.  A cancel here leaves every row it had
        not reached at ``cold_ratio=None``, so a stopped check reports nothing
        about a step rather than a half-measured something.

        ``fitted`` is each pattern's fitted models by series index: a path the
        hook holds is held at the value the chain held it at on that pattern
        (:func:`_keep_held_values`, WP-2081), since a refit holding the
        caller's value instead would be a different model too.  ``fitted_vars``
        is the same for a held named variable, by bare name, which the models
        cannot carry.
        """
        cold: dict[int, RefinementResult | _PatternRaised] = {}
        result_structures: dict[int, Structure | None] = {}
        series_paths: dict[int, dict[str, float]] = {}

        def refit(k: int) -> RefinementResult:
            if k not in cold:
                try:
                    _ref, cold[k] = self._fit_one(
                        patterns[k], names[k], None, [], base_plan, mode,
                        two_theta_limits, k, (None, None), prepare, constrain,
                        k, ".verify", stream=stream, cancel=cancel,
                        stamp={"series_index": k, "series_label": names[k],
                               "series_n": len(patterns),
                               "series_pass": "verify"},
                        hold_source=(fitted or {}).get(k),
                        hold_vars=(fitted_vars or {}).get(k))
                    # a stand-in fit (a test's) may hand back no ``Refinement``
                    result_structures[k] = getattr(_ref, "structure", None)
                except _PatternRaised as exc:
                    cold[k] = exc      # once per pattern, like a result
            if isinstance(cold[k], _PatternRaised):
                raise cold[k]
            return cold[k]

        def value(k: int, path: str) -> float | None:
            # the refit's paths read its own model's numbering, the step's the
            # series' (WP-1991)
            result = refit(k)
            if k not in series_paths:
                built = result_structures[k]
                moves = {} if built is None else self._numbering.moves(built)
                series_paths[k] = {renumber_entry(q.path, moves): q.value
                                   for q in result.parameters}
            return series_paths[k].get(path)

        _, angles, dihedrals = self._numbering.paths(self.instrument)
        for s in steps:
            if cancel is not None and bool(cancel):
                return
            # the row's own pair, by SeriesEntry.index — the position in
            # ``patterns`` — rather than looked up again from its labels
            (a, b), path = s.indices, s.path
            try:
                va = value(a, path)
                vb = value(b, path)
            except RefinementCancelled:
                return
            except _PatternRaised:
                # A check the caller asked for is not worth the finished
                # series it is checking (WP-1333): the step stays unmeasured.
                continue
            if va is None or vb is None or not s.step or s.size_esd == 0.0:
                continue
            # signed, both sides: a cold pair stepping as far the *other* way
            # is not a reproduction, and two magnitudes divided would call it
            # one (see SeriesStep.step)
            cold_step = vb - va
            if path in angles:
                # measured as the chain's step was measured (#604)
                cold_step = float(_angle_difference(cold_step))
            elif path in dihedrals:
                cold_step = float(_angle_difference(cold_step, 360.0))
            s.cold_ratio = cold_step / s.step

    def _declared(self, declare: Declaration, constrain):
        """The ``constrain`` hook that honours ``declare`` on every pattern (WP-2300).

        Series rule 2: a series accepts the per-pattern and held kinds only,
        so a shared or parametric declaration raises here, before any fit,
        naming the joint call.  A series never stands in for a shared value by
        holding one pattern's.  The globs are checked once against the
        series' own models (:func:`~rietx.refine._check_declaration`).

        ``per_pattern`` is what a series does to every parameter, so it adds
        nothing to the hook.  ``held`` becomes a hold on each pattern's
        :class:`~rietx.refine.Refinement`, declared after the caller's own
        hook so a variable that hook adds can be held.  A hold is what
        :func:`_keep_held_values` keeps on the cold rung and a
        ``verify_steps`` refit, and what :attr:`SeriesEntry.held_values`
        records, so the declaration inherits WP-2081's rule 6 behaviour.
        """
        if not isinstance(declare, Declaration):
            raise _not_a_declaration(declare, "rx.Declaration(held=[...])")
        for field, what in (("shared", "a value shared by every pattern"),
                            ("parametric", "a value computed from an equation")):
            if getattr(declare, field):
                raise ValueError(
                    f"refine_sequential cannot honour Declaration.{field}: a "
                    "series fits each pattern alone, and "
                    f"{what} needs one least-squares problem over all of them. "
                    "Fit it with rietx.refine_joint, which takes the same "
                    "Declaration")
        # the numbering every pattern's hook runs in (``_constrain_in_declared_numbering``)
        known = {e.path for e in ParameterTable(merge_site_twins(self.structure),
                                                self.instrument).entries}
        _atom_paths.refuse_numbered(
            [*declare.per_pattern, *declare.held], self.structure.phases)
        _check_declaration(declare, known, self.instrument, "refine_sequential",
                           stacklevel=4)
        # a glob the check warned about would warn again on every pattern
        held = [g for g in declare.held
                if is_variable_path(g) or any(fnmatch.fnmatchcase(p, g) for p in known)]
        if not held:
            return constrain

        def declared(index: int, ref: Refinement) -> None:
            if constrain is not None:
                constrain(index, ref)
            ref.set_vary(held, False)

        return declared

    def _refuse_unusable_labels(self, names: Sequence[str]) -> None:
        """Refuse a label that cannot name its own history log, before any fit.

        The rule is the GUI's own for the same folder.  It is asked on every
        system, since the folder is copied between them: ``300 K: a`` is a file
        on a Mac, an empty file on Windows, and ``../a`` lands outside the folder
        on both.  The rung's logs are asked too, so ``a`` beside ``a.cold`` does
        not write two trees into one file.
        """
        if isinstance(self._history, bool):
            return
        fix = ("history= writes one log per pattern, named after its label. "
               "Pass labels= that can name files.")
        owner: dict[str, int] = {}
        for i, name in enumerate(names):
            if reason := why_not(name):
                raise ValueError(f"pattern {i}'s label {name!r} cannot name its "
                                 f"history log: {reason}. {fix}")
            for log in _log_names(name):
                j = owner.setdefault(log.casefold(), i)
                if j != i:
                    raise ValueError(
                        f"patterns {j} and {i} have the labels {names[j]!r} and "
                        f"{name!r}, and both could write the history log {log!r} "
                        f"(some systems ignore case in a file name). {fix}")

    def _refuse_a_reused_history(self, names: Sequence[str]) -> None:
        """Refuse a history directory holding a log this run could write.

        A log holds one tree (WP-2031), so a rerun into the same directory
        would meet its own earlier ``<label>.jsonl`` and raise at pattern 0.
        A rung's log (``<label>.cold.jsonl``) exists only where the earlier run
        escalated, so its raise would land mid-chain.  Asked once, before the
        first fit, over every name in :func:`_log_names`.  Exact names, never a ``<label>.`` prefix,
        which would refuse another series' ``run1.2.jsonl`` for a label
        ``run1``.
        """
        spec = self._history
        if isinstance(spec, bool):
            return
        directory = Path(spec)
        if not directory.is_dir():
            return
        candidates = {c for n in names for c in _log_names(n)}
        taken = sorted(c for c in candidates if holds_a_log(directory / c))
        if taken:
            shown = ", ".join(taken[:3]) + (f" and {len(taken) - 3} more"
                                             if len(taken) > 3 else "")
            raise FileExistsError(
                f"{directory} already holds history logs this series would write "
                f"({shown}), and a log holds one tree. Pass another directory, "
                "or move these logs away.")

    def _history_spec(self, label: str):
        """Per-pattern history target: a file under the given directory.

        The backward pass of ``direction="both"`` writes to ``<label>.backward``
        so a verification chain never appends its nodes to the reported chain's
        log — the JSONL format is append-only by design, and two headers in one
        file would make the reload ambiguous.

        **Every escalation rung takes a suffix for the same reason**
        (``<label>.warm_staged``, ``<label>.cold``), which before WP-1051 the
        cold restart did not: it reused the warm fit's label, so a reseeded
        pattern wrote two headers and two trees' nodes into one file and
        reloaded as an interleaving of both.  The rungs are separate fits of the
        same data — same ``tree_id``, since that is the data fingerprint — and
        keeping them apart is what lets the kept one be reloaded on its own.
        """
        spec = self._history
        if isinstance(spec, bool):
            return spec
        directory = Path(spec)
        directory.mkdir(parents=True, exist_ok=True)
        return directory / f"{label}.jsonl"

    # ------------------------------------------------------------------
    @property
    def fitted_structures(self) -> dict[int, Structure]:
        """Each pattern's refined structure, keyed by its series index.

        The chain whose entries are :attr:`result_`'s (``SeriesEntry.index``
        is the key), so ``fitted_structures[e.index]`` is entry ``e``'s
        model.  A pattern with no entry (it raised on every rung) has no key,
        rather than shifting every later pattern down one place, which a list
        did (WP-1811).  In series order; the backward chain of
        ``direction="both"`` is :attr:`backward_fitted_structures`.
        """
        return self._structures

    @property
    def fitted_instruments(self) -> dict[int, Instrument]:
        """Each pattern's refined instrument, keyed by its series index, as
        :attr:`fitted_structures` is."""
        return self._instruments

    @property
    def backward_fitted_structures(self) -> dict[int, Structure] | None:
        """The backward chain's refined structures under ``direction="both"``,
        keyed by series index, the entries of ``result_.backward``
        (WP-1811); ``None`` where no backward chain ran."""
        return self._back_structures

    @property
    def backward_fitted_instruments(self) -> dict[int, Instrument] | None:
        """The backward chain's refined instruments, as
        :attr:`backward_fitted_structures`."""
        return self._back_instruments


def _log_names(label: str) -> list[str]:
    """Every log a pattern may write: a pass's suffix, then a rung's."""
    return [f"{label}{p}{r}.jsonl" for p in ("", ".backward", ".verify")
            for r in ("", *(f".{r}" for r in RUNGS))]


def _link_history(ref: Refinement, position: int, label: str,
                  previous_tag: tuple[str | None, str | None]) -> None:
    """Record the chain on the tree's root node.

    A history tree is pinned to one pattern by its data fingerprint, so a
    series cannot be one tree and the link cannot be a parent edge.  It goes in
    ``Annotation.notes``, which is append-only and free-form, and it is what
    makes a saved series navigable: given any pattern's log, the note names the
    node its starting values came from.
    """
    tree = ref.history
    if tree is None or tree.root is None:
        return
    notes = {"series_position": str(position), "series_label": label}
    if previous_tag[0] is not None:
        notes["series_warm_start_tree"] = previous_tag[0]
    if previous_tag[1] is not None:
        notes["series_warm_start_node"] = previous_tag[1]
    tree.annotate(tree.root.id, notes=notes)


def _same_objective(a: RefinementResult, b: RefinementResult) -> bool:
    """Did two attempts' last stages minimise one objective, row for row?

    The full cost S is the data rows plus the background-penalty,
    Pawley-restraint and soft-restraint rows (``model/rows.py``), and it ranks
    two attempts only where those rows and their weights are the same.  σ is
    the data rows' weighting and is fixed at compile, widened by a measured
    background's own scale (WP-1309), so two σ arrays that differ are two
    objectives.  A soft restraint's rows carry the stage's c_w, and the
    collapsed warm rung runs at 1.0 whatever the plan's last stage declares.
    A Pawley block's restraint rows are counted on the overlaps at compile,
    which the result does not record, so a Pawley pair is never compared on S.

    A last stage that outgrew its frozen windows (``STAGE_WINDOWS_STALE``)
    minimised the cost of a curve cut short, and the result publishes the whole
    curve.  On a cell-cycling series such a rung had the lowest S of three and
    a published Rwp of 3.21 against 0.14, and the ladder kept it.  A last stage
    that put a cell back (``StageResult.cell_reset``) may have solved with the
    cell that left, and publishes the one put back: S 33 948 for a curve of
    52 555 on the same series, Rwp 0.168 kept over 0.141.
    """
    if not (a.stages and b.stages and a.sigma and b.sigma):
        return False
    if any(d.code == "STAGE_WINDOWS_STALE" for r in (a, b) for d in r.diagnostics):
        return False
    if a.stages[-1].cell_reset or b.stages[-1].cell_reset:
        return False
    if a.mode == "pawley" or a.mode != b.mode or a.sigma != b.sigma:
        return False
    # a Pawley phase beside Rietveld ones carries the block too (WP-2321)
    if any(r.qpa is not None and r.qpa.structure_free_phases for r in (a, b)):
        return False
    ra, rb = a.restraints, b.restraints
    if (ra is None) != (rb is None):
        return False
    return ra is None or (ra.n_restraints, ra.weight_scale) == (
        rb.n_restraints, rb.weight_scale)


def _data_chi2(result: RefinementResult, data: PatternData) -> float | None:
    """The data rows' χ² of ``result`` under ``data``'s own σ, or ``None``.

    ``data.sig()`` is the σ before compile widens it by a measured
    background's counting statistics (WP-1309), so it is one array for every
    rung of a pattern.  The result's channels are looked up in the pattern by
    2θ, which compile copies exactly; ``None`` where they cannot be.
    """
    rt = np.asarray(result.two_theta, dtype=np.float64)
    if not rt.size or len(result.y_obs) != rt.size or len(result.y_calc) != rt.size:
        return None
    tt = data.tt()
    idx = np.searchsorted(tt, rt)
    if idx.max() >= tt.size or not np.array_equal(tt[idx], rt):
        return None
    resid = (np.asarray(result.y_obs) - np.asarray(result.y_calc)) / data.sig()[idx]
    return float(resid @ resid)


def _standing(fit: RefinementResult) -> int:
    """0 for a fit the chain carries on, 1 for one it steps over with nothing
    wrong in it (no better than the background alone), 2 for a rejected one."""
    return 2 if _rejected(fit) else int(_passed_over(fit))


def _better(a: RefinementResult, b: RefinementResult,
            data: PatternData | None = None) -> bool:
    """Is ``a`` the fit to keep?  Not rejected first, then the full cost.

    :func:`_standing` is the first question.  Between two attempts neither of
    which is rejected, one that fits better than the background alone beats
    one that does not (WP-2005), so a rung that found the phase is never lost
    to one that did not.

    *Rejected* is :func:`~rietx.schemas.sequential._rejected`, the test the
    quarantine applies to the kept attempt (WP-2003, C2 q5): ranked by
    ``"diverged"`` alone, an attempt under an ``error``-level code with the
    lower Rwp beat a clean later rung, and the pattern was quarantined with
    a usable fit discarded.

    Between two attempts in the same state the lower full least-squares cost
    S wins, the last stage's ``StageResult.cost_final`` (WP-2003, C2 q3).  S
    is what the solver minimised, and Rwp sees the data rows alone, so of two
    minima of one objective the lower S is the better fit by that
    objective's definition.  Where the two did not minimise one objective
    (:func:`_same_objective`) S compares nothing, and Rwp decides while the
    two σ agree.  Where they differ, Rwp would compare two weightings, so the
    data rows' χ² under the pattern's own σ decides (:func:`_data_chi2`;
    settled by Claude 2026-11-21 under the root CLAUDE.md rule that a column
    of Rwp across σ ranks nothing until one σ is chosen for all of it).  A
    ``max_iter`` attempt ties a ``converged`` one: the status can mean the
    closing stage's last iterations at a good answer.
    """
    if _standing(a) != _standing(b):
        return _standing(a) < _standing(b)
    if _same_objective(a, b):
        return a.stages[-1].cost_final < b.stages[-1].cost_final
    if data is not None and a.sigma != b.sigma:
        ca, cb = _data_chi2(a, data), _data_chi2(b, data)
        if ca is not None and cb is not None:
            return ca < cb
    return a.statistics.rwp < b.statistics.rwp


def _prefer(result: RefinementResult, truncated: bool,
            best: RefinementResult | None, best_truncated: bool,
            data: PatternData | None = None) -> bool:
    """Is ``result`` the attempt to keep, given which of the two was cut short?

    :func:`_better` ranks a rejected fit below an accepted one and then goes on
    the full cost, and that is the whole rule while every attempt spent what its own plan
    allowed.  A first rung the WP-1127 bound truncated did not: a stage of it
    ended ``"max_iter"`` because *this ladder* stopped it early
    (:func:`_cut_by_bound`, whatever the closing stage reported), so at equal Rwp
    keeping it over a rung that ran to completion would let the bound pick the
    answer — the one route by which a bound could reach one.  Measured: with a
    truncated rung and its rescue at the same Rwp, ``_better`` alone keeps the
    truncated one and the entry comes back ``"max_iter"``.

    So a truncated attempt loses to any untruncated one outright, and
    :func:`_better` decides only between two attempts in the same state.  A
    first rung that hit the *plan's* own budget is untouched by this and is
    still kept if nothing beats it, which is what the ladder has always done.

    A rejected attempt is asked about first (WP-2003, C2 q2, ruled by the
    maintainer 2026-11-03): a truncated fit with a finite answer beats a
    diverged one that ran to completion.  Asked the other way round, a
    forced escalation kept a diverged ``warm_staged`` rung over a truncated
    first rung, and the pattern was quarantined with a usable fit discarded.
    """
    if best is None:
        return True
    if _standing(result) != _standing(best):
        return _standing(result) < _standing(best)
    if truncated != best_truncated:
        return best_truncated
    return _better(result, best, data)


def _rwp_over_median(result: RefinementResult,
                     accepted_rwp: list[float]) -> float | None:
    """``result``'s Rwp over the median Rwp of the accepted patterns, or ``None``.

    The record :attr:`SeriesEntry.rwp_over_median` carries (WP-2003, C1): a
    median rather than the previous value so one bad pattern cannot move the
    reference for its successors.  ``None`` until one pattern has been
    accepted, and where the median or the Rwp is not a positive number.
    """
    if not accepted_rwp or result.statistics is None:
        return None
    median = float(np.median(accepted_rwp))
    if not median > 0:
        return None
    return float(result.statistics.rwp) / median


def _gof_over_seed(result: RefinementResult | None,
                   seed_gof: float | None) -> float | None:
    """``result``'s GoF over ``seed_gof``, the GoF of the pattern its warm start
    came from, or ``None`` (WP-2080).

    The record :attr:`SeriesEntry.warm_gof_over_seed` carries, and no trigger.
    GoF, not Rwp: GoF divides the misfit by the pattern's own counting noise,
    so a seed at a different R\\ :sub:`exp` does not move the reference, which
    is how issue #1214's first rung sat under the Rwp fence at twice its seed's
    GoF.  The seed, not a median: the ratio is a fact about one warm start.
    ``None`` where there is no
    attempt, no seed, or either GoF is not a positive finite number.
    """
    if result is None or result.statistics is None or seed_gof is None:
        return None
    gof = float(result.statistics.gof)
    if not (np.isfinite(gof) and gof > 0 and np.isfinite(seed_gof)
            and seed_gof > 0):
        return None
    return gof / float(seed_gof)


def _reseed_needed(result: RefinementResult, accepted_rwp: list[float],
                   factor: float | None) -> bool:
    """Whether the ladder climbs past ``result``, the best attempt so far.

    One the chain would not carry on, always
    (:func:`~rietx.schemas.sequential._passed_over`: diverged, carrying an
    ``error``-level diagnostic, WP-2003 C2 q5, or no better than the
    background alone, WP-2005) — the one test asked of the kept attempt too,
    so an attempt the ladder would climb past is never one the chain then
    carries.  Past that
    only the caller's own Rwp fence, when ``factor`` is given (WP-2003, C1).
    A rung that raised escalates at its own site in
    :meth:`SequentialRefinement._chain`, having no result to test.
    """
    if _passed_over(result):
        return True
    if factor is None:
        return False
    ratio = _rwp_over_median(result, accepted_rwp)
    return ratio is not None and ratio > factor


def _reseed_diagnostics(entry: SeriesEntry) -> list[Diagnostic]:
    """A cold fit the chain carried on, whose start was not its neighbour's.

    Silent on a pattern the chain stepped over (``entry.carried``): nothing
    starts from it, so it breaks no trajectory.  On a blank frame which of two
    equal fits was kept turned on the last digit, and
    ``SEQUENTIAL_UNRECOVERED`` names a rejected one.
    """
    if not entry.reseeded or _passed_over(entry):
        return []
    warm = entry.rwp_warm
    now = entry.statistics.rwp if entry.statistics else float("nan")
    first = entry.rungs_tried[0] if entry.rungs_tried else ""
    # a warm rung that *raised* has no Rwp to quote, and the raise is the
    # better evidence anyway: it says what about the neighbour's state this
    # pattern could not use (WP-1333)
    how = (f"raised {entry.rungs_raised[first]}" if first in entry.rungs_raised
           else f"reached Rwp {warm:.4f} against {now:.4f} cold")
    return [Diagnostic(
        level="warning", code="SEQUENTIAL_RESEED",
        where=[_pattern_name(entry.index, entry.label)],
        message=(f"Pattern {entry.index} ({entry.label}) was refitted from the "
                 f"initial model, because warm-starting from its neighbour "
                 f"{how}."),
        suggestion=("Check whether the specimen or the model changed at this "
                    "point of the series."),
    )]


def _unrecovered_diagnostics(entry: SeriesEntry,
                             walk: Sequence[SeriesEntry] = ()) -> list[Diagnostic]:
    """A pattern no rung could rescue: quarantined, and said out loud (WP-1051).

    ``walk`` is the chain's entries in walk order.  The entry after this one
    is the successor the quarantine re-routed, and the message names where it
    started instead, read off its ``seeded_from`` (WP-2003).

    Derived from the entry rather than recorded when it happened, like every
    other fence here, so a :class:`SeriesResult` reloaded from JSON reports the
    same diagnostics as the run that produced it.  The condition is the
    quarantine's own, :func:`~rietx.schemas.sequential._rejected` of the kept
    attempt: "rejected after the last rung" and "rejected" are the same
    statement once the ladder has run, so there is no second flag to keep in
    agreement with it.  The message says which of the two facts held (diverged,
    or which ``error``-level codes the attempt carries, WP-2003 C2 q5) and
    whether that was every rung of the ladder or only the rungs this chain ran:
    the first pattern walked runs the cold rung alone, and ``reseed=False``
    declines the escalation.
    """
    if not _rejected(entry):
        return []
    tried = list(entry.rungs_tried) or [entry.rung]
    rungs = ", ".join(r for r in tried if r)
    after = ("after every rung of the ladder" if set(RUNGS) <= set(tried)
             else "after the only rung" + ("s" if len(tried) > 1 else "")
             + " the chain tried")
    return [Diagnostic(
        level="warning", code="SEQUENTIAL_UNRECOVERED",
        where=[_pattern_name(entry.index, entry.label)],
        message=(f"Pattern {entry.index} ({entry.label}) was still rejected "
                 f"{after} ({rungs}): the attempt kept, the {entry.rung} rung, "
                 f"{_rejection(entry)}. It seeded no successor and its Rwp was "
                 f"left out of the series median.{_rerouted(entry, walk)}"),
        suggestion="Fit this pattern on its own to find out why.",
    )]


def _rejection(entry: SeriesEntry) -> str:
    """Why :func:`~rietx.schemas.sequential._rejected` holds for ``entry``, as
    a clause: the divergence, or the ``error``-level codes the kept attempt
    carries beside the status it ended on (WP-2003, C2 q5)."""
    codes = list(dict.fromkeys(d.code for d in entry.diagnostics
                               if d.level == "error"))
    if entry.status == "diverged":
        return ("diverged" if not codes else
                f"diverged and carries {', '.join(codes)} at level error")
    word = "converged" if entry.status == "converged" else "ended max_iter"
    return (f"{word} but carries {', '.join(codes)} at level error, whose "
            "values are not to be read for any purpose")


def _rerouted(entry: SeriesEntry, walk: Sequence[SeriesEntry]) -> str:
    """Where the successor of quarantined ``entry`` started instead, or ''.

    ``walk`` is in walk order, so the next entry is the next walked; it is
    the successor only when its series index is one step on, since a pattern
    that failed on every rung in between has no entry, and *it* was the
    pattern the quarantine re-routed.
    """
    at = next((i for i, e in enumerate(walk) if e is entry), None)
    if at is None or at + 1 >= len(walk):
        return ""
    nxt = walk[at + 1]
    if abs(nxt.index - entry.index) != 1:
        return ""
    if nxt.seeded_from is None:
        return f" Pattern {nxt.index} ({nxt.label}) started cold instead."
    source = next((e for e in walk if e.index == nxt.seeded_from), None)
    label = f" ({source.label})" if source is not None else ""
    return (f" Pattern {nxt.index} ({nxt.label}) warm-started from pattern "
            f"{nxt.seeded_from}{label} instead.")


def _unreached(names: list[str], entries: list[SeriesEntry],
               failures: list[SeriesFailure]) -> list[int]:
    """The patterns a cancelled chain left with neither a fit nor a failure.

    A failed pattern was reached: ``SERIES_PATTERN_FAILED`` is its row.
    """
    reached = {e.index for e in entries} | {f.index for f in failures}
    return [k for k in range(len(names)) if k not in reached]


def _cancelled_diagnostic(unreached: list[int], names: list[str], *,
                          pass_name: str = "forward") -> Diagnostic:
    """A short ``entries`` list, said out loud (WP-1016).

    Without it a cancelled series is indistinguishable from a shorter series that
    ran to completion — and every trajectory here is read as a curve over "the
    series", so silence would make the missing tail look like data that stops.

    ``unreached`` is one unbroken stretch, since a chain walks the patterns in
    order and a stop ends the walk, so its two ends name all of it.  ``where``
    stays empty: the default view prints it whole, a long ramp's names with it.
    """
    n_total = len(names)
    ends = [f"{k} ({_pattern_name(k, names[k])})"
            for k in dict.fromkeys(unreached[:1] + unreached[-1:])]
    if not ends:
        left = "Every pattern had been reached."
    elif len(ends) == 1:
        left = f"Pattern {ends[0]} has no fit."
    else:
        left = f"Patterns {ends[0]} to {ends[1]} have no fit."
    return Diagnostic(
        level="warning", code="SEQUENTIAL_CANCELLED", where=[],
        message=(f"The {pass_name} chain was cancelled after "
                 f"{n_total - len(unreached)} of {n_total} patterns. {left}"),
        suggestion=("Re-run the series to extend the trajectory." if ends else
                    "Read the trajectory as the whole series."),
    )


def _path_check_not_run(reason: str) -> Diagnostic:
    """``SEQUENTIAL_PATH_CHECK_NOT_RUN`` — the comparison never ran (WP-1333).

    ``direction="both"`` exists for one reading, and its absence once had the
    same shape as its success: zero ``SEQUENTIAL_PATH_DEPENDENT`` findings, a
    code WP-2003 removed for ``SeriesResult.direction_gaps``, which reads
    ``None`` here.  Issue
    #224's series C had the forward chain whole and the backward chain dead,
    and reported exactly what a clean series reports.  So every way the
    comparison can fail to happen says so, naming the chain that stopped and
    the pattern it stopped on — a forward chain cancelled (the backward one is
    never started), a backward chain cancelled, a backward chain that raised
    under ``on_error="raise"`` — and zero findings with none of these is what
    *checked* means.  ``warning``: the caller asked for this check.  Its own
    code since WP-2003 (C5 q2): it shared ``SEQUENTIAL_PATH_CHECK_INCOMPLETE``
    at a second level, and two consequences are two codes.
    """
    return Diagnostic(
        level="warning", code="SEQUENTIAL_PATH_CHECK_NOT_RUN", where=[],
        message=(f"The forward/backward path-dependence comparison did not "
                 f"run: {reason}."),
        suggestion=("Re-run with direction='both' to completion before "
                    "quoting a trajectory's per-pattern esds as its "
                    "uncertainty."),
    )


def _path_check_coverage(missing: list[tuple[int, str, str]], n_patterns: int,
                         unjudged: list[str]) -> list[Diagnostic]:
    """``SEQUENTIAL_PATH_CHECK_INCOMPLETE`` at ``info`` — the comparison ran,
    on less than the series (WP-1333, issue #269).

    Two narrowings, each one diagnostic.  **Patterns** one chain has no entry
    for — every rung raised there under ``on_error="skip"``/``"carry"`` — are
    not compared at all.  **Paths** no pattern could judge are the #269 case:
    the comparison is per pattern and only where both chains measured an esd
    (``_direction_gaps``' ``comparable`` mask), so a path held,
    fixed or tied to an unmeasured source throughout one direction is never
    judged, and before this said so by saying nothing, exactly as an agreed
    path does.  Only a path *some* chain measured is named: one with no esd on
    any pattern of either chain was never a measurement, and naming it would
    fire on every clean series (a tie row off a source never freed, a
    coefficient on its floor — two such on the eight-pattern LaB6 fixture).  ``info``, since a finding that did fire still stands, and a
    failed pattern already carries its own warning; what these add is the
    set a clean result is silent *about*.  The triage's field form (a list on
    ``SeriesResult`` with a per-path count) is the maintainer's to direct and
    is not this.
    """
    out: list[Diagnostic] = []
    if missing:
        named = ", ".join(f"{label} (not fitted in the {chain} chain)"
                          for _, label, chain in missing)
        n_compared = n_patterns - len({i for i, _, _ in missing})
        out.append(Diagnostic(
            level="info", code="SEQUENTIAL_PATH_CHECK_INCOMPLETE",
            where=list(dict.fromkeys(label for _, label, _ in missing)),
            value=float(n_compared),
            message=(f"The path-dependence comparison ran on {n_compared} of "
                     f"{n_patterns} patterns: {named}."),
            suggestion="Treat the patterns named here as unchecked.",
        ))
    if unjudged:
        out.append(Diagnostic(
            level="info", code="SEQUENTIAL_PATH_CHECK_INCOMPLETE",
            where=list(unjudged),
            message=(f"The path-dependence comparison could judge "
                     f"{len(unjudged)} path(s) on no pattern, because no "
                     f"pattern has an esd for it in both chains: "
                     f"{', '.join(unjudged[:6])}"
                     + (" …" if len(unjudged) > 6 else "") + "."),
            suggestion=("Read the two trajectories of each path "
                        "(result.trajectory(path) and "
                        "result.backward.trajectory(path)) before quoting it "
                        "as independent of the refinement order."),
        ))
    return out


def _series_pattern_failed_diagnostic(failure: "SeriesFailure", *,
                                      pass_name: str = "forward") -> Diagnostic:
    """``SERIES_PATTERN_FAILED`` — a pattern on which every rung raised.

    One per :class:`SeriesFailure`, named the same way ``_cancelled_diagnostic``
    is: without this a gap in the trajectory left by ``on_error="skip"``/
    ``"carry"`` reads as a pattern nobody asked to fit, rather than one that
    could not be.

    ``where`` is the pattern's label, the key every other per-pattern series
    diagnostic uses (``SEQUENTIAL_UNRECOVERED``, ``SEQUENTIAL_RESEED``).  It
    was ``entries[k]`` until WP-1333, and ``entries`` is positional and omits
    the failed pattern, so ``entries[k]`` was pattern k+1 or out of range.

    ``pass_name="backward"`` is the ``direction="both"`` verification chain,
    whose failures were discarded before WP-1333: its entries are not the
    reported ones, so the message says what the failure costs there — one
    fewer pattern the path-dependence comparison can judge.
    """
    if pass_name == "backward":
        consequence = (" in the backward (verification) chain. It was never "
                       "fitted there. The reported forward entry stands, and "
                       "the path-dependence comparison cannot judge this "
                       "pattern.")
    else:
        consequence = (". It was never fitted and carries no entry in this "
                       "series.")
    return Diagnostic(
        level="warning", code="SERIES_PATTERN_FAILED",
        where=[_pattern_name(failure.index, failure.label)], value=None,
        message=(f"Pattern {failure.index} ({failure.label}) raised "
                 f"{failure.exception} on every rung the chain tried"
                 f"{consequence}"),
        suggestion="Fit this pattern on its own and read the exception.",
    )


def _noise_floor(*values) -> float:
    """The smallest change in these values that is not floating-point noise.

    See :data:`NOISE_FLOOR_REL`: relative to the parameter's own magnitude, and
    never below 1e-9 absolute so a parameter that is identically zero does not
    get an infinitely fine floor.
    """
    magnitude = max((float(np.max(np.abs(v))) for v in values if len(v)),
                    default=0.0)
    return NOISE_FLOOR_REL * max(1.0, magnitude)


def _largest_first(rows: list, sizes: list[float | None]) -> list:
    """``rows`` by ``|size|``, largest first, a ``None`` size last.

    Sizes equal to :data:`NOISE_FLOOR_REL` keep their order in ``rows``.  The
    atoms of one rigid body make one step in units of one esd, and their sizes
    differ in the last digits: by up to 5e-12 of themselves over the bodies of
    ``tests/test_placed_limits.py``, where unrelated paths come no nearer than
    6e-5 (WP-2018).
    """
    size = np.asarray([math.nan if s is None else abs(s) for s in sizes])
    # an equal ratio is an equal difference of logs; 0 is the smallest there is
    tiny = np.finfo(np.float64).tiny
    key = np.where(np.isnan(size), 800.0,
                   -np.log(np.clip(size, tiny, np.finfo(np.float64).max)))
    return [rows[i] for i in _order_with_ties(key, NOISE_FLOOR_REL)]


def _rows_of_first_pairs(steps: list[SeriesStep], k: int) -> list[SeriesStep]:
    """Every row of ``steps`` whose pattern pair is among its first ``k`` pairs.

    ``verify_steps=k`` buys k different pairs of cold refits (issue #1590,
    decided 2026-11-29).  ``steps`` keeps a row per path, so a cubic cell's
    tied a, b and c step together as three rows of one pair; counting rows,
    those three spent the whole of ``k=3`` on one pair of refits.  Every row of
    a chosen pair is returned, so each tied row gets its ``cold_ratio``.
    """
    pairs: list[tuple[int, int]] = []
    for step in steps:
        if step.indices not in pairs and len(pairs) < k:
            pairs.append(step.indices)
    return [step for step in steps if step.indices in pairs]


def _check_verify_steps(verify_steps: object) -> None:
    """Refuse a ``verify_steps`` that is not a count (WP-2003).

    A bool is refused by name before the integer test it would pass:
    ``verify_discontinuities=True`` meant "the pairs the removed
    ``SEQUENTIAL_DISCONTINUITY`` scan flagged", and read as ``1`` it would
    quietly refit a single pair nobody chose.
    """
    if isinstance(verify_steps, bool):
        raise TypeError(
            f"verify_steps takes a count, not {verify_steps!r}: it replaced "
            "verify_discontinuities, whose True meant the pairs a removed "
            "threshold flagged. Pass how many of series.steps, largest first, "
            "to refit cold (0 for none)")
    if not isinstance(verify_steps, numbers.Integral):
        raise TypeError(f"verify_steps takes an int count of steps to refit "
                        f"cold, not {type(verify_steps).__name__}")
    if verify_steps < 0:
        raise ValueError(f"verify_steps must be 0 or more, not {verify_steps}")


def _check_factor(name: str, value: object, meaning: str, off: str) -> None:
    """Refuse a caller's opt-in factor that is not a finite positive number.

    ``reseed_factor`` and ``first_rung_factor`` (WP-2003, batch C1 and C3):
    ``None`` is the off state, and the default.  A bool is refused by name
    before the number test it would pass: ``True`` read as 1.0 would escalate
    every warm fit above the median, or cut every first rung dearer than the
    dearest so far, on a switch nobody set to a number.  ``inf`` used to be
    accepted unchecked as a spelling of "off", which ``None`` now is.
    ``meaning`` says what the factor is and ``off`` what ``None`` turns off.
    """
    if value is None:
        return
    if isinstance(value, bool):
        raise ValueError(f"{name} takes a factor or None, not {value!r}: it is "
                         f"{meaning} (None for no {off}, the default)")
    if not isinstance(value, numbers.Real):
        raise TypeError(f"{name} takes a float factor or None, not "
                        f"{type(value).__name__}")
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be finite and positive, not {value!r} "
                         f"(None for no {off})")


def _relative_paths(structure: Structure, instrument: Instrument) -> frozenset[str]:
    """The paths of this model whose values are steps, not positions.

    Its displacement DOFs (:attr:`ParameterTable.anchored_dof_paths`): each is
    measured from where its fit began, which in a chain is the neighbour's
    answer (WP-1333).  A rigid body's rotation DOFs too
    (:attr:`ParameterTable.anchored_rotation_paths`, WP-1805), which a commit
    zeroes, so they read the step a fit's last stage took.  The one list every
    judgement across patterns skips — the path-dependence fence and
    ``SeriesResult.steps`` here, and the GUI's disagreement column, which must
    abstain where they do.  Taken from the
    models the chain was handed, since nothing in a ``SeriesEntry`` says a
    path is relative.
    """
    table = ParameterTable(structure, instrument)
    return table.anchored_dof_paths | table.anchored_rotation_paths


def _angle_paths(structure: Structure, instrument: Instrument) -> frozenset[str]:
    """The moment angle DOFs (:attr:`ParameterTable.angle_dof_paths`).

    Their differences across fits are taken modulo a turn
    (:func:`_angle_difference`), by the path-dependence fence and
    ``SeriesResult.steps`` here and by the GUI's disagreement column, which
    must measure what they measure.  Taken from
    the models the chain was handed, as :func:`_relative_paths` is.
    """
    return ParameterTable(structure, instrument).angle_dof_paths


def _dihedral_paths(structure: Structure, instrument: Instrument) -> frozenset[str]:
    """The Z-matrix dihedrals (:attr:`ParameterTable.dihedral_paths`, WP-1814).

    The sibling of :func:`_angle_paths` in degrees: wrapped into (−180, 180]
    at every commit, so a chain crossing ±180° steps by a turn in value while
    the dihedral barely moves, and its differences are taken modulo 360°.
    """
    return ParameterTable(structure, instrument).dihedral_paths


def _series_paths(structure: Structure, instrument: Instrument
                  ) -> tuple[frozenset[str], frozenset[str], frozenset[str]]:
    """(:func:`_relative_paths`, :func:`_angle_paths`, :func:`_dihedral_paths`)
    from one :class:`ParameterTable` build, for a caller that needs more than
    one of them: each alone builds its own table from the same models (#1665).
    """
    table = ParameterTable(structure, instrument)
    return (table.anchored_dof_paths | table.anchored_rotation_paths,
            table.angle_dof_paths, table.dihedral_paths)


def _angle_difference(delta: np.ndarray, turn: float = 2.0 * np.pi) -> np.ndarray:
    """A difference of two angles moved by whole turns into (−turn/2, turn/2].

    In radians by default (a moment's angles); ``turn=360.0`` for degrees (a
    Z-matrix dihedral, WP-1814).  Issue #604: a moment along −a refined to
    φ = 3.13 in one pattern and −3.14 in the next, and both fences read the
    2π between the two numbers as a jump in the specimen.  The direction
    moved by 0.01 rad.
    """
    d = np.asarray(delta, dtype=np.float64)
    half = turn / 2.0
    return half - np.mod(half - d, turn)


def _series_steps(series: SeriesResult,
                  relative: frozenset[str] = frozenset(),
                  angles: frozenset[str] = frozenset(),
                  dihedrals: frozenset[str] = frozenset()) -> list[SeriesStep]:
    """Every refined path's step between consecutive patterns, largest first.

    The one writer of ``SeriesResult.steps`` (WP-2003), and the arithmetic of
    the ``SEQUENTIAL_DISCONTINUITY`` scan it replaced with the thresholds taken
    out: no median, no σ leg, no minimum length.  What a step is (a
    transition, a sample shift, a beam dump, a wrong model) depends on the
    sample's history, which nothing here can see, so every step is listed and
    none is called a jump.

    A step's size is its signed change over the two patterns' combined esd,
    √(σ₁² + σ₂²) (``size_esd``), the esd of a difference of two independent
    fits and the one ``DirectionGap.gap_esd`` uses.  Neighbours count
    as independent: a converged warm start leaves no trace (their errors
    correlate at |ρ| ≤ 0.04 over 150 noise-only LaB₆ series, warm or not), and
    an error a held calibration gives both patterns cancels in the difference.
    On those series 14 % of the steps passed 2 esd over the later esd and
    3.4 % over the combined one, before each esd takes its Bérar-Lelann factor
    (1.28 there), and 5.4 % and 0.7 % after it.  The size is ``None`` where either esd is ``None`` or not positive: a
    missing esd is a direction the data did not measure, and a step against
    it has no size rather than an infinite one.  A step under the
    trajectory's noise floor (:data:`NOISE_FLOOR_REL`) has size 0: the
    trajectory is a constant there, and a collapsed esd would otherwise rank
    floating-point noise first.  Sorted by ``|size_esd|``, largest first,
    ``None`` after every number, ties in path then series order.

    ``relative`` names the paths whose value is measured from where each fit
    began (:attr:`ParameterTable.anchored_dof_paths`), and they get no row.
    Since WP-1333 a chain starts each pattern where its predecessor ended, so a
    coordinate DOF's trajectory is the step each pattern took rather than a
    position.  The coordinate rows it drives are absolute, carry the same esd,
    and are listed instead.

    ``angles`` names the moment angle DOFs (:func:`_angle_paths`), whose step
    is taken modulo a turn: the chart they are reported in has a cut, and a
    moment sitting on it steps by 2π in value while it does not move (#604).

    **A step into or out of a pattern the chain stepped over is not a row**
    (WP-1469): its values are not a measurement to step from, and
    ``SeriesEntry.carried`` marks it (``False``).  The steps are
    dropped, **never bridged**: a bridge over a run of such patterns spans
    that many of the series' steps and reads as one step.  A pattern whose
    Rwp sits high over the accepted median (``rwp_over_median``) is listed
    like any other since WP-2003 dropped the Rwp fence it was keyed on: on
    issue #481's ramp a blank frame's cell, fitted to noise, steps 33× its
    median, and a cold refit confirms it at 1.00 because both cold fits
    reproduce the same noise, so a step's row is read beside its patterns'
    GoF and Rexp, never alone.

    **A row is between consecutive entries, so no gap is bridged either.**  A
    pattern the path is absent from (its phase held, WP-1301) leaves no point
    in the trajectory, and the scan before WP-2003 paired the points either
    side of it: on tutorial 05's 5 % jump the cell's largest step read
    600 K → 800 K across a held 700 K pattern, and on the planted series' blank
    frame (WP-1965) the cell's largest step spanned the frame.
    """
    skipped = {i for i, e in enumerate(series.entries) if _passed_over(e)}
    out: list[SeriesStep] = []
    for path in series.paths(varied_only=False):
        if path in relative:
            continue
        traj = series.trajectory(path)
        if len(traj) < 2:
            continue
        kept = np.asarray([pos not in skipped for pos in traj.positions])
        _xv, value, sd = traj.arrays()
        signed = np.diff(value)
        if path in angles:
            signed = _angle_difference(signed)
        elif path in dihedrals:
            signed = _angle_difference(signed, 360.0)
        floor = _noise_floor(value[kept]) if kept.any() else 0.0
        # consecutive *entries* only: a pattern the path is absent from (a
        # held cell) is not in the trajectory at all, and the two points
        # either side of it are two steps apart, not one
        # by series index, never by place in ``entries``: a pattern that
        # failed on every rung (``on_error="skip"``/``"carry"``) has no entry,
        # so its two neighbours sit side by side there and are still two
        # steps apart
        idx = np.asarray([series.entries[p].index for p in traj.positions])
        adjacent = np.diff(idx) == 1
        for k in np.flatnonzero(kept[:-1] & kept[1:] & adjacent):
            step = float(signed[k])
            esd = float(np.hypot(sd[k], sd[k + 1]))
            if not (np.isfinite(step) and np.isfinite(esd)
                    and sd[k] > 0.0 and sd[k + 1] > 0.0):
                size = None
            elif abs(step) <= floor:
                size = 0.0
            else:
                size = step / esd
            out.append(SeriesStep(
                path=path, labels=(traj.labels[k], traj.labels[k + 1]),
                indices=(int(idx[k]), int(idx[k + 1])),
                step=step, size_esd=size))
    # equal sizes keep path order, then series order
    return _largest_first(out, [s.size_esd for s in out])


def _where_in_series_numbering(entry: SeriesEntry, path: str) -> str:
    """A diagnostic's ``where`` path read into the series numbering (WP-1991).

    A pattern's diagnostics name its own model, so a ``prepare`` hook that
    removed a phase ahead of this one gives the same phase another number here.
    Counted as written, one phase's finding would split into two counts that
    each miss half the series.  The phase's number is read off
    :attr:`SeriesEntry.pattern_paths`, so a path that is not itself a
    parameter row still follows.  A phase none of whose rows was reported
    keeps its own number, there being nothing to read the move off.
    """
    moved = [(series_path.split("."), own.split("."))
             for series_path, own in (entry.pattern_paths or {}).items()]
    parts = path.split(".")
    # a rigid body and a torsion are counted by their place, as a phase is (WP-1811)
    for depth in (2,) if parts[2:3] != ["rigid_bodies"] else (
            (6, 4, 2) if parts[4:5] == ["torsions"] else (4, 2)):
        for series_path, own in moved:
            if own[:depth] == parts[:depth]:
                return ".".join([*series_path[:depth], *parts[depth:]])
    return path


def _code_counts(series: SeriesResult) -> list[SeriesCodeCount]:
    """Every per-pattern code and path with the patterns it fired on.

    The one writer of ``SeriesResult.code_counts`` (WP-2003, C6, ruled by the
    maintainer 2026-11-03).  A per-pattern diagnostic can only ever say "this
    pattern".  Nothing in a run of 68 says **"42 of 68"**, and that is the
    sentence a caller acts on: one ``BOUND_HIT`` is a pattern that hit a
    bound, and a ``BOUND_HIT`` in most of them is a model whose bound is
    wrong.  The trigger episode was this.  425 ``BOUND_HIT`` diagnostics went
    unread for two hours while ``phases.3.cell.c`` was pinned in 42 of 68
    patterns (WP-1110 item 8).

    It is arithmetic and nothing more.  The removed
    ``SEQUENTIAL_PERSISTENT_FINDING`` wrote a row only above half the series
    and only from five patterns on.  Neither number had a measurement behind
    it.  On the planted ramp (``tests/planted_series.py``) ``FLOOR_HIT`` fired
    on 63 of 248 patterns, 62 of them after the unmodelled phase appears, and
    the half kept it silent.  So every (code, path) pair is a row, counted once per pattern,
    largest count first, ties in code then path order.

    The codes are an open vocabulary, so this counts whatever fired and needs
    no edit when a new code lands.  The one declared exception is a code about
    how a pattern was measured rather than about the model
    (:data:`NOT_A_SERIES_FINDING`).  A code whose ``where`` is a position in its
    own pattern is counted on no path (:data:`PLACED_IN_ITS_PATTERN`).  A path is read into the series numbering
    (:func:`_where_in_series_numbering`), so one atom's code is one count
    whatever each pattern's model numbers it.  The level is the worst any
    occurrence carried, in both directions: an error is not reported as a
    warning because most occurrences were warnings, and a declared ``info``
    choice (``DISPERSION_NEGLECTED`` on every pattern) is not promoted.
    """
    n = len(series.entries)
    labels: dict[tuple[str, str], list[str]] = {}
    levels: dict[tuple[str, str], str] = {}
    for entry in series.entries:
        # once per pattern per (code, path): a code that fires twice in one
        # pattern is one pattern, or the count would measure stages
        seen: set[tuple[str, str]] = set()
        for d in entry.diagnostics:
            if d.code in NOT_A_SERIES_FINDING:
                continue
            placed = d.code in PLACED_IN_ITS_PATTERN and d.where != ["sigma"]
            for p in ([""] if placed or not d.where else d.where):
                key = (d.code, _where_in_series_numbering(entry, p))
                if key not in seen:
                    seen.add(key)
                    labels.setdefault(key, []).append(entry.label)
                # `is None` rather than a default of "info": with a default,
                # an all-info code never satisfies the comparison and the key
                # is never written at all
                worst = levels.get(key)
                if worst is None or _LEVEL_RANK[d.level] > _LEVEL_RANK[worst]:
                    levels[key] = d.level
    return [SeriesCodeCount(code=code, path=path or None, count=len(on),
                            n_patterns=n, level=levels[(code, path)], labels=on)
            for (code, path), on in sorted(labels.items(),
                                           key=lambda kv: (-len(kv[1]), kv[0]))]


def _moment_diagnostics(series: SeriesResult) -> list[Diagnostic]:
    """``SEQUENTIAL_MOMENT_HOLD`` and the onset's two codes, per site.

    Both read the per-pattern verdicts on
    :attr:`~rietx.schemas.sequential.SeriesEntry.magnetic` and nothing else.
    That is the WP-1329 rule and the reason it exists: the |m| column of a
    warm-started chain is smooth by construction, since each pattern starts
    from its neighbour's modulus, so a threshold on the values would locate the
    onset wherever the chain happened to relax and a threshold on the verdicts
    locates it where the data stops carrying a moment.

    Empty for every series whose entries carry no moment row — which is every
    non-magnetic one, and is absence for cause rather than "no moment found".
    """
    from .report.schemas import COSITED_SUPPORT_DELTA_CHI2, MOMENT_SUPPORT_SIGMA

    out: list[Diagnostic] = []
    for site in series.magnetic_sites():
        traj = series.magnetic_trajectory(site)
        n = len(traj.supported)
        if n == 0:                               # pragma: no cover - shape
            continue
        measured = traj.measured or [True] * n
        n_held = sum(1 for s, m in zip(traj.supported, measured, strict=True)
                     if m and not s)
        blind = [lab for lab, m in zip(traj.labels, measured, strict=True)
                 if not m]
        name = traj.atom or site
        reseeded = [e.label for e in series.entries if site in e.floored]
        # WP-1418: a pattern whose plan freed no moment says so itself
        # (``PLAN_FREES_NO_MOMENT``, keyed on this modulus path), and that is
        # the cause of its missing esd, so the sentence names it there
        # (a pattern's own diagnostics name its own path, WP-1991)
        unfreed = {e.label for e in series.entries
                   if any(d.code == "PLAN_FREES_NO_MOMENT"
                          and (e.pattern_paths or {}).get(site, site) in d.where
                          for d in e.diagnostics)}
        # The hold fires on an unsupported pattern only (#1411 item 1, ruled
        # 2026-11-12): a pattern that gives no verdict is no evidence of a held
        # moment, so a series of them alone writes no hold.  A floored
        # successor needs an unsupported predecessor, so it implies one.
        if n_held:
            # a mixed-occupancy position's verdict is its zero-moment refit's,
            # not the esd ratio's (#1692), so the sentence names that test
            cosited = any(row is not None and row.cosited_with
                          for row in (e.moment(site) for e in series.entries))
            message = (
                f"{name}: the moment is unsupported on {n_held} of {n} pattern(s) "
                f"({100.0 * n_held / n:.0f}% of the series), with "
                + (f"the moment per position at its floor, or chi2 raised by no "
                   f"more than {COSITED_SUPPORT_DELTA_CHI2:g} × chi2_red × f^2 "
                   f"when it is held at zero."
                   if cosited else
                   f"|m| at or below {MOMENT_SUPPORT_SIGMA:g}× its own esd."))
            by_plan = [lab for lab in blind if lab in unfreed]
            no_esd = [lab for lab in blind if lab not in unfreed]
            for labels, why in (
                    (by_plan, "because the plan frees no moment, so the "
                              "modulus is held at its start there"),
                    (no_esd, "because the position's zero-moment refit gave "
                             "no verdict there" if cosited else
                             "because the modulus has no esd there")):
                if labels:
                    message += (
                        f" {len(labels)} more pattern(s) give no verdict at "
                        f"all ({_some_labels(labels, _MEASURED_MARKS_EACH)}), "
                        f"{why}.")
            if blind:
                message += " They are left out of the onset."
            if reseeded:
                message += (
                    f" The modulus was reseeded to its floor "
                    f"({MOMENT_FLOOR_MU_B:g} μ_B) on {len(reseeded)} successor "
                    f"pattern(s) ({_some_labels(reseeded, _FLOORED_NAMES_EACH)}) "
                    f"instead of warm-starting from a value the pattern before "
                    f"did not support.")
            out.append(Diagnostic(
                level="warning", code="SEQUENTIAL_MOMENT_HOLD", where=[site],
                value=float(n_held), message=message,
                suggestion=(
                    "Plot the trajectory from series.magnetic_trajectory() "
                    "and quote these points as held.")))
        onset = traj.onset
        if onset is None:                        # pragma: no cover - shape
            continue
        # Two consequences, two codes (WP-2003 C8; generality.md § The rule,
        # "Attention is a cost"): the bracket is read off the verdicts and is
        # always ``info``; every reason not to quote it is
        # ``…_ONSET_UNRESOLVED`` at ``warning``.  The one code used to raise
        # at a level computed between the two.
        if onset.x is not None:
            # a support bracket, never a located transition (#1075 question 3,
            # ruled 2026-11-25): for a continuous transition the moment drops
            # below the support cut before it vanishes, so only the supported
            # end bounds the transition
            supported = 0 if onset.sense == "falls" else 1
            message = (
                f"{name}: the moment loses support between "
                f"{onset.bracket_labels[0]} and {onset.bracket_labels[1]} "
                f"({series.x_label} {onset.bracket[0]:g} → "
                f"{onset.bracket[1]:g}), a support bracket at "
                f"{onset.x:g} ± {onset.x_esd:g}. The bracket is set by the "
                f"spacing of the patterns.")
            spans = onset.note.partition(". The bracket spans ")[2]
            if spans:
                message += " The bracket spans " + spans.partition(". ")[0] + "."
            message += (
                f" It marks where the moment drops below detection, not a "
                f"located transition: for a continuous transition the last "
                f"supported pattern, {onset.bracket_labels[supported]} "
                f"({onset.bracket[supported]:g}), bounds it, and the "
                f"transition lies beyond it.")
            unquotable = onset.bracket_verdicts_final is False
            # an unquotable bracket points at the row that says why, as the
            # fold does; running the reverse chain cannot finish this one's fit
            out.append(Diagnostic(
                level="info", code="SEQUENTIAL_MOMENT_ONSET", where=[site],
                value=float(onset.x), message=message,
                suggestion=_SEE_UNRESOLVED if unquotable else _RUN_BOTH))
            if unquotable:
                out.append(Diagnostic(
                    level="warning", code="SEQUENTIAL_MOMENT_ONSET_UNRESOLVED",
                    where=[site],
                    message=(
                        f"{name}: the onset bracket {onset.bracket_labels[0]} "
                        f"→ {onset.bracket_labels[1]} is not quotable. Do not "
                        f"quote it: "
                        + onset.note.split(". Do not quote it: ")[-1] + "."),
                    suggestion=_RAISE_MAX_ITER))
        elif not onset.monotone:
            # the switches' envelope (#1411 item 8, ruled 2026-11-12): where
            # one onset would lie, never quoted as one
            low, high = onset.boundaries[0][0], onset.boundaries[-1][1]
            out.append(Diagnostic(
                level="warning", code="SEQUENTIAL_MOMENT_ONSET_UNRESOLVED",
                where=[site],
                message=(f"{name}: {onset.note}. If the series has one onset, "
                         f"it lies inside the envelope the switches span, "
                         f"{series.x_label} {low:g} → {high:g}."),
                suggestion=_OPEN_THE_SWITCHES))
    return out


def _some_labels(labels: list[str], record: str) -> str:
    """Pattern labels as a series message lists them (#1411 item 10, ruled
    2026-11-12): every one up to four, else the first four, "and N more", and
    the record that names each.  The record names every pattern, so the
    message does not have to, and a long ramp's list does not run to hundreds.
    """
    if len(labels) <= 4:
        return ", ".join(labels)
    return f"{', '.join(labels[:4])} and {len(labels) - 4} more; {record}"


_FLOORED_NAMES_EACH = "SeriesEntry.floored names each"

_MEASURED_MARKS_EACH = "series.magnetic_trajectory().measured marks each"

_ONSET_FAMILY = ("SEQUENTIAL_MOMENT_ONSET", "SEQUENTIAL_MOMENT_ONSET_UNRESOLVED")

_OPEN_THE_SWITCHES = ("Open the patterns either side of each switch, and check "
                      "each entry's rung and magnetic row.")

_SEE_UNRESOLVED = ("Read the SEQUENTIAL_MOMENT_ONSET_UNRESOLVED row on this "
                   "site before quoting the bracket.")

_QUOTE_THE_BRACKET = ("Quote the bracket as where the moment loses support, "
                      "with half the pattern spacing as its uncertainty, not "
                      "as the ordering temperature: its supported end bounds "
                      "the transition.")


_RAISE_MAX_ITER = "Raise the moment stage's max_iter and re-run."

_RUN_BOTH = ("Run the series with direction='both' to check this onset "
             "against the reverse chain.")

_NO_VERDICT = ("Read the status and magnetic row of the entries in the chain "
               "that gave no verdict.")

_SEE_UNCHECKED = ("Read the SEQUENTIAL_MOMENT_ONSET_UNCHECKED row on this "
                  "site: the reverse chain ran and gave no verdict. Until its "
                  "entries say why, quote this bracket as the forward pass's "
                  "alone.")

_SEE_FORWARD_ROWS = ("Read the forward series' onset rows on this site, "
                     "which compare this bracket with the forward chain's.")

_COMPARE_CHAINS = (
    "Compare the two chains' magnetic rows pattern by pattern "
    "(series.magnetic_trajectory() against "
    "series.backward.magnetic_trajectory()). Look for the pattern that one "
    "chain supports and the other holds.")


def _as_reverse_chain(diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    """The backward chain's own onset rows, once the comparison ran.

    Written by :func:`_moment_diagnostics` as if the chain stood alone, its
    bracket would ask for ``direction="both"``, the run it is half of, so
    that advice points at the forward rows the comparison was folded into
    (#1411 item 8, amended 2026-11-18).  Any other advice stands.
    """
    return [d.model_copy(update={"suggestion": _SEE_FORWARD_ROWS})
            if d.suggestion == _RUN_BOTH else d for d in diagnostics]


def _supported_kind(onset) -> tuple[bool, bool]:
    """What a monotone reading with no bracket says: (any supported, any held).

    Everywhere, nowhere, or no verdict at all — three readings that each lack
    a bracket, and two chains disagreeing between them is a disagreement.
    """
    return (onset.n_supported > 0, onset.n_held > 0)


def _no_verdict(onset) -> bool:
    """Not one pattern of the chain gave a verdict: nothing to compare."""
    return onset.n_supported + onset.n_held == 0


def _with_onset_agreement(diagnostics: list[Diagnostic], forward: SeriesResult,
                          back: SeriesResult) -> list[Diagnostic]:
    """Fold the backward chain's onset into the forward onset rows.

    "The onset in each direction of the chain" (WP-1329) is one statement about
    two passes, so the backward bracket is folded into the forward rows rather
    than written as rows a reader has to notice are about the same thing.  The
    two **agree** when their brackets overlap — which is the WP's "within one
    pattern", since adjacent brackets share an endpoint — their ``sense`` is
    the same, so both read the same side as ordered, and neither bracket's
    supported side stopped early.  Agreement is folded into the ``info``
    bracket row.  Anything else is a reason not to quote the onset, so it is
    folded into the site's ``SEQUENTIAL_MOMENT_ONSET_UNRESOLVED`` row, written
    here when the forward pass gave none: a moment carried across the
    transition by one chain's warm start and not the other's is exactly what a
    single pass cannot see, and it is the failure this whole comparison is
    for.  No row changes its level here (WP-2003 C8): each code raises at one.

    A folded row is the *answer* to ``direction="both"``, so it never keeps the
    forward row's advice to run it — and replaces only that advice: an
    unquotable forward bracket keeps its own ("raise the moment stage's
    max_iter"), which the comparison does not address, and so does an
    interleaved forward verdict ("open the patterns either side of each
    switch"), which never asked for the comparison.  A chain that gave no
    verdict on any pattern is ``SEQUENTIAL_MOMENT_ONSET_UNCHECKED`` at
    ``info``, with no cause attached: nothing was compared, so nothing was
    found carried or floored, and the forward rows keep their own level
    (#1411 item 8).  Their advice stands too, bar a quotable bracket's to run
    ``direction="both"``: the run happened, so that bracket points at the
    ``…_UNCHECKED`` row and says to quote it as one pass's alone (amended
    2026-11-18).
    """
    by_site = {}
    for site in back.magnetic_sites():
        by_site[site] = back.magnetic_trajectory(site)
    # the forward pass's onset rows, per site the backward chain also reads
    rows: dict[str, dict[str, Diagnostic]] = {}
    for d in diagnostics:
        if (d.code in _ONSET_FAMILY and d.where and d.where[0] in by_site
                and by_site[d.where[0]].onset is not None):
            rows.setdefault(d.where[0], {})[d.code] = d
    folded: dict[str, list[Diagnostic]] = {}
    for site, found in rows.items():
        other = by_site[site].onset
        mine = forward.magnetic_trajectory(site).onset
        bracket = found.get("SEQUENTIAL_MOMENT_ONSET")
        unresolved = found.get("SEQUENTIAL_MOMENT_ONSET_UNRESOLVED")
        out_site: list[Diagnostic] = []
        if _no_verdict(other):
            # A check that could not run leaves the reader no worse off than
            # not asking for it (#1411 item 8): the forward rows keep their
            # own level and message, and the reason is an ``info`` row of its
            # own.  Advice never asks for the run that just ran (amended
            # 2026-11-18), so a quotable bracket's "run direction='both'"
            # points at that row instead, which carries the fact; the message
            # no longer repeats it (#1410 review, follow-up 2).
            if bracket is not None:
                out_site.append(bracket if bracket.suggestion != _RUN_BOTH else
                                bracket.model_copy(
                                    update={"suggestion": _SEE_UNCHECKED}))
            if unresolved is not None:
                out_site.append(unresolved)
            name = by_site[site].atom or site
            out_site.append(Diagnostic(
                level="info", code="SEQUENTIAL_MOMENT_ONSET_UNCHECKED",
                where=[site],
                message=(f"{name}: the backward chain gave no verdict on any "
                         f"pattern ({other.note}), so the forward reading has "
                         f"not been checked against it."),
                suggestion=_NO_VERDICT))
            folded[site] = out_site
            continue
        agrees, sentence, advice = _fold_onset(mine, other)
        if bracket is not None:
            out_site.append(bracket.model_copy(update=(
                {"message": f"{bracket.message} {sentence}",
                 "suggestion": _QUOTE_THE_BRACKET} if agrees else
                {"suggestion": _SEE_UNRESOLVED})))
        # agreement: the bracket row says it all
        if not agrees and unresolved is not None:
            # its own advice stands: it never asked for the comparison
            out_site.append(unresolved.model_copy(update={
                "message": f"{unresolved.message} {sentence}"}))
        elif not agrees:
            name = by_site[site].atom or site
            out_site.append(Diagnostic(
                level="warning", code="SEQUENTIAL_MOMENT_ONSET_UNRESOLVED",
                where=[site],
                message=(f"{name}: the forward chain brackets the onset "
                         f"{_bracket_text(mine)}. {sentence}"),
                suggestion=advice))
        folded[site] = out_site
    out: list[Diagnostic] = []
    for d in diagnostics:
        site = d.where[0] if d.where else None
        if d.code in _ONSET_FAMILY and site in folded:
            out.extend(folded.pop(site))     # the site's rows, once, in place
        elif not (d.code in _ONSET_FAMILY and site in rows):
            out.append(d)
    # The forward pass writes an onset row only for a bracket or an interleaved
    # verdict, so a forward chain that reads "supported everywhere" (a warm
    # start carrying the moment past the transition) wrote nothing to fold the
    # backward bracket into — and that disagreement is the one this comparison
    # exists to catch.  The backward chain's reading gets a row of its own —
    # including a monotone one with no bracket, whenever it is not the forward
    # chain's own kind: "supported everywhere" against "supported nowhere" is
    # the extreme of the disagreement, and no other row on the top level says
    # it (the HOLD row sits on the chain that held; a direction gap divides by
    # a held point's esd and has no size).
    for site, back_traj in by_site.items():
        other = back_traj.onset
        if site in rows or other is None:
            continue
        mine = forward.magnetic_trajectory(site).onset
        name = back_traj.atom or site
        if other.x is None and other.monotone:
            if _supported_kind(other) == _supported_kind(mine):
                continue

            def reading(o) -> str:
                n = o.n_supported + o.n_held
                if o.n_supported:
                    return f"supports all {n} pattern(s) it gave a verdict on"
                return f"supports none of the {n} pattern(s)"

            if _no_verdict(other) or _no_verdict(mine):
                silent, spoke = ((("backward", other), ("forward", mine))
                                 if _no_verdict(other) else
                                 (("forward", mine), ("backward", other)))
                out.append(Diagnostic(
                    level="info", code="SEQUENTIAL_MOMENT_ONSET_UNCHECKED",
                    where=[site],
                    message=(
                        f"{name}: the {silent[0]} chain gave no verdict on any "
                        f"pattern ({silent[1].note}), while the {spoke[0]} "
                        f"chain {reading(spoke[1])}. The two passes share "
                        f"no pattern to compare, so neither has a bracket to "
                        f"quote."),
                    suggestion=_NO_VERDICT))
                continue

            out.append(Diagnostic(
                level="warning", code="SEQUENTIAL_MOMENT_ONSET_UNRESOLVED",
                where=[site],
                message=(
                    f"{name}: the backward chain {reading(other)}, while the "
                    f"forward chain {reading(mine)}. The two passes "
                    f"disagree on every pattern they both judged, so neither "
                    f"has a bracket to quote. Each chain's verdict followed "
                    f"its own starting value. Either one warm start carried "
                    f"a moment the data does not hold, or the other never "
                    f"climbed out of the floor to one the data does carry."),
                suggestion=_COMPARE_CHAINS))
            continue
        found = (f"brackets the onset {_bracket_text(other)}"
                 if other.x is not None else
                 f"has no single onset ({other.note})")
        if _no_verdict(mine):
            out.append(Diagnostic(
                level="info", code="SEQUENTIAL_MOMENT_ONSET_UNCHECKED",
                where=[site],
                message=(
                    f"{name}: the backward chain {found}, while the forward "
                    f"chain gave no verdict on any pattern ({mine.note}). "
                    f"This reading has not been checked against it."),
                suggestion=_NO_VERDICT))
            continue
        out.append(Diagnostic(
            level="warning", code="SEQUENTIAL_MOMENT_ONSET_UNRESOLVED",
            where=[site],
            message=(
                f"{name}: the backward chain {found}, while the forward chain "
                f"located none ({mine.note}). The two passes do not agree "
                f"on whether there is an onset."),
            suggestion=_COMPARE_CHAINS))
    return out


def _bracket_text(onset) -> str:
    """A located onset as the fold's sentences quote it: ``a → b (x ± esd)``."""
    return (f"{onset.bracket[0]:g} → {onset.bracket[1]:g} "
            f"({onset.x:g} ± {onset.x_esd:g})")


def _fold_onset(mine, other) -> tuple[bool, str, str]:
    """The backward chain's reading of one forward onset row's site.

    ``(agrees, the sentence the forward row gains, the advice a new
    unresolved row takes)``.  The forward chain has a row, so it located a
    bracket or an interleaved verdict.
    """
    # (a backward chain that gave no verdict never reaches here: the fold
    # writes it as SEQUENTIAL_MOMENT_ONSET_UNCHECKED, #1411 item 8)
    # three ways of lacking an onset, each blaming the chain that lacks it
    if mine.x is None and other.x is None:
        return (False, f"The backward chain located no single onset either "
                       f"({other.note}), so neither pass has a bracket to "
                       f"quote.", _COMPARE_CHAINS)
    if mine.x is None:
        return (False, f"The backward chain brackets it {_bracket_text(other)}, "
                       f"so the two passes do not agree on whether there is "
                       f"one onset.", _COMPARE_CHAINS)
    if other.x is None:
        return (False, f"The backward chain located no "
                       f"{'onset at all' if other.monotone else 'single onset'}"
                       f" ({other.note}), so the two passes do not agree on "
                       f"whether there is one.", _COMPARE_CHAINS)
    overlap = (max(mine.bracket[0], other.bracket[0])
               <= min(mine.bracket[1], other.bracket[1]))
    text = f"The backward chain brackets it {_bracket_text(other)}"
    # agreement needs both brackets final: two chains agreeing about an
    # unconverged bracket are two readings of the same intermediate state
    early = [chain for chain, o in (("forward", mine), ("backward", other))
             if o.bracket_verdicts_final is False]
    # a bracket in the same place with the ordered side on the other end
    # is not agreement: the two chains disagree about which side it is
    same_side = mine.sense == other.sense
    if overlap and same_side and not early:
        return (True, text + ". It overlaps the forward bracket, so both "
                             "chains place the loss of support in the same "
                             "place.", _QUOTE_THE_BRACKET)
    if overlap and not same_side:
        side = {"falls": "below", "rises": "above"}
        return (False, text + (
            f". It overlaps the forward bracket, but the forward chain "
            f"supports the moment {side[mine.sense]} it and the backward chain "
            f"{side[other.sense]} it. The two disagree about which side is "
            f"ordered, so neither bracket is a measurement of the onset."),
            _COMPARE_CHAINS)
    if overlap:
        return (False, text + (
            f". It overlaps the forward bracket, but the "
            f"{' and the '.join(early)} bracket"
            f"{' is' if len(early) == 1 else 's are'} not quotable because a "
            f"supported side stopped early. The two chains agree about an "
            f"unfinished fit."), _RAISE_MAX_ITER)
    return (False, text + (
        ". The two brackets do not overlap. One chain carried a moment across "
        "the transition that the other never found, so this onset is "
        "path-dependent and neither bracket is a measurement of it."),
        _COMPARE_CHAINS)


def _direction_gaps(forward: SeriesResult,
                    backward: SeriesResult,
                    relative: frozenset[str] = frozenset(),
                    angles: frozenset[str] = frozenset(),
                    dihedrals: frozenset[str] = frozenset(), *,
                    bodies: dict[tuple[str, str], tuple] | None = None,
                    models: tuple[dict[int, Structure], dict[int, Structure]] | None = None,
                    refined: tuple[Mapping[int, set[tuple]], Mapping[int, set[tuple]]]
                    = ({}, {})) -> tuple[list[DirectionGap], list[Diagnostic]]:
    """Every path's gap between the forward and backward chains, largest first.

    The one writer of ``SeriesResult.direction_gaps`` (WP-2003, C5), and the
    arithmetic of the ``SEQUENTIAL_PATH_DEPENDENT`` test it replaced with the
    threshold taken out.  Two chains that agree are two different
    starting-point sequences reaching the same answer.  Two that do not have
    found a parameter whose value the data do not determine on their own.  How
    far apart is far was a 3σ bar no measurement set, met by chance on n paths
    times m patterns, so every gap is a row and none is called a verdict.

    The comparison is made **per pattern, between the same pattern in each
    chain**, paired by label, never by position.  Equal lengths do not make
    two trajectories comparable: ``trajectory()`` skips patterns where the
    path is absent, and WP-1301 drops a held structural path from
    ``RefinedParameter`` rows entirely, so a path held in the forward chain's
    first pattern and in the backward chain's last yields two seven-long
    trajectories over *different* patterns.  Subtracting those position by
    position compared p1 against p0 the whole way down and reported a clean
    ramp as tens of sigma.

    A gap's size is its signed value over the combined esd √(σ_f² + σ_b²),
    and ``None`` where either chain measured no esd at that pattern: a tie row
    reaches one chain's esd and not the other's routinely, since
    ``_build_result`` emits tie rows whether or not their source was refined,
    and dividing by one side alone reports a significance the other never
    earned.  A gap under the noise floor (:data:`NOISE_FLOOR_REL`) has size 0.
    Sorted by ``|gap_esd|``, largest first, ``None`` after every number, ties
    in path then series order.  Each row carries both walks' kept rung
    (``SeriesEntry.rung``): a pattern kept cold in one walk and warm in the
    other measures the ladder as well as the order.

    ``relative`` paths are not compared, for :func:`_series_steps`' reason
    and more sharply: the two chains start a pattern from opposite
    neighbours, so a coordinate DOF's value has opposite signs in the two by
    construction (WP-1333).  The coordinate rows are compared instead.
    ``angles`` paths are compared modulo a turn (:func:`_angle_difference`,
    #604), and ``dihedrals`` modulo 360° (WP-1814).

    ``bodies`` (:func:`_body_elements`) adds each rigid body's orientation
    and torsion rows (:func:`_orientation_gaps`, WP-1811): the smallest angle
    between the two orientations over the body's proper point group, with
    the element it used.  Where that element is not the identity it relabels
    the body's atoms, and every row of such an atom
    (``phases.i.atoms.j.*``) is compared against the backward chain's atom
    ``perm[j]``, its :attr:`DirectionGap.backward_path` naming it: the two
    chains then hold one arrangement of atoms under two labellings, and
    comparing by label reports the relabelling as a gap.  The atom rows stay
    the main comparison; a real difference survives the relabelling there,
    since it compares the positions themselves.

    A weight fraction is compared as a parameter is, in percent, where the
    series has two phases or more, since it is often the number wanted and
    its esd is propagated through the whole covariance.  Where the two fits left different phases out of the sum
    (``qpa.unmeasured_phases``) the two are fractions of different totals, and
    the gap has no size.  An agreement index has no esd in any fit, so it has
    no row.

    The second return is ``SEQUENTIAL_PATH_CHECK_INCOMPLETE`` at ``info``
    (:func:`_path_check_coverage`): the patterns one chain has no entry for,
    and the parameters some chain measured that no pattern could judge.  A
    fraction is not among them: the scales it comes from are.
    """
    out: list[DirectionGap] = []
    relabel: dict[int, dict[str, tuple[str, tuple]]] = {}
    if bodies:
        out, relabel = _orientation_gaps(forward, backward, bodies, models, refined)
    back_at = {e.index: e for e in backward.entries}
    # which patterns the comparison can reach at all: a pattern one chain
    # has no entry for is compared on no path (WP-1333)
    fitted = {"forward": {e.index: e.label for e in forward.entries},
              "backward": {e.index: e.label for e in backward.entries}}
    known = {**{f.index: f.label
                for f in (*forward.failures, *backward.failures)},
             **fitted["forward"], **fitted["backward"]}
    missing = [(i, known[i], chain) for i in sorted(known)
               for chain in ("forward", "backward") if i not in fitted[chain]]
    unjudged: list[str] = []
    fractions = [f"qpa.{name}" for name in forward._qpa_phases()]
    if len(fractions) < 2:  # one phase is 100 % by definition
        fractions = []
    for path in [*forward.paths(varied_only=False), *fractions]:
        if path in relative:
            continue
        derived = path in fractions
        if derived:
            f, b = forward.resolve_trajectory(path), backward.resolve_trajectory(path)
        else:
            f, b = forward._points(path), backward._points(path)
        first_in_b: dict[str, int] = {}
        for j, label in enumerate(b.labels):
            first_in_b.setdefault(label, j)
        pairs = [(i, first_in_b[label]) for i, label in enumerate(f.labels)
                 if label in first_in_b]
        # a path *some* chain measured and the comparison could not reach is
        # the #269 silence; one neither chain measured anywhere (a tie row off
        # a source never freed, a coefficient on its floor) is not a
        # measurement in either, and its trajectory's absent esds already say so
        _, vf_all, sf_all = f.arrays()
        _, vb_all, sb_all = b.arrays()
        measured = not derived and bool(
            np.isfinite(sf_all).any() or np.isfinite(sb_all).any())
        if not pairs:
            if measured:
                unjudged.append(path)
            continue
        fi = np.asarray([i for i, _ in pairs], dtype=np.intp)
        bj = np.asarray([j for _, j in pairs], dtype=np.intp)
        vf, sf = vf_all[fi], sf_all[fi]
        vb, sb = vb_all[bj], sb_all[bj]
        # a body atom an element relabelled is compared against its image's
        # row in the backward chain (WP-1811)
        mapped: dict[int, tuple[str, tuple]] = {}
        unpaired: set[int] = set()
        atom = _ATOM_PATH.match(path) if relabel else None
        prefix = atom.group(1) if atom is not None else None
        if prefix is not None:
            for k, (i, _j) in enumerate(pairs):
                index = forward.entries[f.positions[i]].index
                hit = relabel.get(index, {}).get(prefix) if prefix else None
                if hit is None:
                    continue
                other = hit[0] + path[len(prefix):]
                be = back_at[index]
                value, sd = be.value(other), be.stderr(other)
                if value is None:
                    # the image has no row in the backward chain: comparing by
                    # label would report the relabelling as a gap
                    unpaired.add(k)
                    continue
                vb[k], sb[k] = value, (np.nan if sd is None else sd)
                mapped[k] = (other, hit[1])
        comparable = np.isfinite(sf) & np.isfinite(sb)
        if derived:
            comparable &= np.asarray([set(f.unmeasured[i]) == set(b.unmeasured[j])
                                      for i, j in pairs])
        combined = np.sqrt(np.nan_to_num(sf) ** 2 + np.nan_to_num(sb) ** 2)
        signed = (_angle_difference(vf - vb) if path in angles
                  else _angle_difference(vf - vb, 360.0) if path in dihedrals
                  else vf - vb)
        floor = _noise_floor(vf, vb)
        if measured and not np.any(comparable & (combined > 0.0)) \
                and np.any(np.abs(signed) > floor):
            # no pattern carries an esd in both chains, and the two chains
            # do not agree below the noise floor: the #269 case
            unjudged.append(path)
        for k, (i, j) in enumerate(pairs):
            if k in unpaired:
                continue
            gap = float(signed[k])
            if not (comparable[k] and combined[k] > 0.0 and np.isfinite(gap)):
                size = None
            elif abs(gap) <= floor:
                size = 0.0
            else:
                size = gap / float(combined[k])
            fe = forward.entries[f.positions[i]]
            be = backward.entries[b.positions[j]]
            other, element = mapped.get(k, (None, None))
            out.append(DirectionGap(
                path=path, label=f.labels[i], index=fe.index,
                forward=float(vf[k]), backward=float(vb[k]), gap=gap,
                gap_esd=size, forward_rung=fe.rung, backward_rung=be.rung,
                element=element, backward_path=other))
    # equal sizes keep path order, then series order
    out = _largest_first(out, [g.gap_esd for g in out])
    return out, _path_check_coverage(missing, len(known), unjudged)


def _entry_cost(entry: SeriesEntry) -> tuple[float | None, int | None, int | None]:
    """``entry``'s S_y = Σ w·Δ², its ``n_points`` and its free-parameter count.

    S_y is read back from the entry's ``Statistics`` as
    ``chi2 · max(n_points − n_free_parameters, 1)``, the inverse of
    :func:`~rietx.optimize.statistics.compute_statistics`; ``(None, None,
    None)`` where the entry carries no ``statistics``.  A non-finite χ² (a
    diverged attempt can carry one) is no cost, so it reads ``None`` too: a
    NaN gap compares false both ways and would name a chain at random.
    """
    st = entry.statistics
    if st is None:
        return None, None, None
    dof = max(st.n_points - st.n_free_parameters, 1)
    cost = float(st.chi2) * dof
    return (cost if math.isfinite(cost) else None), st.n_points, st.n_free_parameters


def _direction_costs(forward: SeriesResult,
                     backward: SeriesResult) -> list[DirectionCost]:
    """Each pattern's least-squares cost in both chains, largest gap first.

    The one writer of ``SeriesResult.direction_costs`` (WP-1453, option 1,
    ruled by the maintainer 2026-11-21: "once per pattern beside the
    ``direction_gaps`` rows ... a projection of the costs
    ``series.backward`` already carries, saying which pass is lower and by
    how much").  One row per pattern both chains have an entry for, paired
    by label as :func:`_direction_gaps` pairs them, never by position: a
    chain that failed a pattern is one entry shorter from there on.

    The cost is :func:`_entry_cost`'s S_y.  ``gap`` is forward minus
    backward, so negative is a forward fit with the lower cost, and
    ``gap_over_lower`` is it over the lower cost.  Both are ``None`` where
    either cost is, and where the two fits counted different ``n_points``:
    two sums over different channels are not one quantity.  ``lower`` says
    the sign in words and picks nothing; nothing here thresholds the gap,
    since the noise a gap is read against depends on the pattern, and the
    two free-parameter counts ride beside it because a lower cost at a
    different count is not a better fit (WP-1453 § Context).  Sorted by
    ``|gap_over_lower|``, largest first, ``None`` after every number, ties
    in series order.
    """
    first_in_b: dict[str, SeriesEntry] = {}
    for e in backward.entries:
        first_in_b.setdefault(e.label, e)
    out: list[DirectionCost] = []
    for fe in forward.entries:
        be = first_in_b.get(fe.label)
        if be is None:
            continue
        cf, nf, pf = _entry_cost(fe)
        cb, nb, pb = _entry_cost(be)
        gap = rel = lower = None
        if cf is not None and cb is not None and nf == nb:
            gap = cf - cb
            lower = ("equal" if gap == 0.0 else
                     "forward" if gap < 0.0 else "backward")
            low = min(cf, cb)
            rel = gap / low if low > 0.0 else None
        out.append(DirectionCost(
            label=fe.label, index=fe.index, forward=cf, backward=cb, gap=gap,
            gap_over_lower=rel, lower=lower, forward_n_free=pf,
            backward_n_free=pb, forward_rung=fe.rung, backward_rung=be.rung))
    # stable, so equal sizes keep series order
    out.sort(key=lambda c: (c.gap_over_lower is None,
                            0.0 if c.gap_over_lower is None
                            else -abs(c.gap_over_lower)))
    return out


def refine_sequential(patterns: Sequence[PatternData],
                      structure: Structure | Refinement,
                      instrument: Instrument | None = None, *,
                      carry: Sequence[str] = ("*",),
                      carry_hkl_intensities: bool = True,
                      backend: str = "numpy", solver: str = DEFAULT_SOLVER,
                      history: bool | str | Path = False,
                      **kw) -> SeriesResult:
    """One-shot functional API for a warm-started series.

    Parameters
    ----------
    patterns
        The patterns, in the order the chain walks them. Each must be on a 2θ axis; a
        time-of-flight pattern is refused before the first fit.
    structure
        The phases the first pattern starts from, or the :class:`Refinement` of a finished
        fit, whose ties and named variables then hold on every pattern. The object passed
        in never changes.
    instrument
        The instrument every pattern was measured on, which never changes either. Left
        out beside a ``Refinement``, which brings its own.
    carry
        Globs over the parameter dot-paths naming the values that pass from one
        pattern's answer to the next one's start. A parameter that none matches starts
        every pattern at the value in ``structure`` or ``instrument``. The default
        passes them all.
    carry_hkl_intensities
        ``True`` starts each Le Bail or Pawley pattern from the last accepted pattern's
        reflection intensities. ``False`` extracts them afresh. It does nothing in a
        Rietveld fit.
    backend
        What computes the derivatives, as for :class:`Refinement`.
    solver
        The driver, ``"lm"`` or ``"trf"``, as for :class:`Refinement`.
    history
        A directory to write each pattern's stage history to, one ``<label>.jsonl`` per
        fit. One that already holds a log this series would write is refused. ``False``
        keeps none, and ``True`` keeps them in memory, where this call loses them.
    **kw
        Passed on to ``SequentialRefinement.fit``: the series coordinate ``x``, the
        ``mode``, the ``plan``, ``direction`` and the rest, described in [Sequential
        refinement](series.md#arguments-of-fit). ``events`` and ``cancel`` act on each
        pattern in turn, and a cancelled series returns the patterns it finished.

    Notes
    -----
    ``refine_sequential(patterns, structure, instrument, x=temperatures)``, or
    ``refine_sequential(patterns, ref, x=temperatures)`` from a finished fit.
    :class:`SequentialRefinement` says what a series takes from one.
    Keyword arguments beyond ``carry``/``carry_hkl_intensities``/``backend``/
    ``solver``/``history`` go to :meth:`SequentialRefinement.fit`.
    """
    series = SequentialRefinement(structure, instrument, carry=carry,
                                  carry_hkl_intensities=carry_hkl_intensities,
                                  backend=backend, solver=solver, history=history)
    return series.fit(patterns, **kw)
