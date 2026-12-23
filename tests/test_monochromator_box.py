"""WP-2324: the pseudo-Voigt convolved with a centred box of width
b(θ) = |box_a + box_b·tanθ| (``model/profiles/box.py``).

Verification only (Rule 2's gate).  The kernel against an independent
quadrature of the pseudo-Voigt over the box, its own small-box switch, its
partials against central differences and its area; the model's off state
against the code it ran before the term; the analytic Jacobian columns
against finite differences of the residual, box coefficients freed alone
included (a box path that missed the peak chain would come back zero); the
refusals; a planted box recovered from a synthetic constant-wavelength
neutron pattern, and its negative arm.  All data synthetic.  The term is
*not yet validated*: no independent measurement of an instrument's line
shape is held.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from scipy.integrate import quad

from rietx.model import compiled
from rietx.model.forward import WINDOW_AREA_TOL, compile_model, window_loss
from rietx.model.profiles.box import (
    BOX_SERIES_RATIO,
    _by_mask,
    _by_rows,
    _closed_derivs,
    _series_derivs,
    box_width,
    pv_box,
    pv_box_basis,
    pv_box_derivs,
)
from rietx.model.profiles.pseudovoigt import pseudo_voigt, pseudo_voigt_basis
from rietx.optimize.least_squares import (
    _make_jacobian,
    _make_residual,
    run_least_squares,
)
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Instrument, ProfileTCHZ
from rietx.schemas.pattern import PatternData
from rietx.schemas.peak_equation import PeakEquation
from tests.test_schemas import make_lab6
from tests.test_v02_core import ANALYTIC_FAMILIES, _lab_state

ETAS = (0.0, 0.5, 1.0)
GAMMA = 0.8
BOX = ("instrument.profile.box_a", "instrument.profile.box_b")


# ----------------------------------------------------------------------
# the kernel
# ----------------------------------------------------------------------
def _box_mean_by_quad(x: float, gamma: float, eta: float, b: float) -> float:
    """(1/b)∫ pV over [x − b/2, x + b/2]: adaptive quadrature for a box of a
    tenth of a FWHM or more, and a 64-point Gauss–Legendre rule below, where
    the adaptive rule's own stop leaves 1e-11 (measured) and pV is a
    polynomial to rounding over the box."""
    if b >= 0.1 * gamma:
        val, _err = quad(lambda s: float(pseudo_voigt(np.array(s), gamma, eta)),
                         x - 0.5 * b, x + 0.5 * b, epsabs=0.0, epsrel=1e-13,
                         limit=200)
        return val / b
    t, w = np.polynomial.legendre.leggauss(64)
    return float(np.sum(w * pseudo_voigt(x + 0.5 * b * t, gamma, eta)) / 2.0)


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("ratio", [1e-6, BOX_SERIES_RATIO * (1 - 1e-6),
                                   BOX_SERIES_RATIO * (1 + 1e-6), 0.1, 1.0, 5.0])
def test_closed_form_is_the_box_mean_of_the_pseudo_voigt(eta, ratio):
    """Ω_b against a quadrature of pV over the box, across both branches,
    from the centre to 10 FWHM past the box edge: within 1e-11 of Ω_b's peak.
    (The quadrature is the reference's own rounding; both branches sit
    within 2e-15 of 40-digit arithmetic, measured when the switch was set.)"""
    b = ratio * GAMMA
    x = np.linspace(-(0.5 * b + 10 * GAMMA), 0.5 * b + 10 * GAMMA, 61)
    got = pv_box(x, GAMMA, eta, b)
    want = np.array([_box_mean_by_quad(xi, GAMMA, eta, b) for xi in x])
    assert np.max(np.abs(got - want)) < 1e-11 * np.max(want)


@pytest.mark.parametrize("eta", ETAS)
def test_the_small_box_switch_is_continuous(eta):
    """At the switch and one ulp under it, Ω_b within 1e-14 of its peak and
    ∂Ω_b/∂b within 1e-10 of its own: the switch moves nothing either branch
    does not already carry (each is within 3e-15 and 3e-12 of 40-digit
    arithmetic there, measured when the switch was set)."""
    x = np.linspace(-6 * GAMMA, 6 * GAMMA, 241)
    at = BOX_SERIES_RATIO * GAMMA
    below = pv_box_derivs(x, GAMMA, eta, np.nextafter(at, 0.0))
    above = pv_box_derivs(x, GAMMA, eta, at)
    for k, bar in ((0, 1e-14), (1, 1e-12), (2, 1e-12), (3, 1e-12), (4, 1e-10)):
        scale = np.max(np.abs(above[k]))
        assert np.max(np.abs(above[k] - below[k])) < bar * scale, k


def _mixed_rows(n_rows=60, n_points=121):
    """Rows on both sides of the small-box switch, zero boxes and rows a part
    in 1e6 either side of the switch among them, both signs of x and far
    tails."""
    rng = np.random.default_rng(2324)
    gamma = rng.uniform(0.05, 0.9, (n_rows, 1))
    eta = rng.uniform(0.0, 1.0, (n_rows, 1))
    b = np.abs(rng.uniform(-0.3, 2.0, (n_rows, 1)))
    b[::5] = 0.0
    b[1::5] = BOX_SERIES_RATIO * gamma[1::5] * (1.0 + 1e-6)
    b[2::5] = BOX_SERIES_RATIO * gamma[2::5] * (1.0 - 1e-6)
    x = np.linspace(-1.0, 1.0, n_points)[None, :] * (30.0 * gamma + 2.0 * b)
    return x, gamma, eta, b


@pytest.mark.parametrize("fcj_shaped", [False, True])
def test_one_branch_per_row_is_the_mask_form_bit_for_bit(fcj_shaped):
    """numpy sends each row of a batched call to its own branch, and each
    element of the Gaussian difference to erfc or erf, where the traced
    backends evaluate both and select.  The two forms are ``array_equal`` in
    Ω_b and all four partials, on the (rows, points) shape of the symmetric
    rows and the (rows, nodes, points) shape of an FCJ bucket.  The row form
    is asked for directly as well, so the comparison cannot pass by both
    sides having taken the mask."""
    x, gamma, eta, b = _mixed_rows()
    if fcj_shaped:
        nodes = np.linspace(-0.2, 0.2, 4)[None, :, None]
        x, gamma, eta, b = (x[:, None, :] - nodes, gamma[:, :, None],
                            eta[:, :, None], b[:, :, None])
    small = (b < BOX_SERIES_RATIO * gamma).ravel()
    assert small.any() and not small.all()
    by_rows = _by_rows(_closed_derivs, _series_derivs, x, gamma, eta, b)
    assert by_rows is not None
    by_mask = _by_mask(_closed_derivs, _series_derivs, x, gamma, eta, b)
    got = pv_box_derivs(x, gamma, eta, b)
    for k in range(5):
        assert np.array_equal(by_rows[k], by_mask[k]), k
        assert np.array_equal(got[k], by_mask[k]), k
        assert np.all(np.isfinite(got[k])), k
    assert np.array_equal(pv_box(x, gamma, eta, b), by_mask[0])


def test_a_switch_that_is_not_per_row_takes_the_mask():
    """A box width that varies along a row gives the row form nothing to
    split on: it declines, and the call is the mask form's answer."""
    x, gamma, eta, _b = _mixed_rows(n_rows=8)
    b = 0.2 * np.abs(x)
    small = b < BOX_SERIES_RATIO * gamma
    assert small.any() and not small.all()
    assert _by_rows(_closed_derivs, _series_derivs, x, gamma, eta, b) is None
    want = _by_mask(_closed_derivs, _series_derivs, x, gamma, eta, b)
    got = pv_box_derivs(x, gamma, eta, b)
    for k in range(5):
        assert np.array_equal(got[k], want[k]), k


