"""The gap, or the window, each numerical tolerance of the representation code sits in.

A row of the audit table (``rietx._audit``) reaches tier 1 only where a test
shows the number sits between the values it must call equal and the values it
must tell apart (``docs/milestones/generality.md`` § The rule), and
``invariant`` only where a test asserts the margin.  Each test here is the
evidence of one row, named in its docstring.  Two forms: the values a cut
separates are recorded (:class:`tests.tolerance_recorder.Recorder`) and none
lies near it, or the answer is the same across a window of values and moves
outside it.  The rows that stay ``unaudited`` have their test here too: it
shows what the number decides.
"""

from __future__ import annotations

import dataclasses
import itertools
from fractions import Fraction

import numpy as np
import pytest

from rietx.crystallography.magnetic import isotropy
from rietx.crystallography.magnetic.operators import MagneticOperator
from rietx.crystallography.magnetic.scattering import check_group_is_structure_symmetry
from rietx.crystallography.representation import distortion, irreps, modes, order_parameter
from rietx.schemas.structure import Phase
from tests.space_group_sample import TRAP_SAMPLE
from tests.test_distortion_centred_parent import _case as centred_case
from tests.test_distortion_modes import (
    LAMNO3_ORIGIN,
    LAMNO3_P,
    _i4mcm,
    _p4mm,
    lamno3,  # noqa: F401  (a fixture)
)
from tests.test_magnetic_group_symmetry import _atom, _cell
from tests.test_magnetic_isotropy import (
    ENGINE_CASES,
    GAMMA,
    HALF,
    SYNTHETIC_IN,
    SYNTHETIC_OUT,
    SYNTHETIC_STACK,
    _kernel_stack,
    _kernel_witness,
    _standard_settings,
)
from tests.tolerance_recorder import Recorder

H = Fraction(1, 2)
K_SET = (GAMMA, HALF, (H, Fraction(0), Fraction(0)), (H, H, Fraction(0)))
#: Points with a third, a quarter and a sixth in them: their phases are not signs.
K_FRACTIONS = ((Fraction(1, 3), Fraction(1, 3), Fraction(0)), (Fraction(0), Fraction(0), Fraction(1, 4)),
               (Fraction(0), Fraction(0), Fraction(1, 6)))
GENERAL_SITE = (0.11, 0.23, 0.37)
#: A screw and glide group, two hexagonal-family ones and a cubic one; a
#: pseudoreal irrep (158, 205) and a rhombohedral lattice are among them.
FEW = frozenset({62, 158, 167, 205})
SWEEPS = [pytest.param(FEW, id="few"),
          pytest.param(frozenset(TRAP_SAMPLE), id="sample", marks=pytest.mark.slow)]


def _record(monkeypatch, *seats):
    """One :class:`Recorder` standing in for the constant at every seat ``(module, name)``."""
    module, name = seats[0]
    recorder = Recorder(getattr(module, name))
    for module, name in seats:
        monkeypatch.setattr(module, name, recorder)
    return recorder


def _assert_gap(recorder, below, above, *, functions):
    """No compared value lies in (below, above); every function named was reached."""
    edges = recorder.edges()
    assert set(functions) <= set(edges), sorted(edges)
    for name, (under, over, _count) in edges.items():
        assert under is None or under <= below, (name, under)
        assert over is None or over >= above, (name, over)
    # a recording with one empty side everywhere would show no gap at all; an
    # exact 0 counts, since round-off alone makes a dropped value anything else
    assert any(under is not None for under, _, _ in edges.values())
    assert any(over is not None for _, over, _ in edges.values())


# --------------------------------------------------------------------------
# k vectors and irreps
# --------------------------------------------------------------------------

def test_a_float_k_meant_exactly_passes_with_three_decades_to_spare(monkeypatch):
    """The audit row for ``irreps.K_FLOAT_TOL``.

    Every fraction with a denominator up to 64, as a float and as the float
    arithmetic a caller does (1 − k, k + 1, a sum of thirds), reads back as
    itself at 1e-9 and at 1e-12.  The other side: two such fractions are at
    least 1/(64·63) = 2.5e-4 apart, and a decimal typed to eight places
    (0.33333333, 3.3e-9 off) is refused, never read as the fraction near it.
    A nine-place decimal is read, so there is no gap on that side.
    At 1e-4 a typed 0.3333 would read as 1/3.
    """
    exact = sorted({Fraction(p, q) for q in range(1, irreps.K_MAX_DENOMINATOR + 1)
                    for p in range(q)})
    assert min(b - a for a, b in itertools.pairwise(exact)) == Fraction(1, 64 * 63)
    assert irreps.K_FLOAT_TOL < Fraction(1, 64 * 63) / 1000
    for tol in (irreps.K_FLOAT_TOL, 1e-12):
        monkeypatch.setattr(irreps, "K_FLOAT_TOL", tol)
        for f in exact:
            for value, meant in ((float(f), f), (1.0 - float(f), 1 - f), (float(f) + 1.0, f + 1)):
                assert irreps._as_fraction(value, what="k") == meant
        assert irreps._as_fraction(1 / 3 + 1 / 3 + 1 / 3 - 2 / 3, what="k") == Fraction(1, 3)
        for typed in (0.3333, 0.333333, 0.33333333, 0.66666667, 0.3123):
            with pytest.raises(ValueError, match="rational"):
                irreps._as_fraction(typed, what="k")
    monkeypatch.undo()
    assert irreps._as_fraction(0.333333333, what="k") == Fraction(1, 3)
    monkeypatch.setattr(irreps, "K_FLOAT_TOL", 1e-4)
    assert irreps._as_fraction(0.3333, what="k") == Fraction(1, 3)


