"""The project container: one durable thing a session can point at.

A project is a **directory**, not an archive::

    my_sample.rex/
        project.json        settings + the data reference (schemas/project.py)
        11BM_NAC.fxye       the pattern file, byte-for-byte as measured
        history.jsonl       the refinement DAG, append-only
        live/               event streams for `rietx watch`
        exports/            CIFs, reflection and QPA tables

A directory because the history log's crash-safety story is *append-only writes
by one writer*, which an archive cannot keep: zipping would force a
rewrite-on-save and lose exactly the property that makes a JSONL log recoverable
and tailable while a fit runs.

**The pattern is copied verbatim.**  Not re-serialised, not normalised: the
readers derive the weights from the file's own esd column when it has one and
never override it (CLAUDE.md, Weights), so the bytes are the contract.  What
makes them trustworthy on re-open is :class:`~rietx.schemas.project.DataRef` —
a digest of the bytes, a digest of the *parsed* arrays, and the reader call that
produced them.

**Saving is about settings, not durability.**  Every verb that changes the model
commits a history node the moment it runs, so the work is on disk whether or not
anyone calls :meth:`Project.save`.  What ``save`` persists is the half of a
session that nothing else owns: the selected plan and mode, the excluded regions,
the UI's own keys.
"""

from __future__ import annotations

import hashlib
import shutil
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import ValidationError

from . import _about, _writer
from ._nearmiss import check_choice
from ._writer import ProjectInUseError
from .backend.api import check_backend
from .history.store import fingerprint, holds_a_log
from .history.tree import RefinementTree
from .io.formats.base import ScanNotChosen
from .io.formats.gsas import _first_bank_number
from .io.readers import identify_format, read_pattern, reader_options_for
from .optimize.least_squares import DEFAULT_SOLVER, SOLVERS
from .refine import _VERSION, Refinement, _refuse_read_only
from .runs import _replace
from .schemas.common import Diagnostic, Mode, check_mode, complaint
from .schemas.history import NodeAction
from .schemas.instrument import Instrument
from .schemas.migrate import AtomNumbering, migrate_document_text, newer_writer, schema_key
from .schemas.modulation import has_modulation
from .schemas.pattern import WINDOW_KEYWORDS, PatternData, require_two_theta
from .schemas.plan import PlanSpec
from .schemas.project import PROJECT_FORMAT_VERSION, DataRef, ProjectDoc, check_interval
from .schemas.structure import Structure

#: Conventional directory suffix, so a file picker can recognise a project.
#: Not enforced — ``create`` writes wherever it is told — because silently
#: renaming a path the caller chose is worse than an unconventional name.
#: The token itself is a format contract, so it lives in :mod:`._about` with
#: the other name-bearing literals rather than being spelled here (WP-1062).
PROJECT_SUFFIX = _about.PROJECT_SUFFIX

