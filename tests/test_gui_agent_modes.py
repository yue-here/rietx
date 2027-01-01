"""Whether an agent's proposal waits for the person or becomes their fit (WP-2392).

What each test would catch: a script that can let itself through; a fit the
person was working on replaced while they were working on it; a proposal that
vanishes when declined; a way back that lands somewhere else.
"""

from __future__ import annotations

import inspect
import json
import shutil
import threading
from typing import get_args

import pytest

from rietx.gui import AttachError, GuiError, GuiSession, attach, attached, serve
from rietx.gui.attached import PROPOSAL_ANSWER_NOTE, WAITING, AttachedGui, Proposal
from rietx.gui.server import PERSON_ROUTES, ROUTES
from rietx.project import Project
from rietx.schemas.plan import StageSpec
from tests.test_gui_server import Client
from tests.test_step_covariance import _derived, _same, _second_phase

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
    """A window on a copy of it: the session, its state dir and its server."""
    shutil.copytree(fitted, tmp_path / "fap.rex")
    session = GuiSession(Project.open(tmp_path / "fap.rex"), state_dir=tmp_path / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    yield session, tmp_path / "state", server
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
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "fitted again", title="A try")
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
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    out = live.propose(copy, "fitted again", title="A try")
    # the person went on, so the branch does not start from where they are
    _edit(session.project, 0.001)
    mine = _head(session)
    answer = session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert answer["head"] == _head(session) == out.node
    assert answer["notice"]["state"] == "current" and answer["notice"]["from"] == mine
    # the curve and the report are the proposed fit's, with no fit run here
    assert session.result()["result"]["statistics"]["rwp"] == pytest.approx(out.rwp, rel=1e-9)
    assert session.report()["report"]
    assert "(current)" in str(attach(state_dir=state))
    back = session.agent_answer({"node_id": out.node, "answer": "go_back"})
    assert back["head"] == _head(session) == mine and back["notice"] is None
    assert out.node in session.project.history.nodes
    # they accepted it and left it, which is no decline (WP-2417)
    assert "(was current, and they left it)" in str(attach(state_dir=state))
    assert _answers(session.project, out.node) == ["accepted"]


@pytest.mark.parametrize("first", ["decline", "go_back"])
def test_an_answered_proposal_can_be_accepted_later(window, first):
    """A changed mind, after the person's own work has gone on (WP-2417)."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    before = list(session.project.doc.excluded_regions)
    copy.set_excluded_regions([(15.0, 20.0)])
    _edit(copy, 0.002)
    out = live.propose(copy, "a zero shift", title="A try", project_settings=["excluded_regions"])
    if first == "go_back":
        session.agent_answer({"node_id": out.node, "answer": "accept"})
    session.agent_answer({"node_id": out.node, "answer": first, "reason": "not yet"})
    assert list(session.project.doc.excluded_regions) == before
    _edit(session.project, 0.001)
    mine = _head(session)
    live.wait_for_reply(0)
    again = session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert again["head"] == _head(session) == out.node and again["taken"]["from"] == mine
    # the settings offered with it come back too, and nothing is lost
    assert [tuple(r) for r in session.project.doc.excluded_regions] == [(15.0, 20.0)]
    assert mine in session.project.history.nodes
    # the agent is told, and the reason given with the first answer is not this one's
    assert [(r.kind, r.node) for r in live.wait_for_reply(0)] == [("accepted", out.node)]
    assert not session.project.history[out.node].notes.get("proposal_reason")
    assert "(current)" in str(attach(state_dir=state))
    # one that is current, or that the person works on from, has no second Accept
    with pytest.raises(GuiError, match="not what the window asks about"):
        session.agent_answer({"node_id": out.node, "answer": "accept"})


def test_decline_moves_nothing_and_deletes_nothing(window):
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    first = live.propose(copy, "a zero shift", title="A try")
    _edit(copy, 0.003)
    out = live.propose(copy, "and a better one", title="A try")
    # one notice for the line, not one for each
    assert _notice(session)["count"] == 2 and _notice(session)["node"] == out.node
    session.agent_answer({"node_id": out.node, "answer": "decline"})
    assert _head(session) == mine and _notice(session) is None
    tree = Project.open(shutil.copytree(
        session.project.path, state.parent / "again.rex")).history
    for node in (first.node, out.node):
        assert tree[node].notes[PROPOSAL_ANSWER_NOTE] == "declined"
    assert str(attach(state_dir=state)).count("(declined)") == 2


def _answers(project, step):
    """Every answer the log holds for ``step``, in order: a reader of the log, such
    as an agent waiting for one, hears each."""
    lines = (project.path / "history.jsonl").read_text(encoding="utf-8").splitlines()
    notes = [a["notes"] for line in lines if (a := json.loads(line).get("annotation"))
             and a["node_id"] == step]
    return [n[PROPOSAL_ANSWER_NOTE] for n in notes if PROPOSAL_ANSWER_NOTE in n]


def _title_row(session, node):
    """The offer as the panel's row shows it."""
    return next(t for t in session.history()["turns"] if t["tip"] == node)


