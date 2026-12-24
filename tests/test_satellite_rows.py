"""Satellites as (h k l m) rows (WP-1993, N-W3b).

``satellite_rows`` gives the satellites of a phase as integer (h k l m) rows
with their multiplicities, what a superspace group allows at each, and the
rows of one Q merged at a commensurate q.  Each test is one arm that could
fail, and each was run against a planted fault (the WP's handover entry
lists them):

* **the WP-1326 rows are today's, bit for bit**: every rational k those
  fixtures use, on a three-dimensional group at ``harmonics=(1,)``, returns
  ``satellite_reflections``'s parents, orders, multiplicities and d, and the
  orbit engine reproduces the multiplicities and d by its own route;
* **three published reflection conditions, derived from the operators**: de
  Wolff, Janssen & Janner (1981), *Acta Cryst.* A**37**, 625, Table 3
  (p. 634) and eqs (5.13)-(5.14) (p. 635);
* **NbTe₄ against an independent enumeration**: row counts, multiplicities
  and d to m = ±2 from a brute force that shares no code with the call;
* **the 1326 negative control still fails**;
* **the commensurate merge**: a ``Fraction`` λ folds the rows of one Q into
  one row with its members; a float at the same value does not.

Everything is synthetic; nothing here reads a vendored pattern.
"""

from __future__ import annotations

import inspect
import math
from fractions import Fraction

import gemmi
import numpy as np
import pytest

from rietx.crystallography.satellites import (
    SatelliteRows,
    _engine_rows,
    _laue_images,
    _parent_grid,
    _resolve,
    reciprocal_lattice_mask,
    satellite_d_spacings,
    satellite_positions,
    satellite_reflections,
    satellite_rows,
    superspace_allowed,
)
from rietx.crystallography.superspace import (
    SuperspaceGroup,
    equivalent,
    generate,
    symbol,
)
from rietx.crystallography.symmetry import _D_TIE_REL
from tests.test_satellite_positions import (
    CU_KA1,
    GAMMA,
    LAMBDA,
    NBTE4,
    NBTE4_Q,
    RATIONAL_CASES,
    WINDOW,
    _metric_star,
    _on_axis,
)

# ================================================ the WP-1326 fixtures, rows

#: rows of the 132 cases whose parent ``satellite_reflections`` names outside
#: the reciprocal lattice (18 cases, all on centred lattices), of 41 678.
#: ``R -3 c:H`` at (⅓, ⅓, ½), 31 rows and none of these, left the set with
#: WP-2221: an R lattice has no H point
RESPELLED_ROWS = 1061


def test_every_wp1326_fixture_gives_todays_rows_and_positions_bit_for_bit():
    """On a three-dimensional group, at a ``Fraction`` λ and ``harmonics=(1,)``,
    the rows are ``satellite_reflections``'s: the same multiplicities and d,
    bit for bit and in the same order, the d column ``satellite_d_spacings``'s,
    and the same parent and order on every row whose parent is a
    reciprocal-lattice vector.  On a centred lattice ``satellite_reflections``
    can name a parent outside the lattice (it writes Q = H − k as
    (H − 2k, +1) whenever 2k is integral); those rows, counted here, come
    back as the index on the lattice, at the same Q exactly."""
    assert len(RATIONAL_CASES) == 132, len(RATIONAL_CASES)
    respelled_cases = respelled_rows = 0
    for i, (sym, cell, lam, (lo, hi), kk) in enumerate(RATIONAL_CASES):
        line, values = _on_axis(kk, i % 3)
        rows = satellite_rows(sym, cell, lam, (lo, hi), line, values)
        want = satellite_reflections(sym, cell, lam, hi, kk, lo)
        assert len(want) > 0, (sym, kk)
        assert rows.symmetry == "laue" and rows.kind is None
        assert np.array_equal(rows.multiplicity, want.multiplicity), (sym, kk)
        assert rows.d.tobytes() == want.d.tobytes(), (sym, kk)
        pos = satellite_d_spacings(sym, cell, lam, hi, [kk], lo)[0]
        assert rows.d.tobytes() == pos.tobytes(), (sym, kk)
        np.testing.assert_allclose(rows.index, want.index, rtol=0, atol=1e-12)
        on = reciprocal_lattice_mask(sym, want.hkl)
        assert np.array_equal(rows.hklm[on, :3], want.hkl[on]), (sym, kk)
        assert np.array_equal(rows.hklm[on, 3], want.satellite_order[on]), (sym, kk)
        assert reciprocal_lattice_mask(sym, rows.hklm[:, :3]).all(), (sym, kk)
        for row, h, m in zip(rows.hklm[~on], want.hkl[~on], want.satellite_order[~on]):
            mine = [Fraction(int(a)) + int(row[3]) * c for a, c in zip(row[:3], kk)]
            theirs = [Fraction(int(a)) + int(m) * c for a, c in zip(h, kk)]
            assert mine == theirs and int(row[3]) == -int(m), (sym, kk)
        for row, mem in zip(rows.hklm, rows.members):
            assert mem[0].tolist() == row.tolist()
            assert reciprocal_lattice_mask(sym, mem[:, :3]).all()
        respelled_cases += bool((~on).any())
        respelled_rows += int((~on).sum())
    assert (respelled_cases, respelled_rows) == (18, RESPELLED_ROWS)


