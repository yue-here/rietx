"""WP-1401 — discovering and reading run directories.

Almost every case here is a fixture directory rather than a fit: the reader's
job is to survive whatever is on disk, and what is on disk is cheaper to write
than to earn. The exception is the last test, which runs a real refinement
through :class:`~rietx.viz.live.LiveSession` so the reader is exercised against
a format a writer really produces rather than one this file invented.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import socket
import threading
from pathlib import Path

import pytest

from rietx import runs
from rietx._about import LIVE_DIR_NAME, PROJECT_SUFFIX, RUNS_DIR_NAME, STATE_DIR_NAME

try:
    import fcntl
except ImportError:                     # pragma: no cover - Windows
    fcntl = None                        # type: ignore[assignment]

#: The liveness cases whose assertion is about the **lock**, and so are the
#: platform's to skip rather than this module's to lose.  ``liveness_of``
#: answers by the first rung that fires, and without ``flock`` ``_probe_lock``
#: returns ``"unavailable"`` for every run -- a documented third answer, not a
#: failure -- so the two lock rungs never fire and their evidence strings are
#: unreachable.  The **pid** rung below them is not on this list: it is the
#: only rung Windows has, and since WP-1439 it answers there.
posix_liveness = pytest.mark.skipif(
    fcntl is None, reason="liveness_of's lock rungs need flock")


def _write_run(directory: Path, *, events: str = "", status: dict | None = None,
               meta: dict | None = None, lock: bool = False) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    # the recorder writes JSONL with a pinned newline, and a fixture
    # standing in for it writes the same bytes (WP-1439)
    (directory / runs.EVENTS_FILE).write_text(events, encoding="utf-8",
                                              newline="\n")
    if status is not None:
        (directory / runs.STATUS_FILE).write_text(json.dumps(status),
                                                  encoding="utf-8")
    if meta is not None:
        (directory / runs.META_FILE).write_text(json.dumps(meta),
                                                encoding="utf-8")
    if lock:
        (directory / runs.LOCK_FILE).write_text("", encoding="utf-8")
    return directory


def _event_line(kind: str, t: float = 1.0, **data) -> str:
    return json.dumps({"record": "event", "v": "2", "t": t, "kind": kind,
                       "data": data}) + "\n"


# ----------------------------------------------------------------------
# discovery
# ----------------------------------------------------------------------
def test_empty_directory_holds_no_runs(tmp_path):
    assert runs.discover(tmp_path) == []


def test_a_directory_with_a_log_is_a_legacy_run(tmp_path):
    """Every run directory in the tree today has no meta.json, and must stay
    visible forever rather than being read as malformed."""
    _write_run(tmp_path / "live", events=_event_line("fit_start"))
    (found,) = runs.discover(tmp_path)
    assert found.legacy is True
    assert found.meta is None
    assert found.label == "live"
    assert found.created > 0        # synthesized from the log's mtime


def test_meta_supplies_label_and_created(tmp_path):
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               meta={"label": "the overnight ramp", "created": 1234.0})
    (found,) = runs.discover(tmp_path)
    assert found.legacy is False
    assert found.label == "the overnight ramp"
    assert found.created == 1234.0


def test_a_project_is_descended_only_to_its_live_dir(tmp_path):
    """A .rex project is history and exports besides its log, and walking the
    rest is work that can find nothing."""
    project = tmp_path / "sample.rex"
    _write_run(project / "live", events=_event_line("fit_start"))
    (project / "exports").mkdir()
    (project / "exports" / "deep").mkdir()
    (project / "project.json").write_text("{}", encoding="utf-8")

    (found,) = runs.discover(tmp_path)
    assert found.path == project / "live"
    # "live" names every project's log and so names none of them
    assert found.label == "sample.rex"


def test_a_run_directory_is_not_descended(tmp_path):
    """One run is one directory; anything below it belongs to that run."""
    outer = _write_run(tmp_path / "r", events=_event_line("fit_start"))
    _write_run(outer / "nested", events=_event_line("fit_start"))
    assert [r.path for r in runs.discover(tmp_path)] == [outer]


def test_root_that_is_itself_a_run(tmp_path):
    """`rietx watch ./live-dir` must keep working: a directory argument that
    *is* a run resolves to that one run."""
    _write_run(tmp_path, events=_event_line("fit_start"))
    (found,) = runs.discover(tmp_path)
    assert found.path == tmp_path


def test_depth_cap_bounds_the_walk(tmp_path):
    deep = tmp_path / "a" / "b" / "c" / "d" / "run"
    _write_run(deep, events=_event_line("fit_start"))
    assert runs.discover(tmp_path, max_depth=2) == []
    assert len(runs.discover(tmp_path, max_depth=8)) == 1


def test_count_cap_bounds_the_walk(tmp_path):
    for i in range(6):
        _write_run(tmp_path / f"r{i}", events=_event_line("fit_start"))
    assert len(runs.discover(tmp_path, max_runs=3)) == 3


def _ran(directory: Path, began: float, ended: float) -> Path:
    """A finished recorded run, its log last written at ``ended``."""
    _write_run(directory, events=_event_line("fit_start"),
               meta={"record": "run", "label": directory.name, "created": began})
    os.utime(directory / runs.EVENTS_FILE, (ended, ended))
    return directory


@pytest.mark.parametrize("where", [".", f"{STATE_DIR_NAME}/{RUNS_DIR_NAME}",
                                   f"s{PROJECT_SUFFIX}/{LIVE_DIR_NAME}"])
def test_the_count_cap_keeps_the_newest_runs(tmp_path, where):
    """The walk stopped at the cap, so what it dropped was what it met last:
    the newest, in a folder of runs named by their date."""
    for i in range(6):
        _ran(tmp_path / where / f"r{i}", 100.0 + i, 100.5 + i)
    cache: dict = {}
    found = runs.discover(tmp_path, max_runs=3, cache=cache)
    assert [r.label for r in found] == ["r5", "r4", "r3"]
    # a run left out is not read, on this poll or the next
    assert {p.name for p in cache} == {"r3", "r4", "r5"}


def test_the_count_cap_keeps_a_long_fit_still_writing(tmp_path):
    """Begun before every other run here, and the one a person is watching."""
    _ran(tmp_path / "a-long-fit", 1.0, 900.0)
    for i in range(6):
        _ran(tmp_path / f"r{i}", 100.0 + i, 100.5 + i)
    found = runs.discover(tmp_path, max_runs=3)
    assert [r.label for r in found] == ["r5", "r4", "a-long-fit"]


@pytest.mark.parametrize("sidecar", ['{"sample": "LaB6"}', "[1, 2]", "torn {"])
def test_a_meta_json_that_is_not_a_recorders_hides_no_run(tmp_path, sidecar):
    """The name is a common one. A folder holding its own was listed as a run,
    and the runs inside it were not listed at all."""
    for folder in (tmp_path, tmp_path / "sample"):
        folder.mkdir(exist_ok=True)
        (folder / runs.META_FILE).write_text(sidecar, encoding="utf-8")
        _ran(folder / STATE_DIR_NAME / RUNS_DIR_NAME / f"in-{folder.name}", 1.0, 2.0)
    assert ({r.label for r in runs.discover(tmp_path)}
            == {f"in-{tmp_path.name}", "in-sample"})
    assert runs.read_run(tmp_path) is None


def test_a_run_that_has_only_its_meta_json_yet_is_listed(tmp_path):
    """The recorder writes ``meta.json`` first."""
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / runs.META_FILE).write_text(
        json.dumps({"record": "run", "label": "just begun"}), encoding="utf-8")
    assert [r.label for r in runs.discover(tmp_path)] == ["just begun"]


def test_a_live_folder_that_is_a_run_still_lists_the_runs_inside_it(tmp_path, monkeypatch):
    """An indexing run logs into a project's ``live/`` itself, and fits record
    inside it. The folder, or the project, listed that one log alone."""
    project = tmp_path / f"s{PROJECT_SUFFIX}"
    live = project / LIVE_DIR_NAME
    _write_run(live, events=_event_line("fit_start"))
    os.utime(live / runs.EVENTS_FILE, (2.0, 2.0))
    _ran(live / "20260101-120000-1", 10.0, 20.0)
    both = [live / "20260101-120000-1", live]
    for root in (live, project, tmp_path):
        assert [r.path for r in runs.discover(root)] == both, root
    monkeypatch.chdir(project)
    assert len(runs.discover(".")) == 2


def test_pruned_directories_are_never_walked(tmp_path):
    for name in (".git", "node_modules", "__pycache__", ".venv"):
        _write_run(tmp_path / name / "live", events=_event_line("fit_start"))
    assert runs.discover(tmp_path) == []


def test_a_symlink_loop_terminates(tmp_path):
    real = tmp_path / "a"
    _write_run(real / "run", events=_event_line("fit_start"))
    (real / "loop").symlink_to(tmp_path, target_is_directory=True)

    found = runs.discover(tmp_path)          # must return, not spin
    assert [r.path for r in found] == [real / "run"]


def test_runs_come_back_newest_first(tmp_path):
    _write_run(tmp_path / "old", events=_event_line("fit_start"),
               meta={"created": 10.0})
    _write_run(tmp_path / "new", events=_event_line("fit_start"),
               meta={"created": 99.0})
    assert [r.label for r in runs.discover(tmp_path)] == ["new", "old"]


def test_run_ids_are_stable_and_distinct(tmp_path):
    _write_run(tmp_path / "a", events=_event_line("fit_start"))
    _write_run(tmp_path / "b", events=_event_line("fit_start"))
    first = {r.label: r.run_id for r in runs.discover(tmp_path)}
    second = {r.label: r.run_id for r in runs.discover(tmp_path)}
    assert first == second
    assert len(set(first.values())) == 2
    # an id never has to be turned back into a path
    assert all(c in "0123456789abcdef" for c in first["a"])


def test_discover_opens_exactly_two_files_per_run(tmp_path, monkeypatch):
    """A web page polls this. The event log is stat'd and never opened here;
    tail_events opens it, on demand, from an offset."""
    for i in range(3):
        _write_run(tmp_path / f"r{i}", events=_event_line("fit_start"),
                   status={"stage": "cell"})

    opened: list[str] = []
    real_open = io.open

    def counting_open(file, *args, **kwargs):
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", counting_open)
    monkeypatch.setattr("builtins.open", counting_open)
    found = runs.discover(tmp_path)

    assert len(found) == 3
    assert len(opened) == 6, opened
    assert all(Path(p).name in (runs.META_FILE, runs.STATUS_FILE)
               for p in opened), opened


def test_a_cached_walk_opens_two_files_per_changed_run(tmp_path, monkeypatch):
    """The budget above, once a viewer is polling (WP-1427).

    A walk re-reads what it read a second ago, so the cache turns an unchanged
    run into the stats it was going to do anyway. The budget it replaces the
    old one with is per *changed* run, and a run nothing touched is zero files.
    """
    for i in range(3):
        _write_run(tmp_path / f"r{i}", events=_event_line("fit_start"),
                   status={"stage": "cell"})

    opened: list[str] = []
    real_open = io.open

    def counting_open(file, *args, **kwargs):
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    cache: dict = {}
    runs.discover(tmp_path, cache=cache)              # warm, uncounted

    monkeypatch.setattr(io, "open", counting_open)
    monkeypatch.setattr("builtins.open", counting_open)
    again = runs.discover(tmp_path, cache=cache)
    assert len(again) == 3
    assert opened == [], opened

    # one run writes its status, as a live fit does every cadence
    (tmp_path / "r1" / runs.STATUS_FILE).write_text(
        json.dumps({"stage": "biso", "rwp": 0.2}), encoding="utf-8")
    opened.clear()
    moved = runs.discover(tmp_path, cache=cache)
    assert len(opened) == 2, opened
    assert {Path(p).parent.name for p in opened} == {"r1"}
    assert next(r.status.stage for r in moved if r.path.name == "r1") == "biso"


def test_the_cache_notices_every_file_a_row_is_built_from(tmp_path):
    """A cached row cannot outlive a write to anything it reflects.

    Three files and two flags go into a row, so all five are in the key. The
    snapshot flag is the one a reader would miss: a run gains its picture at
    its first stage boundary, and a row that still said ``has_snapshot: false``
    would leave the page drawing nothing for as long as the fit ran.
    """
    d = _write_run(tmp_path / "r", events=_event_line("fit_start"),
                   status={"stage": "cell"})
    cache: dict = {}
    (before,) = runs.discover(tmp_path, cache=cache)
    assert before.has_snapshot is False

    (d / runs.SNAPSHOT_FILE).write_text("{}", encoding="utf-8")
    (after,) = runs.discover(tmp_path, cache=cache)
    assert after.has_snapshot is True

    # and the log growing is a row change too: `size_bytes` is off its stat
    with open(d / runs.EVENTS_FILE, "a", encoding="utf-8",
              newline="\n") as fh:
        fh.write(_event_line("fit_end"))
    (grown,) = runs.discover(tmp_path, cache=cache)
    assert grown.size_bytes > after.size_bytes


def test_the_cache_is_pruned_to_what_the_walk_found(tmp_path):
    """A viewer polls a directory where runs come and go, for days."""
    for name in ("a", "b"):
        _write_run(tmp_path / name, events=_event_line("fit_start"))
    cache: dict = {}
    runs.discover(tmp_path, cache=cache)
    assert len(cache) == 2

    shutil.rmtree(tmp_path / "b")
    runs.discover(tmp_path, cache=cache)
    assert {p.name for p in cache} == {"a"}


def test_a_walk_with_no_cache_is_what_it_always_was(tmp_path):
    """The default is no cache, and the answer is the same either way."""
    for i in range(3):
        _write_run(tmp_path / f"r{i}", events=_event_line("fit_start"),
                   status={"stage": "cell"})
    plain = runs.discover(tmp_path)
    cached = runs.discover(tmp_path, cache={})
    assert [r.as_dict() for r in plain] == [r.as_dict() for r in cached]


def test_a_broken_sidecar_costs_progress_not_the_run(tmp_path):
    """A truncated status.json is what a crash leaves behind; losing the whole
    run from the list is the worse answer."""
    directory = _write_run(tmp_path / "r", events=_event_line("fit_start"))
    (directory / runs.STATUS_FILE).write_text('{"stage": "cel',
                                              encoding="utf-8")
    (found,) = runs.discover(tmp_path)
    assert found.status is None


def test_a_status_from_a_newer_writer_is_not_refused(tmp_path):
    """A run directory outlives the version that wrote it, so an unknown key
    must not cost the file (the EventRecord.data rule, one layer out)."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"stage": "cell", "rwp": 0.1, "some_future_field": 42})
    (found,) = runs.discover(tmp_path)
    assert found.status is not None
    assert found.status.stage == "cell"


