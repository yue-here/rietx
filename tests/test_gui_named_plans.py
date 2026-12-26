"""WP-2378 row 104: plans saved under a name of the person's own.

They live in the state directory beside the settings, so every project on the
machine sees them (the maintainer's ruling of 2026-12-17, "named plans:
settings"). These tests hold the server half: the store's shape and version,
the three routes, and loading a saved plan into a project.
"""

from __future__ import annotations

import json

from rietx.gui import GuiSession, named_plans
from rietx.schemas.plan import PlanSpec
from tests.test_gui_file_menu import served  # noqa: F401 - the shared fixture

PLAN = {"stages": [{"name": "scale", "turn_on": ["phases.*.scale"]},
                   {"name": "cell", "turn_on": ["phases.*.cell.*"]}]}


def test_a_plan_is_saved_listed_loaded_and_deleted(served):  # noqa: F811
    session, client, root = served
    assert client.get("/api/plans/saved") == (200, {"plans": [], "refused": None})

    status, payload = client.post("/api/plans/saved", {"name": " Cell first ", "plan": PLAN})
    assert status == 200, payload
    [entry] = payload["plans"]
    assert entry["name"] == "Cell first"
    assert [s["name"] for s in entry["plan"]["stages"]] == ["scale", "cell"]

    # kept in the state directory, never in the project folder
    stored = json.loads((root / "state" / named_plans.PLANS_FILE).read_text(encoding="utf-8"))
    assert stored["format_version"] == named_plans.PLANS_FORMAT_VERSION
    # the plan exactly as PlanSpec serialises it
    assert stored["plans"][0]["plan"] == PlanSpec.model_validate(PLAN).model_dump(mode="json")
    assert not (root / "work" / "sample.rex" / named_plans.PLANS_FILE).exists()

    # loading copies it into the project, as a preset pick does
    status, payload = client.put("/api/plan", {"saved": "cell first"})
    assert status == 200, payload
    assert [s["name"] for s in payload["plan"]["stages"]] == ["scale", "cell"]
    assert payload["selected"] is True

    status, payload = client.post("/api/plans/saved/delete", {"name": "Cell first"})
    assert status == 200 and payload["plans"] == []
    # the project keeps its copy
    assert [s["name"] for s in client.get("/api/plan")[1]["plan"]["stages"]] == ["scale", "cell"]


def test_another_project_sees_the_saved_plans(served):  # noqa: F811
    session, client, root = served
    client.post("/api/plans/saved", {"name": "Mine", "plan": PLAN})
    other = GuiSession(state_dir=root / "state")
    try:
        assert [p["name"] for p in other.saved_plans()["plans"]] == ["Mine"]
    finally:
        other.close()


def test_a_taken_name_is_refused_unless_replaced(served):  # noqa: F811
    session, client, root = served
    client.post("/api/plans/saved", {"name": "Mine", "plan": PLAN})
    status, payload = client.post("/api/plans/saved", {"name": "MINE", "plan": PLAN})
    assert status == 409 and payload["error"]["code"] == "NAME_TAKEN"
    assert payload["error"]["where"] == ["name"]

    one = {"stages": [PLAN["stages"][0]]}
    status, payload = client.post("/api/plans/saved",
                                  {"name": "mine", "plan": one, "replace": True})
    assert status == 200
    [entry] = payload["plans"]
    assert entry["name"] == "mine" and len(entry["plan"]["stages"]) == 1

    # a preset's name or title is never a saved plan's
    status, payload = client.post("/api/plans/saved",
                                  {"name": "mccusker_default", "plan": PLAN, "replace": True})
    assert status == 409 and payload["error"]["code"] == "NAME_TAKEN"


