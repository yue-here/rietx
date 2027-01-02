"""A series started from a single fit keeps what the fit was told (WP-2430).

A tie and a named variable live on the ``Refinement`` and in neither model, so
a series built from the project's structure and instrument dropped them: a CuO
scale tied to 0.1 of the CuCr2O4 scale came back at 0.16 to 0.17 of it, with
no word.  The patterns are the first two of ``seqrefine_cucr2o4``.
"""
import shutil
import time
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.gui.session import GuiSession
from rietx.refine import replay
from rietx.schemas.instrument import HumpComponent
from rietx.sequential import SequentialRefinement, _constraints_of
from rietx.strategy.staged import PLAN_PRESETS
from rietx.viz.plots import plot_result
from tests.test_sequential import _B_START, B_DOF, B_X, _coordinate_plan, _start_models
from tests.test_sequential import thermal_patterns as thermal_patterns  # a fixture
from tests.test_site_multiplicity_kept import ALL, _refined_split_pair, _rwp
from tests.test_site_multiplicity_kept import truth as truth  # a fixture

#: one worker, since the project is one fit shared
pytestmark = pytest.mark.xdist_group("gui-series-told")

DATA = Path(__file__).parent / "data" / "seqrefine_cucr2o4"
OUT = Path(__file__).parent / "output"
SCALES = ("phases.0.scale", "phases.1.scale")
#: scales, background, cells, and the variable a displacement follows
PLAN = {"stages": [
    {"name": "scale", "turn_on": ["phases.*.scale", "instrument.background.*"]},
    {"name": "cell", "turn_on": ["phases.*.cell.*", "vars.*"]}]}


def told_session(root) -> GuiSession:
    """A session on a project whose fit was told four things: a tied scale, a displacement
    that follows a variable, a variable held at a value, and a fixed cell edge."""
    structure = rx.Structure(phases=[
        structure_from_cif(DATA / f"{name}.cif", phase_name=name).phases[0]
        for name in ("CuCr2O4", "CuO")])
    first = shutil.copy(DATA / "OH_00.fxye", root)
    project = rx.Project.create(
        root / "oh.rex", pattern=first, structure=structure,
        instrument=rx.read_gsas_prm(DATA / "OH_00.prm", diagnostics=[]),
        two_theta_limits=(4.0, 14.0))
    ref = project.refinement
    ref.add_variable("b_cu", 0.4, min=0.0, max=5.0)
    ref.tie("phases.0.atoms.Cu.biso", "vars.b_cu")
    ref.add_variable("b_o", 0.7, min=0.0, max=5.0)
    ref.set_vary("vars.b_o", False)
    ref.tie("phases.0.atoms.O.biso", "vars.b_o")
    ref.tie(SCALES[1], SCALES[0], scale=0.1)
    ref.set_vary("phases.0.cell.c", False)
    session = GuiSession(project, state_dir=root / "state")
    session.plan_put({"plan": PLAN})
    staged = [session.upload("pattern", data=(DATA / f"OH_{k}.fxye").read_bytes(),
                             filename=f"OH_{k}.fxye") for k in ("00", "04")]
    session.series_put({"patterns": [{"upload": u["upload"]} for u in staged]})
    _run(session, "fit")
    return session


@pytest.fixture(scope="module")
def told(tmp_path_factory):
    session = told_session(tmp_path_factory.mktemp("series-told"))
    try:
        yield session
    finally:
        session.close()


def _run(session, kind):
    session.run({"kind": kind})
    end = time.monotonic() + 300
    while session.run_state()["state"] != "idle":
        assert time.monotonic() < end, "the run did not end"
        time.sleep(0.02)
    run = session.run_state()["run"]
    assert run["status"] in ("converged", "completed"), run


def _as_told(parameters, c, *, tied=0.1):
    """The four statements, read off one pattern's answer."""
    value = {p.path: p.value for p in parameters}
    assert value[SCALES[1]] / value[SCALES[0]] == pytest.approx(tied, rel=1e-12)
    assert value["phases.0.atoms.Cu.biso"] == value["vars.b_cu"] != 0.4
    # a fixed value is no measurement, so it and its follower are no rows
    assert not {"vars.b_o", "phases.0.atoms.O.biso", "phases.0.cell.c"} & set(value)


