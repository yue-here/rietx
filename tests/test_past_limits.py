"""A value a formula or a tie puts past its own limit (WP-2156, #1384).

A fit that ends there finishes on every route, and its result says which value
is past which limit: ``PARAMETRIC_OUT_OF_RANGE``, the value and its esd in the
result, and the limit in the model with no esd.  An edit that moves a
value there is refused.

The pattern is synthetic LaB6 with a = 1.0005·A0 and the limit on a is
1.0002·A0, so the data push the formula past the limit whatever the noise.
"""

from __future__ import annotations

import csv
import math

import numpy as np
import pytest

import rietx as rx
from rietx.gui import preview
from rietx.gui.session import GuiError
from rietx.io.recipe import _write_unit_cell
from rietx.joint import JointRefinement
from rietx.optimize.least_squares import tied_bound_inequalities
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.strategy.pinned_start import pinned_start
from tests.test_parent_cell import _child
from tests.test_rigid_body import INS as BODY_INSTRUMENT
from tests.test_rigid_body import Q_TRUE, body_structure
from tests.test_sequential import A0, _simulate, _start_models

A, B, E = "phases.0.cell.a", "phases.0.cell.b", "vars.e"
CODE = "PARAMETRIC_OUT_OF_RANGE"
TRUE, LIMIT = A0 * 1.0005, A0 * 1.0002
#: linear in the variable, and not
AFFINE, CURVED = f"{A0}*(1+e)", f"{A0}*exp(e)"
FIRST = ["phases.*.scale", "instrument.background.*"]
FREE = [*FIRST, "vars.*", "phases.*.cell.*", "instrument.zero_shift"]
PLAN = rx.RefinementPlan(stages=[rx.Stage("s", FIRST), rx.Stage("c", FREE)])


@pytest.fixture(scope="module")
def data():
    return _simulate(TRUE, seed=5)


def _models(limit=LIMIT):
    structure, instrument = _start_models()
    structure.phases[0].cell = rx.Cell.cubic(A0)
    structure.phases[0].cell.a.max = limit
    return structure, instrument


def _refinement(text=CURVED, *, solver="lm", limit=LIMIT, **kw):
    ref = rx.Refinement(*_models(limit), solver=solver, **kw)
    ref.add_variable("e", 0.0)
    ref.tie(A, expression=text)
    return ref


def _finding(result):
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) <= 1
    return found[0] if found else None


def _says_past(result, model=None):
    """The one reading every route gives of an answer past its limit."""
    said = _finding(result)
    assert said is not None and said.level == "warning"
    assert said.where == [A] and said.value == 1.0
    assert f"{A} = {result.parameter(A).value:.6g}, outside [-inf, {LIMIT:g}]" in said.message
    assert f"set by {CURVED}" in said.message
    # no solver holds this formula, so the advice is to rewrite it
    assert "a variable of its own" in said.suggestion
    assert "solver='lm'" not in said.suggestion
    assert result.parameter(A).value == pytest.approx(TRUE, abs=3e-4)
    for path in (A, B):                 # b follows a
        row = result.parameter(path)
        assert row.value == result.parameter(A).value
        # the esd says how far past the limit the data put it
        assert row.stderr is None or 0 < 10 * row.stderr < row.value - LIMIT
    if model is not None:
        cell = model.phases[0].cell
        assert (cell.a.value, cell.b.value) == (LIMIT, LIMIT)
        assert cell.a.stderr is cell.b.stderr is None


@pytest.fixture(scope="module")
def past(data):
    ref = _refinement()
    return ref, ref.fit(data, plan=PLAN, telemetry=False)


# ------------------------------------------------------------- the single fit
@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_fit_past_a_formulas_limit_finishes_and_says_so(data, solver):
    ref = _refinement(solver=solver)
    result = ref.fit(data, plan=PLAN, telemetry=False)
    assert result.status == "converged"
    _says_past(result, ref.structure)
    assert result.parameter(A).stderr == result.parameter(B).stderr > 0
    # a = A0·exp(e)
    assert result.parameter(A).stderr == pytest.approx(
        result.parameter(A).value * result.parameter(E).stderr)


def test_a_quantity_computed_from_the_value_goes_with_it(past):
    _, result = past
    a, volume = result.parameter(A), result.cell_volumes[0]
    assert volume.volume == pytest.approx(a.value ** 3)
    assert volume.stderr == pytest.approx(3 * a.value ** 2 * a.stderr)


