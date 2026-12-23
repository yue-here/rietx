"""A child of a centred parent in a cell smaller than the parent's conventional one (#2026).

``displacive_statement`` lists the parent operations acting on a field over
the child cell (``_parent_actions``) as every operation of the parent's list
plus each integer vector modulo the child lattice (``_lost_translations``);
``amplitude_action`` lists those whose rotation keeps the child lattice.  For a
centred parent and a fractional P, the integer vectors fall into
h = |det P| × (the order of P's columns modulo ℤ³) classes, not |det P|, and
the old count check refused every such child.  What is pinned, and against what:

* **The count.**  The classes are h, and with the centrings the parent's
  operation list carries they reach |det P| × (lattice points per conventional
  parent cell) parent lattice points (Souvignier 2016, *International Tables
  for Crystallography* Vol. A, 6th ed., ch. 1.3, pp. 24–25), the number of
  parent atoms ``mode_amplitudes`` finds in the child cell divided by the
  parent atoms in one primitive cell.
* **The amplitudes.**  The statement's modes, summed per irrep, return
  ``mode_amplitudes``' A_τ on the same parent, child and transform: that route
  never needed the lost translations, so it is the reference (Yue, #2026).
* **The actions.**  A mode field is periodic on the child lattice, so an
  operation acts through its coset {R|t + RΔ}, Δ in the child lattice, and
  a complete set holds |G| × |det P| actions, one per coset.  Keeping only the
  rotations that keep the child lattice is the negative arm: it flags a
  non-identity field ``parent_invariant``.  Where the set is short of
  |G| × |det P| (P = diag(2, 1, 1) of Pm-3m and of Im-3m), it still holds every
  translation and an operation of every rotation, and flags every mode as the
  complete set does.
* **The cases.**  Fm-3m → P2₁/n (the issue's double perovskite, |det P| = ½,
  32 of 48 rotations moving the child lattice), and the primitive cell of an
  I, a C and an R (hexagonal axes) parent with a P1 child, where every parent
  rotation keeps the child lattice.  A primitive parent's list is the integer
  box walk, unchanged; and one F cell whose classes the box does not all reach
  pins the completing walk.

Every structure here is synthetic: ideal parent positions nudged by hand.
"""

from __future__ import annotations

import collections
import itertools
import math

import numpy as np
import pytest

from rietx.crystallography.representation import distortion as D
from rietx.crystallography.symmetry import resolve_group, site_orbit
from rietx.schemas.common import Parameter as P
from rietx.schemas.structure import Atom, Cell, Phase

NUDGES = [(0.011, -0.007, 0.004), (-0.006, 0.009, 0.013), (0.008, 0.012, -0.005),
          (-0.010, 0.003, 0.007)]


def _cell(a, b, c, alpha=90.0, beta=90.0, gamma=90.0):
    return Cell(a=P(value=a), b=P(value=b), c=P(value=c), alpha=P(value=alpha),
                beta=P(value=beta), gamma=P(value=gamma))


def _atom(label, species, xyz):
    return Atom(label=label, species=species, x=P(value=float(xyz[0])),
                y=P(value=float(xyz[1])), z=P(value=float(xyz[2])), occ=P(value=1.0),
                biso=P(value=0.4))


def _phase(name, group, cell, atoms):
    return Phase(name=name, space_group=group, cell=cell, scale=P(value=1.0), atoms=atoms)


def _child_cell(parent_metric, big):
    g = big.T @ parent_metric @ big
    lengths = np.sqrt(np.diag(g))
    angles = [math.degrees(math.acos(g[i, j] / lengths[i] / lengths[j]))
              for i, j in ((1, 2), (0, 2), (0, 1))]
    return _cell(*lengths, *angles)


def _p1_child(parent, transform):
    """Every parent atom in the child cell, nudged off its site, in P 1."""
    big, small = (np.asarray(x, dtype=float) for x in transform)
    ref = D._reference(parent, big, small)
    atoms = [_atom(f"{s}{i}", s, np.mod(c + np.array(NUDGES[i % len(NUDGES)]), 1.0))
             for i, (c, s) in enumerate(zip(ref.child_frac, ref.species))]
    return _phase("child", "P 1", _child_cell(D._cell_metric(parent.cell), big), atoms)


