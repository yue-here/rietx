"""WP-2393 — a phase switched between Rietveld and Pawley, and what comes back.

The verb is driven on a real :class:`~rietx.gui.GuiSession` over the shipped
fluorapatite example (``fap``), since what is asserted is the model, the history
and the settings after each step.  One test goes through the route table.
Adoption goes through a stubbed indexing answer, as ``test_gui_peaks`` does.

The round trip's verification is an identity: no atom may move while its phase
is fitted by Pawley, so every atom value is compared bit for bit.
"""

from __future__ import annotations

import json
import shutil
import time

import pytest

import rietx as rx
from rietx.examples import build_example, examples_dir
from rietx.gui import GuiSession
from rietx.gui import method as method_mod
from rietx.gui import textdoc as td
from rietx.gui.server import ROUTES
from rietx.gui.session import GuiError
from rietx.refine import _VERSION
from rietx.schemas.common import Provenance
from rietx.schemas.indexing import CellCandidate, IndexingResult
from rietx.schemas.plan import PlanSpec
from rietx.schemas.structure import (
    DUMMY_SPECIES,
    Atom,
    Parameter,
    is_scaffold_phase,
    lebail_scaffold,
)
from rietx.strategy.staged import resolve_plan
from rietx.viz.compare import STANDARD_BY_KEY

pytestmark = pytest.mark.xdist_group("gui-method")

TOGETHER = {"kind": "fit", "ticked": True}
CELL = {"space_group": "P 63/m", "cell": {"a": 9.37, "c": 6.88}}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return build_example("fap", tmp_path_factory.mktemp("method")).path


@pytest.fixture(scope="module")
def fitted(built, tmp_path_factory):
    """``fap`` fitted once by Rietveld with its standard's plan, which is no preset."""
    root = tmp_path_factory.mktemp("method-fitted") / "fap.rex"
    shutil.copytree(built, root)
    session = _session(root, tmp_path_factory.mktemp("method-state"))
    session.project.doc.plan = PlanSpec.from_plan(
        STANDARD_BY_KEY["fap"].build(examples_dir()).plan)
    session.project.save()
    _run(session)
    session.close()
    return root


@pytest.fixture
def opened(tmp_path):
    """A session over a private copy of a built project."""
    sessions = []

    def open_(source):
        root = tmp_path / f"p{len(sessions)}.rex"
        shutil.copytree(source, root)
        sessions.append(_session(root, tmp_path / "state"))
        return sessions[-1]

    yield open_
    for session in sessions:
        session.close()


def _session(root, state) -> GuiSession:
    return GuiSession(rx.Project.open(root), state_dir=state)


def _run(session, body=None) -> dict:
    session.run(body or {"kind": "fit", "staged": True})
    deadline = time.monotonic() + 300
    while session.run_state()["state"] != "idle":
        assert time.monotonic() < deadline, "run never returned to idle"
        time.sleep(0.02)
    record = session.run_state()["run"]
    assert record["status"] == "converged", record
    return record


def _rows(session) -> dict:
    return {r.path: r for r in session.project.parameters()}


def _switch(session, method, phase=0) -> dict:
    return session.structure_method({"phase": phase, "method": method})


def _no_esds(dumped):
    """A dumped model without its esds, which belong to the answer on screen: a
    project opens with its last fit's (WP-2437), and the next fit has its own."""
    if isinstance(dumped, dict):
        return {k: _no_esds(v) for k, v in dumped.items() if k != "stderr"}
    return [_no_esds(v) for v in dumped] if isinstance(dumped, list) else dumped


def _atoms(session) -> list[dict]:
    return [_no_esds(a.model_dump())
            for a in session.project.refinement.structure.phases[0].atoms]


