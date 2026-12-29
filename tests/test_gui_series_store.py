"""A series saved with its project (WP-2376): the ``series/`` folder.

The layout is the maintainer's ruling of 2026-12-17 (option B), written by
``rietx.gui.series_store``.  What is pinned here: the list and the walk come
back on reopening the project, the last run's answer comes back with them, each
pattern's curves are recomputed from its saved log and equal the fit's own, a
rerun replaces the answer whole, a crash mid-swap leaves the previous answer,
and a build that cannot read the folder still opens the project (the crux of
the ruling: an older rietx must keep the project's single-pattern work).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.gui import GuiSession
from rietx.gui import series_store as store
from rietx.gui.series_store import SERIES_FORMAT_VERSION
from rietx.gui.session import GuiError
from rietx.schemas.sequential import SeriesResult
from tests.test_gui_server import SERIES_PLAN, Client, _project, _start, _wait_idle
from tests.test_project import _write_xye

pytestmark = pytest.mark.xdist_group("gui-series-store")

#: the region every member is fitted without, set before the run and moved
#: after it, so a replay that read the document's regions now would differ
REGION = (60.0, 62.0)


@pytest.fixture(scope="module")
def state_dir(tmp_path_factory):
    """A recent-projects store that is never the user's real home."""
    return tmp_path_factory.mktemp("store-state")


@pytest.fixture(scope="module")
def ramp_files(tmp_path_factory):
    """Three patterns of a cell ramp, as ``tests.test_gui_server`` stages them."""
    from tests.test_sequential import A0, RAMP, _simulate

    root = tmp_path_factory.mktemp("store-ramp")
    return [_write_xye(root / f"ramp{i}.xye", _simulate(A0 * (1 + RAMP * i),
                                                        seed=300 + i))
            for i in range(3)]


def _session(project, state_dir):
    session = GuiSession(project, state_dir=state_dir)
    httpd = _start(session)
    return session, httpd, Client(httpd.server_address[1], httpd.key.value)


def _stop(session, httpd):
    session.close()
    httpd.shutdown()
    httpd.server_close()


def _stage(client, files, **settings):
    tokens = []
    for path in files:
        status, staged = client.upload("pattern", path.read_bytes(), filename=path.name)
        assert status == 200, staged
        tokens.append(staged["upload"])
    status, setup = client.put("/api/series", {
        "patterns": [{"upload": t, "x": 300.0 + 100 * i, "label": f"T{300 + 100 * i}"}
                     for i, t in enumerate(tokens)],
        "x_label": "T", **settings})
    assert status == 200, setup
    return setup


def _run(client):
    status, run = client.post("/api/series/run", {"plan": SERIES_PLAN})
    assert status == 200, run
    _wait_idle(client)
    state = client.get("/api/run/state")[1]
    assert state["run"]["status"] == "completed", state


def _curves(session, n):
    return [session.series_curves(i) for i in range(n)]


