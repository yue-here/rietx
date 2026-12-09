"""WP-2341, tasks A5 and A7: a parameter is refined, fixed or left to the plan.

``Parameter.vary`` is the caller's setting: ``True`` refines the row in every
fit, ``False`` fixes it, ``None`` (the default) leaves it to the plan.  The
table carries each row's setting (A5), derived rows computing theirs from the
sources they move, and the fit honours it (A7): a plan's ``turn_on`` skips a
fixed row and records it, a row set to refine that no stage frees is refused
before any work, a ``turn_off`` does not fix a row set to refine, a wavelength
set to refine beside a cell that refines is refused before the first stage, and
``run_stage`` finds a row set to refine free whether or not another verb ran.
"""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Instrument
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from tests.test_absent_phase import _absent_phase_inputs
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("refine-setting")

#: two cheap stages: the zero shift is freed only in the second
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("one", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("two", ["phases.*.cell.*", "instrument.zero_shift"]),
])


@pytest.fixture(scope="module")
def data():
    return synthesize()


def _ref(**instrument_settings):
    structure, ins = perturbed_models()
    for path, value in instrument_settings.items():
        getattr(ins, path).vary = value
    return rx.Refinement(structure, ins, history=False)


# ---------------------------------------------------------------- the table
def _general_site(x=None, y=None, z=None) -> Structure:
    return Structure(phases=[Phase(
        name="p1", space_group="P 1", cell=Cell(
            a=Parameter(value=5.0), b=Parameter(value=6.0), c=Parameter(value=7.0),
            alpha=Parameter(value=90.0), beta=Parameter(value=95.0),
            gamma=Parameter(value=90.0)),
        atoms=[Atom(label="O", species="O", x=Parameter(value=0.1, vary=x),
                    y=Parameter(value=0.2, vary=y), z=Parameter(value=0.3, vary=z))])])


def _body_diagonal(x=None, y=None, z=None) -> Structure:
    """An 8g (x, x, x) site in Pm-3m: one DOF moves all three coordinates."""
    return Structure(phases=[Phase(
        name="cubic", space_group="P m -3 m", cell=Cell.cubic(4.0),
        atoms=[Atom(label="O", species="O", x=Parameter(value=0.2, vary=x),
                    y=Parameter(value=0.2, vary=y), z=Parameter(value=0.2, vary=z))])])


@pytest.mark.parametrize("settings, expected", [
    ((None, None, None), None),
    ((True, None, None), True),
    ((True, True, True), True),
    ((True, False, None), False),
    ((None, None, False), False),
])
def test_a_derived_row_takes_its_setting_from_the_sources_it_moves(settings, expected):
    """Fixed if any source is fixed, refined if any is set to refine and none
    is fixed, else left to the plan (§ Rows that have no ``Parameter``)."""
    table = ParameterTable(_body_diagonal(*settings), Instrument.debye_scherrer(wavelength=1.5406))
    dof = "phases.0.atoms.0.dof.0"
    assert table.setting(dof) is expected
    entry = table.entries[table._paths[dof]]
    assert entry.vary is (expected is True)
    assert entry.held is (expected is False)


def test_each_dof_reads_only_the_coordinates_it_moves():
    """Fixing x fixes the DOF moving x and leaves the others alone."""
    table = ParameterTable(_general_site(x=False, y=True, z=None),
                           Instrument.debye_scherrer(wavelength=1.5406))
    assert [table.setting(f"phases.0.atoms.0.dof.{k}") for k in range(3)] == [
        False, True, None]
    dofs = {f"phases.0.atoms.0.dof.{k}" for k in range(3)}
    assert dofs & set(table.paths_with_setting(True)) == {"phases.0.atoms.0.dof.1"}
    assert dofs & set(table.paths_with_setting(False)) == {"phases.0.atoms.0.dof.0"}


def test_a_fixed_row_is_held_and_a_glob_skips_it():
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.zero_shift.vary = False
    table = ParameterTable(_general_site(), ins)
    assert table.held_by_setting("instrument.zero_shift")
    assert "instrument.zero_shift" not in table.set_vary(["instrument.*"], True)
    # a caller's unhold cannot release what the model fixed
    table.set_held(["instrument.zero_shift"], False)
    assert table.entries[table._paths["instrument.zero_shift"]].held


def test_a_named_variable_defaults_to_the_plan():
    ref = _ref()
    ref.add_variable("B", 0.5, min=0.0)
    table = ref._working_table()
    assert table.setting("vars.B") is None
    assert not table.entries[table._paths["vars.B"]].held


# ------------------------------------------------------------------ the fit
def test_a_fixed_row_survives_a_plan_that_frees_it(data):
    """Clause 2: the plan's ``turn_on`` skips it and the stage records it."""
    ref = _ref(zero_shift=False)
    result = ref.fit(data, plan=PLAN, telemetry=False)
    assert result.stages[1].blocked_by_hold == ["instrument.zero_shift"]
    assert "instrument.zero_shift" not in result.stages[1].freed
    assert ref.fitted_instrument.zero_shift.value == 0.0
    assert any(d.code == "HOLD_BLOCKED_PLAN" for d in result.diagnostics)


def test_a_row_set_to_refine_that_no_stage_frees_is_refused_before_any_work(data):
    """Clause 3 (D1, ruled): the package never chooses a stage for it."""
    ref = _ref()
    ref.instrument.profile.u.vary = True
    before = ref.instrument.model_copy(deep=True)
    with pytest.raises(ValueError) as info:
        ref.fit(data, plan=PLAN, telemetry=False)
    message = str(info.value)
    assert "instrument.profile.u" in message
    assert "set_vary(['instrument.profile.u'], None)" in message
    assert "a plan that has a stage freeing it" in message
    # nothing ran: no stage, no recorded free set, the models untouched
    assert ref._head_id is None and not ref._free_paths
    assert ref.instrument == before


