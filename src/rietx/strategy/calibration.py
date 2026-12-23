"""Whether ``instrument_calibrate`` refines the wavelength (WP-2358 R3).

A wavelength is worth refining where a monochromator sets it and something
else states the length scale.  On a tube it is a physical constant, so an
instrument built from an anode's name carries it fixed.  Against a cell nobody
has stated it is not measurable: Bragg's law gives λ/a alone.  So the preset
lists λ, a fixed one stays fixed, and :func:`settle_wavelength` takes an
undecided one out where some cell is not fixed (ruled 2026-12-23).  Every
calibration says which happened: ``WAVELENGTH_CALIBRATION`` for a refined λ,
``HOLD_BLOCKED_PLAN`` for one the caller fixed, and ``WAVELENGTH_HELD`` for one
left out.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from ..schemas.common import Diagnostic, Mode, phase_modes
from ..schemas.structure import is_scaffold_phase
from .staged import PRIMARY_WAVELENGTH, RefinementPlan

if TYPE_CHECKING:
    from ..params.vector import ParameterTable
    from ..schemas.structure import Structure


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


def without_wavelength(plan: RefinementPlan) -> RefinementPlan:
    """``plan`` with λ taken out of every stage."""
    return replace(plan, stages=[
        replace(s, turn_on=[g for g in s.turn_on if g != PRIMARY_WAVELENGTH])
        for s in plan.stages])


def settle_wavelength(plan: RefinementPlan, table: "ParameterTable",
                      ) -> tuple[RefinementPlan, Diagnostic | None]:
    """``plan`` as this instrument runs it, and what to say of a λ it leaves out.

    Only for ``instrument_calibrate`` as registered, by its name or its
    expansion.  A plan of the caller's own runs as given.  A λ the caller fixed
    stays in the plan, since the stage passes over it and ``HOLD_BLOCKED_PLAN``
    says so, and one they set to refine stays too.  A time-of-flight bank has
    no λ.
    """
    if plan != RefinementPlan.instrument_calibrate():
        return plan, None
    row = next((e for e in table.entries if e.path == PRIMARY_WAVELENGTH), None)
    if row is None:
        return without_wavelength(plan), None
    if table.setting(PRIMARY_WAVELENGTH) is not None:
        return plan, None
    cells = _cells_not_fixed(table)
    if not cells:
        return plan, None
    return without_wavelength(plan), wavelength_held_diagnostic(row.value, cells)


def settle_joint_wavelengths(plan: RefinementPlan, tables: "list[ParameterTable]",
                             ) -> tuple[RefinementPlan, Diagnostic | None]:
    """:func:`settle_wavelength` over a joint fit, which refines no undecided λ.

    Every pattern is asked, since a tube beside a beamline leaves one of the
    two open.  The first undecided λ is the one the finding quotes.
    """
    if plan != RefinementPlan.instrument_calibrate():
        return plan, None
    undecided = [e.value for t in tables for e in t.entries
                 if e.path == PRIMARY_WAVELENGTH and t.setting(e.path) is None]
    if not undecided:
        return plan, None
    return without_wavelength(plan), wavelength_held_diagnostic(undecided[0], [])


def check_calibrant(plan: RefinementPlan, structure: "Structure",
                    mode: Mode) -> None:
    """Refuse a Rietveld calibration on a phase that states no atoms.

    Such a phase carries one placeholder atom
    (:func:`~rietx.schemas.structure.lebail_scaffold`), and intensities
    calculated from it are not the standard's.
    """
    if plan != RefinementPlan.instrument_calibrate():
        return
    for phase, how in zip(structure.phases, phase_modes(structure, mode),
                          strict=True):
        if how == "rietveld" and is_scaffold_phase(phase):
            raise ValueError(
                f"phase {phase.name!r} states a cell and no atoms, so a "
                "Rietveld calibration has no intensities to calculate. Pass "
                "mode='pawley', which refines them")


def wavelength_held_diagnostic(wavelength: float, cells: list[str]) -> Diagnostic:
    """``WAVELENGTH_HELD``: a calibration left an undecided λ where it was.

    ``cells`` is empty in a joint fit.  A warning, since a wavelength wrong by
    some fraction moves every cell later refined against the profile by it,
    and no residual shows it.
    """
    stayed = f"The calibration held the wavelength at {wavelength:.6f} Å"
    if not cells:
        return Diagnostic(
            level="warning", code="WAVELENGTH_HELD", where=[PRIMARY_WAVELENGTH],
            value=wavelength,
            message=f"{stayed}: instrument_calibrate refines no wavelength in "
                    "a joint fit.",
            suggestion="Calibrate each instrument on its own pattern with "
                       "Refinement.fit.")
    return Diagnostic(
        level="warning", code="WAVELENGTH_HELD", where=[PRIMARY_WAVELENGTH, *cells],
        value=wavelength,
        message=f"{stayed}, because no fixed cell measures it: "
                f"{', '.join(cells)} {'is' if len(cells) == 1 else 'are'} not "
                "fixed. An error in the wavelength moves every cell refined "
                "against this instrument by the same fraction.",
        suggestion="Set the standard's cell to its certified value, fix it "
                   "with ref.set_vary('phases.*.cell.*', False), and fit "
                   "again. rx.Structure.from_standard fixes it for you.")