def _saved_and_reopened(tmp_path, ramp_files, state_dir, mode):
    """A series run in one session, then the project opened in another.

    Returns what the first session served beside the second session."""
    root = tmp_path / f"{mode}.rex"
    project = _project(root, ramp_files[0], mode=mode)
    project.set_excluded_regions([REGION])
    project.save()
    session, httpd, client = _session(project, state_dir)
    try:
        _stage(client, ramp_files, direction="both")
        _run(client)
        before = {"setup": client.get("/api/series")[1],
                  "result": client.get("/api/series/result")[1],
                  "curves": _curves(session, 3)}
    finally:
        _stop(session, httpd)
    # the document's region moves after the run: the saved answer was fitted
    # without the old one, and its replay must read the run's, not this
    again = rx.Project.open(root)
    again.set_excluded_regions([(70.0, 71.0)])
    again.save()
    return root, before, _session(rx.Project.open(root), state_dir)


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_a_series_comes_back_with_its_answer_and_its_curves(tmp_path, ramp_files,
                                                            state_dir, mode):
    """Task 2 and task 4: the list, the walk and the answer survive closing
    the project, and every pattern's recomputed curve is the fit's own.  A Le
    Bail or Pawley member's extracted intensities come back from its log."""
    root, before, (session, httpd, client) = _saved_and_reopened(
        tmp_path, ramp_files, state_dir, mode)
    try:
        status, setup = client.get("/api/series")
        assert status == 200, setup
        assert setup["saved_note"] is None
        assert setup["has_result"] and setup["changed_since_run"] is False
        assert setup["settings"] == before["setup"]["settings"]
        # what the window reads to open on Series (WP-2433)
        assert client.get("/api/project")[1]["has_series"] is True
        keep = ("filename", "label", "x", "reader", "reader_options", "n_points",
                "two_theta_range", "has_sigma")
        assert ([{k: m[k] for k in keep if k != "filename"} for m in setup["patterns"]]
                == [{k: m[k] for k in keep if k != "filename"}
                    for m in before["setup"]["patterns"]])

        status, result = client.get("/api/series/result")
        assert status == 200, result
        assert result["result"] == before["result"]["result"]
        assert result["trajectories"] == before["result"]["trajectories"]
        assert result["curves"] == before["result"]["curves"] == [True] * 3
        assert result["first_fit"] is False

        for got, fit in zip(_curves(session, 3), before["curves"], strict=True):
            for name in ("two_theta", "y_obs", "y_calc", "fitted"):
                assert np.array_equal(got.arrays[name], fit.arrays[name]), name
        # the tree each pattern's curves came from is served, read-only
        assert client.get("/api/series/history?index=2")[1]["checkout"] is False
    finally:
        _stop(session, httpd)


def test_the_folder_holds_what_the_ruling_lists(tmp_path, ramp_files, state_dir):
    """The layout of option B, readable without the GUI: ``result.json`` is
    the library's ``SeriesResult`` and nothing in ``project.json`` moved."""
    root = tmp_path / "layout.rex"
    project = _project(root, ramp_files[0])
    doc_before = (root / "project.json").read_text(encoding="utf-8")
    session, httpd, client = _session(project, state_dir)
    try:
        # the same bytes staged twice are one file in the folder
        _stage(client, [*ramp_files, ramp_files[0]], direction="both")
        _run(client)
    finally:
        _stop(session, httpd)
    folder = root / store.SERIES_DIR
    saved = json.loads((folder / store.SERIES_FILE).read_text(encoding="utf-8"))
    assert saved["format_version"] == SERIES_FORMAT_VERSION
    assert [m["label"] for m in saved["members"]] == ["T300", "T400", "T500", "T600"]
    assert saved["members"][3]["data"]["filename"] == saved["members"][0]["data"]["filename"]
    assert sorted(p.name for p in (folder / store.DATA_DIR).iterdir()) == [
        p.name for p in ramp_files]
    answer = folder / store.ANSWER_DIR
    assert sorted(p.name for p in answer.iterdir()) == sorted(
        [store.RUN_FILE, store.RESULT_FILE, store.BACKWARD_FILE, store.HISTORY_DIR])
    logs = sorted(p.name for p in (answer / store.HISTORY_DIR).iterdir())
    assert {"T300.jsonl", "T300.backward.jsonl", "T600.jsonl"} <= set(logs)
    result = SeriesResult.model_validate_json(
        (answer / store.RESULT_FILE).read_text(encoding="utf-8"))
    assert [e.label for e in result.entries] == ["T300", "T400", "T500", "T600"]
    run = json.loads((answer / store.RUN_FILE).read_text(encoding="utf-8"))
    assert run["mode"] == "rietveld" and run["first_fit"] is False
    assert run["plan"]["stages"][0]["name"] == "quick"
    # the project's own document is the settings half and did not move
    assert json.loads((root / "project.json").read_text(encoding="utf-8"))[
        "format_version"] == json.loads(doc_before)["format_version"]