# ----------------------------------------------------------------------
# liveness
# ----------------------------------------------------------------------
def _one(tmp_path) -> runs.Run:
    return runs.discover(tmp_path)[0]


@posix_liveness
def test_a_held_lock_reads_running(tmp_path):
    directory = _write_run(tmp_path / "r", events=_event_line("fit_start"),
                           status={"state": "running", "pid": 1}, lock=True)
    handle = open(directory / runs.LOCK_FILE, "r+b")   # the lock, not the text
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert runs.liveness_of(_one(tmp_path)).state == "running"
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


@posix_liveness
def test_a_released_lock_under_a_running_status_reads_abandoned(tmp_path):
    """A third answer, not a rounding of the other two."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"state": "running", "pid": 1}, lock=True)
    live = runs.liveness_of(_one(tmp_path))
    assert live.state == "abandoned"
    assert "lock is free" in live.evidence


def test_a_terminal_state_outranks_the_lock(tmp_path):
    """The writer's own last word beats every inference below it."""
    _write_run(tmp_path / "r", events=_event_line("fit_end"),
               status={"state": "done", "pid": 1}, lock=True)
    assert runs.liveness_of(_one(tmp_path)).state == "done"


@pytest.mark.parametrize("state", ["done", "failed", "cancelled"])
def test_every_terminal_state_survives_the_round_trip(tmp_path, state):
    _write_run(tmp_path / "r", events="", status={"state": state})
    assert runs.liveness_of(_one(tmp_path)).state == state