def _adopt(session, **body) -> dict:
    """Adopt a hexagonal P cell near fluorapatite's from a stubbed answer."""
    with session._cond:
        session._index_result = IndexingResult(
            candidates=[CellCandidate(
                cell=(9.3717, 9.3717, 6.8858, 90.0, 90.0, 120.0),
                cell_esd=(1e-4, 1e-4, 1e-4, 0.0, 0.0, 0.0),
                system="hexagonal", centring="P", lattice_group="P 6/m m m",
                volume=523.7, n_indexed=20, n_lines=20, confidence="high",
                confidence_caveats=[])],
            engines_run=["dichotomy"], systems_searched=["hexagonal"],
            validated=True, wavelength=1.5406, n_usable_lines=20,
            provenance=Provenance(package_version=_VERSION,
                                  created_utc="2026-12-19T00:00:00Z"))
    return session.index_adopt({"candidate": 0, **body})


def _state(session) -> tuple:
    """Everything a refusal must leave alone."""
    p = session.project
    return (p.refinement.snapshot().model_dump_json(), p.refinement._head_id,
            len(p.history), p.doc.model_dump_json(),
            (p.path / "project.json").read_text(encoding="utf-8"))


def _refused(call, *, code=None, status=None, where=None) -> GuiError:
    with pytest.raises(GuiError) as caught:
        call()
    if code is not None:
        assert caught.value.code == code
    if status is not None:
        assert caught.value.status == status
    if where is not None:
        assert caught.value.where == where
    return caught.value


def _preset(name, mode, geometry) -> PlanSpec:
    return PlanSpec.from_plan(resolve_plan(name, mode, geometry))


# ----------------------------------------------------------------------
# the placeholder
# ----------------------------------------------------------------------
def test_the_placeholder_is_told_from_a_one_carbon_structure():
    scaffold = lebail_scaffold("F d -3 m", [3.567] * 3 + [90.0] * 3).phases[0]
    assert is_scaffold_phase(scaffold)

    def atom(**kw):
        return Atom(**{"label": "X", "species": DUMMY_SPECIES,
                       **{k: Parameter(value=0.0) for k in "xyz"}, **kw})

    for atoms in ([atom(label="C1")], [atom(species="Si")],
                  [atom(x=Parameter(value=0.125))], [atom(), atom(label="C2")]):
        assert not is_scaffold_phase(scaffold.model_copy(update={"atoms": atoms}))


# ----------------------------------------------------------------------
# the round trip
# ----------------------------------------------------------------------
def test_a_round_trip_moves_no_atom_and_returns_to_the_rietveld_answer(opened, fitted):
    """Acceptance 1 and 2.  ``fitted`` stores an edited plan, so both methods run
    it and no preset's stages move a parameter the other leaves (the 4.9 esd
    row of the WP's table).  0.1 esd is the WP's bar; 0.016 was measured."""
    session = opened(fitted)
    first = _rows(session)
    esd = session.project.history[session.project.refinement._head_id].metrics.stderr
    atoms, plan = _atoms(session), session.project.doc.plan
    ticked = {p for p, r in first.items() if r.free
              and (".atoms." in p or p == "phases.0.scale")}
    assert len(ticked) == 8

    out = _switch(session, "pawley")
    assert out["changed"] and out["ticks"] == [] and out["plan"] is None
    assert session.project_doc()["method"] == "pawley"
    assert session.project.doc.mode == "rietveld"
    _run(session)
    assert _atoms(session) == atoms
    assert not any(_rows(session)[p].free for p in ticked)

    out = _switch(session, "rietveld")
    assert out["restored_from"] is None and set(out["ticks"]) == ticked
    assert _atoms(session) == atoms
    assert {p for p, r in _rows(session).items() if r.free} >= ticked
    # the Together run refines exactly the ticked rows
    assert _run(session, TOGETHER)["moves"]["n_free"] == sum(
        r.free for r in first.values())
    _run(session)
    assert session.project.doc.plan == plan
    second = _rows(session)
    gaps = {p: abs(second[p].value - r.value) / esd[p]
            for p, r in first.items() if esd.get(p)}
    assert len(gaps) >= 20
    assert max(gaps.values()) < 0.1, max(gaps, key=gaps.get)