@pytest.mark.parametrize("eta", ETAS)
def test_zero_box_is_the_pseudo_voigt_exactly(eta):
    """b = 0 draws pV in its basis arithmetic, bit for bit, and every partial
    is pV's own, with ∂Ω/∂b exactly 0 (a centred box is even in b)."""
    x = np.linspace(-5, 5, 101)
    assert np.array_equal(pv_box(x, GAMMA, eta, 0.0),
                          pseudo_voigt_basis(x, GAMMA, eta))
    assert np.array_equal(pv_box_basis(x, GAMMA, eta, 0.3),
                          pv_box(x, GAMMA, eta, 0.3))
    om, dx, dg, de, db = pv_box_derivs(x, GAMMA, eta, 0.0)
    assert np.array_equal(om, pv_box(x, GAMMA, eta, 0.0))
    assert not np.any(db)


@pytest.mark.parametrize("eta", [0.1, 0.5, 0.9])
@pytest.mark.parametrize("b", [0.01, 0.3, 1.5, 4.0])
def test_partials_match_central_differences(eta, b):
    x = np.linspace(-6, 6, 241)
    an = pv_box_derivs(x, GAMMA, eta, b)
    h = 1e-6

    def f(dx=0.0, dg=0.0, de=0.0, dbx=0.0):
        return pv_box(x + dx, GAMMA + dg, eta + de, b + dbx)

    for k, kw in ((1, "dx"), (2, "dg"), (3, "de"), (4, "dbx")):
        fd = (f(**{kw: h}) - f(**{kw: -h})) / (2 * h)
        scale = np.max(np.abs(an[k]))
        assert np.max(np.abs(an[k] - fd)) < 1e-6 * scale, (kw, b)


