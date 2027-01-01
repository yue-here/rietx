"""WP-2391 — ``rietx gui --watch``: a window over a project another process fits.

The other process is a real one, driven a line at a time over a pipe, because
the claims are about two processes and one directory: that the window sees each
step land, and that the directory holds nothing the other process did not write.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import rietx as rx
from rietx import runs
from rietx._writer import WRITER_FILE
from rietx.gui import ROUTES, UPLOAD_ROUTES, GuiSession, build_server
from rietx.gui.session import GuiError
from rietx.gui.watching import LOOKING, WatchSession, refusal, refuses
from rietx.project import HISTORY_FILE
from tests.test_gui_server import Client, _project
from tests.test_project import _write_xye
from tests.test_refine_synthetic import synthesize

pytestmark = pytest.mark.xdist_group("gui-watching")

#: Reads one line of Python at a time and answers ``ok`` or the exception's
#: name.  ``held`` gives a fit an ``events=`` callback that stops at each event of
#: those kinds, says which, and waits for a line: a test acts while the fit stands
#: there, however slow its machine.  Every record appended is counted.
_AGENT = '''
import sys, os
import rietx as rx
from rietx.history import tree as _tree
_append, n_records = _tree.append_record, 0
def _count(path, record, **how):
    global n_records
    n_records += 1
    _append(path, record, **how)
_tree.append_record = _count
def held(*kinds):
    def wait(e):
        if e["kind"] in kinds:
            print("held", e["kind"], flush=True)
            sys.stdin.readline()
    return wait
print("ready", flush=True)
for line in sys.stdin:
    try:
        exec(line)
        print("ok", flush=True)
    except BaseException as exc:
        print(type(exc).__name__, flush=True)
'''


class Agent:
    """A second process holding a project, as a user's agent does."""

    def __init__(self) -> None:
        self.proc = subprocess.Popen(
            [sys.executable, "-c", _AGENT], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, text=True, encoding="utf-8",
            env={**os.environ, "RIETX_TELEMETRY": "1"})
        assert self.proc.stdout.readline().strip() == "ready"

    def start(self, line: str) -> None:
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def answer(self) -> str:
        return self.proc.stdout.readline().strip()

    def do(self, line: str, expect: str = "ok") -> None:
        self.start(line)
        assert self.answer() == expect

    def steps(self):
        """The kind of each event a ``held`` fit stops at, which it leaves when
        the next is asked for.  Ends with the fit, which must answer ``ok``."""
        while (said := self.answer()).startswith("held "):
            yield said.removeprefix("held ")
            self.start("")
        assert said == "ok", said

    def let_go(self) -> str:
        """Lets a fit standing at an event run to its end, and gives its answer."""
        self.start("")
        while (said := self.answer()).startswith("held "):
            self.start("")
        return said

    def end(self) -> None:
        self.proc.kill()
        self.proc.wait()
        self.proc.stdin.close()
        self.proc.stdout.close()


@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("watch-data") / "synth.xye", synthesize())


@pytest.fixture
def root(tmp_path, pattern_file):
    """A project nobody has fitted."""
    _project(tmp_path / "sample.rex", pattern_file)
    return tmp_path / "sample.rex"


@pytest.fixture
def agent(root):
    a = Agent()
    a.do(f"p = rx.Project.open({str(root)!r})")
    yield a
    a.end()


@pytest.fixture
def window(tmp_path):
    """Opens a watching session; looks only when asked, so a test names the moment."""
    opened = []

    def open_(path) -> WatchSession:
        opened.append(WatchSession(path, state_dir=tmp_path / "state", poll=None))
        return opened[-1]

    yield open_
    for session in opened:
        session.close()


def _bytes(root: Path) -> dict[str, tuple]:
    """Every file under ``root``: its digest and the time it was last written."""
    return {str(f.relative_to(root)): (hashlib.sha256(f.read_bytes()).hexdigest(),
                                       f.stat().st_mtime_ns)
            for f in sorted(root.rglob("*")) if f.is_file()}


def _look(session: WatchSession) -> dict:
    session._rest_until = 0.0
    session.poll()
    return session.run_state()