PROJECT_JSON = "project.json"
HISTORY_FILE = "history.jsonl"
LIVE_DIR = _about.LIVE_DIR_NAME
EXPORTS_DIR = "exports"


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Project:
    """A refinement session stored on disk, which you can open and save.

    Parameters
    ----------
    path
        The project's directory. :meth:`create` and :meth:`open` build the object from
        one, and are the way to make it.
    doc
        The project's settings, as ``project.json`` holds them.
    data
        The pattern the project fits.
    refinement
        The working state, whose history is the project's.
    data_diagnostics
        What the reader repaired or assumed in the pattern file, kept under the same
        name. ``None`` keeps an empty list.
    history_diagnostics
        What was repaired when the history was read, kept under the same name. ``None``
        keeps an empty list.

    Notes
    -----
    ``project.refinement`` is the working state (positioned at the history head)
    and ``project.data`` the pattern it is fitted against; :meth:`fit` and
    :meth:`run_stage` are thin wrappers that supply both plus the project's own
    settings, so a caller holds one object instead of four.
    """

    def __init__(self, path: str | Path, doc: ProjectDoc, data: PatternData,
                 refinement: Refinement,
                 data_diagnostics: list[Diagnostic] | None = None,
                 history_diagnostics: list[Diagnostic] | None = None):
        self.path = Path(path)
        self.doc = doc
        self.data = data
        self.refinement = refinement
        refinement._project = self      # the settings a history step puts back
        #: what the reader repaired or assumed on the *last* read of the pattern
        #: — a reversed scan, a dropped duplicate, an option that did not apply.
        #: In memory only, and deliberately **not** a ``project.json`` field:
        #: they are a deterministic function of bytes + reader + options, all
        #: three of which ``DataRef`` already records, so storing them would be
        #: a second authority.  Putting the repairs in the reader also puts them
        #: under the fingerprint check, so changing one later fires the existing
        #: "a reader change, not a corrupt project" message.
        self.data_diagnostics: list[Diagnostic] = list(data_diagnostics or [])
        #: what :meth:`RefinementTree.load` repaired on the last open of the
        #: history log: ``DECLARED_RANGE_RESTORED``, a caller's own
        #: ``Parameter`` a release before its class inherited left unbounded
        #: (issue #204), and ``HISTORY_EARLIER_TREE_SKIPPED``, a log an older
        #: release doubled (WP-2031), among them.  In memory only, for ``data_diagnostics``' reason: a
        #: deterministic function of the log and this release, so storing it
        #: would be a second authority.  Empty for a project this release made.
        self.history_diagnostics: list[Diagnostic] = list(history_diagnostics or [])
        #: whether :meth:`open` was asked to write nothing here (``read_only=True``)
        self.read_only: bool = False
        #: ``project.json`` as this object last read or wrote it, so a save
        #: never replaces settings another program put there (WP-2397)
        self._saved: bytes | None = None

    def __setattr__(self, name: str, value: object) -> None:
        """Refuse a setting assigned here, where no fit would read it.

        The settings are ``doc``'s, so ``project.mode = "lebail"`` made an
        attribute nothing looks at and the next fit ran in the old mode.
        """
        if name in ProjectDoc.model_fields:
            how = ("project.set_excluded_regions(regions) sets them"
                   if name == "excluded_regions" else f"project.doc.{name} = … sets it")
            raise AttributeError(f"a Project has no {name!r} of its own, so assigning it "
                                 f"would change no fit: {how}, and project.save() keeps it")
        super().__setattr__(name, value)

    # ------------------------------------------------------------------
    # construction
    # ------------------------------------------------------------------
    @classmethod
    def create(cls, path: str | Path, *, pattern: str | Path,
               structure: Structure | None = None,
               instrument: Instrument,
               mode: Mode = "rietveld",
               plan: Any = None,
               two_theta_limits: tuple[float, float] | None = None,
               excluded_regions: list[tuple[float, float]] | None = None,
               reader_options: dict[str, Any] | None = None,
               ui: dict[str, Any] | None = None,
               backend: str = "numpy", solver: str = DEFAULT_SOLVER) -> "Project":
        """Create a project directory around a pattern file and a model.

        Parameters
        ----------
        path
            The directory to make. One that already holds a project raises
            ``FileExistsError``.
        pattern
            The path of the pattern file, which is copied into the directory unchanged.
            A :class:`PatternData` is not taken. A time-of-flight pattern is refused.
        structure
            The phases. ``None`` makes a project with none, for picking peaks and
            indexing; a refinement needs a phase added first.
        instrument
            The instrument and its source.
        mode
            The mode :meth:`fit` runs in unless told otherwise: ``"rietveld"``,
            ``"lebail"`` or ``"pawley"``.
        plan
            The plan the project keeps: a preset from the [plan presets](plans.md), a
            ``RefinementPlan`` or its ``PlanSpec``. A preset is stored as the stages it
            runs in this mode and geometry. :meth:`fit` runs it only when asked, with
            ``plan=project.doc.plan``. ``None`` keeps none.
        two_theta_limits
            The ``(low, high)`` range in degrees 2θ that the project's fits use.
            ``None`` is the whole pattern.
        excluded_regions
            ``(low, high)`` ranges in degrees 2θ to leave out of every fit, added to any
            that the pattern file marks itself.
        reader_options
            Options for reading the file, as a dict: ``{"scan": 1}`` ([reader
            options](settings.md#reader-options)). The ones this format takes are
            stored, so :meth:`open` reads the file the same way. ``None`` passes none.
        ui
            The GUI's own settings, stored as given. No fit reads them.
        backend
            As for :class:`Refinement`. The project does not store it, so pass it to
            :meth:`open` too.
        solver
            As for :class:`Refinement`, and not stored either.

        Notes
        -----
        ``pattern`` is a **path**, not a :class:`PatternData`: a project's
        pattern is the file as measured, and copying the bytes is what keeps the
        reader's esd-column semantics intact.  A caller holding data in memory
        writes it out first, and thereby chooses the format its esds live in.

        ``structure=None``, the default, creates a **pattern-only** project:
        zero phases, which is a project whose phase is not yet known rather than
        an unfinished one (WP-1207).  Peak picking, indexing and the instrument
        and background parameters all work over it, and the routes out of it —
        adopting an indexed candidate, or
        :func:`~rietx.schemas.structure.lebail_scaffold` over a typed symbol and
        cell — need a project to arrive in.  Refining it is what is refused, by
        the verb (:class:`~rietx.refine.NoPhasesError`), never by the document.

        ``reader_options`` are :data:`~rietx.io.readers.READER_OPTIONS` keys —
        ``block``, which names a pdCIF data block (several certification files
        carry a measured *and* a calculated one), and ``scan``, which names one
        of the several measurements a vendor file holds.  The **effective** ones
        are recorded, so re-opening reproduces the reader *call* rather than
        merely re-reading the bytes: the same ``.ras`` is a different pattern
        depending on which scan was chosen, and neither the bytes nor the
        fingerprint can say which that was.
        """
        # every choice before the directory exists: a refusal after the
        # history log is written strands a create that cannot be retried
        check_mode(mode)
        check_backend(backend)
        check_choice("solver", solver, SOLVERS)
        root = Path(path)
        src = Path(pattern)
        if (root / PROJECT_JSON).exists():
            raise FileExistsError(
                f"{root} already holds a {PROJECT_JSON}; open it instead of "
                "creating over it")
        if holds_a_log(root / HISTORY_FILE):
            # a create that raised part-way wrote the log's header and no
            # project.json; a log holds one tree (WP-2031), so it is refused
            # here, before the pattern is copied, with what left it there
            raise FileExistsError(
                f"{root} holds a {HISTORY_FILE} but no {PROJECT_JSON}, so an "
                "earlier create stopped part-way. Remove that directory, or "
                "create the project at another path")
        if not src.is_file():
            raise FileNotFoundError(f"pattern file not found: {src}")
        # a cell the table refuses (WP-2150) is refused before the directory
        # exists, so no project stores a root that no fit could start from
        from .crystallography.symmetry import check_phase_cell_ties
        for ip, phase in enumerate(structure.phases if structure is not None else []):
            check_phase_cell_ties(phase, prefix=f"phases.{ip}")
        root.mkdir(parents=True, exist_ok=True)

        copied = root / src.name
        if copied.resolve() != src.resolve():
            shutil.copyfile(src, copied)  # bytes, not a re-serialisation

        fmt = identify_format(copied)
        notes: list[Diagnostic] = []
        options = reader_options_for(fmt, reader_options or {}, diagnostics=notes)
        data = read_pattern(copied, diagnostics=notes, **options)
        # the options pre-filter above reports an ignored option into
        # ``notes`` only, so the pattern carries the whole list (WP-2304)
        data.diagnostics = list(notes)
        # A project is a refinement's durable form, so a pattern it cannot
        # refine has nothing to be one of — and DataRef records a
        # ``two_theta_range``, which is a 2θ by its name.
        require_two_theta(data, "Project.create()")
        if excluded_regions:
            # The union, never a replacement: the reader's own exclusions (a
            # pdCIF's zero-weight points) are not the caller's to overwrite.
            data.excluded_regions = list(data.excluded_regions) + [
                tuple(r) for r in excluded_regions
                if tuple(r) not in data.excluded_regions]

        plan_spec = _as_plan_spec(plan, mode, instrument.geometry.kind)
        doc = ProjectDoc(
            package_version=_VERSION,
            created_utc=_utcnow(),
            updated_utc=_utcnow(),
            patterns=[_data_ref(copied, data, fmt.name, options)],
            mode=mode,
            plan=plan_spec,
            two_theta_limits=two_theta_limits,
            excluded_regions=list(data.excluded_regions),
            history_file=HISTORY_FILE,
            ui=dict(ui or {}),
        )

        tree = RefinementTree.for_data(
            data, path=root / doc.history_file,
            plan=None if plan_spec is None else plan_spec.to_plan(),
            package_version=_VERSION)
        ref = Refinement(structure if structure is not None else Structure(phases=[]),
                         instrument, backend=backend, solver=solver,
                         history=tree)
        # The root node is the as-created model, so "undo everything" has a
        # target from the first click.  Built from ``snapshot()`` rather than
        # hand-assembled: that is what a plain ``Refinement.fit`` records, µR
        # resolution included, and a project must not record something else.
        # The range and the regions are the project's, which no fit has set.
        tree.add(parents=[], action=NodeAction(kind="root"),
                 state=ref.snapshot().model_copy(update={
                     "two_theta_limits": doc.two_theta_limits,
                     "excluded_regions": list(doc.excluded_regions)}))
        ref.checkout("head")  # point the working tree at it (and persist the ref)

        (root / LIVE_DIR).mkdir(exist_ok=True)
        (root / EXPORTS_DIR).mkdir(exist_ok=True)
        project = cls(root, doc, data, ref, notes)
        project.save()
        return project

    @classmethod
    def open(cls, path: str | Path, *, backend: str = "numpy",
             solver: str = DEFAULT_SOLVER,
             read_only: bool = False) -> "Project":
        """Open an existing project, resuming at the history head.

        Parameters
        ----------
        path
            The project's directory, or the ``project.json`` in it.
        backend
            As for :class:`Refinement`. A project does not store the one it was made
            with.
        solver
            As for :class:`Refinement`, and not stored either.
        read_only
            ``True`` opens the project to look at: nothing done to it reaches
            its directory. Its history moves in memory alone, and :meth:`save`,
            :meth:`fit` and :meth:`run_stage` raise, as do ``fit`` and
            ``run_stage`` of its ``refinement``. The project is the one on disk
            at the moment of the call, so open it again to see later steps.

        Notes
        -----
        Every binding is re-checked rather than assumed, and each failure raises
        with its own message because each has a different cause: a missing
        pattern file, bytes that changed under the project, a *reader* that now
        parses the same bytes differently, or a history tree recorded against
        another pattern entirely.  ``refine.replay`` already refuses that last
        one; a container that silently rebound a tree to different data would be
        the confident-wrong-singleton failure one level up.

        Opening writes nothing, so a project another program is writing opens
        as well as any other.  The first write to it raises
        :class:`ProjectInUseError` before any work (WP-2397).
        """
        check_backend(backend)
        check_choice("solver", solver, SOLVERS)
        root = Path(path)
        if root.is_file() and root.name == PROJECT_JSON:
            root = root.parent
        doc_path = root / PROJECT_JSON
        if not doc_path.is_file():
            raise FileNotFoundError(f"not a project directory (no {PROJECT_JSON}): {root}")
        # a v1.2 project spells the component paths the old way in its saved
        # plan's globs, which would load clean and then free nothing
        # (schemas/migrate.py)
        saved = doc_path.read_bytes()
        doc_text, _ = migrate_document_text(saved.decode("utf-8"))
        try:
            doc = ProjectDoc.model_validate_json(doc_text)
        except ValidationError as exc:
            raise ValueError(f"{doc_path}: {complaint(exc)}" + newer_writer(
                doc_text, "format_version", PROJECT_FORMAT_VERSION)) from exc

        major = doc.format_version.split(".")[0]
        if major != PROJECT_FORMAT_VERSION.split(".")[0]:
            raise ValueError(
                f"{doc_path}: project format {doc.format_version} was written by "
                f"another version of rietx (this one reads "
                f"{PROJECT_FORMAT_VERSION}); it was saved by package version "
                f"{doc.package_version or 'unknown'}")
        if len(doc.patterns) != 1:
            raise ValueError(
                f"{doc_path}: this version opens single-pattern projects only, "
                f"found {len(doc.patterns)}; joint projects are "
                "a later milestone (the list is the seam, not a feature yet)")

        ref_doc = doc.patterns[0]
        pattern_path = root / ref_doc.filename
        if not pattern_path.is_file():
            raise FileNotFoundError(
                f"{doc_path}: the project's pattern file {ref_doc.filename} is "
                "missing from the project directory")
        actual_sha = _sha256(pattern_path)
        if actual_sha != ref_doc.sha256:
            raise ValueError(
                f"{pattern_path}: file has changed since the project was created "
                f"(sha256 {actual_sha[:8]}, recorded {ref_doc.sha256[:8]}); the "
                "history was fitted against the recorded bytes")

        notes: list[Diagnostic] = []
        options = _reader_options(ref_doc)
        chosen_bank: str | None = None
        chosen_scan: str | None = None
        if ref_doc.reader == "gsas" and "bank" not in options:
            # A project written before read_gsas refused a multi-bank file
            # recorded no bank, and that reader answered with the first one.
            # The recorded fingerprint still vouches for the choice.
            first = _first_bank_number(pattern_path)
            if first is not None:
                chosen_bank = options["bank"] = str(first)
        try:
            data = read_pattern(pattern_path, diagnostics=notes, **options)
        except ScanNotChosen:
            # A project written before the readers refused a multi-scan file
            # with no ``scan=`` (WP-2006, § Rulings 23) recorded no scan, and
            # the reader answered with scan 0.  The recorded fingerprint
            # vouches for the choice below, as it does for the bank above.
            notes = []
            chosen_scan = options["scan"] = "0"
            data = read_pattern(pattern_path, diagnostics=notes, **options)
        # ``Project.create`` refuses a TOF pattern, so a project on disk should
        # never point at one — but the file it points at is on disk beside it
        # and the document is editable, so the reopen asks again rather than
        # inheriting the create's answer.
        require_two_theta(data, "Project.open()")
        actual_fp = fingerprint(data.x(), data.intensity)
        accepted = {actual_fp, _pre_1952_gsas_fingerprint(ref_doc.reader, data)}
        if ref_doc.fingerprint not in accepted:
            raise ValueError(
                f"{pattern_path}: the bytes match but this version parses them "
                f"differently (fingerprint {actual_fp[:8]}, recorded "
                f"{ref_doc.fingerprint[:8]}) — a reader change, not a corrupt "
                "project; the recorded reader was "
                f"{ref_doc.reader!r} with options {ref_doc.options}")
        if chosen_bank is not None:
            # The fingerprint has vouched for the bank, so it joins the
            # reference: the reader call is part of it (CLAUDE.md § Project),
            # and the next save records the **effective** options, as
            # ``_data_ref`` does at create.  From then on the bank is asked
            # for by its number, never found by its place in the file.
            ref_doc.options["bank"] = chosen_bank
        if chosen_scan is not None:
            ref_doc.options["scan"] = chosen_scan
        if ref_doc.reader == "fullprof_ins0" and ref_doc.has_sigma:
            _adopt_ins0_exclusions(doc, ref_doc, data)
        data.diagnostics = notes = _as_saved(doc, ref_doc, data, notes)
        data.excluded_regions = [tuple(r) for r in doc.excluded_regions]

        history_path = root / doc.history_file
        if not history_path.is_file():
            raise FileNotFoundError(
                f"{doc_path}: history log {doc.history_file} is missing; it holds "
                "the model state (project.json holds only the settings)")
        history_notes: list[Diagnostic] = []
        tree = RefinementTree.load(history_path, diagnostics=history_notes)
        if tree.header.data_fingerprint and tree.header.data_fingerprint not in accepted:
            raise ValueError(
                f"{history_path}: this history was recorded against a different "
                f"pattern (fingerprint {tree.header.data_fingerprint[:8]}, data "
                f"reads {actual_fp[:8]})")
        if tree.head is None:
            raise ValueError(
                f"{history_path}: no node to resume from; the log has no records")

        if read_only:
            tree.path = None  # in memory from here: nothing is appended
        ref = Refinement.from_node(tree, "head", backend=backend, solver=solver)
        # so the report and the files of a step fitted in another session can
        # be computed again, as after a move (``Refinement._have_answer``)
        ref._fit_pattern = data
        recounted = False
        if doc.plan is not None:
            # the plan counted the atoms of the step the project stands at
            # until format 1.8 (WP-2140)
            lost: list[str] = []
            count = AtomNumbering([ph.atoms for ph in ref.structure.phases])
            stages = count.stages(doc.plan.stages, lost=lost,
                                  places=schema_key(doc.format_version) < schema_key("1.8"))
            recounted = stages != doc.plan.stages
            doc.plan = doc.plan.model_copy(update={"stages": stages})
            if lost:
                history_notes.append(Diagnostic(
                    level="info", code="HISTORY_ATOM_REFERENCES_KEPT",
                    message=(f"this project's plan holds {len(lost)} pattern(s) that "
                             "counted atoms by their place and reached none: "
                             f"{', '.join(dict.fromkeys(lost))}. Each is left out, since "
                             "the atom labels now in a path would make it reach some."),
                    suggestion="Nothing the plan frees changes.",
                    value=float(len(lost))))
        doc.format_version = PROJECT_FORMAT_VERSION   # what `doc` holds from here
        project = cls(root, doc, data, ref, notes, history_notes)
        project.read_only = read_only
        ref._read_only = root.name if read_only else None
        project._saved = saved
        if recounted and not read_only:
            tree._before_append.append(
                partial(project._write_as_read, saved,
                        doc.model_dump_json(indent=2).encode("utf-8")))
        return project

    # ------------------------------------------------------------------
    # persistence
    # ------------------------------------------------------------------
    def save(self) -> None:
        """Rewrite ``project.json``.  Never touches the pattern or the JSONL.

        Raises :class:`ProjectInUseError`, with the file as it was, when another
        program has the project or has saved other settings since this one was
        opened.
        """
        self._refuse_read_only("save")
        # a window asks `_check_writer` as it saves, and another may take over
        with self.history._end.lock, _writer.turn(self.path):
            self._check_settings()
            self.doc.updated_utc = _utcnow()
            text = self.doc.model_dump_json(indent=2).encode("utf-8")
            target = self.path / PROJECT_JSON
            tmp = target.with_suffix(".json.tmp")
            tmp.write_bytes(text)
            _replace(tmp, target)  # a crash leaves the previous doc, not half of one
            self._saved = text

    def _write_as_read(self, was: bytes, text: bytes) -> None:
        """Write ``project.json`` as :meth:`open` read it, unless it was saved since.

        Its plan counted the atoms of the step the project stood at.  Opening
        writes nothing, and the next step may name or order the atoms
        differently, so the file goes onto labels before that step does
        (WP-2140).  Settings changed since and not saved stay unsaved.
        """
        target = self.path / PROJECT_JSON
        if target.read_bytes() != was:
            return
        tmp = target.with_suffix(".json.tmp")
        tmp.write_bytes(text)
        _replace(tmp, target)
        self._saved = text

    def _check_settings(self) -> None:
        """Raise ``ProjectInUseError`` when a save would replace another
        program's settings."""
        _writer.check(self.path)
        target = self.path / PROJECT_JSON
        if self._saved is not None and target.is_file() \
                and target.read_bytes() != self._saved:
            raise ProjectInUseError(
                f"the settings of {self.path.name} were saved by another window, "
                "script or Project after it was opened here. Nothing was written "
                "here. Open it again to go on from them: "
                f"Project.open({str(self.path.resolve())!r})")

    def _check_writer(self) -> None:
        """Raise ``ProjectInUseError`` when this project is no longer this
        object's to write: the question a window asks each second (WP-2397)."""
        with self.history._end.lock:
            self._check_settings()
            self.history._check_writer()

    def _refuse_read_only(self, verb: str) -> None:
        _refuse_read_only(self.path.name if self.read_only else None, verb)

    # ------------------------------------------------------------------
    # the session
    # ------------------------------------------------------------------
    @property
    def history(self) -> RefinementTree:
        return self.refinement._require_history()

    @property
    def live_dir(self) -> Path:
        """Where an event stream belongs, so ``rietx watch`` can find it."""
        return self.path / LIVE_DIR

    @property
    def exports_dir(self) -> Path:
        return self.path / EXPORTS_DIR

    @property
    def data_ref(self) -> DataRef:
        return self.doc.patterns[0]

    def set_excluded_regions(self, regions: list[tuple[float, float]]) -> None:
        """Mask 2θ regions out of the residual, in the document *and* the data.

        One verb because the two must not disagree, and it does not rebind the
        history: the fingerprint is over the measured arrays, so excluding a
        region leaves every node replayable on the regions it records.
        """
        self.doc.excluded_regions = [tuple(r) for r in regions]
        self.data.excluded_regions = list(self.doc.excluded_regions)

    def _settings_in_force(self) -> tuple:
        """What the next run uses: the excluded regions, the 2θ range, the mode
        and the stored plan."""
        limits = self.doc.two_theta_limits
        return ([tuple(r) for r in self.doc.excluded_regions],
                None if limits is None else tuple(limits), self.doc.mode, self.doc.plan)

    def _step_settings(self, node) -> tuple:
        """:meth:`_settings_in_force` as ``node`` has them on record, today's
        standing in for each it has not.

        A step records its regions since WP-1990.  Its range and mode are the
        last fit's, so before any fit an older step's range is no record.  An
        older step's mode is the last fit's too, and its plan is not on record.
        """
        regions, limits, mode, plan = self._settings_in_force()
        state, ran = node.state, self._last_run(node)
        if state.excluded_regions is not None:
            regions = [tuple(r) for r in state.excluded_regions]
        if state.excluded_regions is not None or ran is not None:
            limits = (None if state.two_theta_limits is None
                      else tuple(state.two_theta_limits))
        if ran is not None:
            mode = state.mode
        if state.settings is not None:
            plan = state.settings.plan
            if ran is not node:
                mode = state.settings.mode
        return regions, limits, mode, plan

    def _last_run(self, node):
        """The last fitted step on ``node``'s line, itself included, or ``None``."""
        return next((n for n in reversed(self.history.lineage(node.id))
                     if n.metrics.statistics is not None), None)

    def _put_back(self, node, was: tuple | None = None) -> str:
        """Make ``node``'s settings the project's; one line on what changed.

        Going back in the history restores the state as it was then, as undo
        does in any program (the maintainer's rulings of 2026-12-24, WP-1990,
        and of 2026-12-26 for the plan, WP-2140).
        ``was`` are the settings to compare with, where the caller has moved one
        already.  Empty where nothing changed.
        """
        was = was or self._settings_in_force()
        regions, limits, mode, plan = now = self._step_settings(node)
        if now != self._settings_in_force():
            self.set_excluded_regions(regions)
            self.doc.two_theta_limits, self.doc.mode = limits, mode
            self.doc.plan = plan and plan.model_copy(deep=True)
        said = []
        if regions != was[0]:
            said.append(f"Excluded regions put back: {_ranges(regions) or 'none'}.")
        elif self._regions_unknown(node):
            said.append("This step was made before steps recorded their excluded "
                        "regions, so the project's stay: "
                        f"{_ranges(regions) or 'none'}.")
        if limits != was[1]:
            said.append("2θ range put back: "
                        + ("the whole pattern." if limits is None
                           else f"{_ranges([limits])}."))
        if mode != was[2]:
            names = {"rietveld": "Rietveld", "lebail": "Le Bail", "pawley": "Pawley"}
            said.append(f"Fit mode put back: {names[mode]}.")
        if plan != was[3]:
            said.append(f"Plan put back: {self._plan_in_words(plan)}.")
        return " ".join(said)

    def _plan_in_words(self, plan: PlanSpec | None) -> str:
        """A preset's name, else the names of the stages."""
        if plan is None:
            return "the default"
        geometry = self.refinement.instrument.geometry.kind
        modulated = has_modulation(self.refinement.structure)
        names = (plan.preset_name(mode, geometry, modulated)
                 for mode in (self.doc.mode, "rietveld", "pawley", "lebail"))
        return next(filter(None, names), None) or (
            "the stages " + ", ".join(s.name for s in plan.stages))

    def _regions_unknown(self, node) -> bool:
        """Whether ``node`` may have been made under other regions than today's
        and does not say.  Its last fit's count of points answers where it had
        one."""
        if node.state.excluded_regions is not None:
            return False
        ran = self._last_run(node)
        if ran is None:
            return bool(self.doc.excluded_regions)
        kept = fitted_mask(self.data, ran.state.two_theta_limits)
        return int(kept.sum()) != ran.metrics.statistics.n_points

    def fitted_mask(self):
        """True per measured channel for the points the *next* run will fit.

        ``compile_model``'s first act, asked of a project rather than of a
        pattern: the exclusion mask intersected with ``two_theta_limits``.  It
        exists because a picture of a masked pattern needs to draw both halves —
        the surviving channels *and* the ones the protocol removed — and every
        caller that open-coded the intersection was one edit away from
        disagreeing with the residual about what is in it (WP-1033).

        Not a duplicate of the forward model's line: that one takes a
        :class:`PatternData` and a limits tuple, which is the level a fit runs
        at, and it is pinned to this one by asserting the fitted channel count
        against ``len(result.two_theta)``.

        The arithmetic itself is :func:`fitted_mask`, so a pattern that is *not*
        this project's one — a series member (WP-1016), run under this project's
        protocol but held outside its single-pattern document — asks the same
        question of the same function rather than open-coding the intersection a
        second time.
        """
        return fitted_mask(self.data, self.doc.two_theta_limits)

    def parameters(self, **kw):
        """:meth:`Refinement.parameters` answered for *this project's* mode.

        The refinement's carried mode is what its last stage ran in, and before
        the first run it is the ``"rietveld"`` default — while the document says
        what the next run will use.  Without this, a Le Bail project's
        ``.atoms.`` rows come back with ``mode_fixed=False`` and a client renders
        the mandatory dummy atom's ``biso`` as editable, which is exactly the
        trap that flag was added to close.
        """
        kw.setdefault("mode", self.doc.mode)
        return self.refinement.parameters(**kw)

    def _default_window(self, kw: dict) -> bool:
        """Give ``kw`` the document's 2θ range where the call names no window of
        its own; whether the run has one."""
        named = [k for k in ("tof_limits", "d_limits") if kw.get(k) is not None]
        if not named:
            kw.setdefault("two_theta_limits", self.doc.two_theta_limits)
        return bool(named) or kw["two_theta_limits"] is not None

    def fit(self, **kw):
        """:meth:`Refinement.fit` on this project's data, mode and limits.

        **The stored plan runs only when it is named** (WP-2341):
        ``project.fit()`` refines the parameters set to refine, as
        ``ref.fit(data)`` does, and ``project.fit(plan=project.doc.plan)`` runs
        the plan the project keeps.  They are the GUI's two run buttons.

        ``telemetry`` joins the setdefaults because **this is the only object
        that knows the project's path**, and it stays that way: a
        ``Refinement``'s reference to its project is for the settings a history
        step puts back, and a run reads no path from it.
        A bare ``ref.fit()`` on the refinement this hands out derives the same
        answer instead (``Refinement._project_hint``), and never depends on
        this line having run.
        """
        self._refuse_read_only("fit")
        kw.setdefault("mode", self.doc.mode)
        self._default_window(kw)
        kw.setdefault("telemetry", self.live_dir)
        if (kw.get("plan") is None and self.doc.plan is not None
                and not self.refinement._table_for(self.refinement.structure)
                .paths_with_setting(True)):
            raise ValueError(
                "no parameter is set to refine, and project.fit() refines only "
                "those. To run the plan this project stores, name it: "
                "project.fit(plan=project.doc.plan). To choose the parameters, "
                "project.refinement.set_vary([...], True)")
        return self.refinement.fit(self.data, **kw)

    def run_stage(self, stage, **kw):
        """:meth:`Refinement.run_stage` on this project's data and settings.

        ``mode`` is passed explicitly rather than left to the refinement's
        carried value: before the first run that value is the ``"rietveld"``
        default, and a Le Bail project driven one stage at a time would otherwise
        silently start in the wrong intensity model.
        """
        self._refuse_read_only("run_stage")
        kw.setdefault("mode", self.doc.mode)
        if not self._default_window(kw):
            # the whole pattern, as ``fit`` reads it.  ``Refinement.run_stage``
            # reads None as the range it carries, which a step moved to by ⌘Z
            # can hold while the project's is off (WP-1990)
            self.refinement._limits = None
        kw.setdefault("telemetry", self.live_dir)
        if self.doc.plan is not None:
            # the stored plan's absent-phase hold and correlation guard, which
            # a stage driven by hand would otherwise take at the defaults
            # (WP-2002, B1)
            kw.setdefault("phase_support_sigma", self.doc.plan.phase_support_sigma)
            kw.setdefault("correlation_guard", self.doc.plan.correlation_guard)
            # and its shift test (WP-2317 R6), so a project whose plan keeps
            # the solver's 1e-9 stop drives its stages by hand at it too
            kw.setdefault("shift_over_esd_tol", self.doc.plan.shift_over_esd_tol)
        return self.refinement.run_stage(self.data, stage, **kw)

    def __repr__(self) -> str:  # pragma: no cover - convenience
        n = len(self.history) if self.refinement.history is not None else 0
        return (f"Project({self.path.name!r}, {self.data_ref.filename!r}, "
                f"{n} history nodes, at {self.refinement._head_id})")


