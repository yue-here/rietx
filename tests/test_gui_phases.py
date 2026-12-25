"""WP-2378 — a phase added to, replaced in and deleted from an open project.

Driven on a real :class:`~rietx.gui.GuiSession` over the CPD-1H round-robin
pattern, corundum, fluorite and zincite in near-equal parts, fitted first with
the first two.  The starting scale is verified by an identity: the pattern is
linear in it, so a stage that frees it alone must leave it where it is.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.gui import GuiSession
from rietx.gui.imports import instrument_from_preset
from rietx.gui.session import GuiError
from rietx.schemas.plan import PlanSpec
from rietx.schemas.structure import BondRestraint
from rietx.strategy.staged import resolve_plan

pytestmark = pytest.mark.xdist_group("gui-phases")

DATA = Path(__file__).parent / "data"
ATOMS = """loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_B_iso_or_equiv
"""


def cif(name: str, group: str, cell: tuple, rows: str) -> str:
    keys = ("length_a", "length_b", "length_c", "angle_alpha", "angle_beta", "angle_gamma")
    return (f"data_{name}\n_chemical_name_mineral '{name}'\n"
            f"_symmetry_space_group_name_H-M '{group}'\n"
            + "".join(f"_cell_{k} {v}\n" for k, v in zip(keys, cell)) + ATOMS + rows)


CIFS = {
    "corundum": cif("corundum", "R -3 c", (4.7593, 4.7593, 12.9917, 90, 90, 120),
                    "Al1 Al 0 0 0.35216 0.3\nO1 O 0.30624 0 0.25 0.35\n"),
    "fluorite": cif("fluorite", "F m -3 m", (5.4631, 5.4631, 5.4631, 90, 90, 90),
                    "Ca1 Ca 0 0 0 0.55\nF1 F 0.25 0.25 0.25 0.75\n"),
    "zincite": cif("zincite", "P 63 m c", (3.2499, 3.2499, 5.2066, 90, 90, 120),
                   "Zn1 Zn 0.33333 0.66667 0 0.6\nO1 O 0.33333 0.66667 0.3821 0.6\n"),
}


def _run(session, body=None):
    session.run(body or {"kind": "fit"})
    deadline = time.monotonic() + 600     # a runaway guard
    while session.run_state()["state"] != "idle":
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert session.run_state()["run"]["status"] != "failed", session.run_state()


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """Corundum and fluorite fitted to the pattern that holds zincite too."""
    root = tmp_path_factory.mktemp("phases")
    phases = []
    for name in ("corundum", "fluorite"):
        path = root / f"{name}.cif"
        path.write_text(CIFS[name], encoding="utf-8")
        phases += structure_from_cif(path).phases
    project = rx.Project.create(
        root / "mix.rex", pattern=str(DATA / "qarr" / "cpd-1h.prn"),
        structure=rx.Structure(phases=phases), instrument=instrument_from_preset({
            "preset": "bragg_brentano", "radiation": "CuKa",
            "goniometer_radius_mm": 217.5, "monochromator_two_theta": 26.4}),
        plan=PlanSpec.from_plan(resolve_plan("profile_only", "rietveld")))
    session = GuiSession(project, state_dir=root / "state")
    _run(session)
    session.close()
    return root / "mix.rex"


@pytest.fixture
def session(fitted, tmp_path):
    shutil.copytree(fitted, tmp_path / "mix.rex")
    session = GuiSession(rx.Project.open(tmp_path / "mix.rex"), state_dir=tmp_path / "state")
    yield session
    session.close()


def staged(session, name: str, text: str | None = None) -> str:
    return session.upload("cif", filename=f"{name}.cif",
                          data=(text or CIFS[name]).encode())["upload"]


def add(session, name: str = "zincite", text: str | None = None, phase=None) -> dict:
    return session.structure_phase({"upload": staged(session, name, text), "phase": phase})


def names(session) -> list[str]:
    return [ph.name for ph in session.project.refinement.structure.phases]


def ticked(session) -> set[str]:
    return {r.path for r in session.project.refinement.parameters() if r.free}


def refused(call, *words) -> None:
    with pytest.raises(GuiError) as exc:
        call()
    for word in words:
        assert word in str(exc.value)


def test_an_added_phase_starts_at_its_best_scale_and_takes_no_tick(session):
    ref, tree = session.project.refinement, session.project.history
    before = ref.structure.model_dump()["phases"]
    values = {r.path: r.value for r in ref.parameters()}
    ticks, head, n = ticked(session), ref._head_id, len(tree)
    answer = add(session)
    assert names(session) == ["corundum", "fluorite", "zincite"]
    assert (len(tree), answer["phase"], answer["warnings"]) == (n + 1, 2, [])
    assert tree[answer["node_id"]].label == "added zincite from zincite.cif"
    assert ref.structure.model_dump()["phases"][:2] == before
    assert ticked(session) == ticks

    # linear in the scale: with it alone free, least squares has nothing to move
    start = ref.structure.phases[2].scale.value
    trial = ref._trial(record=False)
    trial.fit(session.project.data, plan=rx.RefinementPlan(
        stages=[rx.Stage("scale", ["phases.2.scale"])]))
    assert trial.structure.phases[2].scale.value == pytest.approx(start, rel=1e-3)

    session.history_checkout({"node_id": head})       # one undo
    assert names(session) == ["corundum", "fluorite"]
    assert {r.path: r.value for r in ref.parameters()} == values


def test_a_run_before_the_new_phase_is_ticked_leaves_the_others_whole(session):
    """At the schema's scale of 1 the new phase swamped the pattern, and the
    run drove corundum's scale to 0."""
    ref = session.project.refinement
    was = [ph.scale.value for ph in ref.structure.phases]
    add(session)
    start = ref.structure.phases[2].scale.value
    _run(session, {"kind": "fit", "ticked": True})
    now = [ph.scale.value for ph in ref.structure.phases]
    assert now[2] == start
    assert now[:2] == pytest.approx(was, rel=0.15)


