"""The caller's ties, stated on a magnetic trial's own rows (#2623).

``solve_magnetic`` restates one phase of a nuclear fit in a magnetic group.  A
tie the caller declared (:meth:`~rietx.refine.Refinement.tie`) is part of the
model the pattern was fitted with, so every trial and its nuclear reference
keep it, and one that cannot be stated there is refused, never dropped
(:class:`TieNotCarried`).

At k = 0 the phase keeps its atoms and its cell, so a tie is carried as it was
written.  At k ≠ 0 the child has its own cell and its own atoms, and each
parent row becomes one or more child rows times a factor (:func:`_images`):

=====================  =====================================================
parent row             child row
=====================  =====================================================
``atoms.j.occ, biso``  the same row of every child atom of atom ``j``
``atoms.j.dof.k``      the one DOF of each child atom that the parent's
                       displacement moves, where there is one
``scale``              the child's, 1/|det P|² of the parent's
``cell.*``             ``parent_cell.cell.*``: the child's cell is stated
                       through the parent's
the isotropic widths,  the same row (``crystallography.carrier``)
extinction, March r
=====================  =====================================================

A tie binds **every** child atom its parent atom becomes, as a bound the
caller stated does (``crystallography.carrier``): in the parent, B(Mn) = B(Fe)
says that two atoms share one number, so all the child atoms of both share it.
Where the source splits, its child rows are therefore tied to the first.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field, replace

import numpy as np

from ..schemas.params import TieSpec

#: rows of a phase that ``crystallography.carrier`` hands the child unchanged
_UNCHANGED = ("lor_size", "lor_strain", "gauss_size", "gauss_strain",
              "extinction", "preferred_orientation.r")
_ATOM_ROW = re.compile(r"atoms\.(\d+)\.(occ|biso|dof\.\d+)")
_CELL_ROW = re.compile(r"cell\.\w+")

#: How far a displacement of the parent may be from the span of the child's
#: DOFs, and a coefficient from zero, relative to the largest: rounding only,
#: since both bases and the transform are exact rationals.
_ROUNDING = 1e-9


class TieNotCarried(ValueError):
    """A tie the caller declared that a magnetic trial cannot state."""


@dataclass(frozen=True)
class CarriedTies:
    """The nuclear fit's ties and the named variables they read or set."""

    ties: dict[str, TieSpec] = field(default_factory=dict)
    variables: dict = field(default_factory=dict)
    #: on a child: a target there → the declared target it was carried from
    declared: dict[str, str] = field(default_factory=dict)

    def reach(self, ip: int) -> list[str]:
        """The targets of the ties that name a row of phase ``ip``."""
        own = f"phases.{ip}."
        return [t for t, spec in self.ties.items()
                if t.startswith(own) or any(p.startswith(own) for p, _c in spec.terms)]

    def names_cell(self, ip: int) -> bool:
        """Whether a tie names a cell row of phase ``ip``."""
        return self._names(f"phases.{ip}.cell.*")

    def names_coordinates(self, ip: int) -> bool:
        """Whether a tie names a displacement of an atom of phase ``ip``."""
        return self._names(f"phases.{ip}.atoms.*.dof.*")

    def _names(self, glob: str) -> bool:
        return any(fnmatch.fnmatchcase(p, glob) for t, spec in self.ties.items()
                   for p in (t, *(q for q, _c in spec.terms)))

    def at(self, refinement) -> "CarriedTies":
        """These ties with the variables where ``refinement``'s fit left them,
        for a fit that starts from its structure."""
        return replace(self, variables={n: refinement._variables[n]
                                        for n in self.variables})

    def key(self) -> tuple:
        """Hashable, for a cache of fits that differ by their ties."""
        return tuple((t, spec.model_dump_json()) for t, spec in self.ties.items())


def declared_ties(refinement) -> CarriedTies:
    """The ties in force on ``refinement``, with the variables they name.

    In force, not merely registered: a tie symmetry has since taken over holds
    nothing in the nuclear fit either (``Refinement._apply_ties``).
    """
    from ..params.expression import Expression
    from ..params.vector import VAR_PREFIX

    refinement._working_table()
    ties = {t: spec for t, spec in refinement._ties.items()
            if t in refinement._applied_ties}
    named: set[str] = set()
    for target, spec in ties.items():
        named.update((target, *(p for p, _c in spec.terms)))
        if spec.expression is not None:
            named.update(f"{VAR_PREFIX}{n}" for n in Expression(spec.expression).names)
    return CarriedTies(ties, {n: v for n, v in refinement._variables.items()
                              if f"{VAR_PREFIX}{n}" in named})


