"""What a result says after a move in the history, against what its fit said (WP-1990).

The reference value of every test is the fit's own result, so these verify.  A
fact the step's state cannot give is ``None``, never an empty answer.
"""

from __future__ import annotations

import ast
import inspect
import textwrap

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
    "_constraint_diagnostics": "the solver's count of held steps",
    "_strain_face_diagnostics": "on the node: read off the solve's esds",
    "_degenerate_cell_diagnostics": "the solver's count of refused cells",
    "_covariance_diagnostics": "on the node: read off the solve's covariance",
    "_guard_diagnostics": "on the node: the stage's guard",
    "_cell_runaway_diagnostic": "on the node: the values the solve left",
    "_non_finite_diagnostic": "on the node: why the solve stopped",
    "_charge_not_stated_diagnostics": "fit alone states it; whether one stage and "
                                      "a step do is the magnetic path's (#1075)",
    "_hold_diagnostics": "which globs of the plan a fix blocked",
    "_held_moment_diagnostics": "what the plan never frees",
    "_variable_not_freed_diagnostics": "what the plan never frees",
    "_unknown_path_diagnostics": "a path the plan misspelled",
    "_fixed_literal_diagnostics": "a path the plan could not free",
    "_site_glob_diagnostics": "a glob the plan could not match",
}


def _codes(result) -> dict[str, list]:
    out: dict[str, list] = {}
    for d in result.diagnostics:
        out.setdefault(d.code, []).append(sorted(d.where))
    return out


def _calls(method) -> set[str]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(method)))
    return {n.func.id for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id.endswith(("_diagnostics", "_diagnostic"))}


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


def test_the_fitted_range_is_absent_once_the_channels_changed(absent):
    ref, data, fit = absent
    x = data.x()
    cut = data.model_copy(update={"excluded_regions": [(float(x[40]), float(x[60]))]})
    assert _redrawn(ref, cut, ref._head_id).fit_range is None


def test_replay_answers_as_before(absent):
    ref, data, fit = absent
    result = replay(ref.history, ref._head_id, data)
    assert result.stages == [] and result.fit_range is None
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
    fit = ref.fit(data, mode="rietveld", plan="mccusker_default")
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
