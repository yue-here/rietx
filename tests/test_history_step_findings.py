"""What a result says after a move in the history, against what its fit said (WP-1990).

The reference value of every test is the fit's own result, so these verify.  A
fact the step's state cannot give is ``None``, never an empty answer.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from contextlib import contextmanager

import numpy as np
import pytest

import rietx as rx
from rietx.refine import Refinement, replay
from tests.test_absent_phase import _absent_phase_inputs
from tests.test_pawley import FAP_CIF, _fap_instrument, fap_series
from tests.test_pawley_beside_rietveld import _drawn, _ordered_over_parent
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_step_covariance import STAGES, _plan, _redrawn

pytestmark = pytest.mark.xdist_group("step-findings")

#: What the runners call beside the two shared functions, and why a step drawn
#: again goes without it unless its node carries the finding already.
RUNS_ONLY = {
    "_stage_run_diagnostics": "on the node: the solver's counts and the globs",
    "_plan_diagnostics": "on a fit's last node: what no stage of the plan did",
    "_declined_path_diagnostics": "on the node: a path the stage could not free",
    "_strain_face_diagnostics": "on the node: read off the solve's esds",
    "_covariance_diagnostics": "on the node: read off the solve's covariance",
    "_guard_diagnostics": "on the node: the stage's guard",
    "_cell_runaway_diagnostic": "on the node: the values the solve left",
    "_non_finite_diagnostic": "on the node: why the solve stopped",
    "_held_moment_diagnostics": "on a fit's last node: no stage of the plan frees "
                                "a moment, which the plan alone says (#1075)",
}

#: What only a run can say, and a step stores (``_stage_run_diagnostics``,
#: ``_stage_end_diagnostics``, ``_plan_diagnostics``, ``_declined_path_diagnostics``).
STORED = {"CONSTRAINT_ACTIVE", "CELL_DEGENERATE_PROBE", "HOLD_BLOCKED_PLAN",
          "STAGE_PATH_UNKNOWN", "STAGE_PATH_NOT_FREE", "STAGE_MAX_ITER",
          "LEBAIL_CYCLES_AT_CAP", "STAGE_SLOW_DESCENT", "VARIABLE_NOT_FREED",
          "WAVELENGTH_HELD"}


def _codes(result) -> dict[str, list]:
    out: dict[str, list] = {}
    for d in result.diagnostics:
        out.setdefault(d.code, []).append(sorted(d.where))
    return out


def _calls(method) -> set[str]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(method)))
    names = (getattr(n.func, "id", getattr(n.func, "attr", ""))
             for n in ast.walk(tree) if isinstance(n, ast.Call))
    return {n for n in names if n.endswith(("_diagnostics", "_diagnostic"))}


def test_a_runner_adds_no_finding_a_step_would_lose_in_silence():
    """A new finding on the answer goes into the shared function; one about the
    run is listed above with its reason."""
    called = set()
    for method in (Refinement._fit_pass, Refinement._run_plan, Refinement.run_stage):
        called |= _calls(method)
    assert called == set(RUNS_ONLY) | {"_model_diagnostics", "_answer_diagnostics"}


@pytest.fixture(scope="module")
def absent():
    structure, ins = _absent_phase_inputs()
    data = synthesize()
    ref = rx.Refinement(structure, ins)
    fit = ref.fit(data, plan=_plan(STAGES[:3]))
    return ref, data, fit


@pytest.mark.parametrize("covariance", [False, True])
def test_a_phase_the_data_cannot_see_is_named_after_a_move(absent, covariance):
    ref, data, fit = absent
    assert fit.stages[-1].held
    ref.checkout(ref.history.head)
    ref._recompute_answer(data, covariance=covariance)
    again = ref.result_
    assert _codes(again)["PHASE_UNCONSTRAINED"] == _codes(fit)["PHASE_UNCONSTRAINED"]
    # and no held value comes back as a row of the fit
    assert [r.path for r in again.parameters] == [r.path for r in fit.parameters]
    assert [q.conditional_on for q in again.qpa.phases] == [
        q.conditional_on for q in fit.qpa.phases]
    assert ref._answer["held"] == fit.stages[-1].held


def test_a_fraction_conditional_on_a_bound_says_so_after_a_move():
    """A step has no guard, so the paths at a bound come off its recorded
    ``BOUND_HIT`` rows (WP-2073)."""
    structure, ins = perturbed_models()
    cell = structure.phases[0].cell.a
    cell.min, cell.max = cell.value - 1e-4, cell.value + 1e-4
    data = synthesize()
    ref = rx.Refinement(structure, ins)
    fit = ref.fit(data, plan=_plan(STAGES[:3]))
    assert fit.qpa.phases[0].conditional_on == ["phases.0.cell.a"]
    assert _redrawn(ref, data, ref._head_id).qpa.phases[0].conditional_on == [
        "phases.0.cell.a"]


def test_what_the_step_answers_and_what_it_does_not(absent):
    ref, data, fit = absent
    again = _redrawn(ref, data, ref._head_id)
    # W is in the Γ_G² rows, and whether one held it is the solver's record
    # (test_gaussian_width_floor.py has the fit where one does)
    assert {r.path: r.at_bound for r in again.parameters} == {
        r.path: r.at_bound for r in fit.parameters} | {"instrument.profile.w": None}
    assert again.fit_range == fit.fit_range is not None
    # a node keeps no stage record, and [] would say no stage ran
    assert again.stages is None
    for text in (str(again), again.summary(), again._repr_html_(), ref.summary()):
        assert "not recorded" in text
    assert rx.RefinementResult.model_validate_json(again.model_dump_json()).stages is None


@contextmanager
def _older(ref):
    """The head as a release before steps recorded their regions wrote it."""
    state = ref.history[ref._head_id].state
    was, state.excluded_regions = state.excluded_regions, None
    yield
    state.excluded_regions = was


def test_the_fitted_range_is_absent_once_the_channels_changed(absent):
    ref, data, fit = absent
    x = data.x()
    cut = data.model_copy(update={"excluded_regions": [(float(x[40]), float(x[60]))]})
    # the step's own regions are drawn, whatever the pattern excludes now
    assert _redrawn(ref, cut, ref._head_id).fit_range == fit.fit_range
    with _older(ref):
        assert _redrawn(ref, cut, ref._head_id).fit_range is None


def test_replay_says_when_the_channels_changed(absent):
    ref, data, fit = absent
    x = data.x()
    cut = data.model_copy(update={"excluded_regions": [(float(x[40]), float(x[60]))]})
    codes = "HISTORY_OTHER_CHANNELS"
    own = replay(ref.history, ref._head_id, cut)
    assert codes not in {d.code for d in own.diagnostics}
    with _older(ref):
        then, now = (replay(ref.history, ref._head_id, d) for d in (data, cut))
    assert own.y_calc == then.y_calc and own.statistics == then.statistics
    assert codes not in {d.code for d in then.diagnostics}
    (said,) = [d for d in now.diagnostics if d.code == codes]
    assert said.value == ref.history[ref._head_id].metrics.statistics.rwp
    assert f"over {len(then.y_obs)} points" in said.message
    assert f"over {len(now.y_obs)}." in said.message


def test_replay_answers_as_before(absent):
    ref, data, fit = absent
    result = replay(ref.history, ref._head_id, data)
    assert result.stages == [] and result.fit_range == fit.fit_range
    assert all(r.at_bound is None and r.stderr is None for r in result.parameters)
    # its rows are the declared free set, the held cell included
    assert "phases.1.cell.a" in {r.path for r in result.parameters}


def test_intensities_the_restraint_set_are_named_after_a_move():
    data = fap_series(1)[0]
    ref = rx.Refinement(rx.Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    fit = ref.fit(data, mode="pawley", plan="pawley_default")
    codes = _codes(fit)
    assert "PAWLEY_OFF_DATA_RIDGED" in codes
    redrawn = _redrawn(ref, data, ref._head_id)
    assert _codes(redrawn)["PAWLEY_OFF_DATA_RIDGED"] == codes["PAWLEY_OFF_DATA_RIDGED"]
    # the infinite esds the step records read back as they were written
    assert redrawn.overlap_groups == fit.overlap_groups
    again = replay(ref.history, ref._head_id, data)
    assert again.statistics.rwp == pytest.approx(fit.statistics.rwp, rel=1e-9)


def test_overlapping_groups_are_listed_after_a_move():
    """The esd of a group's sum is on no step (WP-2004), so a step drawn again
    computes it from the covariance at the step's own values."""
    from tests.test_pawley import _ortho_pair_pattern

    data, models = _ortho_pair_pattern()
    ref = rx.Refinement(*models())
    fit = ref.fit(data, mode="pawley", plan="mccusker_default")
    assert fit.overlap_groups
    again = _redrawn(ref, data, ref._head_id)
    assert again.overlap_groups == [
        g.model_copy(update={"intensity": pytest.approx(g.intensity),
                             "stderr": pytest.approx(g.stderr, rel=1e-3)})
        for g in fit.overlap_groups]