def _irreps_of(settings):
    return {(symbol, k): [(x.label, x.dimension, np.asarray(x.characters))
                          for x in irreps.small_irreps(symbol, k)]
            for symbol in settings for k in K_SET}


@pytest.mark.parametrize("numbers", SWEEPS)
def test_the_split_seed_moves_no_character_and_no_label(monkeypatch, numbers):
    """The audit row for ``irreps._SEEDS``, over the groups.

    The seed picks a basis inside each irrep.  The label comes from the sorted
    characters, and those do not depend on the basis: the same labels,
    dimensions and characters (to 1e-12) from seed 3 as from seed 0.  The
    matrices of an irrep of dimension over 1 do move with it.
    """
    settings = _standard_settings(numbers)
    shipped = _irreps_of(settings)
    monkeypatch.setattr(irreps, "_SEEDS", irreps._SEEDS[3:])
    for key, moved in _irreps_of(settings).items():
        assert [x[:2] for x in moved] == [x[:2] for x in shipped[key]], key
        for (_, _, a), (_, _, b) in zip(moved, shipped[key]):
            assert np.abs(a - b).max() < 1e-12, key


@pytest.mark.parametrize("case", [
    pytest.param(c, id=f"{c[0]}@{c[2][0]}",
                 marks=[pytest.mark.slow] if c[0] == "F m -3 m" and c[2] == GAMMA else [])
    for c in ENGINE_CASES])
def test_the_split_seed_moves_no_candidate(monkeypatch, case):
    """The audit row for ``irreps._SEEDS``, over the magnetic candidates.

    Labels, free amplitudes, operator lists and the span of the moment
    patterns of every direction are the same from seed 3.
    """
    def read():
        out = []
        for c in isotropy.candidates(*case, identify_groups=False, verify=False):
            flat = c.configurations.reshape(c.free_amplitudes, -1)
            q, _ = np.linalg.qr(flat.T)
            out.append((c.label, c.free_amplitudes,
                        sorted(op.xyz() for op in c.group.all_operations()), q @ q.T))
        return out

    shipped = read()
    monkeypatch.setattr(irreps, "_SEEDS", irreps._SEEDS[3:])
    moved = read()
    assert [x[:3] for x in moved] == [x[:3] for x in shipped]
    assert all(np.abs(a[3] - b[3]).max() < 1e-10 for a, b in zip(moved, shipped))


def test_a_seed_that_does_not_split_hands_over_to_the_next(monkeypatch):
    """The reason ``_SEEDS`` holds more than one: a merged subspace is detected, and the next seed answers."""
    real, tried = irreps._split_once, []

    def merged_at_first(reg, seed):
        tried.append(seed)
        return [reg] if len(tried) == 1 else real(reg, seed)

    shipped = [np.asarray(x.characters) for x in irreps.small_irreps("P n m a", GAMMA)]
    monkeypatch.setattr(irreps, "_split_once", merged_at_first)
    again = [np.asarray(x.characters) for x in irreps.small_irreps("P n m a", GAMMA)]
    assert tried == [0, 1]
    assert all(np.abs(a - b).max() < 1e-12 for a, b in zip(again, shipped, strict=True))


# --------------------------------------------------------------------------
# basis vectors, order parameters, orbits
# --------------------------------------------------------------------------

def _gauge_free_lengths(rep, irrep):
    """Each column's length under the irrep's whole projector, over its largest entry.

    Σ_g conj(χ(g))·Γ(g) is the sum of ``basis_vectors``' row projectors, and it
    is built from the character alone, so no choice of irrep matrices moves it.
    """
    projector = np.einsum("g,gab->ab", np.conj(irrep.characters), rep.matrices)
    columns = np.kron(np.eye(rep.n_atoms), np.linalg.cholesky(rep.metric).T) @ projector
    return np.linalg.norm(columns, axis=0) / np.abs(columns).max()


def _dropped_and_kept(monkeypatch, rep, irrep):
    """``basis_vectors``' basis, its largest value under ``MODE_ATOL`` and its smallest over it."""
    cut = modes.MODE_ATOL  # a Recorder already, inside a sweep
    seen = Recorder(getattr(cut, "value", cut))
    with monkeypatch.context() as patch:
        patch.setattr(modes, "MODE_ATOL", seen)
        basis = modes.basis_vectors(rep, irrep)
    return basis, *seen.edges()["basis_vectors"][:2]