# ----------------------------------------------------------------------
def fitted_mask(data: PatternData, limits: tuple[float, float] | None):
    """Which of ``data``'s channels a run under these limits would fit.

    :meth:`Project.fitted_mask`'s arithmetic, taking the pattern explicitly so
    the *same* authority answers for a pattern the project does not own.  Public
    because it has a second caller (the GUI's series window) and because a third
    open-coding of ``in_range_mask() & limits`` is the drift WP-1033 measured.

    The limits are on the pattern's own abscissa, degrees on a 2θ pattern and
    µs on a bank: what :func:`~rietx.schemas.pattern.fit_window` makes of a
    fit's keyword.
    """
    import numpy as np

    mask = data.in_range_mask()
    if limits is not None:
        lo, hi = limits
        # compile_model refuses these limits, so this answer must too (WP-1986)
        check_interval(WINDOW_KEYWORDS[data.axis], lo, hi)
        x = data.x()
        mask &= (x >= lo) & (x <= hi)
    return np.asarray(mask, dtype=bool)


def _ranges(pairs) -> str:
    return ", ".join(f"{lo:g}-{hi:g}°" for lo, hi in pairs)


def _as_plan_spec(plan: Any, mode: Mode, geometry: str) -> PlanSpec | None:
    """A ``PlanSpec`` from a preset name, a ``RefinementPlan`` or a spec.

    A preset name is expanded through ``mode`` and the instrument's ``geometry`` kind, by ``resolve_plan`` (WP-2015): a project
    records the plan's stages and settings as they will run
    (``PlanSpec.preset_name``), so ``"mccusker_default"`` in a Le Bail project
    is ``profile_only``'s stages, as ``Refinement.fit`` and the GUI's preset
    route read it (WP-2102).  Its ``closing_window_tol`` stays ``"auto"`` where
    the plan leaves it so, for the fit's table to settle (#1854).
    """
    if plan is None or isinstance(plan, PlanSpec):
        return plan
    from .strategy.staged import resolve_plan

    return PlanSpec.from_plan(resolve_plan(plan, mode, geometry))