# ----------------------------------------------------------------------
# Project.open(read_only=True)
# ----------------------------------------------------------------------
def test_a_read_only_open_writes_nothing_and_its_writing_verbs_raise(
        tmp_path, root, monkeypatch):
    before = _bytes(root)
    p = rx.Project.open(root, read_only=True)
    p.refinement.checkout("head")
    p.refinement.set_vary(["phases.0.cell.a"], True)  # in memory, as documented
    ref, stage = p.refinement, rx.Stage("s", turn_on=[])
    monkeypatch.chdir(tmp_path)  # where a fit outside a project records itself
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    for verb in (p.save, p.fit, lambda: p.run_stage(stage),
                 lambda: ref.fit(p.data,
                                 plan="mccusker_default"), lambda: ref.run_stage(p.data, stage)):
        with pytest.raises(io.UnsupportedOperation, match="read_only=True.*open the copy"):
            verb()
    assert _bytes(root) == before and [f.name for f in tmp_path.iterdir()] == [root.name]
    rx.Project.open(root).refinement.set_vary(["phases.0.cell.a"], True)
    assert _bytes(root) != before  # the ordinary open this one exists beside


def test_a_read_only_open_leaves_out_the_line_still_being_written(root):
    log = root / HISTORY_FILE
    whole = log.read_bytes()
    n = len(rx.Project.open(root, read_only=True).history)
    for torn in (b'{"record":"node","no', '{"record":"node","label":"\u00c5'.encode()[:-1]):
        log.write_bytes(whole + torn)
        seen = rx.Project.open(root, read_only=True)
        assert len(seen.history) == n
        assert [d.code for d in seen.history_diagnostics] == ["HISTORY_LAST_LINE_SKIPPED"]
        assert log.read_bytes() == whole + torn
    # a whole line that does not read is damage, not a write in progress
    log.write_bytes(whole + b'{"record":"node","no\n')
    with pytest.raises(ValueError, match="malformed history record"):
        rx.Project.open(root, read_only=True)


def test_the_head_nodes_answer_comes_back_without_a_fit(root):
    """The numbers a person reads off the window are the fit's own."""
    fitted = rx.Project.open(root)
    result = fitted.fit(plan="mccusker_default", telemetry=False)
    seen = rx.Project.open(root, read_only=True)
    seen.refinement._recompute_answer(seen.data)
    again = seen.refinement.result_
    assert again.y_calc == result.y_calc
    for name in ("rwp", "gof", "n_free_parameters", "n_points"):
        assert getattr(again.statistics, name) == getattr(result.statistics, name)
    assert ([(r.path, r.value, r.stderr) for r in again.parameters]
            == [(r.path, r.value, r.stderr) for r in result.parameters])
    assert (seen.refinement.report().regions == fitted.refinement.report().regions)


def test_every_stage_answers_with_the_rwp_its_fit_recorded(root, window):
    """A replay of a middle stage is measured on other windows than the stage ran on."""
    rx.Project.open(root).fit(plan="mccusker_default", telemetry=False)
    session = window(root)
    for node in session.history()["nodes"][1:]:
        session.show({"node_id": node["id"]})
        shown = session.result()["result"]
        assert shown["statistics"]["rwp"] == node["rwp"] and shown["fitted"]


