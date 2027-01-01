"""One writer per project (WP-2397), with a real second process on the other side.

Two processes that wrote one ``.rex`` each numbered their next step themselves,
so a reload kept one of the two and said nothing. Each test here starts the
other process: a script, a window's server, or a holder killed where it stands.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import rietx as rx
from rietx import _writer, runs
from rietx.gui.session import GuiError, GuiSession
from rietx.history.store import torn_file
from rietx.project import Project
from rietx.runs import _pid_alive
from tests.test_gui_server import _project
from tests.test_project import _write_xye
from tests.test_refine_synthetic import synthesize

ZERO = "instrument.zero_shift"
posix = pytest.mark.skipif(sys.platform == "win32", reason="POSIX locks and limits")


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    root = tmp_path_factory.mktemp("one-writer")
    data = _write_xye(root / "synth.xye", synthesize())
    made = _project(root / "made.rex", data)
    return Path(made.path)


@pytest.fixture
def rex(made, tmp_path):
    path = tmp_path / "sample.rex"
    shutil.copytree(made, path)
    return path


class Other:
    """A python process that runs one line at a time and answers each."""

    LOOP = ("import sys, json\n"
            "import os\n"
            "import rietx as rx\n"
            "from rietx import _writer\n"
            "from rietx.project import Project\n"
            "names = {'path': sys.argv[1], 'rx': rx, '_writer': _writer, 'Project': Project}\n"
            "print('ready', os.getpid(), flush=True)\n"
            "for line in sys.stdin:\n"
            "    try:\n"
            "        exec(json.loads(line), names)\n"
            "        print(json.dumps('ok'), flush=True)\n"
            "    except Exception as e:\n"
            "        print(json.dumps([type(e).__name__, getattr(e, 'code', ''), str(e)]),"
            " flush=True)\n")

    def __init__(self, path: Path, before: str = ""):
        self.p = subprocess.Popen([sys.executable, "-c", before + self.LOOP, str(path)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                  encoding="utf-8")
        ready, pid = self.p.stdout.readline().split()
        assert ready == "ready"
        #: the interpreter's id, which a claim records. On Windows a venv's
        #: python.exe is a launcher, so ``self.p.pid`` is another process.
        self.pid = int(pid)

    def __call__(self, code: str):
        self.p.stdin.write(json.dumps(code) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def kill(self):
        self.p.kill()
        self.p.wait()
        # a launcher's interpreter ends after the launcher, a moment later
        end = time.monotonic() + 10
        while _pid_alive(self.pid) and time.monotonic() < end:
            time.sleep(0.01)


@pytest.fixture
def other(request):
    running = []

    def start(path, before=""):
        running.append(Other(path, before))
        return running[-1]

    yield start
    for o in running:
        o.kill()
        o.p.stdin.close()
        o.p.stdout.close()


def ids(path: Path) -> list[str]:
    records = [json.loads(line) for line in
               (path / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    return [r["node"]["id"] for r in records if r["record"] == "node"]


def edit(project: Project, value: float) -> None:
    project.refinement.set_values({ZERO: value})


def files(path: Path) -> dict[str, bytes]:
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


# ----------------------------------------------------------------------
# no step is written over one this process has not seen
# ----------------------------------------------------------------------
def test_the_second_script_is_refused_before_anything_moves(rex, other):
    mine = Project.open(rex)
    before = mine.refinement.instrument.zero_shift.value
    theirs = other(rex)
    assert theirs(f"p = Project.open(path); p.refinement.set_values({{'{ZERO}': 0.02}})") == "ok"

    for verb in (lambda: edit(mine, 0.01), lambda: mine.refinement.set_vary("*.scale"),
                 lambda: mine.refinement.hold("*.scale"), lambda: mine.fit(plan=mine.doc.plan or "mccusker_default")):
        with pytest.raises(rx.ProjectInUseError) as caught:
            verb()
        assert caught.value.code == "PROJECT_CHANGED" and caught.value.writer is None
    assert "gained 1 step" in str(caught.value) and "Project.open(" in str(caught.value)
    assert mine.refinement.instrument.zero_shift.value == before
    assert len(mine.history) == 1

    edit(Project.open(rex), 0.03)            # what the message says to do
    assert ids(rex) == ["n0000", "n0001", "n0002"]


def test_saved_settings_are_not_replaced_by_an_older_copy_of_them(rex, other):
    mine = Project.open(rex)
    assert other(rex)("p = Project.open(path); p.doc.two_theta_limits = (30, 80); p.save()") == "ok"
    mine.doc.two_theta_limits = (20, 90)
    with pytest.raises(rx.ProjectInUseError, match="settings of sample.rex") as caught:
        mine.save()
    assert caught.value.code == "PROJECT_CHANGED"
    assert Project.open(rex).doc.two_theta_limits == (30, 80)


def test_opening_and_reading_write_nothing_whoever_holds_the_project(rex, other):
    holder = other(rex)
    assert holder("c = _writer.hold(path, program='fit.py')") == "ok"
    before = files(rex)
    project = Project.open(rex)
    project.parameters()
    project.refinement.evaluate(project.data)
    assert files(rex) == before


# ----------------------------------------------------------------------
# a claim, before the work
# ----------------------------------------------------------------------
def test_a_claim_is_refused_by_name_and_a_killed_holder_leaves_nothing_shut(rex, other):
    holder = other(rex)
    assert holder("c = _writer.hold(path, program='fit.py')") == "ok"
    project = Project.open(rex)
    for verb in (lambda: edit(project, 0.01), lambda: project.fit(plan="mccusker_default"), project.save):
        with pytest.raises(rx.ProjectInUseError, match=r"in use by a Python script \(fit\.py\)"
                           ) as caught:
            verb()
        assert caught.value.code == "PROJECT_IN_USE"
        assert caught.value.writer.pid == holder.pid
    assert ids(rex) == ["n0000"]
    assert not list((rex / "live").iterdir())       # no run was recorded for it

    holder.kill()                                    # no chance to tidy up
    assert (rex / _writer.WRITER_FILE).exists()
    edit(project, 0.01)                              # nor any need to open again
    assert ids(rex) == ["n0000", "n0001"]


def test_a_fit_holds_the_project_while_it_runs_and_no_longer(rex, other):
    project, claim = Project.open(rex), rex / _writer.WRITER_FILE
    second, said = other(rex), []
    assert second("p = Project.open(path)") == "ok"

    def during(event):
        if event["kind"] == "stage_start" and not said:
            said.append(second(f"p.refinement.set_values({{'{ZERO}': 0.5}})"))

    project.fit(plan=project.doc.plan or 'mccusker_default', events=during)
    assert said[0][:2] == ["ProjectInUseError", "PROJECT_IN_USE"]
    assert not claim.exists()

    with pytest.raises(RuntimeError, match="stop"):
        def stop(_):
            assert claim.exists()
            raise RuntimeError("stop")
        project.fit(plan=project.doc.plan or 'mccusker_default', events=stop)
    assert not claim.exists()
    assert len(set(ids(rex))) == len(ids(rex)) == len(Project.open(rex).history)


def _claim(rex: Path, **facts) -> None:
    (rex / _writer.WRITER_FILE).write_text(json.dumps({
        "program": "window", "pid": 1, "host": socket.gethostname(), "user": "ann",
        "since": 1.8e9, "project": str(rex.resolve()), "token": "t", "locked": False,
        **facts}), encoding="utf-8")


def test_another_computers_claim_is_respected_and_the_message_says_how_to_end_it(rex):
    _claim(rex, host="lab-mac", locked=True)
    with pytest.raises(rx.ProjectInUseError) as caught:
        edit(Project.open(rex), 0.01)
    message, writer = str(caught.value), caught.value.writer
    assert "a rietx window on lab-mac (ann)" in message
    assert "cannot tell" in message and str(rex.resolve() / _writer.WRITER_FILE) in message
    assert writer.state == "unknown" and not writer.here
    (rex / _writer.WRITER_FILE).unlink()
    edit(Project.open(rex), 0.01)


@pytest.mark.parametrize("facts", [
    {"locked": True, "pid": os.getppid()},           # its lock is gone, so it is
    {"pid": os.getpid()},                            # an earlier process had our id
    {"project": "/elsewhere/sample.rex", "pid": os.getppid()},   # came in a copy
])
def test_a_claim_nobody_stands_behind_stops_nobody(rex, facts):
    if sys.platform == "win32" and facts.get("locked"):
        pytest.skip("no lock to find gone")
    _claim(rex, **facts)
    edit(Project.open(rex), 0.01)
    assert ids(rex) == ["n0000", "n0001"]


def test_a_process_id_alone_never_shuts_a_person_out(rex, tmp_path):
    """Without a lock, the id of a killed holder may have passed to another program."""
    _claim(rex, program="fit.py", pid=os.getppid())
    with pytest.raises(rx.ProjectInUseError, match="cannot tell") as caught:
        edit(Project.open(rex), 0.01)
    assert _writer.WRITER_FILE in str(caught.value)
    session = GuiSession(state_dir=tmp_path / "state")
    assert session.project_open({"path": str(rex), "take_over": True})["head"] == "n0000"
    session.close()


def test_a_file_that_is_no_claim_stops_nobody(rex):
    (rex / _writer.WRITER_FILE).write_bytes(b"{\"pid\": ")
    edit(Project.open(rex), 0.01)


def test_without_locks_the_process_itself_is_asked(rex, other, monkeypatch):
    """Windows, and a browser's Python, whose ``fcntl`` is an empty module."""
    import types

    empty = "import sys, types; sys.modules['fcntl'] = types.ModuleType('fcntl')\n"
    monkeypatch.setitem(sys.modules, "fcntl", types.ModuleType("fcntl"))
    holder = other(rex, before=empty)
    assert holder("c = _writer.hold(path, program='fit.py')") == "ok"
    assert json.loads((rex / _writer.WRITER_FILE).read_text(encoding="utf-8"))["locked"] is False
    project = Project.open(rex)
    with pytest.raises(rx.ProjectInUseError):
        edit(project, 0.01)
    holder.kill()
    edit(project, 0.01)