def test_a_switch_with_the_ticks_still_on_commits_one_node(opened, fitted):
    session = opened(fitted)
    n = len(session.project.history)
    free = session.params()["n_free"]
    _switch(session, "pawley")
    # the stored ticks stay, and no count calls them free
    assert _rows(session)["phases.0.scale"].free
    assert session.params()["n_free"] == free - 8
    out = _switch(session, "rietveld")
    assert out["ticks"] == [] and len(session.project.history) == n + 2
    # already there: no node, and the answer says so
    again = _switch(session, "rietveld")
    assert again["changed"] is False and again["node_id"] is None
    assert len(session.project.history) == n + 2


def test_clearing_a_box_a_plan_ticked_stops_the_row_refining(opened, fitted):
    """The plan freed it and nobody set it, so ``None`` alone changed nothing."""
    session = opened(fitted)
    path = "phases.0.cell.a"
    row = _rows(session)[path]
    assert row.free and row.vary is None
    n = len(session.project.history)
    changed = session.params_patch({"vary": {path: False}})["changed"]
    assert changed["vary"][path]
    row = _rows(session)[path]
    assert not row.free and row.vary is None     # left to the plan, not fixed
    assert len(session.project.history) == n + 1
    _run(session, TOGETHER)
    assert not _rows(session)[path].free


def test_clearing_a_filters_boxes_leaves_a_padlocked_row_fixed(opened, fitted):
    session = opened(fitted)
    ref, path = session.project.refinement, "phases.0.cell.a"
    ref.hold(path)
    changed = session.params_patch({"vary": {"phases.*": False}})["changed"]
    assert "phases.0.scale" in changed["vary"]["phases.*"]
    assert path not in changed["vary"]["phases.*"]
    row = _rows(session)[path]
    assert row.vary is False and row.held


def test_a_row_held_since_is_not_ticked_again(opened, fitted):
    session = opened(fitted)
    ref = session.project.refinement
    _switch(session, "pawley")
    # untick the displacements and leave them to the plan, then fix one
    # (WP-2341: ``False`` is a fix, so a row unticked but not fixed is one
    # set ``False`` and back to ``None``)
    ref.set_vary("phases.0.atoms.*.biso", False)
    ref.set_vary("phases.0.atoms.*.biso", None)
    ref.hold("phases.0.atoms.CA1.biso")
    out = _switch(session, "rietveld")
    assert out["ticks"] == sorted(
        f"phases.0.atoms.{a.label}.biso" for a in ref.structure.phases[0].atoms[1:])


# ----------------------------------------------------------------------
# after an Adopt
# ----------------------------------------------------------------------
def test_switching_back_after_an_adopt_restores_the_structure(opened, fitted):
    """Acceptance 3: the seven atoms, their cell and their ticks."""
    session = opened(fitted)
    ref = session.project.refinement
    before, source = ref.structure.model_copy(deep=True), ref._head_id
    ticked = {p for p, r in _rows(session).items()
              if r.free and p.startswith("phases.")}
    adopted = _adopt(session)
    assert adopted["mode"] == "pawley"
    assert session.project.doc.mode == "rietveld"
    assert ref.structure.phases[0].intensities == "pawley"
    _run(session, TOGETHER)     # fits as Pawley, its placeholder held
    instrument = ref.instrument.model_dump()

    arm = session.structure()["methods"][0]
    assert arm["method"] == "pawley"
    assert arm["choices"]["rietveld"] == {
        "available": True, "reason": None, "restores_from": source}
    out = _switch(session, "rietveld")
    assert out["restored_from"] == source
    assert source in session.project.history[
        session.project.history[out["node_id"]].parent].label
    assert _no_esds(ref.structure.model_dump()) == _no_esds(before.model_dump())
    assert ref.instrument.model_dump() == instrument
    assert {p for p, r in _rows(session).items()
            if r.free and p.startswith("phases.")} >= ticked


