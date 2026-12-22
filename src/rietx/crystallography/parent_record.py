"""The parent a nuclear child's CIF states, written and read back (issue #2466).

A child of a parent structure (a superstructure or a displacive distortion, in
the cell a transform makes of its parent's) is a nuclear structure when no atom
carries a moment and its group holds time reversal by itself, or holds none.
Its file is then the nuclear one: the child's cell, sites and operation list,
and beside them the parent's symbol and the parent → child transform,
``_parent_space_group.name_H-M_alt`` and ``.child_transform_Pp_abc``.
``cif_mag.dic`` defines both and says the category "could also be used to
designate high-symmetry parent structures of low-symmetry non-magnetic
structures", so a file carrying them names that dictionary.  The propagation
vector is left out: its item is defined as a magnetic one.

**The parent's cell and the strains are not written, because the file already
fixes them.**  G′ = Pᵀ·(G_parent + 2·L·E·L)·P splits uniquely into a parent
metric and the Γ strains the child's group allows
(:mod:`rietx.crystallography.metric`), so the child's printed cell, its
operations and the two items give :class:`~rietx.schemas.structure.ParentCell`
back.  :func:`parent_cell_from_file` does that where the child's group has no
tabulated type in the file's axes, the case in which nothing else can say which
cell parameters are free.

References
----------
- COMCIFS ``cif_mag.dic`` 0.9.9, PARENT_SPACE_GROUP: the two items and their
  use in a non-magnetic file.
- Campbell, B. J., Stokes, H. T., Tanner, D. E. & Hatch, D. M. (2006), *J.
  Appl. Cryst.* **39**, 607, § 4.5: the lattice strain as the part of a child's
  metric its parent does not fix.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import gemmi
import numpy as np

from .symmetry import (
    CELL_NAMES,
    OperatorGroup,
    cell_constraints,
    cell_tie_deviation,
    cell_tie_tolerance,
    get_spacegroup,
)

#: The two items, as ``cif_mag.dic`` spells them.
PARENT_SYMBOL_TAG = "_parent_space_group.name_H-M_alt"
CHILD_TRANSFORM_TAG = "_parent_space_group.child_transform_Pp_abc"

#: The items a nuclear block writes for a phase with a stated parent.
WRITTEN_TAGS: tuple[str, ...] = (PARENT_SYMBOL_TAG, CHILD_TRANSFORM_TAG)


# ---------------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------------

def is_nuclear(phase) -> bool:
    """Whether a phase is written as a nuclear structure.

    True with no ``magnetic_symmetry``, and for a phase whose magnetic group is
    grey (1′ is an operation of it, so every operation is present with and
    without time reversal) and whose atoms carry no moment: the group then says
    nothing about the crystal its space group does not.  A phase with a moment
    on any atom, or a group that is not grey, is magnetic.
    """
    magnetic = phase.magnetic_symmetry
    if magnetic is None:
        return True
    return (all(a.moment is None for a in phase.atoms)
            and magnetic.group().is_grey)


def parent_items(phase) -> list[tuple[str, str]]:
    """The ``(tag, value)`` pairs a nuclear phase's block states of its parent.

    ``Phase.parent_cell`` first: its symbol goes out as the setting rietx reads
    it in (``xhm()``), since a bare ``F d -3 m`` names two origins.  Otherwise
    the record a displacive ``magnetic_supercell`` child keeps
    (``MagneticSymmetry.parent``), as stated, because a symbol read from
    another program's file may be in a setting rietx did not choose.
    """
    if phase.parent_cell is not None:
        symbol = get_spacegroup(phase.parent_cell.space_group).xhm()
        transform = phase.parent_cell.transform
    elif phase.magnetic_symmetry is not None and phase.magnetic_symmetry.parent:
        symbol = phase.magnetic_symmetry.parent.space_group
        transform = phase.magnetic_symmetry.parent.child_transform_Pp_abc
    else:
        return []
    return [(tag, value) for tag, value in
            zip(WRITTEN_TAGS, (symbol, transform), strict=True) if value]


# ---------------------------------------------------------------------------
# reading
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StatedParent:
    """The parent a file states, checked against its own operations.

    ``symbol`` and ``transform`` are the file's text, either ``None`` where the
    item is absent.  ``setting`` is the parent group in the setting the file's
    operations belong to and ``basis``/``origin`` the exact (P, p); all three
    are ``None`` where the file does not settle them, and ``unread`` then says
    what is missing, could not be read or does not fit.
    """

    symbol: str | None
    transform: str | None
    setting: gemmi.SpaceGroup | None = None
    basis: tuple[tuple[Fraction, ...], ...] | None = None
    origin: tuple[Fraction, ...] | None = None
    unread: str | None = None


def stated_parent(block, sg, path: str) -> StatedParent | None:
    """The parent a nuclear block states, or ``None`` where it states none.

    Every operation of a child, carried through (P, p), is an operation of its
    parent.  A Hermann-Mauguin symbol does not fix the parent's origin (ITC
    Vol. G, 2006, ch. 4.1), and a bare one can name two settings, so the list is
    tried in each setting the symbol names, at any origin.

    A list that fits only a setting the symbol does not name is said and not
    used: MAGNDATA states ``I m a 2`` parents on the axes of ``I b m 2``, and
    the symbol then names the type rightly and the axes wrongly.  A list that
    fits no tabulated setting of the type contradicts the parent, and raises
    ``ValueError``, since the symbol, the transform or the list is wrong and
    the reader cannot tell which.
    """
    from .magcif import _value
    from .magnetic.operators import parse_transform

    symbol = _value(block, PARENT_SYMBOL_TAG)
    transform = _value(block, CHILD_TRANSFORM_TAG)
    if symbol is None and transform is None:
        return None
    if symbol is None or transform is None:
        absent = PARENT_SYMBOL_TAG if symbol is None else CHILD_TRANSFORM_TAG
        return StatedParent(symbol, transform, unread=f"the file states no {absent}")
    try:
        settings = _settings_of(symbol)
    except ValueError as exc:
        return StatedParent(symbol, transform, unread=(
            f"{PARENT_SYMBOL_TAG} {symbol!r} was not read ({exc})"))
    try:
        basis, origin = parse_transform(transform)
    except ValueError as exc:
        return StatedParent(symbol, transform, unread=(
            f"{CHILD_TRANSFORM_TAG} was not read ({exc})"))
    # a basis entry written as a decimal (0.3333) is the fraction it rounds
    basis = tuple(tuple(v.limit_denominator(gemmi.Op.DEN) for v in row) for row in basis)
    child = _in_parent_cell(sg, basis, origin)
    for anywhere in (False, True):
        for parent in settings:
            if _belongs(child, parent, anywhere):
                return StatedParent(symbol, transform, parent, basis, tuple(origin))
    others = [g.xhm() for g in gemmi.spacegroup_table()
              if g.number == settings[0].number and g not in settings
              and _belongs(child, g, True)]
    if others:
        return StatedParent(symbol, transform, unread=(
            f"the file's operations fit {PARENT_SYMBOL_TAG} {symbol!r} only on the axes "
            f"of {' or '.join(map(repr, others))}"))
    raise ValueError(
        f"{path} names a parent structure it is not a child of: carried into the "
        f"parent's cell by {CHILD_TRANSFORM_TAG} {transform!r}, the operations and "
        f"cell translations of {sg.xhm()!r} are not all operations of "
        f"{PARENT_SYMBOL_TAG} {symbol!r}, at any origin or on any axes its type is "
        f"tabulated on. The file contradicts itself and the reader cannot tell which "
        f"of the three is wrong: correct the parent's symbol, the transform or the "
        f"child's operations, or remove the two parent items.")


def _settings_of(symbol: str) -> list[gemmi.SpaceGroup]:
    """The setting rietx reads ``symbol`` in, then the others a bare one names."""
    first = get_spacegroup(symbol.replace("_", ""))
    if ":" in symbol:
        return [first]
    return [first, *(g for g in gemmi.spacegroup_table()
                     if g.hm == first.hm and g.ext != first.ext)]


def _in_parent_cell(sg, basis, origin) -> list[tuple[tuple, np.ndarray]]:
    """``sg``'s operations and cell translations on the parent's axes.

    x_parent = P·x + p, so {W | w} is {P·W·P⁻¹ | P·w + p − P·W·P⁻¹·p} there.  The
    rotation is exact; the translation is rounded to gemmi's grid of 1/24, the
    resolution operations are held at, and returned in that unit.
    """
    from .metric import in_parent_basis

    den = gemmi.Op.DEN
    unit = [[int(i == j) for j in range(3)] for i in range(3)]
    child = [([[v // den for v in row] for row in op.rot],
              [Fraction(v, den) for v in op.tran]) for op in sg.operations()]
    child += [(unit, [Fraction(v) for v in edge]) for edge in unit]
    out = []
    for (_, shift), rot in zip(
            child, in_parent_basis(basis, [r for r, _ in child]), strict=True):
        moved = [sum(basis[i][j] * shift[j] for j in range(3)) + origin[i]
                 - sum(rot[i][j] * origin[j] for j in range(3)) for i in range(3)]
        out.append((tuple(tuple(row) for row in rot),
                    np.array([round(v * den) for v in moved], dtype=np.int64)))
    return out


def _belongs(child, parent: gemmi.SpaceGroup, anywhere: bool) -> bool:
    """Whether every carried operation is one of ``parent``'s, as the table
    states it, or with ``anywhere`` after one shift q of its origin, tried at
    every multiple of 1/24: {W | w} becomes {W | w + (I − W)·q}."""
    den = gemmi.Op.DEN
    held: dict[tuple, np.ndarray] = {}
    for op in parent.operations():
        rot = tuple(tuple(v // den for v in row) for row in op.rot)
        held.setdefault(rot, np.zeros((den,) * 3, dtype=bool))[
            tuple(v % den for v in op.tran)] = True
    shifts = (np.indices((den,) * 3).reshape(3, -1) if anywhere
              else np.zeros((3, 1), dtype=np.int64))
    for rot, shift in child:
        if rot not in held:
            return False
        turn = np.eye(3, dtype=np.int64) - np.array([[int(v) for v in row] for row in rot])
        at = (shift[:, None] + turn @ shifts) % den
        shifts = shifts[:, held[rot][at[0], at[1], at[2]]]
        if shifts.shape[1] == 0:
            return False
    return True


def parent_cell_from_file(sg: OperatorGroup, cell: dict[str, float],
                          rounding: dict[str, float], su_rounding: dict[str, float],
                          parent: StatedParent | None, path: str):
    """The :class:`~rietx.schemas.structure.ParentCell` a file's cell is, and that cell.

    For a child whose group has no tabulated type in the file's axes.  Returns
    ``(record, cell, moved)``: the child's six values as the record derives
    them, and the values that moved by more than the printing explains, for the
    caller to report.

    The printed cell is averaged over the child's point group first, since a
    cell printed to a few digits misses that symmetry by its rounding, and the
    average is split into the parent's metric and the strains.  ``rounding`` is
    half a unit in each number's last printed digit and ``su_rounding`` the
    same where the number carries an su, zero elsewhere: a number printed
    beside its su was rounded to it, and one without may be exact.

    * A cell further from the average than those digits, or the parameter
      table's own tolerance, allow contradicts the operations and is refused.
    * A strain counts as zero below the tolerance the table holds a tied length
      to (``SYMMETRY_LENGTH_RTOL``) or the largest value the su rounding alone
      can give it.  Any other is kept, held, as the file's own cell states it.

    Raises ``ValueError`` where the parent is missing or could not be read.
    """
    from ..schemas.common import Parameter
    from ..schemas.structure import Cell, ParentCell
    from .lattice import direct_metric_tensor
    from .magnetic.operators import format_transform
    from .metric import (
        cell_from_metric,
        child_metric,
        in_parent_basis,
        rotations_of,
        strain_amplitudes,
        strain_basis,
    )

    if parent is None or parent.setting is None:
        why = ("the file states no parent" if parent is None else parent.unread)
        raise ValueError(
            f"{path}: the operation list of {sg.label!r} ({len(sg.xyz)} operations) has "
            f"no tabulated space group with this cell's axes, so which cell parameters "
            f"are free has to come from the parent structure, and {why}. State "
            f"{PARENT_SYMBOL_TAG}, in the parent's own setting, and "
            f"{CHILD_TRANSFORM_TAG}, or read the structure from "
            f"the JSON rietx saved it to (Structure.model_dump_json), which keeps the "
            f"parent.")

    group = parent.setting
    fixed = cell_constraints(group)
    exact = [list(row) for row in parent.basis]
    p = np.array([[float(v) for v in row] for row in exact])
    inverse = np.linalg.inv(p)
    child_rotations = in_parent_basis(exact, rotations_of(sg))
    child_floats = [np.array([[float(v) for v in row] for row in r])
                    for r in child_rotations]
    parent_rotations = rotations_of(group)
    basis = strain_basis(parent_rotations, child_rotations, fixed.fixed_angles)

    def average(metric, rotations):
        return sum(r.T @ metric @ r for r in rotations) / len(rotations)

    def split(values) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        carried = average(inverse.T @ np.asarray(direct_metric_tensor(*values)) @ inverse,
                          child_floats)
        named = dict(zip(CELL_NAMES, cell_from_metric(average(carried, parent_rotations)),
                         strict=True))
        named.update({n: named[source] for n, source in fixed.ties.items()})
        named.update({n: float(v) for n, v in fixed.fixed_angles.items()})
        six = np.array([named[n] for n in CELL_NAMES])
        strains, _ = strain_amplitudes(six, p, p.T @ carried @ p, basis, fixed.fixed_angles)
        return six, strains, np.array(cell_from_metric(p.T @ carried @ p))

    stated = np.array([float(cell[n]) for n in CELL_NAMES])
    six, strains, averaged = split(stated)

    def reach(halves) -> tuple[np.ndarray, np.ndarray]:
        """How far that rounding can move each strain and each averaged value."""
        on_strain, on_cell = np.zeros(len(strains)), np.zeros(6)
        for i, name in enumerate(CELL_NAMES):
            if halves[name] > 0.0:
                step = stated.copy()
                step[i] += halves[name]
                _, s, c = split(step)
                on_strain += np.abs(s - strains)
                on_cell += np.abs(c - averaged)
        return on_strain, on_cell

    strain_by_su, by_su = reach(su_rounding)
    _, by_print = reach(rounding)
    moved: dict[str, tuple[float, float]] = {}
    apart = []
    for i, name in enumerate(CELL_NAMES):
        gap = abs(averaged[i] - stated[i])
        if cell_tie_deviation(name, stated[i], averaged[i]) <= cell_tie_tolerance(name):
            continue
        if gap > rounding[name] + by_print[i]:
            apart.append(f"{name} = {stated[i]:g} where they give {averaged[i]:g}")
        elif gap > su_rounding[name] + by_su[i]:
            moved[name] = (float(stated[i]), float(averaged[i]))
    if apart:
        raise ValueError(
            f"{path}: the cell and the operation list of {sg.label!r} contradict each "
            f"other. The operations, read through the parent {group.xhm()!r} and "
            f"{parent.transform!r}, make the cell symmetric, and the file states "
            f"{'; '.join(apart)}, further apart than its printed digits. The reader "
            f"cannot tell which is wrong: correct the cell, or state the operations of "
            f"the lower symmetry it has.")

    noise = np.maximum(strain_by_su, cell_tie_tolerance("a"))
    strains = np.where(np.abs(strains) <= noise, 0.0, strains)
    derived = cell_from_metric(child_metric(six, p, strains, basis))
    record = ParentCell(
        space_group=group.xhm(), transform=format_transform(exact, parent.origin),
        cell=Cell(**{n: Parameter(value=float(v))
                     for n, v in zip(CELL_NAMES, six, strict=True)}),
        strain=[Parameter(value=float(s)) for s in strains])
    return record, dict(zip(CELL_NAMES, derived, strict=True)), moved
