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
    error_columns,
    normal_covariance,
    resolved_correlation,
)


def _rho(cov):
    s = np.sqrt(np.diag(cov))
    return cov / np.outer(s, s)


def _jac(noise_seed=None, n=400):
    """Columns 0-3 independent; 4 = 0 + 1 to within a forward difference's
    error, and 3 leans weakly on 4, as brucite's Lorentzian terms do on its
    Gaussian triple."""
    rng = np.random.default_rng(0)
    j = rng.standard_normal((n, 5))
    j[:, 3] += 0.3 * j[:, 0]
    j[:, 4] = j[:, 0] + j[:, 1]
    if noise_seed is not None:
        j[:, 4] += 0.1 * FD_STEP * np.random.default_rng(noise_seed).standard_normal(n)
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
    """The FLAT_DIRECTION reading: ρ = ±1 to rounding, at every nudge."""
    j = _jac(noise_seed=1)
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
