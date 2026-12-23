"""The displacive candidates of a parent with their mode bases in Å (WP-1419).

:func:`~rietx.crystallography.magnetic.isotropy.distortion_candidates` wraps
``candidates(kind="displacive")`` and hands each child to
:func:`~rietx.crystallography.representation.distortion.distortion_basis`.
What is pinned, and against what:

* **The children.**  A cubic perovskite's R4+ tilt (a,0,0) → I4/mcm,
  (a,a,0) → Imma, (a,a,a) → R-3c, as Howard & Stokes (1998), *Acta Cryst.*
  B54, 782, Table 1 list them.  B cation at the origin, so the tilt is R4+
  (Campbell et al. 2006 § 4.7); this package labels it S10 at R.  The Γ4−
  (S9 at Γ) children (a,0,0) → P4mm, (a,a,a) → R3m, (a,a,0) → Amm2 are not
  in that tilt paper: they are the point groups m-3m leaves a polar vector
  along [100], [111] and [110] (4mm, 3m, mm2), on the parent's lattice.
* **(P, p).**  The child's own operations are symmetries of the parent's
  atoms displaced along its modes, in the child cell; an origin moved by half
  a parent cell is refused by C1's subgroup check (the positive arm).
* **Driving and rest.**  Σ n_modes is the child's free coordinates,
  counted from its Wyckoff positions, and a generic displacement allowed by
  the child's symmetry is reached completely (residual 1e-10), which a basis
  of the driving irrep alone does not do.
* **The unit and the LaMnO₃ match.**  The I4/mcm tilt's mode moves each O
  of the half cell by ½ Å per Å of amplitude (four movers per primitive cell),
  and the Imma candidate's R4+ mode, carried onto the shipped Pnma fixture,
  measures exactly the R4+ amplitude :func:`mode_amplitudes` gives there.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import gemmi
import numpy as np
import pytest
import spglib

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.magnetic import isotropy as I
from rietx.crystallography.representation import distortion as D
from rietx.crystallography.symmetry import resolve_group, site_orbit
from rietx.crystallography.wyckoff import (
    coordinate_basis,
    floating_origin_basis,
    stabilizer_rotations,
)

pytestmark = pytest.mark.xdist_group("distortion-candidates")  # module fixtures built once

DATA = Path(__file__).parent / "data"
P_ = rx.Parameter
K_R = (Fraction(1, 2),) * 3
K_GAMMA = (Fraction(0),) * 3
LAMNO3_P = [[1, 0, -1], [0, 2, 0], [1, 0, 1]]
LAMNO3_ORIGIN = [0.5, 0.0, 0.5]


def _atom(label, species, x, y, z):
    return rx.Atom(label=label, species=species, x=P_(value=x), y=P_(value=y), z=P_(value=z))


def _perovskite(a):
    return rx.Phase(name="cubic", space_group="P m -3 m", cell=rx.Cell.cubic(a), atoms=[
        _atom("Mn", "Mn", 0, 0, 0), _atom("La", "La", 0.5, 0.5, 0.5),
        _atom("O", "O", 0.5, 0, 0)])


@pytest.fixture(scope="module")
def lamno3():
    """The Pnma fixture decomposed by C1 at its own Γ-average, and that cubic edge."""
    child = structure_from_cif(DATA / "gsas2_bt1_lamno3.cif").phases[0]
    dec = D.mode_amplitudes(_perovskite(3.9), child, (LAMNO3_P, LAMNO3_ORIGIN),
                            reference="average")
    big = np.array(LAMNO3_P, dtype=float)
    inv = np.linalg.inv(big)
    g_parent = inv.T @ dec.basis.metric @ inv
    return dec, float(np.sqrt(g_parent[0, 0]))


@pytest.fixture(scope="module")
def at_r(lamno3):
    """Every R-point candidate the O site carries, at LaMnO₃'s reference scale."""
    _, a = lamno3
    parent = _perovskite(a)
    return parent, I.distortion_candidates(parent, K_R, sites=["O"])


@pytest.fixture(scope="module")
def at_gamma():
    parent = _perovskite(3.9)
    return parent, I.distortion_candidates(parent, K_GAMMA, sites="Mn")


def _number(candidate) -> int:
    return gemmi.find_spacegroup_by_name(candidate.child_group).number


def _one(cands, irrep, number):
    hits = [c for c in cands if c.irrep == irrep and _number(c) == number]
    assert len(hits) == 1, [(c.label, c.child_group) for c in cands]
    return hits[0]


def _free_coordinates(phase) -> int:
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    n = sum(len(coordinate_basis(stabilizer_rotations(
        group, np.array([a.x.value, a.y.value, a.z.value])))) for a in phase.atoms)
    return n - len(floating_origin_basis(group))


def _displaced(child, rng, scale=0.01):
    """The child with every atom moved generically inside its own site symmetry."""
    group = resolve_group(child.space_group, child.symmetry_operations)
    atoms = []
    for atom in child.atoms:
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        for vector in coordinate_basis(stabilizer_rotations(group, xyz)):
            xyz = xyz + scale * rng.standard_normal() * np.asarray(vector, float)
        atoms.append(atom.model_copy(update={
            "x": P_(value=float(xyz[0])), "y": P_(value=float(xyz[1])),
            "z": P_(value=float(xyz[2]))}))
    return child.model_copy(update={"atoms": atoms})


# --------------------------------------------------------------------------
# the children
# --------------------------------------------------------------------------

def test_the_perovskite_tilt_and_polar_children(at_r, at_gamma):
    """R4+ (S10): I4/mcm, R-3c, Imma (Howard & Stokes 1998, Table 1); Γ4− (S9): P4mm, R3m, Amm2.

    The Γ4− three are not in Howard & Stokes 1998, which lists tilts only:
    they are the stabilisers of a polar vector along [100], [111], [110] in m-3m.
    """
    _, r = at_r
    _, g = at_gamma
    tilt = {_number(c) for c in r if c.irrep == "S10" and "rank 1" in c.direction}
    assert tilt == {140, 167, 74}
    polar = {_number(c) for c in g if c.irrep == "S9" and "rank 1" in c.direction}
    assert polar == {99, 160, 38}
    for c in (*r, *g):
        assert c.driving.isotropy_group.endswith(f"({_number(c)})"), c.label
        assert c.basis.child_group == c.child_group
        assert c.candidate.kind == "displacive"


def test_each_basis_is_complete(at_r, at_gamma):
    """Σ n_modes equals the child's free coordinates, from its Wyckoff positions."""
    for _, cands in (at_r, at_gamma):
        for c in cands:
            assert c.basis.n_modes == _free_coordinates(c.child), c.label
            big, _ = c.transform
            assert len(c.basis.positions) == round(5 * abs(np.linalg.det(big))), c.label
            assert sum(len(site_orbit(resolve_group(c.child_group, None), np.array(
                [a.x.value, a.y.value, a.z.value])).images) for a in c.child.atoms) == len(
                c.basis.positions), c.label


def test_the_rest_of_the_irreps_are_returned(at_r):
    """R4+ (a,a,0) → Imma carries R5+ (S8, two modes) as one of its `rest`, per Table 13."""
    _, r = at_r
    imma = _one(r, "S10", 74)
    assert imma.driving.irrep == "S10" and imma.driving.n_modes == 1
    assert [(s.irrep, s.n_modes, s.isotropy_group) for s in imma.rest] == [
        ("S8", 2, "Imma (74)")]
    i4mcm = _one(r, "S10", 140)
    assert i4mcm.rest == ()