def _short_column_gauge(rep, irrep, short):
    """``irrep`` in a gauge where the second column ``basis_vectors`` keeps is about ``short`` long.

    For dimension 2 and multiplicity 2.  Column c of the row-1 projector has
    the coordinates A_c·u in the multiplicity space, with u the first gauge
    vector, so columns 0 and c are parallel where det[A_0·u, A_c·u] = 0, a
    quadratic in u.  The gauge returned stands ``short`` off a root of it.
    """
    weight = np.kron(np.eye(rep.n_atoms), np.linalg.cholesky(rep.metric).T)
    images = np.einsum("gab,ij,gjk->aibk", irrep.matrices, weight, rep.matrices.conj())
    images *= irrep.dimension / rep.little.order
    n = rep.dimension
    gram = np.einsum("ji,ajbk->iakb", weight, images).reshape(2 * n, 2 * n)
    values, vectors = np.linalg.eigh((gram + gram.conj().T) / 2)
    coordinates = (vectors[:, -2:] * np.sqrt(values[-2:])).conj().T.reshape(2, n, 2)
    a, b = coordinates[:, 0], coordinates[:, 1]
    u = np.array([1.0, np.roots(np.polysub(np.polymul(a[0, ::-1], b[1, ::-1]),
                                           np.polymul(a[1, ::-1], b[0, ::-1])))[0]])
    u /= np.linalg.norm(u)
    across = np.array([-u[1].conj(), u[0].conj()])
    gauge = np.column_stack([u * np.cos(short) + across * np.sin(short),
                             across * np.cos(short) - u * np.sin(short)])
    return dataclasses.replace(irrep, matrices=np.einsum("ba,gbc,cd->gad", gauge.conj(),
                                                         irrep.matrices, gauge))


@pytest.mark.parametrize("numbers", SWEEPS)
def test_the_mode_and_order_parameter_cuts_sit_in_a_gap(monkeypatch, numbers):
    """The audit row for ``modes.MODE_ATOL``, and the algebraic uses of ``order_parameter.ISOTROPY_ATOL``.

    Over each group, on a special site at Γ, three zone-boundary k and three k
    with a third, a quarter and a sixth in them, and on a general site at Γ:
    for an irrep of dimension 1 every projector column, residual and imaginary
    part ``MODE_ATOL`` is compared with is under 1e-12 or over 1e-2, and every
    singular value of the fixed-subspace search (relative) likewise.  Neither
    depends on a refined number: a projector is built from the operations, k
    and the group's own metric.

    An irrep of dimension d > 1 is fixed only up to a unitary gauge, and the
    linear-algebra library picks it: one column of P a -3 is kept at 0.63 on
    Windows and 0.0081 on Linux.  There the kept value is the column's length
    under the whole irrep's projector, which no gauge moves, times a gauge's
    share of it.  So that length carries the kept side for d > 1.  The dropped
    side has no fixed edge either: Gram-Schmidt divides by the kept length, so
    the orthonormality residual is round-off over the shortest one.  GitHub's
    Linux read 3.1e-12 (2026-12-23), what a column of about 1e-3 gives.  What holds in every gauge is their product.
    """
    mode = _record(monkeypatch, (modes, "MODE_ATOL"))
    lengths, products = [], []
    iso = _record(monkeypatch, (order_parameter, "ISOTROPY_ATOL"))
    monkeypatch.setattr(order_parameter._nullspace, "__defaults__", (iso,))
    for symbol in _standard_settings(numbers):
        for site, k in itertools.product((GENERAL_SITE, (0.0, 0.0, 0.0)),
                                         K_SET + K_FRACTIONS):
            if site == GENERAL_SITE and k != GAMMA:
                continue
            rep = modes.magnetic_representation(symbol, site, k)
            found = modes.decompose(rep, irreps.small_irreps(symbol, k))
            for irrep, multiplicity in zip(found.irreps, found.multiplicities):
                if not multiplicity:
                    continue
                lengths.append(_gauge_free_lengths(rep, irrep))
                if irrep.dimension > 1:
                    basis, dropped, kept = _dropped_and_kept(monkeypatch, rep, irrep)
                    products.append(dropped * min(kept, 1.0))
                else:
                    basis = modes.basis_vectors(rep, irrep)
                if not rep.little.has_minus_k:
                    continue
                space = order_parameter.order_parameter_space(basis)
                if space.dimension <= 3:
                    order_parameter.isotropy_directions(space)
    _assert_gap(mode, 1e-12, 1e-2, functions=("magnetic_representation", "decompose",
                                              "basis_vectors"))
    _assert_gap(iso, 1e-12, 1e-2, functions=("_nullspace", "order_parameter_space"))
    assert max(products) <= 1e-12
    length = np.concatenate(lengths)
    assert np.all((length <= 1e-12) | (length >= 0.5))
    assert length.min() <= 1e-12