def test_a_row_set_to_refine_joins_where_the_plan_frees_it(data):
    ref = _ref(zero_shift=True)
    result = ref.fit(data, plan=PLAN, telemetry=False)
    assert "instrument.zero_shift" not in result.stages[0].freed
    assert "instrument.zero_shift" in result.stages[1].freed


def test_a_turn_off_does_not_fix_a_row_set_to_refine(data):
    """Clause 4: the stage keeps it free and records it."""
    plan = rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.*.scale", "instrument.background.*",
                         "instrument.zero_shift"]),
        rx.Stage("two", ["phases.*.cell.*"], turn_off=["instrument.*"]),
    ])
    ref = _ref(zero_shift=True)
    result = ref.fit(data, plan=plan, telemetry=False)
    two = result.stages[1]
    assert two.kept_by_setting == ["instrument.zero_shift"]
    assert "instrument.zero_shift" not in two.fixed
    assert any(p.startswith("instrument.background.") for p in two.fixed)
    assert result.parameter("instrument.zero_shift") is not None
    # the plan's own rows are fixed as before; a stage with no turn_off keeps
    # nothing
    assert result.stages[0].kept_by_setting == []


def test_a_wavelength_set_to_refine_beside_a_refined_cell_is_refused_before_stage_one(data):
    """Clause 9: today this raised at the solve, after earlier stages ran."""
    ref = _ref()
    ref.instrument.source.lines[0].wavelength.vary = True
    with pytest.raises(ValueError, match="cannot both be free") as info:
        ref.fit(data, plan="mccusker_default", telemetry=False)
    assert "instrument.source.lines.0.wavelength" in str(info.value)
    assert ref._head_id is None


def test_a_wavelength_set_to_refine_with_the_cell_fixed_is_honoured(data):
    structure, ins = perturbed_models()
    for n in "abc":
        getattr(structure.phases[0].cell, n).vary = False
    ins.source.lines[0].wavelength.vary = True
    ref = rx.Refinement(structure, ins, history=False)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("two", ["phases.*.cell.*", "instrument.source.lines.*.wavelength"]),
    ])
    result = ref.fit(data, plan=plan, telemetry=False)
    assert result.stages[1].freed == ["instrument.source.lines.0.wavelength"]
    assert "phases.0.cell.a" in result.stages[1].blocked_by_hold


@pytest.mark.parametrize("verb_first", [False, True])
def test_run_stage_honours_a_row_set_to_refine(data, verb_first):
    """A model's ``vary=True`` is free in ``run_stage`` whether or not another
    verb ran first (A10's case)."""
    ref = _ref(zero_shift=True)
    if verb_first:
        ref.set_vary("instrument.background.*")
    result = ref.run_stage(data, rx.Stage("only", ["phases.*.scale"]),
                           telemetry=False)
    paths = {p.path for p in result.parameters}
    assert "instrument.zero_shift" in paths
    assert ("instrument.background.c0" in paths) is verb_first


def test_set_vary_on_a_fixed_row_names_the_setting():
    ref = _ref(zero_shift=False)
    with pytest.raises(ValueError, match="refine setting"):
        ref.set_vary("instrument.zero_shift", True)


def test_a_package_hold_releases_a_row_set_to_refine_again(data):
    """Clause 9: the absent-phase hold takes the row for one stage; the next
    stage lifts it, and its own ``turn_off`` cannot fix it."""
    structure, ins = _absent_phase_inputs()
    structure.phases[1].cell.a.vary = True
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("cell", ["phases.*.cell.*"]),
        rx.Stage("zero", ["instrument.zero_shift"], turn_off=["phases.*.cell.*"]),
    ])
    ref = rx.Refinement(structure, ins, history=False)
    result = ref.fit(data, plan=plan, telemetry=False)
    cell, zero = result.stages[1], result.stages[2]
    assert "phases.1.cell.a" in cell.held
    # lifted at the start of the next stage, so its turn_off met it free,
    # left it free, and the support hold took it again
    assert zero.kept_by_setting == ["phases.1.cell.a"]
    assert "phases.1.cell.a" in zero.held
    assert "phases.0.cell.a" in zero.fixed
    rows = {r.path: r for r in ref.parameters()}
    assert rows["phases.1.cell.a"].vary
    assert not rows["phases.0.cell.a"].vary


def test_a_row_set_to_refine_that_the_mode_fixes_is_recorded(data):
    """Le Bail fixes every atom row whatever the setting; the stage says so."""
    structure, ins = perturbed_models()
    structure.phases[0].atoms[0].biso.vary = True
    ref = rx.Refinement(structure, ins, history=False)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.*.scale", "instrument.background.*",
                         "phases.*.atoms.*.biso"])])
    result = ref.run_stage(data, plan.stages[0], mode="lebail", telemetry=False)
    assert result.stages[-1].fixed_by_mode == ["phases.0.atoms.0.biso"]
    assert "phases.0.atoms.0.biso" not in {p.path for p in result.parameters}


def test_the_warm_refit_gate_counts_a_row_set_to_refine():
    ref = _ref(zero_shift=True)
    frees = ref._plan_frees(rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.*.scale"]),
        rx.Stage("two", ["instrument.zero_shift"], turn_off=["instrument.*"])]))
    assert "instrument.zero_shift" in frees