@pytest.mark.parametrize("left", ["decline", "go_back", "undo"])
@pytest.mark.parametrize("mode", ["approval", "auto"])
def test_an_offer_the_person_left_waits_again_when_it_is_offered_again(window, left, mode):
    """One step, one row: the new title and reason, and no answer until they give one."""
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    first = live.propose(copy, "a zero shift", title="A try")
    if left != "decline":
        session.agent_answer({"node_id": first.node, "answer": "accept"})
    if left == "undo":
        session.history_checkout({"node_id": mine})
    else:
        session.agent_answer({"node_id": first.node, "answer": left, "reason": "not now"})
    live.wait_for_reply(0)
    session.agent_mode({"mode": mode})
    n = len(session.project.history)
    out = attach(state_dir=state).propose(copy, "the other try is worse", title="The better one")
    assert (out.nodes, out.node, out.parent) == (first.nodes, first.node, mine)
    # auto does not bring back what they left without asking
    assert (out.status, out.waiting_because) == (
        "waiting", WAITING["approval" if mode == "approval" else "declined"])
    assert len(session.project.history) == n and _head(session) == mine
    notice, row = _notice(session), _title_row(session, out.node)
    assert (notice["state"], notice["node"], notice["title"], notice["why"]) == (
        "waiting", out.node, "The better one", "the other try is worse")
    assert (row["title"], row["why"], row["answer"], row["reason"]) == (
        "The better one", "the other try is worse", None, None)
    assert "(waiting): The better one" in str(attach(state_dir=state))
    # the log says it too, to whoever opens the project next
    again = GuiSession(Project.open(shutil.copytree(
        session.project.path, state.parent / "again.rex")), state_dir=state.parent / "s2")
    assert _notice(again)["node"] == out.node
    again.close()
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    assert _head(session) == out.node
    assert _title_row(session, out.node)["answer"] == "accepted"


def test_auto_does_not_take_what_goes_on_from_an_offer_made_again(window):
    """Its answer is cleared, and the person has still not taken it back."""
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    first = live.propose(copy, "a zero shift", title="A try")
    session.agent_answer({"node_id": first.node, "answer": "decline"})
    live.wait_for_reply(0)
    session.agent_mode({"mode": "auto"})
    live.propose(copy, "it is real", title="A try")
    _edit(copy, 0.003)
    out = live.propose(copy, "and a better one", title="Another try")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["declined"])
    assert _head(session) == mine


