"""What the person and their agent tell each other through the window (WP-2398).

What each test would catch: a step the window made that does not say so; a note
that changes whether a copy's step is recognised; an accepted fit shown over
channels it was not fitted on; a wait that never ends or gives a note twice; an
agent's fit that leaves no trace.
"""

from __future__ import annotations

import re
import shutil
import socket
import threading
import time

import pytest

from rietx.gui import AttachError, GuiError, attach
from rietx.gui.agent import CHOSEN
from rietx.gui.attached import (
    MADE_BY_NOTE,
    PERSON,
    PROPOSAL_ANSWER_NOTE,
    TITLE_MAX,
    WAIT_MAX,
    WAITING,
    View,
    check_title,
)
from rietx.gui.server import PERSON_ROUTES, ROUTES
from rietx.history.tree import CALL_NOTE
from rietx.project import Project
from rietx.strategy.staged import Stage
from tests.test_gui_agent_modes import _edit, _head, fitted, window  # noqa: F401
from tests.test_gui_peaks import _answer, _candidate
from tests.test_gui_server import Client

pytestmark = pytest.mark.xdist_group("gui-agent")


def _wait_idle(session):
    session._worker.join(120)
    assert session.run_state()["state"] == "idle"


def _turns(session):
    return session.history()["turns"]


# ----------------------------------------------------------------------
# what the person has on screen (WP-2401)
# ----------------------------------------------------------------------
WHOLE = {"graph": "pattern", "two_theta": None, "selected": [],
         "selected_peak": None, "pattern_label": None}


def _shows(session, **view):
    return session.agent_view({"project": str(session.project.path),
                               "view": {**WHOLE, **view}})


def test_an_agent_reads_what_the_person_has_on_screen(window):  # noqa: F811
    session, state, server = window
    # no page has said: absent, and never "the whole pattern"
    live = attach(state_dir=state)
    assert live.view is None and "person's screen:" not in str(live)
    log = session.project.history.path.read_bytes()
    told = session.agent()
    assert "view" not in told  # it would be read with no agent said to be attached
    client = Client(server.server_address[1], server.key.value)
    status, _ = client.post(
        "/api/agent/view", {"project": str(session.project.path), "view": {
            **WHOLE, "two_theta": [31.200000000000003, 32.9],
            "selected": ["phases.0.atoms.O5"]}},
        headers={"Origin": f"http://127.0.0.1:{client.port}"})
    assert status == 200
    assert live.view is None  # read once, as every field is
    live = attach(state_dir=state)
    assert live.view == View(graph="pattern", two_theta=(31.2, 32.9),
                             selected=["phases.0.atoms.O5"], selected_peak=None,
                             pattern_label=None)
    assert ("on the person's screen: the pattern graph at 31.20 to 32.90 degrees 2theta; "
            "selected phases.0.atoms.O5\n") in str(live)
    # nothing was written, and no page is told to ask again
    assert session.project.history.path.read_bytes() == log
    assert session.agent() == {**told, "attached": True}


def test_a_view_says_when_the_curve_is_not_the_projects():
    said = str(View(graph="pattern", two_theta=None, selected=[],
                    selected_peak=None, pattern_label="T300"))
    assert said == ("the pattern graph, drawing T300 of a series, which result() does "
                    "not read")
    said = str(View(graph=None, two_theta=None, selected=[],
                    selected_peak=31.774, pattern_label=None))
    assert said == "selected the peak at 31.774"
    assert str(View(None, None, [], None, None)) == "no graph"


def test_a_view_is_of_the_project_it_names_and_goes_with_it(window):  # noqa: F811
    session, state, _ = window
    _shows(session, two_theta=[30, 31])
    # a page still saying what it showed before another project was opened
    with pytest.raises(GuiError) as err:
        session.agent_view({"project": "/elsewhere/other.rex", "view": WHOLE})
    assert err.value.code == "OTHER_PROJECT"
    assert attach(state_dir=state).view.two_theta == (30, 31)
    session.project_open({"path": str(session.project.path)})
    assert attach(state_dir=state).view is None
    _shows(session)
    assert attach(state_dir=state).view.two_theta is None
    # the page closed
    session.agent_view({"project": str(session.project.path), "view": None})
    assert attach(state_dir=state).view is None


def test_a_tab_that_closes_withdraws_its_own_view_alone(window):  # noqa: F811
    session, state, _ = window

    def says(page, view):
        session.agent_view({"project": str(session.project.path), "page": page, "view": view})

    says("a", WHOLE)
    says("b", {**WHOLE, "graph": "structure"})
    says("a", None)
    assert attach(state_dir=state).view.graph == "structure"
    says("b", None)
    assert attach(state_dir=state).view is None


@pytest.mark.parametrize("wrong", [
    {"two_theta": [1]}, {"two_theta": [1, "x"]}, {"two_theta": [1, float("nan")]},
    {"selected": "phases.0"}, {"selected": [4]}, {"selected_peak": True}, {"graph": 3},
    {"pattern_label": 3}, {"hovered": 31.2}], ids=str)
def test_a_view_of_another_shape_is_refused(window, wrong):  # noqa: F811
    session, state, _ = window
    with pytest.raises(GuiError):
        _shows(session, **wrong)
    with pytest.raises(GuiError):
        session.agent_view({"project": str(session.project.path)})
    assert attach(state_dir=state).view is None


def _read(state) -> View:
    return attach(state_dir=state).view


def test_what_the_person_withholds_comes_back_when_they_choose_something_else(window):  # noqa: F811
    session, state, _ = window
    path = str(session.project.path)
    atom, other = "phases.0.atoms.O5", "phases.0.atoms.CA2"
    seen = {**WHOLE, "two_theta": [31.2, 32.9], "selected": [atom]}

    def says(view, **more):
        return session.agent_view({"project": path, "view": view, **more})["view"]

    says(seen)
    # the page is told what an agent reads, and draws its line from that
    assert says(seen, withhold=True) == {
        **seen, "two_theta": None, "selected": None,
        "withheld": ["two_theta", "selected"], "turned_off": False}
    view = _read(state)
    # never as an empty selection, or as the whole pattern
    assert view.selected is None and view.withheld == ["two_theta", "selected"]
    assert "the person withheld two_theta, selected\n" in str(attach(state_dir=state))
    # said again, as a click or a repaint does, and after a visit to another tab
    says(seen)
    says({**WHOLE, "graph": "structure"})
    assert _read(state) == View("structure", None, [], None, None)
    says(seen)
    assert _read(state) == view

    # a zoom is one field, and does not tell of the atom
    says({**seen, "two_theta": [40, 41]})
    assert _read(state) == View("pattern", (40, 41), None, None, None, ["selected"])
    # a second value beside the withheld one tells of the second alone
    says({**seen, "selected": [atom, other]})
    assert _read(state) == View("pattern", (31.2, 32.9), [other], None, None, ["selected"])
    says({**seen, "selected": [other]})
    says({**seen, "selected": [atom]})
    assert _read(state) == View("pattern", (31.2, 32.9), [atom], None, None)


