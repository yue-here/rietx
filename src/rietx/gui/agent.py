"""What the agent panel shows, apart from the history it reads (WP-2398).

The panel is one list in time order: the person's notes, the agent's proposals,
and each side's work on the fit.  The steps are in the history, and
:func:`turns` folds them into the panel's rows.  :class:`AgentDesk` holds what
is in no step: the person's notes and answers on their way to the agent, what
the agent says it is doing, the rows for work that added no step, and the
folder of its copies.  It is this window's, one for each project, and it waits
while another project is open (WP-2438).

**Order without a clock.**  A step's time is kept to the second, and a note can
land in the second a step does.  So everything the desk holds records how many
steps the history had when it arrived (``after``), and the panel puts it there.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from ..history.tree import CALL_NOTE
from .attached import (
    MADE_BY_NOTE,
    PERSON,
    PROPOSAL_REASON_NOTE,
    PROPOSED_FROM_NOTE,
    PROPOSED_METHODS_NOTE,
    PROPOSED_NOTE,
    PROPOSED_SETTINGS_NOTE,
    PROPOSED_TITLE_NOTE,
    proposal_answer,
)

if TYPE_CHECKING:
    from .. import runs
    from ..history.tree import RefinementTree
    from .runreader import RunReader

#: The settings that choose which channels a fit counts, so two fits that differ
#: in one have no Rwp before and after.
CHANNELS = {"two_theta_limits", "excluded_regions"}

#: Seconds after a wait ends during which the agent still counts as waiting:
#: its next wait comes after a round of its own.
WAIT_GRACE = 5.0

#: The fields of a view that name what the person chose, which their × withholds.
#: Which graph is up is not a choice of data, so an agent always reads it.
CHOSEN = ("two_theta", "selected", "selected_peak", "pattern_label")

#: The person's setting, a key of the app's own ``ui`` settings: whether an
#: agent may read what is on their screen.
AGENT_VIEW = "agent_view"

#: What an agent reads while the person's setting is off: no field says a thing.
VIEW_OFF = {"graph": None, **dict.fromkeys(CHOSEN),
            "withheld": ["graph", *CHOSEN], "turned_off": True}


class AgentDesk:
    """The messages between the person and their agent, in this window's memory.

    Every method is called with the session's lock held.
    """

    def __init__(self) -> None:
        #: an ``attach()`` has reached this window since the project opened
        self.attached = False
        #: what the person sent, oldest first, and how many the agent was given
        self.sent: list[dict] = []
        self.n_read = 0
        #: what an agent may read of the person's screen, as their page last
        #: said it (WP-2401): the fields of :class:`~rietx.gui.attached.View`,
        #: or ``None``.  What they withheld is not in it.
        self.view: dict | None = None
        #: what they withheld, by field, kept to know it when a page says it again
        self.withheld: dict = {}
        #: which page said it, since a project can be open in two browser tabs
        self.view_page: str | None = None
        #: what the agent says it is doing, ``None`` when it has said nothing
        #: since it last waited or proposed
        self.title: str | None = None
        self.since = 0.0
        #: the agent holds something it has been given and has not said more
        self._thinking = False
        #: what it was last given: ``note``, ``answer`` or ``both``
        self._heard = "note"
        #: rows for the agent's work that left no step
        self.rows: list[dict] = []
        self._n_rows = 0
        #: what the person sent and the agent's rows, counted together: the
        #: order of two things no step stands between
        self._n_said = 0
        self._waits = 0
        self._waited = -math.inf
        #: where this window puts the agent's copies, made when one is asked
        #: for, and the reader of the fits that run in them.  The system's
        #: temporary folder, private to this user, as a copy had before
        self.copies: Path | None = None
        self.copy_runs: RunReader | None = None
        #: a copy's path -> the agent's words for the work in it (WP-2438)
        self.titles: dict[str, str] = {}
        self._runs_met: set[Path] = set()
        #: where the project stood before this window renamed or moved it, which
        #: is what an agent attached by then goes on calling it
        self.was_at: set[Path] = set()

    def left(self) -> None:
        """Another project opens: no page shows this one until it is back."""
        self.view = self.view_page = None

    # -- the person's side -------------------------------------------------
    def send(self, kind: str, after: int, **fields) -> dict:
        """Put a note or an answer where the agent's next wait finds it."""
        item = {"id": len(self.sent), "seq": self._said(), "kind": kind,
                "after": after, **fields}
        self.sent.append(item)
        return item

    def _said(self) -> int:
        self._n_said += 1
        return self._n_said - 1

    def notes(self) -> list[dict]:
        """The person's notes, each saying whether the agent has been given it."""
        return [{**i, "read": i["id"] < self.n_read}
                for i in self.sent if i["kind"] == "note"]

    def shows(self, view: dict | None, page: str | None, *, withhold: bool = False) -> None:
        """Keep what a page says is on screen, less what the person withholds.

        ``withhold`` is the person's ×: what this view has chosen is withheld.
        It stays so while a page goes on saying the same, over a visit to
        another tab too, until the person chooses something else in that field.
        A path is withheld on its own, so adding a second value to a withheld
        one tells of the second alone.
        """
        if view is None:
            if page == self.view_page:
                self.view = self.view_page = None
            return
        if withhold:
            self.withheld |= {k: view[k] for k in CHOSEN if view[k]}
        said, kept_back = dict(view), []
        for name in CHOSEN:
            now, was = view[name], self.withheld.get(name)
            if not now or was is None:
                continue
            if name == "selected":
                shown = [path for path in now if path not in was]
                if shown:
                    was = self.withheld[name] = [path for path in was if path in now]
                hidden = len(shown) < len(now)
            else:
                shown, hidden = now, now == was
            if hidden:
                said[name] = shown if name == "selected" and shown else None
                kept_back.append(name)
            else:
                del self.withheld[name]
        self.view, self.view_page = {**said, "withheld": kept_back, "turned_off": False}, page

    # -- the agent's side --------------------------------------------------
    def unread(self) -> list[dict]:
        return self.sent[self.n_read:]

    def wait_begins(self, *, keep_title: bool = False) -> None:
        self._waits += 1
        self.title, self._thinking = self.title if keep_title else None, False
        self.since = time.time()

    def wait_ends(self, *, heard: bool, waited: bool = True) -> list[dict]:
        """What the agent takes away, which is thereby read.

        ``waited`` is false for one that asked and did not wait.  It may not ask
        again, so the window must not say that it is waiting.
        """
        self._waits -= 1
        if not heard:
            return []
        if waited:
            self._waited = time.monotonic()
        taken, self.n_read = self.unread(), len(self.sent)
        if taken:
            self._thinking, self.since = True, time.time()
            notes = {i["kind"] == "note" for i in taken}
            self._heard = ("both" if len(notes) == 2 else
                           "note" if notes == {True} else "answer")
        return taken

    def working(self, title: str) -> None:
        self.title, self._thinking, self.since = title, False, time.time()

    def done(self) -> None:
        """The work it named has ended, with a proposal or without one."""
        self.title, self._thinking, self.since = None, False, time.time()

    def row(self, kind: str, after: int, **fields) -> None:
        self.rows.append({"id": self._n_rows, "seq": self._said(), "kind": kind,
                          "after": after, **fields})
        self._n_rows += 1

    def meets(self, run: "runs.Run") -> str:
        """The copy ``run`` is in.  What the agent says it is doing when a fit
        is first met names that copy's work, and a later title does not."""
        copy = str(run.path.parent.parent.resolve())
        if run.path not in self._runs_met:
            self._runs_met.add(run.path)
            if self.title is not None:
                self.titles[copy] = self.title
        return copy

    def fits_told(self, title: str, copy: str | None = None) -> float | None:
        """Take out the fits another row now speaks for, and say the last one's Rwp.

        A proposal speaks for the fits made in its ``copy``, and the title that
        ends a try for those since the last title, made under the name the agent
        last gave its work.  One the person stopped stays.  ``title`` is now the
        name of the work in their copies.
        """
        since = max((r["id"] for r in self.rows if r["kind"] != "fit"), default=-1)
        told = [r for r in self.rows if r["kind"] == "fit" and not r["stopped"]
                and (r["id"] > since and r["title"] in (None, self.title)
                     if copy is None else r["copy"] == copy)]
        self.rows = [r for r in self.rows if r not in told]
        for named in {r["copy"] for r in told} if copy is None else {copy}:
            self.titles[named] = title
        return told[-1]["rwp"] if told else None

    def state(self) -> dict:
        """What the agent is doing, as far as this window has been told.

        ``working``: it named its work.  ``read``: it was given a note or an
        answer and has said nothing since, and ``heard`` says which (``note``,
        ``answer`` or ``both``), and nothing newer of that kind, or no newer
        note, is unread.  ``waiting``: the next note reaches it at once.  ``away``: none of these, so a note waits for it.  A fit
        running in its copy is told by ``GuiSession.agent_live``.
        """
        # "has read your note" is of the newest note, and so of an answer
        newer = any(i["kind"] == "note" or self._heard != "note" for i in self.unread())
        if self.title is not None:
            state = "working"
        elif self._thinking:
            state = "away" if newer else "read"
        elif self._waits > 0 or time.monotonic() - self._waited < WAIT_GRACE:
            state = "waiting"
        else:
            state = "away"
        return {"state": state, "title": self.title, "since": self.since,
                "heard": self._heard}