def test_the_orbit_engine_reproduces_the_wp1326_multiplicities_and_d():
    """The engine every other case runs through, fed the same exact k with
    no free part, gives each fixture's d bit for bit and its multiplicities,
    and names each row by an index on the same Q.  That is what verifies the
    engine's orbit count; the test above verifies the delegation."""
    for sym, cell, lam, (lo, hi), kk in RATIONAL_CASES:
        sg = _resolve(sym)
        want = satellite_reflections(sym, cell, lam, hi, kk, lo)
        hklm, mult, d, members = _engine_rows(
            _laue_images(sg), cell, _parent_grid(sg, cell, lam, hi), kk, (), (),
            (1, -1), lam, hi, lo, None, lambda h, sg=sg: reciprocal_lattice_mask(sg, h))
        sort = np.argsort(-d, kind="stable")
        assert np.sort(d)[::-1].tobytes() == np.sort(want.d)[::-1].tobytes(), (sym, kk)
        got = sorted(zip(d.tolist(), mult.tolist()))
        assert got == sorted(zip(want.d.tolist(), want.multiplicity.tolist())), (sym, kk)
        k = np.array([float(c) for c in kk])
        mine = {(round(float(x), 9), tuple(np.round(r[:3] + r[3] * k, 9)))
                for x, r in zip(d[sort], hklm[sort])}
        theirs = {(round(float(x), 9), tuple(np.round(q, 9)))
                  for x, q in zip(want.d, want.index)}
        assert mine == theirs, (sym, kk)
        # every parent the engine names is a reciprocal-lattice vector
        assert reciprocal_lattice_mask(sg, hklm[:, :3]).all(), (sym, kk)
        for mem in members:
            q = {tuple(Fraction(int(h)) + int(r[3]) * c for h, c in zip(r[:3], kk))
                 for r in mem}
            assert len(q) == 1


# =================================== de Wolff, Janssen & Janner's conditions

_GRID = np.array([(h, k, ell, m) for h in range(-4, 5) for k in range(-4, 5)
                  for ell in range(-4, 5) for m in (-3, -2, -1, 1, 2, 3)],
                 dtype=np.int64)


def _c_over_s(g):
    """(c/s), Table 3 p. 634, rows 0KLm: L + m = 2n."""
    h, k, ell, m = g.T
    return k == 0, (ell + m) % 2 == 0


def _six3_over_h(g):
    """(6₃/h), Table 3 p. 634, rows 00Lm: 3L + m = 6n."""
    h, k, ell, m = g.T
    return (h == 0) & (k == 0), (3 * ell + m) % 6 == 0


def _b_over_q(g):
    """The element (5.13) of W^{P4bm}_{qq1̄}, p. 635: H + K + m = 4n on the
    rows with H = K (5.14), in the indices of Bravais class 20,
    H = h + k + m and K = k − h (Table 1, p. 629)."""
    h, k, ell, m = g.T
    big_h, big_k = h + k + m, k - h
    return big_h == big_k, (big_h + big_k + m) % 4 == 0


def _same(g):
    return g


def _minus_q_plus_c(g):
    """Indices on q′ = −q + c* read on q: l + m·γ = l′ + m′·(1 − γ) with
    m′ = −m, so (l, m) = (l′ + m′, −m′)."""
    h, k, ell, m = g.T
    return np.column_stack([h, k, ell + m, -m])


#: (the published element as one operation, its q, the catalogued group that
#: holds it and how that group's indices read in the published setting, the
#: published condition)
DE_WOLFF = [
    # a c glide normal to b with τ = ½
    ("x1,-x2,x3+1/2,x4+1/2", "(0,0,γ)", ("P c c 2", "Pcc2(0,0,γ)0ss", _same),
     _c_over_s),
    # a 6₃ screw with τ = 1/6; the catalogue holds it on q′ = −q + c*, τ = 1/3
    ("x1-x2,x1,x3+1/2,x4+1/6", "(0,0,γ)",
     ("P 63", "P6_3(0,0,γ)t", _minus_q_plus_c), _six3_over_h),
    # (5.13): R = m_x, s = ½b, τ = ¼, so δ = τ + q_r·s = ½ and M = (−1, 0, 0)
    ("-x1,x2+1/2,x3,-x1+x4+1/2", "(1/2,1/2,γ)",
     ("P 4 b m", "P4bm(1/2,1/2,γ)qq0", _same), _b_over_q),
]