def test_a_generic_child_displacement_is_reached_completely(at_r, at_gamma):
    """Every candidate's basis spans its child: a symmetry-allowed field leaves 1e-10.

    The positive arm: the same field projected on the driving irrep alone
    leaves a residual wherever the child has further irreps.
    """
    rng = np.random.default_rng(7)
    with_secondary = 0
    for parent, cands in (at_r, at_gamma):
        for c in cands:
            moved = _displaced(c.child, rng)
            dec = D.mode_amplitudes(parent, moved, c.transform)
            assert [r.irrep for r in dec.rows] == [x.irrep for x in c.basis.components]
            assert dec.residual < 1e-10 * max(dec.total, 1.0), c.label
            assert sum(r.amplitude ** 2 for r in dec.rows) == pytest.approx(
                dec.total ** 2, rel=1e-10)
            primary = dec.rows[c._driving_index].amplitude
            if c.rest:
                with_secondary += 1
                assert dec.total ** 2 - primary ** 2 > 1e-8, c.label
    assert with_secondary >= 5


# --------------------------------------------------------------------------
# (P, p)
# --------------------------------------------------------------------------

def test_the_child_group_is_the_symmetry_of_the_displaced_child(at_r, at_gamma):
    """spglib reads exactly the stated group off the displaced child, in its own cell."""
    rng = np.random.default_rng(11)
    for _, cands in (at_r, at_gamma):
        for c in cands:
            moved = _displaced(c.child, rng)
            group = resolve_group(moved.space_group, None)
            positions, types = [], []
            for n, atom in enumerate(moved.atoms):
                xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
                for image in site_orbit(group, xyz).images:
                    positions.append(np.asarray(image, float) % 1.0)
                    types.append(n)
            lattice = np.linalg.cholesky(c.basis.metric)
            data = spglib.get_symmetry_dataset((lattice, positions, types), symprec=1e-4)
            assert data.number == _number(c), c.label
            assert len(data.rotations) == len(list(gemmi.find_spacegroup_by_name(
                c.child_group).operations())), c.label


def test_a_wrong_origin_is_refused(at_r):
    """The positive arm for p: half a parent cell off, C1's subgroup check refuses."""
    parent, r = at_r
    for c in (_one(r, "S10", 140), _one(r, "S10", 74), _one(r, "S10", 167)):
        big, small = c.transform
        dec = D.mode_amplitudes(parent, _displaced(c.child, np.random.default_rng(3)),
                                (big, small))
        assert dec.residual < 1e-10
        with pytest.raises(ValueError, match="CHILD_NOT_A_SUBGROUP|CHILD_ATOMS_UNPAIRED"):
            D.mode_amplitudes(parent, c.child, (big, small + np.array([0.5, 0, 0])))


# --------------------------------------------------------------------------
# the unit, and the match with C1 on LaMnO₃
# --------------------------------------------------------------------------

def test_the_i4mcm_tilt_is_normalised_over_half_its_cell(at_r, lamno3):
    """R4+ (a,0,0): each O that moves goes ½ Å per Å, eight per I-centred cell.

    Over the conventional cell the norm would be √2, so the movers would go
    1/√8 Å; and a planted amplitude comes back from C1's decomposition.
    """
    parent, r = at_r
    _, a = lamno3
    c = _one(r, "S10", 140)
    big, small = c.transform
    assert c.basis.lattice_points == 2
    assert abs(np.linalg.det(big)) == pytest.approx(4)
    (vector,) = c.driving.vectors
    lengths = np.sqrt(np.einsum("ni,ij,nj->n", vector, c.basis.metric, vector))
    moving = lengths > 1e-9
    assert moving.sum() == 8
    assert np.allclose(lengths[moving], 0.5, atol=1e-12)
    assert {c.basis.species[i] for i in np.flatnonzero(moving)} == {"O"}

    amplitude = 0.137
    moved = c.child.model_copy(deep=True)
    pos = {tuple(np.round(p, 9)): v for p, v in zip(c.basis.positions, vector)}
    atoms = []
    for atom in moved.atoms:
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        xyz = xyz + amplitude * pos[tuple(np.round(xyz % 1.0, 9))]
        atoms.append(atom.model_copy(update={
            "x": P_(value=float(xyz[0])), "y": P_(value=float(xyz[1])),
            "z": P_(value=float(xyz[2]))}))
    dec = D.mode_amplitudes(parent, moved.model_copy(update={"atoms": atoms}), c.transform)
    (row,) = dec.rows
    assert abs(row.amplitude) == pytest.approx(amplitude, abs=1e-12)


def _parent_field(basis, vectors):
    """Positions and displacements in parent fractions: r = P·x + p, u = P·v."""
    big, small = basis.transform
    return basis.positions @ big.T + small, vectors @ big.T


def test_the_imma_tilt_measures_the_pnma_fixtures_r4_amplitude(at_r, lamno3):
    """C1's Pnma R4+ (S10) row is 1.194 Å; the Imma candidate's mode gives it exactly.

    Pnma is not a single-k candidate (it needs R4+ and M3+ together), so the
    match is made on the irrep the two share.  The candidate's mode is carried
    onto the Pnma reference cell by each of the 48 parent operations (the
    domains); in the matching one it lies in Pnma's one-mode R4+ subspace, so
    its projection is that row's amplitude, and in the others it is smaller.
    The norm over the Pnma cell, twice the Imma primitive cell, is √2.
    """
    dec, _ = lamno3
    _, r = at_r
    imma = _one(r, "S10", 74)
    (row,) = [x for x in dec.rows if x.irrep == "S10" and x.k == ("1/2", "1/2", "1/2")]
    assert row.isotropy_group == "Imma (74)" and row.n_modes == 1

    pnma_r, pnma_u = _parent_field(dec.basis, dec.displacements)
    cand_r, (cand_v,) = _parent_field(imma.basis, imma.driving.vectors)
    big_c = imma.transform[0]
    inv_c = np.linalg.inv(big_c)
    p_inv = np.linalg.inv(np.array(LAMNO3_P, float))
    g_parent = p_inv.T @ dec.basis.metric @ p_inv
    projections = []
    for op in gemmi.SpaceGroup("P m -3 m").operations():
        rot = np.array(op.rot, float) / 24
        tran = np.array(op.tran, float) / 24
        w = np.zeros_like(pnma_u)
        for i, x in enumerate(pnma_r):
            source = np.linalg.solve(rot, x - tran)
            d = (source - cand_r) @ inv_c.T
            d -= np.rint(d)
            (j,) = np.flatnonzero(np.all(np.abs(d) < 1e-6, axis=1))
            w[i] = rot @ cand_v[j]
        norm2 = float(np.einsum("ni,ij,nj->", w, g_parent, w))
        assert norm2 == pytest.approx(2.0, abs=1e-10)
        projections.append(abs(float(np.einsum("ni,ij,nj->", pnma_u, g_parent, w)))
                           / np.sqrt(norm2))
    assert max(projections) == pytest.approx(row.amplitude, abs=1e-9)
    assert row.amplitude == pytest.approx(1.194, abs=5e-4)
    assert min(projections) < 0.9 * row.amplitude


def test_unknown_sites_are_refused(at_gamma):
    parent, _ = at_gamma
    with pytest.raises(ValueError, match="not atoms"):
        I.distortion_candidates(parent, K_GAMMA, sites=["Fe"])


