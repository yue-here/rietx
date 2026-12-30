"""Schemas for the project container — what a saved session *is* on disk.

Two rules shape these models, and both are about avoiding a second authority:

**The model state is not here.**  ``project.json`` carries the data reference
and the settings; the parameter values, the vary flags and the free set live in
``history.jsonl``, whose head is the working state.  Every verb that changes
them (``set_vary``, ``set_values``, ``edit``, a stage) already commits a node, so
a copy in this document could only ever be a second opinion about the same
numbers — and WP-1004 spent its session on what happens when a stage's arguments
exist in three places and one of them silently loses a field.  The consequence
is worth stating plainly: **saving is about settings, not about durability.**  A
refinement is on disk the moment its node is appended, whether or not anyone
called ``Project.save``.

**What is here is what nothing else owns.**  A pattern file does not record the
regions a user excluded, the plan they selected, or their panel layout.  A history
node records the regions, range and mode it was made under, and going back to it
makes them the next run's.  What the next run uses is always read here.
"""

from __future__ import annotations

import math
from typing import Any

from pydantic import Field, field_validator

from .common import Base, Mode
from .indexing import IndexingControls
from .plan import PlanSpec

#: Any change a consumer could observe bumps the last component by one, and
#: its note in ``docs/contracts/project-format.md`` says what changed — no
#: classification, no digest (WP-1117).
#: ``open`` refuses a newer major than it knows rather than letting pydantic's
#: ``extra="forbid"`` report an unknown field, which is true but unhelpful.
PROJECT_FORMAT_VERSION = "1.8"


def check_interval(kind: str, lo: float, hi: float) -> None:
    """Refuse an inverted or empty 2θ interval, in one sentence (WP-1033).

    The one place the words exist, because three surfaces refuse with them: the
    GUI's ``POST /api/project``, the ``.rxt`` document's ``limits``/``excluded``
    lines (with a line number attached, never restated), and the field
    validators below — which, because :class:`Base` sets
    ``validate_assignment``, also catch a plain ``doc.two_theta_limits = …`` and
    a hand-edited ``project.json``.

    ``lo == hi`` is refused rather than treated as a point mask: the fit-range
    intersection is inclusive at both ends, so an empty interval and a
    single-channel one are indistinguishable in the arithmetic and a user typing
    one meant neither.
    """
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise ValueError(f"{kind} takes two finite numbers, got ({lo}, {hi})")
    if lo >= hi:
        state = "empty" if lo == hi else "inverted"
        raise ValueError(f"{kind} must run low to high: ({lo}, {hi}) is {state}")


class DataRef(Base):
    """The pattern a project is fitted against, held as a reference you can check.

    The bytes are copied into the project verbatim and *this* is what makes them
    trustworthy again on re-open.  Three quantities, deliberately not one:

    * ``sha256`` — of the file as copied.  Catches an edit in place.
    * ``fingerprint`` — of the parsed float64 2θ/intensity arrays, the same
      digest ``history/store.fingerprint`` computes and ``TreeHeader`` pins.
      Catches a *reader* change: same bytes, different numbers.
    * ``reader`` + ``options`` — which registered format claimed the file
      (``io.readers.PATTERN_FORMATS``) and the keywords it was read with.  A
      pdCIF carrying both a ``_meas`` and a ``_calc`` block is a different
      pattern depending on ``block``, so the reader *call* is part of the
      reference and not just the path.

    The pair (sha256, fingerprint) is more informative than either alone: bytes
    equal with a different fingerprint means this package now parses the file
    differently, which is a thing to be told loudly rather than a corrupted
    project.

    Attributes
    ----------
    filename
        The name of the pattern file the project keeps a copy of.
    sha256
        A checksum of that file, which shows an edit to it.
    fingerprint
        A checksum of the numbers read from it. Where it changes and ``sha256`` does
        not, rietx now reads the file differently.
    reader
        The name of the file format it was read as.
    options
        The options it was read with, such as the scan or the block, as text. Empty
        where none were used.
    n_points
        How many points the pattern has.
    two_theta_range
        The first and last 2θ of the pattern, in degrees.
    has_sigma
        ``True`` where σ comes from the file, as a column or worked out from its
        counting time. ``False`` where the fit estimates σ from the counts.
    """

    filename: str  # relative to the project directory
    sha256: str
    fingerprint: str
    reader: str
    options: dict[str, str] = Field(default_factory=dict)
    n_points: int
    two_theta_range: tuple[float, float]
    #: whether σ was *measured* — a file esd column, or a σ the reader derived
    #: from the format's own convention (a counting time, an attenuator) —
    #: rather than the Poisson fallback.  σ measured, not σ present in the
    #: file (WP-1003 documents the wider reading): reader-derived σ counts.
    #: Recorded because it is a correctness property of the fit that is
    #: invisible once the data are read (CLAUDE.md, Weights), it is what every
    #: renderer's ``weighted`` flag quotes, and a GUI should be able to say
    #: which it is.
    has_sigma: bool