def _off(session, on=False):
    return session.settings_patch({"ui": {"agent_view": on}})


def test_turned_off_the_view_says_so_and_never_reads_as_empty(window):  # noqa: F811
    session, state, _ = window
    seen = {"two_theta": [31.2, 32.9], "selected": ["phases.0.atoms.O5"]}
    _shows(session, **seen)
    _off(session)
    for _ in range(2):  # before the page says anything more, and after
        view = _read(state)
        assert view.turned_off and view.selected is None
        assert set(view.withheld) == {"graph", *CHOSEN}
        assert ("on the person's screen: not told: the person turned this off in the "
                "window's Settings") in str(attach(state_dir=state))
        assert _shows(session, **seen)["view"]["turned_off"]
    _off(session, True)
    # on again, an agent reads what the page says next and nothing from before
    assert _read(state) is None
    _shows(session, **seen)
    assert _read(state).two_theta == (31.2, 32.9)


@pytest.mark.parametrize("stored", ["no", 0, "false"], ids=repr)
def test_a_setting_that_is_not_yes_keeps_the_view_back(window, stored):  # noqa: F811
    session, state, _ = window
    _shows(session)
    _off(session, stored)
    assert _read(state).turned_off


def test_the_choice_holds_where_it_cannot_be_written(window, monkeypatch):  # noqa: F811
    session, state, _ = window
    _shows(session)

    def full(*args, **kwargs):
        raise OSError("no space")

    monkeypatch.setattr("rietx._writer._once_closed", full)
    _off(session)
    assert session.settings()["ui"]["agent_view"] is False
    assert _read(state).turned_off


@pytest.mark.parametrize("how", ["the x", "the setting"])
def test_no_route_an_agent_can_call_tells_what_is_withheld(window, how):  # noqa: F811
    """Every `GET`, and the routes a script would try, with a range no fit or
    file of this project holds."""
    session, state, server = window
    client = Client(server.server_address[1], server.key.value)
    page = {"Origin": f"http://127.0.0.1:{client.port}"}
    seen = {**WHOLE, "two_theta": [31.217, 32.943], "selected_peak": 32.071}
    body = {"project": str(session.project.path), "view": seen}
    assert client.post("/api/agent/view", body, headers=page)[0] == 200
    look = "/api/agent/wait_for_reply?look=1"
    assert client.get(look)[1]["view"]["two_theta"] == [31.217, 32.943]
    if how == "the x":
        client.post("/api/agent/view", {**body, "withhold": True}, headers=page)
    else:
        client.post("/api/settings", {"ui": {"agent_view": False}}, headers=page)
        # a script turns nothing back on, and says nothing of the screen itself
        for ui in ({"agent_view": True}, {"agent_view": None}):
            status, said = client.post("/api/settings", {"ui": ui})
            assert (status, said["error"]["code"]) == (403, "PERSON_ONLY")
        assert client.post("/api/settings", {"ui": {"density": "compact"}})[0] == 200
    assert client.post("/api/agent/view", body)[0] == 403
    # a note carries the range in view, so not this one
    client.post("/api/agent/note", {"text": "look here", "two_theta": seen["two_theta"]},
                headers=page)

    answers = {path: client.get(path) for method, path in ROUTES if method == "GET"}
    answers |= {path: client.get(path) for path in (
        look, "/api/agent/wait_for_reply?seconds=0", "/api/events?poll=1&since=0")}
    answers |= {path: client.post(path, sent) for path, sent in {
        "/api/agent/working": {"title": "Looking"}, "/api/agent/copies": {},
        "/api/agent/finish_without_proposal": {"title": "Looked"}}.items()}
    assert answers[look][1]["view"]["withheld"]
    assert [i["text"] for i in answers["/api/agent/wait_for_reply?seconds=0"][1]["items"]] or \
        answers["/api/agent"][1]["notes"]
    for path, (_, said) in answers.items():
        for number in ("31.217", "32.943", "32.071"):
            assert number not in repr(said), path
    for file in session.project.path.rglob("*"):
        if file.is_file() and file.suffix in {".json", ".jsonl"}:
            assert "31.217" not in file.read_text(encoding="utf-8"), file


# ----------------------------------------------------------------------
# who made a step
# ----------------------------------------------------------------------


#: The routes that commit a step, each with a body that does, made from the
#: open session.  Every other route that is no ``GET`` is in ``COMMITS_NONE``, so
#: one added later fails until it is put in one of the two.
COMMITS = {
    ("PATCH", "/api/params"): lambda s: {"values": {"instrument.zero_shift": 0.01}},
    ("PATCH", "/api/structure"): lambda s: {
        "structure": s.project.refinement.structure.model_dump(mode="json")},
    ("PATCH", "/api/instrument"): lambda s: {
        "instrument": s.project.refinement.instrument.model_dump(mode="json")},
    ("POST", "/api/structure/aniso"): lambda s: {"path": "phases.0.atoms.CA1", "on": True},
    ("POST", "/api/structure/feature"): lambda s: {
        "phase": 0, "feature": "stephens_strain"},
    ("POST", "/api/instrument/feature"): lambda s: {
        "feature": "peak", "two_theta": float(s.project.data.two_theta[5])},
    ("POST", "/api/structure/position"): lambda s: {
        "atom": "phases.0.atoms.O5", "xyz": [0.33, 0.48, 0.25]},
    ("POST", "/api/structure/method"): lambda s: {"phase": 0, "method": "pawley"},
    ("POST", "/api/structure/symmetry"): lambda s: {
        "phase": 0, "space_group": "P 63", "cell": None},
    ("POST", "/api/index/adopt"): lambda s: {"candidate": 0},
    ("PUT", "/api/textdoc"): lambda s: {
        "text": re.sub(r"(?m)^(\s*zero_shift\s+)\S+", r"\g<1>0.004", s.textdoc()["text"]),
        "base_revision": s.textdoc()["revision"]},
    ("POST", "/api/run"): lambda s: {"kind": "fit"},
    ("POST", "/api/report/apply"): None,  # it runs a stage through `run`
    ("POST", "/api/history/propose"): None,  # the agent's, marked as such
}

