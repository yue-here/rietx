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

import math
from pathlib import Path

import pytest

import rietx as rx
from rietx.params.vector import ParameterTable
from rietx.refine import replay
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Instrument
from rietx.schemas.structure import AnisoU, Atom, Cell, Phase, Structure
from tests.test_absent_phase import _absent_phase_inputs
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("refine-setting")

OUT = Path(__file__).parent / "output"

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
    dof = "phases.0.atoms.O.dof.0"
    assert table.setting(dof) is expected
    entry = table.entries[table._paths[dof]]
    assert entry.vary is (expected is True)
    assert entry.held is (expected is False)


def test_each_dof_reads_only_the_coordinates_it_moves():
    """Fixing x fixes the DOF moving x and leaves the others alone."""
    table = ParameterTable(_general_site(x=False, y=True, z=None),
                           Instrument.debye_scherrer(wavelength=1.5406))
    assert [table.setting(f"phases.0.atoms.O.dof.{k}") for k in range(3)] == [
        False, True, None]
    dofs = {f"phases.0.atoms.O.dof.{k}" for k in range(3)}
    assert dofs & set(table.paths_with_setting(True)) == {"phases.0.atoms.O.dof.1"}
    assert dofs & set(table.paths_with_setting(False)) == {"phases.0.atoms.O.dof.0"}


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
    said = str(info.value)
    # the fault, then the fix: a status bar shows the start of it
    assert said.startswith("instrument.source.lines.0.wavelength and phases.0.cell.a cannot both be "
                           "free. Fix the cell of a standard in the pattern (")
    assert said.index("or fix λ.") < said.index("No phase in the pattern")
    assert said.index("No phase in the pattern") < said.index("is set to refine (vary=True)")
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
    assert result.stages[-1].fixed_by_mode == ["phases.0.atoms.La.biso"]
    assert "phases.0.atoms.La.biso" not in {p.path for p in result.parameters}


_STRUCTURE = ["phases.*.scale", "phases.*.atoms.*.biso"]
_PROFILE = ["instrument.background.*", "phases.*.cell.*"]


def _is_structural(path):
    return path.endswith((".scale", ".biso"))


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_row_an_earlier_stage_left_free_is_not_counted_under_a_mode_that_fixes_it(
        data, mode):
    """WP-2062: a Rietveld stage's scale and Biso stayed columns of a Le Bail or
    Pawley stage after it.  They moved nothing, had no esd and were counted, so
    chi2_red and every esd read high."""
    ref = rx.Refinement(*perturbed_models())
    ref.run_stage(data, rx.Stage("one", [*_STRUCTURE, *_PROFILE]), telemetry=False)
    was_free = {r.path for r in ref.parameters() if r.free}
    # the same stage from the same values, with nothing left free before it
    fresh = rx.Refinement(ref.structure.model_copy(deep=True),
                          ref.instrument.model_copy(deep=True), history=False)
    alone = fresh.run_stage(data, rx.Stage("two", _PROFILE), mode=mode, telemetry=False)

    # naming one of them asks for nothing more: it was free, and it stays so
    after = ref.run_stage(data, rx.Stage("two", ["phases.*.scale", *_PROFILE]),
                          mode=mode, telemetry=False)
    assert after.statistics.n_free_parameters == alone.statistics.n_free_parameters
    assert after.statistics.chi2 == pytest.approx(alone.statistics.chi2, rel=1e-9)
    assert not [p.path for p in after.parameters if _is_structural(p.path)]
    for row in alone.parameters:
        assert after.parameter(row.path).stderr == pytest.approx(row.stderr, rel=1e-6)
    after.plot(OUT / f"refine_setting_after_rietveld_{mode}.png")

    # the settings and the working free set are the caller's, and stand
    rows = {r.path: r for r in ref.parameters()}
    assert {p for p, r in rows.items() if r.free} == was_free
    assert all(rows[p].mode_fixed and rows[p].vary is None
               for p in was_free if _is_structural(p))
    # the step drawn again is the fit's
    ref.checkout(after.node_id)
    ref.report()
    assert ref.result_ is not after
    assert ref.result_.statistics.n_free_parameters == after.statistics.n_free_parameters
    assert ref.result_.statistics.chi2 == pytest.approx(after.statistics.chi2, rel=1e-9)
    back = ref.run_stage(data, rx.Stage("three", ["instrument.zero_shift"]),
                         mode="rietveld", telemetry=False)
    assert {p.path for p in back.parameters if p.vary} == {
        *was_free, "instrument.zero_shift"}