def test_each_direction_is_listed_once_with_every_site_that_carries_it():
    """Γ4− (S9) lives on all three sites; it is one candidate per direction, not three."""
    parent = _perovskite(3.9)
    cands = I.distortion_candidates(parent, K_GAMMA)
    labels = [c.label for c in cands]
    assert len(labels) == len(set(labels))
    polar = [c for c in cands if c.irrep == "S9"]
    assert len(polar) == 6
    assert all(c.sites == ("Mn", "La", "O") for c in polar)
    assert {c.sites for c in cands if c.irrep == "S7"} == {("O",)}


# --------------------------------------------------------------------------
# review round 1 (#996): spellings of k, shared sites, the merge, the names
# --------------------------------------------------------------------------

@pytest.mark.parametrize("spelling", [
    (Fraction(-1, 2),) * 3,
    (Fraction(3, 2), Fraction(1, 2), Fraction(1, 2)),
], ids=["minus-R", "three-halves"])
def test_an_equivalent_spelling_of_k_gives_the_same_candidates(at_r, spelling):
    """(−½,−½,−½) and (3/2,½,½) are the R point: same list, and each driving irrep found."""
    _, expected = at_r
    cands = I.distortion_candidates(_perovskite(3.9), spelling, sites=["O"])
    assert [c.label.split(" ", 1)[0] for c in cands] == [
        c.label.split(" ", 1)[0] for c in expected]
    assert [c.child_group for c in cands] == [c.child_group for c in expected]
    assert all(c.driving.irrep == c.irrep for c in cands)


def test_a_shared_site_gets_the_documented_refusal():
    """La and Sr on one site: the refusal that exists for it, not "this is a bug"."""
    parent = rx.Phase(name="mixed", space_group="P m -3 m", cell=rx.Cell.cubic(3.9), atoms=[
        _atom("La", "La", 0.5, 0.5, 0.5), _atom("Sr", "Sr", 0.5, 0.5, 0.5),
        _atom("Mn", "Mn", 0, 0, 0), _atom("O", "O", 0.5, 0, 0)])
    with pytest.raises(ValueError, match="share one site"):
        I.distortion_candidates(parent, K_R, sites=["O"])
    # the positive arm: the same atoms on distinct sites are accepted
    separate = parent.model_copy(update={"atoms": [parent.atoms[0], *parent.atoms[2:]]})
    assert I.distortion_candidates(separate, K_GAMMA, sites=["Mn"])


def test_sites_merged_under_one_label_must_carry_one_group(monkeypatch):
    """Γ4− on three sites is one candidate per direction; a label with two groups raises."""
    parent = _perovskite(3.9)
    assert I.distortion_candidates(parent, K_GAMMA, sites=["Mn", "La"])
    counter = iter(range(10 ** 6))
    monkeypatch.setattr(I, "_group_signature", lambda candidate: next(counter))
    with pytest.raises(RuntimeError, match="one direction label but different isotropy"):
        I.distortion_candidates(parent, K_GAMMA, sites=["Mn", "La"])


def test_driving_is_the_built_from_irrep_and_primary_is_the_isotropy_test(at_r):
    """Imma's S8 is in `rest` although its own isotropy group is the child's (`primary`)."""
    _, r = at_r
    imma = _one(r, "S10", 74)
    (other,) = imma.rest
    assert other.irrep == "S8" and other.isotropy_group == "Imma (74)"
    assert other.primary is True
    assert imma.driving.irrep == imma.irrep == "S10"
    assert not hasattr(imma, "primary") and not hasattr(imma, "secondary")


# --------------------------------------------------------------------------
# review round 2 (#996): the probe's tolerance, scale and seed decide no child
# --------------------------------------------------------------------------

K_X = (Fraction(0), Fraction(0), Fraction(1, 2))
K_M = (Fraction(1, 2), Fraction(1, 2), Fraction(0))
#: Seeds whose *first* draw keeps an accidental operation of S6(a,b) at R on
#: the O site (5 of seeds 0-199 do, 55, 83, 111, 167 and 198; at Γ on Mn
#: none): a single-draw probe refused that child as ``DISTORTION_CHILD_LARGER``.
#: The draws are in the magnetic cell, which #1197 made right-handed; in the
#: left-handed one the seeds were 142 and 194 (4 of 0-199).
UNLUCKY_SEEDS = (55, 83)
#: The one seed of 0-379 whose first draw keeps an accidental operation at M
#: (S10(a,b), all sites; review round 3 found 41 of 0-79 in the left-handed
#: cell before #1197, and in the right-handed one none of 0-79 does).
UNLUCKY_SEED_AT_M = 291


def _setting(cands):
    """What the probe decides, per candidate: the child's group, (P, p) and its atoms.

    A refused candidate reads as its refusal's code, so a refusal fails a
    comparison with a stated child.
    """
    return [(c.label, c.refusal.code) if c.refusal is not None else
            (c.label, c.child_group, np.asarray(c.transform[0]).tolist(),
             np.asarray(c.transform[1]).tolist(),
             [(a.label, a.x.value, a.y.value, a.z.value) for a in c.child.atoms])
            for c in cands]


@pytest.fixture(scope="module")
def at_x_and_m():
    parent = _perovskite(3.9)
    return parent, {k: I.distortion_candidates(parent, k) for k in (K_X, K_M)}


def _every_call(at_r, at_gamma, at_x_and_m):
    """The suite's calls, Γ, R, X and M, each with the answer at the shipped probe."""
    (r_parent, r), (g_parent, g), (xm_parent, xm) = at_r, at_gamma, at_x_and_m
    return [(r_parent, K_R, ["O"], r), (g_parent, K_GAMMA, "Mn", g),
            *((xm_parent, k, None, cands) for k, cands in xm.items())]


@pytest.mark.parametrize("probe", [
    {"_PROBE_SYMPREC": 1e-6}, {"_PROBE_RMS": 0.01}, {"_PROBE_RMS": 0.2},
], ids=["symprec-1e-6", "rms-0.01", "rms-0.2"])
def test_the_probe_tolerance_and_scale_decide_no_child(at_r, at_gamma, at_x_and_m,
                                                       monkeypatch, probe):
    """A tolerance 1000× tighter, or a field 5× smaller or 4× larger: the same children.

    The bound on ``_PROBE_SYMPREC`` and ``_PROBE_RMS``: the operation check fixes
    an answered child's group, and this pins the refusal path, a false
    ``DISTORTION_CHILD_LARGER`` (any refusal or raise fails the test) on every call.
    """
    for name, value in probe.items():
        monkeypatch.setattr(I, name, value)
    for parent, k, sites, expected in _every_call(at_r, at_gamma, at_x_and_m):
        assert _setting(I.distortion_candidates(parent, k, sites=sites)) == _setting(expected)


def test_a_tolerance_at_the_probe_scale_finds_extra_operations(at_gamma, monkeypatch):
    """The positive arm: past the field's rms, spglib keeps the parent's 48 operations.

    The three low-symmetry children (Cm twice and P1, 2, 2 and 1 operations)
    keep more on every draw, some draw keeping all 48, so each is refused as
    ``DISTORTION_CHILD_LARGER``; it is still returned, beside the three
    children (P4mm, R3m, Amm2) a later draw states.
    """
    parent, expected = at_gamma
    monkeypatch.setattr(I, "_PROBE_SYMPREC", 4 * I._PROBE_RMS)
    cands = I.distortion_candidates(parent, K_GAMMA, sites="Mn")
    assert [c.label for c in cands] == [c.label for c in expected]
    refused = [c for c in cands if c.refusal is not None]
    assert sorted(c.refusal.operations for c in refused) == [1, 2, 2]
    for c in refused:
        assert c.refusal.code == "DISTORTION_CHILD_LARGER", c.refusal.message
        assert len(c.refusal.draws) == I._PROBE_DRAWS and 48 in c.refusal.draws
        assert all(n > c.refusal.operations for n in c.refusal.draws), c.refusal.draws
        assert "cannot realise" in c.refusal.message
    assert sorted(_number(c) for c in cands if c.refusal is None) == [38, 99, 160]


