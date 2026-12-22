"""The parent group on a child's mode amplitudes, block by block: the domain map.

:meth:`~rietx.crystallography.representation.distortion.AmplitudeAction.domain_map`
returns, for every parent operation whose images of the mode fields stay in their
span, the action on each irrep block; the block-sign products every such operation
leaves unchanged; and one representative per inequivalent block-sign class, or
``None`` where a block acts by a matrix other than ±identity.  Perez-Mato, Orobengoa & Aroyo (2010),
*Acta Cryst.* A66, 558, § 7, p. 570: a lost operation g that keeps the subgroup
maps a structure onto an equivalent, domain-related one by multiplying each irrep
amplitude by τ_j(g) = ±1.  What is pinned, and against what:

* **NaTaO₃ P4/mbm** (Kennedy, Prodjosantoso & Howard 1999, Table 1): one M-point
  mode, the single primary, which flips (p. 570).
* **LaMnO₃ Pnma** (the shipped BT-1 CIF against Pm-3m, Mn at the origin).  The
  invariant sign products, by hand from the Bloch phase: a parent lattice
  translation t multiplies a block at k by cos(2πk·t).  In the parent frame R is
  (½,½,½), M3+ and M2+ sit at one arm of M and X5+ at one arm of X; t = (1,0,0)
  gives R → −1, M → −1, X → +1 and t = (0,1,0) gives R → −1, M → +1, X → −1.  So
  M2+·M3+, R5+·R4+ and X5+·M3+·R4+ are invariant, and they generate every invariant
  product (eight sets with the empty one).  The translations alone realise every
  sign pattern here, and so do the point operations about the B site alone, so a
  map dropping either still passes; one dropping both (every sign +1) fails.
* **BaTiO₃ Amm2** (Orobengoa et al. 2009, *J. Appl. Cryst.* 42, 820, p. 821, the
  AMPLIMODES input of eq. 2 and its two tables): a Γ child, so every operation
  that flips a sign is a point operation.  The lost inversion "changes the sign of
  both the primary polar distortion of symmetry GM4− and the secondary one"
  (Perez-Mato 2010 p. 570): two classes, the product GM4−·GM5− invariant.  A map
  that sets every point operation to +identity gives four and fails.
* **LaMnO₃ restated in P2₁/m** (same cell and origin; each Pnma orbit split by the
  lost (−x+½, −y, z+½)): X5+, R5+ and R4+ act by general orthogonal matrices, so
  block-sign classes are undefined and the representatives are ``None``, with the
  reason.  The matrices are orthogonal and multiply as the operations do.
* **KNiCl₃ P6₃cm** (the AMPLIMODES input printed in the supplementary material of
  Perez-Mato 2010, PDF p. 26): a complex irrep, K3 at (⅓,⅓,0), with two modes.
  "An equivalent structure or domain … will be given by … (−A_K3, A_K1, −A_GM2−)"
  (Perez-Mato 2010 p. 573, after eq. 14); GM1+ is invariant under every parent
  operation.
* On LaMnO₃ every image of the model predicts its powder pattern to round-off, and
  a representative of another class does not.
* **A proper ferroelastic** (Pnma LaMnO₃ as the parent of a P2₁/m child at
  β = 90.6°): the classes are taken with the cell carried, the strain neglected
  (Orobengoa et al. 2009, p. 822; Perez-Mato 2010 p. 570), so with the cell held
  one class holds two patterns.
* **The representatives are made as they are read** (:class:`SignPatterns`): the
  patterns and their order are those of a full listing on every case above, and a
  P1 child of a Pmmm parent in a 2×2×1 cell, with 2²⁵ of them, gives its first
  ones without listing the rest.
"""

from __future__ import annotations

import functools
import itertools
import pickle
import tracemalloc
from fractions import Fraction

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.representation import distortion as D
from rietx.schemas.structure import Structure
from tests.test_displacive_statement import (
    LAMNO3_T,
    NATAO3_T,
    _atom,
    _cell,
    lamno3_child,
    lamno3_parent,
    natao3_child,
    natao3_parent,
    neutron,
)

P_ = rx.Parameter
TT = np.arange(10.0, 120.0, 0.05)

X, M, R = ("0", "1/2", "0"), ("1/2", "0", "1/2"), ("1/2", "1/2", "1/2")  # parent frame, as recorded


def _statement(parent, child, transform):
    return D.displacive_statement(parent, child, transform)


