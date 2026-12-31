"""The projects of a folder, each with its state, for the project bar (WP-2438).

A person with twenty patterns of one sample has twenty projects in one folder,
and wants to know which are fitted, how well, and which one a fit is running in.
:class:`ProjectList` answers that for the ``.rex`` folders directly inside a
folder.

Under a project it lists the working copies an agent made of it through this
window, and its files when they are asked for: the pattern, the exports and a
saved series' patterns.  The package's own files are left out.

It opens no project, takes no claim and writes nothing (WP-2397).  What it says
of a fit comes from the project's own history log, read here as plain JSON:
``RefinementTree.load`` checks every number of every step, which this list does
not show.  The two agree on the head, on the steps before it and on which notes
stand, and ``tests/test_gui_project_bar.py`` holds them equal.  A row is read
again only when its ``project.json`` or its log has changed.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import _writer, runs
from .._about import PROJECT_SUFFIX
from ..project import EXPORTS_DIR, HISTORY_FILE, LIVE_DIR, PROJECT_JSON
from . import series_store
from .attached import PROPOSAL_ANSWER_NOTE, PROPOSED_NOTE
from .runreader import RunReader


def waiting(order: Collection[str], parents: Mapping[str, Collection[str]],
            notes: Mapping[str, Mapping[str, str]], head: str | None,
            ) -> tuple[list[str], list[str]]:
    """The proposed steps with no answer, and those another does not go on from.

    The one rule for "an offer waits", asked of a live tree by the session and
    of a log by :func:`read_log`.
    """
    def line(node: str | None) -> set[str]:
        seen: set[str] = set()
        stack = [node]
        while stack:
            at = stack.pop()
            if at is not None and at not in seen and at in parents:
                seen.add(at)
                stack.extend(parents[at])
        return seen

    # one the person already stands on or past was taken outside this window
    mine = line(head)
    open_ = [k for k in order if PROPOSED_NOTE in notes[k]
             and PROPOSAL_ANSWER_NOTE not in notes[k] and k not in mine]
    # a proposal another one goes on from is part of that one
    behind = {k for tip in open_ for k in line(tip) if k != tip}
    return open_, [k for k in open_ if k not in behind]


#: The steps that leave every value as it was: a refine box ticked, a row held.
_KEEPS_VALUES = ("set_vary", "set_hold")


@dataclass(frozen=True)
class LogFacts:
    """What a project's history says of its fit."""

    #: the last fit's Rwp at or before the step the project stands at, along
    #: first parents, as the status bar's; ``None`` where nothing was fitted
    rwp: float | None = None
    #: the model was changed after that fit
    edited: bool = False
    #: the agent's proposals that wait for an answer
    offers: int = 0
    #: each phase's name and space group
    phases: tuple[tuple[str, str], ...] = ()


def read_log(path: Path) -> LogFacts:
    """Read a history log's facts.  Raises ``OSError`` or ``ValueError``."""
    nodes: dict[str, dict] = {}
    notes: dict[str, dict[str, str]] = {}
    head: str | None = None
    began = False
    lines = path.read_bytes().split(b"\n")
    for at, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
        except ValueError:
            if at == len(lines):    # a program stopped while it wrote this line,
                break               # or is writing it now
            raise
        kind = record.get("record")
        if kind == "header":        # the last tree of a log is the project's
            nodes, notes, head, began = {}, {}, None, True
        elif kind == "node":
            node = record["node"]
            head = node["id"]
            nodes[head] = node
            notes[head] = dict(node.get("notes") or {})
        elif kind == "annotation":
            said = record["annotation"]
            head = (said.get("refs") or {}).get("head", head)
            if said.get("node_id") in notes:
                notes[said["node_id"]].update(said.get("notes") or {})
    if not began:
        raise ValueError(f"{path}: no header record; not a history log")
    if head not in nodes:
        return LogFacts()

    at_node: str | None = head
    rwp, edited = None, False
    while at_node in nodes:
        stats = (nodes[at_node].get("metrics") or {}).get("statistics")
        if stats is not None:
            value = float(stats["rwp"])     # "NaN" where the schema wrote one
            rwp = value if math.isfinite(value) else None
            break
        if (nodes[at_node].get("action") or {}).get("kind") not in _KEEPS_VALUES:
            edited = True
        at_node = next(iter(nodes[at_node].get("parents") or ()), None)
    else:
        edited = False      # there is no fit to be after
    parents = {k: node.get("parents") or () for k, node in nodes.items()}
    phases = ((nodes[head].get("state") or {}).get("structure") or {}).get("phases") or ()
    return LogFacts(rwp, edited, len(waiting(nodes, parents, notes, head)[1]),
                    tuple((str(p.get("name", "")), str(p.get("space_group", "")))
                          for p in phases))


def natural(name: str) -> tuple[list[Any], str]:
    """Sort ``scan_2`` before ``scan_10``, as a file manager does."""
    return ([int(part) if i % 2 else part.casefold()
             for i, part in enumerate(re.split(r"([0-9]+)", name))], name)