@pytest.mark.parametrize("seeded", [False, True], ids=["from-the-project", "from-a-first-fit"])
def test_what_a_single_fit_was_told_holds_in_its_series(told, seeded):
    session = told
    ref = session.project.refinement
    c = ref.structure.phases[0].cell.c.value
    session._series_first = None
    if seeded:
        _run(session, "series_first")
        first = session._series_first
        _as_told(first["result"].parameters, c)
        assert first["refinement"].structure.phases[0].cell.c.value == c
    _run(session, "series")
    run = session._series_run
    assert run["first_fit"] is seeded and len(run["result"].entries) == 2
    runner = run["runner"]
    for k, (entry, models) in enumerate(zip(run["result"].entries,
                                            runner.fitted_structures.values(), strict=True)):
        _as_told(entry.parameters, c)
        assert models.phases[0].cell.c.value == c
        assert models.phases[0].atoms[2].biso.value == 0.7
        OUT.mkdir(exist_ok=True)
        name = f"gui_series_told_{'seeded' if seeded else 'plain'}_p{k}"
        plot_result(runner.results_[k], path=str(OUT / f"{name}.png"))
        plot_result(runner.results_[k], path=str(OUT / f"{name}_zoom.png"),
                    two_theta_limits=(8.0, 11.0))
    # the project's own registers are not the series'
    assert set(ref._ties) == {"phases.0.atoms.Cu.biso", "phases.0.atoms.O.biso", SCALES[1]}


def _rows(session):
    return {g["glob"]: g for g in session.series()["refined"]}


def test_the_list_is_what_the_run_frees(told):
    """A fixed value has no row to tick, and a tied one says what it follows."""
    rows = _rows(told)
    assert rows["phases.0.cell.*"]["members"] == ["a", "b"]     # c is fixed
    tied = rows[SCALES[1]]
    assert tied["members"] == [] and tied["held"] is False
    assert tied["follows"] == [{"member": "scale", "rule": "0.1 × CuCr2O4 scale",
                                "sources": ["CuCr2O4 scale"]}]
    # a follower of a fixed variable moves on no pattern, so it is not listed
    assert [f["member"] for f in rows["phases.0.atoms.*"]["follows"]] == ["Cu biso"]
    assert rows["vars.*"]["members"] == ["b_cu"]


@pytest.mark.parametrize("preset", sorted(PLAN_PRESETS))
def test_every_freed_parameter_is_in_one_row(told, preset):
    was = told.project.doc.plan
    told.plan_put({"preset": preset})
    try:
        freed = [p for s in told.plan_resolve()["stages"] for p in s["frees"]]
        rows = told.series()["refined"]
        assert sum(len(g["members"]) for g in rows) == len(set(freed)) > 0
        assert len({g["glob"] for g in rows}) == len(rows)
    finally:
        told.plan_put({"plan": was.model_dump(mode="json")})


def test_an_unticked_group_since_tied_does_not_stop_the_run(told):
    """The run would refuse a fixed setting on a tied path, on every pattern."""
    told._series_first = None
    told.series_put({"held": [SCALES[1], "phases.1.cell.*"]})
    try:
        setup = told.series()
        assert setup["held_unmatched"] == [SCALES[1]]
        assert _rows(told)["phases.1.cell.*"]["held"] is True
        _run(told, "series")
        a = told.project.refinement.structure.phases[1].cell.a.value
        runner = told._series_run["runner"]
        assert [s.phases[1].cell.a.value for s in runner.fitted_structures.values()] == [a, a]
    finally:
        told.series_put({"held": []})


def test_the_page_is_told_what_a_series_starts_from(told):
    ref = told.project.refinement
    start = told.series()["starts_from"]
    assert start.pop("rwp") == pytest.approx(ref.result_.statistics.rwp, rel=1e-4)
    assert start.pop("fixed") >= 1
    assert start == {"pattern": "OH_00", "changed": False, "ties": 3, "variables": 2}
    head = ref._head_id
    ref.set_vary("phases.0.cell.a", None)       # a setting moves no value
    assert told.series()["starts_from"]["changed"] is False
    ref.set_values({"phases.0.cell.a": 6.0})
    assert told.series()["starts_from"]["changed"] is True
    ref.checkout(head)


