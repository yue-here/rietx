"""A peak centred past the end of the data, in Le Bail and Pawley mode (WP-2228).

Its tail is drawn and its intensity fitted.  Where it is drawn is frozen for
the stage (``rietx.model.forward.OffDataPositions``), so it gives the cell, the
zero shift and the specimen offsets nothing.  The intensity's own tests are in
``tests/test_pawley.py``.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from rietx import Instrument, PatternData, Refinement, RefinementPlan, Stage, Structure
from rietx.history import RefinementTree
from rietx.model import forward
from rietx.model.forward import compile_model, off_data_positions_of
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable
from rietx.refine import replay
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.peak_equation import PeakEquation
from tests.test_pawley import (
    FAP_CIF,
    OUT,
    _cut_below_fluorite_220,
    _fap_instrument,
    _overlapped_lab6,
    fap_series,
)

#: LaB6 under Cu Kα between two of its lines: (1 1 0) at 30.4° below the start
#: and (3 0 0) with (2 2 1) at 67.5° past the end, all with tails on the data
LO, HI = 30.55, 67.45
ENDS = {(1, 1, 0), (2, 2, 1), (3, 0, 0)}


def _lab6_on_a_flat_plate() -> tuple[Structure, Instrument]:
    """Two emission lines, and the two flat-plate offsets."""
    structure, _ins = _overlapped_lab6()
    ins = Instrument.bragg_brentano(radiation="CuKa")
    ins.profile.w.value = 0.02
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    return structure, ins


def _two_ended(mode: str, *, excluded=(), **edits):
    structure, ins = _lab6_on_a_flat_plate()
    grid = np.arange(LO, HI, 0.02)
    for path, value in edits.items():
        getattr(ins.geometry, path).value = value
    data = PatternData(two_theta=grid.tolist(), intensity=(50.0 + 0.0 * grid).tolist(),
                       excluded_regions=list(excluded))
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, data, mode=mode,
                          moving_paths=set(table.moving_paths))
    return model, table, table.decode(table.x0())


def _held(model, ip: int = 0) -> set[tuple[int, ...]]:
    cp = model.phases[ip]
    if cp.off_data_positions is None:
        return set()
    return {tuple(int(v) for v in cp.reflections.hkl[k])
            for k in np.flatnonzero(cp.off_data_positions.rows)}


# ---------------------------------------------------------------- what is held
@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_both_ends_are_held_where_the_stage_found_them(mode):
    """The frozen place is where the forward model draws the peak at the
    values the stage starts from, every shift included."""
    model, _table, values = _two_ended(mode, sample_displacement=0.003,
                                       sample_transparency=0.0005)
    assert _held(model) == ENDS
    cp = model.phases[0]
    fixed = cp.off_data_positions
    np.testing.assert_array_equal(fixed.rows, cp.off_data)
    live = dataclasses.replace(cp, off_data_positions=None, scalar_cache={})
    free = dataclasses.replace(model, phases=[live])
    for (bragg, drawn), b0, p0 in zip(free.reflection_angles(0, values),
                                      fixed.bragg, fixed.drawn, strict=True):
        np.testing.assert_allclose(b0, bragg, rtol=0, atol=1e-10)
        np.testing.assert_allclose(p0, drawn, rtol=0, atol=1e-10)


def test_rietveld_mode_holds_nothing():
    """There the structure ties the tail's height to the peaks on the data."""
    model, _table, _values = _two_ended("rietveld")
    assert model.phases[0].off_data.any()
    assert model.phases[0].off_data_positions is None
    assert off_data_positions_of(model) is None


def test_an_excluded_region_at_the_end_moves_the_end_and_an_interior_one_does_not():
    """The ends are the first and last *fitted* channels.  A region cut off
    the end moves the end, so (2 1 0) just past it is held.  A peak
    centred in a hole inside the range is not past an end, and its two tails
    still place it (WP-2228 records why this is left alone)."""
    end, *_ = _two_ended("pawley", excluded=[(48.7, HI + 1.0)])
    assert (2, 1, 0) in _held(end) and (3, 0, 0) not in _held(end)
    hole, *_ = _two_ended("pawley", excluded=[(48.7, 49.2)])
    assert _held(hole) == ENDS


