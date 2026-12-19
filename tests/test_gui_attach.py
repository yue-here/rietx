"""A script at the project a person has open (WP-2390).

What each test would catch: a person's working state moved by a proposal; a
step lost or renumbered wrongly; a copy of something else accepted; a window
found that is not there.
"""

from __future__ import annotations

import json
import os
import stat

import pytest

from rietx.gui import AttachError, GuiSession, attach, serve
from rietx.gui.attached import PROPOSED_FROM_NOTE, PROPOSED_NOTE, SERVERS_DIR_NAME
from rietx.project import Project

LOR = "phases.0.profile.lor_size"


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    """A window on the fluorapatite example, fitted once, and its state dir."""
    state = tmp_path_factory.mktemp("state")
    session = GuiSession(state_dir=state)
    session.example_open({"name": "fap"})
    server = serve(session, port=0, open_browser=False, block=False)
    session.run({"kind": "fit"})
    session._worker.join(120)
    yield session, state
    server.shutdown()
    session.close()


def _free_path(project):
    return next(r.path for r in project.parameters() if r.refinable and not r.vary)


def test_the_window_is_found_and_its_record_is_private(window):
    session, state = window
    live = attach(state_dir=state)
    assert live.path == session.project.path
    assert live.head == session.project.history.head
    assert live.running == "idle"
    record = state / SERVERS_DIR_NAME / f"{os.getpid()}.json"
    if os.name != "nt":
        assert stat.S_IMODE(record.stat().st_mode) == 0o600
    assert live.path.name in str(live)


def test_result_and_report_are_the_fit_on_the_screen(window):
    session, state = window
    live = attach(state_dir=state)
    res = session.project.refinement.result_
    got = live.result()
    assert got.model_dump_json() == res.model_dump_json()
    assert (live.report().model_dump_json()
            == session.project.refinement.report(
                plan=session._effective_plan()).model_dump_json())


def test_a_proposal_is_a_branch_and_moves_nothing(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    ref = session.project.refinement
    before = (ref._head_id, session.project.history.head, len(session.project.history),
              ref.structure.model_dump_json())
    copy = live.copy(tmp_path)
    assert copy.path != live.path and not (copy.path / "live").exists()
    path = _free_path(copy)
    copy.refinement.set_vary(path, True)
    copy.fit()
    # the person goes on meanwhile, so the ids the copy minted are taken
    ref.set_vary(path, True)
    moved = ref._head_id
    out = live.propose(copy, "one more width")
    assert out.parent == before[0]
    assert out.node not in {n["id"] for n in live.nodes} and out.node != moved
    tree = session.project.history
    assert (ref._head_id, tree.head) == (moved, moved)
    assert tree[out.node].notes[PROPOSED_NOTE] == "one more width"
    assert tree[out.node].state == copy.history["head"].state
    # what the copy's fit noted on its step comes too: a checkout reads it
    assert copy.history["head"].notes.items() <= tree[out.node].notes.items()
    assert copy.history["head"].notes
    # every step that came says so, the reason is on the one offered
    assert all(tree[k].notes[PROPOSED_FROM_NOTE] == str(copy.path) for k in out.nodes)
    assert [k for k in out.nodes if PROPOSED_NOTE in tree[k].notes] == [out.node]
    assert out.settings_differ == {}
    # the log reloads to the same tree, with the working state where it was
    again = type(tree).load(session.project.path / "history.jsonl")
    assert again.order == tree.order and again.head == moved
    assert "(not taken): one more width" in str(attach(state_dir=state))
    session.history_checkout({"node_id": out.node})
    assert "(taken): one more width" in str(attach(state_dir=state))
    assert ref.structure.model_dump_json() != before[3]


def test_what_cannot_be_proposed_is_refused_by_name(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    n = len(session.project.history)
    copy = live.copy(tmp_path / "a")
    with pytest.raises(AttachError, match="already has") as err:
        live.propose(copy, "nothing")
    assert err.value.code == "NOTHING_NEW"
    other = GuiSession(state_dir=tmp_path / "other")
    other.example_open({"name": "nac"})
    with pytest.raises(AttachError, match="not a copy of the project"):
        live.propose(other.project, "another pattern")
    other.close()
    with pytest.raises(AttachError, match="does not read as a project"):
        live.propose(tmp_path, "no project")
    with pytest.raises(AttachError, match="say why"):
        live.propose(copy, " ")
    session._state = "running"
    try:
        with pytest.raises(AttachError) as err:
            live.propose(copy, "now")
        assert err.value.code == "RUN_IN_FLIGHT"
        assert "ancel" not in str(err.value)  # an agent must not stop their fit
    finally:
        session._state = "idle"
    assert len(session.project.history) == n


def test_settings_the_person_does_not_share_are_said(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    copy = live.copy(tmp_path)
    copy.set_excluded_regions([(30.0, 31.0)])
    # neither the exclusion nor the range of this one fit is in a saved file
    copy.fit(two_theta_limits=(20.0, 60.0))
    out = live.propose(copy, "a holder line left out")
    assert out.settings_differ["excluded_regions"][1] == [[30.0, 31.0]]
    assert out.settings_differ["two_theta_limits"][1] == [20.0, 60.0]
    assert "not comparable" in str(out)
    assert "excluded_regions" in session.project.history[out.node].label


def test_a_copy_taken_while_a_step_is_being_written_opens(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    log = session.project.path / "history.jsonl"
    whole = log.read_bytes()
    log.write_bytes(whole + b'{"record":"node","no')
    try:
        copy = live.copy(tmp_path)
    finally:
        log.write_bytes(whole)
    assert copy.history.order == session.project.history.order


def test_no_window_and_several_windows(window, tmp_path):
    _, state = window
    with pytest.raises(AttachError, match="rietx gui"):
        attach(state_dir=tmp_path)
    # a record a crash left behind, its address answering nothing
    folder = tmp_path / SERVERS_DIR_NAME
    folder.mkdir()
    (folder / "1.json").write_text(json.dumps({"url": "http://127.0.0.1:9/", "pid": 1}),
                                   encoding="utf-8")
    with pytest.raises(AttachError, match="no rietx window"):
        attach(state_dir=tmp_path)
    with pytest.raises(AttachError, match="has 'other' open"):
        attach("other", state_dir=state)
    # the same window under a second record is two to choose from
    folder = state / SERVERS_DIR_NAME
    twin = folder / "0.json"
    twin.write_text((folder / f"{os.getpid()}.json").read_text(encoding="utf-8"),
                    encoding="utf-8")
    try:
        with pytest.raises(AttachError, match="several") as err:
            attach(state_dir=state)
        assert err.value.code == "SEVERAL_OPEN"
    finally:
        twin.unlink()


def test_a_copy_reopens_by_path(window, tmp_path):
    """An agent works in several short scripts; the second has only the path."""
    _, state = window
    live = attach(state_dir=state)
    at = live.copy(tmp_path).path
    later = Project.open(at)
    later.refinement.set_vary(_free_path(later), True)
    out = attach(state_dir=state).propose(str(at), "from a second script")
    assert out.nodes == [out.node]
