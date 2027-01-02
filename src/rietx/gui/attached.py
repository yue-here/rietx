"""A script, or a person's agent, at the project they have open (WP-2390).

A project has one writer.  Two processes on one ``.rex`` both number their next
step ``n0007``, and the reload keeps one of the two (measured, WP-2390), so a
script beside an open GUI does not open the project's folder.  It takes a copy,
works there with the whole Python API, and offers what it found::

    from rietx.gui import attach

    live = attach()
    print(live)                    # the project, where it stands, unapplied edits
    live.view                      # the 2theta range and the row they are looking at
    live.report()                  # the FitReport of the fit on the person's screen
    p = live.copy_project()        # a Project of your own, at the same step
    p.refinement.use_preset("mccusker_default")      # what a standard fit refines
    p.refinement.set_vary("phases.*.profile.lor_size", True)      # and one more
    p.fit()
    live.propose(p, "the 2theta tails fit only with it", title="Free the Lorentzian size")
    for reply in live.wait_for_reply():      # a note, or their answer to the proposal
        print(reply)

:meth:`AttachedGui.propose` adds the steps to the person's history as a branch.
The person chooses in the window what happens next (WP-2392).  In approval mode
their working state stays where it was, and they accept the branch or decline it.
In auto mode the window makes it current, and they can go back.
:attr:`AttachedGui.proposal_mode` says which, and nothing here can change it.

The window's History tab shows the person what is going on (WP-2398): the
proposals, the fit running in a copy as it goes, and what
:meth:`AttachedGui.working` says.  They write notes there, and
:meth:`AttachedGui.wait_for_reply` brings those and their answers.

**How the window is found.**  ``rietx gui`` writes one record per server under
the state directory, readable by its owner alone, with the address, the
process id and the key every route asks for (WP-2403).  Jupyter, marimo and the
Claude Code editor extensions find their servers the same way.  The address is
asked again at :func:`attach`, so a record a crash left behind is skipped.
"""

from __future__ import annotations

import http.client
import json
import os
import shutil
import socket
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .._about import PROJECT_SUFFIX
from .._machine import is_here, machine_id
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
#: The words of its row in the window (WP-2398), on the step offered; the
#: settings offered with it, as JSON, ``name -> [theirs, yours]``; and what
#: became of it, absent while it waits (WP-2392).  ``accepted``: it was made current, by Accept, by auto or by a move
#: to its step, whether or not they stand there now.  ``declined``: by Decline.
#: Accepting a declined one overwrites it, and offering either again empties it,
#: which reads as waiting (:func:`proposal_answer`).  Until WP-2417 Go back wrote
#: ``declined`` too.
PROPOSED_SETTINGS_NOTE = "proposed_settings"
PROPOSAL_ANSWER_NOTE = "proposal_answer"
PROPOSED_TITLE_NOTE = "proposed_title"
#: How each phase is fitted after it, as JSON, ``name -> method``, for the phases
#: whose method it changes: by the mode it offers or by a mark in the model.
PROPOSED_METHODS_NOTE = "proposed_methods"
#: What the person said with a decline or a return.
PROPOSAL_REASON_NOTE = "proposal_reason"
#: Who made a step (WP-2398): :data:`PERSON` on each one an open window commits.
#: A proposal's steps are marked as its own, and any other step says nothing.
MADE_BY_NOTE = "made_by"
PERSON = "person"
#: Who wrote a step's label (WP-2417): :data:`PERSON` where it is a note written
#: in the window, since an edit's label is the window's own words for it.  The
#: History tab's graph keeps a branch in sight that has one.
NOTED_BY_NOTE = "noted_by"

#: A title is one row of a narrow panel.
TITLE_MAX = 60

#: Seconds one :meth:`AttachedGui.wait_for_reply` may last.  A coding agent's shell ends
#: a command at about two minutes, so a longer wait would be killed, not answered.
WAIT_MAX = 120.0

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
    "declined": "the window is in auto mode, and the person declined or went back "
                "from this proposal, or one it goes on from, so it asks them",
    "unread": "the window is in auto mode, and the person has sent something you "
              "have not read, so it asks them",
}

SETTINGS = ("mode", "two_theta_limits", "excluded_regions")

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