@pytest.mark.parametrize("element, q, catalogued, published", DE_WOLFF,
                         ids=["c/s", "6_3/h", "P4bm b/q"])
def test_a_published_reflection_condition_is_derived_from_the_operators(
        element, q, catalogued, published):
    """The group generated by the published element allows a scalar density
    on exactly the rows the paper's condition allows: the condition on the
    rows the element leaves in place, and nothing elsewhere."""
    group = SuperspaceGroup.from_operations(q, [element])
    nuclear, _, _ = superspace_allowed(group, _GRID)
    invariant, condition = published(_GRID)
    assert invariant.sum() > 50 and 0 < (invariant & ~condition).sum()
    assert np.array_equal(nuclear[invariant], condition[invariant])
    assert nuclear[~invariant].all()
    # the catalogued group that holds the element forbids every row the
    # condition forbids, its indices read in the published setting
    basic, name, to_published = catalogued
    held = {symbol(g): g for g in generate(basic, q)}[name]
    nuclear_held, _, _ = superspace_allowed(held, _GRID)
    invariant, condition = published(to_published(_GRID))
    assert (invariant & ~condition).sum() > 0
    assert not nuclear_held[invariant & ~condition].any()


def test_the_six3_element_is_the_catalogued_group_in_another_setting():
    """(6₃/h) and the catalogue's ``P6_3(0,0,γ)t`` are one group, τ = 1/6
    becoming 1/3 on q′ = −q + c* (q is defined up to its sign and a
    reciprocal-lattice vector: de Wolff et al. 1981, p. 630), so the
    condition above is a condition of that group."""
    lit = SuperspaceGroup.from_operations("(0,0,γ)", ["x1-x2,x1,x3+1/2,x4+1/6"])
    held = {symbol(g): g for g in generate("P 63", "(0,0,γ)")}
    assert equivalent(lit, held["P6_3(0,0,γ)t"])
    assert not equivalent(lit, held["P6_3(0,0,γ)0"])


def test_the_conditions_reach_the_rows_of_a_pattern():
    """Through ``satellite_rows``: on P4bm(½,½,γ)qq0 every row the element
    (5.13) leaves in place carries the published answer in its fields, rows
    are kept whether allowed or not, and both kinds occur."""
    group = {symbol(g): g for g in generate("P 4 b m", "(1/2,1/2,γ)")}[
        "P4bm(1/2,1/2,γ)qq0"]
    rows = satellite_rows(group, (6.0, 6.0, 5.0, 90, 90, 90), CU_KA1, (5.0, 90.0),
                          lambdas=0.37, harmonics=(1, 2))
    assert rows.symmetry == "superspace" and len(rows) > 100
    invariant, condition = _b_over_q(rows.hklm)
    assert invariant.sum() > 5 and (invariant & ~condition).sum() > 0
    assert not rows.nuclear_allowed[invariant & ~condition].any()
    assert set(rows.kind) <= {"nuclear", "magnetic", "mixed", "absent"}
    assert (rows.kind == "mixed").any() and (~rows.nuclear_allowed).any()


# ============================== what the operators allow, checked numerically


def _allowed_by_projector(group, cell, hklm):
    """The three answers of ``superspace_allowed`` by another route.

    The stabiliser is found with ``Fraction`` arithmetic one operation at a
    time, and the allowed subspace of an axial vector is the range of the
    float projector (1/|S|)·Σ θ·det(R)·e^{2πiφ}·R in Cartesian axes; its part
    perpendicular to Q is cut with the metric.  ``superspace_allowed`` uses
    neither a projector nor a metric.
    """
    a, b, c, al, be, ga = cell
    ca, cb, cg = (math.cos(math.radians(x)) for x in (al, be, ga))
    sg_ = math.sin(math.radians(ga))
    # columns are the cell vectors in Cartesian axes
    basis = np.array([[a, b * cg, c * cb],
                      [0, b * sg_, c * (ca - cb * cg) / sg_],
                      [0, 0, 0]], dtype=float)
    basis[2, 2] = math.sqrt(c * c - basis[0, 2] ** 2 - basis[1, 2] ** 2)
    inv = np.linalg.inv(basis)
    qv = np.array([float(x) for x in group.q.rational]) + 0.2917 * np.array(
        group.q.free[0], dtype=float)
    out = []
    for h, k, ell, m in hklm:
        hv = (h, k, ell)
        fixed = []
        for op in group.all_operations():
            r = op.rotation
            image = tuple(sum(hv[j] * r[j][i] for j in range(3)) + m * op.m[i]
                          for i in range(3))
            if image == hv and op.epsilon * m == m:
                phi = sum(Fraction(hv[i]) * op.translation[i] for i in range(3)) \
                    + m * op.delta
                fixed.append((op, phi))
        nuclear = all(phi.denominator == 1 for _, phi in fixed)
        proj = np.zeros((3, 3), dtype=complex)
        for op, phi in fixed:
            rc = basis @ np.array(op.rotation, dtype=float) @ inv
            proj += op.theta * op.determinant * np.exp(2j * np.pi * float(phi)) * rc
        proj /= len(fixed)
        qc = inv.T @ (np.array(hv, dtype=float) + m * qv)
        qc /= np.linalg.norm(qc)
        perp = (np.eye(3) - np.outer(qc, qc)) @ proj
        out.append((nuclear, np.linalg.matrix_rank(proj, tol=1e-9) > 0,
                    np.linalg.matrix_rank(perp, tol=1e-9) > 0))
    return np.array(out, dtype=bool)