COMMITS_NONE = {
    "agent": ["answer", "copies", "finish_without_proposal", "mode", "note", "stop", "view",
              "working"],
    "examples": ["open", "reset"],
    "history": ["annotate", "branch", "checkout", "tag"],
    "index": ["", "extinction"],
    "params": ["atoms", "formula"],  # each rehearsed on a copy
    "peaks": ["", "add", "flag", "move", "redo", "refit", "remove", "undo"],
    "plans": ["saved", "saved/delete"],
    "project": ["", "close", "copy", "move", "new", "open", "rename", "reveal", "save"],
    "recent": ["clear", "remove"],
    "series": ["", "run"],  # a pattern's own trees, which no panel labels
    "structure": ["symmetry/preview"],
    "cancel": [""], "plan": [""], "preview": [""], "recovery": [""],
    "settings": [""], "structure3d": [""],
    "watch": ["copy", "show"],  # a window that writes nothing (WP-2391)
}


def test_every_route_is_said_to_commit_a_step_or_not_to():
    none = {"/".join(filter(None, ("/api", group, name)))
            for group, names in COMMITS_NONE.items() for name in names}
    commits = {path for _, path in COMMITS}
    found = {path for method, path in ROUTES
             if method != "GET" and not path.startswith("/api/export/")}
    assert not none & commits
    assert none | commits == found


@pytest.mark.parametrize("route", [k for k, v in COMMITS.items() if v], ids="/".join)
def test_a_step_a_route_commits_is_marked_as_the_persons(window, route):  # noqa: F811
    session, _, _ = window
    with session._cond:
        session._index_result = _answer(_candidate("medium", []))
    n = len(session.project.history)
    ROUTES[route](session, {}, COMMITS[route](session))
    if route[1] == "/api/run":
        _wait_idle(session)
    tree = session.project.history
    new = [tree.nodes[k] for k in tree.order[n:]]
    assert new and all(x.notes.get(MADE_BY_NOTE) == PERSON for x in new)
    # in the file too, where a reopened window reads it
    stored = Project.open(session.project.path).history
    assert all(stored[x.id].notes.get(MADE_BY_NOTE) == PERSON for x in new)


def test_the_marks_of_a_step_do_not_change_what_a_copy_shares(window):  # noqa: F811
    session, state, _ = window
    _edit(session.project, 0.01)  # made before any verb ran: no mark
    session.params()
    session.params_patch({"values": {"instrument.zero_shift": 0.02}})
    live = attach(state_dir=state)
    copy = live.copy_project()
    # the copy loses the mark of the step it starts from, the window's keeps it
    head = copy.history["head"]
    assert head.notes.pop(MADE_BY_NOTE) == PERSON
    copy.history.path.write_text(
        copy.history.path.read_text(encoding="utf-8").replace(
            f'"{MADE_BY_NOTE}":"{PERSON}"', '"another":"one"'), encoding="utf-8")
    again = Project.open(copy.path)
    _edit(again, 0.03)
    out = live.propose(again, "a shift", title="Move the zero")
    assert out.parent == _head(session) and len(out.nodes) == 1
    assert MADE_BY_NOTE not in session.project.history[out.node].notes


def test_one_press_of_refine_is_one_turn_and_a_proposal_another(window):  # noqa: F811
    session, state, _ = window
    session.params_patch({"values": {"instrument.zero_shift": 0.01}})
    session.params_patch({"values": {"instrument.zero_shift": 0.02}})
    session.run({"kind": "fit"})
    _wait_idle(session)
    live = attach(state_dir=state)
    copy = live.copy_project()
    path = next(r.path for r in copy.refinement.parameters() if r.refinable and not r.free)
    copy.refinement.set_vary(path, True)
    copy.refinement.hold(path)
    out = live.propose(copy, "it is loose", title="Free and hold one")
    *_, edits, fit, offer = _turns(session)
    assert (edits["kind"], edits["who"], len(edits["nodes"])) == ("edits", "person", 2)
    assert (fit["kind"], fit["who"]) == ("fit", "person")
    tree = session.project.history
    assert {tree[k].notes[CALL_NOTE] for k in fit["nodes"]} == {fit["id"]}
    assert fit["rwp_before"] and fit["rwp_after"] and fit["current"]
    assert (offer["kind"], offer["who"], offer["title"], offer["why"]) == (
        "proposal", "agent", "Free and hold one", "it is loose")
    assert offer["nodes"] == out.nodes and not offer["current"]
    assert offer["rwp_after"] is None  # it ran no fit


def test_edits_made_from_two_places_are_two_turns(window):  # noqa: F811
    session, _, _ = window
    start = _head(session)
    session.params_patch({"values": {"instrument.zero_shift": 0.01}})
    session.history_checkout({"node_id": start})
    session.params_patch({"values": {"instrument.zero_shift": 0.02}})
    *_, left, here = _turns(session)
    assert [(t["kind"], len(t["nodes"]), t["current"]) for t in (left, here)] == [
        ("edits", 1, False), ("edits", 1, True)]


def test_a_released_hold_is_named_on_the_proposal(window):  # noqa: F811
    session, state, _ = window
    path = next(r.path for r in session.project.refinement.parameters() if r.refinable)
    session.project.refinement.hold(path)
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.refinement.unhold(path)
    live.propose(copy, "it must move", title="Release one")
    assert _turns(session)[-1]["released"] == [path]


# ----------------------------------------------------------------------
# a title
# ----------------------------------------------------------------------
@pytest.mark.parametrize("title", ["", "  ", "x" * (TITLE_MAX + 1), None])
def test_a_title_the_panel_cannot_show_is_refused_before_any_work(window, title):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    n = len(session.project.history)
    with pytest.raises(ValueError, match="title"):
        live.propose("nowhere", "why", title=title)  # the path is not looked at
    for call in (live.working, live.finish_without_proposal):
        with pytest.raises(ValueError, match="title"):
            call(title)
    with pytest.raises(GuiError):
        session.history_propose({"copy": "nowhere", "why": "w", "title": title})
    assert len(session.project.history) == n
    assert check_title(" x " * 1 + "y") == "x y"


