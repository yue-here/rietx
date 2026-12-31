"""WP-2438, part C: the runs a watching window lists and the one it shows.

The runs are written by the package's own recorder, in this process, so each
holds the lock a running fit holds.  ``tests/test_gui_run_bar_browser.py`` has a
batch of real fits.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.client import HTTPConnection

import pytest

from rietx import runs
from rietx.gui import build_server
from rietx.gui.session import GuiError
from rietx.gui.watching import WatchSession
from tests.test_gui_watching import _bytes, _look, window  # noqa: F401 - a fixture

pytestmark = pytest.mark.xdist_group("gui-watching")


@pytest.fixture
def batch(tmp_path):
    """A folder of runs, each begun a minute after the one before."""
    folder = tmp_path / "tray"
    folder.mkdir()
    begun, open_ = [], []

    def begin(name, where=None):
        run = runs.RunRecorder((where or folder) / f"run-{len(begun):03}", label=name)
        meta = run.dir / runs.META_FILE
        said = json.loads(meta.read_text(encoding="utf-8"))
        said["created"] = 1.8e9 + 60 * len(begun)
        meta.write_text(json.dumps(said), encoding="utf-8")
        begun.append(run)
        open_.append(run)
        return run

    begin.folder = folder
    yield begin
    for run in open_:
        run.close()


def _stage(run, at, of=6, **data):
    run.emit("stage_start", stage=f"stage {at}", index=at, n_stages=of, **data)


def _ended(run, rwp=0.09):
    run.emit("fit_end", rwp=rwp, status="converged")
    run.close()
    return run


def _rows(session):
    return [(r["name"], r["state"], r["run"] and (r["run"]["index"], r["run"]["of"]), r["rwp"])
            for r in session.run_list()["runs"]]


def _id(session, name):
    return next(r["id"] for r in session.run_list()["runs"] if r["name"] == name)


def test_the_folders_runs_are_listed_newest_first_with_their_states(batch, window):  # noqa: F811
    _ended(batch("one"))
    batch("two").close("failed")
    going = batch("three")
    _stage(going, 2)
    session = window(batch.folder)
    assert _rows(session) == [("three", "running", (2, 6), None), ("two", "failed", None, None),
                              ("one", "done", None, 0.09)]
    # a dead process leaves the word running, and holds neither lock nor pid
    status = going.dir / runs.STATUS_FILE
    kept = json.loads(status.read_text(encoding="utf-8"))
    going.close()
    dead = subprocess.Popen([sys.executable, "-c", ""])
    dead.wait()
    status.write_text(json.dumps({**kept, "pid": dead.pid}), encoding="utf-8")
    assert _rows(session)[0][:3] == ("three", "abandoned", None)


def test_it_lists_what_the_window_follows_and_nothing_deeper(batch, window):  # noqa: F811
    folder = batch.folder
    _ended(batch("beside", folder / ".rietx" / "runs"))
    _ended(batch("deeper", folder / "sub"))
    _ended(batch(None, folder / "FAp.rex" / "live"))
    session = window(folder)
    assert [(r["name"], r["project"]) for r in session.run_list()["runs"]] == [
        (None, "FAp"), ("beside", None)]
    assert session._seen.label == "FAp.rex"
    # a project made later is followed too
    _stage(batch("later", folder / "LaB6.rex" / "live"), 1)
    assert _look(session)["watch"]["run"]["name"] == "later"


def test_a_pick_stops_following_until_back_to_live(batch, window):  # noqa: F811
    _ended(batch("one"), rwp=0.11)
    two = batch("two")
    _stage(two, 1)
    session = window(batch.folder)
    told = len(session.events_since(0)["events"])
    doc = session.show({"run": _id(session, "one")})
    assert doc["record"] and not doc["watch"]["following"]
    frame = _look(session)
    assert (frame["state"], frame["run"]["name"], frame["run"]["rwp"]) == ("idle", "one", 0.11)
    # an old run's log is not told as though it were going on now
    assert len(session.events_since(0)["events"]) == told
    _stage(two, 3)
    three = batch("three")
    _stage(three, 1)
    frame = _look(session)
    assert frame["run"]["name"] == "one" and frame["watch"]["fresh"] == 1
    # the others are told, by name, and count nothing on the run shown
    late = session.events_since(0)["events"][told:]
    assert {e["run"] for e in late} == {_id(session, "two"), _id(session, "three")}
    assert frame["run"]["stage_index"] is None
    # one picked while it goes says where it is
    session.show({"run": _id(session, "two")})
    frame = _look(session)
    assert (frame["state"], frame["run"]["stage_index"], frame["run"]["n_stages"]) == ("running", 3, 6)
    _ended(two)
    assert _look(session)["run"]["status"] == "done"
    session.show({"run": None})
    frame = _look(session)
    assert frame["watch"]["following"] and frame["watch"]["fresh"] == 0
    assert frame["run"]["name"] == "three"
    with pytest.raises(GuiError, match="no run"):
        session.show({"run": "../one"})


def test_a_click_on_the_run_it_follows_stays_there(batch, window):  # noqa: F811
    _stage(batch("one"), 1)
    session = window(batch.folder)
    session.show({"run": _id(session, "one")})
    _stage(batch("two"), 1)
    frame = _look(session)
    assert (frame["run"]["name"], frame["watch"]["fresh"]) == ("one", 1)


def test_a_picked_run_that_is_cleared_away_hands_back_to_live(batch, window):  # noqa: F811
    _ended(batch("before"))
    one = _ended(batch("one"))
    _ended(batch("two"))
    session = window(batch.folder)
    session.show({"run": _id(session, "one")})
    told = session.events_since(0)["events"]
    shutil.rmtree(one.dir)
    frame = _look(session)
    assert frame["watch"]["following"] and frame["run"]["name"] == "two"
    # the runs that ended long ago are not told as though they had just begun
    assert session.events_since(0)["events"] == told


def test_a_meta_json_in_the_folder_itself_hides_no_run(batch, window):  # noqa: F811
    (batch.folder / runs.META_FILE).write_text("{}", encoding="utf-8")
    _ended(batch("one"))
    session = window(batch.folder)
    assert session._seen.label == "one"
    assert [r["name"] for r in session.run_list()["runs"]] == ["one"]


def test_stop_reaches_the_run_asked_about_and_no_other(batch, window):  # noqa: F811
    one, two = batch("one"), batch("two")
    _stage(one, 1), _stage(two, 1)
    session = window(batch.folder)
    first = _id(session, "one")
    with pytest.raises(GuiError, match="nothing was stopped"):
        session.cancel({"run": first})  # the window shows `two`
    session.show({"run": first})
    before = _bytes(batch.folder)
    assert session.cancel({"run": first})["state"] == "cancelling"
    assert set(_bytes(batch.folder)) - set(before) == {str((one.dir / runs.CANCEL_FILE).relative_to(batch.folder))}
    assert [r["stopping"] for r in session.run_list()["runs"]] == [False, True]


def test_a_series_row_counts_patterns(batch, window):  # noqa: F811
    ramp = batch("ramp")
    _stage(ramp, 1, series_index=2, series_n=8, series_label="T320")
    session = window(batch.folder)
    row = session.run_list()["runs"][0]
    assert (row["run"]["index"], row["run"]["of"], row["patterns"]) == (3, 8, 8)


def test_a_long_folder_lists_its_newest_and_says_how_many_are_left(batch, window, monkeypatch):  # noqa: F811
    monkeypatch.setattr(runs, "MAX_RUNS", 2)
    going = batch("going")
    _stage(going, 1)
    for name in "abcd":
        _ended(batch(name))
    session = window(batch.folder)
    session.show({"run": _id(session, "d")})
    listed = session.run_list()
    assert [r["name"] for r in listed["runs"]] == ["d", "c", "going"] and listed["older"] == 2


def test_a_poll_with_nothing_new_is_a_304_and_writes_nothing(batch, tmp_path):
    _stage(batch("one"), 1)
    _ended(batch("two"))
    before = _bytes(batch.folder)
    session = WatchSession(batch.folder, state_dir=tmp_path / "state", poll=None)
    httpd = build_server(session, port=0)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def ask(method="GET", path="/api/watch/runs", body=None, **head):
        conn = HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=60)
        conn.request(method, path, body=body and json.dumps(body), headers={
            "Host": f"127.0.0.1:{httpd.server_address[1]}",
            "Authorization": f"Bearer {httpd.key.value}", **head})
        answer = conn.getresponse()
        out = answer.status, answer.read(), answer.headers["ETag"]
        conn.close()
        return out

    try:
        status, body, etag = ask()
        assert status == 200
        time.sleep(1.1)  # no clock is in it
        assert ask(**{"If-None-Match": etag}) == (304, b"", etag)
        old = json.loads(body)["runs"][0]["id"]
        assert ask("POST", "/api/watch/show", {"run": old})[0] == 200
        assert _bytes(batch.folder) == before
    finally:
        session.close()
        httpd.shutdown()
        httpd.server_close()


def test_only_a_record_that_changed_is_read_again(batch, window, monkeypatch):  # noqa: F811
    for name in "abc":
        _ended(batch(name))
    going = batch("going")
    session = window(batch.folder)
    session.run_list()
    read = []
    of = runs._read_json
    monkeypatch.setattr(runs, "_read_json", lambda path, model: read.append(path.parent) or of(path, model))
    session.run_list()
    assert not read
    _stage(going, 1)
    session.run_list()
    assert set(read) == {going.dir}


def test_a_run_nobody_named_says_so(batch, window, monkeypatch):  # noqa: F811
    monkeypatch.chdir(batch.folder)
    for name, where in ((None, None), ("tray 2", None), (None, batch.folder / "a.rex" / "live")):
        _ended(batch(name, where))
    session = window(batch.folder)
    rows = session.run_list()["runs"]
    assert [(r["name"], r["project"]) for r in rows] == [(None, "a"), ("tray 2", None), (None, None)]
    shown = _look(session)["watch"]["run"]
    assert (shown["name"], shown["project"], shown["created"]) == (None, "a", rows[0]["created"])


def test_a_renamed_projects_runs_are_still_unnamed(batch, window):  # noqa: F811
    _ended(batch(None, batch.folder / "old.rex" / "live"))
    _ended(batch("mine", batch.folder / "old.rex" / "live"))
    (batch.folder / "old.rex").rename(batch.folder / "new.rex")
    rows = window(batch.folder).run_list()["runs"]
    assert [(r["name"], r["project"]) for r in rows] == [("mine", "new"), (None, "new")]


def test_a_run_whose_start_was_not_recorded_goes_by_its_label(batch, window):  # noqa: F811
    run = _ended(batch(None, batch.folder / "a.rex" / "live"))
    (run.dir / runs.META_FILE).unlink()
    assert [r["name"] for r in window(batch.folder).run_list()["runs"]] == ["a.rex"]


def test_a_window_on_a_project_lists_no_runs(tmp_path, window):  # noqa: F811
    root = tmp_path / "a.rex"
    os.makedirs(root)
    session = window(root)
    with pytest.raises(GuiError, match="one project"):
        session.run_list()
    with pytest.raises(GuiError, match="node_id"):
        session.show({"run": "x"})