@pytest.mark.parametrize("basic, q, cell", [
    ("P 4/m c c", "(1/2,1/2,γ)", (4.499, 4.499, 6.837, 90, 90, 90)),
    ("P 4 b m", "(1/2,1/2,γ)", (6.0, 6.0, 5.0, 90, 90, 90)),
    ("P 63", "(0,0,γ)", (5.0, 5.0, 7.0, 90, 90, 120)),
    ("P c c 2", "(0,0,γ)", (4.0, 5.0, 6.0, 90, 90, 90)),
    ("C 2/m", "(α,0,γ)", (5.0, 6.0, 7.0, 90, 98, 90)),
])
def test_what_the_operators_allow_matches_a_numerical_projector(basic, q, cell):
    """Nuclear, magnetic and perpendicular-magnetic answers against the
    projector above, on every catalogued group of the family and on each
    with {1′|000½} added, over a block of rows that includes the special
    ones (axes and planes)."""
    block = np.array([(h, k, ell, m) for h in range(-2, 3) for k in range(-2, 3)
                      for ell in range(-2, 3) for m in (-2, -1, 1, 2)],
                     dtype=np.int64)
    seen = set()
    for group in generate(basic, q):
        for g in (group, group.with_time_reversal_shift()):
            got = np.column_stack(superspace_allowed(g, block))
            assert np.array_equal(got, _allowed_by_projector(g, cell, block)), \
                (symbol(group), g.is_magnetic)
            seen |= {tuple(r) for r in got.tolist()}
    # the block is not one-sided: allowed and forbidden rows both occur
    assert len({r[0] for r in seen}) == 2 and len({r[1] for r in seen}) == 2


def test_time_reversal_with_a_half_shift_sorts_the_orders_by_parity():
    """With {1′|000½} the odd orders are magnetic and the even ones nuclear
    (Perez-Mato, Ribeiro, Petříček & Aroyo (2012), *J. Phys.: Condens.
    Matter* **24**, 163201, p. 17), which is where the label comes from."""
    group = generate("P 4/m c c", "(1/2,1/2,γ)")[0].with_time_reversal_shift()
    rows = satellite_rows(group, NBTE4[1], CU_KA1, (5.0, 80.0), lambdas=GAMMA,
                          harmonics=(1, 2, 3))
    odd = rows.hklm[:, 3] % 2 == 1
    assert odd.any() and (~odd).any()
    assert not rows.nuclear_allowed[odd].any()
    assert not rows.magnetic_allowed[~odd].any()
    assert set(rows.kind[odd]) <= {"magnetic", "absent"}
    assert set(rows.kind[~odd]) <= {"nuclear", "absent"}
    assert (rows.kind == "magnetic").any() and (rows.kind == "nuclear").any()


def test_a_moment_along_q_is_allowed_but_scatters_nothing():
    """On a fourfold axis an axial vector may only lie along the axis, which
    is along Q: allowed as a vector, and its perpendicular part is not."""
    group = generate("P 4", "(0,0,γ)")[0]
    nuclear, magnetic, perp = superspace_allowed(group, [(0, 0, 1, 1), (1, 0, 1, 1)])
    assert nuclear.tolist() == [True, True]
    assert magnetic.tolist() == [True, True]
    assert perp.tolist() == [False, True]


# ============================================= NbTe₄ against a brute force


