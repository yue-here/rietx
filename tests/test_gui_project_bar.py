"""The project bar's listing (WP-2438): what a row says, and what a listing may do.

What each test would catch: a state the project's own window would contradict; a
list that turns when one of its own rows is opened; a poll that sends the same
rows again; a listing that writes, or claims a project somebody is fitting; and
a path taken from a request.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from urllib.parse import urlencode

import pytest

from rietx import _writer
from rietx.gui import GuiSession, projectlist
from rietx.gui.attached import PROPOSAL_ANSWER_NOTE, PROPOSED_NOTE
from rietx.gui.session import _rwp_behind
from rietx.history.tree import RefinementTree
from rietx.project import Project
from tests.test_gui_server import Client, _project, _start
from tests.test_project import _write_xye
from tests.test_refine_synthetic import synthesize

pytestmark = pytest.mark.xdist_group("gui-project-bar")


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """A project nobody fitted and one that was, as folders to copy."""
    root = tmp_path_factory.mktemp("made")
    data = _write_xye(root / "synth.xye", synthesize())
    _project(root / "new.rex", data)
    done = _project(root / "done.rex", data)
    done.fit(plan=done.doc.plan)
    return root


@pytest.fixture
def folder(made, tmp_path):
    """Ten numbered scans, with one fitted, and two projects in another folder."""
    work, other = tmp_path / "work", tmp_path / "other"
    for n in (1, 2, 10):
        shutil.copytree(made / "new.rex", work / f"scan_{n}.rex")
    shutil.copytree(made / "done.rex", work / "Scan_3.rex")
    shutil.copytree(made / "new.rex", other / "far.rex")
    (work / "notes").mkdir()
    (work / "not_a_project.rex").mkdir()
    shutil.copytree(made / "new.rex", work / "notes" / "inside.rex")
    return tmp_path


@pytest.fixture
def window(folder):
    session = GuiSession(state_dir=folder / "state")
    httpd = _start(session)
    yield session, Client(httpd.server_address[1], httpd.key.value)
    session.close()
    httpd.shutdown()
    httpd.server_close()


def _names(rows):
    return [row["name"] for row in rows]


def _row(answer, name):
    return next(r for r in [*answer["projects"], *answer["elsewhere"]] if r["name"] == name)


def _bytes(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}


def test_a_folder_lists_its_own_projects_in_name_order(window, folder):
    session, client = window
    assert client.get("/api/projects")[1] == {"folder": None, "projects": [], "elsewhere": []}
    client.post("/api/project/open", {"path": str(folder / "other" / "far.rex")})
    client.post("/api/project/open", {"path": str(folder / "work" / "scan_2.rex")})
    status, answer = client.get("/api/projects")
    assert status == 200 and answer["folder"] == str(folder / "work")
    # as a file manager orders them, folders inside not walked
    assert _names(answer["projects"]) == ["scan_1", "scan_2", "Scan_3", "scan_10"]
    assert _names(answer["elsewhere"]) == ["far"]
    assert [r["name"] for r in answer["projects"] if r["open"]] == ["scan_2"]
    assert _row(answer, "scan_2")["opened_utc"] and _row(answer, "scan_1")["opened_utc"] is None
    # a project never opened here names its phases from its own history
    assert _row(answer, "scan_1")["phases"] == [["LaB6", "P m -3 m"]]


def test_a_row_says_what_the_projects_own_window_says(window, folder):
    session, client = window
    client.post("/api/project/open", {"path": str(folder / "work" / "Scan_3.rex")})
    answer = client.get("/api/projects")[1]
    row = _row(answer, "Scan_3")
    rwp = session.project.refinement.history["head"].metrics.statistics.rwp
    assert row["rwp"] == rwp and row["edited"] is False and row["read"]
    assert _row(answer, "scan_1")["rwp"] is None and _row(answer, "scan_1")["read"]

    # an edit after the fit keeps the fit's Rwp and says so
    client.patch("/api/params", {"values": {"instrument.zero_shift": 0.01}})
    row = _row(client.get("/api/projects")[1], "Scan_3")
    assert row["rwp"] == rwp and row["edited"] is True

    # and one offer of an agent waits until it is answered
    tree = session.project.history
    base = tree.head
    session.project.refinement.set_values({"instrument.zero_shift": 0.02})
    offer = tree.head
    tree.annotate(offer, notes={PROPOSED_NOTE: "try this"})
    session.project.refinement.checkout(base)
    assert _row(client.get("/api/projects")[1], "Scan_3")["offers"] == 1
    tree.annotate(offer, notes={PROPOSAL_ANSWER_NOTE: "declined"})
    assert _row(client.get("/api/projects")[1], "Scan_3")["offers"] == 0


def _agree(path: Path) -> projectlist.LogFacts:
    """The light reading of a log against the tree the package builds of it."""
    facts, tree = projectlist.read_log(path), RefinementTree.load(path)
    head = tree.head
    tips = projectlist.waiting(tree.order, {k: n.parents for k, n in tree.nodes.items()},
                               {k: n.notes for k, n in tree.nodes.items()}, head)[1]
    assert facts.rwp == _rwp_behind(tree, head)
    assert facts.edited == (facts.rwp is not None and tree[head].metrics.statistics is None)
    assert facts.offers == len(tips)
    assert facts.phases == tuple((p.name, p.space_group)
                                 for p in tree[head].state.structure.phases)
    return facts


def test_the_light_reading_is_the_trees(made, tmp_path):
    shutil.copytree(made / "done.rex", tmp_path / "p.rex")
    project = Project.open(tmp_path / "p.rex")
    log, ref, tree = project.history.path, project.refinement, project.history
    root, fitted = tree.order[0], tree.head
    assert _agree(log).rwp is not None

    # a refine box changes no value, so the model is still the fit's
    ref.set_vary(["phases.0.scale"], not ref.structure.phases[0].scale.vary)
    assert tree.head != fitted
    ticked = projectlist.read_log(log)
    assert ticked.rwp is not None and not ticked.edited

    ref.set_values({"instrument.zero_shift": 0.01})
    assert _agree(log).edited
    ref.checkout(root)                      # before any fit: an annotation moved the head
    assert _agree(log) == projectlist.LogFacts(phases=(("LaB6", "P m -3 m"),))
    for value in (0.02, 0.03):              # an offer that goes on from another is one
        ref.set_values({"instrument.zero_shift": value})
        tree.annotate(tree.head, notes={PROPOSED_NOTE: "try"})
    first = tree.head
    assert _agree(log).offers == 0          # the person stands on it
    ref.checkout(fitted)
    assert _agree(log).offers == 1
    ref.set_values({"instrument.zero_shift": 0.04})
    tree.annotate(tree.head, notes={PROPOSED_NOTE: "or this"})
    ref.checkout(fitted)
    assert _agree(log).offers == 2
    tree.annotate(first, notes={PROPOSAL_ANSWER_NOTE: "declined"})
    before = _agree(log)

    # a program stopped while it wrote the last line
    with log.open("ab") as fh:
        fh.write(b'{"record": "node", "node": {"id"')
    assert _agree(log) == before
    # an older release wrote a second tree after the first: the last one counts
    whole = (made / "new.rex" / "history.jsonl").read_bytes()
    log.write_bytes(log.read_bytes().rsplit(b"\n", 1)[0] + b"\n" + whole)
    assert _agree(log).rwp is None


def test_a_project_that_cannot_be_read_is_a_row_with_no_state(window, folder):
    session, client = window
    work = folder / "work"
    (work / "scan_1.rex" / "history.jsonl").write_bytes(b"not json\n{}\n")
    (work / "scan_10.rex" / "project.json").write_text("[]", encoding="utf-8")
    client.post("/api/project/open", {"path": str(work / "scan_2.rex")})
    status, answer = client.get("/api/projects")
    assert status == 200 and len(answer["projects"]) == 4
    for name in ("scan_1", "scan_10"):
        row = _row(answer, name)
        assert (row["read"], row["rwp"], row["phases"]) == (False, None, [])


def test_the_list_turns_only_for_a_project_opened_from_outside_it(window, folder):
    session, client = window
    work, far = folder / "work", str(folder / "other" / "far.rex")
    listed = lambda: client.get("/api/projects")[1]["folder"]  # noqa: E731
    client.post("/api/project/open", {"path": far})
    client.post("/api/project/open", {"path": str(work / "scan_1.rex")})
    assert listed() == str(work)
    # a row under Elsewhere, clicked in the bar
    assert client.post("/api/project/open", {"path": far, "from_list": True})[0] == 200
    answer = client.get("/api/projects")[1]
    assert answer["folder"] == str(work) and _row(answer, "far")["open"]
    # the File menu's Open recent
    client.post("/api/project/open", {"path": far})
    assert listed() == str(folder / "other")
    # a copy lives in a temporary folder; the list is of the one it was asked for
    client.post("/api/project/open", {"path": str(work / "scan_1.rex"), "copy": True})
    answer = client.get("/api/projects")[1]
    assert answer["folder"] == str(work)
    row, = [r for r in answer["elsewhere"] if r["open"]]
    assert row["scratch_of"] == str(work / "scan_1.rex")
    assert not _row({**answer, "elsewhere": []}, "scan_1")["open"]


def test_a_moved_project_stays_listed_where_it_was(window, folder):
    session, client = window
    work, other = folder / "work", folder / "other"
    for path in (other / "far.rex", work / "scan_1.rex", work / "scan_2.rex"):
        client.post("/api/project/open", {"path": str(path)})
    shutil.rmtree(work / "scan_1.rex")
    shutil.rmtree(other / "far.rex")
    answer = client.get("/api/projects")[1]
    assert _names(answer["projects"]) == ["scan_1", "scan_2", "Scan_3", "scan_10"]
    for name in ("scan_1", "far"):
        row = _row(answer, name)
        assert row["missing"] and not row["read"] and row["phases"] == [["LaB6", "P m -3 m"]]


def test_a_poll_with_nothing_new_is_a_304(window, folder):
    session, client = window
    client.post("/api/project/open", {"path": str(folder / "work" / "Scan_3.rex")})

    def ask(etag=None):
        from http.client import HTTPConnection

        conn = HTTPConnection("127.0.0.1", client.port, timeout=60)
        conn.request("GET", "/api/projects",
                     headers={**client.head, **({"If-None-Match": etag} if etag else {})})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response.status, body, response.headers["ETag"]

    status, body, etag = ask()
    assert status == 200 and body and etag
    time.sleep(1.1)     # no clock is in it
    assert ask(etag) == (304, b"", etag)
    session.project.refinement.set_values({"instrument.zero_shift": 0.01})
    status, body, moved = ask(etag)
    assert status == 200 and moved != etag


def test_only_what_changed_is_read_again(window, folder, monkeypatch):
    session, client = window
    client.post("/api/project/open", {"path": str(folder / "work" / "Scan_3.rex")})
    read, real = [], projectlist.read_log
    monkeypatch.setattr(projectlist, "read_log", lambda p: read.append(p.parent.stem) or real(p))
    client.get("/api/projects")
    assert sorted(read) == ["Scan_3", "scan_1", "scan_10", "scan_2"]
    read.clear()
    client.get("/api/projects")
    assert read == []
    Project.open(folder / "work" / "scan_1.rex").refinement.set_values(
        {"instrument.zero_shift": 0.01})
    client.get("/api/projects")
    assert read == ["scan_1"]


def test_listing_writes_nothing_and_meets_no_claim(window, folder, monkeypatch):
    """A project another program writes is listed as in use, and its fit goes on."""
    session, client = window
    work = folder / "work"
    client.post("/api/project/open", {"path": str(folder / "other" / "far.rex")})
    session.list_beside(work / "any.rex")
    real = _writer.other_writer
    monkeypatch.setattr(_writer, "other_writer", lambda p: (
        _writer.Writer(_writer.WINDOW, 1, "here", "me", 0.0, "running") if Path(p).stem == "scan_2" else real(p)))
    before = _bytes(work)
    answer = client.get("/api/projects")[1]
    assert [r["name"] for r in answer["projects"] if r["in_use"]] == ["scan_2"]
    assert _bytes(work) == before


def _record(project: Path, status: dict) -> None:
    """A run recorded in a project, as a fit in another process leaves one."""
    import os

    run = project / "live" / f"20261231-120000-{status.get('stage', 'x')}"
    run.mkdir(parents=True)
    (run / "events.jsonl").write_text("", encoding="utf-8")
    (run / "meta.json").write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    (run / "status.json").write_text(json.dumps(
        {"state": "running", "pid": os.getpid(), **status}), encoding="utf-8")
    (project / _writer.WRITER_FILE).write_text("{}", encoding="utf-8")


def test_a_row_counts_the_stages_of_the_run_in_it(window, folder):
    import socket

    session, client = window
    work = folder / "work"
    here = {"host": socket.gethostname()}
    _record(work / "scan_1.rex", {"stage": "scale", "index": 2, "n_stages": 6, **here})
    _record(work / "scan_10.rex", {"stage": "cell", "index": 1, "n_stages": 1,
                                   "series_index": 3, "series_n": 40, **here})
    client.post("/api/project/open", {"path": str(work / "scan_2.rex")})
    answer = client.get("/api/projects")[1]
    assert _row(answer, "scan_1")["run"] == {"what": "fitting", "index": 2, "of": 6}
    assert _row(answer, "scan_10")["run"] == {"what": "fitting", "index": 4, "of": 40}
    assert _row(answer, "Scan_3")["run"] is None

    # this window's own run is read off the window, and does not refuse the list
    session._state = "running"
    session._run = {**session._run, "kind": "index", "stage_index": 1, "n_stages": 3}
    try:
        status, answer = client.get("/api/projects")
    finally:
        session._state = "idle"
    assert status == 200
    assert _row(answer, "scan_2")["run"] == {"what": "indexing", "index": 1, "of": 3}


def test_a_projects_files_are_the_persons_own(window, folder, monkeypatch):
    import rietx.gui.session as gui_session

    session, client = window
    work = folder / "work"
    mine = work / "scan_1.rex"
    pattern = json.loads((mine / "project.json").read_text(encoding="utf-8"))["patterns"][0]["filename"]
    for name in ("exports/fit_10.csv", "exports/fit_9.csv", "exports/.fit.tmp",
                 "exports/old/deep.csv", "series/data/T300.xye", "series/series.json",
                 "live/run/events.jsonl", "peaks.json"):
        (mine / name).parent.mkdir(parents=True, exist_ok=True)
        (mine / name).write_text("x", encoding="utf-8")
    client.post("/api/project/open", {"path": str(work / "scan_2.rex")})
    assert _row(client.get("/api/projects")[1], "scan_1")["files"] is None

    asked = "/api/projects?" + urlencode({"files": [str(mine), str(folder), "../.."]}, doseq=True)
    answer = client.get(asked)[1]
    assert [r["name"] for r in answer["projects"] if r["files"] is not None] == ["scan_1"]
    files = _row(answer, "scan_1")["files"]
    assert [(f["kind"], f["name"]) for f in files] == [
        ("pattern", Path(pattern).name), ("export", "fit_9.csv"), ("export", "fit_10.csv"),
        ("series", "T300.xye")]

    # each can be shown, and stays so when another page asks for no files
    ran: list = []
    monkeypatch.setattr(gui_session.subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    client.get("/api/projects")
    for f in files:
        status, said = client.post("/api/project/reveal", {"path": f["path"]})
        assert status == 200 and said["path"] == f["path"]
    for bad in ("project.json", "history.jsonl", "exports/old/deep.csv", "exports"):
        assert client.post("/api/project/reveal", {"path": str(mine / bad)})[0] == 400, bad
    (mine / "exports" / "fit_9.csv").unlink()
    assert client.post("/api/project/reveal", {"path": files[1]["path"]})[0] == 404
    assert len(ran) == 4


def test_a_pattern_named_outside_the_project_is_not_its_file(made, tmp_path):
    shutil.copytree(made / "new.rex", tmp_path / "a.rex")
    doc = json.loads((tmp_path / "a.rex" / "project.json").read_text(encoding="utf-8"))
    (tmp_path / "secret.xye").write_text("x", encoding="utf-8")
    doc["patterns"][0]["filename"] = "../secret.xye"
    (tmp_path / "a.rex" / "project.json").write_text(json.dumps(doc), encoding="utf-8")
    assert projectlist.files_in(tmp_path / "a.rex") == []


def test_reveal_shows_a_listed_project_and_nothing_else(window, folder, monkeypatch):
    import rietx.gui.session as gui_session

    session, client = window
    ran: list = []
    monkeypatch.setattr(gui_session.subprocess, "Popen", lambda cmd, **kw: ran.append(cmd))
    path = str(folder / "work" / "scan_1.rex")
    client.post("/api/project/open", {"path": str(folder / "work" / "scan_2.rex")})
    # not listed yet, so not known
    assert client.post("/api/project/reveal", {"path": path})[0] == 400
    client.get("/api/projects")
    status, answer = client.post("/api/project/reveal", {"path": path})
    assert status == 200 and answer["path"] == path
    for bad in (str(folder / "work"), path + "/live", "/etc", 3, [path]):
        assert client.post("/api/project/reveal", {"path": bad})[0] == 400, bad
    assert len(ran) == 1