@pytest.mark.parametrize("schema", ["0.63", "0.64"])
def test_a_step_from_before_the_mode_fixed_every_row_is_drawn_as_its_fit_was(
        data, schema):
    """A release up to 1.14 counted the structural rows (0.63), and so did a
    development version (0.64), whose own count of parameters says so."""
    ref = rx.Refinement(*perturbed_models())
    ref.run_stage(data, rx.Stage("one", [*_STRUCTURE, *_PROFILE]), telemetry=False)
    after = ref.run_stage(data, rx.Stage("two", _PROFILE), mode="lebail", telemetry=False)
    node = ref.history[after.node_id]
    counted = after.statistics.n_free_parameters + 3     # the scale and two Biso
    node.schema_version = schema
    node.metrics.statistics.n_free_parameters = counted
    drawn = replay(ref.history, node.id, data)
    assert drawn.statistics.n_free_parameters == counted


def test_the_warm_refit_gate_counts_a_row_set_to_refine():
    ref = _ref(zero_shift=True)
    frees = ref._plan_frees(rx.RefinementPlan(stages=[
        rx.Stage("one", ["phases.*.scale"]),
        rx.Stage("two", ["instrument.zero_shift"], turn_off=["instrument.*"])]))
    assert "instrument.zero_shift" in frees


# ------------------------------------------------- the verb (task A8, clause 5)
ZERO = "instrument.zero_shift"


def test_set_vary_writes_each_setting_on_the_model_and_the_last_call_wins():
    ref = _ref()
    assert ref.instrument.zero_shift.vary is None
    assert ref.set_vary(ZERO, True) == [ZERO]
    assert ref.instrument.zero_shift.vary is True
    assert ZERO in ref.set_vary("instrument.*", False)
    assert ref.set_vary("instrument.*", False) == [], "already as asked"
    assert ref.instrument.zero_shift.vary is False
    # a later literal replaces an earlier pattern, with no warning (D6 call 1)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert ref.set_vary(ZERO, None) == [ZERO]
    assert ref.instrument.zero_shift.vary is None
    with pytest.raises(ValueError, match=r"vary=True .*False .*None"):
        ref.set_vary(ZERO, 1)


def test_a_dof_writes_through_to_the_coordinates_it_moves_one_dof_at_a_time():
    """§ Rows that have no ``Parameter``: fixing one DOF does not fix the site."""
    ref = rx.Refinement(_general_site(), Instrument.debye_scherrer(wavelength=1.5406),
                        history=False)
    assert ref.set_vary("phases.0.atoms.O.dof.1", False) == ["phases.0.atoms.O.dof.1"]
    atom = ref.structure.phases[0].atoms[0]
    assert (atom.x.vary, atom.y.vary, atom.z.vary) == (None, False, None)
    # an (x, x, x) site: its one DOF moves all three coordinates
    diag = rx.Refinement(_body_diagonal(), Instrument.debye_scherrer(wavelength=1.5406),
                         history=False)
    diag.set_vary("phases.0.atoms.O.dof.0", True)
    atom = diag.structure.phases[0].atoms[0]
    assert (atom.x.vary, atom.y.vary, atom.z.vary) == (True, True, True)


def test_two_dofs_sharing_a_source_are_both_returned():
    """P -3's Stephens basis has one S_HKL moved by two DOFs (monomial 4), so a
    setting written through one DOF changes the other's too, and the return
    value names both (§ Rows that have no ``Parameter``)."""
    from rietx.crystallography.stephens import S_NAMES, strain_basis
    from rietx.crystallography.symmetry import resolve_group, rotation_matrices
    from rietx.schemas.structure import StephensStrain

    basis = strain_basis(rotation_matrices(resolve_group("P -3", None)))
    sharing = [k for k in range(len(basis)) if basis[k][4] != 0]
    assert len(sharing) == 2
    cell = Cell(a=Parameter(value=5.0), b=Parameter(value=5.0), c=Parameter(value=7.0),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=120.0))
    phase = Phase(name="trig", space_group="P -3", cell=cell,
                  atoms=[Atom(label="O", species="O", x=Parameter(value=0.0),
                              y=Parameter(value=0.0), z=Parameter(value=0.0))],
                  microstrain=StephensStrain.isotropic(1000.0, cell))
    ref = rx.Refinement(Structure(phases=[phase]),
                        Instrument.debye_scherrer(wavelength=1.5406), history=False)
    first = f"phases.0.microstrain.dof.{sharing[0]}"
    second = f"phases.0.microstrain.dof.{sharing[1]}"
    hits = ref.set_vary(first, False)
    assert first in hits and second in hits
    assert getattr(ref.structure.phases[0].microstrain, S_NAMES[4]).vary is False


