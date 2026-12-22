"""The pairing behind a mode decomposition: one routine, its refusal and its margin.

What is pinned, and against what:

* **The refusal.**  AMPLIMODES maps each atom of the reference structure to the
  closest atom of the same type within a tolerance, and stops when it cannot
  pair the atoms or when the pairing is not unique (Orobengoa, Capillas, Aroyo
  & Perez-Mato 2009, *J. Appl. Cryst.* 42, 820, § 2.2, p. 822).  A child whose
  atoms have their stated group has a displacement field its own modes reach,
  so a residual above round-off means the pairing broke that group.
  ``mode_amplitudes`` now refuses it in ``displacive_statement``'s words rather
  than returning it as a field.  The case is WO₃ P2₁/n at room temperature
  (Campbell, Evans, Perselli & Stokes 2007, *IUCr Computing Commission
  Newsletter* 8, Table 2, from Woodward et al.) on its cubic parent (a = 3.81 Å,
  W 1a, O 3d, the same paper's § 4.1).  Its origin is (½, 0, ½) for the 2×2×2
  basis (same section).  At p = 0 and a 3 Å tolerance the pairing leaves a
  7.2 Å residual.
* **The margin.**  ``ModeDecomposition.pairing_margin`` is, over the child's
  atoms, the smallest difference in Å between an atom's distance to the
  nearest other same-element reference image and its distance to its partner.
  Its hand values come from a one-atom cubic parent (a = 4 Å) in a 2×1×1
  supercell: an atom at the midpoint between two images gives 0, the same atom
  0.1 Å nearer its partner gives 2.1 − 1.9 = 0.2 Å, and the undistorted child
  gives the Fe–Fe spacing, 4 Å.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.representation import distortion as D

P_ = rx.Parameter
A = 4.0
#: The refusal carries its code beside ``CHILD_ATOMS_UNPAIRED``'s (#1998 review, follow-up 2).
UNREACHED = r"^CHILD_FIELD_UNREACHED: .*not reached by its own modes"


def _atom(label, species, x, y, z):
    return rx.Atom(label=label, species=species, x=P_(value=x), y=P_(value=y), z=P_(value=z))


def _cell(a, b, c, beta=90.0):
    return rx.Cell(a=P_(value=a), b=P_(value=b), c=P_(value=c), alpha=P_(value=90.0),
                   beta=P_(value=beta), gamma=P_(value=90.0))


# --------------------------------------------------------------------------
# the refusal: a pairing that breaks the stated group
# --------------------------------------------------------------------------

#: Campbell, Evans, Perselli & Stokes (2007) Table 2: WO₃ P2₁/n at room temperature.
WO3_SITES = {"W1": (0.2513, 0.0277, 0.2865), "W2": (0.2481, 0.0342, 0.7815),
             "O1": (0.0008, 0.0366, 0.2116), "O2": (0.9973, 0.4632, 0.2164),
             "O3": (0.2821, 0.2602, 0.2870), "O4": (0.2107, 0.2602, 0.7310),
             "O5": (0.2859, 0.0390, 0.0065), "O6": (0.2849, 0.4850, 0.9922)}


@pytest.fixture(scope="module")
def wo3():
    parent = rx.Phase(name="cubic", space_group="P m -3 m", cell=rx.Cell.cubic(3.81),
                      atoms=[_atom("W", "W", 0, 0, 0), _atom("O", "O", 0.5, 0, 0)])
    child = rx.Phase(name="WO3", space_group="P 1 21/n 1",
                     cell=_cell(7.30084, 7.53889, 7.68962, beta=90.892),
                     atoms=[_atom(k, k[0], *v) for k, v in WO3_SITES.items()])
    return parent, child, 2.0 * np.eye(3)


def test_a_pairing_that_breaks_the_stated_group_is_refused(wo3):
    """At a subgroup origin that is not the child's, a tolerance wide enough to pair every atom
    pairs them with a field P2₁/n's modes cannot reach; ``displacive_statement`` already refused
    it, and ``mode_amplitudes`` returned it as a decomposition with a 7.2 Å residual."""
    parent, child, P = wo3
    for decompose in (D.mode_amplitudes, D.displacive_statement):
        with pytest.raises(ValueError, match=UNREACHED):
            decompose(parent, child, (P, np.zeros(3)), tolerance=3.0)


def test_the_childs_own_origin_still_decomposes_at_the_same_tolerance(wo3):
    """The arm that must pass: the published origin, the same 3 Å tolerance."""
    parent, child, P = wo3
    dec = D.mode_amplitudes(parent, child, (P, np.array([0.5, 0.0, 0.5])), tolerance=3.0)
    assert dec.residual < 1e-12
    assert dec.pairing_margin > 0.0


# --------------------------------------------------------------------------
# the margin, against hand values
# --------------------------------------------------------------------------

def _chain(x1, multiples=(2, 1, 1), extra=()):
    """A one-atom cubic parent (a = 4 Å) and a P 1 supercell child with Fe1 at x1 and Fe2 at x = ½."""
    parent = rx.Phase(name="sc", space_group="P m -3 m", cell=rx.Cell.cubic(A),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    child = rx.Phase(name="chain", space_group="P 1",
                     cell=_cell(A * multiples[0], A * multiples[1], A * multiples[2]),
                     atoms=[_atom("Fe1", "Fe", x1, 0, 0), _atom("Fe2", "Fe", 0.5, 0, 0), *extra])
    return parent, child, (np.diag(multiples).astype(float), np.zeros(3))


def test_an_atom_off_the_midpoint_decomposes_with_the_hand_margin():
    """Fe1 0.1 Å from the midpoint towards its partner: 1.9 Å from it, 2.1 Å from the other
    image, so the margin is 0.2 Å; the field is reached to round-off."""
    dec = D.mode_amplitudes(*_chain(0.25 - 0.1 / (2 * A)), tolerance=3.0)
    assert dec.residual < 1e-12
    assert dec.pairing_margin == pytest.approx(0.2, abs=1e-12)


def test_an_atom_at_the_midpoint_reports_a_margin_of_zero():
    """Equidistant from two images, so nothing in the geometry chooses its partner."""
    dec = D.mode_amplitudes(*_chain(0.25), tolerance=3.0)
    assert dec.pairing_margin == pytest.approx(0.0, abs=1e-12)


def test_a_tie_that_changes_the_answer_reports_a_margin_of_zero():
    """Four atoms each at a midpoint along x of a 2×2×1 P 1 child: of the four pairings of least
    total distance, two give no distortion and two an X-point amplitude of 4 Å, every one reached
    to round-off.  The residual cannot see it; the margin does."""
    parent = rx.Phase(name="sc", space_group="P m -3 m", cell=rx.Cell.cubic(A),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    child = rx.Phase(name="tie", space_group="P 1", cell=_cell(2 * A, 2 * A, A), atoms=[
        _atom("Fe1", "Fe", 0.25, 0, 0), _atom("Fe2", "Fe", 0.75, 0, 0),
        _atom("Fe3", "Fe", 0.25, 0.5, 0), _atom("Fe4", "Fe", 0.75, 0.5, 0)])
    dec = D.mode_amplitudes(parent, child, (np.diag([2.0, 2.0, 1.0]), np.zeros(3)), tolerance=3.0)
    assert dec.residual < 1e-12
    assert dec.pairing_margin == pytest.approx(0.0, abs=1e-12)


def test_the_undistorted_child_reports_the_site_spacing():
    dec = D.mode_amplitudes(*_chain(0.0))
    assert dec.total == 0.0
    assert dec.pairing_margin == pytest.approx(A, abs=1e-12)


def test_an_atom_paired_past_a_nearer_image_reports_a_negative_margin():
    """Fe1 0.1 Å past the midpoint: 1.9 Å from Fe2's image, but Fe2 sits on it, so the one-to-one
    pairing gives Fe1 the image 2.1 Å away.  The margin is −0.2 Å: an atom was paired with an image
    farther than another of its element."""
    dec = D.mode_amplitudes(*_chain(0.25 + 0.1 / (2 * A)), tolerance=3.0)
    assert dec.residual < 1e-12
    assert dec.pairing_margin == pytest.approx(-0.2, abs=1e-12)


def _skewed(columns, offset=0.3):
    """The one-atom cubic parent (a = 4 Å) and a P 1 two-atom child on ``columns`` (child axes as
    parent-axis columns): Fe2, the image at parent (1, 0, 0), sits ``offset`` Å from it along
    parent b."""
    p = np.array(columns, dtype=float)
    parent = rx.Phase(name="sc", space_group="P m -3 m", cell=rx.Cell.cubic(A),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    site = np.linalg.inv(p) @ np.array([1.0, offset / A, 0.0])
    lengths = np.linalg.norm(p * A, axis=0)

    def cos(i, j):
        return float(p[:, i] @ p[:, j] * A * A / (lengths[i] * lengths[j]))

    cell = rx.Cell(a=P_(value=lengths[0]), b=P_(value=lengths[1]), c=P_(value=lengths[2]),
                   alpha=P_(value=float(np.degrees(np.arccos(cos(1, 2))))),
                   beta=P_(value=float(np.degrees(np.arccos(cos(0, 2))))),
                   gamma=P_(value=float(np.degrees(np.arccos(cos(0, 1))))))
    child = rx.Phase(name="skew", space_group="P 1", cell=cell,
                     atoms=[_atom("Fe1", "Fe", 0, 0, 0), _atom("Fe2", "Fe", *site)])
    return parent, child, (p, np.zeros(3))


@pytest.mark.parametrize("columns", [
    [[2, 0, 0], [0, 1, 0], [0, 0, 1]],
    [[2, 3, 0], [0, 1, 0], [0, 0, 1]],
    [[2, 7, 0], [0, 1, 0], [0, 0, 1]]],
    ids=["reduced", "b+3a", "b+7a"])
def test_the_margin_is_the_geometrys_on_a_child_cell_far_from_reduced(columns):
    """Fe2 is 0.3 Å from its image and the nearest other one is 3.7 Å from it, whatever the child
    cell: the margin is 3.4 Å.  A window of 27 cells round the minimal image misses the other image
    (parent b, at child (−3.5, 1, 0) on the b+7a cell) and reads 3.711 Å."""
    dec = D.mode_amplitudes(*_skewed(columns), tolerance=3.0)
    assert dec.residual < 1e-10
    assert dec.pairing_margin == pytest.approx(3.4, abs=1e-9)


@pytest.mark.parametrize(("columns", "offset"), [
    ([[2, 0, 0], [0, 1, 0], [0, 0, 1]], 1.2),
    ([[2, 7, 0], [0, 1, 0], [0, 0, 1]], 1.2),
    ([[2, 25, 0], [0, 1, 0], [0, 0, 1]], 0.3)],
    ids=["reduced-1.2", "b+7a-1.2", "b+25a-0.3"])
def test_an_atom_near_its_site_pairs_with_it_on_a_child_cell_far_from_reduced(columns, offset):
    """The minimal image in child fractions is not the nearest in Å on a skewed cell: on the b+7a
    cell Fe2 1.2 Å from its site read 8.089 Å, and on the b+25a cell 0.3 Å read 8.006 Å, both
    refused ``CHILD_ATOMS_UNPAIRED``.  Paired with the nearest image, every cell gives the reduced
    cell's decomposition: the mean-removed field of two atoms, d/√2, and the margin 4 − 2d."""
    dec = D.mode_amplitudes(*_skewed(columns, offset), tolerance=3.0)
    assert dec.residual < 1e-10
    assert dec.total == pytest.approx(offset / np.sqrt(2.0), abs=1e-9)
    assert dec.pairing_margin == pytest.approx(A - 2.0 * offset, abs=1e-9)


