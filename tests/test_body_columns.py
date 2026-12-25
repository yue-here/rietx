"""WP-2314: a rigid body's columns from the structure-factor cache.

A body's origin, turn, twist and Z-matrix columns move only its atoms'
coordinates, through the body's derived block.  Until this change they went to
the peak chain, which re-runs ``phase_peaks`` at a perturbed θ, one whole
structure factor per column.  They are now ``_site_df2``'s: the cached
∂|F|²/∂x of each body atom, summed with the block's ∂x/∂θ_c from the table's
local Jacobian, as angle 4 does for a tie across atoms.

That needed one change to the block first.  An atom at a turn's centre, or on
a torsion's axis line, has a zero partial in truth, and the block computed it
at rounding size.  An analytic sum turns that into a live column where the
truth is zero (``RigidBodyBlock._zero_still_atoms`` has the measurement), so
the block now writes those partials as exact zeros.

The oracles are angle 4's: the chain rule over single-atom kernels, which is
exact, and a Richardson-extrapolated central difference of the residual.
"""
from __future__ import annotations

import numpy as np
import pytest

from rietx.optimize import least_squares as LS
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.bodies import TORSION_STILL_TOL, RigidBodyBlock
from tests.test_cross_atom_columns import (  # noqa: F401  (the autouse fixture)
    _chain_rule,
    _claimed,
    _numpy_path,
    _richardson,
)
from tests.test_structural_hoist import count_site_expansions

BODY_STATES = ["bodies", "toy_body", "bodies_site", "bodies_zmatrix",
               "bodies_site_fixed"]


def _state(name):
    from tests.test_cross_backend import CONFIGS

    model, table, _ = CONFIGS[name]()
    return model, table


@pytest.mark.parametrize("name", BODY_STATES)
def test_a_body_column_is_the_chain_rule_over_the_cache(name, monkeypatch):
    """Every body column is ``_site_df2``'s, and equals the chain rule over
    single-atom kernels to 1e-12 of its norm (rounding; 1.2e-15 the largest
    measured on darwin/arm64).  The five states cover a general origin with
    two torsions, a free origin with a restraint on a body atom, an origin on
    a special position with one turn and with none, and a Z-matrix body's
    internals."""
    model, table = _state(name)
    seen = _claimed(monkeypatch)
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    body = [c for c, p in enumerate(table.free_paths) if ".rigid_bodies." in p]
    assert body and set(body) <= set(seen)
    n = len(model.tt)
    for c in body:
        want = _chain_rule(model, table, theta, c)
        assert np.linalg.norm(want) > 0.0, table.free_paths[c]
        assert (np.linalg.norm(J[:n, c] - want)
                <= 1e-12 * np.linalg.norm(want)), table.free_paths[c]


@pytest.mark.parametrize("name", BODY_STATES)
def test_a_body_column_meets_the_converged_difference(name):
    """The whole column, restraint rows included, against a
    Richardson-extrapolated central difference of the residual at
    h = 1e-4 (radians, degrees, Å or fractional, as each input is kept).
    The bar, 1e-6 of the column's norm, is 89 times the 1.1e-8 measured
    on darwin/arm64 over these states' 43 body columns.  The peak chain's
    forward difference they replace sat 1e-7 to 4e-5 off the same
    reference."""
    model, table = _state(name)
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        if ".rigid_bodies." not in path:
            continue
        want = _richardson(residual, theta, c, 1e-4)
        assert np.linalg.norm(J[:, c] - want) <= 1e-6 * np.linalg.norm(want), path


def _block(template, torsions=()):
    return RigidBodyBlock(
        phase_base="phases.0", body_base="phases.0.rigid_bodies.0",
        atom_bases=[f"phases.0.atoms.A{i}" for i in range(len(template))],
        template=np.asarray(template, dtype=np.float64), q0=np.array([1.0, 0, 0, 0]),
        torsions=torsions, angles=[0.0] * len(torsions))


