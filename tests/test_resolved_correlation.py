"""WP-2050 — a correlation against a direction the Jacobian cannot resolve is
not a measurement.

Brucite's Gaussian size, Gaussian strain and W are one exactly flat direction,
kept by the covariance at an eigenvalue rounding sets (2.7e-15 to 4.9e-14 of
the largest under 1e-14 start nudges).  Every ρ against one of them, and
``lor_size ~ lor_strain`` beside them, then moved across the 0.98 guard as the
nudge moved, so the warning count was rounding.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx.optimize.identifiability import top_correlations
from rietx.optimize.least_squares import FD_STEP
from rietx.optimize.statistics import (
    equilibrated_eigen,
    error_columns,
    normal_covariance,
    resolved_correlation,
)


def _rho(cov):
    s = np.sqrt(np.diag(cov))
    return cov / np.outer(s, s)


def _jac(noise_seed=None, n=400, noise=0.1):
    """Columns 0-3 independent; 4 = 0 + 1 to within a forward difference's
    error, and 3 leans weakly on 4, as brucite's Lorentzian terms do on its
    Gaussian triple."""
    rng = np.random.default_rng(0)
    j = rng.standard_normal((n, 5))
    j[:, 3] += 0.3 * j[:, 0]
    j[:, 4] = j[:, 0] + j[:, 1]
    if noise_seed is not None:
        j[:, 4] += noise * FD_STEP * np.random.default_rng(noise_seed).standard_normal(n)
    return j


def _full(j):
    cov, _ = normal_covariance(j, np.ones(j.shape[0]), j.shape[1])
    return _rho(cov)


def test_independent_columns_pass_through_unchanged():
    j = np.random.default_rng(1).standard_normal((300, 4))
    corr = _full(j)
    rho, unresolved = resolved_correlation(corr, j)
    assert not unresolved.any()
    assert rho is corr or np.array_equal(rho, corr)


def test_the_members_of_an_unresolved_direction_are_named():
    j = _jac(noise_seed=1)
    rho, unresolved = resolved_correlation(_full(j), j)
    assert list(np.flatnonzero(unresolved)) == [0, 1, 4]
    assert np.isnan(rho[0, 2]) and np.isnan(rho[2, 4]) and np.isnan(rho[3, 1])


def test_a_member_pair_keeps_the_full_matrix_value():
    """The FLAT_DIRECTION reading: ρ = ±1 to rounding, at every nudge.

    The noise is a full difference step.  At a tenth the eigenvalue is 2e-15,
    where the covariance's own cut (``PINV_RCOND``) keeps or drops the direction
    by rounding: four of eight 1e-14 nudges read 0.45."""
    j = _jac(noise_seed=1, noise=1.0)
    corr = _full(j)
    rho, _ = resolved_correlation(corr, j)
    assert rho[0, 4] == corr[0, 4]
    assert abs(abs(rho[0, 4]) - 1.0) < 1e-6


def test_a_resolved_pair_is_the_same_whatever_the_rounding():
    """The full matrix's ρ between the resolved columns 2 and 3 moves with the
    noise in column 4; the projected one does not."""
    a, b = _jac(noise_seed=1), _jac(noise_seed=2)
    ra, _ = resolved_correlation(_full(a), a)
    rb, _ = resolved_correlation(_full(b), b)
    assert abs(ra[2, 3] - rb[2, 3]) < 1e-9
    assert np.allclose(np.diag(ra), 1.0) and np.allclose(np.diag(rb), 1.0)


def test_a_full_matrix_member_rho_is_rounding():
    """The premise, on the synthetic case: the same two Jacobians give
    member-against-nonmember ρ that disagree well past the message's three
    decimals."""
    fa, fb = _full(_jac(noise_seed=1)), _full(_jac(noise_seed=2))
    assert np.max(np.abs(fa[np.ix_([0, 1, 4], [2, 3])]
                         - fb[np.ix_([0, 1, 4], [2, 3])])) > 5e-4


def test_a_resolved_direction_is_not_projected():
    """At 1e3 x the forward-difference error the direction is measured: the
    cut is the Jacobian's accuracy, not GSAS-II's looser 1e-6."""
    j = _jac()
    j[:, 4] += 1e3 * FD_STEP * np.random.default_rng(3).standard_normal(j.shape[0])
    corr = _full(j)
    rho, unresolved = resolved_correlation(corr, j)
    assert not unresolved.any()
    assert np.array_equal(rho, corr)


def test_the_members_do_not_depend_on_a_columns_units():
    j = _jac(noise_seed=1)
    k = j * np.array([1.0, 1e6, 1.0, 1e-4, 1.0])
    _, ua = resolved_correlation(_full(j), j)
    _, ub = resolved_correlation(_full(k), k)
    assert np.array_equal(ua, ub)


def test_top_correlations_quotes_no_undetermined_pair():
    j = _jac(noise_seed=1)
    rho, _ = resolved_correlation(_full(j), j)
    names = ["a", "b", "c", "d", "e"]
    quoted = top_correlations(rho, names, k=10)
    assert all(np.isfinite(p.rho) for p in quoted)
    assert {(p.path_a, p.path_b) for p in quoted} == {
        ("a", "b"), ("a", "e"), ("b", "e"), ("c", "d")}


def test_a_joint_block_jacobian_is_resolved_as_its_dense_twin():
    """WP-1990 on #1475: a joint fit kept in blocks was returned unprojected,
    so its stored matrix quoted a rounding ρ the dense layout blanks.  Two
    histograms' blocks, each over the shared columns 0 and 1 and its own
    two, the unresolved direction in histogram 0's."""
    from rietx.optimize.blocked import BlockJacobian

    # histogram 0's columns 0, 1 and 4 (the direction) are its own joint
    # columns 2, 3 and 4; its 2 and 3 are the shared 0 and 1
    j = _jac(noise_seed=1)
    rng = np.random.default_rng(5)
    j1 = rng.standard_normal((300, 4))          # shared 0, 1 + its own 5, 6
    maps = [np.array([2, 3, 0, 1, 4]), np.array([0, 1, 5, 6])]
    block = BlockJacobian([j, j1], maps, [400, 300], [0, 0], 7)
    dense = block.toarray()
    full = _full(dense)
    rho_d, un_d = resolved_correlation(full, dense)
    rho_b, un_b = resolved_correlation(full, block)
    assert list(np.flatnonzero(un_d)) == [2, 3, 4]   # the dense layout blanks
    np.testing.assert_array_equal(un_b, un_d)
    np.testing.assert_array_equal(np.isnan(rho_b), np.isnan(rho_d))
    finite = np.isfinite(rho_d)
    np.testing.assert_allclose(rho_b[finite], rho_d[finite], rtol=0, atol=1e-9)