def test_a_phase_held_as_unseen_stays_unseen_on_the_step():
    """The absent phase is hidden under Pawley lines, with its scale held by the
    caller.  The first solve read it at 0.3σ, so its cell was put back and held.
    At the values the second solve left it reads 7σ, and a step that quoted this
    number lost ``PHASE_UNCONSTRAINED`` and called the phase seen (WP-2062)."""
    data = _drawn(*_ordered_over_parent(0.0, 0.0, absent=True, mode="structure"), 1)
    ref = rx.Refinement(*_ordered_over_parent(4e-4, 0.3 * 3e-4))
    ref.hold("phases.1.scale")
    # both cells freed from the declared start: from one phase first (WP-2426)
    # the fit lands where the redrawn reading is the lower of the two
    plan = rx.RefinementPlan.mccusker_default()
    for stage in plan.stages:
        stage.one_phase_first = False
    fit = ref.fit(data, mode="rietveld", plan=plan)
    again = _redrawn(ref, data, ref._head_id)
    assert _codes(fit)["PHASE_UNCONSTRAINED"] == [["phases.1.cell.a"]]
    assert _codes(again)["PHASE_UNCONSTRAINED"] == [["phases.1.cell.a"]]
    # the step knows the reading was under the threshold, and no more
    assert fit.qpa.phases[1].support_sigma < again.qpa.phases[1].support_sigma < 3.0
    assert again.qpa.phases[0].support_sigma == pytest.approx(
        fit.qpa.phases[0].support_sigma, rel=1e-3)


