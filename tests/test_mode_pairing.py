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

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.optimize import linear_sum_assignment

import rietx as rx
from rietx.crystallography.representation import distortion as D
from rietx.report import distortion as R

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


def _hexagonal(a, c):
    return rx.Cell(a=P_(value=a), b=P_(value=a), c=P_(value=c), alpha=P_(value=90.0),
                   beta=P_(value=90.0), gamma=P_(value=120.0))


def _stated(parent, child, transform, **kwargs):
    """A stated child's phase, its own amplitudes and its modes' listed-atom vectors."""
    phase = D.displacive_statement(parent, child, transform, **kwargs).phase
    modes = phase.distortion_modes.modes
    return (phase, np.array([m.amplitude.value for m in modes]),
            np.array([m.vectors for m in modes]))


def _p1_hexagonal(dx, dy, shear=0):
    """A P 1 child doubled along c (a = 4, c = 8 Å): Fe2 is (dx, dy, 0) off its site.  With a
    ``shear`` s the child states the same lattice on the axes (a, b + s·a, 2c)."""
    parent = rx.Phase(name="h", space_group="P 6/m m m", cell=_hexagonal(4.0, 4.0),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    b = 4.0 * np.sqrt(shear * shear - shear + 1.0)
    gamma = np.degrees(np.arccos((shear - 0.5) * 4.0 / b))
    cell = _hexagonal(4.0, 8.0).model_copy(update={"b": P_(value=b), "gamma": P_(value=gamma)})
    child = rx.Phase(name="c", space_group="P 1", cell=cell,
                     atoms=[_atom("Fe1", "Fe", 0, 0, 0),
                            _atom("Fe2", "Fe", dx - shear * dy, dy, 0.5)])
    columns = np.array([[1.0, shear, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 2.0]])
    return _stated(parent, child, (columns, (0, 0, 0)))


def _p3m1(e):
    """Oxygen on the 3-fold mirror site (x, −x, z) of a P 3 m 1 child, x = 1/2 + e."""
    parent = rx.Phase(name="k", space_group="P 6/m m m", cell=_hexagonal(5.5, 4.0),
                      atoms=[_atom("La", "La", 0, 0, 0), _atom("O", "O", 0.5, 0, 0)])
    child = rx.Phase(name="c", space_group="P 3 m 1", cell=_hexagonal(5.5, 4.0),
                     atoms=[_atom("La", "La", 0, 0, 0), _atom("O", "O", 0.5 + e, -0.5 - e, 0.02)])
    return _stated(parent, child, (np.eye(3), (0, 0, 0)))


def _moves(vectors, phase, wanted):
    """The amplitudes whose listed-atom displacements are ``wanted`` (child fractions)."""
    metric = D._cell_metric_from(phase.distortion_modes.reference_cell)
    gram = np.einsum("mni,ij,knj->mk", vectors, metric, vectors)
    amps = np.linalg.solve(gram, np.einsum("mni,ij,nj->m", vectors, metric, np.array(wanted)))
    np.testing.assert_allclose(np.tensordot(amps, vectors, axes=1), wanted, atol=1e-9)
    return amps


def _mismatch(phase, a, b):
    """The largest distance (Å) between the crystals at two amplitude vectors, over the global
    translations that put one image on a like one.  Built from the atoms, not from the reading."""
    record = phase.distortion_modes
    cell = D._record_cell(phase)
    vectors = np.array([m.vectors for m in record.modes])

    def placed(amps):
        moved = np.array(record.base) + np.tensordot(amps, vectors, axes=1)
        return np.einsum("nij,nj->ni", cell.rotations, moved[cell.owner]) + cell.translations

    x, y = placed(a), placed(b)
    chol = np.linalg.cholesky(D._cell_metric_from(record.reference_cell))
    species = np.array(cell.species)
    window = np.array(list(np.ndindex(3, 3, 3)), dtype=float) - 1.0
    best = np.inf
    for m in np.flatnonzero(species == species[0]):
        d = x[:, None] - (y + x[m] - y[0])[None]
        d = np.linalg.norm(((d - np.rint(d))[:, :, None, :] + window) @ chol, axis=-1).min(-1)
        d = np.where(species[:, None] == species[None], d, 99.0)
        rows, cols = linear_sum_assignment(d)
        best = min(best, d[rows, cols].max())
    return best


def _nudged(a):
    """41 copies of ``a`` that differ by round-off."""
    return [a * (1.0 + k * 2.3e-16) + k * 1e-16 for k in range(-20, 21)]


def _diagnostics(phase, amplitudes):
    """The reading at ``amplitudes``, the warning an unsettled one raises, and the paths."""
    paths = [f"phases.0.distortion_modes.modes.{i}.amplitude" for i in range(len(amplitudes))]
    values = dict(zip(paths, (float(v) for v in amplitudes)))
    reading = D.fitted_reading(phase, amplitudes)
    return reading, R._reading_undecided(0, phase, values, paths, reading), paths


def test_the_shifted_vectors_are_the_ones_the_reading_used():
    """Decomposing the parameters' displacements less the translations ``shifted`` names gives the
    reading's own amplitudes, on every settled reading of a hexagonal child."""
    phase, amps, vectors = _p1_hexagonal(0.05, -0.031)
    metric = D._cell_metric_from(phase.distortion_modes.reference_cell)
    gram = np.einsum("mni,ij,knj->mk", vectors, metric, vectors)
    checked = 0
    for scale in np.arange(1.0, 40.0, 0.5):
        reading = D.fitted_reading(phase, scale * amps)
        assert reading.unsettled is None
        if not reading.shifted or reading.repaired:
            continue
        checked += 1
        field = np.tensordot(scale * amps, vectors, axes=1)
        for j, n in reading.shifted.items():
            field[j] -= n
        named = np.linalg.solve(gram, np.einsum("mni,ij,nj->m", vectors, metric, field))
        np.testing.assert_allclose(reading.amplitudes, named, atol=1e-9)
    assert checked > 10


@pytest.mark.parametrize(("scale", "shear"), [(18.0, 0), (20.0, 0), (22.0, 0), (20.0, 7),
                                              (20.0, 25)])
def test_at_the_hexagonal_tie_the_refined_amplitudes_stand(scale, shear):
    """Along (1, −1, 0) past a third of the edge an atom has two images equally near by the
    mirror, and round-off picked one: at 20 times the amplitudes the totals read 0.980 or
    2.993 Å.  The parameters now stand, with one warning that names both images, also on a
    sheared child cell, where the two are ``shear`` − 1 cells apart along a."""
    phase, amps, _ = _p1_hexagonal(0.04, -0.04, shear)
    offers = []
    for a in _nudged(scale * amps):
        reading, warning, _ = _diagnostics(phase, a)
        np.testing.assert_array_equal(reading.amplitudes, a)
        np.testing.assert_array_equal(reading.linear_map, np.eye(len(a)))
        assert reading.shifted == {} and reading.repaired == ()
        assert set(reading.unsettled.tied) == {0, 1} and reading.unsettled.rebuilds
        for one, two in reading.unsettled.tied.values():
            assert abs(two[0] - one[0]) == abs(shear - 1) and abs(two[1] - one[1]) == 1
        assert warning.level == "warning" and warning.code == "DISTORTION_READING_UNDECIDED"
        assert "Fe1 (" in warning.message and "Fe2 (" in warning.message
        offers.append(reading.unsettled.amplitudes)
    np.testing.assert_allclose(offers, np.broadcast_to(offers[0], (41, len(amps))), atol=1e-9)
    assert _mismatch(phase, scale * amps, offers[0]) < 1e-6
    assert np.linalg.norm(offers[0]) < np.linalg.norm(scale * amps)


@pytest.mark.parametrize(("half_edges", "open_"), [(1, False), (3, True)])
@pytest.mark.parametrize("columns", [
    [[2, 0, 0], [0, 1, 0], [0, 0, 1]],
    [[2, 7, 0], [0, 1, 0], [0, 0, 1]],
    [[2, 25, 0], [0, 1, 0], [0, 0, 1]]], ids=["reduced", "b+7a", "b+25a"])
def test_at_the_cubic_half_edge_the_refined_amplitudes_stand(columns, half_edges, open_):
    """Each atom sits half a parent edge (2 Å) along b from its site, so ±2 Å tie: as two
    images of one atom on the reduced cell, and on the skewed ones, whose lattice holds a + b and
    not b, as a second pairing.  At one half edge the parameters
    are one of the two shortest already, so nothing is open; at three they are not, and the
    warning says so."""
    phase, amps, _ = _stated(*_skewed(columns), tolerance=3.0)
    a = amps * (half_edges * A / 2.0) / 0.15  # the statement's own move is 0.15 A an atom
    for nudged in _nudged(a):
        reading = D.fitted_reading(phase, nudged)
        np.testing.assert_array_equal(reading.amplitudes, nudged)
        assert reading.shifted == {}
        assert (reading.unsettled is not None) == open_
        if open_:
            assert set(reading.unsettled.tied) | set(reading.unsettled.swapped) == {0, 1}
            assert _mismatch(phase, nudged, reading.unsettled.amplitudes) < 1e-6


@pytest.mark.parametrize(("e", "settled"), [(0.02, 33), (-0.02, 33), (0.05, 32)])
def test_a_shifted_reading_of_a_p3m1_child_is_the_same_crystal(e, settled):
    """Nearest images taken image by image can break the three-fold, which the child's modes
    cannot follow: 70 of 103 shifted readings (e = 0.02) were another crystal.  Those now leave
    the parameters as they are and offer no vector; the others are still read."""
    phase, amps, _ = _p3m1(e)
    shifted = undecided = 0
    for scale in np.arange(1.0, 60.0, 0.5):
        a = scale * amps
        reading = D.fitted_reading(phase, a)
        if reading.shifted:
            shifted += 1
            assert _mismatch(phase, a, reading.amplitudes) < 1e-6
        if reading.unsettled is not None:
            undecided, last = undecided + 1, a
            np.testing.assert_array_equal(reading.amplitudes, a)
            assert not reading.unsettled.rebuilds and reading.unsettled.amplitudes is None
    assert shifted == settled and undecided > 0
    _, warning, _ = _diagnostics(phase, last)
    assert "do not rebuild the crystal" in warning.message
    assert "set_values" not in warning.suggestion


def test_no_offer_does_not_claim_that_no_shorter_vector_exists():
    """At 58.5 times the P 3 m 1 amplitudes nothing is offered, and moving O by (1, -1, 0) and La
    by one cell along c, which keeps the three-fold and its mirrors, gives the same crystal at
    2.87 A for 19.73 A."""
    phase, amps, vectors = _p3m1(0.02)
    a = 58.5 * amps         # La at z = -0.8775, O at (1.17, -1.17, 0.2925) off their sites
    reading, warning, _ = _diagnostics(phase, a)
    assert reading.unsettled.amplitudes is None
    assert "may exist" in warning.suggestion
    shorter = _moves(vectors, phase, [[0.0, 0.0, -0.1275], [0.17, -0.17, 0.0425]])
    assert _mismatch(phase, a, shorter) < 1e-6
    assert np.linalg.norm(a) == pytest.approx(19.726, abs=1e-3)
    assert np.linalg.norm(shorter) == pytest.approx(2.866, abs=1e-3)


def test_the_tied_images_named_do_not_turn_on_round_off():
    """O moved (1/2, -1/2, 1/8) on the P 3 m 1 child: (0, -1, 0) and (1, 0, 0) each leave 2.795 A.
    More than two pairings tie there, and the pairing round-off took decided the names, one of
    them an image 4.79 A away."""
    phase, _, vectors = _p3m1(0.02)
    a = _moves(vectors, phase, [[0.0, 0.0, -0.375], [0.5, -0.5, 0.125]])
    chol = np.linalg.cholesky(D._cell_metric_from(phase.distortion_modes.reference_cell))
    for nudged in _nudged(a):
        tied = D.fitted_reading(phase, nudged).unsettled.tied
        assert tied == {1: ((0, -1, 0), (1, 0, 0))}
    lengths = [np.linalg.norm((np.array([0.5, -0.5, 0.125]) - n) @ chol) for n in tied[1]]
    np.testing.assert_allclose(lengths, 2.795, atol=1e-3)


def test_the_offered_vector_is_read_as_it_stands():
    """Four like atoms along b moved 6, -1.8, -5.7 and 1.5 A: the nearest images less their mean
    put the last at 2.5 A, past half the 4 A edge, so setting that vector raised a second
    diagnostic.  The offer is followed until nothing changes."""
    parent = rx.Phase(name="p", space_group="P m -3 m", cell=rx.Cell.cubic(A),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    child = rx.Phase(name="c", space_group="P 1", cell=_cell(4 * A, A, A),
                     atoms=[_atom(f"Fe{i + 1}", "Fe", i / 4 + 0.001 * i, 0.002 * i * i, 0.003 * i)
                            for i in range(4)])
    phase, _, vectors = _stated(parent, child, (np.diag([4.0, 1.0, 1.0]), (0, 0, 0)))
    a = _moves(vectors, phase, [[0.0, y / A, 0.0] for y in (6.0, -1.8, -5.7, 1.5)])
    offer = D.fitted_reading(phase, a).unsettled.amplitudes
    assert _mismatch(phase, a, offer) < 1e-6
    again = D.fitted_reading(phase, offer)
    np.testing.assert_array_equal(again.amplitudes, offer)
    assert again.shifted == {} and again.unsettled is None


@pytest.mark.parametrize(("gap", "open_"), [(1e-7, True), (1e-5, False)])
def test_two_images_are_a_tie_within_the_residual_bound_only(gap, open_):
    """The bound is round-off's, not an esd's: images 1e-5 A apart are ranked, 1e-7 A are not."""
    phase, _, vectors = _p1_hexagonal(0.04, -0.04)
    # a step t along [110] off the (1, -1, 0) line splits the tie, in proportion to t
    chol = np.linalg.cholesky(D._cell_metric_from(phase.distortion_modes.reference_cell))

    def split(t):
        d = np.array([0.4 + t, -0.4 + t, 0.0])
        return abs(np.linalg.norm((d - [1, 0, 0]) @ chol) - np.linalg.norm((d + [0, 1, 0]) @ chol))

    t = gap * 1e-3 / split(1e-3)
    assert split(t) == pytest.approx(gap, rel=1e-2)
    a = _moves(vectors, phase, [[-0.4 - t, 0.4 - t, 0.0], [0.4 + t, -0.4 + t, 0.0]])
    reading = D.fitted_reading(phase, a)
    assert (reading.unsettled is not None) == open_ and bool(reading.shifted) != open_


def test_a_statement_at_a_tie_does_not_turn_on_the_last_digit():
    """Fe2 at (0.35, -0.35, 1/2) of a hexagonal child is equally near two images of its site.
    Nearest image alone recorded either of two vectors on a last-digit change; the statement
    keeps the move the coordinates state, 0.35 * 4 * sqrt(3) = 2.425 A, 1.715 A in |A|."""
    stated = [_p1_hexagonal_at(0.35 + k * 1.1e-16) for k in range(-8, 9)]
    np.testing.assert_allclose(stated, np.broadcast_to(stated[0], np.shape(stated)), atol=1e-9)
    assert np.linalg.norm(stated[0]) == pytest.approx(0.35 * 4.0 * np.sqrt(1.5), abs=1e-9)


def _p1_hexagonal_at(x):
    parent = rx.Phase(name="h", space_group="P 6/m m m", cell=_hexagonal(4.0, 4.0),
                      atoms=[_atom("Fe", "Fe", 0, 0, 0)])
    child = rx.Phase(name="c", space_group="P 1", cell=_hexagonal(4.0, 8.0),
                     atoms=[_atom("Fe1", "Fe", 0, 0, 0), _atom("Fe2", "Fe", x, -x, 0.5)])
    return _stated(parent, child, (np.diag([1.0, 1.0, 2.0]), (0, 0, 0)), tolerance=4.0)[1]


@pytest.mark.parametrize("call", [D.mode_amplitudes, D.displacive_statement])
def test_a_refusal_at_a_tie_names_the_tie(call):
    """O on the mirror site (x, -x, z) of a P 3 m 1 child, x = 0.7: the atoms do have their
    group, and the two parent images each is equally near are not on the mirror."""
    parent = rx.Phase(name="k", space_group="P 6/m m m", cell=_hexagonal(5.5, 4.0),
                      atoms=[_atom("La", "La", 0, 0, 0), _atom("O", "O", 0.5, 0, 0)])
    child = rx.Phase(name="c", space_group="P 3 m 1", cell=_hexagonal(5.5, 4.0),
                     atoms=[_atom("La", "La", 0, 0, 0), _atom("O", "O", 0.7, -0.7, 0.02)])
    with pytest.raises(ValueError, match=UNREACHED + ".*equally near two parent images"):
        call(parent, child, (np.eye(3), (0, 0, 0)), tolerance=4.0)


def test_two_atoms_that_could_trade_places_at_equal_cost_are_left_to_the_caller():
    """Fe1 at (1.25, y, 0) and Fe2 at (−0.75, −y, 0) of a 2a child are both equally far from the
    two sites, and no image of either ties: own sites and traded ones give two vectors of one
    length.  Only a second pairing shows it."""
    phase, _, vectors = _stated(*_skewed([[2, 0, 0], [0, 1, 0], [0, 0, 1]]))
    a = _moves(vectors, phase, [[1.25, 0.1, 0.0], [-1.25, -0.1, 0.0]])
    for nudged in _nudged(a):
        reading, warning, _ = _diagnostics(phase, nudged)
        np.testing.assert_array_equal(reading.amplitudes, nudged)
        assert reading.unsettled.tied == {} and reading.unsettled.swapped == (0, 1)
        assert _mismatch(phase, nudged, reading.unsettled.amplitudes) < 1e-6
        assert "a second pairing as short for Fe1, Fe2" in warning.message


@pytest.mark.parametrize("wanted", [
    [[-0.6, -0.4, 0.0], [0.6, 0.4, 0.0]],
    [[0.4, 0.6, 0.0], [-0.4, -0.6, 0.0]],
    None], ids=["one-image", "the-other", "the-offered"])
def test_a_vector_the_caller_chose_among_tied_ones_is_reported_as_it_stands(wanted):
    """Each tied vector, set by the caller, is itself a shortest reading: it is read as given and
    the warning does not come back."""
    phase, amps, vectors = _p1_hexagonal(0.04, -0.04)
    if wanted is None:
        chosen = D.fitted_reading(phase, 20.0 * amps).unsettled.amplitudes
    else:
        chosen = _moves(vectors, phase, wanted)
        assert _mismatch(phase, 20.0 * amps, chosen) < 1e-6
    for a in _nudged(chosen):
        reading = D.fitted_reading(phase, a)
        np.testing.assert_array_equal(reading.amplitudes, a)
        assert reading.shifted == {} and reading.unsettled is None


def test_the_totals_carry_the_warning_and_the_suggestions_vector_settles_it():
    """End to end through ``distortion_totals``: at the tie one warning and the refined block
    norms; with the suggested vector set, no diagnostic."""
    phase, amps, _ = _p1_hexagonal(0.04, -0.04)
    reading, warning, paths = _diagnostics(phase, 20.0 * amps)
    seat = {p: round(v, 12) + 0.0 for p, v in zip(paths, reading.unsettled.amplitudes.tolist())}
    assert "one of several" in warning.suggestion
    assert repr(seat) in warning.suggestion and "e-32" not in warning.suggestion
    for values, codes in ((dict(zip(paths, (20.0 * amps).tolist())),
                           ["DISTORTION_READING_UNDECIDED"]), (seat, [])):
        found: list = []
        # with no covariance the table is only asked whether the parent cell is a parameter
        totals = R.distortion_totals(SimpleNamespace(_paths={}), None,
                                     rx.Structure(phases=[phase]), values, diagnostics=found)
        assert [d.code for d in found] == codes
        assert np.sqrt(sum(b.a_tau ** 2 for b in totals)) == pytest.approx(
            np.linalg.norm(list(values.values())), abs=1e-9)