def test_a_foreign_host_reads_unknown(tmp_path):
    """A pid on another machine names one of our own processes."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"state": "running", "pid": 1, "host": "some-other-box"})
    live = runs.liveness_of(_one(tmp_path))
    assert live.state == "unknown"
    assert "another host" in live.evidence


def test_our_own_host_is_not_foreign(tmp_path):
    # this process, because our own pid is alive on every platform (pid 1 is
    # init on POSIX and nothing at all on Windows, which is the whole reason
    # this used to need a skip) -- and `running` rather than `!= "unknown"`,
    # since a rung answering `abandoned` about a process that is running this
    # assertion passes the weaker test (WP-1439)
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"state": "running", "pid": os.getpid(),
                       "host": socket.gethostname()})
    live = runs.liveness_of(_one(tmp_path))
    assert live.state == "running"
    assert str(os.getpid()) in live.evidence


def test_a_status_with_no_state_reads_unknown_not_running(tmp_path):
    """Today's LiveSession status.json carries no state at all. A defaulted
    "running" would be an answer about a process that may have died months
    ago (WP-1076)."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"stage": "cell", "rwp": 0.1, "gof": 1.2})
    run = _one(tmp_path)
    assert run.status is not None
    assert run.status.state is None
    assert runs.liveness_of(run).state == "unknown"