# ----------------------------------------------------------------------
# settings a proposal carries
# ----------------------------------------------------------------------
def offered_settings(node) -> dict[str, list]:
    """``name -> [the person's, the proposal's]`` on a proposed step, and on a
    step of the window's own that moved a setting into the model."""
    return _json_note(node, PROPOSED_SETTINGS_NOTE)


def _json_note(node, key: str) -> dict:
    try:
        return json.loads(node.notes.get(key, "{}"))
    except ValueError:
        return {}


# ----------------------------------------------------------------------
# the history as turns
# ----------------------------------------------------------------------
def turns(tree: "RefinementTree", head: str | None) -> list[dict]:
    """The history folded into the panel's rows, oldest first (WP-2398).

    A turn is one proposal, the steps of one ``fit`` or ``run_stage`` call, or a
    run of edits each made on the last.  Steps of fits older than the call's mark
    are one turn while they go on from each other.  ``who`` is ``"agent"``, ``"person"`` or
    ``None`` where the steps do not say.  Rwp is before and after the turn, both
    ``None`` where its fit and the one before counted different channels.
    ``freed`` and ``held`` count the parameters refined after it that were not
    before, and the reverse; a turn that ran no fit and moved no flag has zeros.
    ``released`` names the rows fixed before the turn and not after: a refine
    setting of ``False`` (WP-2341), or an older step's hold register.
    """
    groups: list[list] = []
    keys: list[tuple] = []
    proposed = proposal_of(tree)
    for node_id in tree.order:
        node = tree.nodes[node_id]
        key = _turn_key(node, proposed)
        on = (groups and keys[-1] == key
              # nothing but the line says these steps belong together
              and (key[2] is not None or node.parents[:1] == [groups[-1][-1].id]))
        if on:
            groups[-1].append(node)
        else:
            groups.append([node])
            keys.append(key)
    mine = tree.ancestors(head) if head in tree.nodes else set()
    at = {node_id: i for i, node_id in enumerate(tree.order)}
    return [_turn(tree, kind, who, nodes, mine, at)
            for (kind, who, _), nodes in zip(keys, groups, strict=True)]


