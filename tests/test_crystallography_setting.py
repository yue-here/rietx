"""Structure standardization S0: a phase's change of basis and its ITA standard setting.

Verification, not validation: exact operator lists,
per-reflection |F(hkl)|² invariance under every transform (h′ = Pᵀh), round
trips, the published rules' known answers (Parthé & Gelato 1984, *Acta Cryst.*
A40, 169, pp. 172–173), and spglib's ``std_lattice`` with the origin-2 Hall
number as a black-box cross-check.  Fixtures are COD files under
``tests/data`` and synthetic phases built here; no licensed database row.
"""

from __future__ import annotations

import ast
import itertools
import re
from fractions import Fraction

import gemmi
import numpy as np
import pytest

from rietx.crystallography import setting as S
from rietx.crystallography.lattice import d_spacings
from rietx.crystallography.representation.subgroups import _from_operations, _standardise
from rietx.crystallography.structure_factor import compile_phase_sites, structure_factors_squared
from rietx.crystallography.symmetry import (
    ita_standard_setting,
    resolve_group,
    restate_in_hexagonal_axes,
)
from rietx.indexing.reduce import reduce_cell
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Instrument
from rietx.schemas.structure import AnisoU, Atom, Cell, Phase, Structure

DATA = __import__("pathlib").Path(__file__).parent / "data"


# ---------------------------------------------------------------- helpers

def _phase(symbol, cell, sites, *, aniso=False, ops=None):
    atoms = []
    for i, (species, xyz) in enumerate(sites):
        u = None
        if aniso:
            u = AnisoU.from_values((0.011 + 0.001 * i, 0.014, 0.017, 0.002, -0.003, 0.001))
        atoms.append(Atom(label=f"{species}{i + 1}", species=species,
                          x=Parameter(value=xyz[0]), y=Parameter(value=xyz[1]),
                          z=Parameter(value=xyz[2]), occ=Parameter(value=0.9),
                          biso=Parameter(value=0.4 + 0.1 * i), aniso=u))
    return Phase(name="t", space_group=symbol, symmetry_operations=ops,
                 cell=Cell(**{k: Parameter(value=v) for k, v in
                              zip(("a", "b", "c", "alpha", "beta", "gamma"), cell)}),
                 atoms=atoms)


def _six(phase):
    c = phase.cell
    return (c.a.value, c.b.value, c.c.value, c.alpha.value, c.beta.value, c.gamma.value)


def _f2(phase, hkl):
    hkl = np.asarray(hkl, dtype=np.int64)
    sites = compile_phase_sites(phase)
    six = _six(phase)
    xyz = np.array([[a.x.value, a.y.value, a.z.value] for a in phase.atoms])
    occ = np.array([a.occ.value for a in phase.atoms])
    biso = np.array([a.biso.value for a in phase.atoms])
    uaniso, astar = None, None
    if sites.any_aniso:
        from rietx.crystallography.adp import reciprocal_axis_lengths
        uaniso = np.array([a.aniso.values() if a.aniso is not None else (0,) * 6 for a in phase.atoms])
        astar = np.asarray(reciprocal_axis_lengths(*six))
    return np.asarray(structure_factors_squared(hkl, d_spacings(hkl, *six), sites, xyz, occ,
                                                biso, uaniso, astar))


def _hkl_box(n=3):
    return [h for h in itertools.product(range(-n, n + 1), repeat=3) if any(h)]


def _assert_f2_invariant(old, new, P):
    """|F_new(Pᵀh)|² = det(P)²·|F_old(h)|² for every h whose image is integral."""
    Pf = np.array([[float(x) for x in row] for row in S._mat(P)])
    det = float(np.linalg.det(Pf))
    old_h, new_h = [], []
    for h in _hkl_box():
        hp = Pf.T @ np.array(h, dtype=float)
        if np.allclose(hp, np.rint(hp), atol=1e-9):
            old_h.append(h)
            new_h.append(np.rint(hp).astype(int))
    assert len(old_h) > 100
    f_old, f_new = _f2(old, old_h), _f2(new, new_h)
    assert np.max(f_old) > 1.0
    np.testing.assert_allclose(f_new, det ** 2 * f_old, rtol=1e-9, atol=1e-9 * np.max(f_old))


def _ops_key(phase):
    return _from_operations(resolve_group(phase.space_group, phase.symmetry_operations).operations()).key()


def _metric(six):
    from rietx.crystallography.lattice import direct_metric_tensor
    return np.asarray(direct_metric_tensor(*six))


GENERAL = [("Fe", (0.1123, 0.2345, 0.3456)), ("O", (0.4321, 0.0712, 0.8123)),
           ("Si", (0.7311, 0.6122, 0.1891))]
MONO = (5.31, 7.42, 9.87, 90.0, 104.3, 90.0)


# ---------------------------------------------------------------- rule 2: the table

def test_ita_standard_setting_is_rule_two():
    """Parthé & Gelato 1984 p. 172 rule 2(a)-(c): b unique cell choice 1, hexagonal R, origin 2."""
    assert ita_standard_setting(14).xhm() == "P 1 21/c 1"
    assert ita_standard_setting(15).xhm() == "C 1 2/c 1"
    assert ita_standard_setting(167).xhm() == "R -3 c:H"
    assert ita_standard_setting(227).xhm() == "F d -3 m:2"
    assert ita_standard_setting(227, 1).xhm() == "F d -3 m:1"
    assert ita_standard_setting(129).xhm() == "P 4/n m m:2"
    with pytest.raises(ValueError, match="origin_choice"):
        ita_standard_setting(227, 3)
    from rietx.crystallography.superspace.generation import standard_setting
    assert all(standard_setting(n) is ita_standard_setting(n) for n in (2, 14, 48, 146, 227))


def test_enantiomorph_partners_are_itas_eleven_pairs():
    """The computed partners are ITA's eleven enantiomorphic pairs, each found from both ends."""
    pairs = {frozenset((n, S.enantiomorph_partner(n))) for n in range(1, 231)
             if S.enantiomorph_partner(n) is not None}
    assert pairs == {frozenset(p) for p in ((76, 78), (91, 95), (92, 96), (144, 145),
                                            (151, 153), (152, 154), (169, 170), (171, 172),
                                            (178, 179), (180, 181), (212, 213))}
    smaller = {n for p in pairs for n in p
               if S._screw_index(n) < S._screw_index(next(iter(p - {n})))}
    # rule 2(d): P4₁32 (213), not P4₃32 (212); P6₂ (171), not P6₄ (172)
    assert {76, 91, 92, 144, 151, 152, 169, 171, 178, 180, 213} == smaller


def test_standardise_takes_the_setting_by_hall_number():
    """subgroups._standardise: spglib's default is origin choice 1; the Hall argument gives 2."""
    group = _from_operations(gemmi.find_spacegroup_by_name("F d -3 m:1").operations())
    G = np.eye(3) * 81.0
    _, symbol1, (P1, p1) = _standardise(group, G)
    assert symbol1 == "F d -3 m:1" and group.transformed(P1, p1).key() == group.key()
    hall2 = S._hall_number("F d -3 m:2")
    _, symbol2, (P2, p2) = _standardise(group, G, 1, hall_number=hall2)
    target = _from_operations(gemmi.find_spacegroup_by_name("F d -3 m:2").operations())
    assert symbol2 == "F d -3 m:2"
    assert group.transformed(P2, p2).key() == target.key()
    assert all(abs(x) % Fraction(1, 4) == Fraction(1, 8) for x in p2)


# ---------------------------------------------------------------- change of basis