def test_an_edit_after_a_fit_is_not_called_a_fit(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    fit = session.result()["result"]
    assert fit["fitted"]
    # a flag moves no value, so the fit's numbers stand and keep their name
    agent.do("p.refinement.set_vary(['phases.0.cell.a'], False)")
    _look(session)
    held = session.result()["result"]
    assert held["fitted"] and held["statistics"] == fit["statistics"]
    agent.do("p.refinement.set_values({'phases.0.scale': 1e-5})")
    _look(session)
    edited = session.result()["result"]
    assert not edited["fitted"]
    assert edited["statistics"]["rwp"] > fit["statistics"]["rwp"]


def test_a_fit_over_other_channels_keeps_its_rwp_and_says_so(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    rwp = session.result()["result"]["statistics"]["rwp"]
    assert not session.result_curves().header["stale"]
    agent.do("p.set_excluded_regions([(8.0, 12.0)]); p.save()")
    _look(session)
    assert session.result()["result"]["statistics"]["rwp"] == rwp
    assert session.result_curves().header["stale"]


# ----------------------------------------------------------------------
# the routes
# ----------------------------------------------------------------------
#: What an allowed route cannot answer here: each is about a run or an upload of
#: this window's own session, and the window refuses to start either.  Stop needs
#: the other process's fit, and ``test_stop_writes_its_request_and_nothing_else``.
NOTHING_TO_ANSWER = {
    "/api/index/result", "/api/index/ticks", "/api/index/extinction",
    "/api/series/result", "/api/series/curves", "/api/series/map",
    "/api/series/history", "/api/upload/pattern/scans", "/api/cancel",
    "/api/watch/curve", "/api/watch/runs"}


def test_every_route_that_writes_is_refused_and_the_rest_write_nothing(
        tmp_path, root, monkeypatch):
    """The whole table, so a route added later is refused or answers here."""
    rx.Project.open(root).fit(plan="mccusker_default", telemetry=False)
    shown = []  # the folder shown in the file manager, which no test opens
    monkeypatch.setattr("rietx.gui.session.subprocess.Popen",
                        lambda command, **k: shown.append(command))
    monkeypatch.setattr("rietx.watch._launch_gui", lambda p, **_: {"url": "http://x/"})
    before = _bytes(root)
    session = WatchSession(root, state_dir=tmp_path / "state", poll=None)
    httpd = build_server(session, port=0)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02},
                     daemon=True).start()
    client = Client(httpd.server_address[1], httpd.key.value)
    assert LOOKING <= set(ROUTES)
    node = session.history()["nodes"][1]["id"]
    asked = {"/api/history/diff": f"?a={node}&b=head", "/api/fs": f"?path={Path.cwd()}",
             "/api/history/compare": f"?ids={node}", "/api/report": "?plan=",
             "/api/history/curves": f"?node={node}",
             "/api/spacegroup": "?space_group=P%20m%20-3%20m"}
    bodies = {"/api/watch/show": {"node_id": node}, "/api/settings": {"ui": {"theme": "dark"}},
              "/api/preview": {"values": {"phases.0.cell.a": 4.16}},
              "/api/params/formula": {"path": "phases.0.atoms.La.biso",
                                      "formula": "= phases.0.atoms.B.biso"},
              "/api/structure/symmetry/preview": {"space_group": "P m m m"},
              "/api/agent/view": {"project": str(root), "view": None}}
    answered = set()
    try:
        for method, path in sorted([*ROUTES, *UPLOAD_ROUTES]):
            status, payload = client.request(
                method, path + asked.get(path, ""),
                body=None if method == "GET" else bodies.get(path, {}),
                # as a page asks
                headers={"Origin": f"http://127.0.0.1:{client.port}"})
            refused = status == 403 and payload["error"]["code"] == "WATCHING"
            assert refused == refuses(method, path), (method, path, status, payload)
            assert status != 500, (method, path, payload)
            if status == 200:
                answered.add(path)
        # an allowed route that answered an error showed nothing about writing
        allowed = {path for method, path in ROUTES if not refuses(method, path)}
        assert allowed - answered == NOTHING_TO_ANSWER and len(shown) == 1
        session.poll()
        assert _bytes(root) == before
        # and it left no trace in the person's list of projects to reopen
        assert client.get("/api/recent")[1] == {"recent": []}
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_stop_writes_its_request_and_nothing_else(root, window):
    recorder = runs.RunRecorder(root / "live" / "20261219-120000-1-aaaa")
    session = window(root)
    before = _bytes(root)
    try:
        assert session.cancel()["state"] == "cancelling"
        after = _bytes(root)
        new = str(recorder.dir.relative_to(root) / runs.CANCEL_FILE)
        assert after.pop(new) and after == before
    finally:
        recorder.close()