def _fixed(state) -> set[str]:
    """The rows ``state`` fixes, as :meth:`~rietx.Refinement.parameters` names them.

    Each row whose refine setting is ``False`` on the models or on a named
    variable (WP-2341), and the hold register a step written before the
    setting rode on the models kept (``RefinementState.holds``, WP-1435).
    """
    from ..params.vector import VAR_PREFIX, ParameterTable

    try:
        fixed = set(ParameterTable(state.structure, state.instrument, recorded=True)
                    .paths_with_setting(False))
    except ValueError:   # a model no table builds fixes nothing it can name
        fixed = set()
    fixed |= {VAR_PREFIX + name for name, p in state.variables.items()
              if p.vary is False}
    return fixed | set(state.holds)


def proposal_of(tree: "RefinementTree") -> dict[str, str]:
    """Step → the offered step it came with."""
    found: dict[str, str] = {}
    tip = None
    for node_id in reversed(tree.order):
        notes = tree.nodes[node_id].notes
        if PROPOSED_NOTE in notes:
            tip = node_id
        if PROPOSED_FROM_NOTE in notes and tip is not None:
            found[node_id] = tip
        else:
            tip = None
    return found


def _turn_key(node, proposed: dict[str, str]) -> tuple:
    if node.id in proposed:
        return "proposal", "agent", proposed[node.id]
    who = PERSON if node.notes.get(MADE_BY_NOTE) == PERSON else None
    if not node.parents:
        return "start", None, node.id
    if CALL_NOTE in node.notes:
        return "fit", who, node.notes[CALL_NOTE]
    return ("fit" if node.action.kind == "stage" else "edits"), who, None


