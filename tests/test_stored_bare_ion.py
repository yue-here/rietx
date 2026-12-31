"""A project 1.14.0 saved with a bare moment ion opens, names the site, and refuses the next fit until the ion is stated.

1.14.0 read ``Moment(ion="Fe")`` as the commonest ICSD ion and stored the string as written.  This release refuses a bare
ion when a phase is built (the 2026-12-20 ruling) and no ion is picked for an old file, but "old files must always
open" (Yue's ruling of 2026-11-03, ``docs/rulings.md``): the history reader passes
:data:`~rietx.schemas.common.STORED_DOCUMENT`, the document loads with ``HISTORY_MOMENT_ION_UNSTATED``, and only a fit or
an edit that would use the bare ion is refused.  The same shape as a repeated atom label (``tests/test_unique_labels.py``).

The fixture ``tests/data/stored_1_14_0_bare_ion/`` was written by the source tree of tag ``v1.14.0``.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import rietx as rx
from rietx.history.tree import RefinementTree

pytestmark = pytest.mark.xdist_group("stored-bare-ion")

FIXTURE = Path(__file__).parent / "data" / "stored_1_14_0_bare_ion"
SCALE = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])

#: What 1.14.0's own fit said about this site (``MAGNETIC_ION_ASSUMED``), copied from that fit's result when the
#: fixture was written.  The history does not keep it, so a test that wants a record holding it adds it by hand.
NOTE_1_14_0 = ("site 'Fe' states its moment's ion as the bare 'Fe', so its form factor is Fe3+, the most common Fe "
               "oxidation state in the ICSD (57% of Fe cation reports; Fe2+ 42%; Fe4+ 1%; Fe1+ <1%; ICSD census, "
               "Ding et al. 2020). The moment depends on that pick.")


@pytest.fixture()
def project_dir(tmp_path) -> Path:
    path = tmp_path / "stored.rex"
    shutil.copytree(FIXTURE, path)
    (path / "live").mkdir()
    (path / "exports").mkdir()
    return path


def _moment_ions(structure) -> list[str]:
    return [a.moment.ion for p in structure.phases for a in p.atoms if a.moment is not None]


def test_the_fixture_is_what_1_14_0_wrote():
    """Guard on the fixture itself: its history stores the bare string, on every node."""
    nodes = [json.loads(line)["node"] for line in (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()
             if json.loads(line)["record"] == "node"]
    assert len(nodes) == 2
    for node in nodes:
        assert [a["moment"]["ion"] for a in node["state"]["structure"]["phases"][0]["atoms"]
                if a.get("moment")] == ["Fe"]


def test_a_new_phase_with_the_same_bare_ion_is_still_refused():
    """Positive control: the stored read is the only door.  The same string on a new ``Moment`` is refused."""
    from tests.test_magnetic_form_factor_range import FEF2_CELL, _rutile

    with pytest.raises(ValueError, match="'Fe' states no oxidation state"):
        _rutile("Fe", "Fe", FEF2_CELL)


def test_the_project_opens_and_one_diagnostic_names_the_site_and_the_call(project_dir):
    notes: list = []
    tree = RefinementTree.load(project_dir / "history.jsonl", diagnostics=notes)
    (note,) = [d for d in notes if d.code == "HISTORY_MOMENT_ION_UNSTATED"]
    assert note.level == "warning" and note.where == ["phases.0.atoms.Fe.moment.ion"]
    for part in ("site 'Fe'", "phases[0].atoms[0]", "the bare 'Fe'", "2 nodes", "the next fit, and every other Refinement.edit, refuses",
                 "Release 1.14.0 fitted that label as 'Fe3+'; a release before it did not read a bare label that way",
                 "'Fe3+'", "'Fe2+'", "'Fe0' for the neutral atom"):
        assert part in note.message, (part, note.message)
    assert "ref.edit(structure=copy)" in note.suggestion and "phases[0].atoms[0].moment.ion = '<ion>'" in note.suggestion
    # nothing is picked, recorded or rewritten, and the record holds no note of the ion 1.14.0 used
    assert _moment_ions(tree.nodes[tree.head].state.structure) == ["Fe"]
    assert "1.14.0 used" not in note.message
    assert [d for d in notes if d.code == "HISTORY_ATOM_REFERENCES_KEPT"] == []


def test_a_record_that_shows_the_ion_1_14_0_used_names_it_as_information_only(project_dir):
    log = project_dir / "history.jsonl"
    lines = []
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["record"] == "node" and rec["node"]["action"]["kind"] == "stage":
            rec["node"]["diagnostics"] = [{
                "level": "warning", "code": "MAGNETIC_ION_ASSUMED", "message": NOTE_1_14_0,
                "where": ["phases.0.atoms.Fe.moment.ion"], "suggestion": None}]
        lines.append(json.dumps(rec))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    notes: list = []
    tree = RefinementTree.load(log, diagnostics=notes)
    (note,) = [d for d in notes if d.code == "HISTORY_MOMENT_ION_UNSTATED"]
    assert "The ion 1.14.0 used is in the record, for information only: " + NOTE_1_14_0 in note.message
    assert _moment_ions(tree.nodes[tree.head].state.structure) == ["Fe"]


def test_the_next_fit_is_refused_naming_the_site_until_the_ion_is_stated(project_dir):
    project = rx.Project.open(project_dir)
    with pytest.raises(ValueError, match=r"phases\[0\]\.atoms\[0\] \('Fe'\): 'Fe' states no oxidation state") as err:
        project.fit(plan=SCALE)
    assert "Atom.moment.ion" in str(err.value) and "Refinement.edit" in str(err.value)
    assert "pass the corrected copy" in str(err.value)
    # refused before anything was written: the head still holds the bare string
    assert _moment_ions(project.refinement.structure) == ["Fe"]


def test_an_edit_that_keeps_the_bare_ion_is_refused(project_dir):
    ref = rx.Project.open(project_dir).refinement
    with pytest.raises(ValueError, match="the edit is refused rather than recorded: 1 moment site"):
        ref.edit(structure=ref.structure.model_copy(deep=True))


@pytest.mark.parametrize("ion", ["Fe3+", "Fe2+", "Fe0"])
def test_stating_the_ion_on_a_copy_lets_the_project_fit(project_dir, ion):
    """The call the diagnostic names, with each ion the caller might state; the fit then runs on that ion."""
    project = rx.Project.open(project_dir)
    ref = project.refinement
    copy = ref.structure.model_copy(deep=True)
    copy.phases[0].atoms[0].moment.ion = ion
    ref.edit(structure=copy)
    assert _moment_ions(ref.structure) == [ion]
    assert project.fit(plan=SCALE).status == "converged"
    assert _moment_ions(project.refinement.structure) == [ion]


def test_a_stored_project_with_no_bare_ion_says_nothing(project_dir):
    """Negative control: the same project with its ion stated loads with no such note."""
    log = project_dir / "history.jsonl"
    log.write_text(log.read_text(encoding="utf-8").replace('"ion":"Fe"', '"ion":"Fe3+"'), encoding="utf-8")
    assert '"ion":"Fe3+"' in log.read_text(encoding="utf-8")
    notes: list = []
    RefinementTree.load(log, diagnostics=notes)
    assert [d for d in notes if d.code == "HISTORY_MOMENT_ION_UNSTATED"] == []
    assert rx.Project.open(project_dir).fit(plan=SCALE).status == "converged"


# ------------------------------------------------ the defect review of the first commit
def test_an_edit_of_another_part_of_the_model_is_refused_while_the_ion_is_bare(project_dir):
    """Every edit writes a node holding the structure, so one that changes only the instrument would record the bare
    ion again as a new write.  It is refused like the structure edit, and the head is untouched."""
    ref = rx.Project.open(project_dir).refinement
    nodes = len(ref.history.order)
    with pytest.raises(ValueError, match="the edit is refused rather than recorded: 1 moment site"):
        ref.edit(instrument=ref.instrument.model_copy(deep=True))
    assert len(ref.history.order) == nodes


def _state_the_ion_in_the_head_only(project_dir: Path, ion: str = "Fe3+") -> None:
    """The first node keeps the bare ion; the last, which is the head, states it (a user of 1.14.0 who stated the
    ion after a first fit)."""
    log = project_dir / "history.jsonl"
    seen, lines = 0, []
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["record"] == "node":
            seen += 1
            if seen == 2:
                line = line.replace('"ion":"Fe"', f'"ion":"{ion}"')
        lines.append(line)
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_a_bare_ion_only_in_an_earlier_node_is_not_said_and_the_head_fits(project_dir):
    """The warning promises that the next fit refuses, which is false where the head already states its ion: nothing
    is said for a site the head does not hold bare, and the project fits."""
    _state_the_ion_in_the_head_only(project_dir)
    notes: list = []
    RefinementTree.load(project_dir / "history.jsonl", diagnostics=notes)
    assert [d for d in notes if d.code == "HISTORY_MOMENT_ION_UNSTATED"] == []
    assert rx.Project.open(project_dir).fit(plan=SCALE).status == "converged"


def test_a_checkout_of_the_bare_node_is_refused_until_the_ion_is_stated(project_dir):
    _state_the_ion_in_the_head_only(project_dir)
    project = rx.Project.open(project_dir)
    project.refinement.checkout("n0000")
    with pytest.raises(ValueError, match="'Fe' states no oxidation state"):
        project.fit(plan=SCALE)


@pytest.mark.parametrize("label", ["Na", "Xx", "Ir", "W"])
def test_a_bare_label_1_14_0_could_not_have_saved_is_still_malformed(project_dir, label):
    """1.14.0 refused a bare label of an element its table had no row of, so none can be stored: the stored read
    opens the labels it saved and no others, and the suggestion's '<ion>' is always a call that can succeed.  Its
    table had no 5d row (#1824 added them), so a bare ``Ir`` is not one it saved."""
    log = project_dir / "history.jsonl"
    log.write_text(log.read_text(encoding="utf-8").replace('"ion":"Fe"', f'"ion":"{label}"'), encoding="utf-8")
    with pytest.raises(ValueError, match="malformed history record"):
        RefinementTree.load(log)


def test_the_census_ion_is_the_one_1_14_0_recorded():
    """``NOTE_1_14_0`` is 1.14.0's own text, so it holds the warning's ion to that release's reading."""
    from rietx.crystallography.magnetic.form_factor import stored_bare_ion

    assert f"so its form factor is {stored_bare_ion('Fe')}," in NOTE_1_14_0


@pytest.mark.parametrize("label, ion", [("Fe", "Fe3+"), ("Mn", "Mn2+"), ("Dy", "Dy3+"), ("V", None), ("Mo", None),
                                        ("Ru", "Ru4+"), ("Pd", None)])
def test_the_ion_named_for_1_14_0_is_none_where_that_release_refused_the_label(label, ion):
    """1.14.0 refused a bare label whose commonest ion carries no moment (V5+, Mo6+) or has no row (Pd2+)."""
    from rietx.crystallography.magnetic.form_factor import stored_bare_ion

    assert stored_bare_ion(label) == ion


def test_the_gui_answers_a_stored_bare_ion_as_a_refused_model_on_every_compiling_route(project_dir, tmp_path):
    """``/api/preview`` and ``/api/background`` compile the head, so they meet the refusal, and ``/api/run`` asks it
    before it starts a worker; all answer ``MODEL_REFUSED`` with the site named, never an internal error."""
    from rietx.gui import GuiSession
    from rietx.gui.session import GuiError

    session = GuiSession(rx.Project.open(project_dir), state_dir=tmp_path / "state")
    with pytest.raises(GuiError, match="'Fe' states no oxidation state") as err:
        session.preview({"values": {"phases.0.scale": 1.2}})
    assert err.value.code == "MODEL_REFUSED"
    with pytest.raises(GuiError, match="'Fe' states no oxidation state") as err:
        session.background()
    assert err.value.code == "MODEL_REFUSED"
    for body in ({"kind": "fit"}, {"kind": "stage", "stage": {"name": "scale", "turn_on": ["phases.*.scale"]}}):
        with pytest.raises(GuiError, match=r"phases\[0\]\.atoms\[0\] \('Fe'\)") as err:
            session.run(body)
        assert err.value.code == "MODEL_REFUSED"
    # refused in the route: no run started, so nothing is left to reach the event stream
    assert session.run_state()["state"] == "idle"
