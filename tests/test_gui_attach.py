"""A script at the project a person has open (WP-2390).

What each test would catch: a person's working state moved by a proposal; a
step lost or renumbered wrongly; a copy of something else accepted; a window
found that is not there.
"""

from __future__ import annotations

import copy
import http.server
import json
import os
import shutil
import socket
import stat
import threading
from pathlib import Path

import pytest

from rietx.gui import AttachError, GuiSession, attach, attached, serve
from rietx.gui import session as session_mod
from rietx.gui.attached import PROPOSED_FROM_NOTE, PROPOSED_NOTE, SERVERS_DIR_NAME
from rietx.project import Project
from rietx.refine import Refinement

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
    assert "Call attach() again for the state now" in str(live)  # it is read once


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
    copy = live.copy_project(tmp_path)
    assert copy.path != live.path and not (copy.path / "live").exists()
    path = _free_path(copy)
    copy.refinement.set_vary(path, True)
    copy.fit(plan=copy.doc.plan or "mccusker_default")
    # the person goes on meanwhile, so the ids the copy minted are taken
    ref.set_vary(path, True)
    moved = ref._head_id
    out = live.propose(copy, "one more width", title="A try")
    assert out.parent == before[0]
    assert out.status == "waiting" and "has not moved" in str(out)
    assert "approval mode" in out.waiting_because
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
    assert out.project_settings == {}
    # the log reloads to the same tree, with the working state where it was
    again = type(tree).load(session.project.path / "history.jsonl")
    assert again.order == tree.order and again.head == moved
    assert "(waiting): A try" in str(attach(state_dir=state))
    session.history_checkout({"node_id": out.node})
    assert "(current): A try" in str(attach(state_dir=state))
    assert ref.structure.model_dump_json() != before[3]


def test_what_cannot_be_proposed_is_refused_by_name(window, tmp_path, monkeypatch):
    session, state = window
    # a step of the person's own, which was never an offer
    stood = session.project.refinement._head_id
    session.project.refinement.set_vary(_free_path(session.project), True)
    live = attach(state_dir=state)
    n = len(session.project.history)
    copy = live.copy_project(tmp_path / "a")
    with pytest.raises(AttachError, match="already has") as err:
        live.propose(copy, "nothing", title="A try")
    assert err.value.code == "NOTHING_NEW"
    other = GuiSession(state_dir=tmp_path / "other")
    other.example_open({"name": "nac"})
    with pytest.raises(AttachError, match="not a copy of the project"):
        live.propose(other.project, "another pattern", title="A try")
    other.close()
    with pytest.raises(AttachError, match="does not read as a project"):
        live.propose(tmp_path, "no project", title="A try")
    with pytest.raises(AttachError, match="say why"):
        live.propose(copy, " ", title="A try")
    monkeypatch.setattr(session_mod, "PROPOSE_WAIT", 0.05)
    session._state = "running"
    try:
        with pytest.raises(AttachError) as err:
            live.propose(copy, "now", title="A try")
        assert err.value.code == "RUN_IN_FLIGHT"
        assert "ancel" not in str(err.value)  # an agent must not stop their fit
    finally:
        session._state = "idle"
    assert len(session.project.history) == n
    session.history_checkout({"node_id": stood})  # the window is every test's here


