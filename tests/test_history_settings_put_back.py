"""Going back to a history step puts the project's settings back too (WP-1990).

The maintainer's ruling of 2026-12-24: it behaves as undo does in any program,
"fully restoring the previous state".  A step stores the regions it was made
under, and the project takes them, its range and its mode for the next run.
"""

from __future__ import annotations

import warnings

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.schemas.common import Parameter
from rietx.schemas.history import RefinementState
from rietx.schemas.plan import PlanSpec
from rietx.strategy.staged import resolve_plan
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("put-back")

SCALE = rx.Stage("scale", ["phases.*.scale"])
RING = [(10.0, 11.0)]


def _project(folder, **kw):
    data = synthesize()
    rows = zip(data.two_theta, data.intensity, strict=True)
    (folder / "x.xy").write_text("\n".join(f"{x!r} {y!r}" for x, y in rows),
                                 encoding="utf-8")
    structure, instrument = perturbed_models()
    return rx.Project.create(folder / "p.rex", pattern=folder / "x.xy",
                             structure=structure, instrument=instrument, **kw)


def _now(project):
    return project.doc.excluded_regions, project.doc.two_theta_limits, project.doc.mode


def _said(project, node):
    """What ``checkout`` warns, ``""`` where it says nothing."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        project.refinement.checkout(node)
    return " ".join(str(w.message) for w in caught if "put back" in str(w.message)
                    or "stay" in str(w.message))


def _older(project, node):
    """``node`` as a release before steps recorded their settings wrote it."""
    project.history[node].state.excluded_regions = None
    project.history[node].state.settings = None


@pytest.fixture
def two(tmp_path):
    """Step A on the whole pattern, then step B with a ring out, over 5-20°."""
    project = _project(tmp_path)
    a = project.run_stage(SCALE)
    project.set_excluded_regions(RING)
    project.doc.two_theta_limits, project.doc.mode = (5.0, 20.0), "lebail"
    b = project.run_stage(rx.Stage("bkg", ["instrument.background.*"]))
    return project, a, b


def test_a_round_trip_puts_every_setting_back_and_the_next_run_uses_it(two):
    project, a, b = two
    assert _said(project, a.node_id) == (
        "Excluded regions put back: none. 2θ range put back: the whole pattern. "
        "Fit mode put back: Rietveld.")
    assert _now(project) == ([], None, "rietveld")
    assert project.data.excluded_regions == []
    for run in (lambda: project.run_stage(SCALE),
                lambda: project.fit(plan=rx.RefinementPlan([SCALE]))):
        assert run().statistics.n_points == a.statistics.n_points
    assert _said(project, b.node_id) == (
        "Excluded regions put back: 10-11°. 2θ range put back: 5-20°. "
        "Fit mode put back: Le Bail.")
    assert _now(project) == (RING, (5.0, 20.0), "lebail")
    again = project.run_stage(rx.Stage("bkg", ["instrument.background.*"]))
    assert again.statistics.n_points == b.statistics.n_points
    assert _said(project, b.node_id) == ""              # nothing changed


def test_an_edits_step_brings_the_settings_in_force_when_it_was_made(two):
    project, a, _ = two
    project.set_excluded_regions([(12.0, 13.0)])
    project.doc.two_theta_limits = (4.0, 21.0)
    edit = project.refinement.set_vary(["phases.0.scale"], True)
    edit = project.refinement._head_id
    project.refinement._move_to(a.node_id)
    project.set_excluded_regions([])
    _said(project, edit)
    assert _now(project)[:2] == ([(12.0, 13.0)], (4.0, 21.0))


def test_the_start_of_a_project_brings_the_range_it_was_made_with(tmp_path):
    project = _project(tmp_path, two_theta_limits=(5.0, 20.0), excluded_regions=RING,
                       mode="lebail")
    project.set_excluded_regions([])
    project.doc.two_theta_limits = None
    assert _said(project, project.history.root.id) == (
        "Excluded regions put back: 10-11°. 2θ range put back: 5-20°.")
    assert project.doc.mode == "lebail"


def test_an_older_step_leaves_the_regions_and_says_so(two):
    project, a, b = two
    for node in (a.node_id, project.history.root.id):
        _older(project, node)
    said = _said(project, a.node_id)
    assert "so the project's stay: 10-11°." in said and "put back: 10" not in said
    assert _now(project) == (RING, None, "rietveld")    # its range is on record
    project.set_excluded_regions([])
    project.refinement._move_to(b.node_id)
    # as many points as its fit counted, so nothing is unknown
    assert _said(project, a.node_id) == ""
    # before any fit an older step holds no range either
    project.doc.two_theta_limits = (5.0, 20.0)
    assert _said(project, project.history.root.id) == ""
    assert _now(project)[1] == (5.0, 20.0)


def test_nothing_excluded_and_not_recorded_are_kept_apart(two, tmp_path):
    project, a, b = two
    _older(project, b.node_id)
    states = [project.history[n].state for n in (a.node_id, b.node_id)]
    read = [RefinementState.model_validate_json(s.model_dump_json()) for s in states]
    assert [s.excluded_regions for s in read] == [[], None]
    dumped = states[1].model_dump(mode="json")
    del dumped["excluded_regions"]                      # as an older file has it
    assert RefinementState.model_validate(dumped).excluded_regions is None


def test_a_reopened_project_has_what_the_step_had(two, tmp_path):
    project, a, b = two
    project.save()
    project = rx.Project.open(tmp_path / "p.rex")
    assert _now(project) == (RING, (5.0, 20.0), "lebail")
    assert "none" in _said(project, a.node_id)
    project.save()
    again = rx.Project.open(tmp_path / "p.rex")
    assert _now(again) == ([], None, "rietveld")
    assert _said(again, b.node_id).startswith("Excluded regions put back: 10-11°.")


def test_a_branch_fits_the_steps_channels(two):
    project, a, _ = two
    with pytest.warns(UserWarning, match="Excluded regions put back: none"):
        rival = project.refinement.branch(a.node_id)
    assert _now(project) == ([], None, "rietveld")
    assert rival.fit(project.data, plan=rx.RefinementPlan([SCALE])
                     ).statistics.n_points == a.statistics.n_points


def test_a_merge_and_the_packages_own_trials_move_no_setting(two):
    project, a, b = two
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        project.refinement.merge(a.node_id)
        project.refinement._trial()._move_to(a.node_id)
    assert _now(project) == (RING, (5.0, 20.0), "lebail")


def test_a_step_is_drawn_and_filed_on_its_own_channels(two):
    """After ⌘Z the ring stays out, and the step's own numbers still hold."""
    project, a, _ = two
    project.refinement._move_to(a.node_id)
    assert project.doc.excluded_regions == RING
    assert project.refinement.report().rwp == pytest.approx(a.statistics.rwp, rel=1e-6)
    assert len(project.refinement.result_.y_obs) == a.statistics.n_points