def test_a_missing_lock_file_is_not_a_free_lock(tmp_path):
    """No lock file means no writer ever made the claim; a free lock file means
    a writer made it and is gone."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"state": "running", "pid": 999_999})
    live = runs.liveness_of(_one(tmp_path))
    assert live.state == "abandoned"
    assert "999999" in live.evidence       # the pid fallback, not the lock


@posix_liveness
def test_the_heartbeat_is_reported_and_never_decides(tmp_path):
    """An alive process is evidence; a clock is not."""
    directory = _write_run(tmp_path / "r", events=_event_line("fit_start"),
                           status={"state": "running", "pid": 1,
                                   "heartbeat": 0.0}, lock=True)
    handle = open(directory / runs.LOCK_FILE, "r+b")   # the lock, not the text
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        live = runs.liveness_of(_one(tmp_path), now=1_000_000.0)
        assert live.state == "running"          # despite an ancient heartbeat
        assert live.heartbeat_age == 1_000_000.0
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def test_a_legacy_run_reads_unknown_and_says_so(tmp_path):
    _write_run(tmp_path / "r", events=_event_line("fit_start"))
    live = runs.liveness_of(_one(tmp_path))
    assert live.state == "unknown"
    assert "legacy" in live.evidence


@posix_liveness
def test_two_readers_do_not_see_each_other(tmp_path):
    """The probe is shared, so one reader is never the other's live writer.

    An exclusive probe is itself a held lock while it runs: two ``rietx watch``
    tabs, or two threads of one server answering ``/api/runs``, would each
    report the other as a process still writing the fit.
    """
    directory = _write_run(tmp_path / "r", events=_event_line("fit_start"),
                           status={"state": "running", "pid": 1}, lock=True)
    path = directory / runs.LOCK_FILE
    seen = []
    ready, go = threading.Event(), threading.Event()

    def other_reader():
        handle = open(path, "rb")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
            ready.set()
            go.wait(5)
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    thread = threading.Thread(target=other_reader)
    thread.start()
    try:
        assert ready.wait(5)
        seen.append(runs._probe_lock(path))
    finally:
        go.set()
        thread.join(5)
    assert seen == ["free"]                     # not "held": that is a reader


@posix_liveness
def test_a_lock_file_this_user_cannot_write_is_still_probed(tmp_path):
    """flock needs an open descriptor, not a writable one. Asking for write
    access loses the answer on a run owned by somebody else."""
    directory = _write_run(tmp_path / "r", events=_event_line("fit_start"),
                           status={"state": "running", "pid": 1}, lock=True)
    path = directory / runs.LOCK_FILE
    path.chmod(0o444)
    handle = open(path, "rb")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert runs.liveness_of(_one(tmp_path)).state == "running"
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
        path.chmod(0o644)


def test_a_state_from_a_newer_writer_costs_the_state_and_not_the_row(tmp_path):
    """``state`` is an open vocabulary. A closed ``Literal`` would fail the
    whole file, so the row would lose the stage and the Rwp it can read."""
    _write_run(tmp_path / "r", events=_event_line("fit_start"),
               status={"stage": "cell", "rwp": 0.1, "state": "paused",
                       "pid": 999_999})
    run = _one(tmp_path)
    assert run.status is not None and run.status.stage == "cell"
    assert run.status.state == "paused"
    # not in RUN_STATES, so it makes no claim; the pid is what answers
    assert "paused" not in runs.RUN_STATES
    assert runs.liveness_of(run).state == "abandoned"


def test_the_pid_rung_answers_about_this_very_process():
    """The contract, on whatever platform is running this (WP-1439).

    It is the assertion that catches a probe answering a *different* question.
    ``os.kill(pid, 0)`` is not a liveness probe on Windows -- ``0`` is
    ``signal.CTRL_C_EVENT`` there, and a live process that is not a console
    process group fails it ``ERROR_INVALID_PARAMETER`` -- so reading that
    winerror as "gone" makes this very process read gone. Asserting
    ``!= "unknown"`` one rung up cannot see that; asserting ``True`` here can.
    """
    assert runs._pid_alive(os.getpid()) is True


@pytest.mark.skipif(os.name != "nt", reason="the OpenProcess probe")
def test_the_windows_probe_separates_a_live_pid_from_a_gone_one():
    """Both ends of the rung Windows has instead of ``kill``."""
    assert runs._pid_alive_windows(os.getpid()) is True
    assert runs._pid_alive_windows(999_999) is False


@pytest.mark.skipif(os.name == "nt", reason="Windows does not go through kill")
def test_an_unreadable_pid_error_still_declines_to_guess(monkeypatch):
    """Everything else stays ``None``: a wrong guess here is a confident
    wrong singleton about somebody's running fit."""
    def _something_else(pid, sig):
        raise OSError(5, "I/O error")

    monkeypatch.setattr(runs.os, "kill", _something_else)
    assert runs._pid_alive(999_999) is None


