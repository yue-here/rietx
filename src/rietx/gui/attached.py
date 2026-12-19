"""A script, or a person's agent, at the project they have open (WP-2390).

**Provisional.**  Names, routes and the discovery record may change in any
release.

A project has one writer.  Two processes on one ``.rex`` both number their next
step ``n0007``, and the reload keeps one of the two (measured, WP-2390), so a
script beside an open GUI does not open the project's folder.  It takes a copy,
works there with the whole Python API, and offers what it found::

    from rietx.gui import attach

    live = attach()
    print(live)                    # the project, where it stands, unapplied edits
    live.report()                  # the FitReport of the fit on the person's screen
    p = live.copy_project()        # a Project of your own, at the same step
    p.refinement.set_vary("phases.*.profile.lor_size", True)
    p.fit()
    live.propose(p, "Lorentzian size freed: the 2theta tails fit")

:meth:`AttachedGui.propose` adds the steps to the person's history as a branch.
The person chooses in the window what happens next (WP-2392).  In approval mode
their working state stays where it was, and they accept the branch or decline it.
In auto mode the window makes it current, and they can go back.
:attr:`AttachedGui.proposal_mode` says which, and nothing here can change it.

**How the window is found.**  ``rietx gui`` writes one record per server under
the state directory, readable by its owner alone, with the address and the
process id.  Jupyter, marimo and the Claude Code editor extensions find their
servers the same way.  The address is asked again at :func:`attach`, so a record
a crash left behind is skipped.
"""

from __future__ import annotations

import http.client
import json
import os
import shutil
import socket
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .._about import PROJECT_SUFFIX
from ..viz import theme

if TYPE_CHECKING:
    from ..project import Project
    from ..report import FitReport
    from ..schemas.results import RefinementResult

#: The folder of the state directory that holds one record per running server.
SERVERS_DIR_NAME = "servers"

#: ``HistoryNode.notes`` keys: the reason, on the step offered, and the copy's
#: path, on every step that came with it.  Notes, and no new field on the node,
#: because a field is a stored-format change.
PROPOSED_NOTE = "proposed"
PROPOSED_FROM_NOTE = "proposed_from"
#: The settings the offered step was fitted under that are not the person's,
#: by name, on the step offered; and the person's answer to it, ``accepted`` or
#: ``declined``, absent while they have given none (WP-2392).
PROPOSED_SETTINGS_NOTE = "proposed_settings"
PROPOSAL_ANSWER_NOTE = "proposal_answer"
#: MVP (agent panel).  The proposal's title, on the step offered; the reason
#: the person gave with a Decline, beside the answer; and who committed a
#: step, written by the window on each step it commits (``"person"``).
PROPOSED_TITLE_NOTE = "proposed_title"
PROPOSAL_REASON_NOTE = "proposal_reason"
MADE_BY_NOTE = "by"
#: A proposal's title is a History row: at most this many characters.
TITLE_MAX = 60
#: The folder of the state directory that holds each window's copies, one
#: sub-folder per window process, so the window finds an agent's fits.
COPIES_DIR_NAME = "copies"
#: One long poll of :meth:`AttachedGui.wait`, in seconds; under ``_TIMEOUT``.
WAIT_SLICE = 90.0

#: What a window does with a proposal.  The person sets it, in the window.
AgentMode = Literal["approval", "auto"]

#: Why a proposal waits, as its author is told (:attr:`Proposal.waiting_because`).
WAITING = {
    "approval": "the window is in approval mode, so the person decides",
    "running": "the window is in auto mode, and the person's own fit was running "
               "when you proposed, so it asks them",
    "unapplied": "the window is in auto mode, and the person has typed edits they "
                 "have not applied, so it asks them",
    "moved": "the window is in auto mode, and the person has gone on to another "
             "step since the one your copy started from, so it asks them",
    "declined": "the window is in auto mode, and your steps go on from a proposal "
                "the person declined or went back from, so it asks them",
}

_SETTINGS = ("mode", "two_theta_limits", "excluded_regions")

#: Seconds a request may take.  A guard against a hung server, never a timer:
#: the report of a large model compiles it.
_TIMEOUT = 120.0

#: The window is on this machine, so a proxy the environment names is not asked.
_urlopen = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


class AttachError(RuntimeError):
    """No window to attach to, or the window refused; ``code`` is its reason."""

    def __init__(self, message: str, *, code: str = "NO_OPEN_GUI"):
        super().__init__(message)
        self.code = code