def _double_perovskite():
    """The issue's Fm-3m → P2₁/n case: r_parent = P r_child + p."""
    a = 8.0
    parent = _phase("parent", "F m -3 m", _cell(a, a, a), [
        _atom("Ni", "Ni", (0, 0, 0)), _atom("Re", "Re", (0.5, 0.5, 0.5)),
        _atom("Mn", "Mn", (0.25, 0.25, 0.25)), _atom("O", "O", (0.25, 0, 0))])
    transform = ([[0.5, -0.5, 0.0], [0.5, 0.5, 0.0], [0.0, 0.0, 1.0]], [-0.25, -0.25, 0.0])
    big, small = (np.asarray(x, dtype=float) for x in transform)

    def to_child(r):
        return np.mod(np.linalg.inv(big) @ (np.array(r, dtype=float) - small), 1.0)

    child = _phase("child", "P 1 21/n 1", _cell(a / 2 ** 0.5, a / 2 ** 0.5, a), [
        _atom("Ni", "Ni", to_child((0, 0, 0))), _atom("Re", "Re", to_child((0.5, 0.5, 0.5))),
        _atom("Mn", "Mn", to_child((0.25, 0.25, 0.25)) + [0.01, 0, 0]),
        _atom("O1", "O", to_child((0.25, 0, 0)) + [0, 0.01, 0]),
        _atom("O2", "O", to_child((0, 0.25, 0)) + [0.01, 0, 0]),
        _atom("O3", "O", to_child((0, 0, 0.25)) + [0, 0, 0.005])])
    return parent, child, transform


def _primitive_case(name):
    if name == "I":
        parent = _phase("parent", "I m -3 m", _cell(4.0, 4.0, 4.0), [
            _atom("W", "W", (0, 0, 0)), _atom("O", "O", (0, 0.5, 0.5))])
        transform = ([[-0.5, 0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, -0.5]], [0, 0, 0])
    elif name == "C":
        parent = _phase("parent", "C m m m", _cell(5.0, 7.0, 3.0), [
            _atom("Cu", "Cu", (0, 0, 0)), _atom("O", "O", (0, 0.5, 0.5)),
            _atom("La", "La", (0, 0.3, 0.5))])
        transform = ([[0.5, -0.5, 0.0], [0.5, 0.5, 0.0], [0.0, 0.0, 1.0]], [0, 0, 0])
    else:  # R on hexagonal axes, obverse; the child is the primitive rhombohedral cell
        parent = _phase("parent", "R -3 m:H", _cell(5.0, 5.0, 14.0, gamma=120.0), [
            _atom("Bi", "Bi", (0, 0, 0.4)), _atom("Te", "Te", (0, 0, 0))])
        transform = ([[2 / 3, -1 / 3, -1 / 3], [1 / 3, 1 / 3, -2 / 3], [1 / 3, 1 / 3, 1 / 3]],
                     [0, 0, 0])
    return parent, _p1_child(parent, transform), transform


def _case(name):
    return _double_perovskite() if name == "F" else _primitive_case(name)


def _lattice_points(parent, transform):
    """(points the lost translations reach with the centrings, |det P| × centrings,
    parent atoms in the child cell per primitive parent cell)."""
    big = np.asarray(transform[0], dtype=float)
    rot, tran = D._operations(D._group(parent))
    centrings = D._centrings(rot, tran)
    inv = np.linalg.inv(big)
    lost = D._lost_translations(big, centrings)
    reached = {tuple(np.round(D._wrap(inv @ (t + c)), 6)) for t in lost for c in centrings}
    ref = D._reference(parent, big, np.asarray(transform[1], dtype=float))
    group = D._group(parent)
    conventional = sum(site_orbit(group, np.array([a.x.value, a.y.value, a.z.value])).multiplicity
                       for a in parent.atoms)
    per_primitive = conventional / len(centrings)
    return len(reached), abs(np.linalg.det(big)) * len(centrings), len(ref.species) / per_primitive


def _per_irrep(statement) -> dict[tuple, float]:
    sums: dict[tuple, float] = collections.defaultdict(float)
    for mode in statement.phase.distortion_modes.modes:
        sums[(mode.irrep, tuple(mode.k))] += mode.amplitude.value ** 2
    return {k: math.sqrt(v) for k, v in sums.items()}


