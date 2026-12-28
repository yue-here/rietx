"""The parent a nuclear child's CIF states, written and read back (issue #2466).

A child of a parent structure (a superstructure or a displacive distortion, in
the cell a transform makes of its parent's) is a nuclear structure when no atom
carries a moment and its magnetic group, if it has one, only adds time reversal
to its space group (:func:`is_nuclear`).  Its file is then the nuclear one: the
child's cell, sites and operation list, and beside them the parent's symbol and
the parent → child transform, ``_parent_space_group.name_H-M_alt`` and
``.child_transform_Pp_abc``.  ``cif_mag.dic`` defines both and says the category
"could also be used to designate high-symmetry parent structures of low-symmetry
non-magnetic structures", so a file carrying them names that dictionary.  The
propagation vector is left out: its item is defined as a magnetic one.  So are
the distortion-mode amplitudes, which no item states; the JSON keeps both.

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
    resolve_group,
    setting_alternatives,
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

    True with no ``magnetic_symmetry``.  With one, three things must hold: no
    atom carries a moment, the group is grey (1′ is an operation of it), and
    dropping time reversal from it leaves the phase's own space group, so the
    group says nothing its operation list does not.  The third fails for a
    displacive child built at ``magnetic_supercell``'s default
    ``nuclear_group="parent"``: its ``space_group`` is the parent's, the grey
    group alone names the child, and the magnetic loops are what keeps it.
    """
    magnetic = phase.magnetic_symmetry
    if magnetic is None:
        return True
    group = magnetic.group()
    if any(a.moment is not None for a in phase.atoms) or not group.is_grey:
        return False
    # exact entries, never triplet text: gemmi parses no ``-2x+y``
    den = gemmi.Op.DEN
    own = resolve_group(phase.space_group, phase.symmetry_operations).operations()
    return ({(tuple(tuple(v // den for v in row) for row in op.rot),
              tuple(Fraction(v, den) % 1 for v in op.tran)) for op in own}
            == {(tuple(tuple(int(v) for v in row) for row in op.rotation),
                 tuple(Fraction(v) % 1 for v in op.translation))
                for op in group.all_operations()})


def parent_items(phase) -> list[tuple[str, str]]:
    """The ``(tag, value)`` pairs a nuclear phase's block states of its parent.

    ``Phase.parent_cell`` first: its symbol goes out as the setting rietx reads
    it in (``xhm()``), since a bare ``F d -3 m`` names two origins.  A phase
    that states its child as modes (``Phase.distortion_modes``) holds the same
    symbol and transform, and is read the same way where ``parent_cell`` is
    ``None``, the state for refining the child's own cell.  Where both are
    held and name different parents the phase is refused, naming both, as
    ``Phase`` does when it is built (``model_copy`` skips that check).
    Otherwise the record a displacive ``magnetic_supercell`` child keeps
    (``MagneticSymmetry.parent``), as stated, because a symbol read from
    another program's file may be in a setting rietx did not choose.  A parent
    the phase's own operations contradict is refused, as the reader would
    refuse the file (:func:`match_parent`).
    """
    from ..schemas.structure import _parent_records_disagree

    cell, modes = phase.parent_cell, phase.distortion_modes
    disagree = _parent_records_disagree(modes, cell)
    if disagree is not None:
        raise ValueError(f"phase {phase.name!r}: {disagree}")
    if cell is not None:
        symbol, transform = get_spacegroup(cell.space_group).xhm(), cell.transform
    elif modes is not None:
        try:
            symbol = get_spacegroup(modes.parent_space_group).xhm()
        except ValueError as exc:
            raise ValueError(
                f"phase {phase.name!r}: distortion_modes.parent_space_group "
                f"{modes.parent_space_group!r} is not a space group rietx reads "
                f"({exc}), so no parent can be written") from exc
        transform = modes.transform
    elif phase.magnetic_symmetry is not None and phase.magnetic_symmetry.parent:
        symbol = phase.magnetic_symmetry.parent.space_group
        transform = phase.magnetic_symmetry.parent.child_transform_Pp_abc
    else:
        return []
    match_parent(symbol, transform,
                 resolve_group(phase.space_group, phase.symmetry_operations),
                 f"phase {phase.name!r}")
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
    what is missing, could not be read or does not fit.  ``dropped`` is a
    parent the file's operations contradict, or two that differ, where nothing
    built needs one (:func:`stated_parent`): it is not used and was reported.
    """

    symbol: str | None
    transform: str | None
    setting: gemmi.SpaceGroup | None = None
    basis: tuple[tuple[Fraction, ...], ...] | None = None
    origin: tuple[Fraction, ...] | None = None
    unread: str | None = None
    dropped: bool = False


def stated_parent(block, sg, path: str, diagnostics=None, *,
                  needed: bool = True) -> StatedParent | None:
    """The parent a nuclear block states, or ``None`` where it states none.

    The symbol is read as a magCIF's is
    (:func:`~rietx.crystallography.magcif.parent_space_group`), FullProf's
    spelling of the tag included; :func:`match_parent` checks it.

    ``needed`` is whether the parent is what gives the cell its constraints,
    the case of a child whose group has no tabulated type in the file's axes.
    Where it is, a parent the operations contradict, or two that differ, are
    refused: the model would be built from one of them.  Where it is not,
    nothing built uses the parent, so the file is read without it and
    ``CIF_PARENT_CONTRADICTED`` (warning) quotes the symbol, the transform and
    the child's group, any of which may be the wrong one.  The refusal on
    writing (:func:`parent_items`) is unchanged.
    """
    from .magcif import PARENT_HM_UNDEFINED, MagCifError, _value, parent_space_group

    transform = _value(block, CHILD_TRANSFORM_TAG)
    try:
        symbol = parent_space_group(block, path, diagnostics=diagnostics)
    except MagCifError:
        if needed:
            raise
        symbols = [(tag, _value(block, tag))
                   for tag in (PARENT_SYMBOL_TAG, PARENT_HM_UNDEFINED)]
        return _dropped(
            f"states two parent space groups that name different settings, "
            f"{' and '.join(f'{tag} {value!r}' for tag, value in symbols)}, "
            f"beside {CHILD_TRANSFORM_TAG} {transform!r}",
            symbols[0][1], transform, sg, path, diagnostics, two=symbols)
    if symbol is None and transform is None:
        return None
    try:
        return match_parent(symbol, transform, sg, path)
    except ValueError:
        if needed:
            raise
        return _dropped(
            f"states a parent that is not compatible with its own space group: "
            f"{sg.xhm()!r}, set on the parent's axes by {CHILD_TRANSFORM_TAG} "
            f"{transform!r}, has symmetry operations that {PARENT_SYMBOL_TAG} "
            f"{symbol!r} does not contain (at any origin, on any axes its type is "
            f"tabulated on), so it cannot be a subgroup of it",
            symbol, transform, sg, path, diagnostics)


def _fits(symbol, transform, sg, path: str) -> bool:
    """Whether the operations are those of a child of this stated parent."""
    try:
        return match_parent(symbol, transform, sg, path).setting is not None
    except ValueError:
        return False


def _dropped(what: str, symbol, transform, sg, path: str, diagnostics,
             *, two: list[tuple[str, str]] | None = None) -> StatedParent:
    """The parent a file states and contradicts, dropped and said.

    ``two`` is the ``(tag, symbol)`` pairs of a file that states two parents.
    Where the operations fit one of them and not the other, the message names it.
    """
    from ..schemas.common import Diagnostic

    if diagnostics is not None:
        fix = ("whichever of the two parent symbols does not match the source"
               if two else "the one that does not match the source")
        blame = (f"One of the three may be the wrong one, with nothing here to say "
                 f"which: the parent's symbol, the transform, or the child's own space "
                 f"group {sg.xhm()!r}.")
        if two:
            fit = [_fits(value, transform, sg, path) for _, value in two]
            if fit[0] != fit[1]:
                (yes, held), (no, other) = two if fit[0] else two[::-1]
                blame = (f"The operations of the child's own space group {sg.xhm()!r}, "
                         f"carried by that transform, fit {yes} {held!r} and do not fit "
                         f"{no} {other!r}.")
        diagnostics.append(Diagnostic(
            level="warning", code="CIF_PARENT_CONTRADICTED",
            where=["phases.0.space_group"],
            message=(f"{path} {what}. {blame} The parent record "
                     f"was ignored: the cell, the atoms and the symmetry are read from "
                     f"the child's own space group, {sg.xhm()!r}, unchanged. If that "
                     f"space group is the wrong one, nothing else in this read checks "
                     f"it: check it first."),
            suggestion=(f"Compare the space group, the parent's symbol and the "
                        f"transform with the source of the structure (the paper or "
                        f"the database entry). If the parent is not needed, delete "
                        f"the _parent_space_group items; if it is, correct {fix}.")))
    return StatedParent(symbol, transform, dropped=True)


def match_parent(symbol: str | None, transform: str | None, sg, source: str
                 ) -> StatedParent:
    """A stated parent against the operations ``sg`` of its child.

    Every operation of a child, carried through (P, p), is an operation of its
    parent.  A Hermann-Mauguin symbol does not fix the parent's origin (ITC
    Vol. G, 2006, ch. 4.1), and a bare one can name two settings, so the list is
    tried in each setting the symbol names, at the stated origin and then at
    any.

    A list that fits only a setting the symbol does not name is said and not
    used: MAGNDATA states ``I m a 2`` parents on the axes of ``I b m 2``, and
    the symbol then names the type rightly and the axes wrongly.  A list that
    fits no tabulated setting of the type contradicts the parent, and raises
    ``ValueError`` naming ``source``, since the symbol, the transform or the
    list is wrong and nothing says which.
    """
    from .magnetic.operators import parse_transform

    if symbol is None or transform is None:
        absent = PARENT_SYMBOL_TAG if symbol is None else CHILD_TRANSFORM_TAG
        return StatedParent(symbol, transform, unread=f"no {absent} is stated")
    spelled = symbol.replace("_", "")
    try:
        first = get_spacegroup(spelled)
    except ValueError as exc:
        return StatedParent(symbol, transform, unread=(
            f"{PARENT_SYMBOL_TAG} {symbol!r} was not read ({exc})"))
    try:
        basis, origin = parse_transform(transform)
    except (ValueError, ZeroDivisionError) as exc:
        return StatedParent(symbol, transform, unread=(
            f"{CHILD_TRANSFORM_TAG} {transform!r} was not read ({exc})"))
    basis = tuple(tuple(row) for row in basis)
    settings = [first, *map(get_spacegroup, setting_alternatives(spelled)[1])]
    here = _in_parent_cell(sg, basis, origin)
    # with the origin free the stated one drops out, whatever its fractions
    free = _in_parent_cell(sg, basis, (Fraction(0),) * 3)
    for child, anywhere in ((here, False), (free, True)):
        for parent in settings:
            if _belongs(child, parent, anywhere):
                return StatedParent(symbol, transform, parent, basis, tuple(origin))
    others = [g.xhm() for g in gemmi.spacegroup_table()
              if g.number == first.number and g not in settings
              and _belongs(free, g, True)]
    if others:
        return StatedParent(symbol, transform, unread=(
            f"the operations fit {PARENT_SYMBOL_TAG} {symbol!r} only on the axes of "
            f"{' or '.join(map(repr, others))}, so that is the setting to state"))
    raise ValueError(
        f"{source} names a parent structure it is not a child of: carried into the "
        f"parent's cell by {CHILD_TRANSFORM_TAG} {transform!r}, the operations and "
        f"cell translations of {sg.xhm()!r} are not all operations of "
        f"{PARENT_SYMBOL_TAG} {symbol!r}, at any origin or on any axes its type is "
        f"tabulated on. The three contradict each other and nothing says which is "
        f"wrong: correct the parent's symbol, the transform or the child's "
        f"operations, or leave the parent out.")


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
    states it, or with ``anywhere`` after one shift q of its origin: {W | w}
    becomes {W | w + (I − W)·q}.

    The search over q is complete.  Translations are multiples of 1/24, and the
    elementary divisors of I − W are 0, 1, 2, 3 or 6 for a crystallographic W
    (2 for a 2-fold, a mirror or an inversion, 3 for a 3-fold, both for a −6),
    so where a shift exists one is a multiple of 1/144.
    """
    den, fold = gemmi.Op.DEN, 6
    held: dict[tuple, np.ndarray] = {}
    for op in parent.operations():
        rot = tuple(tuple(v // den for v in row) for row in op.rot)
        held.setdefault(rot, np.zeros((den,) * 3, dtype=bool))[
            tuple(v % den for v in op.tran)] = True
    if any(rot not in held for rot, _ in child):
        return False
    fine = den * fold
    shifts = (np.indices((fine,) * 3, dtype=np.int32).reshape(3, -1) if anywhere
              else np.zeros((3, 1), dtype=np.int32))
    turns = [(np.eye(3, dtype=np.int32) - np.array([[int(v) for v in row] for row in rot],
                                                   dtype=np.int32), held[rot], shift)
             for rot, shift in child]
    # a pure translation does not move with q, so it is asked first and once
    for turn, table, shift in sorted(turns, key=lambda t: bool(t[0].any())):
        if not turn.any():
            if not table[tuple(shift % den)]:
                return False
            continue
        at = (fold * shift[:, None].astype(np.int32) + turn @ shifts) % fine
        on_grid = np.flatnonzero(~(at % fold).any(axis=0))
        at = at[:, on_grid] // fold
        shifts = shifts[:, on_grid[table[at[0], at[1], at[2]]]]
        if shifts.shape[1] == 0:
            return False
    return True


def parent_cell_from_file(sg: OperatorGroup, cell: dict[str, float],
                          rounding: dict[str, float], precision: dict[str, float],
                          shown: dict[str, float],
                          parent: StatedParent | None, path: str):
    """The :class:`~rietx.schemas.structure.ParentCell` a file's cell is, and that cell.

    For a child whose group has no tabulated type in the file's axes.  Returns
    ``(record, cell, moved)``: the child's six values as the record derives
    them, and the values that moved by more than the printing explains, for the
    caller to report.

    The printed cell is made symmetric under the child's point group first,
    since a cell printed to a few digits misses that symmetry by its rounding,
    and the symmetric metric is split into the parent's metric and the strains
    (Campbell, Stokes, Tanner & Hatch 2006, *J. Appl. Cryst.* **39**, 607,
    § 4.5).  ``rounding`` is half a unit in each number's last printed digit
    and ``precision`` each number's own uncertainty: its su where the file
    gives one, else ``rounding``.  ``shown`` is the same where a writer that
    drops trailing zeros is allowed for (7.8 beside 5.4371625 is 7.8000000):
    what a strain is judged against, so that none is lost to a short number.

    The symmetric cell is the one nearest the printed six in the sense of
    weighted least squares, each value weighted by 1/``precision``².  An
    unweighted average of the metric lets a coarsely printed angle (``(1)`` in
    the first decimal) pull a length printed to five decimals by many times its
    su.  Inverse-variance weights are the minimum-variance combination of
    measurements of different precision (the Gauss-Markov theorem), and an su
    in brackets is a standard uncertainty (IUCr core dictionary, ``_cell_length_a_su``);
    half a unit of the last digit is the largest error of a number printed
    without one.  With every value exact the weights do not matter, so a cell
    that already has the child's symmetry comes back unchanged.

    * A cell further from the symmetric one than those digits, or the parameter
      table's own tolerance, allow contradicts the operations and is refused.
    * A value that still moves by more than its own ``precision`` is returned
      in ``moved``, for the caller to report.
    * A strain is zero where the cell fitted without it still agrees with every
      printed value to what is ``shown``: the file then does not show it.  (A
      value the fit with every strain already leaves further off than that is
      held to where that fit puts it.)  The other terms are fitted again
      without it, so the cell returned is always the nearest one with the
      strains it keeps.  Several such strains are zero together where the cell
      without all of them still agrees.  Where it does not, one can stand in
      for another and the file does not say which is zero, so all are kept.
      Any other strain is kept, held, as fitted.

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

    # The metrics the child's point group leaves unchanged: the image of the
    # average, as six-vectors (xx, yy, zz, √2·xy, √2·xz, √2·yz).
    pairs = ((0, 1), (0, 2), (1, 2))

    def unvec(v) -> np.ndarray:
        m = np.diag(v[:3]).astype(np.result_type(v, float))
        for k, (i, j) in enumerate(pairs):
            m[i, j] = m[j, i] = v[3 + k] / np.sqrt(2.0)
        return m

    def vec(m) -> np.ndarray:
        return np.concatenate([np.diag(m), [np.sqrt(2.0) * m[i, j] for i, j in pairs]])

    unit_vectors = np.eye(6)
    projector = np.column_stack([vec(average(unvec(e), child_floats)) for e in unit_vectors])
    left, singular, _ = np.linalg.svd(projector)
    invariant = [unvec(left[:, k]) for k in range(int((singular > 1e-9 * singular[0]).sum()))]
    every = np.column_stack([vec(b) for b in invariant])
    # A value printed to the last digit of a double has a precision below what
    # the arithmetic resolves (a few ulp), so that is the least a weight or a
    # reported move is taken from; one printed with no digits to weigh it by is
    # held to the parameter table's own tolerance.
    resolved = {n: 16 * float(np.spacing(max(abs(float(cell[n])), 1.0))) for n in CELL_NAMES}
    floor = np.array([resolved[n] for n in CELL_NAMES])
    sigma = np.array([
        max(precision[n] if precision[n] > 0.0 else
            cell_tie_tolerance(n) * (abs(float(cell[n])) if n in ("a", "b", "c") else 1.0),
            resolved[n]) for n in CELL_NAMES])

    def cell_of(g) -> np.ndarray:
        """The child's six cell values of a parent-axes metric, cosines unsnapped."""
        child = p.T @ unvec(g) @ p
        lengths = np.sqrt(np.diag(child))
        cosines = [child[1, 2] / (lengths[1] * lengths[2]),
                   child[0, 2] / (lengths[0] * lengths[2]),
                   child[0, 1] / (lengths[0] * lengths[1])]
        cosines = np.array(cosines)
        if not np.iscomplexobj(cosines):
            cosines = np.clip(cosines, -1.0, 1.0)
        return np.concatenate([lengths, np.arccos(cosines) * (180.0 / np.pi)])

    def symmetric(values, g0, columns) -> np.ndarray:
        """The metric nearest ``values`` in the span of ``columns``: the minimiser
        of Σ((xᵢ(G) − valueᵢ)/σᵢ)² over G there, by Gauss-Newton from the
        metric's plain average.  The span is every metric of the child's
        symmetry, or those of them without some of the strains.

        The weights differ by many orders of magnitude (a cell printed to a
        double beside one printed to a degree).  A plain solve of the weighted
        rows loses everything the small weights carry, so each step's rows are
        sorted by size and factored with column pivoting, which is stable
        whatever the weights (Powell & Reid 1969, *Proc. IFIP Congress 68*,
        122; Cox & Higham 1998, *SIAM J. Matrix Anal. Appl.* **20**, 297).  A
        step is halved until the weighted misfit does not grow, and the
        iteration stops when the step is below the arithmetic's own resolution.
        """
        from scipy.linalg import qr, solve_triangular

        def misfit(c):
            r = (cell_of(columns @ c) - values) / sigma
            return r if np.isfinite(r).all() else None

        def jacobian(here):
            # complex step: exact to rounding, which the constraint rows' weights need
            jac = np.empty((6, 6))
            for k in range(6):
                step = np.zeros(6, dtype=complex)
                step[k] = 1e-30j
                jac[:, k] = cell_of(here + step).imag / 1e-30
            return jac

        def rows_at(here):
            return (jacobian(here) @ columns) / sigma[:, None]

        def solve(rows, rhs):
            order = np.argsort(-np.linalg.norm(rows, axis=1), kind="stable")
            q, upper, pivot = qr(rows[order], mode="economic", pivoting=True)
            out = np.zeros(rows.shape[1])
            out[pivot] = solve_triangular(upper, q.T @ rhs[order])
            return out

        def descend(c):
            for _ in range(40):
                r = misfit(c)
                if r is None:
                    break
                move = -solve(rows_at(columns @ c), r)
                t = 1.0
                while t > 1e-4:
                    trial = misfit(c + t * move)
                    if trial is not None and trial @ trial <= r @ r:
                        break
                    t /= 2.0
                else:
                    break
                c = c + t * move
                if np.abs(t * move).max() <= 1e-15 * max(np.abs(c).max(), 1.0):
                    break
            r = misfit(c)
            return c, np.inf if r is None else float(r @ r)

        # The plain average lies in the subspace; a cell that already has the
        # symmetry stays exactly where it is, whatever the weights.
        average_c = np.linalg.lstsq(columns, vec(average(g0, child_floats)), rcond=None)[0]
        if (np.abs(cell_of(columns @ average_c) - values) <= floor).all():
            return unvec(columns @ average_c)
        # Two starts, since the misfit is not convex: the average, and the
        # solution of the problem linearised at the printed cell itself.
        g_here = vec(g0)
        starts = [average_c, solve(rows_at(g_here), (jacobian(g_here) @ g_here) / sigma)]
        best = min((descend(c) for c in starts), key=lambda pair: pair[1])
        return unvec(columns @ best[0])

    def split(values, columns=every) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        carried = symmetric(np.asarray(values, dtype=float),
                            inverse.T @ np.asarray(direct_metric_tensor(*values)) @ inverse,
                            columns)
        named = dict(zip(CELL_NAMES, cell_from_metric(average(carried, parent_rotations)),
                         strict=True))
        named.update({n: named[source] for n, source in fixed.ties.items()})
        named.update({n: float(v) for n, v in fixed.fixed_angles.items()})
        six = np.array([named[n] for n in CELL_NAMES])
        strains, _ = strain_amplitudes(six, p, p.T @ carried @ p, basis, fixed.fixed_angles)
        return six, strains, np.array(cell_from_metric(p.T @ carried @ p))

    stated = np.array([float(cell[n]) for n in CELL_NAMES])
    six, strains, averaged = split(stated)
    if not (np.isfinite(six).all() and np.isfinite(strains).all()
            and np.isfinite(averaged).all()):
        raise ValueError(
            f"{path}: the cell and the operation list of {sg.label!r} contradict each "
            f"other. The operations, read through the parent {group.xhm()!r} and "
            f"{parent.transform!r}, allow no cell near the one the file states, "
            f"{', '.join(f'{n} = {v:g}' for n, v in zip(CELL_NAMES, stated, strict=True))}. "
            f"The reader cannot tell which is wrong: correct the cell, or state the "
            f"operations of the lower symmetry it has.")

    # how far the printed rounding can move each value of the symmetric cell
    by_print = np.zeros(6)
    for i, name in enumerate(CELL_NAMES):
        if rounding[name] > 0.0:
            step = stated.copy()
            step[i] += rounding[name]
            by_print += np.abs(split(step)[2] - averaged)
    apart = []
    for i, name in enumerate(CELL_NAMES):
        if cell_tie_deviation(name, stated[i], averaged[i]) <= cell_tie_tolerance(name):
            continue
        if abs(averaged[i] - stated[i]) > rounding[name] + by_print[i]:
            apart.append(f"{name} = {stated[i]:g} where they give {averaged[i]:g}")
    if apart:
        raise ValueError(
            f"{path}: the cell and the operation list of {sg.label!r} contradict each "
            f"other. The operations, read through the parent {group.xhm()!r} and "
            f"{parent.transform!r}, make the cell symmetric, and the file states "
            f"{'; '.join(apart)}, further apart than its printed digits. The reader "
            f"cannot tell which is wrong: correct the cell, or state the operations of "
            f"the lower symmetry it has.")

    def read_as(six, strains) -> tuple[tuple[float, ...], dict[str, tuple[float, float]]]:
        """The child's cell of that parent and strains, and what it moves by
        more than the value's own precision."""
        derived = cell_from_metric(child_metric(six, p, strains, basis))
        return derived, {
            name: (float(stated[i]), float(derived[i])) for i, name in enumerate(CELL_NAMES)
            if abs(derived[i] - stated[i]) > max(precision[name], resolved[name])}

    # The metrics of the parent's own symmetry, and one direction per strain: the
    # lengths a pattern mixes are tied in the parent, so L·E·L keeps its direction
    # whatever the lengths are.
    of_parent = np.column_stack([vec(average(unvec(e), parent_rotations)) for e in unit_vectors])
    left, singular, _ = np.linalg.svd(of_parent)
    of_parent = left[:, singular > 1e-9 * singular[0]]
    edges = np.diag(six[:3])
    of_strain = [vec(edges @ np.asarray(e, dtype=float) @ edges) for e in basis]
    derived, moved = read_as(six, strains)
    allowed = np.array([max(shown[n], resolved[n]) for n in CELL_NAMES])
    allowed = np.maximum(allowed, np.abs(np.array(derived) - stated) + floor)

    def without(gone):
        """The read fitted again with those strains zero, or None where the
        cell left does not agree with the printed values."""
        rest = [j for j in range(len(basis)) if j not in gone]
        columns = np.column_stack([of_parent, *(of_strain[j] / np.linalg.norm(of_strain[j])
                                                for j in rest)])
        left_six, left_strains, _ = split(stated, columns)
        left_strains = np.where(np.isin(np.arange(len(basis)), rest), left_strains, 0.0)
        cell_left, moved_left = read_as(left_six, left_strains)
        # a fit that ran off the metrics gives NaN, which agrees with nothing
        if not (np.abs(np.array(cell_left) - stated) <= allowed).all():
            return None
        return left_six, left_strains, cell_left, moved_left

    unseen = [k for k in range(len(basis)) if without([k]) is not None]
    if unseen and (read := without(unseen)) is not None:
        six, strains, derived, moved = read
    record = ParentCell(
        space_group=group.xhm(), transform=format_transform(exact, parent.origin),
        cell=Cell(**{n: Parameter(value=float(v))
                     for n, v in zip(CELL_NAMES, six, strict=True)}),
        strain=[Parameter(value=float(s)) for s in strains])
    return record, dict(zip(CELL_NAMES, derived, strict=True)), moved