def test_a_phase_added_after_the_adopt_stays_when_the_structure_returns(
        opened, built):
    session = opened(built)
    ref = session.project.refinement
    other = ref.structure.phases[0].model_copy(update={"name": "added"}, deep=True)
    other.cell.c.value = 7.0
    _adopt(session)
    now = ref.structure.model_copy(deep=True)
    now.phases.append(other)
    session.structure_patch({"structure": now.model_dump(mode="json")})
    assert _switch(session, "rietveld")["restored_from"] == "n0000"
    phases = ref.structure.phases
    assert [len(ph.atoms) for ph in phases] == [7, 7]
    assert phases[1].name == "added" and phases[1].cell.c.value == 7.0


def test_undoing_an_adopt_gives_a_project_that_fits_by_rietveld(opened, fitted):
    session = opened(fitted)
    head = session.project.refinement._head_id
    _adopt(session)
    session.history_checkout({"node_id": head})
    assert session.project_doc()["method"] == "rietveld"
    assert len(_atoms(session)) == 7
    record = _run(session, TOGETHER)
    assert record["rwp"] < 0.1 and not record["moves"]["intensities"]


def test_a_phase_marked_pawley_before_the_adopt_comes_back_as_rietveld(opened, fitted):
    session = opened(fitted)
    ticked = {p for p, r in _rows(session).items() if r.vary and ".atoms." in p}
    _switch(session, "pawley")
    session.project.refinement.set_vary("phases.0.atoms.*.biso", False)
    marked = session.project.refinement._head_id
    _adopt(session)
    out = _switch(session, "rietveld")
    assert out["restored_from"] == marked
    assert session.project.refinement.structure.phases[0].intensities == "structure"
    assert set(out["ticks"]) >= ticked


def test_a_cell_with_no_structure_in_its_history_is_greyed_and_refused(
        opened, built, tmp_path):
    """Design point 6.  The root of a pattern-only project has no phase at all,
    which is no structure to restore either."""
    session = opened(built)
    pattern = session.project.path / session.project.data_ref.filename
    instrument = session.project.refinement.instrument.model_dump(mode="json")
    for name, structure in (("typed", CELL), ("blank", None)):
        session.project_new({"path": str(tmp_path / f"{name}.rex"),
                             "pattern": str(pattern), "structure": structure,
                             "instrument": instrument, "mode": "pawley"})
        doc = session.project_doc()
        assert doc["method"] == "pawley"
        # with no phase to carry the mark the choice stays the document's
        assert doc["doc"]["mode"] == ("rietveld" if structure else "pawley")
        if structure is None:
            _adopt(session)
            assert session.project.doc.mode == "rietveld"
        arm = session.structure()["methods"][0]["choices"]
        assert arm["rietveld"] == {"available": False, "restores_from": None,
                                   "reason": method_mod.NO_ATOMS}
        assert arm["pawley"]["available"]
        before = _state(session)
        _refused(lambda: _switch(session, "rietveld"), status=409, code="NO_ATOMS")
        assert _state(session) == before