def test_offering_what_waits_or_what_they_have_says_which(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    _edit(copy, 0.003)
    out = live.propose(copy, "a zero shift", title="A try")

    def refused(node="head"):
        log = (session.project.path / "history.jsonl").read_bytes()
        with pytest.raises(AttachError) as err:
            live.propose(copy, "again", title="Another title", node=node)
        assert (session.project.path / "history.jsonl").read_bytes() == log
        return err.value.code, str(err.value)

    code, said = refused()
    assert code == "OFFER_WAITS" and out.node in said and "A try" in said
    # a step that came with an offer was never one itself
    assert refused(copy.history["head"].parents[0])[0] == "NOTHING_NEW"
    session.agent_answer({"node_id": out.node, "answer": "accept"})
    code, said = refused()
    assert code == "OFFER_TAKEN" and "stands on" in said
    _edit(session.project, 0.004)
    code, said = refused()
    assert code == "OFFER_TAKEN" and "goes on from" in said


def test_an_offer_made_again_carries_the_settings_that_differ_now(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    copy.set_excluded_regions([(30.0, 31.0)])
    copy.fit(plan="mccusker_default")
    out = live.propose(copy, "a holder line", title="Leave it out",
                       project_settings=["excluded_regions"])
    session.agent_answer({"node_id": out.node, "answer": "decline"})
    live.wait_for_reply(0)
    # the person has made the exclusion themselves since
    session.project_patch({"excluded_regions": [[30.0, 31.0]]})
    out = live.propose(copy, "fitted without the line", title="The fit without it")
    assert out.project_settings == {}
    assert _title_row(session, out.node)["settings"] == {}


def test_the_persons_own_note_on_a_step_outlives_a_second_offer(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "a zero shift", title="A try")
    session.agent_answer({"node_id": out.node, "answer": "decline"})
    session.project.history.annotate(out.node, label="ask Mike")
    live.wait_for_reply(0)
    live.propose(copy, "it is real", title="A try")
    node = session.project.history[out.node]
    assert (node.label, node.notes["proposed"]) == ("ask Mike", "it is real")


def test_a_proposal_is_answered_once(window):
    """Marked accepted when it becomes current, and by no later checkout onto its
    line; the same for a decline, an undo and redo across it, and a reopen."""
    session, state, project = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.004)
    step = live.propose(copy, "a zero shift", title="A try").node
    session.agent_answer({"node_id": step, "answer": "accept"})
    assert _answers(session.project, step) == ["accepted"]
    said = session._agent_n
    _edit(session.project, 0.005)
    after = _head(session)
    for node in (step, after, mine, step, after):  # undo twice, redo twice
        session.history_checkout({"node_id": node})
    assert _answers(session.project, step) == ["accepted"]
    assert session._agent_n == said
    # declined: the second press is refused, and a move of the person's own adds none
    _edit(copy, 0.006)
    other = live.propose(copy, "another", title="A try").node
    session.agent_answer({"node_id": other, "answer": "decline"})
    with pytest.raises(GuiError):
        session.agent_answer({"node_id": other, "answer": "decline"})
    session.history_checkout({"node_id": mine})
    assert _answers(session.project, other) == ["declined"]
    session.history_checkout({"node_id": step})
    path = session.project.path
    session.project_close()
    session.project_open({"path": str(path)})
    assert (_answers(session.project, step), _answers(session.project, other)) == (
        ["accepted"], ["declined"])
    session.history_checkout({"node_id": step})
    assert _answers(session.project, step) == ["accepted"]


def test_auto_does_not_bring_back_a_fit_the_person_undid(window):
    """Undo is a plain checkout, and the step it lands on is on the line of the
    agent's next proposal."""
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    assert live.propose(copy, "try 1", title="A try").status == "current"
    session.history_checkout({"node_id": mine})
    _edit(copy, 0.003)
    out = live.propose(copy, "try 2", title="A try")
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
        out = live.propose(copy, f"try {n}", title="A try")
        assert (out.status, out.waiting_because) == ("current", None)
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
    out = live.propose(copy, "try 4", title="A try")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["declined"])
    assert _head(session) == mine