def test_a_coordinate_takes_a_setting_and_a_symmetry_tie_does_not():
    """x, y, z are tied to their DOFs by the package's reparameterisation, so
    they take a setting by name; a cubic ``b`` follows ``a`` by symmetry and
    takes none (measured 2026-12-07: ``set_vary(x, True)`` returned ``[]``)."""
    ref = rx.Refinement(_general_site(), Instrument.debye_scherrer(wavelength=1.5406),
                        history=False)
    hits = ref.set_vary("phases.0.atoms.O.x", True)
    assert hits == ["phases.0.atoms.O.x", "phases.0.atoms.O.dof.0"]
    assert ref.structure.phases[0].atoms[0].x.vary is True
    cubic = rx.Refinement(_body_diagonal(), Instrument.debye_scherrer(wavelength=1.5406),
                          history=False)
    with pytest.warns(UserWarning, match="follows phases.0.cell.a"):
        assert cubic.set_vary("phases.0.cell.b", True) == []
    assert cubic.structure.phases[0].cell.b.vary is None


def test_hold_and_unhold_are_set_vary_false_and_none():
    """D6 call 2: thin callers, kept until part B retires them."""
    held, fixed = _ref(), _ref()
    assert held.hold(ZERO) == fixed.set_vary(ZERO, False) == [ZERO]
    assert held.instrument.zero_shift.vary is fixed.instrument.zero_shift.vary is False
    assert held.unhold(ZERO) == fixed.set_vary(ZERO, None) == [ZERO]
    assert held.instrument.zero_shift.vary is fixed.instrument.zero_shift.vary is None
    # unhold matches fixed rows only, so a sweep leaves a row set True alone
    held.set_vary("phases.0.scale", True)
    held.unhold("phases.*")
    assert held.structure.phases[0].scale.vary is True


def test_unhold_still_withdraws_a_floating_origin():
    from tests.test_floating_origin import _zno

    ref = rx.Refinement(Structure(phases=[_zno()]),
                        rx.Instrument.bragg_brentano(radiation="CuKa"), history=False)
    ref.hold_floating_origin()
    assert ref.structure.phases[0].floating_origin == "hold"
    with pytest.raises(ValueError, match="floating origin"):
        ref.set_vary("phases.0.atoms.Zn.dof.0", True)
    assert ref.unhold("phases.0.atoms.Zn.dof.0") == ["phases.0.atoms.Zn.dof.0"]
    assert ref.structure.phases[0].floating_origin is None


def test_hold_still_refuses_a_row_a_rigid_body_places_and_the_body_takes_a_setting():
    from tests.test_rigid_body import INS, Q_TRUE, body_structure

    ref = rx.Refinement(body_structure(Q_TRUE), INS, history=False)
    with pytest.raises(ValueError, match="placed by rigid body"):
        ref.hold("phases.0.atoms.*.x")
    # the rotation rows share the body's plain field (§ Rows that have no
    # ``Parameter``), so a setting on one direction alone is refused before
    # any work (Rule 4), naming the glob for the whole rotation
    with pytest.raises(ValueError, match=r"rigid_bodies\.0\.rotation\.\*"):
        ref.set_vary("phases.0.rigid_bodies.0.rotation.0", False)
    with pytest.raises(ValueError, match="one refine setting"):
        ref.hold("phases.0.rigid_bodies.0.rotation.1")
    assert ref.structure.phases[0].rigid_bodies[0].rotation_vary is None
    hits = ref.set_vary("phases.0.rigid_bodies.0.rotation.*", False)
    assert len(hits) == 3 and all(".rotation." in p for p in hits)
    assert ref.structure.phases[0].rigid_bodies[0].rotation_vary is False


def test_the_plan_keeps_its_free_set_when_a_row_returns_to_it(data):
    """Clause 8: between fits the free state is the plan's.  ``None`` leaves a
    row as the last stage left it; ``False`` fixes it now; a row only the
    setting freed is not the plan's, so ``None`` leaves it fixed."""
    ref = _ref()
    ref.run_stage(data, rx.Stage("one", ["phases.*.scale"], max_iter=3), telemetry=False)
    rows = {r.path: r for r in ref.parameters()}
    assert rows["phases.0.scale"].free and rows["phases.0.scale"].vary is None
    ref.set_vary("phases.0.scale", None)
    assert {r.path: r for r in ref.parameters()}["phases.0.scale"].free
    ref.set_vary(ZERO, True)
    assert {r.path: r for r in ref.parameters()}[ZERO].free
    ref.set_vary(ZERO, None)
    assert not {r.path: r for r in ref.parameters()}[ZERO].free
    ref.set_vary("phases.0.scale", False)
    ref.set_vary("phases.0.scale", None)
    assert not {r.path: r for r in ref.parameters()}["phases.0.scale"].free