@pytest.mark.parametrize("label", ["S2", "S4", "S6"])
def test_the_round_off_mode_atol_sees_is_a_rounding_error_over_the_shortest_kept_column(
        monkeypatch, label):
    """The audit row for ``modes.MODE_ATOL``, on the side a gauge moves.

    The three irreps of P a -3 at (½, ½, ½), each in a planted gauge whose
    second kept column is 0.42, 0.042, ... 4.2e-5 long.  The basis is right in
    every one, and the largest value under the cut stays under 1e-14 over that
    length, so it nears the cut as the column nears 1e-5 and shorter.
    """
    k = (H, H, H)
    rep = modes.magnetic_representation("P a -3", (0.0, 0.0, 0.0), k)
    irrep, = (x for x in irreps.small_irreps("P a -3", k) if x.label == label)
    for short in (1e-1, 1e-2, 1e-3, 1e-4, 1e-5):
        moved = _short_column_gauge(rep, irrep, short)
        basis, dropped, kept = _dropped_and_kept(monkeypatch, rep, moved)
        assert basis.multiplicity == 2
        assert 2 * short < kept < 6 * short
        assert dropped * kept <= 1e-14


#: A site just past ``SITE_TOL`` (1e-4) of a special position: its images are
#: the closest two distinct atoms of one orbit can be.
SITES = (GENERAL_SITE, (0.0, 0.0, 0.0), (1.1e-4, 0.0, 0.0), (0.25, 0.25 + 1.5e-4, 0.25),
         (0.5, 0.5, 1.2e-4))


def _matches(settings):
    out = {}
    for symbol in settings:
        for site in SITES:
            for k in (GAMMA, (H, Fraction(0), Fraction(0))):
                try:
                    p = modes.permutation_representation(symbol, site, k)
                    out[symbol, site, k] = (p.permutations.tolist(), np.round(p.phases, 9).tolist())
                except ValueError as err:
                    out[symbol, site, k] = str(err)[:30]
    return out


@pytest.mark.parametrize("numbers", SWEEPS)
def test_the_position_match_is_the_same_from_round_off_to_the_site_tolerance(monkeypatch, numbers):
    """The audit row for ``modes.POSITION_ATOL``.

    The same atom maps to the same atom at 1e-14 and at 1e-4 as at the shipped
    1e-6, on sites that include one 1.1e-4 off a special position, whose
    images are the closest ``site_orbit`` leaves apart.  At 5e-4 those images
    merge and the answer moves.
    """
    settings = _standard_settings(numbers)
    shipped = _matches(settings)
    assert not any(isinstance(v, str) for v in shipped.values())
    for tol in (1e-14, 1e-4):
        monkeypatch.setattr(modes, "POSITION_ATOL", tol)
        assert _matches(settings) == shipped, tol
    monkeypatch.setattr(modes, "POSITION_ATOL", 5e-4)
    assert _matches(settings) != shipped


# --------------------------------------------------------------------------
# distortion modes
# --------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["lamno3", "C", "I", "p4mm", "i4mcm"])
def test_the_distortion_rank_cut_sits_in_a_gap(monkeypatch, request, name):
    """The audit row for ``distortion._RANK_TOL``.

    Five children of cubic, tetragonal-tilt, C- and I-centred parents: every
    singular value, remainder and invariance residual compared with it is
    under 1e-12 (relative) or over 1e-3.  Three uses compare a value of the
    user's own structure, a mode amplitude in Å, a strain and a cell drift, which may be any
    size, so there is no gap there: under 1e-8 the amplitude is zero and the
    statement carries the seed.
    """
    if name == "lamno3":
        parent, child, _ = request.getfixturevalue("lamno3")
        transform = (LAMNO3_P, LAMNO3_ORIGIN)
    else:
        parent, child, transform = {"p4mm": _p4mm, "i4mcm": lambda: _i4mcm(0.02)}.get(
            name, lambda: centred_case(name))()
    rank = _record(monkeypatch, (distortion, "_RANK_TOL"))
    statement = distortion.displacive_statement(parent, child, transform)
    action = distortion.amplitude_action(statement.phase)
    amplitudes = [m.amplitude.value for m in statement.phase.distortion_modes.modes]
    action.stabiliser(amplitudes)
    action.even(amplitudes)
    distortion.mode_amplitudes(parent, child, transform)
    _assert_gap(rank, 1e-12, 1e-3, functions=("_orth", "_site_modes", "normalise_in_cell",
                                              "unwhiten", "stabiliser", "displacive_statement"))


# --------------------------------------------------------------------------
# magnetic candidates and the powder classes
# --------------------------------------------------------------------------

def _stack(case, d_min=1.5):
    found = isotropy.candidates(*case, identify_groups=False, verify=False)
    refl = isotropy.reflections(found.lattice, d_min)
    canonical = [isotropy._canonical_basis(c) for c in found]
    grams = [isotropy.gram(isotropy.structure_factors(c, refl), refl.shells) for c in canonical]
    return found, refl, canonical, grams


