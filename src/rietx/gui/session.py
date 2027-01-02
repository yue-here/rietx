"""The GUI's session model — every verb, and not one line of HTTP (WP-1008).

``server.py`` is transport: it parses a path, calls a method here, and serialises
what comes back.  Everything a client can *do* is a plain method on
:class:`GuiSession`, which is what makes the transport swappable — a Tauri
command handler, a notebook driver or a test calling the verbs directly all get
the same surface, and none of them needs a socket.

Three rules shape it.

**One project per session, and its head is the working state.**  The project
container (WP-1005) already decided that ``project.json`` holds the settings and
``history.jsonl`` holds the model, so this object adds no third store: a verb
that changes a parameter commits a history node, a verb that changes a setting
rewrites ``project.json`` immediately.  A GUI therefore has nothing to warn about
on close — which is a property to preserve, not a coincidence, so every settings
verb here persists rather than deferring to :meth:`Project.save`.

**Mutating verbs refuse while a run is in flight.**  Not politeness:
frozen-per-stage discreteness (CLAUDE.md) says the hkl list, the symmetry-op
subsets and the window ranges are computed at stage compile and never change
during a least-squares run.  A ``PATCH /api/params`` mid-stage would edit the
models the compiled state was derived from.  Enforcing it at the session
boundary makes that structurally impossible rather than a thing to remember, and
:class:`GuiError` carries the 409 the transport reports.

**The run is watched through events, not by polling state.**  One worker thread,
one :class:`~rietx.optimize.cancel.CancelToken`, and a seq-numbered ring
buffer of the engine's own event dicts with a ``Condition`` for followers.  The
buffer is a *transport* of the same stream that lands under
``<project>/live/`` — since WP-1403 in a run directory of its own, written by
the recorder ``Project.fit`` defaults there — so ``rietx watch`` and the GUI
are two views of one log rather than two logs.

The one place this session adds a frame the engine does not emit is the **run
state**: a fit that raises emits no ``fit_end``, so a follower watching only
engine events would wait forever on a failed run.  ``EventKind`` is a closed set
and WP-1006 deliberately declined to add a kind for a guess, so the state frame
is *not* an event — it travels beside them (a separate SSE frame type, a separate
key in the poll fallback) and is never written to the log.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, wait
from contextlib import contextmanager
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Literal, get_args

from .. import _about, _atom_paths, _writer, runs
from .._filename import why_not
from ..capabilities import capabilities as _capabilities
from ..crystallography.neutron import b_coh
from ..crystallography.scattering import normalize_species
from ..crystallography.twins import carry_constraints, contents, numbering_moves
from ..help import help_registry as _help_registry
from ..history.events import EventStream
from ..history.tree import INSTRUMENT_FILE_NOTE, STRUCTURE_FILE_NOTE, FilesRead, model_read_from
from ..io.readers import read_pattern
from ..optimize.cancel import CancelToken, RefinementCancelled
from ..optimize.least_squares import DEFAULT_SOLVER
from ..params.expression import FUNCTIONS, REFLECTION_FUNCTIONS
from ..params.vector import VAR_PREFIX
from ..project import HISTORY_FILE, LIVE_DIR, PROJECT_JSON, Project
from ..refine import (
    _VERSION,
    NoPhasesError,
    _refuse_without_phases,
    mode_fixed_column,
)
from ..report.apply import api_call, describe_action, refusal, stage_for
from ..schemas.common import EDIT_CANDIDATE, Diagnostic, phase_modes
from ..schemas.instrument import Instrument
from ..schemas.migrate import AtomNumbering, respelled
from ..schemas.modulation import has_modulation
from ..schemas.plan import PlanSpec, StageSpec
from ..schemas.results import require_two_theta_grid
from ..schemas.structure import (
    Structure,
    fitted_without_atoms,
    is_scaffold_phase,
    label_segment_fault,
)
from ..strategy.refit import WARM_REFIT_STAGE, _all_at_once, _collapse, check_staged
from ..strategy.staged import (
    CLOSING_STAGE_NAME,
    PLAN_INFO,
    PLAN_PRESETS,
    resolve_plan,
)
from ..viz import packed as _packed
from ..viz import theme
from ..viz.compare import decimation_index
from ..viz.packed import Packed
from . import formula as formula_mod
from . import instrument_features, named_plans, phase_features, projectlist, series_store, symmetry
from . import method as method_mod
from . import recovery as recovery_mod
from . import series as series_mod
from .agent import (
    AGENT_VIEW,
    CHANNELS,
    CHOSEN,
    VIEW_OFF,
    AgentDesk,
    narrower,
    offered_settings,
    proposal_of,
    turns,
)
from .attached import (
    MADE_BY_NOTE,
    NOTED_BY_NOTE,
    PERSON,
    PROPOSAL_ANSWER_NOTE,
    PROPOSAL_REASON_NOTE,
    PROPOSED_FROM_NOTE,
    PROPOSED_METHODS_NOTE,
    PROPOSED_NOTE,
    PROPOSED_SETTINGS_NOTE,
    PROPOSED_TITLE_NOTE,
    SETTINGS,
    WAIT_MAX,
    WAITING,
    AgentMode,
    check_title,
    proposal_answer,
)
from .imports import (
    UPLOAD_KINDS,
    UploadRefused,
    UploadStore,
    instrument_from_preset,
    kbeta_from_metadata,
    preview_cif,
    preview_instrument,
    preview_pattern,
    read_cif,
    read_instrument,
    read_upload,
    scan_facts,
    scrubbed,
    unknown_species,
    with_geometry,
)
from .runreader import RunReader

#: ``idle`` → ``running`` → (``cancelling``) → ``idle``.  There is no ``failed``
#: state: a failure ends the run, and *what* happened is on the run record.
RunState = Literal["idle", "running", "cancelling"]

#: Seconds a proposal waits for the person's fit to end before it is refused
#: (WP-2392).  A guard on a hung request, under the caller's own
#: (``attached._TIMEOUT``), never a timer: most fits end well inside it.
PROPOSE_WAIT = 60.0

#: Seconds opening a project may take with its last fit's curve: the limit for
#: an unbroken train of thought (Nielsen 1993).  Past it the project opens and
#: the curve follows (WP-2437).
OPEN_WAIT = 1.0

#: Events kept for replay.  A staged fit on a real pattern emits one ``eval``
#: per residual evaluation — thousands — so the ring is a window, not an
#: archive; ``events_since`` reports its oldest seq so a client that fell behind
#: can tell it missed some instead of silently renumbering.  The log on disk is
#: the archive.
EVENT_RING = 4096

#: How many projects the recent list keeps: QGIS's default, and as many as the
#: File menu's Open recent holds in a 720 px window.  The start screen shows the
#: newest five and the rest on request.
#: *(Chosen: WP-2386, 2026-12-19 — QGIS's 20 over the 12 kept before and Word's 50)*
_MAX_RECENT = 20

#: How many predicted positions one candidate overlay carries (WP-1211).
#: A cap rather than a budget, because past it the picture stops being a set of
#: lines: the largest cell ``max_d_axis`` admits — 25 Å triclinic — predicts
#: 92 103 Laue-unique positions over 5-120° at a Cu doublet and 460 649 over
#: 1-60° at a synchrotron λ (measured; ``tests/test_gui_peaks.py`` exercises the
#: first), which is megabytes of JSON drawn as a solid block of ink.  Corundum
#: over the same lab range is 124 and a real lab candidate 426, so this is a
#: guard against the pathological case and not a budget on the ordinary one.
#: Over the cap the answer is thinned **by rank in 2θ**, which
#: is the property it is read for — a dense stretch keeps proportionally more
#: lines than a sparse one, so "this cell predicts lines the pattern lacks"
#: still reads — and ``n_total`` says what was dropped, because a silent cap
#: reads as coverage (CLAUDE.md).
MAX_CANDIDATE_TICKS = 2000

#: Routes whose *shape* is settled here but whose behaviour belongs to a later
#: work package.  Declared rather than omitted so the frontend scaffold can be
#: written against the final path set, and answered with the WP that will fill
#: them in — a 404 saying "not yet, here is who" is a design document a client
#: can read at runtime.  Empty since WP-1027 filled in the peak/index family;
#: the mechanism stays for the next reserved surface.
RESERVED_ROUTES: dict[tuple[str, str], str] = {}

#: ``kind → default filename``.  The route table's export family is built from
#: this, so a kind added here is reachable from the wire with no second list.
EXPORT_DEFAULTS = {
    "cif": "refinement.cif",
    "reflections": "reflections.csv",
    "qpa": "qpa.csv",
    "html": "fit.html",
    "result_json": "result.json",
    "instrument_profile": "instrument_profile.json",
    "script": "session.py",
    "series_table": "series.csv",
    # another program's input, from the working model (WP-2378, the
    # maintainer's note of 2026-12-17): the package's own writers, each the
    # inverse of its reader, so what a file carries is that writer's docstring
    "topas": "refinement.inp",
    "fullprof": "refinement.pcr",
    "gsas2": "refinement_gsas2.cif",
    "gsas": "refinement.EXP",
}

#: The step that turns the old whole-fit Pawley mode into a mark on each phase
#: (WP-2393), before the switch or the Adopt that needed it.
_CONVERTED = "every phase set to Pawley, from the project's mode"

#: The exports written for another program (WP-2378).  Each states a
#: *structure*, and none has a form for Le Bail or Pawley intensities, so a
#: phase with no atoms of its own is refused rather than written as a Rietveld
#: input with its placeholder atom.
_EXPORT_FOREIGN = frozenset({"topas", "fullprof", "gsas2", "gsas"})

#: The second file a foreign export writes beside the first, under the first's
#: stem: TOPAS's data file (``write_topas_inp``'s ``pattern=``), and the
#: instrument file GSAS-II and GSAS read beside a phase file.  The dialog's
#: refusal of an existing file covers it too.
_EXPORT_COMPANION = {"topas": ".xye", "gsas2": ".instprm", "gsas": ".prm"}

#: The manual section on what each program's export keeps, relative to the
#: manual's root (WP-2378): the export dialog's link.  Each anchor is a
#: heading of ``reference/foreign-writers.md``, checked by a test.
_EXPORT_MANUAL = {
    "topas": "reference/foreign-writers.html#an-export-to-topas",
    "fullprof": "reference/foreign-writers.html#an-export-to-fullprof",
    "gsas2": "reference/foreign-writers.html#an-export-to-gsas-ii",
    "gsas": "reference/foreign-writers.html#an-export-to-gsas",
}

#: How many atom labels a line of the export dialog lists by name; past it
#: the line counts the atoms, so it stays short.
_EXPORT_ATOMS_LISTED = 2

#: Exports that describe the **model** rather than a fit, and are therefore
#: gated on a project alone.  Declared as the exception, so the default for a
#: new kind is the stricter gate: an export of a fit written before one has run
#: is an empty file, while an instrument profile is exactly the state a
#: calibration is frozen *from* — the file is written to be loaded into the next
#: sample's project, and the fit that produced it has already been run and its
#: numbers already stand in the model (WP-1214).
#: The Console's script (WP-2212) is the third kind of answer: the page holds
#: the session's calls, so the request carries the text and the server only
#: writes it, through the same destination rules.
_EXPORT_MODEL_ONLY = frozenset({"instrument_profile", "script"}) | _EXPORT_FOREIGN

#: Exports that hold nothing but what the model at a step gives, so a curve
#: calculated there is enough (WP-2406): the reflection table has no esd, no Rwp
#: and no status, and is the same file at a fit and at that fit drawn again from
#: the history.  Every other export of a fit asks ``Refinement._cannot_write``.
_EXPORT_AT_A_STEP = frozenset({"reflections"})

#: Exports of the last **series** answer rather than of a fit (WP-2243 task 12).
#: A series runs beside the project's own fit, so its gate is a completed
#: series.  The project's result plays no part in it.
_EXPORT_SERIES = frozenset({"series_table"})

#: Every other kind states a fit's numbers, and one gate serves them all
#: (:meth:`GuiSession._unwritable`).
_EXPORT_OF_A_FIT = (frozenset(EXPORT_DEFAULTS) - _EXPORT_MODEL_ONLY
                    - _EXPORT_AT_A_STEP - _EXPORT_SERIES)

#: The series coordinates a file's header can supply: each
#: ``PatternData.metadata`` key a reader records
#: (``io.formats.base.METADATA_KEYS``), with the axis name and unit it fills
#: (WP-2243 Q11).  A series runs along any quantity (a temperature, a voltage,
#: a pressure, a time), so the fill reads this table and spells no key itself.
#: Today the readers record a temperature only; any other coordinate is typed
#: or pasted into the Patterns table under an axis name the person types.
HEADER_COORDINATES: dict[str, str] = {"temperature_k": "Temperature (K)"}


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class GuiError(Exception):
    """A verb refused, carrying what the transport should report.

    Same grammar as :class:`~rietx.schemas.common.Diagnostic` and the
    agent envelope (WP-0602): a ``code`` to branch on, a message for a human,
    and ``where`` naming the paths at fault.  The HTTP status lives here rather
    than in the router because the reason is what decides it — a run in flight
    is a 409 wherever it is reported.
    """

    def __init__(self, message: str, *, code: str = "INVALID_REQUEST",
                 status: int = 400, where: list[str] | None = None,
                 details: list[dict] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.where = list(where or [])
        #: per-item failures: a text document
        #: apply reports every bad line at once, because fixing them one HTTP
        #: round trip at a time is not an editing experience
        self.details = list(details or [])

    def payload(self) -> dict:
        return {"error": {"code": self.code, "message": self.message,
                          "where": self.where, "details": self.details}}


def _refused(exc: UploadRefused, where: list[str] | None = None) -> GuiError:
    """A file's refusal as the route reports it, the reader's words with it."""
    return GuiError(str(exc), code=exc.code, status=exc.status,
                    where=exc.where if where is None else where, details=exc.details)


class GuiSession:
    """One project, one run at a time, and every GUI verb as a method.

    ``project`` may be ``None``: the app opens before a project exists, and the
    verbs that need one raise ``NO_PROJECT`` rather than pretending.
    """

    def __init__(self, project: Project | None = None, *, backend: str = "numpy",
                 solver: str = DEFAULT_SOLVER, state_dir: str | Path | None = None) -> None:
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._finding_esds = threading.Lock()
        self.project = project
        self.backend = backend
        self.solver = solver
        # one expression, shared with the two Python pages that *read* the
        # theme this session writes (WP-1429): a reader resolving a different
        # directory is a bug that looks like the choice not sticking
        self.state_dir = theme.state_dir(state_dir)
        #: the app's settings where they could not be written, which still hold
        self._unsaved_ui: dict | None = None
        #: staged uploads (WP-1014).  Session-scoped on purpose: a token is only
        #: meaningful to the process that issued it, and the directory goes away
        #: with :meth:`close` rather than accumulating in a temp dir.
        self.uploads = UploadStore()
        self.closed = False
        #: ``(project, source)`` when ``rietx gui --scratch`` opened ``project``
        #: as a copy of ``source`` (set by ``server.main``).  Keyed on the
        #: object, which a rename or a move keeps (WP-2133), so the fact ends
        #: when another project is opened and survives a rename of the copy
        self.scratch: tuple[Project, str] | None = None
        #: this window's address, which its claims carry (set by ``server.serve``)
        self.url = ""
        #: this window's claim on the open project (WP-2397), held for as long
        #: as the project is open here
        self._claim: _writer.Claim | None = None
        #: why this window no longer writes its project, or ``None`` while it
        #: does: the payload of :meth:`_writer_payload`.  Kept until a project
        #: is opened here, since what is on screen is behind what is on disk
        self._stopped: dict | None = None
        #: the opened project's curve while it is computed past
        #: :data:`OPEN_WAIT`, which :meth:`result` waits for (WP-2437)
        self._drawing: Future | None = None
        #: the step that curve is of: a move off it leaves nothing to wait for
        self._drawing_head: str | None = None
        #: the step whose curve a defect broke as its project opened, and what
        #: it was: a model that does not compile is no defect, and not here
        self._undrawn: tuple[str, str] | None = None
        #: a move in hand: the project is at neither place for a moment
        self._moving = False
        #: the project the command line named, where another program had it
        self._refused: Path | None = None

        self._state: RunState = "idle"
        self._cancel: CancelToken | None = None
        self._worker: threading.Thread | None = None
        self._events: deque[dict] = deque(maxlen=EVENT_RING)
        self._seq = 0
        self._n_eval = 0
        self._run: dict = _idle_run()
        #: whether an agent's proposal waits for the person or is made current
        #: as it lands (WP-2392).  The person's choice, for the project open in
        #: this window, so :meth:`_adopt` puts it back
        self._agent_mode: AgentMode = "approval"
        #: counts every change :meth:`agent` would answer, so the state frame
        #: tells the page to ask again without carrying the answer
        self._agent_n = 0
        #: node id → the ``WAITING`` reason a proposal was not taken in auto
        self._agent_held: dict[str, str] = {}
        #: the proposals made current since the person last moved their fit:
        #: ``from`` is the step they were at, ``node`` the last one taken
        self._agent_taken: dict | None = None
        #: the notes, answers and rows of the agent panel (WP-2398), with the
        #: agent's copies
        self._desk = AgentDesk()
        #: the desks of the projects this window had open before, by path, each
        #: with its history's header: an agent goes on in its copies while the
        #: person looks at another project (WP-2438)
        self._desks: dict[Path, tuple[Any, AgentDesk]] = {}
        #: ``(result, how)``: how the last fit ran (:func:`_how_ran`), beside
        #: the result it describes, so the result route serves it only while
        #: that result is the refinement's (WP-2227)
        self._how: tuple[Any, dict] | None = None
        #: the last fit or stage's Rwp, mode and channels (WP-2389): an edit
        #: drops the refinement's result, and the page still shows this Rwp
        self._last_rwp: tuple[float, str, Any] | None = None
        #: the last completed indexing run's answer.  Session-scoped like
        #: ``refinement.result_``: peaks.json is the durable artifact, an
        #: IndexingResult is a computation over it.
        self._index_result = None
        #: ``{"screen": ExtinctionScreen, "candidate": int}`` — the last
        #: extinction screen, valid only against the ``_index_result`` it was
        #: asked of (a new indexing run renumbers the candidates, so it clears
        #: this).  WP-1025 through WP-1027's surface.
        self._extinction = None
        #: ``(cache key, PeakEditor)`` — the editor holds the lazily built
        #: Detection; the key is everything a detection depends on
        self._peak_ed: tuple[tuple, Any] | None = None
        #: ``(project, undo, redo)``: ``peaks.json``'s bytes before each edit
        #: (``None`` before the first pick), so ⌘Z puts the list back byte
        #: for byte (WP-2240, interaction rule 10). The list lives outside the
        #: history tree, so this is its own stack, session-local as the Plan
        #: tab's is (WP-2127), and it belongs to one ``Project`` object
        self._peak_steps: tuple[Any, list, list] | None = None
        #: the staged series and its chain settings (WP-1016), saved in the
        #: project's series folder on each PUT and brought back when
        #: the project opens (WP-2376, ``_series_restore``)
        self._series = series_mod.SeriesSetup()
        #: the last completed series run: the ``SequentialRefinement`` (which
        #: holds each pattern's full result and its own history tree) beside the
        #: serializable ``SeriesResult``.  One object, so "is there an answer"
        #: cannot be two answers.  A run brought back from ``series/answer``
        #: has no runner: its fits are replayed from the saved logs
        #: (``_series_fit``)
        self._series_run: dict | None = None
        #: the series run in flight: its members, their data and each
        #: reported-chain fit as it lands (``on_result``), so a member's fit is
        #: served before the run ends. ``None`` between runs (WP-2243).
        self._series_live: dict | None = None
        #: each staged member's pattern as the Map last read it, keyed by its
        #: upload and reader options: a staged file never changes, and reading
        #: one costs ~27 ms (an .xye of 4200 points), so a coordinate edit on a
        #: 34-pattern list would otherwise cost the Map a second (WP-2243)
        self._series_reads: dict[tuple, Any] = {}
        #: each staged member whose header coordinate was withheld because
        #: every staged file states one value (``_header_coordinates``,
        #: WP-2243 Q11), keyed as ``_series_reads``: the axis and the value
        self._series_withheld: dict[tuple, tuple[str, float]] = {}
        #: the walk's first pattern fitted alone (``run(kind="series_first")``,
        #: WP-2243 task 9): its member's key, the project head it started from,
        #: the result and the refined models a series run then starts from.
        #: Held in memory, like a series, since the pattern is not the
        #: project's own; it applies while both keys still hold
        #: (:meth:`_first_fit_state`).
        self._series_first: dict | None = None
        #: why the series saved in the project (WP-2376) was not brought back
        #: whole on opening it, in a sentence, or ``None`` when it was
        self._series_note: str | None = None
        #: each saved member's recorded fingerprint, keyed as
        #: ``_series_reads``: its bytes are checked when the project opens,
        #: and its parse on the first read (``_series_read``)
        self._series_fp: dict[tuple, str] = {}
        #: the folder the project bar lists (WP-2438), or ``None`` before a
        #: project is opened.  A request never names it: it is where the last
        #: project opened from outside the bar is
        self._listed: Path | None = None
        self._projects = projectlist.ProjectList()
        self._listing = threading.Lock()
        #: the projects the last listing named, each with the files it was asked
        #: for, which are all ``project_reveal`` takes
        self._listed_paths: dict[str, frozenset[str]] = {}
        if project is not None:
            self.list_beside(project.path)
            self._claim = _writer.hold(project.path, program=_writer.WINDOW)
            self._remember(project)
            self._series_restore(project)
            self._draw_opened(time.monotonic())

    # ------------------------------------------------------------------
    # one writer per project (WP-2397)
    # ------------------------------------------------------------------
    def _writer_payload(self, root: Path, writer: _writer.Writer | None) -> dict:
        """What the page says about another program's hold on ``root``.

        ``writer`` is ``None`` where nobody holds it and the files moved under
        this window.  ``can_take_over`` is refused while a fit runs there,
        which would lose the fit.  A script's claim lasts as long as its fit.
        """
        out: dict[str, Any] = {"path": str(root.resolve()), "name": root.name,
                               "reason": "changed" if writer is None else "in_use"}
        if writer is None:
            return out
        running = writer.program != _writer.WINDOW or any(
            runs.liveness_of(r).state == "running"
            for r in runs.discover(root / LIVE_DIR))
        return {**out, "who": writer.who(), "since": writer.when(),
                "window": writer.program == _writer.WINDOW,
                "here": writer.here, "url": writer.url if writer.here else "",
                "sure": writer.state == "running", "running": running,
                "can_take_over": writer.state != "running" or not running}

    def _in_use(self, root: Path, writer: _writer.Writer) -> GuiError:
        d = self._writer_payload(root, writer)
        return GuiError(f"{d['name']} is in use by {d['who']}, since {d['since']}. "
                        "One program writes a project at a time.",
                        code="PROJECT_IN_USE", status=409, details=[d])

    def refuse(self, path: str | Path) -> None:
        """Start on the start screen, which then says who has ``path``."""
        self._refused = Path(path)
        # on the recent list too, so a Cancel leaves a row to try again from
        resolved = str(self._refused.resolve())
        with self._state_turn():
            known = [_recent_entry(e) for e in self._recent_raw()]
            if all(e["path"] != resolved for e in known):
                self._write_recent([
                    {"path": resolved, "opened_utc": _utcnow(), "phases": []}, *known])

    def set_url(self, url: str) -> None:
        """This window's address, put on the claim it already holds."""
        self.url = url
        if self._claim is not None:
            _writer.readdress(self._claim, url)

    def _hold(self, root: Path, take_over: bool = False) -> _writer.Claim:
        """This window's claim on ``root``, or the refusal naming who has it."""
        writer = _writer.other_writer(root)
        if writer is not None:
            refused = self._in_use(root, writer)
            if not (take_over and refused.details[0]["can_take_over"]):
                raise refused
        try:
            return _writer.hold(root, program=_writer.WINDOW, url=self.url,
                                take_over=take_over)
        except _writer.ProjectInUseError as exc:   # claimed since the line above
            raise self._in_use(root, exc.writer) from None

    def _let_go(self) -> None:
        claim, self._claim = self._claim, None
        if claim is not None:
            _writer.release(claim)

    def _look_for_writer(self) -> None:
        """Ask whether the open project is still this window's to write.

        Asked each second by the page's stream and before every verb that
        writes.  The first no is kept in :attr:`_stopped`, which the state
        frame carries to the page.
        """
        p = self.project
        if p is None or self._moving or self._stopped is not None:
            return
        root = p.path
        try:
            p._check_writer()
        except OSError:     # the disk did not answer, which names no other writer
            return
        except _writer.ProjectInUseError as exc:
            # kept as of now, while a run there comes and goes, so whether it can
            # be taken back is asked when it is tried
            stopped = {**self._writer_payload(Path(root), exc.writer),
                       "running": False, "can_take_over": exc.writer is not None}
            with self._cond:
                # a move that ended since looks the same: the old place is empty
                if self.project is p and not self._moving and p.path == root:
                    self._stopped = stopped
                    self._cond.notify_all()

    # ------------------------------------------------------------------
    # introspection
    # ------------------------------------------------------------------
    def capabilities(self) -> dict:
        """:func:`rietx.capabilities`, verbatim — the client's one guess-free call."""
        return _capabilities().model_dump(mode="json")

    def help(self) -> dict:
        """The whole help corpus, plus the base its anchors are relative to.

        Static for the life of the build, and needs no project, so it sits
        beside :meth:`capabilities` rather than behind the in-flight 409: a
        person reading what a parameter means while a run works is not editing
        anything.  A parameter row carries only its ``help_key``, which indexes
        the ``parameters`` arm here.

        ``docs_url`` rides beside the arms rather than inside one because it is
        not a name anything is looking up: an entry's ``anchor`` is a manual
        page and heading (``theory/corrections.html#surface-roughness``), so
        the one thing a client needs to turn it into a link is where the manual
        lives — and a frontend that spelled that out would be the second
        authority on it (root CLAUDE.md's ``_about`` rule).  It is the manual
        of *this* build, ``<DOCS_URL>/docs/<version>`` (WP-1986): ``dev`` for a
        ``.dev0`` build, ``X.Y`` for a release, so a popover explains the
        version that is running.
        """
        return {**_help_registry(), "docs_url": _about.docs_base(_VERSION)}

    def spacegroup(self, symbol: str) -> dict:
        """What one space-group symbol *is*, and what it costs the cell.

        Project-free, beside :meth:`capabilities` and :meth:`help` for the same
        reason: it is a fact about a symbol, not about a model, and the one
        caller that needs it — the wizard's typed-cell step (WP-1206) — runs
        before any project exists.  The same
        :func:`~rietx.gui.symmetry.symbol_facts` the model panel's phase summary
        rides on, so the two cannot disagree about what a setting constrains.

        ``free_cell`` is why it exists: the form draws the boxes this names, so
        a cell parameter the symmetry determines is never offered and the
        client holds no copy of the constraint rule.

        An unresolvable symbol is a refusal here, not an ``error`` row.  The
        row shape belongs to :func:`~rietx.gui.symmetry.phase_facts`, whose job
        is to keep a panel rendering over a model that cannot resolve its own
        symbol; this route is a lookup, and a symbol with no answer has none.
        """
        text = str(symbol or "").strip()
        if not text:
            raise GuiError("'space_group' is required", where=["space_group"])
        try:
            return symmetry.symbol_facts(text)
        except (ValueError, RuntimeError) as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404,
                           where=["space_group"]) from None

    def spacegroups(self) -> dict:
        """Every space-group setting, for the Change space group dialog's list.

        Project-free beside :meth:`spacegroup`: a fact about the tables, not
        about a model.  :func:`~rietx.gui.symmetry.space_group_table` builds it
        from gemmi, so the client holds no copy of the table.
        """
        return {"space_groups": list(symmetry.space_group_table())}

    def version(self) -> dict:
        self._look_for_writer()     # no page may be open to have asked
        stopped = self._stopped
        return {"package_version": _VERSION, "pid": os.getpid(),
                "backend": self.backend, "solver": self.solver,
                # absolute: `rietx gui sample.rex` opens a relative path, and
                # a script reads this from another folder (WP-2390)
                "project": (None if self.project is None
                            else str(Path(self.project.path).absolute())),
                # another program has it, so this window only shows it (WP-2397)
                "taken_over": stopped is not None and stopped["reason"] == "in_use",
                # what a `--watch` window follows, "project" or "folder";
                # a window a person works in follows nothing (WP-2409)
                "watching": None}

    # ------------------------------------------------------------------
    # uploads (WP-1014)
    # ------------------------------------------------------------------
    def upload(self, kind: str, *, data: bytes | None = None, filename: str = "",
               token: str = "", options: dict | None = None) -> dict:
        """Stage a file (or re-read one already staged) and describe it.

        The two argument shapes are the two halves of one flow: **bytes plus a
        filename** stage a new file, **a token** re-reads one with different
        options — which is what the aniso checkbox and the pdCIF block picker
        need, since flipping either must not mean re-uploading a file the server
        already has.

        Not idle-gated.  An upload reads its own staged copy and touches neither
        the models nor the project, so it is one of the few verbs that is safe
        while a fit runs; the *commit* verbs it feeds are all idle-only already.
        """
        opts = dict(options or {})
        try:
            if kind not in UPLOAD_KINDS:
                raise UploadRefused(f"unknown upload kind {kind!r}; expected one "
                                    f"of {list(UPLOAD_KINDS)}", where=["kind"])
            if data or (filename and not token):  # an empty file says it is empty
                staged = self.uploads.stage(kind, filename, data or b"")
            elif token:
                staged = self.uploads.get(token, kind)
            else:
                raise UploadRefused(
                    "send the file's bytes with ?filename=<name>, or "
                    "?upload=<token> to re-read one already staged",
                    where=["upload"])
            if kind == "pattern":
                from ..io.readers import READER_OPTIONS
                return preview_pattern(staged, reader_options={
                    k: v for k, v in opts.items() if k in READER_OPTIONS})
            if kind == "cif":
                return preview_cif(staged, aniso=bool(opts.get("aniso")),
                                   phase_name=opts.get("phase_name"))
            return preview_instrument(staged)
        except UploadRefused as exc:
            raise _refused(exc) from None

    def upload_scans(self, token: str) -> dict:
        """What there is to choose between in a staged multi-scan file.

        A **separate** route from the preview on purpose.  ``scan_count`` travels
        in the pattern's own metadata from the single read the preview already
        did, so showing "3 scans" never costs a second parse of a 60 MB file;
        *labelling* them does, because a label is the file's own comment or the
        range each scan stepped through, and neither is knowable without walking
        the ranges.  So the picker fetches this when a person opens it, and a
        wizard that never touches the control never pays for it.

        Refused rather than answered with a one-element list for a format that
        holds one measurement per file: "this file has one scan" and "this format
        has no scan structure" are different answers.
        """
        from ..io.readers import list_scans

        try:
            staged = self.uploads.get(token, "pattern")
            return {"scans": [scan_facts(s) for s in list_scans(staged.path)]}
        except UploadRefused as exc:
            raise _refused(exc) from None
        except (ValueError, OSError) as exc:
            raise GuiError(str(exc), code="upload_refused", status=400,
                           where=["scan"]) from None

    # ------------------------------------------------------------------
    # project
    # ------------------------------------------------------------------
    def project_new(self, body: dict) -> dict:
        """``Project.create`` from a request body.

        Each of the three inputs takes a server-side path *or* the token of a
        staged upload (WP-1014), which is the whole of the commit step: the file
        was read once already, so a project is only ever created around bytes
        that parsed.  ``structure`` is an inline :class:`Structure` dict,
        ``{"cif": path}`` or ``{"upload": token, "aniso": bool}``; ``instrument``
        is an inline dict, ``{"preset": name, …}`` or ``{"upload": token}`` (with a
        ``geometry`` for a file that states none), and
        is **required** because :class:`Instrument` has no default source and
        guessing a diffractometer is exactly the kind of silent assumption this
        package refuses.

        ``structure`` takes a fourth form since WP-1206: ``{"space_group":
        symbol, "cell": {…}}``, the Le Bail scaffold a person types when there
        is no CIF; and a fifth since WP-1207: ``null``, a **pattern-only**
        project with no phase at all, whose phase you find by indexing it.
        The key itself stays required — a client that forgot it is told so
        rather than handed a phase-free project.  ``mode`` is then **refused** at ``"rietveld"`` rather than
        overridden — a Rietveld fit over a dummy carbon is not a thing to offer,
        and a mode the caller chose is not a mode to change behind them.  (Adopt
        does choose the method, because there the caller chose a *candidate*,
        not a mode.)

        ``mode="pawley"`` marks every phase ``intensities="pawley"`` and stores
        ``"rietveld"`` (WP-2393), the one representation a switch, an Adopt and
        an undo all read.  A pattern-only project has no phase to carry the
        choice, so it keeps the mode it was asked for until a cell is adopted.

        ``warnings`` beside the project is what reading the structure warned
        (:func:`_warned`), such as the image taken for a restraint an earlier
        release saved as a number (WP-2435).
        """
        self._require_idle(writes=False)
        path = _need(body, "path")
        pattern = self._as_pattern_path(_need(body, "pattern"))
        if "structure" not in body:
            # Absent is a mistake; `null` is an answer.  `dict.get` cannot tell
            # them apart, and only one of them should create a phase-free
            # project silently (WP-1207).
            raise GuiError(
                "structure is required: pass a CIF, an upload token, an inline "
                "model or a typed cell — or null for a pattern-only project, "
                "whose phase you find by indexing it",
                where=["structure"])
        files = ModelFiles()
        structure, said = _warned(lambda: _as_structure(
            body.get("structure"), self.uploads, files=files))
        if _is_typed_cell(body.get("structure")) and body.get("mode") in (
                None, "rietveld"):
            raise GuiError(
                "a typed cell carries no atoms, so it cannot be refined in "
                "rietveld mode; create the project in 'lebail' or 'pawley' "
                "mode, and add atoms later to switch",
                where=["mode"])
        instrument = _as_instrument(_with_file_optics(
            body.get("instrument"), lambda: read_pattern(
                pattern, **(body.get("reader_options") or {})).metadata),
            self.uploads, files)
        kw: dict[str, Any] = {}
        for key in ("mode", "two_theta_limits", "excluded_regions",
                    "reader_options", "ui"):
            if body.get(key) is not None:
                kw[key] = body[key]
        if kw.get("mode") == "pawley" and structure.phases:
            structure = method_mod.marked(structure, "pawley")
            kw["mode"] = "rietveld"
        mode = str(kw.get("mode", "rietveld"))
        refused = method_mod.conflict(structure, mode)
        if refused:
            raise GuiError(refused, where=["mode"])
        if body.get("plan") is not None:
            # expanded here, since ``Project.create`` reads the mode alone and
            # would give an all-Pawley project a Rietveld plan's stages
            kw["plan"] = PlanSpec.from_plan(resolve_plan(
                _as_plan_argument(body["plan"]),
                method_mod.plan_mode(structure, mode), instrument.geometry.kind))
        try:
            with model_read_from(files.read):
                project = Project.create(path, pattern=pattern, structure=structure,
                                         instrument=instrument, backend=self.backend,
                                         solver=self.solver, **kw)
        except (FileExistsError, FileNotFoundError, ValueError, KeyError) as exc:
            raise GuiError(str(exc), code="PROJECT_ERROR") from None
        self._adopt(project, self._hold(Path(project.path)))
        self.list_beside(project.path)
        return {**self.project_doc(), "warnings": said}

    def _as_pattern_path(self, pattern: Any) -> str:
        """A pattern argument as a path: a server-side one, or a staged upload's.

        The staged file is what ``Project.create`` copies, so the project owns
        its own bytes from the first moment and the staging directory can be
        thrown away with the session — the copy is byte-for-byte either way
        (WP-1005: the bytes are the contract).
        """
        if isinstance(pattern, dict):
            token = _need(pattern, "upload")
            try:
                return str(self.uploads.get(str(token), "pattern").path)
            except UploadRefused as exc:
                raise _refused(exc, ["pattern.upload"]) from None
        return str(pattern)

    def project_open(self, body: dict) -> dict:
        """``Project.open``, with its refusal messages surfaced verbatim.

        ``Project.open`` distinguishes a missing pattern, changed bytes, a
        same-bytes/different-numbers reader change, a tree recorded against
        another pattern, a missing log, a future format major and a
        multi-pattern document — seven causes with seven remedies.  Collapsing
        them into "could not open project" would throw away the only place a
        user will ever read which one happened.

        A project another program is writing is a 409, ``PROJECT_IN_USE``, whose
        one ``details`` entry says who and since when (WP-2397).  Two keys
        answer it: ``copy`` opens a working copy, as ``--scratch`` does, and
        ``take_over`` claims the project, after which the other window stops
        writing.  Nothing takes over a project while a fit runs on it.

        The project bar lists the folder a project was opened from, and sends
        ``from_list`` with an open of its own: going down a folder's projects,
        one of them from elsewhere, must not turn the list under the pointer
        (WP-2438).

        The last fit is on screen again (WP-2437, :meth:`_draw_opened`).  The
        answer's ``drawing`` is true where its curve follows.
        """
        started = time.monotonic()
        self._require_idle(writes=False)
        root = Path(str(_need(body, "path"))).expanduser()
        try:
            if root.name == PROJECT_JSON and root.is_file():
                root = root.parent
            is_project = (root / PROJECT_JSON).is_file()
        except OSError as exc:      # a folder this user cannot read
            raise GuiError(str(exc), code="PROJECT_ERROR") from None
        source = None
        if body.get("copy"):
            from .server import scratch_copy

            source = str(root.resolve())
            try:
                root = scratch_copy(root)
            except OSError as exc:
                raise GuiError(f"could not copy the project: {exc}",
                               code="PROJECT_ERROR") from None
        # before the read, so nobody writes between the two
        claim = (self._hold(root, take_over=bool(body.get("take_over")))
                 if is_project else None)
        try:
            project = Project.open(root, backend=self.backend, solver=self.solver)
        except (OSError, ValueError) as exc:
            if claim is not None:
                _writer.release(claim)
            # OSError, not only FileNotFoundError: a folder this user cannot
            # read is a refusal to report, never a 500 or a failed launch
            raise GuiError(str(exc), code="PROJECT_ERROR") from None
        self._adopt(project, claim, started=started)
        if source is not None:
            self.scratch = (project, source)
        if not body.get("from_list"):
            self.list_beside(source or root)
        return self.project_doc()

    def project_doc(self) -> dict:
        """The settings document plus what a client needs about the data."""
        p = self._need_project()
        ref = p.data_ref
        return {
            # resolved, as the recent list stores it: `rietx gui sample.rex`
            # opens a relative path
            "path": str(Path(p.path).resolve()),
            # the folder the File menu's Save a copy and Export start in (WP-2133)
            "save_in": str(self._save_in(Path(p.path).resolve())),
            "doc": p.doc.model_dump(mode="json"),
            "data": {
                "filename": ref.filename, "reader": ref.reader,
                "options": dict(ref.options), "n_points": ref.n_points,
                "two_theta_range": list(ref.two_theta_range),
                # which weights the fit uses is a correctness property that is
                # invisible once the file is read (CLAUDE.md, Weights)
                "has_sigma": ref.has_sigma,
                # The source's emission lines, primary first — the instrument's
                # own numbers, because the plot's readout says d = λ/(2 sin θ)
                # and names which line a candidate tick belongs to (WP-1213).
                # Here rather than on the window payload: λ is a fact about the
                # instrument, not about a fitted curve, and this is the view a
                # project has before any fit.  The peak document carries a
                # wavelength too and it is *not* this one — it is the λ the
                # picker ran at, which an instrument edit afterwards leaves
                # behind.
                "wavelengths": [float(line.wavelength.value) for line
                                in p.refinement.instrument.source.lines],
                # how many channels survive the limits and the exclusions — the
                # check that a shaded band is telling the truth (WP-1033).  A
                # band drawn over points still in the residual is worse than no
                # band, and this number is what makes the difference readable
                # without re-running anything.
                "n_fitted": int(p.fitted_mask().sum()),
            },
            "head": p.refinement._head_id,
            # the curve of the step it opened on is still being computed, and
            # ``/api/result`` answers when it is there (WP-2437)
            "drawing": self._drawing is not None,
            "n_nodes": len(p.history),
            # A model fact on the settings document, like `head` beside it and
            # for the same reason: a client needs to know a *run* is refused
            # before it offers one (WP-1207), and the alternative is fetching
            # the whole structure to count a list.  Derived on every read, so
            # it is a summary rather than a second authority — the phases live
            # in the history like every other model fact.
            "n_phases": len(p.refinement.structure.phases),
            # whether the project holds a series, which it then opens on
            # (WP-2433): staged patterns, a last run, or a saved one that did
            # not read, whose reason only the Series workflow shows
            "has_series": bool(self._series.members or self._series_run
                               or self._series_note),
            # what the project does, where ``doc.mode`` is the whole-fit
            # setting: "pawley" when every phase is, "mixed" when some are
            # (WP-2393)
            "method": method_mod.project_method(p.refinement.structure, p.doc.mode),
            # the atoms another program's file would state
            "has_atoms": not any(map(method_mod.needs_atoms,
                                     p.refinement.structure.phases)),
            # the phases a Rietveld fit refuses, which add nothing to a
            # calculated curve and keep their ticks
            "without_atoms": fitted_without_atoms(p.refinement.structure,
                                                  p.doc.mode),
            # What the readers repaired or assumed on the read this session
            # holds (WP-1522): the pattern reader's (a reversed scan, dropped
            # rows, a scaled intensity) and the history reader's (a declared
            # range restored or left off, an earlier tree skipped).  A repair
            # that changes how the next fit moves must be readable where that
            # fit is started, and these are its only carrier: `Project` keeps
            # them in memory, never in project.json.  On the document rather
            # than on the open route's answer alone, so a reload's
            # `GET /api/project` still says it; in the readers' order, as
            # `Diagnostic` dumps carrying how each prints (`full`,
            # `warning_under`) as the result's rows do, the order to show
            # them being the panel's.
            "data_diagnostics": _viewed(p.data_diagnostics),
            "history_diagnostics": _viewed(p.history_diagnostics),
            # and the CIF's and the instrument file's, off the step that read each
            "file_diagnostics": _viewed(p.refinement.history._file_diagnostics()),
            # `rietx gui --scratch`'s source, so the File menu can say that
            # Show in Finder shows the copy and not the project named on the
            # command line (WP-2378); null for a project opened as itself
            "scratch_of": self._scratch_of(),
        }

    def project_patch(self, body: dict) -> dict:
        """Change settings, and persist them at once.

        ``ui`` merges at the top level (the frontend owns those keys and pushes
        whole blobs for the panel it touched); a ``null`` value drops a key.
        ``excluded_regions`` goes through ``Project.set_excluded_regions`` so the
        document and the in-memory pattern cannot disagree about what is masked.

        An inverted or empty interval is refused in
        :func:`schemas.project.check_interval`'s words — the same sentence the
        ``.rxt`` document refuses with, because the document's field validators
        are what both routes run into (WP-1033).

        All or nothing (WP-2126): every setting is first written to a copy of
        the document, whose validators refuse, and only then to the project.
        Written straight in, a refused ``excluded_regions`` left the ``mode``
        sent with it in the live document, unsaved, for the next save to
        persist and the next run to use.

        ``mode`` is the setting for the whole fit.  It is refused where this
        model cannot be fitted under it (:func:`rietx.gui.method.conflict`),
        and a plan stored from a preset follows it (WP-2393).
        """
        self._require_idle()
        p = self._need_project()
        unknown = set(body) - {"mode", "two_theta_limits", "excluded_regions",
                               "indexing", "ui"}
        if unknown:
            raise GuiError(f"unknown setting(s): {sorted(unknown)}; the plan has "
                           "its own route and the model lives in the history",
                           where=sorted(unknown))
        draft = p.doc.model_copy(deep=True)
        if "mode" in body:
            with self._settings_refusal("mode"):
                draft.mode = body["mode"]
            refused = method_mod.conflict(p.refinement.structure, draft.mode)
            if refused:
                raise GuiError(refused, where=["mode"])
        if "indexing" in body:
            # whole-object replace, like the plan: the form pushes the block
            # it edited, and a partial merge would let two half-specs disagree
            from ..schemas.indexing import IndexingControls

            with self._settings_refusal("indexing"):
                draft.indexing = IndexingControls.model_validate(
                    body["indexing"] or {})
        if "two_theta_limits" in body:
            limits = body["two_theta_limits"]
            with self._settings_refusal("two_theta_limits"):
                draft.two_theta_limits = (None if limits is None
                                          else _pair(limits, "two_theta_limits"))
        if "excluded_regions" in body:
            regions = [_pair(r, "excluded_regions")
                       for r in (body["excluded_regions"] or [])]
            with self._settings_refusal("excluded_regions"):
                draft.excluded_regions = regions
        ui = body.get("ui") or {}
        if not isinstance(ui, dict):
            raise GuiError("'ui' maps a key to a value, or to null to drop it",
                           where=["ui"])
        for key, value in ui.items():
            if value is None:
                draft.ui.pop(key, None)
            else:
                draft.ui[key] = value
        # every setting validated: write the draft's values into the project
        was = self._method_now(p)
        p.doc.mode = draft.mode
        self._plan_follows(p, was)
        p.doc.indexing = draft.indexing
        p.doc.two_theta_limits = draft.two_theta_limits
        if "excluded_regions" in body:
            p.set_excluded_regions(list(draft.excluded_regions))
            answer = p.refinement._answer or {}
            if answer.get("from_node") and answer["fitted"] and not answer["fits_step"]:
                # drawn on other channels than the step's: these may be its own
                self._draw_head()
        p.doc.ui = draft.ui
        p.save()
        return self.project_doc()

    @staticmethod
    @contextmanager
    def _settings_refusal(where: str):
        """Turn a document validator's refusal into this verb's 400 (WP-1033).

        The message is passed through with pydantic's ``"Value error, "`` prefix
        removed and nothing else added: the sentence a client shows is the one
        :func:`schemas.project.check_interval` wrote, so the wire route, the
        ``.rxt`` document and a bare ``doc.two_theta_limits = …`` all refuse
        alike.  Without this the assignment raises ``ValidationError`` and the
        transport answers 500 — true, and useless to the person who typed it.
        """
        from pydantic import ValidationError

        try:
            yield
        except ValidationError as exc:
            message = str(exc.errors()[0]["msg"])
            raise GuiError(message.removeprefix("Value error, "),
                           where=[where]) from None

    def project_save(self) -> dict:
        """Rewrite ``project.json``.

        Every settings verb above already saved, and the model was on disk the
        moment its node was appended, so this is a flush a client may call and
        never a thing it must call.  It exists because a "Save" affordance will
        exist, and it should do something honest.
        """
        p = self._need_project()
        p.save()
        return {"saved": str(p.path), "updated_utc": p.doc.updated_utc}

    # -- the File menu (WP-2133) -------------------------------------------
    #
    # The maintainer's save model A (2026-11-07): work saves itself, so the
    # menu has no Save, and what it does to a project is done to the *folder*.
    # Four rules, shared by the verbs below.  Each is idle-only, the 409
    # outranking every other refusal, because a stage appends to the history
    # log while it runs and a copy or a move taken then could split a line.  A
    # name is one path component, refused rather than cleaned.  A destination
    # folder passes the folder browser's containment gate (WP-1205).  And no
    # folder is ever replaced: an existing destination is a 409.

    def project_copy(self, body: dict) -> dict:
        """Copy the whole project folder, history included, and stay on this one.

        "Save a copy" in the document apps' sense: the window keeps the
        project it had, and the copy is a project of its own from the moment
        it exists, opened later through Open or Open recent like any other.
        """
        self._require_idle(writes=False)
        p = self._need_project()
        target = self._destination(_need(body, "directory"), _need(body, "name"))
        if target.is_relative_to(Path(p.path).resolve()):
            raise GuiError("a project cannot be copied into itself",
                           where=["directory"])
        _refuse_existing(target)
        try:
            shutil.copytree(p.path, target, symlinks=True,
                            ignore=shutil.ignore_patterns(f"{_writer.WRITER_FILE}*"))
        except OSError as exc:
            raise GuiError(f"could not copy the project to {target}: {exc}",
                           code="PROJECT_ERROR") from None
        return {"path": str(target), "name": target.name}

    def project_rename(self, body: dict) -> dict:
        """Rename the project's folder where it stands."""
        self._require_idle()
        p = self._need_project()
        source = Path(p.path).resolve()
        target = source.parent / _project_name(_need(body, "name"))
        # the names as strings: Windows compares paths without case, so a
        # path test calls ``sample.rex`` → ``Sample.rex`` a no-op (WP-2143)
        if target.name == source.name:
            return self.project_doc()
        self._relocate(target)
        return self.project_doc()

    def project_move(self, body: dict) -> dict:
        """Move the project's folder into another folder, keeping its name."""
        self._require_idle()
        p = self._need_project()
        source = Path(p.path).resolve()
        # the folder's own name, unvetted: a project the Python API made may
        # lack the suffix, and a move must not rename it on the way
        target = self._browsable_folder(_need(body, "directory")) / source.name
        if target == source:
            return self.project_doc()
        if target.is_relative_to(source):
            raise GuiError("a project cannot be moved into itself",
                           where=["directory"])
        self._relocate(target)
        return self.project_doc()

    def project_reveal(self, body: dict | None = None) -> dict:
        """Show the project's folder in the platform's file manager (WP-2378).

        The maintainer's note of 2026-12-17: "We should have show in Finder.
        Or show location, I guess, for Windows or Linux."  WP-2133 left it out
        because a page cannot reveal a folder; the server can, being on the
        same machine (it binds 127.0.0.1 only).  It reveals the open project's
        own folder, or with ``path`` one of the projects the last listing named
        or a file it gave under one (WP-2438), and nothing else.  It changes nothing, so
        a run in flight does not refuse it.  Under ``--scratch`` the folder
        is the copy, and the answer says which project it copies.
        """
        named = (body or {}).get("path")
        if named is None:
            path = Path(self._need_project().path).resolve()
        elif isinstance(named, str) and (
                named in self._listed_paths
                or any(named in files for files in self._listed_paths.values())):
            path = Path(named)
        else:
            raise GuiError(f"{named} is not a project or a file this window lists",
                           where=["path"])
        if not path.exists():       # gone since it was listed
            raise GuiError(f"{path} is not there now", code="NOT_FOUND", status=404,
                           where=["path"])
        command = reveal_command(path, sys.platform)
        try:
            subprocess.Popen(command, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            # no file manager here (a headless Linux without xdg-open)
            raise GuiError(f"could not run {command[0]} to show {path}: {exc}",
                           code="REVEAL_UNAVAILABLE", status=409) from None
        p = self.project
        shown = p is not None and Path(p.path).resolve() == path
        return {"path": str(path), "command": command,
                "scratch_of": self._scratch_of() if shown else None}

    def _scratch_of(self) -> str | None:
        """The project the open one is a ``--scratch`` copy of, or None."""
        if self.scratch is None or self.scratch[0] is not self.project:
            return None
        return self.scratch[1]

    def project_close(self) -> dict:
        """Close the project: the session holds none, and the start screen shows.

        Nothing is saved here because nothing is unsaved (save model A).  The
        recent list's entry is marked ``closed``, so the next launch shows the
        start screen rather than reopening a project its user closed.
        """
        self._require_idle(writes=False)
        p = self._need_project()
        path = str(Path(p.path).resolve())
        with self._cond:
            self._let_go()
            self._stopped = None
            self.project = None
            self._drawing = None
            self._agent_follows(p)
            self._run = _idle_run()
            self._last_rwp = None
            self._index_result = None
            self._extinction = None
            self._peak_ed = None
            self._series = series_mod.SeriesSetup()
            self._series_run = None
            self._series_live = None
            self._series_reads = {}
            self._series_withheld = {}
            self._series_first = None
            self._series_note = None
            self._series_fp = {}
            self._cond.notify_all()
        with self._state_turn():
            self._write_recent([
                {**_recent_entry(e), "closed": True} if str(e.get("path", "")) == path
                else _recent_entry(e) for e in self._recent_raw()])
        return {"closed": path}

    def _destination(self, directory: Any, name: Any) -> Path:
        """``directory/name`` for a copy or a move, refused where it may not go."""
        return self._browsable_folder(directory) / _project_name(str(name))

    def _browsable_folder(self, directory: Any) -> Path:
        """A destination folder the person chose in the folder browser.

        The browser's own gate (WP-1205, :meth:`fs`): resolved first, then
        contained in one of the two roots, so a client cannot name a folder the
        browser would not have listed.
        """
        folder = Path(str(directory)).expanduser().resolve()
        self._need_browsable(folder, "directory")
        if not folder.is_dir():
            raise GuiError(f"{folder} is not a folder", where=["directory"])
        return folder

    def _relocate(self, target: Path) -> None:
        """Move the open project's folder to ``target`` and follow it.

        The session keeps its project object, result and run frame: only two
        things hold the old place, ``Project.path`` and the history log's own
        path, which every later node is appended to.  The recent list swaps the
        old entry for the new one.
        """
        p = self._need_project()
        source = Path(p.path).resolve()
        # a case-only rename on a case-insensitive volume (the macOS default)
        # finds its own folder at the target; shutil.move renames it in place
        if not (target.exists() and os.path.samefile(target, source)):
            _refuse_existing(target)
        # the claim goes with the folder: let go here, made again at the target
        self._moving = True
        self._let_go()
        try:
            shutil.move(str(source), str(target))
        except OSError as exc:
            self._moving = False
            self._claim = self._hold(source) if source.is_dir() else None
            raise GuiError(f"could not move the project to {target}: {exc}",
                           code="PROJECT_ERROR") from None
        with self._cond:
            # over a claim made at the old place since the let-go: that program
            # has lost the folder, and the next write there is refused
            self._claim = _writer.hold(target, program=_writer.WINDOW, url=self.url,
                                       take_over=True)
            p.path = target
            p.history.path = target / p.doc.history_file
            self._desk.was_at.add(source)
            self._moving = False        # last, so no look meets the old place
            self._peak_ed = None
            # a saved series (WP-2376) holds the old place twice: its member
            # files, registered in place, and the folder its logs replay from
            self.uploads.relocate(source, target)
            if self._series_run is not None and "root" in self._series_run:
                self._series_run["root"] = target
            # the third place that holds the old path: the recovery copy's key
            # (WP-2209); a move made in the app takes the pending edits along
            try:
                recovery_mod.move(self.state_dir, source, target)
            except OSError:
                pass  # the edits are still on screen; the next write re-keys them
        with self._state_turn():
            self._write_recent([_recent_entry(e) for e in self._recent_raw()
                                if str(e.get("path", "")) != str(source)])
            self._remember(p)

    def settings(self) -> dict:
        """The **app's** own `ui` keys — the ones that belong to the person.

        A second `ui` dict, deliberately, and the line between the two is what
        the key is *about* (WP-1044).  A column width, Simple/Advanced, a stored
        splitter position are facts about a project: it has four phases, so the
        table wants to be wide.  A theme is a fact about the person and the room
        they are in, and `ProjectDoc.ui` gave the wrong answer for it — measured,
        choosing dark and then opening a second project came back `system`,
        because ``readUi`` re-reads the choice off whichever document is open and
        a fresh project has never been told.

        It lives in the state directory beside ``recent.json`` for the same
        reason that list does: it survives the project, the port a client
        happens to be served on, and the browser profile it was chosen in.  The
        dict is **open** exactly as ``ProjectDoc.ui`` is — the frontend owns the
        keys — and an unreadable or hand-mangled file is an empty one, never an
        error, because no setting here is worth refusing to start over.
        """
        if self._unsaved_ui is not None:
            return {"ui": dict(self._unsaved_ui)}
        try:
            raw = json.loads((self.state_dir / "settings.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        ui = raw.get("ui") if isinstance(raw, dict) else None
        return {"ui": ui if isinstance(ui, dict) else {}}

    @contextmanager
    def _state_turn(self) -> Iterator[None]:
        """Hold the state directory over a read of one of its files and the
        write that rests on it (WP-2378).

        The server answers each request on its own thread, and ``rietx watch``
        and other windows write the same files.  Windows has no lock for a
        folder, so there two *processes* are only close together.
        """
        try:
            self.state_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass  # a read-only home: the write says so, each in its own way
        with _writer.turn(self.state_dir):
            yield

    def settings_patch(self, body: dict) -> dict:
        """Merge `ui` keys into the app settings and persist them at once.

        Same grammar as :meth:`project_patch` one scope up — top-level merge, a
        ``null`` value drops a key, settings persist on the verb rather than on
        a later save — so a client that knows one knows the other.  It takes no
        project and never the 409: nothing here can disagree with a run in
        flight.
        """
        unknown = set(body) - {"ui"}
        if unknown:
            raise GuiError(f"unknown setting(s): {sorted(unknown)}; app settings "
                           "are the frontend's own 'ui' keys",
                           where=sorted(unknown))
        patch = body.get("ui") or {}
        if not isinstance(patch, dict):
            raise GuiError("'ui' maps key → value", where=["ui"])
        with self._state_turn():
            ui = self.settings()["ui"]
            for key, value in patch.items():
                if value is None:
                    ui.pop(key, None)
                else:
                    ui[key] = value
            try:
                theme.store_ui(self.state_dir, ui)
                self._unsaved_ui = None
            except OSError:
                # a read-only home costs the *persistence*, not the choice,
                # which this process keeps
                self._unsaved_ui = ui
        return {"ui": ui}

    # ------------------------------------------------------------------
    # recovery of unapplied edits (WP-2209)
    # ------------------------------------------------------------------
    def recovery(self) -> dict:
        """The open project's recovery copy of unapplied edits, or ``draft: None``.

        ``head`` is the node the edits were made against and ``head_now`` the
        project's, so the client can say the project moved since.  Not behind
        the run's 409: reading a copy changes nothing.
        """
        p = self._need_project()
        record = recovery_mod.read(self.state_dir, p.path)
        if record is None:
            return {"draft": None}
        draft = record["draft"]
        if record.get("version") == 1:
            draft = self._draft_on_labels(draft, record.get("head"))
        return {"draft": draft, "saved_utc": record.get("saved_utc"),
                "head": record.get("head"), "head_now": p.refinement._head_id}

    def _draft_on_labels(self, draft: dict, head: str | None) -> dict:
        """A copy whose paths counted atoms, read onto their labels (WP-2140).

        They counted the atoms of the step the edits were made against.  The
        Text document is kept as typed: its first line says which spelling it
        is in, and :func:`rietx.gui.textdoc.changes` reads both.
        """
        ref = self._need_project().refinement
        node = ref.history.nodes.get(head)
        structure = ref.structure if node is None else node.state.structure
        count = AtomNumbering([ph.atoms for ph in structure.phases])
        out = {k: v if k == "text" else respelled(v, count.text) for k, v in draft.items()}
        plan = out.get("plan")
        if isinstance(plan, dict) and isinstance(plan.get("stages"), list):
            out["plan"] = {**plan, "stages": [
                {**s, **{k: count.globs(s[k], places=True) for k in ("turn_on", "turn_off")
                         if isinstance(s.get(k), list)}} if isinstance(s, dict) else s
                for s in plan["stages"]]}
        return out

    def recovery_put(self, body: dict) -> dict:
        """Keep a project's pending edits, or drop them with ``draft: null``.

        The write names its project rather than meaning the open one.  The
        client writes once more after a switch has landed, for the project it
        is leaving: New project and Close are answered before the shell hears
        of them, and a write keyed to "whatever is open" would then put one
        project's edits under the next one's name.  So ``project`` must be a
        project folder, and ``head`` is the node the client drew the edits
        against.  ``draft: null`` deletes the copy: the client sends it when
        the edits are applied, reverted or discarded.  Not behind the run's
        409, for ``settings_patch``'s reason: nothing here can disagree with a
        run, and an edit made during one must still be kept.
        """
        unknown = set(body) - {"project", "head", "draft"}
        if unknown:
            raise GuiError(f"unknown key(s): {sorted(unknown)}; a recovery write "
                           "is {project, head, draft}", where=sorted(unknown))
        project = Path(str(_need(body, "project"))).expanduser()
        if "draft" not in body:
            raise GuiError("missing 'draft' (an object, or null to delete the copy)",
                           where=["draft"])
        draft = body["draft"]
        if draft is not None and not isinstance(draft, dict):
            raise GuiError("'draft' is an object, or null to delete the copy",
                           where=["draft"])
        head = body.get("head")
        if head is not None and not isinstance(head, str):
            raise GuiError("'head' is a node id, or null", where=["head"])
        if not (project / PROJECT_JSON).is_file():
            raise GuiError(f"{project} is not a project folder; pending edits are "
                           "kept only for a project", where=["project"])
        if draft is None:
            recovery_mod.discard(self.state_dir, project)
            return {"draft": None}
        try:
            record = recovery_mod.write(self.state_dir, project, draft, head)
        except ValueError as exc:
            raise GuiError(str(exc), where=["draft"]) from None
        except OSError as exc:
            raise GuiError(f"could not keep the pending edits in "
                           f"{recovery_mod.root(self.state_dir)}: {exc}",
                           code="RECOVERY_ERROR") from None
        return {"saved_utc": record["saved_utc"], "head": record["head"]}

    # ------------------------------------------------------------------
    # examples (WP-1204)
    # ------------------------------------------------------------------
    def examples(self) -> dict:
        """The example projects this build carries, and whether each is built.

        ``built`` is what makes the empty state honest about cost: the first
        open of the 11-BM example copies 2.5 MB and reads it, and every later
        one is a plain :meth:`project_open`.

        They are built into the **state directory** rather than beside the
        packaged data, for the reason ``recent.json`` lives there: an example
        is a project the person then edits, and package data is read-only,
        shared between virtual environments, and replaced by the next upgrade.
        """
        from ..examples import list_examples

        return {"examples": [
            {"name": e.name, "title": e.title, "description": e.description,
             "bytes": e.bytes, "path": str(self._example_path(e.name)),
             "built": (self._example_path(e.name) / "project.json").is_file()}
            for e in list_examples()]}

    def _example_path(self, name: str) -> Path:
        """Where ``name`` is built, refusing any name this build does not carry.

        The refusal is what makes the path safe to join: ``name`` reaches here
        from a request body, and it is checked against the *list* rather than
        sanitised, so there is no traversal to get wrong.
        """
        from ..examples import list_examples

        known = [e.name for e in list_examples()]
        if name not in known:
            raise GuiError(
                f"unknown example {name!r}; this build carries {known}",
                code="UNKNOWN_EXAMPLE", where=["name"])
        return self.state_dir / "examples" / f"{name}{_about.PROJECT_SUFFIX}"

    def example_open(self, body: dict) -> dict:
        """Open an example, building it first if this is its first open.

        Returns exactly what :meth:`project_open` returns, because that is what
        it ends in — an example is a project like any other from the moment it
        exists, and nothing downstream should be able to tell.
        """
        self._require_idle(writes=False)
        name = str(_need(body, "name"))
        root = self._example_path(name)
        if not (root / "project.json").is_file():
            self._build_example(name, root)
        return self.project_open({"path": str(root)})

    def example_reset(self, body: dict) -> dict:
        """Throw away this example's copy and build it again.

        The one destructive verb on this surface, and deliberately narrow: it
        removes a directory under ``state_dir/examples`` whose name came from
        the example list, never a path a client chose.  What it discards is the
        person's edits to *the example*, which is the whole request — the
        confirmation belongs in the UI, not in a refusal here.
        """
        from ..examples import _fetch_inputs

        self._require_idle(writes=False)
        name = str(_need(body, "name"))
        root = self._example_path(name)
        if (root / "project.json").is_file():
            writer = _writer.other_writer(root)
            if writer is not None:      # it is on screen in another window
                raise self._in_use(root, writer)
            # a download that fails must leave the person's copy in place
            try:
                _fetch_inputs(name)
            except OSError as exc:
                raise GuiError(f"could not build the {name} example: {exc}",
                               code="EXAMPLE_BUILD_FAILED") from None
            # drop it from the session first: between the removal and the open
            # the directory does not exist, and a reader finding NO_PROJECT is
            # better than one finding half a project.  The run frame goes with
            # it — most of what a reader reaches here is in memory and would
            # answer happily about a project that no longer exists, which is
            # WP-1201's "a statistic outlives the thing it describes"
            if self.project is not None and self.project.path == root:
                with self._cond:
                    self._let_go()
                    self._stopped = None
                    self.project = None
                    self._drawing = None
                    self._run = _idle_run()
                    self._cond.notify_all()
            shutil.rmtree(root)
        # starting the example over is the request, its pending edits included
        recovery_mod.discard(self.state_dir, root)
        self._build_example(name, root)
        return self.project_open({"path": str(root)})

    def _build_example(self, name: str, root: Path) -> None:
        from ..examples import build_example

        try:
            root.parent.mkdir(parents=True, exist_ok=True)
            build_example(name, root.parent)
        except OSError as exc:
            # unlike the recent list, this one cannot be swallowed: there is no
            # project at the end of it, and the person clicked to get one
            raise GuiError(f"could not build the {name} example: {exc}",
                           code="EXAMPLE_BUILD_FAILED") from None

    def recent(self) -> list[dict]:
        """Recently opened projects, newest first.

        A project whose folder has moved stays listed with ``missing`` set
        (WP-2131): the start screen shows it as "Not found" beside Locate… and
        Remove from list, as JetBrains does, rather than letting it vanish
        between two launches with nothing said.  ``phases`` is what
        :meth:`_remember` wrote at the last open, ``[]`` for an entry written
        before it did.
        """
        out = []
        for entry in self._recent_raw():
            row = _recent_entry(entry)
            path = Path(row["path"])
            out.append({**row, "name": path.name,
                        "missing": not (path / "project.json").is_file(),
                        # another program is writing it now (WP-2397)
                        "in_use": _writer.other_writer(path) is not None})
        return out

    def list_beside(self, project: str | Path) -> None:
        """Have the project bar list the folder ``project`` is in."""
        self._listed = Path(project).expanduser().resolve().parent

    def projects(self, query: dict | None = None) -> dict:
        """The projects of the listed folder, each with its state (WP-2438).

        ``projects`` are the ones directly inside ``folder`` and ``elsewhere``
        the recent ones from other folders, both by name.  A row holds facts and
        no time of day, so an answer changes only when something did and the
        page can ask again every few seconds.  Reading takes no claim, opens no
        project and is not refused during a run.

        A row's ``copies`` are the working copies an agent made of the project
        through this window, oldest first.  Its ``files`` are ``None`` unless
        ``query``'s ``files`` names the project, since they are one more folder
        to read.  A name that is no row's is no path to anything.
        """
        asked = frozenset((query or {}).get("files") or ())
        with self._cond:
            p, folder, running = self.project, self._listed, self._state != "idle"
            open_ = None if p is None else Path(p.path).resolve()
            run = dict(self._run) if running else None
            desks = {path: desk for path, (_, desk) in self._desks.items()}
            if open_ is not None:
                desks[open_] = self._desk

        def title(project: Path, copy: Path, run: "runs.Run | None") -> str | None:
            with self._cond:
                if run is not None:
                    desks[project].meets(run)
                return desks[project].titles.get(str(copy))

        with self._listing:
            groups = self._projects.read(
                folder, [_recent_entry(e) for e in self._recent_raw()], open_,
                copies={path: desk.copies for path, desk in desks.items()
                        if desk.copies is not None},
                title=title, files=asked)
            for row in (row for group in groups for row in group):
                if run is not None and row["open"]:
                    # this window's own run, which may leave no record to read
                    row["run"] = {
                        "what": ("indexing" if run["kind"] in ("index", "extinction")
                                 else "fitting"),
                        "index": run["stage_index"], "of": run["n_stages"]}
                if row["open"]:
                    row["scratch_of"] = self._scratch_of()
            # another page may have asked for other files, so what each project
            # gave stays until the project is asked for again
            self._listed_paths = {
                row["path"]: self._listed_paths.get(row["path"], frozenset())
                if row["files"] is None else frozenset(f["path"] for f in row["files"])
                for group in groups for row in group}
        return {"folder": None if folder is None else str(folder),
                "projects": groups[0], "elsewhere": groups[1]}

    def _recent_raw(self) -> list[dict]:
        try:
            raw = json.loads((self.state_dir / "recent.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [e for e in raw if isinstance(e, dict) and e.get("path")] \
            if isinstance(raw, list) else []

    def recent_remove(self, body: dict) -> dict:
        """Drop one entry from the recent list; the project itself is untouched.

        Matched on the stored path exactly, so a path the list does not hold
        changes nothing and is not an error: removing is idempotent.  Not
        behind the 409, like the list itself, since nothing here touches a
        project a run is writing.
        """
        path = str(_need(body, "path"))
        with self._state_turn():
            self._write_recent([_recent_entry(e) for e in self._recent_raw()
                                if str(e.get("path", "")) != path])
        return {"recent": self.recent()}

    def recent_clear(self) -> dict:
        """Empty the recent list (the File menu's Clear the list, WP-2133).

        Only the list: no project is touched.  Not behind the 409, for
        :meth:`recent_remove`'s reason.
        """
        with self._state_turn():
            self._write_recent([])
        return {"recent": []}

    def reopen_last(self) -> str | None:
        """Open the recent list's head at launch, or leave the session empty.

        The start screen's rule (WP-2131, the maintainer's round-9 design):
        a launch with no project named returns to the last project, and the
        start screen shows when there is none.  The head is the last project
        opened, and :meth:`project_close` marks it ``closed`` (WP-2133), so a
        project closed before quitting is not the one open at the next launch.
        A head that has moved, or that refuses to open, leaves the session
        empty rather than failing the launch: the start screen then lists it.
        One another window has is asked about there, since that window is often
        this person's own, left behind by a closed tab (WP-2397).
        Returns the path opened, or ``None``.
        """
        head = next(iter(self.recent()), None)
        if head is None or head["missing"] or head.get("closed"):
            return None
        try:
            self.project_open({"path": head["path"]})
        except GuiError as exc:
            if exc.code == "PROJECT_IN_USE":
                self.refuse(head["path"])
            return None
        return head["path"]

    def fs(self, path: str | None) -> dict:
        """Directories and projects under one root, for the "Open…" browser.

        Opening a project has no picker to route through — a browser cannot
        hand back a path, only bytes — so this is the one place the GUI reads
        the filesystem for its own sake, and it stays deliberately small: a
        read-only listing confined to the **home directory and the process's
        current working directory** (WP-1205 decision, not the whole machine).
        ``path`` defaults to the home directory; it is resolved — symlinks
        included — before it is checked, so ``..`` and a symlink pointing
        outside a root are refused exactly alike, and a client-typed path is
        never sanitised, only rejected: the gate is containment, not a
        blocklist.  Hidden entries (``.git``, ``.cache``, …) are left off the
        listing, since browsing them serves nobody looking for a project.
        """
        roots = self._fs_roots()
        target = Path(path).expanduser().resolve() if path else roots[0]
        self._need_browsable(target, "path")
        if not target.exists():
            raise GuiError(f"{target} does not exist", code="NOT_FOUND",
                           status=404, where=["path"])
        if not target.is_dir():
            raise GuiError(f"{target} is not a directory", where=["path"])
        try:
            children = sorted(target.iterdir(), key=lambda p: p.name.lower())
        except OSError as exc:
            raise GuiError(f"could not list {target}: {exc}",
                           where=["path"]) from None
        entries = []
        for child in children:
            if child.name.startswith("."):
                continue
            try:
                if not child.is_dir():
                    continue
            except OSError:
                continue
            entries.append({"name": child.name, "path": str(child),
                            "is_project": (child / "project.json").is_file()})
        parent = target.parent
        has_parent = parent != target and any(
            parent.is_relative_to(r) for r in roots)
        return {"path": str(target),
                "parent": str(parent) if has_parent else None,
                "roots": [str(r) for r in roots], "entries": entries}

    def _fs_roots(self) -> list[Path]:
        """The two browsable roots, home first — a set, since a GUI launched
        from inside the home tree (the common case) has only one.

        "Inside the home tree" means *under* home, not only *at* it — a GUI
        launched from a project directory (the ordinary case) has a cwd that
        is a strict descendant of home, so containment is what collapses the
        pair, not equality alone.
        """
        home = Path.home().resolve()
        cwd = Path.cwd().resolve()
        return [home] if cwd == home or cwd.is_relative_to(home) else [home, cwd]

    def _need_browsable(self, folder: Path, where: str) -> None:
        """Refuse a resolved folder outside the two roots, naming where it may be."""
        roots = self._fs_roots()
        if any(folder.is_relative_to(r) for r in roots):
            return
        places = [f"{r} ({what})" for r, what in zip(
            roots, ("your home folder", "the folder rietx gui was started in"), strict=False)]
        raise GuiError(f"{folder} is outside the folders this window can use. "
                       f"Choose {' or '.join(places)}, or a folder inside "
                       f"{'it' if len(places) == 1 else 'one of them'}", where=[where])

    def _save_in(self, project: Path) -> Path:
        """The folder a copy or an export of ``project`` starts in: the one that
        holds it, or home where the window may not write there."""
        roots = self._fs_roots()
        beside = project.parent
        return beside if any(beside.is_relative_to(r) for r in roots) else roots[0]

    # ------------------------------------------------------------------
    # parameters
    # ------------------------------------------------------------------
    def params(self) -> dict:
        """The whole parameter table as rows, held ones included.

        ``refinable`` and ``held_because`` are :class:`ParameterRow` *properties*
        rather than fields, so ``model_dump`` drops them — and they are the whole
        point of the surface (WP-1004), so they are added here by asking the row
        rather than by a second copy of the rule.

        While a run is in flight the values are read off models a stage is
        writing to, so a row may straddle two iterations; ``live`` says so.  That
        is deliberate — the authoritative live signal is the event stream, and
        the consistent alternative is the head node, which is a completed stage.
        """
        p = self._need_project()
        rows = []
        for row in p.parameters():  # answered for the document's mode
            item = row.model_dump(mode="json")
            # the wire's ``vary`` is the checkbox the client draws: whether the
            # row is free now.  The refine setting itself (WP-2341) reads off
            # ``held`` for a fixed row, and the tick writes it (``params_patch``)
            item["vary"] = item.pop("free")
            item["refinable"] = row.refinable
            item["held_because"] = row.held_because
            rows.append(item)
        return {"parameters": rows,
                # a row the method holds keeps its tick and refines nothing
                "n_free": sum(1 for r in rows if r["vary"] and not r["mode_fixed"]),
                # the functions a typed formula may call, for its name list
                "functions": [f for f in FUNCTIONS if f not in REFLECTION_FUNCTIONS],
                "mode": p.doc.mode,
                "head": p.refinement._head_id,
                "live": self._state != "idle"}

    def params_patch(self, body: dict) -> dict:
        """``set_values`` then ``set_vary``, each committing its own node.

        Values first, then vary flags: the pair reads as "put it here, then let
        it move", which is the order that leaves a freed parameter's node last in
        the log — where a following run continues from.  ``vary`` is applied in
        the order the JSON object gave, since overlapping globs are ordinary
        (``phases.*`` then a single path back off).

        Three more arms (WP-2126), so the Parameters panel's Apply stays one
        round trip.  ``limits`` and ``restraints`` go first, as one
        ``edit_model`` node (:func:`_limit_and_restraint_edit`): no verb sets a
        limit or adds a value restraint, and a limit can admit a value the old
        one refused.  ``hold`` maps a glob to ``True`` (``Refinement.hold``) or
        ``False`` (``unhold``); unholds run before the vary flags and holds
        after them, so "release and free" and "untick and hold" both land.

        ``positions`` (WP-2248) maps an atom path to a typed ``[x, y, z]``,
        projected onto the site's ``…dof.k`` displacements as
        :meth:`structure_position` does, and set after the values as one
        ``set_values`` node for every atom that moves.  It is an arm rather
        than a second request so that a position the site cannot reach is
        refused with the rest of the Apply, never after it landed.

        **One PATCH is all or nothing.**  Each arm commits its own node, and
        a later arm can refuse after an earlier one committed (a held literal
        in ``vary``, a value outside the limits it arrived without), so the
        arms are first run on a history-free copy (:func:`rehearse`).  A
        refusal there names its arm's path and leaves the model, the head and
        the history as they were.

        ``variables`` and ``ties`` (WP-2378 row 94) are the value popover's
        ``=``.  ``variables`` maps a name to ``{value}`` (``add_variable``,
        run first, so every later arm can name it) or ``null``
        (``remove_variable``, run last, after the ties that read it are
        released).  ``ties`` maps a path to a typed formula
        (:mod:`rietx.gui.formula`: a value, a linear tie or a formula tie,
        set after the values) or ``null`` (``untie``, run before the values,
        so a released value can be typed in the same Apply).
        ``changed.ties`` gives each formula's reading, its ``call`` included.
        A declaration may carry ``min`` and ``max``; one for a name already
        declared changes that variable's limits (:func:`_redeclare_variable`).
        ``equal`` is the popover's Make equal: a list of groups, each a source
        path and the paths that follow it (``tie_equal``, after the ties).

        ``atoms`` (WP-2388) maps an atom path to the ``{label?, species?}``
        typed in its row, and is one ``edit_model`` node, last
        (:func:`_named_structure`).

        ``warnings`` lists what the verbs warned on the real run
        (:func:`_warned`), such as a ``vary`` or ``hold`` glob that matched no
        parameter (WP-2303).  A request that landed can still have done
        nothing a person meant, and the console is where the client says so.
        """
        self._require_idle()
        p = self._need_project()
        arms = self._param_arms(body)
        rehearse(p.refinement, lambda ref: _apply_param_arms(ref, *arms))
        changed, said = _warned(lambda: _apply_param_arms(p.refinement, *arms))
        return {"changed": changed, "warnings": said, **self.params()}

    @staticmethod
    def _param_arms(body: dict) -> tuple[dict, ...]:
        """``PATCH /api/params``'s nine arms, each checked to be a map."""
        names = ("values", "vary", "hold", "limits", "restraints", "positions",
                 "variables", "ties", "atoms")
        arms = tuple(body.get(name) or {} for name in names)
        equal = body.get("equal") or []
        if not isinstance(equal, list) or not all(
                isinstance(g, list) and len(g) >= 2 and all(isinstance(p, str) for p in g)
                for g in equal):
            raise GuiError("'equal' lists groups of dot-paths, each source first "
                           "and at least one value to follow it")
        if not all(isinstance(arm, dict) for arm in arms):
            raise GuiError("'values' maps dot-path → number, 'vary' and 'hold' "
                           "map dot-path glob → bool, 'limits' maps dot-path → "
                           "[lower, upper], 'restraints' maps dot-path → "
                           "{target, sigma} or null, 'positions' maps an "
                           "atom path → [x, y, z], 'variables' maps a name → "
                           "{value, min?, max?} or null, 'ties' maps dot-path "
                           "→ a formula or null and 'atoms' maps an atom path "
                           "→ {label?, species?}")
        return (*arms, equal)

    def params_atoms(self, body: dict) -> dict:
        """Whether Apply would take these labels and species (WP-2388).

        ``{atoms: {path: {label?, species?}}}``, the PATCH's own arm run on a
        history-free copy (:func:`rehearse`), so the panel refuses a name at
        Enter with the reason.  Nothing is committed.
        """
        self._require_idle()
        p = self._need_project()
        arms = self._param_arms({"atoms": _need(body, "atoms")})
        rehearse(p.refinement, lambda ref: _apply_param_arms(ref, *arms))
        return {}

    def params_formula(self, body: dict) -> dict:
        """What a typed formula would do, without doing it (WP-2378 row 94).

        ``{path, formula, variables?}``: the formula is read and applied on a
        history-free copy (:func:`rehearse`'s), after the pending
        ``variables`` declarations, so the popover can refuse at Enter in the
        verb's own words and show the value the formula gives.  Answers the
        reading (``kind``, ``call``) and ``value``, the path's value after it.
        Nothing is committed.
        """
        self._require_idle(writes=False)
        p = self._need_project()
        path = body.get("path")
        text = body.get("formula")
        variables = body.get("variables") or {}
        if not isinstance(path, str) or not isinstance(text, str) \
                or not isinstance(variables, dict):
            raise GuiError("send {path, formula, variables?}")
        import warnings

        # the copy ``rehearse`` runs on, kept here to read the value after
        trial = p.refinement._trial(record=False)
        with _WARNINGS_STATE, warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _declare_variables(trial, variables)
            if path in trial._ties:
                # a formula typed over a user tie replaces it, as Apply does
                trial.untie(path)
            reading = _formula_tie(trial, path, text)
        row = next((r for r in trial.parameters() if r.path == path), None)
        return {**reading.as_json(),
                "value": None if row is None else row.value}

    # ------------------------------------------------------------------
    # plan
    # ------------------------------------------------------------------
    def plan(self) -> dict:
        """The plan the next run will use, expanded into stages.

        A project stores the *expanded* plan, so which preset button was pressed
        is not recoverable from it — ``preset`` is therefore derived by comparing
        the stored stages against every registered preset, and is ``null`` for an
        edited plan.  ``selected`` distinguishes "this project chose a plan" from
        "nothing chose, and ``fit`` would default".
        """
        p = self._need_project()
        # the stored spec as it stands, not converted to a runnable plan and
        # back: an old project may hold a stage budget of 0 that a run refuses
        # but that the editor must still show, so it can be corrected (WP-1947)
        effective = (p.doc.plan if p.doc.plan is not None
                     else PlanSpec.from_plan(self._effective_plan()))
        return {"plan": effective.model_dump(mode="json"),
                "selected": p.doc.plan is not None,
                "preset": effective.preset_name(*self._method_now(p)),
                # the mode a preset's name is resolved under, so an all-Pawley
                # project's is "pawley" whatever the document says (WP-2393)
                "mode": self._method_now(p)[0],
                # and the geometry, the resolver's third argument
                "geometry": self._method_now(p)[1]}

    def plan_put(self, body: dict) -> dict:
        """Select a preset (``{"preset": name}``) or an explicit plan spec.

        ``warnings`` says what a saved plan lost as it was read onto labels.
        """
        said: list[str] = []
        self._require_idle()
        p = self._need_project()
        if len(body) > 1:
            raise GuiError(f"send one of 'preset', 'saved' and 'plan', not {sorted(body)}",
                           where=sorted(body))
        if "preset" in body:
            # stored expanded, and expanded *through the mode*: a project's plan
            # is what will run verbatim (``Project.fit`` passes it as-is), so
            # picking "mccusker_default" in Le Bail mode has to store
            # profile_only's stages — the same mapping ``fit`` would apply, made
            # visible in the editor instead of happening at run time
            spec = PlanSpec.from_plan(
                resolve_plan(_as_plan_argument(body["preset"]),
                             *self._method_now(p)[:2]))
        elif "saved" in body:
            # a plan saved under a name (WP-2378 row 104): copied in as it was
            # saved, as a preset's stages are, and linked to nothing after
            try:
                entry = named_plans.find(self.state_dir, str(body["saved"]))
            except named_plans.NamedPlansRefused as exc:
                raise GuiError(str(exc), code="SAVED_PLANS_REFUSED",
                               where=["saved"]) from None
            except KeyError as exc:
                raise GuiError(exc.args[0], code="NOT_FOUND", status=404,
                               where=["saved"]) from None
            spec = entry.plan
            if entry.counts_atoms:
                spec, said = self._plan_on_labels(entry)
            _refuse_short_budget(spec)
        elif "plan" in body:
            spec = _validate(PlanSpec, body["plan"], "plan")
            if why := _atom_paths.refusal(
                    [g for s in spec.stages for g in (*s.turn_on, *s.turn_off)],
                    p.refinement.structure.phases, past_end=False):
                raise GuiError(why, where=["plan.stages"])
            _refuse_short_budget(spec)
        else:
            raise GuiError("send {'preset': name}, {'saved': name} or {'plan': {...}}")
        if not spec.stages:
            raise GuiError("a plan needs at least one stage", where=["plan.stages"])
        p.doc.plan = spec
        p.save()
        return {**self.plan(), "warnings": said}

    def _plan_on_labels(self, entry) -> tuple[PlanSpec, list[str]]:
        """A saved plan that counts atoms, read against the open project's list
        as a build before labels read it (WP-2140), and what that left out."""
        phases = self._need_project().refinement.structure.phases
        lost: list[str] = []
        stages = AtomNumbering([ph.atoms for ph in phases]).stages(
            entry.plan.stages, places=True, lost=lost)
        spec = entry.plan.model_copy(update={"stages": stages})
        return spec, [] if not lost else [
            f"the plan saved as {entry.name!r} was made when a path counted atoms by "
            f"their place, and {', '.join(dict.fromkeys(lost))} reached none of this "
            "model's. It is left out here. The saved plan keeps it."]

    def plans(self) -> dict:
        """The preset registry, quoted through ``capabilities()``.

        Not read off ``PLAN_INFO`` directly: the capabilities arm is already the
        one answer to "what plans does this build have", and a menu that could
        disagree with it would be a second answer.

        Listed in the Plan menu's order, each row with its ``group`` and why
        the open project cannot use it, ``unavailable`` (WP-2378;
        :mod:`rietx.gui.plan_menu`).  Read on every call, so a series staged
        since the last read counts.
        """
        from .plan_menu import menu_plans

        rows = [item.model_dump(mode="json") for item in _capabilities().plans]
        p = self.project
        if p is None:
            return {"plans": menu_plans(rows)}
        return {"plans": menu_plans(
            rows, instrument=p.refinement.instrument, structure=p.refinement.structure,
            n_series=len(self._series.members))}

    # ------------------------------------------------------------------
    # named plans (WP-2378 row 104; the maintainer's ruling of 2026-12-17)
    # ------------------------------------------------------------------
    def saved_plans(self) -> dict:
        """The plans saved under a name, in the state directory beside the
        settings, so every project on the machine sees them.

        A file this build cannot read lists none and says why in ``refused``,
        rather than failing the Plan tab's load.  Not behind the 409: the
        file is the person's, as ``settings.json`` is.
        """
        try:
            doc = named_plans.read(self.state_dir)
        except named_plans.NamedPlansRefused as exc:
            return {"plans": [], "refused": str(exc)}
        return {"plans": [e.model_dump(mode="json") for e in doc.plans],
                "refused": None}

    def saved_plan_save(self, body: dict) -> dict:
        """Save ``{name, plan}`` under the name.  A name already saved, or a
        preset's, is refused unless ``replace`` is true (a preset's never is).

        Saving writes nothing into the project: loading it is
        ``PUT /api/plan {"saved": name}``.
        """
        unknown = set(body) - {"name", "plan", "replace"}
        if unknown:
            raise GuiError(f"unknown key(s): {sorted(unknown)}; a saved plan is "
                           "{name, plan, replace}", where=sorted(unknown))
        try:
            name = named_plans.check_name(body.get("name"))
        except ValueError as exc:
            raise GuiError(str(exc), where=["name"]) from None
        presets = {s for item in _capabilities().plans
                   for s in (item.name.casefold(), item.title.casefold())}
        if name.casefold() in presets:
            raise GuiError(f"{name!r} is the name of a rietx preset; choose another",
                           code="NAME_TAKEN", status=409, where=["name"])
        spec = _validate(PlanSpec, body.get("plan"), "plan")
        if not spec.stages:
            raise GuiError("a plan needs at least one stage", where=["plan.stages"])
        _refuse_short_budget(spec)
        try:
            named_plans.save(self.state_dir, name, spec,
                             replace=bool(body.get("replace")))
        except named_plans.NamedPlansRefused as exc:
            raise GuiError(str(exc), code="SAVED_PLANS_REFUSED") from None
        except FileExistsError as exc:
            raise GuiError(f"{exc.args[0]}; choose another name",
                           code="NAME_TAKEN", status=409, where=["name"]) from None
        except OSError as exc:
            raise GuiError(f"could not save the plan in {self.state_dir}: {exc}",
                           code="SAVED_PLANS_ERROR") from None
        return self.saved_plans()

    def saved_plan_delete(self, body: dict) -> dict:
        """Delete ``{name}`` from the saved plans.  A project that loaded it
        keeps its copy."""
        name = str(_need(body, "name"))
        try:
            named_plans.delete(self.state_dir, name)
        except named_plans.NamedPlansRefused as exc:
            raise GuiError(str(exc), code="SAVED_PLANS_REFUSED") from None
        except KeyError as exc:
            raise GuiError(exc.args[0], code="NOT_FOUND", status=404,
                           where=["name"]) from None
        except OSError as exc:
            raise GuiError(f"could not change the saved plans in {self.state_dir}: "
                           f"{exc}", code="SAVED_PLANS_ERROR") from None
        return self.saved_plans()

    def plan_resolve(self) -> dict:
        """The plan's stages resolved against the live parameter table (WP-1208).

        ``GET /api/plan`` says what the stages *are*; this says what they will
        **do** — which paths each stage's globs reach, which of those it frees
        that were not free already, which it cannot free and why, and the
        running free count a cumulative plan leaves behind.  A crystallographer
        who has only refined one step at a time reads a plan as a list of
        names; this is the arm that turns it into a list of parameters.

        **The simulation is the real verb, run on the table a fit builds.**
        ``_prepare_table(restore=False)`` is what ``Refinement.fit`` starts
        every plan from, and it holds **everything** first — so a plan does not
        continue from the vary flags a person ticked by hand, it replaces them
        (measured: ``set_vary("phases.*.atoms.*.biso")`` then
        ``fit(plan="profile_only")`` refines no ``biso``).  That is the fact
        this panel exists to make visible, and it is why the table is built
        here rather than taken from ``_working_table``, which is
        ``run_stage``'s starting point and not ``fit``'s.  The paths it strands
        are ``set_aside``.  The table is fresh, so ``set_vary`` on it moves
        nothing a run would see; and calling the real ``set_vary`` — rather
        than a matcher written here — is what keeps the answer honest about the
        rules that live in it (a tied or locked entry never matches however
        broad the glob, and a wavelength does not match while this pattern's
        cell is free).  The one rule that lives in ``_run_stage`` instead is
        the intensity mode's force-fix, so that is applied here the same way it
        is applied there, through :func:`~rietx.refine.mode_fixed_column` —
        which asks what each column moves, so a tie cannot carry a structural
        parameter past it in either place (WP-1342).

        **Every matched path lands in exactly one of three buckets**, decided
        in this order: ``held`` (the stage's globs reach it and the stage will
        not free it), ``already`` (free coming in — which under
        ``restore=False`` can only mean an *earlier stage of this plan* freed
        it, never the caller, whose flags land in ``set_aside``), ``frees``
        (new this stage).  A path can be both mode-fixed and already free, so
        the order matters and ``held`` wins: what the stage will do with it is
        drop it.

        **The reason is never written here.**  ``held_because`` is
        :class:`~rietx.schemas.params.ParameterRow`'s property, and the row for
        the *dynamic* refusal is made by setting the flag that causes it rather
        than by spelling its sentence a second time: when ``set_vary`` declines
        a row that has no static reason to be held, the remaining reason is the
        free-cell one, which is the fourth and last thing ``refinable``
        promises to cover.

        ``rwp`` per stage is read off the **history nodes**, not off a
        ``fit(stage_reports=True)`` trajectory.  The two numbers are the same
        number — a rung and a stage node are both built from the model the
        stage compiled and the θ it landed on, measured bit-identical on the
        synthetic LaB6 fixture — and the node is already on disk, where the
        trajectory costs 7.7× the fit to rebuild (0.076 s → 0.582 s, five
        stages, 4200 channels; WP-1208's handover has the matrix).  A node is
        matched to a ladder rung by **position and identity**: the last run of
        ``stage`` nodes on the head's lineage, aligned from its start, each
        required to carry this stage's name *and* its ``turn_on`` and ``turn_off``.  Anything
        else — a plan edited since the run, a single stage run from a state no
        plan describes, a checkout — leaves ``rwp`` null rather than printing
        the wrong stage's number.  Between the head and that run,
        ``_RWP_TRANSPARENT`` nodes are stepped over, because ticking a
        parameter while reading this panel is the ordinary thing to do and it
        does not change what the stages behind it reached.

        Not behind the 409: this is a read, and it is exposed to a run in
        flight exactly as ``params`` is, for the reason that method's docstring
        gives.  ``live`` says so.
        """
        p = self._need_project()
        plan = self._effective_plan()
        mode = p.doc.mode
        rows = {row.path: row for row in p.parameters()}
        table = p.refinement._prepare_table(restore=False)
        # an "auto" closing window is settled from this table, as a fit settles
        # it from its own (#1854)
        plan = plan._settled_for(table.would_free(plan._stage_globs()))

        stages: list[dict] = []
        for stage in plan.stages:
            globs = list(stage.turn_on)
            matched = [path for path in rows
                       if any(fnmatchcase(path, glob) for glob in globs)]
            before = set(table.free_paths)
            # exactly what ``_run_stage`` does with a mode-fixed hit, and for
            # its reason: the freed set must describe what is left free.  In
            # one call rather than its per-path loop — a path is a glob that
            # matches itself, and this route is called on every head move,
            # where N calls would be N table rebuilds (a Le Bail phase's every
            # `.atoms.` row is mode-fixed).
            # By what each column *moves*, as ``_run_stage`` does since
            # WP-1342 — a tie can otherwise carry a structural parameter past
            # the name test and this panel would promise a free column the
            # next run drops.  Read after ``set_vary``, while they are columns.
            freed_here = table.set_vary(globs, True)
            reach = table.column_reach() if freed_here else {}
            # per phase: a Pawley phase beside Rietveld ones (WP-2321)
            pmodes = phase_modes(p.refinement.structure, mode)
            dropped = [path for path in freed_here
                       if mode_fixed_column(reach.get(path, [path]), pmodes)]
            if dropped:
                table.set_vary(dropped, False)
            # the stage's fixes, after its frees, as ``_run_stage`` applies
            # them (WP-2208); ``fixes`` names the free paths they took
            pre_fix = set(table.free_paths)
            fixed_here = (set(table.set_vary(list(stage.turn_off), False))
                          if stage.turn_off else set())
            after = set(table.free_paths)
            fixes = [path for path in rows
                     if path in fixed_here and path in pre_fix]

            # a path the stage frees and fixes is the stage's own fix, under
            # ``fixes``, so the three buckets below still partition ``matched``
            matched = [path for path in matched if path not in fixed_here]
            held, already, frees = [], [], []
            for path in matched:
                if path not in after:
                    row = rows[path]
                    if not row.held_because:
                        row = row.model_copy(update={"needs_held_cell": True})
                    held.append({"path": path, "held_because": row.held_because})
                elif path in before:
                    already.append(path)
                else:
                    frees.append(path)
            stages.append({
                "name": stage.name, "turn_on": globs,
                "turn_off": list(stage.turn_off),
                "frees": frees, "already": already, "held": held,
                "fixes": fixes,
                "n_matched": len(matched), "n_free": len(after),
            })

        rwps = self._stage_rwp(p, plan, paths=list(rows))
        for entry, rwp in zip(stages, rwps, strict=False):
            entry["rwp"] = rwp
        # the stage the plan appends (WP-2002, the sixth round's Q1 and Q2):
        # every glob again at tight windows, read-only here, and its Rwp is
        # the answer's, which the last declared rung's is not
        closing = plan.closing_stage(list(rows))
        # a one-stage re-fit of this plan (WP-2224) ran none of its rungs, so
        # its node stands in for them as one row after the stages (WP-2227,
        # the maintainer's ruling 2), matched by the same rule as a rung: the
        # stage the plan collapses to, and its closing stage when it has one
        one_stage = None
        if stages and not any(s.turn_off for s in plan.stages):
            ran = self._stage_rwp(p, _collapse(plan))
            if ran[0] is not None:
                one_stage = {"n_free": stages[-1]["n_free"], "rwp": ran[0]}
                if len(ran) > 1:    # the closing stage's, the answer's
                    rwps[-1] = ran[-1]
        # the rows the closing stage's fix takes back from its frees: a tied,
        # locked or held row its literals name was never free to keep fixed
        closing_entry = None if closing is None else {
            "name": closing.name, "window_area_tol": plan._settled_closing_tol,
            "fixes": [path for path in closing.turn_off
                      if rows[path].refinable
                      and any(fnmatchcase(path, g) for g in closing.turn_on)],
            "rwp": rwps[-1]}
        reached = {path for entry in stages for path in entry["frees"]}
        set_aside = [row.path for row in rows.values()
                     if row.free and row.refinable and row.path not in reached]
        # what a person could free and no stage does (WP-2231, the Plan tab's
        # "Never freed" row): the refinable rows outside every stage's frees.
        # A stage's ``held`` paths are absent from both sides: most are not
        # refinable, and the rest (a column the mode fixes through a tie) a
        # stage matched and could not free, which no plan edit changes. The
        # closing stage frees only what the stages above it named
        held = {row["path"] for entry in stages for row in entry["held"]}
        never_freed = [row.path for row in rows.values()
                       if row.refinable and row.path not in reached
                       and row.path not in held]
        return {"mode": self._method_now(p)[0], "n_parameters": len(rows),
                "n_free_final": stages[-1]["n_free"] if stages else 0,
                "set_aside": set_aside, "never_freed": never_freed,
                "stages": stages,
                "closing": closing_entry, "one_stage": one_stage,
                "head": p.refinement._head_id,
                "live": self._state != "idle"}

    #: Node kinds that may sit between the head and the run of stages behind it
    #: without ending it.  These change *which parameters are free*, not the
    #: model the stages' statistics were measured on — and ticking a parameter
    #: to see what the plan makes of it is the ordinary thing to do while
    #: reading this panel, so a ``set_vary`` must not wipe the Rwp column
    #: (it did, found in a browser).  ``edit_model`` is deliberately not here:
    #: it replaces the model, and a number measured on the old one has stopped
    #: describing anything on screen.
    _RWP_TRANSPARENT = frozenset({"set_vary", "set_value", "set_tie",
                                  "set_variable"})

    @classmethod
    def _stage_rwp(cls, p: Project, plan,
                   paths: list[str] | None = None) -> list[float | None]:
        """One Rwp per stage the plan runs, off the history nodes the run recorded.

        Parallel to ``plan.run_stages()``: the declared stages, then the
        closing stage when the plan has one (WP-2002), whose Rwp is the
        answer's.  The alignment rule is in :meth:`plan_resolve`'s docstring;
        this is it applied.  ``None`` everywhere is the ordinary answer before
        the first run, and the honest one whenever the plan on screen is not
        the plan that ran.
        """
        # the closing stage of a plan that fixes records its fixes as the
        # model's paths (WP-2208), so the plan is read over them too; a
        # caller already holding them passes them in
        if not any(s.turn_off for s in plan.stages):
            paths = None
        elif paths is None:
            paths = [row.path for row in p.parameters()]
        stages = plan.run_stages(paths=paths)
        blank: list[float | None] = [None] * len(stages)
        tree = p.refinement.history
        head = p.refinement._head_id
        if tree is None or head is None or head not in tree:
            return blank
        out = cls._aligned_rwp(tree, head, stages)
        if any(r is not None for r in out) or len(stages) == len(plan.stages):
            return out
        # a run recorded before every plan closed (WP-2002) has the declared
        # stages alone; its numbers still describe the rungs it ran
        return cls._aligned_rwp(tree, head, list(plan.stages)) + [None]

    @classmethod
    def _aligned_rwp(cls, tree, head, stages) -> list[float | None]:
        """The last run of ``len(stages)`` stage nodes, aligned to ``stages``."""
        blank: list[float | None] = [None] * len(stages)
        run: list = []
        for node in reversed(tree.lineage(head)):
            if node.action.kind == "stage":
                run.append(node)
                if len(run) == len(stages):
                    break   # the *last* run: back-to-back runs of one plan
                            # leave 2N contiguous stage nodes, and aligning
                            # from the far end of them would read the first
                            # run's numbers under the second run's ladder
            elif run or node.action.kind not in cls._RWP_TRANSPARENT:
                break   # the run has ended, or something ended it before it
        run.reverse()
        out = list(blank)
        for k, stage in enumerate(stages):
            if k >= len(run):
                break
            node = run[k]
            if (node.action.name != stage.name
                    or not cls._same_globs(tree, run[0], node, stage)):
                break
            stats = node.metrics.statistics
            out[k] = None if stats is None else float(stats.rwp)
        return out

    @staticmethod
    def _same_globs(tree, first, node, stage) -> bool:
        """Whether ``node`` records ``stage``'s frees and fixes.

        A node names a site's coordinate freedoms as the state it acted on
        numbers them, and the plan as the state the run began from does.  So a
        site an earlier stage moved onto a special position is read through
        that renumbering before the two are called different (WP-2418).
        """
        recorded = list(node.action.turn_on), list(node.action.turn_off)
        if recorded == (list(stage.turn_on), list(stage.turn_off)):
            return True
        if not (first.parents and node.parents):
            return False
        began, acted_on = (tree[n.parents[0]].state for n in (first, node))
        moves = numbering_moves(began.structure, acted_on.structure)
        if not moves:
            return False
        fixes, _, frees, _ = carry_constraints(
            moves, holds=stage.turn_off, free_paths=stage.turn_on)
        return recorded == (frees, fixes)

    # ------------------------------------------------------------------
    # the text document (WP-1009)
    # ------------------------------------------------------------------
    def textdoc(self) -> dict:
        """The project as text, with the CAS token for the matching ``PUT``.

        A project just opened answers once its curve is there: the text states
        the esds that come with it, so a rendering from before would be stale
        with no step to say so, and an edit typed on it refused.
        """
        from . import textdoc as td

        self._await_drawing()
        text = td.render(self._need_project())
        return {"text": text, "revision": td.revision(text),
                "format_version": td.FORMAT_VERSION}

    def textdoc_put(self, body: dict) -> dict:
        """Parse, diff against the live project, and apply — or apply nothing.

        ``base_revision`` is compare-and-set: it is the revision the editor was
        showing, and a mismatch means the project moved underneath it (a stage
        committed, a form edited a value). Rejecting is the whole conflict story
        — a three-way merge of a document that is regenerated from state would be
        inventing an authority. ``validate_only`` runs everything except the
        apply, which is what a continuously-validating editor calls.
        """
        from . import peaks as store
        from . import textdoc as td

        self._require_idle()
        project = self._need_project()
        text = body.get("text")
        if not isinstance(text, str):
            raise GuiError("'text' is required and must be a string",
                           where=["text"])
        current = td.render(project)
        base = body.get("base_revision")
        if base and base != td.revision(current):
            raise GuiError(
                "the project changed since this text was rendered "
                f"(revision {td.revision(current)}, you sent {base}); re-read "
                "/api/textdoc and re-apply your edit",
                code="STALE_REVISION", status=409)

        delta, errors = td.changes(td.parse(text), project)
        if errors:
            raise GuiError(
                f"{len(errors)} problem(s) in the document; nothing was applied",
                code="TEXTDOC_INVALID",
                where=sorted({e.where for e in errors if e.where}),
                details=[e.as_dict() for e in errors])
        if body.get("validate_only"):
            return {"valid": True, "applied": [], "delta": delta.as_dict(),
                    "revision": td.revision(current), "would_change":
                    not delta.is_empty(), "warnings": list(delta.notices)}
        touches_peaks = bool(delta.peak_moves or delta.peak_flags)
        editor = self._peak_editor() if touches_peaks else None
        # a peak edit typed here is one step of the peak list's undo stack
        # too, or ⌘Z would take it back together with the edit before it
        before = store.snapshot(project) if touches_peaks else None
        try:
            applied, said = _warned(
                lambda: td.apply(project, delta, peak_editor=editor))
        except ValueError as exc:
            # the verbs' own refusals (a tied path, a bound); ``set_values``
            # validates before writing, so nothing was applied
            raise GuiError(str(exc), code="TEXTDOC_INVALID",
                           details=[_locate(str(exc), text)]) from None
        if touches_peaks:
            self._peak_step(project, before)
        rendered = td.render(project)
        return {"valid": True, "applied": applied, "delta": delta.as_dict(),
                "warnings": said,
                "text": rendered, "revision": td.revision(rendered)}

    # ------------------------------------------------------------------
    # the models
    # ------------------------------------------------------------------
    def structure(self) -> dict:
        """The structure, plus what site symmetry allows each atom to do.

        The ``sites`` arm is why an in-GUI structure editor can be safe: a
        coordinate is edited through its ``…dof.k`` parameters, so a site-symmetry
        violation is *unrepresentable* rather than refused after the fact, and a
        fully fixed special position has an empty ``dof_paths`` — which is what
        an editor renders read-only.  Derived through the same two functions
        ``ParameterTable`` uses (``stabilizer_rotations`` → ``coordinate_basis`` /
        ``adp_basis``), never a second rule.

        Two more arms since WP-1035, and both are free — one ``get_spacegroup``
        call per phase, on facts ``ParameterTable._collect`` already looks up.
        ``symmetry`` is the phase's symbol read out (number, **setting**, crystal
        system, Laue class, centring, and the cell ties and held angles it
        causes); ``causes`` names the symmetry responsible for each held row, so
        the parameter table stops showing effects with anonymous causes.

        The Wyckoff *letter* is still deliberately absent: it needs
        ``wyckoff.site_constraints``, which runs spglib per atom (**measured at
        1.8-8.7 ms an atom**, WP-1035), and this route is refetched on every head
        move — including one a ``set_vary`` made.  It rides on
        ``GET /api/structure/symmetry``, the deliberately-opened route this
        docstring already named as the escape.

        ``methods`` says how each phase is fitted and which of Rietveld and
        Pawley it can be switched to, with the reason where it cannot
        (:func:`rietx.gui.method.choices`, WP-2393).  The history is walked
        only for a phase with no atoms.

        ``features`` says, per phase, which of the corrections its ⋯ menu
        switches are on, and why one cannot be added
        (:func:`rietx.gui.phase_features.choices`, WP-2378).

        ``placeholders`` holds the path of the one atom a phase with a cell and
        no atoms stores, which is no atom of the specimen's.  The Parameters
        panel leaves its rows out, and the first atom added takes its place.
        """
        p = self._need_project()
        structure = p.refinement.structure
        rows = symmetry.site_rows(structure)
        return {"structure": structure.model_dump(mode="json"),
                "placeholders": [_atom_paths.base(i, ph.atoms, 0)
                                 for i, ph in enumerate(structure.phases)
                                 if is_scaffold_phase(ph)],
                "sites": rows,
                "symmetry": symmetry.phase_summary(structure),
                "causes": symmetry.held_causes(structure, rows),
                "methods": method_mod.choices(structure, p.doc.mode, p.history,
                                              p.refinement._head_id),
                "features": phase_features.choices(
                    structure, p.refinement.instrument, p.doc.mode)}

    def structure_symmetry(self, phase: int = 0) -> dict:
        """One phase's symmetry in full, Wyckoff letters included (WP-1035).

        The tier ``GET /api/structure`` refuses to carry.  A letter is a spglib
        search per atom, so this route is *opened deliberately* — a panel fetches
        it when a user asks to see site symmetry, not on every head move — and
        what it buys beyond the free tier is the **oriented site-symmetry
        symbol** (``.3.``, ``4m.m``), which is the one form of "which element is
        responsible" that names an element rather than counting a stabiliser.
        The ``causes`` here are therefore the same sentences ``/api/structure``
        serves, upgraded wherever a letter was found.

        Not idle-gated: it reads the model, like ``/api/structure``.
        """
        structure = self._need_project().refinement.structure
        try:
            letters = symmetry.site_letters(structure, int(phase))
        except IndexError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404,
                           where=["phase"]) from None
        by_path = {row["path"]: row for row in letters if "error" not in row}
        rows = symmetry.site_rows(structure)
        return {"phase": int(phase),
                "symmetry": symmetry.phase_facts(structure.phases[int(phase)],
                                                 int(phase)),
                "letters": letters,
                "causes": symmetry.held_causes(structure, rows, by_path)}

    def symmetry_preview(self, body: dict) -> dict:
        """What changing a phase's space group would do — and nothing else.

        Built out of the existing rules rather than a second copy of them: the
        candidate model's own ``ParameterTable`` supplies the refusals verbatim
        (nearest-allowed values included, because the raises already compute
        them), the entry diff supplies the tie/lock story, and ``site_rows``
        supplies the per-atom DOF story in the shape the editor already renders.

        Read-only, but **idle-gated anyway**: what it previews is a mutation, and
        an answer computed against a model a running stage is about to move is an
        answer about nothing.
        """
        self._require_idle(writes=False)
        return self._preview(body)

    def symmetry_patch(self, body: dict) -> dict:
        """Change one phase's space group, gated on :meth:`symmetry_preview`.

        The gate is the whole verb.  ``PATCH /api/structure`` accepted a changed
        symbol before WP-1035 and committed an ``edit_model`` node from a
        snapshot that never builds a ``ParameterTable`` — so an incompatible
        change *succeeded*, recorded a node, and then surfaced as a 500 on the
        panel's next ``GET /api/params``, with the head standing at a state whose
        table cannot build and a history checkout the only way out.  Nothing
        about that was specific to the space group, so the gate went one level
        down into :meth:`_edit`; this verb adds the *complete* refusal list,
        because a table stops at the first bad item and a user fixing four atoms
        one 500 at a time is not being told what is wrong.
        """
        self._require_idle()
        answer = self._preview(body)
        phase = answer["phase"]
        if answer["blocked"]:
            first = (answer["refusals"] or [
                {"message": n["message"]} for n in answer["notes"]
                if n["kind"] == "orbit_collision"])[0]["message"]
            raise GuiError(
                f"{body.get('space_group')!r} is not compatible with this model: "
                f"{first}",
                code="SYMMETRY_REFUSED", where=["space_group"],
                details=[answer])
        if not answer["changed"]:
            return {"node_id": None, "changed": False, "preview": answer,
                    **self.structure()}
        candidate = symmetry.with_symbol(
            self._need_project().refinement.structure, phase,
            str(_need(body, "space_group")))
        node, said = self._edit(structure=candidate,
                                label=f"phase {phase}: space group "
                                      f"{answer['to'].get('xhm', '?')}")
        return {"node_id": node, "changed": True, "preview": answer,
                "warnings": said, **self.structure()}

    def _preview(self, body: dict) -> dict:
        p = self._need_project()
        phase = int(body.get("phase", 0) or 0)
        symbol = str(_need(body, "space_group"))
        try:
            free = [row.path for row in p.parameters() if row.free]
        except ValueError:
            free = []           # the head cannot build a table; that is a state
            # this verb exists to escape, not one it may refuse to answer in
        try:
            return symmetry.preview(p.refinement.structure, p.refinement.instrument,
                                    phase, symbol, free_paths=free)
        except IndexError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404,
                           where=["phase"]) from None
        except (ValueError, RuntimeError) as exc:
            # the same mapping ``index_adopt`` uses for an unresolvable symbol
            raise GuiError(str(exc), where=["space_group"]) from None

    def structure3d(self, phase: int = 0, *, probability: float = 0.5,
                    bond_tolerance: float | None = None, disorder: str = "all",
                    centres: list[str] | None = None,
                    ligands: list[str] | None = None,
                    body: dict | None = None) -> dict:
        """The current model as drawable geometry (WP-1015).

        ``body`` is that of ``POST /api/structure3d``: the same ``values`` map
        ``POST /api/preview`` takes, so the Structure graph draws a person's
        unapplied slider values as the Pattern graph does (WP-2218). Writing
        nothing, and idle-only like that preview, since it reads the compiled
        table the preview keeps.

        A route beside ``/api/structure`` rather than an arm of it, on WP-1008's
        test for a new one: it returns what the model does **not** already say —
        the symmetry orbit with each image's rotated displacement tensor, bonds
        over the 27 nearest lattice translations, and the cell frame — none of
        which a client could reshape out of a ``Structure`` dump without owning a
        space-group table.  Computed on demand, so it is also where a per-atom
        symmetry search may live that ``/api/structure`` refused (that route
        refetches on every head move; this one is opened deliberately).

        Without a ``body`` it is not idle-gated: it reads the model, like
        ``/api/structure``, and a fit in flight does not move the values the
        working state holds. With one it is, as said above.
        """
        from . import structure3d as geometry

        if disorder not in geometry.DISORDER_VIEWS:
            raise GuiError(f"disorder must be one of {', '.join(geometry.DISORDER_VIEWS)}, "
                           f"not {disorder!r}", where=["disorder"])
        for what, values in (("centres", centres), ("ligands", ligands)):
            try:
                if values is not None:
                    geometry.element_list(values, what)
            except ValueError as exc:
                raise GuiError(str(exc), where=[what]) from None
        if body is not None:
            from . import preview

            self._require_idle(writes=False)
            structure = preview.structure_at(self._need_project(), body)
        else:
            structure = self._need_project().refinement.structure
        try:
            built = geometry.build(
                structure, int(phase), probability=float(probability),
                bond_tolerance=(geometry.BOND_TOLERANCE if bond_tolerance is None
                                else float(bond_tolerance)), disorder=disorder,
                centres=centres, ligands=ligands)
        except IndexError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404,
                           where=["phase"]) from None
        except ValueError as exc:
            raise GuiError(str(exc), where=["probability"]) from None
        # the planar rings ride with the drawing they were found on, for the
        # drawer's "fill planar rings" (WP-1548); a ring is the server's to find
        # as a polyhedron is, and the walk is bounded (rings.MAX_RING_DEGREE)
        from ..viz.figure3d import rings

        built["rings"] = rings.ring_fills(built)
        return built

    def instrument(self) -> dict:
        """The instrument, and ``features``: the surface roughness that is on
        and why none can be (:func:`rietx.gui.instrument_features.choices`)."""
        p = self._need_project()
        ref = p.refinement
        return {"instrument": ref.instrument.model_dump(mode="json"),
                "features": instrument_features.choices(
                    ref.instrument, ref.structure, p.doc.mode)}

    def structure_patch(self, body: dict) -> dict:
        """Replace the structure, recording an ``edit_model`` node.

        A whole model, validated, not a field patch: adding a phase or an
        anisotropic ADP block changes what the parameter table *contains*, and a
        partial merge would have to reimplement pydantic's validation to know
        whether the result is a legal structure.

        The typed-cell form (WP-1206) reaches this route too, because
        :func:`_as_structure` is the one boundary every model crosses — and it
        carries the same consequence here as at creation: a scaffold's only atom
        is a dummy, so in ``rietveld`` mode the result is a Rietveld fit over a
        dummy carbon.  It is refused with ``project_new``'s own sentence rather
        than by flipping the mode: ``index_adopt`` flips it because there the
        caller chose a *candidate*, while a caller replacing the whole model has
        said nothing about the mode.  In lebail/pawley the swap is ordinary and
        goes through, and where every phase is marked Pawley the new ones are
        marked too.

        A model that marks a phase ``"pawley"`` is refused in a Le Bail project,
        whose parameters no route could then list (WP-2393).
        """
        self._require_idle()  # before validating: a state refusal outranks a
        # body complaint, or a user retyping a structure never learns that the
        # real problem is the fit still running
        p = self._need_project()
        was, had = self._method_now(p), p._settings_in_force()
        typed = _is_typed_cell(body.get("structure"))
        if typed and was[0] == "rietveld":
            raise GuiError(
                "a typed cell carries no atoms, so it cannot replace the "
                "structure of a project in rietveld mode; set the mode to "
                "'lebail' or 'pawley' first (POST /api/project)",
                where=["mode"])
        # the body's restraints name the working structure's atoms, so they
        # are checked in ``Refinement.edit``, after the carry, and a removed
        # restrained atom's
        # restraint is dropped as the python verb drops it (WP-2140)
        files = ModelFiles()
        structure = _as_structure(_need(body, "structure"), self.uploads,
                                  context=EDIT_CANDIDATE, files=files)
        if typed and p.doc.mode == "rietveld":
            structure = method_mod.marked(structure, "pawley")
        refused = (None if p.doc.mode == "rietveld"
                   else method_mod.conflict(structure, p.doc.mode))
        if refused:
            raise GuiError(refused, where=["mode"])
        # before the step, which records the plan: going back to it keeps the q
        # of a first modulation (WP-2420)
        stood = p.doc.plan, dict(p.doc.ui)
        now = (method_mod.plan_mode(structure, p.doc.mode), was[1],
               has_modulation(structure))
        followed = method_mod.follow_plan(
            p.doc, was[0], now[0], geometry_was=was[1], geometry=was[1],
            modulated_was=was[2], modulated=now[2])
        try:
            node, said = self._edit(structure=structure,
                                    label=body.get("label") or "structure edited",
                                    read=files.read)
        except Exception:
            p.doc.plan, p.doc.ui = stood
            raise
        if followed:
            p.save()
        return {"node_id": node, "warnings": said, "calls": self._followed(p, had),
                **self.structure()}

    def structure_method(self, body: dict) -> dict:
        """Fit one phase by Rietveld or by Pawley (WP-2393).

        ``{"phase": i, "method": "rietveld"|"pawley"}``.  The switch writes
        ``Phase.intensities`` as one ``edit_model`` node, so a checkout takes it
        back.  To Pawley, the atoms stay in place, held.  To Rietveld, the cell,
        widths and background stay where the Pawley fit left them, and two
        things come back from the history:

        * the ticks a staged Pawley run took off, from the last step where the
          phase was fitted from its structure, as a ``set_vary`` node when any
          is missing.  They return to the plan's free set, as the Rietveld fit
          left them, and no row's refine setting changes (WP-2341);
        * the structure an Adopt replaced, when this phase is a cell with no
          atoms: every phase of the last step whose phases all have atoms, with
          their own cells.  Phases added since follow them.  The instrument and
          background stay.

        A project whose stored mode is ``"pawley"`` is converted first, by a
        node that marks every phase, so one undo lands on all phases Pawley.
        Every verb runs on a history-free copy before any is committed
        (:func:`rehearse`).

        The answer names what came back: ``restored_from`` is the step the
        atoms were taken from, ``ticks`` the paths ticked again and ``plan`` the
        preset the stored plan now is (``None`` when it did not change).
        ``calls`` are the public calls for those two, which the Console prints
        after the edit's own.
        """
        self._require_idle()
        p = self._need_project()
        ref = p.refinement
        wanted = _need(body, "method")
        if wanted not in method_mod.METHODS:
            raise GuiError(f"unknown method {wanted!r}; expected one of "
                           f"{', '.join(method_mod.METHODS)}", where=["method"])
        i = _phase_number(body, ref.structure)
        head = ref._head_id
        row = method_mod.choices(ref.structure, p.doc.mode, p.history, head)[i]
        choice = row["choices"][wanted]
        name = ref.structure.phases[i].name
        call = f"session.set_phase_method({i}, {wanted!r})"
        if not choice["available"]:
            raise GuiError(choice["reason"], status=409, where=["phase"],
                           code=("NO_ATOMS" if choice["reason"] == method_mod.NO_ATOMS
                                 else "METHOD_UNAVAILABLE"))
        source = choice.get("restores_from")
        if row["method"] == wanted and source is None:
            return {"node_id": None, "changed": False, "restored_from": None,
                    "ticks": [], "plan": None, "warnings": [], "api_call": call,
                    "calls": [],
                    **self.structure()}

        convert = method_mod.unconverted(ref.structure, p.doc.mode)
        base = (method_mod.marked(ref.structure, "pawley") if convert
                else ref.structure)
        if source is not None:
            old = p.history[source].state.structure
            target = method_mod.restored(old, ref.structure)
            label = f"Rietveld, with the structure of {source}"
            back = range(len(old.phases))
        else:
            target = method_mod.marked(base, wanted, only=i)
            label = f"{name}: {'Pawley' if wanted == 'pawley' else 'Rietveld'}"
            back = [i]
        ticked = (method_mod.ticks(ref, head, target, back, whole=source is not None)
                  if wanted == "rietveld" else [])

        def apply(r) -> list[str]:
            if convert:
                _edit_on(r, structure=base, label=_CONVERTED)
            _edit_on(r, structure=target, label=label)
            rows = {row.path: row for row in r.parameters(mode="rietveld")}
            lost = [path for path in ticked if path in rows
                    and rows[path].refinable and not rows[path].held
                    and not rows[path].free]
            try:
                # the plan's free state, which the Pawley run changed; the
                # rows' refine settings are the caller's and stay (WP-2341)
                return r._free_again(lost) if lost else []
            except ValueError as exc:  # pragma: no cover - rows filtered above
                raise GuiError(str(exc), where=lost) from None

        was, n = self._method_now(p), len(p.history)
        had = p._settings_in_force()
        rehearse(ref, apply)
        ticks, said = _warned(lambda: apply(ref))
        if convert:
            self._mode_into_model(p, n)
        moved = p.doc.mode != "rietveld"
        p.doc.mode = "rietveld"
        plan = self._plan_follows(p, was)
        if moved and plan is None:
            p.save()
        return {"node_id": ref._head_id, "changed": True, "restored_from": source,
                "ticks": ticks, "plan": plan, "warnings": said, "api_call": call,
                # the ticks go back into the plan's free set, which no public verb
                # writes: this ticks the same rows and marks them to refine too
                "calls": [*([f"ref.set_vary({json.dumps(ticks)}, True)"] if ticks else []),
                          *self._followed(p, had)],
                **self.structure()}

    @staticmethod
    def _mode_into_model(p: Project, n: int) -> None:
        """Say on step ``n``, which marked every phase Pawley, that it did so in
        place of the mode, so a move back over it brings the mode back
        (:meth:`_settings_follow`)."""
        p.history.annotate(p.history.order[n], notes={
            PROPOSED_SETTINGS_NOTE: json.dumps({"mode": [p.doc.mode, "rietveld"]})})

    def _method_now(self, p: Project) -> tuple:
        """What a plan's name is read under, as ``PlanSpec.preset_name`` takes it:
        the mode, the geometry (``resolve_plan`` takes these two) and whether a
        phase has a modulation."""
        return (method_mod.plan_mode(p.refinement.structure, p.doc.mode),
                p.refinement.instrument.geometry.kind,
                has_modulation(p.refinement.structure))

    def _plan_follows(self, p: Project, was: tuple) -> str | None:
        """Expand a stored preset again once the project's method (WP-2393)
        or geometry (WP-2369) has changed from ``was``, :meth:`_method_now`'s
        answer before it, or a phase has its first modulation (WP-2420).

        A plan expanded for Pawley never frees a Rietveld phase's scale, and a
        step from before plans were recorded brings none back.  Returns the preset it
        now is, or ``None`` when the plan did not change.
        """
        mode, geometry, modulated = now = self._method_now(p)
        if not method_mod.follow_plan(p.doc, was[0], mode, geometry_was=was[1],
                                      geometry=geometry, modulated_was=was[2],
                                      modulated=modulated):
            return None
        p.save()
        return p.doc.plan.preset_name(*now)

    def _followed(self, p: Project, had: tuple) -> list[str]:
        """The calls that set what a model edit changed of the project's
        settings, ``had`` being ``Project._settings_in_force`` before it.

        ``ref.edit`` changes none of them, so the line that repeats the edit in
        python needs these after it.
        """
        return _calls_setting(p._settings_in_force(), had, self._method_now(p))

    def instrument_patch(self, body: dict) -> dict:
        """Replace the instrument: one ``edit_model`` node, and what it asks
        of the hold and free registers.

        The registers are declarations about a *path*, and ``Refinement.edit``
        keeps them across an edit, so a checkout restores them. A Chebyshev
        ``c3`` held would then hold a new P-spline's ``c3``, and a cut
        ``c5``'s hold would come back on the ``c5`` a later extension adds.
        Whatever sent the instrument, this verb therefore works out the
        registers' part itself (:func:`_register_arms`, WP-2229): it releases
        the holds on the paths the edit removes, redefines or rebuilds (one
        ``set_hold`` node, before the edit). Each path it builds then takes
        its new model's ``vary``: freed where that says so (one ``set_vary``
        node, after it), and fixed where it does not and the free register
        still names the path from its old parameter (one more). Every client
        gets this, and so does a hold no row shows, such as one left on a path
        an earlier cut removed. All the verbs run on a history-free copy first
        (:func:`rehearse`), so a refusal from any leaves the holds, the model
        and the history as they were.

        The answer carries ``released``, ``held``, ``freed`` and ``fixed`` for
        the console, ``renamed`` for a manual background's renumbered points
        (:func:`_register_arms`, WP-2382), and ``ended``: the paths whose old parameter the edit removed
        or redefined, so a client drops its pending edits on them. ``freed``
        and ``fixed`` are what ``set_vary`` returned, never the lists offered
        to it: it can refuse a locked or force-fixed path, and the console
        line, which the Console's script repeats, must name only what changed
        (WP-2212, WP-2229's finding 8). ``release_after`` says the release ran
        after the edit, as it must on an old model with no table, so the
        script repeats the two in that order.

        A stored preset is expanded again where the edit changed the geometry,
        and ``plan`` names it, as a method switch's answer does
        (:meth:`_plan_follows`), with the call that stores it in ``calls``.
        """
        self._require_idle()
        p = self._need_project()
        files = ModelFiles()
        instrument = _as_instrument(_with_file_optics(
            _need(body, "instrument"), lambda: p.data.metadata), self.uploads, files)
        if not files.read and "preset" in body["instrument"]:
            # a preset replaces the whole instrument, so an earlier file's
            # notes are about nothing in it
            files.add(INSTRUMENT_FILE_NOTE, "", [])
        label = body.get("label") or "instrument edited"
        was, had = self._method_now(p), p._settings_in_force()
        arms = _register_arms(p.refinement, instrument)
        #: what the two ``set_vary`` calls changed, on the last run of ``apply``
        changed: dict[str, list[str]] = {"freed": [], "fixed": []}

        def apply(ref) -> str | None:
            if arms is None:  # no table: the edit's own refusal says why
                return _edit_on(ref, instrument=instrument, label=label, read=files.read)
            release, free, fix, _, tableless, hold, _ = arms
            changed["freed"], changed["fixed"] = [], []
            try:
                # a release is a register verb, which builds the table: on an
                # old model with none it waits for the edit (finding 5)
                if release and not tableless:
                    ref.unhold(release)
                node = _edit_on(ref, instrument=instrument, label=label, read=files.read)
                if release and tableless:
                    ref.unhold(release)
                    node = ref._head_id
                if hold:  # a renumbered point keeps its hold (WP-2382)
                    ref.hold(hold)
                    node = ref._head_id
                if free:
                    changed["freed"] = _tick(ref, free, True)
                    node = ref._head_id
                if fix:
                    changed["fixed"] = _tick(ref, fix, False)
                    node = ref._head_id
            except ValueError as exc:  # a register verb's refusal, in its words
                raise GuiError(str(exc), where=release + free + fix + hold) from None
            return node

        if arms and (arms[0] or arms[1] or arms[2] or arms[5]):
            rehearse(p.refinement, apply)
        node, said = _warned(lambda: apply(p.refinement))
        plan = self._plan_follows(p, was)
        release, _, _, ended, tableless, hold, renamed = (
            arms or ([], [], [], [], False, [], {}))
        return {"node_id": node, "released": release, "freed": changed["freed"],
                "fixed": changed["fixed"], "release_after": tableless,
                "held": hold, "renamed": renamed, "plan": plan,
                "calls": self._followed(p, had),
                "ended": ended, "warnings": said, **self.instrument()}

    def instrument_feature(self, body: dict) -> dict:
        """Add to the instrument or take off it what its ⋯ menu offers (WP-2378).

        ``{"feature": "suortti" | "pitschke", "on": bool}`` sets the surface
        roughness.  An instrument holds one model, so one replaces the other in
        the same step.  ``{"feature": "hump", "two_theta": x, "height": h}`` and
        ``{"feature": "peak", "two_theta": x}`` add a broad background peak and
        an extra peak, and ``{"feature": "hump" | "peak", "on": false,
        "index": i}`` deletes component ``i`` of ``extra_components``.

        One ``edit_model`` node each way.  The rows arrive as a new model's do,
        left to the plan and not free.  Deleting a component renumbers the ones
        after it, and ``Refinement.edit`` carries what was said about each.  It
        tells one from another by what they hold, so where two are alike this
        verb labels the one to delete first, and ``mark`` is the python for that.
        """
        self._require_idle()
        p = self._need_project()
        ref = p.refinement
        feature = _need(body, "feature")
        known = (*instrument_features.ROUGHNESS, *instrument_features.COMPONENTS)
        if feature not in known:
            raise GuiError(f"unknown feature {feature!r}; expected one of "
                           f"{', '.join(known)}", where=["feature"])
        on = bool(body.get("on", True))
        instrument = ref.instrument.model_copy(deep=True)
        was = ref.instrument
        mark: str | None = None
        if feature in instrument_features.ROUGHNESS:
            now = instrument_features.choices(
                instrument, ref.structure, p.doc.mode)["roughness"]
            if (now["on"] == feature) == on:
                return {"node_id": None, "changed": False, "warnings": [],
                        "api_call": None, **self.instrument()}
            if on and now["reason"]:
                raise GuiError(now["reason"], status=409, code="FEATURE_UNAVAILABLE",
                               where=["feature"])
            call = instrument_features.set_roughness(instrument, feature if on else None)
            said = (f"{feature.capitalize()} surface roughness on" if on
                    else "surface roughness off")
        elif on:
            title = instrument_features.COMPONENTS[feature]
            lo, hi = float(min(p.data.two_theta)), float(max(p.data.two_theta))
            at, height = body.get("two_theta"), body.get("height")
            if not (_number(at) and math.isfinite(at)):
                raise GuiError("2θ must be a number of degrees.", where=["two_theta"])
            if not lo <= at <= hi:
                raise GuiError(f"2θ must lie in the pattern, from {lo:g} to {hi:g}°.",
                               where=["two_theta"])
            if feature == "hump" and not (_number(height) and math.isfinite(height)
                                          and height > 0):
                raise GuiError("The height must be a number above 0, in counts.", where=["height"])
            call = instrument_features.add_component(
                instrument, feature, float(at),
                height=None if height is None else float(height), span=(lo, hi))
            said = f"{title} at {at:g}° added"
        else:
            title = instrument_features.COMPONENTS[feature]
            index = body.get("index")
            held = was.extra_components
            if not (_whole(index) and 0 <= index < len(held)
                    and held[index].kind == feature):
                raise GuiError(f"There is no {title} {index!r}.", code="NOT_FOUND",
                               status=404, where=["index"])
            said = f"{title} at {instrument_features.place(held[index]):g}° deleted"
            del instrument.extra_components[index]
            call = f"del instrument.extra_components[{index}]"
            alike = [contents(c) for c in held]
            if alike.count(alike[index]) > 1:
                mark = f'ref.instrument.extra_components[{index}].label = "(deleted)"'
                ref.instrument = was.model_copy(deep=True)
                ref.instrument.extra_components[index].label = "(deleted)"
        try:
            node, warned = self._edit(instrument=instrument, label=said)
        except BaseException:
            ref.instrument = was
            raise
        return {"node_id": node, "changed": True, "warnings": warned, "api_call": call,
                **({"mark": mark} if mark else {}), **self.instrument()}

    def structure_position(self, body: dict) -> dict:
        """Move one atom to a typed position (WP-1215).

        ``{"atom": "phases.I.atoms.J", "xyz": [x, y, z]}``.  A ``set_value``
        node, not an ``edit_model`` one: the position reaches θ as displacements
        on the site's ``…dof.k`` parameters, so this changes what the table
        *holds* and never what it *contains* — which is the line
        :meth:`structure_aniso` is on the other side of.

        The projection is :func:`symmetry.position_values`, and the refusal is
        its sentence verbatim: it names the directions the site allows and the
        nearest position it can reach, which is what a form needs to offer the
        user the choice rather than make it for them.  Nothing to set is not an
        error and records no node — a coordinate re-typed to the value it
        already had is a no-op, and ``set_values`` would commit a node saying
        nothing.
        """
        self._require_idle()
        p = self._need_project()
        path = str(_need(body, "atom"))
        moved = _position_values(p.refinement, path, _need(body, "xyz"),
                                 where_atom="atom")
        if not moved["values"]:
            return {"node_id": None, "changed": False,
                    "nearest": moved["nearest"], **self.structure()}
        try:
            _, said = _warned(lambda: p.refinement.set_values(moved["values"]))
        except ValueError as exc:
            # a locked DOF, or a bound — the message travels intact, as it does
            # through `params_patch`
            raise GuiError(str(exc), where=sorted(moved["values"])) from None
        # the values set, so the console can echo the call that repeats it
        return {"node_id": p.refinement._head_id, "changed": True,
                "values": {k: float(v) for k, v in moved["values"].items()},
                "nearest": moved["nearest"], "warnings": said, **self.structure()}

    def structure_aniso(self, body: dict) -> dict:
        """Turn one atom's anisotropic ADP block on or off (WP-1014).

        A verb of its own rather than a field of the structure patch, because
        both directions are **physics the client must not compute**.  On seeds
        ``AnisoU.isotropic`` — U^ij = Uiso·G*ᵢⱼ/(a*ᵢa*ⱼ), which is *not*
        Uiso·δᵢⱼ except for orthogonal reciprocal axes, so a TypeScript version
        would get every hexagonal cell wrong.  Off restores ``biso`` from U_eq,
        which weights by the metric.  Both live in ``crystallography.adp``, and
        this is what reaches them.  On unticks ``biso``, as an anisotropic strain
        unticks the Lorentzian one, and the tensor arrives left to the plan, or
        fixed where Biso was fixed.  Off keeps a fix the same way
        (``twins.carry_displacement_fix``, which every edit runs).

        Recorded as one ``edit_model`` node, like every other model change: it
        changes what the parameter table *contains* (six tied components and
        their ``…adp.k`` DOFs appear, ``biso`` becomes locked), which is the
        definition of a shape change here.
        """
        import math

        self._require_idle()
        p = self._need_project()
        path = str(_need(body, "path"))
        on = bool(body.get("on", True))
        named = _atom_paths.split(path)
        if named is None or named.rest:
            raise GuiError(f"{path!r} is not an atom path (phases.I.atoms.J)",
                           where=["path"])
        structure = p.refinement.structure.model_copy(deep=True)
        at = _atom_paths.locate(path, structure.phases)
        if at is None:
            raise GuiError(f"no atom at {path!r}", code="NOT_FOUND",
                           status=404, where=["path"])
        i, j = at
        phase = structure.phases[i]
        atom = phase.atoms[j]
        if on and atom.aniso is None:
            from ..schemas.structure import AnisoU

            # the tensor replaces Biso, and an atom refining both is refused
            if atom.biso.vary is True:
                atom.biso.vary = None
            atom.aniso = AnisoU.isotropic(atom.biso.value / (8.0 * math.pi ** 2),
                                          phase.cell)
        elif not on and atom.aniso is not None:
            from ..crystallography.adp import u_equivalent

            u_eq = u_equivalent(atom.aniso.values(), phase.cell.lengths_angles())
            biso = 8.0 * math.pi ** 2 * float(u_eq)
            atom.biso.value = min(max(biso, atom.biso.min), atom.biso.max)
            atom.aniso = None
        else:
            return {"node_id": None, "changed": False, **self.structure()}
        node, said = self._edit(structure=structure,
                                label=f"{atom.label}: aniso {'on' if on else 'off'}")
        return {"node_id": node, "changed": True, "warnings": said, **self.structure()}

    def structure_feature(self, body: dict) -> dict:
        """Switch one of a phase's corrections on or off (WP-2378).

        ``{"phase": i, "feature": name, "on": true}``, with ``axis`` (three
        whole numbers) for ``march_dollase`` and ``order`` (an even number) for
        ``spherical_harmonics_texture``.  The names are
        :data:`phase_features.FIELDS`'.  A verb of its own for
        :meth:`structure_aniso`'s reason: the strain's seed is physics, and the
        client computes none.

        One ``edit_model`` node either way.  A phase holds one kind of preferred
        orientation, so adding one replaces the other in the same node.  Taking
        a feature off takes its values, limits and refine settings with it, and
        an isotropic strain comes back at the value it had.  The edit drops the
        ties and restraints on what went, each named in ``warnings``.  The rows
        arrive as a new model's do, left to the plan and not free.
        """
        self._require_idle()
        p = self._need_project()
        ref = p.refinement
        feature = _need(body, "feature")
        if feature not in phase_features.FIELDS:
            raise GuiError(f"unknown feature {feature!r}; expected one of "
                           f"{', '.join(phase_features.FIELDS)}", where=["feature"])
        i = _phase_number(body, ref.structure)
        on = bool(body.get("on", True))
        structure = ref.structure.model_copy(deep=True)
        phase = structure.phases[i]
        field = phase_features.FIELDS[feature]
        axis, order = body.get("axis"), body.get("order")
        held = getattr(phase, field)
        same = (held is not None and on
                and (feature != "march_dollase" or list(held.axis) == axis)
                and (feature != "spherical_harmonics_texture" or held.order == order))
        if same or (held is None and not on):
            return {"node_id": None, "changed": False, "warnings": [],
                    "api_call": None, **self.structure()}
        title = phase_features.TITLES[feature]
        if on:
            reason = phase_features.choices(
                ref.structure, ref.instrument, p.doc.mode)[i][feature]["reason"]
            if reason:
                raise GuiError(reason, status=409, code="FEATURE_UNAVAILABLE",
                               where=["feature"])
            if feature == "march_dollase" and not (
                    isinstance(axis, list) and len(axis) == 3 and all(map(_whole, axis))):
                raise GuiError("An axis is three whole numbers, h k l.", where=["axis"])
            if feature == "spherical_harmonics_texture" and not _whole(order):
                raise GuiError("The order is an even whole number, 2 or more.",
                               where=["order"])
            with self._settings_refusal(
                    "axis" if feature == "march_dollase" else "order"):
                call = phase_features.declare(phase, feature, axis=axis, order=order)
            said = (f"{title}, axis {' '.join(map(str, axis))}" if feature == "march_dollase"
                    else f"{title}, order {order}" if feature == "spherical_harmonics_texture"
                    else f"{title} on")
        else:
            setattr(phase, field, None)
            call, said = f"phase.{field} = None", f"{title} off"
        node, warned = self._edit(structure=structure, label=f"{phase.name}: {said}")
        return {"node_id": node, "changed": True, "warnings": warned,
                "api_call": call.replace("phase.", f"structure.phases[{i}]."),
                **self.structure()}

    def _edit(self, *, structure: Structure | None = None,
              instrument: Instrument | None = None, label: str = "",
              read: FilesRead | None = None) -> tuple[str | None, list[str]]:
        """The one funnel every whole-model edit goes through: its node, and
        what the edit warned (:func:`_warned`), such as a tie it dropped with
        its atom, for the answer's ``warnings``.

        The gate that used to live here is now in ``Refinement.edit`` itself
        (WP-1035), because nothing about it was a GUI concern: pydantic knows no
        crystallography, every symmetry refusal is raised when a
        ``ParameterTable`` is constructed, and the snapshot ``edit`` commits
        never constructs one — so a Python caller was exposed to exactly the
        failure a browser found. All this layer adds is the **address**: a
        ``ValueError`` carries the offending dot-path in its first token, and a
        form needs it to highlight the field.
        """
        self._require_idle()
        ref = self._need_project().refinement
        return _warned(lambda: _edit_on(ref, structure=structure,
                                        instrument=instrument, label=label, read=read))

    # ------------------------------------------------------------------
    # run control
    # ------------------------------------------------------------------
    def run(self, body: dict) -> dict:
        """Start a fit (``kind="fit"``), one stage (``"stage"``), an
        indexing run (``"index"``), an extinction screen (``"extinction"``),
        a series (``"series"``) or the series' first pattern fitted alone
        (``"series_first"``).

        Returns immediately with the run state; everything else about the run
        arrives as events.  The refinement kinds go through ``Project.fit`` /
        ``Project.run_stage`` rather than ``Refinement.fit`` so the document's
        mode and limits are the ones that apply — the project is the authority
        on the settings, and re-deriving them here would be the second copy
        WP-1005 exists to prevent.

        ``"index"`` (WP-1027) runs :func:`rietx.index_pattern` on the stored
        peak list (or lets it pick its own when none is stored) through the
        same machinery: one worker, the same 409 for every mutating verb, the
        engine's own ``index_start``/``stage_start``/``stage_end``/``index_end``
        events on the same stream.  What differs is only how the run record is
        summarised — an ``IndexingResult`` has no Rwp and commits no node, and a
        *cancelled* search returns what it has rather than raising, so its
        status is read off the token.
        """
        p = self._need_project()
        kind = body.get("kind", "fit")
        if kind not in ("fit", "stage", "index", "extinction", "series",
                        "series_first"):
            raise GuiError(f"unknown run kind {kind!r}; expected 'fit', "
                           "'stage', 'index', 'extinction', 'series' or "
                           "'series_first'", where=["kind"])
        refuse_unknown_keys(body, {"kind", *_RUN_KEYS[kind]}, f"a {kind!r} run")
        if kind in ("fit", "stage", "series", "series_first"):
            # Up here rather than in the worker: the refusal is knowable before
            # anything starts, and a run *started* is a 200 whose failure only
            # ever reaches the event stream — the caller asked a question that
            # has an answer now (WP-1207).  Only the kinds that *refine the
            # model* need a phase.  An extinction screen builds its own Pawley
            # fits from the candidate and the instrument, so a pattern-only
            # project, where indexing starts, may screen (WP-2124).
            try:
                _refuse_without_phases(p.refinement.structure, f"a {kind} run")
            except NoPhasesError as exc:
                raise GuiError(str(exc), code=exc.code, where=["kind"]) from None
            # a checkout, or a project from before WP-2393, reaches a cell with
            # no atoms under Rietveld with no settings edit to refuse; such a
            # fit converges on one carbon atom and says nothing of it.  A project
            # made in python can hold a modulated phase no Pawley fits (WP-2420)
            refused = method_mod.conflict(p.refinement.structure, p.doc.mode)
            if refused:
                bare = p.doc.mode == "rietveld" and fitted_without_atoms(
                    p.refinement.structure, "rietveld")
                raise GuiError(refused, where=["kind"], code=(
                    "NO_ATOMS" if bare else "METHOD_UNAVAILABLE"))
            # a project saved by 1.14.0 can hold a bare moment ion; it opens,
            # and every fit of it refuses
            try:
                p.refinement.structure._refuse_unstated_moment_ions()
            except ValueError as exc:
                raise GuiError(str(exc), code="MODEL_REFUSED", where=["kind"]) from None
        summarize = _summarize_refinement
        ticked = None
        if kind == "fit" and body.get("ticked"):
            # Refine ticked (WP-2341): every ticked row, in the order a fit from
            # flags frees them.  With none ticked it is one evaluation, which
            # says so.
            self._require_idle()
            ticked = p.refinement._plan_from_free(p.doc.mode)
            by_settings = _same_as_settings(p, ticked)
            if ticked is None:
                kind, body = "stage", {"stage": {"name": TICKED_RUN, "turn_on": []}}
        if kind == "stage":
            stage_spec = _validate(StageSpec, _need(body, "stage"), "stage")
            stage = stage_spec.to_stage()

            def call(stream, token):
                return p.run_stage(stage, events=stream, cancel=token)

            label = stage_spec.name
            n_stages = 1
        elif kind == "index":
            from ..indexing.engines import engine_names

            peak_doc = self._load_peaks(p)  # a wrong-pattern list refuses here
            peak_list = None if peak_doc is None else peak_doc.peaks
            limits = (tuple(p.doc.two_theta_limits)
                      if p.doc.two_theta_limits else None)
            # the document is the authority on the controls (WP-1045), the
            # same way mode and limits reach fit/run_stage through the
            # project rather than through this verb's body
            controls = p.doc.indexing
            run_engines = (tuple(controls.engines)
                           if controls.engines else None)
            # the specimen's formula reaches the call as `rietx index
            # --formula` hands it over: no temperature reads at the table's
            # 298 K (WP-2030)
            from ..crystallography.atomic_volume import TABLE_TEMPERATURE

            temperature = (TABLE_TEMPERATURE if controls.temperature is None
                           else controls.temperature)

            def call(stream, token):
                from ..indexing.workflow import index_pattern

                result = index_pattern(
                    peak_list, data=p.data,
                    instrument=p.refinement.instrument,
                    spec=controls.search.to_spec(),
                    preset=controls.search.preset,
                    engines=run_engines,
                    validate=controls.validate_candidates,
                    check_top=controls.check_top,
                    formula=controls.formula, temperature=temperature,
                    two_theta_limits=limits, events=stream, cancel=token)
                with self._cond:
                    self._index_result = result
                    # candidate indices just changed meaning: a screen kept
                    # from the previous answer would be served against the
                    # wrong cell
                    self._extinction = None
                return result

            shown = _index_call(controls, limits)
            summarize = _summarize_index
            label = "index"
            n_stages = len(run_engines or engine_names())
        elif kind == "extinction":
            # WP-1025 served (WP-1027): rank the extinction classes of one
            # candidate.  Deliberately *not* gated on the grade — on
            # real data with no measured shift no candidate reaches ``high`` by
            # design, and a screen is a read-only measurement ("IF this cell,
            # THEN these classes").  Nor is it gated on a phase: the screen
            # fits its own Le Bail models, so a pattern-only project screens
            # (WP-2124).  It rides the run machine because it is
            # seconds-long (one profile fit, then one Le Bail per class),
            # takes ``cancel=``, and must hold the same one-worker discipline
            # as every other computation over the project.
            candidate = self._extinction_candidate(body)
            peak_doc = self._load_peaks(p)
            peak_list = None if peak_doc is None else peak_doc.peaks
            limits = (tuple(p.doc.two_theta_limits)
                      if p.doc.two_theta_limits else None)
            index = int(body["candidate"])
            max_classes = body.get("max_classes")
            max_classes = None if max_classes is None else int(max_classes)

            def call(stream, token):
                from ..indexing.extinction import determine_extinction_symbol

                screen = determine_extinction_symbol(
                    p.data, candidate, p.refinement.instrument,
                    peaks=peak_list, two_theta_limits=limits,
                    max_classes=max_classes, cancel=token)
                with self._cond:
                    self._extinction = {"screen": screen, "candidate": index}
                return screen

            shown = ("screen = rx.determine_extinction_symbol(data, "
                     f"result.candidates[{index}], instrument"
                     + ("" if peak_list is None else ", peaks=peaks")
                     + ("" if limits is None else f", two_theta_limits={limits!r}")
                     + ("" if max_classes is None else f", max_classes={max_classes}")
                     + ")")
            summarize = _summarize_extinction
            label = "extinction"
            n_stages = 1
        elif kind == "series_first":
            # The series' First fit (WP-2243 task 9; the maintainer's ruling of
            # 2026-11-08, "start a pattern in single refinement mode, then pass
            # it as a warm start"): the walk's first pattern refined alone,
            # from the working state, under the project's plan, mode and
            # limits, as the chain would fit it.  Its own ``Refinement`` with
            # its tree in memory, since the pattern is not the project's: the
            # project's history and result do not move.
            from ..refine import Refinement, _refined_state
            from ..sequential import _constraints_of

            setup = self._series
            if len(setup.members) < 2:
                raise GuiError(
                    f"a first fit starts a series, which needs at least two "
                    f"patterns; {len(setup.members)} staged",
                    code="NO_SERIES", status=409, where=["patterns"])
            at = _walk_start(setup)
            member = setup.members[at]
            plan = self._effective_plan(body.get("plan"))
            self._refuse_unfreed(p, plan, series=True)
            data = series_mod.read_members(
                series_mod.SeriesSetup(members=[member]),
                p.doc.excluded_regions, self._series_read)[0]
            limits = (tuple(p.doc.two_theta_limits)
                      if p.doc.two_theta_limits else None)
            head = p.refinement._head_id
            settings = _fit_settings(p.doc)
            # constructed from state a fit already moved, as the chain does
            with _refined_state():
                first = Refinement(p.refinement.structure, p.refinement.instrument,
                                   backend=self.backend, solver=self.solver,
                                   history=True)
                # the ties and variables no model holds (WP-2430)
                told = _constraints_of(p.refinement)
                if told is not None:
                    told(at, first)

            def call(stream, token):
                try:
                    result = first.fit(data, mode=p.doc.mode, plan=plan,
                                       two_theta_limits=limits, events=stream,
                                       cancel=token, telemetry=p.live_dir,
                                       label=member.label)
                except RefinementCancelled as exc:
                    # the node it names is in the member's tree, as on success
                    # (:func:`_summarize_first_fit`): the project's working
                    # state does not stand at it
                    exc.node_id = None
                    raise
                with self._cond:
                    self._series_first = {
                        "key": _member_key(member), "index": at,
                        "label": member.label, "x": member.x, "head": head,
                        "settings": settings,
                        "result": result, "data": data, "limits": limits,
                        "has_sigma": member.has_sigma,
                        "refinement": first}
                return result

            summarize = _summarize_first_fit
            label = member.label
            n_stages = len(plan.run_stages())
        elif kind == "series":
            # One run on the one machine (WP-1008's charter): a series is N fits,
            # but it is *one* long computation with one cancel token, and
            # ``SequentialRefinement`` already emits per-pattern events — since
            # WP-1016 it does, which is the half that charter assumed and the
            # library did not have.
            from ..sequential import (
                SequentialRefinement,
                _series_paths,
            )

            setup = self._series
            if len(setup.members) < 2:
                raise GuiError(
                    f"a series needs at least two patterns; {len(setup.members)} "
                    "staged. One pattern is a fit — use Run — and the fences a "
                    "series exists for (reseed, path dependence) and its steps "
                    "all compare a pattern with its neighbours.",
                    code="NO_SERIES", status=409, where=["patterns"])
            plan = self._effective_plan(body.get("plan"))
            self._refuse_unfreed(p, plan, series=True)
            data = series_mod.read_members(setup, p.doc.excluded_regions,
                                           self._series_read)
            limits = (tuple(p.doc.two_theta_limits)
                      if p.doc.two_theta_limits else None)
            # the first fit's models while it still applies (task 9), else the
            # working state, not the root: a series warm-starts from whatever
            # the user has already got right in this project
            first, stale = self._first_fit_state(p)
            seed = first if first is not None and stale is None else None
            # refused before anything under ``series/`` is touched: a second
            # click must not write over the files a run in flight is using
            self._require_idle()
            # what this run uses, written beside its answer as ``run.json``
            # (WP-2376), and refused here, before the worker, where a series
            # saved by another major version must not be written over
            run_doc = self._series_run_doc(p, setup, plan, limits,
                                           first_fit=seed is not None)
            # the ``Refinement`` and not its models, so its ties and variables
            # are declared on every pattern (WP-2430)
            runner = SequentialRefinement(
                p.refinement if seed is None else seed["refinement"],
                backend=self.backend, solver=self.solver, carry=setup.carry,
                # the per-pattern logs go into the project's saved series
                # (WP-2376), in a folder swapped in whole once the run's
                # answer is written beside them; emptied by the worker, once
                # this run holds the run slot (``call``)
                history=series_store.new_history_dir(p.path))
            # the groups left unticked under "Refined in each pattern" (task
            # 10), held on every pattern at the value the series starts from;
            # none held passes no declaration, the series call's default
            from ..schemas.declaration import Declaration

            held, _ = self._series_held(p)
            declare = Declaration(held=held) if held else None
            members = [m.as_dict() for m in setup.members]
            live = {"members": members, "data": data, "limits": limits,
                    "results": {}, "first_fit": seed is not None}

            def landed(k, res):
                # the reported chain's fit of series pattern k, as it lands
                with self._cond:
                    live["results"][k] = res

            def call(stream, token):
                # ``self._series_live`` was set under the lock that published
                # the running state, so no request sees a run in flight
                # without its members
                try:
                    series_store.begin_answer(p.path)
                    result = runner.fit(
                        data, x=setup.x, x_label=setup.axis_label,
                        labels=setup.labels, mode=p.doc.mode, plan=plan,
                        staged=series_mod.STAGED_OF[setup.refit],
                        direction=setup.direction,
                        declare=declare,
                        two_theta_limits=limits, events=stream, cancel=token,
                        on_result=landed,
                        # named, because a SequentialRefinement has no project
                        # to derive one from: its trees are in memory and
                        # belong to patterns this project does not own, so the
                        # fallback would put a GUI series' run under the
                        # working directory
                        telemetry=p.live_dir)
                except BaseException:
                    series_store.discard_answer(p.path)
                    with self._cond:
                        self._series_live = None
                    raise
                try:
                    series_store.commit_answer(p.path, run_doc, result,
                                               runner.backward_)
                    note = None
                except OSError as exc:
                    # the answer stands in this session; only its copy on
                    # disk is lost, and the page says so
                    series_store.discard_answer(p.path)
                    note = (f"The series answer could not be saved in the project "
                            f"({exc}). It is kept in this session only.")
                with self._cond:
                    # one block, so a member is served from the live fits or
                    # from the record and never from neither
                    self._series_live = None
                    # the paths the fences skipped, and those they compare
                    # modulo a turn (#604): one table build from the models
                    # the run was handed, rather than one per set or per GET
                    relative, angles, _ = _series_paths(runner.structure,
                                                        runner.instrument)
                    self._series_note = note
                    self._series_run = {"runner": runner, "result": result,
                                        "walk": series_mod.walk_key(setup),
                                        "backward": runner.backward_,
                                        "members": members, "data": data,
                                        "first_fit": seed is not None,
                                        # the limits *this run* used, not the
                                        # document's now: a member's curves
                                        # cannot be re-fitted without replacing
                                        # the whole answer, so its masked band
                                        # must not move when a setting does
                                        "limits": limits,
                                        "relative": relative, "angles": angles}
                return result

            summarize = _summarize_series
            label = "series"
            n_stages = len(setup.members)
        else:
            plan = ticked or self._effective_plan(body.get("plan"))
            if ticked is None:
                self._refuse_unfreed(p, plan)
            # the library's default unless the caller names one: the page
            # says how a Refine ran (WP-2227) and takes the default, a
            # one-stage re-fit of a converged model (WP-2224, with Yue)
            staged = body.get("staged")
            try:
                check_staged(staged, plan)
            except ValueError as exc:
                raise GuiError(str(exc), where=["staged"]) from None

            def call(stream, token):
                tree = p.refinement.history
                before = 0 if tree is None else len(tree.order)
                result = p.fit(plan=plan, events=stream, cancel=token, staged=staged)
                self._how = (result, _how_ran(p.refinement, before))
                return result

            def summarize(result, token):
                how = self._how
                return {**_summarize_refinement(result, token),
                        "how": how[1] if how is not None and how[0] is result else None}

            label = TICKED_RUN if ticked else ""
            # the closing stage counts
            n_stages = len((_all_at_once(plan) if staged is False else plan).run_stages())

        if kind in ("fit", "stage"):
            # first, since the line below reads models a run in flight writes
            self._require_idle()
            summarize = self._with_moves(summarize, p)
        p.live_dir.mkdir(exist_ok=True)  # a project copied without empty dirs
        with self._cond:
            self._require_idle()
            token = CancelToken()
            # Callback only for the kinds that record themselves, since
            # WP-1403.  This used to carry ``path=live_dir/"events.jsonl"`` for
            # every kind, and a recorder chained onto it would then write the
            # whole eval stream **twice** — precisely the weight that WP exists
            # to control.  ``Project.fit``/``run_stage`` default ``telemetry``
            # to this project's ``live/`` and the series and its first fit name
            # it, so for those four the log still lands there, in a run directory of its own
            # rather than in one log a second writer could interleave.
            #
            # ``index`` and ``extinction`` have no recorder — nothing in
            # ``indexing/`` attaches one — so for them the path *is* the log,
            # and dropping it would have left a GUI indexing run with no
            # on-disk trace at all for ``rietx watch`` to read.
            records_itself = kind in ("fit", "stage", "series", "series_first")
            stream = EventStream(
                path=None if records_itself else p.live_dir / "events.jsonl",
                callback=self._push)
            self._state = "running"
            if kind in ("fit", "stage"):
                self._drawing = None    # the run's own answer replaces it
            self._cancel = token
            self._events.clear()
            self._n_eval = 0
            self._run = {"kind": kind, "name": label, "status": None,
                         "stage": None, "stage_index": None, "n_stages": n_stages,
                         "started_utc": _utcnow(), "finished_utc": None,
                         "elapsed": None, "rwp": None, "gof": None,
                         "node_id": None, "completed_stages": [], "error": None,
                         "lebail": None, "how": None, "moves": None}
            # in the block that publishes the running state, so a member asked
            # for the moment a series run is seen is the run's, never the last
            # record's (WP-2243); ``None`` for every other kind, as between runs
            self._series_live = live if kind == "series" else None
            self._worker = threading.Thread(
                target=self._work, args=(call, stream, summarize),
                name=f"{_about.SERVER_TOKEN}-gui-run", daemon=True)
            self._worker.start()
            self._cond.notify_all()
        frame = self.state_frame()
        if ticked is not None:
            # the Console's script repeats the run from the plan it ran, whose
            # order the page cannot work out (a variable goes with what it moves)
            frame["plan"] = PlanSpec.from_plan(ticked).model_dump(mode="json")
            # and whether a bare ``p.fit()`` is this run: it reads the refine
            # settings, where a tick is what is free now, which a plan writes too
            frame["by_settings"] = by_settings
        elif kind == "stage":
            frame["stage_call"] = _stage_call(stage_spec)
        elif kind in ("index", "extinction"):
            frame["api_call"] = shown
        return frame

    def _with_moves(self, summarize, p: Project):
        """``summarize``, plus what the run did to the model (WP-2389).

        Read off the model before and after, so a run that moved nothing is said to
        have moved nothing by equality, with no tolerance: a re-fit of a converged
        model stops at its start and leaves every value bit for bit.  Numbers only,
        and the page words them (``next/lastrun.ts``):

        * ``rwp_before`` is the Rwp of the fit before, or ``None`` where there was
          none, or where it ran in another mode or over other channels, whose Rwp
          compares with nothing;
        * ``n_free`` counts the free parameters, and ``n_moved`` the values the run
          changed, one a stage freed and then fixed included.  A position's DOF is
          a step from where its fit began and reads zero on both sides of a run, so
          a moved atom is read off its coordinate rows (WP-1333);
        * ``intensities`` is whether a phase's intensities were refined or
          extracted (Le Bail, Pawley).  No row lists them, so the two counts say
          nothing about them;
        * ``max_shift`` is the largest such difference in the parameter's new esd,
          with its path, the figure FullProf and GSAS-II end a job on;
        * ``cycles`` is the solver's steps over every stage, the residual
          evaluations less each stage's first, which is the start itself.  ``None``
          for a Le Bail alternation, whose result holds one pass of several.
        """
        import numpy as np

        from ..schemas.common import phase_modes
        from ..sequential import _relative_paths

        last = self._last_rwp
        # the method, not ``doc.mode``: a phase switched since is a fit of
        # another kind, whose Rwp compares with nothing (WP-2393)
        mode = method_mod.project_method(p.refinement.structure, p.doc.mode)
        before = {row.path: row.value for row in p.parameters()}

        def call(result, token) -> dict:
            out = summarize(result, token)
            ref = p.refinement
            rows = p.parameters()
            steps = _relative_paths(ref.structure, ref.instrument)
            # a tied row repeats its source, unless the source is a step
            moved = [row for row in rows
                     if row.path not in steps and row.value != before.get(row.path)
                     and (row.tie is None
                          or any(path in steps for path, _ in row.tie.terms))]
            shifts = [(abs(row.value - before[row.path]) / row.esd, row.path)
                      for row in moved if row.path in before and row.esd]
            top = max(shifts, default=None)
            x, rwp = result.x(), result.statistics.rwp
            same = (last is not None and last[1] == mode
                    and np.array_equal(last[2], x))
            out["moves"] = {
                "rwp_before": last[0] if same else None,
                "n_free": sum(row.free and not row.mode_fixed for row in rows),
                "n_moved": len(moved),
                "intensities": any(m in ("lebail", "pawley")
                                   for m in phase_modes(ref.structure, p.doc.mode)),
                "max_shift": None if top is None else {"esd": float(top[0]),
                                                       "path": top[1]},
                "cycles": (None if out.get("lebail") else
                           sum(max(0, s.n_iterations - 1) for s in result.stages)),
            }
            self._last_rwp = None if rwp is None else (float(rwp), mode, x)
            return out

        return call

    def cancel(self, body: dict | None = None) -> dict:
        """Set the token.  Cooperative: read between residual evaluations."""
        if body:
            raise GuiError("this window stops its own run, and only a watching "
                           "one names which", where=sorted(body))
        with self._cond:
            if self._state == "idle":
                raise GuiError("nothing is running", code="NOT_RUNNING", status=409)
            if self._cancel is not None:
                self._cancel.cancel()
            self._state = "cancelling"
            self._cond.notify_all()
            return self._state_frame_locked()

    def run_state(self) -> dict:
        """The coarse state frame plus the fine progress a poller wants."""
        with self._cond:
            frame = self._state_frame_locked()
            started = self._run.get("started_utc")
            frame["n_eval"] = self._n_eval
            frame["seq"] = self._seq
            frame["last_event"] = self._events[-1] if self._events else None
            frame["run"]["elapsed"] = self._run.get("elapsed")
            if self._state != "idle" and started:
                frame["run"]["elapsed"] = self._elapsed()
            return frame

    def state_frame(self) -> dict:
        with self._cond:
            return self._state_frame_locked()

    def _state_frame_locked(self) -> dict:
        return {"state": self._state, "run": dict(self._run),
                "agent": {"mode": self._agent_mode, "n": self._agent_n,
                          "attached": self._desk.attached},
                # set once another program has the project or its files moved
                # under this window, which has stopped writing (WP-2397)
                "stopped": self._stopped,
                "project": None if self.project is None else str(self.project.path),
                "head": (None if self.project is None
                         else self.project.refinement._head_id)}

    def events_since(self, since: int) -> dict:
        """Buffered events after ``since`` (the ``?poll=1`` fallback's payload).

        ``oldest`` is what tells a client it fell out of the window: if
        ``since + 1 < oldest`` the run emitted more than the ring holds and the
        gap is real, not a renumbering.
        """
        self._look_for_writer()
        with self._cond:
            events = [e for e in self._events if e["seq"] > since]
            oldest = self._events[0]["seq"] if self._events else self._seq + 1
            return {"events": events, "next": self._seq, "oldest": oldest,
                    **self._state_frame_locked()}

    def resume_at(self, since: int, last_id: int) -> int:
        """Where a reconnecting stream picks up (WP-2237).

        An EventSource re-opens the URL it was first given, whose ``since`` is
        the cursor it held when it opened, and sends the last ``id:`` it read
        beside it.  Read from the URL alone, a dropped connection replayed the
        ring into the page a second time.  An id past ``_seq`` was numbered by
        another process, a restarted server, so the URL's cursor stands.
        """
        with self._cond:
            return last_id if since <= last_id <= self._seq else since

    def wake(self) -> None:
        """Have every :meth:`follow` look again now, not at its timeout.

        The server calls it after each request that may edit (WP-2393).  The
        window reads the head from the state frame, so until that frame came,
        up to a second, ⌘Z on an edit left the head the window already had,
        and its panels kept drawing the edit that was gone.
        """
        with self._cond:
            self._cond.notify_all()

    def follow(self, since: int, last_state: str = "",
               timeout: float = 1.0) -> tuple[list[dict], int, dict | None, str]:
        """Block until something changed, then hand back what did.

        Returns ``(events, next_seq, state_frame_or_None, state_key)``: the
        events after ``since``, the seq to ask for next, the state frame *only
        when it differs* from ``last_state``, and the key to pass back as
        ``last_state``.  The comparison is on the coarse frame, which is why
        ``n_eval`` is not in it — a frame per residual evaluation would make the
        state channel a duplicate of the event channel.
        """
        self._look_for_writer()
        with self._cond:
            if not self._changed(since, last_state):
                self._cond.wait(timeout)
            events = [e for e in self._events if e["seq"] > since]
            frame = self._state_frame_locked()
            key = json.dumps(frame, sort_keys=True, default=str)
            return events, self._seq, (None if key == last_state else frame), key

    def _changed(self, since: int, last_state: str) -> bool:
        if self.closed or self._seq > since:
            return True
        key = json.dumps(self._state_frame_locked(), sort_keys=True, default=str)
        return key != last_state

    def close(self) -> None:
        """Release followers so a shutdown does not wait on a heartbeat."""
        with self._cond:
            self.closed = True
            self._let_go()
            self._cond.notify_all()
        self.uploads.close()  # staged bytes outlive nothing

    # -- the worker ----------------------------------------------------
    def _work(self, call, stream: EventStream, summarize) -> None:
        """Run one fit, stage or indexing search and record how it ended.

        Three endings, and the difference between them is the WP-1006 result: a
        cancelled *refinement* **raises** rather than returning a partial
        result, and what it leaves behind is on the exception — the stages that
        did complete and the node the working state now stands at, which is
        what a "resume" button checks out.  (A cancelled indexing search
        returns instead — it has nothing to abandon — which is why
        ``summarize`` reads the token.)
        """
        started = time.monotonic()
        token = self._cancel
        before = None if self.project is None else self.project.refinement._head_id
        try:
            result = call(stream, token)
            finish = summarize(result, token)
        except RefinementCancelled as exc:
            # ``how`` is said only of a fit that returned; a cancelled or
            # failed one keeps none of what its one stage set while it ran
            finish = {"status": "cancelled", "stage": exc.stage,
                      "node_id": exc.node_id, "how": None,
                      "completed_stages": [s.name for s in exc.completed_stages]}
        except Exception as exc:  # noqa: BLE001 — the run record IS the channel
            finish = {"status": "failed", "how": None,
                      "error": {"code": "RUN_FAILED",
                                "message": f"{type(exc).__name__}: {exc}"}}
        finally:
            stream.close()
        if (finish["status"] in ("cancelled", "failed") and before is not None
                and self._run["kind"] in ("fit", "stage")):
            # the stages it finished are steps, and the answer on hand is an
            # earlier step's or none: draw the head, as going to it does.  Still
            # on this thread, before the run reads as over and the page asks
            ref = self.project.refinement
            if ref._head_id != before or ref.result_ is None:
                try:
                    self._draw_head()
                except Exception:  # noqa: BLE001 - what broke the run may break
                    pass           # this too, and the run must still end
        with self._cond:
            self._run.update(finish)
            self._run["finished_utc"] = _utcnow()
            self._run["elapsed"] = time.monotonic() - started
            self._state = "idle"
            self._cancel = None
            self._worker = None
            self._cond.notify_all()

    def _push(self, event: dict) -> None:
        """``EventStream`` callback — runs on the worker thread, per event.

        Reads the payload with ``.get`` only.  ``data`` is an open dict by
        design (a new field is not a schema bump), so unpacking a fixed shape
        here is exactly the thing the event contract forbids.
        """
        data = event.get("data") or {}
        with self._cond:
            self._seq += 1
            self._events.append({"seq": self._seq, **event})
            kind = event.get("kind")
            series = data.get("series_index")
            if kind == "fit_start" and data.get("lebail_pass") is not None:
                # A Le Bail alternation repeats the plan, so the stages done
                # are *this pass's*: kept across passes, the second pass would
                # open with every stage ticked while it was still running
                # (WP-1323).  The cap rides on the event so the pill can say
                # "pass 2 of 6" without the session knowing the plan.
                self._run["lebail"] = {"pass": int(data["lebail_pass"]),
                                       "of": data.get("lebail_of")}
                self._run["completed_stages"] = []
            if kind == "eval":
                self._n_eval = int(data.get("n_eval") or self._n_eval + 1)
            elif series is not None:
                # A series' progress is "pattern k of N", and the run record says
                # so through the *existing* three fields rather than three new
                # ones — the same reuse an indexing run makes of
                # ``stage_start``.  Its inner stages would otherwise fill them
                # with "warm_refit (1/1)", which is true and says nothing about a
                # forty-pattern chain.
                if kind == "fit_start":
                    self._run["stage"] = _series_stage_name(data, series)
                    self._run["stage_index"] = int(series) + 1
                    self._run["n_stages"] = (data.get("series_n")
                                             or self._run["n_stages"])
                elif kind == "fit_end":
                    completed = self._run["completed_stages"]
                    name = _series_stage_name(data, series)
                    if name not in completed:
                        completed.append(name)
            elif kind == "stage_start":
                self._run["stage"] = data.get("stage") or data.get("name")
                self._run["stage_index"] = data.get("index")
                # a re-fit's one stage is said in words while it runs, as the
                # graph's title says it after (WP-2227); a fallback's staged
                # plan then starts a stage of another name, which clears it.
                # The closing stage ends either run, so it leaves the words be
                if (self._run["kind"] == "fit"
                        and self._run["stage"] != CLOSING_STAGE_NAME):
                    self._run["how"] = (
                        {"ran": "one_stage", "reason": "converged"}
                        if self._run["stage"] == WARM_REFIT_STAGE else None)
                if data.get("n_stages"):
                    self._run["n_stages"] = data["n_stages"]
            elif kind == "stage_end":
                completed = self._run["completed_stages"]
                name = data.get("stage") or data.get("name") or self._run["stage"]
                if name and name not in completed:
                    completed.append(name)
            self._cond.notify_all()

    def _elapsed(self) -> float:
        return max(0.0, time.time() - _parse_utc(self._run["started_utc"]))

    # ------------------------------------------------------------------
    # peaks (WP-1027)
    # ------------------------------------------------------------------
    def peaks(self) -> dict:
        """The stored peak list — or, before any pick, just the raw pattern.

        The pattern rides on every answer because the peak panel is the one
        surface that must draw *before a fit exists*: an indexing project has
        no fit to plot until a candidate is adopted and Le-Bail-fitted, and
        picking peaks by eye needs the counts on screen.
        Not idle-gated: it reads a project artifact and the pattern.
        """
        p = self._need_project()
        doc = self._load_peaks(p)
        if doc is None:
            return self._peaks_payload(None)
        return self._peaks_payload(doc, editor=self._peak_editor(doc=doc))

    def peaks_pick(self, body: dict) -> dict:
        """Run the picker and store the list — replacing any previous one,
        edits included, which is what "pick" has to mean.

        The body takes :func:`~rietx.indexing.pick.pick_peaks`'s three
        options (WP-2124): ``shoulders``, ``two_theta_range`` (``[lo, hi]``,
        the project's fit limits when absent) and ``flag_contamination``.  The
        list records them, and every later edit refits under them.
        """
        from ..schemas.project import check_interval
        from . import peaks as store

        self._require_idle()
        p = self._need_project()
        limits = (tuple(p.doc.two_theta_limits)
                  if p.doc.two_theta_limits else None)
        rng = body.get("two_theta_range")
        if rng is not None:
            if (not isinstance(rng, (list, tuple)) or len(rng) != 2
                    or not all(isinstance(v, (int, float))
                               and not isinstance(v, bool) for v in rng)):
                raise GuiError("'two_theta_range' takes two numbers, [lo, hi]",
                               where=["two_theta_range"])
            try:
                check_interval("two_theta_range", float(rng[0]), float(rng[1]))
            except ValueError as exc:
                raise GuiError(str(exc), where=["two_theta_range"]) from None
        flags = {}
        for key in ("shoulders", "flag_contamination"):
            value = body.get(key, True)
            if not isinstance(value, bool):
                # bool("false") is True and bool(None) is False: a coerced
                # value would pick under an option nobody asked for
                raise GuiError(f"'{key}' takes true or false, got {value!r}",
                               where=[key])
            flags[key] = value
        options = store.pick_settings(
            two_theta_range=limits if rng is None else rng, **flags)
        editor = self._peak_editor(options)
        before = store.snapshot(p)
        try:
            doc = editor.pick()
        except ValueError as exc:
            # a range inside the limits' grammar can still hold too few
            # channels to pick in (one outside the pattern, say); that is the
            # caller's range, not a server fault
            raise GuiError(str(exc), where=[] if rng is None
                           else ["two_theta_range"]) from None
        self._save_peaks(p, doc)
        self._peak_step(p, before)
        return self._peaks_payload(
            doc, editor=editor,
            api_call=store.pick_call(doc.pick_options, default_range=limits))

    def peaks_add(self, body: dict) -> dict:
        tt = self._peak_number(body, "two_theta")
        return self._peak_edit(
            lambda ed, doc: ed.add(doc, tt),
            api_call=f"session.add_peak({tt:.12g})", where=["two_theta"])

    def peaks_move(self, body: dict) -> dict:
        index = self._peak_index(body)
        tt = self._peak_number(body, "two_theta")
        return self._peak_edit(
            lambda ed, doc: ed.move(doc, index, tt),
            api_call=f"session.move_peak({index}, {tt:.12g})",
            where=["index", "two_theta"])

    def peaks_remove(self, body: dict) -> dict:
        index = self._peak_index(body)
        return self._peak_edit(
            lambda ed, doc: ed.remove(doc, index),
            api_call=f"session.remove_peak({index})", where=["index"])

    def peaks_flag(self, body: dict) -> dict:
        index = self._peak_index(body)
        use = body.get("use_for_indexing")
        flags = body.get("flags")
        if flags is not None and not isinstance(flags, list):
            raise GuiError("'flags' must be a list of flag words",
                           where=["flags"])
        args = (f"use_for_indexing={bool(use)}" if use is not None
                else f"flags={flags!r}")
        return self._peak_edit(
            lambda ed, doc: ed.flag(
                doc, index,
                use_for_indexing=None if use is None else bool(use),
                flags=flags),
            api_call=f"session.set_peak_flags({index}, {args})",
            where=["index", "flags"])

    def peaks_refit(self, body: dict) -> dict:
        group = self._peak_number(body, "group", int)
        n = body.get("n_components")
        n = None if n is None else int(n)
        args = f"{group}" if n is None else f"{group}, n_components={n}"
        return self._peak_edit(
            lambda ed, doc: ed.refit(doc, group, n_components=n),
            api_call=f"session.refit_group({args})",
            where=["group", "n_components"])

    def _peak_edit(self, edit, *, api_call: str, where: list[str]) -> dict:
        """One stored-list edit: load, apply, save, answer — with the echo.

        Every editing verb funnels through here so the rules hold once: idle
        only (an edit refits against the instrument a running stage is
        writing), the stored list is required (there is nothing to edit before
        a pick), a refused edit names its field, and the echo is the verb's own
        equivalent API line — the console transcript stays a script.
        """
        from . import peaks as store

        self._require_idle()
        p = self._need_project()
        doc = self._need_peaks(p)
        before = store.snapshot(p)
        editor = self._peak_editor(doc=doc)
        try:
            doc = edit(editor, doc)
        except IndexError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404,
                           where=where) from None
        except ValueError as exc:
            raise GuiError(str(exc), where=where) from None
        self._save_peaks(p, doc)
        self._peak_step(p, before)
        return self._peaks_payload(doc, editor=editor, api_call=api_call)

    #: how many edits back ⌘Z reaches; a stored list is tens of kB
    PEAK_UNDO_DEPTH = 100

    def _peak_stacks(self, p) -> tuple[list, list]:
        """This project's undo and redo stacks: another project starts empty."""
        if self._peak_steps is None or self._peak_steps[0] is not p:
            self._peak_steps = (p, [], [])
        return self._peak_steps[1], self._peak_steps[2]

    def _peak_step(self, p, before: bytes | None) -> None:
        """Record the list an edit replaced; a new edit drops the redo side."""
        undo, redo = self._peak_stacks(p)
        undo.append(before)
        del undo[:-self.PEAK_UNDO_DEPTH]
        redo.clear()

    def peaks_undo(self, body: dict) -> dict:
        """Put the list back as it was before the last edit (WP-2240)."""
        return self._peak_travel(back=True)

    def peaks_redo(self, body: dict) -> dict:
        """Make again the edit the last undo took back (WP-2240)."""
        return self._peak_travel(back=False)

    def _peak_travel(self, *, back: bool) -> dict:
        """One step along the stack: the list as it stood, byte for byte.

        A step is a stored file, never an inverse verb: re-adding a removed
        line refits its group from a new start, and would not give back the
        line, its flags or its neighbours as they were.
        """
        from . import peaks as store

        self._require_idle()
        p = self._need_project()
        undo, redo = self._peak_stacks(p)
        source, sink = (undo, redo) if back else (redo, undo)
        if not source:
            word = "undo" if back else "redo"
            raise GuiError(f"nothing to {word} in the peak list",
                           code=f"NOTHING_TO_{word.upper()}", status=409)
        sink.append(store.snapshot(p))
        store.restore(p, source.pop())
        doc = self._load_peaks(p)
        if doc is None:
            return self._peaks_payload(None)
        return self._peaks_payload(doc, editor=self._peak_editor(doc=doc))

    def _peaks_payload(self, doc, *, editor=None, api_call: str = "") -> dict:
        from typing import get_args as _get_args

        from ..schemas.indexing import PEAK_UNUSABLE_FLAGS, PeakFlag

        out: dict[str, Any] = {
            "pattern": self._peaks_pattern(),
            # the split is the server's fact (usable() reads it); a client
            # re-deriving it from a hand-copied list would drift when the
            # vocabulary grows — the held_because rule again
            "flag_vocabulary": list(_get_args(PeakFlag)),
            "unusable_flags": sorted(PEAK_UNUSABLE_FLAGS),
        }
        # how far ⌘Z and ⇧⌘Z reach, so the client offers neither past its end
        undo, redo = self._peak_stacks(self._need_project())
        out["undo"], out["redo"] = len(undo), len(redo)
        if api_call:
            out["api_call"] = api_call
        if doc is None:
            out["peaks"] = None
            return out
        from .peaks import overruled_by_peak

        rows = []
        for i, (peak, overruled) in enumerate(
                zip(doc.peaks.peaks, overruled_by_peak(doc), strict=True)):
            row = peak.model_dump(mode="json")
            row["index"] = i
            row["usable"] = peak.usable
            row["d"] = peak.d
            # the picker's flags the person removed and the refits keep off,
            # so a reader sees why the line was once left out (WP-2329)
            row["overruled"] = overruled
            rows.append(row)
        out.update({
            "peaks": rows,
            "n_total": len(rows),
            "n_usable": sum(1 for r in rows if r["usable"]),
            "wavelength": doc.peaks.wavelength,
            "two_theta_min": doc.peaks.two_theta_min,
            "two_theta_max": doc.peaks.two_theta_max,
            "source": doc.peaks.source,
            "diagnostics": [d.model_dump(mode="json")
                            for d in doc.peaks.diagnostics],
            "pick_options": dict(doc.pick_options),
            "created_utc": doc.created_utc,
            "groups": [] if editor is None else editor.curves(doc),
        })
        return out

    def _peaks_pattern(self, max_points: int = 4000) -> dict:
        """The measured pattern, masked and decimated, for the peak plot.

        The masked channels ride along in ``excluded`` for the reason
        :meth:`result_curves` sends ``kept``: this is the view a project has
        *before* any fit, so it is the only place the fit range can be seen at
        all, and it cropped to the limits — a user could not see what they had
        cut.  The
        intersection itself is :meth:`Project.fitted_mask`, so this cannot
        drift from what the residual contains.
        """
        p = self._need_project()
        data = p.data
        keep = p.fitted_mask()
        tt_all, y_all = data.tt(), data.y()
        tt, y = tt_all[keep], y_all[keep]
        out_tt, out_y = tt_all[~keep], y_all[~keep]
        excluded = {"two_theta": [], "y_obs": []}
        if len(out_tt):
            out_idx = decimation_index(out_tt, [out_y], max(2, max_points // 4))
            excluded = {"two_theta": out_tt[out_idx].tolist(),
                        "y_obs": out_y[out_idx].tolist()}
        if not len(tt):
            return {"two_theta": [], "y_obs": [], "n_total": 0,
                    "excluded": excluded, "n_excluded": int(len(out_tt))}
        idx = decimation_index(tt, [y], max_points)
        return {"two_theta": tt[idx].tolist(), "y_obs": y[idx].tolist(),
                "n_total": int(len(tt)), "excluded": excluded,
                "n_excluded": int(len(out_tt))}

    _UNREAD = object()

    def _peak_editor(self, options: dict | None = None, *, doc=_UNREAD):
        """The editor for a pick with ``options``, or for the stored list.

        Without ``options`` the editor takes the ones the stored list was
        picked with (:func:`peaks.settings_of`), so a refit sees the detection
        the list came from even after the project's limits move (WP-2124).
        A caller that has already loaded the list passes it as ``doc``, so the
        file is not read twice.
        """
        from . import peaks as store

        p = self._need_project()
        instrument = p.refinement.instrument
        limits = tuple(p.doc.two_theta_limits) if p.doc.two_theta_limits else None
        if options is None:
            if doc is GuiSession._UNREAD:
                doc = self._load_peaks(p)
            options = store.settings_of(doc, default_range=limits)
        key = (instrument.model_dump_json(), repr(sorted(options.items())),
               str(p.doc.excluded_regions))
        if self._peak_ed is not None and self._peak_ed[0] == key:
            return self._peak_ed[1]
        editor = store.PeakEditor(p.data, instrument, **options)
        self._peak_ed = (key, editor)
        return editor

    def _load_peaks(self, p):
        from . import peaks as store

        try:
            return store.load(p)
        except ValueError as exc:
            raise GuiError(str(exc), code="PEAKS_WRONG_PATTERN",
                           status=409) from None

    def _need_peaks(self, p):
        doc = self._load_peaks(p)
        if doc is None:
            raise GuiError("no peak list yet; POST /api/peaks to pick one",
                           code="NO_PEAKS", status=409)
        return doc

    def _save_peaks(self, p, doc) -> None:
        from . import peaks as store

        store.save(p, doc)

    @staticmethod
    def _peak_number(body: dict, key: str, cast=float):
        value = _need(body, key)
        try:
            return cast(value)
        except (TypeError, ValueError):
            raise GuiError(f"{key}={value!r} is not a number",
                           where=[key]) from None

    @classmethod
    def _peak_index(cls, body: dict) -> int:
        if body.get("index") is None:
            raise GuiError("'index' is required", where=["index"])
        return cls._peak_number(body, "index", int)

    # ------------------------------------------------------------------
    # indexing (WP-1027)
    # ------------------------------------------------------------------
    def index_result(self) -> dict:
        """The last indexing answer, with each row's adoption note.

        ``adopt`` runs parallel to ``result.candidates``: the sentence
        :meth:`index_adopt` records when a person adopts that row, its grade
        and caveats.  No row is marked as rietx's pick (Yue, 2026-12-22,
        WP-2007): the list, the grades and the reasons are the answer.
        ``refuting_caveats`` is served so the
        client colours chips from the constant rather than a hand-written list.
        """
        from ..schemas.indexing import INDEX_REFUTING_CAVEATS

        self._need_project()
        with self._cond:
            result = self._index_result
            busy = self._state != "idle" and self._run.get("kind") == "index"
        if result is None:
            raise GuiError(
                "an indexing run is in flight; follow /api/events" if busy
                else "no indexing run has completed in this session yet; "
                     "POST /api/index", code="NO_INDEX_RESULT", status=409)
        return {"result": result.model_dump(mode="json"),
                # every row can be adopted (Yue's ruling B, 2026-11-08, WP-2124)
                "adopt": [{"why": _adoption_note(result, cand)}
                          for cand in result.candidates],
                "refuting_caveats": sorted(INDEX_REFUTING_CAVEATS),
                "running": busy}

    @staticmethod
    def _candidate_number(result, index: int):
        """The candidate at ``index``, or the 404 that names how many there are.

        Shared by every verb that addresses one, so a client reading past the
        end sees the same sentence whichever it called.  The *no result at all*
        refusal deliberately stays with each verb, because it names what that
        verb was trying to do ("to screen", "to adopt from", "to draw") and one
        shared sentence could not.
        """
        if not 0 <= index < len(result.candidates):
            raise GuiError(
                f"no candidate {index}; the result has "
                f"{len(result.candidates)}", code="NOT_FOUND", status=404,
                where=["candidate"])
        return result.candidates[index]

    def index_ticks(self, index: int) -> dict:
        """Where candidate ``index`` says the lines are, on the pattern's axis.

        The overlay behind ``src/rietx/indexing/CLAUDE.md``'s reading rule for
        ``predicted_but_absent`` — "this cell predicts lines the pattern lacks",
        never "this cell is too big" — which is a claim about *positions* and
        was until now servable only as a count.  One
        :func:`~rietx.crystallography.symmetry.generate_reflections` call per
        emission line over the measured 2θ range: no fit, nothing stored, and
        deliberately not a field on
        :class:`~rietx.schemas.indexing.CellCandidate`, which it would grow by
        hundreds of floats per candidate for one consumer.

        Three decisions, each of which puts the lines off the peaks they exist
        to be compared with if it goes the other way.

        **No instrument zero shift.**  ``RefinementResult.ticks`` adds
        ``instrument.zero_shift`` and the geometry's own position shift
        (``CompiledModel.apparent_two_theta``, WP-1908) because a compiled
        model's Bragg positions live in the corrected frame.  A candidate's
        do not: indexing fits the
        metric to the peak list's *raw* 2θ, so the cell already reproduces
        observed positions and adding the instrument's shift would count it
        twice.

        **The candidate's own shift template, inverted.**
        :func:`~rietx.indexing.qspace.refine_candidate` fits the metric to
        ``2θ_obs − c·T(θ)``, so landing back on the observed axis means adding
        ``c·T`` on.  ``T`` is evaluated at the Bragg position rather than at the
        observed one the fit used, which differ by ``c²·dT/d2θ`` — under 2e-5° at
        the 0.05° scale of
        :data:`~rietx.indexing.engines.DEFAULT_UNKNOWN_SHIFT_DEG`, four orders
        below the narrowest peak this package fits.  Where no template was asked
        for there is nothing to add: ``shift_coefficient`` is 0.0 by
        construction, the search having widened its *tolerance* instead
        (``INDEX_SHIFT_ALLOWANCE``).

        **The lattice group, not a space group.**  The symbol is
        :func:`~rietx.indexing.workflow.structure_from_candidate`'s, quoted
        rather than restated, so what is drawn is what the Pawley validation
        was scored against: an absence-free group hides nothing, and a group
        carrying reflection conditions would excuse exactly the phantoms an
        oversized cell is caught by.

        One enumeration **per emission line**, unlike ``compile_model``, which
        needs a single shared hkl list because its windows and FCJ node counts
        are indexed by (line, reflection).  Nothing here is indexed that way, so
        each line gets exactly the reflections that reach the range at its own λ
        and that function's min-λ/max-λ frame translation is not restated.

        **``absent`` is indices into these arrays, never positions** (WP-2329).
        The candidate check reports its absent lines in its own frame, about
        0.011° from these ticks on fluorapatite, so each is found by the
        reflection it is (``PawleyValidation.predicted_but_absent_hkl``):
        the primary line's tick in that reflection's orbit
        (:func:`_absent_ticks`).  ``None`` where the candidate was never
        checked or its check recorded no hkl.

        Not behind the 409: a read, like ``index_result`` beside it.
        """
        import numpy as np

        from ..crystallography.symmetry import _sorted_with_ties, generate_reflections
        from ..indexing.engines import (
            MAX_PREDICTED_REFLECTIONS,
            predicted_reflection_count,
        )
        from ..indexing.pairs import shift_template
        from ..indexing.workflow import structure_from_candidate

        p = self._need_project()
        with self._cond:
            result = self._index_result
        if result is None:
            raise GuiError("no indexing result to draw; POST /api/index first",
                           code="NO_INDEX_RESULT", status=409)
        candidate = self._candidate_number(result, index)
        cell = tuple(float(v) for v in candidate.cell)
        try:
            symbol = structure_from_candidate(candidate).phases[0].space_group
        except (ValueError, RuntimeError) as exc:
            # ``index_adopt`` catches the same pair around the same call: a
            # lattice group gemmi will not build is a fact about the candidate,
            # and every refusal on this surface is an envelope rather than a
            # traceback
            raise GuiError(str(exc), where=["candidate"]) from None

        tt_all = np.asarray(p.data.two_theta, dtype=float)
        lo, hi = float(np.min(tt_all)), float(np.max(tt_all))
        lams = [line.wavelength.value
                for line in p.refinement.instrument.source.lines]

        positions: list = []
        hkls: list = []
        lines: list = []
        for il, lam in enumerate(lams):
            # the crash guard, before every reach for the generator (engines.py).
            # A candidate is bounded by the search that found it, but the range
            # here is the *measured* one, which can be wider than the fitted one
            # the search enumerated over.
            if predicted_reflection_count(cell, lam, hi) > MAX_PREDICTED_REFLECTIONS:
                raise GuiError(
                    f"candidate {index} (a={cell[0]:.4g}, b={cell[1]:.4g}, "
                    f"c={cell[2]:.4g} Å) would enumerate more than "
                    f"{MAX_PREDICTED_REFLECTIONS:.0e} reflections at "
                    f"λ={lam:g} Å over {lo:g}-{hi:g}° 2θ",
                    code="INDEX_CELL_TOO_LARGE", status=409, where=["candidate"])
            refl = generate_reflections(symbol, cell, lam,
                                        two_theta_max=hi, two_theta_min=lo)
            tt = refl.two_theta(cell, lam)
            if candidate.shift_template:
                tt = tt + candidate.shift_coefficient * shift_template(
                    candidate.shift_template, tt)
            keep = np.isfinite(tt) & (tt >= lo) & (tt <= hi)
            positions.append(tt[keep])
            hkls.append(np.asarray(refl.hkl)[keep])
            lines.append(np.full(int(keep.sum()), il, dtype=np.int64))

        tt = np.concatenate(positions) if positions else np.zeros(0)
        hkl = (np.concatenate(hkls) if positions
               else np.zeros((0, 3), dtype=np.int64))
        line = (np.concatenate(lines) if positions
                else np.zeros(0, dtype=np.int64))
        shown, order = _sorted_with_ties(tt)
        n_total = int(len(order))
        if n_total > MAX_CANDIDATE_TICKS:
            # Thinned by **rank**, so a dense stretch keeps proportionally more
            # lines than a sparse one — density in 2θ is what this picture is
            # read for, and ``n_total`` beside it is the half that keeps the
            # thinning from reading as coverage.
            #
            # Evenly over the ranks rather than every k-th: at 2001 lines the
            # stride is 2 and half the budget goes unspent for one line over.
            # ``unique`` because the rounding can land twice on one rank when
            # the spacing is barely over 1, and a line drawn twice is a lie
            # about the count as surely as a dropped one.
            picks = np.unique(np.linspace(
                0, n_total - 1, MAX_CANDIDATE_TICKS).round().astype(np.int64))
            shown, order = shown[picks], order[picks]
        return {
            "candidate": index,
            "space_group": symbol,
            "two_theta": [round(float(v), 4) for v in shown],
            "hkl": [[int(h) for h in row] for row in hkl[order]],
            "line": [int(v) for v in line[order]],
            "absent": _absent_ticks(candidate, symbol, hkl[order], line[order]),
            "n_total": n_total,
            "n_returned": int(len(order)),
            # what was added to the Bragg positions to land them on the observed
            # axis: a drawn line is the cell's, plus this, and nothing else
            "shift_template": candidate.shift_template,
            "shift_coefficient": float(candidate.shift_coefficient),
        }

    def _extinction_candidate(self, body: dict):
        """Validate and fetch the candidate an extinction screen is asked of."""
        with self._cond:
            result = self._index_result
        if result is None:
            raise GuiError("no indexing result to screen; POST /api/index "
                           "first", code="NO_INDEX_RESULT", status=409)
        if body.get("candidate") is None:
            raise GuiError("'candidate' is required", where=["candidate"])
        return self._candidate_number(
            result, self._peak_number(body, "candidate", int))

    def index_extinction(self) -> dict:
        """The last extinction screen — ranked classes, never one space group.

        The ranking is served and no class is marked as rietx's pick (Yue,
        2026-12-22, WP-2007).  Every row lists *every* space group in its
        class — the one place the singleton is unmeasurable rather than
        merely unsupported (WP-1025).
        """
        self._need_project()
        with self._cond:
            entry = self._extinction
            busy = (self._state != "idle"
                    and self._run.get("kind") == "extinction")
        if entry is None:
            raise GuiError(
                "an extinction screen is in flight; follow /api/events"
                if busy else
                "no extinction screen has run; POST /api/index/extinction",
                code="NO_EXTINCTION_RESULT", status=409)
        screen = entry["screen"]
        return {"result": screen.model_dump(mode="json"),
                "candidate": entry["candidate"],
                "running": busy}

    def index_adopt(self, body: dict) -> dict:
        """Adopt one candidate cell as the model, any candidate the person
        chooses.

        Yue ruled on 2026-11-08 (WP-2124, option B) that a person may adopt
        any candidate, on WP-1043's ground: give them all the evidence and let
        the user, human or machine, be the judge.  That reverses WP-1027's
        gate here.  The node's label carries the candidate's grade, its
        caveats, and any ambiguity or tie at ``high``.  Adoption is
        a model edit (``Refinement.edit`` → one ``edit_model`` node, no new
        NodeKind): the structure becomes WP-1024's single-phase Le Bail scaffold
        (absence-free lattice group unless a ``space_group`` from the extinction
        screen is given, one dummy atom), fitted without a structure, since a
        Rietveld fit over a dummy atom is not a thing to offer.  ``mode`` names
        how, ``"pawley"`` (the default) or ``"lebail"``: the maintainer ruled
        Pawley the structure-free default on 2026-11-23 (WP-2240), and WP-2062
        moved this route's default to it.

        Pawley is marked on the phase and leaves the document's mode at
        ``"rietveld"`` (WP-2393), so undoing an Adopt gives back a project that
        fits as it did.  A project in the old whole-fit Pawley mode is
        converted first, as :meth:`structure_method` converts it.  Le Bail has
        no mark, so it sets the document's mode.
        """
        self._require_idle()
        p = self._need_project()
        with self._cond:
            result = self._index_result
        if result is None:
            raise GuiError("no indexing result to adopt from; POST /api/index",
                           code="NO_INDEX_RESULT", status=409)
        if body.get("candidate") is None:
            raise GuiError("'candidate' is required", where=["candidate"])
        mode = body.get("mode") or "pawley"
        if mode not in ("lebail", "pawley"):
            raise GuiError(f"mode {mode!r}: a cell adopts in 'lebail' or "
                           "'pawley' mode", where=["mode"])
        index = self._peak_number(body, "candidate", int)
        candidate = self._candidate_number(result, index)
        from ..indexing.workflow import structure_from_candidate

        space_group = body.get("space_group") or None
        try:
            structure = structure_from_candidate(
                candidate, space_group=space_group,
                name=str(body.get("name") or "indexed"))
        except (ValueError, RuntimeError) as exc:
            raise GuiError(str(exc), where=["space_group"]) from None
        a, b, c = candidate.cell[:3]
        label = (f"adopted indexed cell {a:.4f} {b:.4f} {c:.4f} Å "
                 f"({candidate.system}, {space_group or candidate.lattice_group})"
                 f"; {_adoption_note(result, candidate)}")
        ref = p.refinement
        was, had = self._method_now(p), p._settings_in_force()
        convert = mode == "pawley" and method_mod.unconverted(ref.structure, p.doc.mode)
        if mode == "pawley":
            structure = method_mod.marked(structure, "pawley")

        def apply(r) -> str | None:
            if convert:
                _edit_on(r, structure=method_mod.marked(r.structure, "pawley"),
                         label=_CONVERTED)
            return _edit_on(r, structure=structure, label=label)

        if convert:
            rehearse(ref, apply)
        n = len(p.history)
        node, said = _warned(lambda: apply(ref))
        if convert:
            self._mode_into_model(p, n)
        whole = "rietveld" if mode == "pawley" else mode
        moved = p.doc.mode != whole
        p.doc.mode = whole
        plan = self._plan_follows(p, was)
        if moved and plan is None:
            p.save()
        sg = f", space_group={space_group!r}" if space_group else ""
        sg += f", mode={mode!r}" if "mode" in body else ""
        return {"node_id": node, "mode": mode, "plan": plan, "warnings": said,
                "api_call": f"session.adopt_candidate({index}{sg})",
                "calls": self._followed(p, had),
                **self.structure()}

    # ------------------------------------------------------------------
    # series (WP-1016)
    # ------------------------------------------------------------------
    def series(self) -> dict:
        """The staged series, its chain settings, and the protocol it inherits.

        Answers before any file is staged — an empty list plus the defaults *is*
        the empty state, and a client needs the ``choices``/``carry_help`` arms to
        draw the editor at all.  Needs a project, because the protocol it reports
        (mode, plan, limits, exclusions) is the project's.
        """
        p = self._need_project()
        plan = self._effective_plan()
        with self._cond:
            entry = self._series_run
            busy = self._state != "idle" and self._run.get("kind") == "series"
        preset = self.plan()["preset"]
        payload = series_mod.setup_payload(
            self._series, running=busy, has_result=entry is not None,
            mode=p.doc.mode, plan_preset=preset,
            n_stages=len(plan.stages))
        # the 2θ range and excluded regions every member is fitted under are
        # the project's (gui/CLAUDE.md § Series), quoted beside the protocol
        payload["protocol"] = {
            **payload["protocol"],
            "limits": list(p.doc.two_theta_limits) if p.doc.two_theta_limits else None,
            "excluded_regions": [list(r) for r in p.doc.excluded_regions],
            # the plan as the Console's line for the run passes it
            "plan_arg": "p.doc.plan" if p.doc.plan is not None else json.dumps(preset)}
        # what each pattern refines, by group (WP-2243 task 10): the paths the
        # plan's stages free, asked of the table a fit builds (WP-2430)
        payload["refined"] = series_mod.refined_groups(
            p.parameters(), [ph.name for ph in p.refinement.structure.phases],
            {path for stage in self.plan_resolve()["stages"] for path in stage["frees"]},
            self._series.held)
        # a held glob this model has no parameter for, which the run drops
        payload["held_unmatched"] = self._series_held(p)[1]
        return {**payload, "first_fit": self._first_fit_payload(p, preset),
                "starts_from": self._series_start(p),
                "agreement": self._series_agreement(p),
                "header_withheld": self._header_note(),
                # the staged list or walk is not the one the last run used
                # (WP-2376), compared as ``series.walk_key`` says, so it holds
                # across a reopen; ``None`` with no run to compare with
                "changed_since_run": (None if entry is None else
                                      series_mod.walk_key(self._series)
                                      != entry["walk"]),
                # why the series saved in the project was not brought back
                # whole, or ``None`` when it was or none was saved
                "saved_note": self._series_note}

    def _series_start(self, p: Project) -> dict:
        """What the First fit starts from, and a series with no first fit
        (WP-2430): the project's model as it stands.

        ``rwp`` is the last fit's on the way to the head, ``None`` before any,
        and ``changed`` says a value or the model moved since, so that fit no
        longer describes the start.  ``ties``, ``variables`` and ``fixed`` count
        what comes along beside the values: the user's ties and named
        variables (:func:`rietx.sequential._constraints_of`), and the values
        set not to refine.
        """
        ref = p.refinement
        tree, rows = ref.history, p.parameters()
        fit = tree._fit_behind(ref._head_id)
        last = fit or next((n for n in reversed(tree.lineage(ref._head_id))
                            if n.metrics.statistics is not None), None)
        return {"pattern": Path(p.doc.patterns[0].filename).stem,
                "rwp": None if last is None else last.metrics.statistics.rwp,
                "changed": last is not None and fit is None,
                "ties": sum(r.tie is not None and r.tie.user for r in rows),
                "variables": len(ref._variables),
                "fixed": sum(r.vary is False and r.tie is None and not r.locked
                             for r in rows)}

    def _series_held(self, p: Project) -> tuple[list[str], list[str]]:
        """The staged held globs the run declares, and those it drops.

        A glob matching no parameter of the working model (an unticked group
        of a phase since deleted) is dropped rather than passed, since the
        series call raises on an unknown literal path and one stale glob
        would refuse the whole run.  A glob every parameter of which is tied
        is dropped for the same reason: a tied value moves with its source and
        cannot be held.  :meth:`series` names the dropped ones
        (``held_unmatched``), so the call the Console shows is the one made.
        """
        paths = [row.path for row in p.parameters() if row.tie is None]
        kept, dropped = [], []
        for glob in self._series.held:
            (kept if any(fnmatchcase(q, glob) for q in paths) else dropped).append(glob)
        return kept, dropped

    def _series_agreement(self, p: Project) -> dict | None:
        """Where the staged members disagree on 2θ range, step or wavelength,
        the 2θ range every member covers, and the members no fit can use
        (WP-2243 task 11).

        A check before the run, reporting and refusing nothing: each member is
        fitted on its own, so a series of mixed steps still runs, but a member
        from another instrument or another scan setting is the likeliest wrong
        file in a list of thirty.  Each fact is an identity read off the
        member as read: its first and last 2θ, the median of its 2θ steps,
        and the wavelength its file states (``PatternData.metadata``, which a
        file stating none leaves out, so it disagrees with nothing).  Values
        are compared at 1e-6, which separates only float representations of
        one number.  ``common_range`` is the 2θ every member covers, ``None``
        where two members share none.

        ``unusable`` names each member with nothing the fit can use, and why:
        ``"range"`` where fewer than the 10 channels ``compile_model`` requires
        are left once the project's 2θ range, excluded regions and the σ rule
        apply, ``"counts"`` where every channel left reads zero.  Either fit
        fails on every rung, and the run reports it only after it ends
        (measured 2026-12-03, WP-2243 Q7).  The second is refused before any
        solve by :func:`rietx.schemas.pattern.require_counts` (WP-2334).
        No threshold of its own: which channels a run fits is
        :func:`rietx.project.fitted_mask`'s answer, asked of the member with
        the project's regions added as ``series.read_members`` adds them, and
        the floor is ``model.forward.compile_model``'s "fewer than 10 points
        remain in the fit range".
        ``None`` with fewer than two members.
        """
        import numpy as np

        from ..project import fitted_mask

        members = self._series.members
        if len(members) < 2:
            return None
        limits = tuple(p.doc.two_theta_limits) if p.doc.two_theta_limits else None
        regions = [tuple(r) for r in p.doc.excluded_regions]
        rows, unusable = [], []
        for i, m in enumerate(members):
            d = self._series_read(m)
            tt = np.sort(np.asarray(d.x(), dtype=np.float64))
            rows.append({
                "range": (round(float(tt[0]), 6), round(float(tt[-1]), 6)),
                "step": round(float(np.median(np.diff(tt))), 6) if tt.size > 1 else None,
                "wavelength": d.metadata.get("wavelength")})
            run = d.model_copy(update={"excluded_regions": list(d.excluded_regions) + [
                r for r in regions if r not in d.excluded_regions]})
            keep = fitted_mask(run, limits)
            # compile_model's floor: below it every rung fails as "fewer than
            # 10 points remain in the fit range"
            if int(keep.sum()) < 10:
                unusable.append({"pattern": i, "why": "range"})
            elif not np.any(np.asarray(run.y())[keep]):
                unusable.append({"pattern": i, "why": "counts"})
        differs = []
        for what in ("range", "step", "wavelength"):
            groups: dict[Any, list[int]] = {}
            for i, r in enumerate(rows):
                v = r[what]
                if what == "wavelength" and v is not None:
                    try:
                        v = round(float(v), 6)
                    except ValueError:
                        pass
                if v is not None:
                    groups.setdefault(v, []).append(i)
            if len(groups) > 1:
                differs.append({"what": what, "values": [
                    {"value": list(v) if isinstance(v, tuple) else v, "patterns": ix}
                    for v, ix in sorted(groups.items(), key=lambda g: -len(g[1]))]})
        lo = max(r["range"][0] for r in rows)
        hi = min(r["range"][1] for r in rows)
        return {"differs": differs, "common_range": [lo, hi] if lo < hi else None,
                "unusable": unusable}

    def _first_fit_payload(self, p: Project, preset: str | None) -> dict:
        """What the First fit step shows (WP-2243 task 9): where the walk
        starts, what it would be fitted with, and the fit held, if any.

        ``own`` says whether the walk's first pattern is the project's own
        pattern (the same 2θ and counts), the one case where refining it in
        the Refinement workflow refines that pattern.  ``fit.stale`` is
        ``"pattern"`` once the walk starts at another pattern, ``"model"``
        once the project's model has moved since the fit, ``"settings"`` once
        its mode, plan, 2θ limits or excluded regions have, and ``"rejected"``
        for a fit the chain would read no value from; a stale fit seeds no
        series.
        """
        from ..history.store import fingerprint

        setup = self._series
        at = _walk_start(setup) if setup.members else None
        own = False
        if at is not None:
            mine = self._series_read(setup.members[at])
            own = (fingerprint(mine.x(), mine.intensity)
                   == fingerprint(p.data.x(), p.data.intensity))
        first, stale = self._first_fit_state(p)
        fit = None
        if first is not None:
            res = first["result"]
            fit = {"index": first["index"], "label": first["label"],
                   "x": first["x"], "status": res.status,
                   "rwp": res.statistics.rwp, "gof": res.statistics.gof,
                   "iterations": sum(s.n_iterations for s in res.stages),
                   "warnings": sum(d.level in ("warning", "error")
                                   for d in res.diagnostics),
                   "stale": stale}
        info = PLAN_INFO.get(preset) if preset else None
        return {"at": at, "own": own,
                "phases": [ph.name for ph in p.refinement.structure.phases],
                "intensities": [ph.intensities
                                for ph in p.refinement.structure.phases],
                "plan": None if info is None else info.title,
                "limits": (list(p.doc.two_theta_limits)
                           if p.doc.two_theta_limits else None),
                "fit": fit}

    def _first_fit_state(self, p: Project) -> tuple[dict | None, str | None]:
        """The held first fit, and why it no longer applies (``None`` when it does).

        It applies while the walk still starts at its pattern, read with the
        same options, and the project's model is where the fit started from:
        an edit made since in Refinement would otherwise be dropped silently
        by a series seeded from the older fit.  The project's settings
        (``"settings"``: mode, plan, 2θ limits, excluded regions) are where
        the fit read them, since they live in ``project.json`` and move no
        history head, and the step would otherwise show a fit under settings
        it was not made with.  A fit the chain would read no value from
        (``"rejected"``: it diverged or carries an ``error``-level code,
        or fits no better than the background alone,
        :func:`rietx.schemas.sequential._passed_over`) seeds nothing either, as
        a series seeds no successor from one.
        """
        from ..schemas.sequential import _passed_over

        with self._cond:
            first = self._series_first
        if first is None:
            return None, None
        setup = self._series
        if (not setup.members
                or first["key"] != _member_key(setup.members[_walk_start(setup)])):
            return first, "pattern"
        if first["head"] != p.refinement._head_id:
            return first, "model"
        if first["settings"] != _fit_settings(p.doc):
            return first, "settings"
        if _passed_over(first["result"]):
            return first, "rejected"
        return first, None

    def _series_read(self, member):
        """A staged member's pattern, read once while it stays staged.

        A member brought back from the saved series (WP-2376) is checked
        against the fingerprint it was saved with on this first read, as
        ``Project.open`` checks the project's own pattern: the same bytes
        parsed to other numbers are a reader change, said loudly.
        """
        from ..history.store import fingerprint

        key = _member_key(member)
        data = self._series_reads.get(key)
        if data is None:
            data = read_upload(self.uploads.get(member.token, "pattern"),
                               member.options)[0]
            expected = self._series_fp.get(key)
            actual = fingerprint(data.x(), data.intensity)
            if expected is not None and actual != expected:
                raise GuiError(
                    f"{member.filename} reads differently in this version of "
                    "rietx. Its bytes are as saved. The pattern reader has "
                    f"changed. It was read with {member.reader!r} and options "
                    f"{member.options}.",
                    code="SERIES_READER_CHANGED", status=409, where=["patterns"])
            self._series_reads[key] = data
        return data

    # -- the saved series (WP-2376) ------------------------------------
    def _series_stored(self, p: Project, setup) -> list:
        """The staged members as a saved series names them, their files
        copied into the project's ``series/data/`` where they are not yet.

        Refused where the saved series is another major version's: that
        series is another build's to change (``series_store``'s docstring).
        """
        from ..history.store import fingerprint
        from ..schemas.project import DataRef

        if series_store.foreign_version(p.path):
            raise GuiError(
                "Another version of rietx saved the series in this project. "
                "This version leaves that series unchanged. Open the project "
                "in that version to change it.", code="SERIES_FOREIGN",
                status=409, where=["patterns"])
        files = series_store.store_files(
            p.path, [(self.uploads.get(m.token, "pattern").path, m.filename,
                      m.sha256) for m in setup.members])
        out = []
        for m, name in zip(setup.members, files, strict=True):
            data = self._series_read(m)
            out.append(series_store.StoredMember(
                label=m.label, x=m.x, data=DataRef(
                    filename=name, sha256=m.sha256,
                    fingerprint=fingerprint(data.x(), data.intensity),
                    reader=m.reader, options=dict(m.options),
                    n_points=m.n_points,
                    two_theta_range=tuple(m.two_theta_range),
                    has_sigma=m.has_sigma)))
        return out

    def _series_save(self, p: Project, setup) -> None:
        """Write the staged list and walk as ``series.json`` (WP-2376).

        On the verb, as every GUI setting is (gui/CLAUDE.md § Server and
        wire), so closing the project loses nothing.  An empty list with the
        default walk writes nothing where nothing was saved, so a project
        whose series panel was only looked at gains no folder.
        """
        if (not setup.members and not series_store.series_dir(p.path).exists()
                and series_mod.walk_key(setup)
                == series_mod.walk_key(series_mod.SeriesSetup())):
            return
        try:
            members = self._series_stored(p, setup)
            series_store.write_setup(p.path, series_store.SeriesDoc(
                members=members, x_label=setup.x_label, carry=list(setup.carry),
                refit=setup.refit, direction=setup.direction,
                held=list(setup.held)))
        except OSError as exc:
            raise GuiError(f"The series could not be saved in the project ({exc}).",
                           code="SERIES_NOT_SAVED", status=500,
                           where=["patterns"]) from None

    def _series_run_doc(self, p: Project, setup, plan, limits, *,
                        first_fit: bool):
        """``run.json`` for a run about to start: the list and walk it takes,
        and the project protocol it is fitted under (WP-2376)."""
        from ..schemas.plan import PlanSpec

        return series_store.RunDoc(
            members=self._series_stored(p, setup), x_label=setup.x_label,
            carry=list(setup.carry), refit=setup.refit,
            direction=setup.direction, held=list(setup.held),
            plan=PlanSpec.from_plan(plan), mode=p.doc.mode,
            two_theta_limits=limits,
            excluded_regions=[tuple(r) for r in p.doc.excluded_regions],
            first_fit=first_fit)

    def _series_restore(self, p: Project) -> None:
        """Bring back the series saved in the project: the list, then the
        last run's answer (WP-2376).

        Each part that does not read is left on disk and named in
        ``_series_note``, which :meth:`series` serves.  The list comes back
        without an answer that does not read; an answer never comes back
        without its list.  The member files are registered in place
        (``UploadStore.adopt``), one token per file, so the staged list and
        the run's list name one file by one token and compare as the same
        member.  Nothing is parsed here: a member is read on first use, and
        its fingerprint checked then (:meth:`_series_read`).
        """
        from ..sequential import _series_paths

        tokens: dict[Path, Any] = {}
        prints: dict[tuple, str] = {}

        def staged(stored):
            path = series_store.member_path(p.path, stored)
            upload = tokens.get(path)
            if upload is None:
                upload = tokens[path] = self.uploads.adopt(
                    "pattern", path, stored.data.sha256)
            member = series_mod.SeriesMember(
                token=upload.token, path=path, filename=upload.filename,
                label=stored.label, x=stored.x, reader=stored.data.reader,
                options=dict(stored.data.options), n_points=stored.data.n_points,
                two_theta_range=tuple(stored.data.two_theta_range),
                has_sigma=stored.data.has_sigma, sha256=stored.data.sha256)
            prints[_member_key(member)] = stored.data.fingerprint
            return member

        def setup_of(doc):
            return series_mod.SeriesSetup(
                members=[staged(m) for m in doc.members], carry=list(doc.carry),
                refit=doc.refit, direction=doc.direction, x_label=doc.x_label,
                held=list(doc.held))

        def why(exc: Exception) -> str:
            # a refusal is already its sentence; a disk error is named as one
            if isinstance(exc, series_store.StoredSeriesRefused):
                return str(exc)
            name = getattr(exc, "filename", None)
            return (f"Its file {Path(name).name} could not be opened." if name
                    else "Its files could not be opened.")

        # short sentences of one clause each (Yue, 2026-12-17: "It's easier
        # to read short sentences than long sentences with lots of clauses.")
        notes, setup, run, saved = [], series_mod.SeriesSetup(), None, None
        notes_after: list[str] = []
        try:
            doc = series_store.read_setup(p.path)
            if doc is not None:
                setup = setup_of(doc)
                lost = self._series_on_labels(doc, setup, p.refinement.structure)
                if lost:
                    notes_after.append(
                        f"The saved series carried or held {', '.join(lost)}. That "
                        "counted atoms by their place and reached none. It is left out.")
                if not p.read_only and _counts_atoms(doc):
                    read = doc.model_copy(update={
                        "format_version": series_store.SERIES_FORMAT_VERSION,
                        "carry": list(setup.carry), "held": list(setup.held)})
                    p.history._before_append.append(
                        lambda: self._series_rewrite(p, doc, read))
        except (series_store.StoredSeriesRefused, OSError) as exc:
            notes.append(f"The saved series could not be read. {why(exc)} The rest "
                         "of the project is open. The series files stay on disk "
                         "unchanged.")
        # a refused list refuses the series whole (WP-2376 § The stored
        # format): its answer stays on disk unread, so every view shows what
        # an empty list shows, as in a project with no series
        if not notes:
            try:
                saved = series_store.read_answer(p.path)
            except (series_store.StoredSeriesRefused, OSError) as exc:
                notes.append(f"The last run's answer could not be read. {why(exc)} "
                             "The patterns and the rest of the project are open. "
                             "The answer's files stay on disk unchanged.")
        if saved is not None:
            run_doc, result, backward = saved
            ran = setup_of(run_doc)
            run = {"runner": None, "root": Path(p.path), "result": result,
                   "backward": backward, "walk": None,
                   "members": [m.as_dict() for m in ran.members],
                   "data": _SavedReads(self, ran.members, run_doc.excluded_regions),
                   "first_fit": run_doc.first_fit,
                   "limits": (tuple(run_doc.two_theta_limits)
                              if run_doc.two_theta_limits else None),
                   "relative": frozenset(), "angles": frozenset(),
                   "trees": {}, "replayed": {}}
            models = p.refinement.structure
            # the paths the fences skipped, taken from a saved fit's models:
            # they depend on the model's shape, which a chain never changes
            for k, row in enumerate(result.entries):
                tree = self._series_tree(run, k)
                if tree is not None:
                    state = tree[row.node_id].state
                    models = state.structure
                    run["relative"], run["angles"] = (
                        # and as an answer saved before labels spells them
                        paths | {_atom_paths.as_saved(p, state.structure.phases)
                                 for p in paths} for paths in _series_paths(state.structure, state.instrument)[:2])
                    break
            # a run counted the atoms of the models it fitted
            self._series_on_labels(run_doc, ran, models)
            run["walk"] = series_mod.walk_key(ran)
        notes += notes_after
        with self._cond:
            self._series = setup
            self._series_run = run
            self._series_fp = prints
            self._series_note = " ".join(notes) or None

    @staticmethod
    def _series_on_labels(doc, setup, structure) -> list[str]:
        """Read ``setup``'s carried and held paths onto the labels of ``structure``
        where ``doc`` counted its atoms (WP-2140); returns what reached none."""
        lost: list[str] = []
        if _counts_atoms(doc):
            count = AtomNumbering([ph.atoms for ph in structure.phases])
            for name in ("carry", "held"):
                setattr(setup, name, count.globs(getattr(setup, name), places=True, lost=lost))
        return list(dict.fromkeys(lost))

    @staticmethod
    def _series_rewrite(p: Project, doc, read) -> None:
        """Write a ``series.json`` that counted atoms as it was ``read``, before
        the project's next step can reorder them, unless it was saved since
        (WP-2140; ``Project._write_as_read``'s reason)."""
        try:
            now = series_store.read_setup(p.path)
        except series_store.StoredSeriesRefused:
            return
        if now == doc:
            series_store.write_setup(p.path, read)

    def _series_tree(self, entry: dict, k: int):
        """Entry ``k``'s history tree: the run's own in the session that ran
        it, else its saved log (``series_store.load_tree``)."""
        runner = entry["runner"]
        if runner is not None:
            return runner.trees_[k] if k < len(runner.trees_) else None
        trees = entry["trees"]
        if k not in trees:
            row = entry["result"].entries[k]
            try:
                trees[k] = series_store.load_tree(entry["root"], row.label,
                                                  row.node_id)
            except (OSError, ValueError):
                # a log that does not read is a pattern without curves, as
                # a pattern the run kept no tree for is
                trees[k] = None
        return trees[k]

    def _series_count(self, entry: dict) -> int:
        """How many entries the run kept a fit for."""
        runner = entry["runner"]
        return (len(runner.results_) if runner is not None
                else len(entry["result"].entries))

    def _series_fit(self, entry: dict, k: int):
        """Entry ``k``'s full result, curves included, or ``None``.

        The run's own in the session that ran it.  For a saved series the
        curves are not stored (the maintainer's ruling of 2026-12-16), so
        the entry's node is replayed from its log against its pattern, read
        as the run read it (``refine.replay``, about 0.1 s a pattern), and
        kept for the session.
        """
        from ..refine import replay

        runner = entry["runner"]
        if runner is not None:
            return runner.results_[k] if k < len(runner.results_) else None
        cache = entry["replayed"]
        if k not in cache:
            row = entry["result"].entries[k]
            tree = self._series_tree(entry, k)
            try:
                res = (None if tree is None
                       else replay(tree, row.node_id, entry["data"][row.index]))
            except ValueError as exc:
                # once: after it the pattern is one without curves
                with self._cond:
                    cache[k] = None
                raise GuiError(f"The saved fit of {row.label} could not be "
                               f"recomputed ({exc}).", code="NO_RESULT",
                               status=409) from None
            with self._cond:
                cache[k] = res
        return cache[k]

    def _series_has_curves(self, entry: dict) -> list[bool]:
        """Per entry, whether its curves can be drawn: held by the run, or
        replayable from a saved log."""
        runner = entry["runner"]
        if runner is not None:
            return [bool(r.x().size) for r in runner.results_]
        folder = series_store.history_dir(entry["root"])
        return [row.node_id is not None and (folder / f"{row.label}.jsonl").is_file()
                for row in entry["result"].entries]

    def series_put(self, body: dict) -> dict:
        """Replace the staged list and/or the chain settings.

        A whole-list PUT rather than add/remove/reorder verbs: the order *is* the
        series, so every edit a panel makes is "here is the series now", and one
        round trip cannot leave the server holding an order nobody chose.  Every
        file is read here (:func:`series.members_from`), which is WP-1014's
        two-phase property at N files — a file that does not parse is a message
        about that file rather than a chain that dies half way through.

        Idle-gated: the settings are what the next run will be *called* with.

        ``warnings`` lists each ``carry`` pattern that matches no parameter of
        the working model, in the words the run would warn them, without the
        run's ``refine_sequential:`` prefix, since no call is echoed beside
        them (``sequential._carry_findings``, WP-2303).  It is judged when a PUT
        sends ``carry``, since the run warns only on the server's stderr; a
        PUT without ``carry`` answers an empty list.
        """
        from ..sequential import _carry_findings

        self._require_idle()
        p = self._need_project()
        unknown = set(body) - {"patterns", "carry", "refit", "direction", "x_label",
                               "held"}
        if unknown:
            raise GuiError(f"unknown series setting(s): {sorted(unknown)}; the "
                           "mode, plan, limits and excluded regions are the "
                           "project's and are set through its own verbs",
                           where=sorted(unknown))
        setup = self._series
        carry = body.get("carry", setup.carry)
        refit = body.get("refit", setup.refit)
        direction = body.get("direction", setup.direction)
        held = body.get("held", setup.held)
        try:
            series_mod.check_settings(carry, refit, direction, held)
            members = (series_mod.members_from(body["patterns"], self.uploads,
                                              setup.members)
                       if "patterns" in body else setup.members)
        except UploadRefused as exc:
            raise _refused(exc, ["patterns"]) from None
        except series_mod.SeriesRefused as exc:
            # the field, not the request: a form highlights what to retype
            raise GuiError(str(exc), where=[exc.where]) from None
        said = (_carry_findings(p.refinement.structure, p.refinement.instrument,
                                [str(g) for g in carry]) if "carry" in body else [])
        members, x_label = self._header_coordinates(
            list(members), setup, str(body.get("x_label", setup.x_label) or "index"))
        staged = series_mod.SeriesSetup(
            members=members, carry=[str(g) for g in carry], refit=refit,
            direction=direction, x_label=x_label, held=[str(g) for g in held])
        # saved on the verb (WP-2376), before the session takes it, so the
        # list the page shows is never one the project lacks
        self._series_save(p, staged)
        self._series = staged
        return {**self.series(), "warnings": said}

    def _header_coordinates(self, members: list, setup, x_label: str) -> tuple[list, str]:
        """A newly staged file's coordinate from its header, where the reader
        found one and it varies over the series (WP-2243 task 11, Q11).

        The quantity is any row of :data:`HEADER_COORDINATES`, never a key
        spelled here, so a temperature is one coordinate among the others a
        series may run along.  A file takes its header's value only where the
        values the staged files' headers state are not all one number:
        GSAS-II's test for showing a sample parameter in its sequential table
        (``GSASIIseqGUI.py:GetSampleParms``, 5.8.4, any difference from the
        first value).  A header that states one setpoint for a whole
        isothermal series would otherwise pile every pattern onto one x.  A
        file whose fill was withheld that way is recorded in
        ``_series_withheld``, so :meth:`series` can say so, and takes its
        value once a later file makes the headers differ.  An axis already
        named for the header's quantity fills on one value too, since the
        series already runs along it (the other files took theirs while the
        headers differed); an axis named for anything else takes no header
        value, so a temperature never lands on a voltage axis.

        Only a file staged by this PUT, or one withheld earlier, and arriving
        without a coordinate is filled, so a value typed over it or cleared
        later stays as the person left it.  The axis, still at its default
        ``"index"``, is then named for what the header measured.  The value
        lands in the list the answer carries, so the Patterns table shows it
        as a typed one, to keep or retype.
        """
        import dataclasses

        staged = {_member_key(m) for m in setup.members}
        keys = [_member_key(m) for m in members]
        bare = {keys[k] for k, m in enumerate(members) if m.x is None}
        withheld = {k: v for k, v in self._series_withheld.items() if k in bare}
        open_ = [k for k, m in enumerate(members)
                 if m.x is None and (keys[k] not in staged or keys[k] in withheld)]
        for meta, axis in HEADER_COORDINATES.items():
            if x_label not in (series_mod.DEFAULTS["x_label"], axis):
                continue
            stated: dict[int, float] = {}
            for k, m in enumerate(members):
                value = self._series_read(m).metadata.get(meta)
                if value is not None:
                    stated[k] = float(value)
            here = [k for k in open_ if k in stated]
            if not here:
                continue
            values = list(stated.values())
            if x_label == axis or any(v != values[0] for v in values[1:]):
                for k in here:
                    members[k] = dataclasses.replace(members[k], x=stated[k])
                    withheld.pop(keys[k], None)
                if x_label == series_mod.DEFAULTS["x_label"]:
                    x_label = axis
            else:
                withheld.update({keys[k]: (axis, stated[k]) for k in here})
            break
        self._series_withheld = withheld
        return members, x_label

    def _header_note(self) -> dict | None:
        """The header coordinate withheld because every staged file states one
        value (:meth:`_header_coordinates`), or ``None``: the axis, the value,
        the rows (from 1) that state it and how many files are staged.  Said
        once there are two files, since a series of one has nothing to vary
        along, and only while the axis is still the default: an axis named for
        another quantity takes no header value, which is a different reason."""
        members = self._series.members
        rows = [i + 1 for i, m in enumerate(members)
                if m.x is None and _member_key(m) in self._series_withheld]
        if len(rows) < 2:
            return None
        axis, value = self._series_withheld[_member_key(members[rows[0] - 1])]
        if self._series.x_label not in (series_mod.DEFAULTS["x_label"], axis):
            return None
        return {"axis": axis, "value": value, "files": len(rows), "rows": rows,
                "staged": len(members)}

    def series_result(self) -> dict:
        """The last series answer: entries, trajectories, and the fences.

        The last run's, in this session or saved in the project's
        ``series/answer`` and brought back when it opened (WP-2376).
        """
        self._need_project()
        with self._cond:
            entry = self._series_run
            busy = self._state != "idle" and self._run.get("kind") == "series"
        if entry is None:
            raise GuiError(
                "a series run is in flight; follow /api/events" if busy
                else "no series has completed in this session yet; stage the "
                     "patterns with PUT /api/series, then POST /api/series/run",
                code="NO_SERIES_RESULT", status=409)
        payload = series_mod.result_payload(
            entry["result"], entry["backward"], running=busy,
            curves=self._series_has_curves(entry),
            relative=entry["relative"], angles=entry["angles"],
            coordinates=[m["x"] for m in entry["members"]])
        # whether the walk's first pattern started from the First fit's models
        # (WP-2243 task 9), which its cold rung alone does not say
        return {**payload, "first_fit": entry.get("first_fit", False)}

    def _series_member_result(self, index: int):
        """The series entry and member ``index``'s result, which has curves, or a refusal."""
        entry = self._series_entry()
        n = self._series_count(entry)
        if not 0 <= index < n:
            raise GuiError(
                f"no series pattern {index}; the run reached {n}",
                code="NOT_FOUND", status=404, where=["index"])
        res = self._series_fit(entry, index)
        if res is None or not res.x().size:
            raise GuiError("this series pattern carries no curves",
                           code="NO_RESULT", status=409)
        return entry, res

    def series_curves(self, index: int) -> Packed:
        """One series member's channels and curves, as :meth:`result_curves` serves the project's.

        Built by :func:`curve_arrays`, so the σ policy is the project plot's
        (CLAUDE.md: every weighted residual divides by ``sig()``).

        The masked channels come from this member's own pattern through
        ``project.fitted_mask``, the one authority, under the limits **this
        run** used and the member's own ``excluded_regions`` as it was read. A
        result carries only the channels ``compile_model`` kept, so without
        them the per-pattern plot would range inside the fit range and the
        protocol would be invisible in a picture of its own output (WP-1033).
        There is no stale arm and no need for one: the mask cannot drift from
        the curves beside it, because a series member cannot be refitted under
        a new protocol without re-running the chain, which replaces the whole
        answer.

        ``index`` is the entry's position, as ``runner.results_`` is kept, and
        the staged member is found by the entry's own ``SeriesEntry.index``:
        a failed pattern has no entry, so past one the two positions differ
        and pairing them would draw one pattern's fit over another's data.
        """
        from ..project import fitted_mask

        entry, res = self._series_member_result(index)
        at = entry["result"].entries[index].index
        data, member = entry["data"][at], entry["members"][at]
        return curve_arrays(
            data.tt(), data.y(), fitted_mask(data, entry["limits"]), res,
            weighted=bool(member["has_sigma"]),
            header={"index": at, "label": member["label"], "x": member["x"]})

    def series_pattern_curves(self, pattern: int, of: str = "run") -> Packed:
        """Series pattern ``pattern``'s channels, by its place in the series,
        with its fit wherever one has landed (WP-2243).

        :meth:`series_curves` serves an entry once the run has ended. The page
        at ``/next`` draws the selected pattern before, during and after a run,
        so this verb addresses the place in a list and says whether the
        pattern was fitted (``fitted`` in the header):

        - ``of="run"``: the list the run in flight is fitting, with each
          reported-chain fit from the moment ``on_result`` hands it over; with
          no run in flight, the last run's list and its entries' fits. A
          pattern the walk has not reached, or that failed, is drawn alone.
          The second walk of ``direction="both"`` keeps no fits
          (:class:`~rietx.sequential.SequentialRefinement`), so a pattern's fit
          is the reported walk's.
        - ``of="staged"``: the list as staged now, read from its file, with no
          fit: after an edit the staged list is not the one any run fitted.

        The σ policy and the mask are :meth:`series_curves`'s.
        """
        from ..project import fitted_mask

        if of not in ("run", "staged"):
            raise GuiError(f'of must be "run" or "staged", not {of!r}',
                           where=["of"])
        p = self._need_project()
        with self._cond:
            live, entry, setup = self._series_live, self._series_run, self._series
            res = None if live is None else live["results"].get(pattern)
        if of == "staged":
            if not 0 <= pattern < len(setup.members):
                raise GuiError(f"no staged series pattern {pattern}; "
                               f"{len(setup.members)} staged",
                               code="NOT_FOUND", status=404, where=["pattern"])
            member = setup.members[pattern]
            with self._cond:
                first = self._series_first
            if (first is not None and pattern == _walk_start(setup)
                    and first["key"] == _member_key(member)):
                # the First fit of this file (task 9), drawn as it was fitted,
                # while the walk starts at it: the step and the selection's
                # subtitle say so for that place alone
                res = first["result"]
                data, limits = first["data"], first["limits"]
                return curve_arrays(
                    data.tt(), data.y(), fitted_mask(data, limits),
                    res if res.two_theta else None,
                    weighted=bool(member.has_sigma),
                    header={"index": pattern, "label": member.label,
                            "x": member.x, "fitted": bool(res.two_theta),
                            "first_fit": True})
            # read as the chain will read it, the project's regions added
            data = series_mod.read_members(
                series_mod.SeriesSetup(members=[member]),
                p.doc.excluded_regions, self._series_read)[0]
            limits = (tuple(p.doc.two_theta_limits)
                      if p.doc.two_theta_limits else None)
            return curve_arrays(
                data.tt(), data.y(), fitted_mask(data, limits), None,
                weighted=bool(member.has_sigma),
                header={"index": pattern, "label": member.label,
                        "x": member.x, "fitted": False})
        if live is None:
            if entry is None:
                raise GuiError("no series has run in this session yet",
                               code="NO_SERIES_RESULT", status=409)
            live = entry
            try:
                res = next((self._series_fit(entry, j) for j, e
                            in enumerate(entry["result"].entries)
                            if e.index == pattern), None)
            except GuiError:
                res = None    # a saved fit that does not replay is drawn alone
        if not 0 <= pattern < len(live["members"]):
            raise GuiError(f"no series pattern {pattern}; the run has "
                           f"{len(live['members'])}", code="NOT_FOUND",
                           status=404, where=["pattern"])
        if res is not None and not res.two_theta:
            res = None
        data, member = live["data"][pattern], live["members"][pattern]
        return curve_arrays(
            data.tt(), data.y(), fitted_mask(data, live["limits"]), res,
            weighted=bool(member["has_sigma"]),
            header={"index": pattern, "label": member["label"],
                    "x": member["x"], "fitted": res is not None})

    def series_map(self) -> Packed:
        """Every staged member's counts and difference on one grid, for the Map graph.

        Answers before any run, from the staged files alone: that is the
        series' pre-visualisation (WP-2243 task 7). The rows are the staged
        list in series order, each file read as the chain would read it, once
        while it stays staged under the same reader options.
        A row carries its fit's difference only while the last run's list is
        the staged one, member for member and reader option for option, so an
        edit after a run never draws one pattern's misfit over another's
        counts. While a series run is in flight no row has one: the record is
        still the run before it (:meth:`series_result`), and the Map asks
        again when the run ends.

        A series brought back from the project holds no curves, so each
        row's fit is replayed from its saved log, about 0.1 s a pattern.  One
        answer replays for :data:`~rietx.gui.series.MAP_REPLAY_SECONDS` and
        counts the rest in ``pending``; the page draws what it has and asks
        again until none is (WP-2376 task 3).
        """
        self._need_project()
        setup = self._series
        if not setup.members:
            raise GuiError("no series is staged; add patterns with PUT /api/series",
                           code="NO_SERIES", status=409, where=["patterns"])
        with self._cond:
            entry = self._series_run
            running = self._state != "idle" and self._run.get("kind") == "series"
        keys = [(m.token, tuple(sorted(m.options.items()))) for m in setup.members]
        reads = {k: self._series_read(m) for k, m in zip(keys, setup.members)}
        self._series_reads = reads
        data = [reads[k] for k in keys]
        fits, rwp, pending = {}, {}, 0
        failed: frozenset[int] = frozenset()
        staged = [(m.token, dict(m.options)) for m in setup.members]
        if (entry is not None and not running
                and [(m["upload"], m["reader_options"]) for m in entry["members"]]
                == staged):
            failed = frozenset(f.index for f in entry["result"].failures)
            # a saved series' fits are replayed for as long as one answer
            # may take, and the rest are counted as pending, so the page
            # draws what it has and asks again (WP-2376 task 3); one replay
            # an answer at least, so every answer moves the fill on
            deadline = time.monotonic() + series_mod.MAP_REPLAY_SECONDS
            moved = False
            for k, row in enumerate(entry["result"].entries):
                if entry["runner"] is None and k not in entry["replayed"]:
                    if moved and time.monotonic() > deadline:
                        pending += 1
                        continue
                    moved = True
                try:
                    res = self._series_fit(entry, k)
                except GuiError:
                    res = None    # a fit that does not replay is drawn alone
                if res is not None and res.two_theta:
                    fits[row.index] = res
                    rwp[row.index] = (row.statistics.rwp
                                      if row.statistics is not None else None)
        return series_mod.map_payload(setup, data, fits, running=running, rwp=rwp,
                                      failed=failed,
                                      pending=pending)

    def series_history(self, index: int) -> dict:
        """One series member's own history tree — read-only, and that is the point.

        There is one tree per pattern, never one for the series
        (``TreeHeader.data_fingerprint`` pins a tree to its data), so a node here
        **cannot be checked out** into this project: its state was fitted against
        another pattern, and restoring it would be the silent rebinding
        ``Project.open`` refuses.  What it is for is reading — the warm-start link
        is recorded in the root node's ``notes``
        (``series_warm_start_tree``/``…_node``), so this payload is what makes a
        chain navigable.
        """
        entry = self._series_entry()
        n = self._series_count(entry)
        if not 0 <= index < n:
            raise GuiError(
                f"no series pattern {index}; the run reached {n}",
                code="NOT_FOUND", status=404, where=["index"])
        tree = self._series_tree(entry, index)
        if tree is None:
            raise GuiError("this series was run without history",
                           code="NO_HISTORY", status=409)
        # by the entry's own index, as ``series_curves`` finds its member:
        # ``trees_`` skips a failed pattern and the staged members do not
        at = entry["result"].entries[index].index
        member = entry["members"][at]
        return {"index": at, "label": member["label"],
                "checkout": False, **tree_payload(tree)}

    def _series_entry(self) -> dict:
        with self._cond:
            entry = self._series_run
        if entry is None:
            raise GuiError("no series has completed in this session yet",
                           code="NO_SERIES_RESULT", status=409)
        return entry

    # ------------------------------------------------------------------
    # results
    # ------------------------------------------------------------------
    def result(self) -> dict:
        """The last result without its curves (they go through ``result_curves``).

        A 40 000-point pattern is five arrays of 40 000 floats: ~4 MB of JSON,
        whose serialisation alone took the curves route 52-57 ms on NAC where
        float64 binary takes 0.2 ms (WP-1461, D4). So the arrays are excluded
        here and sent once as arrays, and what is left is the whole of the rest:
        statistics, refined values with esds, per-stage outcomes, diagnostics,
        QPA, absorption, provenance.

        ``maturity`` is WP-1029's one honest signal that a fit is hopeless, and
        it is deliberately **not** a new word.  It quotes the FitReport's own
        `MATURITY_MAX_RWP` — the Rwp past which Layer 1 refuses to say anything
        about individual parameters — so a client can stop rendering such a fit
        in the same register as a good one without inventing a judgement, and
        without touching the ``status`` vocabulary (a run that reaches this
        state still reports ``converged``, which is WP-1028's to fix and not
        this route's).  Served here rather than derived in the client for the
        reason ``held_because`` travels on a parameter row: a threshold the
        package owns must not have a second copy in TypeScript.  Each
        diagnostic carries ``full`` and ``warning_under`` for the same reason:
        how a row prints is :func:`~rietx.schemas.results.diagnostic_view`'s
        answer, with no deliverable, as ``str(result)`` prints it (WP-2037).

        ``fitted`` is false where these numbers are no fit's: the window moved
        to a step whose values were edited, and its curve was calculated at
        them (WP-2406).  ``other_channels`` is true for a step drawn on other
        points than its fit counted, so its Rwp is not this curve's (WP-1990).
        ``unwritable`` gives, by export kind, why a file
        of this result is refused (:meth:`_unwritable`), so the File menu
        states the server's reason and keeps no rule of its own.  ``esds_due``
        is true while its esds of several parameters are not computed: the
        first export, report or :meth:`result_whole` that states them does it
        (:meth:`_find_esds`).  A project just opened whose curve is still being
        computed is answered when it is there (:meth:`_draw_opened`).
        """
        from ..report.schemas import MATURITY_MAX_RWP

        self._await_drawing()
        res = self._need_result()
        # nor the correlation matrix, P² numbers no view reads (WP-1990);
        # ``/api/result/whole`` has it
        payload = res.model_dump(mode="json", exclude={
            **dict.fromkeys(("two_theta", "y_obs", "y_calc", "y_background",
                             "y_background_esd", "sigma"), True),
            "identifiability": {"correlation"}})
        _view_fields(res.diagnostics, payload["diagnostics"])
        # how the fit ran (WP-2227), only while this result is that fit's: a
        # stage run or a checkout since has replaced it
        how = self._how
        payload["how"] = how[1] if how is not None and how[0] is res else None
        payload["fitted"] = self._is_fit(res)
        payload["other_channels"] = self._other_channels(res)
        why = self._unwritable(res)
        payload["unwritable"] = ({} if why is None else
                                 dict.fromkeys(sorted(_EXPORT_OF_A_FIT), why))
        payload["esds_due"] = bool(
            (self._need_project().refinement._answer or {}).get("esds_due"))
        # read through x(): a result with no curve, or a bank's, holds None
        # here, and len(None) raised (#1548 review, item 13); the range is a
        # 2θ range, so a bank's flight times are never quoted under it
        x = res.x()
        payload["curves"] = {
            "n_points": int(x.size),
            "two_theta_range": ([float(x[0]), float(x[-1])]
                                if x.size and res.axis == "two_theta" else None)}
        rwp = float(res.statistics.rwp)
        payload["maturity"] = {
            "immature": rwp > MATURITY_MAX_RWP,
            "max_rwp": MATURITY_MAX_RWP,
            "message": (
                f"Rwp {rwp:.1%} is past the point where the report will speak "
                f"about individual parameters (Layer 1 abstains above "
                f"{MATURITY_MAX_RWP:.0%}). At this level the usual cause is not "
                f"a parameter but a premise: check that the structure and the "
                f"pattern are of the same specimen, and read the "
                f"report's residual peaks before changing anything."
                if rwp > MATURITY_MAX_RWP else ""),
        }
        return {"result": payload}

    def _is_fit(self, res) -> bool:
        """Whether ``res`` describes a fit: its node ran one, or still holds one's values."""
        tree = self._need_project().history
        return res.node_id is None or tree._fit_behind(res.node_id) is not None

    def _other_channels(self, res) -> bool:
        """Whether ``res`` is a moved-to step's, drawn on channels its fit did not
        count: its Rwp is then over other points than its curve (WP-1990)."""
        ref = self._need_project().refinement
        answer = ref._answer or {}
        return bool(res is not None and ref.result_ is res and answer.get("from_node")
                    and answer["fitted"] and not answer["fits_step"])

    def _unwritable(self, res) -> str | None:
        """Why no file may state ``res`` as a fit's, or ``None``: the package's
        own gate (``Refinement._cannot_write``)."""
        ref = self._need_project().refinement
        if ref.result_ is not res:
            return "the step on screen has changed. Try again"
        why = ref._cannot_write()
        return None if why is None else why[0].upper() + why[1:]

    def result_whole(self, query: dict) -> dict:
        """The last result as ``RefinementResult`` dumps it, curves included.

        For a Python caller, which validates it back into the class
        (:meth:`rietx.gui.attached.AttachedGui.result`).  The page reads
        :meth:`result` and :meth:`result_curves`.  Refused at a step no fit
        gave, whose recomputed result would read ``converged`` (WP-2406).
        """
        self.agents_project(query.get("project", [None])[0])
        self._find_esds()
        self.agents_fit()
        return self._need_project().refinement._file_result().model_dump(mode="json")

    def result_curves(self) -> Packed:
        """Every channel of the pattern, and the last fit's curves on the ones it kept.

        The payload behind a chart that zooms in the browser (WP-1461, D4), so
        it is sent once and never per zoom. Before any fit it is the pattern
        alone, which is the raw view. :func:`curve_arrays` builds it, and its
        docstring gives the contract. Three facts on it were each measured
        before they were sent, and each is a defect when it goes missing:

        - **The masked channels travel beside the fitted ones** (WP-1033). A
          result carries only the channels ``compile_model`` kept, so with
          ``two_theta_limits`` set a plot's x axis fitted *inside* the fit
          range and a user could not see what they cut: on the synthetic
          fixture a 3–24° pattern came back as 8.005–18.990°, with zero points
          inside a 3° exclusion. ``kept`` is ``Project.fitted_mask``, so what
          is shaded is what the next run fits.
        - **``stale`` compares the fitted 2θ values, not their count.** Settings
          persist on the verb and curves move only on a run, so between an
          exclusion and the next fit the curves on screen were computed over
          another channel set (measured: 586 points inside a new band still in
          the residual), and two masks can keep the same number of channels.
        - **``weighted`` is whether σ was measured**, ``DataRef.has_sigma``: the
          file's esd column against the Poisson ``√max(y,1)`` estimate. Δ/σ is
          divided by a σ either way, since the fit always weighted by
          something, so the flag changes an axis title and never which curve
          is drawn. It cannot be read off the result, whose ``sigma`` has
          already collapsed the two into one list of floats; ``bool(res.sigma)``
          was a constant until WP-1029 (s), and a Poisson fit's axis said its σ
          had been measured.
        """
        p = self._need_project()
        # read once: the worker swaps the result wholesale (``_need_result``)
        res = p.refinement.result_
        curves = curve_arrays(p.data.tt(), p.data.y(), p.fitted_mask(), res,
                              weighted=p.data_ref.has_sigma)
        if self._other_channels(res):
            curves.header["stale"] = True
        return curves

    def preview(self, body: dict) -> Packed:
        """The curves at values nobody has applied, writing nothing (WP-2125).

        Refuses what ``set_values`` refuses, and 409s while a run is in flight
        like every verb that compiles. :mod:`rietx.gui.preview` has the three
        evaluation paths and the answer's contract.
        """
        from . import preview

        self._require_idle(writes=False)
        try:
            return preview.evaluate(self._need_project(), body)
        except ValueError as exc:
            # a model the compile refuses (a stored bare moment ion) is an
            # answer for the person, not an internal error
            raise GuiError(str(exc), code="MODEL_REFUSED") from None

    def background(self, hold: list[str] | None = None, band: bool = True) -> Packed:
        """The background curve and the band it may move in, writing nothing
        (WP-2129). Idle-only, like every verb that compiles;
        :mod:`rietx.gui.background` has the band's derivation. ``hold`` names
        paths held for this answer alone, a person's pending holds (WP-2218).
        Without ``band`` the curve comes alone, before the compile (WP-2431)."""
        from . import background

        self._require_idle(writes=False)
        try:
            ask = background.answer if band else background.curve_answer
            return ask(self._need_project(), hold)
        except background.UnknownHold as exc:
            raise GuiError(str(exc), where=exc.missing) from exc
        except ValueError as exc:
            raise GuiError(str(exc), code="MODEL_REFUSED") from None

    def report(self, plan: str | None = None) -> dict:
        """The three-layer :class:`FitReport` for the last fit, plus what applies.

        Needs the compiled model, so it is idle-only: Layers 1-2 read the
        derivative expansion of the state a stage would be rewriting.

        ``apply`` runs **parallel to** ``report["suggested_actions"]``, one entry
        per action in the same order, and says whether :meth:`report_apply` would
        act on it and what it would run.  Parallel rather than keyed by kind
        because nothing makes a kind unique in the list, and served here rather
        than computed in the client for the reason ``held_because`` travels on a
        parameter row: a button's enabled-ness and the route's willingness to act
        must not be two answers.
        """
        report = self._report_object(plan)
        # hoisted: ``_held`` rebuilds a ParameterTable, and a report carries a
        # dozen actions
        held = self._held()
        # the stored plan, whose two settings an applied stage runs at
        stored = self._need_project().doc.plan
        return {"report": report.model_dump(mode="json"),
                "apply": [describe_action(a, held=held, plan=stored)
                          for a in report.suggested_actions]}

    def _held(self) -> dict[str, str]:
        """Every parameter path → why it is held, ``""`` when it is refinable.

        The reachability half of ``report.apply`` reads this rather than a list of
        refinable paths, so a refusal can quote ``held_because`` verbatim instead
        of guessing which of the three reasons applies.
        """
        return {row.path: row.held_because
                for row in self._need_project().parameters()}

    def _report_object(self, plan: str | None = None):
        self._require_idle(writes=False)
        p = self._need_project()
        self._need_result()
        self._find_esds()
        try:
            return p.refinement.report(plan=plan or self._effective_plan())
        except RuntimeError as exc:
            raise GuiError(str(exc), code="NO_RESULT", status=409) from None

    def report_apply(self, body: dict) -> dict:
        """Carry out one suggested action — as one stage, through ``run``.

        The action is looked up in a report built **now**, not taken from the
        body: a client-supplied glob would make this a second spelling of
        ``POST /api/run``, and the veto (which the strategy engine holds) is a
        server-side judgement that a stale panel must not be able to skip.
        ``paths`` is only a disambiguator — a kind can appear twice, and guessing
        which of two textured phases was meant is exactly the confident-wrong
        singleton this report is built not to produce.

        Returns before the run finishes, like every other run: what is new is
        ``undo`` (the head to check out to get back — an applied action is a
        history node, so undo needs no inverse verb) and ``chi2_before``, which is
        what lets a panel put the *observed* Δχ² beside the predicted one.
        """
        self._require_idle()
        p = self._need_project()
        kind = _need(body, "kind")
        report = self._report_object(body.get("plan"))
        action = _pick_action(report, kind, body.get("paths"))
        why = refusal(action, held=self._held())
        if why:
            raise GuiError(
                f"{kind} cannot be applied here: {why}", code="ACTION_NOT_APPLICABLE",
                status=409, where=list(action.parameter_paths))
        stage = stage_for(action)
        undo = p.refinement._head_id
        before = p.refinement.result_.statistics.chi2
        frame = self.run({"kind": "stage", "stage": stage.model_dump(mode="json")})
        return {"applied": {"kind": action.kind,
                            "rationale": action.rationale,
                            "expected_delta_chi2": action.expected_delta_chi2,
                            "stage": stage.model_dump(mode="json")},
                # at the stored plan's settings, which ``Project.run_stage``
                # ran the stage at and its node records (WP-2002, B1)
                "api_call": api_call(stage, plan=p.doc.plan), "undo": undo,
                "chi2_before": before, **frame}

    # ------------------------------------------------------------------
    # history
    # ------------------------------------------------------------------
    def history(self) -> dict:
        """The DAG as nodes a client can draw, without any node's full state.

        A node is ~10 kB of structure and instrument; a tree of thirty is 300 kB
        of models nobody is looking at.  What a worktree panel needs is the
        shape, the action, the metrics and the diagnostics count — plus
        ``api_call``, which is the node's equivalent public-API line and turns
        the log into a script a user can copy.
        """
        return tree_payload(self._need_project().history)

    def history_diff(self, a: str, b: str) -> dict:
        tree = self._need_project().history
        try:
            diff = tree.diff(a, b)
        except KeyError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None
        return {"a": tree.resolve(a), "b": tree.resolve(b),
                "diff": {path: list(pair) for path, pair in diff.items()}}

    def history_compare(self, node_ids: list[str]) -> dict:
        tree = self._need_project().history
        try:
            return {"rows": tree.compare(node_ids)}
        except KeyError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None

    def history_curves(self, node_id: str) -> Packed:
        """One node's calculated curve, for Compare (WP-2211), its
        difference from the data in esd, drawn under it (WP-2398), and its
        background, which the Peaks graph takes off it (WP-2378).

        Through :func:`refine.replay`'s recompute, which compiles the node's own model at
        its own values, 2θ range and extracted intensities, so it answers a
        node the working table cannot express. A preview at the node's values
        draws the same curve only for a node with the head's paths, no moved
        atom and no Le Bail intensities of its own (WP-2211 § Measured).
        Writes nothing. Idle-only, like every verb that compiles. The curve is
        on the node's 2θ range, which can differ from the head's, so a client
        places it by 2θ. The excluded regions are the node's own too. A node from
        before they were recorded takes the project's, so a region excluded since
        it ran leaves a gap in its curve.  A phase with a cell and no atoms adds
        nothing to it, as in the preview, where ``replay`` itself refuses.
        """
        import numpy as np

        from ..refine import _on_step_regions, _replay_parts

        self._require_idle(writes=False)
        p = self._need_project()
        try:
            node = p.history.resolve(node_id)
        except KeyError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None
        try:
            res = _replay_parts(p.history, node, _on_step_regions(
                p.history[node], p.data))[0]
        except ValueError as exc:
            raise GuiError(str(exc), code="MODEL_REFUSED") from None
        try:
            tt = require_two_theta_grid(res, "the history curves route")
        except ValueError as exc:
            raise GuiError(str(exc), code="MODEL_REFUSED") from None
        y = np.asarray(res.y_calc, dtype=np.float64)
        bkg = np.asarray(res.y_background, dtype=np.float64)
        delta = (np.asarray(res.y_obs, dtype=np.float64) - y) / res.sig()
        # past the curves route's ceiling, thinned as that route thins (WP-1461)
        if len(tt) > _packed.CURVES_CEILING:
            keep = decimation_index(tt, [y, delta], _packed.CURVES_CEILING)
            tt, y, bkg, delta = tt[keep], y[keep], bkg[keep], delta[keep]
        return Packed({"node": node, "rwp": res.statistics.rwp},
                      {"two_theta": tt, "y_calc": y, "y_background": bkg, "delta": delta})

    def history_checkout(self, body: dict, *, _by_window: bool = False) -> dict:
        """Restore a node's state as the working state (``git checkout``), its
        curve on screen (WP-2406).

        A checkout alone leaves no curve, and the person moved here to see this
        step's.  The lock is held over both: a panel reads the model again when
        the state frame names the new head, so a frame sent between the two
        would have it read a step with no fit, and a run could start under the
        redraw.

        The step's excluded regions, range, mode and plan become the project's
        (``Project._put_back``), and ``put_back`` is the line that says which
        changed.  ``settings: "keep"`` leaves them: ⌘Z takes back one thing at a
        time, and a change of a range or a region is a step of its own there.
        ``kept`` then holds the calls that set the project's again after the
        ``checkout`` the Console prints.
        """
        settings = body.get("settings", "put_back")
        if settings not in ("put_back", "keep"):
            raise GuiError(f"settings is 'put_back' or 'keep', not {settings!r}",
                           where=["settings"])
        with self._cond:
            out = self._check_out(_need(body, "node_id"), by_window=_by_window,
                                  keep=_by_window or settings == "keep")
            self._draw_head()
        return {**out, **self.params()}

    def _check_out(self, node_id: str, *, by_window: bool, keep: bool) -> dict:
        """The head moved to ``node_id``, and what follows a move of it.

        The settings of a proposal the move crosses are applied or taken back
        either way (:meth:`_settings_follow`), first, since it remembers what
        the person had.  Then, unless ``keep``, the step's own are the last word.

        The agent hears of it where it takes or leaves a proposal, unless the
        window did it for a reason it tells the agent itself.

        The method of each phase is in the model, so it comes back with it.
        Two settings follow it (WP-2393): a stored preset is expanded for the
        method restored, whose name ``plan`` gives, and a whole-fit mode the
        restored model cannot be fitted under, such as Le Bail over a phase
        marked Pawley, goes to ``"rietveld"``, which reads the marks.  A plan the
        step has on record is already the one for its method.
        """
        self._require_idle()
        p = self._need_project()
        stood, was, stored = p.refinement._head_id, self._method_now(p), p.doc.plan
        had = p._settings_in_force()
        try:
            _, said = _warned(lambda: p.refinement._move_to(node_id))
        except KeyError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None
        # before the mode is looked at: it records what the person had
        self._settings_follow(p, stood, p.refinement._head_id)
        node, put_back = p.history[p.refinement._head_id], ""
        if not keep:
            put_back = p._put_back(node, had)
            if p._settings_in_force() != had:
                p.save()
        # ``methods``, not ``conflict``: Rietveld reads a mark, and is no way out
        # for a modulated phase, whose run says what is
        if method_mod.methods(p.refinement.structure, p.doc.mode) is None:
            p.doc.mode = "rietveld"
            p.save()
        # a move to a step with a modulation is no reason to put q in the plan:
        # one it was taken out of reads as a preset beside no modulation
        method_moved = self._method_now(p)[:2] != was[:2]
        if keep or node.state.settings is None:
            if method_moved:
                self._plan_follows(p, was)
        elif method_moved:
            # the preset a switch to Pawley set aside is kept beside the plan,
            # and is read off the plan this move leaves
            back, p.doc.plan = p.doc.plan, stored
            self._plan_follows(p, was)
            p.doc.plan = back
            p.save()
        kept = (_calls_setting(p._settings_in_force(), p._step_settings(node),
                               self._method_now(p)) if keep else [])
        plan = (None if p.doc.plan == stored or p.doc.plan is None
                else p.doc.plan.preset_name(*self._method_now(p)))
        # the model is no longer the one the last run left, so neither its
        # record nor its Rwp describes what is on screen (WP-2389)
        with self._cond:
            # a proposal made current is accepted, whichever control did it, and
            # once: every later checkout onto its line finds it again
            steps = [k for k in self._proposals(p.refinement._head_id)
                     if p.history.nodes[k].notes.get(PROPOSAL_ANSWER_NOTE) != "accepted"]
            self._agent_note(steps, "accepted")
            self._agent_n += bool(steps)
            if not by_window:
                head = p.refinement._head_id
                for kind, crossed in (("went_back", self._proposals(stood, head)),
                                      ("accepted", self._proposals(head, stood))):
                    if crossed:
                        self._desk.send(kind, len(p.history), node=crossed[-1])
            self._run = _idle_run()
            self._last_rwp = None
            self._cond.notify_all()
        return {"head": p.refinement._head_id, "plan": plan,
                "put_back": put_back, "kept": kept, "warnings": said}

    @staticmethod
    def _drawable(p: Project) -> bool:
        """Whether the head has a curve to compute.

        One with no phases has none.  Nor has a Le Bail or Pawley step that
        records no intensities, as an edit made in a reopened copy does: its
        curve would be drawn on made-up ones.
        """
        state = p.history.nodes[p.refinement._head_id].state
        return bool(p.refinement.structure.phases) and (
            bool(state.reflections) or all(
                m == "rietveld" for m in phase_modes(state.structure, state.mode)))

    def _draw_head(self) -> None:
        """Compute the head's curve again, which no node keeps.

        A step no model compiles from keeps the pattern alone.
        """
        p = self._need_project()
        if self._drawable(p):
            try:
                p.refinement._recompute_answer(p.data, covariance=False)
            except (ValueError, RuntimeError):
                pass

    def _draw_opened(self, started: float) -> None:
        """Draw the step a project opens on, as a move to it does (WP-2437).

        Only where the project was ever fitted: before that the pattern alone
        is what there is to see.  The curve is computed on a thread of its own,
        and the open waits for it until :data:`OPEN_WAIT` after ``started``.
        The caller holds the lock meanwhile, so no state frame names the head
        first.  Past that the project opens without it, and :meth:`result`
        answers when it is there.  Whatever breaks the curve, the project opens,
        and :meth:`_why_no_answer` says what a defect was.
        """
        self._undrawn = None
        p = self.project
        ref = p.refinement
        if (ref.result_ is not None or not self._drawable(p)
                or all(n.metrics.statistics is None for n in p.history.nodes.values())):
            return
        head, data = ref._head_id, p.data
        # the regions as they are now: a project changes the list in place, and
        # the answer records the channels its curve was drawn on
        drawn_on = data.model_copy(update={"excluded_regions": list(data.excluded_regions)})
        future: Future = Future()

        def compute() -> None:
            try:
                drawn = ref._drawn_answer(drawn_on, covariance=False)
            except BaseException as exc:  # noqa: BLE001 - whatever broke the curve
                future.set_exception(exc)
            else:
                future.set_result(drawn)

        def take(done: Future) -> None:
            # an edit's verb holds the second lock (:func:`_warned`), and drops
            # the answer before it moves the head: taken between the two, this
            # one would stand beside values it is not of
            with self._cond, _WARNINGS_STATE:
                if self._drawing is done:
                    self._drawing = None
                exc = done.exception()
                try:
                    # an edit, a fit or another project since has its own
                    # answer; an indexing or a series run gives the project none
                    if (exc is None and self.project is p
                            and self._only_ticked(p, head) and ref.result_ is None
                            and (self._state == "idle"
                                 or self._run["kind"] not in ("fit", "stage"))):
                        drawn = done.result()
                        # a tick since left every value, so a drawing of the
                        # step it made is this one under that step's id
                        drawn[0].node_id = ref._head_id
                        ref._take_answer(drawn)
                        ref._fit_pattern = data
                except Exception as broke:  # noqa: BLE001 - as the curve's own
                    exc = broke
                if (exc is not None and self.project is p
                        and not isinstance(exc, (ValueError, RuntimeError))):
                    self._undrawn = (head, f"{type(exc).__name__}: {exc}")
                self._cond.notify_all()

        # a daemon, unlike an executor's thread, so quitting never waits for it
        threading.Thread(target=compute, name=f"{_about.SERVER_TOKEN}-gui-draw",
                         daemon=True).start()
        if not wait([future], max(0.0, started + OPEN_WAIT - time.monotonic())).done:
            self._drawing, self._drawing_head = future, head
        future.add_done_callback(take)

    @staticmethod
    def _only_ticked(p: Project, step: str | None) -> bool:
        """Whether the project stands at ``step``, or has only had boxes ticked since.

        A ``set_vary`` step, a tick's or a padlock's, moves the head and no
        value, so the curve of ``step`` is its curve too.
        """
        at = p.refinement._head_id
        while at != step:
            node = p.history.nodes.get(at)
            if node is None or node.action.kind != "set_vary":
                return False
            at = node.parent
        return True

    def _await_drawing(self) -> None:
        """Wait for the curve :meth:`_draw_opened` left behind, if one is.

        Only while that curve is of the project's values (:meth:`_only_ticked`):
        an edit or a move since has its own answer, or none.  A request that waited while another
        project was opened is refused, since that one's fit is not its answer.
        """
        with self._cond:
            p = self.project
            self._cond.wait_for(lambda: (
                self._drawing is None or self.closed or p is None or self.project is not p
                or not self._only_ticked(p, self._drawing_head)
                or p.refinement.result_ is not None))
            if self.project is not p:
                raise GuiError("another project was opened meanwhile",
                               code="NO_RESULT", status=409)

    def _find_esds(self) -> None:
        """Compute the drawn step's covariance, once, when something states an
        esd of several parameters (WP-1990).

        Off the redraw, since on a mixture of four phases it added about half
        of what the curve costs and no panel shows one.  The lock is not held while it runs, so a
        step taken meanwhile does not wait, and drops this answer.
        """
        ref = self._need_project().refinement
        with self._finding_esds:
            if not (ref._answer or {}).get("esds_due"):
                return
            res = ref.result_
            try:
                # the channels the curve was drawn on, whatever has been
                # excluded since
                drawn = ref._drawn_answer(ref._answer["drawn_on"])
            except (ValueError, RuntimeError):
                return
            with self._cond:
                if self._state == "idle" and ref.result_ is res:
                    ref._take_answer(drawn)

    def history_propose(self, body: dict, query: dict | None = None) -> dict:
        """Add steps made in a copy of this project as a branch, head unmoved.

        ``copy`` is the copy's path, ``node`` its step to offer, ``title`` the
        panel's row and ``why`` the sentence shown under it (WP-2390, WP-2398).
        ``settings`` names the ones offered with the steps.  This process is the project's one
        writer, so it reads the copy's log and appends the steps under its own
        ids.  A step is shared when the two records agree whole, so a copy
        taken before the person went on still lands where it began.  A step
        this copy offered before is shared too: it was added under a new id and
        time, so it is found by its content.  An offer the person declined or
        left waits for them again, as the same step under the new title and
        reason (WP-2404).  The state
        of each step is built once before any is added, since a step that does
        not build is one the person could not take.  ``query``'s ``project`` is
        the one the agent attached to: a copy the person saved of it shares its
        first steps, and would take them as its own.
        """
        from ..history.tree import RefinementTree
        from ..refine import Refinement, _refined_state
        from ..schemas.project import ProjectDoc
        p = self.agents_project(((query or {}).get("project") or [None])[0])
        title = _title(body)
        offered_names = set(body.get("project_settings") or [])
        if offered_names - set(SETTINGS):
            raise GuiError(f"project_settings are {list(SETTINGS)}, not "
                           f"{sorted(offered_names - set(SETTINGS))}",
                           where=["project_settings"])
        why = str(_need(body, "why")).strip()
        if not why:
            raise GuiError("say why in a sentence: it is what the person reads "
                           "beside the branch", where=["why"])
        path = Path(str(_need(body, "copy")))
        try:
            theirs = RefinementTree.load(path / HISTORY_FILE)
            doc = ProjectDoc.model_validate_json(
                (path / PROJECT_JSON).read_text(encoding="utf-8"))
            tip = theirs.resolve(str(body.get("node") or "head"))
        except (OSError, ValueError, KeyError) as exc:
            raise GuiError(f"{path} does not read as a project: {exc}",
                           code="NOT_A_COPY", where=["copy"]) from None
        with self._cond:
            waited = self._state != "idle"
            if waited and not self._cond.wait_for(
                    lambda: self._state == "idle", PROPOSE_WAIT):
                # not `_require_idle`'s words, whose "cancel it" would have an
                # agent stop the person's fit
                raise GuiError(
                    "the person's fit is running, and it is adding steps to this "
                    "history. Your copy is safe: propose again when it has ended",
                    code="RUN_IN_FLIGHT", status=409)
            if self.project is not p:
                self.agents_project(str(p.path))
                raise GuiError("the person opened the project again while you waited "
                               "for their fit. Your copy is safe: propose again",
                               code="NOT_A_COPY", status=409)
            self._look_for_writer()
            if self._stopped is not None:
                # not `_require_idle`'s words, whose "open it again" would have
                # an agent open the person's folder
                raise GuiError(
                    "another program has written the person's project, so their window "
                    "no longer saves to it and takes no proposal. Your copy is safe: "
                    "tell them, then attach again once they have opened it again",
                    code=("PROJECT_IN_USE" if self._stopped["reason"] == "in_use"
                          else "PROJECT_CHANGED"), status=409)
            tree = p.history
            ours = {n.model_dump_json(exclude=_AFTER_COMMIT): n.id
                    for n in tree.nodes.values()}
            same = {n.id: ours.get(n.model_dump_json(exclude=_AFTER_COMMIT))
                    for n in theirs.nodes.values()}
            if (theirs.header.tree_id != tree.header.tree_id
                    or theirs.root is None or same[theirs.root.id] is None):
                raise GuiError(
                    f"{path} is not a copy of the project open here "
                    f"({p.path}); work in the one live.copy_project() returns",
                    code="NOT_A_COPY", status=409, where=["copy"])
            offered: dict[tuple, str] = {}
            for n in tree.nodes.values():
                if n.notes.get(PROPOSED_FROM_NOTE) == str(path):
                    offered.setdefault((tuple(n.parents), _step_content(n)), n.id)
            if offered:
                for k in theirs.order:
                    if same[k] is None:
                        n = theirs.nodes[k]
                        same[k] = offered.get(
                            (tuple(same.get(q) for q in n.parents), _step_content(n)))
            wanted = theirs.ancestors(tip)  # a merge's second parent comes too
            new = [theirs.nodes[k] for k in theirs.order
                   if k in wanted and same[k] is None]
            again = None if new else self._offered_before(same[tip])
            if again is not None:
                mine = tree.ancestors(p.refinement._head_id)
                new = [theirs.nodes[k] for k in theirs.order
                       if k in wanted and same[k] not in mine]
            for node in new:
                try:
                    with _refined_state():
                        Refinement(node.state.structure, node.state.instrument)
                except ValueError as exc:
                    raise GuiError(f"{node.id} does not build: {exc}",
                                   code="MODEL_REFUSED", where=["node"]) from None
            # The next fit here reads all three off this project's document.
            # A fit's step records the mode, the range and the exclusions it was
            # fitted under, whatever the copy's document says.  One written by an
            # older rietx has no exclusions, so the document answers for those.
            # An edit carries the mode of whatever fit came before it (none: the
            # default), so mode and range are said only where a fit is offered.
            state = theirs.nodes[tip].state
            made_under = {"excluded_regions": doc.excluded_regions}
            ran = [n for n in theirs.lineage(tip)
                   if n in new and n.metrics.statistics is not None]
            if ran:
                fit = ran[-1].state
                made_under = {"mode": state.mode,
                              "two_theta_limits": fit.two_theta_limits,
                              "excluded_regions": (
                                  doc.excluded_regions if fit.excluded_regions is None
                                  else fit.excluded_regions)}
            made = made_under.get("mode", p.doc.mode)
            before = theirs.nodes[new[0].parents[0]].state.structure
            fitted = method_mod.methods(state.structure, made)
            if fitted is not None and fitted == method_mod.methods(state.structure,
                                                                   p.doc.mode):
                # one fit under two spellings, such as mode="pawley" over phases
                # the window's switch set to Pawley
                made_under.pop("mode", None)
                made = p.doc.mode
                offered_names = [n for n in offered_names
                                 if n != "mode" or state.mode == p.doc.mode]
            method = method_mod.changed(before, p.doc.mode, state.structure, made)
            differ = {name: [getattr(p.doc, name), made]
                      for name, made in made_under.items()
                      if getattr(p.doc, name) != made}
            alone = [name for name in differ if name not in offered_names]
            if alone:
                # taken without it, the step would be shown over channels or in
                # a mode it was not fitted in
                raise GuiError(
                    "your step was made under settings that are not the person's: "
                    + "; ".join(f"{name} is {differ[name][1]!r} in your copy and "
                                f"{differ[name][0]!r} in theirs" for name in alone)
                    + f". Offer them too, project_settings={alone!r}, so accepting applies "
                    "both, or refit your copy under theirs",
                    code="SETTINGS_DIFFER", status=409, where=alone)
            same_as = [name for name in offered_names if name not in differ]
            if same_as:
                # likeliest an assignment: `copy.excluded_regions = [...]` makes a
                # python attribute the project never reads
                raise GuiError(
                    "; ".join(
                        f"{name} is {getattr(p.doc, name)!r} in your copy and in theirs"
                        if name in made_under else
                        f"your steps hold no fit, so they carry no {name}"
                        for name in same_as)
                    + f": project_settings={same_as!r} offers no change. Set it in the copy "
                    "before you fit (copy.set_excluded_regions([...]) and copy.save(), or "
                    "fit's mode= and two_theta_limits=), or leave it out",
                    code="SETTINGS_SAME", status=409, where=same_as)
            added = [] if again is None else [same[n.id] for n in new]
            for node in new if again is None else ():
                # every step says it was offered, since the person may stop at
                # an earlier one.  Who made it, and a proposal made to the copy
                # and its answer there, are not this window's
                notes = {k: v for k, v in node.notes.items() if k not in (
                    MADE_BY_NOTE, NOTED_BY_NOTE, PROPOSED_NOTE, PROPOSED_TITLE_NOTE,
                    PROPOSED_SETTINGS_NOTE, PROPOSED_METHODS_NOTE,
                    PROPOSAL_ANSWER_NOTE, PROPOSAL_REASON_NOTE)}
                mine = tree.add(
                    parents=[same[q] for q in node.parents if same.get(q)],
                    action=node.action, state=node.state, metrics=node.metrics,
                    diagnostics=node.diagnostics, label=node.label,
                    notes={**notes, PROPOSED_FROM_NOTE: str(path)})
                # `add` moved the log's head, so it goes back with each step, to
                # where the working state stands now: an edit does not wait for
                # this lock
                tree.annotate(mine.id, scores=node.scores,
                              refs={"head": p.refinement._head_id})
                same[node.id] = mine.id
                added.append(mine.id)
            held = self._why_held(added[-1], waited=waited)
            was = {} if again is None else again.notes
            # the log only grows, so what the first offer said is written over,
            # and an empty answer is none.  A label that is not the first
            # reason is the person's own note.
            tree.annotate(added[-1], notes={
                PROPOSED_NOTE: why, PROPOSED_TITLE_NOTE: title,
                **{k: json.dumps(v) for k, v in ((PROPOSED_SETTINGS_NOTE, differ),
                                                 (PROPOSED_METHODS_NOTE, method))
                   if v or k in was},
                **{k: "" for k in (PROPOSAL_ANSWER_NOTE, PROPOSAL_REASON_NOTE) if k in was}},
                label=why if again is None or again.label == was[PROPOSED_NOTE] else None)
            self._desk.attached = True
            self._agent_runs(p)
            self._desk.done()
            self._desk.fits_told(title, str(Path(path).resolve()))
            if held is None:
                self._agent_take(added[-1])
            else:
                self._agent_held[added[-1]] = held
            self._agent_changed()
            # read here: once the lock is let go another project's desk can be up
            unread = self._desk.unread()
        parent = tree.nodes[added[0]].parents[0]

        was, made = (tree.nodes[k].metrics.statistics for k in (parent, added[-1]))
        # an exclusion of the person's own, newer than the step this started from
        apart = (was is not None and made is not None and was.n_points != made.n_points
                 and not CHANNELS & differ.keys())
        return {"nodes": added, "node": added[-1], "parent": parent,
                "title": title, "why": why,
                "rwp_before": None if was is None or apart else was.rwp,
                "rwp": None if made is None else made.rwp,
                "project_settings": differ,
                "status": "current" if held is None else "waiting",
                "waiting_because": None if held is None else WAITING[held],
                "unread": unread}

    def _offered_before(self, step: str):
        """The step of an offer the person declined or left, to offer again.

        Any other step they have is refused, saying where it stands.
        """
        p = self._need_project()
        tree, head = p.history, p.refinement._head_id
        node = tree.nodes[step]
        if PROPOSED_NOTE not in node.notes:
            raise GuiError(
                f"{step} is a step this project already has, so there is "
                "nothing to propose: fit or edit the copy first, through "
                "its own .refinement", code="NOTHING_NEW", status=409,
                where=["node"])
        title = f"{step} ({node.notes.get(PROPOSED_TITLE_NOTE) or node.notes[PROPOSED_NOTE]})"
        if step in tree.ancestors(head):
            raise GuiError(
                (f"the person's fit stands on {title} already" if step == head else
                 f"the person took {title}, and their fit goes on from it")
                + ", so there is nothing to offer: fit or edit the copy first, "
                "through its own .refinement", code="OFFER_TAKEN", status=409,
                where=["node"])
        if not proposal_answer(node.notes):
            raise GuiError(
                f"{title} still waits for the person's answer, under the title and "
                "reason you gave it, so it was not offered again",
                code="OFFER_WAITS", status=409, where=["node"])
        return node

    # ------------------------------------------------------------------
    # the person's side of a proposal (WP-2392)
    # ------------------------------------------------------------------
    def agent(self) -> dict:
        """The mode, and the one proposal the window has something to say about.

        ``notice`` is a proposal waiting for an answer, the newest first, or
        else the proposals made current since the person last moved their fit.
        ``None`` when there is neither.  What waits is read off the history, so
        it outlives the window; what was taken is this session's.
        ``taken`` is the proposal the person stands at, also while the notice
        is about another that waits, so the page knows its fit has moved.
        ``waiting`` lists every proposal that can be answered, and ``held`` why
        each was not taken (a key of ``WAITING``).  The rest is the panel's: the person's notes, the rows no step stands for, and what the
        agent is doing (:meth:`AgentDesk.state`).
        """
        with self._cond:
            p = self._need_project()
            node = None if self._agent_taken is None else self._agent_taken["node"]
            taken = None
            if node is not None and node == p.refinement._head_id:
                taken = {"node": node, "from": self._agent_taken["from"],
                         "kept": self._agent_taken["kept"],
                         "why": _why(p.history.nodes[node])}
            desk, tips = self._desk, self._agent_waiting(p)[1]
            return {"mode": self._agent_mode, "notice": self._agent_notice(p),
                    "waiting": tips, "taken": taken,
                    "held": {k: self._agent_held[k] for k in tips
                             if k in self._agent_held},
                    "attached": desk.attached, "agent": desk.state(),
                    "notes": desk.notes(),
                    "rows": [{k: v for k, v in r.items() if k != "copy"}
                             for r in desk.rows]}

    def agent_mode(self, body: dict) -> dict:
        """Set whether a proposal waits (``approval``) or is taken (``auto``).

        The person's own act: the server answers it to the page alone
        (``server.PERSON_ROUTES``).  What already waits goes on waiting.
        """
        mode = _need(body, "mode")
        if mode not in get_args(AgentMode):
            raise GuiError(f"mode is one of {list(get_args(AgentMode))}, not "
                           f"{mode!r}", where=["mode"])
        with self._cond:
            self._need_project()
            self._agent_mode = mode
            self._agent_changed()
            return self.agent()

    def agent_answer(self, body: dict) -> dict:
        """The person's answer to the proposal at ``node_id``.

        ``accept`` makes a proposal current: one that waits, or one they
        declined or left before (WP-2417).  ``decline`` leaves their
        fit where it is.  ``go_back`` returns from what was made current to the
        step they were at.  Nothing is deleted: an answer is a note on the proposal's step.  ``reason`` is
        what the person says with a decline or a return, for the agent to act
        on.  The agent's next wait brings it the answer.
        """
        node, answer = _need(body, "node_id"), _need(body, "answer")
        reason = str(body.get("reason") or "").strip()
        with self._cond:
            p = self._need_project()
            if answer not in ("accept", "decline", "go_back"):
                raise GuiError(f"{answer!r} is no answer to a proposal",
                               where=["answer"])
            # the fit to go back from is the one on screen, whatever else waits
            can = (self._agent_waiting(p)[1]
                   + (self._agent_left(p) if answer == "accept" else [])
                   if answer != "go_back" else
                   [self._agent_taken["node"]] if self._agent_taken is not None
                   and self._agent_taken["node"] == p.refinement._head_id else [])
            if node not in can:
                raise GuiError(f"{node} is not what the window asks about now",
                               code="NOT_FOUND", status=409, where=["node_id"])
            kept: list[str] = []
            noted: dict[str, dict] = {}
            if answer == "accept":
                self._require_idle()
                self._agent_take(node, accepted=True)
                kept = self._agent_taken["kept"]
                self._desk.send("accepted", len(p.history), node=node)
            elif answer == "decline":
                declined = self._proposals(node, p.refinement._head_id)
                self._agent_note(declined, "declined")
                noted = {k: {PROPOSAL_ANSWER_NOTE: "declined"} for k in declined}
                self._desk.send("declined", len(p.history), node=node, text=reason)
            else:
                self._require_idle()
                taken, self._agent_taken = self._agent_taken, None
                kept = self.history_checkout({"node_id": taken["from"]},
                                             _by_window=True)["kept"]
                self._desk.send("went_back", len(p.history), node=node, text=reason)
            # the reason is this answer's, so an earlier one's goes
            said = reason if answer != "accept" else ""
            if said != p.history.nodes[node].notes.get(PROPOSAL_REASON_NOTE, ""):
                p.history.annotate(node, notes={PROPOSAL_REASON_NOTE: said})
                if said:
                    noted[node] = {**noted.get(node, {}), PROPOSAL_REASON_NOTE: said}
            self._agent_changed()
            return {"head": p.refinement._head_id, "kept": kept,
                    # what was written on each step, as the Console repeats it
                    "noted": [{"node": k, "notes": v} for k, v in noted.items()],
                    **self.agent()}

    # -- what the two say to each other (WP-2398) ------------------------
    def agent_note(self, body: dict) -> dict:
        """The person's note to their agent, with what they are looking at.

        ``two_theta`` is the range the graph is zoomed to, left out at full
        scale.  The step they stand at goes with it.  A range they withhold
        from the agent is withheld here too (WP-2401).
        """
        text = str(_need(body, "text")).strip()
        if not text:
            raise GuiError("the note is empty", where=["text"])
        view = _zoom(body.get("two_theta"))
        with self._cond:
            p = self._need_project()
            if not self._agent_may_look() or view == self._desk.withheld.get("two_theta"):
                view = None
            # a fit that has ended goes above it
            self._agent_runs(p)
            self._desk.send("note", len(p.history), text=text, two_theta=view,
                            node=p.refinement._head_id)
            self._agent_changed()
            return self.agent()

    def agent_view(self, body: dict) -> dict:
        """What the person has on screen, as their page says it (WP-2401).

        ``view`` holds the graph and :data:`~rietx.gui.agent.CHOSEN`, or is
        ``None`` from a page being closed.  It is kept in memory for ``attach``
        to read, and is in no file.  ``project`` is the one the page shows,
        since a page can still be saying what it showed before another was
        opened.  ``page`` names the browser tab: one that closes withdraws its
        own view, and never what another tab said since.  ``withhold`` is the
        person's ×, for what this view has chosen (:meth:`AgentDesk.shows`).
        The answer is what an agent would read now, which is what the window
        tells the person.
        """
        if "view" not in body:
            raise GuiError("missing 'view' (an object, or null when the page closes)",
                           where=["view"])
        view = body["view"]
        if view is not None:
            names = {"graph", *CHOSEN}
            if not isinstance(view, dict) or set(view) != names:
                raise GuiError(f"'view' is null, or an object of {sorted(names)}",
                               where=["view"])
            peak, selected = view["selected_peak"], view["selected"]
            for name in ("graph", "pattern_label"):
                if not isinstance(view[name], str | None):
                    raise GuiError(f"{name!r} is a string or null", where=[name])
            if not isinstance(selected, list) or not all(
                    isinstance(path, str) for path in selected):
                raise GuiError("'selected' is a list of paths", where=["selected"])
            if peak is not None and not _is_number(peak):
                raise GuiError("'selected_peak' is a 2theta or null",
                               where=["selected_peak"])
            view = {**view, "two_theta": _zoom(view["two_theta"])}
        with self._cond:
            self.agents_project(_need(body, "project"))
            self._desk.shows(view, body.get("page"), withhold=body.get("withhold") is True)
            return {"view": self._agent_sees()}

    def _agent_may_look(self) -> bool:
        """The person's setting, read at each use: another window of theirs may
        have changed it.  Anything but absent or ``true`` keeps the view back."""
        return self.settings()["ui"].get(AGENT_VIEW, True) is True

    def _agent_sees(self) -> dict | None:
        """What an agent may read of the screen: the one place that answers it."""
        if self._agent_may_look():
            return self._desk.view
        self._desk.view = None  # nor told of it when the setting is on again
        return VIEW_OFF

    def agent_wait_for_reply(self, query: dict, *,
                   gone: Callable[[], bool] = lambda: False) -> dict:
        """What the person has sent and the agent has not been given.

        ``seconds`` is how long to wait for something, at most
        :data:`~rietx.gui.attached.WAIT_MAX`.  ``look=1`` answers at once and
        leaves it all unread: :func:`attach` asks so, and it is told what is on
        the person's screen.  No other route tells it, so nobody reads the
        screen without the window saying an agent is attached (WP-2401).  ``gone`` says whether the
        caller has left.  A coding agent's shell ends a long command, and a
        note handed to a dead one would be marked read and reach nobody.
        """
        with self._cond:
            p = self.agents_project((query.get("project") or [None])[0])
            desk = self._desk
            if not desk.attached:
                desk.attached = True
                self._agent_changed()
            if query.get("look"):
                return {"items": desk.unread(), "view": self._agent_sees()}
            try:
                seconds = float((query.get("seconds") or ["0"])[0])
            except ValueError:
                raise GuiError("seconds is a number", where=["seconds"]) from None
            # a fit that has ended goes under the name it ran with, and one still
            # running keeps its name when the agent only asks in passing
            going = self._agent_runs(p)
            desk.wait_begins(keep_title=bool(going) and seconds <= 0)
            self._agent_changed()
            end = time.monotonic() + min(max(seconds, 0.0), WAIT_MAX)
            while not (left := gone()) and not (
                    desk.unread() or self.closed or self.project is not p
                    or time.monotonic() >= end):
                self._cond.wait(min(max(end - time.monotonic(), 0.0), 1.0))
            try:
                if self.project is not p and not self.closed:
                    self.agents_project(str(p.path))
            except GuiError:
                # what was sent as the project closed stays unread, for the
                # next call after it is open again
                desk.wait_ends(heard=False)
                raise
            items = desk.wait_ends(heard=not left, waited=seconds > 0)
            self._agent_changed()
            return {"items": items}

    def agents_project(self, path: str | None) -> Project:
        """The project open here, refused where the agent attached to another.

        One this window renamed or moved since is the same project, unless an
        agent has another that was opened at the old place.
        """
        if path is None:
            return self._need_project()
        p, named = self.project, Path(path).resolve()
        if p is None or (named != p.path.resolve() and (
                named not in self._desk.was_at or named in self._desks)):
            # not "attach() again": that gives the other project, and an agent
            # sent there goes on with its work in the wrong one
            raise GuiError(f"the window no longer has {path} open. Your copy is safe, "
                           "and a fit running in it goes on. The same calls work again "
                           f"once the person has {Path(path).name} open: ask them, since "
                           "attach() now gives you what they have open instead",
                           code="NO_PROJECT" if p is None else "OTHER_PROJECT", status=409)
        return p

    def agents_fit(self):
        """The result behind ``live.result()`` and ``live.report()``, which each
        name a fit: refused at a step no fit gave."""
        return self._need_fit()

    def agent_working(self, body: dict) -> dict:
        """The agent names what it is doing; the panel shows it until it ends.

        A null ``title`` says that it has ended.
        """
        title = None if body.get("title", "") is None else _title(body)
        with self._cond:
            # a fit that has ended belongs to the work named before this
            self._agent_runs(self.agents_project(body.get("project")))
            self._desk.attached = True
            if title is None:
                self._desk.done()
            else:
                self._desk.working(title)
            self._agent_changed()
        return {"title": title}

    def agent_finish_without_proposal(self, body: dict) -> dict:
        """The agent ends a try it offers nothing from; the panel keeps a row."""
        title = _title(body)
        with self._cond:
            p = self.agents_project(body.get("project"))
            self._desk.attached = True
            self._agent_runs(p)
            rwp = self._desk.fits_told(title)
            self._desk.done()
            self._desk.row("no_proposal", len(p.history), title=title, rwp=rwp)
            self._agent_changed()
        return {"title": title}

    def agent_copies(self, body: dict) -> dict:
        """The folder this window looks in for an agent's fits, and where the
        project to copy is now."""
        with self._cond:
            p = self.agents_project(body.get("project"))
            desk = self._desk
            if desk.copies is None or not desk.copies.is_dir():
                root = desk.copies = Path(tempfile.mkdtemp(prefix="rietx-copies-")).resolve()
                desk.copy_runs = RunReader(lambda: root.glob(f"*/*/{LIVE_DIR}"))
            return {"folder": str(desk.copies), "project": str(p.path)}

    def agent_live(self, query: dict) -> dict:
        """The fit running in one of the agent's copies, with its curve.

        Reads the record every fit writes, in this window's own folder, so no
        path comes from the request.  ``since`` is the ``written`` time of the
        curve the page holds, which is then not sent again.  A fit that has
        ended leaves a row in the panel.  ``agent`` is what :meth:`agent` says
        the agent is doing, which goes stale with no event to say so.
        """
        with self._cond:
            p = self._need_project()
            going = self._agent_runs(p)
            agent = self._desk.state()
        if not going:
            return {"run": None, "agent": agent}
        run, st = going[-1], going[-1].status
        out = {"id": run.run_id, "stage": None, "n_stages": None, "rwp": None,
               "stopping": (run.path / runs.CANCEL_FILE).exists(), "written": None}
        if st is not None:
            out.update(stage=st.stage, index=st.index, n_stages=st.n_stages,
                       rwp=st.rwp)
            out["stopping"] = out["stopping"] or st.cancelled_by is not None
        try:
            snap = json.loads((run.path / runs.SNAPSHOT_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):  # no stage has ended yet
            return {"run": out, "agent": agent}
        out.update(written=snap["written"], drawn_stage=snap["stage"],
                   drawn_rwp=snap["statistics"]["rwp"])
        tt = snap["two_theta"]
        ours = p.data.x()[p.fitted_mask()]
        if tt and len(ours):
            out["range"] = narrower((tt[0], tt[-1]), (ours[0], ours[-1]))
        if (query.get("since") or [""])[0] != str(snap["written"]):
            out["curve"] = {"two_theta": tt, "y_calc": snap["y_calc"],
                            "y_background": snap["y_bkg"], "delta": snap["delta"]}
        return {"run": out, "agent": agent}

    def _agent_runs(self, p: Project) -> list[runs.Run]:
        """The fits running in the agent's copies; one that has ended gets a row."""
        going = []
        reader = self._desk.copy_runs
        for run, says in [] if reader is None else reader.look():
            copy = self._desk.meets(run)
            if says.state == "running":
                going.append(run)
            elif (st := run.status) is not None:
                self._desk.row("fit", len(p.history), state=says.state,
                               title=self._desk.title,
                               stopped=st.cancelled_by is not None, rwp=st.rwp,
                               copy=copy)
                self._agent_changed()
        return going

    def agent_stop(self, body: dict) -> dict:
        """Ask a fit in one of the agent's copies to stop, as Stop does here.

        The agent is told as well: a fit past its last evaluation ends without
        having read the request.
        """
        wanted = _need(body, "run")
        with self._cond:
            p = self._need_project()
            desk = self._desk   # another project can open during the look below
        root = desk.copies
        for folder in () if root is None else root.glob(f"*/*/{LIVE_DIR}/*"):
            if runs.run_id_for(folder) == wanted:
                runs.request_cancel(folder, who="the person, in the rietx window")
                with self._cond:
                    desk.send("stopped", len(p.history), node=p.refinement._head_id)
                    self._cond.notify_all()
                return {"stopping": wanted}
        raise GuiError(f"no fit of the agent's is called {wanted!r}",
                       code="NOT_FOUND", status=404, where=["run"])

    def _settings_follow(self, p: Project, stood: str, head: str) -> None:
        """Apply or take back the settings of the proposals a move crosses.

        A proposal's step was fitted under them, so it is shown and refitted
        under them, and the step the person left it for under theirs.  One they
        have changed since stays as they set it.
        """
        tree = p.history
        new, old = tree.ancestors(head), tree.ancestors(stood)
        tip_of = proposal_of(tree)
        # the window's own step that put the mode into the model is one more
        tip_of.update({k: k for k in tree.order if k not in tip_of
                       and PROPOSED_SETTINGS_NOTE in tree.nodes[k].notes})

        def governing(line: set[str]) -> dict[str, str]:
            """Setting name -> the last proposal on ``line`` that offered it."""
            return {name: tip_of[k] for k in tree.order if k in line and k in tip_of
                    for name in offered_settings(tree.nodes[tip_of[k]])}

        was, will = governing(old), governing(new)
        values: dict[str, Any] = {}
        for name in was.keys() | will.keys():
            now = _as_json(getattr(p.doc, name))
            mine = name not in was or now == self._offered(tree, was[name], name)[1]
            if will.get(name) == was.get(name):
                continue
            if name in will:
                if mine or not any(tip_of.get(k) == will[name] for k in old):
                    values[name] = self._offered(tree, will[name], name)[1]
                if name not in was:
                    # what they go back to is what they have as they take it
                    for tip in {tip_of[k] for k in new - old if k in tip_of}:
                        offered = offered_settings(tree.nodes[tip])
                        if name in offered and offered[name][0] != now:
                            offered[name][0] = now
                            tree.annotate(tip, notes={
                                PROPOSED_SETTINGS_NOTE: json.dumps(offered)})
            elif mine:
                first = next(tip_of[k] for k in tree.order if k in old - new and k in tip_of
                             and name in offered_settings(tree.nodes[tip_of[k]]))
                values[name] = self._offered(tree, first, name)[0]
        # a mode the model now on screen cannot be fitted under stays behind
        if method_mod.conflict(p.refinement.structure, values.get("mode", p.doc.mode)):
            values.pop("mode", None)
        if values:
            self.project_patch(values)

    @staticmethod
    def _offered(tree, tip: str, name: str) -> list:
        return offered_settings(tree.nodes[tip])[name]

    def _agent_changed(self) -> None:
        self._agent_n += 1
        self._cond.notify_all()

    def _agent_follows(self, leaving: Project | None) -> None:
        """Another project than ``leaving``, or none, is open now.

        The mode was about the one that closed.  The desk is kept for the next
        time it opens, since its agent goes on in its copies (WP-2438).
        """
        self._agent_mode = "approval"
        self._agent_held = {}
        self._agent_taken = None
        if leaving is not None and (self._desk.attached or self._desk.copies):
            self._desk.left()
            self._desks[Path(leaving.path).resolve()] = (leaving.history.header, self._desk)
        self._desk = AgentDesk()
        if self.project is not None:
            header, desk = self._desks.pop(Path(self.project.path).resolve(), (None, None))
            # a project made anew in the same folder is not the one the agent had
            if desk is not None and header == self.project.history.header:
                self._desk = desk
        self._agent_n += 1

    def _why_held(self, tip: str, *, waited: bool) -> str | None:
        """The ``WAITING`` key that keeps ``tip`` for the person, or ``None``."""
        p = self._need_project()
        tree = p.history
        if self._agent_mode == "approval":
            return "approval"
        if waited:
            return "running"
        if self.recovery()["draft"] is not None:
            return "unapplied"
        head = p.refinement._head_id
        line = tree.ancestors(tip)
        # a fast-forward: taken from anywhere else, the steps the person has
        # made since the copy would leave the screen
        if head not in line:
            return "moved"
        new = set(line) - set(tree.ancestors(head))
        # an accepted one is off the person's line only because they left it,
        # by Go back or an undo, and auto would otherwise bring it straight back.
        # Offered again it has no answer, and is held here until it gets one
        if any(proposal_answer(tree.nodes[k].notes)
               or self._agent_held.get(k) == "declined" for k in new):
            return "declined"
        # what they sent may be about this very step, as a stop or a "not that" is
        if any(i["kind"] != "accepted" for i in self._desk.unread()):
            return "unread"
        return None

    def _agent_take(self, tip: str, *, accepted: bool = False) -> None:
        """Make ``tip`` the working state and remember where the person was.

        Go back from one auto took returns past the others it took before, to the
        step the person last chose.  One they accepted is such a step.
        """
        head = self._need_project().refinement._head_id
        before = self._agent_taken
        if accepted or before is None or before["node"] != head or before["accepted"]:
            before = {"from": head, "count": 0}
        waiting = self._proposals(tip, head)
        out = self.history_checkout({"node_id": tip}, _by_window=True)
        self._agent_taken = {"from": before["from"], "node": tip, "accepted": accepted,
                             # what a plain ``checkout`` would have set otherwise,
                             # for the Console
                             "kept": out["kept"],
                             "count": before["count"] + len(waiting)}

    def _proposals(self, tip: str, since: str | None = None) -> list[str]:
        """The proposed steps on ``tip``'s line that are not on ``since``'s."""
        tree = self._need_project().history
        line = tree.ancestors(tip) - (tree.ancestors(since) if since else set())
        return [k for k in tree.order
                if k in line and PROPOSED_NOTE in tree.nodes[k].notes]

    def _agent_note(self, steps: list[str], answer: str) -> None:
        """Write the person's answer on each proposed step.

        The log's head is left alone: Decline is answered during a run too,
        whose worker may have committed a step it has not stood at yet.
        """
        p = self._need_project()
        for k in steps:
            notes = p.history.nodes[k].notes
            if notes.get(PROPOSAL_ANSWER_NOTE) != answer:
                # a reason belongs to the answer it came with
                stale = {PROPOSAL_REASON_NOTE: ""} if notes.get(PROPOSAL_REASON_NOTE) else {}
                p.history.annotate(k, notes={PROPOSAL_ANSWER_NOTE: answer, **stale})
            self._agent_held.pop(k, None)

    def _agent_waiting(self, p: Project) -> tuple[list[str], list[str]]:
        """The proposed steps with no answer, and those another does not go on from."""
        tree, head = p.history, p.refinement._head_id
        return projectlist.waiting(
            tree.order, {k: node.parents for k, node in tree.nodes.items()},
            {k: node.notes for k, node in tree.nodes.items()}, head)

    @staticmethod
    def _agent_left(p: Project) -> list[str]:
        """The answered proposals off the person's line, which Accept takes again."""
        mine = p.history.ancestors(p.refinement._head_id)
        return [k for k in p.history.order if k not in mine
                and PROPOSED_NOTE in (notes := p.history.nodes[k].notes) and proposal_answer(notes)]

    def _agent_notice(self, p: Project) -> dict | None:
        tree, head = p.history, p.refinement._head_id
        waiting, tips = self._agent_waiting(p)
        taken = self._agent_taken
        if tips:
            tip, state, since = tips[-1], "waiting", head
            line = tree.ancestors(tip)
            count = sum(k in line for k in waiting)
        elif taken is not None and taken["node"] == head:
            tip, state, since = head, "current", taken["from"]
            count = taken["count"]
        else:
            return None
        node = tree.nodes[tip]
        apart = CHANNELS & offered_settings(node).keys()
        return {"state": state, "node": tip, "from": since, "count": count,
                "more": max(len(tips) - 1, 0), "why": _why(node),
                "title": node.notes.get(PROPOSED_TITLE_NOTE),
                "held": self._agent_held.get(tip),
                # two fits over different channels have no before and after
                "rwp_before": None if apart else _rwp_behind(tree, since),
                # a proposal that ran no fit has no Rwp of its own to show
                "rwp": _rwp_behind(tree, tip, tree.ancestors(since))}

    def history_branch(self, body: dict) -> dict:
        """Check a node out **and name it** — which is what a branch is here.

        Worth being explicit, because the word promises something this DAG does
        not have: there are no moving refs, only ``head``.  A fork appears when
        you run a stage from a node that already has a child, so "branch" is not
        a separate act — the useful half is *naming the fork point* so a history
        panel can label the lane, and that is a tag.  ``Refinement.branch``
        (a second in-process working tree over one tree) has no meaning for a
        one-project session and is not what this route calls.
        """
        p = self._need_project()
        node_id = _need(body, "node_id")
        name = str(body.get("name") or "").strip()
        # the tag first: it refuses (an unknown node, the reserved 'head')
        # before it writes, and a checkout of a node that resolved does not
        # refuse, so a refused branch has moved nothing (WP-2126).  Checked
        # out first, a refused name left the head moved.
        self._require_idle()
        if name:
            self.history_tag({"node_id": node_id, "name": name})
        out = self.history_checkout({"node_id": node_id})
        return {"branched_from": p.history.resolve(node_id), "name": name, **out}

    def history_tag(self, body: dict) -> dict:
        p = self._need_project()
        try:
            p.history.tag(_need(body, "node_id"), _need(body, "name"))
        except (KeyError, ValueError) as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None
        return {"tags": {k: v for k, v in p.history.refs.items() if k != "head"}}

    def history_annotate(self, body: dict) -> dict:
        p = self._need_project()
        # an edit's label is the window's, so a person's own says that it is
        theirs = {} if body.get("label") is None else {NOTED_BY_NOTE: PERSON}
        try:
            p.history.annotate(_need(body, "node_id"), label=body.get("label"),
                               notes={**theirs, **(body.get("notes") or {})},
                               scores=body.get("scores") or {})
        except KeyError as exc:
            raise GuiError(str(exc), code="NOT_FOUND", status=404) from None
        return {"annotated": p.history.resolve(body["node_id"])}

    # ------------------------------------------------------------------
    # exports
    # ------------------------------------------------------------------
    def export(self, kind: str, body: dict) -> dict:
        """Write an export into ``<project>/exports/``, or into a chosen folder.

        Idle-only, and not because it writes: ``write_cif`` and the reflection
        table read the *compiled model*, which a running stage owns.

        Four gates.  A kind no set names describes a fit and needs one, or a
        fitted step that can vouch for it (:meth:`_need_own_fit`).  ``_EXPORT_AT_A_STEP`` names the
        kinds that need only a calculated curve.  ``_EXPORT_MODEL_ONLY`` names the kinds that describe the model instead
        and are answered from the project alone.  ``_EXPORT_SERIES`` names the
        kinds that describe the last series answer and need one (WP-2243 task
        12).

        ``directory`` is the File menu's Export dialog (WP-2133), which starts
        in the folder holding the project (:meth:`_save_in`), after File › Export
        in the document apps.  It passes the folder browser's containment gate, and a file
        already there is refused (``DESTINATION_EXISTS``) unless the request
        says ``overwrite``: the dialog shows the refusal and asks first, because
        a replaced file has no undo.  Without ``directory`` the export goes to
        ``exports/`` and replaces its namesake, as it always has.
        """
        self._require_idle(writes=False)
        p = self._need_project()
        if kind not in EXPORT_DEFAULTS:
            raise GuiError(f"unknown export {kind!r}; "
                           f"available: {sorted(EXPORT_DEFAULTS)}",
                           code="NOT_FOUND", status=404)
        series = self._need_series_answer() if kind in _EXPORT_SERIES else None
        if kind not in _EXPORT_MODEL_ONLY and kind not in _EXPORT_SERIES:
            self._find_esds()
        if kind in _EXPORT_AT_A_STEP:
            self._need_result()
        elif kind in _EXPORT_OF_A_FIT:
            self._need_own_fit()
        if kind == "script" and not isinstance(body.get("script"), str):
            raise GuiError("a script export carries the script's text as `script`",
                           where=["script"])
        if kind in _EXPORT_FOREIGN:
            # atoms are what the writer states, so the phases are asked for
            # them; a Pawley phase that keeps its own is written from those
            # (WP-2393).  Le Bail's phases carry no scale to state
            bare = [ph.name for ph in p.refinement.structure.phases
                    if is_scaffold_phase(ph)]
            if bare or p.doc.mode == "lebail":
                what = (f"phase {', '.join(map(repr, bare))} has" if bare
                        else "a Le Bail project has")
                raise GuiError(
                    f"{what} no atoms to write; the {kind} writer states a "
                    f"structure, so it needs phases fitted from one",
                    code="EXPORT_UNAVAILABLE", status=409)
        if kind in _EXPORT_FOREIGN and body.get("preview"):
            return self._export_preview(kind, p)
        filename = body.get("filename") or EXPORT_DEFAULTS[kind]
        if body.get("directory"):
            target = self._export_elsewhere(body["directory"], filename)
        else:
            target = self._export_target(filename)
        companion = (target.with_name(target.stem + _EXPORT_COMPANION[kind])
                     if kind in _EXPORT_COMPANION else None)
        if companion is not None and companion.name.lower() == target.name.lower():
            # `x.xye` for TOPAS, `x.instprm` for GSAS-II, `x.prm` for GSAS: the
            # second file would be written over the first (case-blind, as the
            # macOS default volume is)
            raise GuiError(
                f"{target.name!r} is the name of the {companion.suffix} file "
                f"written beside it; choose another name", where=["filename"])
        if body.get("directory") and not body.get("overwrite"):
            _refuse_existing(target, "filename")
            if companion is not None:
                _refuse_existing(companion, "filename")
        ref = p.refinement
        notes: list = []
        try:
            if kind in _EXPORT_FOREIGN:
                _write_foreign(kind, p, target, companion, notes)
            elif kind == "script":
                target.write_text(body["script"], encoding="utf-8")
            elif kind == "series_table":
                # every curve the Results step plots, the fractions included
                series.write_csv(target, paths=series_mod.shown_paths(series))  # type: ignore
            elif kind == "instrument_profile":
                from ..io.instrument_profile import save_instrument_profile

                save_instrument_profile(ref.instrument, target)
            elif kind == "cif":
                ref.write_cif(target)
            elif kind == "reflections":
                ref.write_reflection_table(target)
            elif kind == "qpa":
                ref.write_qpa_table(target)
            elif kind == "html":
                from ..viz.html import write_html

                write_html(ref._file_result(), str(target))
            else:
                target.write_text(ref._file_result().model_dump_json(indent=2),
                                  encoding="utf-8")
        except RuntimeError as exc:
            # "no QPA on this result (Rietveld fits only)" is the interesting
            # one: a Le Bail fit has no weight fractions, and saying so beats
            # writing an empty table
            raise GuiError(str(exc), code="EXPORT_UNAVAILABLE", status=409) from None
        except ValueError as exc:
            # a foreign writer refuses what its format cannot state (FullProf's
            # S_L/D_L for rietx's axial divergence, an absorption TOPAS has no
            # measured mapping for), in words naming the field: those words are
            # the answer, and the dialog shows them.  The CIF writer refuses a
            # modulated phase the same way (WP-2420)
            if kind not in _EXPORT_FOREIGN and kind != "cif":
                raise
            raise GuiError(str(exc), code="EXPORT_UNAVAILABLE", status=409) from None
        except OSError as exc:
            # a folder the person chose may be read-only, or hold a folder of
            # the file's name: a refusal the dialog shows, never a 500
            raise GuiError(f"could not write {target}: {exc}",
                           where=["directory"]) from None
        out = {"kind": kind, "path": str(target), "name": target.name,
               "bytes": target.stat().st_size}
        if kind in _EXPORT_FOREIGN:
            # what the writer changed, narrowed or left out, in its own words
            # (``EXPORT_SETTING_CHANGED`` and the ``*_NOT_WRITTEN``/
            # ``*_NARROWED`` diagnostics): the console prints them, since a
            # file that ran in another program is no evidence that it states
            # what rietx computed
            out["files"] = [target.name] + ([companion.name] if companion else [])
            out["notes"] = _export_notes(notes)
            if kind == "gsas":
                out["title"] = _gsas_title(target)
        return out

    def _export_preview(self, kind: str, p: Project) -> dict:
        """What the export dialog lists before Export: the writer's own notes.

        The maintainer's ruling of 2026-12-17 (WP-2378): pick the program, see
        which settings it cannot carry and what the file holds instead, then
        export anyway.  The list is the writers' own, from a write into a
        temporary folder that is then thrown away, so the dialog can never say
        something the file does not do.  A refusal that remains (a name the
        format cannot spell) comes back as the 409 the export would raise.
        """
        import tempfile

        from ..io.projects.export_loss import Loss, collecting

        notes: list = []
        with (tempfile.TemporaryDirectory(prefix="rietx-export-preview-") as tmp,
              collecting() as losses):
            target = Path(tmp) / EXPORT_DEFAULTS[kind]
            companion = (target.with_name(target.stem + _EXPORT_COMPANION[kind])
                         if kind in _EXPORT_COMPANION else None)
            try:
                _write_foreign(kind, p, target, companion, notes)
            except ValueError as exc:
                raise GuiError(str(exc), code="EXPORT_UNAVAILABLE",
                               status=409) from None
        if kind != "topas":
            # the project's own settings, which only TOPAS's whole input
            # carries (its data cropped to the limits, `exclude` inside them);
            # the other writers take no pattern, so the session names them
            if p.doc.two_theta_limits is not None:
                losses.append(Loss(("pattern",), "2θ range"))
            if p.doc.excluded_regions:
                losses.append(Loss(("pattern",), "Excluded regions"))
        return {"kind": kind, "preview": True, "notes": _export_notes(notes),
                "lost": _export_lost(losses, p.refinement.structure),
                "manual": f"{_about.docs_base(_VERSION)}/{_EXPORT_MANUAL[kind]}"}

    def _need_series_answer(self) -> Any:
        """The last completed series answer, or the refusal ``series_result`` gives.

        The Save table export reads it (WP-2243 task 12).  Export is idle-only,
        so no series is in flight here.
        """
        with self._cond:
            entry = self._series_run
        if entry is None:
            raise GuiError(
                "no series has completed in this session yet; stage the "
                "patterns with PUT /api/series, then POST /api/series/run",
                code="NO_SERIES_RESULT", status=409)
        return entry["result"]

    def _export_elsewhere(self, directory: Any, filename: str) -> Path:
        """``directory/filename`` for the Export dialog, refused where it may not go."""
        folder = self._browsable_folder(directory)
        name = str(filename).strip()
        reason = "it begins with a dot" if name.startswith(".") else why_not(name)
        if reason:
            raise GuiError(f"{filename!r} is not a file name: {reason}",
                           where=["filename"])
        return folder / name

    def _export_target(self, filename: str) -> Path:
        p = self._need_project()
        root = p.exports_dir.resolve()
        root.mkdir(parents=True, exist_ok=True)
        target = (root / filename).resolve()
        if not target.is_relative_to(root):
            raise GuiError(f"{filename!r} escapes the project's exports directory",
                           where=["filename"])
        if reason := why_not(target.name):
            raise GuiError(f"{filename!r} is not a file name: {reason}",
                           where=["filename"])
        return target

    # ------------------------------------------------------------------
    # internals
    # ------------------------------------------------------------------
    def _adopt(self, project: Project, claim: "_writer.Claim | None" = None, *,
               started: float | None = None) -> None:
        started = time.monotonic() if started is None else started
        with self._cond:
            self._let_go()      # the project this window is leaving
            self._claim, self._stopped, self._refused = claim, None, None
            leaving, self.project = self.project, project
            self._agent_follows(leaving)
            # the ring is the old project's and goes; ``_seq`` keeps rising, as
            # it does across runs, because a page that stays open across the
            # open holds a cursor into it (WP-2237): reset to 0, that cursor
            # skipped the new project's events up to the old count
            self._events.clear()
            self._n_eval = 0
            self._run = _idle_run()
            self._last_rwp = None
            self._index_result = None
            self._extinction = None
            self._peak_ed = None
            # a series is staged against a project's protocol and warm-started
            # from its models, so another project's series is not this one's
            self._series = series_mod.SeriesSetup()
            self._series_run = None
            self._series_live = None
            self._series_reads = {}
            self._series_withheld = {}
            self._series_first = None
            self._drawing = None    # the last project's
            self._draw_opened(started)
            self._cond.notify_all()
        self._remember(project)
        self._series_restore(project)

    def _remember(self, project: Project) -> None:
        """Put ``project`` at the head of the recent list, with its phases.

        The phases are written here, while the project is open, because the
        start screen names each one with its space group (WP-2131) and reading
        every listed project's history to find them would cost a log parse per
        row.  They are a label as of the last open, never a second authority:
        the history is the model.
        """
        entry = {"path": str(Path(project.path).resolve()), "opened_utc": _utcnow(),
                 "phases": [[ph.name, ph.space_group]
                            for ph in project.refinement.structure.phases]}
        with self._state_turn():
            kept = [_recent_entry(e) for e in self._recent_raw()
                    if str(e.get("path", "")) != entry["path"]]
            self._write_recent([entry, *kept])

    def _write_recent(self, entries: list[dict]) -> None:
        try:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            (self.state_dir / "recent.json").write_text(
                json.dumps(entries[:_MAX_RECENT], indent=2), encoding="utf-8")
        except OSError:
            pass  # a read-only home is not a reason to fail opening a project

    def _need_project(self) -> Project:
        if self.project is None:
            if self._refused is not None:
                writer = _writer.other_writer(self._refused)
                if writer is not None:
                    raise self._in_use(self._refused, writer)
                self._refused = None    # free now: an ordinary empty window
            raise GuiError("no project is open; POST /api/project/new or "
                           "/api/project/open first",
                           code="NO_PROJECT", status=409)
        # every verb that commits a step comes through here, and a step this
        # window commits is the person's (WP-2398)
        self.project.history._marks[MADE_BY_NOTE] = PERSON
        return self.project

    def _need_result(self):
        p = self._need_project()
        result = p.refinement.result_  # read once: the worker swaps it wholesale
        if result is None:
            raise GuiError(self._why_no_answer(), code="NO_RESULT", status=409)
        return result

    def _why_no_answer(self) -> str:
        """Why no answer is on hand, naming the last fit where there was one.

        An edit of the model drops the answer, which described the values before
        it.  A step whose curve could not be drawn again has none either.
        """
        p = self._need_project()
        head = node = p.history[p.refinement._head_id]
        if self._undrawn is not None and self._only_ticked(p, self._undrawn[0]):
            return f"the curve of step {head.id} could not be drawn: {self._undrawn[1]}"
        if self._drawing is not None and self._only_ticked(p, self._drawing_head):
            return f"the curve of step {head.id} is being computed. Try again shortly"
        while node.metrics.statistics is None and node.parent is not None:
            node = p.history[node.parent]
        if node.metrics.statistics is None:
            return "no fit has been run up to this step. Run one first"
        if node is head:
            return (f"the curve of step {node.id}'s fit is not on hand, since a step "
                    "keeps none. Run a fit first")
        return (f"the model was edited after the last fit, step {node.id}. Run a fit, "
                f"or go back to step {node.id} in the history")

    def _need_fit(self):
        """:meth:`_need_result`, refused where the curve on screen is no fit's.

        A file's reader would take a calculated step for a converged fit, and
        ``write_cif`` would print the last fit's esds beside its edited values.
        """
        result = self._need_result()
        if not self._is_fit(result):
            raise GuiError(f"step {result.node_id} was never fitted: its curve is "
                           "calculated at its values. Refine from it first",
                           code="NO_RESULT", status=409)
        return result

    def _need_own_fit(self):
        """:meth:`_need_fit`, refused where the step cannot vouch for the file
        (:meth:`_unwritable`)."""
        result = self._need_fit()
        why = self._unwritable(result)
        if why is not None:
            raise GuiError(why, code="NO_RESULT", status=409)
        return result

    def _require_idle(self, *, writes: bool = True) -> None:
        """Refuse a verb while a run is in flight, and one that ``writes`` the
        project once it is no longer this window's to write (WP-2397)."""
        if writes:
            self._look_for_writer()
        with self._cond:
            if self._state != "idle":
                raise GuiError(
                    f"a refinement is {self._state}; this verb would change the "
                    "model a compiled stage was built from (frozen-per-stage "
                    "discreteness). Cancel it or wait for it to finish.",
                    code="RUN_IN_FLIGHT", status=409)
            if writes and self._stopped is not None:
                d = self._stopped
                raise GuiError(
                    f"{d['name']} is in use by {d['who']}. This window no longer "
                    "writes to it" if d["reason"] == "in_use" else
                    f"{d['name']} was changed by another program. This window no "
                    "longer writes to it. Open it again to go on",
                    code=("PROJECT_IN_USE" if d["reason"] == "in_use"
                          else "PROJECT_CHANGED"), status=409, details=[d])

    def _refuse_unfreed(self, p: Project, plan, *, series: bool = False) -> None:
        """Refuse a plan that leaves a ticked row out, in the page's words.

        The status bar has half its width for them, so the names come last: a
        bar too narrow cuts those, and its tooltip shows them whole.

        The library refuses it too (WP-2341, D1), with python's way out.  A
        series runs a plan and has no Refine ticked to offer.
        """
        self._require_idle()
        try:
            missing = p.refinement._unfreed_settings(plan, p.doc.mode)
        except ValueError as exc:
            raise GuiError(str(exc), where=["plan"]) from None
        if missing:
            shown = ", ".join(missing[:3])
            more = f" and {len(missing) - 3} more" if len(missing) > 3 else ""
            what, it = (("a ticked parameter", "it") if len(missing) == 1 else
                        (f"{len(missing)} ticked parameters", "them"))
            raise GuiError(
                f"No stage frees {what}. {'Add' if series else 'Press Refine ticked, add'} "
                f"{it} to a stage, or untick {it}: {shown}{more}.",
                code="PLAN_LEAVES_TICKED", where=missing)

    def _effective_plan(self, override: Any = None):
        """The plan a run would use: an override, the document's, or the default."""
        p = self._need_project()
        if override is not None:
            return resolve_plan(_as_plan_argument(override), *self._method_now(p)[:2])
        if p.doc.plan is not None:
            return p.doc.plan.to_plan()
        return resolve_plan("mccusker_default", *self._method_now(p)[:2])


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
#: a Refine ticked run's name, which the page reads (``gui/src/lib/refine.ts``)
TICKED_RUN = "cycle"

#: what a run of each kind reads off its request beside ``kind``
_RUN_KEYS = {"fit": ("plan", "ticked", "staged"), "stage": ("stage",), "index": (),
             "extinction": ("candidate", "max_classes"),
             "series": ("plan",), "series_first": ("plan",)}


def curve_arrays(tt_all, y_all, keep, res, *, weighted: bool,
                 header: dict | None = None) -> Packed:
    """:func:`rietx.viz.packed.curve_arrays`, whose refusal is a 409 here.

    The builder moved to ``viz`` so the file ``write_html`` writes draws the
    payload these routes send (WP-1461, task 10). A result off the pattern's
    channels is a run to repeat, which is what a 409 says.
    """
    try:
        return _packed.curve_arrays(tt_all, y_all, keep, res, weighted=weighted,
                                    header=header)
    except _packed.OffPattern as exc:
        raise GuiError(str(exc), code="RESULT_NOT_ON_PATTERN", status=409) from None


def _view_fields(diagnostics: list, items: list[dict]) -> None:
    """Stamp how each diagnostic prints onto its dump (WP-2037): whether in
    full, and the purposes it is a warning under.  Both come from
    ``diagnostic_view``, the one filter every renderer calls, so a panel lays
    the rows out and never derives either, whichever list they came from: a
    result's, or what reading the project repaired (WP-1522)."""
    from ..schemas.results import diagnostic_view

    view = {id(row.diagnostic): row for row in diagnostic_view(diagnostics)}
    for d, item in zip(diagnostics, items, strict=True):
        item["full"] = view[id(d)].full
        item["warning_under"] = list(view[id(d)].warning_under)


def _viewed(diagnostics: list) -> list[dict]:
    """``diagnostics`` as JSON dumps in stored order, each with its view's
    fields (``_view_fields``)."""
    items = [d.model_dump(mode="json") for d in diagnostics]
    _view_fields(diagnostics, items)
    return items


#: What a node's record gains after its commit, through ``tree.annotate``: a
#: step the person named is still the step the copy holds.
_AFTER_COMMIT = {"label", "notes", "scores"}


def _title(body: dict) -> str:
    """A title the panel can show as a row, or the refusal's own words."""
    try:
        return check_title(body.get("title"))
    except ValueError as exc:
        raise GuiError(str(exc), where=["title"]) from None


def _as_json(value):
    """A setting as it comes back from a note."""
    return json.loads(json.dumps(value))


def _why(node) -> str:
    """The sentence a proposed step is shown with."""
    return node.label or node.notes[PROPOSED_NOTE]


def _rwp_behind(tree, node_id: str, stop: set[str] = frozenset()) -> float | None:
    """Rwp of the last fit at or before a step, along first parents.

    ``None`` where the walk reaches a step in ``stop`` first.
    """
    while True:
        if node_id in stop:
            return None
        node = tree.nodes[node_id]
        if node.metrics.statistics is not None:
            return node.metrics.statistics.rwp
        if not node.parents:
            return None
        node_id = node.parents[0]


def _step_content(node) -> str:
    """A step's record without what ``tree.add`` stamps on it or a note adds."""
    return node.model_dump_json(
        exclude=_AFTER_COMMIT | {"id", "parents", "created_utc", "schema_version"})


def _calls_setting(now: tuple, then: tuple, method: tuple) -> list[str]:
    """The calls that set ``now``'s regions, range, mode and plan over
    ``then``'s (``Project._settings_in_force``), for the Console.  ``method`` is
    what a preset's name is read under, ``PlanSpec.preset_name``'s arguments."""
    calls = (f"p.set_excluded_regions({now[0]!r})", f"p.doc.two_theta_limits = {now[1]!r}",
             f"p.doc.mode = {now[2]!r}", f"p.doc.plan = {_plan_as_python(now[3], method)}")
    return [call for call, a, b in zip(calls, now, then, strict=True) if a != b]


def _tick(ref, paths: list[str], vary: bool) -> list[str]:
    """``ref.set_vary`` over the paths it changes, which are returned.

    ``set_vary`` records a step where it changed nothing.  The Console prints no
    line for that one, so the script would number each later step one behind.
    """
    changed, said = ref._write_vary(paths, vary, record_unchanged=False)
    for message in said:
        warnings.warn(message, UserWarning, stacklevel=2)
    return sorted(changed)


def _stage_call(spec: StageSpec) -> str:
    """A stage run as the Console prints it: each field that is not the
    stage's default, so the line runs the stage that ran."""
    fields = StageSpec.model_fields
    extras = "".join(
        f", {name}={value!r}" for name, value in spec
        if name not in ("name", "turn_on", "turn_off") and value != fields[name].default)
    off = f", turn_off={json.dumps(spec.turn_off)}" if spec.turn_off else ""
    return (f"p.run_stage(rx.Stage({json.dumps(spec.name)}, "
            f"{json.dumps(spec.turn_on)}{off}{extras}))")


def _index_call(controls, limits: tuple | None) -> str:
    """The search as the Console prints it: every setting of the search form
    that is not its default, and the project's 2θ range."""
    from ..schemas.indexing import SearchSpecSpec

    said = {}
    search = controls.search.model_dump(exclude_defaults=True)
    preset = search.pop("preset", None)
    if search:
        fields = ", ".join(f"{name}={value!r}" for name, value in search.items())
        said["spec"] = f"rx.{SearchSpecSpec.__name__}({fields}).to_spec()"
    if preset is not None:
        said["preset"] = repr(preset)
    default = type(controls)()
    for name, field in (("engines", "engines"), ("validate", "validate_candidates"),
                        ("check_top", "check_top"), ("formula", "formula"),
                        ("temperature", "temperature")):
        value = getattr(controls, field)
        if value != getattr(default, field):
            said[name] = repr(value)
    if limits is not None:
        said["two_theta_limits"] = repr(limits)
    return ("result = rx.index_pattern(peaks, data=data, instrument=instrument"
            + "".join(f", {name}={value}" for name, value in said.items()) + ")")


def _plan_as_python(plan: PlanSpec | None, method: tuple) -> str:
    """An expression that gives ``plan``: a preset by its name, any other whole."""
    if plan is None:
        return "None"
    name = plan.preset_name(*method)
    # a name also covers a preset stored with no closing stage, which the
    # preset's own expansion does not say
    if name and PlanSpec.from_plan(resolve_plan(name, *method[:2])) == plan:
        return ("rx.PlanSpec.from_plan(rx.strategy.staged.resolve_plan("
                f"{name!r}, {method[0]!r}, {method[1]!r}))")
    return ("rx.PlanSpec.model_validate_json("
            f"{plan.model_dump_json(exclude_defaults=True)!r})")


def tree_payload(tree) -> dict:
    """A history tree as nodes a client can draw, without any node's full state.

    ``GuiSession.history``'s body, taking the tree explicitly: a series is N
    trees (one per pattern, each pinned to its own data fingerprint), and the
    panel that walks into one of them needs the same node shape the project's own
    history panel already renders — `lib/history.ts`'s lane layout is reusable
    only if the payload is identical.
    """
    tags: dict[str, list[str]] = {}
    for name, node_id in tree.refs.items():
        if name != "head":
            tags.setdefault(node_id, []).append(name)
    # before the steps are read: a run commits meanwhile, and the head sent
    # must be one of the steps sent
    head = tree.head
    children = tree._children_by_node()
    nodes = []
    for node_id in tree.order:
        node = tree.nodes[node_id]
        stats = node.metrics.statistics
        nodes.append({
            "id": node.id, "parents": list(node.parents),
            "label": node.label, "created_utc": node.created_utc,
            "kind": node.action.kind, "name": node.action.name,
            "action": node.action.model_dump(mode="json"),
            "api_call": node.action.api_call(),
            "status": node.metrics.status,
            "n_iterations": node.metrics.n_iterations,
            "rwp": None if stats is None else stats.rwp,
            "gof": None if stats is None else stats.gof,
            "n_free": None if stats is None else stats.n_free_parameters,
            "n_diagnostics": len(node.diagnostics),
            "diagnostics": [d.model_dump(mode="json") for d in node.diagnostics],
            "tags": tags.get(node.id, []),
            "children": [c.id for c in children.get(node.id, [])],
            "scores": dict(node.scores), "notes": dict(node.notes),
        })
    return {"tree_id": tree.header.tree_id, "head": head,
            "root": None if tree.root is None else tree.root.id,
            "n_nodes": len(tree), "nodes": nodes, "turns": turns(tree, head)}


def _summarize_refinement(result, _token) -> dict:
    """The run-record fields a finished fit or stage supplies."""
    out = {"status": result.status, "rwp": result.statistics.rwp,
           "gof": result.statistics.gof, "node_id": result.node_id,
           "completed_stages": [s.name for s in result.stages]}
    # The Le Bail alternation's own verdict (WP-1323).  A result's diagnostics
    # are on no panel and a node's cannot hold this one, which is added after
    # the nodes are committed, so the run record is where a person sees why
    # the passes stopped and which was kept.
    stop = next((d for d in result.diagnostics
                 if d.code == "LEBAIL_ALTERNATION_STOPPED"), None)
    if stop is not None:
        out["lebail"] = {"stopped": stop.message, "level": stop.level,
                         "suggestion": stop.suggestion}
    return out


def _same_as_settings(p: Project, ticked) -> bool:
    """Whether ``p.fit()`` would run ``ticked``, the plan of the free rows.

    It would not where a plan's run left rows free that nobody set, or where a
    scale or the background is neither ticked nor fixed, which ``fit`` refuses.
    """
    if ticked is None:
        return False
    try:
        return p.refinement._plan_from_flags(p.doc.mode) == ticked
    except ValueError:
        return False


def _how_ran(ref, before: int) -> dict:
    """How the fit that just returned ran: in one stage or in stages, and why
    (WP-2227, the maintainer's rulings of 2026-11-22).

    Read off the one authority, the refinement's own record of the choice
    ``fit`` made (``_refit_how``, WP-2224), which :meth:`Refinement.summary`
    prints from too, and served with that line (``plan_line``) for the
    Console.  ``ran`` is ``"one_stage"`` or ``"stages"``; ``reason`` is
    ``"converged"``, ``"released"`` (``released`` the paths the last fit held,
    ``families`` their help keys in order), ``"fallback"`` (``diverged``
    whether the discarded one-stage fit diverged, read off its last node of
    the ones this fit added past ``before``: a result's status is its last
    stage's, and ``WARM_REFIT_REJECTED`` says "diverged" off that one) or
    ``None``, a first fit's plan.  ``"asked"`` is a run with In stages cleared.
    """
    from ..help import help_key_for

    how = ref._refit_how
    out: dict = {"ran": "stages", "reason": None, "plan_line": ref._plan_line()}
    if how == "single":
        out.update(ran="one_stage", reason="converged")
    elif how == "asked":
        out.update(ran="one_stage", reason="asked")
    elif how == "fallback":
        tree = ref.history
        discarded = ([] if tree is None else
                     [tree.nodes[n] for n in tree.order[before:]
                      if tree.nodes[n].notes.get("refit_discarded")
                      and tree.nodes[n].action.kind == "stage"])
        out.update(reason="fallback", diverged=bool(discarded) and (
            discarded[-1].metrics.status == "diverged"))
    elif isinstance(how, list):
        families: list[str] = []
        for path in how:
            key = help_key_for(path) or path
            if key not in families:
                families.append(key)
        out.update(reason="released", released=list(how), families=families)
    return out


def _summarize_index(result, token) -> dict:
    """The run-record fields a finished indexing search supplies.

    No Rwp, no node — an ``IndexingResult`` is not a refinement.  The status is
    read off the token because a cancelled search *returns* what it has rather
    than raising (it has no seeded stage to abandon).
    """
    cancelled = token is not None and bool(token)
    return {"status": "cancelled" if cancelled else "completed",
            "completed_stages": [f"engine:{name}"
                                 for name in result.engines_run]}


def _series_stage_name(data: dict, index: Any) -> str:
    """What the progress pill says while a series pattern is being fitted.

    The label alone would be a lie twice over on the same number: a
    ``direction="both"`` run walks every pattern a second time in reverse (so the
    counter goes 1…N and back to 1, which reads as a restart unless the pass is
    named), and a rejected pattern is fitted **up to three times** by design —
    the warm fit, then each rung of the escalation ladder that judges it
    (WP-1051).  Both facts are already on the event's open ``data``; this is the
    two of them made readable.

    The rung is read off ``series_rung``, which the chain stamps on restarts
    only, so a pattern's first attempt is unsuffixed — including the first
    pattern of a chain, which runs the cold rung without being a rescue.
    """
    name = str(data.get("series_label") or index)
    if data.get("series_pass") == "backward":
        name += " (backward)"
    restart = {"warm_staged": " (staged restart)", "cold": " (cold restart)"}
    return name + restart.get(str(data.get("series_rung") or ""), "")


def _summarize_first_fit(result, token) -> dict:
    """The run-record fields a finished First fit supplies (WP-2243 task 9).

    A fit's own, less its node: the node is in the member's tree, held in
    memory, never in the project's history, so a client must not look for it
    there.
    """
    return {**_summarize_refinement(result, token), "node_id": None}


def _walk_start(setup) -> int:
    """The place in the staged list where the series' first walk starts:
    the last pattern for ``direction="backward"``, else the first."""
    return len(setup.members) - 1 if setup.direction == "backward" else 0


def _fit_settings(doc) -> tuple:
    """The project settings a First fit reads, as one comparable value."""
    plan = None if doc.plan is None else doc.plan.model_dump(mode="json")
    return (doc.mode, doc.two_theta_limits and tuple(doc.two_theta_limits),
            tuple(map(tuple, doc.excluded_regions)), repr(plan))


class _SavedReads:
    """A saved run's patterns, each read on first use as that run read it.

    The ``data`` of a run brought back from the project (WP-2376): the
    members' files with the run's own excluded regions
    (``series.read_members``), never the document's regions now, since a
    replay must see the channels the fit saw.  Lazy because a project of 200
    patterns would otherwise read them all before its first draw.
    """

    def __init__(self, session: "GuiSession", members: list,
                 regions: list) -> None:
        self._session, self._members = session, members
        self._regions = [tuple(r) for r in regions]
        self._read: dict[int, Any] = {}

    def __len__(self) -> int:
        return len(self._members)

    def __getitem__(self, at: int):
        if at not in self._read:
            self._read[at] = series_mod.read_members(
                series_mod.SeriesSetup(members=[self._members[at]]),
                self._regions, self._session._series_read)[0]
        return self._read[at]


def _member_key(member) -> tuple:
    """A staged member's identity: its upload and the options it is read with."""
    return (member.token, tuple(sorted(member.options.items())))


def _summarize_series(result, token) -> dict:
    """The run-record fields a finished series supplies.

    ``rwp``/``gof`` are the **last** entry's, not an average: a series has N of
    each and averaging them would invent a statistic no fit computed.  The status
    is read off the token for the same reason an indexing run's is — a cancelled
    series returns the patterns that completed rather than raising (the module
    docstring of :mod:`rietx.sequential` says why that is WP-1006's rule and
    not an exception to it) — and ``completed_stages`` is the patterns reached, so
    the header's stage list reads as the chain's progress.
    """
    cancelled = token is not None and bool(token)
    last = result.entries[-1].statistics if result.entries else None
    return {"status": "cancelled" if cancelled else "completed",
            "rwp": None if last is None else last.rwp,
            "gof": None if last is None else last.gof,
            "completed_stages": [e.label or str(e.index) for e in result.entries]}


def _summarize_extinction(result, token) -> dict:
    """The run-record fields a finished extinction screen supplies.

    Like an indexing search, a cancelled screen *returns* what it has (the
    unfitted classes stay ``screened=False``),
    so the status is read off the token.
    """
    cancelled = token is not None and bool(token)
    return {"status": "cancelled" if cancelled else "completed",
            "completed_stages":
                [f"classes:{result.n_screened}/{result.n_classes}"]}


def _absent_ticks(candidate, symbol: str, hkl, line) -> list[int] | None:
    """Which of a candidate's ticks are the lines its check found absent.

    ``hkl`` and ``line`` are the ticks as served.  Each absent line is the
    reflection ``predicted_but_absent_hkl`` names, and its tick is the
    primary line's tick in that reflection's orbit under the ticks' own
    group ``symbol``, Friedel mates included: the check enumerated the
    lattice's reflections at the primary wavelength, and an orbit is the
    one identity both enumerations share (``generate_reflections`` keeps one
    hkl per orbit).  A line thinned out of the ticks, or past their range, has
    no index; the check's own count says how many there are.
    """
    import numpy as np

    from ..crystallography.symmetry import reflection_orbits

    check = candidate.pawley
    if check is None or check.predicted_but_absent_hkl is None:
        return None
    wanted: set[tuple[int, int, int]] = set()
    if check.predicted_but_absent_hkl:
        for orbit in reflection_orbits(
                symbol, np.asarray(check.predicted_but_absent_hkl, dtype=np.int64)):
            wanted.update(tuple(int(v) for v in h) for h in orbit)
    return [i for i, (h, ln) in enumerate(zip(hkl, line, strict=True))
            if int(ln) == 0 and tuple(int(v) for v in h) in wanted]


def _adoption_note(result, candidate) -> str:
    """This candidate's grade and what qualifies it, in one line.

    The one sentence both surfaces quote: the ``adopt`` arm's ``why`` and the
    label of the ``edit_model`` node an adoption of this candidate records
    (WP-2124).  It names the grade and the caveats, as Yue's ruling of
    2026-11-08 asks, and for a ``high`` candidate the ambiguity or the tie
    with another ``high`` one.
    """
    caveats = ", ".join(candidate.confidence_caveats)
    note = f"grade {candidate.confidence!r}" + (f" ({caveats})" if caveats else "")
    if candidate.confidence != "high":
        return note
    if candidate.ambiguity:
        return (note + "; a geometrically indistinguishable lattice exists, "
                "and the discriminating reflections are listed on the "
                "candidate")
    if sum(c.confidence == "high" for c in result.candidates) > 1:
        return note + "; more than one candidate reached 'high'"
    return note


def _idle_run() -> dict:
    return {"kind": None, "name": "", "status": None, "stage": None,
            "stage_index": None, "n_stages": None, "started_utc": None,
            "finished_utc": None, "elapsed": None, "rwp": None, "gof": None,
            "node_id": None, "completed_stages": [], "error": None,
            "lebail": None, "how": None, "moves": None}


def _parse_utc(stamp: str) -> float:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=UTC).timestamp()


def _locate(message: str, text: str) -> dict:
    """Attach a line number to a verb's refusal by finding the path it names.

    The verbs raise in their own words — ``'phases.0.cell.b' follows … as an
    affine tie``, ``phases.0.atoms.O1.biso=999.0 lies outside its bounds`` — and a
    text editor needs a line, so the **path** is extracted from the message and
    matched against the document instead of the message being rewritten here.

    A row line carries its *local* path (``atoms.O1.biso`` inside ``phase 0``), so
    the match is on a trailing dot-component of a full path, and the longest
    candidate wins: a tie message names both the refused path and its source, and
    the refused one is the one to point at.
    """
    candidates = sorted(re.findall(r"[A-Za-z_][\w*?]*(?:\.[\w*?]+)+", message),
                        key=len, reverse=True)
    for path in candidates:
        for n, line in enumerate(text.splitlines(), start=1):
            head = line.split("#", 1)[0].split()
            token = head[0] if head else ""
            if token and (token == path or path.endswith(f".{token}")):
                return {"line": n, "message": message, "where": path,
                        "text": line.rstrip()}
    return {"line": 0, "message": message, "where": "", "text": ""}


def _pick_action(report, kind: str, paths: Any = None):
    """The one suggestion ``kind`` (and optionally ``paths``) names.

    ``FitReport.action`` returns the *first* match, which is wrong here: nothing
    makes a kind unique in the list, and applying the wrong one of two would free
    another phase's parameters.  So an ambiguous request is refused and told how
    to disambiguate rather than resolved by position.
    """
    hits = [a for a in report.suggested_actions if a.kind == kind]
    if not hits:
        raise GuiError(
            f"this report suggests no {kind!r}; it suggests "
            f"{[a.kind for a in report.suggested_actions]}",
            code="NOT_FOUND", status=404, where=["kind"])
    if paths is not None:
        wanted = [str(p) for p in paths]
        exact = [a for a in hits if list(a.parameter_paths) == wanted]
        if not exact:
            raise GuiError(
                f"no {kind!r} suggestion carries paths {wanted}; this report has "
                f"{[list(a.parameter_paths) for a in hits]}",
                code="NOT_FOUND", status=404, where=["paths"])
        return exact[0]
    if len(hits) > 1:
        raise GuiError(
            f"{len(hits)} {kind!r} suggestions in this report; send 'paths' to say "
            f"which — {[list(a.parameter_paths) for a in hits]}",
            code="AMBIGUOUS_ACTION", where=["paths"])
    return hits[0]


def _project_name(name: str) -> str:
    """A project folder's name from what a person typed, or a refusal.

    One path component, refused rather than cleaned (WP-1205's rule: the gate
    is a test, never a sanitiser).  The project suffix is added when it is not
    typed, so "sample" and "sample.rex" name the same folder.
    """
    text = str(name or "").strip()
    if text.endswith(_about.PROJECT_SUFFIX):
        text = text[: -len(_about.PROJECT_SUFFIX)].strip()
    reason = "it begins with a dot" if text.startswith(".") else why_not(text)
    if reason:
        raise GuiError(f"{name!r} is not a project name: give one folder name. "
                       f"As one, {reason}.", where=["name"])
    return f"{text}{_about.PROJECT_SUFFIX}"


def _export_lost(losses: list, structure: Structure) -> list[dict]:
    """The export dialog's "Cannot be exported:" list (WP-2378, the maintainer's
    ruling of 2026-12-17): the writers' :class:`~rietx.io.projects.export_loss.Loss`
    records, grouped under the pattern, the instrument and then each phase, as
    the parameter table groups the last two.  A record at ``pattern`` is the
    project's own setting, which the session names.

    One line per setting and equivalent in a group: two records of one
    setting (three bounded Biso in one note, two in another) merge, and their
    atoms are listed by label.  ``instead`` is ``None`` for a setting the file
    leaves out and a short phrase for one it states approximately.
    """
    groups: dict[int, dict[tuple, list[str]]] = {}
    for loss in losses:
        for path in loss.where:
            m = re.match(r"phases\.(\d+)(?:\.|$)", path)
            index = int(m[1]) if m else -2 if path == "pattern" else -1
            rows = groups.setdefault(index, {})
            paths = rows.setdefault((loss.setting, loss.instead), [])
            if path not in paths:
                paths.append(path)
    phases = structure.phases
    out = []
    for index in sorted(groups):
        phase = phases[index] if 0 <= index < len(phases) else None
        if index == -2:
            name = "Pattern"
        elif index < 0:
            name = "Instrument"
        else:
            name = f"Phase: {phase.name if phase is not None else index + 1}"
        items = []
        for (setting, instead), paths in groups[index].items():
            atoms = list(dict.fromkeys(at.atom for path in paths
                                       if (at := _atom_paths.split(path)) is not None))
            if atoms and phase is not None:
                places = [(name, _atom_paths.place(name, phase.atoms)) for name in atoms]
                labels = [f"atom {name}" if j is None else phase.atoms[j].label
                          for name, j in places]
                listed = (f"{len(labels)} atoms" if len(labels) > _EXPORT_ATOMS_LISTED
                          else " and ".join(labels))
                setting = f"{setting} of {listed}"
            items.append({"setting": setting, "instead": instead})
        out.append({"group": name, "items": items})
    return out


def _export_notes(notes: list) -> list[dict]:
    """A writer's diagnostics as the export dialog and the console read them."""
    return [{"level": d.level, "code": d.code, "message": d.message,
             "where": list(d.where)} for d in notes]


def _gsas_title(target: Path) -> str:
    """The file's name as DESCR, a card's 66 latin-1 columns.

    A name that does not fit leaves the title empty rather than refusing the
    export over a field the person never set.
    """
    title = target.stem
    fits = len(title) <= 66 and all(ord(c) < 256 and c.isprintable() for c in title)
    return title if fits else ""


def _write_foreign(kind: str, project: Project, target: Path,
                   companion: Path | None, notes: list) -> None:
    """Write the working model as another program's input (WP-2378).

    Each writer runs with ``strict=False`` (the maintainer's ruling of
    2026-12-17): a setting the format cannot state is written as its closest
    equivalent or left out, and named in ``notes``, rather than refused.

    The calls are the ones the manual's guide makes after a fit
    (``examples/guides/foreign.py``), on the model as it stands: TOPAS gets a
    whole input with the fit's free set and ties (``free=``) and the data
    cropped to the project's limits, FullProf the zero shift its measured
    convention carries (``write_zero_shift``), GSAS-II and GSAS a phase file
    with the instrument file beside it.  A site the fit left on a special
    position keeps its fitted content as one atom there, and ``notes`` says so,
    since each of these programs counts a site from its coordinates (#2716).

    Both files are written into a temporary folder beside the target and moved
    into place together, so a refusal from the second writer leaves neither
    file behind and replaces nothing.
    """
    import tempfile

    from ..crystallography.one_atom import (
        as_one_atom,
        images_of_split,
        rows_as_one_atom,
        said,
    )
    from ..io.instrument_profile import write_gsas2_instprm, write_gsas_prm
    from ..io.projects import (
        write_fullprof_pcr,
        write_gsas2_phase_cif,
        write_gsas_exp,
        write_topas_inp,
    )
    from ..io.projects.export_loss import record

    ref = project.refinement
    structure, landed = as_one_atom(
        ref.structure, images_of_split(ref.structure, ref._split_now()))
    for site in landed:
        notes.append(Diagnostic(level="warning", code="SITE_MULTIPLICITY_KEPT",
                                where=[site.path], message=said(site, "The file")))
        record(site.path, "Split atom on a special position",
               f"as one atom at occupancy {site.occupancy:.6g}")
    free = rows_as_one_atom(ref.parameters(), structure, landed) if landed else ref
    with tempfile.TemporaryDirectory(prefix=".rietx-export-",
                                     dir=target.parent) as tmp:
        main = Path(tmp) / target.name
        second = Path(tmp) / companion.name if companion is not None else None
        if kind == "topas":
            data = project.data
            limits = project.doc.two_theta_limits
            if limits is not None:
                data = data.crop(*limits)
            write_topas_inp(structure, main, free=free, scale="topas",
                            instrument=ref.instrument, pattern=data,
                            diagnostics=notes, strict=False)
        elif kind == "fullprof":
            write_fullprof_pcr(structure, main, instrument=ref.instrument,
                               write_zero_shift=True, diagnostics=notes,
                               strict=False)
        elif kind == "gsas2":
            write_gsas2_phase_cif(structure, main, diagnostics=notes)
            write_gsas2_instprm(ref.instrument, second, diagnostics=notes,
                                strict=False)
        else:
            write_gsas_exp(structure, main, title=_gsas_title(target),
                           diagnostics=notes)
            write_gsas_prm(ref.instrument, second, diagnostics=notes,
                           strict=False)
        os.replace(main, target)
        if second is not None:
            os.replace(second, companion)


def reveal_command(path: Path, platform: str) -> list[str]:
    """The file manager's own command that shows ``path`` (WP-2378).

    macOS's ``open -R`` reveals it selected in Finder, and Windows'
    ``explorer /select,`` does the same in File Explorer.  The freedesktop
    ``xdg-open`` has no verb that selects an item, so on Linux it opens the
    folder that holds the project.
    """
    if platform == "darwin":
        return ["open", "-R", str(path)]
    if platform.startswith("win"):
        return ["explorer", "/select,", str(path)]
    return ["xdg-open", str(path.parent)]


def _refuse_existing(target: Path, where: str = "name") -> None:
    """No File menu verb replaces a folder or a file that is already there."""
    if target.exists():
        raise GuiError(f"{target} already exists; choose another name or folder",
                       code="DESTINATION_EXISTS", status=409, where=[where])


def _pair(value, where: str) -> tuple:
    """A ``[lo, hi]`` from a body as a tuple, for the document's validator.

    Only the shape is checked here; the interval's own rule is
    :func:`schemas.project.check_interval`'s, reached through the validator.
    """
    if not isinstance(value, (list, tuple)):
        raise GuiError(f"'{where}' takes [lo, hi] pairs, got {value!r}",
                       where=[where])
    return tuple(value)


def _is_number(v) -> bool:
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v))


def _zoom(value) -> list[float] | None:
    """The 2theta range a page is zoomed to, or ``None`` at full scale.

    A zoom's ends are pixel arithmetic (32.739999999999995); a thousandth of a
    degree is under any step a diffractometer takes.
    """
    if value is None:
        return None
    ends = _pair(value, "two_theta")
    if len(ends) != 2 or not all(map(_is_number, ends)):
        raise GuiError(f"'two_theta' takes two numbers, got {list(ends)!r}",
                       where=["two_theta"])
    return [round(v, 3) for v in ends]


def _need(body: dict, key: str):
    value = body.get(key)
    if value in (None, ""):
        raise GuiError(f"{key!r} is required", where=[key])
    return value


def refuse_unknown_keys(body: dict, known, what: str) -> None:
    """Refuse a request that names something ``what`` does not read.  Left in, it
    would answer 200 and do nothing about it."""
    unknown = sorted(set(body) - set(known))
    if unknown:
        raise GuiError(
            f"unknown key(s): {unknown}; {what} reads "
            + (f"{sorted(known)}" if known else "no keys"), where=unknown)


def _counts_atoms(doc) -> bool:
    """Whether a saved series' paths count atoms by their place (WP-2140)."""
    return doc.format_version.split(".")[0] == series_store.COUNTING


def _refuse_short_budget(spec: PlanSpec) -> None:
    """Refuse a plan holding a stage budget under one iteration.

    A stored plan may hold one (an old file opens), but new input does not:
    the run would refuse it at every conversion (WP-1947).  A plan typed into
    the editor, saved under a name, or loaded from the saved plans is new
    input to the project.
    """
    short = [i for i, st in enumerate(spec.stages) if st.max_iter < 1]
    if short:
        raise GuiError(
            f"plan failed validation: stage {spec.stages[short[0]].name!r} "
            f"has max_iter={spec.stages[short[0]].max_iter}; a stage "
            "takes at least one iteration at plan.stages."
            f"{short[0]}.max_iter",
            where=[f"plan.stages.{i}.max_iter" for i in short])


def _validate(model, payload, where: str, context=None):
    """``model.model_validate`` with pydantic's complaint kept addressable."""
    from pydantic import ValidationError

    if not isinstance(payload, dict):
        raise GuiError(f"{where} must be an object", where=[where])
    try:
        return model.model_validate(payload, context=context)
    except ValidationError as exc:
        # a model-level error has an empty loc; ``"structure."`` would be a
        # dot-path to nothing, and the GUI highlights fields by this string
        paths = [".".join([where, *(str(p) for p in err["loc"])])
                 for err in exc.errors()]
        raise GuiError(f"{where} failed validation: {exc.error_count()} error(s); "
                       f"{exc.errors()[0]['msg']} at {paths[0]}",
                       where=paths) from None


#: The dot-path a ``ParameterTable`` refusal opens with (``phases.0.atoms.O4: the
#: anisotropic tensor …``, ``phases.0.atoms.O4 sits on a fully fixed special
#: position``).  ``Refinement.edit`` prefixes its own sentence, so this
#: *searches* rather than anchors — it is what lets :meth:`GuiSession._edit`
#: address the field without parsing a sentence it does not own.
_LEADING_PATH = re.compile(r"\b((?:phases|instrument)\.[\w.]*[\w])")


def _entry_renames(refinement, instrument: Instrument, paths
                   ) -> tuple[dict[str, str | None], set[str]]:
    """Where each of ``paths`` goes when ``instrument`` replaces the working one.

    ``{old path: new path, or None}``, for the paths whose list entry the edit
    renumbers or removes, and no other. A manual background's points, the extra
    components and the peak equations name their entries by place, so adding or
    deleting one renumbers those after it, and ``Refinement.edit`` carries each
    hold, tie and free path by the same rule
    (:func:`~rietx.crystallography.twins.entry_moves`, WP-2382): a point told by
    its 2θ, exactly, since every point the edit did not touch is sent back as
    the server served it, a peak equation by its target, a component by its
    content. The set beside it holds those of ``paths`` whose entry the rule
    cannot tell (``EntryMoves.unsure``), on which ``Refinement.edit`` refuses a
    hold or a tie.
    """
    from ..crystallography.twins import entry_moves, renumber_entry

    moves = entry_moves(refinement.structure, refinement.structure,
                        refinement.instrument, instrument)
    unsure = {p for p in paths
              if any(p == k or p.startswith(k + ".") for k in moves.unsure)}
    return {p: q for p in paths if (q := renumber_entry(p, moves)) != p}, unsure


def _register_arms(refinement, instrument: Instrument
                   ) -> tuple[list[str], list[str], list[str], list[str], bool,
                              list[str], dict[str, str]] | None:
    """What replacing the instrument asks of the hold and free registers (WP-2229).

    Returns ``(release, free, fix, ended, tableless, hold, renamed)``, or
    ``None`` when the new model builds no parameter table, whose refusal
    ``Refinement.edit`` gives. ``tableless`` says the old model builds none.

    When only the *old* model builds none (a free capillary offset with no
    ``goniometer_radius_mm``, which a ``vary`` set after construction lets
    through), the edit still lands, so the work is done from the registers
    alone (WP-2229's finding 5): every held ``instrument.`` path the new table
    lacks is released, and every held background path when the background's
    kind or breakpoints change. Those are the paths known to have ended. The
    free arm is left to the new model's ``vary``, since no comparison can say
    which paths are built. A register verb builds the table too, so the
    release runs after the edit there.

    The two tables are compared by path. A path the old one has and the new
    one lacks is *removed*. A background coefficient whose basis changes is
    *redefined*: P-spline ``c3`` is a basis function at a knot, Chebyshev
    ``c3`` a polynomial order, and they share only the name. So is a
    P-spline's ``c3`` over other breakpoints, a function at another knot. A
    path the new table has and the old one lacked, or redefined, is *built*:
    its parameter starts with the edit.

    - ``release``: empty since the refine setting replaced the hold register
      (WP-2341). A fixed row's setting rides on the model it is in, so an
      edit that removes or rebuilds the row takes the fix with it. Kept in
      the tuple until part C redoes the window.
    - ``free``: every built path whose new model says ``vary``. Once a stage
      has declared the free set, a path outside it is built fixed whatever
      its ``vary`` says, and the client that built ``Parameter(value=0.0,
      vary=True)`` asked for it free.
    - ``fix``: every built path whose new model says fixed and that the free
      register still names, from the old parameter of that name or from one
      an earlier cut removed, or that the edit frees with the rest of a
      replaced background. Kept, it would come back free.
    - ``ended``: every path whose old parameter the edit removed or
      redefined, where a pending edit typed against the old model no longer
      applies.
    - ``hold`` and ``renamed`` (WP-2382): a manual background's point, an
      extra component and a peak equation keep their identity across a
      renumbering (:func:`_entry_renames`). ``renamed`` maps each renumbered
      entry's old path to its new one, so a client moves its pending edits
      with it. Its old path is *ended* and its new one *built*, as above.
      ``hold`` is empty since the refine setting replaced the hold register
      (WP-2341): an entry's fix is its own ``Parameter.vary``, so it moves
      with the entry. Kept in the tuple until part C redoes the window.

    Instrument paths only. A structure edit carries its holds through a
    rename of an atom (``Refinement.edit``, #1264), which a comparison by
    path would undo.
    """
    from ..crystallography.twins import instrument_lists, instrument_moves
    from ..params.vector import ParameterTable
    from ..refine import _free_background

    try:
        new = {e.path: e for e in ParameterTable(refinement.structure, instrument).entries}
    except ValueError:
        return None
    before, after = refinement.instrument.background, instrument.background
    rebased = (before.kind != after.kind
               or getattr(before, "breakpoints", None) != getattr(after, "breakpoints", None))
    try:
        old = {e.path for e in ParameterTable(refinement.structure,
                                              refinement.instrument).entries}
    except ValueError:
        # a fixed row's setting rides on the model it is in (WP-2341), so an
        # edit that removes or rebuilds the row takes the fix with it, and no
        # register is left to release
        return [], [], [], [], True, [], {}
    renames, _ = _entry_renames(refinement, instrument, old)
    redefined: set[str] = {p for p in renames if p in new}
    if rebased:
        redefined |= {p for p in old if p.startswith("instrument.background.")}
    renamed = {p: q for p, q in renames.items() if q is not None}
    ended = (old - new.keys()) | redefined
    built = {p for p in new if p not in old or p in redefined}
    # the refine settings ride on the models (WP-2341): a removed row's goes
    # with it, a renumbered entry carries its own, and a built row takes its
    # new model's, so nothing is released or held again
    release: list[str] = []
    hold: list[str] = []
    free = sorted(p for p in built if new[p].vary)
    declared = set(refinement._free_paths)
    if rebased:
        # the rows the edit itself frees with the rest of the background
        was = instrument_lists(refinement.instrument)
        declared.update(_free_background(
            refinement._free_paths, refinement._ties, was, before, after,
            instrument_moves(was, instrument_lists(instrument))) or ())
    fix = sorted(p for p in built if not new[p].vary and p in declared)
    return release, free, fix, sorted(ended), False, hold, renamed


def rehearse(refinement, apply: Callable[[Any], Any]) -> None:
    """Run ``apply`` on a history-free copy of ``refinement``, to see it refuse.

    A route that applies several engine verbs for one request commits a node
    per verb, so a refusal from a later verb would leave the earlier nodes in
    the history and their changes in the model: a half-applied request.  No
    verb can be asked in advance whether it will refuse, and their refusals
    interact (a limit admits a value; an unhold lets a path be freed).  So the
    whole sequence runs first on ``Refinement._trial(record=False)``, the copy
    the package already builds for a fit whose result it discards: same models,
    ties, variables, holds and free set, no history.  The verbs are
    deterministic in that state, so a sequence the copy accepts is one the
    working refinement accepts; a refusal raises here, before anything real
    was touched.

    The copy's warnings are dropped: the real run warns them once.
    """
    import warnings

    trial = refinement._trial(record=False)
    with _WARNINGS_STATE, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        apply(trial)


# ``warnings.catch_warnings`` saves and restores process-global state, and the
# server answers on threads; two blocks interleaving would restore each
# other's filters.  One lock for every such block here.  What computes a curve
# silences nothing, since it can take seconds and an edit sent meanwhile must
# not wait for it (WP-2378).
_WARNINGS_STATE = threading.RLock()
# where a re-emitted warning's "once per location" is remembered
_REEMITTED: dict = {}


def _warned(apply: Callable[[], Any]) -> tuple[Any, list[str]]:
    """``apply()``'s answer, and each sentence its verbs warned (WP-2303).

    A GUI user never sees a python warning, which reaches only the server's
    stderr.  A verb's ``UserWarning`` is its word to the caller, such as a
    glob that matched no parameter, so a route returns the sentences beside
    its answer for the client's console.  Within one call a repeated
    sentence is kept once, in order.  Across calls each is said again:
    ``"always"`` keeps python's once-per-line filter from hiding a second
    Apply's warning.  Any other category is passed on as it came.
    """
    import warnings

    with _WARNINGS_STATE, warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        answer = apply()
    said = []
    for w in caught:
        if issubclass(w.category, UserWarning):
            said.append(str(w.message))
        else:
            warnings.warn_explicit(w.message, w.category, w.filename, w.lineno,
                                   registry=_REEMITTED)
    return answer, list(dict.fromkeys(said))


def _edit_on(refinement, *, structure: Structure | None = None,
             instrument: Instrument | None = None, label: str = "",
             read: FilesRead | None = None) -> str | None:
    """``Refinement.edit`` with its refusal addressed (see ``GuiSession._edit``)."""
    try:
        with model_read_from(read or {}):
            return refinement.edit(structure=structure, instrument=instrument,
                                   label=label)
    except ValueError as exc:
        match = _LEADING_PATH.search(str(exc))
        raise GuiError(str(exc), code="MODEL_REFUSED",
                       where=[match.group(1)] if match else []) from None


@contextmanager
def _arm(name: str):
    """Name the ``PATCH /api/params`` arm a refusal came from, in ``details``.

    The message stays the verb's own sentence; the arm rides beside it, so a
    client can tell a refused limit from a refused value on the same path.
    """
    try:
        yield
    except GuiError as exc:
        exc.details = [{"arm": name, "where": list(exc.where)}, *exc.details]
        raise


def _position_values(ref, path: str, xyz: Any, *, where_atom: str) -> dict:
    """:func:`symmetry.position_values` for one typed position, refusals addressed.

    The one projection both ``POST /api/structure/position`` and the PATCH's
    ``positions`` arm go through (WP-2248).  ``where_atom`` is what a missing
    atom is pinned on: the route's ``atom`` field, or the arm's own key.

    A ``None`` coordinate is the atom's own at this point of the request, so
    an axis nobody typed follows a value an earlier arm set, where the
    client's copy would put it back.
    """
    if not (isinstance(xyz, (list, tuple)) and len(xyz) == 3):
        raise GuiError(f"the position of {path} is a list of three numbers",
                       where=[path, "xyz"])
    if any(v is None for v in xyz):
        at = _atom_paths.locate(path, ref.structure.phases)
        stored = [0.0, 0.0, 0.0]       # no such atom: the projection says so
        if at is not None:
            atom = ref.structure.phases[at[0]].atoms[at[1]]
            stored = [atom.x.value, atom.y.value, atom.z.value]
        xyz = [s if v is None else v for v, s in zip(xyz, stored)]
    try:
        return symmetry.position_values(ref.structure, path, [float(v) for v in xyz])
    except IndexError as exc:
        raise GuiError(str(exc), code="NOT_FOUND", status=404,
                       where=[where_atom]) from None
    except (TypeError, ValueError) as exc:
        raise GuiError(str(exc), code="MODEL_REFUSED", where=[path, "xyz"]) from None


def _phase_number(body: dict, structure: Structure) -> int:
    """The body's ``phase``, a number counted from 0 that the model has."""
    i = _need(body, "phase")
    if not _whole(i):
        raise GuiError("'phase' is the phase's number, counted from 0",
                       where=["phase"])
    if not 0 <= i < len(structure.phases):
        raise GuiError(f"there is no phase {i} (the model has "
                       f"{len(structure.phases)})", code="NOT_FOUND",
                       status=404, where=["phase"])
    return i


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _declare_variables(ref, variables: dict) -> dict[str, Any]:
    """``add_variable`` for each name the ``variables`` arm declares.

    A spec is ``{value, min?, max?}``, a missing or ``null`` limit meaning
    none.  A name the refinement already declares, sent with ``min`` or
    ``max``, is its limits changing
    (WP-2378 row 94): no verb sets a declared variable's bounds, so
    :func:`_redeclare_variable` takes it out and puts it back.  Returns, per
    name, ``True`` for a new one and the calls made for a redeclared one.
    """
    declared: dict[str, Any] = {}
    with _arm("variables"):
        for name, spec in variables.items():
            if spec is None:
                continue
            if not isinstance(spec, dict) or set(spec) - {"value", "min", "max"} \
                    or not _number(spec.get("value")) or any(
                    spec.get(k) is not None and not _number(spec[k]) for k in ("min", "max")):
                raise GuiError("a user variable is declared as {value, min?, max?}; "
                               f"got {spec!r}", where=[str(name)])
            lo = -math.inf if spec.get("min") is None else float(spec["min"])
            hi = math.inf if spec.get("max") is None else float(spec["max"])
            try:
                # a redeclaration names its limits; one without them is a
                # second declaration of the name, refused by ``add_variable``
                # rather than silently dropping the stored limits
                if str(name) in ref._variables and ("min" in spec or "max" in spec):
                    declared[str(name)] = {"calls": _redeclare_variable(
                        ref, str(name), float(spec["value"]), lo, hi)}
                    continue
                ref.add_variable(str(name), float(spec["value"]), min=lo, max=hi)
            except (ValueError, TypeError) as exc:
                raise GuiError(str(exc), where=[f"vars.{name}"]) from None
            declared[str(name)] = True
    return declared


def _redeclare_variable(ref, name: str, value: float, lo: float, hi: float) -> list[str]:
    """A declared variable's limits changed, through the public verbs alone.

    No verb sets a declared variable's bounds, and a new one is the
    maintainer's call (a new API name), so this is ``remove_variable`` and
    ``add_variable`` in one Apply.  ``remove_variable`` refuses while a tie
    reads the variable and drops a tie onto it, so every such tie is
    released first and declared again after, in the form it was stored in;
    the variable keeps its refine setting and unit.  The value is ``value``, the
    one the Apply leaves it at.  Every step is a history node, so the record
    says what happened.  Returns the calls, for the console.
    """
    path = f"{VAR_PREFIX}{name}"
    prm = ref._variables[name]
    vary = next((r.vary for r in ref.parameters() if r.path == path), prm.vary)
    readers = {p: spec.model_copy(deep=True) for p, spec in ref._ties.items()
               if path in spec.sources}
    own = ref._ties.get(path)
    own = None if own is None else own.model_copy(deep=True)
    calls: list[str] = []
    if readers:
        ref.untie(sorted(readers))
        calls.append(f"ref.untie({sorted(readers)!r})".replace("'", '"'))
    ref.remove_variable(name)
    calls.append(f'ref.remove_variable("{name}")')
    ref.add_variable(name, value, vary=prm.vary, min=lo, max=hi, unit=prm.unit)
    bounds = "".join(f", {k}={v!r}" for k, v in (("min", lo), ("max", hi))
                     if math.isfinite(v))
    # the declaration carries the variable's refine setting, which
    # ``set_vary`` writes (WP-2341), so a fixed one says ``vary=False``
    setting = "" if prm.vary is None else f", vary={prm.vary}"
    unit = "" if prm.unit is None else f", unit={json.dumps(prm.unit)}"
    calls.append(f'ref.add_variable("{name}", {value!r}{setting}{bounds}{unit})')
    if vary != next(r.vary for r in ref.parameters() if r.path == path):
        # a guard: the setting is the declaration's own, so the two agree
        # unless a rule the table holds read it otherwise
        ref.set_vary(path, vary)
        calls.append(f'ref.set_vary("{path}", {vary})')
    for target, spec in ([(path, own)] if own is not None else []) + sorted(readers.items()):
        if spec.expression is not None:
            ref.tie(target, expression=spec.expression)
            calls.append(f'ref.tie("{target}", expression="{spec.expression}")')
        else:
            ref.tie(target, [(p, c) for p, c in spec.terms], offset=spec.const)
            terms = ", ".join(f'"{p}": {c!r}' for p, c in spec.terms)
            offset = "" if spec.const == 0.0 else f", offset={spec.const!r}"
            calls.append(f'ref.tie("{target}", {{{terms}}}{offset})')
    return calls


def _formula_tie(ref, path: str, text: str) -> "formula_mod.Reading":
    """One typed formula read and applied, its refusal addressed to ``path``."""
    try:
        reading = formula_mod.read(ref, path, text)
        formula_mod.apply(ref, reading)
    except (ValueError, TypeError, ArithmeticError) as exc:
        # a formula the text cannot carry, or the verb's own refusal (a chain,
        # a locked target, a value off its limits): each in its own words.
        # Two readings name a fix the popover offers, and the path it makes
        code = getattr(exc, "code", None) or "MODEL_REFUSED"
        target = getattr(exc, "target", None)
        raise GuiError(str(exc), code=code,
                       where=[path] + ([target] if target else [])) from None
    return reading


def _apply_param_arms(ref, values: dict, vary: dict, hold: dict, limits: dict,
                      restraints: dict, positions: dict, variables: dict | None = None,
                      ties: dict | None = None, atoms: dict | None = None,
                      equal: list | None = None) -> dict:
    """``PATCH /api/params``'s arms applied to ``ref``, in the route's order.

    Returns the ``changed`` map.  Called twice per request: on a rehearsal copy
    (:func:`rehearse`) and then on the project's refinement.
    """
    values = dict(values)   # a limit's value is taken out of it below
    variables = variables or {}
    ties = ties or {}
    changed: dict[str, Any] = {"values": [], "vary": {}, "hold": {},
                               "limits": [], "restraints": [], "positions": {},
                               "variables": {}, "ties": {}}
    # a declared variable first, so a vary flag, a value or a formula in the
    # same Apply can name it
    changed["variables"].update(_declare_variables(ref, variables))
    # a literal vary key the model lacks is a typo, refused before the
    # values or any earlier key commit a node (WP-1951)
    for name, arm in (("vary", vary), ("hold", hold)):
        with _arm(name):
            try:
                ref._refuse_unknown_literals(list(arm))
            except ValueError as exc:
                raise GuiError(str(exc), where=sorted(arm)) from None
    if limits or restraints:
        # one ``edit_model`` node for both, first: a limit can admit a
        # value the old one refused, so a value typed with its limit
        # travels inside the same validated model (pydantic checks a
        # value against min/max as one object, WP-2126)
        with _arm("limits" if limits else "restraints"):
            structure, instrument = _limit_and_restraint_edit(
                ref, limits, restraints, values)
            _edit_on(ref, structure=structure, instrument=instrument,
                     label="limits and restraints edited")
        # the models it took, which the Console's script repeats it with
        changed["edited"] = {
            name: None if model is None else model.model_dump(mode="json")
            for name, model in (("structure", structure), ("instrument", instrument))}
        changed["limits"] = sorted(limits)
        changed["restraints"] = sorted(restraints)
        for path in limits:
            if path in values:
                changed["values"].append(path)
                del values[path]
    with _arm("hold"):
        for glob, flag in hold.items():
            # unholds before the vary flags and holds after them, so "release
            # this and free it" and "untick this and hold it" both land
            if not flag:
                changed["hold"][glob] = _holding(ref.unhold, glob)
    released = [path for path, text in ties.items() if text is None]
    # a formula typed over a user tie replaces it: ``tie`` refuses a target
    # that already follows one, so the old tie is released here too
    retied = [path for path, text in ties.items()
              if text is not None and path in ref._ties]
    if released or retied:
        # before the values, so a released value can be typed in this Apply
        with _arm("ties"):
            try:
                ref.untie(released + retied)
            except ValueError as exc:
                raise GuiError(str(exc), where=released + retied) from None
        for path in released:
            changed["ties"][path] = None
    if values:
        with _arm("values"):
            try:
                ref.set_values({k: float(v) for k, v in values.items()})
            except (ValueError, TypeError) as exc:
                # a tied path names its sources, a locked one says it is
                # structural, a bound violation prints the interval — each has
                # a different fix, so the message travels intact
                raise GuiError(str(exc), where=sorted(values)) from None
        changed["values"] = sorted({*changed["values"], *values})
    if positions:
        # after the values, as the panel sent them before the arm existed, and
        # projected on the structure those values left: one node for every
        # atom that moves, none for a position retyped where it already is
        moves: dict[str, dict[str, float]] = {}
        with _arm("positions"):
            for atom, xyz in positions.items():
                moved = _position_values(ref, str(atom), xyz, where_atom=str(atom))
                if moved["values"]:
                    moves[str(atom)] = {k: float(v) for k, v in moved["values"].items()}
            if moves:
                flat = {k: v for one in moves.values() for k, v in one.items()}
                try:
                    ref.set_values(flat)
                except ValueError as exc:
                    # a locked DOF, or a bound: the message travels intact
                    raise GuiError(str(exc), where=sorted(flat)) from None
        changed["positions"] = moves
    with _arm("ties"):
        # after the values, so a formula reads the sources as this Apply left them
        for path, text in ties.items():
            if text is None:
                continue
            if not isinstance(text, str):
                raise GuiError(f"a tie is a typed formula; got {text!r}", where=[path])
            # ``untied``: the old tie this one replaced went first, for the echo
            changed["ties"][path] = {**_formula_tie(ref, path, text).as_json(),
                                     "untied": path in retied}
    # Make equal: each group follows its first path, ``tie_equal``'s
    # ``source``, after the values, so the group takes the source's new one
    changed["equal"] = []
    with _arm("equal"):
        for group in equal or []:
            source, *followers = group
            again = [p for p in followers if p in ref._ties]
            try:
                if again:
                    # a value already following a formula follows the group now
                    ref.untie(again)
                ref.tie_equal(followers, source=source)
            except ValueError as exc:
                raise GuiError(str(exc), where=list(group)) from None
            changed["equal"].append({"source": source, "followers": followers,
                                     "untied": again})
    with _arm("vary"):
        for glob, flag in vary.items():
            try:
                # a tick refines the row; a cleared box stops it refining and
                # leaves it to the plan (WP-2341, interim until the window
                # draws the three settings). ``set_vary(…, None)`` alone would
                # leave free, and so ticked, a row the last plan freed
                if flag:
                    changed["vary"][glob] = ref.set_vary(glob, True)
                else:
                    ref._before_write()
                    changed["vary"][glob], said = ref._write_vary(
                        [glob], None, release=True)
                    for message in said:
                        warnings.warn(message, UserWarning, stacklevel=2)
            except ValueError as exc:
                # ``set_vary`` could not refuse anything until WP-1435 gave a
                # caller's hold precedence over a named path, so this branch
                # ran bare and the first refusal would have been a 500.  Same
                # treatment as ``set_values`` above: the sentence names the
                # verb that resolves it, so it travels intact.
                raise GuiError(str(exc), where=[glob]) from None
    with _arm("hold"):
        for glob, flag in hold.items():
            if flag:
                changed["hold"][glob] = _holding(ref.hold, glob)
    with _arm("variables"):
        # last: a variable goes once nothing follows it, and the ties this
        # Apply released are released by now
        for name, spec in variables.items():
            if spec is not None:
                continue
            try:
                ref.remove_variable(str(name))
            except ValueError as exc:
                raise GuiError(str(exc), where=[str(name)]) from None
            changed["variables"][str(name)] = None
    if atoms:
        # last of all: an edit can merge a site's coinciding images, which
        # renumbers its displacement paths, and every arm above names paths
        with _arm("atoms"):
            _edit_on(ref, structure=_named_structure(ref, atoms),
                     label=_names_label(ref, atoms))
        changed["atoms"] = {str(path): dict(fields) for path, fields in atoms.items()}
    return changed


def _named_atom(ref, path: str) -> tuple[int, int]:
    """The (phase, atom) indices an atom path names in ``ref``, or a 404."""
    named = _atom_paths.split(str(path))
    at = (None if named is None or named.rest
          else _atom_paths.locate(named.base, ref.structure.phases))
    if at is None:
        raise GuiError(f"no atom at {path!r}", code="NOT_FOUND", status=404,
                       where=[str(path)])
    return at


def _names_label(ref, atoms: dict) -> str:
    """The history label of an ``atoms`` arm: ``Ca1: label``, or a count."""
    if len(atoms) > 1:
        return f"{len(atoms)} atoms: names"
    (path, fields), = atoms.items()
    i, j = _named_atom(ref, path)
    return f"{ref.structure.phases[i].atoms[j].label}: {', '.join(fields)}"


def _named_structure(ref, atoms: dict) -> Structure:
    """The structure with each atom's typed ``label`` and ``species`` (WP-2388).

    ``atoms`` maps an atom path to ``{label?, species?}``.  A refusal names the
    field, ``phases.i.atoms.j.label``, so the Parameters panel draws it at the
    cell.  A rigid body names its members by label, so its records are written
    in the new labels here; restraints, ties and formulas follow in
    ``Refinement.edit``.  A label another atom holds is refused even where this
    request renames that atom too: ``Refinement.edit`` matches atoms by label,
    so a swap in one edit would carry each atom's holds and ties to the other.
    A species is looked up in the table the fit will read: X-ray form factors,
    or neutron scattering lengths on a neutron source.
    """
    neutron = ref.instrument.source.kind != "xray_cw"
    look_up, quantity = ((b_coh, "scattering length") if neutron
                         else (normalize_species, "form factor"))
    tree = ref.structure.model_dump(mode="python")
    renamed: dict[int, dict[str, str]] = {}
    for path, fields in atoms.items():
        if not isinstance(fields, dict) or not fields or not all(
                key in ("label", "species") and isinstance(text, str)
                for key, text in fields.items()):
            raise GuiError("an atom's names are {label?, species?}, each text; "
                           f"got {fields!r}", where=[str(path)])
        i, j = _named_atom(ref, path)
        stored = ref.structure.phases[i].atoms
        atom = tree["phases"][i]["atoms"][j]
        for key, text in fields.items():
            text = text.strip()
            where = [f"{path}.{key}"]
            if key == "species":
                try:
                    look_up(text)
                except KeyError:
                    raise GuiError(
                        f"No {quantity} for {text!r}. Type an element or an ion, "
                        "such as Ca or Ca2+." if text else
                        "Type an element or an ion, such as Ca or Ca2+.",
                        code="UNKNOWN_SPECIES", where=where) from None
            elif label_segment_fault(text) is not None:
                raise GuiError(
                    "A label uses only the letters A-Z and a-z, the digits 0-9 "
                    "and _, and needs one that is not a digit."
                    if text else "An atom needs a label.", where=where)
            elif text != stored[j].label:
                if any(a.label == text for a in stored) \
                        or text in renamed.get(i, {}).values():
                    raise GuiError(f"Another atom of phase {ref.structure.phases[i].name!r} "
                                   f"is called {text}.", where=where)
                renamed.setdefault(i, {})[stored[j].label] = text
            atom[key] = text
    for i, names in renamed.items():
        for body in tree["phases"][i]["rigid_bodies"]:
            _rename_body_atoms(body, names)
    named = _validate(Structure, tree, "structure", EDIT_CANDIDATE)
    for i, names in renamed.items():
        # said here, since a species typed beside the label leaves the edit no
        # way to tell a renamed atom from another put in its place
        named.phases[i]._atoms_renamed = names
    return named


def _rename_body_atoms(body: dict, names: dict[str, str]) -> None:
    """Every label a dumped ``RigidBody`` holds, written in the new names."""
    def new(labels):
        return [names.get(label, label) for label in labels]

    body["atoms"] = new(body["atoms"])
    body["riding"] = new(body["riding"])
    for torsion in body["torsions"]:
        torsion["axis"] = tuple(new(torsion["axis"]))
        torsion["moves"] = new(torsion["moves"])
    for line in body["zmatrix"]:
        line["atom"] = names.get(line["atom"], line["atom"])


def _holding(verb, glob: str) -> list[str]:
    """``Refinement.hold``/``unhold`` on one glob, a refusal in its own words."""
    try:
        return verb(glob)
    except ValueError as exc:
        raise GuiError(str(exc), where=[glob]) from None


#: Table paths whose parameter the model stores somewhere else
#: (``ParameterTable._collect_instrument``; ``Field.param`` in the GUI's
#: ``lib/model.ts`` carries the same pair, WP-1214).
_MODEL_PATH_OF = {"instrument.polarization": "instrument.source.polarization"}


def _stored_param(tree: dict, path: str) -> dict:
    """The stored ``{value, min, max, …}`` a parameter path names in a dumped model.

    ``tree`` is ``{"phases": [...], "instrument": {...}}``.  A path the table
    has and the model does not store (a coordinate DOF, which is rederived at
    every table build) is refused by name, because its limits have nowhere to
    live.
    """
    node: Any = tree
    parts = _MODEL_PATH_OF.get(path, path).split(".")
    if (at := _atom_paths.split(path)) is not None and at.phase < len(tree["phases"]):
        atoms = [a["label"] for a in tree["phases"][at.phase]["atoms"]]
        j = _atom_paths.place(at.atom, atoms)
        parts[3] = at.atom if j is None else str(j)
    for part in parts:
        if isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            node = None
            break
    if not (isinstance(node, dict) and {"value", "min", "max"} <= node.keys()):
        raise GuiError(f"{path} stores no limits of its own in the model, so "
                       "they cannot be set here", where=[path])
    return node


def _follow_cell_ties(tree: dict, path: str, value: float) -> None:
    """Move every cell entry its space group ties to ``path`` along with it.

    ``set_values`` does this through ``ParameterTable.refresh_ties``.  A value
    written into the dumped model has no table behind it, and since WP-2150
    the table refuses a tied entry left behind its source, so b follows a here
    as it does there.  A parent's cell (``phases.0.parent_cell.cell.a``) is
    tied under the parent's group, as the table ties it.
    """
    from ..crystallography.symmetry import cell_constraints, resolve_group

    match = re.fullmatch(r"phases\.(\d+)\.(parent_cell\.)?cell\.(\w+)", path)
    if match is None:
        return
    phase = tree["phases"][int(match.group(1))]
    declared = phase.get("parent_cell")
    try:
        if match.group(2):
            if declared is None:
                return
            sg, cell = resolve_group(declared["space_group"]), declared["cell"]
        elif declared is not None:
            return                   # the child's own cell is derived and locked
        else:
            sg = resolve_group(phase["space_group"], phase.get("symmetry_operations"))
            cell = phase["cell"]
        ties = cell_constraints(sg).ties
    except (RuntimeError, ValueError):
        return                       # the table's own refusal names the group
    for name, source in ties.items():
        if source == match.group(3):
            cell[name]["value"] = value


def _follow_modulation_line(tree: dict, path: str) -> None:
    """Move every component a modulation's line ties to ``path`` with it.

    :func:`_follow_cell_ties` for ``qx``, ``qy`` and ``qz`` (WP-2420): on the
    line ``(α,α,0)`` ``qy`` follows ``qx``, and the schema refuses one left
    behind.  A value typed on an exact or a tied component moves nothing, and
    the schema's refusal names the line.
    """
    from ..schemas.modulation import component_rules

    match = re.fullmatch(r"phases\.(\d+)\.modulation\.vectors\.(\d+)\.(q[xyz])", path)
    if match is None:
        return
    vector = tree["phases"][int(match[1])]["modulation"]["vectors"][int(match[2])]
    rules = component_rules(vector["line"])
    free = {n: vector[n]["value"] for n, rule in rules.items() if rule is None}
    if match[3] in free:
        for name, rule in rules.items():
            if rule is not None and rule.terms:
                vector[name]["value"] = rule.value(free)


def _limit_and_restraint_edit(refinement, limits: dict, restraints: dict,
                              values: dict) -> tuple[Structure | None,
                                                     Instrument | None]:
    """The model ``limits`` and ``restraints`` describe, validated whole (WP-2126).

    No verb sets a parameter's limits or adds a value restraint: both live on
    the model (``Param.min``/``max``, ``Phase.restraints``), and
    ``Refinement.edit`` records a model.  So the stored model is dumped,
    changed at the paths named, and validated as a whole — a value typed with
    its limit is written in the same object, since pydantic checks a value
    against its limits together.  ``None`` for either half means it did not
    change.

    ``limits`` maps a path to ``[lower, upper]``, ``None`` meaning unbounded on
    that side.  ``restraints`` maps a path to ``{"target", "sigma"}``, or to
    ``None`` to remove the path's value restraint.  A value restraint names a
    whole-model path; it is stored on the phase its path names, or on the
    first phase for an instrument path.
    """
    structure = refinement.structure.model_dump(mode="python")
    instrument = refinement.instrument.model_dump(mode="python")
    tree = {"phases": structure["phases"], "instrument": instrument}
    touched = {"structure": False, "instrument": False}
    for path, pair in limits.items():
        if not (isinstance(pair, (list, tuple)) and len(pair) == 2):
            raise GuiError(f"{path}: limits are [lower, upper]", where=[path])
        stored = _stored_param(tree, path)
        try:
            lo, hi = (-math.inf if pair[0] is None else float(pair[0]),
                      math.inf if pair[1] is None else float(pair[1]))
            value = float(values[path]) if path in values else None
        except (TypeError, ValueError):
            raise GuiError(f"{path}: a limit and a value are numbers",
                           where=[path]) from None
        if math.isnan(lo) or math.isnan(hi):
            raise GuiError(f"{path}: a limit is a number, or null for none",
                           where=[path])
        if lo > hi:
            raise GuiError(f"{path}: the lower limit {lo:g} is above the upper "
                           f"one {hi:g}", where=[path])
        stored["min"], stored["max"] = lo, hi
        if value is not None:
            stored["value"] = value
            _follow_cell_ties(tree, path, value)
            _follow_modulation_line(tree, path)
        touched["instrument" if path.startswith("instrument.") else "structure"] = True
    if restraints:
        from ..schemas.structure import ValueRestraint
        phases = refinement.structure.phases
        if not phases:
            raise GuiError("a value restraint lives on a phase, and this "
                           "project has none", where=sorted(restraints))
        kept = [[r for r in phase.restraints
                 if not (isinstance(r, ValueRestraint) and r.path in restraints)]
                for phase in phases]
        # the panel edits a target and a σ; a weight set elsewhere survives it
        weight_of = {r.path: r.weight for phase in phases for r in phase.restraints
                     if isinstance(r, ValueRestraint)}
        for path, spec in restraints.items():
            if spec is None:
                continue
            if not isinstance(spec, dict) or {"target", "sigma"} != spec.keys():
                raise GuiError(f"{path}: a restraint is {{target, sigma}}",
                               where=[path])
            match = re.match(r"phases\.(\d+)\.", path)
            home = int(match.group(1)) if match else 0
            if home >= len(phases):
                raise GuiError(f"{path} names a phase this project lacks",
                               where=[path])
            try:
                kept[home].append(ValueRestraint(path=path,
                                                 target=float(spec["target"]),
                                                 sigma=float(spec["sigma"]),
                                                 weight=weight_of.get(path, 1.0)))
            except (ValueError, TypeError) as exc:
                raise GuiError(f"{path}: {exc}", where=[path]) from None
        touched["structure"] = True
    try:
        new_structure = (Structure.model_validate(structure)
                         if touched["structure"] else None)
        if restraints and new_structure is not None:
            for phase, rows in zip(new_structure.phases, kept, strict=True):
                phase.restraints = rows
        new_instrument = (Instrument.model_validate(instrument)
                          if touched["instrument"] else None)
    except ValueError as exc:
        match = _LEADING_PATH.search(str(exc))
        raise GuiError(str(exc), code="MODEL_REFUSED",
                       where=[match.group(1)] if match else sorted(limits)) from None
    return new_structure, new_instrument


def _is_typed_cell(payload) -> bool:
    """Is this ``structure`` argument the typed-cell form, or a list holding one?

    The four forms are told apart by their keys, and these are disjoint: a whole
    :class:`Structure` has ``phases``, the file forms have ``cif``/``upload``
    (WP-1206).  A list (WP-2131) holds a typed cell when any member is one,
    which is what makes ``rietveld`` refused for it too.
    """
    if isinstance(payload, list):
        return any(_is_typed_cell(item) for item in payload)
    return isinstance(payload, dict) and "space_group" in payload


def _recent_entry(entry: dict) -> dict:
    """One stored recent-list row, reduced to the keys it is written with."""
    phases = entry.get("phases")
    row = {"path": str(entry.get("path", "")),
           "opened_utc": str(entry.get("opened_utc", "")),
           "phases": [[str(n), str(sg)] for n, sg in phases]
           if isinstance(phases, list) and all(
               isinstance(x, list) and len(x) == 2 for x in phases) else []}
    if entry.get("closed") is True:
        # written by Close (WP-2133); absent on every entry an open wrote
        row["closed"] = True
    return row


def _typed_cell_structure(payload: dict) -> Structure:
    """The Le Bail scaffold a person typed: a symbol and the free cell parameters.

    A project without a CIF (WP-1206).  What is supplied is exactly what a
    powder pattern can be indexed to — a lattice and a symmetry — and nothing
    about where the atoms are, so the result is
    :func:`~rietx.schemas.structure.lebail_scaffold`, the same structure the
    indexing panel's Adopt button lands.

    Four refusals, all naming the field they are about, because this is a form:
    an unresolvable symbol in ``get_spacegroup``'s words, a cell parameter the
    symmetry determines or leaves out in ``complete_cell``'s, and a non-numeric
    or unphysical one here.  Nothing is checked twice — ``complete_cell`` fills
    the fixed angles from the setting, so an angle contradicting its symmetry is
    unrepresentable rather than caught later by ``ParameterTable``.

    ``NaN``/``inf`` and a length ``≤ 0`` are refused *here* rather than left to
    the schema: ``Parameter`` has no positivity rule, so a zero or negative edge
    validated fine and died at stage compile, a long way from the box it was
    typed in — the same reason the species check sits at this boundary.
    """
    from ..crystallography.symmetry import CELL_NAMES, complete_cell, get_spacegroup
    from ..schemas.structure import lebail_scaffold

    symbol = str(payload.get("space_group") or "").strip()
    if not symbol:
        raise GuiError("'structure.space_group' is required",
                       where=["structure.space_group"])
    try:
        sg = get_spacegroup(symbol)
    except (ValueError, RuntimeError) as exc:
        raise GuiError(str(exc), where=["structure.space_group"]) from None

    # before the cell is read: a typo'd key is the caller's real mistake, and
    # reporting a cell complaint first would send them to the wrong field
    unknown = set(payload) - {"space_group", "cell", "name"}
    if unknown:
        raise GuiError(
            f"unknown key(s) for a typed cell: {sorted(unknown)}; it takes a "
            "space_group, a cell and an optional phase name",
            where=[f"structure.{k}" for k in sorted(unknown)])

    raw = payload.get("cell")
    if not isinstance(raw, dict):
        raise GuiError(
            "'structure.cell' is an object keyed by cell parameter — the ones "
            f"{symbol!r} leaves free, from GET /api/spacegroup",
            where=["structure.cell"])
    values: dict[str, float] = {}
    for name, value in raw.items():
        key = str(name)
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise GuiError(f"{key} is not a number: {value!r}",
                           where=[f"structure.cell.{key}"]) from None
        if not math.isfinite(number):
            raise GuiError(f"{key} is not a finite number: {value!r}",
                           where=[f"structure.cell.{key}"])
        if number <= 0.0:
            raise GuiError(
                f"{key} must be greater than zero, not {number:g}",
                where=[f"structure.cell.{key}"])
        if key in ("alpha", "beta", "gamma") and number >= 180.0:
            raise GuiError(
                f"{key} must be less than 180°, not {number:g}",
                where=[f"structure.cell.{key}"])
        values[key] = number
    try:
        cell = complete_cell(sg, values)
    except ValueError as exc:
        raise GuiError(str(exc), where=["structure.cell"]) from None

    name = str(payload.get("name") or "").strip()
    return lebail_scaffold(symbol, [cell[k] for k in CELL_NAMES],
                           name=name or "phase")


class ModelFiles:
    """The structure and instrument files one request read, for the step it makes."""

    def __init__(self) -> None:
        self.read: FilesRead = {}

    def add(self, note: str, name: str, said: list, phases: int = 0) -> None:
        """Take one file's reader's list; ``phases`` is how many stand before its own."""
        names, rows = self.read.get(note, ("", []))
        if phases:
            said = [d.model_copy(update={"where": [
                re.sub(r"^phases\.(\d+)", lambda m: f"phases.{int(m[1]) + phases}", w)
                for w in d.where],
                # an assignment the reader spells out counts phases too
                "suggestion": d.suggestion and re.sub(
                    r"\bstructure\.phases\[(\d+)\]",
                    lambda m: f"structure.phases[{int(m[1]) + phases}]", d.suggestion)})
                for d in said]
        self.read[note] = (f"{names}, {name}" if names else name, rows + said)


def _as_structure(payload, uploads=None, context=None,
                  files: ModelFiles | None = None) -> Structure:
    """A :class:`Structure` from ``None``, an inline dict, a typed cell, a CIF,
    an upload, or a list of those.

    The list is the sixth form (WP-2131): the New project dialog lists several
    phases, each a CIF or a typed cell, and their phases are concatenated in
    the order given.  An empty list is the pattern-only project, as ``None``.
    A member's own ``restraints`` are refused rather than dropped: their phase
    indices count within the member, and the join does not re-key them.

    Every route into the model passes through here, which is where the species
    check belongs: a structure carrying a scattering species no form-factor table
    knows validates fine and fails at *stage compile*, a long way from the field
    it was typed in.  Refusing at the boundary is a GUI judgement, not a schema
    change — the Python API still accepts it — and the message names the atom.

    The four dict forms are told apart by their keys — see
    :func:`_is_typed_cell`.  ``None`` is the fifth and is decided **first**
    (WP-1207): it means a pattern-only project, and it has to be caught before
    the inline branch, where it used to fall through to
    ``_validate(Structure, None, …)`` and be refused as a malformed model.

    Callers that want ``structure`` to be *required* must check for the key
    themselves — ``project_new`` does — because the absence of a key and a
    ``null`` value are the same thing to ``dict.get`` and only one of them is a
    deliberate answer.

    ``context`` is the validation context of the inline form:
    :data:`~rietx.schemas.common.EDIT_CANDIDATE` for a structure handed to
    ``Refinement.edit``, whose restraints are checked there.
    """
    if payload is None:
        return Structure(phases=[])
    if isinstance(payload, list):
        # each member read in its own form, and the species check run once over
        # the joined list, so a refused atom's path carries its phase index in
        # the project rather than in its own file
        phases: list = []
        for i, item in enumerate(payload):
            if _is_typed_cell(item) and not str(item.get("name") or "").strip():
                # two unnamed cells would both be "phase"; a number from the
                # joined list keeps them apart, in the CIF reader's phase_N form
                item = {**item, "name": f"phase_{len(phases) + 1}"}
            member = _structure_form(item, uploads, files=files,
                                     before=len(phases))
            if member.restraints:
                # the join keeps phases only, and a row's phase indices are
                # its member's, so carrying it means re-keying it: until then
                # a silent drop becomes a refusal (#1653 item 3)
                names = ", ".join(repr(p.name) for p in member.phases)
                raise GuiError(
                    f"structure member {i} ({names}) carries "
                    f"{len(member.restraints)} structure-level restraint(s), "
                    "which joining a list of structures cannot carry yet: "
                    "their phase indices count within the member, not the "
                    "joined structure. Send the member without them, or send "
                    "the joined structure as one inline structure whose "
                    "restraints count phases in the joined list.",
                    where=[f"structure.{i}.restraints"])
            phases.extend(member.phases)
        structure = Structure(phases=phases)
    else:
        structure = _structure_form(payload, uploads, context, files)
    unknown = unknown_species(structure)
    if unknown:
        named = ", ".join(f"{u['label']} ({u['species']})" for u in unknown)
        raise GuiError(
            f"There is no form factor for {named}. Give each atom an element's symbol.",
            code="UNKNOWN_SPECIES",
            details=[{"said": f"{len(unknown)} atom(s) carry a scattering species this "
                      "build has no form factor for. A fit would fail at stage compile "
                      "with the same lookup. An ion falls back to the neutral atom, so "
                      "'O2-' is fine and 'D' is not."}],
            where=[f"{u['path']}.species" for u in unknown])
    return structure


def _structure_form(payload, uploads=None, context=None,
                    files: ModelFiles | None = None, before: int = 0) -> Structure:
    """One non-list ``structure`` form read as a :class:`Structure`, unchecked.

    :func:`_as_structure` is the boundary and runs the species check; this is
    the per-form dispatch under it.  A list inside a list is not a form, and is
    refused as a malformed model by the inline branch.
    """
    if payload is None:
        return Structure(phases=[])
    if _is_typed_cell(payload):
        structure = _typed_cell_structure(payload)
    elif isinstance(payload, dict) and ("cif" in payload or "upload" in payload):
        from ..crystallography.cif import structure_from_cif

        staged = None
        if "upload" in payload:
            if uploads is None:  # pragma: no cover - every caller passes one
                raise GuiError("uploads are not available here",
                               where=["structure.upload"])
            try:
                staged = uploads.get(str(payload["upload"]), "cif")
            except UploadRefused as exc:
                raise _refused(exc, ["structure.upload"]) from None
            path = str(staged.path)
        else:
            path = _need(payload, "cif")
        notes: list = []
        # aniso is opt-in on purpose: reading a file must not silently change
        # what a plan frees (CLAUDE.md, anisotropic ADPs)
        how = {"aniso": bool(payload.get("aniso", False)), "diagnostics": notes,
               "phase_name": str(payload.get("phase_name") or "").strip() or None}
        try:
            structure = (structure_from_cif(path, **how) if staged is None
                         else read_cif(staged, **how))
            if files is not None:
                files.add(STRUCTURE_FILE_NOTE,
                          Path(path).name if staged is None else staged.filename,
                          notes if staged is None else scrubbed(notes, staged), before)
        except UploadRefused as exc:
            raise _refused(exc, ["structure.cif"]) from None
        except (OSError, ValueError, RuntimeError) as exc:  # a server-side path
            raise GuiError(f"could not read structure from {path}: {exc}",
                           where=["structure.cif"]) from None
    else:
        structure = _validate(Structure, payload, "structure", context=context)
    return structure


def _with_file_optics(spec: Any, metadata: Callable[[], dict | None]) -> Any:
    """A preset spec with the pattern file's own optics as ``kbeta`` (WP-1539).

    The wizard form has no field for ``Source.kbeta``, so a preset built from
    it would drop what the file says.  A ``kbeta`` already in the spec outranks
    the file's, and anything other than a preset spec passes through.
    ``metadata`` is called only when it is needed.  A read that fails leaves
    the spec alone, because the project's own read of the file reports it.
    """
    if not (isinstance(spec, dict) and "preset" in spec and "kbeta" not in spec):
        return spec
    try:
        found = metadata()
    except (ValueError, OSError, TypeError, KeyError):
        return spec
    return {**spec, "kbeta": kbeta_from_metadata(found)}


def _as_instrument(payload, uploads=None,
                   files: ModelFiles | None = None) -> Instrument:
    """An :class:`Instrument` from an inline dict, a preset spec, or an upload.

    The preset form is what the import wizard sends: a geometry and an anode
    name, with the *wavelengths* supplied by the package's table rather than
    typed by a client (WP-0507's scale, kept in one place).
    """
    if payload is None:
        raise GuiError("'instrument' is required: Instrument has no default "
                       "source, and guessing an anode or a geometry would put a "
                       "wavelength nobody chose into every refined cell",
                       where=["instrument"])
    if isinstance(payload, dict) and "upload" in payload:
        if uploads is None:  # pragma: no cover - every caller passes one
            raise GuiError("uploads are not available here",
                           where=["instrument.upload"])
        try:
            staged = uploads.get(str(payload["upload"]), "instrument")
            notes: list = []
            instrument = with_geometry(read_instrument(staged, notes), payload)
            if files is not None:
                files.add(INSTRUMENT_FILE_NOTE, staged.filename, notes)
            return instrument
        except UploadRefused as exc:
            raise _refused(exc, exc.where or ["instrument.upload"]) from None
    if isinstance(payload, dict) and "preset" in payload:
        try:
            return instrument_from_preset(payload)
        except UploadRefused as exc:
            raise _refused(exc) from None
    return _validate(Instrument, payload, "instrument")


def _as_plan_argument(plan: Any):
    """A preset name or a plan spec, as something ``resolve_plan`` accepts."""
    if isinstance(plan, str):
        if plan not in PLAN_PRESETS:
            raise GuiError(f"unknown plan preset {plan!r}; "
                           f"available: {sorted(PLAN_PRESETS)}", where=["plan"])
        return plan
    return _validate(PlanSpec, plan, "plan").to_plan()