def test_a_row_carries_its_setting_and_whether_it_is_free():
    """D4(a), ruled: ``ParameterRow.vary`` is the setting, ``free`` the state."""
    ref = _ref(zero_shift=True)
    ref.set_vary("phases.0.scale", False)
    rows = {r.path: r for r in ref.parameters()}
    assert (rows[ZERO].vary, rows[ZERO].free) == (True, True)
    assert (rows["phases.0.scale"].vary, rows["phases.0.scale"].free) == (False, False)
    assert "refine setting" in rows["phases.0.scale"].held_because
    lor = rows["phases.0.lor_size"]
    assert (lor.vary, lor.free, lor.held_because) == (None, False, "")


def test_a_checkout_restores_the_settings(data):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref._ensure_history(data)
    ref.set_vary(ZERO, False)
    fixed = ref.history.head
    ref.set_vary(ZERO, True)
    ref.checkout(fixed)
    assert ref.instrument.zero_shift.vary is False
    assert {r.path: r for r in ref.parameters()}[ZERO].held


def test_an_old_history_hold_reads_as_a_fixed_setting(data, tmp_path):
    """D3: a state written before the setting kept its holds in a register;
    a checkout writes each as ``False`` on the restored models."""
    import json

    log = tmp_path / "old.jsonl"
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=log)
    ref._ensure_history(data)
    ref.set_values({"instrument.profile.w": 0.02})
    lines = log.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[-1])
    record["node"]["state"]["holds"] = [ZERO]
    record["node"]["state"]["instrument"]["zero_shift"]["vary"] = None
    lines[-1] = json.dumps(record)
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reopened = rx.Refinement.from_node(rx.RefinementTree.load(log), "head")
    assert reopened.instrument.zero_shift.vary is False
    row = {r.path: r for r in reopened.parameters()}[ZERO]
    assert row.held and row.vary is False


# ------------------------------------------------- package trials (task A9)
def test_a_trial_pin_holds_its_row_alone_and_outranks_a_setting():
    """A trial pins one row through the table, never through the setting the
    models carry: the setting a modulus shares with its angles, or one turn
    direction with the other two, would fix the siblings too.  The caller's
    tree carries no pin, and a tree built from the trial starts with none."""
    _, ins = perturbed_models()
    ref = rx.Refinement(_general_site(True, True, True), ins, history=False)
    dofs = [f"phases.0.atoms.O.dof.{k}" for k in range(3)]
    trial = ref._trial(record=False)
    trial._pin([dofs[0]])
    free = set(trial._working_table().free_paths)
    assert dofs[0] not in free and {dofs[1], dofs[2]} <= free
    # the setting is untouched on both models, and the caller has every DOF
    assert trial.structure.phases[0].atoms[0].x.vary is True
    assert set(dofs) <= set(ref._working_table().free_paths)
    assert ref._pins == () and trial._trial(record=False)._pins == ()


def test_a_trial_refuses_to_move_a_row_the_caller_fixed(data):
    """A trial honours the settings it copies, so one asked to scan, free or
    swap a row the caller fixed refuses before any refit, naming
    ``set_vary``; the caller's tree is as it was."""
    from rietx.report import compare_rivals, predict_then_verify

    ref = _ref()
    ref.fit(data, plan=PLAN, telemetry=False)
    ref.set_vary(ZERO, False)
    before = (ref.instrument.model_copy(deep=True), list(ref._free_paths))
    refused = r"fixed by its refine setting \(vary=False\).*set_vary\('instrument.zero_shift', None\)"
    with pytest.raises(ValueError, match=refused):
        ref.profile_interval(data, ZERO, max_refits=1)
    with pytest.raises(ValueError, match=refused):
        compare_rivals(ref, data, (ZERO, "instrument.geometry.sample_displacement"))
    with pytest.raises(ValueError, match=refused):
        predict_then_verify(ref, data, rx.SuggestedAction(
            kind="refine_zero_shift", rationale="test",
            parameter_paths=[ZERO]))
    assert (ref.instrument, ref._free_paths) == before