@pytest.mark.parametrize("case", [
    ("P n m a", (0, 0, 0), GAMMA), ("F m -3 m", (0, 0, 0), HALF),
    ("P 4/m m m", (0.13, 0.0, 0.0), GAMMA), ("P m m m", (0.1, 0.2, 0.3), GAMMA),
], ids=lambda c: f"{c[0]}@{c[2][0]}")
def test_the_intensity_cut_sits_in_a_gap(monkeypatch, case):
    """The audit row for ``isotropy.INTENSITY_RTOL``, on sites exactly on, or far from, a special position.

    The relative |F| of a reflection, the relative Gram size of a shell, the
    singular values of a span, the kernel eigenvalues and the spectra compared
    before a congruence are each under 1e-13 or over 1e-6.  The next test
    shows where there is no such gap.
    """
    found, refl, canonical, _ = _stack(case)
    cut = _record(monkeypatch, (isotropy, "INTENSITY_RTOL"))
    factors = [isotropy.structure_factors(c, refl) for c in canonical]
    grams = [isotropy.gram(f, refl.shells) for f in factors]
    for c, f, g in zip(found, factors, grams):
        isotropy.systematic_absences(c, refl)
        dark = isotropy._certificate_dark(g, isotropy._silent(f))
        isotropy._intensity_span(g)
        isotropy._live_projection(g[~dark])
    for a, b in itertools.combinations(grams, 2):
        if a.shape == b.shape and isotropy._spectra_agree(a, b):
            isotropy._intertwiners(a, b)
    _assert_gap(cut, 1e-13, 1e-6, functions=("systematic_absences", "_dark_shells", "_silent",
                                             "_intensity_span", "_common_kernel",
                                             "_spectra_agree"))


#: A site δ off the origin, where every intensity that vanishes at the origin
#: is a power of δ and can have any size.
NEAR = {"4/mmm": lambda d: ("P 4/m m m", (d, 0.0, 0.0), GAMMA),
        "m-3m": lambda d: ("P m -3 m", (d, 0.0, 0.0), GAMMA)}


def _verdicts(found, refl):
    """(classes, the direction and status of every pair)."""
    classes, relations = isotropy._classify(found, refl, draws=None, seed=20260906, rtol=1e-4,
                                            restarts=32, weights=None)[:2]
    return classes, [(v.a, v.b, v.status) for v in relations]


def _near(which, delta, keep):
    found = isotropy.candidates(*NEAR[which](delta), identify_groups=False, verify=False)
    found = dataclasses.replace(found, candidates=tuple(found)[keep])
    return found, isotropy.reflections(found.lattice, 1.5)


@pytest.mark.slow
def test_near_a_special_position_the_intensity_cut_decides_a_class(monkeypatch):
    """Why ``isotropy.INTENSITY_RTOL`` waits: near a special position it settles a class.

    3e-4 off the origin of P m -3 m, every shell of two S8 families is
    under 1e-8 of the unit the fit's dark-shell floor is an absolute share of,
    and some are over 1e-9.  At 1e-9 each family reproduces the other's
    pattern and the two are one class; at 1e-8, moved in the fit's floor
    alone, the fit calls every shell dark and they are two.
    """
    found, refl = _near("m-3m", 3e-4, slice(10, 12))
    assert [c.label for c in found] == [f"S8(rank 1)#{i}" for i in (1, 2)]
    cut = _record(monkeypatch, (isotropy, "INTENSITY_RTOL"))
    assert _verdicts(found, refl)[0] == ((0, 1),)
    dark = np.concatenate(cut.seen["_dark_shells"])
    assert np.any((dark > 1e-9) & (dark < 1e-8))
    monkeypatch.setattr(isotropy, "INTENSITY_RTOL", 1e-9)
    real = isotropy._dark_shells

    def fit_at_1e8(grams, *, floor=1.0):
        if floor != 1.0:  # a certificate's own floor
            return real(grams, floor=floor)
        size = np.max(np.abs(grams), axis=(1, 2), initial=0.0)
        return size <= 1e-8 * max(float(np.max(size, initial=0.0)), 1.0)

    monkeypatch.setattr(isotropy, "_dark_shells", fit_at_1e8)
    assert _verdicts(found, refl)[0] == ((0,), (1,))


def test_the_span_guard_holds_every_verdict_through_the_last_bit(monkeypatch):
    """What ``isotropy._SPAN_GAP`` holds, on its upper side.

    A span whose singular values fall in the gap gives no subspace
    certificate and the draws decide.  At 3e-3 off a special position, where
    a real singular value is 3.7e-8, every verdict is the same with the upper
    edge at 1e-7, 1e-6 or 1e-4, and stays so when every Gram entry moves by its
    last bit.  The next test has the reason for the guard.  The upper edge has
    a floor from arithmetic: a direction kept at a relative value r is known to
    about 1e-15/r, and the certificate reads a leak over ``ISOTROPY_ATOL`` =
    1e-8 as proof, so r has to stay above 1e-7.
    """
    assert 1e-15 / isotropy._SPAN_GAP[1] < isotropy.ISOTROPY_ATOL / 5
    found, refl = _near("4/mmm", 3e-3, slice(9, 12))
    shipped = _verdicts(found, refl)
    assert len(shipped[0]) == 1
    with monkeypatch.context() as edge:
        for gap in ((1e-12, 1e-7), (1e-12, 1e-4)):
            edge.setattr(isotropy, "_SPAN_GAP", gap)
            assert _verdicts(found, refl) == shipped, gap

    gram, eps = isotropy.gram, np.finfo(np.float64).eps
    for seed in range(8):
        rng = np.random.default_rng(seed)

        def moved(factors, shells):
            grams = gram(factors, shells)
            noise = rng.uniform(-1.0, 1.0, grams.shape)
            return grams * (1.0 + eps * (noise + np.swapaxes(noise, 1, 2)) / 2.0)

        monkeypatch.setattr(isotropy, "gram", moved)
        assert _verdicts(found, refl) == shipped, seed