# ----------------------------------------------------------------------
# no Rietveld fit of the placeholder
# ----------------------------------------------------------------------
def test_no_route_fits_the_placeholder_by_rietveld(opened, built):
    """Acceptance 4: the settings route, the Text tab and every run kind."""
    session = opened(built)
    _adopt(session, mode="lebail")
    assert session.project.doc.mode == "lebail"
    before = _state(session)
    refusal = _refused(lambda: session.project_patch({"mode": "rietveld"}),
                       where=["mode"])
    assert "no atoms" in refusal.message
    text = session.textdoc()["text"]
    line = next(k for k, t in enumerate(text.splitlines(), 1) if t == "mode lebail")
    refusal = _refused(lambda: session.textdoc_put(
        {"text": text.replace("\nmode lebail\n", "\nmode rietveld\n")}),
        code="TEXTDOC_INVALID")
    assert [d["line"] for d in refusal.details] == [line]
    assert "no atoms" in refusal.details[0]["message"]
    assert _state(session) == before

    session.project.doc.mode = "rietveld"   # an older project, or a checkout
    for kind in ("fit", "stage", "series", "series_first"):
        _refused(lambda k=kind: session.run({"kind": k, **(
            {"stage": {"name": "cycle", "turn_on": []}} if k == "stage" else {})}), code="NO_ATOMS")
    # the switch is the way out: its structure is in the history
    assert _switch(session, "rietveld")["restored_from"] == "n0000"


def test_le_bail_is_refused_at_the_setting_once_a_phase_is_marked(opened, built):
    session = opened(built)
    _switch(session, "pawley")
    before = _state(session)
    refusal = _refused(lambda: session.project_patch({"mode": "lebail"}),
                       where=["mode"])
    assert "do not mix" in refusal.message and "fit(" not in refusal.message
    _refused(lambda: session.textdoc_put({"text": session.textdoc()["text"].replace(
        "\nmode rietveld\n", "\nmode lebail\n")}), code="TEXTDOC_INVALID")
    assert _state(session) == before
    session.project_patch({"mode": "rietveld"})     # what it already is
    assert session.project.doc.mode == "rietveld" and _state(session)[:3] == before[:3]


def test_a_le_bail_project_greys_both_and_a_checkout_never_strands_it(opened, built):
    session = opened(built)
    _adopt(session)
    marked = session.project.refinement._head_id
    _adopt(session, mode="lebail")
    arm = session.structure()["methods"][0]
    assert arm["method"] == "lebail"
    for wanted in method_mod.METHODS:
        assert arm["choices"][wanted]["reason"]
        _refused(lambda w=wanted: _switch(session, w), status=409,
                 code="METHOD_UNAVAILABLE")
    # the marked phase cannot be read under Le Bail, so the mode follows it
    session.history_checkout({"node_id": marked})
    assert session.project.doc.mode == "rietveld"
    assert session.project_doc()["method"] == "pawley"
    assert session.params()["parameters"]


# ----------------------------------------------------------------------
# a project stored in the whole-fit mode
# ----------------------------------------------------------------------
def test_a_project_stored_in_pawley_mode_is_converted_by_its_first_switch(
        opened, fitted):
    session = opened(fitted)
    session.project_patch({"mode": "pawley"})
    tree = session.project.history
    head = session.project.refinement._head_id
    assert _switch(session, "pawley")["changed"] is False
    out = _switch(session, "rietveld")
    node = tree[out["node_id"]]
    converted = tree[node.parent]
    assert converted.parent == head
    assert [ph.intensities for ph in converted.state.structure.phases] == ["pawley"]
    assert session.project.doc.mode == "rietveld"
    assert session.project_doc()["method"] == "rietveld"
    # one undo lands on all phases Pawley
    session.history_checkout({"node_id": converted.id})
    assert session.project_doc()["method"] == "pawley"


def test_an_adopt_over_a_stored_pawley_project_can_be_undone(opened, built):
    session = opened(built)
    session.project_patch({"mode": "pawley"})
    out = _adopt(session)
    assert session.project.doc.mode == "rietveld"
    session.history_checkout(
        {"node_id": session.project.history[out["node_id"]].parent})
    assert session.project_doc()["method"] == "pawley" and len(_atoms(session)) == 7