@pytest.mark.parametrize("limits", [None, (6.0, 19.0)])
def test_one_stage_and_a_fit_read_the_range_alike(two, limits):
    """The step carries 5-20° and the project's range is another, as after ⌘Z."""
    project, _, b = two
    project.doc.two_theta_limits = limits
    project.refinement._move_to(b.node_id)
    want = int(project.fitted_mask().sum())
    stage = rx.Stage("bkg", ["instrument.background.*"])
    assert project.run_stage(stage).statistics.n_points == want
    project.refinement._move_to(b.node_id)
    assert project.fit(plan=rx.RefinementPlan([stage])).statistics.n_points == want


def test_the_windows_undo_takes_back_one_thing_at_a_time(two, tmp_path):
    """Exclude, then fit: the first undo takes back the fit and leaves the ring
    out, the second takes the ring back.  Redo goes the same way forward."""
    project, a, b = two
    project.doc.two_theta_limits, project.doc.mode = None, "rietveld"
    session = GuiSession(project, state_dir=tmp_path / "state")
    try:
        keep = {"settings": "keep"}
        out = session.history_checkout({"node_id": a.node_id, **keep})
        assert project.doc.excluded_regions == RING and out["put_back"] == ""
        assert out["kept"] == ["p.set_excluded_regions([(10.0, 11.0)])"]
        # drawn on the points its fit counted, which are not today's
        curves = session.result_curves().header
        assert curves["stale"] and curves["n_fitted"] == a.statistics.n_points
        session.project_patch({"excluded_regions": []})
        assert not session.result_curves().header["stale"]
        session.project_patch({"excluded_regions": [list(RING[0])]})
        session.history_checkout({"node_id": b.node_id, **keep})
        assert project.doc.excluded_regions == RING
        # Restore goes back whole, and is kept in the project's file
        out = session.history_checkout({"node_id": a.node_id})
        assert out["put_back"] == "Excluded regions put back: none."
        assert out["kept"] == [] and session.result()["result"]["other_channels"] is False
        assert rx.Project.open(project.path, read_only=True).doc.excluded_regions == []
    finally:
        session.close()


