"""A project 1.14.0 saved, whose paths count atoms, opens on their labels and fits as it did (WP-2140).

Up to 1.14.0 a parameter's path held its atom's place in the list, ``phases.0.atoms.4.biso``.  It now holds the
atom's label.  The fixture ``tests/data/stored_1_14_0_atom_places/`` was written by the source tree of tag ``v1.14.0``
(``tests/data/README.md`` says how): PbSO₄ with a tie, a hold, a value restraint and two stages, and between the
stages an edit that moves O5 from the end of the list to its front, so every place after it means another atom.
``expected.json`` is what 1.14.0 itself held at each node, and what its fit of the saved plan gave.
"""
from __future__ import annotations

import importlib
import json
import re
import shutil
import warnings
from pathlib import Path

import pytest

import rietx as rx
from rietx.gui import recovery, textdoc
from rietx.gui.session import GuiSession
from rietx.schemas.migrate import ATOM_PATH_READ_POINTS, AtomNumbering

pytestmark = pytest.mark.xdist_group("stored-atom-places")

FIXTURE = Path(__file__).parent / "data" / "stored_1_14_0_atom_places"
EXPECTED = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
#: The nodes 1.14.0 wrote, as stored.
STORED = [r["node"] for r in map(json.loads, (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines())
          if r["record"] == "node"]


def _named(path: str, labels: list[list[str]]) -> str:
    """The path as this release writes it, worked out here and not by the reader under test."""
    return re.sub(r"^phases\.(\d+)\.atoms\.(\d+)(?=\.)",
                  lambda m: f"phases.{m[1]}.atoms.{labels[int(m[1])][int(m[2])]}", path)


@pytest.fixture()
def stored(tmp_path) -> Path:
    path = tmp_path / FIXTURE.name          # the text document quotes the folder
    shutil.copytree(FIXTURE, path)
    return path


@pytest.fixture()
def project(stored) -> rx.Project:
    return rx.Project.open(stored)


def test_the_fixture_counts_its_atoms():
    """Guard on the fixture: it holds places, in each kind of reference, on both sides of the reorder."""
    text = json.dumps(STORED)
    assert not re.search(r"atoms\.(Pb1|S2|O\d)", text)
    assert [n["action"]["kind"] for n in STORED] == [
        "root", "set_tie", "set_hold", "set_value", "stage", "edit_model", "stage"]
    before, after = (EXPECTED["nodes"][n]["labels"][0] for n in ("n0004", "n0005"))
    assert before == ["Pb1", "S2", "O3", "O4", "O5"] and after == ["O5", "Pb1", "S2", "O3", "O4"]


def test_every_node_opens_with_its_paths_on_its_own_atoms(project):
    """Value by value against what 1.14.0 held: a node is read against its own list, never the head's."""
    nodes = project.refinement.history.nodes
    assert list(nodes) == list(EXPECTED["nodes"])
    for node_id, old in EXPECTED["nodes"].items():
        state, labels = nodes[node_id].state, old["labels"]
        assert [[a.label for a in p.atoms] for p in state.structure.phases] == labels
        assert state.free_paths == [_named(p, labels) for p in old["free_paths"]]
        assert state.holds == [_named(p, labels) for p in old["holds"]]
        assert ({k: [t[0] for t in v.terms] for k, v in state.ties.items()}
                == {_named(k, labels): [_named(t, labels) for t in v] for k, v in old["ties"].items()})
        assert {f"{i}.{a.label}.{k}": getattr(a, k).value for i, p in enumerate(state.structure.phases)
                for a in p.atoms for k in ("x", "y", "z", "occ", "biso")} == old["values"]
        value, bond = state.structure.phases[0].restraints
        assert value.path == "phases.0.atoms.O5.biso" and (bond.atom_i, bond.atom_j) == ("S2", "O3")


def test_a_recorded_step_reads_the_atoms_it_started_from(project):
    """A stage's globs count the list its parent held.  ``[14]`` matched S2 and O5 there, and ``O*`` nothing."""
    nodes = project.refinement.history.nodes
    assert nodes["n0004"].action.turn_on == [
        "phases.*.scale", "instrument.background.*", "phases.0.atoms.O3.biso",
        "phases.0.atoms.S2.biso", "phases.0.atoms.O5.biso"]
    assert nodes["n0006"].action.turn_on == [
        "phases.*.cell.*", "phases.0.atoms.O5.dof.*", "phases.0.atoms.O4.biso", "phases.0.atoms.O3.biso"]


def test_the_saved_plan_reads_the_heads_atoms_and_names_what_it_drops(project):
    """``atoms.O*`` reached nothing while a place stood there.  It would reach four oxygens now, so it goes, and
    one note says so."""
    assert [s.turn_on for s in project.doc.plan.stages] == [
        ["phases.*.scale", "instrument.background.*"],
        ["phases.0.atoms.O5.biso", "phases.0.atoms.O3.biso"],
        ["phases.0.atoms.O5.dof.*", "phases.0.atoms.Pb1.dof.*"],
        ["phases.*.cell.*"]]
    notes = [d for d in project.history_diagnostics if d.code == "HISTORY_ATOM_REFERENCES_KEPT"]
    assert len(notes) == 2 and all("phases.0.atoms.O*.occ" in d.message for d in notes)
    assert any("plan" in d.message for d in notes)


def test_a_stored_place_past_the_end_is_kept_and_named(stored):
    """It reached nothing in 1.14.0 and reaches nothing now, and the fit from it runs."""
    log = stored / "history.jsonl"
    text = log.read_bytes()
    assert b'"phases.0.atoms.4.biso"' in text
    log.write_bytes(text.replace(b'"phases.0.atoms.4.biso"', b'"phases.0.atoms.44.biso"'))
    project = rx.Project.open(stored)
    note, = (d for d in project.history_diagnostics if "past the end" in d.message)
    assert note.code == "HISTORY_ATOM_REFERENCES_KEPT" and "phases.0.atoms.44.biso" in note.message
    assert project.refinement.history.head is not None


def test_a_family_pattern_is_kept_beside_an_atom_of_its_name():
    """``*`` crosses a dot, so the cell's pattern meets the atom's rows too.  It freed the cell and still does."""
    lost = []
    count = AtomNumbering([["Na1", "cell"]])
    assert count.globs(["phases.*.cell.*", "phases.0.atoms.c*.occ"], places=True, lost=lost) == ["phases.*.cell.*"]
    assert lost == ["phases.0.atoms.c*.occ"]


def test_opening_writes_nothing(stored):
    before = {p.name: p.read_bytes() for p in stored.iterdir() if p.is_file()}
    rx.Project.open(stored)
    assert {p.name: p.read_bytes() for p in stored.iterdir() if p.is_file()} == before


def _globs(project) -> list[list[str]]:
    return [stage.turn_on for stage in project.doc.plan.stages]


@pytest.mark.parametrize("saves", [True, False])
def test_the_plan_keeps_its_atoms_after_the_first_step_taken_here(stored, saves):
    """The file is read once against the step it counted.  A step that reorders the atoms comes
    after it, so the file goes onto labels before that step does, whether or not the person saves."""
    project = rx.Project.open(stored)
    read = _globs(project)
    if saves:
        project.save()
        assert _globs(rx.Project.open(stored)) == read       # a label is not read as a place
    project.doc.two_theta_limits = (20.0, 60.0)              # settings nobody saved stay unsaved
    structure = project.refinement.structure.model_copy(deep=True)
    structure.phases[0].atoms.reverse()
    project.refinement.edit(structure=structure)
    again = rx.Project.open(stored)
    assert _globs(again) == read
    assert again.doc.two_theta_limits != (20.0, 60.0)
    assert again.doc.format_version == "1.8"


def test_the_fit_from_its_head_is_the_fit_1_14_0_ran(project):
    """The same parameters freed in the same order, and the same answer.  On the machine that wrote the fixture the
    Rwp is equal to the last bit.  Another platform's maths library moves the last figures, so an esd is the ruler."""
    old = EXPECTED["refit"]
    result = project.fit(plan=project.doc.plan)
    assert {s.name: s.freed for s in result.stages} == {
        name: [_named(p, old["labels"]) for p in freed] for name, freed in old["freed"].items()}
    assert result.statistics.rwp == pytest.approx(old["rwp"], rel=1e-6)
    new = {p.path: (p.value, p.stderr) for p in result.parameters}
    assert list(new) == [_named(p, old["labels"]) for p in old["parameters"]]
    for path, (value, stderr) in old["parameters"].items():
        got = new[_named(path, old["labels"])]
        assert got[0] == pytest.approx(value, abs=0.01 * (stderr or 1e-6)), path


def test_a_text_document_1_14_0_wrote_changes_nothing(project):
    """Its rows count atoms.  Read against the same project it holds no edit, and an edit in it lands on the atom
    the row was about."""
    text = (FIXTURE / "saved.rxt").read_text(encoding="utf-8")
    assert text.startswith("rxt 1\n") and "\n  atoms.0.biso" in text
    delta, errors = textdoc.changes(textdoc.parse(text), project)
    assert errors == [] and delta.is_empty()
    row = next(line for line in text.splitlines() if line.startswith("  atoms.0.occ"))
    edited = text.replace(row, re.sub(r"(atoms\.0\.occ\s+@?\s*)\S+", r"\g<1>0.5", row))
    delta, errors = textdoc.changes(textdoc.parse(edited), project)
    assert errors == [] and list(delta.values) == ["phases.0.atoms.O5.occ"]


def test_a_document_of_this_version_refuses_a_counted_row(project):
    text = textdoc.render(project).replace("atoms.O5.biso", "atoms.0.biso")
    assert text.startswith(f"rxt {textdoc.FORMAT_VERSION}\n")
    _, errors = textdoc.changes(textdoc.parse(text), project)
    assert any("atoms.O5.biso" in e.message for e in errors)


def test_a_recovery_copy_of_version_1_comes_back_on_labels(stored, tmp_path):
    """The edits were made against the node the copy names, so they are read against that node's atoms: place 4 was
    O5 at n0004 and is O4 at the head."""
    state = tmp_path / "state"
    draft = {"params": {"values": {"phases.0.atoms.4.biso": 0.7}, "vary": {"phases.0.atoms.*.dof.*": True}},
             "plan": {"stages": [{"name": "s", "turn_on": ["phases.0.atoms.0.biso", "phases.0.atoms.[1].biso"]}]}}
    for head, names in (("n0004", ("O5", "Pb1", "S2")), ("n0006", ("O4", "O5", "Pb1"))):
        recovery.write(state, stored, draft, head)
        target = recovery.path_for(state, stored)
        record = json.loads(target.read_text(encoding="utf-8"))
        assert record["version"] == 2
        target.write_text(json.dumps({**record, "version": 1}), encoding="utf-8")
        session = GuiSession(state_dir=state)
        session.project_open({"path": str(stored)})
        got = session.recovery()["draft"]
        assert got["params"] == {"values": {f"phases.0.atoms.{names[0]}.biso": 0.7},
                                 "vary": {"phases.0.atoms.*.dof.*": True}}
        assert got["plan"]["stages"][0]["turn_on"] == [
            f"phases.0.atoms.{name}.biso" for name in names[1:]]
        session.project_close()


def test_each_read_point_named_is_a_reader_that_exists():
    """``ATOM_PATH_READ_POINTS`` is a claim, so each name resolves."""
    for dotted in ATOM_PATH_READ_POINTS:
        parts = dotted.split(".")
        for i in range(len(parts), 0, -1):
            try:
                target = importlib.import_module(".".join(parts[:i]))
            except ModuleNotFoundError:
                continue
            for part in parts[i:]:
                target = getattr(target, part)
            assert callable(target), dotted
            break
        else:
            raise AssertionError(f"no importable module in {dotted}")


def test_the_document_1_14_0_drew_at_each_step_changes_nothing(project):
    """``documents.json`` is 1.14.0's own text at each step.  Its ``@`` before the first fit is a flag no ``fit()``
    read, and its ``held`` stands on rows this release does not hold one by one, so neither acts.  The plan numbers
    atoms, and before the edit at n0005 a number meant another atom than in the saved plan, so there the document
    does ask for its own."""
    documents = json.loads((FIXTURE / "documents.json").read_text(encoding="utf-8"))
    assert list(documents) == list(EXPECTED["nodes"])
    assert " @ " in documents["n0000"] and "  held" in documents["n0003"]
    for node_id, text in documents.items():
        project.refinement.checkout(node_id)
        steps = len(project.history.nodes)
        delta, errors = textdoc.changes(textdoc.parse(text), project)
        assert (delta.plan is not None) == (node_id < "n0005")
        delta.plan = None
        assert errors == [] and delta.is_empty(), (node_id, delta.as_dict())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")         # ``Delta.notices``, below
            assert textdoc.apply(project, delta) == [] and len(project.history.nodes) == steps


def test_the_window_says_what_it_left_alone_before_apply(stored, tmp_path):
    """The window sends no Apply for a text that changes nothing, so the check says it."""
    session = GuiSession(state_dir=tmp_path / "state")
    session.project_open({"path": str(stored)})
    session.project.refinement.checkout("n0000")
    text = json.loads((FIXTURE / "documents.json").read_text(encoding="utf-8"))["n0000"]
    answer = session.textdoc_put({"text": text, "validate_only": True})
    assert [w for w in answer["warnings"] if "@ and held marks were not read" in w] == answer["warnings"] != []
    now = session.textdoc()["text"]
    answer = session.textdoc_put({"text": now, "validate_only": True})
    assert answer["warnings"] == [] and not answer["would_change"]