def _nbte4_rows_by_hand(gamma: float, orders):
    """{orbit key: (d, the set of distinct Q in range)} for H + m·(½, ½, γ).

    Every integer (h, k, l) and every order, one at a time; d from G*; the
    orbit under 4/mmm read off the indices (it permutes and negates Q_x and
    Q_y and negates Q_z); a Q is identified by (2h + m, 2k + m, l, m), which
    is exact at any γ.  The multiplicity of an orbit is the number of its
    members found, so nothing here uses a group order or an operation list.
    """
    gstar = _metric_star(NBTE4[1])
    d_min = 0.999 * CU_KA1 / (2 * math.sin(math.radians(WINDOW[1] / 2)))
    d_max = 1.001 * CU_KA1 / (2 * math.sin(math.radians(WINDOW[0] / 2)))
    out: dict = {}
    for h in range(-12, 13):
        for k in range(-12, 13):
            for ell in range(-18, 19):
                for m in orders:
                    qv = np.array([h + m / 2, k + m / 2, ell + m * gamma])
                    d = 1.0 / math.sqrt(qv @ gstar @ qv)
                    if not d_min <= d <= d_max:
                        continue
                    key = (tuple(sorted((abs(2 * h + m), abs(2 * k + m)))),
                           max((ell, m), (-ell, -m)))
                    out.setdefault(key, (d, set()))[1].add((2 * h + m, 2 * k + m, ell, m))
    return out


def _nbte4_key(row):
    h, k, ell, m = (int(x) for x in row)
    return (tuple(sorted((abs(2 * h + m), abs(2 * k + m)))), max((ell, m), (-ell, -m)))


@pytest.mark.parametrize("entry", ["laue", "superspace"])
@pytest.mark.parametrize("harmonics, n_rows, n_q", [((1,), 156, 2080),
                                                    ((1, 2), 356, 4230)])
def test_nbte4_rows_and_multiplicities_match_an_independent_enumeration(
        entry, harmonics, n_rows, n_q):
    """NbTe₄, P4/mcc(½,½,γ), γ = 0.691 (Dušek et al. 2001, pp. 402-403), Cu
    Kα₁, 5-140°: every row's index lies in the orbit the brute force finds,
    with that orbit's size and d, and no orbit is missing or repeated.  The
    two entries agree because every operation of P4/mcc keeps the line."""
    if entry == "laue":
        rows = satellite_rows(*NBTE4, CU_KA1, WINDOW, NBTE4_Q, GAMMA,
                              harmonics=harmonics)
    else:
        (group,) = generate(NBTE4[0], NBTE4_Q)
        rows = satellite_rows(group, NBTE4[1], CU_KA1, WINDOW, lambdas=GAMMA,
                              harmonics=harmonics)
    orders = [s * h for h in harmonics for s in (1, -1)]
    ref = _nbte4_rows_by_hand(GAMMA, orders)
    assert len(rows) == len(ref) == n_rows
    keys = [_nbte4_key(r) for r in rows.hklm]
    assert len(set(keys)) == len(keys) and set(keys) == set(ref)
    for key, mult, d, mem in zip(keys, rows.multiplicity, rows.d, rows.members):
        assert mult == len(ref[key][1]), key
        assert d == pytest.approx(ref[key][0], rel=1e-12), key
        assert len(mem) == 1
    assert int(rows.multiplicity.sum()) == sum(len(v[1]) for v in ref.values()) == n_q
    # descending under the reflection list's own rule: d within _D_TIE_REL are
    # one tie, kept in input order, since their last bit is the platform's
    assert np.all(np.diff(rows.d) <= _D_TIE_REL * rows.d[1:])
    pos = satellite_positions(*NBTE4, CU_KA1, WINDOW, NBTE4_Q, GAMMA,
                              harmonics=harmonics)
    assert rows.d.tobytes() == pos.tobytes()


@pytest.mark.parametrize("basic, q, lambdas, cell", [
    ("P 63", "(0,0,γ)", (0.31,), (5.0, 5.0, 7.0, 90, 90, 120)),
    ("P -3", "(0,0,γ)", (0.31,), (5.0, 5.0, 6.0, 90, 90, 120)),
    ("P 1 21/c 1", "(α,0,γ)", (0.23, 0.41), (5.0, 6.0, 7.0, 90, 95, 90)),
])
def test_a_superspace_groups_rows_sit_on_the_positions(basic, q, lambdas, cell):
    """Where every operation of the basic group keeps the line, the rows of
    each catalogued superspace group have ``satellite_positions``'s d, bit
    for bit, on cells where R and Rᵀ are different sets."""
    pos = satellite_positions(basic, cell, LAMBDA, (5.0, 100.0), q, lambdas,
                              harmonics=(1, 2))
    assert len(pos) > 30
    for group in generate(basic, q):
        rows = satellite_rows(group, cell, LAMBDA, (5.0, 100.0), lambdas=lambdas,
                              harmonics=(1, 2))
        assert rows.d.tobytes() == pos.tobytes(), symbol(group)
        laue = satellite_rows(basic, cell, LAMBDA, (5.0, 100.0), q, lambdas,
                              harmonics=(1, 2))
        assert np.array_equal(rows.multiplicity, laue.multiplicity)
        assert np.array_equal(rows.hklm, laue.hklm)


