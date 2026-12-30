"""A limit on a value the package places (WP-2156's follow-up).

A rigid body places its atoms, a parent cell its child's cell, and the
distortion modes the coordinates they move.  A fit that takes such a value past
its limit finishes: the result, the model and the esd are the answer's, the
crossed side of the limit is opened on the model, and
``PARAMETRIC_OUT_OF_RANGE`` names the value, the limit and what places it.
"""

from __future__ import annotations

import math

import pytest

import rietx as rx
from rietx.crystallography.twins import numbering_moves, renumber_path
from rietx.joint import JointRefinement
from rietx.params.vector import ParameterTable
from rietx.refine import _crossed_limit_diagnostics
from tests import test_distortion_wrapped_readout as modes
from tests import test_magnetic_moment_frame as magnetic
from tests import test_parent_cell as child
from tests.test_rigid_body import BODY_GLOBS, INS, Q_TRUE, body_structure, synthesize

CODE = "PARAMETRIC_OUT_OF_RANGE"
X = "phases.0.atoms.Br.x"
ORIGIN = "phases.0.rigid_bodies.0.origin.x"
#: the origin's x at the data's answer and at the start; the limit on the
#: bromine's x is half-way
TRUE_X, START_X = 0.31, 0.314
PLACED = [g for g in BODY_GLOBS if "rotation" not in g]
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("body", PLACED)])

pytestmark = pytest.mark.xdist_group("placed-limits")


def _body(x: float = START_X, limited: bool = True):
    structure = body_structure(Q_TRUE, (x, 0.42, 0.27))
    if limited:
        atom = structure.phases[0].atoms[6]
        atom.x.min = _limit()
    return structure


def _limit() -> float:
    at = body_structure(Q_TRUE, (TRUE_X, 0.42, 0.27)).phases[0].atoms[6].x.value
    return at + (START_X - TRUE_X) / 2


@pytest.fixture(scope="module")
def data():
    return synthesize(body_structure(Q_TRUE, (TRUE_X, 0.42, 0.27)))


def _finding(result):
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) <= 1
    return found[0] if found else None


def _x(structure):
    return structure.phases[0].atoms[6].x


def _says_past(result, model=None, path=X):
    said = _finding(result)
    assert said is not None and said.level == "warning"
    assert said.where == [path] and said.value == 1.0
    assert f"outside [{_limit():g}, inf], placed by rigid body 'c6br'" in said.message
    assert "no longer carries the limit" in said.message
    assert "phases.0.rigid_bodies.0.origin" in said.suggestion
    row = result.parameter(X)
    # a replay takes no esds unless asked
    assert row.value < _limit() - 10 * (row.stderr or 0)
    if model is not None:
        assert _x(model).value == row.value
        assert (_x(model).min, _x(model).max) == (-math.inf, math.inf)
        ParameterTable(model, INS)          # the atom is where its body puts it


@pytest.fixture(scope="module")
def past(data):
    ref = rx.Refinement(_body(), INS)
    return ref, ref.fit(data, plan=PLAN, telemetry=False)


# ------------------------------------------------------- what the fit answers
def test_a_fit_past_a_body_atoms_limit_is_the_fit_without_it(past, data):
    ref, result = past
    _says_past(result, ref.structure)
    assert _x(ref.structure).stderr == result.parameter(X).stderr
    free = rx.Refinement(_body(limited=False), INS, history=False).fit(
        data, plan=PLAN, telemetry=False)
    assert ([(p.path, p.value, p.stderr) for p in result.parameters]
            == [(p.path, p.value, p.stderr) for p in free.parameters])
    assert result.statistics.rwp == free.statistics.rwp


def test_trf_finishes_as_the_default_solver_does(data):
    ref = rx.Refinement(_body(), INS, solver="trf", history=False)
    _says_past(ref.fit(data, plan=PLAN, telemetry=False), ref.structure)