@pytest.mark.parametrize("eta", ETAS)
@pytest.mark.parametrize("b", [0.0, 0.02, 1.0, 6.0])
def test_unit_area(eta, b):
    area, _ = quad(lambda s: float(pv_box(np.array(s), GAMMA, eta, b)),
                   -np.inf, np.inf, epsabs=1e-13, limit=400)
    assert area == pytest.approx(1.0, abs=1e-9)


def test_width_law_and_its_focusing_zero():
    """|a + b·tanθ| at θ = half the position, zero where tanθ = −a/b."""
    tt = np.array([20.0, 90.0, 158.0])
    got = box_width(tt, 0.8, -0.5)
    assert np.allclose(got, np.abs(0.8 - 0.5 * np.tan(np.radians(tt / 2))))
    t0 = np.degrees(2 * np.arctan(1.6))
    assert box_width(np.array([t0]), 0.8, -0.5)[0] == pytest.approx(0.0, abs=1e-14)


# ----------------------------------------------------------------------
# the model: off state, Jacobian, refusals
# ----------------------------------------------------------------------
@pytest.fixture
def numpy_path():
    """The tier a bit-identity assertion declares (``tests/CLAUDE.md``): the
    numpy builder, with the caller's setting restored.  A live box declines
    the compiled kernels, and the off state compiles the earlier code path, so
    both sides of the two assertions below run on the same path either way;
    the declaration is the rule's, and a kernel that learns the box cannot
    change what these tests compare."""
    was = compiled.set_enabled(False)
    try:
        yield
    finally:
        compiled.set_enabled(was)


def _compiled(ins, structure, pattern, frees):
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in frees:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table


@pytest.mark.parametrize("declared", ["absent", "zero_held"])
def test_off_state_is_bit_identical(declared, numpy_path):
    """A box absent, or declared at 0 and held, compiles the term off: the
    residual and the analytic Jacobian are array_equal to the model without
    the field, on a TCHZ + FCJ lab state with every analytic family free."""
    structure, ins, pattern = _lab_state()
    ref_model, ref_table = _compiled(ins, structure, pattern, ANALYTIC_FAMILIES)
    structure2, ins2, pattern2 = _lab_state()
    if declared == "zero_held":
        ins2.profile.box_a = Parameter(value=0.0)
        ins2.profile.box_b = Parameter(value=0.0)
    model, table = _compiled(ins2, structure2, pattern2, ANALYTIC_FAMILIES)
    assert not model.box
    assert table.free_paths == ref_table.free_paths
    theta = table.x0()
    assert np.array_equal(theta, ref_table.x0())
    assert np.array_equal(_make_residual(model, table)(theta),
                          _make_residual(ref_model, ref_table)(theta))
    assert np.array_equal(_make_jacobian(model, table)(theta),
                          _make_jacobian(ref_model, ref_table)(theta))


def test_an_undeclared_box_registers_no_parameter():
    structure, ins, _ = _lab_state()
    assert not any(p.startswith("instrument.profile.box")
                   for p in ParameterTable(structure, ins)._paths)
    # a profile glob therefore frees exactly what it freed before
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    assert sorted(table.set_vary(["instrument.profile.*"], True)) == sorted(
        f"instrument.profile.{n}" for n in "uvwxy")