def _repeated(n_patterns):
    """One pattern's eight columns as the blocks of a joint fit: 0 and 1 shared,
    the rest each pattern's own.  Of those, 2, 3 and 4 are one flat direction
    (4 = 2 + 3), and 5 and 6 are a pair the data determine with 1 - |rho| at
    2e-11, 2.5x the cut of eight columns."""
    from rietx.optimize.blocked import BlockJacobian

    rng = np.random.default_rng(7)
    q = np.linalg.qr(rng.standard_normal((40, 8)))[0]
    j = q.copy()
    j[:, 4] = q[:, 2] + q[:, 3]
    j[:, 6] = q[:, 5] + np.sqrt(4e-11) * q[:, 6]
    maps = [np.concatenate([[0, 1], 2 + 6 * h + np.arange(6)]) for h in range(n_patterns)]
    block = BlockJacobian([j] * n_patterns, maps, [40] * n_patterns,
                          [0] * n_patterns, 2 + 6 * n_patterns)
    return block, maps


@pytest.mark.parametrize("layout", ["dense", "blocked"])
@pytest.mark.parametrize("n_patterns", [1, 2, 12])
def test_the_cut_does_not_grow_with_the_patterns_of_a_joint_fit(n_patterns, layout):
    """#1475, review round 4: with every free column in the count, the cut of a
    joint fit passed a direction each pattern determines once there were enough
    patterns (brucite's zero shift with displacement, between 30 and 40), and
    every pair with it was blanked.  Two patterns' own columns share no row, so
    the count is one pattern's.  The flat direction stays blanked at any size."""
    block, maps = _repeated(n_patterns)
    dense = block.toarray()
    jac, col_maps = (block, None) if layout == "blocked" else (dense, maps)
    rho, unresolved = resolved_correlation(_full(dense), jac, col_maps)
    flat = {int(c) for cm in maps for c in cm[[2, 3, 4]]}
    assert set(np.flatnonzero(unresolved)) == flat
    kept = np.flatnonzero(~unresolved)
    assert np.isfinite(rho[np.ix_(kept, kept)]).all()
    assert np.isnan(rho[np.ix_(sorted(flat), kept)]).all()


