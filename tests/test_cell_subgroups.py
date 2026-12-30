"""Every subgroup of a space group whose translations contain a stated cell's (WP-2069 chunk A).

:func:`~rietx.crystallography.representation.subgroups.in_cell` takes L₀, the
largest sublattice of the cell's lattice the point group keeps, lists every
subgroup of G/L₀ that contains the cell's translations by cyclic extension
(Neubüser 1960), groups them into G-conjugacy classes, and states each class and
each of its conjugates in the cell with an exactly checked (P, p).  What is pinned,
and against what (never a count alone, because under a transposed action every
count passes too: root CLAUDE.md § Invariants):

* **L₀** against a brute-force membership test (v ∈ L₀ iff W⁻¹v ∈ L_c for every
  W), on the four minimal cubic cells (Γ: L; X: 2L; M: the body-centred
  sublattice of index 4; R: the face-centred one of index 2), the two perovskite
  cells (2L), and tetragonal and hexagonal cells the point group does not keep.
* **The point-group negative control.**  In the parent's own cell the list is
  the parent's translationengleiche subgroups: for Pm-3m, m-3m's 98 subgroups in
  33 classes, each matched operation by operation against an independent
  closure enumeration of gemmi's rotations, with named members.  Positive arm:
  the X cell adds the k-subgroup P4/mmm with 2c, which the parent's cell lacks.
* **Literature (P, p)**: Howard & Stokes (1998), *Acta Cryst.* B54, 782, Table 1
  (p. 785; B at the origin), fifteen tilt systems each with its group, lattice
  vectors and origin.  In the a⁺b⁻b⁻ cell (2a, b + c, b − c) each is described by
  exactly one class when its lattice contains the cell's and by none otherwise;
  the I4/mcm one in its own cell.  The LaMnO₃ Pnma of ``gsas2_bt1_lamno3.cif``
  with the (P, p) ``test_distortion_candidates.py`` uses, in its cell.
* **Non-symmorphic, centred and low-symmetry parents**: Fd-3m (both origin
  choices) and Im-3m in their conventional cells, with named classes and the
  enantiomorph pair P4₃32/P4₁32 in one class; Pnma in a 2a cell.
* **Cross-checks**: every ``maximal(G, supercell=P)`` result is one class's
  conjugate (WP-2069 lists this as chunk D; it is cheap, so it is here); every
  child ``distortion_candidates`` states is one class's conjugate, with its group.
* **Invariants**: two orders of cyclic extension give one list; three pairs of
  parent settings give one multiset of (index, conjugate count, conjugate groups);
  the integer tables agree with exact Fraction products, and a transposed action
  would not; every conjugate's (P, p), rebuilt from gemmi's setting of its symbol,
  is that conjugate and no other.
* **Refusals** with their text: a string, a (P, p) pair, a wrong shape, a
  singular cell, a column outside the parent's lattice.
* **Slow**: the 2a, 2b, 2c cell of Pm-3m (7082 subgroups in 1427 classes, the
  #1225 spike's count reproduced), with every child of ``distortion_candidates``
  at Γ, X, M and R and all fifteen Howard & Stokes tilt systems in it; and each
  R-point child in its own cell.
"""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.magnetic import isotropy as I
from rietx.crystallography.representation import subgroups as S
from rietx.crystallography.representation.subgroups import in_cell
from rietx.crystallography.symmetry import OperatorGroup

pytestmark = pytest.mark.xdist_group("cell-subgroups")  # module fixtures built once

DATA = Path(__file__).parent / "data"
h = Fraction(1, 2)
I3 = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]


def cols(*columns):
    """A matrix from its columns (the cell's axes in the parent's fractions)."""
    return [[c[i] for c in columns] for i in range(3)]


X_CELL = cols((1, 0, 0), (0, 1, 0), (0, 0, 2))
LAMNO3_P = [[1, 0, -1], [0, 2, 0], [1, 0, 1]]  # a+c, 2b, -a+c (test_distortion_candidates.py)
LAMNO3_ORIGIN = [h, 0, h]
HS_CELL = cols((0, 1, 1), (2, 0, 0), (0, 1, -1))  # Howard & Stokes's a+b-b- cell
CUBE2 = cols((2, 0, 0), (0, 2, 0), (0, 0, 2))