# ----------------------------------------------------------------------
# tailing
# ----------------------------------------------------------------------
def test_tail_reads_from_an_offset(tmp_path):
    log = tmp_path / runs.EVENTS_FILE
    log.write_text(_event_line("fit_start") + _event_line("stage_start"),
                   encoding="utf-8")

    first = runs.tail_events(log)
    assert [e["kind"] for e in first.events] == ["fit_start", "stage_start"]
    assert first.offset == log.stat().st_size

    # nothing new
    second = runs.tail_events(log, first.offset, inode=first.inode)
    assert second.events == [] and second.offset == first.offset

    with open(log, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(_event_line("fit_end"))
    third = runs.tail_events(log, second.offset, inode=second.inode)
    assert [e["kind"] for e in third.events] == ["fit_end"]


def test_a_torn_last_line_is_carried_forward_unparsed(tmp_path):
    """A writer flushes per event, but a flush is not an atomic write."""
    log = tmp_path / runs.EVENTS_FILE
    whole = _event_line("fit_start")
    log.write_text(whole + '{"record":"event","kind":"sta', encoding="utf-8",
                   newline="\n")

    tail = runs.tail_events(log)
    assert [e["kind"] for e in tail.events] == ["fit_start"]
    assert tail.offset == len(whole)         # stops before the fragment
    assert tail.bad_lines == 0               # a fragment is not a bad line

    # completing the line delivers it whole, exactly once
    log.write_text(whole + _event_line("stage_start"), encoding="utf-8",
                   newline="\n")
    rest = runs.tail_events(log, tail.offset, inode=tail.inode)
    assert [e["kind"] for e in rest.events] == ["stage_start"]


def test_a_bad_line_is_counted_not_raised(tmp_path):
    """One corrupt line must not cost a viewer the other ten thousand."""
    log = tmp_path / runs.EVENTS_FILE
    log.write_text(_event_line("fit_start") + "}not json{\n"
                   + _event_line("fit_end"), encoding="utf-8")
    tail = runs.tail_events(log)
    assert [e["kind"] for e in tail.events] == ["fit_start", "fit_end"]
    assert tail.bad_lines == 1


def test_truncation_resets_the_cursor(tmp_path):
    """LiveSession truncates the log on construction, so a viewer watching a
    directory across two runs sees exactly this."""
    log = tmp_path / runs.EVENTS_FILE
    log.write_text(_event_line("fit_start") * 5, encoding="utf-8")
    first = runs.tail_events(log)

    log.write_text(_event_line("stage_start"), encoding="utf-8")   # new run
    second = runs.tail_events(log, first.offset, inode=first.inode)
    assert second.reset is True
    assert [e["kind"] for e in second.events] == ["stage_start"]


def test_a_replaced_log_resets_the_cursor(tmp_path):
    """Same size, different inode: an offset that still fits is still wrong."""
    log = tmp_path / runs.EVENTS_FILE
    log.write_text(_event_line("fit_start", t=1.0), encoding="utf-8")
    first = runs.tail_events(log)

    replacement = tmp_path / "other"
    replacement.write_text(_event_line("fit_start", t=1.0) * 2,
                           encoding="utf-8")
    replacement.replace(log)

    second = runs.tail_events(log, first.offset, inode=first.inode)
    assert second.reset is True
    assert len(second.events) == 2


def test_a_capped_tail_keeps_the_newest_and_counts_what_it_dropped(tmp_path):
    """``max_events`` is a tailing viewer's cap, and it is honest about it.

    The pane it exists for holds a fixed number of lines, so every event before
    those is work with no reader. Dropping them *before* the JSON parse is
    where the saving is (WP-1427).
    """
    log = tmp_path / "events.jsonl"
    log.write_text("".join(
        json.dumps({"record": "event", "v": "2", "t": float(i),
                    "kind": "eval", "data": {"i": i}}) + "\n"
        for i in range(500)), encoding="utf-8")

    whole = runs.tail_events(log)
    capped = runs.tail_events(log, max_events=10)

    assert len(whole.events) == 500 and whole.skipped == 0
    assert len(capped.events) == 10
    assert capped.skipped == 490
    assert [e["data"]["i"] for e in capped.events] == list(range(490, 500))
    # the offset walks over everything read, or the next poll re-reads the
    # events this one deliberately dropped, forever
    assert capped.offset == whole.offset


def test_an_uncapped_tail_is_what_it_always_was(tmp_path):
    """The default is no cap. A library function that dropped events unasked
    would be deciding what somebody else's log says."""
    log = tmp_path / "events.jsonl"
    log.write_text("".join(
        json.dumps({"record": "event", "v": "2", "t": float(i),
                    "kind": "eval", "data": {}}) + "\n"
        for i in range(50)), encoding="utf-8")
    tail = runs.tail_events(log)
    assert len(tail.events) == 50
    assert tail.skipped == 0


def test_a_cap_larger_than_the_log_drops_nothing(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps({"record": "event", "v": "2", "t": 1.0,
                               "kind": "fit_start", "data": {}}) + "\n",
                   encoding="utf-8")
    tail = runs.tail_events(log, max_events=2000)
    assert len(tail.events) == 1
    assert tail.skipped == 0


def test_a_cold_open_starts_at_the_end_of_a_long_log(tmp_path):
    """``from_end`` is what a log viewer does, and what this one did not.

    Measured before it (WP-1438): on a 7.35 MB log the page painted its first
    line at 0.64 s showing events 42 s old and reached the tail at 1.99 s,
    because it walked forward one 4 MiB chunk a poll. A log grows 1.8-4.5 MB a
    minute of series fitting, so an hour-long job is 27 to 67 polls of that.

    Three properties, and the second is the one a seek can get wrong: the
    events are whole, the offset is the end of the file so the next poll is an
    ordinary one, and ``start`` says the read began past the beginning.
    """
    log = tmp_path / "events.jsonl"
    log.write_text("".join(
        json.dumps({"record": "event", "v": "2", "t": float(i),
                    "kind": "eval", "data": {"i": i}}) + "\n"
        for i in range(5000)), encoding="utf-8")

    whole = runs.tail_events(log)
    cold = runs.tail_events(log, max_bytes=4096, from_end=True, max_events=10)

    assert [e["data"]["i"] for e in cold.events] == list(range(4990, 5000))
    assert cold.offset == whole.offset == log.stat().st_size
    # the whole file bar the window it read, and not — as a first draft of this
    # had it — the length of the partial line the seek landed in
    assert cold.skipped_bytes > log.stat().st_size - 4096 - 200
    assert cold.skipped_bytes < log.stat().st_size
    # the seek lands mid-line and that line is dropped, never half-parsed
    assert cold.bad_lines == 0

    # ...and the poll after it is an ordinary one that sees only what arrived
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"record": "event", "v": "2", "t": 9.0,
                             "kind": "fit_end", "data": {}}) + "\n")
    after = runs.tail_events(log, cold.offset)
    assert [e["kind"] for e in after.events] == ["fit_end"]
    # an ordinary poll of a long log skipped nothing, however far in it began
    assert after.skipped_bytes == 0