def _data_ref(path: Path, data: PatternData, reader: str,
              options: dict[str, Any]) -> DataRef:
    tt = data.two_theta
    return DataRef(
        filename=path.name,
        sha256=_sha256(path),
        fingerprint=fingerprint(data.two_theta, data.intensity),
        reader=reader,
        # the **effective** options — the ones the parse actually used, which
        # are what reopening has to replay.  A requested-but-ignored key
        # recorded here would change nothing and mislead.  ``str`` because
        # ``DataRef.options`` is dict[str, str]; ``reader_options_for`` coerces
        # them back on the way in.
        options={k: str(v) for k, v in options.items()},
        n_points=len(tt),
        two_theta_range=(tt[0], tt[-1]),
        has_sigma=data.sigma is not None,
    )


def _pre_1952_gsas_fingerprint(reader: str, data: PatternData) -> str | None:
    """The fingerprint the ``gsas`` reader gave this file before WP-1952.

    It dropped every channel with an esd of zero or below, in silence, where
    it now keeps them and ``read_pattern`` leaves them out of the fit.  A
    project made before records the shorter arrays, and must still open: the
    channels it lacks are the ones the fit now excludes, so the fit is the
    same.  ``None`` where the two readings cannot differ.
    """
    if reader != "gsas" or data.sigma is None:
        return None
    bad = data.nonpositive_sigma_mask()
    if not bad.any():
        return None
    keep = ~bad
    return fingerprint(np.asarray(data.x())[keep],
                       np.asarray(data.intensity, dtype=np.float64)[keep])