# ----------------------------------------------------------------------
# settings go with the steps
# ----------------------------------------------------------------------
def test_accepting_applies_the_settings_and_going_back_returns_them(window):  # noqa: F811
    session, state, _ = window
    doc = session.project.doc
    mine = (doc.mode, doc.two_theta_limits, list(doc.excluded_regions))
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.set_excluded_regions([(0.0, 20.0)])
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "the beam stop", title="Leave out below 20 degrees",
                       project_settings=["excluded_regions"])
    row = _turns(session)[-1]
    assert row["settings"]["excluded_regions"][1] == [[0.0, 20.0]]
    assert row["rwp_before"] is None and row["rwp_after"] is not None
    n_before = int(session.project.fitted_mask().sum())
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert session.project.doc.excluded_regions == [(0.0, 20.0)]
    n_fitted = int(session.project.fitted_mask().sum())
    assert n_fitted < n_before
    # the fit on the screen is drawn over the channels it was fitted on
    assert len(session.project.refinement.result_.two_theta) == n_fitted
    assert Project.open(session.project.path).doc.excluded_regions == [(0.0, 20.0)]
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    doc = session.project.doc
    assert (doc.mode, doc.two_theta_limits, list(doc.excluded_regions)) == mine
    # and by any other way there and back, as Undo and Redo take
    start = _head(session)
    session.history_checkout({"node_id": out.node})
    assert session.project.doc.excluded_regions == [(0.0, 20.0)]
    session.history_checkout({"node_id": start})
    assert list(session.project.doc.excluded_regions) == mine[2]


def test_a_setting_the_person_changed_since_stays_theirs(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.set_excluded_regions([(0.0, 20.0)])
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "w", title="t", project_settings=["excluded_regions"])
    start = _head(session)
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    session.project_patch({"excluded_regions": [[0.0, 22.0]]})
    session.history_checkout({"node_id": start, "settings": "keep"})    # ⌘Z
    assert session.project.doc.excluded_regions == [(0.0, 22.0)]


def test_going_back_returns_what_they_had_as_they_took_it(window):  # noqa: F811
    """A setting they changed while the proposal waited."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.set_excluded_regions([(0.0, 20.0)])
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "w", title="t", project_settings=["excluded_regions"])
    session.project_patch({"excluded_regions": [[120.0, 130.0]]})
    start = _head(session)
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert session.project.doc.excluded_regions == [(0.0, 20.0)]
    session.history_checkout({"node_id": start, "settings": "keep"})    # ⌘Z
    assert session.project.doc.excluded_regions == [(120.0, 130.0)]
    session.history_checkout({"node_id": out.node, "settings": "keep"})
    assert session.project.doc.excluded_regions == [(0.0, 20.0)]
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert session.project.doc.excluded_regions == [(120.0, 130.0)]


def test_restore_across_a_proposal_takes_each_steps_own_settings(window):  # noqa: F811
    """WP-1990: a step goes back whole, whoever set its regions, and ⌘Z over the
    same proposal still returns what the person had."""
    session, state, _ = window
    live = attach(state_dir=state)
    mine, start = list(session.project.doc.excluded_regions), _head(session)
    copy = live.copy_project()
    copy.set_excluded_regions([(0.0, 20.0)])
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "w", title="t", project_settings=["excluded_regions"])
    session.project_patch({"excluded_regions": [[120.0, 130.0]]})
    taken = session.history_checkout({"node_id": out.node})
    assert session.project.doc.excluded_regions == [(0.0, 20.0)]
    assert taken["put_back"] == "Excluded regions put back: 0-20°."
    back = session.history_checkout({"node_id": start})
    assert session.project.doc.excluded_regions == mine
    assert back["put_back"].startswith("Excluded regions put back: ")


def test_every_step_of_a_proposal_stands_under_its_settings(window):  # noqa: F811
    """Its first stage too, which undo reaches; and the first of two proposals
    from one copy, which both say what the person had before either."""
    session, state, _ = window
    live = attach(state_dir=state)
    mine, start = list(session.project.doc.excluded_regions), _head(session)
    copy = live.copy_project()
    copy.set_excluded_regions([(0.0, 20.0)])
    copy.run_stage(Stage("background", ["instrument.background.*"]))
    copy.run_stage(Stage("scale", ["phases.*.scale"]))
    first = live.propose(copy, "w", title="One", project_settings=["excluded_regions"])
    assert len(first.nodes) == 2
    _edit(copy, 0.002)
    second = live.propose(copy, "w", title="Two", project_settings=["excluded_regions"])
    for step, under in ((first.nodes[0], [(0.0, 20.0)]), (first.node, [(0.0, 20.0)]),
                        (second.node, [(0.0, 20.0)]), (first.node, [(0.0, 20.0)]),
                        (first.nodes[0], [(0.0, 20.0)]), (start, mine)):
        session.history_checkout({"node_id": step})
        assert list(session.project.doc.excluded_regions) == under, step


# ----------------------------------------------------------------------
# a proposal and the window's Rietveld / Pawley switch (WP-2393)
# ----------------------------------------------------------------------
def _methods(session):
    """What the switch on each phase's title line shows."""
    return [m["method"] for m in session.structure()["methods"]]


def _switch(session, method):
    return session.structure_method({"phase": 0, "method": method})