def test_a_setting_the_person_does_not_share_is_offered_or_refused(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    copy = live.copy_project(tmp_path)
    copy.set_excluded_regions([(30.0, 31.0)])
    # neither the exclusion nor the range of this one fit is in a saved file
    copy.fit(plan="mccusker_default", two_theta_limits=(20.0, 60.0))
    n = len(session.project.history)
    with pytest.raises(AttachError, match="project_settings=") as refused:
        live.propose(copy, "a holder line", title="A try", project_settings=["excluded_regions"])
    assert refused.value.code == "SETTINGS_DIFFER"
    assert "two_theta_limits" in str(refused.value)
    assert len(session.project.history) == n
    out = live.propose(copy, "a holder line", title="Leave out a holder line",
                       project_settings=["excluded_regions", "two_theta_limits"])
    assert out.project_settings["excluded_regions"][1] == [[30.0, 31.0]]
    assert out.project_settings["two_theta_limits"][1] == [20.0, 60.0]
    # offered, and not applied until the person accepts
    assert session.project.doc.two_theta_limits != (20.0, 60.0)
    assert "not comparable" in str(out)


def test_a_copy_taken_while_a_step_is_being_written_opens(window, tmp_path):
    session, state = window
    live = attach(state_dir=state)
    log = session.project.path / "history.jsonl"
    whole = log.read_bytes()
    log.write_bytes(whole + b'{"record":"node","no')
    try:
        copy = live.copy_project(tmp_path)
    finally:
        log.write_bytes(whole)
    assert copy.history.order == session.project.history.order


def test_no_window_and_several_windows(window, tmp_path):
    _, state = window
    with pytest.raises(AttachError, match="rietx gui") as none:
        attach(state_dir=tmp_path)
    # where it looked, and how to look where a `--state-dir` window records itself
    assert str(tmp_path / SERVERS_DIR_NAME) in str(none.value)
    assert "attach(state_dir=" in str(none.value)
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
    at = live.copy_project(tmp_path).path
    later = Project.open(at)
    later.refinement.set_vary(_free_path(later), True)
    out = attach(state_dir=state).propose(str(at), "from a second script", title="A try")
    assert out.nodes == [out.node]


def _wait_a_second(monkeypatch):
    """The next step is stamped with another second than the copy's was."""
    import rietx.history.tree as tree

    monkeypatch.setattr(tree, "_utcnow", lambda: "2030-01-01T00:00:00Z")


def test_a_copy_that_offers_again_adds_only_what_is_new(window, tmp_path, monkeypatch):
    session, state = window
    live = attach(state_dir=state)
    copy = live.copy_project(tmp_path)
    copy.refinement.set_vary(_free_path(copy), True)
    _wait_a_second(monkeypatch)
    first = live.propose(copy, "one step", title="A try")
    with pytest.raises(AttachError) as err:
        live.propose(copy, "the same step", title="A try")
    assert err.value.code == "OFFER_WAITS"
    copy.refinement.set_vary(_free_path(copy), True)
    second = live.propose(copy, "and one more", title="A try")
    assert second.parent == first.node and second.nodes == [second.node]


def test_an_edit_claims_no_range_it_was_fitted_under(window, tmp_path):
    session, state = window
    doc, live = session.project.doc, attach(state_dir=state)
    copy = live.copy_project(tmp_path)
    copy.refinement.set_vary(_free_path(copy), True)
    was, doc.two_theta_limits = doc.two_theta_limits, (20.0, 60.0)
    try:
        assert live.propose(copy, "an edit, no fit", title="A try").project_settings == {}
    finally:
        doc.two_theta_limits = was


def test_a_path_names_one_folder_wherever_the_window_was_started(
        window, tmp_path, monkeypatch):
    session, state = window
    here = session.project.path
    for name in ("a", "b"):
        shutil.copytree(here, tmp_path / name / here.name)
    # opened by a relative path, read from another folder
    monkeypatch.chdir(tmp_path / "a")
    other = GuiSession(Project.open(here.name), state_dir=tmp_path / "state")
    server = serve(other, port=0, open_browser=False, block=False)
    try:
        version = other.version()
    finally:
        server.shutdown()
        other.close()
    assert Path(version["project"]).is_absolute()
    assert Path(version["project"]).samefile(tmp_path / "a" / here.name)
    with pytest.raises(AttachError, match="no rietx window has"):
        attach(tmp_path / "b" / here.name, state_dir=state)
    assert attach(here, state_dir=state).path == here
    # two windows on namesakes: the path chooses, the name cannot
    both = [{"project": str(here), "url": "http://one/", "key": None},
            {"project": version["project"], "url": "http://two/", "key": None}]
    monkeypatch.setattr(attached, "_servers", lambda _: both)
    monkeypatch.setattr(attached.AttachedGui, "_read", classmethod(lambda _, url, key: url))
    assert attach(version["project"]) == "http://two/"
    monkeypatch.chdir(tmp_path)  # where the name is no folder
    with pytest.raises(AttachError) as err:
        attach(here.name)
    assert err.value.code == "SEVERAL_OPEN"


def test_a_port_another_program_took_is_skipped(window, tmp_path):
    _, state = window

    class Other(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib API
            body = b'{"error": "not here"}'
            self.send_response(404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Other)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    record = state / SERVERS_DIR_NAME / "0.json"
    record.write_text(json.dumps(
        {"url": f"http://127.0.0.1:{server.server_address[1]}/", "pid": 0}),
        encoding="utf-8")
    try:
        assert attach(state_dir=state).running == "idle"
    finally:
        record.unlink()
        server.shutdown()
        server.server_close()


def test_the_window_opens_where_its_record_cannot_be_written(tmp_path, capsys):
    (tmp_path / "state").write_text("a file, so no folder can be made in it",
                                    encoding="utf-8")
    session = GuiSession(state_dir=tmp_path / "state")
    server = serve(session, port=0, open_browser=False, block=False)
    server.shutdown()
    session.close()
    assert "scripts cannot find this window" in capsys.readouterr().out


def test_a_report_asked_during_a_fit_does_not_suggest_stopping_it(window):
    session, state = window
    live = attach(state_dir=state)
    session._state = "running"
    try:
        with pytest.raises(AttachError) as err:
            live.report()
    finally:
        session._state = "idle"
    assert err.value.code == "RUN_IN_FLIGHT"
    assert "ancel" not in str(err.value)


def test_a_copy_stays_out_of_the_persons_folder(window, tmp_path):
    """An existing folder in there recursed until the path was too long."""
    session, state = window
    live = attach(state_dir=state)
    inside = live.path / "trial"
    inside.mkdir()
    try:
        with pytest.raises(ValueError, match="person's own folder"):
            live.copy_project(inside)
        assert not any(inside.iterdir())
    finally:
        inside.rmdir()
    # a settings save in the window, caught half way
    half = live.path / "project.json.tmp"
    half.write_text("{", encoding="utf-8")
    try:
        assert not (live.copy_project(tmp_path).path / half.name).exists()
    finally:
        half.unlink()


def test_another_machines_window_is_not_sent_its_key(tmp_path):
    """A home folder shared by a cluster: that port is somebody else's here (WP-2403)."""
    asked = []

    class Other(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib API
            asked.append(self.headers.get("Authorization"))
            self.send_error(404)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Other)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    folder = tmp_path / SERVERS_DIR_NAME
    folder.mkdir()
    try:
        for host in ("node-a", socket.gethostname()):
            (folder / "1.json").write_text(json.dumps(
                {"url": f"http://127.0.0.1:{server.server_address[1]}/", "key": "k", "pid": 1,
                 "host": host}), encoding="utf-8")
            with pytest.raises(AttachError, match="no rietx window") as none:
                attach(state_dir=tmp_path)
            assert ("node-a" in str(none.value)) == (host == "node-a")
            assert asked == ([] if host == "node-a" else ["Bearer k"])
    finally:
        server.shutdown()


def test_another_machines_record_is_left_alone(tmp_path, monkeypatch):
    import rietx.runs as runs

    monkeypatch.setattr(runs, "_pid_alive", lambda _: False)
    folder = tmp_path / SERVERS_DIR_NAME
    folder.mkdir()
    for pid, host in ((1, "another"), (2, socket.gethostname())):
        (folder / f"{pid}.json").write_text(json.dumps(
            {"url": "http://127.0.0.1:9/", "pid": pid, "host": host}),
            encoding="utf-8")
    mine = attached.write_record(tmp_path, url="http://127.0.0.1:9/", key="k")
    assert {f.name for f in folder.iterdir()} == {"1.json", mine.name}


def _public(cls):
    return {n for n in dir(cls) if not n.startswith("_")}


def test_a_refining_verb_on_the_window_says_to_copy_first(window):
    """Every public name of the live classes, so a new verb is caught unlisted."""
    _, state = window
    live = attach(state_dir=state)
    own = _public(type(live))
    verbs = (_public(Refinement) | _public(Project) | {"refinement"}) - own
    assert {"fit", "run_stage", "set_values", "set_vary", "tie", "hold"} <= verbs
    for name in verbs:
        with pytest.raises(AttributeError, match=r"live\.copy_project\(\)") as err:
            getattr(live, name)
        assert name in str(err.value)
    with pytest.raises(AttributeError, match=r"p\.refinement\.set_vary\("):
        live.set_vary("phases.*", True)
    with pytest.raises(AttributeError, match=r"  p\.fit\("):
        live.fit()
    with pytest.raises(AttributeError, match="it has result"):
        live.nothing_like_this
    assert copy.copy(live) == live  # a protocol lookup is not answered as a verb


def test_a_watching_window_reads_and_never_outranks_the_persons(window, tmp_path):
    """A `rietx gui --watch` window writes nothing and takes no proposal (WP-2409)."""
    from rietx.gui.watching import WatchSession

    session, state = window
    here = session.project.path
    other = tmp_path / "other" / here.name
    shutil.copytree(here, other)
    runs = tmp_path / "runs"
    runs.mkdir()
    watchers = [WatchSession(where, state_dir=tmp_path / "state", poll=None)
                for where in (here, other, runs)]
    copies, servers, urls = [], [], []
    try:
        for i, watcher in enumerate(watchers):
            servers.append(serve(watcher, port=0, open_browser=False, block=False))
            # this process's record holds one window, so each is copied out
            # before the next is served
            mine = tmp_path / "state" / SERVERS_DIR_NAME / f"{os.getpid()}.json"
            urls.append(json.loads(mine.read_text(encoding="utf-8"))["url"])
            copies.append(state / SERVERS_DIR_NAME / f"watch{i}.json")
            copies[-1].write_text(mine.read_text(encoding="utf-8"), encoding="utf-8")
        assert [w.version()["watching"] for w in watchers] == ["project", "project", "folder"]
        assert session.version()["watching"] is None
        # the person's window outranks a watch window on the same project only:
        # one on another project is another reading, so the caller names it
        with pytest.raises(AttachError) as several:
            attach(state_dir=state)
        assert several.value.code == "SEVERAL_OPEN"
        assert str(several.value).count("watching: it writes nothing") == 2
        assert str(several.value).count("watching a folder of runs") == 1
        assert attach(here, state_dir=state).url == _recorded_url(state)
        assert attach(other, state_dir=state).url == urls[1]  # to read it
        with pytest.raises(AttachError) as folder:
            attach(runs, state_dir=state)
        assert folder.value.code == "NO_PROJECT"
        assert f"{runs.resolve()}  (" in str(folder.value)
        # a folder with only a watched folder of runs in it says what it holds
        with pytest.raises(AttachError, match="Watching only:") as none:
            attach(state_dir=tmp_path / "state")
        assert none.value.code == "NO_OPEN_GUI"
    finally:
        for record in copies:
            record.unlink()
        for server in servers:
            server.shutdown()
        for watcher in watchers:
            watcher.close()


def _recorded_url(state):
    """The url the fixture's window recorded."""
    record = state / SERVERS_DIR_NAME / f"{os.getpid()}.json"
    return json.loads(record.read_text(encoding="utf-8"))["url"]
