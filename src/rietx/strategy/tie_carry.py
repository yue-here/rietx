"""The caller's ties, stated on a magnetic trial's own rows (#2623).

``solve_magnetic`` restates one phase of a nuclear fit in a magnetic group.  A
tie the caller declared (:meth:`~rietx.refine.Refinement.tie`) is part of the
model the pattern was fitted with, so every trial and its nuclear reference
keep it.  One that cannot be stated there is refused (:class:`TieNotCarried`)
where a row of it can move in the solve (:func:`why_it_moves`).  Where none
can, its rows keep the nuclear fit's values and the tie holds as it stands.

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

import copy
import fnmatch
import re
from dataclasses import dataclass, field, replace

import numpy as np

from .. import _atom_paths
from .._atom_paths import SEGMENT
from ..optimize import lapack
from ..schemas.params import TieSpec
from ..schemas.structure import Cell

#: rows of a phase that ``crystallography.carrier`` hands the child unchanged
_UNCHANGED = ("lor_size", "lor_strain", "gauss_size", "gauss_strain",
              "extinction", "preferred_orientation.r")
_ATOM_ROW = re.compile(rf"atoms\.({SEGMENT})\.(occ|biso|dof\.\d+)")
_CELL_ROW = re.compile(r"cell\.\w+")

#: How far a displacement of the parent may be from the span of the child's
#: DOFs, and a coefficient from zero, relative to the largest: rounding only,
#: since both bases and the transform are exact rationals.
_ROUNDING = 1e-9


class TieNotCarried(ValueError):
    """A tie the caller declared that a magnetic trial cannot keep."""


@dataclass(frozen=True)
class CarriedTies:
    """The nuclear fit's ties and the named variables they read or set."""

    ties: dict[str, TieSpec] = field(default_factory=dict)
    variables: dict = field(default_factory=dict)
    #: on a child: a target there → the declared target it was carried from
    declared: dict[str, str] = field(default_factory=dict)
    #: the rows of the nuclear fit that are set to refine (``vary=True``), or
    #: that move with one that is → those that are
    refining: dict[str, list[str]] = field(default_factory=dict)
    #: on a child: a declared target whose tie its rows cannot state →
    #: (why, the globs of the rows the tie is about there)
    unstated: dict[str, tuple[str, tuple[str, ...]]] = field(default_factory=dict)

    def reach(self, ip: int) -> list[str]:
        """The targets of the ties that name a row of phase ``ip``."""
        own = f"phases.{ip}."
        return [t for t, spec in self.ties.items()
                if t.startswith(own) or any(p.startswith(own) for p, _c in spec.terms)]

    def names_cell(self, ip: int) -> bool:
        """Whether a tie names a cell row of phase ``ip``."""
        return self._names(f"phases.{ip}.cell.*")

    def moves_child_cell(self, ip: int) -> bool:
        """On a child: whether a tie names a row of the parent's cell, which
        phase ``ip``'s follows."""
        return self._names(f"phases.{ip}.parent_cell.cell.*")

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
    from ..params.vector import VAR_PREFIX

    refinement._working_table()
    ties = {t: spec for t, spec in refinement._ties.items()
            if t in refinement._applied_ties}
    named: set[str] = set()
    for target, spec in ties.items():
        named.update((target, *spec.sources))
    return CarriedTies(ties, {n: v for n, v in refinement._variables.items()
                              if f"{VAR_PREFIX}{n}" in named},
                       refining=_set_to_refine(
                           refinement._table_for(refinement.structure)))


def _moved_by(table, paths) -> dict[str, list[str]]:
    """Each row that moves where ``paths`` refine → those that move it.

    Asked of all together, the state ``table`` is left in, and of the
    wavelengths without the rest: a wavelength steps aside for a free cell
    (``ParameterTable.set_vary``), and a later stage that fixes the cell frees
    it.  No other row's freedom depends on what else is free.
    """
    waves = [p for p in paths if p in table._wavelength_paths()]
    found: dict[str, list[str]] = {}
    for part in ((waves, paths) if waves else (paths,)):
        table.set_vary(["*"], False)
        table.set_vary(part, True)
        for column, rows in table.column_reach().items():
            for row in rows:
                movers = found.setdefault(row, [])
                if column not in movers:
                    movers.append(column)
    return found