def test_the_count_bounds_the_error_of_a_joint_jacobian():
    """The derivation in ``error_columns``: errors of length 1 per column,
    all of a pattern's aligned, reach the square root of the count only when
    the shared ones align with the largest pattern's, and never pass it."""
    maps = [np.array([0, 1, 2, 3, 4]), np.array([0, 1, 5, 6]), np.array([0, 1, 7])]
    live = np.ones(8, dtype=bool)
    assert error_columns(live, maps) == 2 + 3
    error = np.zeros((3, 8))                    # one row per pattern
    for h, cm in enumerate(maps):
        error[h, cm[2:]] = 1.0
    error[0, :2] = 1.0
    assert np.linalg.norm(error, 2) == pytest.approx(np.sqrt(5.0))
    rng = np.random.default_rng(3)
    for _ in range(50):
        e = np.zeros((30, 8))
        for h, cm in enumerate(maps):
            e[10 * h:10 * h + 10, cm] = rng.standard_normal((10, len(cm)))
        e /= np.linalg.norm(e, axis=0)
        assert np.linalg.norm(e, 2) <= np.sqrt(5.0)
    # a column that moves nothing carries no error, and one map is a single fit
    live[[1, 2]] = False
    assert error_columns(live, maps) == 1 + 2
    assert error_columns(live, [np.arange(8)]) == error_columns(live) == 6


def test_another_tables_column_maps_are_refused():
    """The likeliest misuse: maps taken before a stage freed more columns, or
    of one pattern only.  Counting on them would set the cut too low."""
    block, maps = _repeated(2)
    dense = block.toarray()
    for wrong in (maps[:1], [cm + 1 for cm in maps], []):
        with pytest.raises(ValueError, match="column maps do not cover"):
            resolved_correlation(_full(dense), dense, wrong)


# -- a Pawley solve: exact intensity columns after the parameters (WP-1990) --

def _pawley_jac(noise_seed=1, n_exact=40, n=600):
    """:func:`_jac`'s five parameters and ``n_exact`` intensities they lean on."""
    j = _jac(noise_seed, n)
    rng = np.random.default_rng(11)
    peaks = rng.standard_normal((n, n_exact))
    j[:, :4] += 0.3 * peaks[:, :4]
    j[:, 4] += 0.3 * (peaks[:, 0] + peaks[:, 1])
    return np.hstack([j, peaks])


def test_a_pawley_solve_is_resolved_against_its_intensities():
    """The members are the ones the Rietveld matrix names, a resolved pair holds
    its value whatever the rounding, and the intensities count in it: it is the
    whole matrix's, not the parameters' own."""
    j = _pawley_jac()
    full = _full(j)
    rho, unresolved = resolved_correlation(full[:5, :5], j, n_exact=40)
    assert list(np.flatnonzero(unresolved)) == [0, 1, 4]
    assert np.isnan(rho[0, 2]) and np.isnan(rho[4, 3])
    whole, _ = resolved_correlation(full, j)
    assert rho[2, 3] == pytest.approx(whole[2, 3], abs=1e-9)
    again = _pawley_jac(noise_seed=2)
    other, _ = resolved_correlation(_full(again)[:5, :5], again, n_exact=40)
    assert other[2, 3] == pytest.approx(rho[2, 3], abs=1e-6)
    alone, _ = resolved_correlation(_full(j[:, :5]), j[:, :5])
    assert abs(alone[2, 3] - rho[2, 3]) > 1e-3


def test_the_covariance_solves_eigendecomposition_gives_the_same_answer():
    j = _pawley_jac()
    corr = _full(j)[:5, :5]
    mine, _ = resolved_correlation(corr, j, n_exact=40)
    shared, _ = resolved_correlation(corr, j, n_exact=40, eigen=equilibrated_eigen(j))
    assert np.array_equal(mine, shared, equal_nan=True)
    with pytest.raises(ValueError, match="was not built from"):
        resolved_correlation(corr, j.copy(), n_exact=40, eigen=equilibrated_eigen(j))