def test_an_older_reader_opens_the_project_and_a_newer_series_is_left_alone(
        tmp_path, ramp_files, state_dir):
    """The crux of the ruling.  ``Project.open`` never reads ``series/``, so
    an older rietx, which knows no such folder, opens the project's own work.
    A build meeting a series of another major version opens the project too,
    says why its series is not shown, and writes nothing over it."""
    root = tmp_path / "older.rex"
    project = _project(root, ramp_files[0])
    session, httpd, client = _session(project, state_dir)
    try:
        assert client.get("/api/project")[1]["has_series"] is False
        _stage(client, ramp_files)
        _run(client)
    finally:
        _stop(session, httpd)

    # the library's own reader: the project and its head, as before the folder
    opened = rx.Project.open(root)
    assert len(opened.doc.patterns) == 1 and opened.refinement.structure.phases

    path = root / store.SERIES_DIR / store.SERIES_FILE
    original = path.read_bytes()
    newer = json.loads(path.read_text(encoding="utf-8"))
    newer["format_version"] = str(int(SERIES_FORMAT_VERSION.split(".")[0]) + 1)
    path.write_text(json.dumps(newer), encoding="utf-8")
    written = path.read_bytes()
    session, httpd, client = _session(rx.Project.open(root), state_dir)
    try:
        setup = client.get("/api/series")[1]
        assert setup["patterns"] == []
        # short sentences of one clause each, and no format number (Yue's
        # ruling of 2026-12-17 on the review page's question 5)
        assert setup["saved_note"] == (
            "The saved series could not be read. A newer version of rietx wrote "
            "it. The rest of the project is open. The series files stay on disk "
            "unchanged.")
        _no_answer(client, setup)
        token = client.upload("pattern", ramp_files[1].read_bytes(),
                              filename=ramp_files[1].name)[1]["upload"]
        status, payload = client.put("/api/series", {"patterns": [{"upload": token}]})
        assert status == 409 and payload["error"]["code"] == "SERIES_FOREIGN"
        assert path.read_bytes() == written
        # and the project's own work is the session's as ever; it still opens on
        # Series, the one place that says why the patterns are not shown
        status, doc = client.get("/api/project")
        assert status == 200 and doc["has_series"] is True
    finally:
        _stop(session, httpd)

    # a list that does not read at all refuses the series the same way
    path.write_text("{", encoding="utf-8")
    session, httpd, client = _session(rx.Project.open(root), state_dir)
    try:
        setup = client.get("/api/series")[1]
        assert setup["patterns"] == []
        assert "Its file series.json is damaged." in setup["saved_note"]
        _no_answer(client, setup)
    finally:
        _stop(session, httpd)

    # an answer that does not read leaves the list, and says so in its words
    path.write_bytes(original)
    (root / store.SERIES_DIR / store.ANSWER_DIR / store.RESULT_FILE).write_text(
        "{", encoding="utf-8")
    session, httpd, client = _session(rx.Project.open(root), state_dir)
    try:
        setup = client.get("/api/series")[1]
        assert setup["patterns"]
        assert setup["saved_note"] == (
            "The last run's answer could not be read. Its file result.json is "
            "damaged. The patterns and the rest of the project are open. The "
            "answer's files stay on disk unchanged.")
        assert setup["has_result"] is False
    finally:
        _stop(session, httpd)


def _no_answer(client, setup):
    """A refused list refuses the series whole: the answer beside it is left
    on disk unread, so the page draws what a project with no series draws,
    never the last run's fit of a list it does not show (screenshot review,
    2026-12-17)."""
    assert setup["has_result"] is False and setup["changed_since_run"] is None
    status, payload = client.get("/api/series/result")
    assert status == 409 and payload["error"]["code"] == "NO_SERIES_RESULT", payload