# ----------------------------------------------------------------------
# a half-written last line
# ----------------------------------------------------------------------
@pytest.fixture
def torn(rex):
    """A log of three steps whose last line a crash cut short."""
    project = Project.open(rex)
    edit(project, 0.01)
    edit(project, 0.02)
    log = rex / "history.jsonl"
    whole = log.read_bytes()
    start = whole.rstrip(b"\n").rindex(b"\n") + 1
    return log, whole, start


@pytest.mark.parametrize("kept", [1, 40, -2])
def test_a_half_written_last_line_is_left_out_said_and_kept(rex, torn, kept):
    log, whole, start = torn
    half = whole[start:][:kept]
    log.write_bytes(whole[:start] + half)
    project = Project.open(rex)
    assert [d.code for d in project.history_diagnostics] == ["HISTORY_LAST_LINE_SKIPPED"]
    assert project.history_diagnostics[0].value == len(half)
    assert list(project.history.nodes) == ["n0000", "n0001"]
    assert log.read_bytes() == whole[:start] + half      # reading changed nothing

    edit(project, 0.03)
    assert log.with_name("history.jsonl.torn").read_bytes() == half
    assert torn_file(log).name == "history.jsonl.torn-2"
    again = Project.open(rex)
    assert again.history_diagnostics == []
    assert ids(rex) == ["n0000", "n0001", "n0002"]
    assert again.refinement.instrument.zero_shift.value == 0.03