@pytest.mark.parametrize("P, p", [
    (((1, 0, 1), (0, 1, 0), (0, 0, 1)), (0, 0, 0)),                       # a, b, a + c
    (((0, 0, 1), (0, -1, 0), (1, 0, 0)), (Fraction(1, 4), 0, Fraction(1, 2))),
    (((2, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0)),                       # a supercell
    (((-1, 0, 0), (0, -1, 0), (0, 0, -1)), (0, 0, 0)),                    # the mirror image
])
def test_change_basis_keeps_every_structure_factor(P, p):
    old = _phase("P 1 21/c 1", MONO, GENERAL, aniso=True)
    new = S.change_basis(old, P, p, allow_inversion=True)
    _assert_f2_invariant(old, new, P)
    G_old, Pf = _metric(_six(old)), np.array(P, dtype=float)
    np.testing.assert_allclose(_metric(_six(new)), Pf.T @ G_old @ Pf, rtol=1e-12, atol=1e-10)
    assert [a.label for a in new.atoms] == [a.label for a in old.atoms]
    assert [a.occ.value for a in new.atoms] == [a.occ.value for a in old.atoms]
    assert not any(a.x.vary or a.x.stderr is not None for a in new.atoms)
    det = round(np.linalg.det(Pf))
    assert new.scale.value == pytest.approx(old.scale.value / det ** 2)


def test_change_basis_clears_the_scales_esd_and_expression():
    old = _phase("P 1 21/c 1", MONO, GENERAL)
    old = old.model_copy(update={"scale": old.scale.model_copy(
        update={"stderr": 0.01, "expr": "2 * x"})})
    new = S.change_basis(old, ((2, 0, 0), (0, 1, 0), (0, 0, 1)))
    assert new.scale.value == pytest.approx(old.scale.value / 4)
    assert new.scale.stderr is None and new.scale.expr is None


def test_change_basis_round_trip_is_exact():
    old = _phase("P 1 21/c 1", MONO, GENERAL, aniso=True)
    P, p = ((1, 0, 1), (0, -1, 0), (1, 0, 0)), (Fraction(1, 2), Fraction(1, 4), 0)
    new = S.change_basis(old, P, p)
    Q = S._inv(S._mat(P))
    back = S.change_basis(new, Q, tuple(-x for x in S._mv(Q, tuple(Fraction(v) for v in p))))
    # the intermediate setting is no table entry, so it carried its list, and the list stays
    assert back.space_group == old.space_group and _ops_key(back) == _ops_key(old)
    np.testing.assert_allclose(_six(back), _six(old), rtol=1e-12)
    for a, b in zip(old.atoms, back.atoms):
        d = (np.array([a.x.value, a.y.value, a.z.value]) - [b.x.value, b.y.value, b.z.value] + 0.5) % 1 - 0.5
        assert np.max(np.abs(d)) < 1e-12
        np.testing.assert_allclose(a.aniso.values(), b.aniso.values(), atol=1e-14)


def test_change_basis_names_the_new_setting_or_carries_the_list():
    old = _phase("P 1 21/c 1", MONO, GENERAL)
    swapped = S.change_basis(old, ((0, 0, 1), (0, -1, 0), (1, 0, 0)))
    assert swapped.space_group == "P 1 21/a 1" and swapped.symmetry_operations is None
    doubled = S.change_basis(old, ((1, 0, 0), (0, 1, 0), (0, 0, 3)))
    assert doubled.symmetry_operations is not None
    assert "[unnamed in a,b,3c;0,0,0]" in doubled.space_group
    _assert_f2_invariant(old, doubled, ((1, 0, 0), (0, 1, 0), (0, 0, 3)))


def _gemmi_r_to_h():
    """Q with x_hex = Q·x_rh: gemmi's basis operation of the :R entry, inverted (as restate uses it)."""
    op = gemmi.find_spacegroup_by_name("R -3 c:R").basisop.inverse()
    return tuple(tuple(Fraction(v, op.DEN) for v in row) for row in op.rot)


def test_change_basis_reproduces_restate_in_hexagonal_axes():
    """The general change of basis gives what the R → H special case gives."""
    hexagonal = _phase("R -3 c:H", (5.0355, 5.0355, 13.7471, 90, 90, 120),
                       [("Fe", (0, 0, 0.35530)), ("O", (0.3059, 0, 0.25))])
    Q = _gemmi_r_to_h()
    rhombohedral = S.change_basis(hexagonal, Q)       # x_hex = Q·x_rh
    assert rhombohedral.space_group == "R -3 c:R"
    _assert_f2_invariant(hexagonal, rhombohedral, Q)
    restated, moved = restate_in_hexagonal_axes(rhombohedral, "test")
    assert moved
    ours = S.change_basis(rhombohedral, S._inv(S._mat(Q)))
    assert ours.space_group == restated.space_group
    np.testing.assert_allclose(_six(ours), _six(restated), atol=1e-9)
    np.testing.assert_allclose(_six(ours), _six(hexagonal), atol=1e-9)
    assert ours.scale.value == pytest.approx(restated.scale.value, rel=1e-12)
    for a, b in zip(ours.atoms, restated.atoms):
        d = (np.array([a.x.value, a.y.value, a.z.value]) - [b.x.value, b.y.value, b.z.value] + 0.5) % 1 - 0.5
        assert np.max(np.abs(d)) < 1e-12


# ---- the refine settings (WP-2341, #2574)

CELL = ("a", "b", "c", "alpha", "beta", "gamma")
U_IJ = ("u11", "u22", "u33", "u12", "u13", "u23")
SWAP_AC = ((0, 0, 1), (0, -1, 0), (1, 0, 0))
MIX_AC = ((1, 0, 1), (0, 1, 0), (0, 0, 1))
RUTILE = ("P 42/m n m", (4.594, 4.594, 2.959, 90, 90, 90),
          [("Ti", (0, 0, 0)), ("O", (0.305, 0.305, 0))])


def _set_all(phase, setting):
    """Every parameter of a monoclinic cell and of atoms on general positions, at ``setting``."""
    for name in ("a", "b", "c", "beta"):
        getattr(phase.cell, name).vary = setting
    for atom in phase.atoms:
        for owner, names in ((atom, ("x", "y", "z", "occ", "biso")), (atom.aniso, U_IJ)):
            for name in names:
                getattr(owner, name).vary = setting
    return phase


def _table(phase):
    return ParameterTable(Structure(phases=[phase]), Instrument.constant_wavelength_neutron(1.5))


def _settings(phase):
    """Every row a setting can act on, by its setting, as the fit reads it."""
    table = _table(phase)
    return {e.path: table.setting(e.path) for e in table.entries
            if e.path.startswith(("phases.0.cell.", "phases.0.atoms."))
            and e.tie is None and not e.locked}


@pytest.mark.parametrize("setting", [None, False, True])
@pytest.mark.parametrize("move", [
    lambda ph: S.change_basis(ph, np.eye(3)),
    lambda ph: S.change_basis(ph, SWAP_AC),
    lambda ph: S.change_basis(ph, MIX_AC),
    lambda ph: S.standard_setting(ph).phase,
], ids=["identity", "relabelled", "mixed", "standard"])
def test_a_change_of_basis_carries_the_refine_setting(move, setting):
    """An undecided parameter stays the plan's, a fixed one stays fixed, one set to refine
    stays so: cell, coordinates, B, occupancy and U^ij.  All came back fixed, bar B and
    the occupancy, so no plan refined an undecided cell (#2574)."""
    old = _set_all(_phase("P 1 21/c 1", MONO, GENERAL, aniso=True), setting)
    before, after = _settings(old), _settings(move(old))
    assert len(after) == len(before) and set(after.values()) == {setting}


def test_a_mixed_cell_fixes_what_the_fixed_edge_is_mixed_with():
    """a′ = a, c′ = a + c: with c fixed, a, c and β share one setting.  b is on its own."""
    old = _phase("P 1 21/c 1", MONO, GENERAL)
    old.cell.c.vary = False
    old.cell.b.vary = True
    old.atoms[0].x.vary = False
    old.atoms[1].z.vary = True
    new = S.change_basis(old, MIX_AC)
    assert {n: getattr(new.cell, n).vary for n in ("a", "b", "c", "beta")} == {
        "a": False, "b": True, "c": False, "beta": False}
    assert [(a.x.vary, a.y.vary, a.z.vary) for a in new.atoms] == [
        (False, None, False), (True, None, True), (None, None, None)]
    # an axis swap mixes nothing, so each setting goes with its edge
    swapped = S.change_basis(old, SWAP_AC)
    assert (swapped.cell.a.vary, swapped.cell.b.vary, swapped.cell.c.vary) == (False, True, None)


def test_a_bound_on_the_cell_goes_with_its_axis():
    """An undecided edge is refined after the move, so the caller's box has to come too."""
    old = _phase("P 1 21/c 1", MONO, GENERAL)
    old.cell.a = Parameter(value=MONO[0], min=MONO[0], max=5.4)        # on its bound
    old.cell.beta = Parameter(value=MONO[4], min=100.0, max=110.0)

    def boxes(phase):
        Phase.model_validate_json(phase.model_dump_json())              # value inside its box
        return {n: (getattr(phase.cell, n).min, getattr(phase.cell, n).max) for n in ("a", "c", "beta")}

    free = (-np.inf, np.inf)
    assert boxes(S.change_basis(old, np.eye(3))) == {"a": (MONO[0], 5.4), "c": free, "beta": (100.0, 110.0)}
    # a, c swapped with b reversed: β is unchanged.  2a: twice the box.  −a, −b, c: 180° − β
    assert boxes(S.change_basis(old, SWAP_AC)) == {"a": free, "c": (MONO[0], 5.4), "beta": (100.0, 110.0)}
    assert boxes(S.change_basis(old, _stretched(0, 2)))["a"] == (2 * MONO[0], 10.8)
    assert boxes(S.change_basis(old, ((-1, 0, 0), (0, -1, 0), (0, 0, 1))))["beta"] == (70.0, 80.0)
    # c′ = a + c: a′ is still a, and nothing bounds c′ or β′
    assert boxes(S.change_basis(old, MIX_AC)) == {"a": (MONO[0], 5.4), "c": free, "beta": free}
    # a cubic b and c follow a, whatever their own boxes say
    cubic = _phase("P m -3 m", (4.0, 4.0, 4.0, 90, 90, 90), [("Fe", (0, 0, 0))])
    cubic.cell.a = Parameter(value=4.0, min=3.9, max=4.1)
    turned = S.change_basis(cubic, ((0, 0, 1), (1, 0, 0), (0, 1, 0)))
    assert (turned.cell.a.min, turned.cell.a.max) == (3.9, 4.1)


A_UNIQUE = ((0, 1, 0), (0, 0, 1), (1, 0, 0))        # tetragonal, four-fold axis along a: no table has it


@pytest.mark.parametrize("edge, held", [("a", {"c"}), ("b", {"a"}), ("c", {"a"})])
def test_a_fix_or_bound_on_either_tied_edge_reaches_the_one_the_fit_reads(edge, held):
    """P 4/m m m with b = c, given as operations: c alone fixed came back as b fixed, which
    ParameterTable never reads, since b follows a.  So a was free (review of #2597)."""
    old = S.change_basis(_phase("P 4/m m m", (4.0, 4.0, 6.0, 90, 90, 90), [("Fe", (0.2, 0.2, 0.3))]),
                         A_UNIQUE)
    with pytest.raises(ValueError):
        _table(old)
    value = getattr(old.cell, edge).value
    setattr(old.cell, edge, Parameter(value=value, vary=False, min=value - 0.1, max=value + 0.1))
    new = S.standard_setting(old).phase
    assert new.space_group == "P 4/m m m"
    assert {n for n in "ac" if _settings(new)[f"phases.0.cell.{n}"] is False} == held
    assert {n for n in "ac" if np.isfinite(getattr(new.cell, n).max)} == held


def test_a_bound_reaches_a_tied_edge_that_mixes_the_old_ones():
    """a′ = a + b, b′ = −a of a hexagonal cell: a′ is as long as a, and it is the edge the fit
    reads, so the box on a is its box.  It landed on b′ alone (review of #2597)."""
    old = _phase("P 63/m m c", (3.2, 3.2, 5.2, 90, 90, 120), [("Mg", (1 / 3, 2 / 3, 0.25))])
    old.cell.a = Parameter(value=3.2, min=3.2, max=3.3)                 # on its bound
    new = S.change_basis(old, ((1, -1, 0), (1, 0, 0), (0, 0, 1)))
    Phase.model_validate_json(new.model_dump_json())                    # value inside its box
    assert (new.cell.a.min, new.cell.a.max) == (new.cell.b.min, new.cell.b.max) == (3.2, 3.3)
    assert not np.isfinite(new.cell.c.max)
    # a true mix, no edge of the new cell along an old one, still drops the box
    mixed = _phase("C 4 2 2", (5.0, 5.0, 7.0, 90, 90, 90), [("Fe", (0.1, 0.2, 0.3))])
    mixed.cell.a = Parameter(value=5.0, min=4.9, max=5.1)
    assert not np.isfinite(S.standard_setting(mixed).phase.cell.a.max)


def test_the_boxes_of_a_tied_set_intersect():
    """Two boxes on one length: the tighter of each side, and never an inverted box."""
    def shared(**boxes):
        settings = dict.fromkeys(CELL)
        S._shared_by_ties(settings, boxes, {"b": "a", "c": "a"})
        return boxes
    assert shared(b=(3.9, 4.2), c=(3.8, 4.1)) == dict.fromkeys("abc", (3.9, 4.1))
    assert shared() == {}
    up = np.nextafter(4.0, 5.0)                 # equal values, one rounding apart, each on its bound
    assert shared(a=(up, 4.1), b=(3.9, 4.0))["a"] == (4.0, up)


def test_a_flag_on_what_symmetry_fixes_is_not_read():
    """A tied edge and a fixed angle or coordinate never move, so their flags fix nothing else:
    ParameterTable reads a on a tetragonal cell and ignores b (WP-2341)."""
    old = _phase(*RUTILE)
    for name in ("b", "alpha", "beta", "gamma"):
        getattr(old.cell, name).vary = False
    old.atoms[1].z.vary = False                             # z = 0 on (x, x, 0)
    cyclic = ((0, 0, 1), (1, 0, 0), (0, 1, 0))
    for P in (np.eye(3), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((1, 1, 0), (-1, 1, 0), (0, 0, 1))):
        assert set(_settings(S.change_basis(old, P)).values()) == {None}, P
    assert S.change_basis(old, cyclic).atoms[1].z.vary is None      # old y
    old.cell.a.vary = False
    settings = _settings(S.change_basis(old, np.eye(3)))
    assert (settings["phases.0.cell.a"], settings["phases.0.cell.c"]) == (False, None)


@pytest.mark.parametrize("symbol, cell, sites", [
    ("P -1", (5.1, 6.2, 7.3, 81.0, 97.0, 104.0), GENERAL),
    ("P 1 21/c 1", MONO, [*GENERAL, ("Ca", (0, 0, 0))]),
    RUTILE,
    ("R -3 c:H", (5.0355, 5.0355, 13.7471, 90, 90, 120), [("Fe", (0, 0, 0.3553)), ("O", (0.3059, 0, 0.25))]),
])
def test_nothing_the_caller_fixed_moves_in_the_new_axes(symbol, cell, sites):
    """Every parameter the new phase leaves free, moved at random and carried back to the old
    axes: a coordinate or cell parameter fixed on the original has not moved."""
    rng = np.random.default_rng(2574)
    moves = [np.eye(3), SWAP_AC, MIX_AC, ((1, 1, 0), (0, 1, 0), (0, 0, 1)),
             ((1, 0, 0), (1, 1, 0), (1, 1, 1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)), _gemmi_r_to_h()]
    checked = moved = 0
    for P, _ in itertools.product(moves, range(12)):
        old = _phase(symbol, cell, sites)
        labels = [a.label for a in old.atoms]
        for owner, names in [(old.cell, CELL), *((a, "xyz") for a in old.atoms)]:
            for name in names:
                getattr(owner, name).vary = [None, None, False][rng.integers(3)]
        try:
            new = S.change_basis(old, P, allow_inversion=True)
            table = _table(new)
        except ValueError:                  # not a lattice of the group, or axes no table has
            continue
        table.set_vary(["phases.0.cell.*", "phases.0.atoms.*"], True)
        theta = table.x0()
        start, end = (table.decode(theta + step) for step in (0.0, 1e-3 * rng.uniform(0.5, 1.0, theta.size)))
        Pf = np.array([[float(x) for x in row] for row in S._mat(P)])
        Q = np.linalg.inv(Pf)

        def back(values):
            G = Q.T @ _metric([values[f"phases.0.cell.{n}"] for n in CELL]) @ Q
            d = np.sqrt(np.diag(G))
            six = [*d, *(np.degrees(np.arccos(G[m, n] / d[m] / d[n])) for m, n in ((1, 2), (0, 2), (0, 1)))]
            xyz = [Pf @ [values[f"phases.0.atoms.{lab}.{c}"] for c in "xyz"] for lab in labels]
            return {**{f"phases.0.cell.{n}": v for n, v in zip(CELL, six)},
                    **{f"phases.0.atoms.{lab}.{c}": v for lab, x in zip(labels, xyz, strict=True) for c, v in zip("xyz", x)}}

        was, now = back(start), back(end)
        reference = _table(old)
        for row, value in was.items():
            source = reference.entries[reference._paths[row]]
            if source.held:                 # a cell parameter the caller fixed
                assert now[row] == pytest.approx(value, abs=1e-9), (P, row)
                checked += 1
            elif source.tie is not None and ".atoms." in row and all(
                    reference.setting(p) is False for p, _ in source.tie.terms):
                assert now[row] == pytest.approx(value, abs=1e-12), (P, row)
                checked += 1
            moved += abs(now[row] - value) > 1e-6
    assert checked > 10 and moved > 10


def test_an_undecided_cell_is_refined_after_a_change_of_basis():
    """#2574 end to end: silicon started 200 ppm long, through the identity, comes back."""
    import rietx as rx

    ins = rx.Instrument.constant_wavelength_neutron(1.5406, fwhm_deg=0.12)
    silicon = _phase("F d -3 m:2", (5.4311946,) * 3 + (90, 90, 90), [("Si", (0.125,) * 3)])
    grid = np.arange(20.0, 130.0, 0.05)
    y = rx.Refinement(Structure(phases=[silicon]), ins, history=False).predict(grid)
    data = rx.PatternData(two_theta=grid.tolist(), intensity=(y / y.max() * 2e4 + 50.0).tolist())
    start = silicon.model_copy(deep=True)
    for name in "abc":
        getattr(start.cell, name).value *= 1.0002
    ref = rx.Refinement(Structure(phases=[S.change_basis(start, np.eye(3))]), ins, history=False)
    result = ref.fit(data, telemetry=False, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("cell", ["phases.*.cell.*"])]))
    a = ref.fitted_structure.phases[0].cell.a.value
    print("Si a, ppm from the truth:", (a / 5.4311946 - 1) * 1e6)
    assert abs(a / 5.4311946 - 1) < 5e-6
    assert "HOLD_BLOCKED_PLAN" not in {d.code for d in result.diagnostics}