def proposal_answer(notes: dict[str, str]) -> str | None:
    """The person's answer to the proposal whose step has ``notes``, or ``None``
    while it waits: never offered to them, or offered again since they answered."""
    return notes.get(PROPOSAL_ANSWER_NOTE) or None


def check_title(title: object) -> str:
    """``title`` without its outer spaces, or a refusal a caller can act on."""
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        raise ValueError("title is empty: say in a few words what the person reads "
                         "as a row, such as 'Free the Lorentzian size'")
    if len(title) > TITLE_MAX:
        raise ValueError(f"title is {len(title)} characters and the row holds "
                         f"{TITLE_MAX}: put the rest in why")
    return title


# ----------------------------------------------------------------------
# the discovery record
# ----------------------------------------------------------------------
def write_record(state_dir: Path, *, url: str, key: str) -> Path:
    """Record this process's server, and drop the records of dead ones.

    Only this machine's: a home folder shared by several (a cluster) holds
    records whose process ids mean nothing here, as ``runs.liveness_of`` says.
    """
    from ..runs import _pid_alive

    folder = Path(state_dir) / SERVERS_DIR_NAME
    # the mode at the making is what Windows reads (Python 3.12.4 and later
    # give the folder to its owner), and the chmod is for one made before
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    for old in folder.glob("*.json"):
        if (old.stem.isdigit() and _pid_alive(int(old.stem)) is False
                and _record_host(old) is None):
            old.unlink(missing_ok=True)
    path = folder / f"{os.getpid()}.json"
    tmp = path.with_suffix(".tmp")
    # created private, so the key is never readable between write and chmod
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"url": url, "key": key, "pid": os.getpid(),
                   "host": socket.gethostname(), "machine": machine_id(),
                   # what the Claude Desktop add-on runs its tools with
                   # (WP-2404); a frozen program is no interpreter
                   "python": None if getattr(sys, "frozen", False) else sys.executable},
                  fh)
    os.replace(tmp, path)
    return path


def _record_host(path: Path) -> str | None:
    """The other computer a record was written on, ``None`` for this one or
    where it does not say."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        host = record.get("host")
        return None if host is None or is_here(host, record.get("machine")) else host
    except (OSError, ValueError, AttributeError):
        return None


def _elsewhere(state_dir: Path) -> set[str]:
    """The other computers that keep records in this folder.

    Their addresses mean this computer's ports here, and whoever listens there
    would be handed the key (WP-2403).
    """
    return {host for path in (state_dir / SERVERS_DIR_NAME).glob("*.json")
            if (host := _record_host(path)) is not None}


def _servers(state_dir: Path) -> list[dict]:
    """``/api/version`` of every server recorded here that still answers."""
    found = []
    for path in sorted((state_dir / SERVERS_DIR_NAME).glob("*.json")):
        if _record_host(path) is not None:
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            # a window of rietx 1.14 or earlier has no key and asks for none
            version = _call(record["url"], "GET", "/api/version",
                            key=record.get("key"), timeout=5.0)
        except (OSError, ValueError, KeyError, TypeError, AttachError):
            continue
        if version.get("pid") == record.get("pid"):
            found.append({**version, "url": record["url"], "key": record.get("key")})
    return found


def _call(url: str, method: str, path: str, body: dict | None = None, *,
          key: str | None = None, timeout: float = _TIMEOUT) -> dict:
    request = urllib.request.Request(
        url.rstrip("/") + path, method=method,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {key}"} if key else {})})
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
                          f"{getattr(exc, 'reason', None) or exc!r}",
                          code="NO_ANSWER") from None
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

    A window started with ``rietx gui --watch`` writes nothing and takes no
    proposal.  One watching a project counts, for reading, except beside a
    window a person works in on the same project.  One watching a folder of
    runs holds no project and is never chosen.  The message lists each as
    watching.
    """
    where = theme.state_dir(state_dir)
    found = [s for s in _servers(where) if s.get("project")]
    # a watched project still reads, and its propose says why it is refused
    # (WP-2391); a window on another project is another reading, so several
    # still refuse (Rule 1), and only the same project's own window outranks it
    named = _named([s for s in found if s.get("watching") != "folder"], project)
    worked = {_key(s) for s in named if not s.get("watching")}
    named = [s for s in named if not (s.get("watching") and _key(s) in worked)]
    if len(named) > 1:
        # a window whose project another took over still shows it (WP-2397)
        named = [s for s in named if not s.get("taken_over")] or named
    if len(named) == 1:
        return AttachedGui._read(named[0]["url"], named[0]["key"])
    listing = "".join(f"\n  {s['project']}  ({s['url']})" + _WATCHING.get(s.get("watching"), "")
                      for s in found)
    if not named and project is not None and _named(found, project):
        raise AttachError(f"{str(project)!r} is a folder of runs a window is watching, and "
                          f"holds no project. Open now:{listing}", code="NO_PROJECT")
    if not found or (not named and project is None):
        # a window started with --state-dir records itself in that folder alone
        raise AttachError(f"no rietx window recorded in {where / SERVERS_DIR_NAME} has "
                          "a project open. The person opens one with `rietx gui "
                          "<project>.rex`. A window started with `--state-dir DIR` is "
                          "found with attach(state_dir=DIR). A project no window has "
                          "open is worked on in a copy of its folder."
                          + (f" Watching only:{listing}" if found else "")
                          + (f" Windows recorded on {', '.join(sorted(others))} are found "
                             f"from there, and this computer is {socket.gethostname()}."
                             if (others := _elsewhere(where)) else ""))
    if not named:
        raise AttachError(f"no rietx window has {str(project)!r} open. Open now:"
                          f"{listing}")
    raise AttachError(f"several rietx windows match; pass the project's path to "
                      f"attach():{listing}", code="SEVERAL_OPEN")