def test_without_the_span_guard_a_planted_error_reads_as_proof(monkeypatch):
    """Why ``isotropy._SPAN_GAP`` is there: a weak direction magnifies an error by one over its size.

    Two families of three shells, equal but for 1e-12 of one intensity, about
    5000 last bits.  Each span holds (1, 1, 1) and a second direction, whose
    relative singular value is r/√18, and the 1e-12 turns that direction by
    about 0.87e-12/r.  At r = 1.6e-7 (a singular value of 3.8e-8) the turn is
    5e-6, 500 times the ``ISOTROPY_ATOL`` over which a leak is proof, so with no
    gap the certificate proves the two families different.  The guard
    withholds it.  At r = 1e-2 the turn is 1e-10 and proves nothing.  Both
    turns are far from the cut and from round-off, so the numbers planted
    decide the outcome on any machine.
    """
    def certify(r):
        grams = [np.array([np.eye(2), np.diag([1.0, 1.0 + r]), np.diag([1.0, 1.0 + error])])
                 for error in (0.0, 1e-12)]
        spans = [isotropy._intensity_span(g) for g in grams]
        verdict = isotropy._certify(0, 1, [np.zeros(3, dtype=bool)] * 2, spans, [False, False])
        return [s is not None for s in spans], verdict and (verdict.status, verdict.certificate)

    assert certify(1.6e-7) == ([False, False], None)
    assert certify(1e-2) == ([True, True], None)
    monkeypatch.setattr(isotropy, "_SPAN_GAP", (1e-9, 1e-9))
    assert certify(1.6e-7) == ([True, True], ("proved-not", "subspace"))
    assert certify(1e-2) == ([True, True], None)


@pytest.mark.parametrize("delta, edge", [(3e-4, (1e-11, 1e-6)), (1.8e-4, (1e-12, 1e-7))],
                         ids=["lower", "upper"])
def test_the_span_guard_decides_a_status_at_each_edge(monkeypatch, delta, edge):
    """Why ``isotropy._SPAN_GAP`` waits: a real singular value can lie beside either edge.

    Off a special position of P 4/m m m the certificate is withheld at the
    shipped edges and nine pairs read unresolved.  With the lower edge at
    1e-11 (3e-4 off, a value of 3.7e-12) or the upper at 1e-7 (1.8e-4 off, a
    value of 9.4e-7) the same nine read proved-not, as they do 1e-2 off the
    position with the shipped edges.  The classes are the same throughout.
    The nine leaks are 0.39 or more.  A value of 9.4e-7 keeps the round-off
    in the other pairs' leaks 20 times under the cut they are read against;
    at 1.1e-4 off it is 3.5e-7 and they come within 6 times.
    """
    nine = {(a, b) for a in (0, 1, 2) for b in (3, 4, 5)}
    found, refl = _near("4/mmm", delta, slice(6, 12))
    classes, shipped = _verdicts(found, refl)
    monkeypatch.setattr(isotropy, "_SPAN_GAP", edge)
    moved_classes, moved = _verdicts(found, refl)
    assert moved_classes == classes
    changes = {(a[0], a[1]): (a[2], b[2]) for a, b in zip(shipped, moved) if a != b}
    assert changes == dict.fromkeys(nine, ("unresolved", "proved-not"))


@pytest.mark.parametrize("case", [
    ("F m -3 m", (0, 0, 0), HALF), ("P 4/m m m", (0.13, 0.0, 0.0), GAMMA),
    ("P 4/m m m", (1.1e-4, 0.0, 0.0), GAMMA), ("P 4/m m m", (2e-2, 0.0, 0.0), GAMMA),
], ids=["F m -3 m", "general", "near-1.1e-4", "near-2e-2"])
def test_the_leak_a_certificate_reads_as_proof_has_a_gap_on_these_sites(monkeypatch, case):
    """``order_parameter.ISOTROPY_ATOL`` as ``isotropy`` uses it, where it separates.

    ``_certify`` reads a leak over it as proof that one family cannot give
    another's pattern, and ``_canonical_basis`` cuts a rank on it.  On these
    sites every value is under 1e-9 or over 1e-2; the next test has one inside.
    The value nearest the cut is round-off, magnified by a span direction kept
    at a small singular value: about 1e-11 at 2e-2 off a special position
    (kept at 7.6e-5) and 2e-10 at 1e-2 off (kept at 4.6e-6), so the site here
    is the farther one.
    """
    found, refl, _, _ = _stack(case)
    cut = _record(monkeypatch, (isotropy, "ISOTROPY_ATOL"))
    factors = [isotropy.structure_factors(isotropy._canonical_basis(c), refl) for c in found]
    grams = [isotropy.gram(f, refl.shells) for f in factors]
    silent = [isotropy._silent(f) for f in factors]
    dark = [isotropy._certificate_dark(g, s) for g, s in zip(grams, silent)]
    spans = [isotropy._intensity_span(g) for g in grams]
    for a, b in itertools.permutations(range(len(found)), 2):
        isotropy._certify(a, b, dark, spans, silent)
    _assert_gap(cut, 1e-9, 1e-2, functions=("_canonical_basis", "_certify"))