def test_a_script_reads_a_watching_window_and_cannot_propose_to_it(tmp_path, root):
    """The watched project has its writer already, and the refusal says so."""
    from rietx.gui import AttachError, attach, serve

    fitted = rx.Project.open(root).fit(plan="mccusker_default", telemetry=False)
    before = _bytes(root)
    session = WatchSession(root, state_dir=tmp_path / "state", poll=None)
    httpd = serve(session, port=0, open_browser=False, block=False)
    try:
        live = attach(state_dir=tmp_path / "state")
        assert live.path == root.resolve() and live.head == session.history()["head"]
        assert live.result().statistics.rwp == fitted.statistics.rwp
        assert live.report().regions is not None
        copy = live.copy_project(tmp_path / "copy")
        copy.refinement.set_vary(["phases.0.cell.a"], False)
        with pytest.raises(AttachError, match="only watches.*takes no proposal") as refused:
            live.propose(copy, "the cell is certified", title="Hold the cell")
        assert refused.value.code == "WATCHING"
        assert _bytes(root) == before
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_a_script_is_told_the_step_a_watching_window_shows(tmp_path, root):
    """``history()`` answers the agent's newest step as the head and
    ``result()`` the step on screen, so the printout named one step and gave
    the other's fit (WP-2402)."""
    from rietx.gui import attach, serve

    project = rx.Project.open(root)
    project.fit(plan="mccusker_default", telemetry=False)
    session = WatchSession(root, state_dir=tmp_path / "state", poll=None)
    httpd = serve(session, port=0, open_browser=False, block=False)
    try:
        newest = session.history()["head"]
        nodes = {n["id"]: n for n in session.history()["nodes"]}
        older = next(i for i in nodes if i != newest and nodes[i]["rwp"]
                     and nodes[i]["rwp"] != nodes[newest]["rwp"])
        session.show({"node_id": older})
        live = attach(state_dir=tmp_path / "state")
        assert live.head == older
        assert live.result().statistics.rwp == pytest.approx(nodes[older]["rwp"], rel=1e-3)
        printed = str(live)
        assert f"at {older} (" in printed and f"at {newest} (" not in printed
        assert f"the newest step is {newest}" in printed
        assert live.copy_project(tmp_path / "copy").history.head == older
        session.show({"node_id": None})
        assert "the newest step is" not in str(attach(state_dir=tmp_path / "state"))
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_an_ordinary_window_refuses_the_watching_verbs(tmp_path, root):
    from rietx.gui import watching

    with pytest.raises(GuiError) as refused:
        watching.watching(GuiSession(state_dir=tmp_path / "state"))
    assert refused.value.code == "NOT_WATCHING"


# ----------------------------------------------------------------------
# another process at work
# ----------------------------------------------------------------------
def test_the_window_follows_each_stage_of_another_process_and_adds_nothing(
        root, agent, window):
    created = len((root / HISTORY_FILE).read_bytes().splitlines())
    session = window(root)
    assert session.project_doc()["watch"]["following"]
    assert session.run_state()["state"] == "idle"
    agent.start("r = p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start', 'stage_end'))")
    heads = []
    for _ in agent.steps():
        frame = _look(session)
        assert frame["state"] == "running"
        if frame["head"] not in heads:
            heads.append(frame["head"])
            # what a window asks for as each step lands, in the middle of the fit
            session.result()
            assert len(session.params()["parameters"])
    frame = _look(session)
    assert (frame["state"], frame["run"]["status"]) == ("idle", "done")
    # each step was followed as it landed, and none was passed over
    nodes = [n["id"] for n in session.history()["nodes"]]
    assert len(heads) > 3 and heads == nodes[:len(heads)]
    assert session.result()["result"]["node_id"] == frame["watch"]["live_head"]
    kinds = {e["kind"] for e in session.events_since(0)["events"]}
    assert {"stage_start", "stage_end"} <= kinds
    # the log holds the records the other process appended and no more
    agent.do(f"open({str(root.parent / 'n')!r}, 'w').write(str(n_records))")
    lines = (root / HISTORY_FILE).read_text(encoding="utf-8").splitlines()
    assert len(lines) - int((root.parent / "n").read_text(encoding="utf-8")) == created
    run = next((root / "live").iterdir())
    assert not (run / runs.CANCEL_FILE).exists()