def test_a_last_line_that_lacks_only_its_newline_is_whole(rex, torn):
    log, whole, _ = torn
    log.write_bytes(whole[:-1])
    project = Project.open(rex)
    assert project.history_diagnostics == [] and len(project.history) == 3
    edit(project, 0.03)
    assert ids(rex) == ["n0000", "n0001", "n0002", "n0003"]


def test_a_bad_line_anywhere_else_still_raises(rex, torn):
    log, whole, start = torn
    for broken in (whole[:start] + b"{half\n",                      # last, and ended
                   whole[:start - 5] + b"\n" + whole[start:]):       # not the last
        log.write_bytes(broken)
        with pytest.raises(ValueError, match="malformed history record"):
            Project.open(rex)
        assert log.read_bytes() == broken


@posix
def test_a_write_the_disk_refuses_leaves_the_log_and_the_tree_as_they_were(rex, other):
    log = rex / "history.jsonl"
    before = log.read_bytes()
    theirs = other(rex)
    said = theirs(
        "import os, resource, signal\n"
        "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
        "p = Project.open(path)\n"
        "size = os.path.getsize(p.history.path)\n"
        "resource.setrlimit(resource.RLIMIT_FSIZE, (size + 100, resource.RLIM_INFINITY))\n"
        f"p.refinement.set_values({{'{ZERO}': 0.01}})")
    assert said[0] == "OSError"
    assert log.read_bytes() == before
    assert theirs("assert len(p.history) == 1, len(p.history)") == "ok"