def test_change_basis_refuses_by_name():
    old = _phase("P 1 21/c 1", MONO, GENERAL)
    with pytest.raises(ValueError, match="allow_inversion"):
        S.change_basis(old, ((-1, 0, 0), (0, -1, 0), (0, 0, -1)))
    with pytest.raises(ValueError, match="not a lattice translation"):
        S.change_basis(old, ((Fraction(1, 2), 0, 0), (0, 1, 0), (0, 0, 1)))
    with pytest.raises(ValueError, match="singular"):
        S.change_basis(old, ((1, 0, 0), (1, 0, 0), (0, 0, 1)))
    from rietx.schemas.structure import PreferredOrientation
    po = old.model_copy(update={"preferred_orientation": PreferredOrientation(axis=(0, 0, 1))})
    with pytest.raises(ValueError, match="preferred_orientation"):
        S.change_basis(po, ((0, 0, 1), (0, -1, 0), (1, 0, 0)))


def _stretched(axis, n):
    P = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    P[axis][axis] = n
    return tuple(tuple(row) for row in P)


def test_change_basis_refuses_the_supercells_its_docstring_names():
    """Both supercell refusals, with the examples the docstring gives, beside supercells that work."""
    mono = _phase("P 1 21/c 1", MONO, GENERAL)
    for n in (2, 3, 4, 6, 12):
        S.change_basis(mono, _stretched(2, n))
    _assert_f2_invariant(mono, S.change_basis(mono, _stretched(2, 6)), _stretched(2, 6))
    for n, translation in ((5, "1/5"), (7, "1/7"), (9, "1/9")):
        with pytest.raises(ValueError, match=f"translation {translation} is not a multiple of 1/24"):
            S.change_basis(mono, _stretched(0, n))
    S.change_basis(mono, _stretched(0, 8))                  # 8× a keeps the c glide in 24ths
    with pytest.raises(ValueError, match="translation 1/16 is not a multiple of 1/24"):
        S.change_basis(mono, _stretched(2, 8))              # 8× c: the c glide becomes 1/16
    hexagonal = _phase("P 61 2 2", (5.0, 5.0, 12.0, 90, 90, 120), GENERAL[:1])
    S.change_basis(hexagonal, _stretched(2, 2))
    with pytest.raises(ValueError, match="is not a multiple of 1/24"):
        S.change_basis(hexagonal, _stretched(2, 3))
    cubic = _phase("P m -3 m", (4.0, 4.0, 4.0, 90, 90, 90), [("Fe", (0, 0, 0))])
    S.change_basis(cubic, ((2, 0, 0), (0, 2, 0), (0, 0, 2)))     # 2a, 2b, 2c: the rotations keep it
    with pytest.raises(ValueError, match="does not carry 'P m -3 m' to integer rotations"):
        S.change_basis(cubic, _stretched(0, 2))


