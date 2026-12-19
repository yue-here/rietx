"""Whether an agent's proposal waits for the person or becomes their fit (WP-2392).

What each test would catch: a script that can let itself through; a fit the
person was working on replaced while they were working on it; a proposal that
vanishes when declined; a way back that lands somewhere else.
"""

from __future__ import annotations

import inspect
import shutil
import threading
import time
from typing import get_args

import pytest

from rietx.gui import AttachError, GuiSession, attach, attached, serve
from rietx.gui.attached import PROPOSAL_ANSWER_NOTE, WAITING, AttachedGui, Proposal
from rietx.gui.server import PERSON_ROUTES, ROUTES
from rietx.project import Project
from tests.test_gui_server import Client

pytestmark = pytest.mark.xdist_group("gui-agent")


@pytest.fixture(scope="module")
def fitted(tmp_path_factory):
    """The fluorapatite example, fitted once, as a folder to copy."""
    state = tmp_path_factory.mktemp("state")
    session = GuiSession(state_dir=state)
    session.example_open({"name": "fap"})
    session.run({"kind": "fit"})
    session._worker.join(120)
    path = session.project.path
    session.close()
    return path


@pytest.fixture
def window(fitted, tmp_path):
    """A window on a copy of it: the session, its state dir and its port."""
    shutil.copytree(fitted, tmp_path / "fap.rex")
    session = GuiSession(Project.open(tmp_path / "fap.rex"), state_dir=tmp_path / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    yield session, tmp_path / "state", server.server_address[1]
    server.shutdown()
    session.close()


def _edit(project, value):
    project.refinement.set_values({"instrument.zero_shift": value})


def _head(session):
    """Where the person is, which memory and the log must agree on."""
    head = session.project.refinement._head_id
    assert session.project.history.head == head
    return head


def _notice(session):
    return session.agent()["notice"]


def test_approval_is_the_default_and_the_fit_waits(window):
    session, state, _ = window
    live = attach(state_dir=state)
    assert live.proposal_mode == "approval" and "approval mode" in str(live)
    mine = _head(session)
    copy = live.copy_project()
    copy.fit()
    out = live.propose(copy, "fitted again", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["approval"])
    assert _head(session) == mine
    notice = _notice(session)
    assert (notice["state"], notice["node"], notice["why"]) == (
        "waiting", out.node, "fitted again")
    assert notice["rwp"] == out.rwp and notice["rwp_before"] == out.rwp_before
    assert notice["held"] == "approval"


def test_accept_makes_it_current_with_its_fit_on_screen_and_go_back_returns(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.fit()
    out = live.propose(copy, "fitted again", title="t")
    # the person went on, so the branch does not start from where they are
    _edit(session.project, 0.001)
    mine = _head(session)
    answer = session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert answer["head"] == _head(session) == out.node
    assert answer["notice"]["state"] == "current" and answer["notice"]["from"] == mine
    # the curve and the report are the proposed fit's, with no fit run here
    assert session.result()["result"]["statistics"]["rwp"] == pytest.approx(out.rwp, rel=1e-9)
    assert session.report()["report"]
    assert "(accepted)" in str(attach(state_dir=state))
    back = session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert back["head"] == _head(session) == mine and back["notice"] is None
    assert out.node in session.project.history.nodes
    assert "(declined)" in str(attach(state_dir=state))


def test_decline_moves_nothing_and_deletes_nothing(window):
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    first = live.propose(copy, "a zero shift", title="t")
    _edit(copy, 0.003)
    out = live.propose(copy, "and a better one", title="t")
    # one notice for the line, not one for each
    assert _notice(session)["count"] == 2 and _notice(session)["node"] == out.node
    session.agent_answer({"node_id": out.node, "answer": "decline"})
    assert _head(session) == mine and _notice(session) is None
    tree = Project.open(shutil.copytree(
        session.project.path, state.parent / "again.rex")).history
    for node in (first.node, out.node):
        assert tree[node].notes[PROPOSAL_ANSWER_NOTE] == "declined"
    assert str(attach(state_dir=state)).count("(declined)") == 2


def test_auto_does_not_bring_back_a_fit_the_person_undid(window):
    """Undo is a plain checkout, and the step it lands on is on the line of the
    agent's next proposal."""
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    assert live.propose(copy, "try 1", title="t").status == "accepted"
    session.history_checkout({"node_id": mine})
    _edit(copy, 0.003)
    out = live.propose(copy, "try 2", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["declined"])
    assert _head(session) == mine


def test_auto_takes_each_and_go_back_returns_to_the_persons_own_step(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    assert live.proposal_mode == "auto"
    mine, copy = _head(session), live.copy_project()
    for n, value in enumerate((0.002, 0.003, 0.004), start=1):
        _edit(copy, value)
        out = live.propose(copy, f"try {n}", title="t")
        assert (out.status, out.waiting_because) == ("accepted", None)
        assert "now the person's working state" in str(out)
        assert _head(session) == out.node
    notice = _notice(session)
    assert (notice["state"], notice["count"], notice["from"], notice["why"]) == (
        "current", 3, mine, "try 3")
    # one way back, past all three
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert _head(session) == mine
    # the agent goes on from what the person went back from: they are asked
    _edit(copy, 0.005)
    out = live.propose(copy, "try 4", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["declined"])
    assert _head(session) == mine


def test_a_step_of_the_persons_own_ends_the_notice(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    live.propose(copy, "a zero shift", title="t")
    _edit(session.project, 0.0)
    assert _notice(session) is None
    # and the next line of proposals goes back to that step
    copy = attach(state_dir=state).copy_project()
    mine = _head(session)
    _edit(copy, 0.004)
    out = live.propose(copy, "another", title="t")
    assert _notice(session)["from"] == mine and _notice(session)["count"] == 1
    session.agent_answer({"node_id": out.node, "answer": "keep"})
    assert _notice(session) is None and _head(session) == out.node


def test_auto_asks_while_the_person_has_unapplied_edits(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    session.recovery_put({"project": str(session.project.path), "head": mine, "draft": {
        "count": 1, "params": {"pending": {"instrument.zero_shift": "0.1"}}}})
    out = live.propose(copy, "a zero shift", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["unapplied"])
    assert _head(session) == mine and _notice(session)["held"] == "unapplied"


def test_auto_asks_when_the_person_has_gone_on(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    _edit(session.project, 0.001)
    mine = _head(session)
    out = live.propose(copy, "a zero shift", title="t")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["moved"])
    assert _head(session) == mine


@pytest.mark.parametrize("mode", get_args(attached.AgentMode))
def test_a_proposal_waits_for_a_running_fit_and_then_asks(window, mode):
    session, state, _ = window
    session.agent_mode({"mode": mode})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    session._state = "running"

    def end():
        time.sleep(0.3)
        with session._cond:
            session._state = "idle"
            session._cond.notify_all()

    thread = threading.Thread(target=end)
    thread.start()
    started = time.monotonic()
    out = live.propose(copy, "while you fitted", title="t")
    thread.join()
    assert time.monotonic() - started >= 0.25
    assert out.status == "waiting"
    assert out.waiting_because == WAITING["approval" if mode == "approval" else "running"]


def test_changing_the_mode_takes_nothing_that_waits(window):
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    live.propose(copy, "a zero shift", title="t")
    session.agent_mode({"mode": "auto"})
    assert _head(session) == mine and _notice(session)["state"] == "waiting"
    # the next one starts from the person's step, through the one that waits
    _edit(copy, 0.003)
    out = live.propose(copy, "more", title="t")
    assert out.status == "accepted" and _notice(session)["count"] == 2


def test_what_auto_took_is_said_while_an_older_proposal_waits(window):
    """The page reads the fit again on ``taken``: the notice is about the other."""
    session, state, _ = window
    live = attach(state_dir=state)
    first, second = live.copy_project(), live.copy_project()
    _edit(first, 0.002)
    waiting = live.propose(first, "left waiting", title="t")
    assert session.agent()["taken"] is None
    session.agent_mode({"mode": "auto"})
    _edit(second, 0.003)
    out = live.propose(second, "another line", title="t")
    assert out.status == "accepted" and _head(session) == out.node
    answer = session.agent()
    assert answer["notice"]["node"] == waiting.node
    assert answer["taken"] == {"node": out.node, "why": "another line"}


def test_a_proposal_that_ran_no_fit_shows_no_rwp_as_its_own(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.2)
    assert live.propose(copy, "far off", title="t").rwp is None
    assert _notice(session)["rwp"] is None and _notice(session)["rwp_before"] is not None


def test_an_answer_given_in_the_copy_is_not_the_persons(window):
    """A copy can be open in a window too, and take proposals of its own."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    copy.history.annotate("head", notes={attached.PROPOSED_NOTE: "to the copy",
                                         PROPOSAL_ANSWER_NOTE: "accepted", "mine": "kept"})
    out = live.propose(copy, "to the person", title="t")
    assert _notice(session)["node"] == out.node and _notice(session)["count"] == 1
    notes = session.project.history.nodes[out.node].notes
    assert PROPOSAL_ANSWER_NOTE not in notes and notes["mine"] == "kept"


def test_declining_during_a_run_leaves_the_logs_head_to_the_run(window):
    """A stage is in the log a moment before the working state stands at it."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "a zero shift", title="t")
    tree, ref = session.project.history, session.project.refinement
    was = ref._head_id
    _edit(session.project, 0.001)
    stage, ref._head_id = ref._head_id, was
    session.agent_answer({"node_id": out.node, "answer": "decline"})
    assert tree.head == stage


def test_a_proposal_taken_outside_the_window_is_not_asked_about(window):
    """The person goes on in Python, where no checkout writes an answer."""
    session, state, _ = window
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    out = attach(state_dir=state).propose(copy, "a zero shift", title="t")
    session.project.refinement.checkout(out.node)
    _edit(session.project, 0.003)
    assert _notice(session) is None
    assert "(accepted): a zero shift" in str(attach(state_dir=state))


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_step_without_its_intensities_draws_no_curve(window, mode):
    """Replayed, it drew equal intensities and an Rwp over 300 %."""
    session, state, _ = window
    session.project_patch({"mode": mode})
    session.run({"kind": "fit"})
    session._worker.join(120)
    fitted_rwp = session.result()["result"]["statistics"]["rwp"]
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.0005)
    _edit(copy, 0.001)
    out = attach(state_dir=state).propose(copy, "two edits", title="t")
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert _head(session) == out.node
    assert session.project.refinement.result_ is None
    # the fit the person goes back to recorded its own, and is drawn
    session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert session.result()["result"]["statistics"]["rwp"] == pytest.approx(
        fitted_rwp, rel=0.05)


def test_the_mode_is_the_open_projects_and_starts_at_approval(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    session.project_open({"path": str(session.project.path)})
    assert session.agent()["mode"] == "approval"


def test_no_verb_of_an_attached_window_reaches_the_mode_or_an_answer(window, monkeypatch):
    """Every public callable is called, and the requests it makes are read."""
    session, state, port = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    asked = []
    real = attached._call

    def spy(url, method, path, body=None, **kw):
        asked.append((method, path))
        return real(url, method, path, body, **kw)

    monkeypatch.setattr(attached, "_call", spy)
    calls = {"propose": lambda: live.propose(copy, "why", title="t"),
             "copy_project": live.copy_project, "result": live.result, "report": live.report,
             "wait": lambda: live.wait(0), "working": lambda: live.working("w"),
             "no_offer": lambda: live.no_offer("n")}
    public = {n for n, _ in inspect.getmembers(AttachedGui, callable)
              if not n.startswith("_")}
    assert public == set(calls)
    for call in calls.values():
        try:
            call()
        except AttachError:
            pass  # no fit has run in this window, so it has no result
    assert ("POST", "/api/history/propose") in asked
    assert not PERSON_ROUTES & set(asked)
    assert {p for p in inspect.signature(live.propose).parameters} == {"project", "why", "title", "node"}
    assert session.agent()["mode"] == "approval"
    with pytest.raises(AttributeError):
        live.proposal_mode = "auto"
    # nor does an argument slipped into the one thing it posts
    _edit(copy, 0.003)
    real(live.url, "POST", "/api/history/propose",
         {"copy": str(copy.path), "why": "x", "title": "x", "mode": "auto",
          "status": "accepted"})
    assert session.agent()["mode"] == "approval"


@pytest.mark.parametrize("route", sorted(PERSON_ROUTES))
def test_a_script_is_refused_the_persons_routes_and_a_page_is_not(window, route):
    session, _, port = window
    assert route in ROUTES
    body = {"mode": "auto", "node_id": "n0001", "answer": "accept"}
    status, answer = Client(port).request(*route, body)
    assert (status, answer["error"]["code"]) == (403, "PERSON_ONLY")
    assert session.agent()["mode"] == "approval"
    status, _ = Client(port).request(
        *route, body, headers={"Origin": f"http://127.0.0.1:{port}"})
    assert status != 403


def test_every_declared_status_and_reason_has_its_writer():
    """The values the tests above saw written are the ones declared."""
    source = inspect.getsource(GuiSession)
    for status in get_args(inspect.get_annotations(Proposal, eval_str=True)["status"]):
        assert f'"{status}"' in source
    why_held = inspect.getsource(GuiSession._why_held)
    assert all(f'return "{key}"' in why_held for key in WAITING)


def test_the_stream_says_that_something_changed(window):
    session, state, _ = window
    _, seq, _, key = session.follow(0, "", timeout=0)
    copy = attach(state_dir=state).copy_project()
    _edit(copy, 0.002)
    attach(state_dir=state).propose(copy, "a zero shift", title="t")
    _, _, frame, _ = session.follow(seq, key, timeout=0)
    assert frame["agent"]["mode"] == "approval" and frame["agent"]["n"] > 0


def test_a_second_checkout_on_an_accepted_line_is_no_news(window):
    """MVP rework R7: the person's own checkout onto the line of a proposal
    already accepted tells the agent nothing; ``working``/``no_offer`` leave
    the history alone and a feed row behind."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.004)
    out = live.propose(copy, "a zero shift", title="t")
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert [i["answer"] for i in live.wait(0.1)] == ["accepted"]
    mine = _edit(session.project, 0.005) or _head(session)
    session.history_checkout({"node_id": out.node})
    session.history_checkout({"node_id": mine})
    session.history_checkout({"node_id": out.node})
    assert live.wait(0.1) == []
    n = len(session.project.history.nodes)
    live.working("Trying a wider background")
    assert session.agent()["status"]["title"] == "Trying a wider background"
    live.no_offer("Trying a wider background")
    answer = session.agent()
    assert answer["status"] is None and answer["feed"][-1]["kind"] == "no_offer"
    assert len(session.project.history.nodes) == n
    with pytest.raises(ValueError):
        live.working("x" * 61)