def _adopt_ins0_exclusions(doc: ProjectDoc, ref: DataRef, data: PatternData) -> None:
    """Bring a project 1.14.0 made over a FullProf ``Ins = 0`` file up to date.

    That reader returned σ = √y, with σ = 0 keeping a count of zero or below
    out of the fit.  It now returns no σ and excludes those counts by region
    (WP-2337), and the fallback would weight them at σ = 1.  So the reader's
    regions join the project's, and its ``PATTERN_ZERO_WEIGHT_EXCLUDED`` in
    :attr:`Project.data_diagnostics` says which.  ``has_sigma`` is the key: only the
    old reader recorded one, and clearing it means a region removed after the
    next save stays removed.  In memory until that save, as the bank is.

    A project that asked for ``nonpositive_sigma="poisson"`` fits those counts
    at σ = 1 on purpose, which the fallback still does, so it gains no region.
    """
    if ref.options.pop("nonpositive_sigma", None) != "poisson":
        have = [tuple(r) for r in doc.excluded_regions]
        doc.excluded_regions = have + [r for r in data.excluded_regions
                                       if tuple(r) not in have]
    ref.has_sigma = False


def _as_saved(doc: ProjectDoc, ref: DataRef, data: PatternData,
              notes: list[Diagnostic]) -> list[Diagnostic]:
    """The reader's notes, corrected where this project fits points the pdCIF
    reader now leaves out (WP-2006).

    A project keeps its own regions, so one saved before the reader read an
    empty weight as such a mark, or one whose user took the region away, still
    fits those points.  The reader's note says they were excluded, so it then
    says that this project has them, and gives the call that leaves them out.
    """
    if ref.reader != "pdcif" or not data.excluded_regions:
        return notes
    have = [tuple(r) for r in doc.excluded_regions]
    # a region counts as lacking where the next fit would still use a point in it
    fits = fitted_mask(data.model_copy(update={"excluded_regions": have}),
                       doc.two_theta_limits)
    x = data.x()
    lacks = [(lo, hi) for lo, hi in data.excluded_regions
             if (fits & (x >= lo) & (x <= hi)).any()]
    if not lacks:
        return notes
    more = (f" This project was saved without {len(lacks)} of these regions, so its "
            f"fits use those points. "
            f"project.set_excluded_regions({have + lacks}) leaves them out.")
    return [note.model_copy(update={"message": note.message + more})
            if note.code == "PATTERN_ZERO_WEIGHT_EXCLUDED" else note for note in notes]


def _reader_options(ref: DataRef) -> dict[str, str]:
    """The recorded reader keywords, as ``read_pattern`` kwargs."""
    return {k: v for k, v in ref.options.items() if v is not None}