def test_change_basis_carries_an_explicit_operation_list_in_order():
    sg = gemmi.find_spacegroup_by_name("P 1 21/c 1")
    listed = [op.triplet() for op in sg.operations()][::-1]
    old = _phase("P 1 21/c 1", MONO, GENERAL, ops=listed)
    new = S.change_basis(old, ((0, 0, 1), (0, -1, 0), (1, 0, 0)))
    assert new.space_group == "P 1 21/a 1"
    assert new.symmetry_operations[-1] == "x,y,z"
    _assert_f2_invariant(old, new, ((0, 0, 1), (0, -1, 0), (1, 0, 0)))


# ---------------------------------------------------------------- rule 2 cases

def _restated(phase, P, p=(0, 0, 0)):
    return S.change_basis(phase, P, p)


def test_pbnm_goes_to_pnma_on_the_cod_fixture():
    """LaMnO₃ (GSAS-II tutorial, Pnma) restated as Pbnm comes back in Pnma with its own cell."""
    pnma = Structure.from_cif(DATA / "gsas2_bt1_lamno3.cif").phases[0]
    pbnm = _restated(pnma, ((0, 1, 0), (0, 0, 1), (1, 0, 0)))
    assert pbnm.space_group == "P b n m"
    r = S.standard_setting(pbnm)
    assert r.symbol == "P n m a" and not r.inverted
    np.testing.assert_allclose(_six(r.phase), _six(pnma), rtol=1e-12)
    assert _ops_key(r.phase) == _ops_key(pnma)
    _assert_f2_invariant(pbnm, r.phase, r.P)


