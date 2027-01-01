"""How each phase's intensities are fitted, and the switch between ways (WP-2393).

A phase is fitted from its structure (Rietveld), or its intensities are refined
one by one (Pawley).  ``Phase.intensities`` says which, in the model, so a
switch is a history step and a checkout takes it back.  ``ProjectDoc.mode`` is
the older setting for the whole fit, and no checkout restores it.  Adopting a
cell and typing one therefore mark the phase and leave the mode at
``"rietveld"``.

Two readings of the pair are in use, and each caller wants one of them:

- *the whole-fit mode*, ``doc.mode``, is what ``fit`` and ``phase_modes`` take;
- *the effective method*, :func:`project_method`, is what the project does:
  Pawley when every phase is.  A plan's name is resolved under it
  (:func:`plan_mode`), so a project whose every phase is marked runs Pawley's
  stages as one in ``mode="pawley"`` does.

Nothing here knows HTTP or commits a step.  The session does both.
"""

from __future__ import annotations

from collections.abc import Iterable

from ..crystallography.twins import numbering_moves
from ..history.tree import RefinementTree
from ..refine import Refinement, mode_fixed_column
from ..schemas.common import Mode, phase_modes
from ..schemas.history import HistoryNode
from ..schemas.modulation import modulated_outside_pawley
from ..schemas.plan import PlanSpec
from ..schemas.project import ProjectDoc
from ..schemas.structure import (
    Structure,
    fitted_without_atoms,
    is_scaffold_phase,
    needs_atoms,
)
from ..strategy.staged import PLAN_INFO, resolve_plan

#: The two ways the switch offers, as the route spells them.
METHODS: tuple[str, ...] = ("rietveld", "pawley")

#: Why a phase with a cell and no atoms cannot be fitted by Rietveld.
NO_ATOMS = "This phase has a cell and no atoms. Add them from a CIF."

#: Why a modulated phase cannot be fitted by Rietveld (WP-2420).
MODULATED = ("This phase has a modulation, and only a Pawley fit refines it: the atoms "
             "give its satellites no intensity.")

#: Why a bare cell cannot be given back a modulated phase's atoms: they come back
#: with the modulation, on Pawley (WP-2420).
MODULATED_BEFORE = ("The atoms of this phase are in step {step}, where it has a modulation, "
                    "and a phase with a modulation is fitted by Pawley alone. Go to that step "
                    "in the history to have the atoms back, and remove the modulation there "
                    "for a Rietveld fit.")

#: The ``ui`` key holding the Rietveld preset a switch to Pawley put aside.
PLAN_KEY = "rietveld_plan"

_LEBAIL = ("This project is fitted by Le Bail as a whole, and its phases have no "
           "method of their own. Change the mode in the Text tab first.")
_EXTRACTED = ("This phase holds a table of extracted intensities, and changing its "
              "method would drop that table.")


def project_method(structure: Structure, mode: str) -> str:
    """What the project does with ``mode`` as its whole-fit setting:
    ``"rietveld"``, ``"pawley"``, ``"lebail"``, or ``"mixed"``.

    The one definition of the effective method.  It is Pawley when every phase
    is, and mixed when some are.  A phase holding extracted intensities counts
    with the Rietveld ones, since its scale refines.
    """
    if mode != "rietveld":
        return mode
    pawley = [m == "pawley" for m in phase_modes(structure, "rietveld")]
    if pawley and all(pawley):
        return "pawley"
    return "mixed" if any(pawley) else "rietveld"


def plan_mode(structure: Structure, mode: str) -> Mode:
    """The mode a plan's name is resolved and read under: the effective method,
    with a mixed project read as the Rietveld fit it runs in."""
    method = project_method(structure, mode)
    return "rietveld" if method == "mixed" else method  # type: ignore[return-value]


def methods(structure: Structure, mode: str) -> list[str] | None:
    """Each phase's method in a fit of ``mode``, or ``None`` where the two do
    not go together."""
    try:
        return list(phase_modes(structure, mode))  # type: ignore[arg-type]
    except ValueError:
        return None


def changed(before: Structure, mode_before: str, after: Structure,
            mode_after: str) -> dict[str, str]:
    """Phase name -> its method after, for each phase of both that changes it."""
    was = methods(before, mode_before) or [None] * len(before.phases)
    now = methods(after, mode_after) or []
    then = {ph.name: m for ph, m in zip(before.phases, was)}
    return {ph.name: m for ph, m in zip(after.phases, now)
            if ph.name in then and then[ph.name] != m}