@functools.cache
def _lamno3():
    return _statement(lamno3_parent(), lamno3_child(), LAMNO3_T)


def _batio3():
    """ORO09 p. 821: the cubic parent, the Amm2 child and (P, p) of eq. 2."""
    parent = rx.Phase(name="BaTiO3 Pm-3m", space_group="P m -3 m", cell=rx.Cell.cubic(4.006),
                      atoms=[_atom("Ba", "Ba", 0, 0, 0), _atom("Ti", "Ti", 0.5, 0.5, 0.5),
                             _atom("O", "O", 0.5, 0, 0.5)])
    child = rx.Phase(name="BaTiO3 Amm2", space_group="A m m 2",
                     cell=_cell(3.9828, 5.6745, 5.6916), atoms=[
                         _atom("Ba1", "Ba", 0, 0, 0), _atom("Ti1", "Ti", 0.5, 0, 0.5170),
                         _atom("O1_2", "O", 0, 0, 0.4890), _atom("O1", "O", 0.5, 0.2561, 0.2343)])
    return _statement(parent, child, ([[1, 0, 0], [0, 1, 1], [0, -1, 1]], [0, 0, 0]))


def _p21m(child):
    """``child`` in P2₁/m, same cell and origin: each Pnma orbit split by (−x+½, −y, z+½)."""
    atoms = []
    for a in child.atoms:
        x, y, z = a.x.value, a.y.value, a.z.value
        atoms.append(a.model_copy(update={"label": a.label + "a"}))
        atoms.append(a.model_copy(update={
            "label": a.label + "b",
            "x": a.x.model_copy(update={"value": (0.5 - x) % 1.0}),
            "y": a.y.model_copy(update={"value": (-y) % 1.0}),
            "z": a.z.model_copy(update={"value": (z + 0.5) % 1.0})}))
    return child.model_copy(update={"space_group": "P 1 21/m 1", "atoms": atoms})


def _hexagonal(a, c):
    return rx.Cell(a=P_(value=a), b=P_(value=a), c=P_(value=c),
                   alpha=P_(value=90.0), beta=P_(value=90.0), gamma=P_(value=120.0))


def _knicl3():
    """Perez-Mato 2010 SI, KNiCl₃ section, PDF p. 26: parent, child and matrix as printed."""
    parent = rx.Phase(name="KNiCl3 P63/mmc", space_group="P 63/m m c",
                      cell=_hexagonal(6.80985, 5.926), atoms=[
                          _atom("Ni", "Ni", 0.0, 0.0, 0.0),
                          _atom("K", "K", 0.333333, 0.666667, 0.75),
                          _atom("Cl", "Cl", 0.16, 0.32, 0.25)])
    child = rx.Phase(name="KNiCl3 P63cm", space_group="P 63 c m",
                     cell=_hexagonal(11.795, 5.926), atoms=[
                         _atom("K1", "K", 0.3353, 0.3353, 0.3294),
                         _atom("Ni1", "Ni", 0.0, 0.0, 0.0),
                         _atom("Ni2", "Ni", 0.333333, 0.666667, 0.123),
                         _atom("Cl1", "Cl", 0.1598, 0.0, 0.2604),
                         _atom("Cl2", "Cl", 0.5056, 0.1732, 0.3852)])
    return _statement(parent, child, ([[1, -2, 0], [2, -1, 0], [0, 0, 1]], [0, 0, 0]))


def _span(sets) -> set[frozenset]:
    """Every product the given block sets generate (products of signs: symmetric differences)."""
    out = {frozenset()}
    for s in sets:
        out |= {o ^ frozenset(s) for o in out}
    return out


def _block(dm, k, isotropy_group=None):
    (key,) = [b for b in dm.blocks if b[1] == k and isotropy_group in (None, b[2])]
    return key


def _blocks_at(dm, k):
    return [b for b in dm.blocks if b[1] == k]


def _amplitudes(statement) -> np.ndarray:
    return np.array([m.amplitude.value for m in statement.phase.distortion_modes.modes])


def _full(dm, matrices) -> np.ndarray:
    """The block-diagonal action on the whole amplitude vector."""
    n = sum(len(i) for i in dm.modes)
    out = np.zeros((n, n))
    for idx, mat in zip(dm.modes, matrices, strict=True):
        out[np.ix_(idx, idx)] = mat
    return out