def test_a_limit_on_the_body_itself_is_held(data):
    """What the finding advises: the origin's own limit is the solver's box."""
    structure = _body(limited=False)
    structure.phases[0].rigid_bodies[0].origin.x.min = (TRUE_X + START_X) / 2
    result = rx.Refinement(structure, INS, history=False).fit(
        data, plan=PLAN, telemetry=False)
    assert _finding(result) is None
    assert result.parameter(ORIGIN).value == pytest.approx((TRUE_X + START_X) / 2, abs=1e-9)
    assert any(d.code == "BOUND_HIT" for d in result.diagnostics)


def test_a_limit_the_answer_is_inside_stays(data):
    structure = _body(limited=False)
    _x(structure).min = _limit() - 0.05
    ref = rx.Refinement(structure, INS, history=False)
    assert _finding(ref.fit(data, plan=PLAN, telemetry=False)) is None
    assert _x(ref.structure).min == _limit() - 0.05


def test_a_child_cell_past_its_limit_finishes():
    phase = child._child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(rx.Structure(phases=[phase.model_copy(deep=True)]),
                        child.INSTRUMENT.model_copy(deep=True), history=False)
    limit = ref.structure.phases[0].cell.a.value * 0.9998
    ref.set_values({"phases.0.parent_cell.cell.a":
                    phase.parent_cell.cell.a.value * 0.9995})
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].cell.a.max = limit
    ref.edit(structure=structure)
    result = ref.fit(child._small_pattern(), telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("cell", ["phases.*.scale", "instrument.background.*",
                                  "phases.*.cell.*"])]))
    said = _finding(result)
    assert said.where == ["phases.0.cell.a"] and "placed by its parent's cell" in said.message
    assert "phases.0.parent_cell.cell" in said.suggestion
    a = ref.structure.phases[0].cell.a
    assert a.value == result.parameter("phases.0.cell.a").value > limit
    assert a.max == math.inf
    ParameterTable(ref.structure, ref.instrument)


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_coordinate_the_modes_move_is_held_by_lm_and_finishes_under_trf(solver):
    truth = modes._statement().phase
    amplitudes = modes.amplitudes(truth)
    phase = modes.with_amplitudes(truth, amplitudes * 0.9)
    j = max(range(len(phase.atoms)),
            key=lambda k: abs(truth.atoms[k].z.value - phase.atoms[k].z.value))
    z, target = phase.atoms[j].z, truth.atoms[j].z.value
    limit = (z.value + target) / 2
    side = "max" if target > z.value else "min"
    setattr(z, side, limit)
    ref = rx.Refinement(rx.Structure(phases=[phase]), modes.neutron(), solver=solver,
                        history=False)
    result = ref.fit(modes.simulate(truth, seed=11), telemetry=False,
                     plan=rx.RefinementPlan(stages=[rx.Stage("modes", [
                         "phases.*.scale", "phases.*.distortion_modes.modes.*.amplitude"])]))
    row, held = result.parameter(f"phases.0.atoms.{phase.atoms[j].label}.z"), ref.structure.phases[0].atoms[j].z
    said = _finding(result)
    if solver == "lm":
        assert said is None and row.at_bound is True
        assert getattr(held, side) == limit
        return
    assert said.where == [row.path] and "placed by the distortion modes" in said.message
    assert "distortion_modes.modes.*.amplitude" in said.suggestion
    assert "solver='lm'" in said.suggestion
    assert held.value == row.value and math.isinf(getattr(held, side))
    ParameterTable(ref.structure, ref.instrument)


# ------------------------------------------------------------ the other routes
def test_the_step_keeps_the_finding_and_the_earlier_step_the_limit(past, data):
    ref, _ = past
    ref.checkout(ref.history.head)
    end = ref.history.head
    first = ref.history[end].parent
    again = rx.replay(ref.history, end, data)
    _says_past(again)
    assert again.statistics.rwp == pytest.approx(past[1].statistics.rwp, rel=1e-6)
    ref.checkout(first)
    assert _x(ref.structure).min == _limit()
    _says_past(ref.run_stage(data, PLAN.stages[1]), ref.structure)
    _says_past(rx.replay(ref.history, ref.history.head, data))


