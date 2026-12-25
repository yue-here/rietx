"""A value a formula or a tie puts past its own limit (WP-2156, #1384).

A fit that ends there finishes on every route, and its result says which value
is past which limit: ``PARAMETRIC_OUT_OF_RANGE``, no esd on the value or on
anything computed from it, and the limit in the model.  An edit that moves a
value there is refused.

The pattern is synthetic LaB6 with a = 1.0005·A0 and the limit on a is
1.0002·A0, so the data push the formula past the limit whatever the noise.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.gui import preview
from rietx.gui.session import GuiError
from rietx.joint import JointRefinement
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
    assert f"follows {CURVED}" in said.message
    assert result.parameter(A).value == pytest.approx(TRUE, abs=3e-4)
    for path in (A, B):                 # b follows a
        row = result.parameter(path)
        assert row.value == result.parameter(A).value and row.stderr is None
    if model is not None:
        cell = model.phases[0].cell
        assert (cell.a.value, cell.b.value) == (LIMIT, LIMIT)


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
    # what the data measured keeps its esd
    assert result.parameter(E).stderr > 0


def test_a_quantity_computed_from_the_value_has_no_esd_either(past):
    _, result = past
    assert result.cell_volumes[0].stderr is None
    assert result.cell_volumes[0].volume == pytest.approx(
        result.parameter(A).value ** 3)
    assert {d.stderr for d in result.geometry.distances} == {None}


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
    assert result.parameter(A).value > limit and result.parameter(A).stderr is None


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
    path = "phases.0.atoms.0.biso"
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