def _live_lab_state():
    structure, ins, pattern = _lab_state()
    ins.profile.box_a = Parameter(value=0.03)
    ins.profile.box_b = Parameter(value=0.02)
    return structure, ins, pattern


def _assert_columns_match_fd(model, table, bar=1e-5):
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        h = 1e-6 * max(1.0, abs(theta[c]))
        tp, tm = theta.copy(), theta.copy()
        tp[c] += h
        tm[c] -= h
        fd = (residual(tp) - residual(tm)) / (2 * h)
        scale = np.linalg.norm(fd)
        assert scale > 0, f"{path}: dead FD column"
        err = np.linalg.norm(J[:, c] - fd) / scale
        assert err < bar, f"{path}: analytic vs FD column ({err:.2e})"


def test_box_columns_alone_match_fd():
    """The silent-zero trap: box_a and box_b freed alone take the peak chain,
    and a box width that missed it would leave both columns exactly zero."""
    structure, ins, pattern = _live_lab_state()
    model, table = _compiled(ins, structure, pattern, BOX)
    assert model.box
    _assert_columns_match_fd(model, table)


def test_every_analytic_column_matches_fd_with_the_box_live():
    """u..y, the zero, the cell, displacement, transparency, the apertures
    and the box itself, on a TCHZ + FCJ Kα-doublet state: the box's coupling
    to every position column rides the chain (measured worst 1.1e-6, the
    cell's)."""
    structure, ins, pattern = _live_lab_state()
    model, table = _compiled(ins, structure, pattern, [*ANALYTIC_FAMILIES, *BOX])
    _assert_columns_match_fd(model, table)


def test_the_batched_cell_and_width_columns_carry_the_box(monkeypatch):
    """WP-1945's column batch builds a cell or width column's four per-peak
    scalars in one broadcast; with the box live it must carry the fifth, or
    the cell column loses the box's tanθ coupling (3.7e-05 against FD).  Held
    to the per-column bytes, which are the ones the FD check above passes."""
    from rietx.model import compiled
    from tests.test_batched_columns import _assert_bytes, _both
    structure, ins, pattern = _live_lab_state()
    was = compiled.set_enabled(False)
    try:
        model, table = _compiled(ins, structure, pattern,
                                 [*ANALYTIC_FAMILIES, *BOX])
        batched, oracle, sizes = _both(model, table, monkeypatch)
    finally:
        compiled.set_enabled(was)
    assert sizes and sizes[0] >= 2, "no column took the batch"
    _assert_bytes(batched, oracle, table)


def test_batched_forward_is_the_per_reflection_loop():
    structure, ins, pattern = _live_lab_state()
    model, table = _compiled(ins, structure, pattern, BOX)
    v = table.decode(table.x0())
    batched = model.phase_component(0, v)
    loop = model._phase_component_scalar(0, v)
    assert np.max(np.abs(batched - loop)) < 1e-13 * np.max(np.abs(loop))


def test_a_live_box_reached_without_its_widths_raises():
    structure, ins, pattern = _live_lab_state()
    model, _ = _compiled(ins, structure, pattern, BOX)
    with pytest.raises(AssertionError, match="box width"):
        model.profile_at(np.linspace(-1, 1, 5), 0.1, 0.5)


def test_voigt_with_a_live_box_is_refused():
    structure, ins, pattern = _live_lab_state()
    ins.profile.shape = "voigt"
    with pytest.raises(ValueError, match="shape='tchz_pv'"):
        _compiled(ins, structure, pattern, BOX)


def test_freeing_the_box_from_zero_is_refused():
    """Every box column is exactly zero at box_a = box_b = 0."""
    structure, ins, pattern = _lab_state()
    ins.profile.box_a = Parameter(value=0.0)
    with pytest.raises(ValueError, match="exactly zero there"):
        _compiled(ins, structure, pattern, ["instrument.profile.box_a"])


def test_a_bare_number_is_refused_by_name():
    with pytest.raises(ValueError, match="box_a=0.3 is a bare number"):
        ProfileTCHZ(box_a=0.3)