def with_drivers(paths: list[str], carried: CarriedTies) -> list[str]:
    """``paths``, a stage's globs, with the named variables that drive a row
    they name, directly or through other ties.

    For a plan the package chose: its globs name the rows and no variable, so
    a tied row it means to refine would stand still.  A variable that drives
    only rows the stage does not name stays out.
    """
    from ..params.expression import Expression
    from ..params.vector import VAR_PREFIX, is_variable_path

    out = list(paths)
    todo = [t for t in carried.ties
            if any(fnmatch.fnmatchcase(t, glob) for glob in paths)]
    while todo:
        spec = carried.ties[todo.pop()]
        sources = ([p for p, _c in spec.terms] if spec.expression is None else
                   [f"{VAR_PREFIX}{n}" for n in Expression(spec.expression).names])
        for path in sources:
            if path in carried.ties:
                todo.append(path)
            elif is_variable_path(path) and path not in out:
                out.append(path)
    return out


def on_parent_cell(plan, ip: int):
    """``plan`` with the cell rows it names of phase ``ip`` named in the
    parent's cell, which a tied child's cell follows.  ``phases.*.cell.*``
    matches both as it is."""
    own = f"phases.{ip}.cell."

    def moved(paths):
        return [f"phases.{ip}.parent_cell.cell.{p.removeprefix(own)}"
                if p.startswith(own) else p for p in paths]
    return replace(plan, stages=[
        replace(s, turn_on=moved(s.turn_on), turn_off=moved(s.turn_off))
        for s in plan.stages])


def _refusal(target: str, spec: TieSpec, why: str) -> TieNotCarried:
    return TieNotCarried(
        f"solve_magnetic(): the nuclear refinement ties {target} = "
        f"{spec.describe()}, and a trial cannot keep that tie: {why}. No tie is "
        f"dropped. To solve without it, untie({target!r}), fit again, then "
        f"solve.")


def _row_refusal(row: str, parent) -> str | None:
    """Why a k ≠ 0 child has no counterpart of the parent row ``row`` (a path
    below its phase), or ``None``.  Read off the row's kind alone."""
    if _ATOM_ROW.fullmatch(row) or row == "scale" or row in _UNCHANGED:
        return None
    if _CELL_ROW.fullmatch(row):
        if parent.parent_cell is None and parent.symmetry_operations is None:
            return None
        return (f"at k ≠ 0 a tied cell is stated through the parent's, which "
                f"needs the space group of phase {parent.name!r} by name")
    if row.startswith("microstrain."):
        return ("the magnetic cell of a k ≠ 0 restates the microstrain block in "
                "its own indices, where one coefficient becomes several")
    return f"the magnetic cell of a k ≠ 0 states no counterpart of {row}"


def refuse_uncarried(carried: CarriedTies, parent, ip: int) -> None:
    """Raise :class:`TieNotCarried` for the first tie that names a row of phase
    ``ip`` no k ≠ 0 child has, before any class is built."""
    own = f"phases.{ip}."
    for target, spec in carried.ties.items():
        for path in (target, *(p for p, _c in spec.terms)):
            if path.startswith(own):
                why = _row_refusal(path[len(own):], parent)
                if why is not None:
                    raise _refusal(target, spec, why)


def _child_dof_map(parent, j: int, statement, i: int) -> np.ndarray:
    """L with q_child = L·q_parent: child atom ``i``'s DOFs under a
    displacement of parent atom ``j`` along the DOFs its site allows.

    Child atom ``i`` is x_c = P⁻¹·(R·x + t + n − p) for some operation (R, t) of
    the parent's group and some translation n of its lattice, so it moves by
    P⁻¹·R·δx.  Which n is not asked, since it moves nothing.  Any operation
    that gives the position serves: two differ by one that fixes x, which fixes
    every displacement the site allows.
    """
    from ..crystallography.magnetic.operators import parse_transform
    from ..crystallography.magnetic.supercell import CHILD_SITE_TOL
    from ..crystallography.symmetry import _op_arrays, resolve_group
    from ..crystallography.wyckoff import coordinate_basis, stabilizer_rotations

    basis, shift = parse_transform(statement.transform)
    p = np.array([[float(v) for v in row] for row in basis], dtype=np.float64)
    inverse = np.linalg.inv(p)
    origin = np.array([float(v) for v in shift], dtype=np.float64)
    atom, child = parent.atoms[j], statement.phase.atoms[i]
    x = np.array([atom.x.value, atom.y.value, atom.z.value], dtype=np.float64)
    at = np.array([child.x.value, child.y.value, child.z.value], dtype=np.float64)
    here = p @ at + origin
    group = resolve_group(parent.space_group, parent.symmetry_operations)
    for op in group.operations():
        rotation, translation = _op_arrays(op)
        off = rotation @ x + translation - here
        # in the parent's frame, as the child's orbits were told apart
        if np.all(np.abs(off - np.round(off)) <= CHILD_SITE_TOL):
            break
    else:
        raise ValueError(f"no operation of {parent.space_group} takes atom "
                         f"{atom.label} to {child.label}")
    allowed = coordinate_basis(stabilizer_rotations(group, x))
    child_group = resolve_group(statement.phase.space_group,
                                statement.phase.symmetry_operations)
    own = coordinate_basis(stabilizer_rotations(child_group, at))
    moves = inverse @ rotation @ np.asarray(allowed, dtype=np.float64).T
    own = np.asarray(own, dtype=np.float64).reshape(-1, 3).T
    found, *_ = np.linalg.lstsq(own, moves, rcond=None)
    if np.abs(own @ found - moves).max(initial=0.0) > _ROUNDING * np.abs(moves).max(
            initial=1.0):
        raise ValueError(f"the site of {child.label} does not allow the "
                         f"displacement {atom.label} has")
    return found