def _signed(dm, amplitudes, signs) -> np.ndarray:
    out = np.array(amplitudes, dtype=float)
    for idx, s in zip(dm.modes, signs, strict=True):
        out[list(idx)] *= s
    return out


def _metric(cell) -> np.ndarray:
    a, b, c = (getattr(cell, n).value for n in "abc")
    ca, cb, cg = (np.cos(np.radians(getattr(cell, n).value)) for n in ("alpha", "beta", "gamma"))
    return np.array([[a * a, a * b * cg, a * c * cb], [a * b * cg, b * b, b * c * ca],
                     [a * c * cb, b * c * ca, c * c]])


def _carried(phase, rot):
    """``phase`` with its cell carried by the rotation: G' = R⁻ᵀ·G·R⁻¹, angles included."""
    inv = np.linalg.inv(rot)
    g = inv.T @ _metric(phase.cell) @ inv
    edge = np.sqrt(np.diag(g))
    values = dict(zip("abc", edge, strict=True))
    for name, (i, j) in {"alpha": (1, 2), "beta": (0, 2), "gamma": (0, 1)}.items():
        values[name] = np.degrees(np.arccos(g[i, j] / (edge[i] * edge[j])))
    cell = phase.cell.model_copy(update={
        n: getattr(phase.cell, n).model_copy(update={"value": float(v)}) for n, v in values.items()})
    return phase.model_copy(update={"parent_cell": None, "cell": cell})


def _keeps_cell(phase, rot) -> bool:
    inv = np.linalg.inv(rot)
    g = _metric(phase.cell)
    return bool(np.allclose(inv.T @ g @ inv, g, rtol=0, atol=1e-9 * np.abs(g).max()))


def _pattern(statement, amplitudes, phase=None) -> np.ndarray:
    phase = statement.phase if phase is None else phase
    ref = rx.Refinement(Structure(phases=[phase]), neutron(), history=False)
    ref.set_values({f"phases.0.distortion_modes.modes.{i}.amplitude": float(a)
                    for i, a in enumerate(amplitudes)})
    return np.asarray(ref.predict(TT))


def _blind_to(kind):
    """``AmplitudeAction.act`` with the point operations (``"point"``) or every operation
    (``"all"``) acting as the identity: the wrong maps the positive arms run."""
    act = D.AmplitudeAction.act

    def wrong(operation, field):
        if kind == "all" or not np.array_equal(operation[0], np.eye(3)):
            return np.array(field, copy=True)
        return act(operation, field)

    return staticmethod(wrong)


# --------------------------------------------------------------------------
# (a) NaTaO₃: the single primary flips
# --------------------------------------------------------------------------

def test_natao3_has_one_class_its_single_primary_flips():
    action = D.amplitude_action(_statement(natao3_parent(), natao3_child(), NATAO3_T).phase)
    dm = action.domain_map()
    assert len(action.operations) == 32
    assert len(dm.operations) == 32
    assert set(dm.signs) == {(1,), (-1,)}
    assert dm.invariant_products == ()
    assert tuple(dm.representatives) == ((1,),)
    assert dm.representatives_reason is None


# --------------------------------------------------------------------------
# (b) LaMnO₃ Pnma: the Bloch phase by hand
# --------------------------------------------------------------------------

def _lamno3_hand(dm) -> set[frozenset]:
    """M2+·M3+, R5+·R4+ and X5+·M3+·R4+, from cos(2πk·t) (module docstring)."""
    (x,) = _blocks_at(dm, X)
    m3, m2 = _blocks_at(dm, M)
    r5, r4 = _blocks_at(dm, R)
    return _span([{m2, m3}, {r5, r4}, {x, m3, r4}])


def _bloch(dm, t) -> tuple[int, ...]:
    """cos(2πk·t) per block, k as the record writes it and t, both in the parent frame."""
    k = [np.array([float(Fraction(c)) for c in b[1]]) for b in dm.blocks]
    return tuple(int(round(np.cos(2 * np.pi * kk @ np.array(t, dtype=float)))) for kk in k)