def test_a_declared_coefficient_inherits_its_box_and_unit():
    p = ProfileTCHZ(box_a=Parameter(value=0.2, vary=True),
                    box_b=Parameter(value=-0.1))
    assert p.box_a.unit == "deg"
    for c in (p.box_a, p.box_b):
        assert c.min < 0.0 < c.max
    # no floor on either sign: (a, b) and (-a, -b) are one law, and a fit
    # must be free to cross between them (BOX_BOUNDS' comment)
    assert ProfileTCHZ(box_a=Parameter(value=-0.1)).box_a.value == -0.1


def test_a_law_and_its_mirror_draw_the_same_pattern(numpy_path):
    """(a, b) and (-a, -b) give one width to the bit (negation is exact), so
    the two signs a free fit may end on draw one pattern."""
    pattern = _planted_pattern(None, seed=9)
    curves = []
    for box in ((0.33, -0.37), (-0.33, 0.37)):
        structure, ins = _neutron_state(box)
        model = compile_model(structure, ins, pattern, mode="rietveld")
        table = ParameterTable(structure, ins)
        curves.append(model.evaluate(table.decode(table.x0())))
    assert np.array_equal(curves[0], curves[1])


def _signed_table(a, b, *, free=BOX, held=()):
    structure, ins = _neutron_state((a, b))
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in free:
        assert table.set_vary([path], True), path
    for path in held:
        table.set_held([path], True)
    return table


def test_a_commit_stores_the_box_with_box_a_not_negative():
    """A stage that frees both coefficients and ends on the mirror stores the
    other representative: box_a >= 0 (the derivation's w), both flipped, the
    drawn width unchanged to the bit, and the chart move is reported as the
    -1 on each free column that ``rechart_outcome`` carries an outcome by."""
    table = _signed_table(-0.33, 0.37)
    theta = table.x0()
    before = box_width(np.array([30.0, 90.0, 150.0]), -0.33, 0.37)
    signs = table.commit(theta)
    values = {e.path: e.value for e in table.entries}
    assert (values[BOX[0]], values[BOX[1]]) == (0.33, -0.37)
    assert signs is not None
    assert [signs[table.free_paths.index(p)] for p in BOX] == [-1.0, -1.0]
    after = box_width(np.array([30.0, 90.0, 150.0]), values[BOX[0]], values[BOX[1]])
    assert np.array_equal(before, after)


def test_a_commit_leaves_a_box_already_on_the_representative():
    table = _signed_table(0.33, -0.37)
    assert table.commit(table.x0()) is None
    assert [e.value for e in table.entries if e.path in BOX] == [0.33, -0.37]


@pytest.mark.parametrize("case", ["a_not_freed", "b_held_by_caller"])
def test_a_commit_never_changes_what_the_caller_set(case):
    """A negative box_a the stage did not free is the caller's, and a box_a
    that would flip beside a box_b the caller held would draw another law, so
    the pair stays as the fit left it."""
    if case == "a_not_freed":
        table = _signed_table(-0.33, 0.37, free=(BOX[1],))
    else:
        table = _signed_table(-0.33, 0.37, free=(BOX[0],), held=(BOX[1],))
    assert table.commit(table.x0()) is None
    assert [e.value for e in table.entries if e.path in BOX] == [-0.33, 0.37]


def test_a_fit_that_ends_on_the_mirror_is_restated_on_the_representative():
    """End to end, from a start on the negative side: the planted law is
    (0.8, -0.47), a fit seeded at (-0.1, 0) climbs to its mirror, and the
    commit restates it.  The esds are unchanged (an esd takes no sign) and the
    correlation between the two coefficients is as it was."""
    from rietx.optimize.least_squares import rechart_outcome

    pattern = _planted_pattern((TRUE_A, TRUE_B), seed=5)
    _model, table, out, val, esd = _fit_box(pattern, start=(-0.1, 0.0))
    assert val[BOX[0]] < 0.0, "the start must end on the mirror for this test"
    signs = table.commit(out.theta)
    assert signs is not None
    restated = rechart_outcome(out, table.x0(), signs, table.free_paths)
    new = dict(zip(table.free_paths, restated.theta, strict=True))
    assert new[BOX[0]] == -val[BOX[0]] and new[BOX[1]] == -val[BOX[1]]
    assert new[BOX[0]] > 0.0
    assert np.array_equal(restated.stderr_internal, out.stderr_internal)