def test_one_stage_and_its_step_state_the_same_model():
    """``run_stage`` says of the model what ``fit`` says, and so does its step."""
    data = synthesize()
    structure, ins = perturbed_models()
    ins.source.dispersion = None
    ref = rx.Refinement(structure, ins)
    fit = ref.run_stage(data, rx.StageSpec(name="scales", turn_on=STAGES[0][1]))
    assert "DISPERSION_NEGLECTED" in _codes(fit)
    again = _redrawn(ref, data, ref._head_id)
    assert _codes(again) == _codes(fit)
    # an edited step has no fit behind it, and is the same model
    ref.set_values({"phases.0.scale": float(ref.structure.phases[0].scale.value) * 1.01})
    ref._recompute_answer(data)
    assert "DISPERSION_NEGLECTED" in _codes(ref.result_)


def test_where_the_lorentzian_strain_width_came_from():
    data = synthesize()
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(data, plan=_plan([*STAGES[:2], ("lorentz", ["instrument.profile.y"])]))
    last = ref._head_id
    first = [n.id for n in ref.history.nodes.values() if n.action.kind == "stage"][0]
    assert ref._answer["instrument_y_refined"]
    _redrawn(ref, data, last)
    assert ref._answer["instrument_y_refined"] is True
    _redrawn(ref, data, first)
    assert ref._answer["instrument_y_refined"] is False
    ref.checkout(last)
    ref.set_values({"instrument.profile.y": 0.01})
    ref._recompute_answer(data)
    assert ref._answer["instrument_y_refined"] is False
    assert np.isfinite(ref.result_.statistics.rwp)


def _rows(diagnostics) -> list[tuple]:
    return [(d.code, tuple(d.where), d.message) for d in diagnostics if d.code in STORED]


#: A plan whose stages misspell a path, ask for a symmetry-tied one, meet a held
#: row, and spend their budget: four findings no step's state could give back.
FAULTS = [("scales", ["phases.*.scale", "instrument.background.*"]),
          ("cells", ["phases.0.cell.a", "phases.0.cell.b_", "instrument.zero_shift"]),
          ("widths", ["instrument.profile.w", "phases.0.atoms.La.x"])]