def _isotropy(basis):
    """What the mode probe decides, per component: its isotropy group and ``primary``."""
    return [(c.k, c.irrep, c.isotropy_group, c.primary) for c in basis.components]


@pytest.mark.parametrize("probe", [
    {"_PROBE_SYMPREC": 1e-6}, {"_PROBE_SYMPREC": 2e-3},
    {"_PROBE_AMPLITUDE": 0.02}, {"_PROBE_AMPLITUDE": 0.5},
], ids=["symprec-1e-6", "symprec-2e-3", "amplitude-0.02", "amplitude-0.5"])
def test_the_mode_probe_tolerance_and_scale_decide_no_isotropy_group(
        at_r, at_gamma, at_x_and_m, monkeypatch, probe):
    """A tolerance 1000× tighter or 2× looser, a probe 2.5× smaller or 10× larger: the same groups.

    A bound on ``distortion._PROBE_SYMPREC`` and ``_PROBE_AMPLITUDE`` for these
    children of one perovskite, 5 or 10 atoms a primitive cell: every component
    of their bases keeps its isotropy group and its ``primary`` flag.  The
    window is narrow on one side: at 3e-3 Å, or at 0.01 Å, an R-point component
    reads a supergroup (the next test).  It is no bound for a larger child (the
    test after that).
    """
    for name, value in probe.items():
        monkeypatch.setattr(D, name, value)
    for parent, _k, _sites, cands in _every_call(at_r, at_gamma, at_x_and_m):
        for c in cands:
            if c.refusal is None:
                assert _isotropy(D.distortion_basis(parent, c.child, c.transform)) == \
                    _isotropy(c.basis), c.label


@pytest.mark.parametrize("probe", [
    {"_PROBE_SYMPREC": 3e-3}, {"_PROBE_AMPLITUDE": 0.01},
], ids=["symprec-3e-3", "amplitude-0.01"])
def test_a_mode_probe_tolerance_near_its_scale_reads_a_supergroup(at_r, monkeypatch, probe):
    """The positive arm: the S6 (a,b) child's own S6 component reads I4/mmm, not Fmmm.

    Over the sweep of these children (amplitude 0.01-0.2 Å, tolerance
    1e-4-1e-2 Å) every group held up to a tolerance of 5 % of the probe
    amplitude, and this child was among the first to move, from 6 %.
    """
    parent, cands = at_r
    child = next(c for c in cands if c.label == "S6(a,b)")
    assert ("S6", "Fmmm (69)") in [(c.irrep, c.isotropy_group) for c in child.basis.components]
    for name, value in probe.items():
        monkeypatch.setattr(D, name, value)
    moved = D.distortion_basis(parent, child.child, child.transform)
    assert ("S6", "I4/mmm (139)") in [(c.irrep, c.isotropy_group) for c in moved.components]


def test_the_mode_probe_window_narrows_as_the_child_grows(monkeypatch):
    """A 2×2×2 child (40 atoms): right at the shipped probe, a supergroup at 2e-3 Å.

    A mode is normalised over the primitive cell, so the probe moves each atom
    by about 1/√N of its amplitude while spglib's tolerance stays per atom.
    The tolerance the small children bear is already too loose here.
    """
    parent = _perovskite(3.9)
    child = rx.Phase(name="2x2x2", space_group="P m m m", cell=rx.Cell.cubic(7.8),
                     atoms=[_atom("Mn", "Mn", 0, 0, 0)])  # a basis reads the group and cell only
    transform = (np.diag([2.0, 2.0, 2.0]), np.zeros(3))
    half = ("1/2", "1/2", "1/2")

    def groups(symprec):
        monkeypatch.setattr(D, "_PROBE_SYMPREC", symprec)
        return [(c.k, c.irrep, c.isotropy_group)
                for c in D.distortion_basis(parent, child, transform).components]

    shipped = groups(D._PROBE_SYMPREC)
    assert (half, "S6", "Fmmm (69)") in shipped
    assert groups(1e-6) == shipped
    assert (half, "S6", "I4/mmm (139)") in groups(2e-3)


@pytest.mark.parametrize("seed", [1, 2026, *UNLUCKY_SEEDS, UNLUCKY_SEED_AT_M])
def test_the_probe_seed_decides_no_child(at_r, at_gamma, at_x_and_m, monkeypatch, seed):
    """Other seeds, three whose first draw is unlucky: the same children, P, p, atoms at Γ, R, X, M."""
    monkeypatch.setattr(I, "_PROBE_SEED", seed)
    for parent, k, sites, expected in _every_call(at_r, at_gamma, at_x_and_m):
        assert _setting(I.distortion_candidates(parent, k, sites=sites)) == _setting(expected)


@pytest.mark.parametrize(("parent_from", "k", "sites", "seed", "label"), [
    ("at_r", K_R, ["O"], UNLUCKY_SEEDS[0], "S6(a,b)"),
    ("at_x_and_m", K_M, None, UNLUCKY_SEED_AT_M, "S10(a,b)"),
], ids=["R", "M"])
def test_one_unlucky_draw_does_not_refuse_a_child(request, monkeypatch, parent_from, k, sites,
                                                  seed, label):
    """The positive arm of the seed test: with a single draw, an unlucky seed refuses a child."""
    parent, _ = request.getfixturevalue(parent_from)
    monkeypatch.setattr(I, "_PROBE_SEED", seed)
    monkeypatch.setattr(I, "_PROBE_DRAWS", 1)
    refused = _refused(I.distortion_candidates(parent, k, sites=sites))
    assert [(name, code) for name, code, _ in refused] == [(label, "DISTORTION_CHILD_LARGER")]


# --------------------------------------------------------------------------
# #996 follow-ups (review rounds 1-3): the refusal's code, and one refusal
# no longer costs the call its other candidates
# --------------------------------------------------------------------------

def _parent_group(parent):
    return resolve_group(parent.space_group, parent.symmetry_operations)


def _refused(cands):
    return [(c.label, c.refusal.code, c.refusal.draws) for c in cands if c.refusal is not None]


def test_a_stated_child_carries_no_refusal(at_r, at_gamma, at_x_and_m):
    """The positive arm of the refusal record: every child the suite states has none."""
    for _parent, _k, _sites, cands in _every_call(at_r, at_gamma, at_x_and_m):
        assert cands and all(c.refusal is None and c.child is not None for c in cands)