def test_exact_columns_do_not_raise_the_cut():
    """A direction the data resolve at 20 times ``n·FD_STEP²`` stays resolved
    beside 200 intensities.  Counted among the columns that carry a difference
    error, they would put the cut above it."""
    rng = np.random.default_rng(4)
    j = rng.standard_normal((900, 203))
    j[:, 1] = j[:, 0] + np.sqrt(2 * 60) * FD_STEP * rng.standard_normal(900)
    unit = j[:, :3] / np.linalg.norm(j[:, :3], axis=0)
    lam = np.linalg.eigvalsh(unit.T @ unit)[0]
    assert 10 * 3 * FD_STEP**2 < lam < 203 * FD_STEP**2
    corr = _full(j)
    assert not resolved_correlation(corr[:3, :3], j, n_exact=200)[1].any()
    assert resolved_correlation(corr, j)[1][:2].all()


def test_a_joint_pawley_block_jacobian_is_resolved_as_its_dense_twin():
    """Two patterns, columns 0-1 shared, 2-4 and 5-7 each one's own with its own
    exact triple, 8 onward the intensities.  The blocked route never forms the
    whole inverse, and gives the dense one's numbers."""
    from rietx.optimize.blocked import BlockJacobian

    rng = np.random.default_rng(6)
    blocks, maps = [], []
    for h in range(2):
        own = _pawley_jac(noise_seed=h + 1, n_exact=12)
        shared = rng.standard_normal((600, 2)) + 0.2 * own[:, [2, 5]]
        blocks.append(np.hstack([shared, own[:, [0, 1, 4]], own[:, 5:]]))
        maps.append(np.r_[0:2, 2 + 3 * h:5 + 3 * h, 8 + 12 * h:20 + 12 * h])
    bj = BlockJacobian(blocks, maps, [600, 600], [0, 0], 32)
    dense = bj.toarray()
    corr = _full(dense)[:8, :8]
    a, gone_a = resolved_correlation(corr, bj, n_exact=24)
    b, gone_b = resolved_correlation(corr, dense, [m[m < 8] for m in maps], n_exact=24)
    assert list(np.flatnonzero(gone_a)) == list(range(2, 8)) == list(np.flatnonzero(gone_b))
    assert np.array_equal(np.isnan(a), np.isnan(b))
    assert a[0, 1] == pytest.approx(b[0, 1], abs=1e-9)
    assert abs(b[0, 1]) > 1e-3


@pytest.mark.parametrize("noise, flat", [(1e-6, True), (3e-6, True), (1e-5, False)])
def test_a_flat_direction_through_a_shared_column_is_cut_alike_in_both_layouts(
        noise, flat):
    """A shared W against each pattern's own size and strain.  The border's Schur
    complement gives such a direction several times the whole matrix's
    eigenvalue, so at 3e-6 a cut on the complement's own kept what the dense
    layout projects out."""
    from rietx.optimize.blocked import BlockJacobian

    rng = np.random.default_rng(0)
    t = np.linspace(0.1, 1.1, 800)
    blocks, maps = [], []
    for h in range(2):
        base = rng.standard_normal(800)
        w = base + noise * np.linalg.norm(base) / np.sqrt(800) * rng.standard_normal(800)
        other = rng.standard_normal((800, 2))
        blocks.append(np.column_stack([w, other[:, 0], base / np.cos(t) ** 2,
                                       base * np.tan(t) ** 2, other[:, 1],
                                       rng.standard_normal((800, 30))]))
        maps.append(np.r_[0:2, 2 + 3 * h:5 + 3 * h, 8 + 30 * h:38 + 30 * h])
    bj = BlockJacobian(blocks, maps, [800, 800], [0, 0], 68)
    dense = bj.toarray()
    corr = _full(dense)[:8, :8]
    a, gone_a = resolved_correlation(corr, bj, n_exact=60)
    b, gone_b = resolved_correlation(corr, dense, [m[m < 8] for m in maps], n_exact=60)
    assert list(np.flatnonzero(gone_b)) == ([0, 2, 3, 5, 6] if flat else [])
    assert list(np.flatnonzero(gone_a)) == list(np.flatnonzero(gone_b))
    np.testing.assert_allclose(a, b, atol=1e-6)