def _set_to_refine(table) -> dict[str, list[str]]:
    """Each row that ``vary=True`` lets move → the rows so set."""
    return _moved_by(table, table.paths_with_setting(True))


def _asked(row: str, setting: str) -> str:
    return (f"{setting} is set to refine (vary=True)"
            + ("" if row == setting else f", which moves {row}"))


def why_it_moves(table, stages, globs) -> str | None:
    """What can move a row that ``globs`` match in a solve that runs
    ``stages`` on ``table``, or ``None`` where every one of them stands still.

    The one answer to "can this tie break?", for the check and for its message.
    A row moves where a stage frees it or a row it follows, a variable
    included, or where it or such a row is set to refine; a row the table
    holds does neither.  What a stage frees stays free here, so a row that a
    later stage fixes again counts as moving.  The other fits of a solve (the
    released starts, the continuations, the closing stage, the audit's refits)
    free what these stages free and nothing more.
    """
    from ..model.forward import AXIAL_PATHS, axial_tie_fits
    from ..params.vector import AffineTie
    from ..refine import _left_free

    def matched(paths) -> str | None:
        return next((p for p in paths
                     if any(fnmatch.fnmatchcase(p, g) for g in globs)), None)

    table = copy.deepcopy(table)
    refining = _set_to_refine(table)
    row = matched(refining)
    if row is not None:
        return _asked(row, refining[row][0])
    free = list(table.free_paths)
    for stage in stages:
        free = list(dict.fromkeys(
            [*free, *_left_free(table.would_free(stage.turn_on), stage)]))
        moved = _moved_by(table, free)
        if stage.tie_axial_ratios and axial_tie_fits(table):
            sl, hl = AXIAL_PATHS      # from here on H/L follows S/L
            table.set_tie(hl, AffineTie(terms=((sl, 1.0),), const=0.0))
            table.refresh_ties()
            moved = {**moved, **_moved_by(table, free)}
        row = matched([*free, *moved])
        if row is not None:
            return f"stage {stage.name!r} moves {row}"
    return None


def with_drivers(paths: list[str], carried: CarriedTies) -> list[str]:
    """``paths``, a stage's globs, with the named variables that drive a row
    they name, directly or through other ties.

    For a plan the package chose: its globs name the rows and no variable, so
    a tied row it means to refine would stand still.  A variable that drives
    only rows the stage does not name stays out.
    """
    from ..params.vector import is_variable_path

    out = list(paths)
    todo = [t for t in carried.ties
            if any(fnmatch.fnmatchcase(t, glob) for glob in paths)]
    while todo:
        for path in carried.ties[todo.pop()].sources:
            if path in carried.ties:
                todo.append(path)
            elif is_variable_path(path) and path not in out:
                out.append(path)
    return out


def with_plan_drivers(plan, carried: CarriedTies):
    """``plan``, one the package chose, with each stage's variables read off
    ``carried`` alone (:func:`with_drivers`)."""
    from ..params.vector import is_variable_path

    return replace(plan, stages=[
        replace(s, turn_on=with_drivers(
            [p for p in s.turn_on if not is_variable_path(p)], carried))
        for s in plan.stages])


def freed_drivers(carried: CarriedTies, freed) -> dict[str, list[str]]:
    """Each variable among the paths ``freed`` that no ``vary=True`` asked for
    → the declared rows that move with it."""
    from ..params.vector import is_variable_path

    out = {}
    for path in dict.fromkeys(freed):
        if not is_variable_path(path) or path in carried.refining:
            continue
        moved = [path]
        for row in moved:            # grows: a tied row may drive others
            moved += [t for t, spec in carried.ties.items()
                      if row in spec.sources and t not in moved]
        out[path] = moved[1:]
    return out


