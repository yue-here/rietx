"""``rietx gui --watch``: the window over a project another process is refining
(WP-2391).

An agent refines a ``.rex`` project from Python while a person looks on.  The
window is the ordinary one, so :class:`WatchSession` is a
:class:`~rietx.gui.session.GuiSession` that answers the same reading routes.
Three things differ.

**The project on disk is the only channel.**  A thread reads it again when the
log, the settings or a run's record changes.  The project is opened with
``Project.open(read_only=True)``, so nothing is appended.  No message passes
between the two processes, and the agent needs to do nothing to be watched.

**Nothing here writes to the project.**  The server asks :func:`refuses`
before any route runs, and it answers by exclusion: every method but ``GET``
is refused unless :data:`LOOKING` lists it, so a route added later is refused
until someone decides otherwise.  Stop is the one request sent the other way.
It writes the file ``rietx watch`` writes, in the run's own directory.  A
project has one writer at a time (:mod:`rietx._writer`), and this window is never
it: it takes no claim, and it works whoever holds one.

**A folder can be watched too**, for work that keeps no project: an agent's
series, a batch, a joint fit.  The window then follows the newest run recorded
there, or in a project directly inside it.  A series is drawn on the Series
workflow's graphs from the files it leaves (:mod:`.watchedseries`), in a project
as in a folder.  Any other run is its title, its state and its last curve.

**Looking has a place of its own.**  The *live* node is the project's head,
which the agent moves.  The *shown* node is the one this window draws.  It
follows the live one until the person picks another, and follows again on
request.  Every other route answers for the shown node.  In a folder the same
holds of runs: :meth:`WatchSession.run_list` gives them and
:meth:`WatchSession.show` picks one (WP-2438).
"""

from __future__ import annotations

import calendar
import copy
import json
import math
import os
import threading
import time
import warnings
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .. import _about, runs
from ..optimize.least_squares import DEFAULT_SOLVER
from ..project import HISTORY_FILE, LIVE_DIR, PROJECT_JSON, Project
from ..viz.packed import Packed
from ..viz.series_files import SeriesFiles, files_of
from . import watchedseries
from .projectlist import _progress
from .runreader import RunReader
from .session import EVENT_RING, GuiError, GuiSession, _idle_run

#: Seconds between looks at the files.  A look is a few ``stat`` calls.
POLL_SECONDS = 0.5

#: A re-read waits until this many times the last read's cost has passed, so
#: a long log takes a fixed share of one core and never all of it.
_READ_REST = 4.0

#: The requests that are not ``GET`` and change nothing in the project: a
#: question asked with a body, the person's own settings, and this mode's verbs.
LOOKING: frozenset[tuple[str, str]] = frozenset({
    ("POST", "/api/preview"),
    ("POST", "/api/structure3d"),
    ("POST", "/api/params/formula"),
    ("POST", "/api/structure/symmetry/preview"),
    ("POST", "/api/project/reveal"),
    ("POST", "/api/settings"),
    ("POST", "/api/cancel"),
    ("POST", "/api/agent/view"),
    ("POST", "/api/watch/show"),
    ("POST", "/api/watch/copy"),
})


def refuses(method: str, path: str) -> bool:
    """Whether a watching window refuses this route."""
    return method != "GET" and (method, path) not in LOOKING


def refusal(path: str) -> GuiError:
    if path == "/api/history/propose" or path.startswith("/api/agent/"):
        # a script reads these (`AttachedGui`), and it has no button
        return GuiError("this window only watches the project, so it takes no "
                        "proposal, note or copy from an agent. One program writes "
                        "a project at a time: make the change in the one that is "
                        "refining it, or propose to a window the person edits in "
                        "(`rietx gui <project>.rex`). Your copy is safe.",
                        code="WATCHING", status=403)
    return GuiError("this window is watching the project and changes nothing "
                    "in it. One program writes a project at a time. Open a "
                    "working copy to change the model.",
                    code="WATCHING", status=403)