def test_an_edit_past_the_limit_is_still_refused():
    ref = rx.Refinement(_body(), INS, history=False)
    with pytest.raises(ValueError, match=r"atoms\.Br\.x=.*its own bounds"):
        ref.set_values({"phases.0.rigid_bodies.0.origin.dof.0": TRUE_X - START_X})
    assert _x(ref.structure).min == _limit()


def test_a_later_stage_that_comes_back_inside_brings_the_limit_back():
    structure = _body()
    table = ParameterTable(structure, INS)
    table.set_vary(["phases.*.rigid_bodies.*.origin.dof.*"], True)
    start = table.x0()
    out = start.copy()
    out[table.free_paths.index("phases.0.rigid_bodies.0.origin.dof.0")] -= 0.004
    table.commit(out)
    table.apply_to_models(structure, INS)
    assert [e.path for e in table.crossed_limits()] == [X]
    assert _x(structure).min == -math.inf
    table.commit(start)
    table.apply_to_models(structure, INS)
    assert table.crossed_limits() == [] and table.opened_limits() == {}
    assert _x(structure).min == _limit() < _x(structure).value


def test_a_joint_fit_says_what_the_single_fit_says(data):
    joint = JointRefinement(_body(), [INS, INS.model_copy(deep=True)])
    other = synthesize(body_structure(Q_TRUE, (TRUE_X, 0.42, 0.27)), seed=4)
    result = joint.fit([data, other], plan=PLAN, telemetry=False)
    _says_past(result)
    for structure in joint.mtable.structures:
        assert _x(structure).value == result.parameter(X).value
        assert _x(structure).min == -math.inf


def test_every_pattern_of_a_series_reads_the_declared_limit():
    """Each pattern starts from the last answer, which may be past the limit.
    The one that ends past it says so, and the one that comes back inside has
    its limit again."""
    at = [START_X, TRUE_X, TRUE_X, START_X]
    patterns = [synthesize(body_structure(Q_TRUE, (x, 0.42, 0.27)), seed=k)
                for k, x in enumerate(at)]
    series = rx.refine_sequential(patterns, _body(), INS, plan=PLAN)
    assert not any(d.code == "SERIES_PATTERN_FAILED" for d in series.diagnostics)
    assert [any(d.code == CODE for d in entry.diagnostics) for entry in series] == [
        False, True, True, False]
    assert [entry.value(ORIGIN) for entry in series] == pytest.approx(at, abs=5e-4)


def test_a_carried_limit_follows_a_phase_the_hook_moves():
    """#2724: the hook puts an empty phase first, so the ring is ``phases.1`` in
    each pattern's own model, whose paths a finding names.  A second pattern
    past the limit says so too."""
    argon = rx.Phase(
        name="empty", space_group="P m -3 m", cell=rx.Cell.cubic(4.1),
        scale=rx.Parameter(value=0.0), atoms=[rx.Atom(
            label="Ar", species="Ar", **{c: rx.Parameter(value=0.0) for c in "xyz"})])

    def prepare(index, data, structure, instrument):
        structure.phases.insert(0, argon.model_copy(deep=True))

    patterns = [synthesize(body_structure(Q_TRUE, (x, 0.42, 0.27)), seed=k)
                for k, x in enumerate([START_X, TRUE_X, TRUE_X])]
    series = rx.refine_sequential(patterns, _body(), INS, plan=PLAN, prepare=prepare)
    here = [X.replace("phases.0", "phases.1")]
    assert [[d.where for d in entry.diagnostics if d.code == CODE]
            for entry in series] == [[], [here], [here]]


def test_a_path_is_not_read_through_coordinate_directions():
    """The mistake behind #2724 passed every path unchanged and said nothing."""
    at = numbering_moves(_body(), _body())
    assert at.renumber(X) == X
    with pytest.raises(TypeError, match="renumber"):
        renumber_path(X, at)


