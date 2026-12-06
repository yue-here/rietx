"""A complex irrep against a printed AMPLIMODES decomposition (KNiCl₃, P6₃/mmc → P6₃cm).

At K = (1/3, 1/3, 0) of P6₃/mmc, 2k is not a reciprocal lattice vector, so the K
irreps are complex and :mod:`~rietx.crystallography.representation.distortion`
builds their modes as the real span of the k and −k fields (convention 6 of its
docstring).  Until this test, only a mode count exercised that path, and a count
cannot see a Bloch phase of the wrong sign: with exp(−2πik·R) in the fields, the
basis stays complete and every count holds, but the K irreps mix and K3 reads
1.479 Å with one mode instead of the printed 1.7018 Å with two.

The known answer is the AMPLIMODES run printed in the supplementary material of
Perez-Mato, Orobengoa & Aroyo (2010), *Acta Cryst.* A66, 558 (IUCr electronic
archive SH5107), KNiCl₃ section, pp. 26–28 of the PDF:

* the input (p. 26): the P6₃/mmc parent, the P6₃cm child and the transformation
  matrix, copied below as printed;
* the origin shift that removes the global displacement, (0, 0, 0.08844), and the
  total distortion amplitude before that shift, 3.3443 Å (p. 27);
* the per-irrep amplitudes, isotropy subgroups and mode counts, and the global
  distortion, 1.7158 Å (p. 28, "Summary of Amplitudes").

Each printed amplitude is matched at its last printed digit (half a unit of the
fourth decimal).  Labels are matched through k and the isotropy subgroup, which do
not depend on the irrep gauge (convention 5).  The mode counts agree except for the
polar Γ irrep: AMPLIMODES's GM2- has three modes, one along c on each of the Ni, K
and Cl orbits, and their span holds the uniform translation, which this package
removes (convention 3), so GM2- has two here.  The Summary's global distortion,
1.7158 Å, is the one asserted; the "Total distortion amplitude" printed after the
shift, 1.7159 Å, follows from the four-decimal |u| column.

The origin fix is checked from both sides.  The amplitudes do not move when the
whole child is shifted 0.05 along c.  Without the fix, the field's norm is the
printed 3.3443 Å, and GM2- in AMPLIMODES's three-mode convention reads about 2.9 Å
instead of 0.2069 Å: the translation becomes most of the polar irrep.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.representation import distortion as D

P_ = rx.Parameter

#: The transformation matrix as printed (p. 26): its columns are the child's axes in
#: parent fractions, a' = a + 2b, b' = −2a − b, c' = c, with no origin shift.
TRANSFORM = ([[1, -2, 0], [2, -1, 0], [0, 0, 1]], [0, 0, 0])

#: Summary of Amplitudes (p. 28): (k, isotropy subgroup) → (irrep, modes, amplitude Å).
PRINTED = {
    (("0", "0", "0"), "P6_3/mmc (194)"): ("GM1+", 1, 0.0167),
    (("0", "0", "0"), "P6_3mc (186)"): ("GM2-", 3, 0.2069),
    (("1/3", "1/3", "0"), "P6_3/mcm (193)"): ("K1", 3, 0.0684),
    (("1/3", "1/3", "0"), "P6_3cm (185)"): ("K3", 2, 1.7018),
}
PRINTED_GLOBAL = 1.7158          # p. 28
PRINTED_ORIGIN_SHIFT = 0.08844   # p. 27, along c, child fractions
PRINTED_TOTAL_BEFORE_SHIFT = 3.3443  # p. 27
GM2 = (("0", "0", "0"), "P6_3mc (186)")


def _atom(label, species, x, y, z):
    return rx.Atom(label=label, species=species, x=P_(value=x), y=P_(value=y), z=P_(value=z))


def _hexagonal(a, c):
    return rx.Cell(a=P_(value=a), b=P_(value=a), c=P_(value=c),
                   alpha=P_(value=90.0), beta=P_(value=90.0), gamma=P_(value=120.0))


def _knicl3(shift=0.0):
    """The parent and the child as printed on p. 26, the child moved ``shift`` along c."""
    parent = rx.Phase(name="KNiCl3 P63/mmc", space_group="P 63/m m c",
                      cell=_hexagonal(6.80985, 5.926), atoms=[
                          _atom("Ni", "Ni", 0.0, 0.0, 0.0),
                          _atom("K", "K", 0.333333, 0.666667, 0.75),
                          _atom("Cl", "Cl", 0.16, 0.32, 0.25)])
    child = rx.Phase(name="KNiCl3 P63cm", space_group="P 63 c m",
                     cell=_hexagonal(11.795, 5.926), atoms=[
                         _atom("K1", "K", 0.3353, 0.3353, 0.3294 + shift),
                         _atom("Ni1", "Ni", 0.0, 0.0, 0.0 + shift),
                         _atom("Ni2", "Ni", 0.333333, 0.666667, 0.123 + shift),
                         _atom("Cl1", "Cl", 0.1598, 0.0, 0.2604 + shift),
                         _atom("Cl2", "Cl", 0.5056, 0.1732, 0.3852 + shift)])
    return parent, child


def _gm2_with_the_translation(decomposition, field):
    """GM2- as AMPLIMODES counts it: this package's two modes plus the unit translation."""
    basis = decomposition.basis
    n = len(basis.positions)

    def inner(u, v):
        return float(np.einsum("ni,ij,nj->", u, basis.metric, v)) / basis.lattice_points

    (comp,) = [c for c in basis.components if (c.k, c.isotropy_group) == GM2]
    unit = np.zeros((n, 3))
    unit[:, 2] = 1.0
    unit /= math.sqrt(inner(unit, unit))
    amps = [inner(v, field) for v in comp.vectors] + [inner(unit, field)]
    return math.sqrt(sum(a * a for a in amps))