def test_rows_with_one_help_title_are_told_apart(told):
    """Two background peaks free the same three families, a row each.
    After the tests that read the fit, since the edit drops the held result."""
    ref, was = told.project.refinement, told.project.doc.plan
    head = ref._head_id
    instrument = ref.instrument.model_copy(deep=True)
    instrument.extra_components = [
        HumpComponent(position=rx.Parameter(value=at), height=rx.Parameter(value=5.0, min=0.0),
                      fwhm=rx.Parameter(value=2.0, min=0.1)) for at in (6.0, 9.0)]
    ref.edit(instrument=instrument)
    told.plan_put({"preset": "mccusker_structural"})
    try:
        rows = told.series()["refined"]
        assert len({g["label"] for g in rows}) == len(rows)
        height = "instrument.extra_components.1.height"
        assert _rows(told)[height]["label"] == f"Background-peak height ({height})"
    finally:
        ref.checkout(head)
        told.plan_put({"plan": was.model_dump(mode="json")})


def test_an_untold_fit_adds_no_hook():
    """The series call is then the one it always was."""
    assert _constraints_of(rx.Refinement(*_start_models(), history=False)) is None


def test_the_hook_holds_its_own_copy():
    ref = rx.Refinement(*_start_models(), history=False)
    ref.add_variable("b", 0.4)
    ref.tie("phases.0.atoms.B.biso", "vars.b")
    hook = _constraints_of(ref)
    ref.set_values({"vars.b": 2.0})
    ref.untie("phases.0.atoms.B.biso")
    member = rx.Refinement(*_start_models(), history=False)
    hook(0, member)
    assert member._variables["b"].value == 0.4
    assert member.structure.phases[0].atoms[1].biso.value == 0.4
    assert member._variables["b"] is not ref._variables["b"]


def test_a_displacement_that_follows_a_variable_is_not_added_twice(thermal_patterns):
    """The fitted coordinate already holds the variable's displacement, on
    the first pattern (from the project's fit) and on the second (warm)."""
    structure, instrument = _start_models()
    structure.phases[0].atoms[1].x.value = _B_START
    ref = rx.Refinement(structure, instrument, history=False)
    ref.add_variable("dx", 0.0, min=-0.05, max=0.05)
    ref.tie(B_DOF, "vars.dx")
    ref.fit(thermal_patterns[0], plan=_coordinate_plan("vars.*"), telemetry=False)
    at = ref.structure.phases[0].atoms[1].x.value
    assert ref._variables["dx"].value == pytest.approx(at - _B_START) and at - _B_START > 5e-3

    hook, started = _constraints_of(ref), []

    def spy(index, member):
        hook(index, member)
        inner = member.fit

        def fit(*args, **kwargs):
            started.append(member.structure.phases[0].atoms[1].x.value)
            return inner(*args, **kwargs)
        member.fit = fit

    series = SequentialRefinement(ref.structure, ref.instrument).fit(
        thermal_patterns[:2], plan=_coordinate_plan("vars.*"), constrain=spy,
        telemetry=False)
    fitted = {p.path: p.value for p in series[0].parameters}
    assert started == pytest.approx([at, fitted[B_X]], abs=1e-12)


def test_a_collapsed_split_pair_keeps_its_atoms_in_the_series(truth):
    """The pair stands on its mirror after the single fit, and a series that
    counted it afresh would halve the oxygen (WP-2418)."""
    ref, res = _refined_split_pair(truth)
    models = ref.structure, ref.instrument
    plan = rx.RefinementPlan([ALL])
    runner = SequentialRefinement(*models, history=True)
    series = runner.fit([truth] * 2, plan=plan, constrain=_constraints_of(ref),
                        telemetry=False)
    for entry, tree in zip(series.entries, runner.trees_, strict=True):
        assert _rwp(entry) == pytest.approx(_rwp(res), abs=1e-3)
        # and each pattern's own log draws the count its fit used
        assert _rwp(replay(tree, entry.node_id, truth)) == pytest.approx(
            _rwp(entry), rel=1e-6)
    halved = SequentialRefinement(*models).fit([truth] * 2, plan=plan, telemetry=False)
    assert _rwp(halved.entries[0]) > 0.05


def test_the_declared_wavelength_is_the_projects():
    """``WAVELENGTH_CALIBRATION`` measures from the wavelength first stated,
    and a series starts from the refined one."""
    ref = rx.Refinement(*_start_models(), history=False)
    stated = list(ref._declared_wavelengths)
    ref.instrument.source.lines[0].wavelength.value *= 1.0001
    member = rx.Refinement(ref.structure, ref.instrument, history=False)
    assert member._declared_wavelengths != stated
    _constraints_of(ref)(0, member)
    assert member._declared_wavelengths == stated
    assert np.isclose(member.instrument.source.lines[0].wavelength.value,
                      stated[0] * 1.0001)