def test_a_verify_trial_names_a_glob_whose_every_match_the_caller_fixed(data):
    """The glob freed nothing and the outcome read as a trial that gained
    nothing (``+0.00%; rejected``).  A glob with a row left to free stays
    silent about the fixed one, as a plan's glob does."""
    from rietx.report import predict_then_verify

    ref = _ref()
    ref.fit(data, plan=PLAN, telemetry=False)
    biso, cell = "phases.*.atoms.*.biso", "phases.*.cell.*"

    def reason(*globs):
        return predict_then_verify(ref, data, rx.SuggestedAction(
            kind="refine_biso", rationale="test",
            parameter_paths=list(globs)))

    ref.set_vary("phases.0.atoms.La.biso", False)
    assert biso not in reason(biso).reason
    ref.set_vary(biso, False)
    out = reason(biso)
    assert (out.accepted, out.observed_delta_chi2, out.comparison) == (False, 0.0, None)
    assert out.reason.startswith(f"nothing was freed, so no trial ran: {biso}: every match "
                                 "is held (fixed by its refine setting (vary=False)")
    out = reason(cell, biso)
    assert out.reason.startswith("χ² ") and f"; {biso}: every match is held" in out.reason
    out = reason("phases.*.preferred_orientation.r")
    assert "no parameter in this model matches it" in out.reason


def test_suggest_offers_no_row_the_caller_fixed(data):
    """``suggest`` asks what to free next, so a row the caller fixed is no
    candidate: its probe would skip the held row and score it unfreed."""
    ref = _ref()
    ref.fit(data, plan=rx.RefinementPlan(stages=[PLAN.stages[0]]), telemetry=False)
    assert ref.suggest(data, include=[ZERO]).n_evaluated == 1
    ref.set_vary(ZERO, False)
    assert ref.suggest(data, include=[ZERO]).n_evaluated == 0


def test_the_exchange_scan_measures_a_row_the_caller_fixed(data):
    """A row fixed with ``False`` and one the plan never frees sit at one value
    in one fit, so the scan reads the same exchange for both.  The hold
    behind ``False`` hid the row from the scan until 2026-12-24."""
    plan = rx.RefinementPlan(stages=[
        PLAN.stages[0], rx.Stage("two", ["phases.*.cell.*"])])
    left, fixed = _ref(), _ref(zero_shift=False)
    rows = [{r.held: r for r in ref.fit(data, plan=plan, telemetry=False)
             .identifiability.exchangeability} for ref in (left, fixed)]
    assert "phases.0.cell.a" in rows[0][ZERO].partners
    assert rows[1] == rows[0]


def test_the_exchange_scan_puts_the_hold_back():
    from rietx.optimize.identifiability import exchangeability_scan
    from tests.test_report_cost import _scan_fixture

    model, table = _scan_fixture()
    table.set_held(["instrument.profile.u"], True)
    free = list(table.free_paths)
    held = {r.held for r in exchangeability_scan(model, table)}
    assert "instrument.profile.u" in held
    assert table.entries[table._paths["instrument.profile.u"]].held
    assert table.free_paths == free


def test_a_verify_trial_without_a_history_leaves_the_caller_where_it_was(data):
    """Without a history the verify stage ran on the caller's own tree and
    left it standing on the trial's answer; it runs on a copy now."""
    from rietx.report import predict_then_verify

    ref = _ref()
    result = ref.fit(data, plan=PLAN, telemetry=False)
    before = (ref.structure.model_copy(deep=True),
              ref.instrument.model_copy(deep=True), list(ref._free_paths))
    out = predict_then_verify(ref, data, rx.SuggestedAction(
        kind="refine_biso", rationale="test",
        parameter_paths=["phases.*.atoms.*.biso"]))
    assert out.observed_delta_chi2 != 0.0
    assert (ref.structure, ref.instrument, ref._free_paths) == before
    assert ref.result_ is result


# ------------------------------ the misuse calls on NAC (task A10, from #2041)
#: NAC on 11-BM over 2-24°, the manual's example and WP-2335's measurement
#: (``docs/wp/2335-measure/measure.py`` on PR #2041's branch), dispersion
#: declared as the default
NAC_DATA = Path(__file__).parent / "data"
CELL_A = "phases.0.cell.a"
NAC_LIMITS = (2.0, 24.0)
#: its own group, so the NAC fits run beside the synthetic ones
nac_group = pytest.mark.xdist_group("refine-setting-nac")


