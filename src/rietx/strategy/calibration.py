"""Whether ``instrument_calibrate`` refines the wavelength (WP-2358 R3).

A wavelength is worth refining where a monochromator sets it and something
else states the length scale.  On a tube it is a physical constant, so an
instrument built from an anode's name carries it fixed.  Against a cell nobody
has stated it is not measurable: Bragg's law gives λ/a alone.  So the preset
lists λ, a fixed one stays fixed, and :func:`settle_wavelength` takes an
undecided one out where some cell is not fixed (ruled 2026-12-23) or where it is
a tube's.

The result says what happened wherever the answer could have differed:
``WAVELENGTH_CALIBRATION`` for a refined λ, ``HOLD_BLOCKED_PLAN`` for a typed
one the caller fixed, and ``WAVELENGTH_HELD`` for one left out.  A tube's fixed
line is the same on every laboratory calibration, so no finding names it (ruled
2026-10-23, ``docs/rulings.md``) and ``StageResult.blocked_by_hold`` keeps it.

**Every phase's cell must be fixed, for now.**  The preset never frees a cell,
so an undecided one sits at its typed value and would pull λ towards it.  One fixed
phase is enough where a plan frees the other phases' cells beside λ, which the
parameter table admits (WP-2148) and this preset does not do.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from ..schemas.common import Diagnostic, Mode, phase_modes
from ..schemas.instrument import _is_a_tubes
from ..schemas.structure import is_scaffold_phase
from .refit import _collapse
from .staged import PRIMARY_WAVELENGTH, RefinementPlan, Stage

if TYPE_CHECKING:
    from ..params.multi import MultiParameterTable
    from ..params.vector import ParameterTable
    from ..schemas.instrument import Instrument
    from ..schemas.structure import Structure


class Settled(NamedTuple):
    """A plan as this instrument runs it, and what the result says of its λ."""

    plan: RefinementPlan
    #: ``WAVELENGTH_HELD`` for an undecided λ left out, or ``None``
    note: Diagnostic | None = None
    #: a tube's fixed wavelengths, which ``HOLD_BLOCKED_PLAN`` does not name
    tube: frozenset[str] = frozenset()


def _is_calibration(plan: RefinementPlan) -> bool:
    """Does ``plan`` free what ``instrument_calibrate`` frees, in its order?

    Asked of the stages' ``turn_on`` lists, so a changed iteration budget or
    tolerance leaves it the preset.  So does the one stage a series' warm
    pattern makes of it.  A plan that frees anything else is the caller's own.
    """
    preset = RefinementPlan.instrument_calibrate()
    lists = [list(s.turn_on) for s in plan.stages]
    return any(lists == [s.turn_on for s in p.stages]
               for p in (preset, _collapse(preset)))


def _cells_not_fixed(table: "ParameterTable") -> list[str]:
    """The cell rows the caller has not fixed, each one the data could still set.

    A row tied to another by symmetry follows it and is not asked.  One the
    caller tied to something else is as undecided as what it follows.
    """
    out = []
    for e in table.entries:
        if ".cell." not in e.path or not e.path.startswith("phases.") or e.locked:
            continue
        cell = e.path.rpartition(".")[0]
        asked = ([e.path] if e.tie is None
                 else [p for p, _ in e.tie.terms if p.rpartition(".")[0] != cell])
        if any(table.setting(p) is not False for p in asked):
            out.append(e.path)
    return out


def _listing(plan: RefinementPlan, wavelengths: list[str]) -> RefinementPlan:
    """``plan`` with ``wavelengths`` where its stages list λ."""
    return replace(plan, stages=[
        replace(s, turn_on=[p for g in s.turn_on
                            for p in (wavelengths if g == PRIMARY_WAVELENGTH else [g])])
        for s in plan.stages])


def _settled(plan: RefinementPlan, table: "ParameterTable",
             instrument: "Instrument") -> Settled:
    if all(e.path != PRIMARY_WAVELENGTH for e in table.entries):
        return Settled(_listing(plan, []))        # a time-of-flight bank
    setting, tube = table.setting(PRIMARY_WAVELENGTH), _is_a_tubes(instrument.source)
    if setting is not None:
        return Settled(plan, tube=frozenset(
            [PRIMARY_WAVELENGTH] if tube and not setting else []))
    if tube:
        return Settled(_listing(plan, []))
    cells = _cells_not_fixed(table)
    if not cells:
        return Settled(plan)
    n = len({c.split(".")[1] for c in (e.path for e in table.entries)
             if c.startswith("phases.")})
    return Settled(_listing(plan, []), wavelength_held_diagnostic(
        instrument.source.primary_wavelength, cells, mixture=n > 1))


def settle_wavelength(plan: RefinementPlan, table: "ParameterTable",
                      instrument: "Instrument") -> Settled:
    """``plan`` as this instrument runs it, and what to say of a λ it leaves out.

    Only for ``instrument_calibrate``, by its name, its expansion or a copy
    that changes no stage's ``turn_on``.  A plan whose ``turn_on`` lists differ
    is the caller's own and runs as given.  A λ the caller fixed stays in the
    plan, since the stage passes over it and records it, and one they set to
    refine stays too.

    An undecided λ is a tube's where the source's lines equal a tabulated
    anode's exactly: a file saved before an anode's name fixed them, or that
    very number typed.  It is left out like a fixed one, without a finding.
    """
    return _settled(plan, table, instrument) if _is_calibration(plan) else Settled(plan)


def settle_stage(stage: Stage, table: "ParameterTable", instrument: "Instrument",
                 ) -> tuple[Stage, Diagnostic | None, frozenset[str]]:
    """:func:`settle_wavelength` for one stage run by hand.

    The stage of the preset that lists λ, by its ``turn_on``.  A λ an earlier
    stage left free is the caller's choice and stays free.
    """
    own = next(s.turn_on for s in RefinementPlan.instrument_calibrate().stages
               if PRIMARY_WAVELENGTH in s.turn_on)
    if list(stage.turn_on) != own or PRIMARY_WAVELENGTH in table.free_paths:
        return stage, None, frozenset()
    plan, note, tube = _settled(RefinementPlan(stages=[stage]), table, instrument)
    return plan.stages[0], note, tube


def settle_joint_wavelengths(plan: RefinementPlan, mtable: "MultiParameterTable",
                             ) -> Settled:
    """:func:`settle_wavelength` over a joint fit, which refines no undecided λ.

    Every pattern is asked, since a tube beside a beamline leaves one of the
    two open.  Only an undecided λ is left out: one the caller set to refine on
    its own pattern still refines, against the ones that stay.
    """
    if not _is_calibration(plan):
        return Settled(plan)
    listed, undecided, tubes = [], {}, []
    for h, (table, ins) in enumerate(zip(mtable.tables, mtable.instruments, strict=True)):
        if all(e.path != PRIMARY_WAVELENGTH for e in table.entries):
            continue
        path = mtable._canonical(h, PRIMARY_WAVELENGTH)
        setting, tube = table.setting(PRIMARY_WAVELENGTH), _is_a_tubes(ins.source)
        if setting is not None:
            listed.append(path)
            if tube and not setting:
                tubes.append(path)
        elif not tube:
            undecided[path] = ins.source.primary_wavelength
    return Settled(_listing(plan, listed),
                   wavelength_held_in_joint_diagnostic(undecided) if undecided else None,
                   frozenset(tubes))


def check_calibrant(plan: RefinementPlan, structure: "Structure",
                    mode: Mode) -> None:
    """Refuse a Rietveld calibration on a phase that states no atoms.

    Such a phase carries one placeholder atom
    (:func:`~rietx.schemas.structure.lebail_scaffold`), and intensities
    calculated from it are not the standard's.
    """
    if not _is_calibration(plan):
        return
    for phase, how in zip(structure.phases, phase_modes(structure, mode),
                          strict=True):
        if how == "rietveld" and is_scaffold_phase(phase):
            raise ValueError(
                f"phase {phase.name!r} states a cell and no atoms, so a "
                "Rietveld calibration has no intensities to calculate. Pass "
                "mode='pawley', which refines them")


def wavelength_held_diagnostic(wavelength: float, cells: list[str], *,
                               mixture: bool) -> Diagnostic:
    """``WAVELENGTH_HELD``: a calibration left an undecided λ where it was.

    A warning, since a wavelength wrong by some fraction moves every cell later
    refined against the profile by it, and no residual shows it.  ``mixture``
    says the fit holds several phases.  Fixing every cell would then fix the
    sample's at a guess, so the advice is to calibrate on the standard alone.
    """
    shown = ", ".join(cells[:5]) + ("…" if len(cells) > 5 else "")
    refine = ("To refine it, calibrate on the standard alone, with its cell fixed at "
              "the certified value, as rx.Structure.from_standard builds it. "
              if mixture else
              "To refine it, set the standard's cell to its certified value and fix "
              "it (vary=False), or build the standard with rx.Structure.from_standard. ")
    return Diagnostic(
        level="warning", code="WAVELENGTH_HELD", where=[PRIMARY_WAVELENGTH, *cells],
        value=wavelength,
        message=f"The calibration kept the wavelength at {wavelength:.6f} A and did "
                f"not refine it, because {shown} {'is' if len(cells) == 1 else 'are'} "
                "not fixed. An error in the wavelength moves every cell refined with "
                "this instrument by the same fraction.",
        suggestion=refine + "If the wavelength is already known, fix it: "
                   "ref.set_vary('instrument.source.lines.*.wavelength', False).")


def wavelength_held_in_joint_diagnostic(undecided: dict[str, float]) -> Diagnostic:
    """``WAVELENGTH_HELD`` in a joint fit: every undecided λ, by its pattern's path."""
    one = len(undecided) == 1
    values = ", ".join(f"{lam:.6f} A in pattern {path.split('.')[1]}"
                       for path, lam in undecided.items())
    return Diagnostic(
        level="warning", code="WAVELENGTH_HELD", where=list(undecided),
        # no one number where several patterns are named
        value=next(iter(undecided.values())) if one else None,
        message=f"The calibration kept {'a wavelength' if one else 'the wavelengths'} "
                f"at {values} and did not refine {'it' if one else 'them'}, because "
                "instrument_calibrate refines no undecided wavelength in a joint fit. "
                "An error in a wavelength moves every cell refined with that "
                "instrument by the same fraction.",
        # the undecided ones by name: a glob would also fix one set to refine
        suggestion="To refine one, calibrate that instrument on its own pattern with "
                   f"Refinement.fit. If {'it is' if one else 'they are'} already known, fix "
                   f"{'it' if one else 'them'}: joint.set_vary({list(undecided)}, False).")