def test_fewer_operations_than_the_group_is_not_reported_as_more(at_gamma):
    """A draw keeping fewer operations than the isotropy group is a tolerance miss.

    The probe's lattice is the parent's cell with its group's ties imposed
    (``distortion_candidates`` refuses a cell they do not hold).  Handing the
    probe instead a metric whose c is 1.3 % longer than a gives spglib a
    tetragonal lattice for the R3m child at Γ, which the field (rms 0.05 Å,
    50× the tolerance) cannot hide: spglib keeps fewer than the group's 6
    operations on every draw.  On main this read as
    ``DISTORTION_CHILD_LARGER`` ("these atoms cannot realise the direction's
    group"), which points the user the wrong way (review round 1).
    """
    parent, cands = at_gamma
    rhombohedral = [c for c in cands if _number(c) == 160]  # R3m, Γ4− (a,a,a)
    assert len(rhombohedral) == 1, [(c.label, c.child_group) for c in cands]
    a = parent.cell.a.value
    untied = np.diag([a * a, a * a, (1.013 * a) ** 2])
    with pytest.raises(ValueError) as info:
        I._standard_child(parent, _parent_group(parent), rhombohedral[0].candidate, untied)
    message = str(info.value)
    assert message.startswith("DISTORTION_CHILD_SMALLER: "), message
    assert "cannot realise" not in message
    refusal = info.value.refusal
    assert refusal.code == "DISTORTION_CHILD_SMALLER" and refusal.operations == 6
    assert len(refusal.draws) == I._PROBE_DRAWS
    assert all(n is not None and n < 6 for n in refusal.draws), refusal.draws


def test_one_refused_candidate_leaves_the_others(at_r, monkeypatch):
    """A refused child comes back as a refusal beside the others, not as an abort.

    One draw at seed 55 refuses S6(a,b) at R on O (review round 2's unlucky
    seed was 142, before #1197 made the magnetic cell right-handed).  On main
    that raised, and the call lost its 15 other candidates.
    """
    parent, expected = at_r
    monkeypatch.setattr(I, "_PROBE_SEED", UNLUCKY_SEEDS[0])
    monkeypatch.setattr(I, "_PROBE_DRAWS", 1)
    cands = I.distortion_candidates(parent, K_R, sites=["O"])
    assert [c.label for c in cands] == [c.label for c in expected]
    ((label, code, draws),) = _refused(cands)
    assert (label, code) == ("S6(a,b)", "DISTORTION_CHILD_LARGER")
    (refused,) = [c for c in cands if c.refusal is not None]
    assert draws == (16,) and refused.refusal.operations == 8
    assert refused.child is None and refused.child_group is None and refused.basis is None
    assert refused.refusal.message.startswith("DISTORTION_CHILD_LARGER: ")
    with pytest.raises(ValueError, match="DISTORTION_CHILD_LARGER"):
        refused.driving  # noqa: B018 - a refused candidate has no basis to read
    stated = [c for c in cands if c.refusal is None]
    assert _setting(stated) == _setting([c for c in expected if c.label != "S6(a,b)"])


def _scripted_draws(monkeypatch, script):
    """spglib's answer to the probe's draws, draw by draw, from ``script``.

    The real path cannot be steered into a mixed sequence, so the probe's own
    call (and only that one: ``distortion_basis`` calls spglib too) is
    replaced: ``"more"`` and ``"fewer"`` answer the true dataset with twice
    the operations or one fewer, ``"none"`` raises spglib's own refusal.
    """
    import sys
    from types import SimpleNamespace

    from spglib.error import SpglibError

    real = spglib.get_symmetry_dataset
    calls = []

    def scripted(cell, *args, **kwargs):
        data = real(cell, *args, **kwargs)
        if sys._getframe(1).f_code.co_name != "_standard_child":
            return data
        outcome = script[len(calls) % len(script)]
        calls.append(outcome)
        n = len(data.rotations)
        if outcome == "none":
            raise SpglibError("scripted: no space group")
        return SimpleNamespace(rotations=np.zeros((2 * n if outcome == "more" else n - 1, 3, 3)))

    monkeypatch.setattr(spglib, "get_symmetry_dataset", scripted)
    return calls


@pytest.mark.parametrize(("script", "code"), [
    (("more", "none", "none"), "DISTORTION_CHILD_LARGER"),     # round 3's case
    (("none", "more", "none"), "DISTORTION_CHILD_LARGER"),
    (("fewer", "none", "none"), "DISTORTION_CHILD_SMALLER"),
    (("more", "fewer", "none"), "DISTORTION_CHILD_SMALLER"),
    (("fewer", "more", "more"), "DISTORTION_CHILD_SMALLER"),
    (("more", "more", "more"), "DISTORTION_CHILD_LARGER"),      # every draw agrees
    (("fewer", "fewer", "fewer"), "DISTORTION_CHILD_SMALLER"),
    (("none", "none", "none"), "DISTORTION_CHILD_UNIDENTIFIED"),
    (("none", "none", "more"), "DISTORTION_CHILD_LARGER"),      # the last draw, as on main
], ids=lambda v: "-".join(v) if isinstance(v, tuple) else None)
def test_the_code_comes_from_every_draw_not_the_last(at_gamma, monkeypatch, script, code):
    """When every draw fails, the code reads all of them, and the message names each.

    Review round 3: draw 1 keeping extra operations and draw 3 refused by
    spglib raised ``DISTORTION_CHILD_UNIDENTIFIED`` on main, from the last draw
    alone.  The scripted draws replace spglib's answer to the probe only.
    """
    parent, cands = at_gamma
    target = cands[0]
    calls = _scripted_draws(monkeypatch, script)
    with pytest.raises(ValueError) as info:
        I._standard_child(parent, _parent_group(parent), target.candidate)
    assert calls == list(script)
    message = str(info.value)
    assert message.startswith(f"{code}: "), message
    refusal = info.value.refusal
    assert refusal.code == code and len(refusal.draws) == 3
    for i, outcome in enumerate(script):
        n = refusal.draws[i]
        assert (n is None) == (outcome == "none")
        assert outcome == "none" or (n > refusal.operations) == (outcome == "more")
        assert f"draw {i + 1} " in message


# --------------------------------------------------------------------------
# #806 follow-up: the child's setting is read by the one standardiser the
# package has, ``subgroups``' exact (P, p) check (WP-1919, #1189)
# --------------------------------------------------------------------------