@pytest.mark.parametrize("name", ["F", "I", "C", "R"])
def test_the_lost_translations_reach_every_parent_lattice_point_in_the_child_cell(name):
    parent, _, transform = _case(name)
    reached, expected, from_atoms = _lattice_points(parent, transform)
    assert reached == pytest.approx(expected, abs=1e-9)
    assert reached == pytest.approx(from_atoms, abs=1e-9)


@pytest.mark.parametrize("name", ["F", "I", "C", "R"])
def test_a_centred_parents_sub_conventional_child_is_stated_with_mode_amplitudes_a_tau(name):
    parent, child, transform = _case(name)
    statement = D.displacive_statement(parent, child, transform)  # raised before #2026
    reference = D.mode_amplitudes(parent, child, transform)
    per_irrep = _per_irrep(statement)
    assert set(per_irrep) == {(r.irrep, tuple(r.k)) for r in reference.rows}
    for row in reference.rows:
        assert per_irrep[(row.irrep, tuple(row.k))] == pytest.approx(row.amplitude, abs=1e-12)
    assert sum(a * a for a in per_irrep.values()) == pytest.approx(reference.total ** 2, abs=1e-12)
    assert len(D.amplitude_action(statement.phase).operations) > 0  # its lattice-keeping part, from the record


def _lattice_keeping(actions):
    """The actions whose child-frame rotation is an integer matrix: R keeps the child lattice."""
    return [a for a in actions if float(np.abs(a[0] - np.rint(a[0])).max()) < 1e-9]