def test_a_cold_open_of_a_short_log_reads_all_of_it(tmp_path):
    """Nothing is skipped when there is nothing above: a log inside the window
    is read whole, and ``start`` stays 0, which is how the page knows not to
    say there is more."""
    log = tmp_path / "events.jsonl"
    log.write_text("".join(
        json.dumps({"record": "event", "v": "2", "t": float(i),
                    "kind": "eval", "data": {"i": i}}) + "\n"
        for i in range(3)), encoding="utf-8")
    cold = runs.tail_events(log, from_end=True)
    assert [e["data"]["i"] for e in cold.events] == [0, 1, 2]
    assert cold.skipped_bytes == 0


def test_an_ordinary_tail_never_seeks(tmp_path):
    """The default is unchanged, and it has to be: `offset=0` on a run being
    read from its start is a legitimate request, and a reader of a *finished*
    run wants the whole log."""
    log = tmp_path / "events.jsonl"
    log.write_text("".join(
        json.dumps({"record": "event", "v": "2", "t": float(i),
                    "kind": "eval", "data": {"i": i}}) + "\n"
        for i in range(400)), encoding="utf-8")
    tail = runs.tail_events(log, max_bytes=4096)
    assert tail.events[0]["data"]["i"] == 0
    assert tail.skipped_bytes == 0


def test_tailing_a_missing_log_is_empty_not_an_error(tmp_path):
    tail = runs.tail_events(tmp_path / "nope.jsonl", 0)
    assert tail.events == [] and tail.reset is False


def test_an_empty_log_yields_nothing(tmp_path):
    log = tmp_path / runs.EVENTS_FILE
    log.write_text("", encoding="utf-8")
    tail = runs.tail_events(log)
    assert tail.events == [] and tail.offset == 0


# ----------------------------------------------------------------------
# the CLI view
# ----------------------------------------------------------------------
def test_module_main_prints_the_scanned_root(tmp_path, capsys):
    """An empty list must not read as "no runs exist"."""
    assert runs.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "scanned" in out and str(tmp_path.resolve()) in out
    assert "no runs found" in out


def test_module_main_lists_a_run(tmp_path, capsys):
    _write_run(tmp_path / "live", events=_event_line("fit_start"),
               status={"stage": "profile", "rwp": 0.0821})
    assert runs.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "live" in out and "profile" in out
    # a percentage, as the watcher page and the GUI print one (WP-1424); the
    # fraction is the report layers' form, for quoting into prose
    assert "8.21%" in out and "0.0821" not in out
    assert "1 run(s)" in out


def test_module_main_says_its_list_is_cut(tmp_path, capsys, monkeypatch):
    for i in range(3):
        _ran(tmp_path / f"r{i}", 1.0 + i, 2.0 + i)
    whole = runs._newest
    monkeypatch.setattr(runs, "_newest", lambda root: whole(root, max_runs=2))
    assert runs.main([str(tmp_path)]) == 0
    assert capsys.readouterr().out.rstrip().endswith("newest 2 of 3 run(s)")


def test_module_main_names_a_series_member_by_its_pattern(tmp_path, capsys):
    """The text twin of the page's run column, and the same defect.

    Every run of a batch is called after the directory it was launched from,
    so a column of labels names nothing. The series label is the one fact in
    the record that separates runs by the work rather than by the clock, and
    the CLI table takes it for the same reason the page does (WP-1424).
    """
    for i, pattern in enumerate(("cpd-1a", "cpd-1b")):
        _write_run(tmp_path / f"run-{i}", events=_event_line("fit_start"),
                   status={"stage": "cell", "rwp": 0.1734,
                           "series_label": pattern})
    assert runs.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "cpd-1a" in out and "cpd-1b" in out
    assert "17.34%" in out


# ----------------------------------------------------------------------
# a job of many runs (WP-1464): `rietx runs`
# ----------------------------------------------------------------------
def _ended(directory: Path, label: str | None, start: float, end: float,
           state: str = "done", **status) -> Path:
    """A run a recorder closed: ``created`` in its meta, the closing
    heartbeat in its status."""
    meta = {"record": "run", "created": start}
    if label is not None:
        meta["label"] = label
    return _write_run(directory, events=_event_line("fit_start"), meta=meta,
                      status={"state": state, "heartbeat": end, **status})


def test_job_states_name_every_liveness_answer():
    """A count under a state the list lacks would be dropped from the text."""
    import typing

    assert set(runs.JOB_STATES) == set(typing.get_args(runs.LivenessState))


def test_a_failed_run_is_timed_and_counted_beside_the_rest(tmp_path):
    """The screen behind WP-1464 printed a ``nan`` median because its failed
    jobs carried no time, and so never saw its slowest job, a failure."""
    for i, seconds in enumerate((50.0, 54.0, 58.0)):
        _ended(tmp_path / f"r{i}", "screen-1", 1000.0 + i, 1000.0 + i + seconds)
    _ended(tmp_path / "slow", "screen-1", 1001.0, 1001.0 + 4559.0,
           state="failed")

    (job,) = runs.job_summary(tmp_path).jobs
    assert job.label == "screen-1"
    assert job.n_runs == job.n_timed == 4
    assert job.states == {"done": 3, "failed": 1}
    assert job.first_start == 1000.0 and job.last_end == 1001.0 + 4559.0
    assert job.wall_seconds == pytest.approx(4560.0)
    assert job.median_seconds == pytest.approx(56.0)       # the failure counts
    assert job.slowest_seconds == pytest.approx(4559.0)
    assert job.slowest_state == "failed"
    assert job.slowest_path == "slow"
    assert job.slowest_over_median == pytest.approx(4559.0 / 56.0)
    text = str(job)
    assert text.splitlines()[0] == "screen-1: 4 runs, 3 done, 1 failed"
    assert "wall 1 h 16 min, first start to last end" in text
    assert "slowest: 1 h 15 min, failed (81x the median, 56 s)" in text


