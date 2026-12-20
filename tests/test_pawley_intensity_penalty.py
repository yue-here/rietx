"""Wright's penalty on the size of the Pawley intensities, as rows (WP-2368).

``CompiledModel.build_pawley_restraint(intensity_penalty=P)`` adds one row
per on-data column below the restraint matrix, √(P/ΣI₀²)·√q_c·I_c, so that at
the stage's starting intensities the rows add P to the sum of squares
(Wright 2004, Z. Kristallogr. 219, 791, p.794).  The backends' agreement on
these rows is ``tests/test_cross_backend.py``'s ``pawley_penalty`` row.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import PatternData
from rietx.model import rows as row_layout
from rietx.model.forward import compile_model
from rietx.optimize.least_squares import (
    _make_jacobian,
    _make_residual,
    _pawley_tail_pattern,
)
from rietx.params.vector import ParameterTable
from tests.test_pawley import _overlapped_lab6


def _state():
    """Cu LaB6 to 107.2°: lattice-merged columns (q < 1), and a reflection
    just past the data's end that carries the off-data ridge, so both of the
    builder's exclusions are exercised."""
    structure, instrument = _overlapped_lab6()
    instrument.source.dispersion = None
    grid = np.arange(15.0, 107.2, 0.03)
    pattern = PatternData(two_theta=grid.tolist(), intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "instrument.profile.w", "instrument.background.c0"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, instrument, pattern, mode="pawley",
                          moving_paths=set(table.moving_paths))
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    pb = model.pawley
    assert pb.merged and pb.off_data, "the state must carry both exclusions"
    return model, table


def _penalty_part(model, table, theta):
    """The penalty rows of the residual at ``theta``."""
    blk = row_layout.block(model, "pawley_restraint")
    n_res = 0 if model.pawley.restraint is None else model.pawley.restraint.shape[0]
    return _make_residual(model, table)(theta)[blk.start + n_res:blk.stop]


def test_the_rows_add_the_weight_at_the_start_and_sum_over_reflections():
    """At I₀ the rows' sum of squares is the weight.  At any I it is
    weight·ΣI²/ΣI₀², both sums over the on-data *reflections*, so a merged
    column weighs as its members would (Wright's sum is over reflections)."""
    model, table = _state()
    weight = 123.0
    model.build_pawley_restraint(intensity_penalty=weight)
    pb = model.pawley
    x0 = model.pawley_x0()
    start = _penalty_part(model, table, np.concatenate([table.x0(), x0]))
    assert len(start) == len(pb.penalty_cols)
    assert float(start @ start) == pytest.approx(weight, rel=1e-12)

    def on_reflection_sum(cols):
        refl = np.concatenate([pb.expand(cols, ip) for ip in range(len(pb.phase_slices))])
        return float(np.sum(refl[~np.isin(pb.refl_col, pb.off_data)] ** 2))

    moved = x0 * np.random.default_rng(2368).uniform(0.2, 3.0, len(x0))
    rows = _penalty_part(model, table, np.concatenate([table.x0(), moved]))
    assert float(rows @ rows) == pytest.approx(
        weight * on_reflection_sum(moved) / on_reflection_sum(x0), rel=1e-12)
    assert len(set(np.round(pb.penalty_scale, 15))) > 1, "a merged column weighs apart"


def test_the_off_data_columns_carry_the_ridge_and_not_the_penalty():
    model, table = _state()
    model.build_pawley_restraint(intensity_penalty=1.0)
    pb = model.pawley
    cols = set(pb.penalty_cols.tolist())
    assert not cols & set(pb.off_data)
    assert cols | set(pb.off_data) == set(range(pb.n))


def test_a_stage_without_the_penalty_computes_what_it_did_before():
    """Absent, every number is bit-identical: rebuilt without a weight after a
    stage with one, the residual and the Jacobian are the ones never touched."""
    model, table = _state()
    model.build_pawley_restraint()
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    r_before = _make_residual(model, table)(theta)
    J_before = _make_jacobian(model, table)(theta)
    model.build_pawley_restraint(intensity_penalty=50.0)
    assert len(_make_residual(model, table)(theta)) > len(r_before)
    for absent in ({}, {"intensity_penalty": None}, {"intensity_penalty": 0.0}):
        model.build_pawley_restraint(**absent)
        assert model.pawley.penalty_cols is None
        assert np.array_equal(_make_residual(model, table)(theta), r_before)
        assert np.array_equal(_make_jacobian(model, table)(theta), J_before)


@pytest.mark.parametrize("bad", [-1.0, float("inf"), float("nan")])
def test_a_weight_that_is_not_finite_and_non_negative_is_refused(bad):
    model, _table = _state()
    with pytest.raises(ValueError, match="intensity_penalty"):
        model.build_pawley_restraint(intensity_penalty=bad)


def test_the_jacobian_holds_the_diagonal_and_the_sparse_pattern_finds_it():
    model, table = _state()
    model.build_pawley_restraint(overlap=1.0, intensity_penalty=10.0)
    pb = model.pawley
    n_table = len(table.free_paths)
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    J = _make_jacobian(model, table)(theta)
    assert J.shape[0] == len(_make_residual(model, table)(theta)) == row_layout.n_rows(model)
    blk = row_layout.block(model, "pawley_restraint")
    n_res = pb.restraint.shape[0]
    stripe = J[blk.start + n_res:blk.stop]
    expect = np.zeros((len(pb.penalty_cols), J.shape[1]))
    expect[np.arange(len(pb.penalty_cols)), n_table + pb.penalty_cols] = pb.penalty_scale
    assert np.array_equal(stripe, expect)
    # every nonzero of the intensity tail sits inside the pattern the sparse
    # normal equations read (WP-2011), the diagonal included
    row, indptr = _pawley_tail_pattern(model)
    inside = np.zeros((J.shape[0], pb.n), dtype=bool)
    inside[row, np.repeat(np.arange(pb.n), np.diff(indptr))] = True
    assert not np.any((J[:, n_table:] != 0.0) & ~inside)