#: Every child the suite states (Γ on Mn, R on O, X and M on every site), as
#: main d35ffeda7's float route gave it before the switch: label, symbol,
#: P (rows) and p, r_parent = P·r_child + p.
MAIN_FLOAT_SETTINGS = [
    ("G", "S9(rank 1)#1", "P 4 m m", "1 0 0; 0 1 0; 0 0 1", "0 0 0"),
    ("G", "S9(rank 1)#2", "R 3 m:H", "1 0 1; -1 1 1; 0 -1 1", "0 0 0"),
    ("G", "S9(rank 1)#3", "A m m 2", "0 1 1; 0 1 -1; -1 0 0", "0 0 0"),
    ("G", "S9(rank 2)#1", "P 1 m 1", "1 0 0; 0 0 1; 0 -1 0", "0 0 0"),
    ("G", "S9(rank 2)#2", "C 1 m 1", "1 -1 0; 1 1 0; 0 0 1", "0 0 0"),
    ("G", "S9(a,b,c)", "P 1", "1 0 0; 0 1 0; 0 0 1", "0 0 0"),
    ("R", "S4(a)", "F m -3 m", "2 0 0; 0 2 0; 0 0 -2", "0 0 0"),
    ("R", "S6(rank 1)#1", "I 4/m m m", "1 1 0; -1 1 0; 0 0 -2", "0 0 0"),
    ("R", "S6(rank 1)#2", "I 4/m c m", "1 1 0; -1 1 0; 0 0 -2", "1/2 1/2 0"),
    ("R", "S6(a,b)", "F m m m", "0 2 0; 0 0 -2; 2 0 0", "0 0 0"),
    ("R", "S8(rank 1)#1", "I 4/m m m", "1 1 0; -1 1 0; 0 0 -2", "1/2 1/2 0"),
    ("R", "S8(rank 1)#2", "R -3 m:H", "0 1 2; 1 -1 2; -1 0 2", "0 0 0"),
    ("R", "S8(rank 1)#3", "I m m a", "1 0 1; 1 0 -1; 0 -2 0", "0 0 0"),
    ("R", "S8(rank 2)#1", "C 1 2/m 1", "2 0 -1; 0 0 1; 0 2 0", "1/2 0 1/2"),
    ("R", "S8(rank 2)#2", "C 1 2/m 1", "1 -1 -1; 1 1 -1; -2 0 0", "0 0 0"),
    ("R", "S8(a,b,c)", "P -1", "-1 0 -1; 0 1 1; -1 -1 0", "0 0 0"),
    ("R", "S10(rank 1)#1", "I 4/m c m", "1 1 0; -1 1 0; 0 0 -2", "0 0 0"),
    ("R", "S10(rank 1)#2", "R -3 c:H", "0 1 2; 1 -1 2; -1 0 2", "0 0 0"),
    ("R", "S10(rank 1)#3", "I m m a", "1 0 -1; -1 0 -1; 0 -2 0", "0 0 0"),
    ("R", "S10(rank 2)#1", "C 1 2/m 1", "2 0 -1; 0 0 1; 0 2 0", "1/2 0 1/2"),
    ("R", "S10(rank 2)#2", "C 1 2/c 1", "1 -1 -1; 1 1 -1; -2 0 0", "1/2 0 1/2"),
    ("R", "S10(a,b,c)", "P -1", "-1 0 -1; 0 1 1; -1 -1 0", "0 0 0"),
    ("X", "S5(a)", "P 4/m m m", "0 1 0; 1 0 0; 0 0 2", "0 0 1/2"),
    ("X", "S9(rank 1)#1", "P m m a", "0 0 1; 0 1 0; 2 0 0", "0 0 1/2"),
    ("X", "S9(rank 1)#2", "C m c m", "1 1 0; 1 -1 0; 0 0 2", "0 0 1/2"),
    ("X", "S9(a,b)", "P 1 21/m 1", "0 0 1; 1 0 0; 0 -2 0", "0 0 1/2"),
    ("X", "S8(a)", "P 4/m m m", "0 1 0; 1 0 0; 0 0 2", "0 0 0"),
    ("X", "S10(rank 1)#1", "P m m a", "0 1 0; 0 0 1; -2 0 0", "0 0 0"),
    ("X", "S10(rank 1)#2", "C m c m", "-1 1 0; 1 1 0; 0 0 2", "0 0 0"),
    ("X", "S10(a,b)", "P 1 21/m 1", "0 0 1; 1 0 0; 0 -2 0", "0 0 0"),
    ("X", "S1(a)", "P 42/m m c", "0 1 0; 1 0 0; 0 0 2", "0 0 1/2"),
    ("M", "S5(a)", "P 4/n m m:1", "1 1 0; 1 -1 0; 0 0 1", "1/2 1/2 0"),
    ("M", "S9(rank 1)#1", "C m m m", "0 2 0; 2 0 0; 0 0 1", "1/2 0 0"),
    ("M", "S9(rank 1)#2", "P m m a", "1 0 -1; 1 0 1; 0 1 0", "0 1/2 0"),
    ("M", "S9(a,b)", "P 1 2/m 1", "1 0 1; 1 0 -1; 0 -1 0", "1/2 0 0"),
    ("M", "S3(a)", "P 4/n m m:1", "1 1 0; 1 -1 0; 0 0 1", "0 0 0"),
    ("M", "S2(a)", "P 4/m m m", "1 1 0; 1 -1 0; 0 0 1", "1/2 1/2 0"),
    ("M", "S4(a)", "P 4/m b m", "1 1 0; 1 -1 0; 0 0 1", "1/2 1/2 0"),
    ("M", "S6(a)", "P 4/m b m", "1 1 0; 1 -1 0; 0 0 1", "0 0 0"),
    ("M", "S8(a)", "P 4/m m m", "1 1 0; 1 -1 0; 0 0 1", "0 0 0"),
    ("M", "S10(rank 1)#1", "C m m a", "0 2 0; 2 0 0; 0 0 1", "1/2 1/2 0"),
    ("M", "S10(rank 1)#2", "P m n a", "1 0 1; -1 0 1; 0 1 0", "0 0 0"),
    ("M", "S10(a,b)", "P 1 2/c 1", "1 0 -2; 1 0 0; 0 1 0", "0 0 0"),
]


def _subgroup_of(symbol, transform):
    """The subgroup ``symbol`` under (P, p) names, in the parent's coordinates, exactly.

    Two (P, p) the affine normaliser of the subgroup relates give one answer
    (``MaximalSubgroup.describes``' comparison, for any subgroup).
    """
    from rietx.crystallography.representation import subgroups as S

    big, small = transform
    P = tuple(tuple(Fraction(v) if isinstance(v, str) else S._q(float(v)) for v in row)
              for row in big)
    p = tuple(Fraction(v) if isinstance(v, str) else S._q(float(v)) for v in small)
    return S._rebuild(symbol, (P, p)).key()


def test_every_child_is_the_subgroup_mains_float_route_named(at_r, at_gamma, at_x_and_m):
    """The identity: the exact route names the same subgroup as main's float route, 43 of 43.

    Compared as the subgroup each (symbol, P, p) describes in the parent's
    axes, so a (P, p) the normaliser relates would pass and a wrong one would
    not; the table holds every child the suite states.  On these 43 the two
    routes agree entry by entry too (measured 2026-10-31 with both routes on
    the same probe, at seeds 1419, 1, 2026, 142, 194 and 41).
    """
    (_, r), (_, g), (_, xm) = at_r, at_gamma, at_x_and_m
    stated = {("G", c.label): c for c in g} | {("R", c.label): c for c in r}
    stated |= {(name, c.label): c for name, k in (("X", K_X), ("M", K_M)) for c in xm[k]}
    assert sorted(stated) == sorted((k, label) for k, label, *_ in MAIN_FLOAT_SETTINGS)
    for k, label, symbol, big, small in MAIN_FLOAT_SETTINGS:
        c = stated[(k, label)]
        assert c.child_group == symbol, (k, label)
        old = ([row.split() for row in big.split(";")], small.split())
        assert _subgroup_of(symbol, c.transform) == _subgroup_of(symbol, old), (k, label)
    # the positive arm: the I4/mcm tilt with its origin half a parent cell off is another subgroup
    c = stated[("R", "S10(rank 1)#1")]
    assert _subgroup_of(c.child_group, (c.transform[0], c.transform[1] + [0.5, 0, 0])) != (
        _subgroup_of(c.child_group, c.transform))