# ----------------------------------------------------------------------
# the stored plan
# ----------------------------------------------------------------------
def test_a_stored_preset_follows_the_method_and_an_edited_plan_does_not(opened, built):
    session = opened(built)
    p = session.project
    geometry = p.refinement.instrument.geometry.kind
    rietveld = _preset("mccusker_default", "rietveld", geometry)
    pawley = _preset("mccusker_default", "pawley", geometry)
    assert rietveld != pawley

    session.plan_put({"preset": "mccusker_default"})
    root = p.refinement._head_id
    assert p.doc.plan == rietveld
    assert _switch(session, "pawley")["plan"] == session.plan()["preset"]
    assert p.doc.plan == pawley and session.plan()["mode"] == "pawley"
    assert "\nplan custom" not in session.textdoc()["text"]
    # a checkout, an Adopt, a mode edit and the Text tab each carry it
    out = session.history_checkout({"node_id": root})
    assert p.doc.plan == rietveld and out["plan"] == "mccusker_default"
    assert _adopt(session)["plan"] and p.doc.plan == pawley
    session.history_checkout({"node_id": root})
    session.project_patch({"mode": "pawley"})
    assert p.doc.plan == pawley
    text = session.textdoc()["text"]
    session.textdoc_put({"text": text.replace("\nmode pawley\n", "\nmode rietveld\n")})
    assert p.doc.plan == rietveld
    # on disk too, since the next open reads it there
    stored = json.loads((p.path / "project.json").read_text(encoding="utf-8"))
    assert PlanSpec.model_validate(stored["plan"]) == rietveld

    edited = rietveld.model_copy(update={"stages": rietveld.stages[:-1]})
    for plan in (edited, None):
        p.doc.plan = plan
        assert _switch(session, "pawley")["plan"] is None
        assert p.doc.plan == plan
        assert _switch(session, "rietveld")["plan"] is None
        assert p.doc.plan == plan


def test_the_rietveld_preset_comes_back_with_the_method(opened, built):
    """Pawley has one preset of its own, so the Rietveld one is put aside."""
    session = opened(built)
    p = session.project
    session.plan_put({"preset": "mccusker_structural"})
    root, stored = p.refinement._head_id, p.doc.plan
    for back in (lambda: _switch(session, "rietveld"),
                 lambda: session.history_checkout({"node_id": root})):
        assert _switch(session, "pawley")["plan"] is not None
        assert p.doc.plan == _preset("mccusker_default", "pawley",
                                     p.refinement.instrument.geometry.kind)
        assert back()["plan"] == "mccusker_structural"
        assert p.doc.plan == stored and method_mod.PLAN_KEY not in p.doc.ui


def test_a_new_pawley_project_expands_its_plan_for_pawley(opened, built, tmp_path):
    session = opened(built)
    pattern = session.project.path / session.project.data_ref.filename
    instrument = session.project.refinement.instrument
    session.project_new({
        "path": str(tmp_path / "typed.rex"), "pattern": str(pattern),
        "structure": CELL, "instrument": instrument.model_dump(mode="json"),
        "mode": "pawley", "plan": "mccusker_default"})
    p = session.project
    assert p.doc.mode == "rietveld"
    assert p.doc.plan == _preset("mccusker_default", "pawley", instrument.geometry.kind)
    # a second cell goes over the first as it did in the whole-fit mode
    session.structure_patch({"structure": {**CELL, "name": "other"}})
    assert session.project_doc()["method"] == "pawley"


# ----------------------------------------------------------------------
# the wire
# ----------------------------------------------------------------------
def test_the_text_says_which_phase_is_pawley_and_refuses_an_edit_of_it(opened, built):
    session = opened(built)
    assert "intensities" not in session.textdoc()["text"]
    _switch(session, "pawley")
    text = session.textdoc()["text"]
    line, header = next((n, t) for n, t in enumerate(text.splitlines(), 1)
                        if t.startswith("phase 0 "))
    assert '"  intensities pawley' in header
    before = _state(session)
    session.textdoc_put({"text": text})                 # untouched: no change
    # left out is no opinion, as with every annotation
    session.textdoc_put({"text": text.replace("  intensities pawley", "")})
    assert _state(session)[:3] == before[:3]
    refusal = _refused(lambda: session.textdoc_put({"text": text.replace(
        "intensities pawley", "intensities structure")}), code="TEXTDOC_INVALID")
    assert refusal.details[0]["line"] == line
    assert "/api/structure/method" in refusal.details[0]["message"]