# ----------------------------------------------------------------------
# the discovery record
# ----------------------------------------------------------------------
def write_record(state_dir: Path, *, url: str) -> Path:
    """Record this process's server, and drop the records of dead ones.

    Only this machine's: a home folder shared by several (a cluster) holds
    records whose process ids mean nothing here, as ``runs.liveness_of`` says.
    """
    from ..runs import _pid_alive

    folder = Path(state_dir) / SERVERS_DIR_NAME
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    for old in folder.glob("*.json"):
        if (old.stem.isdigit() and _pid_alive(int(old.stem)) is False
                and _record_host(old) in (None, socket.gethostname())):
            old.unlink(missing_ok=True)
    path = folder / f"{os.getpid()}.json"
    tmp = path.with_suffix(".tmp")
    # created private, so the address is never readable between write and chmod
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"url": url, "pid": os.getpid(),
                   "host": socket.gethostname()}, fh)
    os.replace(tmp, path)
    return path


def _record_host(path: Path) -> str | None:
    """The machine a record was written on, ``None`` where it does not say."""
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("host")
    except (OSError, ValueError, AttributeError):
        return None


def _servers(state_dir: Path) -> list[dict]:
    """``/api/version`` of every recorded server that still answers."""
    found = []
    for path in sorted((state_dir / SERVERS_DIR_NAME).glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            version = _call(record["url"], "GET", "/api/version", timeout=5.0)
        except (OSError, ValueError, KeyError, TypeError, AttachError):
            continue
        if version.get("pid") == record.get("pid"):
            found.append({**version, "url": record["url"]})
    return found


def _call(url: str, method: str, path: str, body: dict | None = None, *,
          timeout: float = _TIMEOUT) -> dict:
    request = urllib.request.Request(
        url.rstrip("/") + path, method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    try:
        with _urlopen(request, timeout=timeout) as answer:
            out = json.load(answer)
    except urllib.error.HTTPError as exc:
        try:
            error = json.load(exc)["error"]
            message, code = error["message"], error["code"]
        except (OSError, ValueError, KeyError, TypeError):
            message, code = str(exc), "HTTP_ERROR"
        raise AttachError(message, code=code) from None
    except (OSError, http.client.HTTPException, ValueError) as exc:
        # a timeout or a closed connection while the answer is read is no
        # URLError, and another program may hold a dead window's port by now
        raise AttachError(f"the rietx window at {url} did not answer: "
                          f"{getattr(exc, 'reason', None) or exc!r}") from None
    if not isinstance(out, dict):
        raise AttachError(f"{url} is not a rietx window")
    return out


# ----------------------------------------------------------------------
# attaching
# ----------------------------------------------------------------------
def attach(project: str | Path | None = None, *,
           state_dir: str | Path | None = None) -> "AttachedGui":
    """The project open in a running ``rietx gui``.

    ``project`` is needed only where several windows are open: the project's
    path, or its folder name.  Raises :class:`AttachError` when nothing is
    open, when ``project`` is not, or when several are and none was named; the
    message lists what is open.  Reads only.
    """
    servers = [s for s in _servers(theme.state_dir(state_dir)) if s.get("project")]
    if project is not None:
        wanted = Path(project).expanduser()
        named = [s for s in servers
                 if Path(s["project"]).resolve() == wanted.resolve()]
        # a bare name alone: a path names one folder, and a namesake elsewhere
        # is another project
        if not named and len(wanted.parts) == 1:
            named = [s for s in servers if Path(s["project"]).name
                     in (wanted.name, wanted.name + PROJECT_SUFFIX)]
    else:
        named = servers
    if len(named) == 1:
        return AttachedGui._read(named[0]["url"])
    listing = "".join(f"\n  {s['project']}  ({s['url']})" for s in servers)
    if not servers:
        raise AttachError("no rietx window has a project open. The person opens "
                          "one with `rietx gui <project>.rex`. A project no window "
                          "has open is worked on in a copy of its folder.")
    if not named:
        raise AttachError(f"no rietx window has {str(project)!r} open. Open now:"
                          f"{listing}")
    raise AttachError(f"several rietx windows match; pass the project's path to "
                      f"attach():{listing}", code="SEVERAL_OPEN")


@dataclass(frozen=True)
class Proposal:
    """What :meth:`AttachedGui.propose` added to the person's history."""

    #: The steps' ids in the person's history, oldest first.
    nodes: list[str]
    #: The step the person takes with Make current: the last of ``nodes``.
    node: str
    #: The step of theirs the branch starts from.
    parent: str
    why: str
    #: Rwp there and here, as fractions; ``None`` where a step ran no fit.
    rwp_before: float | None
    rwp: float | None
    #: Mode, 2theta range and exclusions your step was fitted under where they
    #: are not the person's, as ``[theirs, yours]``.  Make current does not
    #: change their project's, so their next fit uses their own.
    settings_differ: dict[str, Any]
    #: ``"accepted"``: the window is in auto mode and made it current, so the
    #: person's working state is ``node``.  ``"waiting"``: their working state
    #: has not moved, and they will accept or decline it.  This is the answer at
    #: the moment of proposing; ``print(attach())`` says what became of it.
    status: Literal["waiting", "accepted"]
    #: Why it waits, in a sentence; ``None`` when it was accepted.
    waiting_because: str | None
    #: The History row's words (MVP).
    title: str | None = None

    def __str__(self) -> str:
        lines = [f"proposed as {self.node}, a branch of {len(self.nodes)} "
                 f"step(s) from {self.parent}: {self.why}"]
        if self.rwp is not None and self.rwp_before is not None:
            apart = (", not comparable: the settings below differ"
                     if self.settings_differ else "")
            lines.append(f"  Rwp {self.rwp_before:.2%} -> {self.rwp:.2%}{apart}")
        for name, (theirs, yours) in self.settings_differ.items():
            lines.append(f"  your copy's {name} is {yours!r} and theirs {theirs!r}; "
                         "their next fit uses their own, so tell them")
        if self.status == "accepted":
            lines.append(f"  accepted: the window is in auto mode, so {self.node} is "
                         "now the person's working state. They can go back to their "
                         "own step")
        else:
            lines.append(f"  waiting: {self.waiting_because}. Their working state has "
                         "not moved, and the window shows them the proposal")
        return "\n".join(lines)


def _verb_home(name: str) -> str | None:
    """How a copy ``p`` spells ``name``, read off the live classes."""
    from ..project import Project
    from ..refine import Refinement

    if name == "refinement" or hasattr(Project, name):
        return "p."
    return "p.refinement." if hasattr(Refinement, name) else None


@dataclass(frozen=True)
class AttachedGui:
    """The window :func:`attach` found, and its project as it stood then.

    The fields are read once.  Call :func:`attach` again for the state now.
    It reads, and it refines nothing: a :class:`~rietx.refine.Refinement` or
    :class:`~rietx.project.Project` verb asked of it raises, showing the call on
    a copy.
    """

    url: str
    #: The project's folder.  Read it through :meth:`copy_project`; the window writes it.
    path: Path
    #: The step the person's working state stands at.
    head: str
    #: The history, one dict per step as ``GET /api/history`` serves it.
    nodes: list[dict]
    #: ``"idle"``, ``"running"`` or ``"cancelling"``.
    running: str
    #: ``"approval"``: a proposal waits for the person.  ``"auto"``: the window
    #: makes it current as it lands.  The person sets it in the window, and a
    #: script cannot.
    proposal_mode: AgentMode
    #: The project's ``mode``, ``two_theta_limits`` and ``excluded_regions``,
    #: which their next fit uses.
    settings: dict[str, Any]
    #: Edits typed in the window and not applied, so in no step yet; ``None``
    #: when there are none.
    unapplied: dict | None
    #: The folder this one is a ``--scratch`` copy of, or ``None``.
    scratch_of: str | None
    #: The window's folder for copies: :meth:`copy_project` puts one there,
    #: so the window draws a fit running in it.  ``None`` from an older window.
    copies: Path | None = None
    #: The person's notes and answers the agent has not yet been given by
    #: :meth:`wait`, as they stood when this was read.
    unread: tuple = ()

    @classmethod
    def _read(cls, url: str) -> "AttachedGui":
        doc = _call(url, "GET", "/api/project")
        tree = _call(url, "GET", "/api/history")
        # ``attach=1`` tells the window an agent has reached it, so it shows
        # the note box
        agent = _call(url, "GET", "/api/agent?attach=1")
        inbox = _call(url, "GET", "/api/agent/inbox?peek=1")
        return cls(url=url, path=Path(_call(url, "GET", "/api/version")["project"]),
                   head=tree["head"], nodes=tree["nodes"],
                   running=_call(url, "GET", "/api/run/state")["state"],
                   proposal_mode=agent["mode"],
                   settings={k: doc["doc"][k] for k in _SETTINGS},
                   unapplied=_call(url, "GET", "/api/recovery")["draft"],
                   scratch_of=doc.get("scratch_of"),
                   copies=Path(agent["copies"]) if agent.get("copies") else None,
                   unread=tuple(inbox["items"]))

    def __getattr__(self, name: str):
        # reached only for a name this class does not have
        if not name.startswith("_"):
            on = _verb_home(name)
            if on is not None:
                raise AttributeError(
                    f"the attached window does not have {name!r}: the project is "
                    "the person's, and you work on a copy of it.\n"
                    "  p = live.copy_project()\n"
                    f"  {on}{name}{'' if name == 'refinement' else '(...)'}\n"
                    '  live.propose(p, "why")')
        raise AttributeError(
            f"{type(self).__name__!r} object has no attribute {name!r}; it has "
            "result(), report(), copy_project() and propose()")

    def __str__(self) -> str:
        at = next(n for n in self.nodes if n["id"] == self.head)
        fit = ("" if at["rwp"] is None else
               f", Rwp {at['rwp']:.2%}, {at['n_free']} refined")
        lines = [f"{self.path.name}, open at {self.url}",
                 f"  at {self.head} ({at['name'] or at['kind']}{fit}), "
                 f"{len(self.nodes)} steps, {self.running}"]
        lines.append("  " + ", ".join(f"{k} {v}" for k, v in self.settings.items()))
        if self.scratch_of:
            lines.append(f"  a scratch copy of {self.scratch_of}")
        if self.unapplied:
            lines.append("  the person has typed edits they have not applied; "
                         "copy_project() does not carry them (see .unapplied)")
        for n in self.nodes:
            if PROPOSED_NOTE in n["notes"]:
                on_line = self._on_head_line(n["id"])
                # taken outside a window (`ref.checkout`), it has no answer
                answer = n["notes"].get(PROPOSAL_ANSWER_NOTE,
                                        "accepted" if on_line else "waiting")
                if answer == "accepted" and not on_line:
                    answer = "accepted, and not their working state now"
                lines.append(f"  proposed {n['id']} ({answer}): "
                             f"{n['notes'][PROPOSED_NOTE]}")
        for item in self.unread:
            lines.append("  unread: " + _item_text(item))
        lines.append("  " + {
            "approval": "approval mode: a proposal waits for the person to accept it",
            "auto": "auto mode: the window makes a proposal current as it lands",
        }[self.proposal_mode] + " (theirs to set, in the window)")
        lines.append("  result() and report() read the fit on their screen; "
                     "copy_project() is a Project of your own; propose(p, why, "
                     "title=...) offers it back; wait() sleeps until the person "
                     "writes a note or answers")
        return "\n".join(lines)

    def _on_head_line(self, node_id: str) -> bool:
        parents = {n["id"]: n["parents"] for n in self.nodes}
        line, todo = set(), [self.head]
        while todo:
            at = todo.pop()
            if at not in line:
                line.add(at)
                todo.extend(parents.get(at, []))
        return node_id in line

    # -- reading ---------------------------------------------------------
    def result(self) -> "RefinementResult":
        """The :class:`RefinementResult` of the fit on the person's screen."""
        from ..schemas.results import RefinementResult

        return RefinementResult.model_validate(
            _call(self.url, "GET", "/api/result/whole"))

    def report(self) -> "FitReport":
        """The :class:`FitReport` of that fit, as ``ref.report()`` returns it."""
        from ..report import FitReport

        try:
            answer = _call(self.url, "GET", "/api/report")
        except AttachError as exc:
            if exc.code != "RUN_IN_FLIGHT":
                raise
            # not the window's words, whose "cancel it" would have an agent
            # stop the person's fit
            raise AttachError("the person's fit is running, and the report reads "
                              "the model it is moving: ask again when it has "
                              "ended", code=exc.code) from None
        return FitReport.model_validate(answer["report"])

    # -- working ---------------------------------------------------------
    def copy_project(self, into: str | Path | None = None) -> "Project":
        """A :class:`~rietx.project.Project` of your own, at the same step.

        In a new temporary folder, or inside ``into``.  ``p.path`` names it: a
        later script goes on with ``Project.open(path)``.  Nothing done in it
        reaches the window until :meth:`propose`.
        """
        from ..project import EXPORTS_DIR, HISTORY_FILE, LIVE_DIR, Project

        if into is None and self.copies is not None:
            self.copies.mkdir(parents=True, exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="rietx-copy-", dir=self.copies)
                    if into is None else into)
        dest = root / self.path.name
        if dest.resolve().is_relative_to(self.path.resolve()):
            raise ValueError(f"{dest} is in the person's own folder; pass another "
                             "`into`")
        shutil.copytree(self.path, dest, ignore=shutil.ignore_patterns(
            LIVE_DIR, EXPORTS_DIR, "series",
            # `Project.save`'s, gone again before it could be copied
            "*.json.tmp"))
        # a run in the window may be appending a step: keep the whole lines
        log = dest / HISTORY_FILE
        raw = log.read_bytes()
        log.write_bytes(raw[:raw.rfind(b"\n") + 1])
        return Project.open(dest)

    def propose(self, project: "Project | str | Path", why: str, *,
                title: str, node: str = "head") -> Proposal:
        """Offer your copy's step ``node`` to the person, as a branch.

        ``project`` is what :meth:`copy_project` returned, or its path.  ``node``
        is the step your copy stands at unless you name one, so name it after a
        side trial.  ``why`` is the sentence the person reads in the window's
        notice and beside the step, so say it in one.  The steps between their
        history and ``node`` are added to it.  In approval mode their working
        state stays where it is.  In auto mode it moves to ``node``, unless
        :attr:`Proposal.waiting_because` says why the window asks them instead.
        A fit running in the window is waited for.  Raises :class:`AttachError`
        when that fit goes on past a minute, for a copy of another project, and
        for a step they already have.  ``title`` is the History row's words,
        such as "Add hkl-dependent strain broadening": required, at most
        :data:`TITLE_MAX` characters, refused before any work.
        """
        _check_title(title)
        path = Path(getattr(project, "path", project)).resolve()
        if hasattr(project, "save") and path != self.path.resolve():
            project.save()  # an exclusion not saved yet is in no file to compare
        out = _call(self.url, "POST", "/api/history/propose",
                    {"copy": str(path), "why": why, "node": node,
                     "title": title.strip()})
        return Proposal(**out)

    def working(self, title: str) -> None:
        """Say in the window what you are doing now, in a few words.

        The feed shows "Agent: <title>" until :meth:`propose` or
        :meth:`no_offer`.  At most :data:`TITLE_MAX` characters.
        **Provisional name.**
        """
        _call(self.url, "POST", "/api/agent/working", {"title": _check_title(title)})

    def no_offer(self, title: str) -> None:
        """End the work :meth:`working` named with nothing to propose.

        The feed keeps a row "Agent: <title>, no proposal"; the history does
        not change.  **Provisional name.**
        """
        _call(self.url, "POST", "/api/agent/no_offer", {"title": _check_title(title)})

    def wait(self, timeout: float = 600.0) -> list[dict]:
        """Sleep until the person writes a note or answers a proposal.

        Returns what arrived, oldest first, each a dict with ``kind`` (``note``
        or ``decision``) and its words; an empty list when ``timeout`` seconds
        pass first.  Each item is returned once.  A note carries the 2theta
        range the person had in view.  **Provisional name.**
        """
        import time

        end = time.monotonic() + max(float(timeout), 0.0)
        while True:
            left = end - time.monotonic()
            slice_ = max(min(WAIT_SLICE, left), 0.0)
            got = _call(self.url, "GET", f"/api/agent/inbox?wait={slice_:.1f}",
                        timeout=slice_ + 15.0)["items"]
            if got or left <= WAIT_SLICE:
                return got


def _check_title(title) -> str:
    """A feed row's words: refused before any work when empty or too long."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("a title is needed: a few words the person reads as a row "
                         "in the window, such as 'Free the Lorentzian size'")
    if len(title.strip()) > TITLE_MAX:
        raise ValueError(f"the title is {len(title.strip())} characters and a row "
                         f"holds {TITLE_MAX}: shorten it")
    return title.strip()


def _item_text(item: dict) -> str:
    """One line for a note or a decision, as ``print(attach())`` shows it."""
    if item.get("kind") == "decision":
        reason = f": {item['reason']}" if item.get("reason") else ""
        return f"the person {item['answer']} {item['node']}{reason}"
    where = item.get("range")
    seen = (f" (viewing 2theta {where[0]:.2f} to {where[1]:.2f})"
            if where else "")
    return f"note{seen}: {item['text']}"