def test_the_child_setting_is_read_by_the_subgroups_standardiser(at_gamma, at_x_and_m,
                                                                 monkeypatch):
    """#806: one standardiser.  ``_standard_child`` hands the candidate's own list to
    ``subgroups._exact_setting`` and returns its answer in the parent's axes.

    No input of ``distortion_candidates`` was found where main's float route
    (``limit_denominator(48)``, a 1e-6 operation check) and the exact one
    disagree (measured 2026-10-31: every child of the 230 standard settings at
    each k with 2k in L*, and every maximal subgroup of index <= 4 of the 230
    types), so this pins the route rather than an answer.  Its arms: the check
    sees the candidate's group, and an origin a quarter cell off is refused.
    """
    from types import SimpleNamespace

    from rietx.crystallography.representation import subgroups as S

    real = S._exact_setting
    seen = []

    def spy(group, data, cell, bound, place=None):
        answer = real(group, data, cell, bound, place)
        seen.append((group, data, cell, bound, answer))
        return answer

    monkeypatch.setattr(S, "_exact_setting", spy)
    parent, _ = at_x_and_m
    cands = [c for c in at_x_and_m[1][K_M] if c.refusal is None]
    for c in cands:
        before = len(seen)
        symbol, big, small, _ = I._standard_child(parent, _parent_group(parent), c.candidate)
        assert len(seen) == before + 1, "the child's setting did not go through _exact_setting"
        group, data, cell, bound, (_, named, (P, p)) = seen[-1]
        assert named == symbol == c.child_group
        ops = c.candidate.group.all_operations()  # the candidate's list, colour dropped
        assert group.order == len({op.rotation for op in ops})
        assert all(group.contains(op.rotation, op.translation) for op in ops)
        basis = np.array([[float(v) for v in row] for row in c.candidate.cell.basis])
        assert np.array_equal(basis @ np.array(P, dtype=float), big)
        assert np.allclose(basis @ np.array(p, dtype=float), small, rtol=0, atol=1e-12)
    assert len(seen) == len(cands) == 12

    # the negative arm: spglib's origin moved by a quarter of a: not the group, refused
    group, data, cell, bound, _ = seen[0]
    wrong = SimpleNamespace(hall_number=data.hall_number,
                            transformation_matrix=data.transformation_matrix,
                            origin_shift=np.asarray(data.origin_shift) + [0.25, 0, 0])
    with pytest.raises(RuntimeError, match="is not the subgroup's operation list"):
        real(group, wrong, cell, bound)


# --------------------------------------------------------------------------
# #1247: a centred parent.  ``_standard_child`` listed each atom once per
# ``site_orbit`` image, which already carries the centrings, and again per
# shift of the magnetic cell's translations, which at k = 0 are those
# centrings: every position twice, and ``image_of`` raised "this is a bug".
# --------------------------------------------------------------------------