class ProjectList:
    """The rows, with what makes the next reading cheap.

    One caller at a time: :meth:`GuiSession.projects` holds the lock.
    """

    def __init__(self) -> None:
        self._facts: dict[Path, tuple[tuple, LogFacts | None]] = {}
        self._folders: list[Path] = []
        self._runs = RunReader(lambda: self._folders)

    def read(self, folder: Path | None, recent: list[dict],
             open_: Path | None, *, copies: Mapping[Path, Path] | None = None,
             title: Callable[[Path, Path, "runs.Run | None"], str | None] = lambda *_: None,
             files: Collection[str] = ()) -> tuple[list[dict], list[dict]]:
        """The projects of ``folder``, and the recent ones from anywhere else.

        ``open_`` is the project on screen.  It is listed wherever it is.
        ``copies`` gives a project's folder of agent's copies, ``title`` what
        the agent calls the work in one, given the fit running there, and
        ``files`` the paths of the projects whose files are wanted.
        """
        here = _projects_in(folder) if folder is not None else set()
        opened = {Path(row["path"]): row for row in recent}
        if open_ is not None:
            opened.setdefault(open_, {})
        inside = here | {p for p in opened if p.parent == folder}
        paths = inside | opened.keys()
        # a fit claims its project (WP-2397), so only a claimed one can be running,
        # and the records of every fit an unclaimed one ever had stay unread
        made = {p: _copies_in(root) for p, root in (copies or {}).items() if p in paths}
        read = paths | {copy for of in made.values() for copy in of}
        self._folders = [path / LIVE_DIR for path in read
                         if _is_file(path / _writer.WRITER_FILE)]
        going = {run.path.parent.parent: run for run, says in self._runs.look()
                 if says.state == "running"}
        self._facts = {p: kept for p, kept in self._facts.items() if p in read}

        def rows(which: set[Path]) -> list[dict]:
            return [{**self._row(p, opened.get(p, {}), going.get(p), p == open_),
                     "copies": [{**self._copy(c, going.get(c)),
                                 "title": title(p, c, going.get(c))}
                                for c in made.get(p, ())],
                     "files": files_in(p) if str(p) in files else None}
                    for p in sorted(which, key=lambda p: (natural(p.stem), str(p)))]
        return rows(inside), rows(paths - inside)

    def _row(self, path: Path, recent: dict, run: "runs.Run | None",
             is_open: bool) -> dict:
        there = _is_file(path / PROJECT_JSON)
        facts = self._read(path) if there else None
        known = facts or LogFacts()
        return {
            "path": str(path), "name": path.stem, "open": is_open,
            "missing": not there,
            "in_use": there and _writer.other_writer(path) is not None,
            "run": None if run is None or not there else _progress(run.status),
            # a project whose log cannot be read has a row and no state
            "read": facts is not None,
            "rwp": known.rwp, "edited": known.edited, "offers": known.offers,
            "phases": [list(p) for p in known.phases] or recent.get("phases", []),
            "opened_utc": recent.get("opened_utc"),
        }

    def _copy(self, path: Path, run: "runs.Run | None") -> dict:
        facts = self._read(path)
        known = facts or LogFacts()
        return {"path": str(path), "run": None if run is None else _progress(run.status),
                "read": facts is not None, "rwp": known.rwp, "edited": known.edited}

    def _read(self, path: Path) -> LogFacts | None:
        log = path / HISTORY_FILE
        stamp = (_stamp(path / PROJECT_JSON), _stamp(log))
        kept = self._facts.get(path)
        if kept is not None and kept[0] == stamp:
            return kept[1]
        try:
            doc = json.loads((path / PROJECT_JSON).read_text(encoding="utf-8"))
            named = doc.get("history_file", HISTORY_FILE)
            if named != HISTORY_FILE:   # its stamp is not known until it is named
                log = path / named
                stamp = (stamp[0], _stamp(log))
                if kept is not None and kept[0] == stamp:
                    return kept[1]
            facts = read_log(log)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            facts = None
        self._facts[path] = (stamp, facts)
        return facts


def _projects_in(folder: Path) -> set[Path]:
    """The project folders directly inside ``folder``."""
    try:
        return {p.resolve() if p.is_symlink() else p for p in folder.iterdir()
                if p.suffix == PROJECT_SUFFIX and not p.name.startswith(".")
                and _is_file(p / PROJECT_JSON)}
    except OSError:     # gone, or not this user's to read
        return set()


def _copies_in(root: Path) -> list[Path]:
    """An agent's copies in the folder this window made for them, oldest first:
    ``copy_project`` puts each in a folder of its own."""
    try:
        made = [(home.stat().st_mtime_ns, home.name, home) for home in root.iterdir()]
    except OSError:     # cleared away, as a temporary folder can be
        return []
    found = []
    for *_, home in sorted(made):
        try:
            found += [p for p in home.iterdir() if _is_file(p / PROJECT_JSON)]
        except OSError:
            continue
    return found


def files_in(project: Path) -> list[dict]:
    """A person's own files in a project: its pattern, what it exported and the
    patterns of its saved series, each group by name.  No folder is walked into."""
    try:
        doc = json.loads((project / PROJECT_JSON).read_text(encoding="utf-8"))
        named = [project / str(ref["filename"]) for ref in doc["patterns"]]
    except (OSError, ValueError, KeyError, TypeError):
        named = []
    # the name is out of a file a person can edit
    found = [("pattern", p) for p in named
             if p.resolve().is_relative_to(project.resolve()) and _is_file(p)]
    for kind, folder in (("export", project / EXPORTS_DIR),
                         ("series", series_store.series_dir(project) / series_store.DATA_DIR)):
        try:
            inside = [p for p in folder.iterdir() if not p.name.startswith(".") and _is_file(p)]
        except OSError:
            continue
        found += [(kind, p) for p in sorted(inside, key=lambda p: natural(p.name))]
    return [{"path": str(p), "name": p.name, "kind": kind} for kind, p in found]


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _stamp(path: Path) -> tuple | None:
    return runs._fingerprint(runs._stat(path))


def _progress(status: "runs.RunStatus | None") -> dict:
    """How far a run has got: the pattern of a series, else the stage."""
    at, of = None, None
    if status is not None and status.series_index is not None:
        at, of = status.series_index + 1, status.series_n
    elif status is not None:
        at, of = status.index, status.n_stages
    return {"what": "fitting", "index": at, "of": of}