def conflict(structure: Structure, mode: str) -> str | None:
    """Why this model cannot be fitted under ``mode``, or ``None``.

    ``phase_modes``, ``refine._refuse_without_atoms`` and
    ``refine._refuse_modulation_outside_pawley`` refuse the same pairs at the
    fit, in the python API's words.
    """
    if mode == "rietveld":
        bare = fitted_without_atoms(structure, "rietveld")
        if bare:
            return (f"{_named(bare)} a cell and no atoms, and cannot be refined in "
                    "rietveld mode; add the atoms from a CIF, or fit by Pawley")
        return modulation_conflict(structure, mode)
    held = [ph.name for ph in structure.phases if ph.intensities == "extracted"]
    if held and mode in ("lebail", "pawley"):
        return (f"{_named(held)} extracted intensities, which a fit in {mode} mode "
                "would refine again; keep the mode 'rietveld'")
    marked = [ph.name for ph in structure.phases if ph.intensities == "pawley"]
    if marked and mode == "lebail":
        # a phase with a modulation has no Rietveld to be switched to (WP-2420)
        way_out = ("" if any(ph.modulation is not None for ph in structure.phases
                             if ph.intensities == "pawley")
                   else ", or switch it to Rietveld first")
        return (f"Le Bail and Pawley do not mix in one fit, and {', '.join(map(repr, marked))} "
                "is set to Pawley; keep the mode 'rietveld', which fits it by "
                f"Pawley{way_out}")
    return modulation_conflict(structure, mode)


def modulation_conflict(structure: Structure, mode: str) -> str | None:
    """:func:`conflict`'s answer about modulated phases alone (WP-2420), which the
    preview reads too: it draws a phase with no atoms, and not a modulated one
    without its satellites."""
    modulated = modulated_outside_pawley(structure, mode)
    if not modulated:
        return None
    why = ("whose q Le Bail leaves near the value it starts from" if mode == "lebail"
           else "whose satellites get no intensity from the atoms")
    return (f"{_named(modulated)} a modulation, {why}, and cannot be refined in {mode} mode; "
            + ("fit by Pawley" if mode == "rietveld" else "set the mode 'pawley'"))


def _named(names: list[str]) -> str:
    quoted = ", ".join(map(repr, names))
    return f"phase {quoted} has" if len(names) == 1 else f"phases {quoted} have"


def marked(structure: Structure, method: str, only: int | None = None) -> Structure:
    """A copy with its phases, or phase ``only``, set to ``method``.  A phase
    holding extracted intensities is left as it is."""
    out = structure.model_copy(deep=True)
    for i, phase in enumerate(out.phases):
        if phase.intensities != "extracted" and only in (None, i):
            phase.intensities = "pawley" if method == "pawley" else "structure"
    return out


def unconverted(structure: Structure, mode: str) -> bool:
    """Whether the project's Pawley is the old whole-fit setting alone, which a
    switch turns into a mark on every phase first."""
    return mode == "pawley" and any(ph.intensities == "structure"
                                    for ph in structure.phases)


def restorable(tree: RefinementTree, head: str) -> HistoryNode | None:
    """The last step up the first-parent line whose phases all have atoms."""
    for node in reversed(tree.lineage(head)):
        phases = node.state.structure.phases
        if phases and not any(map(needs_atoms, phases)):
            return node
    return None


def choices(structure: Structure, mode: str, tree: RefinementTree,
            head: str) -> list[dict]:
    """Each phase's method and which of the two it can be switched to.

    ``restores_from`` is the step a switch to Rietveld would bring the atoms
    back from.  The history is walked once, and only where a phase has none.
    """
    back = (restorable(tree, head) if any(map(needs_atoms, structure.phases))
            else None)
    out = []
    for i, phase in enumerate(structure.phases):
        why, source = None, None
        if mode == "lebail":
            now, why = "lebail", _LEBAIL
        elif phase.intensities == "extracted":
            now, why = "extracted", _EXTRACTED
        else:
            now = "pawley" if "pawley" in (mode, phase.intensities) else "rietveld"
        to_rietveld = why
        if why is None and phase.modulation is not None:
            to_rietveld = MODULATED
        elif why is None and needs_atoms(phase):
            if back is None:
                to_rietveld = NO_ATOMS
            elif any(ph.modulation is not None
                     for ph in back.state.structure.phases[i:i + 1]):
                to_rietveld = MODULATED_BEFORE.format(step=back.id)
            else:
                source = back.id
        out.append({"phase": i, "method": now, "choices": {
            "rietveld": {"available": to_rietveld is None, "reason": to_rietveld,
                         "restores_from": source},
            "pawley": {"available": why is None, "reason": why}}})
    return out