def test_what_is_written_of_the_value_does_not_read_as_a_measurement(past, tmp_path):
    ref, result = past
    summary = ref.summary(deliverable="cell")
    assert "a past a limit set on it, so not a measurement" in summary

    ref.write_cif(tmp_path / "x.cif")
    cif = (tmp_path / "x.cif").read_text(encoding="utf-8")
    lines = cif.splitlines()
    for axis in "abc":
        assert f"_cell_length_{axis} {LIMIT}" in lines
        assert f"_cell_length_{axis}_su ?" in lines
    assert "_cell_volume_su ?" in lines
    said = " ".join(cif.split())
    assert f"A tie or a formula gave {A} = {result.parameter(A).value:.6g}, {B} =" in said
    assert "this file states the limit, with no su" in said

    # an esd of 0 in the recipe's cell table means held, which these are not
    path = _write_unit_cell(result, ref.structure.phases[0], 0, "lab6", tmp_path)
    cells = {r[0]: r[2] for r in csv.reader(path.read_text(encoding="utf-8").splitlines())}
    assert cells["cell_a"] == cells["cell_b"] == ""
    assert float(cells["cell_alpha"]) == 0.0


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_structure_free_modes_finish_too(data, mode):
    limit = A0 * 0.9998
    ref = rx.Refinement(*_models(np.inf))
    ref.add_variable("e", -3e-4)
    ref.tie(A, expression=CURVED)
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].cell.a.max = limit
    ref.edit(structure=structure)
    result = ref.fit(data, mode=mode, telemetry=False, plan=rx.RefinementPlan(stages=[
        rx.Stage("s", ["instrument.background.*"]),
        rx.Stage("c", ["instrument.background.*", "vars.*"])]))
    assert _finding(result).where == [A]
    assert result.parameter(A).value > limit == ref.structure.phases[0].cell.a.value


def test_a_limit_the_answer_is_inside_says_nothing(data):
    result = _refinement(limit=A0 * 1.01).fit(data, plan=PLAN, telemetry=False)
    assert _finding(result) is None
    assert result.parameter(A).stderr > 0 and result.parameter(B).stderr > 0


# ------------------------------------------------------------- every later route
def test_the_state_past_the_limit_goes_on(data):
    ref = _refinement()
    ref.fit(data, plan=PLAN, telemetry=False)
    end = ref.history.head
    _says_past(ref.run_stage(data, PLAN.stages[1]), ref.structure)
    _says_past(ref.fit(data, plan=PLAN, telemetry=False), ref.structure)
    again = rx.replay(ref.history, end, data)
    _says_past(again)
    ref.checkout(end)
    assert ref.structure.phases[0].cell.a.value == LIMIT
    _says_past(ref.fit(data, plan=PLAN, telemetry=False), ref.structure)


def test_an_edit_is_refused_only_where_it_moves_the_value_past_the_limit(data):
    ref = _refinement()
    # from inside, the edit that crosses is refused, by name
    with pytest.raises(ValueError, match="its own bounds.*it follows") as said:
        ref.set_values({E: 0.01})
    assert A in str(said.value) and CURVED in str(said.value)
    ref.fit(data, plan=PLAN, telemetry=False)
    e = ref.result_.parameter(E).value
    ref.set_values({"instrument.zero_shift": 0.001})    # another row
    with pytest.raises(ValueError, match="its own bounds"):
        ref.set_values({E: 2 * e})
    ref.set_values({E: 1e-4})                           # back inside
    assert ref.structure.phases[0].cell.a.value == pytest.approx(A0 * math.exp(1e-4))


def test_untie_leaves_the_value_the_model_holds(data):
    ref = _refinement()
    ref.fit(data, plan=PLAN, telemetry=False)
    ref.untie(A)
    row = next(p for p in ref.parameters() if p.path == A)
    assert row.value == LIMIT == ref.structure.phases[0].cell.a.value


def test_a_series_goes_on_from_a_pattern_past_the_limit():
    def constrain(index, ref):
        ref.add_variable("e", 0.0, vary=True)
        ref.tie(A, expression=CURVED)

    patterns = [_simulate(A0 * (1 + k * 2.5e-4), seed=k) for k in range(4)]
    series = rx.refine_sequential(patterns, *_models(), plan=PLAN, constrain=constrain)
    assert not any(d.code == "SERIES_PATTERN_FAILED" for d in series.diagnostics)
    assert [any(d.code == CODE for d in entry.diagnostics) for entry in series] == [
        False, True, True, True]
    # each pattern's own value, warm-started from one past the limit
    assert [entry.value(A) for entry in series] == pytest.approx(
        [A0 * (1 + k * 2.5e-4) for k in range(4)], abs=3e-4)


def test_the_gui_refuses_the_same_edit_in_the_same_words(tmp_path):
    from rietx.examples import build_example

    project = build_example("nac", tmp_path)
    ref = project.refinement
    path = "phases.0.atoms.Ca1.biso"
    ref.add_variable("half", 0.2)
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].atoms[0].biso.max = 1.0
    ref.edit(structure=structure)
    ref.tie(path, expression="2*half")
    edits = {"vars.half": 0.9}
    with pytest.raises(ValueError, match="its own bounds") as applied:
        ref.set_values(edits)
    with pytest.raises(GuiError) as previewed:
        preview.evaluate(project, {"values": edits})
    assert previewed.value.message == str(applied.value)
    assert previewed.value.where == ["vars.half"]