def test_lamno3_invariant_products_generate_the_bloch_phase_group(monkeypatch):
    """(b): 64 operations in the action, 32 keep the mode space, 4 block-sign patterns,
    8 classes; the invariant products generate the hand group (any generating set),
    and each pure translation's signs are cos(2πk·t).

    Positive arm: a map under which every operation acts as the identity lists every
    product as invariant.
    """
    action = D.amplitude_action(_lamno3().phase)
    dm = action.domain_map()
    translations = {s for (rot, _), s in zip(dm.operations, dm.signs)
                    if np.array_equal(rot, np.eye(3))}
    hand_t = {_bloch(dm, t) for t in itertools.product((0, 1), repeat=3)}
    assert translations == hand_t
    assert _bloch(dm, (1, 0, 0)) == (1, -1, -1, -1, -1)   # X, M, M, R, R
    assert _bloch(dm, (0, 1, 0)) == (-1, 1, 1, -1, -1)
    assert len(action.operations) == 64
    assert len(dm.operations) == 32
    assert len(dm.blocks) == 5
    assert all(s is not None for row in dm.signs for s in row)
    assert len(set(dm.signs)) == 4
    assert len(dm.representatives) == 8
    assert dm.representatives[0] == (1,) * 5
    # the representatives partition the sign space: every sign pattern once
    group = set(dm.signs)
    orbit = [tuple(a * b for a, b in zip(r, g)) for r in dm.representatives for g in group]
    assert sorted(orbit) == sorted(itertools.product((1, -1), repeat=5))

    hand = _lamno3_hand(dm)
    assert len(hand) == 8
    assert _span(dm.invariant_products) == hand

    monkeypatch.setattr(D.AmplitudeAction, "act", _blind_to("all"))
    blind = D.amplitude_action(_lamno3().phase).domain_map()
    assert _span(blind.invariant_products) != hand


# --------------------------------------------------------------------------
# (b′) BaTiO₃ Amm2: a point operation's sign
# --------------------------------------------------------------------------

def test_batio3_amm2_inversion_flips_both_polar_irreps(monkeypatch):
    """(b′): 2 classes, GM4−·GM5− invariant (Perez-Mato 2010 p. 570).

    Positive arm: a map that sets every point operation to +identity gives 4 classes.
    """
    dm = D.amplitude_action(_batio3().phase).domain_map()
    gm4, gm5 = dm.blocks  # three modes (the translation removed), then one
    assert [len(i) for i in dm.modes] == [3, 1]
    assert set(dm.signs) == {(1, 1), (-1, -1)}
    assert _span(dm.invariant_products) == _span([{gm4, gm5}])
    assert len(dm.representatives) == 2

    monkeypatch.setattr(D.AmplitudeAction, "act", _blind_to("point"))
    blind = D.amplitude_action(_batio3().phase).domain_map()
    assert len(blind.representatives) == 4


# --------------------------------------------------------------------------
# (b″) LaMnO₃ in P2₁/m: matrices, not signs
# --------------------------------------------------------------------------

@functools.cache
def _lamno3_p21m():
    return _statement(lamno3_parent(), _p21m(lamno3_child()), LAMNO3_T)


def test_where_a_block_has_no_sign_the_classes_are_none_and_the_matrices_a_representation():
    """(b″): orthogonal block matrices, M(g₁g₂) = M(g₁)·M(g₂), representatives ``None``."""
    dm = D.amplitude_action(_lamno3_p21m().phase).domain_map()
    assert len(dm.operations) == 64
    unsigned = {dm.blocks[j] for row in dm.signs for j, s in enumerate(row) if s is None}
    assert {(b[1], len(dm.modes[dm.blocks.index(b)])) for b in unsigned} == {
        (X, 4), (R, 4), (R, 2)}
    for mats in dm.actions:
        for mat in mats:
            assert np.allclose(mat @ mat.T, np.eye(len(mat)), atol=1e-10)
    full = [_full(dm, mats) for mats in dm.actions]
    index = {(g[0].tobytes(), g[1].tobytes()): i for i, g in enumerate(dm.operations)}
    for (r1, p1), m1 in zip(dm.operations, full):
        for (r2, p2), m2 in zip(dm.operations, full):
            key = ((r1 @ r2).tobytes(), p1[p2].tobytes())
            assert np.allclose(full[index[key]], m1 @ m2, atol=1e-10)
    assert dm.representatives is None
    assert "other than ±identity" in dm.representatives_reason
    for b in unsigned:
        assert b[0] in dm.representatives_reason
    # the sign blocks' products are still returned.  Every block at M takes the same
    # cos(2πk·t) under a parent translation, so an invariant product holds an even
    # number of them; measured 2026-12-04, the one invariant is all four
    assert _span(dm.invariant_products) == _span([set(_blocks_at(dm, M))])