def _nac():
    from rietx.schemas.instrument import BackgroundChebyshev, Dispersion

    structure = rx.Structure.from_cif(str(NAC_DATA / "cod_1000236.cif"))
    structure.phases[0].name = "NAC"
    ins = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    ins.source.dispersion = Dispersion()
    ins.profile.w.value = 2e-5
    ins.profile.x.value = 2e-3
    ins.background = BackgroundChebyshev.with_terms(6)
    return structure, ins


@pytest.fixture(scope="module")
def nac_data():
    return rx.read_pattern(NAC_DATA / "11BM_NAC.fxye")


def _cell_a_where_a_fixed_zero_puts_it(result):
    a = result.parameter(CELL_A)
    # measured 10.251394(20) Å on arm64 macOS (WP-2335, #2041); a quarter-esd
    # window.  A freed zero refines to -0.000242(71)° and moves a 9 esd, to
    # 10.251212(57).
    assert abs(a.value - 10.251394) < 5e-6, a.value
    assert 1.5e-5 < a.stderr < 2.5e-5, a.stderr


@nac_group
def test_set_vary_false_keeps_zero_fixed_through_the_default_plan(nac_data):
    """The misuse call: fix the zero, then ``fit()`` with no plan named.

    Before WP-2341 the default plan's ``zero`` stage freed it again with
    nothing said.  Now the call writes the setting on the model, the plan
    skips the row and says which stage asked for it."""
    ref = rx.Refinement(*_nac())
    assert ref.set_vary(ZERO, False) == [ZERO]
    assert ref.instrument.zero_shift.vary is False
    result = ref.fit(nac_data, two_theta_limits=NAC_LIMITS, telemetry=False,
                     plan="mccusker_default")
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / "wp2341_nac_zero_fixed.png"))
    assert result.status == "converged"
    assert ref.instrument.zero_shift.value == 0.0
    assert not any(ZERO in s.freed for s in result.stages)
    assert {s.name for s in result.stages if ZERO in s.blocked_by_hold} == {"zero"}
    _cell_a_where_a_fixed_zero_puts_it(result)
    row = {r.path: r for r in ref.parameters()}[ZERO]
    assert row.vary is False and not row.free

    # a re-fit on the converged model keeps it too
    again = ref.fit(nac_data, two_theta_limits=NAC_LIMITS, telemetry=False, plan="mccusker_default")
    assert ref.instrument.zero_shift.value == 0.0
    assert not any(ZERO in s.freed for s in again.stages)

    # the setting lives on the model, so a checkout of any node restores it
    ref.checkout(ref.history.root.id)
    assert ref.instrument.zero_shift.vary is False

    # returning the row to the plan frees it at the plan's own stage
    assert ref.set_vary(ZERO, None) == [ZERO]
    freed = ref.fit(nac_data, two_theta_limits=NAC_LIMITS, telemetry=False, plan="mccusker_default")
    assert any(ZERO in s.freed for s in freed.stages)


@nac_group
def test_a_models_own_fixed_flag_holds_through_the_default_plan(nac_data):
    """The model's ``vary=False`` is the same setting the verb writes."""
    structure, ins = _nac()
    ins.zero_shift.vary = False
    ref = rx.Refinement(structure, ins)
    result = ref.fit(nac_data, two_theta_limits=NAC_LIMITS, telemetry=False,
                     plan="mccusker_default")
    assert not any(ZERO in s.freed for s in result.stages)
    assert ref.instrument.zero_shift.value == 0.0
    _cell_a_where_a_fixed_zero_puts_it(result)


@nac_group
def test_a_stage_naming_a_fixed_path_reports_it(nac_data):
    """``run_stage`` meets the setting a plan meets."""
    ref = rx.Refinement(*_nac())
    ref.set_vary(ZERO, False)
    stage = rx.Stage("zero", [ZERO, "phases.0.scale"], max_iter=3)
    result = ref.run_stage(nac_data, stage, two_theta_limits=NAC_LIMITS,
                           telemetry=False)
    assert result.stages[-1].blocked_by_hold == [ZERO]
    assert ref.instrument.zero_shift.value == 0.0