def test_profile_round_trip_keeps_the_box_and_holds_it(tmp_path):
    from rietx.io.instrument_profile import (
        load_instrument_profile,
        save_instrument_profile,
    )
    _, ins, _ = _live_lab_state()
    ins.profile.box_a.vary = True
    save_instrument_profile(ins, tmp_path / "p.json")
    back = load_instrument_profile(tmp_path / "p.json")
    assert back.profile.box_a.value == 0.03 and not back.profile.box_a.vary
    assert back.profile.box_b.value == 0.02 and not back.profile.box_b.vary
    doc = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))
    assert doc["instrument"]["profile"]["box_a"]["value"] == 0.03


def test_foreign_writers_refuse_a_live_box(tmp_path):
    from rietx.io.projects.fullprof import write_fullprof_pcr
    from rietx.io.projects.topas_input import from_structure_refined
    structure, ins = _neutron_state((0.3, -0.1))
    with pytest.raises(ValueError, match="monochromator box"):
        write_fullprof_pcr(structure, tmp_path / "x.pcr", instrument=ins)
    with pytest.raises(ValueError, match="monochromator box"):
        from_structure_refined(structure, instrument=ins)
    # held at zero the term draws nothing, and both write as before
    structure, ins = _neutron_state((0.0, 0.0))
    write_fullprof_pcr(structure, tmp_path / "y.pcr", instrument=ins)
    from_structure_refined(structure, instrument=ins)


# ----------------------------------------------------------------------
# planted box: a synthetic constant-wavelength neutron pattern
# ----------------------------------------------------------------------
#: the planted law: zero near 2θ 116°, b ≈ 1.6° at 158°
TRUE_A, TRUE_B = 0.8, -0.47


def _neutron_state(box: tuple[float, float] | None):
    structure = make_lab6()
    structure.phases[0].scale.value = 1.0
    ins = Instrument.constant_wavelength_neutron(1.5)
    ins.profile.u.value, ins.profile.v.value, ins.profile.w.value = 0.1, -0.2, 0.15
    ins.profile.x.value = 0.02
    if box is not None:
        ins.profile.box_a = Parameter(value=box[0])
        ins.profile.box_b = Parameter(value=box[1])
    return structure, ins


def _planted_pattern(box, seed):
    structure, ins = _neutron_state(box)
    tt = np.arange(10.0, 160.0, 0.05)
    grid = PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    model = compile_model(structure, ins, grid, mode="rietveld")
    y = model.evaluate(ParameterTable(structure, ins).decode(
        ParameterTable(structure, ins).x0()))
    y = y / np.max(y) * 2.0e4 + 200.0
    rng = np.random.default_rng(seed)
    obs = rng.poisson(y).astype(float)
    return PatternData(two_theta=tt.tolist(), intensity=obs.tolist(),
                       sigma=np.sqrt(np.maximum(obs, 1.0)).tolist())


def _fit_box(pattern, start=(0.1, 0.0)):
    structure, ins = _neutron_state(start)
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "instrument.background.c0", *BOX):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    out = run_least_squares(model, table)
    esd = dict(zip(table.free_paths, out.stderr_internal, strict=True))
    val = dict(zip(table.free_paths, out.theta, strict=True))
    return model, table, out, val, esd


def test_a_planted_box_is_recovered_in_one_stage():
    """From a 0.1° box (the start a fit can leave; zero is refused), one stage
    recovers both coefficients within 3 esd, and the stage's frozen windows,
    sized for a 0.1° box, drop no more than the stage's own area fraction at
    the answer (the line at 158° grew to 1.6°)."""
    pattern = _planted_pattern((TRUE_A, TRUE_B), seed=5)
    model, table, out, val, esd = _fit_box(pattern)
    assert out.status == "converged"
    for path, truth in zip(BOX, (TRUE_A, TRUE_B), strict=True):
        assert abs(val[path] - truth) < 3 * esd[path], (path, val[path], esd[path])
    assert float(box_width(np.array([158.0]), val[BOX[0]], val[BOX[1]])[0]) > 1.4
    loss = window_loss(model, table.decode(out.theta))
    assert loss is not None and loss < WINDOW_AREA_TOL