def test_a_series_saved_before_labels_carries_the_atoms_it_carried(tmp_path, ramp_files,
                                                                    state_dir):
    """A format "1" ``series.json`` and ``run.json`` count atoms by their place (WP-2140).
    Both are read onto labels, and the list is written that way before the project's next
    step, here one that reverses the atoms."""
    root = tmp_path / "counted.rex"
    session, httpd, client = _session(_project(root, ramp_files[0]), state_dir)
    carry, held = ["phases.0.atoms.B.biso", "phases.*.scale"], ["phases.0.atoms.La.biso"]
    try:
        _stage(client, ramp_files, carry=carry, held=held)
        _run(client)
    finally:
        _stop(session, httpd)

    setup_file = root / store.SERIES_DIR / store.SERIES_FILE
    for path in (setup_file, root / store.SERIES_DIR / store.ANSWER_DIR / store.RUN_FILE):
        doc = json.loads(path.read_text(encoding="utf-8"))
        assert (doc["format_version"], doc["carry"], doc["held"]) == ("2", carry, held)
        doc.update(format_version="1", held=["phases.0.atoms.0.biso"],
                   carry=["phases.0.atoms.1.biso", "phases.*.scale"])
        path.write_text(json.dumps(doc), encoding="utf-8")
    counted = setup_file.read_bytes()

    def as_opened(changed: bool) -> None:
        session, httpd, client = _session(rx.Project.open(root), state_dir)
        try:
            setup = client.get("/api/series")[1]
            assert setup["saved_note"] is None and setup["has_result"]
            assert (setup["settings"]["carry"], setup["settings"]["held"]) == (carry, held)
            assert setup["changed_since_run"] is False
            if not changed:
                assert setup_file.read_bytes() == counted        # opening writes nothing
                structure = client.get("/api/structure")[1]["structure"]
                structure["phases"][0]["atoms"].reverse()
                status, out = client.patch("/api/structure", {"structure": structure})
                assert status == 200, out
        finally:
            _stop(session, httpd)

    as_opened(False)
    assert json.loads(setup_file.read_text(encoding="utf-8"))["carry"] == carry
    as_opened(True)


def test_a_changed_file_keeps_the_project_open_and_says_so(tmp_path, ramp_files,
                                                          state_dir):
    """A member whose bytes changed under the project is refused by its
    sha256, as ``Project.open`` refuses the project's own pattern, and the
    project opens without the series."""
    root = tmp_path / "changed.rex"
    session, httpd, client = _session(_project(root, ramp_files[0]), state_dir)
    try:
        _stage(client, ramp_files)
    finally:
        _stop(session, httpd)
    victim = next((root / store.SERIES_DIR / store.DATA_DIR).iterdir())
    victim.write_bytes(victim.read_bytes() + b"\n")
    session = GuiSession(rx.Project.open(root), state_dir=state_dir)
    try:
        setup = session.series()
        assert setup["patterns"] == []
        assert f"Its pattern file {victim.name} has changed since the save." in setup["saved_note"]
    finally:
        session.close()


def test_a_rerun_replaces_the_answer_and_an_edit_reads_as_changed(
        tmp_path, ramp_files, state_dir):
    """A rerun into the saved series needs a fresh history folder (the library
    refuses one holding a log), so the answer is replaced whole; and "changed
    since this run" compares the staged list with the run's across a reopen."""
    root = tmp_path / "rerun.rex"
    session, httpd, client = _session(_project(root, ramp_files[0]), state_dir)
    try:
        _stage(client, ramp_files[:2])
        _run(client)
        _stage(client, ramp_files)
        assert client.get("/api/series")[1]["changed_since_run"] is True
        _run(client)
        assert client.get("/api/series")[1]["changed_since_run"] is False
    finally:
        _stop(session, httpd)
    answer = root / store.SERIES_DIR / store.ANSWER_DIR
    assert len(SeriesResult.model_validate_json(
        (answer / store.RESULT_FILE).read_text(encoding="utf-8")).entries) == 3
    assert not (root / store.SERIES_DIR / "answer.new").exists()

    session = GuiSession(rx.Project.open(root), state_dir=state_dir)
    try:
        assert session.series()["changed_since_run"] is False
        setup = session.series()
        body = {"patterns": [{**{k: m[k] for k in ("upload", "label")},
                              "x": m["x"] + 1} for m in setup["patterns"]]}
        assert session.series_put(body)["changed_since_run"] is True
    finally:
        session.close()