# ------------------------------------------------- it says nothing about the cell
_PLACES = ("phases.0.cell.a", "instrument.zero_shift",
           "instrument.geometry.sample_displacement",
           "instrument.geometry.sample_transparency",
           "instrument.source.lines.0.wavelength")


def _only_the_tails(model):
    """The model with every on-data intensity at zero."""
    cp = model.phases[0]
    cp.hkl_intensity = np.where(cp.off_data_positions.rows, 5.0e3, 0.0)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_tail_does_not_move_with_the_cell_or_any_offset(mode):
    model, _table, values = _two_ended(mode)
    _only_the_tails(model)
    start = model.evaluate(values)
    assert (start - model.background(values)).max() > 1.0, "a tail must be drawn"
    for path in _PLACES:
        moved = dict(values)
        moved[path] = values[path] * 1.001 if values[path] > 1.0 else values[path] + 0.05
        np.testing.assert_array_equal(model.evaluate(moved), start, err_msg=path)


@pytest.mark.parametrize("equation", [None, "instrument", "phase"])
def test_no_derivative_branch_hands_the_tail_a_position_column(equation):
    """With only the tails drawn, every column that places a peak is exactly
    zero, whichever branch builds it: the scalar chain, and the closed forms
    of an instrument's and of a phase's shift equation."""
    structure, ins = _lab6_on_a_flat_plate()
    places = list(_PLACES[:4])
    eq = PeakEquation(target="shift", expression="q*cos(theta)",
                      coefficients={"q": Parameter(value=0.01)})
    if equation == "instrument":
        ins.peak_equations = [eq]
        places.append("instrument.peak_equations.0.q")
    elif equation == "phase":
        structure.phases[0].peak_equations = [eq]
        places.append("phases.0.peak_equations.0.q")
    grid = np.arange(LO, HI, 0.02)
    data = PatternData(two_theta=grid.tolist(), intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in (*places, "instrument.profile.w"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, data, mode="pawley",
                          moving_paths=set(table.moving_paths))

    def jac():
        theta = np.concatenate([table.x0(), model.pawley_x0()])
        return _make_jacobian(model, table)(theta)

    full = jac()
    _only_the_tails(model)
    tails = jac()
    for c, path in enumerate(table.free_paths):
        if path in places:
            assert np.any(full[:, c]), f"{path}: the on-data peaks must have a column"
            np.testing.assert_array_equal(tails[:, c], 0.0, err_msg=path)
        else:
            assert np.any(tails[:, c]), "a width still reads the tail's shape"


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_jacobian_is_the_residuals_derivative_with_a_held_peak(mode):
    """The frozen place is in both, so the least-squares problem of a stage is
    a proper one: each column against a central difference of the residual."""
    structure, ins = _lab6_on_a_flat_plate()
    grid = np.arange(LO, HI, 0.02)
    data = PatternData(two_theta=grid.tolist(), intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "instrument.zero_shift", "instrument.profile.w"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, data, mode=mode,
                          moving_paths=set(table.moving_paths))
    cp = model.phases[0]
    cp.hkl_intensity = np.linspace(500.0, 900.0, len(cp.reflections))
    theta = table.x0()
    if mode == "pawley":
        theta = np.concatenate([theta, model.pawley_x0()])
    jac, res = _make_jacobian(model, table)(theta), _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        h = 1e-6 * max(1.0, abs(theta[c]))
        up, down = theta.copy(), theta.copy()
        up[c] += h
        down[c] -= h
        fd = (res(up) - res(down)) / (2 * h)
        assert np.linalg.norm(jac[:, c] - fd) < 1e-4 * np.linalg.norm(fd), path


# ------------------------------------------------------- nothing held, nothing moves
@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_fit_with_no_such_peak_never_meets_the_rule(mode, monkeypatch):
    """The fluorapatite ramp cut at 73.5°, where no line falls in the margin:
    nothing is held or ridged, so the fit is the one the package made before
    the rule, to the bit (against main's tree, 2026-12-23: every parameter,
    esd, intensity and channel equal, under both solvers)."""
    def refuse(*_a, **_k):
        raise AssertionError("the off-data rule ran on a pattern without such a peak")

    monkeypatch.setattr(forward, "OffDataPositions", refuse)
    monkeypatch.setattr(forward, "_off_data_ridge_width", refuse)
    p = fap_series(1)[0]
    keep = np.asarray(p.two_theta) <= 73.5
    cut = PatternData(two_theta=np.asarray(p.two_theta)[keep].tolist(),
                      intensity=np.asarray(p.intensity)[keep].tolist())
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    result = ref.fit(cut, mode=mode, plan="mccusker_default")
    assert result.status == "converged"
    assert not [d for d in result.diagnostics if "OFF_DATA" in d.code]
    head = ref.history[ref.history.head].state.reflections
    assert head and all(r.off_data_positions is None for r in head)


# ----------------------------------------------------------- the cell it leaves
@pytest.mark.parametrize("solver", ["lm", "trf"])
@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_cell_of_a_phase_cut_below_its_strongest_line(mode, solver):
    """Corundum, zincite and fluorite, ending 0.15° below fluorite (2 2 0).
    With the peak following the cell, a default Pawley fit put fluorite 3728
    ppm off, 42 of its own esd, ``converged``; held in place it is 57 ppm off
    (macOS arm64, 2026-12-23).  The truth is this test's own generator, so the
    row verifies and does not validate."""
    truth, data = _cut_below_fluorite_220()
    ref = Refinement(*truth(), history=False, solver=solver)
    result = ref.fit(data, mode=mode, plan="mccusker_default")
    assert _held(ref._model, 2) == {(2, 2, 0)}
    row = result.parameter("phases.2.cell.a")
    true = truth()[0].phases[2].cell.a.value
    assert abs(row.value - true) < row.stderr, (row.value, true, row.stderr)
    assert abs(row.value / true - 1.0) < 3e-4
    if solver == "lm":
        pytest.importorskip("matplotlib")
        from rietx.viz.plots import plot_result

        OUT.mkdir(exist_ok=True)
        plot_result(result, path=str(OUT / f"off_data_fluorite_{mode}.png"),
                    two_theta_limits=(42.0, 46.9))


@pytest.mark.slow
@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_esd_covers_the_error_over_repeated_noise(mode):
    """Sixteen noise draws of the pattern above.  The root mean square of
    error over esd is near 1 when an esd is honest: 80 draws gave 0.81 by
    Pawley, and 35 where the peak followed the cell (WP-2228, 2026-12-23).
    Sixteen draws scatter that figure by about 18 %, so the bar is the band
    0.4 to 1.5."""
    truth, data = _cut_below_fluorite_220()
    s, ins = truth()
    model, table = compile_model(s, ins, data), ParameterTable(s, ins)
    y = model.evaluate(table.decode(table.x0()))
    true = s.phases[2].cell.a.value
    pulls = []
    for seed in range(16):
        noisy = PatternData(two_theta=data.two_theta, intensity=np.random.default_rng(
            500 + seed).poisson(y).astype(float).tolist())
        ref = Refinement(*truth(), history=False)
        row = ref.fit(noisy, mode=mode, plan="mccusker_default",
                      telemetry=False).parameter("phases.2.cell.a")
        pulls.append((row.value - true) / row.stderr)
    assert 0.4 < float(np.sqrt(np.mean(np.square(pulls)))) < 1.5, pulls
    assert abs(float(np.mean(pulls))) < 0.75, pulls


# -------------------------------------------------- state per stage, and its record
def _one_stage(mode: str) -> tuple[Refinement, PatternData, object]:
    """A stage that moves the cell by 0.07 %, so the place it froze and the
    place its answer implies differ by 0.05°."""
    data = fap_series(3)[2]
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    plan = RefinementPlan(stages=[Stage("all", [
        "instrument.background.*", "phases.*.cell.*", "instrument.profile.w"])],
        closing_window_tol=None)
    return ref, data, ref.fit(data, mode=mode, plan=plan)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_replay_and_checkout_draw_the_peak_where_the_stage_did(mode, tmp_path):
    ref, data, _result = _one_stage(mode)
    solved = off_data_positions_of(ref._model)
    values = ref._answer["values"]
    cp = ref._model.phases[0]
    k = int(np.flatnonzero(cp.off_data_positions.rows)[0])
    d = forward.d_spacings(cp.reflections.index, *ref._model._phase_cell(0, values))
    lag = abs(forward.two_theta_deg(d, cp.off_data_positions.bragg.shape[0]
                                    and ref._model.line_lambdas(values)[0])[k]
              - cp.off_data_positions.bragg[0, k])
    assert lag > 0.02, "the stage must move the cell for this to test anything"

    # through the file, as another session reads it
    path = tmp_path / "history.jsonl"
    ref.history.save(path)
    tree = RefinementTree.load(path)
    from rietx.refine import _replay_parts

    again, model = _replay_parts(tree, tree.head, data)
    # a compile at the answer can list a line the solve did not have (WP-2002)
    drawn = off_data_positions_of(model)[0]
    assert {h: drawn[h] for h in solved[0]} == solved[0]
    # the curve near the range end, where the held peak is
    node = tree[tree.head].metrics.statistics
    assert again.statistics.rwp == pytest.approx(node.rwp, rel=2e-2)
    np.testing.assert_allclose(replay(tree, tree.head, data).y_calc, again.y_calc)

    # a stage run from the checkout brings the place up to date
    ref.checkout(ref.history.head)
    ref.run_stage(data, Stage("again", ["phases.*.cell.*"]), mode=mode)
    fresh = off_data_positions_of(ref._model)
    shared = set(fresh[0]) & set(solved[0])
    assert shared
    assert max(abs(fresh[0][h][1][0] - solved[0][h][1][0]) for h in shared) > 0.02


def test_a_node_without_the_record_still_replays():
    """A history written before the field reads back with ``None`` there, and a
    replay draws each peak where the node's own values put it."""
    ref, data, _result = _one_stage("pawley")
    node = ref.history[ref.history.head]
    text = node.state.model_dump(mode="json")
    for r in text["reflections"]:
        assert r.pop("off_data_positions")
    state = type(node.state).model_validate(text)
    assert all(r.off_data_positions is None for r in state.reflections)
    from rietx.refine import _recorded_off_data

    assert _recorded_off_data(state.reflections, ref.structure) is None


def test_a_peak_the_cell_carries_onto_the_data_is_seen_to_cross():
    """The layout at a stage's answer reads where a compile there would draw
    the peaks, or a held peak could never come back onto the data and the
    re-solve WP-2317 gives a crossing would not run."""
    model, _table, values = _two_ended("pawley")
    before = forward.pawley_layout_at(model, values)
    grown = dict(values)
    for axis in "abc":
        grown[f"phases.0.cell.{axis}"] = values[f"phases.0.cell.{axis}"] * 1.004
    after = forward.pawley_layout_at(model, grown)
    col = {tuple(int(v) for v in h): int(c) for h, c in
           zip(model.phases[0].reflections.hkl, model.pawley.refl_col, strict=True)}
    assert col[(3, 0, 0)] in before[1] and col[(3, 0, 0)] not in after[1]


def test_a_warm_le_bail_series_keeps_its_cells():
    """The first four patterns of issue #440's ramp, warm-started.  Each
    pattern's stages start with the peak placed by the last pattern's cell."""
    from rietx import SequentialRefinement

    patterns = fap_series(4)
    series = SequentialRefinement(Structure.from_cif(str(FAP_CIF)),
                                  _fap_instrument(False)).fit(
        patterns, mode="lebail", plan="mccusker_default")
    a0 = Structure.from_cif(str(FAP_CIF)).phases[0].cell.a.value
    for k, entry in enumerate(series.entries):
        row = next(p for p in entry.parameters if p.path == "phases.0.cell.a")
        assert abs(row.value - a0 * (1 + 3e-3 * k / 9)) < 4.0 * row.stderr, k


# -------------------------------------------------------------------- joint fits
def test_a_joint_pawley_fit_holds_each_patterns_own_peak():
    """Two patterns of one specimen sharing the cell, one ending below fluorite
    (2 2 0) and one past it.  Only the first holds the peak, its pattern's list
    says so, and the shared cell is right."""
    from rietx import JointRefinement

    truth, cut = _cut_below_fluorite_220()
    s, ins = truth()
    grid = np.arange(30.0, 60.0, 0.02)
    blank = PatternData(two_theta=grid.tolist(), intensity=[0.0] * grid.size)
    model, table = compile_model(s, ins, blank), ParameterTable(s, ins)
    y = np.random.default_rng(5).poisson(model.evaluate(table.decode(table.x0())))
    full = PatternData(two_theta=grid.tolist(), intensity=y.astype(float).tolist())
    joint = JointRefinement(truth()[0], [truth()[1], truth()[1]])
    result = joint.fit([cut, full], mode="pawley", plan="mccusker_default")
    codes = [[d for d in p.diagnostics if d.code == "PAWLEY_OFF_DATA_RIDGED"
              and d.where == ["fluorite (2, 2, 0)"]] for p in result.patterns]
    assert len(codes[0]) == 1 and not codes[1]
    row = {p.path: p for p in result.parameters}["phases.2.cell.a"]
    assert abs(row.value - s.phases[2].cell.a.value) < 3.0 * row.stderr


# ------------------------------------------------------------------- the message
@pytest.mark.parametrize("mode,code", [("lebail", "LEBAIL_OFF_DATA_RIDGED"),
                                       ("pawley", "PAWLEY_OFF_DATA_RIDGED")])
def test_the_message_gives_the_choice_its_two_numbers(mode, code):
    """Where the peak is, and where the range could end to leave it out.  A
    fit cut there has no such peak, and nothing recommends either."""
    truth, data = _cut_below_fluorite_220()
    result = Refinement(*truth(), history=False).fit(
        data, mode=mode, plan="mccusker_default")
    [said] = [d for d in result.diagnostics if d.code == code]
    assert said.level == "info" and said.where == ["fluorite (2, 2, 0)"]
    assert said.message == (
        "fluorite (2, 2, 0) at 47.00° is centred past the end of the fitted data at "
        "46.84°. Its tail was drawn and not used for the cell, and its intensity is "
        "not a measurement.")
    cut = 46.30 if mode == "lebail" else 46.32
    assert said.suggestion.startswith(
        f"Widen the fitted range to measure it, or end it at {cut:.2f}° to leave it out.")
    s, ins = truth()
    left = compile_model(s, ins, data, mode=mode, two_theta_limits=(30.0, cut))
    assert not _held(left, 2)


def test_the_message_covers_the_start_of_the_range_and_many_peaks():
    from rietx.refine import _lebail_off_data_diagnostics

    model, _table, values = _two_ended("lebail")
    structure, _ins = _lab6_on_a_flat_plate()
    [said] = _lebail_off_data_diagnostics(model, structure, values)
    name = structure.phases[0].name
    assert said.where == [f"{name} (1, 1, 0)", f"{name} (3, 0, 0)",
                          f"{name} (2, 2, 1)"]
    assert "past the end of the fitted data at 67.4" in said.message
    assert "below the start of the fitted data at 30.55°" in said.message
    assert " or end it at 6" in said.suggestion and " or start it at 3" in said.suggestion