def test_no_planted_box_gives_a_box_consistent_with_zero():
    """The negative arm: the same fit on a pattern drawn without the term
    walks the box from 0.1° back to a width under 0.05° at every line in
    range, each coefficient within 3 esd of zero.  Near zero the esds are
    large by construction, since ∂Ω/∂b vanishes with b (measured 0 and 3e-5
    against esds of 25 and 19), so the width is the reading, not the esd."""
    pattern = _planted_pattern(None, seed=6)
    _model, _table, _out, val, esd = _fit_box(pattern)
    for path in BOX:
        assert abs(val[path]) < 3 * esd[path], path
    widths = box_width(np.linspace(10.0, 160.0, 31), val[BOX[0]], val[BOX[1]])
    assert np.max(widths) < 0.05


# ----------------------------------------------------------------------
# consumers of the width, and the switch with no moving claim (review fixes)
# ----------------------------------------------------------------------
def test_a_held_zero_box_is_off_with_no_moving_claim():
    """A compile that makes no claim about what moves (a report's twin, the
    GUI's preview: ``moving_paths=None``) reads the declaration's own vary
    flags, so a box declared at 0 and held stays off, and a voigt model
    holding one compiles rather than raising after its fit."""
    structure, ins, pattern = _lab_state()
    ins.profile.shape = "voigt"
    ins.profile.box_a = Parameter(value=0.0)
    ins.profile.box_b = Parameter(value=0.0)
    model = compile_model(structure, ins, pattern, mode="rietveld")
    assert not model.box
    ins.profile.box_a = Parameter(value=0.0, vary=True)
    with pytest.raises(ValueError, match="shape='tchz_pv'"):
        compile_model(structure, ins, pattern, mode="rietveld")


def test_a_profile_glob_declines_a_box_at_zero_and_a_literal_does_not():
    """``instrument.profile.*`` over a box declared at zero frees u..y and
    leaves the box, the wavelength skip's treatment, so a plan freeing the
    profile does not die at that stage; the dry run agrees.  Named by its
    literal path, the box is freed and the compile refuses it; off zero, the
    glob frees it."""
    structure, ins, _ = _lab_state()
    ins.profile.box_a = Parameter(value=0.0)
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    uvwxy = sorted(f"instrument.profile.{n}" for n in "uvwxy")
    assert sorted(table.would_free(["instrument.profile.*"])) == uvwxy
    assert sorted(table.set_vary(["instrument.profile.*"], True)) == uvwxy
    assert table.set_vary(["instrument.profile.box_a"], True) == ["instrument.profile.box_a"]
    ins.profile.box_a = Parameter(value=0.1)
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    assert "instrument.profile.box_a" in table.set_vary(["instrument.profile.*"], True)


def test_the_width_census_declines_a_live_box():
    """``PEAK_WIDTH_LAW_MISMATCH`` compares the census's measured FWHM with
    the Caglioti law, which leaves the box out.  The positive arm: on a wide
    planted box the raw comparison fires; the fit's gate declines it."""
    from rietx.indexing.diagnostics import refinement_width_diagnostics
    from rietx.indexing.peaks import width_census
    from rietx.refine import _width_census_diagnostics

    box = (1.5, 0.0)
    pattern = _planted_pattern(box, seed=5)
    structure, ins = _neutron_state(box)
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    model = compile_model(structure, ins, pattern, mode="rietveld")
    assert model.box
    tt = np.asarray(model.tt)
    positions, measured = width_census(
        tt, np.asarray(model.y_obs), np.asarray(model.sigma),
        np.asarray(model.instrument_fwhm_deg(tt, values)))
    (w1, w2), = model._width_block(0, values, [positions], 0.0)
    law = float(np.median(np.asarray(model.peak_fwhm(w1, w2))))
    assert [d.code for d in refinement_width_diagnostics(measured, {0: ("LaB6", law)})] \
        == ["PEAK_WIDTH_LAW_MISMATCH"]
    assert _width_census_diagnostics(model, values, structure) == []


