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
It writes the file ``rietx watch`` writes, in the run's own directory.

**Looking has a place of its own.**  The *live* node is the project's head,
which the agent moves.  The *shown* node is the one this window draws.  It
follows the live one until the person picks another, and follows again on
request.  Every other route answers for the shown node.
"""

from __future__ import annotations

import os
import threading
import time
import warnings
from contextlib import contextmanager
from pathlib import Path

from .. import _about, runs
from ..optimize.least_squares import DEFAULT_SOLVER
from ..project import HISTORY_FILE, LIVE_DIR, PROJECT_JSON, Project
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
    ("POST", "/api/watch/show"),
    ("POST", "/api/watch/copy"),
})


def refuses(method: str, path: str) -> bool:
    """Whether a watching window refuses this route."""
    return method != "GET" and (method, path) not in LOOKING


def refusal(path: str) -> GuiError:
    if path == "/api/history/propose":
        # a script reads this one (`AttachedGui.propose`), and it has no button
        return GuiError("this window only watches the project, so it takes no "
                        "proposal. The process refining the project is its one "
                        "writer: make the change there, or propose to a window "
                        "the person edits in (`rietx gui <project>.rex`). Your "
                        "copy is safe.", code="WATCHING", status=403)
    return GuiError("this window is watching the project and changes nothing "
                    "in it. Open a working copy to change the model.",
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
        self._stamp: tuple | None = None
        self._rest_until = 0.0
        #: one reader at a time: the thread and :meth:`show` both re-read
        self._reading = threading.RLock()
        self._filling = threading.Lock()
        #: the nodes whose edits have been told, in the log of :attr:`_log`
        self._told: set[str] = set()
        #: the run the window's state describes
        self._seen: runs.Run | None = None
        #: every run directory met, with the key that orders it
        self._runs: dict[str, tuple[float, str]] = {}
        #: where each run told of has been read to, as ``(offset, inode)``
        self._tails: dict[str, tuple[int, int | None]] = {}
        #: the runs to read at each look: those still going, and the one shown
        self._open: set[str] = set()
        self._run_says: dict | None = None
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
            if stamp != self._stamp and time.monotonic() >= self._rest_until:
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
                if self.project is not None or not isinstance(exc, FileNotFoundError):
                    self._unreadable = str(exc)
                self._cond.notify_all()
            return
        tree = project.history
        live = project.refinement._head_id
        # a tree's id is its pattern's, so a project made again keeps it
        log = (tree.header.created_utc, (_stamp(self.path / HISTORY_FILE) or (None,))[0])
        with self._cond:
            picked = self._picked
        if log != self._log or picked not in tree.nodes:
            picked = None  # another project at this path: its ids mean other nodes
        if picked is not None:
            project.refinement.checkout(picked)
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

        A run is a directory, and an agent makes one per fit, so a record is
        read for a directory not met before and for the runs in :attr:`_open`.
        The first look tells of the newest run, and of any other still going.
        """
        first = not self._runs
        live = self.path / LIVE_DIR
        try:
            with os.scandir(live) as entries:
                names = {e.name for e in entries if e.is_dir(follow_symlinks=False)}
        except OSError:
            names = set()
        for name in self._runs.keys() - names:
            del self._runs[name]
            self._tails.pop(name, None)
            self._open.discard(name)
        found = []
        for name in (names - self._runs.keys()) | self._open:
            run = runs.read_run(live / name, root=live)
            if run is not None:  # one without its event log yet is met again
                self._runs[name] = (run.created, name)
                found.append(run)
        found.sort(key=lambda run: (run.created, run.path.name))
        # the lock is probed only where the run has not recorded its own end
        looks = [(run, runs.liveness_of(run)) for run in found]
        return [(run, says) for i, (run, says) in enumerate(looks)
                if not first or says.state == "running" or i == len(looks) - 1]

    def _publish_runs(self, found: list[tuple[runs.Run, runs.Liveness]]) -> None:
        """Turn the runs' records into the state and events runs of this
        session would have had."""
        if not found and self._seen is not None and not self._runs:
            # the project was removed or made again, and its runs with it
            self._seen = None
            with self._cond:
                self._state, self._run, self._run_says = "idle", _idle_run(), None
                self._cond.notify_all()
        if not found:
            return
        # two scripts can fit one project at once: the window is about the
        # newest run still going, and with none going about the last to end
        going = [pair for pair in found if pair[1].state == "running"]
        shown, says = going[-1] if going else max(
            found, key=lambda pair: (pair[0].status and pair[0].status.heartbeat)
            or pair[0].created)
        for run, _ in found:
            if run.path != shown.path:
                self._tell(run)
        self._publish_run(shown, says)
        # one with no status yet has not said whether it is going
        self._open = {run.path.name for run, says in found
                      if says.state == "running" or run.status is None
                      or run.path == shown.path}

    def _tell(self, run: runs.Run) -> None:
        """Hand on what ``run`` has logged since it was last read."""
        name = run.path.name
        if name not in self._tails:
            self._push({"kind": "run", "t": run.created, "data": {"label": run.label}})
        offset, inode = self._tails.get(name, (0, None))
        tail = runs.tail_events(run.path / runs.EVENTS_FILE, offset, inode=inode,
                                max_events=EVENT_RING, from_end=offset == 0)
        self._tails[name] = tail.offset, tail.inode
        for event in tail.events:
            if "kind" in event:  # the log's first record names the run
                self._push(event)

    def _publish_run(self, run: runs.Run, liveness: runs.Liveness) -> None:
        if self._seen is None or self._seen.path != run.path:
            with self._cond:
                self._n_eval = 0
                self._run = {**_idle_run(), "kind": "fit", "name": run.label,
                             "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                          time.gmtime(run.created))}
        self._seen = run
        self._tell(run)
        says, st = liveness.state, run.status
        with self._cond:
            was = self._state
            if says == "running":
                # the recorder takes the request file away as it reads it
                asked = (run.path / runs.CANCEL_FILE).exists() or (st and st.cancelled_by)
                self._state = "cancelling" if asked else "running"
            else:
                self._state = "idle"
                self._run.update(status=says, node_id=self._live)
                if st is not None and st.heartbeat is not None:
                    self._run["elapsed"] = max(0.0, st.heartbeat - run.created)
            if st is not None:
                self._run.update(rwp=st.rwp, gof=st.gof,
                                 stage=st.stage or self._run["stage"],
                                 n_stages=st.n_stages or self._run["n_stages"])
            told = {"state": says, "label": run.label, "id": run.run_id,
                    # a recorder that stopped recording no longer reads requests
                    "stoppable": says == "running" and not (st and st.error)}
            if was != self._state or told != self._run_says:
                self._run_says = told
            self._cond.notify_all()

    def close(self) -> None:
        self._stop.set()
        super().close()

    # -- what the window is told ----------------------------------------
    def _watch(self) -> dict:
        return {"path": str(self.path), "log": self._log and "-".join(map(str, self._log)),
                "waiting": self.project is None,
                "following": self._picked is None, "live_head": self._live,
                "n_nodes": self._n_nodes, "fresh": self._n_nodes - self._n_followed,
                "settings": self._n_settings, "reads": self._n_reads, "run": self._run_says,
                "unreadable": self._unreadable}

    def _state_frame_locked(self) -> dict:
        return {**super()._state_frame_locked(), "watch": self._watch()}

    def version(self) -> dict:
        return {**super().version(), "project": str(self.path)}

    def project_doc(self) -> dict:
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
            out, tree = super().result(), self.project.history
            # whether these are a fit's numbers: an edit moves a value and runs none
            out["result"]["fitted"] = tree._fit_behind(tree.head) is not None
            return out

    def result_whole(self) -> dict:
        with self._one_read():
            return super().result_whole()

    def result_curves(self):
        with self._one_read():
            curves = super().result_curves()
            res = self.project.refinement.result_
            # the curve was recomputed on today's channels.  A fit that counted
            # others recorded its Rwp over those, and no node says which
            if res is not None and res.statistics.n_points != len(res.y_obs):
                curves.header["stale"] = True
            return curves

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
            raise GuiError(self._unreadable or f"waiting for a project at {self.path}",
                           code="NO_PROJECT", status=409)
        return self.project

    def _require_idle(self) -> None:
        """Nothing compiles here for a run, so every question is answered
        while the other process fits."""

    # -- the verbs -------------------------------------------------------
    def show(self, body: dict) -> dict:
        """Draw ``node_id``, or follow the live head again when it is null."""
        node = body.get("node_id")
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

    def cancel(self) -> dict:
        """Ask the run to stop, through the file ``rietx watch`` writes."""
        run = self._seen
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
            answer = _launch_gui(self.path)
        except OSError as exc:
            answer = {"error": str(exc)}
        if answer.get("error"):
            raise GuiError(str(answer["error"]), code="COPY_FAILED", status=409)
        return answer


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