def test_a_phase_of_a_name_the_project_has_is_numbered(session):
    add(session, "corundum")
    add(session, "corundum")
    assert names(session) == ["corundum", "fluorite", "corundum_2", "corundum_3"]


def test_an_added_file_keeps_the_notes_of_the_files_before_it(session):
    """The step's list of what its readers changed stands in for the last one."""
    odd = CIFS["zincite"].replace("Zn1 Zn ", "Zn1 Zn1 ")
    add(session, text=odd)
    add(session, "corundum")
    rows = [d for d in session.project.history._file_diagnostics()
            if d.code == "CIF_SPECIES_NORMALISED"]
    assert [d.where for d in rows] == [["phases.2.atoms.Zn1.species"]]


def test_a_deleted_phase_takes_what_was_on_it_and_no_more(session):
    ref = session.project.refinement
    edited = ref.structure.model_copy(deep=True)
    for ph, (a, b) in zip(edited.phases, (("Al1", "O1"), ("Ca1", "F1"))):
        ph.restraints = [BondRestraint(atom_i=a, atom_j=b, target=2.0, sigma=0.1)]
    ref.edit(structure=edited)
    ref.tie("phases.0.atoms.O1.biso", "phases.0.atoms.Al1.biso")
    ref.tie("phases.1.atoms.F1.biso", "phases.1.atoms.Ca1.biso")
    ref.set_vary(["phases.1.atoms.Ca1.biso"], True)
    session.project.doc.plan = PlanSpec.from_plan(rx.RefinementPlan(stages=[
        rx.Stage("cells", ["phases.1.cell.a", "phases.*.scale"])]))
    kept = ref.structure.phases[1].model_dump()
    free = {p.replace("phases.1.", "phases.0.") for p in ticked(session)
            if not p.startswith("phases.0.")}
    n = len(session.project.history)

    answer = session.structure_phase_delete({"phase": 0})
    assert len(session.project.history) == n + 1
    assert names(session) == ["fluorite"]
    assert ref.structure.phases[0].model_dump() == kept
    assert set(ref._ties) == {"phases.0.atoms.F1.biso"}
    assert ticked(session) == free
    said = " ".join(answer["warnings"])
    assert "phases.0.atoms.O1.biso" in said                  # the tie that went
    assert "1 restraint on corundum went with it." in said
    assert "Check phases.1.cell.a in the Plan tab." in said


def test_the_last_phase_goes_and_one_can_be_added_again(session):
    session.structure_phase_delete({"phase": 1})
    session.structure_phase_delete({"phase": 0})
    assert names(session) == []
    refused(lambda: session.run({"kind": "fit"}), "phase")
    add(session, "corundum")
    assert names(session) == ["corundum"]


def test_a_replaced_phase_changes_alone(session):
    ref = session.project.refinement
    kept, n = ref.structure.phases[1].model_dump(), len(session.project.history)
    ticks = ticked(session)
    answer = add(session, phase=0)
    assert ticked(session) == ticks       # the rows both have keep their boxes
    assert len(session.project.history) == n + 1
    assert names(session) == ["zincite", "fluorite"]
    assert ref.structure.phases[1].model_dump() == kept
    assert session.project.history[answer["node_id"]].label == (
        "replaced corundum with zincite from zincite.cif")
    assert 0 < ref.structure.phases[0].scale.value < 0.1


def test_a_new_phase_beside_pawley_ones(session):
    """A phase with atoms keeps its method through a replacement; a new one is
    fitted by Rietveld, and the plan that stood for an all-Pawley fit follows."""
    ref = session.project.refinement
    for i in (0, 1):
        session.structure_method({"phase": i, "method": "pawley"})
    _run(session)
    add(session)
    assert [ph.intensities for ph in ref.structure.phases] == ["pawley", "pawley", "structure"]
    assert any("scale" in glob for stage in session.project.doc.plan.stages
               for glob in stage.turn_on)
    add(session, "corundum", phase=0)
    assert ref.structure.phases[0].intensities == "pawley"
    _run(session)
    # the first phase goes, and the second keeps its own intensities
    session.structure_phase_delete({"phase": 0})
    session.preview({"values": {}})
    _run(session)
    assert names(session) == ["fluorite", "zincite"]


def test_what_cannot_be_done_is_refused_in_words(session):
    ref, n = session.project.refinement, len(session.project.history)
    refused(lambda: add(session, "two", CIFS["corundum"] + CIFS["zincite"]),
            "corundum", "zincite")
    refused(lambda: session.structure_phase_delete({"phase": 2}), "there is no phase 2")
    twice = ref.structure.model_copy(deep=True)
    twice.phases[1].name = "corundum"
    ref.edit(structure=twice)
    refused(lambda: session.structure_phase_delete({"phase": 0}), "Rename one of them")
    session.structure_phase_delete({"phase": 1})     # the last moves no number
    assert len(session.project.history) == n + 2


def test_a_magnetic_or_modulated_phase_is_refused(session):
    session.project.refinement.structure.phases[0].propagation_vector = ("0", "0", "1/2")
    for call in (lambda: session.structure_phase_delete({"phase": 0}),
                 lambda: add(session, phase=0)):
        refused(call, "corundum has a propagation vector", "Python")