# --------------------------------------------------------------- the joint fit
def _joint_refinement(solver="lm"):
    structure, instrument = _models()
    joint = JointRefinement(structure, [instrument, instrument.model_copy(deep=True)],
                            solver=solver)
    joint.add_variable("e", 0.0)
    joint.tie(A, expression=CURVED)
    return joint


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_joint_fit_says_what_the_single_fit_says(data, solver):
    joint = _joint_refinement(solver)
    result = joint.fit([data, _simulate(TRUE, seed=6)], plan=PLAN)
    _says_past(result, joint.mtable.structures[1])


def test_a_refused_joint_edit_leaves_the_tables_as_they_were():
    joint = _joint_refinement()
    before = [[e.value for e in t.entries] for t in joint.mtable.tables]
    with pytest.raises(ValueError, match="its own bounds"):
        joint.set_values({E: 0.01})
    assert [[e.value for e in t.entries] for t in joint.mtable.tables] == before
    joint.set_values({E: 1e-4})
    assert joint.mtable.structures[0].phases[0].cell.a.value == pytest.approx(
        A0 * math.exp(1e-4))


# ---------------------------------------- a formula linear in what moves is held
def _table(text, variables, *, held=(), limit=LIMIT):
    """The rows the default driver gets for one formula on ``a``."""
    ref = rx.Refinement(*_models(limit), history=False)
    for name, value in variables.items():
        ref.add_variable(name, value)
    ref.tie(A, expression=text)
    table = ref._working_table()
    table.set_vary([f"vars.{n}" for n in variables if n not in held], True)
    return table


def _rows(table):
    return tied_bound_inequalities(table, table.x0(), *table.bounds())


@pytest.mark.parametrize(("text", "variables", "held", "slopes"), [
    (AFFINE, {"e": 0.0}, (), [A0]),
    (f"{A0} + u/4 - 2*(v - 1)", {"u": 0.0, "v": 1.0}, (), [0.25, -2.0]),
    (f"{A0}*(1 + u*exp(k))", {"u": 0.0, "k": 0.5}, ("k",), [A0 * math.exp(0.5)]),
])
def test_a_formula_linear_in_what_moves_gets_its_own_row(text, variables, held, slopes):
    table = _table(text, variables, held=held)
    (row,) = _rows(table)
    assert row.label == f"{A} bounds"
    assert row.T[0] == pytest.approx(-np.array(slopes))
    # the row is the formula itself, wherever the step goes
    x = table.x0() + 0.01 * np.arange(1, len(slopes) + 1)
    value = table.decode(x)[A]
    assert float(row.T[0] @ x + row.c[0]) == pytest.approx(LIMIT - value, abs=1e-7)


@pytest.mark.parametrize(("text", "variables"), [
    (CURVED, {"e": 0.0}),
    (f"{A0}*(1 + u*exp(k))", {"u": 0.0, "k": 0.5}),     # a product of two that move
    (f"{A0} + 0.01 + 0*e", {"e": 0.0}),                 # it cannot move
])
def test_any_other_formula_gets_none(text, variables):
    limit = LIMIT if "0.01" not in text else 4.2
    assert _rows(_table(text, variables, limit=limit)) == []


def test_a_held_formula_gives_the_fit_with_the_formula_eliminated(data):
    """The same limit on a free cell edge, which the box holds, is the answer
    known beforehand: value, esds, Rwp and the count of iterations."""
    plain = rx.Refinement(*_models()).fit(data, plan=PLAN, telemetry=False)
    ref = _refinement(AFFINE)
    held = ref.fit(data, plan=PLAN, telemetry=False)
    assert _finding(held) is None
    row = held.parameter(A)
    assert row.at_bound is True and row.value == pytest.approx(LIMIT, abs=1e-8)
    assert ref.structure.phases[0].cell.a.value == row.value <= LIMIT
    assert any(d.code == "BOUND_HIT" and d.where == [A] for d in held.diagnostics)
    assert held.statistics.rwp == pytest.approx(plain.statistics.rwp, rel=1e-7)
    assert ([s.n_iterations for s in held.stages]
            == [s.n_iterations for s in plain.stages])
    for p in plain.parameters:
        q = held.parameter(p.path)
        if p.stderr is not None:
            assert abs(q.value - p.value) < 1e-3 * p.stderr, p.path
            assert q.stderr == pytest.approx(p.stderr, rel=1e-5), p.path