def _cell(a, b, c, alpha=90.0, beta=90.0, gamma=90.0):
    return rx.Cell(**{n: P_(value=v) for n, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"), (a, b, c, alpha, beta, gamma))})


def _rocksalt():
    """NaCl, B1: Na on 4a, Cl on 4b of F m -3 m."""
    return rx.Phase(name="NaCl", space_group="F m -3 m", cell=rx.Cell.cubic(5.64), atoms=[
        _atom("Na", "Na", 0, 0, 0), _atom("Cl", "Cl", 0.5, 0.5, 0.5)])


def _mosi2():
    """MoSi₂, C11b: Mo on 2a, Si on 4e (0, 0, ⅓) of I 4/m m m."""
    return rx.Phase(name="MoSi2", space_group="I 4/m m m", cell=_cell(3.2, 3.2, 7.85), atoms=[
        _atom("Mo", "Mo", 0, 0, 0), _atom("Si", "Si", 0, 0, 1 / 3)])


def _c2m():
    """A synthetic C 1 2/m 1 parent: one atom on 2a, one on 4i."""
    return rx.Phase(name="C2m", space_group="C 1 2/m 1", cell=_cell(9.0, 4.0, 5.0, beta=105.0),
                    atoms=[_atom("A", "Na", 0, 0, 0), _atom("X", "Cl", 0.3, 0, 0.2)])


def _rhombohedral():
    """A synthetic R -3 m parent on hexagonal axes: one atom on 3a, one on 6c."""
    return rx.Phase(name="R-3m", space_group="R -3 m:H", cell=_cell(3.0, 3.0, 15.0, gamma=120.0),
                    atoms=[_atom("A", "Na", 0, 0, 0), _atom("X", "Cl", 0, 0, 0.25)])


CENTRED = [
    pytest.param(_rocksalt, K_GAMMA, 6, id="F-rocksalt-Gamma"),
    pytest.param(_rocksalt, K_R, 8, id="F-rocksalt-L"),
    pytest.param(_mosi2, K_GAMMA, 8, id="I-MoSi2-Gamma"),
    pytest.param(_c2m, K_GAMMA, 4, id="C-C2m-Gamma"),
    pytest.param(_rhombohedral, K_GAMMA, 8, id="R-R-3m-Gamma"),
]


def _order(symbol) -> int:
    """|G| per conventional cell: the point operations times the centrings."""
    ops = gemmi.find_spacegroup_by_name(symbol).operations()
    return len(ops.sym_ops) * len(ops.cen_ops)


def _index_of_the_candidate(parent, candidate) -> Fraction:
    """[G : H] from the candidate's own list: |G| × (cell volume ratio) / |H in its cell|."""
    det = abs(I._operators._rational_determinant(candidate.cell.basis))
    return Fraction(_order(parent.space_group)) * det / len(I._colourless_operations(
        candidate.group))


def _index_of_the_child(parent, symbol, big) -> Fraction:
    """[G : H] from the stated child: |G| × det P / |H| in its standard setting."""
    det = Fraction(abs(float(np.linalg.det(big)))).limit_denominator(1000)
    return Fraction(_order(parent.space_group)) * det / _order(symbol)


@pytest.mark.parametrize(("build", "k", "n"), CENTRED)
def test_a_centred_parent_states_every_child(build, k, n):
    """#1247: each (irrep, direction) of a centred parent gets a child, of the candidate's index.

    The loop is ``distortion_candidates``' own without the mode basis, which
    costs seconds a candidate at L and is built below at Γ only.  Before the
    fix every one of these calls raised.
    Each child's index, from the symbol spglib named and (P, p), is the one the
    candidate's operator list in its magnetic cell implies, and an integer.
    """
    parent = build()
    group = _parent_group(parent)
    seen = {}
    for atom in parent.atoms:
        xyz = (atom.x.value, atom.y.value, atom.z.value)
        for c in I.candidates(group, xyz, k, kind="displacive"):
            seen.setdefault((c.irrep_label, c.direction.label), c)
    assert len(seen) == n
    for c in seen.values():
        symbol, big, _small, _ = I._standard_child(parent, group, c)
        index = _index_of_the_candidate(parent, c)
        assert index.denominator == 1, (c.label, index)
        assert _index_of_the_child(parent, symbol, big) == index, (c.label, symbol)


@pytest.mark.parametrize(("build", "numbers"), [
    pytest.param(_rocksalt, [1, 8, 8, 44, 107, 160], id="F-rocksalt"),
    pytest.param(_mosi2, None, id="I-MoSi2"),
    pytest.param(_c2m, None, id="C-C2m"),
])
def test_a_centred_parents_children_hold_its_atoms(build, numbers):
    """#1247 through the public call at Γ: every child stated, with the parent's atoms per volume.

    The dedupe keeps each atom once modulo the magnetic cell: the child's atoms,
    each over its own orbit in its conventional cell, are the parent's per
    conventional cell times det P, so no image was merged that is not the same
    atom and none was kept twice.  Rocksalt's children are those of Γ4− (T1u),
    the polar vector irrep of O_h: (a,0,0) I4mm, (a,a,a) R3m, (a,a,0) Imm2,
    Cm twice and P1 (C4v, C3v, C2v, Cs, Cs, C1; Stokes & Hatch 1988,
    *Isotropy Subgroups of the 230 Crystallographic Space Groups*).
    """
    parent = build()
    group = _parent_group(parent)
    per_cell = sum(len(site_orbit(group, (a.x.value, a.y.value, a.z.value)).images)
                   for a in parent.atoms)
    cands = I.distortion_candidates(parent, K_GAMMA)
    assert cands and all(c.refusal is None for c in cands), _refused(cands)
    for c in cands:
        child_group = resolve_group(c.child.space_group, c.child.symmetry_operations)
        held = sum(len(site_orbit(child_group, (a.x.value, a.y.value, a.z.value)).images)
                   for a in c.child.atoms)
        assert held == round(per_cell * abs(np.linalg.det(c.transform[0]))), c.label
        assert _index_of_the_child(parent, c.child_group, c.transform[0]) == (
            _index_of_the_candidate(parent, c.candidate)), c.label
    if numbers is not None:
        assert sorted(_number(c) for c in cands) == numbers
        assert len({c.irrep for c in cands}) == 1


def _hexagonal_p31():
    cell = rx.Cell(**{k: P_(value=v) for k, v in
                      dict(a=4.0, b=4.0, c=6.0, alpha=90.0, beta=90.0, gamma=120.0).items()})
    return rx.Phase(name="p31", space_group="P 31", cell=cell,
                    atoms=[_atom("Fe", "Fe", 0.11, 0.23, 0.31)])


def test_a_chiral_child_keeps_the_parents_handedness():
    """P 3₁ at k = (0, 0, ½): the S1(a) child is P 3₂ in a right-handed (P, p) (#1197's sibling).

    The threefold that survives is the parent's 3₁ composed with the lost
    translation c, at 2/3 of the child's c' = 2c: a 3₂.  Until #1197 the
    magnetic cell was left-handed, the child's (P, p) had det P = −2, and its
    atoms, read as written, were the mirror crystal under the label P 3₁.
    """
    cands = I.distortion_candidates(_hexagonal_p31(), (0, 0, Fraction(1, 2)))
    (chiral,) = [c for c in cands if c.label == "S1(a)"]
    assert chiral.refusal is None
    assert chiral.child.space_group == "P 32"
    assert np.linalg.det(chiral.transform[0]) == pytest.approx(2.0)


# --------------------------------------------------------------------------
# #2509: an irrep the parent's atoms carry at Γ only as the uniform
# translation.  The basis takes the translation out, so the child had no
# component of its own irrep and the call raised "this is a bug" wherever the
# other irreps' modes kept the isotropy group and the probe let it through.
# --------------------------------------------------------------------------

def _hexagonal(space_group, a, c, *sites):
    return rx.Phase(name="hex", space_group=space_group, cell=_cell(a, a, c, gamma=120.0),
                    atoms=[_atom(label, label, *xyz) for label, xyz in sites])


#: Vibrations of each orbit at Γ by class (A, B, E1, E2 of the sixfold; g, u of
#: the inversion), acoustic modes included.  Four atoms on a threefold axis
#: (site group 3, 3m or 32 in class 6/m or 6/mmm): the displacement along the
#: axis gives each one-dimensional class once and the (x, y) pair each E once.
#: h.c.p. (2c, 6̄m2):
#: the one Raman line E2g, B2g, and the acoustic A2u + E1u.  2H-MoS₂ is the sum
#: of Mo on 2c and S on 4f: A1g + 2A2u + 2B2g + B1u + E1g + 2E1u + 2E2g + E2u,
#: Verble & Wieting (1970), *Phys. Rev. Lett.* **25**, 362.
_FOUR = dict(Ag=1, Au=1, Bg=1, Bu=1, E1g=1, E1u=1, E2g=1, E2u=1)
_TWO = dict(Au=1, Bg=1, E1u=1, E2g=1)
_MOS2 = {name: _FOUR.get(name, 0) + _TWO.get(name, 0) for name in _FOUR}
THIRD = (1 / 3, 2 / 3)


def _class_names(space_group):
    """{irrep label: its class} from the characters of the sixfold and the inversion at Γ."""
    irreps = I._irreps.small_irreps(space_group, K_GAMMA)
    rotations = irreps[0].little.rotations
    six = next(i for i, r in enumerate(rotations)
               if round(np.linalg.det(r)) == 1 and np.trace(r) == 2)
    inversion = next(i for i, r in enumerate(rotations) if np.array_equal(r, -np.eye(3)))
    letter = {2: "A", -2: "B", 1: "E1", -1: "E2"}
    return {ir.label: letter[round(2 * ir.characters[six].real / ir.dimension)]
            + ("g" if ir.characters[inversion].real > 0 else "u") for ir in irreps}


@pytest.mark.parametrize(("space_group", "sites", "k", "expected"), [
    pytest.param("P 63/m", [("Ca", (*THIRD, 0.00191))], K_GAMMA, _FOUR, id="apatite-4f"),
    pytest.param("P 63/m", [("Ca", (*THIRD, 0.1))], (0, 0, 1), _FOUR, id="apatite-4f-k001"),
    pytest.param("P 63/m", [("Ca", (0, 0, 0.1))], K_GAMMA, _FOUR, id="P63m-4e"),
    pytest.param("P 63/m m c", [("S", (*THIRD, 0.06))], K_GAMMA, _FOUR, id="P63mmc-4f"),
    pytest.param("P 6/m", [("Ca", (*THIRD, 0.1))], K_GAMMA, _FOUR, id="P6m-4h"),
    pytest.param("P 63/m c m", [("Ca", (*THIRD, 0.0))], K_GAMMA, _FOUR, id="P63mcm-4d"),
    pytest.param("P 63/m m c", [("Mg", (*THIRD, 0.25))], K_GAMMA, _TWO, id="hcp"),
    pytest.param("P 63/m m c", [("Mo", (*THIRD, 0.25)), ("S", (*THIRD, 0.621))], K_GAMMA,
                 _MOS2, id="MoS2"),
])
def test_an_irrep_carried_only_as_a_translation_is_refused(space_group, sites, k, expected):
    """#2509: refused where the class occurs once and is acoustic; every other class as before.

    The class counts are the factor-group analysis above, written by hand, never
    this package's.  Main raised on every four-atom orbit; MoS₂ is the control, whose two
    orbits move against each other, so no class is a translation alone.
    """
    cands = I.distortion_candidates(_hexagonal(space_group, 3.2, 12.3, *sites), k)
    names = _class_names(space_group)
    assert {names[c.irrep] for c in cands} == set(expected)
    acoustic = {"Au", "E1u"}
    for c in cands:
        name = names[c.irrep]
        translates = name in acoustic and expected[name] == 1
        assert (c.refusal is not None and c.refusal.draws == ()) == translates, c.label
        if translates:
            assert c.refusal.code == "DISTORTION_CHILD_LARGER" and c.child is None
            assert "uniform translation" in c.refusal.message
            assert c.refusal.operations == len(I._colourless_operations(c.candidate.group))
        elif c.refusal is None:
            # the general direction keeps every copy but the translation's
            optical = expected[name] - (name in acoustic)
            rows = len(c.candidate.direction.subspace)
            assert optical * rows <= c.driving.n_modes <= optical * (2 if name[0] == "E" else 1)


@pytest.mark.parametrize("k", [(0, 0, Fraction(1, 2)), (Fraction(1, 2), 0, 0)], ids=["A", "M"])
def test_off_gamma_no_irrep_is_a_translation(k):
    """The siblings of #2509 at the other k of the call's fence: nothing is refused as one."""
    cands = I.distortion_candidates(_hexagonal("P 63/m", 9.37, 6.89, ("Ca", (*THIRD, 0.1))), k)
    assert cands
    for c in cands:
        assert c.driving.n_modes if c.refusal is None else c.refusal.draws, c.label