def test_p21n_goes_to_p21c_on_the_cod_fixture():
    """Paracetamol (COD 2104364, P 1 21/n 1): the symbol is rule 2's; the cell keeps β ≥ 90°."""
    ph = Structure.from_cif(DATA / "cod_2104364.cif", aniso=True).phases[0]
    r = S.standard_setting(ph)
    assert r.symbol == "P 1 21/c 1" and r.phase.space_group == "P 1 21/c 1"
    assert r.phase.cell.beta.value >= 90.0
    assert "Parthé & Gelato 1985" in r.cell_rule
    vol = np.sqrt(np.linalg.det(_metric(_six(ph))))
    assert np.sqrt(np.linalg.det(_metric(_six(r.phase)))) == pytest.approx(vol, rel=1e-12)
    _assert_f2_invariant(ph, r.phase, r.P)


def test_origin_choice_one_goes_to_two():
    spinel = _phase("F d -3 m:1", (8.39,) * 3 + (90.0,) * 3,
                    [("Fe", (0.0, 0.0, 0.0)), ("Cr", (0.625, 0.625, 0.625)),
                     ("O", (0.387, 0.387, 0.387))])
    r = S.standard_setting(spinel)
    assert r.symbol == "F d -3 m:2"
    assert all(abs(x) % Fraction(1, 4) == Fraction(1, 8) for x in r.p)
    fe = r.phase.atoms[0]
    assert {round(fe.x.value * 8) % 2, round(fe.y.value * 8) % 2} == {1}   # 8a of origin 2: x = 1/8 + n/4
    _assert_f2_invariant(spinel, r.phase, r.P)
    assert S.standard_setting(spinel, origin_choice=1).symbol == "F d -3 m:1"
    tetragonal = _phase("P 4/n m m:1", (4.0, 4.0, 6.0, 90, 90, 90),
                        [("Fe", (0, 0, 0)), ("Se", (0, 0.5, 0.2668))])
    r = S.standard_setting(tetragonal)
    assert r.symbol == "P 4/n m m:2"
    _assert_f2_invariant(tetragonal, r.phase, r.P)


def test_rhombohedral_axes_go_to_hexagonal():
    hexagonal = _phase("R -3 c:H", (5.0355, 5.0355, 13.7471, 90, 90, 120),
                       [("Fe", (0, 0, 0.35530)), ("O", (0.3059, 0, 0.25))])
    rhombohedral = _restated(hexagonal, ((Fraction(2, 3), Fraction(-1, 3), Fraction(-1, 3)),
                                         (Fraction(1, 3), Fraction(1, 3), Fraction(-2, 3)),
                                         (Fraction(1, 3), Fraction(1, 3), Fraction(1, 3))))
    r = S.standard_setting(rhombohedral)
    assert r.symbol == "R -3 c:H"
    np.testing.assert_allclose(_six(r.phase), _six(hexagonal), rtol=1e-12)
    _assert_f2_invariant(rhombohedral, r.phase, r.P)


def test_centred_triclinic_goes_to_the_niggli_p1bar():
    p1bar = _phase("P -1", (5.1, 6.2, 7.3, 81.0, 76.0, 69.0), GENERAL)
    c1bar = _restated(p1bar, ((1, 1, 0), (-1, 1, 0), (0, 0, 1)))
    assert c1bar.space_group == "C -1"
    r = S.standard_setting(c1bar)
    assert r.symbol == "P -1" and r.cell_rule.startswith("R3a")
    niggli = reduce_cell(_six(p1bar)).cell
    np.testing.assert_allclose(_six(r.phase), niggli, rtol=1e-9)
    _assert_f2_invariant(c1bar, r.phase, r.P)


def test_larger_screw_enantiomorph_is_inverted():
    """Rule 2(d) and p. 174: P3₂21 is standardized in P3₁21 as its mirror image, recorded."""
    quartz = _phase("P 32 2 1", (4.916, 4.916, 5.4054, 90, 90, 120),
                    [("Si", (0.4697, 0.0, 2 / 3)), ("O", (0.4135, 0.2669, 0.7858))])
    r = S.standard_setting(quartz, smaller_screw=True)
    assert r.inverted and r.symbol == "P 31 2 1"
    assert r.transform_text == "-a,-b,-c;0,0,0"
    for a, b in zip(quartz.atoms, r.phase.atoms):
        d = (np.array([a.x.value, a.y.value, a.z.value]) + [b.x.value, b.y.value, b.z.value] + 0.5) % 1 - 0.5
        assert np.max(np.abs(d)) < 1e-12
    _assert_f2_invariant(quartz, r.phase, r.P)
    kept = S.standard_setting(quartz)
    assert not kept.inverted and kept.symbol == "P 32 2 1"


# ---------------------------------------------------------------- rule 3

def test_triclinic_cell_is_niggli():
    ph = _phase("P 1", (9.1, 5.2, 7.3, 99.0, 104.0, 111.0), GENERAL)
    r = S.standard_setting(ph)
    red = reduce_cell(_six(r.phase))
    assert red.already_reduced
    a, b, c = _six(r.phase)[:3]
    assert a <= b <= c
    _assert_f2_invariant(ph, r.phase, r.P)


def test_monoclinic_p_without_glide_gets_the_reset_cell():
    ph = _phase("P 1 21 1", (9.87, 7.42, 5.31, 90.0, 75.7, 90.0), GENERAL)
    tilted = _restated(ph, ((1, 0, 0), (0, 1, 0), (1, 0, 1)))
    r = S.standard_setting(tilted)
    assert r.cell_rule.startswith("R3b: reset")
    a, _, c, _, beta, _ = _six(r.phase)
    assert (a, c, beta) == pytest.approx((5.31, 9.87, 104.3), abs=1e-9)
    _assert_f2_invariant(tilted, r.phase, r.P)


@pytest.mark.parametrize("symbol, n", [("P 21 21 21", 6), ("P m m m", 6), ("P n m a", 1),
                                       ("C m c m", 1), ("C m m m", 2), ("P b c a", 3),
                                       ("F d d d:2", 6), ("I b a m", 2), ("P 21 21 2", 2)])
def test_orthorhombic_relabellings_from_the_normaliser(symbol, n):
    """Rule 3(c): six relabellings for a cubic affine normaliser, two for a tetragonal one."""
    found = S.orthorhombic_relabellings(symbol)
    assert len(found) == n
    assert found[0][0] == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    key = _from_operations(gemmi.find_spacegroup_by_name(symbol).operations()).key()
    group = _from_operations(gemmi.find_spacegroup_by_name(symbol).operations())
    for P, p in found:
        assert S._det(P) == 1 and group.transformed(P, p).key() == key


def test_orthorhombic_cell_is_ordered_where_the_normaliser_allows():
    ph = _phase("P 21 21 21", (7.1, 9.2, 5.3, 90, 90, 90), GENERAL)
    r = S.standard_setting(ph)
    assert _six(r.phase)[:3] == pytest.approx((5.3, 7.1, 9.2))
    _assert_f2_invariant(ph, r.phase, r.P)
    ph = _phase("C m m m", (9.2, 7.1, 5.3, 90, 90, 90), GENERAL)
    r = S.standard_setting(ph)
    assert r.symbol == "C m m m" and _six(r.phase)[:3] == pytest.approx((7.1, 9.2, 5.3))
    ph = _phase("P b c a", (9.2, 5.3, 7.1, 90, 90, 90), GENERAL)
    r = S.standard_setting(ph)
    assert r.symbol == "P b c a" and _six(r.phase)[:3] == pytest.approx((5.3, 7.1, 9.2))
    ph = _phase("P n m a", (9.2, 5.3, 7.1, 90, 90, 90), GENERAL)
    assert _six(S.standard_setting(ph).phase)[:3] == pytest.approx((9.2, 5.3, 7.1))