@pytest.mark.slow
def test_near_a_cubic_special_position_the_leak_decides_a_status(monkeypatch):
    """Why ``order_parameter.ISOTROPY_ATOL`` stays unaudited (Mike, #1075).

    The leak ``_certify`` reads is a continuous function of the site: 7.9e-6
    at (0.01, 0.01, 0.01) of P m -3 m.  At the shipped 1e-8 it is proof that
    S5 cannot give S10's pattern.  At 1e-5 the certificate is withheld and the
    pair reads unresolved.  The classes are the same.
    """
    found = isotropy.candidates("P m -3 m", (0.01, 0.01, 0.01), GAMMA,
                                identify_groups=False, verify=False)
    pair = tuple(next(c for c in found if c.label == name)
                 for name in ("S5(rank 1)#1", "S10(rank 1)#1"))
    found = dataclasses.replace(found, candidates=pair)
    refl = isotropy.reflections(found.lattice, 1.5)
    cut = _record(monkeypatch, (isotropy, "ISOTROPY_ATOL"))
    classes, shipped = _verdicts(found, refl)
    leaks = np.concatenate([np.ravel(v) for v in cut.seen["_certify"]])
    assert np.any((leaks > 7e-6) & (leaks < 9e-6))
    monkeypatch.setattr(isotropy, "ISOTROPY_ATOL", 1e-5)
    moved_classes, moved = _verdicts(found, refl)
    assert moved_classes == classes == ((0,), (1,))
    assert shipped[0] == (0, 1, "proved-not") and moved[0] == (0, 1, "unresolved")
    assert moved[1:] == shipped[1:]


@pytest.mark.parametrize("symbol", ["P 4", "P 3", "P 63", "P 2 3"])
def test_which_conjugate_irrep_is_dropped_does_not_move_with_the_tolerance(monkeypatch, symbol):
    """``order_parameter.ISOTROPY_ATOL`` on irrep characters, where it has a gap.

    Characters are sums of roots of unity: equal ones differ by round-off and
    different ones by far more, so the candidates of a group with a complex
    conjugate pair are the same at 1e-12 and at 1e-3.  At 10 every irrep reads as
    real and none is dropped.
    """
    def labels():
        return [c.label for c in isotropy.candidates(symbol, GENERAL_SITE, GAMMA,
                                                     identify_groups=False, verify=False)]

    shipped = labels()
    for tol in (1e-12, 1e-3):
        monkeypatch.setattr(isotropy, "ISOTROPY_ATOL", tol)
        assert labels() == shipped
    monkeypatch.setattr(isotropy, "ISOTROPY_ATOL", 10.0)
    assert len(labels()) > len(shipped)


def test_the_closure_guard_is_far_above_any_group_it_closes(monkeypatch):
    """The audit row for ``isotropy._CLOSURE_LIMIT``.

    A magnetic group modulo its cell has at most 48 rotations, 8 lattice
    points and 2 signs of time reversal, 768 elements.  The largest closure
    met is 384 (F m -3 m at Γ, displacive, a general site); these cases close at 32 or fewer.  A seed that
    generates no such group is refused.
    """
    assert isotropy._CLOSURE_LIMIT > 5 * 48 * 8 * 2
    sizes, real = [], isotropy._close_operations

    def counting(seed):
        closed = real(seed)
        sizes.append(len(closed))
        return closed

    monkeypatch.setattr(isotropy, "_close_operations", counting)
    for case in (("F m -3 m", (0, 0, 0), HALF), ("P 4/m m m", (0, 0, 0), GAMMA),
                 ("I 4_1/a c d", (0, 0.25, 0.375), (Fraction(1),) * 3)):
        isotropy.candidates(*case, identify_groups=False, verify=False)
    assert 16 <= max(sizes) <= 32

    monkeypatch.setattr(isotropy, "_CLOSURE_LIMIT", 100)
    eye = isotropy.IDENTITY.rotation
    step = MagneticOperator(eye, (Fraction(1, 101), Fraction(0), Fraction(0)), 1)
    with pytest.raises(RuntimeError, match="operator closure passed 100 elements"):
        real([step])
    monkeypatch.setattr(isotropy, "_CLOSURE_LIMIT", 101)
    assert len(real([step])) == 101


#: The synthetic stack's own pattern at amplitudes (1, 1).
SYNTHETIC_REACHED = np.array([1.0, 1.0, 2.0])