def test_a_step_of_the_persons_own_ends_the_notice(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    live.propose(copy, "a zero shift", title="A try")
    _edit(session.project, 0.0)
    assert _notice(session) is None
    # and the next line of proposals goes back to that step
    copy = attach(state_dir=state).copy_project()
    mine = _head(session)
    _edit(copy, 0.004)
    out = live.propose(copy, "another", title="A try")
    assert _notice(session)["from"] == mine and _notice(session)["count"] == 1
    assert _head(session) == out.node


def test_auto_asks_while_the_person_has_unapplied_edits(window):
    session, state, _ = window
    session.agent_mode({"mode": "auto"})
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    session.recovery_put({"project": str(session.project.path), "head": mine, "draft": {
        "count": 1, "params": {"pending": {"instrument.zero_shift": "0.1"}}}})
    out = live.propose(copy, "a zero shift", title="A try")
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
    out = live.propose(copy, "a zero shift", title="A try")
    assert (out.status, out.waiting_because) == ("waiting", WAITING["moved"])
    assert _head(session) == mine


@pytest.mark.parametrize("mode", get_args(attached.AgentMode))
def test_a_proposal_waits_for_a_running_fit_and_then_asks(window, mode, monkeypatch):
    session, state, _ = window
    session.agent_mode({"mode": mode})
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    session._state = "running"
    # the fit ends once the proposal waits for it, never after a set time: a
    # proposal slower than that time would meet an idle window (#2588)
    asked, wait_for = threading.Event(), session._cond.wait_for

    def seen(predicate, timeout=None):
        asked.set()  # the lock is held here, so `end` runs only once this waits
        return wait_for(predicate, timeout)

    monkeypatch.setattr(session._cond, "wait_for", seen)

    def end():
        asked.wait(30)
        with session._cond:
            session._state = "idle"
            session._cond.notify_all()

    thread = threading.Thread(target=end)
    thread.start()
    out = live.propose(copy, "while you fitted", title="A try")
    thread.join()
    assert asked.is_set()
    assert out.status == "waiting"
    assert out.waiting_because == WAITING["approval" if mode == "approval" else "running"]


def test_changing_the_mode_takes_nothing_that_waits(window):
    session, state, _ = window
    live = attach(state_dir=state)
    mine, copy = _head(session), live.copy_project()
    _edit(copy, 0.002)
    live.propose(copy, "a zero shift", title="A try")
    session.agent_mode({"mode": "auto"})
    assert _head(session) == mine and _notice(session)["state"] == "waiting"
    # the next one starts from the person's step, through the one that waits
    _edit(copy, 0.003)
    out = live.propose(copy, "more", title="A try")
    assert out.status == "current" and _notice(session)["count"] == 2


def test_what_auto_took_is_said_while_an_older_proposal_waits(window):
    """The page reads the fit again on ``taken``: the notice is about the other."""
    session, state, _ = window
    live = attach(state_dir=state)
    first, second = live.copy_project(), live.copy_project()
    _edit(first, 0.002)
    waiting = live.propose(first, "left waiting", title="A try")
    assert session.agent()["taken"] is None
    mine = _head(session)
    session.agent_mode({"mode": "auto"})
    _edit(second, 0.003)
    out = live.propose(second, "another line", title="A try")
    assert out.status == "current" and _head(session) == out.node
    answer = session.agent()
    assert answer["notice"]["node"] == waiting.node
    assert answer["taken"] == {"node": out.node, "why": "another line", "from": mine,
                               "kept": []}


def test_a_proposal_that_ran_no_fit_shows_no_rwp_as_its_own(window):
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.2)
    assert live.propose(copy, "far off", title="A try").rwp is None
    assert _notice(session)["rwp"] is None and _notice(session)["rwp_before"] is not None


