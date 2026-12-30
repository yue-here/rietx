"""What the Instrument band's ⋯ menu adds and deletes, at its route (WP-2378).

What each test would catch: a click that is two steps or none; rows that arrive
ticked; a correction offered where the package refuses it; a deleted peak whose
neighbour takes its values, tick, limits, tie, hold or restraint; a refusal
that names no reason or changes the project.
"""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.gui import instrument_features as features
from rietx.gui.session import GuiError
from rietx.schemas.structure import (
    BondRestraint,
    ExpressionRestraint,
    LinearRestraint,
    ValueRestraint,
)
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

ROUGH = "instrument.geometry.surface_roughness."
LIST = "instrument.extra_components."


def _session(root, *, plate=True):
    structure, instrument = perturbed_models()
    if plate:
        instrument = rx.Instrument.model_validate(
            instrument.model_dump() | {"geometry": {"kind": "bragg_brentano",
                                                    "goniometer_radius_mm": 217.5}})
    project = rx.Project.create(root / "p.rex", pattern=_write_xye(root / "s.xye", synthesize()),
                                structure=structure, instrument=instrument)
    return GuiSession(project, state_dir=root / "state")


@pytest.fixture
def window(tmp_path):
    session = _session(tmp_path)
    yield session
    session.close()


def _rows(session, stem):
    return {r["path"]: r for r in session.params()["parameters"] if r["path"].startswith(stem)}


def _undo(session):
    head = session.project.refinement._head_id
    session.history_checkout({"node_id": session.project.history[head].parents[0]})


# ----------------------------------------------------------------------
# surface roughness
# ----------------------------------------------------------------------
def test_roughness_goes_on_changes_model_and_comes_off_in_one_step_each(window):
    history = window.project.history
    before = window.instrument()
    assert before["features"]["roughness"] == {"on": None, "reason": None}
    for kind, names in (("suortti", {"a", "b"}), ("pitschke", {"c", "tau"})):
        n = len(history)
        out = window.instrument_feature({"feature": kind})
        assert out["changed"] and out["warnings"] == [] and len(history) == n + 1
        assert history[out["node_id"]].action.kind == "edit_model"
        assert out["features"]["roughness"]["on"] == kind
        rows = _rows(window, ROUGH)
        assert set(rows) == {ROUGH + name for name in names}
        assert not any(r["vary"] for r in rows.values())
        # the same click again records nothing, and nor does taking off the other
        other = "pitschke" if kind == "suortti" else "suortti"
        assert not window.instrument_feature({"feature": kind})["changed"]
        assert not window.instrument_feature({"feature": other, "on": False})["changed"]
        assert len(history) == n + 1
    _undo(window)
    assert window.instrument()["features"]["roughness"]["on"] == "suortti"
    out = window.instrument_feature({"feature": "suortti", "on": False})
    assert out["instrument"] == before["instrument"] and not _rows(window, ROUGH)


def test_the_starting_values_are_the_schemas_own(window):
    ref = window.project.refinement
    for kind, made in (("suortti", rx.RoughnessSuortti()), ("pitschke", rx.RoughnessPitschke())):
        window.instrument_feature({"feature": kind})
        assert ref.instrument.geometry.surface_roughness == made
    window.instrument_feature({"feature": "hump", "two_theta": 20.0, "height": 30.0})
    window.instrument_feature({"feature": "peak", "two_theta": 21.0})
    hump, peak = ref.instrument.extra_components
    given = rx.HumpComponent(position=rx.Parameter(value=20.0))
    assert (hump.fwhm, hump.height.value) == (given.fwhm, 30.0)
    span = window.project.data.two_theta
    assert peak == rx.PeakComponent(center=rx.Parameter(
        value=21.0, min=min(span), max=max(span)))


def test_roughness_is_refused_where_the_package_refuses_it(tmp_path):
    """Each reason is the schema's own refusal, tried and not restated."""
    session = _session(tmp_path, plate=False)
    capillary = session.project.refinement.instrument
    plate = rx.Instrument.model_validate(capillary.model_dump() | {
        "geometry": {"kind": "bragg_brentano", "goniometer_radius_mm": 217.5}})
    neutron = rx.Instrument.model_validate(plate.model_dump() | {
        "source": rx.Instrument.constant_wavelength_neutron(1.54).source.model_dump()})
    for instrument, ok in ((plate, True), (capillary, False), (neutron, False)):
        said = features.choices(instrument, session.project.refinement.structure, "rietveld")
        assert (said["roughness"]["reason"] is None) == ok
    said = session.instrument()["features"]["roughness"]["reason"]
    assert "X-ray" in said and "Bragg-Brentano" in said
    n = len(session.project.history)
    with pytest.raises(GuiError) as exc:
        session.instrument_feature({"feature": "suortti"})
    assert (str(exc.value), exc.value.status) == (said, 409)
    assert len(session.project.history) == n
    session.close()