@pytest.mark.parametrize("text", [AFFINE, CURVED])
def test_a_limit_that_does_not_bind_changes_no_bit(data, text):
    free, wide = (_refinement(text, limit=limit).fit(data, plan=PLAN, telemetry=False)
                  for limit in (np.inf, 4.2))
    assert ([(p.path, p.value, p.stderr) for p in free.parameters]
            == [(p.path, p.value, p.stderr) for p in wide.parameters])


def test_a_joint_line_is_held_however_it_is_written():
    """The first two rows of the WP's table, one model in two spellings."""
    temps = [300.0, 450.0, 600.0]
    patterns = [_simulate(A0 * (1 + 1e-6 * (t - 300)), seed=k)
                for k, t in enumerate(temps)]
    limit = A0 * (1 + 2e-4)

    def fit(variables=None, **basis):
        structure, instrument = _models(limit)
        return rx.refine_joint(
            patterns, structure, [instrument.model_copy(deep=True) for _ in temps],
            plan=PLAN, variables=variables,
            coordinates=rx.CoordinateTable(columns={"T": temps}, units={"T": "K"}),
            declare=rx.Declaration(parametric=[
                rx.ParametricEquation(name="edge", target=A, **basis)]))

    line = fit(basis="polynomial", terms=[[], ["T"]])
    text = fit(basis="expression", expression="a0 + a1*(T - 450)/150",
               variables={"a0": Parameter(value=A0, vary=True),
                          "a1": Parameter(value=0.0, vary=True)})
    hot = f"pattern.2.{A}"
    for result in (line, text):
        assert result.parameter(hot).at_bound is True and _finding(result) is None
        (said,) = [d for d in result.diagnostics if d.code == "CONSTRAINT_ACTIVE"]
        assert f"parametric equation 'edge' ({A} bounds)" in said.message
    for h in range(3):
        a, b = (r.parameter(f"pattern.{h}.{A}") for r in (line, text))
        assert a.value == pytest.approx(b.value, abs=1e-8)
        assert a.stderr == pytest.approx(b.stderr, rel=1e-4)


def test_a_profile_moves_what_a_formula_leaves_no_room_for():
    """A pinned value whose neighbours must move for a formula's limit, which a
    tie of the same sum already got (``strategy.pinned_start``)."""
    ref = rx.Refinement(*_models(np.inf), history=False)
    for name in "uv":
        ref.add_variable(name, 0.3, min=0.0, max=1.0, vary=True)
    ref.add_variable("w", 0.4, min=0.0, max=1.0)
    ref.tie("vars.w", expression="1 - u - v")
    ref._pin(["vars.u"])
    start = pinned_start(ref, "vars.u", 0.9, {})
    assert start == {"vars.u": 0.9, "vars.v": pytest.approx(0.1, abs=1e-8)}
    ref.set_values(start)


# ---------------------------------------------------------- what the model holds
def test_what_follows_a_clamped_row_is_computed_again():
    """A child's cell is built from the parent edge a tie sets, and the
    next table refuses a child that does not fit the parent it states."""
    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    edge = "phases.0.parent_cell.cell.a"
    start = phase.parent_cell.cell.a.value
    phase.parent_cell.cell.a.max = limit = start * 1.001
    ref = rx.Refinement(rx.Structure(phases=[phase]), _models()[1], history=False)
    ref.add_variable("e", 0.0)
    ref.add_variable("a", start)
    ref.tie(edge, {"vars.a": 1.0, E: 1.0})
    table = ref._working_table()
    child = table.entries[table._paths["phases.0.cell.a"]].value
    table.entries[table._paths[E]].value = 0.02
    table.refresh_ties()
    table.apply_to_models(ref.structure, ref.instrument)
    held = ref.structure.phases[0]
    assert held.parent_cell.cell.a.value == limit
    assert child < held.cell.a.value < table.entries[table._paths["phases.0.cell.a"]].value
    ParameterTable(ref.structure, ref.instrument)       # it fits its parent


def test_an_edit_of_what_places_a_row_is_refused_past_its_limit():
    """A rigid body states its own position, so its atom cannot be held at a
    limit beside it.  A solve opens the limit (tests/test_placed_limits.py),
    and values nobody solved for are refused, naming the atom."""
    structure = body_structure(Q_TRUE)
    atom = structure.phases[0].atoms[2]
    atom.x.max = atom.x.value + 1e-3
    table = ParameterTable(structure, BODY_INSTRUMENT)
    before = atom.x.value
    for e in table.entries:
        if e.path.startswith("phases.0.rigid_bodies.0.origin."):
            e.value += 0.05
    table.refresh_ties()
    assert table.past_limits() == []
    with pytest.raises(ValueError, match=r"atoms\.C2\.x=.*its own bounds"):
        table.apply_to_models(structure, BODY_INSTRUMENT)
    assert atom.x.value == before