def test_an_answer_given_in_the_copy_is_not_the_persons(window):
    """A copy can be open in a window too, and take proposals of its own."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    copy.history.annotate("head", notes={attached.PROPOSED_NOTE: "to the copy",
                                         PROPOSAL_ANSWER_NOTE: "accepted", "mine": "kept"})
    out = live.propose(copy, "to the person", title="A try")
    assert _notice(session)["node"] == out.node and _notice(session)["count"] == 1
    notes = session.project.history.nodes[out.node].notes
    assert PROPOSAL_ANSWER_NOTE not in notes and notes["mine"] == "kept"


def test_declining_during_a_run_leaves_the_logs_head_to_the_run(window):
    """A stage is in the log a moment before the working state stands at it."""
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    out = live.propose(copy, "a zero shift", title="A try")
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
    out = attach(state_dir=state).propose(copy, "a zero shift", title="A try")
    session.project.refinement.checkout(out.node)
    _edit(session.project, 0.003)
    assert _notice(session) is None
    assert "(current): A try" in str(attach(state_dir=state))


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
    out = attach(state_dir=state).propose(copy, "two edits", title="A try")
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
    session, state, _ = window
    live = attach(state_dir=state)
    copy = live.copy_project()
    _edit(copy, 0.002)
    asked = []
    real = attached._call

    def spy(url, method, path, body=None, **kw):
        asked.append((method, path.partition("?")[0]))
        return real(url, method, path, body, **kw)

    monkeypatch.setattr(attached, "_call", spy)
    calls = {"propose": lambda: live.propose(copy, "why", title="A try"),
             "copy_project": live.copy_project, "result": live.result, "report": live.report,
             "working": lambda: live.working("A try"), "wait_for_reply": lambda: live.wait_for_reply(0),
             "finish_without_proposal": lambda: live.finish_without_proposal("A try")}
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
    assert {p for p in inspect.signature(live.propose).parameters} == {
        "project", "why", "title", "project_settings", "node"}
    assert session.agent()["mode"] == "approval"
    with pytest.raises(AttributeError):
        live.proposal_mode = "auto"
    # nor does an argument slipped into the one thing it posts
    _edit(copy, 0.003)
    with pytest.raises(AttachError, match="'mode', 'status'"):
        real(live.url, "POST", "/api/history/propose",
             {"copy": str(copy.path), "why": "x", "title": "x", "mode": "auto",
              "status": "accepted"}, key=live._key)
    assert session.agent()["mode"] == "approval"


@pytest.mark.parametrize("route", sorted(PERSON_ROUTES))
def test_a_script_is_refused_the_persons_routes_and_a_page_is_not(window, route):
    session, _, server = window
    port = server.server_address[1]
    client = Client(port, server.key.value)
    assert route in ROUTES
    body = {"mode": "auto", "node_id": "n0001", "answer": "accept"}
    status, answer = client.request(*route, body)
    assert (status, answer["error"]["code"]) == (403, "PERSON_ONLY")
    assert session.agent()["mode"] == "approval"
    status, _ = client.request(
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
    attach(state_dir=state).propose(copy, "a zero shift", title="A try")
    _, _, frame, _ = session.follow(seq, key, timeout=0)
    assert frame["agent"]["mode"] == "approval" and frame["agent"]["n"] > 0


def mixture_window(folder):
    """A served window on two phases, fitted once in it: the session and its server."""
    from tests.test_project import _write_xye
    from tests.test_refine_synthetic import perturbed_models, synthesize

    structure, ins = perturbed_models()
    structure.phases.append(_second_phase())
    project = Project.create(
        folder / "mix.rex", structure=structure, instrument=ins,
        pattern=_write_xye(folder / "mix.xye", synthesize(extra_phases=[_second_phase()])))
    session = GuiSession(project, state_dir=folder / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    session.run({"kind": "fit"})
    session._worker.join(120)
    return session, server


def test_every_move_of_the_head_gives_the_fits_esds_and_an_edit_none(tmp_path):
    """Accept, Go back, ⌘Z, ⇧⌘Z and Restore, on a mixture: each esd is the fit's
    own to ``RECORD_AGREEMENT``, whoever reads it (WP-1990; WP-2404 found the
    weight fractions' gone after Accept)."""
    session, server = mixture_window(tmp_path)
    try:
        live = attach(state_dir=tmp_path / "state")
        mine, own = _head(session), _derived(live.result())
        assert {"wt larger cell", "V 1"} <= own.keys()
        copy = live.copy_project()
        theirs = _derived(copy.refinement.run_stage(
            copy.data, StageSpec(name="size", turn_on=["phases.1.lor_size"])))
        offer = live.propose(copy, "it is broader", title="Free the size").node

        def at(node, fit):
            assert _head(session) == node
            _same(_derived(live.result()), fit)
            table = {r["path"]: r["esd"] for r in session.params()["parameters"]}
            for path in (k[4:] for k in fit if k.startswith("row ")):
                assert table[path] == pytest.approx(fit[f"row {path}"], rel=1e-9), path

        def move(node, settings="put_back"):
            session.history_checkout({"node_id": node, "settings": settings})

        session.agent_answer({"node_id": offer, "answer": "accept"})
        at(offer, theirs)
        session.agent_answer({"node_id": offer, "answer": "go_back"})
        at(mine, own)
        # an edit is no fit: it has no esd to give, before a move and after one
        session.params_patch({"values": {"instrument.zero_shift": 0.003}})
        edited = _head(session)
        move(mine, "keep")
        at(mine, own)
        move(edited, "keep")
        with pytest.raises(AttachError, match="never fitted"):
            live.result()
        assert not _derived(session.project.refinement.result_)
        assert not any(r["esd"] for r in session.params()["parameters"])
        move(offer)
        at(offer, theirs)
        # a parameter fixed since keeps the fit's values, and gains no esd: the
        # step still states the fit that freed it
        session.params_patch({"vary": {"phases.1.lor_size": False}})
        fixed = _head(session)
        assert fixed != offer
        move(mine)
        move(fixed)
        at(fixed, theirs)
    finally:
        server.shutdown()
        session.close()