@pytest.fixture(scope="module")
def faulty():
    data = synthesize()
    ref = rx.Refinement(*perturbed_models())
    ref.hold("instrument.zero_shift")
    ref.add_variable("idle", 0.5)
    ref.tie("phases.0.atoms.B.biso", "vars.idle")
    plan = rx.PlanSpec(stages=[
        rx.StageSpec(name=n, turn_on=t, max_iter=1 if n == "cells" else 100)
        for n, t in FAULTS])
    return ref, data, ref.fit(data, plan=plan)


def test_the_step_a_fit_ends_on_says_what_the_fit_said_of_its_run(faulty):
    ref, data, fit = faulty
    codes = {c for c, *_ in _rows(fit.diagnostics)}
    # not the cells stage's budget stop, which the later stages solved past
    # and its own step keeps (WP-2004)
    assert codes == {"HOLD_BLOCKED_PLAN", "STAGE_PATH_UNKNOWN", "STAGE_PATH_NOT_FREE",
                     "VARIABLE_NOT_FREED"}
    again = _redrawn(ref, data, fit.node_id)
    assert sorted(_rows(again.diagnostics)) == sorted(_rows(fit.diagnostics))
    assert _codes(again) == _codes(fit)
    # and the evaluate-only replay hands back what the step stores, once
    assert sorted(_rows(replay(ref.history, fit.node_id, data).diagnostics)) == sorted(
        _rows(fit.diagnostics))


def test_an_earlier_step_says_its_own_stage_and_no_other(faulty):
    ref, data, fit = faulty
    nodes = {n.action.name: n for n in ref.history.nodes.values()
             if n.action.kind == "stage"}
    said = {name: sorted({d.code for d in nodes[name].diagnostics} & STORED)
            for name in ("scales", "cells")}
    assert said == {"scales": [], "cells": ["HOLD_BLOCKED_PLAN", "STAGE_MAX_ITER",
                                           "STAGE_PATH_UNKNOWN"]}
    again = _redrawn(ref, data, nodes["cells"].id)
    # the step's status says it too, and it is stated once
    assert [d.code for d in again.diagnostics].count("STAGE_MAX_ITER") == 1


def test_a_step_says_the_same_whichever_verb_ran_its_stage():
    data = synthesize()
    name, globs = FAULTS[1]
    stage = rx.StageSpec(name=name, turn_on=globs, max_iter=1)
    said = []
    for verb in ("fit", "run_stage"):
        ref = rx.Refinement(*perturbed_models())
        ref.hold("instrument.zero_shift")
        result = (ref.fit(data, plan=rx.PlanSpec(stages=[stage])) if verb == "fit"
                  else ref.run_stage(data, stage))
        node = ref.history[result.node_id]
        assert sorted(_rows(node.diagnostics)) == sorted(_rows(result.diagnostics))
        said.append(sorted(_rows(node.diagnostics)))
    assert said[0] == said[1] and {c for c, *_ in said[0]} == {
        "HOLD_BLOCKED_PLAN", "STAGE_PATH_UNKNOWN", "STAGE_MAX_ITER"}


def test_a_slow_stage_is_named_on_its_step_and_on_the_last(monkeypatch):
    """The stage's ending is written by hand: a crawl long enough to stop the
    rule is no fast fixture (``test_slow_descent.py`` has the rule)."""
    data = synthesize()
    ref = rx.Refinement(*perturbed_models())
    solve = Refinement._solve_stage

    def crawled(self, stage, *a, **kw):
        out = list(solve(self, stage, *a, **kw))
        if stage.name == "cells":
            out[1].termination = "slow_descent"
        return tuple(out)

    monkeypatch.setattr(Refinement, "_solve_stage", crawled)
    fit = ref.fit(data, plan=_plan(STAGES[:3]))
    monkeypatch.undo()
    assert "STAGE_SLOW_DESCENT" in _codes(fit)
    on = {n.action.name: [d.code for d in n.diagnostics].count("STAGE_SLOW_DESCENT")
          for n in ref.history.nodes.values() if n.action.kind == "stage"}
    assert on == {"scales": 0, "cells": 1, "widths": 1}
    assert _codes(_redrawn(ref, data, fit.node_id)) == _codes(fit)