@pytest.mark.parametrize("name", ['5" pellet', "a intensities pawley", "a # b"])
def test_an_odd_phase_name_leaves_the_pawley_header_readable(opened, built, name):
    """An odd quote keeps the header's comment on the line, and the method was
    then read with it, so no edit of the text could be applied."""
    session = opened(built)
    ref = session.project.refinement
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].name = name
    ref.edit(structure=structure)
    session.structure_method({"phase": 0, "method": "pawley"})
    delta, errors = td.changes(td.parse(td.render(session.project)), session.project)
    assert errors == [] and delta.is_empty()


def test_one_phase_of_two_is_mixed_and_keeps_the_rietveld_plan(opened, built):
    session = opened(built)
    two = session.project.refinement.structure.model_copy(deep=True)
    two.phases.append(two.phases[0].model_copy(update={"name": "second"}, deep=True))
    session.structure_patch({"structure": two.model_dump(mode="json")})
    session.plan_put({"preset": "mccusker_default"})
    plan = session.project.doc.plan
    assert _switch(session, "pawley", phase=1)["plan"] is None
    assert session.project_doc()["method"] == "mixed"
    assert session.project.doc.plan == plan and session.plan()["mode"] == "rietveld"
    assert [m["method"] for m in session.structure()["methods"]] == [
        "rietveld", "pawley"]


def test_an_export_asks_the_phases_for_atoms(opened, built, tmp_path):
    session = opened(built)
    _switch(session, "pawley")      # its own atoms, held: there is one to write
    session.export("gsas2", {"preview": True})
    _adopt(session)
    refusal = _refused(lambda: session.export("gsas2", {"preview": True}),
                       code="EXPORT_UNAVAILABLE", status=409)
    assert "'indexed'" in refusal.message
    # the drawing keeps the cell, and leaves the placeholder out
    drawn = session.structure3d(0)
    assert drawn["atoms"] == [] and drawn["edges"]
    assert drawn["note"] == "No atoms"
    # extracted intensities are the phase's own, and its atom still is not
    phases = session.project.refinement.structure.phases
    phases[-1] = phases[-1].model_copy(update={"intensities": "extracted"})
    _refused(lambda: session.export("gsas2", {"preview": True}),
             code="EXPORT_UNAVAILABLE", status=409)


def test_a_refusal_part_way_leaves_everything_as_it_was(opened, fitted, monkeypatch):
    """The verbs run on a copy first, so one that refuses after the edit
    commits nothing, and neither the conversion nor the mode is written."""
    from rietx.refine import Refinement

    session = opened(fitted)
    session.project_patch({"mode": "pawley"})
    # unticked and left to the plan, so the switch back ticks it again
    # (WP-2341: ``False`` alone would fix it, and a fixed row is not ticked)
    session.project.refinement.set_vary("phases.0.scale", False)
    session.project.refinement.set_vary("phases.0.scale", None)
    before = _state(session)

    def refuse(self, *a, **k):
        raise ValueError("refused for the test")

    monkeypatch.setattr(Refinement, "_free_again", refuse)
    monkeypatch.setattr(method_mod, "ticks", lambda *a, **k: ["phases.0.scale"])
    _refused(lambda: _switch(session, "rietveld"), where=["phases.0.scale"])
    assert _state(session) == before