#: Howard & Stokes (1998), Table 1, printed p. 785: group (gemmi spelling of their
#: setting: R-3c hexagonal, P4_2/nmc origin choice 2, monoclinic unique axis b),
#: lattice vectors and origin, in Pm-3m's lattice with B at the origin.
HOWARD_STOKES = [
    ("a0a0a0", "P m -3 m", 221, [(1, 0, 0), (0, 1, 0), (0, 0, 1)], (0, 0, 0)),
    ("a0a0c+", "P 4/m b m", 127, [(1, 1, 0), (-1, 1, 0), (0, 0, 1)], (0, 0, 0)),
    ("a0b+b+", "I 4/m m m", 139, [(0, 2, 0), (0, 0, 2), (2, 0, 0)], (h, h, Fraction(3, 2))),
    ("a+a+a+", "I m -3", 204, [(2, 0, 0), (0, 2, 0), (0, 0, 2)], (h, h, h)),
    ("a+b+c+", "I m m m", 71, [(2, 0, 0), (0, 2, 0), (0, 0, 2)], (h, h, h)),
    ("a0a0c-", "I 4/m c m", 140, [(1, 1, 0), (-1, 1, 0), (0, 0, 2)], (0, 0, 0)),
    ("a0b-b-", "I m m a", 74, [(0, 1, 1), (2, 0, 0), (0, 1, -1)], (0, 0, 0)),
    ("a-a-a-", "R -3 c:H", 167, [(-1, 1, 0), (0, -1, 1), (2, 2, 2)], (0, 0, 0)),
    ("a0b-c-", "C 1 2/m 1", 12, [(0, -2, 0), (2, 0, 0), (0, 1, 1)], (h, h, 0)),
    ("a-b-b-", "C 1 2/c 1", 15, [(2, -1, -1), (0, 1, -1), (0, 1, 1)], (h, h, 0)),
    ("a-b-c-", "P -1", 2, [(0, 1, 1), (1, 0, 1), (1, 1, 0)], (0, 0, 0)),
    ("a0b+c-", "C m c m", 63, [(2, 0, 0), (0, 0, -2), (0, 2, 0)], (h, 0, h)),
    ("a+b-b-", "P n m a", 62, [(0, 1, 1), (2, 0, 0), (0, 1, -1)], (0, 0, 0)),
    ("a+b-c-", "P 1 21/m 1", 11, [(0, -1, 1), (2, 0, 0), (0, 1, 1)], (0, 0, 0)),
    ("a+a+c-", "P 42/n m c:2", 137, [(2, 0, 0), (0, 2, 0), (0, 0, 2)], (0, 0, -1)),
]


def _atom(label, species, x, y, z):
    return rx.Atom(label=label, species=species, x=rx.Parameter(value=x),
                   y=rx.Parameter(value=y), z=rx.Parameter(value=z))


def _perovskite():
    return rx.Phase(name="cubic", space_group="P m -3 m", cell=rx.Cell.cubic(3.9), atoms=[
        _atom("Mn", "Mn", 0, 0, 0), _atom("La", "La", 0.5, 0.5, 0.5), _atom("O", "O", 0.5, 0, 0)])


def describing(result, symbol, transform):
    return [c for c in result.classes if c.describes(symbol, transform)]


def signature(result):
    """What two settings of one parent must share: per class, its index, conjugate
    count and the groups of its conjugates."""
    return Counter((c.index, len(c.conjugates), tuple(sorted(Counter(d.number for d in c.conjugates).items())))
                   for c in result.classes)


@pytest.fixture(scope="module")
def own_cell():
    return in_cell("P m -3 m", I3)


@pytest.fixture(scope="module")
def x_cell():
    return in_cell("P m -3 m", X_CELL)


@pytest.fixture(scope="module")
def lamno3_cell():
    return in_cell("P m -3 m", LAMNO3_P)


@pytest.fixture(scope="module")
def hs_cell():
    return in_cell("P m -3 m", HS_CELL)


@pytest.fixture(scope="module")
def fd3m():
    return in_cell("F d -3 m:2", I3)


# ---------------------------------------------------------------------- L0