@pytest.mark.parametrize("reference", ["parent", "average"])
def test_knicl3_reproduces_the_printed_amplimodes_decomposition(reference):
    """Every printed per-irrep amplitude at its last digit; the polar origin from both sides.

    The parent's a is the child's a/√3 and the two c agree, so the two references are
    one metric here and both must reproduce the print."""
    parent, child = _knicl3()
    d = D.mode_amplitudes(parent, child, TRANSFORM, reference=reference)

    got = {(r.k, r.isotropy_group): r for r in d.rows}
    assert set(got) == set(PRINTED)
    for key, (label, printed_modes, printed) in PRINTED.items():
        row = got[key]
        assert abs(row.amplitude - printed) <= 0.5e-4, (label, row.amplitude, printed)
        expected_modes = printed_modes - 1 if key == GM2 else printed_modes
        assert row.n_modes == expected_modes, (label, row.n_modes, printed_modes)
        assert row.primary is (label == "K3")  # AMPLIMODES prints K3 in bold (p. 28)
    assert abs(d.total - PRINTED_GLOBAL) <= 0.5e-4
    assert d.residual < 1e-10
    assert abs(d.translation[2] - PRINTED_ORIGIN_SHIFT) <= 0.5e-5
    assert abs(d.translation[0]) < 1e-12 and abs(d.translation[1]) < 1e-12

    # Positive arm: without the origin fix the translation is most of the polar irrep.
    raw = d.displacements + np.asarray(d.translation)[None, :]
    raw_norm = math.sqrt(float(np.einsum("ni,ij,nj->", raw, d.basis.metric, raw))
                         / d.basis.lattice_points)
    assert abs(raw_norm - PRINTED_TOTAL_BEFORE_SHIFT) <= 0.5e-4
    unfixed = _gm2_with_the_translation(d, raw)
    assert unfixed > 10 * PRINTED[GM2][2]
    assert abs(_gm2_with_the_translation(d, d.displacements) - PRINTED[GM2][2]) <= 0.5e-4

    # ... and a child moved 0.05 along c moves the unfixed block, never the amplitudes.
    moved = D.mode_amplitudes(*_knicl3(shift=0.05), TRANSFORM, reference=reference)
    moved_raw = moved.displacements + np.asarray(moved.translation)[None, :]
    assert _gm2_with_the_translation(moved, moved_raw) > unfixed + 1.0
    for row in moved.rows:
        assert row.amplitude == pytest.approx(got[(row.k, row.isotropy_group)].amplitude,
                                              abs=1e-12)
    assert moved.translation[2] == pytest.approx(PRINTED_ORIGIN_SHIFT + 0.05, abs=0.5e-5)