def test_the_route_refuses_mid_run_before_it_reads_the_body(opened, built):
    session = opened(built)
    route = ROUTES[("POST", "/api/structure/method")]
    for body, where in (({"phase": 0}, ["method"]), ({"method": "pawley"}, ["phase"]),
                        ({"phase": 0, "method": "lebail"}, ["method"]),
                        ({"phase": True, "method": "pawley"}, ["phase"])):
        _refused(lambda b=body: route(session, {}, b), status=400, where=where)
    _refused(lambda: route(session, {}, {"phase": 4, "method": "pawley"}), status=404)
    before = _state(session)
    session._state = "running"
    try:
        _refused(lambda: route(session, {}, {}), status=409, code="RUN_IN_FLIGHT")
        assert session.structure()["methods"]   # a read stays open
    finally:
        session._state = "idle"
    assert _state(session) == before
    out = route(session, {}, {"phase": 0, "method": "pawley"})
    assert out["api_call"] == "session.set_phase_method(0, 'pawley')"


def test_the_structure_route_names_the_placeholder_and_no_other_atom(opened, built):
    """The Parameters panel leaves the rows under these paths out (WP-2004)."""
    session = opened(built)
    assert session.structure()["placeholders"] == []
    _adopt(session)
    n = len(session.project.refinement.structure.phases)
    assert session.structure()["placeholders"] == [f"phases.{n - 1}.atoms.X"]


def test_a_stored_preset_follows_the_geometry_and_an_edited_plan_does_not(opened, built):
    """#1409 item 7: a Rietveld preset stored on a flat plate frees the specimen
    displacement, and on a capillary the zero.  Left as stored it fits the other
    geometry's offset: 145 ppm on this specimen's cell, 20 of its esds."""
    session = opened(built)
    p = session.project
    flat = _preset("mccusker_default", "rietveld", "bragg_brentano")
    capillary = _preset("mccusker_default", "rietveld", "debye_scherrer")
    assert flat != capillary

    def set_geometry(**geometry):
        body = p.refinement.instrument.model_dump(mode="json")
        body["geometry"] = geometry
        return session.instrument_patch({"instrument": body})["plan"]

    session.plan_put({"preset": "mccusker_default"})
    root = p.refinement._head_id
    assert p.refinement.instrument.geometry.kind == "bragg_brentano"
    assert p.doc.plan == flat
    assert set_geometry(kind="debye_scherrer") == "mccusker_default"
    assert p.doc.plan == capillary
    assert session.plan()["preset"] == "mccusker_default"
    stored = json.loads((p.path / "project.json").read_text(encoding="utf-8"))
    assert PlanSpec.model_validate(stored["plan"]) == capillary
    # a checkout across the edit takes the plan back with the geometry
    session.history_checkout({"node_id": root})
    assert p.doc.plan == flat

    edited = flat.model_copy(update={"stages": flat.stages[:-1]})
    for plan in (edited, None):
        p.doc.plan = plan
        assert set_geometry(kind="debye_scherrer") is None
        assert p.doc.plan == plan
        session.history_checkout({"node_id": root})
        assert p.doc.plan == plan


@pytest.mark.parametrize("before, after", [("bragg_brentano", "debye_scherrer"),
                                           ("debye_scherrer", "bragg_brentano")])
def test_a_geometry_change_keeps_the_preset_a_switch_back_returns_to(
        opened, built, before, after):
    """The Rietveld preset a Pawley switch set aside survives a geometry change,
    and comes back expanded for the new geometry."""
    session = opened(built)
    p = session.project
    radius = p.refinement.instrument.geometry.goniometer_radius_mm

    def set_geometry(kind):
        body = p.refinement.instrument.model_dump(mode="json")
        body["geometry"] = {"kind": kind, "goniometer_radius_mm": radius}
        session.instrument_patch({"instrument": body})

    set_geometry(before)
    session.plan_put({"preset": "mccusker_structural"})
    _switch(session, "pawley")
    set_geometry(after)
    assert p.doc.plan == _preset("mccusker_default", "pawley", after)
    assert p.doc.ui[method_mod.PLAN_KEY] == "mccusker_structural"
    _switch(session, "rietveld")
    assert p.doc.plan == _preset("mccusker_structural", "rietveld", after)