def test_a_clean_fit_stores_nothing_more():
    data = synthesize()
    ref = rx.Refinement(*perturbed_models())
    assert ref.fit(data, plan=_plan(STAGES[:2])).status == "converged"
    assert not [d for n in ref.history.nodes.values() for d in _rows(n.diagnostics)]


def test_a_step_an_older_release_wrote_is_drawn_as_before(faulty):
    """Without the stored rows the budget comes off the step's own status, and
    the rest stay unsaid."""
    ref, data, _ = faulty
    first = next(n for n in ref.history.nodes.values() if n.action.name == "cells")
    kept = first.diagnostics
    first.diagnostics = [d for d in kept if d.code not in STORED]
    try:
        again = _redrawn(ref, data, first.id)
    finally:
        first.diagnostics = kept
    assert [c for c, *_ in _rows(again.diagnostics)] == ["STAGE_MAX_ITER"]


# ---------------------------------------------------- two findings on a moment

CHARGE, UNMOVED = "MAGNETIC_SITE_CHARGE_NOT_STATED", "PLAN_FREES_NO_MOMENT"


def _moment_codes(diagnostics) -> list[tuple]:
    return sorted((d.code, d.level, tuple(d.where), d.message)
                  for d in diagnostics if d.code in (CHARGE, UNMOVED))


def _rutile_with_a_moment():
    """FeF₂ with the moment's ion stated, the site's species bare and the moment
    left to the plan."""
    from tests.test_magnetic_form_factor_range import FEF2_CELL, _rutile

    phase = _rutile("Fe", "Fe2+", FEF2_CELL)
    phase.atoms[0].moment = rx.Moment.from_values((0.0, 0.0, 3.0), "Fe2+")
    return rx.Structure(phases=[phase])


def _on(instrument):
    """The rutile's own pattern on ``instrument`` and a refinement started off it."""
    x = np.arange(20.0, 80.0, 0.05)
    y = np.asarray(rx.Refinement(_rutile_with_a_moment(), instrument).predict(x)) + 50.0
    structure = _rutile_with_a_moment()
    structure.phases[0].scale.value *= 1.1
    return (rx.PatternData(two_theta=x.tolist(), intensity=y.tolist()),
            rx.Refinement(structure, instrument))


@pytest.fixture(scope="module")
def both():
    """An X-ray fit whose plan frees no moment, so it gives both findings."""
    data, ref = _on(rx.Instrument.bragg_brentano(radiation="CuKa"))
    return ref, data, ref.fit(data, plan=_plan(STAGES[:2]))


def test_a_step_keeps_both_findings_on_a_moment(both):
    """The bare species follows from the model and is read again.  What the plan
    left out is on no model, so the fit's last step stores it (#1075)."""
    ref, data, fit = both
    assert [c for c, *_ in _moment_codes(fit.diagnostics)] == [CHARGE, UNMOVED]
    assert [c for c, *_ in _moment_codes(ref.history[fit.node_id].diagnostics)] == [UNMOVED]
    again = _redrawn(ref, data, fit.node_id)
    assert _moment_codes(again.diagnostics) == _moment_codes(fit.diagnostics)
    # through the caller's own verbs: a checkout, then the report and the summary
    ref.checkout(fit.node_id)
    ref.report()
    assert _moment_codes(ref.result_.diagnostics) == _moment_codes(fit.diagnostics)
    assert f"warning[{UNMOVED}]" in ref.summary(deliverable="magnetic")


def test_an_earlier_step_does_not_speak_for_the_plan(both):
    ref, data, fit = both
    first = next(n.id for n in ref.history.nodes.values() if n.action.name == "scales")
    again = _redrawn(ref, data, first)
    assert [c for c, *_ in _moment_codes(again.diagnostics)] == [CHARGE]


def test_an_older_step_gains_what_its_model_says(both):
    ref, data, fit = both
    node = ref.history[fit.node_id]
    kept = node.diagnostics
    node.diagnostics = [d for d in kept if d.code != UNMOVED]
    try:
        again = _redrawn(ref, data, fit.node_id)
    finally:
        node.diagnostics = kept
    assert [c for c, *_ in _moment_codes(again.diagnostics)] == [CHARGE]