# --------------------------------------------------------------------------
# (c) images predict the model's pattern; another class does not
# --------------------------------------------------------------------------

@pytest.mark.parametrize("case", ["pnma", "p21m"])
def test_every_image_predicts_the_models_pattern(case):
    """(c), first half, on every image: the same pattern to round-off.

    The images number the kept operations over the structure's own symmetry,
    Pnma's eight in both settings: 32/8 and 64/8.  In P2₁/m, 32 of the 64
    operations swap the child's a and c: they keep the mode space and the
    reference cell but not the fitted one (a ≠ c), so the image is a domain
    whose cell is swapped too.  Carried with its cell it predicts the model's
    pattern; with the fitted cell held it does not (measured 2026-12-04: 24 % of
    the maximum, against 1e-14 carried).
    """
    statement = _lamno3() if case == "pnma" else _lamno3_p21m()
    dm = D.amplitude_action(statement.phase).domain_map()
    a = _amplitudes(statement)
    model = _pattern(statement, a)
    images = {}
    for (rot, _), mats in zip(dm.operations, dm.actions):
        images.setdefault((tuple(np.round(_full(dm, mats) @ a, 12)), rot.tobytes()), rot)
    assert len({image for image, _ in images}) == (4 if case == "pnma" else 8)
    strained = 0
    for (image, _), rot in images.items():
        if _keeps_cell(statement.phase, rot):
            got = _pattern(statement, image)
        else:
            strained += 1
            got = _pattern(statement, image, _carried(statement.phase, rot))
            held = _pattern(statement, image)
            assert np.max(np.abs(held - model)) >= 1e-2 * model.max()
        assert np.max(np.abs(got - model)) <= 1e-9 * model.max()
    assert strained == (0 if case == "pnma" else len(images) // 2)


@functools.cache
def _ferroelastic():
    """A proper ferroelastic: Pnma LaMnO₃ as the parent of a P2₁/m child at β = 90.6°.

    The child is LaMnO₃ restated in P2₁/m (:func:`_p21m`), with each "a" atom
    except Mn moved by a seeded N(0, 0.004) in x and z, and in y where it is off
    the mirror (y = ¼, ¾).  Transform: identity.
    """
    rng = np.random.default_rng(7)
    atoms = []
    for a in _p21m(lamno3_child()).atoms:
        if a.label.endswith("a") and not str(a.species).startswith("Mn"):
            dx, dy, dz = rng.normal(0, 0.004, 3)
            moved = {"x": a.x.model_copy(update={"value": a.x.value + dx}),
                     "z": a.z.model_copy(update={"value": a.z.value + dz})}
            if abs(a.y.value % 0.5 - 0.25) >= 1e-6:
                moved["y"] = a.y.model_copy(update={"value": a.y.value + dy})
            a = a.model_copy(update=moved)
        atoms.append(a)
    child = _p21m(lamno3_child())
    cell = child.cell.model_copy(update={"beta": child.cell.beta.model_copy(update={"value": 90.6})})
    child = child.model_copy(update={"atoms": atoms, "cell": cell})
    return _statement(lamno3_child(), child, ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0]))


def test_in_a_held_monoclinic_cell_one_class_holds_two_patterns():
    """The classes are taken with the cell carried; a held strained cell splits one.

    Four of the eight kept operations reverse β.  Over all eight there are two
    classes; over the four that keep the held cell there would be four
    (measured 2026-12-04).  An image under a β-reversing operation is in the
    model's own class: carried with its cell (β → 89.4°) it predicts the model's
    pattern, and with the cell held at 90.6° it does not (measured 2026-12-04:
    1.6e-2 of the maximum held, 1e-14 carried).
    """
    statement = _ferroelastic()
    dm = D.amplitude_action(statement.phase).domain_map()
    assert len(dm.operations) == 8
    strained = [i for i, (rot, _) in enumerate(dm.operations)
                if not _keeps_cell(statement.phase, rot)]
    assert len(strained) == 4
    assert all(s is not None for row in dm.signs for s in row)
    assert len(dm.representatives) == 2
    a = _amplitudes(statement)
    model = _pattern(statement, a)
    for i in strained:
        image = _full(dm, dm.actions[i]) @ a
        held = _pattern(statement, image)
        carried = _pattern(statement, image, _carried(statement.phase, dm.operations[i][0]))
        assert np.max(np.abs(held - model)) >= 1e-3 * model.max(), i
        assert np.max(np.abs(carried - model)) <= 1e-9 * model.max(), i