class WatchSession(GuiSession):
    """The session behind ``rietx gui --watch PROJECT``."""

    def __init__(self, path: str | Path, *, backend: str = "numpy",
                 solver: str = DEFAULT_SOLVER, state_dir: str | Path | None = None,
                 poll: float | None = POLL_SECONDS) -> None:
        self._answering = threading.local()
        # no project is handed over: the base would put it on the recent list,
        # from which `rietx gui` with no argument opens it for writing
        super().__init__(None, backend=backend, solver=solver, state_dir=state_dir)
        self.path = Path(path).expanduser().resolve()
        if self.path.name == PROJECT_JSON:
            self.path = self.path.parent
        #: whether a folder of runs is watched, and no project
        self.folder = (self.path.suffix != _about.PROJECT_SUFFIX and self.path.is_dir()
                       and not (self.path / PROJECT_JSON).is_file())
        #: the place of each stage that has ended, by run and then by name
        self._stage_ends: dict[Path, dict[str, int]] = {}
        self._stage_at: dict[Path, int] = {}
        #: the files of the series in view, and the last curve any run recorded
        self._series_files: SeriesFiles | None = None
        self._snapshot: tuple[tuple | None, dict | None] = (None, None)
        #: the node the person picked, or ``None`` while the window follows
        self._picked: str | None = None
        #: the project's own head and node count at the last read
        self._live: str | None = None
        self._n_nodes = 0
        #: the node count when the window last followed, so what came since is told
        self._n_followed = 0
        #: how often the settings, and the project, have been read anew
        self._n_settings = self._n_reads = 0
        #: why the last read failed, shown until one succeeds
        self._unreadable: str | None = None
        #: which log the node ids belong to
        self._log: tuple | None = None
        #: how often the project was gone at a look, a part of that identity: one
        #: made again within the second can get the old file's number (Linux)
        self._gone = 0
        self._stamp: tuple | None = None
        self._rest_until = 0.0
        #: one reader at a time: the thread and :meth:`show` both re-read
        self._reading = threading.RLock()
        self._filling = threading.Lock()
        #: the nodes whose edits have been told, in the log of :attr:`_log`
        self._told: set[str] = set()
        #: the run the window's state describes
        self._seen: runs.Run | None = None
        #: ``None`` until the first look, which tells of fewer runs than it finds
        self._runs: RunReader | None = None
        #: where each run told of has been read to, as ``(offset, inode)``
        self._tails: dict[Path, tuple[int, int | None]] = {}
        self._run_says: dict | None = None
        #: in a folder, the run the person picked, or ``None`` while the window
        #: follows, and the runs there were when it last followed
        self._picked_run: Path | None = None
        self._followed: frozenset[Path] = frozenset()
        #: the records :meth:`_recorded` has read, by run
        self._run_cache: dict = {}
        self.poll()
        self._stop = threading.Event()
        if poll is not None:
            threading.Thread(target=self._follow, args=(poll,), daemon=True,
                             name=f"{_about.SERVER_TOKEN}-gui-watch").start()

    # -- reading the other process's files ------------------------------
    def _follow(self, seconds: float) -> None:
        while not self._stop.wait(seconds):
            try:
                self.poll()
            except Exception as exc:  # noqa: BLE001 - a look must not end the watch
                with self._cond:
                    self._unreadable = f"{type(exc).__name__}: {exc}"
                    self._cond.notify_all()

    def poll(self) -> None:
        """Look at the files once, and publish what changed."""
        with self._reading:
            # the run before the project: a run that reads finished has already
            # written its last node, so the two are published in that order
            found = self._look_at_runs()
            stamp = tuple(_stamp(self.path / name) for name in (PROJECT_JSON, HISTORY_FILE))
            if self.folder:
                pass
            elif stamp != self._stamp and time.monotonic() >= self._rest_until:
                self._read(stamp)
            elif stamp == self._stamp and self._unreadable:
                with self._cond:  # the files last read are back
                    self._unreadable = None
                    self._cond.notify_all()
            self._publish_runs(found)

    def _read(self, stamp: tuple) -> None:
        """Open the project again and stand at the shown node."""
        started = time.monotonic()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                project = Project.open(self.path, backend=self.backend,
                                       solver=self.solver, read_only=True)
        except (OSError, ValueError) as exc:
            # the last good read stays on screen; the stamp is not kept, so the
            # next look tries again
            with self._cond:
                self._gone += not (self.path / HISTORY_FILE).exists()
                if self.project is not None or not isinstance(exc, FileNotFoundError):
                    self._unreadable = str(exc)
                self._cond.notify_all()
            return
        tree = project.history
        live = project.refinement._head_id
        # a tree's id is its pattern's, so a project made again keeps it
        log = (tree.header.created_utc, (_stamp(self.path / HISTORY_FILE) or (None,))[0],
               self._gone)
        with self._cond:
            picked = self._picked
        if log != self._log or picked not in tree.nodes:
            picked = None  # another project at this path: its ids mean other nodes
        if picked is not None:
            # the settings on screen stay the other program's
            project.refinement._move_to(picked)
        before, was = self.project, self._stamp
        same_settings = was is not None and was[0] == stamp[0]
        if before is not None and log == self._log and same_settings and (
                _node(before) == _node(project)):
            # the same node of the same log under the same settings: what was
            # recomputed for it stands, though the other process wrote a step
            with self._filling:
                for name in ("result_", "_model", "_answer", "_answer_covariance"):
                    setattr(project.refinement, name, getattr(before.refinement, name))
        if before is None or log != self._log:
            self._told = set(tree.nodes)
        else:
            # an edit between fits is in no run's events.  It is told here, ahead
            # of the events of a fit that followed it, and once however often
            # the file is cut short and put back
            fresh = [node for node in tree.nodes.values() if node.id not in self._told]
            self._told.update(tree.nodes)
            for node in fresh:
                if node.action.kind not in ("stage", "root"):
                    self._push({"kind": "edit", "t": time.time(),
                                "data": {"node_id": node.id, "api_call": node.action.api_call()}})
        with self._cond:
            self.project = project
            self._picked, self._live, self._n_nodes = picked, live, len(tree)
            if picked is None:
                self._n_followed = len(tree)
            self._n_reads += 1
            self._n_settings += not same_settings
            self._log, self._stamp, self._unreadable = log, stamp, None
            self._rest_until = time.monotonic() + _READ_REST * (time.monotonic() - started)
            self._cond.notify_all()

    def _look_at_runs(self) -> list[tuple[runs.Run, runs.Liveness]]:
        """The runs begun since the last look and those still going, oldest first.

        The first look tells of the newest run, and of any other still going: a
        project can hold a run for every fit it ever had.
        """
        first, self._runs = self._runs is None, self._runs or RunReader(self._run_folders)
        looks = self._runs.look()
        if self._picked_run is None:
            self._followed = self._runs.met
        return [(run, says) for i, (run, says) in enumerate(looks)
                if not first or says.state == "running" or i == len(looks) - 1]

    def _run_folders(self) -> list[Path]:
        if self.folder:
            # where a fit is recorded when nobody names a place, where
            # `telemetry=` was given this folder, and where the projects in it
            # record theirs
            try:
                with os.scandir(self.path) as entries:
                    projects = [Path(e.path) / LIVE_DIR for e in entries
                                if e.name.endswith(_about.PROJECT_SUFFIX)
                                and not e.name.startswith(".")
                                and e.is_dir(follow_symlinks=False)]
            except OSError:
                projects = []
            return [self.path / _about.STATE_DIR_NAME / runs.RUNS_DIR_NAME,
                    self.path, *projects]
        return [self.path / LIVE_DIR]

    def _recorded(self) -> list[tuple[runs.Run, runs.Liveness]]:
        """Every run of the watched folder, newest first: those the window
        follows, and no others, since one reader finds both.  ``runs.discover``
        would end at a ``meta.json`` lying in the folder itself."""
        with self._listing:
            return self._runs.every(self._run_cache)

    @staticmethod
    def _newest(found: list[tuple[runs.Run, runs.Liveness]]) -> tuple[runs.Run, runs.Liveness]:
        """The newest run still going, and with none going the last to end."""
        going = [pair for pair in found if pair[1].state == "running"]
        if going:
            return max(going, key=lambda pair: (pair[0].created, pair[0].path.name))
        return max(found, key=lambda pair: (pair[0].status and pair[0].status.heartbeat)
                   or pair[0].created)

    def _publish_runs(self, found: list[tuple[runs.Run, runs.Liveness]]) -> None:
        """Turn the runs' records into the state and events runs of this
        session would have had."""
        left = []
        if self.folder and self._seen is not None and not self._seen.path.exists():
            # the run on screen was cleared away: the newest one left is shown
            self._picked_run = None
            left = self._recorded()
        if not found and not left:
            if self._seen is not None and not self._seen.path.exists():
                # the project was removed or made again, and its runs with it
                self._seen = self._series_files = None
                with self._cond:
                    self._state, self._run, self._run_says = "idle", _idle_run(), None
                    self._cond.notify_all()
            elif self._seen is not None and self._state == "idle":
                # the run ended before its last step was read
                with self._cond:
                    self._run["node_id"] = self._live
            return
        # two scripts can fit one project at once: the window is about the
        # newest run still going, and with none going about the last to end
        shown = (self._newest(left or found) if self._picked_run is None else
                 next((pair for pair in found if pair[0].path == self._picked_run), None))
        with self._cond:
            # the others' events are told, and the stages and evaluations they
            # count are not those of the run on screen
            kept = copy.deepcopy(self._run), self._n_eval
            for run, _ in found:
                if shown is None or run.path != shown[0].path:
                    self._tell(run)
            self._run, self._n_eval = kept
            self._cond.notify_all()
        if shown is not None:
            # an old run left on screen is not told as though it were going on now
            self._publish_run(*shown, tell=any(run.path == shown[0].path for run, _ in found))

    def _tell(self, run: runs.Run) -> None:
        """Hand on what ``run`` has logged since it was last read."""
        name = run.path
        if name not in self._tails:
            self._push({"kind": "run", "t": run.created, "run": run.run_id,
                        "data": {"label": run.label}})
        offset, inode = self._tails.get(name, (0, None))
        tail = runs.tail_events(run.path / runs.EVENTS_FILE, offset, inode=inode,
                                max_events=EVENT_RING, from_end=offset == 0)
        self._tails[name] = tail.offset, tail.inode
        for event in tail.events:
            if "kind" not in event:  # the log's first record names the run
                continue
            self._push({**event, "run": run.run_id})
            data = event.get("data") or {}
            if event["kind"] == "stage_start" and data.get("index"):
                self._stage_at[name] = data["index"]
            elif event["kind"] == "stage_end":
                self._stage_ends.setdefault(name, {})[data.get("stage")] = (
                    self._stage_at.get(name, 1))

    def _publish_run(self, run: runs.Run, liveness: runs.Liveness,
                     *, tell: bool = True) -> None:
        if self._seen is None or self._seen.path != run.path:
            self._series_files = None
            with self._cond:
                self._n_eval = 0
                self._run = {**_idle_run(), "kind": "fit", "name": run.label,
                             "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                          time.gmtime(run.created))}
        self._seen = run
        if self._series_files is None:
            self._series_files = files_of(run.path)
        series = self._series_files
        landed = series.look() if series else None
        curve = self._last_curve()
        if tell:
            self._tell(run)
        says, st = liveness.state, run.status
        with self._cond:
            self._run["kind"] = "series" if series else "fit"
            was = self._state
            if says == "running":
                self._state = "cancelling" if _asked_to_stop(run) else "running"
            else:
                self._state = "idle"
                self._run.update(status=says, node_id=self._live)
                if st is not None and st.heartbeat is not None:
                    self._run["elapsed"] = max(0.0, st.heartbeat - run.created)
            if st is not None:
                self._run.update(rwp=st.rwp, gof=st.gof)
                if not series:  # whose count is of patterns, read off its events
                    self._run.update(stage=st.stage or self._run["stage"],
                                     n_stages=st.n_stages or self._run["n_stages"])
                if self._run["stage_index"] is None:
                    # a run picked while it goes was told before it was shown
                    at = _progress(st)
                    self._run.update(stage_index=at["index"], n_stages=at["of"],
                                     stage=self._run["stage"] or st.series_label)
            told = {"state": says, **_called(run), "id": run.run_id,
                    "created": run.created,
                    "kind": self._run["kind"], "landed": landed,
                    "drawn": curve and {"stage": curve["stage"], "written": curve["written"],
                                        "rwp": curve["statistics"]["rwp"]},
                    # a recorder that stopped recording no longer reads requests
                    "stoppable": says == "running" and not (st and st.error)}
            if was != self._state or told != self._run_says:
                self._run_says = told
            self._cond.notify_all()

    def _last_curve(self) -> dict | None:
        """The newest curve the run in view recorded, parsed once."""
        path = self._seen.path / runs.SNAPSHOT_FILE
        stamp = (str(path), _stamp(path))
        if stamp != self._snapshot[0]:
            try:
                self._snapshot = stamp, json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):  # none has been written yet
                self._snapshot = stamp, None
        return self._snapshot[1]

    def close(self) -> None:
        self._stop.set()
        super().close()

    # -- what the window is told ----------------------------------------
    def _drawn_stage(self) -> int | None:
        """The place of the stage whose curve is drawn, in the fit in view.

        A run counts a stage as it starts, and its curve lands as it ends, so
        the count runs one ahead of the picture.  ``None`` where the curve is
        not this fit's, as in its first stage.
        """
        ended = self._stage_ends.get(self._seen.path, {}) if self._seen else {}
        if self.folder:
            curve = self._snapshot[1]
            return ended.get(curve["stage"]) if curve else None
        if self._project is None or not ended:
            return None
        node = self._project.history.nodes[self._project.refinement._head_id]
        made = calendar.timegm(time.strptime(node.created_utc, "%Y-%m-%dT%H:%M:%SZ"))
        return (ended.get(node.action.name)
                if node.action.kind == "stage" and made >= int(self._seen.created) else None)

    def _watch(self) -> dict:
        log = self._log and "-".join(map(str, self._log))
        if self.folder and self._seen is not None:
            log = self._seen.run_id
        following, fresh = self._picked is None, self._n_nodes - self._n_followed
        if self.folder:
            following = self._picked_run is None
            fresh = 0 if following else len(self._runs.met - self._followed)
        return {"path": str(self.path), "log": log, "folder": self.folder,
                "waiting": self.project is None and not (self.folder and self._seen),
                "drawn_stage": self._drawn_stage(),
                "following": following, "live_head": self._live,
                "n_nodes": self._n_nodes, "fresh": fresh,
                "settings": self._n_settings, "reads": self._n_reads, "run": self._run_says,
                "unreadable": self._unreadable}

    def _state_frame_locked(self) -> dict:
        return {**super()._state_frame_locked(), "watch": self._watch()}

    def version(self) -> dict:
        return {**super().version(), "project": str(self.path),
                "watching": "folder" if self.folder else "project"}

    def project_doc(self) -> dict:
        if self.folder and self._seen is not None:
            # no project, so nothing of a model: the page asks for the run's own
            # views (`record`), and a panel that edits or reads one is not there
            with self._cond:
                return {"path": str(self.path), "record": True, "head": None,
                        "n_nodes": 0, "n_phases": 1, "doc": {}, "data": {},
                        "watch": self._watch()}
        doc = super().project_doc()
        with self._cond:
            return {**doc, "watch": self._watch()}

    @property
    def project(self) -> Project | None:
        """The project as last read, or the one this thread is answering from."""
        return getattr(self._answering, "project", None) or self._project

    @project.setter
    def project(self, project: Project | None) -> None:
        self._project = project

    @contextmanager
    def _one_read(self):
        """Answer from one read of the project, its shown node recomputed.

        A re-read puts another object in place at any moment, and an answer
        that took its result from one and its settings from the next would
        describe neither.
        """
        p = self._need_project()
        self._fill(p)
        outer = getattr(self._answering, "project", None)
        self._answering.project = p
        try:
            yield
        finally:
            self._answering.project = outer

    def params(self) -> dict:
        with self._one_read():
            # a completed node's values, whatever the other process is doing
            return {**super().params(), "live": False}

    def result(self) -> dict:
        with self._one_read():
            return super().result()

    def result_whole(self, query: dict) -> dict:
        with self._one_read():
            return super().result_whole(query)

    def agents_fit(self):
        """The model on screen, an edit since its fit included (WP-2391)."""
        with self._one_read():
            return self._need_result()

    def result_curves(self):
        with self._one_read():
            return super().result_curves()

    def report(self, plan: str | None = None) -> dict:
        with self._one_read():
            return super().report(plan)

    def history(self) -> dict:
        # the tree in memory stands at the shown node; the head is the agent's
        return {**super().history(), "head": self._live}

    def recovery(self) -> dict:
        return {"draft": None}  # a person's kept edits are for a window that edits

    def _fill(self, p: Project) -> None:
        """Recompute the shown node's result, once per read and only when asked."""
        with self._filling:
            ref = p.refinement
            if ref.result_ is not None or not ref.structure.phases:
                return
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ref._recompute_answer(p.data)
            except (ValueError, RuntimeError):
                # a node no model can be compiled from has no curve; the
                # pattern is still drawn, as before a first fit
                return

    def _need_project(self) -> Project:
        if self.project is None:
            raise GuiError(self._unreadable or (
                f"{self.path} is a folder of runs, and holds no project" if self.folder
                else f"waiting for a project at {self.path}"),
                           code="NO_PROJECT", status=409)
        return self.project

    def _require_idle(self, *, writes: bool = True) -> None:
        """Nothing compiles here for a run, so every question is answered
        while the other process fits."""

    def _look_for_writer(self) -> None:
        """The project has another writer, which is what is being watched."""

    # -- the runs of a folder ---------------------------------------------
    def run_list(self) -> dict:
        """The runs of the watched folder, for the bar at the left (WP-2438).

        A row holds facts and no time that passes, so an unchanged folder gives
        the same answer (WP-1427).  The newest :data:`runs.MAX_RUNS` are listed
        with those still going and the one on screen, and ``older`` counts the
        rest.
        """
        if not self.folder:
            raise GuiError("this window watches one project, so it lists no runs",
                           code="NOT_A_FOLDER", status=409)
        found = self._recorded()
        seen = None if self._seen is None else self._seen.path
        kept = [(run, says) for i, (run, says) in enumerate(found)
                if i < runs.MAX_RUNS or says.state == "running" or run.path == seen]
        return {"folder": str(self.path), "older": len(found) - len(kept),
                "runs": [_run_row(run, says.state) for run, says in kept]}

    def _show_run(self, run_id: str | None) -> dict:
        """Draw the run of that id, or follow the newest again with ``None``.

        The id is looked up among the runs of the folder, so it names nothing
        else (:func:`runs.run_id_for`).
        """
        with self._reading:
            found = self._recorded()
            if run_id is None:
                pair = self._newest(found) if found else None
            else:
                pair = next((p for p in found if p[0].run_id == run_id), None)
                if pair is None:
                    raise GuiError(f"this folder has no run {run_id!r}",
                                   code="NOT_FOUND", status=404, where=["run"])
            with self._cond:
                self._picked_run = None if run_id is None else pair[0].path
                if run_id is None:
                    self._followed = self._runs.met
                self._cond.notify_all()
            if pair is not None:
                # an old run's log is not told as though it were going on now
                self._publish_run(*pair, tell=False)
        return self.project_doc()

    # -- a run's own views -----------------------------------------------
    def curve(self) -> Packed:
        """The last curve the run in view recorded, for a run with no view of its own."""
        snap = self._seen and self._last_curve()
        if not snap:
            raise GuiError("this run has recorded no curve", code="NO_RESULT", status=409)

        def column(name):
            return np.array(snap[name], dtype=float)

        tt, obs, calc = column("two_theta"), column("y_obs"), column("y_calc")
        delta, every = column("delta"), np.arange(len(tt))
        ticks = {name: row["two_theta"] for name, row in snap["ticks"].items()}
        return Packed(
            {"weighted": snap["weighted"], "n_channels": snap["n_points"], "fit": True,
             "fitted": True, "n_fitted": snap["n_points"], "stale": False,
             "decimated": len(tt) < snap["n_points"], "stage": snap["stage"],
             "ticks": ticks, "tick_hkl": {}},
            {"two_theta": tt, "y_obs": obs, "kept": every, "fitted": every, "y_calc": calc,
             "y_background": column("y_bkg"), "delta": delta, "delta_raw": obs - calc,
             # over the channels drawn: the record holds no others
             "cumulative_chi2": np.cumsum(np.nan_to_num(delta) ** 2)})

    def _running(self) -> bool:
        with self._cond:
            return self._state != "idle"

    def series(self) -> dict:
        files = self._series_files
        return (watchedseries.setup(files, self._seen, running=self._running())
                if files else super().series())

    def series_result(self) -> dict:
        files = self._series_files
        if files is None:
            return super().series_result()
        answer = watchedseries.result(files, running=self._running())
        if answer is None:
            raise GuiError("no pattern of this series has landed yet",
                           code="NO_SERIES_RESULT", status=409)
        return answer

    def series_pattern_curves(self, pattern: int, of: str = "run") -> Packed:
        files = self._series_files
        if files is None:
            return super().series_pattern_curves(pattern, of)
        if not 0 <= pattern < len(files.header["patterns"]):
            raise GuiError(f"no series pattern {pattern}", code="NOT_FOUND",
                           status=404, where=["pattern"])
        return self._kept(watchedseries.curves(files, pattern))

    def series_curves(self, index: int) -> Packed:
        files = self._series_files
        if files is None:
            return super().series_curves(index)
        entries = files.result()
        if entries is None or not 0 <= index < len(entries.entries):
            raise GuiError(f"no series pattern {index}", code="NOT_FOUND",
                           status=404, where=["index"])
        return self.series_pattern_curves(entries.entries[index].index)

    def series_map(self) -> Packed:
        files = self._series_files
        if files is None:
            return super().series_map()
        return self._kept(watchedseries.counts_map(files, running=self._running()))

    @staticmethod
    def _kept(curves: Packed | None) -> Packed:
        if curves is None:
            raise GuiError("a series run inside a project records its numbers and "
                           "no curves, so its patterns are not drawn here",
                           code="NO_RESULT", status=409)
        return curves

    def series_history(self, index: int) -> dict:
        if self._series_files is None:
            return super().series_history(index)
        raise GuiError("the steps of each pattern stay in the process that runs the "
                       "series", code="NO_HISTORY", status=409)

    # -- the verbs -------------------------------------------------------
    def show(self, body: dict) -> dict:
        """Draw ``node_id``, or follow the live head again when it is null.

        In a watched folder ``run`` names a run in the same way.
        """
        node = body.get("node_id")
        if self.folder and node is None:
            return self._show_run(body.get("run"))
        if "run" in body:
            raise GuiError("this window watches one project, and shows a step of "
                           "it by `node_id`", where=["run"])
        with self._reading:
            self._need_project()
            if node is not None and node not in self.project.history.nodes:
                raise GuiError(f"this project has no node {node!r}",
                               code="NOT_FOUND", status=404, where=["node_id"])
            with self._cond:
                before, self._picked = self._picked, node
            self._read(self._stamp)
            if self._unreadable:
                with self._cond:
                    self._picked = before
                raise GuiError(self._unreadable, code="PROJECT_ERROR", status=409)
        return self.project_doc()

    def cancel(self, body: dict | None = None) -> dict:
        """Ask the run on screen to stop, through the file ``rietx watch`` writes.

        ``run`` is the one the person was asked about.  The window can have
        followed another since, and that one is not stopped in its place.
        """
        run, named = self._seen, (body or {}).get("run")
        if named is not None and (run is None or run.run_id != named):
            raise GuiError("another run is on screen now, so nothing was stopped",
                           code="NOT_RUNNING", status=409, where=["run"])
        if run is None or runs.liveness_of(run).state != "running":
            raise GuiError("nothing is running", code="NOT_RUNNING", status=409)
        fresh = runs.read_run(run.path) or run
        if fresh.status is not None and fresh.status.error:
            raise GuiError("this run stopped recording, so it reads no requests: "
                           + fresh.status.error, code="NOT_LISTENING", status=409)
        try:
            runs.request_cancel(run.path, who=f"{_about.DIST_NAME} gui --watch")
        except OSError as exc:
            raise GuiError(f"could not write the request: {exc}",
                           code="NOT_LISTENING", status=409) from None
        with self._cond:
            self._state = "cancelling"
            self._cond.notify_all()
            return self._state_frame_locked()

    def open_copy(self) -> dict:
        """Start an ordinary window on a copy of the project as it stands."""
        from ..watch import _launch_gui

        self._need_project()
        try:
            answer = _launch_gui(self.path, link=True)
        except OSError as exc:
            answer = {"error": str(exc)}
        if answer.get("error"):
            raise GuiError(str(answer["error"]), code="COPY_FAILED", status=409)
        return answer