# ----------------------------------------------------------------------
# two windows
# ----------------------------------------------------------------------
class Window:
    def __init__(self, path: Path | None, state: Path):
        self.p = subprocess.Popen(
            [sys.executable, "-m", "rietx.cli", "gui", *([str(path)] if path else []),
             "--no-open", "--machine", "--port", "0", "--state-dir", str(state)], stdout=subprocess.PIPE, text=True,
            encoding="utf-8")
        self.link = json.loads(self.p.stdout.readline())["url"]
        self.url, _, self.key = self.link.partition("?key=")

    def __call__(self, method, route, body=None):
        request = urllib.request.Request(
            self.url + route, method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.key}"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as exc:
            return json.load(exc)["error"]

    def set(self, value):
        return self("PATCH", "api/params", {"values": {ZERO: value}})


@pytest.fixture
def window(tmp_path):
    open_ = []

    def start(path):
        open_.append(Window(path, tmp_path / "state"))
        return open_[-1]

    yield start
    for w in open_:
        w.p.kill()
        w.p.wait()
        w.p.stdout.close()


@pytest.mark.parametrize("named", [True, False])     # and the last project, by itself
def test_a_second_window_asks_and_a_taken_over_one_stops(rex, window, named):
    first = window(rex)
    assert first.set(0.01)["head"] == "n0001"
    second = window(rex if named else None)      # it starts, and says who has the project
    refused = second("GET", "api/project")
    facts, = refused["details"]
    assert refused["code"] == "PROJECT_IN_USE"
    assert (facts["url"], facts["window"], facts["can_take_over"]) == (first.url, True, True)
    assert second("GET", "api/recent")["recent"][0]["in_use"] is True

    body = {"path": str(rex)}
    copy = second("POST", "api/project/open", {**body, "copy": True})
    assert copy["scratch_of"] == str(rex.resolve()) and copy["path"] != str(rex.resolve())
    assert second.set(0.5)["head"] == "n0002"
    assert ids(rex) == ["n0000", "n0001"]

    assert second("POST", "api/project/open", {**body, "take_over": True})["head"] == "n0001"
    lost = first("GET", "api/events?poll=1")["stopped"]
    assert (lost["url"], lost["can_take_over"]) == (second.url, True)
    assert first.set(0.02)["code"] == "PROJECT_IN_USE"
    assert first("GET", "api/params")["head"] == "n0001"         # it still shows its fit
    assert first("GET", "api/history")["head"] == "n0001"
    assert second.set(0.03)["head"] == "n0002"
    assert first("POST", "api/project/open", {**body, "take_over": True})["head"] == "n0002"
    assert second("GET", "api/events?poll=1")["stopped"]["url"] == first.url
    assert ids(rex) == ["n0000", "n0001", "n0002"]