def test_the_plan_comes_back_with_the_step(two):
    """The plan stored when the step was made, and none where none was."""
    project, a, _ = two
    project.doc.mode = "rietveld"
    mine = PlanSpec.from_plan(rx.RefinementPlan([SCALE]))
    project.doc.plan = mine
    c = project.run_stage(SCALE)
    project.doc.plan = PlanSpec.from_plan(resolve_plan("mccusker_structural", "rietveld"))
    d = project.refinement.set_vary(["phases.0.scale"], False) and project.refinement._head_id
    assert "Plan put back: the default." in _said(project, a.node_id)
    assert project.doc.plan is None
    assert "Plan put back: the stages scale." in _said(project, c.node_id)
    assert project.doc.plan == mine and project.doc.plan is not mine
    assert "Plan put back: mccusker_structural." in _said(project, d)
    # a step from before the plan was recorded leaves the project's
    project.history[c.node_id].state.settings = None
    assert "Plan" not in _said(project, c.node_id)
    assert project.doc.plan.preset_name("rietveld") == "mccusker_structural"


def test_an_edits_step_brings_the_mode_in_force_when_it_was_made(two):
    """Its own ``mode`` is the last fit's, which says how the intensities it
    carries are read, and was all a step held."""
    project, a, _ = two
    project.refinement.checkout(a.node_id)
    project.doc.mode = "lebail"
    project.refinement.set_vary(["phases.0.scale"], False)
    edit = project.refinement._head_id
    assert project.history[edit].state.mode == "rietveld"
    project.refinement.checkout(a.node_id)
    assert project.doc.mode == "rietveld"
    project.refinement.checkout(edit)
    assert project.doc.mode == "lebail"


def _rename(s):
    s.phases[0].atoms[1].label = "O9"


def _add(s):
    s.phases[0].atoms.append(s.phases[0].atoms[1].model_copy(
        deep=True, update={"label": "New"}))
    s.phases[0].atoms[-1].x.value += 0.2


def _remove(s):
    del s.phases[0].atoms[1]


def _replace(s):
    """Another atom under the label the tie and the restraint name."""
    s.phases[0].atoms[1] = rx.Atom(
        label=s.phases[0].atoms[1].label, species="F", x=Parameter(value=0.1),
        y=Parameter(value=0.2), z=Parameter(value=0.3))


def _phase(s):
    s.phases[0].name = "renamed"
    s.phases.append(s.phases[0].model_copy(deep=True, update={"name": "second"}))
    # a like copy could be the phase renamed as well, which refuses the edit (WP-2429)
    s.phases[1].scale.value *= 2.0


def _group(s):
    s.phases[0].space_group = "P 1"


@pytest.mark.parametrize("change", [_rename, _add, _remove, _replace, _phase, _group])
@pytest.mark.parametrize("window", [False, True])
def test_every_step_before_a_change_of_model_comes_back_whole(tmp_path, change, window):
    """Labels, values, ties, holds and restraints, through both doors."""
    project = _project(tmp_path)
    ref = project.refinement
    start = ref.structure.model_copy(deep=True)
    c, b = (a.label for a in start.phases[0].atoms)
    start.phases[0].restraints = [rx.ValueRestraint(
        path=f"phases.0.atoms.{b}.biso", target=0.6, sigma=0.1)]
    ref.edit(structure=start)
    ref.tie(f"phases.0.atoms.{c}.biso", f"phases.0.atoms.{b}.biso", scale=2.0)
    ref.set_vary([f"phases.0.atoms.{b}.occ"], False)
    before = ref._head_id
    want, rows = ref._edit_state(), ref.parameters()
    changed = ref.structure.model_copy(deep=True)
    change(changed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        ref.edit(structure=changed)
    after, then = ref._head_id, ref._edit_state()
    assert then.structure != want.structure
    session = GuiSession(project, state_dir=tmp_path / "state")
    try:
        go = ((lambda n: session.history_checkout({"node_id": n})) if window
              else ref.checkout)
        go(before)
        assert ref._edit_state() == want
        assert ref.parameters() == rows
        # and forward again
        go(after)
        assert ref._edit_state() == then
    finally:
        session.close()