def test_a_turned_body_keeps_a_pawley_solves_resolved_correlations():
    """A rigid body's commit mixes its rotation columns (``rechart_outcome``).
    The intensities' columns are not on the outcome, so the resolved matrix is
    carried through the turn: it is what resolving J·T gives, blanks included.

    Whatever the rounding: a 1e-14 nudge moves the solver's own esds by 3e-4
    here, through the unresolved direction, and a turn made on those moved the
    ρ by 6e-5 on five of eleven nudges and on Linux."""
    from rietx.optimize.least_squares import LSQOutcome, _pawley_resolved, rechart_outcome

    j = _pawley_jac()
    turn = np.array([[0.9, -0.3], [0.4, 1.1]])

    def outcome_of(jac):
        cov, _ = normal_covariance(jac, np.ones(len(jac)), jac.shape[1])
        sd = np.sqrt(np.diag(cov))
        corr = cov / np.outer(sd, sd)
        return LSQOutcome(np.zeros(5), 1.0, 1.0, 1, "converged", jac[:, :5], sd[:5],
                          corr[:5, :5], n_aux=40, resolved=_pawley_resolved(jac, corr, sd, 5))

    # two resolved columns: the numbers of the turned solve
    t = np.eye(5)
    t[np.ix_([2, 3], [2, 3])] = turn
    whole = np.eye(45)
    whole[:5, :5] = t
    want = outcome_of(j @ whole).resolved
    rng = np.random.default_rng(5)
    for size in [0.0] + [1e-14] * 5:
        nudged = outcome_of(j * (1.0 + size * rng.standard_normal(j.shape)))
        got = rechart_outcome(nudged, np.zeros(5), t).resolved
        assert np.array_equal(np.isnan(got.rho), np.isnan(want.rho)) and np.isnan(got.rho[0, 2])
        assert got.rho[2, 3] == pytest.approx(want.rho[2, 3], abs=1e-9)
        # the esds turn with it, up to their common factor
        assert got.esd[2] / got.esd[3] == pytest.approx(want.esd[2] / want.esd[3], rel=1e-9)
    # a resolved column mixed with an unresolved one has no ρ with either kind
    t = np.eye(5)
    t[np.ix_([1, 2], [1, 2])] = turn
    got = rechart_outcome(outcome_of(j), np.zeros(5), t).resolved.rho
    assert np.isnan(got[2, [0, 1, 3, 4]]).all() and got[2, 2] == pytest.approx(1.0)


def test_a_blocked_inverse_over_some_rows_is_that_block_of_the_whole():
    from rietx.optimize.blocked import BlockJacobian, _Arrow, _Schur

    rng = np.random.default_rng(8)
    blocks = [rng.standard_normal((200, 6)) for _ in range(2)]
    blocks[1][:, 5] = blocks[1][:, 3] - blocks[1][:, 4]
    bj = BlockJacobian(blocks, [np.r_[0:2, 2:6], np.r_[0:2, 6:10]], [200, 200], [0, 0], 10)
    sch = _Schur(_Arrow(bj), 1e-12)
    assert sch.q is not None
    rows = np.array([1, 0, 3, 7, 9])
    np.testing.assert_allclose(sch.inverse_over(rows), sch.inverse()[np.ix_(rows, rows)],
                               atol=1e-10)


def test_a_parameter_with_no_esd_has_no_correlation_a_moment_included():
    """What the result quotes.  The guards' matrix keeps the number, and the
    magnetic report finds a pair of moments through the live covariance (#1075)."""
    from types import SimpleNamespace

    from rietx.strategy.staged import quoted_correlation

    free = ["vars.a", "vars.b", "phases.0.atoms.0.moment.dof0",
            "phases.0.atoms.1.moment.dof0", "phases.0.scale"]
    corr = np.full((5, 5), 0.5) + 0.5 * np.eye(5)
    out = quoted_correlation(
        corr, SimpleNamespace(stderr_internal=np.array([np.inf] * 4 + [1.0])), free)
    assert np.isnan(out[0, 1]) and np.isnan(out[1, 0]) and out[0, 0] == 1.0
    assert np.isnan(out[0, 4]) and np.isnan(out[4, 1])
    assert np.isnan(out[2, 3]) and np.isnan(out[0, 2]) and np.isnan(out[2, 4])
    assert (np.diag(out) == 1.0).all()
    assert corr[0, 1] == 0.5