def test_an_offered_mode_sets_the_switch_and_going_back_sets_it_again(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    phase = session.project.refinement.structure.phases[0].name
    plan, start = session.project.doc.plan, _head(session)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default", mode="pawley")
    out = live.propose(copy, "w", title="Pawley", project_settings=["mode"])
    row = _turns(session)[-1]
    assert (row["methods"], row["n_phases"]) == ({phase: "pawley"}, 1)
    assert _methods(session) == ["rietveld"]
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert _methods(session) == ["pawley"]
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert (_methods(session), _head(session)) == (["rietveld"], start)
    assert (session.project.doc.mode, session.project.doc.plan) == ("rietveld", plan)


def test_undo_after_the_switch_comes_back_through_the_proposal(window):  # noqa: F811
    """The switch puts the mode into the model, where an undo of that step used
    to leave a Pawley fit shown as Rietveld."""
    session, state, _ = window
    live = attach(state_dir=state)
    start = _head(session)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default", mode="pawley")
    out = live.propose(copy, "w", title="Pawley", project_settings=["mode"])
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    _switch(session, "rietveld")
    marked = session.project.history[_head(session)].parents[0]
    while session.project.history[marked].parents[0] != out.node:
        marked = session.project.history[marked].parents[0]
    for step, method in ((out.node, "pawley"), (marked, "pawley"), (start, "rietveld"),
                         (marked, "pawley"), (out.node, "pawley"), (start, "rietveld")):
        session.history_checkout({"node_id": step})
        assert _methods(session) == [method], step


def test_a_mark_in_the_agents_model_is_named_and_comes_and_goes(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    phase = session.project.refinement.structure.phases[0].name
    copy = live.copy_project()
    marked = copy.refinement.structure.model_copy(deep=True)
    marked.phases[0].intensities = "pawley"
    copy.refinement.edit(structure=marked)
    out = live.propose(copy, "w", title="Pawley")
    row = _turns(session)[-1]
    assert (row["methods"], row["settings"]) == ({phase: "pawley"}, {})
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert _methods(session) == ["pawley"]
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert _methods(session) == ["rietveld"]


def test_two_spellings_of_one_method_are_no_change(window):  # noqa: F811
    """The switch marks the phase and an agent says `mode="pawley"`."""
    session, state, _ = window
    _switch(session, "pawley")
    live = attach(state_dir=state)
    for given in ((), ["mode"]):
        copy = live.copy_project()
        copy.fit(plan=copy.doc.plan or "mccusker_default", mode="pawley")
        out = live.propose(copy, "w", title="Again", project_settings=given)
        assert (out.project_settings, _turns(session)[-1]["methods"]) == ({}, {})
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert (_methods(session), session.project.doc.mode) == (["pawley"], "rietveld")


def test_a_setting_that_does_not_differ_is_refused(window):  # noqa: F811
    """A script that names a setting and never set it is told how to set it."""
    _, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.004)
    with pytest.raises(AttachError, match=r"set_excluded_regions") as exc:
        live.propose(copy, "w", title="t", project_settings=["excluded_regions"])
    assert exc.value.code == "SETTINGS_SAME"
    with pytest.raises(AttachError, match="hold no fit"):
        live.propose(copy, "w", title="t", project_settings=["mode"])


def test_a_misspelt_setting_is_refused(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    for wrong in ("mode", ["limits"]):
        with pytest.raises(ValueError, match="two_theta_limits"):
            live.propose("nowhere", "w", title="t", project_settings=wrong)
    with pytest.raises(GuiError):
        session.history_propose({"copy": ".", "why": "w", "title": "t",
                                 "project_settings": ["limits"]})


# ----------------------------------------------------------------------
# notes, answers and the wait
# ----------------------------------------------------------------------
def test_a_note_reaches_a_waiting_agent_once(window):  # noqa: F811
    session, state, _ = window
    assert session.agent()["attached"] is False
    live = attach(state_dir=state)
    assert session.agent()["attached"] is True
    got: list = []
    waiter = threading.Thread(target=lambda: got.extend(live.wait_for_reply(30)))
    waiter.start()
    for _ in range(200):
        if session.agent()["agent"]["state"] == "waiting":
            break
        time.sleep(0.02)
    assert session.agent()["agent"]["state"] == "waiting"
    t = time.monotonic()
    out = session.agent_note({"text": "look here", "two_theta": [30.0, 34.999999999999995]})
    assert out["notes"][0]["read"] is False
    waiter.join(10)
    assert time.monotonic() - t < 5.0
    assert [(r.kind, r.text, r.two_theta) for r in got] == [
        ("note", "look here", (30.0, 35.0))]
    assert "30.00 to 35.00" in str(got[0])
    now = session.agent()
    assert now["notes"][0]["read"] is True and now["agent"]["state"] == "read"
    assert now["agent"]["heard"] == "note"
    for odd in (["30", 35], [30, None], [30, 31, 32]):  # refused by name, never a 500
        with pytest.raises(GuiError, match="two_theta"):
            session.agent_note({"text": "x", "two_theta": odd})
    live.working("Looking near 32 degrees")
    assert session.agent()["agent"]["title"] == "Looking near 32 degrees"
    live.finish_without_proposal("Nothing near 32 degrees")
    now = session.agent()
    assert now["rows"][0]["title"] == "Nothing near 32 degrees"
    assert now["agent"]["title"] is None
    assert live.wait_for_reply(0) == []


def test_a_note_is_not_lost_to_a_wait_whose_caller_was_killed(window):  # noqa: F811
    session, state, server = window
    live = attach(state_dir=state)
    with socket.create_connection(server.server_address) as caller:
        caller.sendall(b"GET /api/agent/wait_for_reply?seconds=60 HTTP/1.1\r\n"
                       b"Host: 127.0.0.1\r\nAuthorization: Bearer "
                       + server.key.value.encode() + b"\r\n\r\n")
        while session.agent()["agent"]["state"] != "waiting":
            time.sleep(0.02)
    for _ in range(100):  # the window notices within a second or so
        if session.agent()["agent"]["state"] == "away":
            break
        time.sleep(0.05)
    assert session.agent()["agent"]["state"] == "away"
    session.agent_note({"text": "still here"})
    assert session.agent()["notes"][0]["read"] is False
    assert [r.text for r in live.wait_for_reply(0)] == ["still here"]


def test_a_note_written_before_the_wait_is_kept_and_shown(window):  # noqa: F811
    session, state, _ = window
    attach(state_dir=state)
    session.agent_note({"text": "try again"})
    live = attach(state_dir=state)
    assert "not read yet: note" in str(live) and live.unread[0].two_theta is None
    assert session.agent()["notes"][0]["read"] is False
    assert [r.text for r in live.wait_for_reply(0)] == ["try again"]


def test_answers_reach_the_agent_with_their_reason(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.01)
    first = live.propose(copy, "w", title="one").node
    session.agent_answer({"node_id": first, "answer": "decline", "reason": "too bold"})
    _edit(copy, 0.02)
    second = live.propose(copy, "w", title="two").node
    session.agent_answer({"node_id": second, "answer": "accept"})
    session.agent_answer({"node_id": second, "answer": "go_back"})
    said = live.wait_for_reply(0)
    assert [(r.kind, r.node, r.text) for r in said] == [
        ("declined", first, "too bold"), ("accepted", second, ""), ("went_back", second, "")]
    assert "too bold" in str(said[0]) and "no reason" in str(said[2])
    # the second goes on from the first, so taking it took both, and the reason
    # they gave for declining the first is not what they think of it now
    turn = next(t for t in _turns(session) if t["tip"] == first)
    assert (turn["answer"], turn["reason"]) == ("accepted", None)


def test_an_older_waiting_proposal_can_be_answered(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    nodes = []
    for value in (0.01, 0.02):
        copy = live.copy_project()
        _edit(copy, value)
        nodes.append(live.propose(copy, "w", title="t").node)
    assert session.agent()["waiting"] == nodes
    session.agent_answer({"node_id": nodes[0], "answer": "decline"})
    assert session.agent()["waiting"] == nodes[1:]


def test_what_auto_takes_is_not_told_as_the_persons_answer(window):  # noqa: F811
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.01)
    assert live.propose(copy, "w", title="t").status == "current"
    assert live.wait_for_reply(0) == []
    # undone by another way than Go back: the agent hears of it
    session.history_checkout({"node_id": session._agent_taken["from"]})
    assert [r.kind for r in live.wait_for_reply(0)] == ["went_back"]


def test_a_wait_is_bounded_and_ends_with_the_project(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    with pytest.raises(ValueError, match="again"):
        live.wait_for_reply(WAIT_MAX + 1)
    got: list = []

    def wait():
        try:
            got.append(live.wait_for_reply(60))
        except AttachError as exc:
            got.append(exc)

    waiter = threading.Thread(target=wait)
    waiter.start()
    while session.agent()["agent"]["state"] != "waiting":
        time.sleep(0.02)
    session.project_close()
    waiter.join(10)
    assert [exc.code for exc in got] == ["NO_PROJECT"]


def test_the_persons_routes_refuse_a_script():
    assert {("POST", "/api/agent/note"), ("POST", "/api/agent/stop")} <= PERSON_ROUTES


def test_a_note_sorts_by_the_steps_there_were_when_it_was_written(window):  # noqa: F811
    session, _, _ = window
    n = len(session.project.history)
    session.agent_note({"text": "before"})
    _edit(session.project, 0.01)
    session.agent_note({"text": "after"})
    assert [i["after"] for i in session.agent()["notes"]] == [n, n + 1]
    assert _turns(session)[-1]["index"] == n


def test_checks_and_notes_with_no_step_between_keep_the_order_they_happened(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    for k in range(2):
        live.finish_without_proposal(f"Check {k}")
        session.agent_note({"text": f"note {k}", "two_theta": [30.0, 35.0] if k else None})
    now = session.agent()
    said = sorted(now["notes"] + now["rows"], key=lambda i: i["seq"])
    assert [i.get("title") or i["text"] for i in said] == ["Check 0", "note 0", "Check 1", "note 1"]
    assert len({i["after"] for i in said}) == 1


# ----------------------------------------------------------------------
# the agent's fit, as it goes
# ----------------------------------------------------------------------
def _fit_standing_at(stage, copy, **how):
    """The copy's fit on a thread, standing at the start of ``stage``.

    Returns what lets it run to its end and gives the exceptions it raised.  The
    window is asked while the fit stands, however slow the machine.
    """
    at, go, raised = threading.Event(), threading.Event(), []

    def hold(event):
        if event["kind"] == "stage_start" and event["data"]["index"] == stage:
            at.set()
            go.wait(60)

    def work():
        try:
            copy.fit(events=hold, **how)
        except Exception as exc:  # noqa: BLE001 - handed to the test
            raised.append(exc)

    fit = threading.Thread(target=work, daemon=True)
    fit.start()
    assert at.wait(60), raised

    def let_go():
        go.set()
        fit.join(60)
        assert not fit.is_alive()
        return raised

    return let_go


def test_a_fit_in_the_copy_is_drawn_as_it_goes_and_leaves_a_row(window, monkeypatch):  # noqa: F811
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    assert session.agent_live({})["run"] is None
    let_go = _fit_standing_at(2, copy, plan="mccusker_default", two_theta_limits=(25.0, 60.0))
    run = session.agent_live({})["run"]
    assert run["index"] == 2 and run["written"] is not None
    assert len(run["curve"]["two_theta"]) == len(run["curve"]["y_calc"])
    under = [c - b for c, b in zip(run["curve"]["y_calc"], run["curve"]["y_background"], strict=True)]
    assert 0 < max(under) < max(run["curve"]["y_calc"])
    assert run["range"][0] >= 25.0 and run["range"][1] <= 60.0  # part of the pattern
    again = session.agent_live({"since": [str(run["written"])]})["run"]
    assert again["written"] == run["written"] and "curve" not in again
    assert let_go() == []
    assert session.agent_live({})["run"] is None
    rows = session.agent()["rows"]
    assert [(r["kind"], r["stopped"]) for r in rows] == [("fit", False)]
    assert rows[0]["rwp"] > 0


def test_go_back_stops_at_a_step_the_person_accepted(window):  # noqa: F811
    """The WP-2398 trial: going back from a fit auto took also dropped the
    excluded range the person had accepted before it, marked declined."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    first = live.propose(copy, "w", title="Accepted").node
    session.agent_answer({"node_id": first, "answer": "accept"})
    session.agent_mode({"mode": "auto"})
    for value in (0.003, 0.004):
        _edit(copy, value)
        last = live.propose(copy, "w", title="Taken")
        assert last.status == "current"
    session.agent_answer({"node_id": last.node, "answer": "go_back"})
    assert _head(session) == first
    assert session.project.history.nodes[first].notes["proposal_answer"] == "accepted"


def test_a_move_in_the_history_is_told_both_ways(window):  # noqa: F811
    session, state, _ = window
    live = attach(state_dir=state)
    start = _head(session)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "w", title="t")
    for step in (out.node, start, out.node):
        session.history_checkout({"node_id": step})
    assert [(r.kind, r.node) for r in live.wait_for_reply(0)] == [
        ("accepted", out.node), ("went_back", out.node), ("accepted", out.node)]


def test_an_agent_is_told_when_the_window_has_another_project(window, tmp_path):  # noqa: F811
    """Step ids repeat between projects, so it would answer for the wrong one."""
    session, state, _ = window
    live = attach(state_dir=state)
    shutil.copytree(session.project.path, tmp_path / "other.rex")
    heard: list = []

    def wait():
        with pytest.raises(AttachError) as exc:
            live.wait_for_reply(30)
        heard.append(exc.value.code)

    waiter = threading.Thread(target=wait)
    waiter.start()
    while session.agent()["agent"]["state"] != "waiting":
        time.sleep(0.02)
    session.project_open({"path": str(tmp_path / "other.rex")})
    waiter.join(20)
    assert heard == ["OTHER_PROJECT"]
    for call in (lambda: live.working("t"), lambda: live.finish_without_proposal("t"),
                 live.copy_project, lambda: live.wait_for_reply(0), live.result, live.report):
        with pytest.raises(AttachError, match="attach"):
            call()
    assert session.agent()["attached"] is False


def test_an_agents_fit_goes_on_while_the_person_looks_at_another_project(
        window, tmp_path, monkeypatch):  # noqa: F811
    """WP-2438: a click in the project bar left the fit running and lost to the
    window. The other project is a copy the person saved, whose steps begin as
    these do, so it could take the agent's steps for its own."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, _ = window
    mine, other = session.project.path, tmp_path / "other.rex"
    shutil.copytree(mine, other)
    live = attach(state_dir=state)
    copy = live.copy_project()
    live.working("From a worse start")
    let_go = _fit_standing_at(1, copy, plan="mccusker_default")
    session.agent_note({"text": "wait for me"})
    session.project_open({"path": str(other)})
    # nothing of it is said of the project on screen
    assert session.agent_live({})["run"] is None and session.agent()["rows"] == []
    assert not session.agent()["attached"]

    def row(path):
        listed = session.projects()
        return next(r for r in [*listed["projects"], *listed["elsewhere"]]
                    if r["path"] == str(path.resolve()))

    under = row(mine)["copies"]
    assert [(c["title"], c["run"]["index"], c["path"]) for c in under] == [
        ("From a worse start", 1, str(copy.path))]
    assert row(other)["copies"] == []
    # it is told so, and is not sent on to the project on screen
    steps = len(session.project.history)
    for call in (lambda: live.propose(copy, "w", title="t"), lambda: live.wait_for_reply(0)):
        with pytest.raises(AttachError, match="a fit running in it goes on") as exc:
            call()
        assert exc.value.code == "OTHER_PROJECT"
    assert len(session.project.history) == steps

    session.project_open({"path": str(mine)})
    assert session.agent_live({})["run"]["index"] == 1
    assert session.agent()["agent"]["title"] == "From a worse start"
    assert [r.text for r in live.wait_for_reply(0)] == ["wait for me"]
    assert let_go() == []
    assert session.agent_live({})["run"] is None
    assert [r["kind"] for r in session.agent()["rows"]] == ["fit"]
    live.propose(copy, "it fits from there too", title="A worse start ends in one place")
    done = row(mine)["copies"][0]
    assert (done["title"], done["run"]) == ("A worse start ends in one place", None)
    assert done["rwp"] == copy.history["head"].metrics.statistics.rwp


def test_an_agent_goes_on_with_a_project_the_person_renamed(window, tmp_path):  # noqa: F811
    """The agent names the project by where it was, and no project can be opened
    there again, so a refusal would never end."""
    session, state, _ = window
    old = session.project.path
    live = attach(state_dir=state)
    copy = live.copy_project()
    session.project_rename({"name": "renamed"})
    new = session.project.path
    session.agent_note({"text": "I renamed it"})
    assert [r.text for r in live.wait_for_reply(0)] == ["I renamed it"]
    assert live.copy_project().path.name == "renamed.rex"
    copy.refinement.set_values({"instrument.zero_shift": 0.03})
    assert live.propose(copy, "why", title="From before the rename").node in session.project.history.nodes
    # it is this project's old name and no other's
    shutil.copytree(new, tmp_path / "other.rex")
    session.project_open({"path": str(tmp_path / "other.rex")})
    with pytest.raises(AttachError) as exc:
        live.wait_for_reply(0)
    assert exc.value.code == "OTHER_PROJECT"
    # an agent at a project opened since at the old place means that one
    shutil.copytree(new, old)
    session.project_open({"path": str(old)})
    attach(state_dir=state)
    session.project_open({"path": str(new)})
    with pytest.raises(GuiError) as err:
        session.agents_project(str(old))
    assert err.value.code == "OTHER_PROJECT"


def test_a_note_is_not_told_to_another_projects_agent(window, tmp_path, monkeypatch):  # noqa: F811
    """A switch as a stop is looked up: the agent that is told is the one whose
    fit was stopped."""
    import rietx.gui.session as gui_session

    session, state, _ = window
    mine, other = session.project.path, tmp_path / "other.rex"
    shutil.copytree(mine, other)
    session.project_open({"path": str(other)})
    attach(state_dir=state)
    session.project_open({"path": str(mine)})
    copy = attach(state_dir=state).copy_project()
    (copy.path / "live" / "a run").mkdir(parents=True)

    def asked(folder, who):
        session.project_open({"path": str(other)})

    monkeypatch.setattr(gui_session.runs, "request_cancel", asked)
    session.agent_stop({"run": gui_session.runs.run_id_for(copy.path / "live" / "a run")})
    assert session._desk.unread() == []
    session.project_open({"path": str(mine)})
    assert [i["kind"] for i in session._desk.unread()] == ["stopped"]


def test_a_note_sent_as_the_project_closes_waits_for_it(window, tmp_path):  # noqa: F811
    """The wait that ends because another project opened gave the note to nobody
    and called it read."""
    session, state, _ = window
    mine = session.project.path
    shutil.copytree(mine, tmp_path / "other.rex")
    live = attach(state_dir=state)
    waiter = threading.Thread(target=lambda: pytest.raises(AttachError, live.wait_for_reply, 30))
    waiter.start()
    while session.agent()["agent"]["state"] != "waiting":
        time.sleep(0.02)
    with session._cond:     # both before the wait looks again
        session.agent_note({"text": "one more thing"})
        session.project_open({"path": str(tmp_path / "other.rex")})
    waiter.join(20)
    session.project_open({"path": str(mine)})
    assert session.agent()["notes"][0]["read"] is False
    assert [r.text for r in live.wait_for_reply(0)] == ["one more thing"]


def test_the_agent_of_a_project_made_anew_in_its_folder_is_not_its_agent(window, tmp_path):  # noqa: F811
    session, state, _ = window
    mine = session.project.path
    shutil.copytree(mine, tmp_path / "other.rex")
    attach(state_dir=state).copy_project()
    session.project_close()
    session.project_open({"path": str(mine)})
    assert session.agent()["attached"]
    session.project_open({"path": str(tmp_path / "other.rex")})
    log = mine / "history.jsonl"
    text = log.read_text(encoding="utf-8")
    made = re.search(r'"created_utc":\s*"([^"]+)"', text).group(1)
    log.write_text(text.replace(made, "2020-01-01T00:00:00+00:00", 1), encoding="utf-8")
    session.project_open({"path": str(mine)})
    assert not session.agent()["attached"]
    assert session.projects()["projects"][0]["copies"] == []


def test_a_window_that_lost_the_project_takes_no_proposal(window):  # noqa: F811
    """WP-2397's one writer: the agent's copy is its own to write, and its
    offer is refused with the window's own words once another program has the
    project. Nothing lands in a log somebody else is writing."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default")      # beside an open window, which holds only its own folder
    out = live.propose(copy, "w", title="One")
    _edit(copy, 0.003)
    n = len(session.project.history)
    # another reading of the folder, which writes a step the window has not seen
    _edit(Project.open(session.project.path), 0.004)
    with pytest.raises(AttachError, match="Your copy is safe") as exc:
        live.propose(copy, "w", title="Two")
    assert exc.value.code == "PROJECT_CHANGED"
    for body in ({"node_id": out.node, "answer": "accept"},
                 {"node_id": out.node, "answer": "decline"}):
        with pytest.raises(Exception) as refused:
            session.agent_answer(body)      # the server says both as a 409
        assert refused.value.code == "PROJECT_CHANGED"
    assert len(session.project.history) == n
    assert PROPOSAL_ANSWER_NOTE not in session.project.history[out.node].notes
    assert session.run_state()["state"] == "idle"


def test_auto_asks_while_the_agent_has_something_unread(window):  # noqa: F811
    """The trial's agent offered the fit the person had just said no to."""
    session, state, _ = window
    live = attach(state_dir=state)
    session.agent_mode({"mode": "auto"})
    copy = live.copy_project()
    _edit(copy, 0.002)
    session.agent_note({"text": "Not that one"})
    out = live.propose(copy, "w", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["unread"])
    assert [r.text for r in out.unread] == ["Not that one"] and "Not that one" in str(out)
    live.wait_for_reply(0)
    _edit(copy, 0.003)
    assert live.propose(copy, "w", title="t").status == "current"


def test_an_ended_fit_is_told_once(window, monkeypatch):  # noqa: F811
    """By the proposal it led to, or by the title that closes the try."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    live.propose(copy, "w", title="t")
    assert session.agent_live({})["run"] is None
    assert session.agent()["rows"] == []
    # a try the agent names and never closes keeps its name
    live.working("One more term")
    live.copy_project().fit(plan="mccusker_default")
    live.working("A wider range")
    live.copy_project().fit(plan="mccusker_default")
    live.finish_without_proposal("No better")
    first, row = session.agent()["rows"]
    assert (first["kind"], first["title"]) == ("fit", "One more term")
    assert row["kind"] == "no_proposal" and row["rwp"] > 0


def test_stop_ends_the_agents_fit_and_the_row_says_so(window, monkeypatch):  # noqa: F811
    from rietx import RefinementCancelled

    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    session, state, _ = window
    copy = attach(state_dir=state).copy_project()
    let_go = _fit_standing_at(1, copy, plan="mccusker_default")
    run = session.agent_live({})["run"]
    with pytest.raises(GuiError):
        session.agent_stop({"run": "../../elsewhere"})
    assert session.agent_stop({"run": run["id"]}) == {"stopping": run["id"]}
    assert session.agent_live({})["run"]["stopping"]
    assert [type(exc) for exc in let_go()] == [RefinementCancelled]
    assert session.agent_live({})["run"] is None
    assert session.agent()["rows"][-1]["stopped"] is True
    # said to the agent too, since a fit past its last evaluation never reads it
    assert session.agent_wait_for_reply({"seconds": ["0"]})["items"][0]["kind"] == "stopped"


def test_the_head_says_whether_the_agent_read_a_note_or_an_answer():
    """After a Decline the head said "Agent has read your note" (found 2026-12-20)."""
    from rietx.gui.agent import AgentDesk

    desk = AgentDesk()

    def give(*kinds):
        for kind in kinds:
            desk.send(kind, 0)
        desk.wait_begins()
        desk.wait_ends(heard=True)
        return desk.state()

    assert give("declined") | {"since": 0} == {
        "state": "read", "title": None, "since": 0, "heard": "answer"}
    assert give("note")["heard"] == "note"
    assert give("went_back", "note")["heard"] == "both"
    assert give("stopped")["heard"] == "answer"


def test_the_line_speaks_of_the_newest_note():
    """"Agent has read your note" stood over a note marked ``sent`` (2026-12-28)."""
    from rietx.gui.agent import AgentDesk

    desk = AgentDesk()

    def read(*kinds):
        for kind in kinds:
            desk.send(kind, 0)
        desk.wait_begins()
        desk.wait_ends(heard=True)

    read("note")
    assert desk.state()["state"] == "read"
    desk.send("note", 0)
    assert desk.state()["state"] == "away"
    read()
    assert (desk.state()["state"], desk.state()["heard"]) == ("read", "note")
    # an answer it has not been given leaves the newest note read
    desk.send("declined", 0)
    assert desk.state()["state"] == "read"
    # and the same holds of an answer
    read()
    assert desk.state()["heard"] == "answer"
    desk.send("accepted", 0)
    assert desk.state()["state"] == "away"
    # work it has named goes on, whatever waits for it
    desk.working("Freeing the cell")
    assert desk.state()["state"] == "working"