def _doubled_cubic(name):
    """Pm-3m or Im-3m with P = diag(2, 1, 1): 32 of 48 rotations move the child lattice."""
    parent = _phase("parent", {"Pm": "P m -3 m", "Im": "I m -3 m"}[name], _cell(4.0, 4.0, 4.0), [
        _atom("Cu", "Cu", (0, 0, 0)), _atom("O", "O", (0.2, 0, 0))])
    transform = ([[2.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], [0, 0, 0])
    return parent, _p1_child(parent, transform), transform


def _fixed_by(v, actions) -> bool:
    """Whether every action leaves ``v`` unchanged, as the statement's flag asks."""
    scale = max(float(np.abs(v).max()), 1e-300)
    return all(float(np.abs(D._act(a, v) - v).max()) <= D._RANK_TOL * scale for a in actions)


def _mode_fields(parent, basis, ref):
    labels = [a.label for a in parent.atoms]
    return [(comp.irrep, tuple(comp.k), v) for comp in basis.components
            for _, v in D._site_modes(comp, ref, labels, D._whitener(basis))]


@pytest.mark.parametrize("name", ["F", "I", "C", "R"])
def test_the_actions_are_one_per_coset_of_the_child_lattice(name):
    """|G| × |det P| actions: one per coset {R|t + RΔ}, Δ in the child lattice.

    In the I, C and R primitive cells every rotation keeps the child lattice;
    in Fm-3m → P2₁/n 32 of the 48 rotations move it, and the count is still
    |G| × |det P| = 192 × ½.  ``amplitude_action`` keeps only the rotations
    that keep the child lattice, so its count is that subset's.
    """
    parent, child, transform = _case(name)
    big, small = (np.asarray(x, dtype=float) for x in transform)
    rot, _ = D._operations(D._group(parent))
    basis, ref = D._distortion_basis(parent, child, transform, "average")
    expected = round(len(rot) * abs(np.linalg.det(big)))
    whole = D._parent_actions(parent, ref, big, small)
    assert len(whole) == expected
    statement = D.displacive_statement(parent, child, transform)
    assert len(D.amplitude_action(statement.phase).operations) == len(_lattice_keeping(whole))
    if name == "F":
        assert (len(whole), len(_lattice_keeping(whole))) == (96, 32)


def test_the_permutation_depends_on_an_operation_only_through_its_coset_of_the_child_lattice():
    """Fm-3m → P2₁/n: ``_permutation`` is unchanged by t → t + RΔ for every operation
    and child basis vector Δ, and t → t + Δ changes it, for rotations that move the
    child lattice only.

    A mode field is periodic on the child lattice, so g·u depends on g only
    through g composed with a child translation applied first, {R|t + RΔ}.
    """
    parent, child, transform = _double_perovskite()
    big, small = (np.asarray(x, dtype=float) for x in transform)
    _, ref = D._distortion_basis(parent, child, transform, "average")
    inv = np.linalg.inv(big)
    rot, tran = D._operations(D._group(parent))
    moved_by_left_shift = set()
    for r, t in zip(rot, tran):
        keeps = float(np.abs(inv @ r @ big - np.rint(inv @ r @ big)).max()) < 1e-9
        perm = D._permutation(r, t, ref, inv, small)
        for delta in big.T:
            right = D._permutation(r, t + r.astype(float) @ delta, ref, inv, small)
            assert np.array_equal(right, perm)
            left = D._permutation(r, t + delta, ref, inv, small)
            if not np.array_equal(left, perm):
                assert not keeps  # a rotation that keeps the child lattice: RΔ' = Δ
                moved_by_left_shift.add(r.tobytes())
    assert moved_by_left_shift  # the positive arm: the side the shift is applied on matters


def test_keeping_only_the_lattice_keeping_actions_flags_a_non_identity_field_parent_invariant():
    """Fm-3m → P2₁/n: the S6 k = 0 field is moved by the whole set and fixed by the 32
    actions whose rotation keeps the child lattice; the statement's flags are the whole set's."""
    parent, child, transform = _double_perovskite()
    big, small = (np.asarray(x, dtype=float) for x in transform)
    basis, ref = D._distortion_basis(parent, child, transform, "average")
    whole = D._parent_actions(parent, ref, big, small)
    kept = _lattice_keeping(whole)
    assert len(kept) < len(whole)

    wrong = [(irrep, k) for irrep, k, v in _mode_fields(parent, basis, ref)
             if _fixed_by(v, kept) and not _fixed_by(v, whole)]
    assert wrong == [("S6", ("0", "0", "0"))]
    statement = D.displacive_statement(parent, child, transform)
    flags = {(m.irrep, tuple(m.k), m.parent_invariant) for m in statement.phase.distortion_modes.modes}
    assert ("S6", ("0", "0", "0"), False) in flags
    assert ("S6", ("0", "0", "0"), True) not in flags


@pytest.mark.parametrize("name, reached, cosets", [("Pm", 64, 96), ("Im", 128, 192)])
def test_a_set_short_of_cosets_still_flags_every_mode_as_the_complete_set_does(name, reached, cosets):
    """P = diag(2, 1, 1): the integer vectors are not distinct modulo RΔ, so cosets are missed.

    The flag does not need them: the set holds every parent translation of the
    child cell and an operation of every rotation, and a field the translations
    fix is periodic on the parent lattice.  The complete set here is every
    listed operation with the integer shifts {0, 1}³.
    """
    parent, child, transform = _doubled_cubic(name)
    big, small = (np.asarray(x, dtype=float) for x in transform)
    basis, ref = D._distortion_basis(parent, child, transform, "average")
    rot, tran = D._operations(D._group(parent))
    inv = np.linalg.inv(big)
    complete = {}
    for r, t in zip(rot, tran):
        for shift in itertools.product((0.0, 1.0), repeat=3):
            perm = D._permutation(r, t + np.array(shift), ref, inv, small)
            complete[r.tobytes(), perm.tobytes()] = (inv @ r.astype(float) @ big, perm)
    complete = list(complete.values())
    whole = D._parent_actions(parent, ref, big, small)
    assert (len(whole), len(complete)) == (reached, cosets)
    assert cosets == round(len(rot) * abs(np.linalg.det(big)))

    def rotations(actions):
        return collections.Counter(np.round(rc, 6).tobytes() for rc, _ in actions)

    identity = np.eye(3).tobytes()
    assert rotations(whole)[identity] == rotations(complete)[identity]  # every translation
    assert set(rotations(whole)) == set(rotations(complete))            # every rotation
    fields = _mode_fields(parent, basis, ref)
    flags = [_fixed_by(v, whole) for *_, v in fields]
    assert flags == [_fixed_by(v, complete) for *_, v in fields]
    assert any(flags) and not all(flags)
    record = D.displacive_statement(parent, child, transform).phase.distortion_modes
    assert sorted((m.irrep, tuple(m.k), m.parent_invariant) for m in record.modes) == sorted(
        (irrep, k, flag) for (irrep, k, _), flag in zip(fields, flags))


def _box_walk(big) -> list[np.ndarray]:
    """The integer vectors of the child cell's box, one per class: the list before #2026."""
    inv = np.linalg.inv(big)
    corners = np.array([big @ np.array(c, float) for c in itertools.product((0, 1), repeat=3)])
    lo, hi = np.floor(corners.min(axis=0)).astype(int), np.ceil(corners.max(axis=0)).astype(int)
    seen: dict[tuple, np.ndarray] = {}
    for t in itertools.product(*(range(a, b + 1) for a, b in zip(lo, hi))):
        seen.setdefault(tuple(np.round(D._wrap(inv @ np.array(t, float)), 6)), np.array(t, float))
    return list(seen.values())


@pytest.mark.parametrize("big", [
    [[2, 0, 0], [0, 1, 0], [0, 0, 1]],
    [[1, 0, -1], [0, 2, 0], [1, 0, 1]],     # LaMnO₃'s Pnma cell on Pm-3m
    [[1, 1, 0], [-1, 1, 0], [0, 0, 2]],
])
def test_a_primitive_parents_lost_translations_are_the_box_walk_unchanged(big):
    big = np.asarray(big, dtype=float).T
    rot, tran = D._operations(resolve_group("P m -3 m", None))
    lost = D._lost_translations(big, D._centrings(rot, tran))
    walk = _box_walk(big)
    assert len(lost) == round(abs(np.linalg.det(big)))
    assert all(np.array_equal(a, b) for a, b in zip(lost, walk, strict=True))


def test_a_class_the_box_misses_is_reached_by_the_walk():
    """F m -3 m, |det P| = 5/2: P's columns have order 2 modulo ℤ³, so h = 5; the box finds 4."""
    big = np.array([[0.0, 0.0, 2.5], [0.0, 1.0, 0.5], [1.0, -1.0, 0.0]])
    rot, tran = D._operations(resolve_group("F m -3 m", None))
    centrings = D._centrings(rot, tran)
    lost = D._lost_translations(big, centrings)
    assert len(_box_walk(big)) == 4
    assert len(lost) == 5
    inv = np.linalg.inv(big)
    assert len({tuple(np.round(D._wrap(inv @ t), 6)) for t in lost}) == 5
    reached = {tuple(np.round(D._wrap(inv @ (t + c)), 6)) for t in lost for c in centrings}
    assert len(reached) == 10  # |det P| × 4 lattice points per F cell


def test_the_count_check_still_refuses_a_child_lattice_outside_the_parents():
    """The positive arm: ½a, b, c on a primitive parent is no supercell, so the points miscount."""
    big = np.diag([0.5, 1.0, 1.0])
    rot, tran = D._operations(resolve_group("P m -3 m", None))
    with pytest.raises(RuntimeError, match="miscount"):
        D._lost_translations(big, D._centrings(rot, tran))


@pytest.mark.parametrize("decimals", [5, 6])
def test_a_six_decimal_approximation_of_thirds_is_refused_at_once(decimals):
    """P entries rounded to decimals never close the walks (period up to 10**6): refuse, in seconds.

    The positive arm is the exact R matrix, which `test_a_centred_parents_...` states.
    """
    import time

    parent, child, transform = _primitive_case("R")
    rounded = np.round(np.asarray(transform[0], dtype=float), decimals)
    rot, tran = D._operations(D._group(parent))
    start = time.monotonic()
    with pytest.raises(ValueError, match="not a simple rational"):
        D._lost_translations(rounded, D._centrings(rot, tran))
    assert time.monotonic() - start < 5
    # the public path: P of the same kind, triangular so its determinant is exactly 1/3
    big = [[1, 0, 0.666667], [0, 1, 0.333333], [0, 0, 1 / 3]]
    start = time.monotonic()
    with pytest.raises(ValueError, match="not a simple rational"):
        D.displacive_statement(parent, _p1_child(parent, (big, [0, 0, 0])), (big, [0, 0, 0]))
    assert time.monotonic() - start < 30
    # the exact matrix passes the gate
    exact = np.asarray(transform[0], dtype=float)
    assert len(D._lost_translations(exact, D._centrings(rot, tran))) >= 1