# Parthé & Gelato (1985) Acta Cryst. A41, 142: the best cell for cell choice 1.  Their three
# demonstrations (p. 147): input cell, best cell, the pqrs t of the one-step matrix
# (a' = pa + qc, b' = tb, c' = ra + sc), and the origin shift of Table 2 added to the
# transformed coordinates (x'' = P⁻¹x + s, so p = -P·s in the module's convention).
PG1985_DEMOS = [
    pytest.param("C 1 2/c 1", (25.04, 3.935, 29.53, 90, 122.0, 90), (25.04, 3.935, 26.746, 110.56),
                 (-1, 0, 1, 1, -1), (Fraction(1, 4), Fraction(1, 4), 0), id="chlorobenzophenone-C2/c"),
    pytest.param("C 1 c 1", (16.27, 5.632, 13.23, 90, 134.8, 90), (16.27, 5.632, 11.68, 126.5),
                 (-1, 0, 1, 1, -1), (0, Fraction(1, 4), 0), id="afwillite-Cc"),
    pytest.param("P 1 2/c 1", (8.96, 4.49, 14.62, 90, 145.43, 90), (8.85, 4.49, 10.17, 124.30),
                 (-1, -1, 2, 1, 1), (0, 0, 0), id="sylvanite-P2/c"),
]


def _pqrst(P):
    return (P[0][0], P[2][0], P[0][2], P[2][2], P[1][1])


@pytest.mark.parametrize("symbol, cell, best, pqrst, shift", PG1985_DEMOS)
def test_monoclinic_best_cell_is_the_papers_demonstration(symbol, cell, best, pqrst, shift):
    """PG 1985 p. 147: the matrix (Figs. 3(a), 4(a)), the best cell and Table 2's origin shift, as printed."""
    ph = _phase(symbol, cell, GENERAL, aniso=True)
    r = S.standard_setting(ph)
    assert r.symbol == symbol and r.cell_rule.startswith("R3b: best cell")
    assert _pqrst(r.P) == pqrst
    assert all(r.P[i][j] == 0 for i, j in ((0, 1), (1, 0), (1, 2), (2, 1)))
    s = tuple(Fraction(x) for x in shift)
    assert r.p == tuple(-x for x in S._mv(r.P, s))
    a, b, c, _, beta, _ = _six(r.phase)
    assert (a, b, c) == pytest.approx(best[:3], abs=0.006)
    assert beta == pytest.approx(best[3], abs=0.01)
    _assert_f2_invariant(ph, r.phase, r.P)
    again = S.standard_setting(r.phase)
    assert again.P == S._mat(S._I3) and all(x == 0 for x in again.p)


def test_monoclinic_framed_matrix_needs_its_origin_shift():
    """Table 1 (p. 146): for Cc and C2/c a matrix with r odd keeps the symbol only with the shift."""
    for symbol in ("C 1 c 1", "C 1 2/c 1"):
        group = _from_operations(gemmi.find_spacegroup_by_name(symbol).operations())
        P = S._mat(((-1, 0, 1), (0, -1, 0), (0, 0, 1)))
        assert group.transformed(P, S._zero()).key() != group.key()
        assert group.transformed(P, S._origin_keeping(symbol, P)).key() == group.key()
    group = _from_operations(gemmi.find_spacegroup_by_name("C 1 2/m 1").operations())
    assert group.transformed(P, S._zero()).key() == group.key()   # no glide: no shift (Table 1)


@pytest.mark.parametrize("symbol, cell, best", [
    pytest.param("I 1 a 1", (11.68, 5.632, 13.23, 90, 98.7, 90), ("C 1 c 1", 16.27, 5.632, 11.68, 126.5),
                 id="afwillite-Ia-cell-choice-3"),
    pytest.param("P 1 2/n 1", (8.85, 4.49, 8.96, 90, 110.36, 90), ("P 1 2/c 1", 8.85, 4.49, 10.17, 124.30),
                 id="sylvanite-P2/n-cell-choice-2"),
])
def test_monoclinic_other_cell_choices_reach_the_same_best_cell(symbol, cell, best):
    """PG 1985 p. 150 (footnote): the fully reduced cells of two demonstrations, in cell choices 3 and 2."""
    ph = _phase(symbol, cell, GENERAL)
    r = S.standard_setting(ph)
    assert r.symbol == best[0]
    a, b, c, _, beta, _ = _six(r.phase)
    assert (a, b, c) == pytest.approx(best[1:4], abs=0.006)
    assert beta == pytest.approx(best[4], abs=0.02)
    _assert_f2_invariant(ph, r.phase, r.P)


def _orbit(phase, xyz):
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    return [np.array(op.apply_to_xyz(list(xyz))) % 1.0 for op in sg.operations()]


def test_monoclinic_sc2fesi2_reduced_a_cell_goes_to_the_best_c_cell():
    """PG 1985 Table 3 (p. 151), ref. (a): A 1 2/m 1 (cell choice 2) to C 1 2/m 1 with a > c, all sites 4(i).

    Atoms agree with the paper's best-cell column up to their own orbit and one origin
    shift of C2/m's normaliser (0 or ½ along each axis), the choice rule 4 (S1) makes.
    """
    a_cell = [("Sc", (0.1731, 0, 0.0002)), ("Sc", (0.6077, 0, 0.1856)), ("Fe", (0.1305, 0, 0.2720)),
              ("Si", (0.0652, 0, 0.6433)), ("Si", (0.3766, 0, 0.5109))]
    c_cell = [(-0.0002, 0, 0.3269), (0.1856, 0, 0.1077), (0.2720, 0, 0.6305), (0.3567, 0, 0.4348),
              (0.4891, 0, 0.1234)]
    ph = _phase("A 1 2/m 1", (9.414, 3.9912, 9.916, 90, 118.15, 90), a_cell)
    r = S.standard_setting(ph)
    assert r.symbol == "C 1 2/m 1"
    assert _six(r.phase) == pytest.approx((9.916, 3.9912, 9.414, 90, 118.15, 90), abs=1e-9)
    group = _from_operations(gemmi.find_spacegroup_by_name("C 1 2/m 1").operations())
    shifts = [d for d in itertools.product((0, Fraction(1, 2)), repeat=3)
              if group.transformed(S._mat(S._I3), d).key() == group.key()]
    assert len(shifts) == 8

    def matches(d):
        for atom, want in zip(r.phase.atoms, c_cell):
            x = np.array([atom.x.value, atom.y.value, atom.z.value]) - np.array([float(v) for v in d])
            if not any(np.max(np.abs((y - np.array(want) + 0.5) % 1 - 0.5)) < 2e-4 for y in _orbit(r.phase, x)):
                return False
        return True

    assert any(matches(d) for d in shifts)
    _assert_f2_invariant(ph, r.phase, r.P)


@pytest.mark.parametrize("centred", [False, True])
def test_monoclinic_best_cell_is_the_shortest_the_symbol_allows(centred):
    """Brute force over every basis with entries in [-6, 6] that keeps the symbol (Table 1 parities)."""
    rng = np.random.default_rng(1985 + centred)
    allowed = []
    for p, q, r_, s in itertools.product(range(-6, 7), repeat=4):
        if abs(p * s - q * r_) == 1 and ((q % 2 == 0 and s % 2 == 1) if centred else (p % 2 == 1 and r_ % 2 == 0)):
            allowed.append((p, q, r_, s))
    M = np.array(allowed)
    for _ in range(300):
        six = (rng.uniform(3, 15), 6.0, rng.uniform(3, 15), 90.0, rng.uniform(90.5, 165.0), 90.0)
        G = _metric(six)
        P = S._best_monoclinic(G, centred)
        p, q, r_, s, t = _pqrst(P)
        assert abs(t) == 1 and S._det(P) == 1 and s > 0
        assert (q % 2 == 0 and s % 2 == 1) if centred else (p % 2 == 1 and r_ % 2 == 0)
        Pf = np.array([[float(x) for x in row] for row in P])
        Gp = Pf.T @ G @ Pf
        assert Gp[0, 2] <= 1e-9                                   # beta' non-acute
        G2 = G[np.ix_((0, 2), (0, 2))]
        la = np.einsum("ni,ij,nj->n", M[:, :2], G2, M[:, :2]).min()
        lc = np.einsum("ni,ij,nj->n", M[:, 2:], G2, M[:, 2:]).min()
        assert Gp[0, 0] <= la + 1e-7 and Gp[2, 2] <= lc + 1e-7