def test_a_script_beside_a_window_reads_and_is_sent_to_a_copy(rex, window, other):
    live = window(rex)
    script = other(rex)
    assert script("p = Project.open(path); p.parameters()") == "ok"
    name, code, message = script("p.fit(plan=p.doc.plan or 'mccusker_default')")
    assert (name, code) == ("ProjectInUseError", "PROJECT_IN_USE")
    assert "copy_project()" in message and live.url in message
    assert script("assert p.history['n0000'].state.structure.phases") == "ok"   # as it says
    live("POST", "api/project/close")
    assert script("p.fit(plan=p.doc.plan or 'mccusker_default')") == "ok"
    assert not (rex / _writer.WRITER_FILE).exists()


def test_a_window_sees_a_write_that_took_no_claim(rex, window):
    """An older rietx, or a folder another computer syncs."""
    live = window(rex)
    with (rex / "history.jsonl").open("ab") as fh:
        fh.write(b"\n")
    assert live("GET", "api/events?poll=1")["stopped"]["reason"] == "changed"
    assert live.set(0.1)["code"] == "PROJECT_CHANGED"
    assert live("POST", "api/project/open", {"path": str(rex)})["head"] == "n0000"
    assert live("GET", "api/events?poll=1")["stopped"] is None
    assert live.set(0.1)["head"] == "n0001"


def test_a_running_fit_is_seen_beside_an_indexing_runs_log(tmp_path):
    """An indexing run logs into ``live/`` itself, a fit into a folder inside
    it. The log alone was read, so taking over was offered while a fit ran."""
    rex = tmp_path / "s.rex"
    fit = rex / "live" / "20260101-120000-1"
    fit.mkdir(parents=True)
    for folder in (rex / "live", fit):
        (folder / runs.EVENTS_FILE).write_text("", encoding="utf-8")
    (fit / runs.STATUS_FILE).write_text(json.dumps(
        {"state": "running", "pid": os.getpid(), "host": socket.gethostname()}), encoding="utf-8")
    other = _writer.Writer(program=_writer.WINDOW, pid=1, host=socket.gethostname(),
                           user="", since=0.0, state="running")
    said = GuiSession(state_dir=tmp_path / "state")._writer_payload(rex, other)
    assert (said["running"], said["can_take_over"]) == (True, False)


def test_a_window_offers_take_over_only_where_no_fit_is_known_to_run(rex, other, tmp_path):
    """Where the claim cannot be proven the window says so and offers Take over.

    That is Windows: it has no flock, and a live process id may be another
    program's, since ids are used again (§ The design's Windows row).
    """
    assert other(rex)("c = _writer.hold(path, program='fit.py')") == "ok"
    session = GuiSession(state_dir=tmp_path / "state")
    with pytest.raises(GuiError) as caught:
        session.project_open({"path": str(rex)})
    said = caught.value.details[0]
    assert said["running"] is True
    assert said["sure"] is (sys.platform != "win32")
    assert said["can_take_over"] is not said["sure"]
    if said["sure"]:
        with pytest.raises(GuiError) as caught:
            session.project_open({"path": str(rex), "take_over": True})
        assert caught.value.details[0]["can_take_over"] is False
    assert session.project is None
    copy = session.project_open({"path": str(rex), "copy": True})
    claim = json.loads((Path(copy["path"]) / _writer.WRITER_FILE).read_text(encoding="utf-8"))
    assert (claim["program"], claim["pid"]) == (_writer.WINDOW, os.getpid())
    session.close()


def test_the_claim_goes_with_a_renamed_project_and_stays_out_of_a_copy(rex, tmp_path,
                                                                       monkeypatch):
    monkeypatch.chdir(tmp_path)          # a folder the browser may write in
    session = GuiSession(state_dir=tmp_path / "state")
    session.project_open({"path": str(rex)})
    assert (rex / _writer.WRITER_FILE).exists()
    copy = session.project_copy({"directory": str(tmp_path), "name": "copy"})
    assert not (Path(copy["path"]) / _writer.WRITER_FILE).exists()
    moved = Path(session.project_rename({"name": "renamed"})["path"])
    assert (moved / _writer.WRITER_FILE).exists() and not rex.exists()
    session.params_patch({"values": {ZERO: 0.01}})
    session.project_close()
    assert not (moved / _writer.WRITER_FILE).exists()