def test_a_crash_mid_swap_leaves_the_previous_answer(tmp_path, ramp_files, state_dir):
    """The swap moves ``answer`` aside before moving the new one in; a crash
    between the two leaves ``answer.old``, which the next read puts back."""
    root = tmp_path / "crash.rex"
    session, httpd, client = _session(_project(root, ramp_files[0]), state_dir)
    try:
        _stage(client, ramp_files)
        _run(client)
    finally:
        _stop(session, httpd)
    folder = root / store.SERIES_DIR
    shutil.move(folder / store.ANSWER_DIR, folder / "answer.old")
    (folder / "answer.new" / store.HISTORY_DIR).mkdir(parents=True)
    run, result, _ = store.read_answer(root)
    assert len(result.entries) == 3 and len(run.members) == 3
    assert (folder / store.ANSWER_DIR / store.RUN_FILE).is_file()


def test_the_map_recomputes_a_saved_series_and_counts_what_is_left(
        tmp_path, ramp_files, state_dir, monkeypatch):
    """Task 3: a saved series holds no curves, so the Map replays its fits
    for one answer's budget and counts the rest as pending; asked again, it
    finishes, and the difference it draws is the run's own."""
    import rietx.gui.series as series_mod

    root, before, (session, httpd, client) = _saved_and_reopened(
        tmp_path, ramp_files, state_dir, "rietveld")
    try:
        monkeypatch.setattr(series_mod, "MAP_REPLAY_SECONDS", 0.0)
        first = session.series_map()
        # the first row replays before the budget is looked at, the rest wait
        assert first.header["pending"] == 2
        assert first.header["fitted"] == [True, False, False]
        monkeypatch.setattr(series_mod, "MAP_REPLAY_SECONDS", 60.0)
        done = session.series_map()
        assert done.header["pending"] == 0
        assert done.header["fitted"] == [True, True, True]
    finally:
        _stop(session, httpd)


@pytest.mark.parametrize("labels", [["a/b"], ["12:30"], ["x" * 201],
                                    ["a", "a.cold"], ["T300", "t300"]])
def test_a_label_that_cannot_name_its_own_log_is_refused(tmp_path, ramp_files,
                                                         state_dir, labels):
    """A label names its pattern's history log in the saved series, so it is
    refused where it is no file name on every system, where it would be
    another pattern's rung or walk log, and where it differs from another
    only in case, which a case-insensitive volume holds as one file."""
    session = GuiSession(_project(tmp_path / "label.rex", ramp_files[0]),
                         state_dir=state_dir)
    try:
        token = session.uploads.stage("pattern", ramp_files[1].name,
                                      ramp_files[1].read_bytes()).token
        with pytest.raises(GuiError) as refused:
            session.series_put({"patterns": [{"upload": token, "label": label}
                                             for label in labels]})
        assert refused.value.where == [f"patterns.{len(labels) - 1}.label"]
    finally:
        session.close()


def test_a_name_clash_is_numbered_and_each_file_is_kept_byte_for_byte(tmp_path):
    """One copy per distinct sha256, a clash numbered before the suffix."""
    root = tmp_path / "p.rex"
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "x.xye").write_bytes(b"1 2 3\n")
    (b / "x.xye").write_bytes(b"4 5 6\n")
    import hashlib

    sha = [hashlib.sha256(p.read_bytes()).hexdigest()
           for p in (a / "x.xye", b / "x.xye")]
    names = store.store_files(root, [(a / "x.xye", "x.xye", sha[0]),
                                     (b / "x.xye", "x.xye", sha[1])])
    assert names == ["data/x.xye", "data/x_1.xye"]
    assert (store.series_dir(root) / names[1]).read_bytes() == b"4 5 6\n"
    assert not list(Path(store.series_dir(root) / "data").glob(".*"))