def test_looking_back_stops_following_until_asked(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    nodes = [n["id"] for n in session.history()["nodes"]]
    rwp = session.result()["result"]["statistics"]["rwp"]
    doc = session.show({"node_id": nodes[2]})
    assert doc["head"] == nodes[2] and not doc["watch"]["following"]
    assert session.result()["result"]["statistics"]["rwp"] > rwp
    # the history still says where the agent stands, and grows as it works
    agent.do("p.refinement.set_vary(['phases.0.cell.a'], False)")
    kept = session.project.refinement.result_
    frame = _look(session)
    assert frame["head"] == nodes[2]
    assert session.project.refinement.result_ is kept  # nothing recomputed for it
    assert frame["watch"]["live_head"] == session.history()["head"] != nodes[-1]
    assert frame["watch"]["fresh"] == 1
    assert len(session.history()["nodes"]) == len(nodes) + 1
    edits = [e["data"] for e in session.events_since(0)["events"] if e["kind"] == "edit"]
    assert [e["node_id"] for e in edits] == [frame["watch"]["live_head"]]
    assert "set_vary" in edits[0]["api_call"]
    assert session.show({"node_id": None})["head"] == frame["watch"]["live_head"]
    with pytest.raises(GuiError, match="no node"):
        session.show({"node_id": "n9999"})


def test_an_answer_is_made_from_one_read_of_the_project(root, agent, window, monkeypatch):
    """A step that lands while the shown one is recomputed changes no answer."""
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    recompute = type(session.project.refinement)._recompute_answer

    def slow(self, data):
        recompute(self, data)
        agent.do("p.refinement.set_values({'phases.0.scale': "
                 "0.7 * p.refinement.structure.phases[0].scale.value})")
        _look(session)

    def result():
        out = session.result()
        out["result"]["provenance"].pop("created_utc")  # the second it was asked in
        return out

    def whole():
        out = session.result_whole({})
        out["provenance"].pop("created_utc")
        return out

    for ask in (result, whole, session.params, session.report):
        alone, shown = ask(), session.run_state()["head"]
        session._read((None, None))  # what was recomputed is dropped
        with monkeypatch.context() as patch:
            patch.setattr(type(session.project.refinement), "_recompute_answer", slow)
            assert ask() == alone, ask.__name__
        assert session.run_state()["head"] != shown and ask() != alone


def test_new_settings_are_told_without_a_new_step(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    before = session.run_state()["watch"]
    drawn = session.result_curves().header
    assert not drawn["stale"]
    agent.do("p.set_excluded_regions([(20.0, 21.0)]); p.save()")
    after = _look(session)["watch"]
    assert after["settings"] == before["settings"] + 1
    assert after["n_nodes"] == before["n_nodes"]
    # the step keeps the points its fit counted, and the window says they differ
    now = session.result_curves().header
    assert now["stale"] and now["n_fitted"] == drawn["n_fitted"]
    assert session.project_doc()["doc"]["excluded_regions"]
    agent.do("p.history.annotate(p.refinement._head_id, notes={'why': 'the line at 20.4 is the holder'})")
    noted = _look(session)["watch"]
    assert (noted["settings"], noted["reads"]) == (after["settings"], after["reads"] + 1)


def test_a_run_that_began_and_ended_between_two_looks_is_told(root, agent, window):
    """And so is the end of the run before it."""
    session = window(root)
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    agent.do("for _ in range(2): p.run_stage(rx.Stage('cell', turn_on=['phases.*.cell.*']))")
    _look(session)
    agent.do("for _ in range(3): p.run_stage(rx.Stage('cell', turn_on=['phases.*.cell.*']))")
    _look(session)
    kinds = [e["kind"] for e in session.events_since(0)["events"]]
    assert kinds.count("run") == 6 and kinds.count("stage_end") == 5 + 5
    assert session._seen.path == runs.discover(root / "live")[0].path


def test_the_older_of_two_runs_at_once_is_still_followed(
        root, agent, window, monkeypatch):
    """A second script's short fit begins and ends inside the first one's."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    late = window(root.parent / "late.rex")  # opened before either
    late.path = root
    session = window(root)
    agent.start("r = p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start'))")
    assert agent.answer() == "held stage_start"
    assert _look(session)["state"] == "running"
    first = session._seen.path
    # one that fits beside the project, and records its run there
    beside = rx.Project.open(root, read_only=True)
    rx.Refinement(beside.refinement.structure, beside.refinement.instrument).fit(
        beside.data, telemetry=root / "live", plan="mccusker_default")
    frame = _look(session)
    assert frame["state"] == "running" and session._seen.path == first
    assert session.cancel()["state"] == "cancelling"
    # and a window that opens now finds the one still going
    assert _look(late)["state"] == "cancelling" and late._seen.path == first
    assert agent.let_go() == "RefinementCancelled"
    frame = _look(session)
    assert (frame["state"], frame["run"]["status"]) == ("idle", "cancelled")
    kinds = [e["kind"] for e in session.events_since(0)["events"]]
    assert kinds.count("run") == 2


def test_a_log_cut_short_and_put_back_tells_its_edits_once(root, agent, window):
    session = window(root)
    for flag in (True, False):
        agent.do(f"p.refinement.set_vary(['phases.0.cell.a'], {flag})")
    _look(session)
    log = root / HISTORY_FILE
    whole = log.read_bytes()
    for text in (b"".join(whole.splitlines(keepends=True)[:3]), whole):
        log.write_bytes(text)  # in place, so the same file
        _look(session)
    kinds = [e["kind"] for e in session.events_since(0)["events"]]
    assert kinds.count("edit") == 2


def test_a_working_copy_opens_after_the_writer_died_mid_line(root):
    """The line it never finished costs neither the copy nor the project a step."""
    from rietx.gui.server import scratch_copy

    log = root / HISTORY_FILE
    with open(log, "ab") as fh:
        fh.write(b'{"record": "node", "id": "n00')
    whole = log.read_bytes()
    copy = rx.Project.open(scratch_copy(root))
    copy.refinement.set_vary(["phases.0.cell.a"], True)
    assert len(rx.Project.open(copy.path).history) == 2
    assert log.read_bytes() == whole


def test_the_agent_moves_to_another_branch(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    first = session.run_state()["head"]
    agent.do("p.refinement.checkout(p.history.order[2])")
    assert _look(session)["head"] == rx.Project.open(root, read_only=True).history.order[2]
    agent.do("p.run_stage(rx.Stage('again', turn_on=['phases.*.cell.*']))")
    head = _look(session)["head"]
    assert head != first
    node = next(n for n in session.history()["nodes"] if n["id"] == head)
    assert node["parents"] == [session.history()["nodes"][2]["id"]]


def test_a_project_that_does_not_exist_yet_is_waited_for(
        tmp_path, pattern_file, window):
    path = tmp_path / "later.rex"
    session = window(path)
    assert session.run_state()["watch"]["waiting"]
    with pytest.raises(GuiError, match="waiting for a project") as refused:
        session.project_doc()
    assert refused.value.code == "NO_PROJECT"
    _project(path, pattern_file)
    frame = _look(session)
    assert not frame["watch"]["waiting"] and frame["head"]
    # made again from nothing: the ids repeat and mean other nodes
    session.show({"node_id": frame["head"]})
    import shutil

    shutil.rmtree(path)
    assert _look(session)["watch"]["unreadable"]
    assert session.project_doc()["head"] == frame["head"]  # the last read stays
    _project(path, pattern_file)
    watch = _look(session)["watch"]
    assert watch["following"] and watch["unreadable"] is None


def test_a_project_moved_away_and_back_reads_again(root, agent, window):
    agent.do("p.fit(plan=p.doc.plan or 'mccusker_default')")
    session = window(root)
    away = root.rename(root.with_name("away.rex"))
    frame = _look(session)
    assert frame["watch"]["unreadable"]
    assert frame["watch"]["run"] is None and frame["run"]["status"] is None
    away.rename(root)
    frame = _look(session)
    assert frame["watch"]["unreadable"] is None and frame["run"]["status"] == "done"


@pytest.mark.parametrize("line, answer, status", [
    ("p.fit(plan=p.doc.plan or 'mccusker_default', events=lambda e: 1 / 0)", "ZeroDivisionError", "failed"),
    ("p.fit(plan=p.doc.plan or 'mccusker_default', events=lambda e: e['kind'] == 'stage_end' and os._exit(1))", "", "abandoned"),
])
def test_a_fit_that_ends_badly_says_how(root, agent, window, line, answer, status):
    session = window(root)
    agent.start(line)
    assert agent.answer() == answer
    if status == "abandoned":
        agent.proc.wait()
    frame = _look(session)
    assert (frame["state"], frame["run"]["status"]) == ("idle", status)
    assert frame["watch"]["run"]["state"] == status
    with pytest.raises(GuiError) as refused:
        session.cancel()
    assert refused.value.code == "NOT_RUNNING"


def test_stop_asks_the_other_process_and_its_fit_raises(root, agent, window):
    session = window(root)
    agent.start("p.fit(plan=p.doc.plan or 'mccusker_default', events=held('stage_start'))")
    steps = agent.steps()
    next(steps), next(steps)  # the first stage has ended
    frame = _look(session)
    assert frame["state"] == "running" and len(frame["run"]["completed_stages"]) == 1
    assert session.cancel()["state"] == "cancelling"
    assert agent.let_go() == "RefinementCancelled"
    frame = _look(session)
    assert (frame["state"], frame["run"]["status"]) == ("idle", "cancelled")
    run = runs.discover(root / "live")[0]
    assert run.status.cancelled_by == "rietx gui --watch"


def test_a_fit_that_records_no_run_is_followed_by_its_nodes(root, window):
    """Telemetry switched off: the history still says what landed."""
    session = window(root)
    rx.Project.open(root).fit(plan="mccusker_default", telemetry=False)
    frame = _look(session)
    assert frame["watch"]["run"] is None and frame["state"] == "idle"
    assert frame["watch"]["n_nodes"] > 2 and session.result()["result"]["node_id"]


def test_it_watches_a_project_somebody_else_holds(root, agent, window):
    """One program writes a project at a time, and a watching window is never it."""
    agent.do("from rietx import _writer")
    agent.do(f"claim = _writer.hold({str(root)!r}, program=_writer.WINDOW, url='http://x/')")
    claim = (root / WRITER_FILE).read_bytes()
    session = window(root)
    agent.do("p.refinement.set_vary(['phases.0.cell.a'], False)")
    frame = _look(session)
    assert frame["stopped"] is None and frame["watch"]["n_nodes"] == 2
    session.params(), session.preview({"values": {"phases.0.cell.a": 4.16}})
    session.close()
    assert (root / WRITER_FILE).read_bytes() == claim
    agent.do("_writer.release(claim)")
    # and it leaves none of its own, so the next writer is let in
    late = window(root)
    late.history(), _look(late)
    assert not (root / WRITER_FILE).exists()


def test_the_refusal_says_what_the_in_use_message_says(root, agent):
    """Both are about one writer, so they say it in one sentence."""
    from rietx import _writer

    said = "One program writes a project at a time"
    agent.do("from rietx import _writer")
    agent.do(f"claim = _writer.hold({str(root)!r}, program='')")
    with pytest.raises(rx.ProjectInUseError, match=said):
        _writer.check(root)
    for path in ("/api/params", "/api/history/propose", "/api/agent/note"):
        assert said in str(refusal(path))


def test_a_project_two_processes_write_still_opens(root, window):
    """Two ordinary windows on one project repeat node ids; watching survives it."""
    a, b = rx.Project.open(root), rx.Project.open(root)
    b.history._end.size = None  # an older rietx, which does not look before it writes
    session = window(root)
    a.refinement.set_vary(["phases.0.cell.a"], True)
    b.refinement.set_vary(["phases.0.cell.a"], False)
    assert _look(session)["watch"]["unreadable"] is None
    assert len({n["id"] for n in session.history()["nodes"]}) == 2


def test_the_command_line(tmp_path, root, capsys, monkeypatch):
    from rietx.gui import server

    assert server.main(["--watch"]) == 2
    assert "needs its path" in capsys.readouterr().out
    assert server.main(["--watch", "--scratch", str(root)]) == 2
    assert "--scratch" in capsys.readouterr().out
    served = []
    monkeypatch.setattr(server.LocalServer, "serve_forever", lambda self: served.append(self))
    before = _bytes(root)
    assert server.main(["--watch", str(root), "--no-open", "--port", "0",
                        "--machine", "--state-dir", str(tmp_path / "state")]) == 0
    boot = json.loads(capsys.readouterr().out)
    assert boot["project"] == str(root.resolve()) and boot["scratch_of"] is None
    assert len(served) == 1 and _bytes(root) == before