@nac_group
@pytest.mark.parametrize("plan", ["mccusker_default", "magnetic_width", "custom"])
def test_a_row_set_to_refine_that_the_plan_never_frees_is_refused_on_nac(nac_data, plan):
    """D1, ruled 2026-12-07: no join rule; the refusal names the row and the
    fix, before any work.  No preset frees a site occupancy."""
    ref = rx.Refinement(*_nac())
    path = "phases.0.atoms.Ca1.occ"
    assert ref.set_vary(path, True) == [path]
    if plan == "custom":
        plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    with pytest.raises(ValueError) as caught:
        ref.fit(nac_data, plan=plan, two_theta_limits=NAC_LIMITS, telemetry=False)
    message = str(caught.value)
    assert f"set_vary([{path!r}], None)" in message
    assert "freed by no stage of this plan" in message
    assert ref.history is None and ref.result_ is None


@nac_group
def test_a_plan_that_is_no_plan_is_refused_before_any_work(nac_data):
    """#2041's fix.  ``plan=None`` is the flags' own fit since 2026-12-21
    (``tests/test_fit_from_flags.py``), so the wrong type here is a number."""
    ref = rx.Refinement(*_nac())
    with pytest.raises(TypeError, match=r"plan=3 is not a plan.*run_stage"):
        ref.fit(nac_data, plan=3, telemetry=False)
    assert ref.history is None


# ---------------------------------------------- a displacement that changes form
B = "phases.0.atoms.B"


def _switched(ref, to_tensor, *, biso="keep", tensor=None, move=0.0):
    """B's displacement in its other form, by an edit written as a caller writes one."""
    s = ref.structure.model_copy(deep=True)
    atom = s.phases[0].atoms[1]
    if biso != "keep":
        atom.biso.vary = biso
    if to_tensor:
        atom.aniso = AnisoU.isotropic(atom.biso.value / (8 * math.pi**2),
                                      s.phases[0].cell, vary=tensor)
    else:
        atom.aniso = None
    atom.x.value += move
    ref.edit(structure=s)
    return {r.path.removeprefix(B + "."): r.vary for r in ref.parameters()
            if r.path.startswith((B + ".biso", B + ".adp."))}


def test_a_fixed_biso_stays_fixed_as_a_tensor_and_a_plan_does_not_free_it(data):
    """Yue's answer of 2026-12-31 (WP-2435), from his ruling of 2026-12-05: what a person fixed is not freed
    later.  The tensor arrived left to the plan, whose displacement stage then refined it."""
    ref = _ref()
    ref.set_vary(f"{B}.biso", False)
    assert _switched(ref, True) == {"adp.0": False, "adp.1": False, "biso": False}
    before = ref.structure.phases[0].atoms[1].aniso.values()
    ref.set_values({"phases.0.atoms.La.biso": 0.5})
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("all", ["phases.*.scale", "phases.*.atoms.*.biso", "phases.*.atoms.*.adp.*"])]))
    assert ref.structure.phases[0].atoms[1].aniso.values() == pytest.approx(before, abs=1e-15)
    assert f"{B}.adp.0" in result.stages[0].blocked_by_hold
    assert ref.structure.phases[0].atoms[0].biso.value != 0.5            # La's, which nobody fixed, refined


@pytest.mark.parametrize("setting, tensor, after", [(True, None, None), (None, None, None), (False, False, False)])
def test_the_printed_tensor_recipe_keeps_a_fix_and_makes_none(setting, tensor, after):
    """``help.OPT_IN``'s line, run in an edit.  It wrote ``vary = False`` whatever the Biso's setting was,
    so a Biso nobody had fixed came back fixed when the tensor was switched off."""
    from rietx.help import OPT_IN

    ref = _ref()
    ref.set_vary(f"{B}.biso", setting)
    s = ref.structure.model_copy(deep=True)
    phase = s.phases[0]
    recipe = next(row.declaration for row in OPT_IN if "AnisoU" in row.declaration)
    exec(recipe, {"math": math, "AnisoU": AnisoU, "phase": phase, "atom": phase.atoms[1]})
    ref.edit(structure=s)
    assert {r.vary for r in ref.parameters() if r.path.startswith(f"{B}.adp.")} == {tensor}
    _switched(ref, False)
    assert ref.structure.phases[0].atoms[1].biso.vary is after


def test_the_refusal_of_a_tensor_beside_a_refined_biso_asks_for_no_fix():
    atom = _ref().structure.phases[0].atoms[1].model_copy(deep=True)
    atom.biso.vary = True
    with pytest.raises(ValueError, match=r"set biso\.vary=None"):
        atom.aniso = AnisoU.isotropic(0.01, _ref().structure.phases[0].cell)


def test_a_fixed_tensor_stays_fixed_as_a_biso():
    ref = _ref()
    _switched(ref, True)
    ref.set_vary(f"{B}.adp.*", False)
    assert _switched(ref, False) == {"biso": False}
    assert ref.structure.phases[0].atoms[1].biso.vary is False