def test_monoclinic_best_cell_round_trips():
    ph = _phase("C 1 2/c 1", (25.04, 3.935, 29.53, 90, 122.0, 90), GENERAL, aniso=True)
    r = S.standard_setting(ph)
    Pinv = S._inv(r.P)
    back = S.change_basis(r.phase, Pinv, tuple(-x for x in S._mv(Pinv, r.p)))
    np.testing.assert_allclose(_six(back), _six(ph), atol=1e-12)
    for x, y in zip(back.atoms, ph.atoms):
        d = np.array([x.x.value - y.x.value, x.y.value - y.y.value, x.z.value - y.z.value])
        assert np.max(np.abs((d + 0.5) % 1 - 0.5)) < 1e-12
        np.testing.assert_allclose(x.aniso.values(), y.aniso.values(), atol=1e-12)


# ---------------------------------------------------------------- the whole step

FIXTURES = ["cod_1000236.cif", "cod_1000055.cif", "cod_9003308.cif", "fluorapatite.cif",
            "gsas2_bt1_lamno3.cif", "cod_2104364.cif", "cod_4003235.cif", "cod_9007744.cif",
            "cod_1567181.cif"]


@pytest.mark.parametrize("name", FIXTURES)
def test_standard_setting_is_idempotent_and_keeps_f2(name):
    ph = Structure.from_cif(DATA / name).phases[0]
    r = S.standard_setting(ph)
    assert r.phase.space_group == r.symbol == ita_standard_setting(r.number).xhm()
    _assert_f2_invariant(ph, r.phase, r.P)
    again = S.standard_setting(r.phase)
    assert again.P == S._mat(S._I3) and all(x == 0 for x in again.p)


@pytest.mark.parametrize("name", FIXTURES)
def test_spglib_std_lattice_with_the_origin_two_hall_agrees(name):
    """Black box: spglib's std_lattice in the same setting is our cell, or the same lattice."""
    import spglib

    ph = Structure.from_cif(DATA / name).phases[0]
    r = S.standard_setting(ph)
    sg = resolve_group(ph.space_group, ph.symmetry_operations)
    lattice = np.linalg.cholesky(_metric(_six(ph)))
    positions, numbers = [], []
    for k, atom in enumerate(ph.atoms):
        x0 = np.array([atom.x.value, atom.y.value, atom.z.value])
        seen = []
        for op in sg.operations():
            y = (np.array(op.rot, dtype=float) / op.DEN @ x0 + np.array(op.tran, dtype=float) / op.DEN) % 1
            if not any(np.max(np.abs((y - s + 0.5) % 1 - 0.5)) < 1e-4 for s in seen):
                seen.append(y)
        positions += seen
        numbers += [k + 1] * len(seen)
    data = spglib.get_symmetry_dataset((lattice, positions, numbers), symprec=1e-3,
                                       hall_number=S._hall_number(r.symbol))
    assert data is not None and int(data.number) == r.number
    Gs = np.asarray(data.std_lattice) @ np.asarray(data.std_lattice).T
    Go = _metric(_six(r.phase))
    if not np.allclose(Gs, Go, rtol=1e-6, atol=1e-6):
        assert np.sqrt(np.linalg.det(Gs)) == pytest.approx(np.sqrt(np.linalg.det(Go)), rel=1e-6)
        red_s = reduce_cell(tuple(np.r_[np.sqrt(np.diag(Gs)), [
            np.degrees(np.arccos(Gs[i, j] / np.sqrt(Gs[i, i] * Gs[j, j]))) for i, j in ((1, 2), (0, 2), (0, 1))]]))
        np.testing.assert_allclose(red_s.cell, reduce_cell(_six(r.phase)).cell, rtol=1e-6)


def _monoclinic_a_equals_c():
    """P 1 2/m 1 with A = C exactly (25 Å²), a·c = −4 Å², b = 6 Å."""
    from rietx.indexing.reduce import _cell_from_metric
    return _cell_from_metric(np.array([[25.0, 0.0, -4.0], [0.0, 36.0, 0.0], [-4.0, 0.0, 25.0]]))


@pytest.mark.parametrize("symbol, cell, rows", [
    # in the re-set axes the first probe point sits 8.4e-6 Å from its mirror image:
    # spglib named no group for the probe
    ("C 1 2/m 1", (13.912, 2.858, 9.845, 90.0, 135.02, 90.0), [[1, 0, 0], [-2, 1, -2], [0, 2, -3]]),
    # the metric averaged in axes with elements to 35 keeps rounding the 2-fold cannot
    # absorb at the probe's symprec: spglib found only P -1
    ("P 1 2/m 1", _monoclinic_a_equals_c(), [[-19, 22, -1], [-30, 35, -1], [30, -34, 3]]),
], ids=["C2/m, spglib names no group", "P2/m, spglib finds P -1"])
def test_an_oblique_basis_reaches_the_same_standard_setting(monkeypatch, symbol, cell, rows):
    """Re-setting a phase by an integer unimodular basis does not change its standard
    setting (Grosse-Kunstleve, Sauter & Adams 2004's Test 3, applied to the setting).
    On ``main`` both raised "no exact standard setting for a subgroup … this is a bug".

    The positive arm builds the probe in the group's own axes only, as before the
    fix, and checks that each fixture still raises there; if a spglib release
    stops doing so, pick a new fixture rather than deleting the arm."""
    from rietx.crystallography.representation import subgroups

    phase = _phase(symbol, cell, [("Fe", (0.1234, 0.2345, 0.3456))])
    want = S.standard_setting(phase)
    other = S.change_basis(phase, rows)

    got = S.standard_setting(other)
    assert got.symbol == want.symbol
    np.testing.assert_allclose(_six(got.phase), _six(want.phase), atol=1e-4)

    monkeypatch.setattr(subgroups, "_reduced_probe", lambda *a: None)
    with pytest.raises(RuntimeError, match="no exact standard setting for a subgroup"):
        S.standard_setting(other)


_RESET = re.compile(r"standard_setting\(change_basis\(phase, (\[\[.*?\]\])\)\)")


@pytest.mark.parametrize("symbol, cell, rows", [
    ("C 1 2/c 1", (7.0, 6.0, 5.0, 90.0, 135.5846914028418, 90.0),
     [[-17, 56, 153], [-14, 45, 123], [0, -3, -8]]),
    ("P m m m", (6.0, 5.999999999950467, 5.999999999900934, 90.0, 90.0, 90.0),
     [[-98, 336, 187], [-30, 103, 57], [39, -134, -74]]),
    ("I m m m", (5.0, 6.0, 5.999999999950467, 90.0, 90.0, 90.0),
     [[13, -37, -6], [45, -128, -21], [9, -24, -8]]),
], ids=["C2/c", "Pmmm", "Immm"])
def test_a_basis_too_oblique_for_the_setting_search_names_the_re_set(symbol, cell, rows):
    """Issue #2283: a re-set by elements up to 336 where the probe fails in the
    phase's axes and again on a reduced basis.  On ``main`` (macOS arm64) each raised
    "no exact standard setting for a subgroup: spglib's 'P -1' … this is a bug".
    The phase's own cell reduces correctly; the metric averaged over the group in
    these axes, written back as six numbers, has a volume of NaN.

    Now the call answers, or raises ``ValueError`` naming a re-set, and that re-set
    reaches the phase's standard setting.  Whether the probe fails depends on the
    platform's rounding, so the test accepts either outcome and never the bug."""
    phase = _phase(symbol, cell, [("Fe", (0.1234, 0.2345, 0.3456))])
    want = S.standard_setting(phase)
    other = S.change_basis(phase, rows)
    try:
        got = S.standard_setting(other)
    except ValueError as error:
        found = _RESET.search(str(error))
        assert found, str(error)
        got = S.standard_setting(S.change_basis(other, ast.literal_eval(found.group(1))))
    assert got.symbol == want.symbol
    np.testing.assert_allclose(_six(got.phase), _six(want.phase), atol=1e-4)