def test_roughness_is_refused_only_where_no_phase_calculates_an_intensity(window):
    """Pawley and Le Bail take each one from the pattern, so it moves nothing."""
    ref = window.project.refinement
    two = ref.structure.model_copy(deep=True)
    two.phases.append(two.phases[0].model_copy(deep=True, update={"name": "second"}))

    def reason(structure, mode="rietveld"):
        return features.choices(ref.instrument, structure, mode)["roughness"]["reason"]
    assert reason(two) is None
    two.phases[0].intensities = "pawley"
    assert reason(two) is None                       # one phase still reads it
    two.phases[1].intensities = "pawley"
    assert "by Pawley," in reason(two)
    assert "by Le Bail," in reason(ref.structure, "lebail")
    assert reason(rx.Structure(phases=[])) is None   # nothing is certain yet

    # one that is on when the method changes still comes off
    window.instrument_feature({"feature": "suortti"})
    window.structure_method({"phase": 0, "method": "pawley"})
    assert window.instrument()["features"]["roughness"] == {"on": "suortti", "reason": None}
    window.instrument_feature({"feature": "suortti", "on": False})
    with pytest.raises(GuiError, match="by Pawley"):
        window.instrument_feature({"feature": "suortti"})


# ----------------------------------------------------------------------
# a broad background peak and an extra peak
# ----------------------------------------------------------------------
@pytest.mark.parametrize("body,names", [
    ({"feature": "hump", "two_theta": 20.0, "height": 30.0}, {"position", "height", "fwhm"}),
    ({"feature": "peak", "two_theta": 20.0}, {"center", "area", "fwhm", "eta"})])
def test_a_peak_is_added_and_deleted_in_one_step_each(window, body, names):
    history = window.project.history
    before, n = window.instrument()["instrument"], len(history)
    out = window.instrument_feature(body)
    assert out["changed"] and out["warnings"] == [] and len(history) == n + 1
    rows = _rows(window, LIST)
    assert set(rows) == {f"{LIST}0.{name}" for name in names}
    assert not any(r["vary"] for r in rows.values())
    _undo(window)
    assert window.instrument()["instrument"] == before and not _rows(window, LIST)
    window.instrument_feature(body)
    n = len(history)
    out = window.instrument_feature({"feature": body["feature"], "on": False, "index": 0})
    assert out["changed"] and len(history) == n + 1
    assert out["instrument"] == before


def test_an_extra_peaks_window_keeps_every_emission_line():
    """Near 180° the Kα2 image of the pattern's end does not exist, and a window
    ending there would leave the line out of the peak."""
    import numpy as np

    from rietx.model.forward import _compile_extra_peaks

    instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
    tt = np.arange(10.0, 178.0, 0.02)
    lams = [line.wavelength.value for line in instrument.source.lines]
    features.add_component(instrument, "peak", 40.0, span=(10.0, float(tt[-1])))
    [peak] = _compile_extra_peaks(instrument, tt, lams)
    assert len(lams) == 2 and all(hi > lo for lo, hi in peak.win)
    assert 171 < instrument.extra_components[0].center.max < 173