#: How a list of windows marks a ``--watch`` one, by what it follows.
_WATCHING = {"project": "  watching: it writes nothing and takes no proposal",
             "folder": "  watching a folder of runs: it holds no project"}


def _key(server: dict) -> Path:
    return Path(server["project"]).resolve()


def _named(servers: list[dict], project: str | Path | None) -> list[dict]:
    """The servers showing ``project``, or all of them where it is ``None``."""
    if project is None:
        return servers
    wanted = Path(project).expanduser()
    named = [s for s in servers if Path(s["project"]).resolve() == wanted.resolve()]
    # a bare name alone: a path names one folder, and a namesake elsewhere
    # is another project
    if not named and len(wanted.parts) == 1:
        named = [s for s in servers if Path(s["project"]).name
                 in (wanted.name, wanted.name + PROJECT_SUFFIX)]
    return named


@dataclass(frozen=True)
class Proposal:
    """What :meth:`AttachedGui.propose` added to the person's history.

    ``node`` is the step they take, the last of ``nodes``, and ``parent`` the step
    of theirs it starts from.  ``status`` is ``"waiting"`` or ``"current"``, and
    ``waiting_because`` says why it waits.  ``project_settings`` maps each setting offered
    to theirs and yours.  ``rwp`` is ``None`` where no fit was offered.  ``unread`` is
    what the person had sent and :meth:`AttachedGui.wait_for_reply` had not brought you.
    """

    #: The steps' ids in the person's history, oldest first.
    nodes: list[str]
    #: The step the person takes with Accept: the last of ``nodes``.
    node: str
    #: The step of theirs the branch starts from.
    parent: str
    #: The words of its row, and the reason under it.
    title: str
    why: str
    #: Rwp there and here, as fractions; ``None`` where a step ran no fit.
    rwp_before: float | None
    rwp: float | None
    #: The settings you offered with the steps, as ``name -> [theirs, yours]``.
    #: Accepting applies them with the steps, and going back puts theirs back.
    project_settings: dict[str, Any]
    #: ``"current"``: the window is in auto mode and made it current, so the
    #: person's working state is ``node``.  ``"waiting"``: their working state
    #: has not moved, and they will accept or decline it.  This is the answer at
    #: the moment of proposing; ``print(attach())`` says what became of it.
    status: Literal["waiting", "current"]
    #: Why it waits, in a sentence; ``None`` when it is current.
    waiting_because: str | None
    #: What the person has sent and you have not read, oldest first.
    unread: "list[Reply]"

    def __str__(self) -> str:
        lines = [f"proposed as {self.node}, a branch of {len(self.nodes)} "
                 f"step(s) from {self.parent}: {self.title}"]
        if self.rwp is not None and self.rwp_before is not None:
            apart = (", not comparable: the two fits count different channels"
                     if {"two_theta_limits", "excluded_regions"} & self.project_settings.keys()
                     else "")
            lines.append(f"  Rwp {self.rwp_before:.2%} -> {self.rwp:.2%}{apart}")
        for name, (theirs, yours) in self.project_settings.items():
            lines.append(f"  with {name} {theirs!r} -> {yours!r}")
        if self.status == "current":
            lines.append(f"  current: the window is in auto mode, so {self.node} is "
                         "now the person's working state. They can go back to their "
                         "own step")
        else:
            lines.append(f"  waiting: {self.waiting_because}. Their working state has "
                         "not moved, and the window shows them the proposal. wait_for_reply() "
                         "brings their answer")
        lines += [f"  not read yet, and wait_for_reply() brings it: {reply}"
                  for reply in self.unread]
        lines.append("  for what you try next, attach() again and take a new "
                     "copy_project(): it starts from the step they then stand at")
        return "\n".join(lines)