def test_both_probes_failing_is_a_value_error_naming_the_re_set(monkeypatch):
    """The refusal itself, on every platform: with spglib's answer planted as never
    exact, a re-set phase fails in its own axes and on the reduced basis, and the
    call raises ``ValueError`` naming the re-set, not "this is a bug".  The test
    above keeps a single failed probe (no reduced basis to try) a ``RuntimeError``."""
    from rietx.crystallography.representation import subgroups

    phase = _phase("C 1 2/m 1", (13.912, 2.858, 9.845, 90.0, 135.02, 90.0),
                   [("Fe", (0.1234, 0.2345, 0.3456))])
    other = S.change_basis(phase, [[1, 0, 0], [-2, 1, -2], [0, 2, -3]])

    def never(*args, **kwargs):
        raise subgroups._NoExactSetting("planted")

    monkeypatch.setattr(subgroups, "_exact_setting", never)
    with pytest.raises(ValueError, match="the search failed in float64") as raised:
        S.standard_setting(other)
    assert _RESET.search(str(raised.value)), str(raised.value)
    # the re-set comes off numbers that may be wrong with a finite volume, and
    # then answers a wrong cell, so the message never offers it as settled
    assert "Check the cell it returns against the phase's source" in str(raised.value)


@pytest.mark.parametrize("symbol, cell, rows", [
    ("P 1 21/c 1", (7.0, 6.0, 9.0, 90.0, 112.0, 90.0),
     [[-67, 4, 26], [253, -15, -98], [-681, 33, 251]]),
    ("P 63/m m c", (3.2, 3.2, 5.2, 90.0, 90.0, 120.0),
     [[-209, -79, 259], [738, 279, -914], [-53, -20, 66]]),
    ("F m -3 m", (4.05, 4.05, 4.05, 90.0, 90.0, 90.0),
     [[-1518, -169, -1088], [7, 2, 7], [342, 38, 245]]),
], ids=["P21/c", "P63/mmc", "Fm-3m"])
def test_a_metric_that_is_no_lattices_is_a_value_error_never_the_bug(symbol, cell, rows):
    """Issue #2283: re-sets whose metric, averaged over the group, has a negative
    eigenvalue (the first two, macOS arm64 and Linux x86-64) or an angle of
    exactly 0° (the third).  They raised "this is a bug" and gemmi's "Impossible
    angle".  Which happens is the platform's rounding, so the test accepts an
    answer or the refusal, and never a ``RuntimeError``."""
    phase = _phase(symbol, cell, [("Fe", (0.1234, 0.2345, 0.3456))])
    try:
        got = S.standard_setting(S.change_basis(phase, rows))
    except ValueError as error:
        assert str(error).startswith("standard_setting: "), str(error)
        assert _RESET.search(str(error)) or "no re-set can be read off it" in str(error)
        return
    assert got.symbol == S.standard_setting(phase).symbol


def test_a_cell_whose_angles_close_none_gives_that_reason():
    """The refusal passes on ``reduce_cell``'s reason, so angles that close no cell
    are not put down to obliquity alone."""
    phase = _phase("P 1", (5.0, 6.0, 7.0, 30.0, 30.0, 90.0), [("Fe", (0.1234, 0.2345, 0.3456))])
    with pytest.raises(ValueError, match="either the three angles close no cell") as raised:
        S.standard_setting(phase)
    text = str(raised.value)
    assert "cell (5, 6, 7, 30, 30, 90)" in text  # as written, never the metric's NaNs
    assert "reduce_cell=False" not in text  # that call fails on this cell


def test_a_metric_not_positive_definite_is_a_value_error_on_every_platform(monkeypatch):
    """The refusal of the test above, planted: the probe cannot be built in the
    phase's own axes and the reduced basis is those axes, so nothing is left to try."""
    from rietx.crystallography.representation import subgroups

    phase = _phase("C 1 2/m 1", (13.912, 2.858, 9.845, 90.0, 135.02, 90.0),
                   [("Fe", (0.1234, 0.2345, 0.3456))])
    other = S.change_basis(phase, [[1, 0, 0], [-2, 1, -2], [0, 2, -3]])

    def not_positive_definite(*args):
        raise np.linalg.LinAlgError("planted")

    monkeypatch.setattr(subgroups, "_probe", not_positive_definite)
    monkeypatch.setattr(subgroups, "_reduced_probe", lambda *a: None)
    with pytest.raises(ValueError, match="the search failed in float64"):
        S.standard_setting(other)


@pytest.mark.parametrize("rows", [
    [[11, 111, -83], [34, 263, -221], [-125, -763, 722]],
    [[81, -218, -30], [255, -693, -95], [-89, 240, 33]],
], ids=["rule 3 refuses", "answered"])
def test_a_triclinic_basis_too_oblique_for_rule_3_is_answered_or_refused(rows):
    """Issue #2283, rule 3(a)'s path: a P -1 phase re-set by elements in the hundreds,
    where the setting step passes and the Niggli reduction of the cell is what fails.
    On ``main`` the first re-set answered a = 3.041, b = 10.231, c = 13.027 Å (x86-64)
    against 3.000, 10.061, 12.867 Å with nothing said, and came back unreduced, 1640,
    9854 and 9399 Å, on macOS arm64; then it raised ``reduce_cell``'s own message,
    which names neither ``standard_setting`` nor a fix.

    Now the call answers the phase's standard setting, or raises ``ValueError`` from
    ``standard_setting`` naming a fix that works: the re-set to make first, or, where
    the phase's own six numbers no longer fix a lattice either, keeping its axes with
    ``reduce_cell=False``.  Which happens depends on the platform's rounding (the
    first re-set's cell has a volume of exactly 0 on Linux and Windows x86-64)."""
    phase = _phase("P -1", (3.0, 11.0, 14.1972, 65.0, 65.0, 65.0),
                   [("Fe", (0.1234, 0.2345, 0.3456))])
    want = S.standard_setting(phase)
    other = S.change_basis(phase, rows)
    try:
        got = S.standard_setting(other)
    except ValueError as error:
        text = str(error)
        assert text.startswith("standard_setting: rule 3 cannot reduce the cell of 'P -1'"), text
        assert "standard_setting(phase, reduce_cell=False)" in text, text
        kept = S.standard_setting(other, reduce_cell=False)
        assert kept.symbol == want.symbol
        assert _six(kept.phase) == _six(other)
        found = _RESET.search(text)
        if found is None:
            assert "no re-set can be read off it" in text, text
            return
        got = S.standard_setting(S.change_basis(other, ast.literal_eval(found.group(1))))
    assert got.symbol == want.symbol
    # the re-set cell's own six numbers carry its basis's rounding: the second
    # re-set comes back 1.5e-6 off (γ 97.71839° against 97.71854°); main's
    # wrong answer was 1.4e-2 off in a on x86-64
    np.testing.assert_allclose(_six(got.phase), _six(want.phase), rtol=1e-5)