def test_one_stage_says_the_model_and_no_plan():
    """``run_stage`` runs no plan, and its step says what its result says."""
    data, ref = _on(rx.Instrument.bragg_brentano(radiation="CuKa"))
    one = ref.run_stage(data, rx.StageSpec(name="scales", turn_on=STAGES[0][1]))
    assert [c for c, *_ in _moment_codes(one.diagnostics)] == [CHARGE]
    again = _redrawn(ref, data, one.node_id)
    assert _moment_codes(again.diagnostics) == _moment_codes(one.diagnostics)


def test_a_stage_that_frees_the_moment_leaves_the_fits_step_as_it_was():
    data, ref = _on(rx.Instrument.constant_wavelength_neutron(2.4, fwhm_deg=0.4))
    fit = ref.fit(data, plan=_plan(STAGES[:1]))
    assert [c for c, *_ in _moment_codes(fit.diagnostics)] == [UNMOVED]
    freed = ref.run_stage(data, rx.StageSpec(
        name="moment", turn_on=["phases.*.atoms.*.moment.dof0"]))
    assert any(".moment." in p.path for p in freed.parameters)
    for node_id, said in ((freed.node_id, []), (fit.node_id, [UNMOVED])):
        again = _redrawn(ref, data, node_id)
        assert [c for c, *_ in _moment_codes(again.diagnostics)] == said


def test_a_joint_fit_names_the_bare_species_on_its_x_ray_pattern_once():
    """A joint fit keeps no history, so it has no step to give either back."""
    instruments = [rx.Instrument.bragg_brentano(radiation="CuKa"),
                   rx.Instrument.constant_wavelength_neutron(2.4, fwhm_deg=0.4)]
    data = [_on(ins)[0] for ins in instruments]
    result = rx.refine_joint(data, _rutile_with_a_moment(), instruments,
                             plan=_plan(STAGES[:1]))
    assert not _moment_codes(result.diagnostics)
    assert [[c for c, *_ in _moment_codes(p.diagnostics)] for p in result.patterns] == [
        [CHARGE], []]


# ------------------------------------------- what an evaluation says of a plan


def _said(result) -> set[str]:
    return {d.code for d in result.diagnostics}


def test_evaluate_does_not_call_a_fitted_variable_unfitted():
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.add_variable("b", 0.5, min=0.0, max=3.0)
    ref.tie("phases.0.atoms.La.biso", "vars.b")
    data = synthesize()
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("biso", ["vars.*"])])
    fit = ref.fit(data, plan=plan)
    assert "vars.b" in {r.path for r in fit.parameters}
    assert "VARIABLE_NOT_FREED" not in _said(fit) | _said(ref.evaluate(data))


def test_evaluate_reads_no_plan_for_a_moment():
    data, ref = _on(rx.Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.2))
    stage = rx.Stage("moment", ["phases.*.scale", "phases.*.moment.*"])
    fit = ref.fit(data, plan=rx.RefinementPlan(stages=[stage]))
    assert [r.path for r in fit.parameters if ".moment." in r.path]
    assert UNMOVED not in _said(fit) | _said(ref.evaluate(data))


def test_evaluate_calls_a_harmonic_held_only_where_no_fit_refined_it():
    structure, _ = perturbed_models()
    ins = rx.Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.2, harmonics=[2])
    weight = "instrument.source.lines.1.weight"
    x = np.arange(20.0, 90.0, 0.05)
    y = np.asarray(rx.Refinement(structure, ins).predict(x)) + 50.0
    data = rx.PatternData(two_theta=x.tolist(), intensity=y.tolist())
    ref = rx.Refinement(structure, ins)
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])]))
    assert "HARMONIC_HELD" in _said(ref.evaluate(data))
    fit = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale"]), rx.Stage("harmonic", [weight])]))
    assert "HARMONIC_HELD" not in _said(fit) | _said(ref.evaluate(data))
    assert "HARMONIC_HELD" not in _said(replay(ref.history, ref._head_id, data))


def test_replay_does_not_call_a_held_parameter_refined(absent):
    """A node keeps the plan's free set, and the stage held the absent phase's
    columns in it (WP-1301)."""
    ref, data, fit = absent
    assert "were held for stage" in _phase_message(fit)
    said = _phase_message(replay(ref.history, ref._head_id, data))
    assert "Its plan freed" in said and "refined without signal" not in said


def _phase_message(result) -> str:
    (told,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    return told.message