def test_when_the_dual_runs_moves_no_verdict(monkeypatch):
    """The audit row for ``isotropy.DUAL_AFTER_RESTART``.

    A certificate that passes its gate and a restart that reproduces the draw exclude each other,
    so the order they are tried in decides neither: the verdict and the lower
    end of the distance bracket are the same with the dual after 0, 1, 3 or
    all 4 restarts, on a draw out of reach, on one in reach and on one no
    certificate and no restart settles.  The upper
    end is the best fit made before the certificate, so it can only fall
    with more restarts.
    """
    def draw(target):
        return isotropy._certify_draw(target, SYNTHETIC_STACK, np.zeros(3, dtype=bool),
                                      np.random.default_rng(1), restarts=4, rtol=1e-4, draw=1)

    shipped = {name: draw(t) for name, t in (("out", SYNTHETIC_OUT), ("in", SYNTHETIC_REACHED),
                                               ("open", SYNTHETIC_IN))}
    assert [shipped[n][:2] for n in ("out", "in", "open")] == [
        (False, True), (True, False), (False, False)]
    uppers = []
    for n in (0, 1, 3, 4):
        monkeypatch.setattr(isotropy, "DUAL_AFTER_RESTART", n)
        out = draw(SYNTHETIC_OUT)
        assert out[:2] == shipped["out"][:2]
        assert out[2].d[0] == pytest.approx(shipped["out"][2].d[0], rel=1e-12)
        uppers.append(out[2].d[1])
        assert draw(SYNTHETIC_REACHED)[:2] == shipped["in"][:2]
        assert draw(SYNTHETIC_IN)[:2] == shipped["open"][:2]
    assert all(b <= a * (1.0 + 1e-12) for a, b in itertools.pairwise(uppers))
    assert uppers[-1] >= out[2].d[0] * (1.0 - 1e-12)


# --------------------------------------------------------------------------
# rows that stay unaudited: what each number decides
# --------------------------------------------------------------------------

def test_the_default_cell_decides_a_class_where_no_cell_is_given():
    """Why ``isotropy.DEFAULT_CELL_SCALE`` waits: with no ``cell=`` it settles an answer.

    Hematite's Fe site (z = 0.35534) at k = 0: S1(a) and S4(a) reproduce each other's
    pattern to d_min 1.5 Å on the stand-in cell at 5 Å (15 shells) and do not
    at 6 Å (23 shells), nor on hematite's own cell (37 shells).
    """
    case = ("R -3 c", (0, 0, 0.35534), GAMMA)
    found = isotropy.candidates(*case, identify_groups=False, verify=False)
    first, last = (next(c for c in found if c.label == name) for name in ("S1(a)", "S4(a)"))
    same = {}
    own = np.array([[5.036, 0, 0], [-2.518, 5.036 * 3**0.5 / 2, 0], [0, 0, 13.749]])
    for lattice in (isotropy.compatible_cell(case[0]), isotropy.compatible_cell(case[0], scale=6.0), own):
        refl = isotropy.reflections(isotropy.magnetic_lattice(first.cell, lattice), 1.5)
        same[len(refl.shells)] = isotropy.powder_equivalent(first, last, refl)
    assert same == {15: True, 23: False, 37: False}


def test_the_float_stack_label_falls_at_its_threshold_and_moves_no_verdict():
    """Why ``isotropy.TRANSFER_FLOAT_STACK`` waits: it is a chosen place on a continuous scale.

    One transfer, its margin under and over 1e-8: the label changes and the
    verdict does not.  The margin has two values a factor 2 apart, by whether
    round-off leaves the kernel's residual at exactly 0, and both are on the
    same side at each d.  The margins of real transfers run from 1.7e-9
    to 3.5e-4 with 14 of 246 below the threshold (its docstring), so no gap
    places it.
    """
    dark, grams_c = np.zeros(3, dtype=bool), np.array([1.0, 3.0, 1.0]).reshape(3, 1, 1)
    seen = {}
    for d in (1e-8, 2e-7):
        fires, record = isotropy._fit_transfer(_kernel_witness(), _kernel_stack(d, 0.0), dark,
                                               grams_c, [1.0])
        assert fires
        seen[d] = (record.mu / isotropy.TRANSFER_FLOAT_STACK, record.float_stack)
    assert seen[1e-8][0] < 0.5 and 2 < seen[2e-7][0] < 10
    assert (seen[1e-8][1], seen[2e-7][1]) == (True, False)


@pytest.mark.parametrize("gamma, refused", [(115.0, True), (90.1, True), (90.03, False)])
def test_the_metric_check_passes_a_wrong_setting_on_a_nearly_right_angled_cell(gamma, refused):
    """Why ``scattering.METRIC_TOL`` waits: a pseudo-orthorhombic cell sits inside it.

    A b-unique magnetic group on a c-unique cell with the magnetic atom alone
    on an inversion centre, where only the metric can tell.  It is refused at
    γ = 115° and 90.1°.  At 90.03° it passes in the wrong setting and nothing is
    said.
    """
    phase = Phase(name="e", space_group="P 1 1 21/b",
                  cell=_cell(5.2, 6.9, 8.4, 90.0, 90.0, gamma), magnetic_symmetry="14.79",
                  atoms=[_atom("Mn", "Mn", (0, 0, 0), (0.3, -0.25, 0.35), "Mn2+")])
    if refused:
        with pytest.raises(ValueError, match="does not map the cell"):
            check_group_is_structure_symmetry(phase)
    else:
        check_group_is_structure_symmetry(phase)