def refuse_idle_variables(carried: CarriedTies, refinement, plan,
                          built_in: bool) -> None:
    """Raise for a variable the trials carry that is set to refine and that no
    stage of ``plan`` frees, before any class is built.

    Every trial would refuse it (``Refinement._refuse_unhonoured_settings``),
    and the solve then read "none of the classes could be stated".  A variable
    nothing follows is in no trial, and is not asked about, nor is one that
    sets only what a phase with its own ``intensities`` fixes.
    """
    from ..params.vector import VAR_PREFIX
    from ..refine import mode_fixed_column, phase_modes

    table = refinement._table_for(refinement.structure)
    # Rietveld, as every trial is, whatever the nuclear fit's own mode
    modes = phase_modes(refinement.structure, "rietveld")
    reach = table.entry_reach()
    wanted = [p for p in table.would_free(table.paths_with_setting(True))
              if p.startswith(VAR_PREFIX)
              and p.removeprefix(VAR_PREFIX) in carried.variables
              and not mode_fixed_column(reach[p], modes)]
    freed = {p for stage in plan.run_stages(paths=[e.path for e in table.entries])
             for p in table.would_free(stage.turn_on)} if wanted else set()
    idle = [p for p in wanted if p not in freed]
    if not idle:
        return
    named = "; ".join(f"{p} is set to refine (vary=True) and sets "
                      f"{', '.join(q for q in reach[p] if q != p)}" for p in idle)
    which = "the built-in plan" if built_in else "plan="
    raise ValueError(
        f"solve_magnetic(): {named}, and no stage of {which} frees "
        f"{'it' if len(idle) == 1 else 'them'}, so every trial would refuse. Either "
        f"pass a plan= with a stage whose turn_on names {', '.join(idle)}, or keep "
        f"the nuclear fit's value: "
        f"{'; '.join(f'set_vary({p!r}, None)' for p in idle)}, then solve.")


def on_parent_cell(plan, ip: int):
    """``plan`` with the cell rows it names of phase ``ip`` named in the
    parent's cell, which a tied child's cell follows.  ``phases.*.cell.*``
    matches both as it is."""
    own, through = f"phases.{ip}.cell.", f"phases.{ip}.parent_cell.cell."

    def moved(paths):
        out = []
        for p in paths:
            if p.startswith(own):
                out.append(through + p.removeprefix(own))
                continue
            # another spelling: kept for what else it names
            out += [p, *(through + n for n in Cell.model_fields
                         if fnmatch.fnmatchcase(own + n, p)
                         and not fnmatch.fnmatchcase(through + n, p))]
        return list(dict.fromkeys(out))
    return replace(plan, stages=[
        replace(s, turn_on=moved(s.turn_on), turn_off=moved(s.turn_off))
        for s in plan.stages])


def _refusal(target: str, spec: TieSpec, why: str, moves: str,
             cell: str = "") -> TieNotCarried:
    return TieNotCarried(
        f"solve_magnetic(): the nuclear refinement ties {target} = "
        f"{spec.describe()}, and a trial cannot keep that tie: {why}, and {moves}. "
        f"The solve stops here and drops no tie. Either keep what moves it fixed, "
        f"and the tie holds at the nuclear fit's values: a variable with "
        f"set_vary('vars.NAME', False), any other row with a plan= whose stages "
        f"leave it out, and neither set to vary=True{cell}. Or call "
        f"untie({target!r}) on the refinement, fit again, then solve.")


def cell_can_follow(parent) -> bool:
    """Whether a k ≠ 0 child's cell can be stated through ``parent``'s, so that
    a tie on it carries."""
    return parent.parent_cell is None and parent.symmetry_operations is None


def strain_a_tied_cell_holds(statement, ip: int) -> list[str]:
    """The rows of a child stated through its parent's cell that its own cell
    would have refined: the strains its group allows and the parent's does not.

    Empty where the child has no cell of its own to refine, tie or no tie: its
    axes are not conventional for its group, so the parent's cell states it
    either way (``ChildGroup.parent_metric``).
    """
    from ..crystallography.symmetry import cell_constraints, resolve_group

    phase = statement.phase
    if phase.parent_cell is None:
        return []
    try:
        cell_constraints(resolve_group(phase.space_group, phase.symmetry_operations))
    except ValueError:
        return []
    return [f"phases.{ip}.parent_cell.strain.{n}"
            for n in range(len(phase.parent_cell.strain))]