def test_a_time_nothing_recorded_is_absent_never_zero(tmp_path):
    """No end without a terminal state, and none from a recorder that latched
    an error: its last heartbeat says when telemetry stopped, not the fit."""
    _ended(tmp_path / "ok", "job", 10.0, 70.0)
    _ended(tmp_path / "latched", "job", 10.0, 20.0, error="writing: OSError")
    _write_run(tmp_path / "going", events=_event_line("fit_start"),
               meta={"record": "run", "label": "job", "created": 5.0},
               status={"state": "running", "heartbeat": 30.0}, lock=True)

    (job,) = runs.job_summary(tmp_path).jobs
    assert job.n_runs == 3 and job.n_timed == 1
    assert job.first_start == 5.0 and job.last_end == 70.0
    assert job.wall_seconds == pytest.approx(65.0)    # a lower bound, said so
    assert "(2 runs recorded no end)" in str(job)
    # one timed run is its own median: no ratio and no slowest line
    assert job.slowest_over_median is None
    assert "slowest" not in str(job)


def test_a_legacy_run_has_no_label_and_no_time(tmp_path):
    _write_run(tmp_path / "old", events=_event_line("fit_start"))
    _ended(tmp_path / "new", "named", 1.0, 2.0)

    jobs = runs.job_summary(tmp_path).jobs
    assert [job.label for job in jobs] == ["named", None]   # unlabelled last
    old = jobs[1]
    assert old.n_timed == 0 and old.first_start is None
    assert old.wall_seconds is None and old.median_seconds is None
    assert str(old).splitlines() == [
        "(no label): 1 run, 1 unknown",
        "wall: no run recorded both a start and an end"]


def test_label_is_a_glob_and_its_matches_are_one_job(tmp_path):
    """A screen names each run after its candidate (9c.32), so the job is a
    prefix: ``screen-1/*`` gathers it, where a label read exactly could not."""
    _ended(tmp_path / "a", "screen-1/zincite", 0.0, 10.0)
    _ended(tmp_path / "b", "screen-1/fluorite", 1.0, 31.0, state="failed")
    _ended(tmp_path / "c", "calibration", 2.0, 3.0)

    assert len(runs.job_summary(tmp_path).jobs) == 3
    (job,) = runs.job_summary(tmp_path, label="screen-1/*").jobs
    assert job.label == "screen-1/*"
    assert job.n_runs == 2 and job.states == {"done": 1, "failed": 1}
    # the glob names the job; the slowest run's own label names the candidate
    assert job.slowest_label == "screen-1/fluorite"
    assert str(job).splitlines()[-1] == "  screen-1/fluorite, b"
    (exact,) = runs.job_summary(tmp_path, label="calibration").jobs
    assert exact.n_runs == 1
    # runs exist and none matched: the text must not say the root is empty
    none = runs.job_summary(tmp_path, label="nothing")
    assert none.jobs == []
    assert str(none) == f"no runs labelled nothing under {tmp_path}"
    empty = tmp_path / "empty"
    empty.mkdir()
    assert str(runs.job_summary(empty)) == f"no runs under {empty}"
    # a label holding a glob character is still asked for exactly
    _ended(tmp_path / "d", "Fe2O3 [2]", 4.0, 5.0)
    (literal,) = runs.job_summary(tmp_path, label="Fe2O3 [2]").jobs
    assert literal.n_runs == 1


def test_a_job_is_not_cut_at_the_watchers_poll_bound(tmp_path):
    """``discover`` stops at ``MAX_RUNS`` for a web page's poll; a job of
    887 runs was the case this view exists for."""
    n = runs.MAX_RUNS + 1
    for i in range(n):
        _ended(tmp_path / f"r{i:04d}", "big", float(i), float(i) + 1.0)
    (job,) = runs.job_summary(tmp_path).jobs
    assert job.n_runs == job.n_timed == n


@posix_liveness
def test_a_live_run_shows_how_long_it_has_gone(tmp_path):
    """Yue's ruling of 2026-11-19: a screen checked mid-run must show its
    runaway, which has no end yet and so no line of its own before this."""
    for i, seconds in enumerate((17.0, 18.0, 19.0)):
        _ended(tmp_path / f"r{i}", "screen-1/a", float(i), float(i) + seconds)
    _write_run(tmp_path / "slow", events=_event_line("fit_start"),
               meta={"record": "run", "label": "screen-1/b", "created": 5.0},
               status={"state": "running", "heartbeat": 600.0,
                       "pid": os.getpid()}, lock=True)
    _write_run(tmp_path / "late", events=_event_line("fit_start"),
               meta={"record": "run", "label": "screen-1/c", "created": 100.0},
               status={"state": "running", "heartbeat": 600.0,
                       "pid": os.getpid()}, lock=True)
    handles = [open(tmp_path / d / runs.LOCK_FILE, "r+b")
               for d in ("slow", "late")]
    try:
        for handle in handles:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        (job,) = runs.job_summary(tmp_path, label="screen-1/*").jobs
    finally:
        for handle in handles:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            handle.close()

    assert job.states == {"done": 3, "running": 2}
    # earliest start first; a start, never an elapsed time
    assert [(r.path, r.label, r.started) for r in job.running] == [
        ("slow", "screen-1/b", 5.0), ("late", "screen-1/c", 100.0)]
    assert job.running[0].evidence == "a process holds the run lock"
    # 725 s at now = 730, against a median of 18 s
    assert job._text(730.0).splitlines()[-2:] == [
        "running: 2, longest so far 12 min 5 s (40x the median, 18 s)",
        "  screen-1/b, slow"]
    # the lines above it are the ones a job with nothing running prints
    assert job._text(730.0).splitlines()[:4] == [
        "screen-1/*: 5 runs, 3 done, 2 running",
        "wall 21 s, first start to last end (2 runs recorded no end)",
        "slowest: 19 s, done (1.1x the median, 18 s)",
        "  screen-1/a, r2"]
    # a slowest finished run longer than every live one: both lines print,
    # and the live ratio reads under one
    assert job._text(14.0).splitlines()[-2] == (
        "running: 2, longest so far 9.0 s (0.5x the median, 18 s)")
    assert "<0.1x the median" in job._text(5.5)