def test_a_bad_name_or_plan_is_refused(served):  # noqa: F811
    session, client, root = served
    for name in ("", "   ", "x" * (named_plans.NAME_MAX + 1), "two\nlines"):
        status, payload = client.post("/api/plans/saved", {"name": name, "plan": PLAN})
        assert status == 400 and payload["error"]["where"] == ["name"], name
    status, payload = client.post("/api/plans/saved", {"name": "Empty", "plan": {"stages": []}})
    assert status == 400
    status, payload = client.post("/api/plans/saved", {"name": "Odd", "plan": PLAN, "as": 1})
    assert status == 400 and payload["error"]["where"] == ["as"]
    status, payload = client.put("/api/plan", {"saved": "nothing saved"})
    assert status == 404 and payload["error"]["code"] == "NOT_FOUND"
    status, payload = client.post("/api/plans/saved/delete", {"name": "nothing saved"})
    assert status == 404


def test_another_major_version_is_refused_and_left_as_it_is(served):  # noqa: F811
    session, client, root = served
    path = root / "state" / named_plans.PLANS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"format_version": "3", "plans": [{"name": "Future", "new": 1}]})
    path.write_text(text, encoding="utf-8")

    status, payload = client.get("/api/plans/saved")
    assert status == 200 and payload["plans"] == []
    assert "format 3" in payload["refused"]

    status, payload = client.post("/api/plans/saved", {"name": "Mine", "plan": PLAN})
    assert status == 400 and payload["error"]["code"] == "SAVED_PLANS_REFUSED"
    status, payload = client.put("/api/plan", {"saved": "Future"})
    assert status == 400 and payload["error"]["code"] == "SAVED_PLANS_REFUSED"
    assert path.read_text(encoding="utf-8") == text


def test_an_unreadable_file_is_refused_and_left_as_it_is(tmp_path):
    path = named_plans.plans_path(tmp_path)
    path.write_text("{not json", encoding="utf-8")
    session = GuiSession(state_dir=tmp_path)
    try:
        assert "do not read" in session.saved_plans()["refused"]
    finally:
        session.close()
    assert path.read_text(encoding="utf-8") == "{not json"


def test_a_plan_saved_before_labels_is_read_against_the_open_projects_atoms(served):  # noqa: F811
    """A format "1" file counts atoms by their place (WP-2140), and the list it counts
    is the one of the project it is loaded into, so the file keeps its spelling."""
    session, client, root = served
    path = root / "state" / named_plans.PLANS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    globs = ["phases.0.atoms.1.biso", "phases.0.atoms.[01].occ", "phases.*.atoms.*.dof.*"]
    old = {"stages": [{"name": "sites", "turn_on": [*globs, "phases.0.atoms.L*.biso"]}]}
    path.write_text(json.dumps({"format_version": "1", "plans": [
        {"name": "Old", "saved_utc": "2026-12-17T10:00:00Z", "plan": old}]}), encoding="utf-8")

    status, payload = client.put("/api/plan", {"saved": "Old"})
    assert status == 200, payload
    assert payload["plan"]["stages"][0]["turn_on"] == [
        "phases.0.atoms.B.biso", "phases.0.atoms.La.occ", "phases.0.atoms.B.occ",
        "phases.*.atoms.*.dof.*"]
    # one that reached no atom while a place stood there is left out, and said
    [said] = payload["warnings"]
    assert "phases.0.atoms.L*.biso" in said

    # a save beside it rewrites the file as "2", and the old plan is still read as it was
    assert client.post("/api/plans/saved", {"name": "New", "plan": PLAN})[0] == 200
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["format_version"] == "2"
    assert [(e["name"], e["counts_atoms"]) for e in stored["plans"]] == [("Old", True), ("New", False)]
    assert client.put("/api/plan", {"saved": "Old"})[1]["plan"] == payload["plan"]
    # a plan saved now names its atoms, and a label is not read as a place
    assert client.post("/api/plans/saved", {"name": "Labels", "plan": {
        "stages": [{"name": "la", "turn_on": ["phases.0.atoms.L*.biso"]}]}})[0] == 200
    status, payload = client.put("/api/plan", {"saved": "Labels"})
    assert payload["plan"]["stages"][0]["turn_on"] == ["phases.0.atoms.L*.biso"]
    assert payload["warnings"] == []