def _brute_l0(group, cell, box=4):
    """{v in the box : W⁻¹v ∈ L_c for every W of the point group}, by membership."""
    rots = {tuple(tuple(int(x) // gemmi.Op.DEN for x in row) for row in op.rot)
            for op in gemmi.find_spacegroup_by_name(group).operations()}
    Pinv = np.linalg.inv(np.array(cell, float))
    out = set()
    for v in product(range(-box, box + 1), repeat=3):
        if all(np.allclose(Pinv @ (np.linalg.inv(np.array(W, float)) @ v),
                           np.rint(Pinv @ (np.linalg.inv(np.array(W, float)) @ v)))
               for W in rots):
            out.add(v)
    return out


@pytest.mark.parametrize("group, cell, index", [
    ("P m -3 m", I3, 1),                                   # Gamma: L itself
    ("P m -3 m", X_CELL, 8),                               # X: 2L
    ("P m -3 m", cols((1, 1, 0), (-1, 1, 0), (0, 0, 1)), 4),  # M: x = y = z mod 2
    ("P m -3 m", cols((0, 1, 1), (1, 0, 1), (1, 1, 0)), 2),   # R: kept, so L0 = L_c
    ("P m -3 m", LAMNO3_P, 8),
    ("P m -3 m", CUBE2, 8),
    ("P 4/m m m", cols((2, 0, 0), (0, 1, 0), (0, 0, 1)), 4),  # 2a, 2b, c: not 2L
    ("P 6/m m m", cols((2, 0, 0), (0, 1, 0), (0, 0, 1)), 4),  # 2a, 2b, c
    ("P 6/m m m", cols((1, 0, 0), (0, 1, 0), (0, 0, 2)), 2),  # kept by 6/mmm
])
def test_l0_is_the_largest_sublattice_the_point_group_keeps(group, cell, index):
    G, _, _, Q, _ = S._quotient_of(group, cell)  # in_cell's own first step; the listing is not needed
    sublattice = S._mm(G.L, Q.basis)
    L0 = np.array([[float(x) for x in row] for row in sublattice])
    assert round(abs(np.linalg.det(L0))) == index
    order = len(gemmi.find_spacegroup_by_name(group).operations())
    assert Q.n == order * index
    inv = np.linalg.inv(L0)
    members = {v for v in product(range(-4, 5), repeat=3)
               if np.allclose(inv @ v, np.rint(inv @ v))}
    assert members == _brute_l0(group, cell)


# ---------------------------------------------------------------------- the point-group control

def _point_subgroups(symbol):
    """Every subgroup of the point group by closure, independent of in_cell."""
    rots = sorted({tuple(tuple(int(x) // gemmi.Op.DEN for x in row) for row in op.rot)
                   for op in gemmi.find_spacegroup_by_name(symbol).operations()})

    def mul(a, b):
        return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
                     for i in range(3))

    def close(gens):
        found = {tuple(map(tuple, np.eye(3, dtype=int)))}
        frontier = list(found)
        while frontier:
            new = [mul(g, a) for a in frontier for g in gens]
            frontier = [x for x in set(new) if x not in found]
            found.update(frontier)
        return frozenset(found)

    subs = {close(())}
    frontier = list(subs)
    while frontier:
        nxt = []
        for s in frontier:
            for g in rots:
                if g not in s:
                    t = close(tuple(s) + (g,))
                    if t not in subs:
                        subs.add(t)
                        nxt.append(t)
        frontier = nxt
    inverse = {g: next(x for x in rots if mul(g, x) == tuple(map(tuple, np.eye(3, dtype=int))))
               for g in rots}
    classes = set()
    for s in subs:
        classes.add(frozenset(frozenset(mul(mul(g, x), inverse[g]) for x in s) for g in rots))
    return subs, classes


def test_in_its_own_cell_the_list_is_the_point_groups_subgroups(own_cell):
    """m-3m: 98 subgroups in 33 classes, matched set for set against a closure."""
    subs, classes = _point_subgroups("P m -3 m")
    assert (len(subs), len(classes)) == (98, 33)
    assert (own_cell.subgroup_count, len(own_cell.classes)) == (98, 33)
    ours = set()
    for c in own_cell.classes:
        assert c.class_size == len(c.conjugates)  # every conjugate keeps L, so all fit
        for d in c.conjugates:
            ours.add(frozenset(S._rebuild(d.symbol, d.transform).reps))
    assert ours == subs
    named = {(c.number, c.index, len(c.conjugates)) for c in own_cell.classes}
    assert {(221, 1, 1), (123, 3, 3), (166, 4, 4), (47, 6, 1), (2, 24, 1), (1, 48, 1)} <= named
    # conjugates are not domain states: BaTiO3's P4mm has 6 of those (the index, ITA A1
    # Lemma 1.2.7.2.2, Example 1.2.7.3.1) and 3 conjugate groups
    assert (99, 6, 3) in named
    assert own_cell.classes[0].number == 221 and own_cell.classes[-1].number == 1


def test_the_x_cell_adds_the_k_subgroups_the_own_cell_lacks(own_cell, x_cell):
    """The positive arm: P4/mmm with a, b, 2c (index 6) fits the X cell, not the parent's."""
    k_sub = ("P 4/m m m", (X_CELL, (0, 0, 0)))
    hits = describing(x_cell, *k_sub)
    assert [(c.number, c.index, len(c.conjugates), c.class_size) for c in hits] == [(123, 6, 1, 3)]
    assert describing(own_cell, *k_sub) == []
    assert len(x_cell.classes) > len(own_cell.classes)
    # every class of the own cell is a class of the X cell too, with its index
    for c in own_cell.classes:
        assert describing(x_cell, c.symbol, c.transform)[0].index == c.index


# ---------------------------------------------------------------------- literature (P, p)

@pytest.mark.parametrize("glazer, symbol, number, vectors, origin", HOWARD_STOKES,
                         ids=[row[0] for row in HOWARD_STOKES])
def test_each_howard_stokes_tilt_system_is_found_where_its_lattice_fits(
        hs_cell, glazer, symbol, number, vectors, origin):
    """Present with its (P, p) exactly when its lattice contains the a+b-b- cell's."""
    transform = (cols(*vectors), origin)
    hits = describing(hs_cell, symbol, transform)
    group = S._rebuild(symbol, transform)
    fits = all(S._integral(S._mv(group.Linv, tuple(Fraction(x) for x in col)))
               for col in ((0, 1, 1), (2, 0, 0), (0, 1, -1)))
    if fits:
        assert [c.number for c in hits] == [number], glazer
    else:
        assert hits == [], glazer
    assert sum(1 for row in HOWARD_STOKES
               if all(S._integral(S._mv(S._rebuild(row[1], (cols(*row[3]), row[4])).Linv,
                                        tuple(Fraction(x) for x in col)))
                      for col in ((0, 1, 1), (2, 0, 0), (0, 1, -1)))) >= 7


def test_pnma_and_r3c_both_fit_the_pnma_cell(hs_cell):
    """#1225: R-3c a-a-a- fits the Pnma cell, which a cell-keeping-only construction misses."""
    numbers = {c.number for c in hs_cell.classes}
    assert {62, 74, 167, 12, 11, 2} <= numbers
    r3c = describing(hs_cell, "R -3 c:H", (cols((-1, 1, 0), (0, -1, 1), (2, 2, 2)), (0, 0, 0)))
    assert [(c.number, c.index, len(c.conjugates)) for c in r3c] == [(167, 8, 4)]


def test_the_i4mcm_tilt_is_found_in_its_own_cell():
    cell = cols((1, 1, 0), (-1, 1, 0), (0, 0, 2))
    result = in_cell("P m -3 m", cell)
    hits = describing(result, "I 4/m c m", (cell, (0, 0, 0)))
    assert [(c.number, c.index) for c in hits] == [(140, 6)]
    assert describing(in_cell("P m -3 m", I3), "I 4/m c m", (cell, (0, 0, 0))) == []


def test_the_lamno3_pnma_is_one_class_of_its_cell(lamno3_cell):
    """The shipped LaMnO₃ Pnma in its (P, p): exactly one of the four Pnma classes."""
    assert (lamno3_cell.subgroup_count, len(lamno3_cell.classes)) == (1199, 694)
    assert lamno3_cell.sublattice == S._mat(CUBE2) and lamno3_cell.quotient_order == 384
    assert lamno3_cell.supercell == S._mat(LAMNO3_P)
    pnma = [c for c in lamno3_cell.classes if c.number == 62]
    assert len(pnma) == 4
    symbol = str(structure_from_cif(DATA / "gsas2_bt1_lamno3.cif").phases[0].space_group)
    assert gemmi.find_spacegroup_by_name(symbol).number == 62
    hits = describing(lamno3_cell, symbol, (LAMNO3_P, LAMNO3_ORIGIN))
    assert [(c.number, c.index, len(c.conjugates)) for c in hits] == [(62, 24, 2)]
    # a quarter-cell origin is no subgroup of Pm-3m at all
    assert describing(lamno3_cell, "P n m a", (LAMNO3_P, [Fraction(1, 4), 0, 0])) == []


# ---------------------------------------------------------------------- other parents

def test_fd3m_in_its_cubic_cell(fd3m):
    """Non-symmorphic and F-centred: the t-subgroups and the enantiomorph class."""
    assert (fd3m.quotient_order, fd3m.subgroup_count, len(fd3m.classes)) == (192, 600, 99)
    named = Counter((c.number, c.index, len(c.conjugates)) for c in fd3m.classes)
    for row in [(227, 1, 1), (216, 2, 1), (210, 2, 1), (203, 2, 1), (141, 3, 3), (166, 4, 4)]:
        assert named[row] == 1, row
    chiral = [c for c in fd3m.classes if {d.number for d in c.conjugates} == {212, 213}]
    assert len(chiral) == 1
    assert Counter(d.number for d in chiral[0].conjugates) == {212: 4, 213: 4}
    # P2_13 has no enantiomorphic partner: its mirror images are P2_13 too
    p213 = [c for c in fd3m.classes if c.number == 198]
    assert [[d.number for d in c.conjugates] for c in p213] == [[198] * 8]
    assert chiral[0].index == 8


def test_im3m_in_its_cubic_cell_has_the_four_primitive_k_subgroups():
    result = in_cell("I m -3 m", I3)
    index2 = {c.number for c in result.classes if c.index == 2}
    assert {221, 222, 223, 224} <= index2
    assert (result.subgroup_count, len(result.classes)) == (420, 131)


def test_pnma_in_a_doubled_cell():
    """A low-symmetry parent: Pnma with 2a."""
    result = in_cell("P n m a", cols((2, 0, 0), (0, 1, 0), (0, 0, 1)))
    assert (result.quotient_order, result.subgroup_count, len(result.classes)) == (16, 35, 27)
    named = Counter((c.number, c.index, len(c.conjugates)) for c in result.classes)
    assert named[(62, 1, 1)] == 1 and named[(14, 2, 1)] == 2 and named[(33, 4, 2)] == 1


def test_the_same_group_at_another_origin_can_be_a_class_of_its_own():
    """P-1 at 0,0,0 and at 1/2,0,0 in P-1's 2a, b, c: no operation of the parent joins them."""
    r = in_cell("P -1", [[2, 0, 0], [0, 1, 0], [0, 0, 1]])
    cell = ((2, 0, 0), (0, 1, 0), (0, 0, 1))
    at = [[c for c in r.classes if c.describes("P -1", (cell, p))]
          for p in ((0, 0, 0), (Fraction(1, 2), 0, 0))]
    assert [len(c) for c in at] == [1, 1]
    assert at[0][0].conjugacy_class != at[1][0].conjugacy_class
    assert [c[0].class_size for c in at] == [1, 1]


def test_a_fractional_cell_of_a_centred_parent_is_its_lattice():
    """Fd-3m's primitive cell is L itself: the 98 t-subgroups in 33 classes."""
    prim = cols((0, h, h), (h, 0, h), (h, h, 0))
    result = in_cell("F d -3 m:2", prim)
    assert (result.quotient_order, result.subgroup_count, len(result.classes)) == (48, 98, 33)


# ---------------------------------------------------------------------- cross-checks

@pytest.mark.parametrize("group, cell", [("P m -3 m", LAMNO3_P), ("P m -3 m", HS_CELL),
                                         ("F d -3 m:2", I3), ("I m -3 m", I3)])
def test_every_maximal_subgroup_that_keeps_the_cell_is_a_conjugate(group, cell):
    """WP-1919's generator, an independent construction (chunk D's check)."""
    result = in_cell(group, cell)
    found = S.maximal(group, supercell=cell)
    assert found
    for m in found:
        hits = describing(result, m.symbol, m.transform)
        assert [c.number for c in hits] == [m.number], str(m)
        assert hits[0].index == m.index


def test_each_r_point_tilt_child_that_fits_the_cell_is_a_conjugate(hs_cell):
    """distortion_candidates' R-point O-site children: present where their lattice fits."""
    cands = I.distortion_candidates(_perovskite(), (h, h, h), sites=["O"])
    seen = 0
    for c in cands:
        if c.refusal is not None:
            continue
        group = S._rebuild(c.child_group, c.transform)
        fits = all(S._integral(S._mv(group.Linv, tuple(Fraction(x) for x in col)))
                   for col in ((0, 1, 1), (2, 0, 0), (0, 1, -1)))
        hits = describing(hs_cell, c.child_group, c.transform)
        number = gemmi.find_spacegroup_by_name(c.child_group).number
        if fits:
            seen += 1
            assert [k.number for k in hits] == [number], c.label
        else:
            assert hits == [], c.label
    assert seen >= 4


# ---------------------------------------------------------------------- invariants

def test_two_orders_of_cyclic_extension_give_one_list():
    for group, cell in [("P m -3 m", X_CELL), ("F d -3 m:2", I3)]:
        _, _, _, Q, start = S._quotient_of(group, cell)
        one = {S._key(H) for H in S._cyclic_extension(Q, start)}
        rng = np.random.default_rng(2069)
        two = {S._key(H) for H in S._cyclic_extension(Q, start, order=rng.permutation(Q.n))}
        three = {S._key(H) for H in S._cyclic_extension(Q, start, order=np.arange(Q.n)[::-1])}
        assert one == two == three
        assert len(one) == in_cell(group, cell).subgroup_count


def _setting(symbol, Q, q, label):
    """``symbol``'s operations in the coordinates x' with x = Q x' + q (Q unimodular)."""
    Qf = S._mat(Q)
    Qi = S._inv(Qf)
    qf = tuple(Fraction(x) for x in q)
    xyz = []
    for op in gemmi.find_spacegroup_by_name(symbol).operations():
        W = tuple(tuple(Fraction(int(v), gemmi.Op.DEN) for v in row) for row in op.rot)
        w = tuple(Fraction(int(v), gemmi.Op.DEN) for v in op.tran)
        W2 = S._mm(S._mm(Qi, W), Qf)
        w2 = S._mv(Qi, S._add(w, S._sub(S._mv(W, qf), qf)))
        new = gemmi.Op("x,y,z")
        new.rot = [[int(v * gemmi.Op.DEN) for v in row] for row in W2]
        new.tran = [int((v - (v.numerator // v.denominator)) * gemmi.Op.DEN) for v in w2]
        xyz.append(new.triplet())
    return OperatorGroup(label=label, xyz=tuple(xyz)), Qi


@pytest.mark.parametrize("symbol, Q, q, cell", [
    ("P m -3 m", I3, (Fraction(1, 4), Fraction(1, 8), 0), X_CELL),
    ("P n m a", cols((0, 1, 0), (0, 0, 1), (1, 0, 0)), (Fraction(1, 4), 0, Fraction(1, 8)),
     cols((2, 0, 0), (0, 1, 0), (0, 0, 1))),
])
def test_another_setting_of_the_parent_gives_the_same_classes(symbol, Q, q, cell):
    group, Qi = _setting(symbol, Q, q, f"{symbol} [another setting]")
    first = in_cell(symbol, cell)
    second = in_cell(group, S._mm(Qi, S._mat(cell)))
    assert signature(first) == signature(second)
    assert first.subgroup_count == second.subgroup_count


def test_the_two_origin_choices_of_fd3m_give_the_same_classes(fd3m):
    assert signature(in_cell("F d -3 m:1", I3)) == signature(fd3m)


def test_the_integer_tables_are_the_exact_products_and_a_transposed_action_is_not():
    """The Rᵀ trap's positive and negative arm on a centred, non-symmorphic parent."""
    _, _, _, Q, _ = S._quotient_of("F d -3 m:2", I3)
    rng = np.random.default_rng(7)
    wrong = 0
    for a, b in rng.integers(0, Q.n, size=(300, 2)):
        Wa, ta, Wb, tb = Q.rotation(a), Q.translation(a), Q.rotation(b), Q.translation(b)
        W = S._int_mat(S._mm(Wa, Wb))
        assert Q.element(W, S._add(S._mv(Wa, tb), ta)) == Q.mul[a, b]
        transposed = tuple(tuple(Wa[j][i] for j in range(3)) for i in range(3))
        try:
            if Q.element(W, S._add(S._mv(transposed, tb), ta)) != Q.mul[a, b]:
                wrong += 1
        except RuntimeError:  # not even an element of the group
            wrong += 1
    assert wrong > 50


@pytest.mark.parametrize("which", ["fd3m", "lamno3_cell"])
def test_every_conjugate_is_its_own_subgroup_and_in_one_class(which, request):
    """Each conjugate's (P, p), rebuilt from gemmi's setting of its symbol, is that one only."""
    result = request.getfixturevalue(which)
    keys = []
    for c in result.classes:
        for d in c.conjugates:
            key = S._rebuild(d.symbol, d.transform).key()
            assert key in c._keys
            keys.append(key)
    assert len(set(keys)) == len(keys) == result.subgroup_count
    assert sum(len(c._keys) for c in result.classes) == result.subgroup_count


def test_the_result_reads_like_its_fields(lamno3_cell):
    text = str(lamno3_cell)
    assert text.splitlines()[0].startswith("P m -3 m in [1 0 -1; 0 2 0; 1 0 1]: L0 = [2 0 0;")
    assert "1199 subgroups in 694 classes" in text
    first = lamno3_cell.classes[0]
    assert (first.number, first.index, first.basis, first.origin) == (221, 1, "a,b,c", "0,0,0")
    assert str(first).startswith("[1] P m -3 m (221)  a,b,c  origin 0,0,0  1 of 1")


# ---------------------------------------------------------------------- refusals

def test_a_string_cell_is_refused_with_its_matrix():
    with pytest.raises(ValueError, match=r"not the string 'a\+c,2b,-a\+c'.*\[\[1, 0, -1\]"):
        in_cell("P m -3 m", "a+c,2b,-a+c")


def test_a_transform_pair_is_refused_naming_its_p():
    """The likeliest misuse: a child's (P, p) handed over as the cell."""
    with pytest.raises(ValueError, match=r"\(P, p\) pair.*supercell=transform\[0\]"):
        in_cell("P m -3 m", (LAMNO3_P, LAMNO3_ORIGIN))


def test_a_wrong_shape_is_refused():
    with pytest.raises(ValueError, match=r"supercell must be a 3x3 matrix.*length \[3, 3\]"):
        in_cell("P m -3 m", [[1, 0, 0], [0, 1, 0]])
    with pytest.raises(ValueError, match=r"supercell must be a 3x3 matrix.*length \[3, 2, 3\]"):
        in_cell("P m -3 m", [[1, 0, 0], [0, 1], [0, 0, 1]])


@pytest.mark.parametrize("entry", [True, np.True_, 2j, [1], "1/0", float("nan"), float("inf"), None, 0.123456])
def test_an_entry_that_is_no_ratio_is_refused_naming_the_argument(entry):
    """``True`` would otherwise be read as the length 1, and the rest fail without the name."""
    with pytest.raises(ValueError) as err:
        in_cell("P -1", [[1, 0, 0], [0, 1, entry], [0, 0, 1]])
    assert f"supercell[1][2] is {entry!r}, not an integer or a ratio" in str(err.value)


def test_a_singular_cell_is_refused():
    with pytest.raises(ValueError, match=r"singular"):
        in_cell("P m -3 m", cols((1, 0, 0), (0, 1, 0), (1, 1, 0)))


def test_a_column_outside_the_lattice_is_refused_naming_both_sides():
    with pytest.raises(ValueError) as err:
        in_cell("P m -3 m", cols((h, h, 0), (0, 1, 0), (0, 0, 1)))
    text = str(err.value)
    for part in ("column 1", "(1/2, 1/2, 0)", "not a lattice vector of P m -3 m",
                 "[1 0 0; 0 1 0; 0 0 1]", "integer combination"):
        assert part in text
    # the same column is a lattice vector of an F-centred parent
    assert in_cell("F m -3 m", cols((h, h, 0), (0, 1, 0), (0, 0, 1))).quotient_order > 0
    with pytest.raises(ValueError, match="not a lattice vector of I m -3 m"):
        in_cell("I m -3 m", cols((h, 0, 0), (0, 1, 0), (0, 0, 1)))


# ---------------------------------------------------------------------- the size limit

def diag(a, b, c):
    return [[a, 0, 0], [0, b, 0], [0, 0, c]]


@pytest.fixture
def no_tables(monkeypatch):
    """Any attempt to build G/L0's tables fails the test, before it can fill the memory."""
    def build(*args, **kwargs):
        raise AssertionError("the tables were about to be built")
    monkeypatch.setattr(S, "_Quotient", build)


@pytest.mark.parametrize("group, cell, order, gib, shrunk", [
    ("P m -3 m", diag(1, 3, 4), 82944, "51.26", 144),
    ("P m -3 m", diag(2, 2, 5), 48000, "17.17", 50),
    ("P m -3 m", diag(1, 1, 7), 16464, "2.02", 49),
    ("P 6/m m m", cols((4, 1, 0), (-1, 3, 0), (0, 0, 3)), 12168, "1.10", 13),  # equal axes, rotated
    # cells the point group keeps: no subgroup keeps them better, and P1 has none
    ("F m -3 m", diag(4, 4, 4), 12288, "1.12", None),
    ("P 1", diag(1, 1, 11586), 11586, "1.00", None),
    ("P m -3 m", diag(1, 1, 10**160), 48 * 10**480, "", 10**320),  # past what a float holds
])
def test_a_cell_too_large_is_refused_before_its_tables_exist(
        no_tables, group, cell, order, gib, shrunk):
    with pytest.raises(ValueError) as err:
        in_cell(group, cell)
    text = str(err.value)
    size = 8 * order**2
    for part in (f"of {group} is too large", f"G/L0 has order {order}", f"need {size} bytes",
                 f"{gib} GiB), past max_table_bytes=1073741824,", f"pass max_table_bytes={size}"):
        assert part in text
    if shrunk:
        assert f"index {shrunk} in the cell's own" in text and "start from a subgroup of" in text
    else:
        assert "does not keep" not in text and "start from" not in text
    # the value it names is the one that lets the cell through to the tables
    with pytest.raises(AssertionError, match="about to be built"):
        in_cell(group, cell, max_table_bytes=size)


def test_a_subgroup_that_keeps_the_cell_runs_where_its_parent_is_refused():
    """The refusal's way past: P4/mmm keeps 2a, 2b, 5c, and P6/m the rotated cell."""
    assert in_cell("P 4/m m m", diag(2, 2, 5)).quotient_order == 16 * 20
    assert in_cell("P 6/m", cols((4, 1, 0), (-1, 3, 0), (0, 0, 3))).quotient_order == 12 * 39


def test_max_table_bytes_is_the_limit_to_the_byte():
    """The size compared is the size built, and the limit moves no list."""
    Q = S._quotient_of("P m -3 m", I3)[3]
    size = Q.mul.nbytes + Q.conj.nbytes
    assert size == 8 * 48**2
    assert in_cell("P m -3 m", I3, max_table_bytes=size) == in_cell("P m -3 m", I3)
    with pytest.raises(ValueError, match=f"past max_table_bytes={size - 1},"):
        in_cell("P m -3 m", I3, max_table_bytes=size - 1)


@pytest.mark.parametrize("limit", [0, -1, True, "2e9", float("nan"), None])
def test_a_limit_that_is_no_size_is_refused_naming_the_argument(limit):
    with pytest.raises(ValueError, match="max_table_bytes must be a positive number of bytes"):
        in_cell("P 1", I3, max_table_bytes=limit)


@pytest.mark.parametrize("cell, order", [
    (CUBE2, 384), (LAMNO3_P, 384), (diag(2, 2, 6), 10368), (diag(1, 2, 3), 10368),
    (diag(4, 4, 4), 3072), (cols((-2, 2, 2), (2, -2, 2), (2, 2, -2)), 1536),
])
def test_the_default_limit_lets_these_cells_of_pm3m_through(monkeypatch, cell, order):
    """Each is let through to the tables; they are not built, which keeps this fast."""
    class Reached(Exception):
        pass

    def build(G, B):
        raise Reached(str(len(G.reps) * int(S._rational_determinant(B))))
    monkeypatch.setattr(S, "_Quotient", build)
    with pytest.raises(Reached, match=f"^{order}$"):
        in_cell("P m -3 m", cell)


# ---------------------------------------------------------------------- slow: the 2x2x2 cell

@pytest.fixture(scope="module")
def cube2():
    return in_cell("P m -3 m", CUBE2)


@pytest.mark.slow
def test_the_doubled_cube_reproduces_the_spike_count(cube2):
    """#1225's spike: 7082 subgroups of Pm-3m/2L in 1427 classes; all fit 2a, 2b, 2c."""
    assert (cube2.quotient_order, cube2.subgroup_count, len(cube2.classes)) == (384, 7082, 1427)
    assert all(c.class_size == len(c.conjugates) for c in cube2.classes)
    for glazer, symbol, number, vectors, origin in HOWARD_STOKES:
        hits = describing(cube2, symbol, (cols(*vectors), origin))
        assert [c.number for c in hits] == [number], glazer
    r3c = [c for c in cube2.classes if c.number == 167]
    assert sorted((c.index, len(c.conjugates)) for c in r3c) == [(8, 4), (8, 4), (32, 16), (32, 16)]


@pytest.mark.slow
def test_every_single_irrep_child_at_gamma_x_m_r_is_in_the_doubled_cube(cube2):
    """Every child distortion_candidates states at the four k of the cell, with its group."""
    parent = _perovskite()
    z = Fraction(0)
    total = 0
    for k in [(z, z, z), (z, z, h), (h, h, z), (h, h, h)]:
        for c in I.distortion_candidates(parent, k):
            if c.refusal is not None:
                continue
            total += 1
            hits = describing(cube2, c.child_group, c.transform)
            number = gemmi.find_spacegroup_by_name(c.child_group).number
            assert [k2.number for k2 in hits] == [number], (k, c.label)
    assert total >= 50
    for m in S.maximal("P m -3 m", supercell=CUBE2):
        assert [c.number for c in describing(cube2, m.symbol, m.transform)] == [m.number]


@pytest.mark.slow
def test_each_r_point_child_is_found_in_its_own_cell():
    for c in I.distortion_candidates(_perovskite(), (h, h, h), sites=["O"]):
        if c.refusal is not None:
            continue
        result = in_cell("P m -3 m", c.transform[0])
        number = gemmi.find_spacegroup_by_name(c.child_group).number
        assert [k.number for k in describing(result, c.child_group, c.transform)] == [number]