def ticks(ref: Refinement, head: str, target: Structure, phases: Iterable[int],
          *, whole: bool) -> list[str]:
    """The paths of ``phases`` that were ticked when each was last fitted from
    its structure, in ``target``'s numbering.

    A staged Pawley fit unticks the rows it holds, so they are read from the
    last step up the first-parent line where the phase, by place and name, was
    a Rietveld one.  ``whole`` takes every row of the phase, for one an Adopt
    replaced; without it the rows Pawley holds are enough, a variable that
    moves nothing else included.  The answer is what was ticked, so the caller
    drops what the model now lacks, holds or still has ticked.
    """
    line = list(reversed(ref.history.lineage(head)))
    found: list[str] = []
    for i in phases:
        name = target.phases[i].name
        node = next((n for n in line if _from_structure(n, i, name)), None)
        if node is None:
            continue
        was = ref._trial(record=False)
        was._restore_state(node.state)
        table = was._working_table()
        reach = table.column_reach()
        modes = ["pawley" if k == i else "rietveld"
                 for k in range(len(was.structure.phases))]
        moves = numbering_moves(was.structure, target, placed=False)
        for path in table.free_paths:
            if not (mode_fixed_column(reach.get(path, [path]), modes)
                    or (whole and path.startswith(f"phases.{i}."))):
                continue
            # a site whose symmetry changed since has other directions
            new = None if path in moves else moves.renumber(path)
            if new is not None and new not in found:
                found.append(new)
    return found


def _from_structure(node: HistoryNode, i: int, name: str) -> bool:
    state = node.state
    phases = state.structure.phases
    return (state.mode == "rietveld" and i < len(phases) and phases[i].name == name
            and not needs_atoms(phases[i])
            and phase_modes(state.structure, "rietveld")[i] == "rietveld")


def follow_plan(doc: ProjectDoc, was: Mode, now: Mode, *, geometry_was: str,
                geometry: str, modulated_was: bool = False,
                modulated: bool = False) -> bool:
    """Expand ``doc``'s stored preset again once the effective method has gone
    from ``was`` to ``now``, or the instrument's geometry from
    ``geometry_was`` to ``geometry``, or a phase has its first modulation
    (``modulated_was`` to ``modulated``, WP-2420), whose vector a preset stored
    before that leaves out; ``True`` when the plan changed.

    Left alone, Pawley's stages would run on a Rietveld phase and never free
    its scale, and a capillary's would run on a flat plate and refine the zero
    in place of the specimen displacement (WP-2369).  A preset that is not for ``now`` gives way to the default one,
    and its name is kept under :data:`PLAN_KEY` so that a switch back to
    Rietveld brings it back.  An edited plan, and no plan, stay as they are.
    """
    if doc.plan is None or (was, geometry_was, modulated_was) == (now, geometry, modulated):
        return False
    kept = doc.ui.get(PLAN_KEY)
    if now == "rietveld" and was != now:
        doc.ui.pop(PLAN_KEY, None)
    # the plan is still the one that stood in for the kept preset
    stands_in = kept in PLAN_INFO and doc.plan._runs_as(PlanSpec.from_plan(
        resolve_plan("mccusker_default", was, geometry_was)), was, modulated_was)
    name = ("mccusker_default" if stands_in
            else doc.plan.preset_name(was, geometry_was, modulated_was))
    if name is None:
        return False
    if now not in PLAN_INFO[name].modes:
        if was == "rietveld":
            doc.ui[PLAN_KEY] = name
        name = "mccusker_default"
    if stands_in and now == "rietveld" and was != now:
        name = kept
    new = PlanSpec.from_plan(resolve_plan(name, now, geometry))
    if new == doc.plan:
        return False
    doc.plan = new
    return True


def restored(source: Structure, current: Structure) -> Structure:
    """``source``'s phases fitted by Rietveld, then the phases of ``current``
    that were added since: those with atoms, under a name ``source`` lacks.  A
    modulated phase stays on Pawley, the one method that fits it (WP-2420), and
    a phase with a held table keeps it, as :func:`marked` leaves it."""
    out = marked(source, "rietveld")
    for phase in out.phases:
        if phase.modulation is not None and phase.intensities != "extracted":
            phase.intensities = "pawley"
    names = {ph.name for ph in out.phases}
    out.phases.extend(ph.model_copy(deep=True) for ph in current.phases
                      if ph.name not in names and not is_scaffold_phase(ph))
    return out
