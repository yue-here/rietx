"""Magnetic intensities against values printed in the literature.

Most magnetic tests compare the code with itself (a second route through the
package, a finite difference, a round trip) or with the library it reads.
Those catch a refactor that changes a number.  They cannot catch a change
that moves both sides together.  Each test here sets one quantity against a
value printed in a paper or a book, hard-coded below with its page and its
equation or table number, so a change that breaks the physics fails against
the source:

* the powder average of the magnetic interaction vector, against Shirane
  (1959), eq. (11);
* the orbital and spin weights of the Sm³⁺ dipole form factor, against
  Izyumov, Naish & Ozerov (1991), p. 245;
* the isotropy subgroups of *Pbam* at k = (½, 0, 0), against Perez-Mato
  *et al.* (2015), Table 4;
* one absolute magnetic |F|², MnF₂ (1 0 0), against Brown's printed ⟨j₀⟩ row
  for Mn²⁺ and the printed value of p.

No expected value is read from the package, and none comes from spglib or
from the package's own form-factor table.  Where a package function appears
on the expected side it is named there, with the reason.

The last test is of another kind.  It carries one moment between the two
component conventions the package holds (a candidate's, on the cell vectors;
``Atom.moment``'s, on unit vectors) on a cell with unequal axes, against
numbers worked by hand in its docstring.

These tests verify.  None of them validates: no measured intensity enters.
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest

from rietx.crystallography.magnetic import isotropy
from rietx.crystallography.magnetic.form_factor import (
    assumed_lande_g,
    j0,
    j2,
    lande_g,
    magnetic_form_factor,
)
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.operators import (
    moment_magnitude,
    moment_to_cartesian,
)
from rietx.crystallography.magnetic.scattering import P_MAGNETIC_FM
from rietx.schemas.structure import MagneticSymmetry, Moment, Phase
from tests.test_magnetic import MNF2_CELL, _cell_of, _compiled, _mnf2, atom, cell

# ============================================================ the powder average

#: The tetragonal cell of the powder-average test, in Å.  a ≠ c, so the two
#: terms of eq. (11) carry different weights.
TET_A, TET_C = 4.0, 6.0
#: The moment's modulus in μ_B.  It cancels in ⟨q²⟩.
TET_MODULUS = 2.0


def shirane_cos2_eta(hkl, d, phi_deg: float) -> np.ndarray:
    """⟨cos²η⟩ of a tetragonal powder line, as printed.

    Shirane (1959), *Acta Cryst.* **12**, 282-285, § 3 case (B) "Tetragonal",
    p. 284, eq. (11):

        ⟨cos²η⟩ = {½(h² + k²)·a*²·sin²φ + l²·c*²·cos²φ}·d²

    "where φ is the angle between the spin direction and the c axis", and η
    is the angle between the scattering vector and the moment.  The average
    is over the equivalent reflections (hkl), (hkl̄), (kh̄l) and (kh̄l̄).  The
    azimuth of the moment about c does not appear.
    """
    hkl = np.asarray(hkl, dtype=np.float64)
    phi = np.radians(phi_deg)
    a_star2, c_star2 = 1.0 / TET_A ** 2, 1.0 / TET_C ** 2
    return (0.5 * (hkl[:, 0] ** 2 + hkl[:, 1] ** 2) * a_star2 * np.sin(phi) ** 2
            + hkl[:, 2] ** 2 * c_star2 * np.cos(phi) ** 2) * np.asarray(d) ** 2


def _moment_at(phi_deg: float, azimuth_deg: float) -> np.ndarray:
    """A moment at φ to c and at an azimuth from a, on orthogonal axes."""
    phi, az = np.radians(phi_deg), np.radians(azimuth_deg)
    return TET_MODULUS * np.array([np.sin(phi) * np.cos(az),
                                   np.sin(phi) * np.sin(az), np.cos(phi)])


def _tetragonal_q2(phi_deg: float, azimuth_deg: float):
    """(hkl, d, ⟨q²⟩) of every row of a one-moment tetragonal cell.

    One Mn²⁺ on the single site of a *P*4/*mmm* cell, with the magnetic
    symmetry stated as translation alone so that the moment may point
    anywhere.  With one moment in the cell the magnetic structure factor of
    every reflection has the modulus p·f(s)·m, so the package's
    orbit-averaged p²⟨|F_⊥|²⟩ divided by (p·f·m)² is ⟨q²⟩ and nothing else.
    p and f are the package's own here because they cancel: they are set
    against print in the MnF₂ test below.
    """
    phase = Phase(
        name="tetragonal", space_group="P 4/m m m", cell=cell(TET_A, TET_A, TET_C),
        atoms=[atom("Mn", "Mn", (0.0, 0.0, 0.0), biso=0.0,
                    moment=Moment.from_values(
                        tuple(_moment_at(phi_deg, azimuth_deg)), "Mn2+"))],
        magnetic_symmetry=MagneticSymmetry(operations=["x,y,z,+1"]))
    model, _table, values, *_ = _compiled(phase)
    cp = model.phases[0]
    d = np.asarray(cp.reflections.d)
    f2 = np.asarray(model._magnetic_f2(0, d, values, _cell_of(values)))
    one_moment = (P_MAGNETIC_FM * TET_MODULUS * np.asarray(j0("Mn2+", 1.0 / (2.0 * d)))) ** 2
    return np.asarray(cp.reflections.hkl), d, f2 / one_moment


@pytest.mark.parametrize("azimuth_deg", [20.0, 77.0])
@pytest.mark.parametrize("phi_deg", [0.0, 35.0, 90.0])
def test_the_tetragonal_powder_average_is_shiranes_equation_11(phi_deg, azimuth_deg):
    """⟨q²⟩ = 1 − ⟨cos²η⟩ on every row, at three angles to c and two azimuths.

    q² = sin²η is Shirane's eq. (4), p. 283, and ⟨cos²η⟩ his eq. (11), p. 284
    (:func:`shirane_cos2_eta`).  The package averages over the Laue orbit of
    the nuclear group, 4/*mmm*.  That orbit holds Shirane's four reflections
    and their images under the diagonal mirror, and eq. (11) is symmetric in
    h and k, so the two averages are the same number.

    The moment is off every axis and off the a-c plane at 35°.  That is what
    lets this fail: with the moment along an axis or in a mirror plane,
    several orbit members have the same q² and a code that took one member
    for the whole orbit would agree on those rows by symmetry.
    """
    hkl, d, got = _tetragonal_q2(phi_deg, azimuth_deg)
    assert len(d) >= 20
    want = 1.0 - shirane_cos2_eta(hkl, d, phi_deg)
    assert want.min() >= -1e-12 and want.max() <= 1.0 + 1e-12
    np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-12)


def test_the_101_line_at_35_degrees_is_0p6797_and_one_member_alone_is_0p1849():
    """One row worked by hand from eq. (11), beside the value the shortcut gives.

    (1 0 1) on a = 4, c = 6 Å: 1/d² = 1/16 + 1/36, so d² = 11.0769 Å².  At
    φ = 35°, eq. (11) gives
    ⟨cos²η⟩ = {½·(1/16)·sin²35° + (1/36)·cos²35°}·11.0769
            = {0.010281 + 0.018639}·11.0769 = 0.3203,
    so ⟨q²⟩ = 0.6797.

    One member of the orbit taken alone, (1 0 1) itself with the moment at
    azimuth 20°, has Q̂ = (0.83205, 0, 0.55470) and m̂ = (0.53899, 0.19617,
    0.81915), so Q̂·m̂ = 0.90285 and q² = 1 − 0.81513 = 0.1849.  A code that
    multiplied one representative by the multiplicity would print that.
    """
    hkl, _d, got = _tetragonal_q2(35.0, 20.0)
    (row,) = [i for i, h in enumerate(hkl.tolist())
              if sorted(abs(v) for v in h[:2]) == [0, 1] and abs(h[2]) == 1]
    assert got[row] == pytest.approx(0.6797, abs=5e-5)

    q = np.array([1.0 / TET_A, 0.0, 1.0 / TET_C])
    m_hat = _moment_at(35.0, 20.0) / TET_MODULUS
    one_member = 1.0 - float(q @ m_hat) ** 2 / float(q @ q)
    assert one_member == pytest.approx(0.1849, abs=5e-5)
    assert abs(got[row] - one_member) > 0.4


# ============================================================ the dipole weight

def test_the_sm3_dipole_weights_are_plus_six_orbital_and_minus_five_spin():
    """Sm³⁺: f = 6·f_O − 5·f_S, as printed.

    Izyumov, Naish & Ozerov (1991), *Neutron Diffraction of Magnetic
    Materials*, § 25, p. 245: "in the Sm³⁺ ion (S = 5/2, L = 5, J = 5/2), the
    orbital weight factor [see Eq. (25.14)] is equal to +6, the spin weight
    factor is −5, and f = 6f_O − 5f_S".  Their eq. (25.14), p. 231, writes
    f = w·f_O + (1 − w)·f_S for a free ion in Russell-Saunders coupling.

    In the dipole approximation the spin form factor is ⟨j₀⟩ and the orbital
    one is ⟨j₀⟩ + ⟨j₂⟩ (Coppens, Su & Becker 2006, *International Tables for
    Crystallography* Vol. C, § 8.7.4.6.1, p. 731, eqs. (8.7.4.83) and
    (8.7.4.85)).  So the printed weights are the statement
    f = ⟨j₀⟩ + 6·⟨j₂⟩: the coefficient the package writes as 2/g − 1 is the
    book's orbital weight.

    The sign is the thing tested.  A form factor written with 1 − 2/g gives
    −6 here, which lowers f below ⟨j₀⟩ where the book's curve rises above it.
    ⟨j₀⟩ and ⟨j₂⟩ are the package's own on both sides, since only the
    weights are in question.
    """
    g = lande_g(2.5, 5.0, 2.5)
    assert assumed_lande_g("Sm3+") == g
    for s in (0.1, 0.3, 0.5, 0.8):
        spin = float(j0("Sm3+", s))
        orbital = spin + float(j2("Sm3+", s))
        f = float(magnetic_form_factor("Sm3+", s, g=g))
        assert f == pytest.approx(6.0 * orbital - 5.0 * spin, rel=1e-12)
        assert (f - spin) / (orbital - spin) == pytest.approx(+6.0, rel=1e-9)
        assert f > spin


# ======================================================= the isotropy subgroups

#: Perez-Mato, Gallego, Tasci, Elcoro, de la Flor & Aroyo (2015), *Annu. Rev.
#: Mater. Res.* **45**, 217-248, Table 4, p. 233: "Epikernels and kernels of
#: the magnetic irreps of Pbam1′ at the point X", for the propagation vector
#: (½, 0, 0).  Irrep → order-parameter direction → BNS number, as printed
#: (P_b mc2₁ #26.72, P_a 2/m #10.47, P_a m #6.21; P_a ca2₁ #29.104,
#: P_c 2/c #13.72, P_c c #7.28).  (a, b) is the general direction, whose
#: group is the irrep's kernel.
PBAM_X_TABLE_4 = {
    "mX1": {"(a,0)": "26.72", "(a,a)": "10.47", "(a,b)": "6.21"},
    "mX2": {"(a,0)": "29.104", "(a,a)": "13.72", "(a,b)": "7.28"},
}


def test_pbam_at_x_has_the_six_isotropy_subgroups_of_perez_mato_table_4():
    """Two irreps, three isotropy subgroups each, with the printed numbers.

    The irreps are matched by content and not by name: the package's irrep
    labels are positional in its own order, so which of its two labels is the
    table's mX1 is not asserted.  Nor is which special direction is (a, 0)
    and which (a, a): that depends on the basis chosen for the irrep
    matrices.  What the table fixes regardless of either choice is asserted:
    the three numbers of each irrep, and which of them belongs to the general
    direction.

    The site is a general position, so both irreps appear in its magnetic
    representation.
    """
    found = candidates("P b a m", (0.13, 0.27, 0.41), (Fraction(1, 2), 0, 0))
    by_irrep: dict[str, list] = {}
    for candidate in found.candidates:
        by_irrep.setdefault(candidate.irrep_label, []).append(candidate)

    assert len(found.candidates) == 6
    assert len(by_irrep) == 2
    printed = {frozenset(row.values()): row for row in PBAM_X_TABLE_4.values()}
    assert ({frozenset(c.bns_number for c in group) for group in by_irrep.values()}
            == set(printed))
    for group in by_irrep.values():
        row = printed[frozenset(c.bns_number for c in group)]
        (general,) = [c for c in group if c.direction.rank == 2]
        special = [c for c in group if c.direction.rank == 1]
        assert general.bns_number == row["(a,b)"]
        assert {c.bns_number for c in special} == {row["(a,0)"], row["(a,a)"]}


# ================================================ an absolute magnetic |F|²

#: Brown (2004), "Magnetic form factors", *International Tables for
#: Crystallography* Vol. C, § 4.4.5, Table 4.4.5.1 "⟨j₀⟩ form factors for 3d
#: transition elements and their ions", p. 454, the Mn²⁺ row: A, a, B, b, C,
#: c, D as printed (b is printed to four decimals; the eighth column, e, is
#: the fit's error and not a coefficient).
BROWN_MN2_J0 = (0.4220, 17.684, 0.5948, 6.0050, 0.0043, -0.609, -0.0219)

#: p = ½·r_e·γ, the magnetic scattering length of one Bohr magneton, in fm.
#: Rodríguez-Carvajal, González-Platas & Katcho (2025), *Acta Cryst.* B**81**,
#: 302-317, p. 308, below eq. (8): "The constant p = ½r_eγ = 0.269542 allows
#: the conversion of Bohr magnetons into scattering lengths" (in 10⁻¹² cm).
P_PRINTED_FM = 2.69542


def brown_j0(coefficients, s: float) -> float:
    """⟨j₀(s)⟩ = A·exp(−a·s²) + B·exp(−b·s²) + C·exp(−c·s²) + D.

    Brown (2004), eq. (4.4.5.2), p. 460, "where s is the value of (sin θ)/λ
    in Å⁻¹".
    """
    big_a, a, big_b, b, big_c, c, big_d = coefficients
    s2 = s * s
    return (big_a * np.exp(-a * s2) + big_b * np.exp(-b * s2)
            + big_c * np.exp(-c * s2) + big_d)


def test_mnf2_100_is_488_fm2_from_browns_printed_row_and_the_printed_p():
    """p²⟨|F_⊥|²⟩ of MnF₂ (1 0 0), worked by hand from two printed inputs.

    The model: Mn²⁺ at (0, 0, 0) and (½, ½, ½) with 4.6 μ_B along +c and −c,
    B = 0.  (1 0 0) is forbidden to the nuclear structure.  The two moments
    are opposite and the body-centring phase at (1 0 0) is −1, so they add:
    F = p·f(s)·2m.  The moment is perpendicular to every member of the
    {1 0 0} orbit, so q² = 1 and

        p²⟨|F_⊥|²⟩ = (p · ⟨j₀⟩(s) · 2 · 4.6)²,   s = 1/(2 · 4.8734 Å).

    With Brown's printed row ⟨j₀⟩ = 0.891118, and with the printed
    p = 2.69542 fm the value is 488.31 fm².

    The package carries p to four figures, 2.695 fm, which lowers its value
    by (2.69542/2.695)² − 1 = 3.1e-4.  So the comparison with the printed p
    has a relative tolerance of 1e-3, and a second assertion shows that the
    rounding of p is the whole gap, to 1e-12.

    A form factor from another ion's row fails both (the Mn³⁺ row moves the
    value by 3.6 %), and so does p doubled.
    """
    assert MNF2_CELL[0] == 4.8734
    s = 1.0 / (2.0 * 4.8734)
    f = brown_j0(BROWN_MN2_J0, s)
    assert f == pytest.approx(0.891118, abs=5e-7)
    want = (P_PRINTED_FM * f * 2.0 * 4.6) ** 2
    assert want == pytest.approx(488.31, abs=5e-3)

    model, _table, values, *_ = _compiled(_mnf2((0.0, 0.0, 4.6)))
    cp = model.phases[0]
    d = np.asarray(cp.reflections.d)
    (row,) = [i for i, h in enumerate(np.asarray(cp.reflections.hkl).tolist())
              if h[2] == 0 and sorted(abs(v) for v in h[:2]) == [0, 1]]
    assert d[row] == pytest.approx(4.8734, rel=1e-12)
    magnetic = np.asarray(model._magnetic_f2(0, d, values, _cell_of(values)))
    nuclear = np.asarray(model._nuclear_f2(0, d, values, _cell_of(values)))

    assert nuclear[row] == 0.0
    assert magnetic[row] == pytest.approx(want, rel=1e-3)
    assert (magnetic[row] * (P_PRINTED_FM / P_MAGNETIC_FM) ** 2
            == pytest.approx(want, rel=1e-12))


# ============================== one moment through both component conventions

def test_a_candidate_moment_reaches_atom_moment_through_the_axis_lengths_and_back():
    """Cell-vector components times (A, B, C) are unit-vector components.

    A candidate from :func:`candidates` states its moments on the **cell
    vectors** of its magnetic cell, m = m₁·**A** + m₂·**B** + m₃·**C**.
    ``Atom.moment`` states them on **unit vectors** along the same axes, as
    magCIF does.  The two differ by the axis lengths, which matters as soon
    as the axes are unequal.  This carries one moment from the first form to
    the second and back, against numbers worked by hand.

    The cell: a *Pbam* parent of 5, 6, 7 Å at k = (½, 0, 0).  The candidate's
    magnetic cell is A = **b**, B = **c**, C = 2**a**, of 6, 7 and 10 Å.

    The moment, on the cell vectors: (0.20, −0.10, 0.15) μ_B/Å.  By hand:

    * Cartesian, in the parent's frame (**a**, **b**, **c** along x, y, z):
      0.20·(0, 6, 0) − 0.10·(0, 0, 7) + 0.15·(10, 0, 0) = (1.5, 1.2, −0.7) μ_B;
    * on unit vectors along A, B, C: (0.20·6, −0.10·7, 0.15·10)
      = (1.2, −0.7, 1.5) μ_B;
    * modulus: √(1.44 + 0.49 + 2.25) = √4.18 = 2.04450 μ_B.

    The moment has three unequal components on three unequal axes, so the
    unconverted components are neither the right length (0.269 against
    2.045) nor parallel to the moment.  On a cubic cell they would be
    parallel, and this test could not tell a missing conversion from a
    rescaled moment.
    """
    target = np.array([0.20, -0.10, 0.15])
    by_hand_unit = np.array([1.2, -0.7, 1.5])
    by_hand_cartesian = np.array([1.5, 1.2, -0.7])
    by_hand_modulus = float(np.sqrt(4.18))

    found = candidates("P b a m", (0.13, 0.27, 0.41), (Fraction(1, 2), 0, 0),
                       cell=np.diag([5.0, 6.0, 7.0]))
    lattice = np.asarray(found.lattice, dtype=np.float64)
    # the hand values above are worked on this cell: A = b, B = c, C = 2a
    assert np.allclose(lattice, [[0.0, 6.0, 0.0], [0.0, 0.0, 7.0], [10.0, 0.0, 0.0]])
    lengths = np.linalg.norm(lattice, axis=1)
    child_cell = (*lengths.tolist(), 90.0, 90.0, 90.0)

    # a general direction on a general position leaves the first atom's moment
    # free in all three components, so the family can carry the target exactly
    candidate = next(c for c in found.candidates if c.direction.rank == 2)
    first_atom = candidate.configurations[:, 0, :]
    assert np.linalg.matrix_rank(first_atom) == 3
    amplitudes = np.linalg.lstsq(first_atom.T, target, rcond=None)[0]
    on_cell_vectors = candidate.moments(amplitudes)
    assert on_cell_vectors[0] == pytest.approx(target, abs=1e-12)

    # the candidate's side: Cartesian, in the lattice's own frame
    assert (isotropy.moment_cartesian(on_cell_vectors, lattice)[0]
            == pytest.approx(by_hand_cartesian, abs=1e-12))

    # carried to Atom.moment: every atom of the candidate, in the candidate's
    # cell, under the candidate's own operator list
    on_unit_vectors = on_cell_vectors * lengths
    carries = [bool(np.any(np.abs(m) > 1e-12)) for m in on_unit_vectors]
    assert carries[0] and sum(carries) >= 2
    operations, centerings = candidate.group.xyz_strings()
    phase = Phase(
        name="child", space_group="P 1", cell=cell(*child_cell),
        atoms=[atom(f"Fe{i + 1}", "Fe", tuple(position), biso=0.0,
                    moment=Moment.from_values(tuple(m), "Fe3+") if has else None)
               for i, (position, m, has)
               in enumerate(zip(candidate.positions, on_unit_vectors, carries,
                                strict=True))],
        magnetic_symmetry=MagneticSymmetry(operations=list(operations),
                                           centerings=list(centerings)))

    stated = np.array(phase.atoms[0].moment.values())
    assert stated == pytest.approx(by_hand_unit, abs=1e-12)
    assert moment_magnitude(stated, child_cell) == pytest.approx(by_hand_modulus, rel=1e-12)
    # Atom.moment's side: Cartesian in the cell's own frame (A, B, C along
    # x, y, z), turned into the lattice's frame by the axis directions
    in_cell_frame = moment_to_cartesian(stated, child_cell)
    assert in_cell_frame == pytest.approx(by_hand_unit, abs=1e-12)
    assert (in_cell_frame @ (lattice / lengths[:, None])
            == pytest.approx(by_hand_cartesian, abs=1e-12))

    # and back, for every atom that carries a moment
    for site, m, has in zip(phase.atoms, on_cell_vectors, carries, strict=True):
        if has:
            assert np.array(site.moment.values()) / lengths == pytest.approx(m, abs=1e-12)

    # what the conversion is for: the unconverted components are another vector
    assert moment_magnitude(target, child_cell) == pytest.approx(np.sqrt(0.0725), rel=1e-12)
    assert float(np.linalg.norm(np.cross(target, by_hand_unit))) > 0.1