@dataclass(frozen=True)
class Reply:
    """What the person sent their agent through the window.

    ``kind`` is ``"note"``, ``"accepted"``, ``"declined"``, ``"went_back"`` (they
    left a proposal that was current) or ``"stopped"`` (they stopped your fit).  ``text`` is the note or the reason, empty
    when they gave none.  ``node`` is the proposal answered, or the step they stood
    at as they wrote.  ``two_theta`` is the range they were looking at, ``None``
    for the whole pattern.
    """

    #: ``"note"``: they wrote one.  ``"accepted"``, ``"declined"``: their answer
    #: to a proposal, and the last one stands: an accept can follow a decline or
    #: a return.  ``"went_back"``: they left one that was current.
    #: ``"stopped"``: they stopped a fit in your copy.
    kind: Literal["note", "accepted", "declined", "went_back", "stopped"]
    #: The note, or the reason they gave; empty when they gave none.
    text: str
    #: The proposal answered, or the step they stood at as they wrote.
    node: str
    #: The 2theta range they were looking at, or ``None`` for the whole pattern.
    two_theta: tuple[float, float] | None

    def __str__(self) -> str:
        if self.kind == "note":
            at = ("" if self.two_theta is None else
                  " at {:.2f} to {:.2f} degrees 2theta".format(*self.two_theta))
            return f"note{at}, standing at {self.node}: {self.text}"
        if self.kind == "stopped":
            return ("the person stopped your fit: start no other until they write why, "
                    "in a note or in your chat")
        said = {"accepted": "accepted", "declined": "declined",
                "went_back": "went back from"}[self.kind]
        line = f"the person {said} {self.node}"
        if self.kind == "accepted":
            return line
        if self.text:
            return f"{line}: {self.text}"
        # going back is also how they look at their own fit again
        return (line + ", and gave no reason"
                + (", perhaps only to look at their own fit" if self.kind == "went_back" else "")
                + ": offer nothing more until they write, in a note or in your chat")


@dataclass(frozen=True)
class View:
    """What the person has on screen, as their page last said it (WP-2401).

    Read it when they say "this peak" or "this atom".  The reflections in
    ``two_theta`` are in ``result().ticks``, and ``result().tick_hkl`` beside
    them.  It holds what shows: a choice made on a tab they have left is not in
    it.  It follows the page within a second, and a browser that crashed leaves
    its last one.

    The person can keep any of it from you, and ``withheld`` says which.  Ask
    them what they mean then, and do not guess it from the fit.
    """

    #: The graph that is up, such as ``"pattern"`` or ``"structure"``; ``None``
    #: when the graphs are hidden.
    graph: str | None
    #: The 2theta range that graph is zoomed to.  ``None``: all of it, or a
    #: graph with no zoom, so read it with ``graph``.
    two_theta: tuple[float, float] | None
    #: The dot-paths of the parameters and atoms they have selected, as
    #: ``"phases.0.atoms.O5"``.  ``[]``: none.  ``None``: withheld.
    selected: list[str] | None
    #: The 2theta of the peak they have selected in the peak list.
    selected_peak: float | None
    #: The label of the series' pattern that is drawn, or marked on the
    #: ``"map"``.  ``None`` on ``"pattern"``: the project's own, which
    #: :meth:`AttachedGui.result` reads.  ``"trends"`` draws no one pattern.
    pattern_label: str | None
    #: The names of the fields above that the person withheld.  Each is ``None``
    #: and says nothing of the screen, but ``selected`` holds what they chose since.
    withheld: list[str] = field(default_factory=list)
    #: The person turned this off in the window's Settings, so every field is withheld.
    turned_off: bool = False

    def __str__(self) -> str:
        if self.turned_off:
            return ("not told: the person turned this off in the window's Settings. "
                    "Ask them what they mean")
        at = ("" if self.graph is None else f"the {self.graph} graph" + (
            "" if self.two_theta is None else
            " at {:.2f} to {:.2f} degrees 2theta".format(*self.two_theta)))
        if self.pattern_label is not None:
            at += f", drawing {self.pattern_label} of a series, which result() does not read"
        chosen = list(self.selected or [])
        if self.selected_peak is not None:
            chosen.append(f"the peak at {self.selected_peak:.3f}")
        return "; ".join(filter(None, [
            at, "selected " + ", ".join(chosen) if chosen else "",
            f"the person withheld {', '.join(self.withheld)}" if self.withheld else "",
        ])) or "no graph"


