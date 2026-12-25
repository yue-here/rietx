"""Add, replace and delete one phase of an open project (WP-2378).

``GuiSession.structure_phase`` and ``structure_phase_delete`` hand the changed
structure to ``Refinement.edit``, which carries ties, restraints and refine
ticks onto each phase by its name.  This module holds what that needs first: a
name no other phase has, a starting scale, and the refusals.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import numpy as np

from ..params.vector import ParameterTable
from ..schemas.structure import Phase, Structure
from . import method

if TYPE_CHECKING:
    from ..project import Project

#: what makes a phase magnetic or modulated, in words
_NOT_YET = {"magnetic_symmetry": "a magnetic structure",
            "propagation_vector": "a propagation vector",
            "distortion_modes": "distortion modes"}
_PHASE_NUMBER = re.compile(r"^phases\.(\d+)(?=\.|$)")


def refused(phase: Phase, verb: str) -> str | None:
    """Why the window does not ``verb`` this phase, or ``None``."""
    for field, words in _NOT_YET.items():
        if getattr(phase, field) is not None:
            return (f"{phase.name} has {words}, and the window cannot {verb} such a "
                    "phase yet. Use ref.edit(structure=…) in Python")
    return None


def unlike(name: str, taken: list[str]) -> str:
    """``name``, or ``name_2``, ``name_3`` and so on where a phase has it."""
    out, k = name, 2
    while out in taken:
        out, k = f"{name}_{k}", k + 1
    return out


def starting_scale(project: Project, structure: Structure, i: int) -> float | None:
    """The scale at which phase ``i`` best fits what the others leave over.

    The pattern is linear in a phase's scale, so with everything else held at
    ``structure``'s values one weighted least-squares step solves for it
    exactly.  It is 0 where the best value would be negative.  ``None`` for a
    phase whose scale no fit moves (Le Bail, Pawley) or with no line in range.

    A CIF states no scale, and the schema's 1 is far off: on a CPD-1H pattern
    the third phase refines to 0.0083.  Left at 1 and not ticked, it drove the
    scale of a ticked neighbour to 0.
    """
    from . import preview  # it imports the session's GuiError

    methods = method.methods(structure, project.doc.mode)
    if methods is None or methods[i] != "rietveld":
        return None
    ref = project.refinement
    lebail = None
    if "pawley" in methods and ref.history is not None and ref._head_id is not None:
        lebail = [r for r in ref.history[ref._head_id].state.reflections
                  if r.phase_index != i]
    trial = structure.model_copy(deep=True)
    trial.phases[i].scale.value = 1.0
    model = preview._compile(project, trial, ref.instrument, lebail, preview._cut(ref))
    table = ParameterTable(trial, ref.instrument)
    y, _, parts = model.evaluate_parts(table.decode(table.x0()))
    part = np.asarray(parts[i], dtype=np.float64) / model.sigma
    rest = (np.asarray(model.y_obs) - np.asarray(y)) / model.sigma + part
    size = float(part @ part)
    return max(float(part @ rest) / size, 0.0) if size > 0 else None


def numbered_globs(plan, i: int) -> list[str]:
    """The globs of ``plan`` that name phase ``i`` or a later one by its number."""
    out = []
    for stage in plan.stages if plan is not None else ():
        for value in stage.model_dump().values():
            for glob in value if isinstance(value, list) else ():
                m = _PHASE_NUMBER.match(glob) if isinstance(glob, str) else None
                if m and int(m[1]) >= i and glob not in out:
                    out.append(glob)
    return out