def test_a_centring_with_an_internal_part_is_a_condition_on_m():
    """A superspace centring (½, ½, 0, ½) keeps the rows with h + k + m even
    (de Wolff et al. 1981, § 5, pp. 630-635), so odd orders sit on parents a
    C lattice forbids; none of the others is a row at all."""
    group = SuperspaceGroup.from_operations(
        "(0,0,γ)", ["x1+1/2,x2+1/2,x3,x4+1/2", "-x1,-x2,x3,x4"])
    rows = satellite_rows(group, (5.0, 6.0, 7.0, 90, 90, 90), LAMBDA, (5.0, 100.0),
                          lambdas=0.29, harmonics=(1, 2))
    h, k, _, m = rows.hklm.T
    assert np.all((h + k + m) % 2 == 0)
    assert ((h + k) % 2 == 1).any() and ((h + k) % 2 == 0).any()


# ====================================================== negative controls


def test_the_1326_control_still_fails_and_no_row_is_dropped_for_a_glide():
    """The planted error (glide and screw absences applied to satellites)
    still loses satellites on P b c a at k = (0, 0, ½), 41 against 51, as it
    does on main; the rows are the 51 and the call has no such switch."""
    cell = (5.0, 6.0, 7.0, 90.0, 90.0, 90.0)
    args = ("P b c a", cell, LAMBDA, 110.0, (0, 0, "1/2"))
    naive = satellite_reflections(*args, apply_structure_absences=True)
    correct = satellite_reflections(*args)
    assert (len(naive), len(correct)) == (41, 51)
    rows = satellite_rows("P b c a", cell, LAMBDA, (0.0, 110.0), "(0,0,γ)",
                          Fraction(1, 2))
    assert len(rows) == 51
    assert "absence" not in " ".join(inspect.signature(satellite_rows).parameters)


def test_a_glide_of_the_basic_group_is_not_a_condition_on_a_satellite():
    """NbTe₄ in its superspace group: rows whose parent H the c glides of
    P4/mcc forbid are among the rows, and the operators allow a density on
    some of them, so a generator that dropped them would lose reflections."""
    (group,) = generate(NBTE4[0], NBTE4_Q)
    rows = satellite_rows(group, NBTE4[1], CU_KA1, WINDOW, lambdas=GAMMA,
                          harmonics=(1, 2))
    ops = gemmi.SpaceGroup(NBTE4[0]).operations()
    parent_absent = np.array([ops.is_systematically_absent([int(x) for x in r[:3]])
                              for r in rows.hklm])
    assert parent_absent.sum() > 20
    assert (parent_absent & rows.nuclear_allowed).sum() > 10
    # and the superspace conditions are not the basic group's: some rows on
    # allowed parents are forbidden
    assert (~parent_absent & ~rows.nuclear_allowed).sum() > 0


# ================================================== the commensurate merge

PMMM = ("P m m m", (4.0, 5.0, 6.0, 90, 90, 90))


def test_a_fraction_merges_the_rows_of_one_q_and_a_float_does_not():
    """P m m m, q = (0, 0, γ) at γ = ½, m = ±1.  (h, k, l, 1) and
    (h, k, l + 1, −1) are one Q.  A float 0.5 is read as generic and keeps
    them apart, 64 rows; ``Fraction(1, 2)`` returns 32, each with exactly
    those two members.  The count is proved three ways: the two results
    have the same d values; every Q of the merged rows is counted twice in
    the unmerged ones; and the 32 are ``satellite_reflections``'s."""
    apart = satellite_rows(*PMMM, LAMBDA, (0.0, 110.0), "(0,0,γ)", 0.5)
    merged = satellite_rows(*PMMM, LAMBDA, (0.0, 110.0), "(0,0,γ)", Fraction(1, 2))
    assert (len(apart), len(merged)) == (64, 32)
    assert all(len(m) == 1 for m in apart.members)
    for row, mem in zip(merged.hklm, merged.members):
        h, k, ell, m = (int(x) for x in row)
        assert mem.tolist() == [[h, k, ell, m], [h, k, ell + m, -m]]
    assert np.array_equal(np.unique(apart.d), np.unique(merged.d))
    assert int(apart.multiplicity.sum()) == 2 * int(merged.multiplicity.sum()) == 336
    assert len(merged) == len(satellite_reflections(*PMMM, LAMBDA, 110.0, (0, 0, "1/2")))