def _turn(tree, kind: str, who: str | None, nodes: list, mine: set[str],
          at: dict[str, int]) -> dict:
    first, last = nodes[0], nodes[-1]
    parent = tree.nodes[first.parents[0]] if first.parents else None
    settings = offered_settings(last)
    before = None if parent is None else _fit_behind(tree, parent)
    after = _fit_behind(tree, last)
    if after is not None and at[after.id] < at[first.id]:
        after = None  # the turn ran no fit
    if (CHANNELS & settings.keys() or before is None or after is None
            or before.state.two_theta_limits != after.state.two_theta_limits
            # an exclusion changes the count, and an older step records no more
            or before.metrics.statistics.n_points != after.metrics.statistics.n_points):
        rwp = [None, None if after is None else after.metrics.statistics.rwp]
    else:
        rwp = [before.metrics.statistics.rwp, after.metrics.statistics.rwp]
    was = set() if parent is None else set(parent.state.free_paths)
    now = set(last.state.free_paths)
    held_before = set() if parent is None else _fixed(parent.state)
    out = {"id": first.id, "tip": last.id, "nodes": [n.id for n in nodes],
           "kind": kind, "who": who, "index": at[first.id],
           "name": last.action.name or last.action.kind,
           "n_stages": sum(n.action.kind == "stage" for n in nodes),
           "rwp_before": rwp[0], "rwp_after": rwp[1],
           "freed": len(now - was) if parent is not None else 0,
           "held": len(was - now),
           "released": sorted(held_before - _fixed(last.state)),
           "current": last.id in mine}
    if kind == "proposal":
        notes = last.notes
        out.update(title=notes.get(PROPOSED_TITLE_NOTE), why=notes[PROPOSED_NOTE],
                   settings=settings, methods=_json_note(last, PROPOSED_METHODS_NOTE),
                   n_phases=len(last.state.structure.phases), answer=proposal_answer(notes),
                   reason=notes.get(PROPOSAL_REASON_NOTE) or None)
    return out


def _fit_behind(tree, node):
    """The last step at or before ``node`` that ran a fit, along first parents."""
    while node.metrics.statistics is None:
        if not node.parents:
            return None
        node = tree.nodes[node.parents[0]]
    return node


def narrower(theirs: Iterable[float], ours: Iterable[float]) -> list[float] | None:
    """The 2theta range of a curve that covers less than the fit on the screen."""
    (a, b), (lo, hi) = theirs, ours
    near = 1e-4  # a live curve's 2theta is sent rounded to 5 decimals
    return [a, b] if a > lo + near or b < hi - near else None