def _view(said: dict | None) -> "View | None":
    if said is None:
        return None
    return View(**{**said, "two_theta": tuple(said["two_theta"])
                   if said["two_theta"] else None})


def _replies(items: list[dict]) -> "list[Reply]":
    return [Reply(kind=i["kind"], text=i.get("text") or "", node=i["node"],
                  two_theta=tuple(i["two_theta"]) if i.get("two_theta") else None)
            for i in items]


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
    #: The step the person's working state stands at, or the one a watching
    #: window shows: what :meth:`result` answers for.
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
    project_settings: dict[str, Any]
    #: Edits typed in the window and not applied, so in no step yet; ``None``
    #: when there are none.
    unapplied: dict | None
    #: The folder this one is a ``--scratch`` copy of, or ``None``.
    scratch_of: str | None
    #: What the person has sent and :meth:`wait_for_reply` has not brought you yet.
    #: Looking here does not mark it read.
    unread: "list[Reply]"
    #: What the person has on screen: the 2theta range and what they have
    #: selected.  ``None`` when no page has said, as after they close it.  What
    #: they keep from you is named in its ``withheld`` and is never ``None`` here.
    view: "View | None"
    #: What every call carries, kept out of the repr.
    _key: str | None = field(default=None, repr=False)
    #: The project's own head, where a watching window shows another step.
    _newest: str | None = field(default=None, repr=False)

    def _call(self, method: str, path: str, body: dict | None = None, *,
              timeout: float = _TIMEOUT) -> dict:
        return _call(self.url, method, path, body, key=self._key, timeout=timeout)

    @classmethod
    def _read(cls, url: str, key: str | None = None) -> "AttachedGui":
        def ask(path: str) -> dict:
            return _call(url, "GET", path, key=key)

        doc = ask("/api/project")
        tree = ask("/api/history")
        # a watching window's history has the other program's head, and its
        # project the step it draws (WP-2402)
        watch = doc.get("watch") or {}
        shown = tree["head"] if watch.get("following", True) else doc["head"]
        # one look: what waits to be read, and what is on the person's screen
        look = ask("/api/agent/wait_for_reply?look=1")
        return cls(url=url, path=Path(ask("/api/version")["project"]),
                   head=shown, nodes=tree["nodes"],
                   _newest=None if shown == tree["head"] else tree["head"],
                   running=ask("/api/run/state")["state"],
                   proposal_mode=ask("/api/agent")["mode"],
                   project_settings={k: doc["doc"][k] for k in SETTINGS},
                   unapplied=ask("/api/recovery")["draft"],
                   scratch_of=doc.get("scratch_of"),
                   unread=_replies(look["items"]),
                   # a window of an earlier rietx does not say
                   view=_view(look.get("view")),
                   _key=key)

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
                    '  live.propose(p, "why", title="what")')
        raise AttributeError(
            f"{type(self).__name__!r} object has no attribute {name!r}; it has "
            "result(), report(), copy_project(), propose(), working(), "
            "finish_without_proposal() and wait_for_reply()")

    def __str__(self) -> str:
        at = next(n for n in self.nodes if n["id"] == self.head)
        fit = ("" if at["rwp"] is None else
               f", Rwp {at['rwp']:.2%}, {at['n_free']} refined")
        # read once: printed after a wait, a proposal still says "waiting"
        lines = [f"{self.path.name}, open at {self.url}, as attach() read it. "
                 "Call attach() again for the state now.",
                 f"  at {self.head} ({at['name'] or at['kind']}{fit}), "
                 f"{len(self.nodes)} steps, {self.running}"]
        if self._newest is not None:
            lines.append(f"  the window watches another program's project; "
                         f"the newest step is {self._newest}")
        lines.append("  " + ", ".join(f"{k} {v}" for k, v in self.project_settings.items()))
        if self.view is not None:
            lines.append(f"  on the person's screen: {self.view}")
        if self.scratch_of:
            lines.append(f"  a scratch copy of {self.scratch_of}")
        if self.unapplied:
            lines.append("  the person has typed edits they have not applied; "
                         "copy_project() does not carry them (see .unapplied)")
        lines += [f"  proposed {n['id']} ({answer}): "
                  f"{n['notes'].get(PROPOSED_TITLE_NOTE) or n['notes'][PROPOSED_NOTE]}"
                  for n, answer in self._offers()]
        lines += [f"  not read yet: {reply}" for reply in self.unread]
        lines.append("  " + {
            "approval": "approval mode: a proposal waits for the person to accept it",
            "auto": "auto mode: the window makes a proposal current as it lands",
        }[self.proposal_mode] + " (theirs to set, in the window)")
        lines.append("  result() and report() read the fit on their screen; "
                     "copy_project() is a Project of your own; propose(p, why, title=...) "
                     "offers it back; wait_for_reply() brings their notes and answers")
        return "\n".join(lines)

    def _offers(self) -> list[tuple[dict, str]]:
        """Each proposed step, and what became of it in words."""
        out = []
        for n in self.nodes:
            if PROPOSED_NOTE in n["notes"]:
                on_line = self._on_head_line(n["id"])
                # taken outside a window (`ref.checkout`), it has no answer
                answer = proposal_answer(n["notes"]) or ("accepted" if on_line else "waiting")
                if answer == "accepted":
                    answer = "current" if on_line else "was current, and they left it"
                out.append((n, answer))
        return out

    def _on_head_line(self, node_id: str) -> bool:
        parents = {n["id"]: n["parents"] for n in self.nodes}
        line, todo = set(), [self._newest or self.head]
        while todo:
            at = todo.pop()
            if at not in line:
                line.add(at)
                todo.extend(parents.get(at, []))
        return node_id in line

    def _mine(self) -> str:
        """Names the project this is about, so a window that has moved on says so."""
        return urllib.parse.urlencode({"project": str(self.path)})

    # -- reading ---------------------------------------------------------
    def result(self) -> "RefinementResult":
        """The :class:`RefinementResult` of the fit on the person's screen."""
        from ..schemas.results import RefinementResult

        return RefinementResult.model_validate(
            self._call("GET", f"/api/result/whole?{self._mine()}"))

    def report(self) -> "FitReport":
        """The :class:`FitReport` of that fit, as ``ref.report()`` returns it."""
        from ..report import FitReport

        try:
            answer = self._call("GET", f"/api/report?{self._mine()}")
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

        In a temporary folder the window follows, or inside ``into``.  A fit in
        the first is drawn in the window as it goes, and the person can stop it:
        it then raises :class:`~rietx.RefinementCancelled`, or ends at a step.
        ``p.path`` names the copy: a later script goes on with
        ``Project.open(path)``.  Nothing done in it enters the person's history
        until :meth:`propose`.
        """
        from .._writer import WRITER_FILE
        from ..project import EXPORTS_DIR, HISTORY_FILE, LIVE_DIR, Project

        source = self.path
        if into is None:
            told = self._call("POST", "/api/agent/copies", {"project": str(self.path)})
            # the person may have renamed it; an earlier rietx does not say
            source = Path(told.get("project", source))
            into = tempfile.mkdtemp(prefix="copy-", dir=told["folder"])
        root = Path(into)
        dest = root / source.name
        if dest.resolve().is_relative_to(source.resolve()):
            raise ValueError(f"{dest} is in the person's own folder; pass another "
                             "`into`")
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns(
            LIVE_DIR, EXPORTS_DIR, "series", f"{WRITER_FILE}*",
            # `Project.save`'s, gone again before it could be copied
            "*.json.tmp"))
        # a run in the window may be appending a step: keep the whole lines
        log = dest / HISTORY_FILE
        raw = log.read_bytes()
        log.write_bytes(raw[:raw.rfind(b"\n") + 1])
        project = Project.open(dest)
        if self._newest is not None:
            project.refinement.checkout(self.head)
        return project

    def propose(self, project: "Project | str | Path", why: str, *, title: str,
                project_settings: Sequence[str] = (), node: str = "head") -> Proposal:
        """Offer your copy's step ``node`` to the person, as a branch.

        ``project`` is what :meth:`copy_project` returned, or its path.  ``node``
        is the step your copy stands at unless you name one, so name it after a
        side trial.  ``title`` says what you changed, in at most
        60 characters (:data:`TITLE_MAX`), such as "Add hkl-dependent strain
        broadening": it is the row the person reads.  ``why`` is the reason
        under it, so say it in one sentence.

        ``project_settings`` names the project settings that go with the steps, out of
        ``mode``, ``two_theta_limits`` and ``excluded_regions``.  Accepting
        applies your copy's values.  A step made under a setting that is not
        the person's, and that you do not name, is refused.  So is a name whose
        value is the same in both.

        A step you offered before and they declined or left waits for them again,
        under the new title and reason.  Offer it again when they ask for it.

        The steps between their history and ``node`` are added to it.  In
        approval mode their working state stays where it is.  In auto mode it
        moves to ``node``, unless :attr:`Proposal.waiting_because` says why the
        window asks them instead.  A fit running in the window is waited for.
        Raises :class:`ValueError` for a title that is empty or too long, and
        :class:`AttachError` when that fit goes on past a minute, for a copy of
        another project, for an offer that still waits or that they have taken, and
        for a step they already have.
        """
        title = check_title(title)
        if isinstance(project_settings, str) or set(project_settings) - set(SETTINGS):
            raise ValueError(f"project_settings is a list of names out of {list(SETTINGS)}, "
                             f"not {project_settings!r}")
        path = Path(getattr(project, "path", project)).resolve()
        if hasattr(project, "save") and path != self.path.resolve():
            project.save()  # an exclusion not saved yet is in no file to compare
        # the project is in the address, where a window of an earlier rietx
        # lets it be
        out = self._call("POST", f"/api/history/propose?{self._mine()}",
                    {"copy": str(path), "title": title, "why": why, "node": node,
                     "project_settings": list(project_settings)})
        return Proposal(**{**out, "unread": _replies(out["unread"])})

    # -- telling and hearing ---------------------------------------------
    def working(self, title: str) -> None:
        """Say in the window what you are doing, before you start on it.

        The person sees "Agent: ``title``" until you propose, call
        :meth:`finish_without_proposal` or :meth:`wait_for_reply`.  The title you end with may be
        another.  At most :data:`TITLE_MAX` characters.
        """
        self._call("POST", "/api/agent/working",
              {"title": check_title(title), "project": str(self.path)})

    def finish_without_proposal(self, title: str) -> None:
        """Say that a try ended with nothing to propose, and what it was.

        The window keeps it as a row, such as "Preferred orientation did not
        help".  The person's history gains nothing.  At most :data:`TITLE_MAX`
        characters.
        """
        self._call("POST", "/api/agent/finish_without_proposal",
              {"title": check_title(title), "project": str(self.path)})

    def wait_for_reply(self, seconds: float = 100.0) -> "list[Reply]":
        """Wait for a note or an answer from the person, and return what came.

        Returns as soon as there is something, oldest first, and an empty list
        after ``seconds``, which says only that the time passed.  Each is
        returned once.  At most :data:`WAIT_MAX`
        seconds: call it again to go on waiting.  The window shows the person
        that you are waiting, and with 0 seconds you are not.  Raises
        :class:`AttachError` once they have opened another project.  What they had
        sent about this one waits, and this call brings it when they have opened
        this one again.
        """
        if not 0 <= seconds <= WAIT_MAX:
            raise ValueError(f"seconds is at most {WAIT_MAX:g}, not {seconds!r}: call "
                             "wait_for_reply() again to go on waiting")
        return _replies(self._call("GET",
                              f"/api/agent/wait_for_reply?seconds={seconds:g}&{self._mine()}",
                              timeout=seconds + 15.0)["items"])