@pytest.mark.parametrize("columns", [
    [[2, 0, 0], [0, 1, 0], [0, 0, 1]],
    [[2, 7, 0], [0, 1, 0], [0, 0, 1]]],
    ids=["reduced", "b+7a"])
def test_a_fitted_reading_on_a_child_cell_far_from_reduced_reads_the_parameters(columns):
    """``fitted_reading`` pairs as ``mode_amplitudes`` does, so it takes the nearest image too.
    Stated at 0.3 Å and read at four times the amplitudes (Fe2 1.2 Å from its site), the b+7a
    cell's minimal images read a 5.66 Å vector with both atoms lattice-shifted, a larger
    vector than the parameters for the same crystal; the reduced cell reads the parameters."""
    stated = D.displacive_statement(*_skewed(columns), tolerance=3.0)
    amps = 4.0 * np.array([m.amplitude.value for m in stated.phase.distortion_modes.modes])
    reading = D.fitted_reading(stated.phase, amps)
    assert reading.shifted == {} and reading.repaired == ()
    np.testing.assert_allclose(reading.amplitudes, amps, atol=1e-12)
    assert reading.largest_pair_distance == pytest.approx(0.6, abs=1e-9)


@pytest.mark.parametrize(("columns", "offset"), [
    ([[2, 0, 0], [0, 1, 0], [0, 0, 1]], 1.2),
    ([[2, 7, 0], [0, 1, 0], [0, 0, 1]], 1.2),
    ([[2, 25, 0], [0, 1, 0], [0, 0, 1]], 1.2)],
    ids=["reduced", "b+7a", "b+25a"])