def test_a_rename_that_another_program_crosses_still_follows_the_folder(rex, tmp_path, other,
                                                                        monkeypatch):
    monkeypatch.chdir(tmp_path)
    session, crossing = GuiSession(state_dir=tmp_path / "state"), other(rex)
    session.project_open({"path": str(rex)})
    move = shutil.move

    def crossed(source, target):
        assert crossing("c = _writer.hold(path, program='window')") == "ok"
        return move(source, target)

    monkeypatch.setattr(shutil, "move", crossed)
    moved = Path(session.project_rename({"name": "renamed"})["path"])
    assert session.params_patch({"values": {ZERO: 0.01}})["head"] == "n0001"
    assert ids(moved) == ["n0000", "n0001"]
    assert session.events_since(0)["stopped"] is None
    session.close()


def test_a_look_that_a_rename_overtakes_is_no_loss(rex, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    session = GuiSession(state_dir=tmp_path / "state")
    session.project_open({"path": str(rex)})
    project = session.project

    def overtaken():
        monkeypatch.undo()
        monkeypatch.chdir(tmp_path)
        session.project_rename({"name": "renamed"})
        raise rx.ProjectInUseError("the history is no longer there")

    monkeypatch.setattr(project, "_check_writer", overtaken)
    session._look_for_writer()
    assert session._stopped is None
    session.close()


def test_a_disk_that_does_not_answer_is_a_refusal_or_nothing(rex, tmp_path, monkeypatch):
    session = GuiSession(state_dir=tmp_path / "state")
    is_file = Path.is_file

    def refused(path):
        if path.parent == rex:
            raise PermissionError(13, "Permission denied", str(path))
        return is_file(path)

    with monkeypatch.context() as m:
        m.setattr(Path, "is_file", refused)
        with pytest.raises(GuiError, match="Permission denied"):
            session.project_open({"path": str(rex)})
    session.project_open({"path": str(rex)})
    with monkeypatch.context() as m:
        m.setattr(Path, "is_file", refused)
        assert session.events_since(0)["stopped"] is None
    session.close()


def test_a_claim_written_again_is_never_without_its_lock(rex, other, monkeypatch):
    claim, second = _writer.hold(rex, program="window"), other(rex)
    replace = os.replace

    def look(*args):
        said = second("_writer.check(path)")
        assert said[:2] == ["ProjectInUseError", "PROJECT_IN_USE"]
        return replace(*args)

    with monkeypatch.context() as m:
        m.setattr(os, "replace", look)
        _writer.readdress(claim, "http://127.0.0.1:1/")
    with monkeypatch.context() as m:        # a full disk: the old claim stands
        m.setattr(os, "replace", lambda *_: (_ for _ in ()).throw(OSError("full")))
        _writer.readdress(claim, "http://127.0.0.1:2/")
    assert second("_writer.check(path)")[1] == "PROJECT_IN_USE"
    _writer.release(claim)
    assert second("_writer.check(path)") == "ok"


# -- a take-over that lands between a look and the write that rests on it --
def _takes_over(rex, other):
    """Another program's Take over, begun in the middle of a write here. It has
    half a second to finish, which is ample where nothing makes it wait."""
    theirs, begun = other(rex), []

    def now():
        if not begun:
            begun.append(threading.Thread(target=lambda: said.append(theirs(
                "c = _writer.hold(path, take_over=True); p = Project.open(path)"))))
            begun[0].start()
            begun[0].join(0.5)

    said: list = []

    def ended():
        begun[0].join(30)
        return said == ["ok"] and theirs

    return now, ended


def test_a_look_never_writes_over_a_claim_made_since_it_read(rex, other, monkeypatch):
    now, ended = _takes_over(rex, other)
    _writer.hold(rex, program="window")
    read = _writer._read

    def then_taken(root):
        found = read(root)
        now()
        return found

    monkeypatch.setattr(_writer, "_read", then_taken)
    _writer.check(rex)              # it was ours as this began
    theirs = ended()
    assert theirs("_writer.check(path)") == "ok"
    with pytest.raises(rx.ProjectInUseError):
        _writer.check(rex)


@posix
@pytest.mark.parametrize("write", ["settings", "step"])
def test_a_take_over_waits_for_a_write_that_has_looked(rex, other, monkeypatch, write):
    """It would otherwise open on files that change a moment later, and stop."""
    from rietx import project as project_module
    from rietx.history import tree

    now, ended = _takes_over(rex, other)
    _writer.hold(rex, program="window")
    mine = Project.open(rex)
    module, name = ((project_module, "_replace") if write == "settings"
                    else (tree, "append_record"))
    real = getattr(module, name)

    def late(*args, **kw):
        now()
        return real(*args, **kw)

    monkeypatch.setattr(module, name, late)
    if write == "settings":
        mine.doc.two_theta_limits = (30, 80)
        mine.save()
    else:
        edit(mine, 0.01)
    theirs = ended()
    assert theirs("p._check_writer()") == "ok"
    assert theirs("assert p.doc.two_theta_limits == (30, 80)" if write == "settings"
                  else "assert len(p.history) == 2") == "ok"
    with pytest.raises(rx.ProjectInUseError):
        mine.save()


def test_a_claim_somebody_is_reading_is_still_removed(rex, monkeypatch):
    """Windows removes no file that is open, and another window reads this one."""
    claim, unlink, tries = _writer.hold(rex, program="fit.py"), Path.unlink, []

    def busy(path, **kw):
        tries.append(path)
        if len(tries) < 3:
            raise PermissionError(13, "in use")
        return unlink(path, **kw)

    monkeypatch.setattr(Path, "unlink", busy)
    _writer.release(claim)
    assert not (rex / _writer.WRITER_FILE).exists()


def test_a_log_saved_over_itself_keeps_its_half_line(torn):
    log, whole, start = torn
    log.write_bytes(whole[:start] + b'{"rec')
    tree = rx.RefinementTree.load(log)
    tree.save(log)
    assert log.with_name("history.jsonl.torn").read_bytes() == b'{"rec'


# ----------------------------------------------------------------------
# a verb of many fits, and a script beside two windows
# ----------------------------------------------------------------------
def test_a_profile_holds_the_project_between_its_refits(rex, other, monkeypatch):
    """Taken between two, the log would stay at a pinned refit, as its head."""
    project, second, said = Project.open(rex), other(rex), []
    project.fit(plan=project.doc.plan or 'mccusker_default')
    head, run_stage = project.history.head, rx.Refinement.run_stage

    def then_asked(self, *args, **kw):
        result = run_stage(self, *args, **kw)
        said.append(second("_writer.check(path)"))
        return result

    monkeypatch.setattr(rx.Refinement, "run_stage", then_asked)
    path = next(r.path for r in project.parameters() if r.free)
    project.refinement.profile_interval(project.data, path)
    assert len(said) > 1
    assert all(s != "ok" and s[1] == "PROJECT_IN_USE" for s in said)
    assert second("_writer.check(path)") == "ok"
    assert Project.open(rex).history.head == head


def test_an_action_nobody_could_try_is_not_rejected(rex, other):
    from types import SimpleNamespace

    from rietx.report import predict_then_verify

    project = Project.open(rex)
    project.fit(plan=project.doc.plan or 'mccusker_default')
    assert other(rex)("c = _writer.hold(path, program='window')") == "ok"
    action = SimpleNamespace(kind="refine_zero_shift", parameter_paths=[ZERO],
                             expected_delta_chi2=-1.0)
    with pytest.raises(rx.ProjectInUseError):
        predict_then_verify(project.refinement, project.data, action)


def test_a_script_finds_the_window_that_took_over_and_its_copy_is_free(rex, window, tmp_path):
    from rietx.gui import attach

    window(rex)
    second = window(rex)
    second("POST", "api/project/open", {"path": str(rex), "take_over": True})
    live = attach(rex, state_dir=tmp_path / "state")     # the first still shows it
    assert live.url == second.url
    copy = live.copy_project(tmp_path / "mine")
    assert not (copy.path / _writer.WRITER_FILE).exists()