@posix_liveness
def test_a_run_whose_writer_died_is_abandoned_never_running(tmp_path):
    """A free lock under a running status and a stale heartbeat: the writer
    is gone, so the run is counted ``abandoned`` and never timed as running,
    however old it is."""
    _ended(tmp_path / "ok", "job", 0.0, 20.0)
    _write_run(tmp_path / "dead", events=_event_line("fit_start"),
               meta={"record": "run", "label": "job", "created": 1.0},
               status={"state": "running", "heartbeat": 2.0, "pid": 1},
               lock=True)

    (job,) = runs.job_summary(tmp_path).jobs
    assert job.states == {"done": 1, "abandoned": 1}
    assert job.running == []
    assert str(job).splitlines() == [
        "job: 2 runs, 1 done, 1 abandoned",
        "wall 20 s, first start to last end (1 run recorded no end)"]


def test_a_live_run_with_no_finished_run_has_no_ratio(tmp_path):
    """The pid rung, the one Windows has: the median is over finished runs,
    and with none the line gives the time alone."""
    _write_run(tmp_path / "going", events=_event_line("fit_start"),
               meta={"record": "run", "label": "job", "created": 100.0},
               status={"state": "running", "pid": os.getpid(),
                       "host": socket.gethostname()})
    (job,) = runs.job_summary(tmp_path).jobs
    assert job.median_seconds is None
    assert [r.started for r in job.running] == [100.0]
    assert job._text(160.0).splitlines()[-2:] == [
        "running: 1, longest so far 1 min 0 s", "  going"]


def test_nothing_running_prints_as_before_and_json_says_so(tmp_path):
    """The lines a finished job printed before the running line existed, byte
    for byte; the JSON carries the empty list."""
    _ended(tmp_path / "a", "screen-1", 0.0, 10.0)
    _ended(tmp_path / "b", "screen-1", 1.0, 40.0)
    summary = runs.job_summary(tmp_path)
    assert str(summary) == "\n".join([
        "screen-1: 2 runs, 2 done",
        "wall 40 s, first start to last end",
        "slowest: 39 s, done (1.6x the median, 24 s)",
        "  b"])
    assert json.loads(summary.model_dump_json())["jobs"][0]["running"] == []


def test_rietx_runs_prints_and_its_json_round_trips(tmp_path, capsys):
    from rietx.cli import main

    _ended(tmp_path / "a", "screen-1", 0.0, 10.0)
    _ended(tmp_path / "b", "screen-1", 1.0, 40.0)
    assert main(["runs", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("screen-1: 2 runs, 2 done\n")
    assert main(["runs", str(tmp_path), "--label", "screen-1", "--json"]) == 0
    raw = capsys.readouterr().out
    assert (runs.RunsSummary.model_validate_json(raw)
            == runs.job_summary(tmp_path, label="screen-1"))
    assert main(["runs", str(tmp_path / "missing")]) == 2
    assert main(["runs", "--help"]) == 0


def test_rietx_runs_defaults_to_the_working_directory(tmp_path, monkeypatch,
                                                      capsys):
    """``rietx watch``'s root, and the ``.rietx/runs`` a fit records into."""
    from rietx.cli import main

    _ended(tmp_path / ".rietx" / "runs" / "r1", "here", 0.0, 5.0)
    monkeypatch.chdir(tmp_path)
    assert main(["runs"]) == 0
    assert capsys.readouterr().out.startswith("here: 1 run, 1 done\n")


# ----------------------------------------------------------------------
# against a format a writer really produces
# ----------------------------------------------------------------------
def test_reads_a_directory_a_real_live_session_wrote(tmp_path):
    """The reader is built against a live format, not an invented one."""
    import rietx as rx
    from rietx.viz.live import LiveSession
    from tests.test_refine_synthetic import perturbed_models, synthesize

    structure, instrument = perturbed_models()
    project = tmp_path / "sample.rex"
    live = project / "live"
    rx.Refinement(structure, instrument, history=False).fit(
        synthesize(), events=LiveSession(live), plan="mccusker_default")

    (found,) = runs.discover(tmp_path)
    assert found.path == live
    assert found.label == "sample.rex"       # not "live"
    assert found.legacy is True              # nothing writes meta.json yet
    assert found.has_snapshot is True        # LiveSession wrote snapshot.json
    assert found.has_legacy_snapshot is False   # and no fit.html, since 1402
    assert found.status is not None
    assert found.status.stage == "profile"   # the last stage a fit runs
    assert found.status.state is None        # and it declares no state
    assert runs.liveness_of(found).state == "unknown"

    tail = runs.tail_events(live / runs.EVENTS_FILE)
    # the run header first (WP-1322), a record with no kind; then the events
    assert tail.events[0]["record"] == "run"
    kinds = [e["kind"] for e in tail.events[1:]]
    assert kinds[0] == "fit_start" and kinds[-1] == "fit_end"
    assert tail.bad_lines == 0
    assert tail.offset == (live / runs.EVENTS_FILE).stat().st_size