def _row_refusal(row: str, parent) -> str | None:
    """Why a k ≠ 0 child has no counterpart of the parent row ``row`` (a path
    below its phase), or ``None``.  Read off the row's kind alone."""
    if _ATOM_ROW.fullmatch(row) or row == "scale" or row in _UNCHANGED:
        return None
    if _CELL_ROW.fullmatch(row):
        if cell_can_follow(parent):
            return None
        return (f"at k ≠ 0 a tied cell is stated through the parent's, which "
                f"needs the space group of phase {parent.name!r} by name")
    if row.startswith("microstrain."):
        return ("the magnetic cell of a k ≠ 0 restates the microstrain block in "
                "its own indices, where one coefficient becomes several")
    return f"the magnetic cell of a k ≠ 0 states no counterpart of {row}"


def refuse_uncarried(carried: CarriedTies, parent, ip: int, table, stages) -> None:
    """Raise :class:`TieNotCarried` for the first tie that names a row of phase
    ``ip`` no k ≠ 0 child has and has a row that moves, before any class is built.

    ``table`` is the nuclear refinement's own, so this reads the plan in the
    parent's rows, and it is changed here.  A class may hold its cell, so the
    parent's counts as held, ``stages`` leave out the variables freed for it,
    and what the cell moves is left to :func:`refuse_unkept`, which reads each
    class's own table.
    """
    own = f"phases.{ip}."
    for entry in table.entries:
        if entry.path.startswith(own) and _CELL_ROW.fullmatch(entry.path[len(own):]):
            entry.held = True
    for target, spec in carried.ties.items():
        rows = (target, *spec.sources)
        why = next((w for p in rows if p.startswith(own)
                    and not _CELL_ROW.fullmatch(p[len(own):])
                    and (w := _row_refusal(p[len(own):], parent)) is not None), None)
        if why is None:
            continue
        moves = why_it_moves(table, stages, rows)
        if moves is not None:
            raise _refusal(target, spec, why, moves)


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
    found, *_ = lapack.lstsq(own, moves, rcond=None)
    if np.abs(own @ found - moves).max(initial=0.0) > _ROUNDING * np.abs(moves).max(
            initial=1.0):
        raise ValueError(f"the site of {child.label} does not allow the "
                         f"displacement {atom.label} has")
    return found


def _copies(j: int, statement) -> list[int]:
    """The child atoms parent atom ``j`` becomes."""
    return [i for i, (source, _coset) in enumerate(statement.site_map) if source == j]


def _about(row: str, parent, statement) -> list[str]:
    """Globs of the child rows that move what parent row ``row`` moves: its
    images where it has them, else every row of the block it belongs to, on each
    copy of its atom.  More than the row's own is matched, never less."""
    try:
        return [path for path, _factor in _images(row, parent, statement)]
    except ValueError:
        pass
    block, _dot, rest = row.partition(".")
    if block == "atoms":
        label, _dot, what = rest.partition(".")
        return [f"{_atom_paths.local(statement.phase.atoms, i)}.{what.partition('.')[0]}*"
                for i in _copies(_atom_paths.place(label, parent.atoms), statement)]
    return [f"{block}*", *(["parent_cell*"] if block == "cell" else [])]


def _images(row: str, parent, statement) -> list[tuple[str, float]]:
    """The child rows parent row ``row`` becomes, each with the factor it takes:
    child value = factor × parent value.  Raises ``ValueError`` with the reason
    where it has none, or one that is no plain multiple of it."""
    why = _row_refusal(row, parent)
    if why is not None:
        raise ValueError(why)
    if row == "scale":
        return [("scale", 1.0 / float(statement.index) ** 2)]
    if row in _UNCHANGED:
        return [(row, 1.0)]
    if _CELL_ROW.fullmatch(row):
        return [(f"parent_cell.{row}", 1.0)]
    _atoms, label, what = row.split(".", 2)
    j = _atom_paths.place(label, parent.atoms)
    child = statement.phase.atoms
    copies = _copies(j, statement)
    if not what.startswith("dof."):
        return [(f"{_atom_paths.local(child, i)}.{what}", 1.0) for i in copies]
    n = int(what[4:])
    out = []
    for i in copies:
        found = _child_dof_map(parent, j, statement, i)
        large = np.abs(found) > _ROUNDING * np.abs(found).max(initial=0.0)
        rows = np.flatnonzero(large[:, n])
        if len(rows) != 1 or large[rows[0]].sum() != 1:
            raise ValueError(
                f"in the magnetic cell that displacement of atom "
                f"{label} mixes several of "
                f"{child[i].label}'s own directions")
        out.append((f"{_atom_paths.local(child, i)}.dof.{rows[0]}",
                    float(found[rows[0], n])))
    return out