def _images(row: str, parent, statement) -> list[tuple[str, float]]:
    """The child rows parent row ``row`` becomes, each with the factor it takes:
    child value = factor × parent value.  Raises ``ValueError`` with the reason
    where a child row is no plain multiple of it."""
    if row == "scale":
        return [("scale", 1.0 / float(statement.index) ** 2)]
    if row in _UNCHANGED:
        return [(row, 1.0)]
    if _CELL_ROW.fullmatch(row):
        return [(f"parent_cell.{row}", 1.0)]
    _atoms, j, what = row.split(".", 2)
    copies = [i for i, (source, _coset) in enumerate(statement.site_map)
              if source == int(j)]
    if not what.startswith("dof."):
        return [(f"atoms.{i}.{what}", 1.0) for i in copies]
    n = int(what[4:])
    out = []
    for i in copies:
        found = _child_dof_map(parent, int(j), statement, i)
        large = np.abs(found) > _ROUNDING * np.abs(found).max(initial=0.0)
        rows = np.flatnonzero(large[:, n])
        if len(rows) != 1 or large[rows[0]].sum() != 1:
            raise ValueError(
                f"in the magnetic cell that displacement of atom "
                f"{parent.atoms[int(j)].label} mixes several of "
                f"{statement.phase.atoms[i].label}'s own directions")
        out.append((f"atoms.{i}.dof.{rows[0]}", float(found[rows[0], n])))
    return out


def ties_on_child(carried: CarriedTies, parent, statement, ip: int) -> CarriedTies:
    """``carried`` on the rows of ``statement``'s phase, placed at index ``ip``.

    A row of another phase, of the instrument or of a variable keeps its name.
    """
    own = f"phases.{ip}."
    if not carried.reach(ip):
        return carried
    known: dict[str, list[tuple[str, float]]] = {}

    def images(path: str) -> list[tuple[str, float]]:
        if not path.startswith(own):
            return [(path, 1.0)]
        if path not in known:
            known[path] = [(own + row, f) for row, f in
                           _images(path[len(own):], parent, statement)]
        return known[path]

    ties: dict[str, TieSpec] = {}
    declared: dict[str, str] = {}
    for target, spec in carried.ties.items():
        try:
            targets = images(target)
            sources = [(images(p), c) for p, c in spec.terms]
        except ValueError as exc:
            raise _refusal(target, spec, str(exc)) from exc
        for path, factor in targets:
            declared[path] = target
            if spec.expression is not None:
                ties[path] = spec if factor == 1.0 else spec.model_copy(
                    update={"expression": f"({spec.expression}) * {factor!r}"})
                continue
            ties[path] = spec.model_copy(update={
                "terms": [(rows[0][0], factor * c / rows[0][1]) for rows, c in sources],
                "const": factor * spec.const})
        for rows, _c in sources:
            first, f0 = rows[0]
            for path, factor in rows[1:]:
                declared.setdefault(path, target)
                ties.setdefault(path, TieSpec(terms=[(first, factor / f0)], user=True))
    return CarriedTies(ties, carried.variables, declared)


def refuse_unapplied(carried: CarriedTies, stated: CarriedTies, trial) -> None:
    """Raise :class:`TieNotCarried` where a trial's own table takes fewer ties
    than ``stated``: symmetry of the child may own a row the parent left free.

    ``trial`` is the refinement the class would run.  ``Refinement`` drops such
    a tie with a warning, which is right for an edited model and not here.
    """
    import warnings

    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        trial._working_table()
    lost = [t for t in stated.ties if t not in trial._applied_ties]
    if lost:
        target = stated.declared[lost[0]]
        why = "; ".join(str(w.message) for w in said
                        if "no longer apply" in str(w.message))
        raise _refusal(target, carried.ties[target],
                       f"its row in the trial, {lost[0]}, takes no tie ({why})")