def test_a_representative_of_another_class_predicts_another_pattern():
    """(c), second half: each of the seven other classes moves the pattern.

    Measured 2026-12-04: the smallest change is 4 % of the pattern's maximum,
    against 1e-15 for an image.
    """
    statement = _lamno3()
    dm = D.amplitude_action(statement.phase).domain_map()
    a = _amplitudes(statement)
    model = _pattern(statement, a)
    for rep in dm.representatives[1:]:
        other = _pattern(statement, _signed(dm, a, rep))
        assert np.max(np.abs(other - model)) >= 1e-2 * model.max(), rep


# --------------------------------------------------------------------------
# (f) KNiCl₃: a complex irrep's block flips as a whole
# --------------------------------------------------------------------------

def test_knicl3_k3_and_gm2_flip_together_k1_and_gm1_do_not():
    """(−A_K3, A_K1, −A_GM2−) is the one other domain (Perez-Mato 2010 p. 573)."""
    dm = D.amplitude_action(_knicl3().phase).domain_map()
    k = ("1/3", "1/3", "0")
    gamma = ("0", "0", "0")
    k3 = _block(dm, k, "P6_3cm (185)")
    k1 = _block(dm, k, "P6_3/mcm (193)")
    gm2 = _block(dm, gamma, "P6_3mc (186)")
    gm1 = _block(dm, gamma, "P6_3/mmc (194)")
    assert len(dm.modes[dm.blocks.index(k3)]) == 2
    order = [dm.blocks.index(b) for b in (k3, k1, gm2, gm1)]
    assert {tuple(row[i] for i in order) for row in dm.signs} == {(1, 1, 1, 1), (-1, 1, -1, 1)}
    assert _span(dm.invariant_products) == _span([{k3, gm2}, {k1}, {gm1}])
    assert len(dm.representatives) == 8


# --------------------------------------------------------------------------
# the representatives are made as they are read
# --------------------------------------------------------------------------

def _listed(dm) -> tuple[tuple[int, ...], ...]:
    """Every representative, listed from ``dm.signs`` alone.

    One pattern per class: of the class's patterns (the pattern times each
    operation's signs), the one that is +1 on every pivot block, a pivot being the
    first block, from the left, on which some product of operations that is +1 on
    all blocks before it is −1.  In the order of ``itertools.product`` over the
    other blocks, +1 before −1.
    """
    n = len(dm.blocks)
    group = {tuple([1] * n)}
    for row in dm.signs:
        group |= {tuple(a * b for a, b in zip(row, g)) for g in group}
    pivots = {g.index(-1) for g in group if -1 in g}
    return tuple(p for p in itertools.product((1, -1), repeat=n)
                 if all(p[j] == 1 for j in pivots))


def _pmmm_child(*cells):
    """A Pmmm parent with thirteen atoms a cell and its P1 child in an na×nb×nc cell.

    Synthetic: eight sites at (0, 0, z)-type positions of a layered perovskite, each
    child atom moved by a seeded N(0, 0.002) in the child's fractions.
    """
    sites = [("Y", 0.5, 0.5, 0.5), ("Ba", 0.5, 0.5, 0.184), ("Cu", 0, 0, 0), ("Cu", 0, 0, 0.355),
             ("O", 0, 0.5, 0), ("O", 0.5, 0, 0.378), ("O", 0, 0.5, 0.377), ("O", 0, 0, 0.159)]
    edges = (3.82, 3.885, 11.68)
    P = rx.Parameter

    def phase(group, scale, atoms):
        cell = rx.Cell(**{n: P(value=e * f) for n, e, f in zip("abc", edges, scale)},
                       **{n: P(value=90.0) for n in ("alpha", "beta", "gamma")})
        return rx.Phase(name="p", space_group=group, cell=cell, atoms=[
            rx.Atom(label=f"{s}{i}", species=s, x=P(value=x % 1), y=P(value=y % 1),
                    z=P(value=z % 1), biso=P(value=0.5))
            for i, (s, x, y, z) in enumerate(atoms)])

    rng = np.random.default_rng(1)
    full = [(s, x, y, zz) for s, x, y, z in sites
            for zz in ((z,) if z in (0, 0.5) else (z, 1 - z))]
    atoms = [(s, *((np.array(xyz) + shift) / cells + rng.normal(0, 0.002, 3)))
             for shift in itertools.product(*map(range, cells)) for s, *xyz in full]
    return _statement(phase("P m m m", (1, 1, 1), sites), phase("P 1", cells, atoms),
                      (np.diag(cells).tolist(), [0, 0, 0]))