def ties_on_child(carried: CarriedTies, parent, statement, ip: int) -> CarriedTies:
    """``carried`` on the rows of ``statement``'s phase, placed at index ``ip``.

    A row of another phase, of the instrument or of a variable keeps its name.
    A tie those rows cannot state goes to ``unstated``, for :func:`refuse_unkept`.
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
    unstated: dict[str, tuple[str, tuple[str, ...]]] = {}
    for target, spec in carried.ties.items():
        try:
            if (spec.expression is not None and target.startswith(own)
                    and _CELL_ROW.fullmatch(target[len(own):])):
                raise ValueError("a formula cannot set a length or angle of the "
                                 "parent's cell, which gives the magnetic cell; a "
                                 "linear tie can")
            targets = images(target)
            sources = [(images(p), c) for p, c in spec.terms]
        except ValueError as exc:
            unstated[target] = (str(exc), tuple(
                glob for path in (target, *spec.sources) for glob in (
                    [own + g for g in _about(path[len(own):], parent, statement)]
                    if path.startswith(own) else [path])))
            continue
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
    return CarriedTies(ties, carried.variables, declared, carried.refining, unstated)


def refuse_unkept(carried: CarriedTies, stated: CarriedTies, trial_with, stages,
                  hold=()) -> CarriedTies:
    """Raise :class:`TieNotCarried` for a tie that a class does not state and
    that one of its fits could break.  Returns ``stated`` with the ties it
    states alone; those left in ``unstated`` hold as they stand.

    ``trial_with(ties)`` is the refinement the class would run with those
    ties, its ``hold`` included, and ``stages`` its plan.
    Two ways lead here: the child's rows cannot state the tie
    (``stated.unstated``), or symmetry of the child owns a row the parent left
    free.  ``Refinement`` drops the second with a warning, which is right for
    an edited model and not here.
    """
    import warnings

    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        trial = trial_with(stated)
        trial._working_table()
    loose = dict(stated.unstated)
    lost = [t for t in stated.ties if t not in trial._applied_ties]
    if lost:
        dropped = "; ".join(str(w.message) for w in said
                            if "no longer apply" in str(w.message))
        for path in lost:
            why, globs = loose.get(stated.declared[path], (
                f"its row in the trial, {path}, takes no tie ({dropped})", ()))
            loose[stated.declared[path]] = (
                why, (*globs, path, *stated.ties[path].sources))
        stated = replace(stated, ties={
            t: v for t, v in stated.ties.items() if t not in lost})
        # the table the fits will have, where a tie that failed locks nothing
        trial = trial_with(stated)
    if not loose:
        return stated
    table = trial._table_for(trial.structure)
    paths = [e.path for e in table.entries]
    for target, (why, globs) in loose.items():
        spec = carried.ties[target]
        # a row the class holds moves nothing, whatever its setting
        asked = next((_asked(p, by) for p in (target, *spec.sources)
                      for by in carried.refining.get(p, ())
                      if not any(fnmatch.fnmatchcase(by, g) for g in hold)), None)
        # a block the child has no row of may be moved by some other row
        gone = next((g for g in globs if ".atoms." not in g
                     and not any(fnmatch.fnmatchcase(p, g) for p in paths)
                     and not g.endswith("parent_cell*")), None)
        moves = (asked if asked is not None else
                 f"whether the solve moves it cannot be told, since the trial has "
                 f"no row {gone}" if gone is not None else
                 why_it_moves(table, stages, globs))
        if moves is not None:
            cell = any(_CELL_ROW.search(p) for p in (target, *spec.sources))
            raise _refusal(target, spec, why, moves,
                           "; a cell also with tie_to_parent=True, which holds it"
                           if cell and not hold else "")
    return replace(stated, unstated=loose)