def test_an_edit_after_a_joint_fit_is_refused_past_the_limit(data):
    """The joint tables live on after the fit, and an edit is still no answer."""
    joint = JointRefinement(_body(limited=False), [INS, INS.model_copy(deep=True)])
    result = joint.fit([data, data], plan=PLAN, telemetry=False)
    x = [_x(s) for s in joint.mtable.structures]
    limit = x[0].value - 1e-3
    for p, table in zip(x, joint.mtable.tables, strict=True):
        p.min = table.entries[table._paths[X]].lo = limit
    with pytest.raises(ValueError, match=r"atoms\.Br\.x=.*its own bounds"):
        joint.set_values({"phases.0.rigid_bodies.0.origin.dof.0": -0.01})
    assert [(p.min, p.value) for p in x] == [(limit, result.parameter(X).value)] * 2


def test_a_joint_refit_starts_from_an_answer_past_the_limit(data):
    instruments = [INS, INS.model_copy(deep=True)]
    result = JointRefinement(_body(), instruments).fit(
        [data, data], plan=PLAN, telemetry=False)
    again = JointRefinement(_body(), instruments).refit(
        [data, data], result=result, telemetry=False)
    _says_past(again)


def test_every_pass_of_a_le_bail_fit_reads_the_declared_limit():
    """The first pass opens the limit on the models; the pass the call keeps
    says so whichever it is."""
    phase = child._child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase
    ref = rx.Refinement(rx.Structure(phases=[phase.model_copy(deep=True)]),
                        child.INSTRUMENT.model_copy(deep=True), history=False)
    limit = ref.structure.phases[0].cell.a.value * 0.9998
    ref.set_values({"phases.0.parent_cell.cell.a":
                    phase.parent_cell.cell.a.value * 0.9995})
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].cell.a.max = limit
    ref.edit(structure=structure)
    seen = []
    one_pass = ref._fit_pass

    def recorded(*args, **kw):
        seen.append(one_pass(*args, **kw))
        # the limit keeps the lines off the data, where a pass above the
        # background alone would end the run at one
        seen[-1].statistics.rwp_without_phases = None
        return seen[-1]

    ref._fit_pass = recorded
    result = ref.fit(child._small_pattern(), mode="lebail", telemetry=False,
                     plan=rx.RefinementPlan(lebail_passes=3, stages=[
                         rx.Stage("cell", ["instrument.background.*", "phases.*.cell.*"])]))
    assert len(seen) > 1
    assert all(_finding(r) for r in seen) and _finding(result)


def test_a_limit_the_series_hook_sets_is_the_hooks():
    hooked = _limit() - 0.05

    def prepare(index, data, structure, instrument):
        if index == 1:
            _x(structure).min = hooked

    patterns = [synthesize(body_structure(Q_TRUE, (TRUE_X, 0.42, 0.27)), seed=k)
                for k in range(3)]
    series = rx.refine_sequential(patterns, _body(), INS, plan=PLAN, prepare=prepare)
    assert [any(d.code == CODE for d in entry.diagnostics) for entry in series] == [
        True, False, True]


def test_a_moment_component_past_its_limit_finishes():
    """A moment's directions place its components by a map that is not linear."""
    phase = magnetic._phase(100.0)
    structure = rx.Structure(phases=[phase])
    j, moment = next((j, a.moment) for j, a in enumerate(phase.atoms) if a.moment)
    name = max(("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"),
               key=lambda n: abs(getattr(moment, n).value))
    p = getattr(moment, name)
    side = "max" if p.value > 0 else "min"
    limit = p.value * 1.01
    setattr(p, side, limit)
    instrument = rx.Instrument.constant_wavelength_neutron(2.4, fwhm_deg=0.25)
    table = ParameterTable(structure, instrument)
    k = table._paths[f"phases.0.atoms.{phase.atoms[j].label}.moment.dof0"]
    table.set_vary([table.entries[k].path], True)
    table.commit(table.x0() * 1.05)
    table.apply_to_models(structure, instrument)
    assert [e.path for e in table.crossed_limits()] == [f"phases.0.atoms.{phase.atoms[j].label}.moment.{name}"]
    assert abs(p.value) > abs(limit) and math.isinf(getattr(p, side))
    (said,) = _crossed_limit_diagnostics(
        [(e.path, e, table) for e in table.crossed_limits()])
    assert "placed by the moment's size and direction" in said.message
    assert said.suggestion.endswith("No solver holds a limit on a moment component.")
