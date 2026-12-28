"""A computer whose name changes is still the same computer (WP-2404).

macOS takes its name from the network it joins.  What each test would catch: an
open window, a project's writer or a running fit that is taken for another
computer's once the name moves; and another computer's taken for this one's.
"""

from __future__ import annotations

import json
import os
import socket
import sys

import pytest

from rietx import _machine, _writer, runs
from rietx.gui import AttachError, GuiSession, attach, attached, serve


@pytest.fixture
def renamed(monkeypatch):
    """Call it to join another network."""
    if _machine.machine_id() is None:  # not a Mac: stand in for one
        for module in (_machine, _writer, runs, attached):  # each writer has the name
            if hasattr(module, "machine_id"):
                monkeypatch.setattr(module, "machine_id", lambda: "this one")
    return lambda: monkeypatch.setattr(socket, "gethostname", lambda: "wifi-guest-17")


def _on_another_computer(path):
    facts = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**facts, "host": "node-a", "machine": "another"}),
                    encoding="utf-8")


def test_an_open_window_is_found_after_the_name_changes(tmp_path, renamed):
    session = GuiSession(state_dir=tmp_path)
    session.example_open({"name": "fap"})
    server = serve(session, port=0, open_browser=False, block=False)
    try:
        renamed()
        assert attach(state_dir=tmp_path).path == session.project.path
        # the key goes to no other computer's address
        _on_another_computer(tmp_path / attached.SERVERS_DIR_NAME / f"{os.getpid()}.json")
        with pytest.raises(AttachError, match="recorded on node-a"):
            attach(state_dir=tmp_path)
    finally:
        server.shutdown()
        session.close()


def test_a_dead_window_is_cleared_after_the_name_changes(tmp_path, renamed, monkeypatch):
    mine = attached.write_record(tmp_path, url="http://127.0.0.1:9/", key="k")
    old = mine.rename(mine.with_name("1.json"))
    renamed()
    monkeypatch.setattr(runs, "_pid_alive", lambda _: False)
    attached.write_record(tmp_path, url="http://127.0.0.1:9/", key="k")
    assert not old.exists()


def test_a_writer_that_is_gone_stops_nobody_after_the_name_changes(tmp_path, renamed):
    path = tmp_path / _writer.WRITER_FILE

    def claim(**facts):
        path.write_text(json.dumps({
            "program": "window", "pid": os.getpid(), "host": socket.gethostname(),
            "machine": _machine.machine_id(), "user": "ann", "since": 1.8e9,
            "project": str(tmp_path.resolve()), "token": "t", "locked": False, **facts}),
            encoding="utf-8")

    claim()
    renamed()
    assert _writer.other_writer(tmp_path) is None
    claim(pid=os.getppid(), host="the-name-before")
    assert _writer.other_writer(tmp_path).here
    _on_another_computer(path)
    assert not _writer.other_writer(tmp_path).here


def test_what_this_computer_writes_says_which_it_is(tmp_path, renamed):
    """The two files a project carries, as their own writers write them."""
    claim = _writer.hold(tmp_path, program="window")
    try:
        said = json.loads((tmp_path / _writer.WRITER_FILE).read_text(encoding="utf-8"))
    finally:
        _writer.release(claim)
    assert said["machine"] == _machine.machine_id()
    recorder = runs.RunRecorder(tmp_path / "run")
    try:
        renamed()
        run = runs.read_run(tmp_path / "run")
        assert run.status.machine == _machine.machine_id()
        assert runs.liveness_of(run).state == "running"
    finally:
        recorder.close()


@pytest.mark.skipif(sys.platform != "darwin", reason="only macOS renames itself")
def test_the_id_is_kept_by_the_computer_and_is_not_its_serial_number():
    import subprocess

    said = _machine.machine_id()
    again = subprocess.run([sys.executable, "-c",
                            "from rietx._machine import machine_id; print(machine_id())"],
                           capture_output=True, text=True, check=True).stdout.strip()
    assert said == again and len(said) == 16