def _asked_to_stop(run: runs.Run) -> bool:
    # the recorder takes the request file away as it reads it
    return bool((run.path / runs.CANCEL_FILE).exists()
                or (run.status and run.status.cancelled_by))


def _called(run: runs.Run) -> dict:
    """The name ``run`` was given, ``None`` where the recorder made one up, and
    its project.

    The recorder writes its own default as it writes a caller's ``label=``, so
    the default is worked out again here (``RunRecorder._default_label``).  In a
    project that is any project folder's name, since a rename or a copy of the
    folder leaves the old one in its runs.  A run with no ``meta.json`` keeps
    its label, since the start it would go by is its log's last write.
    """
    project = runs.project_of(run.path)
    if run.meta is None:
        made_up = False
    elif project is not None:
        made_up = run.label.endswith(_about.PROJECT_SUFFIX)
    else:
        made_up = bool(run.meta.cwd) and run.label == Path(run.meta.cwd).name
    return {"name": None if made_up else run.label,
            "project": None if project is None else project.stem}


def _run_row(run: runs.Run, state: str) -> dict:
    """One run as the bar lists it."""
    st, going = run.status, state == "running"
    measured = st is not None and st.rwp is not None and math.isfinite(st.rwp)
    return {"id": run.run_id, **_called(run), "created": run.created,
            "state": state, "stopping": going and _asked_to_stop(run),
            "run": _progress(st) if going else None,
            # the patterns of a series, whose recorded Rwp is its last one's
            "patterns": None if st is None else st.series_n,
            "rwp": st.rwp if measured else None}


def _stamp(path: Path) -> tuple | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_ino, st.st_size, st.st_mtime_ns


def _node(project: Project) -> tuple[str, str]:
    """Which node the project stands at. Two writers can each make an ``n0005``,
    so the id alone does not say."""
    head = project.refinement._head_id
    return head, project.history.nodes[head].created_utc


def watching(session: GuiSession) -> WatchSession:
    """``session`` as a watching one, or the refusal an ordinary window gives."""
    if not isinstance(session, WatchSession):
        raise GuiError("this window is not watching another process",
                       code="NOT_WATCHING", status=409)
    return session


__all__ = ["LOOKING", "POLL_SECONDS", "WatchSession", "refusal", "refuses", "watching"]