def test_a_statement_lists_the_child_where_it_was_stated(columns, offset):
    """The nearest image's displacement can pass half a child cell on a component, so the reference
    origin of a listed atom is the image its displacement starts from, not the one nearest in
    fractions.  Rounded on the whole difference, the b+7a cell's Fe1 came back at x = 1 for 0 and
    its Fe2 at -1.55 for -0.55, and the b+25a cell's two cells away."""
    parent, child, transform = _skewed(columns, offset)
    atoms = D.displacive_statement(parent, child, transform, tolerance=3.0).phase.atoms
    np.testing.assert_allclose([[a.x.value, a.y.value, a.z.value] for a in atoms],
                               [[a.x.value, a.y.value, a.z.value] for a in child.atoms],
                               atol=1e-12)


def test_the_shifted_vectors_are_the_ones_the_reading_used():
    """On a hexagonal child (a = 4, c = 8 A) an atom moved along (1, -1, 0) past a third of the
    edge has two images equally near, so the vectors ``shifted`` names must come from the images
    the pairing took: at 20 times the amplitudes a second search named vectors that give
    2.993 A beside a reading of 0.980 A.  Which of the two images is taken is not pinned."""
    def hexagonal(c):
        return rx.Cell(a=P_(value=4.0), b=P_(value=4.0), c=P_(value=c), alpha=P_(value=90.0),
                       beta=P_(value=90.0), gamma=P_(value=120.0))

    parent = rx.Phase(name="h", space_group="P 6/m m m", cell=hexagonal(4.0),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    child = rx.Phase(name="c", space_group="P 1", cell=hexagonal(8.0),
                     atoms=[_atom("Fe1", "Fe", 0, 0, 0), _atom("Fe2", "Fe", 0.04, -0.04, 0.5)])
    phase = D.displacive_statement(parent, child, (np.diag([1.0, 1.0, 2.0]), (0, 0, 0))).phase
    modes = phase.distortion_modes.modes
    amps = np.array([m.amplitude.value for m in modes])
    vectors = np.array([m.vectors for m in modes])
    metric = D._cell_metric_from(phase.distortion_modes.reference_cell)
    gram = np.einsum("mni,ij,knj->mk", vectors, metric, vectors)
    for scale in (18.0, 20.0, 22.0):
        for nudge in range(-20, 21):
            a = scale * amps * (1.0 + nudge * 2.3e-16) + nudge * 1e-16
            reading = D.fitted_reading(phase, a)
            assert set(reading.shifted) == {0, 1} and reading.repaired == ()
            field = np.tensordot(a, vectors, axes=1) - np.array(
                [reading.shifted[j] for j in range(2)], dtype=float)
            named = np.linalg.solve(gram, np.einsum("mni,ij,nj->m", vectors, metric, field))
            np.testing.assert_allclose(reading.amplitudes, named, atol=1e-9)
