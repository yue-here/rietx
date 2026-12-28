"""How firmly the data fix a Pawley background (WP-2368).

``RefinementResult.y_background_esd`` is ``optimize.background_band.background_esd``
on the data rows of the answer's Jacobian. These tests pin what it is (the esd a
brute-force inverse gives), where it is absent, and that a direction the data do
not fix comes back undetermined rather than small.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Refinement
from rietx.model import rows as row_layout
from rietx.model.forward import compile_model
from rietx.optimize.background_band import background_columns, background_esd
from rietx.optimize.least_squares import _make_jacobian, _make_residual, fd_step
from rietx.optimize.statistics import berar_lelann_factor
from rietx.params.vector import ParameterTable
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


@pytest.fixture(scope="module")
def pawley(pattern):
    s, ins = perturbed_models()
    return Refinement(s, ins, history=False).fit(pattern, mode="pawley", telemetry=False,
                                                 plan="mccusker_default")


def _compiled(pattern, background=None):
    s, ins = perturbed_models()
    if background is not None:
        ins.background = background
    model = compile_model(s, ins, pattern, mode="pawley")
    table = ParameterTable(s, ins)
    table.set_vary(["*"], False)
    table.set_vary(["instrument.background.*", "phases.0.cell.a",
                    "instrument.zero_shift"], True)
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    jac = np.asarray(_make_jacobian(model, table)(theta), dtype=np.float64)
    resid = np.asarray(_make_residual(model, table)(theta), dtype=np.float64)
    return model, table, theta, jac, resid


def test_a_pawley_result_carries_the_esd_at_every_channel(pawley):
    esd = pawley.y_background_esd
    assert esd is not None and len(esd) == len(pawley.two_theta)
    assert all(e is not None and e > 0.0 for e in esd)
    # a clean LaB6 pattern fixes its background to under 2 % of the counts
    ratio = np.asarray(esd) / np.asarray(pawley.y_obs)
    assert ratio.max() < 0.02
    pytest.importorskip("matplotlib")
    OUT.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result

    plot_result(pawley, path=str(OUT / "pawley_background_esd_lab6.png"))


def test_the_field_survives_a_json_round_trip(pawley):
    back = type(pawley).model_validate_json(pawley.model_dump_json())
    assert back.y_background_esd == pawley.y_background_esd


def test_outside_pawley_the_field_is_absent(pattern):
    s, ins = perturbed_models()
    res = Refinement(s, ins, history=False).fit(pattern, telemetry=False, plan="mccusker_default")
    assert res.y_background_esd is None


def test_with_no_free_background_term_it_is_absent(pattern):
    s, ins = perturbed_models()
    r = Refinement(s, ins, history=False)
    r.hold("instrument.background.*")
    assert r.fit(pattern, mode="pawley", telemetry=False,
                 plan="mccusker_default").y_background_esd is None


def test_it_is_the_esd_a_brute_force_inverse_gives(pattern):
    """f·√(gᵀ·χ²_red·(J_dᵀJ_d)⁻¹·g), every free column marginalised, data rows only."""
    model, table, theta, jac, resid = _compiled(pattern)
    curve = background_esd(model, table, theta, jac, resid, data_rows_only=True)
    n_data = row_layout.layout(model)[0].n
    jd, rd = jac[:n_data], resid[:n_data]
    live = np.any(jd != 0.0, axis=0)
    jl = jd[:, live]
    d = 1.0 / np.linalg.norm(jl, axis=0)       # Jacobi scaling, then a plain inverse
    e = (jl * d).T @ (jl * d)
    assert np.linalg.cond(e) < 1e8
    cov = d[:, None] * np.linalg.inv(e) * d * (rd @ rd) / (len(rd) - jd.shape[1])
    g = np.zeros((n_data, jd.shape[1]))
    n_table = len(table.free_paths)
    for k in background_columns(model, table):
        h = fd_step(float(theta[k]))
        up, dn = theta[:n_table].copy(), theta[:n_table].copy()
        up[k] += h
        dn[k] -= h
        g[:, k] = (model.background(table.decode(up))
                   - model.background(table.decode(dn))) / (2 * h)
    gl = g[:, live]
    brute = berar_lelann_factor(rd) * np.sqrt(np.einsum("ni,ij,nj->n", gl, cov, gl))
    assert not curve.undetermined.any()
    np.testing.assert_allclose(curve.esd, brute, rtol=1e-8)


def test_a_smoothness_penalty_is_left_out(pattern):
    """Kept, a P-spline's penalty rows make the curve look fixed by the data."""
    bkg = rx.auto_background(pattern, seed=True).background
    model, table, theta, jac, resid = _compiled(pattern, bkg)
    assert row_layout.n_rows(model) > len(model.tt)
    data = background_esd(model, table, theta, jac, resid, data_rows_only=True)
    kept = background_esd(model, table, theta, jac, resid, data_rows_only=False)
    assert np.median(data.esd / kept.esd) > 1.0


def test_a_direction_the_data_do_not_fix_is_undetermined_never_small(pattern):
    """Two background columns made identical: their difference is unmeasured."""
    model, table, theta, jac, resid = _compiled(pattern)
    c0, c1 = background_columns(model, table)[:2]
    jac = jac.copy()
    jac[:, c1] = jac[:, c0]
    curve = background_esd(model, table, theta, jac, resid, data_rows_only=True)
    # T0 − T1 is zero only where T1 = 1, at the top of the range
    assert curve.undetermined.mean() > 0.9
    assert curve.column_unmeasured


def test_a_dead_background_column_marks_the_channels_it_moves(pattern):
    model, table, theta, jac, resid = _compiled(pattern)
    c0 = background_columns(model, table)[0]
    jac = jac.copy()
    jac[:, c0] = 0.0
    curve = background_esd(model, table, theta, jac, resid, data_rows_only=True)
    assert curve.undetermined.all()