@pytest.mark.parametrize("body,where,says", [
    ({"feature": "peak", "two_theta": 500.0}, "two_theta", "must lie in the pattern"),
    ({"feature": "peak", "two_theta": -1}, "two_theta", "must lie in the pattern"),
    ({"feature": "peak"}, "two_theta", "number of degrees"),
    ({"feature": "peak", "two_theta": "20"}, "two_theta", "number of degrees"),
    ({"feature": "peak", "two_theta": float("nan")}, "two_theta", "number of degrees"),
    ({"feature": "hump", "two_theta": 20.0}, "height", "above 0"),
    ({"feature": "hump", "two_theta": 20.0, "height": 0}, "height", "above 0"),
    ({"feature": "hump", "two_theta": 20.0, "height": -3.0}, "height", "above 0"),
    ({"feature": "hump", "two_theta": 20.0, "height": float("inf")}, "height", "above 0"),
    ({"feature": "bump"}, "feature", "expected one of"),
    ({"feature": "peak", "on": False, "index": 7}, "index", "no extra peak"),
    # a stale page: component 0 is a hump
    ({"feature": "peak", "on": False, "index": 0}, "index", "no extra peak"),
    ({"feature": "hump", "on": False}, "index", "no broad background peak"),
])
def test_a_refusal_changes_nothing(window, body, where, says):
    window.instrument_feature({"feature": "hump", "two_theta": 20.0, "height": 30.0})
    ref = window.project.refinement
    ref._free_paths = [f"{LIST}0.height", f"{LIST}1.area"]
    n, was = len(window.project.history), ref.instrument.model_copy(deep=True)
    with pytest.raises(GuiError) as exc:
        window.instrument_feature(body)
    assert says in str(exc.value) and exc.value.where == [where]
    assert len(window.project.history) == n and ref.instrument == was
    assert ref._free_paths == [f"{LIST}0.height", f"{LIST}1.area"]


def test_an_edit_the_library_refuses_puts_everything_back(window, monkeypatch):
    window.instrument_feature({"feature": "peak", "two_theta": 20.0})
    ref = window.project.refinement
    ref._free_paths = [f"{LIST}0.area"]
    was = ref.instrument.model_copy(deep=True)

    def refuse(self, **kw):
        raise ValueError("no")
    monkeypatch.setattr(type(ref), "edit", refuse)
    with pytest.raises(GuiError):
        window.instrument_feature({"feature": "peak", "on": False, "index": 0})
    assert ref.instrument == was and ref._free_paths == [f"{LIST}0.area"]


def test_a_delete_refused_over_its_restraints_puts_everything_back(window):
    """The structure can refuse the shortened list before the edit is reached."""
    window.instrument_feature({"feature": "peak", "two_theta": 20.0})
    ref = window.project.refinement
    phase = ref.structure.phases[0]
    phase.restraints = [ValueRestraint(path=f"{LIST}0.eta", target=0.1, sigma=0.1)]
    # changed in place, so no check has read it yet
    phase.restraints.append(BondRestraint(atom_i="gone", atom_j=phase.atoms[0].label,
                                          target=2.0, sigma=0.1))
    ref._free_paths = [f"{LIST}0.area"]
    was, n = ref.instrument.model_copy(deep=True), len(window.project.history)
    with pytest.raises(ValueError, match="gone"):
        window.instrument_feature({"feature": "peak", "on": False, "index": 0})
    assert ref.instrument == was and ref._free_paths == [f"{LIST}0.area"]
    assert len(window.project.history) == n


@pytest.mark.parametrize("body,stem", [
    ({"feature": "suortti"}, ROUGH), ({"feature": "peak", "two_theta": 20.0}, LIST),
    ({"feature": "hump", "two_theta": 20.0, "height": 30.0}, LIST)])
def test_off_and_on_after_a_fit_that_freed_the_rows_brings_none_back_ticked(
        window, body, stem):
    window.instrument_feature(body)
    window.project.run_stage(rx.StageSpec(name="s", turn_on=[stem + "*"], max_iter=3).to_stage())
    assert any(r["vary"] for r in _rows(window, stem).values())
    window.instrument_feature({"feature": body["feature"], "on": False, "index": 0})
    window.instrument_feature(body)
    rows = _rows(window, stem)
    assert rows and not any(r["vary"] for r in rows.values())