@pytest.mark.parametrize("build, count", [
    (lambda: _statement(natao3_parent(), natao3_child(), NATAO3_T), 1),
    (_lamno3, 8), (_batio3, 2), (_knicl3, 8), (_ferroelastic, 2),
    (lambda: _pmmm_child(1, 1, 1), 8), (lambda: _pmmm_child(2, 1, 1), 1024),
], ids=["natao3", "lamno3", "batio3", "knicl3", "ferroelastic", "pmmm-111", "pmmm-211"])
def test_the_representatives_are_the_full_listings_in_its_order(build, count):
    """The same patterns in the same order as listing every one, on each small case."""
    dm = D.amplitude_action(build().phase).domain_map()
    assert len(dm.representatives) == count == 2 ** len(dm.invariant_products)
    assert tuple(dm.representatives) == _listed(dm)


def test_the_representatives_read_like_a_tuple_and_more_than_once():
    """The likeliest misuse is a second read, which a one-shot iterator answers with nothing."""
    reps = D.amplitude_action(_lamno3().phase).domain_map().representatives
    listed = tuple(reps)
    assert len(listed) == 8
    assert tuple(reps) == listed                 # a second read, and two at once
    assert list(zip(reps, reps)) == list(zip(listed, listed))
    assert tuple(reversed(reps)) == listed[::-1]
    assert [reps[i] for i in range(-8, 8)] == [listed[i] for i in range(-8, 8)]
    for part in (slice(1, None), slice(3), slice(None, None, -3), slice(5, 2)):
        assert tuple(reps[part]) == listed[part]
        assert len(reps[part]) == len(listed[part])
        assert bool(reps[part]) is bool(listed[part])
    with pytest.raises(IndexError):
        reps[8]
    assert listed[5] in reps and (0,) * 5 not in reps
    again = pickle.loads(pickle.dumps(reps))
    assert again == reps and hash(again) == hash(reps) and tuple(again) == listed
    assert reps != reps[1:] and reps != listed
    assert repr(reps) == "<SignPatterns: 8 over 5 blocks>"


def test_a_child_with_many_blocks_gives_its_first_patterns_without_the_rest():
    """The Pmmm parent's P1 child in a 2×2×1 cell: 30 blocks, 2²⁵ = 33 554 432 classes.

    Listed, they would need gigabytes.  Seventeen blocks no operation flips come
    first: a version that lists them fails there, at 2¹⁷ patterns.
    """
    def first(blocks, *rest):
        tracemalloc.start()
        try:
            dm = D._domain_map(blocks, *rest)
            head = list(itertools.islice(dm.representatives, 4))
            return dm, head, tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    names = tuple((f"b{i}", ("0", "0", "0"), "P1") for i in range(17))
    dm, head, peak = first(names, ((0,),) * 17, (None,), (None,), ((1,) * 17,))
    assert len(dm.representatives) == 2 ** 17
    assert peak < 1e6

    whole = D.amplitude_action(_pmmm_child(2, 2, 1).phase).domain_map()
    dm, head, peak = first(whole.blocks, whole.modes, whole.operations, whole.actions, whole.signs)
    assert len(dm.blocks) == 30
    assert len(dm.representatives) == 2 ** 25
    assert peak < 1e6
    assert head[0] == (1,) * 30
    assert len(set(head)) == 4
    # no two of the first four, and not the last, are images of each other
    group = set(dm.signs)
    ends = [*head, dm.representatives[-1]]
    assert all(tuple(x * y for x, y in zip(p, q)) not in group
               for p, q in itertools.combinations(ends, 2))


def test_past_the_largest_len_the_patterns_still_read():
    """``len()`` stops at 2^63 as ``range``'s does; nothing else may."""
    reps = D.SignPatterns(70, range(70))
    with pytest.raises(OverflowError):
        len(reps)
    assert reps
    assert next(iter(reps)) == (1,) * 70
    assert reps[-1] == next(reversed(reps)) == (-1,) * 70
    assert len(reps[:3]) == 3
    assert repr(reps) == f"<SignPatterns: {2 ** 70} over 70 blocks>"