class ProjectDoc(Base):
    """The settings half of a project, stored as ``project.json`` (see the module docstring).

    Attributes
    ----------
    format_version
        The version of the ``project.json`` layout.
    package_version
        The rietx version that made the project. Empty where the file does not say.
    created_utc, updated_utc
        When the project was made and when its settings were last saved, in UTC.
        Empty where the file does not say.
    patterns
        The pattern the project is fitted to. It is a list with one entry, and a
        project with more does not open.
    plan
        The plan the project keeps. A fit runs it only where you name it, as in
        ``project.fit(plan=project.doc.plan)``. ``None`` where it keeps none.
    mode
        The mode of the next fit: ``rietveld``, ``lebail`` or ``pawley``.
    two_theta_limits
        The 2θ range of the next fit, in degrees. ``None`` means the whole pattern.
    excluded_regions
        The 2θ ranges the next fit leaves out, in degrees. Empty means none.
    indexing
        The settings of the next indexing run.
    history_file
        The name of the project's history file. It holds the model and every step
        taken.
    ui
        What the GUI remembers about its own layout. Nothing in it changes a fit.
    """

    format_version: str = PROJECT_FORMAT_VERSION
    package_version: str = ""
    created_utc: str = ""
    updated_utc: str = ""

    #: length 1 in v1.0.  The list is the joint seam (``joint.py``
    #: stacks N patterns into one joint residual); a project holding more than
    #: one pattern is a later milestone's work, and ``Project.open`` refuses it
    #: rather than opening the first and looking like it worked.
    patterns: list[DataRef] = Field(default_factory=list)

    # -- the next run's settings ---------------------------------------
    # These are what ``fit``/``run_stage`` will be *called* with.  A history
    # node also records mode, limits, excluded regions and plan, and that is not
    # the same fact: the node says what a past run used, this document says what
    # the next one will.  Going back to a node copies its own here (WP-1990),
    # so the two agree there until one is changed.  Before any run there is no node to ask, which is why a selected mode
    # has to live somewhere — and why ``Project.run_stage`` passes it explicitly
    # rather than letting the refinement's carried default answer.

    #: the plan currently selected.  The tree header records the one the tree
    #: was *created* with, and each step the one stored when it was made.
    plan: PlanSpec | None = None
    mode: Mode = "rietveld"
    two_theta_limits: tuple[float, float] | None = None

    #: 2θ regions masked out of the residual.  These are on ``PatternData``, not
    #: in the pattern file, so this document holds the ones the next run leaves
    #: out.  ``RefinementState`` records them for each step since WP-1990.  An
    #: older step holds ``None``, and this document stays the only record there.
    excluded_regions: list[tuple[float, float]] = Field(default_factory=list)

    #: the next indexing run's controls (WP-1045) — the same
    #: :class:`~rietx.schemas.indexing.SearchSpecSpec` the agent request
    #: carries, plus engines/validation options, so the GUI form and an agent
    #: call are two views of one spec.  A project setting like ``mode``: what
    #: the next ``/api/index`` run will be *called* with, persisted on the
    #: verb.  ``two_theta_limits`` above already governs indexing too, which
    #: is why the controls carry no copy of it.
    indexing: IndexingControls = Field(default_factory=IndexingControls)

    history_file: str = "history.jsonl"

    @field_validator("two_theta_limits")
    @classmethod
    def _check_limits(cls, value):
        if value is not None:
            check_interval("two_theta_limits", *value)
        return value

    @field_validator("excluded_regions")
    @classmethod
    def _check_regions(cls, value):
        for lo, hi in value:
            check_interval("an excluded region", lo, hi)
        return value

    #: Untyped on purpose: the GUI owns these keys (disclosure level, panel
    #: layout, plot ranges) and the container only persists them.  A schema here
    #: would make every frontend change a backend change.
    ui: dict[str, Any] = Field(default_factory=dict)