def test_the_windows_grow_by_half_the_box_width_each_way():
    """A box of width b spreads each line b/2 to either side, so the windows
    the compile freezes and the ones ``window_sizing`` answers with both reach
    exactly b/2 further than the boxless model's, to the grid's point.  The
    box is wide and the grid fine, so 1 % of b/2 is several points."""
    from rietx.model.forward import window_sizing

    box, step = (4.0, 0.5), 0.005
    tt = np.arange(10.0, 160.0, step)
    grid = PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt))
    edges, halves = {}, {}
    for key, declared in (("off", None), ("on", box)):
        structure, ins = _neutron_state(declared)
        table = ParameterTable(structure, ins)
        model = compile_model(structure, ins, grid, mode="rietveld")
        v = table.decode(table.x0())
        ((win, _nodes, half),) = window_sizing(model, v)
        edges[key] = {"compile": model.phases[0].win, "window_sizing": win}
        halves[key] = half
        pos = np.asarray(model.phase_peaks(0, v)[0][0])
    grown = 0.5 * box_width(pos, *box)
    assert np.allclose((halves["on"] - halves["off"])[0], grown, rtol=0.0, atol=1e-12)
    for who, on in edges["on"].items():
        off = edges["off"][who]
        # windows the grid's ends do not clip
        inner = (on[0, :, 0] > 0) & (on[0, :, 1] < len(tt)) & (off[0, :, 1] > off[0, :, 0])
        assert inner.sum() >= 10
        for side, outward in ((0, -1), (1, 1)):
            moved = outward * (on[0, inner, side] - off[0, inner, side]) * step
            assert np.max(np.abs(moved - grown[inner])) <= 1.001 * step, (who, side)


@pytest.mark.parametrize("on", ["phase", "instrument"])
def test_a_shift_equation_column_carries_the_box(on):
    """A ``shift`` equation moves the line, and the box reads tan θ where the
    line is drawn, so a column carrying ∂position alone is short with a live
    box.  The exact form declines and the chain's column matches FD."""
    structure, ins, pattern = _live_lab_state()
    owner = structure.phases[0] if on == "phase" else ins
    owner.peak_equations = [PeakEquation(
        target="shift", expression="z0*cos(theta)",
        coefficients={"z0": Parameter(value=0.02)})]
    path = ("phases.0" if on == "phase" else "instrument") + ".peak_equations.0.z0"
    model, table = _compiled(ins, structure, pattern, [path, *BOX])
    assert model.box
    _assert_columns_match_fd(model, table)


def test_pawley_overlap_groups_read_the_box():
    """Two flat-topped lines whose boxes overlap compete for one intensity:
    the grouping width is Γ + b at compile, and the same at the answer.  The
    box is 9°, far wider than any instrument's, because LaB₆'s nearest
    distinct lines are 3.8° apart and group only past half a mean width."""
    from rietx.model.forward import pawley_layout_at

    box = (9.0, 0.0)
    pattern = _planted_pattern(box, seed=5)
    widths = {}
    for key, declared in (("off", None), ("on", box)):
        structure, ins = _neutron_state(declared)
        table = ParameterTable(structure, ins)
        model = compile_model(structure, ins, pattern, mode="pawley")
        widths[key] = np.asarray(model.phases[0].fwhm_primary)
        if declared is not None:
            pos = np.asarray(model.phases[0].tt_primary)
            assert np.allclose(widths["on"] - widths["off"], box_width(pos, *box))
            groups, _ = pawley_layout_at(model, table.decode(table.x0()))
    structure, ins = _neutron_state(None)
    table = ParameterTable(structure, ins)
    model_off = compile_model(structure, ins, pattern, mode="pawley")
    groups_off, _ = pawley_layout_at(model_off, table.decode(table.x0()))
    assert sum(map(len, groups)) > sum(map(len, groups_off))


def test_the_observation_count_reads_the_box():
    """Altomare's interval is the line's, so a box widens it: boxes wide
    enough to overlap cost observations, a vanishing one costs none."""
    from rietx.optimize.statistics import effective_observations

    counts = {}
    for box in ((1e-4, 0.0), (6.0, 0.0)):
        structure, ins = _neutron_state(box)
        table = ParameterTable(structure, ins)
        model = compile_model(structure, ins, _planted_pattern(box, seed=5),
                              mode="rietveld")
        counts[box[0]] = effective_observations(model, table.decode(table.x0()))
    assert counts[6.0] < counts[1e-4] - 1.0