def test_a_second_order_on_a_main_reflection_names_it_as_a_member():
    """The same line to m = ±2: an even order at γ = ½ sits on a lattice
    point, so its row lists (h, k, l, 2), (h, k, l + 2, −2) and the main
    reflection (h, k, l + 1, 0).  The row count is the 32 above plus one per
    orbit of lattice points in range, counted here from the integer grid."""
    rows = satellite_rows(*PMMM, LAMBDA, (0.0, 110.0), "(0,0,γ)", Fraction(1, 2),
                          harmonics=(1, 2))
    gstar = _metric_star(PMMM[1])
    d_min = 0.999 * LAMBDA / (2 * math.sin(math.radians(55.0)))
    lattice = {tuple(sorted((abs(h), )) + [abs(k), abs(ell)])
               for h in range(-6, 7) for k in range(-6, 7) for ell in range(-8, 9)
               if (h, k, ell) != (0, 0, 0)
               and 1.0 / math.sqrt(np.array([h, k, ell]) @ gstar @ np.array([h, k, ell]))
               >= d_min}
    assert len(rows) == 32 + len(lattice)
    sizes = sorted({len(m) for m in rows.members})
    assert sizes == [2, 3]
    for row, mem in zip(rows.hklm, rows.members):
        h, k, ell, m = (int(x) for x in row)
        if abs(m) == 2:
            assert mem.tolist() == [[h, k, ell, m], [h, k, ell + m, -m],
                                    [h, k, ell + m // 2, 0]]
        # every member is the same Q, exactly
        assert len({(a, b, Fraction(c) + Fraction(mm, 2)) for a, b, c, mm in mem.tolist()}) == 1


def test_the_merge_is_the_same_under_a_superspace_group_and_carries_the_labels():
    """Pmmm(0,0,γ) at γ = ½ gives the same 32 rows and members; a merged
    row's fields are the OR of its members', checked member by member."""
    plain = satellite_rows(*PMMM, LAMBDA, (0.0, 110.0), "(0,0,γ)", Fraction(1, 2),
                           harmonics=(1, 2))
    for group in generate(PMMM[0], "(0,0,γ)"):
        rows = satellite_rows(group, PMMM[1], LAMBDA, (0.0, 110.0),
                              lambdas=Fraction(1, 2), harmonics=(1, 2))
        assert np.array_equal(rows.hklm, plain.hklm)
        assert np.array_equal(rows.multiplicity, plain.multiplicity)
        assert [m.tolist() for m in rows.members] == [m.tolist() for m in plain.members]
        # first order alone, which on this entry is the engine's own merge:
        # the 32 rows of the three-dimensional entry, two members each
        first = satellite_rows(group, PMMM[1], LAMBDA, (0.0, 110.0),
                               lambdas=Fraction(1, 2))
        apart = satellite_rows(group, PMMM[1], LAMBDA, (0.0, 110.0), lambdas=0.5)
        assert (len(first), len(apart)) == (32, 64)
        assert all(m[:, 3].tolist() == [1, -1] for m in first.members)
        assert int(apart.multiplicity.sum()) == 2 * int(first.multiplicity.sum())
        for i, mem in enumerate(rows.members):
            each = superspace_allowed(group, mem)
            assert rows.nuclear_allowed[i] == each[0].any()
            assert rows.magnetic_allowed[i] == each[1].any()
            assert rows.magnetic_perpendicular_allowed[i] == each[2].any()


# ============================================================ the refusals


def test_a_three_dimensional_group_needs_its_line_and_a_superspace_group_has_one():
    (group,) = generate(NBTE4[0], NBTE4_Q)
    with pytest.raises(ValueError, match="satellite_rows: q=None"):
        satellite_rows(*NBTE4, CU_KA1, WINDOW, lambdas=GAMMA)
    with pytest.raises(ValueError, match="carries its own q"):
        satellite_rows(group, NBTE4[1], CU_KA1, WINDOW, "(0,0,γ)", GAMMA)
    same = satellite_rows(group, NBTE4[1], CU_KA1, WINDOW, NBTE4_Q, GAMMA)
    assert isinstance(same, SatelliteRows) and len(same) == 156


def test_the_refusals_name_this_call():
    with pytest.raises(ValueError, match=r"^satellite_rows: .*lambdas=None"):
        satellite_rows(*NBTE4, CU_KA1, WINDOW, NBTE4_Q)
    with pytest.raises(ValueError, match=r"^satellite_rows: harmonics"):
        satellite_rows(*NBTE4, CU_KA1, WINDOW, NBTE4_Q, GAMMA, harmonics=(0,))
    with pytest.raises(TypeError, match=r"^satellite_rows: q must be"):
        satellite_rows(*NBTE4, CU_KA1, WINDOW, (0.5, 0.5, 0.691), GAMMA)
    with pytest.raises(ValueError, match=r"^satellite_rows: two_theta_range"):
        satellite_rows(*NBTE4, CU_KA1, (140.0, 5.0), NBTE4_Q, GAMMA)


def _chain(exc):
    """``exc`` and every exception behind it, by ``__cause__`` and ``__context__``
    both (a traceback hides a suppressed context; this does not)."""
    out, todo = [], [exc]
    while todo:
        e = todo.pop()
        if e is not None and all(e is not o for o in out):
            out.append(e)
            todo += [e.__cause__, e.__context__]
    return out


@pytest.mark.parametrize("args, kwargs, kind", [
    ((NBTE4_Q,), {}, ValueError),                                  # lambdas=None
    ((NBTE4_Q, GAMMA), {"harmonics": (0,)}, ValueError),
    (((0.5, 0.5, 0.691), GAMMA), {}, TypeError),                   # a bare vector
    (("(1/2,1/2)", GAMMA), {}, ValueError),                        # a q text that does not parse
    ((NBTE4_Q, (GAMMA, 0.3)), {}, ValueError),                     # the count
    ((NBTE4_Q, "0.691"), {}, TypeError),                           # not a number
])
def test_a_refusal_is_raised_once_and_keeps_its_cause(args, kwargs, kind):
    """``_as_named`` re-raised each shared refusal with the caller's name
    ``from exc.__cause__``, dropping the original exception from the chain
    and leaving a refusal that names ``satellite_positions`` behind it
    (#2300's review, follow-up 1).  The readers now take the caller's name,
    so the refusal is raised once, by the reader, and nothing in its chain
    names another call; a cause of its own (the parser's error for a q text)
    is still its ``__cause__``."""
    with pytest.raises(kind) as info:
        satellite_rows(*NBTE4, CU_KA1, WINDOW, *args, **kwargs)
    exc = info.value
    assert str(exc).startswith("satellite_rows: ")
    assert [e for e in _chain(exc) if "satellite_positions" in str(e)] == []
    if args[0] == "(1/2,1/2)":
        assert isinstance(exc.__cause__, ValueError)
        assert "three components" in str(exc.__cause__)
        assert exc.__context__ is exc.__cause__
    else:
        assert exc.__cause__ is None and exc.__context__ is None


@pytest.mark.parametrize("call", ["satellite_positions", "satellite_rows"])
def test_a_free_direction_too_long_to_code_is_refused_naming_the_call(call):
    from rietx.crystallography import satellites
    from rietx.crystallography.superspace import ModulationVector

    line = ModulationVector(rational=(Fraction(0),) * 3, free=((3000001, 1, 0),))
    with pytest.raises(ValueError, match=rf"^{call}: the free directions .* too long to code"):
        getattr(satellites, call)("P m m m", (5.0, 6.0, 7.0, 90, 90, 90), 2.4067,
                                  (5.0, 30.0), line, 1.234e-7)


def test_two_lambdas_as_a_set_on_a_one_parameter_line_are_refused_for_the_count():
    """As on ``satellite_positions``: the count is named first, not the set's
    order, and following its advice succeeds."""
    with pytest.raises(ValueError, match=(
            r"^satellite_rows: q=\(1/2,1/2,γ\) has 1 free parameter\(s\), and "
            r"lambdas gives 2 value\(s\)")) as first:
        satellite_rows(*NBTE4, CU_KA1, WINDOW, NBTE4_Q, {GAMMA, 0.3})
    assert "no order" not in str(first.value)
    assert len(satellite_rows(*NBTE4, CU_KA1, WINDOW, NBTE4_Q, (GAMMA,))) > 0


def test_q_in_the_reciprocal_lattice_is_refused_on_both_entries():
    (group,) = generate("P m m m", "(0,0,γ)")[:1]
    with pytest.raises(ValueError, match="reciprocal-lattice"):
        satellite_rows(*PMMM, LAMBDA, (0.0, 110.0), "(0,0,γ)", Fraction(1))
    with pytest.raises(ValueError, match="q = 0"):
        satellite_rows(group, PMMM[1], LAMBDA, (0.0, 110.0), lambdas=Fraction(1))
    with pytest.raises(ValueError, match="q = 0"):
        satellite_rows(group, PMMM[1], LAMBDA, (0.0, 110.0), lambdas=1.0)


def test_nothing_in_range_is_an_empty_set_with_its_fields():
    (group,) = generate(NBTE4[0], NBTE4_Q)
    rows = satellite_rows(group, NBTE4[1], CU_KA1, (0.5, 1.0), lambdas=GAMMA)
    assert len(rows) == 0 and rows.hklm.shape == (0, 4)
    assert rows.kind.shape == (0,) and rows.index.shape == (0, 3)