@pytest.mark.parametrize("gone", [0, 1, 2])
@pytest.mark.parametrize("alike", [False, True])
def test_deleting_one_leaves_the_others_what_was_theirs(window, gone, alike):
    """Values, ticks, limits, a fix, ties, a run's free rows and restraints all
    follow their own peak, two that hold the same numbers included."""
    for at in ((20.0, 20.0, 20.0) if alike else (10.0, 15.0, 20.0)):
        window.instrument_feature({"feature": "peak", "two_theta": at})
    ref = window.project.refinement
    if not alike:
        for i in range(3):
            c = ref.instrument.extra_components[i]
            c.area.value, c.fwhm.max, c.fwhm.vary = 10.0 + i, 0.2 + i / 10, False
        ref.set_vary(f"{LIST}2.area", True)
    model = ref.structure.model_copy(deep=True)
    model.restraints = [
        LinearRestraint(terms=[(f"{LIST}1.area", 2.0), (f"{LIST}2.area", 3.0)], sigma=0.1),
        ExpressionRestraint(expression="w - 0.1", paths={"w": f"{LIST}2.fwhm"}, sigma=0.1)]
    model.phases[0].restraints = [
        ValueRestraint(path=f"{LIST}{i}.eta", target=i / 10, sigma=0.1) for i in range(3)]
    ref.edit(structure=model)
    ref.tie(f"{LIST}1.eta", f"{LIST}2.eta")
    ref._free_paths = ["phases.0.scale", f"{LIST}0.center", f"{LIST}2.area"]
    was = [c.model_copy(deep=True) for c in ref.instrument.extra_components]
    n = len(window.project.history)

    out = window.instrument_feature({"feature": "peak", "on": False, "index": gone})

    assert len(window.project.history) == n + 1
    kept = [i for i in range(3) if i != gone]
    now = {i: j for j, i in enumerate(kept)}
    assert ref.instrument.extra_components == [was[i] for i in kept]
    assert ref._free_paths == ["phases.0.scale", *[
        f"{LIST}{now[i]}.{field}" for i, field in ((0, "center"), (2, "area")) if i in now]]
    assert [(r.path, r.target) for r in ref.structure.phases[0].restraints] == [
        (f"{LIST}{now[i]}.eta", i / 10) for i in kept]
    both = 1 in now and 2 in now
    assert {t: s.terms for t, s in ref._ties.items()} == (
        {f"{LIST}{now[1]}.eta": [(f"{LIST}{now[2]}.eta", 1.0)]} if both else {})
    rows = ref.structure.restraints
    assert [r.terms for r in rows if isinstance(r, LinearRestraint)] == (
        [[(f"{LIST}{now[1]}.area", 2.0), (f"{LIST}{now[2]}.area", 3.0)]] if both else [])
    assert [r.paths for r in rows if isinstance(r, ExpressionRestraint)] == (
        [{"w": f"{LIST}{now[2]}.fwhm"}] if 2 in now else [])
    # what went is named, and the script needs the structure the restraints are in
    assert any("restraint" in w and f"{LIST}{gone}.eta" in w for w in out["warnings"])
    assert out["structure"] == ref.structure.model_dump(mode="json")
    # the marked copy the delete works from reaches no step
    assert "(deleted)" not in (window.project.path / "history.jsonl").read_text(encoding="utf-8")
    window.project.run_stage(rx.StageSpec(name="s", turn_on=[], max_iter=1).to_stage())


def test_the_line_shown_is_the_edit(window):
    """The python each click prints, run on a copy, builds the same instrument."""
    for body in ({"feature": "suortti"}, {"feature": "pitschke"},
                 {"feature": "pitschke", "on": False},
                 {"feature": "hump", "two_theta": 20.0, "height": 30.0},
                 {"feature": "peak", "two_theta": 21.5},
                 {"feature": "hump", "on": False, "index": 0}):
        instrument = window.project.refinement.instrument.model_copy(deep=True)
        out = window.instrument_feature(body)
        exec(out["api_call"], {**vars(rx), "instrument": instrument})
        assert instrument == window.project.refinement.instrument


def test_each_step_names_what_it_did(window):
    said = [window.project.history[window.instrument_feature(body)["node_id"]].action.name
            for body in ({"feature": "suortti"}, {"feature": "suortti", "on": False},
                         {"feature": "hump", "two_theta": 20, "height": 30},
                         {"feature": "peak", "two_theta": 21.25},
                         {"feature": "peak", "on": False, "index": 1})]
    assert said == ["Suortti surface roughness on", "surface roughness off",
                    "broad background peak at 20° added", "extra peak at 21.25° added",
                    "extra peak at 21.25° deleted"]


def test_the_menus_names_are_the_schemas(window):
    from rietx.schemas.instrument import COMPONENT_FIELDS

    assert set(features.COMPONENTS) == set(COMPONENT_FIELDS)
    assert {kind: made().kind for kind, made in features.ROUGHNESS.items()} == {
        kind: kind for kind in features.ROUGHNESS}