@pytest.mark.parametrize("tensor, expected", [(True, None), (None, False)])
def test_a_fixed_biso_comes_back_fixed_unless_its_tensor_was_set_to_refine(tensor, expected):
    """Setting the tensor to refine releases the displacement; returning it to the plan says nothing."""
    ref = _ref()
    ref.set_vary(f"{B}.biso", False)
    _switched(ref, True)
    ref.set_vary(f"{B}.adp.*", tensor)
    _switched(ref, False)
    assert ref.structure.phases[0].atoms[1].biso.vary is expected


def test_a_flag_on_a_component_symmetry_holds_at_zero_fixes_no_biso():
    """A tensor written with its zero components at ``vary=False``, which nothing reads."""
    ref = _ref()
    _switched(ref, True)
    s = ref.structure.model_copy(deep=True)
    s.phases[0].atoms[1].aniso.u12.vary = False
    ref.edit(structure=s)
    assert _switched(ref, False)["biso"] is None


@pytest.mark.parametrize("u12", [False, True])
def test_a_flag_on_a_component_symmetry_holds_at_zero_frees_no_fixed_biso(u12):
    """The same flag on the tensor an edit declares says nothing of the components that move."""
    ref = _ref()
    ref.set_vary(f"{B}.biso", False)
    s = ref.structure.model_copy(deep=True)
    atom = s.phases[0].atoms[1]
    atom.aniso = AnisoU.isotropic(0.01, s.phases[0].cell)
    atom.aniso.u12.vary = u12
    ref.edit(structure=s)
    assert {r.vary for r in ref.parameters() if r.path.startswith(f"{B}.adp.")} == {False}


@pytest.mark.parametrize("before, after, expected", [
    ("P m -3 m", "P 1", None),                      # held at zero before: nobody fixed the tensor
    ("P 1", "P m -3 m", False),                     # a component that moved, and was fixed
])
def test_a_tensor_is_read_in_the_group_it_was_in_when_the_edit_changes_the_group(before, after, expected):
    ref = _ref()
    s = ref.structure.model_copy(deep=True)
    s.phases[0].space_group = before
    s.phases[0].atoms[1].aniso = AnisoU.isotropic(0.01, s.phases[0].cell)
    s.phases[0].atoms[1].aniso.u12.vary = False
    ref.edit(structure=s)
    s = ref.structure.model_copy(deep=True)
    s.phases[0].space_group = after
    s.phases[0].atoms[1].aniso = None
    ref.edit(structure=s)
    assert ref.structure.phases[0].atoms[1].biso.vary is expected


@pytest.mark.parametrize("fixed, edit, expected", [
    (False, {}, None),                              # nobody fixed it
    (False, {"biso": False}, None),                 # the edit's own False: a tensor needs a Biso that does not refine
    (True, {"tensor": True}, True),                 # the edit says to refine the tensor
    (True, {"biso": None}, None),                   # the edit released it
])
def test_what_the_edit_says_of_a_new_tensor_wins(fixed, edit, expected):
    ref = _ref()
    if fixed:
        ref.set_vary(f"{B}.biso", False)
    assert _switched(ref, True, **edit)["adp.0"] is expected


@pytest.mark.parametrize("edit, expected", [({"biso": True}, True), ({"move": 0.01}, None)])
def test_a_biso_the_edit_sets_or_another_file_brings_is_read_as_given(edit, expected):
    """An atom that also stands elsewhere is a new file's, whose Biso nobody fixed."""
    ref = _ref()
    _switched(ref, True)
    ref.set_vary(f"{B}.adp.*", False)
    assert _switched(ref, False, **edit)["biso"] is expected


def test_a_fix_goes_with_its_own_atom_when_the_list_is_reordered():
    ref = _ref()
    ref.set_vary(f"{B}.biso", False)
    s = ref.structure.model_copy(deep=True)
    s.phases[0].atoms[0].aniso = AnisoU.isotropic(0.01, s.phases[0].cell)    # nobody fixed La's
    ref.edit(structure=s)
    assert ref.structure.phases[0].atoms[0].aniso.u11.vary is None
    s = ref.structure.model_copy(deep=True)
    s.phases[0].atoms.reverse()
    s.phases[0].atoms[0].aniso = AnisoU.isotropic(0.01, s.phases[0].cell)
    ref.edit(structure=s)
    assert {a.label: a.aniso.u11.vary for a in ref.structure.phases[0].atoms} == {"B": False, "La": None}