def _inputs(block, cell=(9.1, 10.3, 11.7, 88.0, 97.0, 101.0)):
    x = np.zeros(len(block.inputs))
    x[:6] = cell
    x[6:9] = (0.31, 0.42, 0.27)
    return x


def _unzeroed(block, x, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(RigidBodyBlock, "_zero_still_atoms", lambda self, jac, cell: None)
        return block.jacobian(x)


def test_an_atom_at_the_turn_centre_gets_exact_zeros(monkeypatch):
    """A template point at rounding distance from the centroid, as
    ``body_from_atoms`` leaves one, has turn partials of rounding size
    computed (the raw block, asserted nonzero, so the test can fail) and
    exact zeros written.  Every other entry is the raw block's, bit for
    bit."""
    template = [[0.8, 0.1, 0.0], [5.5e-16, -2.8e-17, 1.1e-16], [-0.8, -0.1, 0.0],
                [0.0, 0.9, 0.3]]
    block = _block(template)
    x = _inputs(block)
    raw, jac = _unzeroed(block, x, monkeypatch), block.jacobian(x)
    turn = slice(9, 9 + block.n_rot)
    assert np.abs(raw[3:6, turn]).max() > 0.0
    assert not jac[3:6, turn].any()
    keep = np.ones_like(jac, dtype=bool)
    keep[3:6, turn] = False
    assert np.array_equal(jac[keep], raw[keep])


def test_an_atom_on_a_torsion_axis_line_gets_exact_zeros(monkeypatch):
    """A moved atom on its torsion's axis line (a C≡N beyond the axis, its
    line off by rounding) does not turn with the twist: its twist column is
    exact zeros, while the moved atom off the line keeps its partials."""
    u = np.array([0.6, 0.0, 0.8])
    template = [[0.0, 0.0, 0.0], 1.5 * u, 2.7 * u + [1e-16, -2e-16, 0.0],
                1.5 * u + [0.0, 1.0, 0.0]]
    block = _block(template, torsions=[(0, 1, [2, 3])])
    x = _inputs(block)
    raw, jac = _unzeroed(block, x, monkeypatch), block.jacobian(x)
    twist = 9 + block.n_rot
    assert np.abs(raw[6:9, twist]).max() > 0.0
    assert not jac[6:9, twist].any()
    assert np.array_equal(jac[9:12, twist], raw[9:12, twist])
    assert np.linalg.norm(jac[9:12, twist]) > 1e3 * TORSION_STILL_TOL


def _expansions(monkeypatch, decline: bool) -> tuple[int, int, int, int]:
    """Site expansions in one Jacobian of the Z-matrix state, with its free
    cell and body column counts and its site count."""
    calls = count_site_expansions(monkeypatch)
    if decline:
        real = LS._site_reach_ok
        monkeypatch.setattr(LS, "_site_reach_ok", lambda ip, path, extra: (
            real(ip, path, extra) and ".rigid_bodies." not in path))
    model, table = _state("bodies_zmatrix")
    jacobian = _make_jacobian(model, table)
    theta = table.x0()
    calls[0] = 0
    jacobian(theta)
    n_cell = sum(".cell." in p for p in table.free_paths)
    n_body = sum(".rigid_bodies." in p for p in table.free_paths)
    return calls[0], n_cell, n_body, model.phases[0].sites.n_asym


def test_one_expansion_serves_every_body_column(monkeypatch):
    """WP-2314's runaway guard for the body columns, a count and never a
    timer (``tests/CLAUDE.md`` § Budgets in tests).  On the Z-matrix state the
    25 body columns cost one expansion of each site between them: the count
    is the residual's one, the cache's one and one per cell column, which
    the peak chain still builds.  Its negative control declines the body
    columns, and the peak chain then expands the whole phase once per
    column."""
    on, n_cell, n_body, n_sites = _expansions(monkeypatch, decline=False)
    assert n_body == 25
    assert on <= (n_cell + 2) * n_sites, (on, n_cell, n_sites)
    off, *_ = _expansions(monkeypatch, decline=True)
    assert off >= (n_cell + n_body) * n_sites, (off, n_cell, n_body, n_sites)
