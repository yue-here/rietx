"""The GUI's sequential-series surface — the setup, and the answer (WP-1016).

A series is N *separate* refinements chained by a warm start
(:mod:`rietx.sequential`), not one joint residual, and this module is where
that shape meets a session that owns exactly one project.  Three decisions carry
it, and each is a refusal to grow something.

**A series lives beside the project's own pattern, not in ``project.json``.**
``ProjectDoc.patterns`` stays length 1 and ``Project.open`` still refuses more,
so the series' patterns are staged uploads (WP-1014) in the session, and the
series is saved in the project's ``series/`` folder, a document of its own
(:mod:`rietx.gui.series_store`, WP-2376).  What ``project.json`` supplies is the
protocol — mode, plan, 2θ limits and excluded regions all come from it, so one
protocol is applied to N specimens and the series cannot disagree with the
single-pattern fit beside it about what is being fitted.

**The models come from the working state, and the settings from here.**  The
starting structure and instrument are the project's head — a series warm-starts
from whatever the user has already got right — while ``carry``/``refit``/
``direction``/``x_label`` are properties of the chain and have nowhere else to
live.  ``carry`` is a *control*, not a tuning knob (WP-0505 measured that
carrying everything costs 838 iterations against 904 for a narrower glob, with
identical Rwp), and :data:`CARRY_HELP` is that sentence where the editor can
show it.  The models do not hold the user's ties and variables, so
:func:`constraints_of` declares those again on every pattern (WP-2430).

**The disagreement between the two chains is read off the series' record.**
``SeriesResult.direction_gaps`` holds every path's gap at every pattern in
combined esds, with no threshold (WP-2003, C5), so :func:`trajectories` serves
each path's largest as ``n_sigma`` and recomputes nothing.  No path is called
path-dependent: the 3σ verdict that once set ``path_dependent`` is gone.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np

from .._filename import why_not
from ..schemas.pattern import PatternData
from ..schemas.sequential import SeriesResult, _pattern_name, _rejected
from ..sequential import (
    DIRECTIONS,
    RUNGS,
    unique_labels,
)
from ..viz.packed import Packed, curve_arrays
from .imports import UploadStore, preview_pattern

#: What the carry-glob editor says about itself.  A control for parameters that
#: provably must not chain — never a knob to tune — and the measurement is why
#: (WP-0505, quoted in ``_carry_into``'s docstring).
CARRY_HELP = (
    "dot-path globs naming which parameters cross the pattern boundary; "
    "everything else restarts from the model this series began at. Default "
    "['*'] — carry everything. Measured on the round-robin sample-1 series: "
    "carrying everything costs 838 iterations against 904 for a carry that "
    "excludes the phase scales, with identical Rwp and identical weight "
    "fractions, so this is a control for a parameter that provably must not "
    "chain, not a knob to tune."
)

#: What a later pattern runs, as ``series.json`` and the page's menu say it,
#: and the call's ``staged=`` for each.  The stored words are older than the
#: argument (WP-2341), and a saved series keeps them.
STAGED_OF: dict[str, bool | None] = {"single": None, "stages": True}
REFIT_MODES = tuple(STAGED_OF)

#: The setting defaults, in one place so the GET before any PUT and the run agree.
#: They are WP-0505's measured results and are deliberately not re-litigated in
#: the UI: ``refit="single"`` (904 iterations against 1623 staged, same answer)
#: and carry everything.
DEFAULTS: dict[str, Any] = {
    "carry": ["*"],
    "refit": "single",
    "direction": "forward",
    "x_label": "index",
    # what each pattern holds rather than refines (WP-2243 task 10), passed as
    # ``Declaration(held=...)``.  Nothing, the series call's own default: the
    # maintainer kept it on 2026-11-16 ("keep today's default",
    # docs/milestones/series.md § Ruled after the open), after round 12's
    # call 28 had proposed holding the zero shift and the profile
    "held": [],
}

#: The groups the Patterns step ticks under "Refined in each pattern", in the
#: order it lists them (round 12, call 27: a series frees or holds a whole
#: cell or background, never one value of it).  ``{i}`` is a phase's place,
#: and each glob is what an unticked group puts in ``Declaration.held``.
#: A path a plan frees that no group here names has a row of its own
#: (:func:`refined_groups`), so the list leaves nothing out.
REFINED_GROUPS: tuple[tuple[str, str], ...] = (
    ("phases.{i}.scale", "{phase} scale"),
    ("phases.{i}.cell.*", "{phase} cell"),
    ("phases.{i}.atoms.*", "{phase} atoms"),
    ("phases.{i}.rigid_bodies.*", "{phase} rigid bodies"),
    ("phases.{i}.distortion_modes.*", "{phase} distortion modes"),
    ("phases.{i}.*_size", "{phase} size"),
    ("phases.{i}.*_strain", "{phase} strain"),
    ("phases.{i}.microstrain.*", "{phase} anisotropic strain"),
    ("phases.{i}.texture.*", "{phase} texture"),
    ("instrument.background.*", "Background"),
    ("instrument.zero_shift", "Zero shift"),
    ("instrument.profile.*", "Profile"),
    ("instrument.geometry.axial_*", "Axial divergence"),
    ("instrument.geometry.surface_roughness.*", "Surface roughness"),
    ("vars.*", "User variables"),
)


class SeriesRefused(ValueError):
    """A setting or a member was refused, carrying the field at fault.

    The field matters as much as the sentence: a form highlights what to retype,
    and a refusal of ``refit`` that reports ``patterns`` sends the user to the
    wrong control — the same reason ``GuiSession._edit`` extracts the offending
    dot-path from a ``ParameterTable`` refusal (WP-1035).
    """

    def __init__(self, message: str, where: str) -> None:
        super().__init__(message)
        self.where = where


@dataclass
class SeriesMember:
    """One staged pattern in series order, with what reading it revealed."""

    token: str
    path: Path
    filename: str
    label: str
    #: the series coordinate — temperature, time, pressure.  ``None`` means the
    #: pattern index is the axis, which is what ``x_label`` then says.
    x: float | None
    reader: str
    #: the **effective** reader keywords this member was read with, as strings —
    #: ``DataRef.options`` one layer up, and the same vocabulary
    #: (:data:`~rietx.io.readers.READER_OPTIONS`), because a member of a series
    #: is a pattern file like any other and may need one to read as intended.
    options: dict[str, str]
    n_points: int
    two_theta_range: tuple[float, float]
    #: whether the *file* carried esds.  Kept per member because a series whose
    #: files disagree is a weighting inconsistency (CLAUDE.md, Weights) that is
    #: invisible once every pattern is read — see :func:`setup_payload`.
    has_sigma: bool
    #: the sha256 of the file's bytes, the upload's own: what a saved series
    #: names the file by (``DataRef.sha256``, WP-2376) and what "changed
    #: since this run" compares (:func:`walk_key`)
    sha256: str
    #: what the reader repaired or assumed, as :func:`preview_pattern` sends it.
    #: A saved series does not store it, so a restored member has none until
    #: the run, whose result carries each pattern's own.
    diagnostics: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"upload": self.token, "filename": self.filename,
                "label": self.label, "x": self.x, "reader": self.reader,
                "reader_options": dict(self.options), "n_points": self.n_points,
                "two_theta_range": list(self.two_theta_range),
                "has_sigma": self.has_sigma, "diagnostics": self.diagnostics}


@dataclass
class SeriesSetup:
    """The staged series and the chain's own settings — session-scoped."""

    members: list[SeriesMember] = field(default_factory=list)
    carry: list[str] = field(default_factory=lambda: list(DEFAULTS["carry"]))
    refit: str = DEFAULTS["refit"]
    direction: str = DEFAULTS["direction"]
    x_label: str = DEFAULTS["x_label"]
    #: the globs each pattern holds at the value the series starts from
    held: list[str] = field(default_factory=lambda: list(DEFAULTS["held"]))

    @property
    def labels(self) -> list[str]:
        return [m.label for m in self.members]

    @property
    def x(self) -> list[float] | None:
        """The series coordinate, or ``None`` when any member lacks one.

        All or nothing on purpose: ``SeriesResult.x`` falls back to the *index*
        per entry, so a half-filled coordinate would put three temperatures and
        two indices on one axis and label it with whichever the caller named.
        """
        xs = [m.x for m in self.members]
        if not xs or any(v is None for v in xs):
            return None
        return [float(v) for v in xs]

    @property
    def axis_label(self) -> str:
        """What the trajectory axis is actually called.

        ``x_label`` is a *setting* and the coordinate may be absent, and
        ``SequentialRefinement.fit`` only renames the axis in the other
        direction (a given ``x`` promotes a default ``"index"`` to ``"x"``). So a
        user who typed ``T`` and then cleared one temperature would get an axis
        of pattern indices labelled ``T`` — a trajectory whose x values mean
        something other than what the label says, which is the one thing a
        plotted axis may never do.
        """
        return self.x_label if self.x is not None else "index"


def walk_key(setup: SeriesSetup) -> tuple:
    """The list and the walk as one comparable value (WP-2376).

    "Changed since this run" is this value staged now against the one the
    run took.  A member is the same when it names the same bytes read the same
    way, under the same label and coordinate, so a saved series compares equal
    across a reopen, where every member has a new upload token.  The project
    protocol is not part of it: the series quotes ``project.json``'s.
    """
    return ([(m.label, m.x, m.sha256, sorted(m.options.items()))
             for m in setup.members],
            setup.x_label, list(setup.carry), setup.refit, setup.direction,
            list(setup.held))


# ----------------------------------------------------------------------
# the setup
# ----------------------------------------------------------------------
#: the suffixes a pattern's other logs take (``SequentialRefinement._history_spec``)
_LOG_SUFFIXES = frozenset({"backward", "verify", *RUNGS})


def members_from(entries: Any, uploads: UploadStore,
                 known: list[SeriesMember] | None = None) -> list[SeriesMember]:
    """Resolve ``[{upload, label?, x?}, …]`` against the session's staged files.

    Every member is *read* here, not at run time, which is WP-1014's two-phase
    property applied to N files: a file that does not parse is a message about
    that file, not a series that dies half way through a chain.  The description
    comes from :func:`preview_pattern` verbatim (reader, point count, range,
    ``has_sigma``), so the series list and the import wizard cannot disagree
    about what a file is.

    ``known`` is the list this one replaces, and a member already described in it
    is **not re-read**: a staged upload is immutable (its bytes are on disk under
    a token nothing rewrites), so the reader, the point count and ``has_sigma``
    cannot have changed.  It matters because the order *is* the series — every
    reorder, every typed coordinate is a whole-list PUT — and re-reading forty
    patterns per keystroke would make the editor unusable while proving nothing.
    """
    def _key(token: str, options: dict) -> tuple:
        return (token, tuple(sorted(options.items())))

    # keyed on the *effective* options, which is also what ``as_dict`` reports:
    # the panel sends back the list it was given, so a member it did not touch
    # keys identically and is not re-read.
    cached = {_key(m.token, m.options): m for m in (known or [])}
    if not isinstance(entries, list):
        raise SeriesRefused("'patterns' must be a list of "
                            "{upload: token, label?: str, x?: number}",
                            "patterns")
    out: list[SeriesMember] = []
    raw_labels: list[str] = []
    for i, entry in enumerate(entries):
        if isinstance(entry, str):
            entry = {"upload": entry}
        if not isinstance(entry, dict):
            raise SeriesRefused(f"patterns[{i}] must be an object with an "
                                "'upload' token", f"patterns.{i}")
        token = str(entry.get("upload") or "")
        if not token:
            raise SeriesRefused(f"patterns[{i}] has no 'upload' token",
                                f"patterns.{i}.upload")
        staged = uploads.get(token, "pattern")   # UploadRefused names the token
        # an empty string is a cleared control, not a request; anything else
        # goes through untouched so that a *typo* is refused in
        # ``reader_options_for``'s words rather than silently dropped here
        requested = {k: v for k, v in (entry.get("reader_options") or {}).items()
                     if v not in (None, "")}
        x = entry.get("x")
        if x is not None:
            try:
                x = float(x)
            except (TypeError, ValueError):
                raise SeriesRefused(f"patterns[{i}].x={x!r} is not a number",
                                    f"patterns.{i}.x") from None
        label = str(entry.get("label") or "").strip() or Path(staged.filename).stem
        raw_labels.append(label)
        seen = cached.get(_key(token, requested))
        if seen is None:
            preview = preview_pattern(staged, reader_options=requested)
            if preview["scan_required"]:
                # a member reads one scan, named by its ``scan`` option (the
                # page's scan list sends one member a scan, WP-2243 Q12), so
                # none named is refused rather than read as scan 0
                raise SeriesRefused(
                    f"patterns[{i}]: {staged.filename} holds "
                    f"{len(preview['scans'])} scans and none was named; a "
                    "series member reads one, chosen with its 'scan' reader "
                    "option", f"patterns.{i}.reader_options")
            seen = SeriesMember(
                token=token, path=staged.path, filename=staged.filename,
                label=label, x=x, reader=preview["format"]["name"],
                options=dict(preview["reader_options"]),
                n_points=int(preview["n_points"]),
                two_theta_range=tuple(preview["two_theta_range"]),
                has_sigma=bool(preview["has_sigma"]), sha256=staged.sha256,
                diagnostics=preview["diagnostics"])
        out.append(replace(seen, label=label, x=x))
    # the names the run will use, shown before it runs (``unique_labels``)
    folded: dict[str, int] = {}
    for i, (member, label) in enumerate(zip(out, unique_labels(raw_labels),
                                            strict=True)):
        if reason := why_not(label):
            # a label names the pattern's history log in the saved series
            # (``SequentialRefinement._history_spec``, WP-2376), and the
            # project must open on every system it is copied to
            raise SeriesRefused(f"patterns[{i}].label={label!r} cannot name the "
                                f"pattern's history file: {reason}.",
                                f"patterns.{i}.label")
        if label.rsplit(".", 1)[-1] in _LOG_SUFFIXES and "." in label:
            # ``<label>.cold.jsonl`` is also pattern ``<label>``'s cold rung
            raise SeriesRefused(f"patterns[{i}].label={label!r} ends in a reserved "
                                "suffix. The series names its own logs with "
                                f"{', '.join('.' + x for x in sorted(_LOG_SUFFIXES))}.",
                                f"patterns.{i}.label")
        # and a case-insensitive volume (the macOS and Windows default) holds
        # ``A.jsonl`` and ``a.jsonl`` as one file, two trees in one log
        j = folded.setdefault(label.casefold(), i)
        if j != i:
            raise SeriesRefused(f"patterns[{i}].label={label!r} differs from "
                                f"patterns[{j}]'s only in case. A label names the "
                                "pattern's history file. Some systems ignore case "
                                "in file names.", f"patterns.{i}.label")
        member.label = label
    return out


def check_settings(carry: Any, refit: Any, direction: Any,
                   held: Any = ()) -> None:
    """Refuse a setting the chain would refuse, in the same words.

    ``DIRECTIONS`` is :mod:`rietx.sequential`'s own tuple and :data:`STAGED_OF`
    maps every word the menu offers, so a menu offering a value the call
    rejects is not expressible.  The
    held globs go through :class:`~rietx.schemas.declaration.Declaration`'s
    own validator, so a scoped glob is refused here in the call's words.
    """
    from pydantic import ValidationError

    from ..schemas.declaration import Declaration

    if not isinstance(held, (list, tuple)) or not all(
            isinstance(g, str) and g for g in held):
        raise SeriesRefused("'held' is a list of dot-path globs; [] holds "
                            "nothing", "held")
    try:
        Declaration(held=list(held))
    except ValidationError as exc:
        # the validator's own sentence, without pydantic's wrapper
        # (``GuiSession._settings_refusal``'s reading)
        message = str(exc.errors()[0]["msg"])
        raise SeriesRefused(message.removeprefix("Value error, "), "held") from None
    if not isinstance(carry, list) or not carry or not all(
            isinstance(g, str) and g for g in carry):
        raise SeriesRefused("'carry' is a non-empty list of dot-path globs; "
                            "['*'] carries everything", "carry")
    if refit not in REFIT_MODES:
        raise SeriesRefused(f"refit must be one of {REFIT_MODES}", "refit")
    if direction not in DIRECTIONS:
        raise SeriesRefused(f"direction must be one of {DIRECTIONS}", "direction")


def read_members(setup: SeriesSetup, excluded_regions: list[tuple[float, float]],
                 read: Callable[[SeriesMember], PatternData] | None = None,
                 ) -> list[PatternData]:
    """Read the staged files as the chain will fit them.

    The project's excluded regions are applied to **every** member: a series is
    one protocol over N specimens, and a region excluded because the sample
    holder scatters there is excluded in all of them.  The 2θ limits are the
    other half and travel as ``fit``'s own argument, since that is where the
    library takes them.  A member's own exclusions (a pdCIF's zero-weight
    points) stay: the project's regions are added to them, never put in place
    of them.  ``read`` hands over a member's pattern already read; the regions
    go on a copy, so what it keeps stays the file's.
    """
    from ..io.readers import read_pattern

    out = []
    for member in setup.members:
        data = (read(member).model_copy() if read
                else read_pattern(member.path, **member.options))
        data.excluded_regions = list(data.excluded_regions) + [
            tuple(r) for r in excluded_regions
            if tuple(r) not in data.excluded_regions]
        out.append(data)
    return out


def constraints_of(ref, data: PatternData | None = None) -> Callable | None:
    """What ``ref`` was told and its models do not hold, as a series'
    ``constrain`` hook (WP-2430).

    A tie lives on ``Refinement._ties`` and a named variable on
    ``Refinement._variables``, so a series built from ``ref.structure`` and
    ``ref.instrument`` refines a tied scale freely and says nothing.  The hook
    declares both again on each fit's own ``Refinement`` (WP-1441), variables
    first since a tie may name one.  A fixed value needs no hook: it is
    ``Parameter.vary`` on the models (WP-2341), or on the variable.

    Two more facts come along where they apply: the site counts of a split pair
    the last fit left on its special position (WP-2418), which
    ``refine._kept_split`` uses only while a site still stands there, and the
    wavelengths first declared, which ``WAVELENGTH_CALIBRATION`` measures from.
    ``None`` where ``ref`` holds none of the four, so an unconstrained series
    makes the call it always did.

    The registers are copied here and per fit, so the caller may edit ``ref``
    while the series runs.  They are written straight onto the fit's own
    ``Refinement`` and not through ``tie`` and ``add_variable``: a coordinate
    ``ref`` stores already holds what a tie onto its displacement adds, and
    ``_apply_ties`` rebases the anchor on that, as a checkout does.

    ``data`` is the pattern ``ref`` was fitted to, which the site counts of a
    reopened project are looked up with.
    """
    from ..refine import _declared_wavelengths

    ref._settle_split(data)
    ties = {p: t.model_copy(deep=True) for p, t in ref._ties.items()}
    variables = {n: v.model_copy(deep=True) for n, v in ref._variables.items()}
    kept = _kept_counts(ref)
    counts = dict(ref._answer_split) if kept else {}
    began = _where_kept_counts_began(ref) if kept else {}
    declared = list(ref._declared_wavelengths)
    if declared == _declared_wavelengths(ref.instrument):
        declared = []
    if not (ties or variables or counts or declared):
        return None

    def constrain(index: int, member) -> None:
        member._variables = {n: v.model_copy(deep=True) for n, v in variables.items()}
        member._ties = {p: t.model_copy(deep=True) for p, t in ties.items()}
        if counts:
            if member._answer_split is None:    # a warm start brings its own
                member._answer_split = dict(counts)
            now = _kept_counts(member)
            member._sites_began = {**{p: at for p, at in began.items() if p in now},
                                   **member._sites_began}
        if len(declared) == len(member._declared_wavelengths):
            member._declared_wavelengths = list(declared)
        # a follower starts where its source stands on this pattern
        table = member._working_table()
        table.refresh_ties()
        member._write_back(table)

    return constrain


def _kept_counts(ref) -> set[str]:
    """The atoms ``ref`` counts more often than their coordinates say, since
    the last fit refined them as a split pair (``refine._kept_split``)."""
    from .. import _atom_paths
    from ..crystallography.structure_factor import phase_orbit_split
    from ..refine import _kept_split

    answer = ref._answer_split
    if not isinstance(answer, dict):
        return set()
    return {_atom_paths.base(ip, phase.atoms, j)
            for ip, (phase, split) in enumerate(zip(
                ref.structure.phases, _kept_split(ref.structure, answer), strict=True))
            for j, (was, now) in enumerate(zip(split, phase_orbit_split(phase),
                                               strict=True))
            if len(was[0]) > len(now[0])}


def _where_kept_counts_began(ref) -> dict[str, tuple[float, float, float]]:
    """The last place each of those atoms stood at that count, off ``ref``'s
    own history: a pattern's log starts there, so its steps are drawn at the
    count they were fitted at (``Refinement._where_counts_began``).  An atom a
    rigid body places is left out, since the body's pose says where it is."""
    from .. import _atom_paths
    from ..sequential import _counts_began

    if ref.history is None:
        return {}
    placed = {_atom_paths.base(ip, phase.atoms, j)
              for ip, phase in enumerate(ref.structure.phases)
              for j, atom in enumerate(phase.atoms)
              if any(atom.label in body.atoms for body in phase.rigid_bodies)}
    out: dict[str, tuple[float, float, float]] = {}
    for node in reversed(ref.history.lineage(ref._head_id)):
        for path, at in _counts_began(ref, node.state.structure).items():
            if path not in placed:
                out.setdefault(path, at)
    return out


def refined_groups(rows: list, phase_names: list[str], frees: set[str],
                   held: list[str]) -> list[dict]:
    """The Patterns step's "Refined in each pattern" list (WP-2243 task 10).

    One row per :data:`REFINED_GROUPS` entry, phases expanded, that the run
    moves, then a row for each freed parameter no group names.  ``frees`` are
    the paths the plan's stages free, as ``GuiSession.plan_resolve`` finds them
    with the table's own verb, so a fixed, locked, tied or mode-fixed parameter
    (a Le Bail phase's scale) is no member, and a group with nothing in it has
    no row, since its tick could change nothing.

    ``members`` are the freed parameters by the last words of their paths
    (``a``, ``c``, ``u``), and ``held`` says every one is matched by a glob of
    the setup's held list, which is what an unticked row means and what the
    run will hold, whether the glob is the group's own or a wider one a client
    sent.  ``follows`` are the group's values tied by the user to something the
    run frees: they move with it, so they are listed, and a group of nothing
    else has nothing to tick.
    """
    from fnmatch import fnmatchcase

    from ..help import help_for

    by_path = {row.path: row for row in rows}
    named = [(glob.format(i=i), label.format(phase=name))
             for i, name in enumerate(phase_names)
             for glob, label in REFINED_GROUPS if "{i}" in glob]
    named += [(glob, label) for glob, label in REFINED_GROUPS if "{i}" not in glob]

    def moves(path: str) -> bool:
        row = by_path.get(path)
        if row is None or row.tie is None:
            return path in frees
        return any(moves(source) for source in row.tie.sources)

    moving = [row.path for row in rows if row.path in frees
              or (row.tie is not None and row.tie.user and moves(row.path))]

    def alone(path: str) -> tuple[str, str]:
        """The row of a freed path no group names, by its help title."""
        entry = help_for(path)
        title = path if entry is None else entry.title
        i = path.split(".")[1] if path.startswith("phases.") else None
        return path, title if i is None else f"{phase_names[int(i)]} {title.lower()}"

    group_of = {path: next((g for g in named if fnmatchcase(path, g[0])), None)
                or alone(path) for path in moving}
    # two background peaks have one help title between them, so a title that
    # repeats says which parameter each row is by its path
    labels = Counter(label for _, label in set(group_of.values()))
    group_of = {path: (glob, f"{label} ({path})" if glob == path and labels[label] > 1
                       else label)
                for path, (glob, label) in group_of.items()}
    # each phase's groups together, then the instrument's (the prototype's order)
    order = {g: k for k, g in enumerate(named)}
    groups = sorted(dict.fromkeys(group_of.values()), key=lambda g: order.get(g, len(order)))

    def leaf(path: str) -> str:
        """``a`` of a cell, ``Cu biso`` of the atoms: what the group adds."""
        stem = group_of[path][0].partition("*")[0]
        rest = path[len(stem):] if stem.endswith(".") else path.rsplit(".", 1)[-1]
        return rest.replace(".", " ")

    def called(path: str) -> str:
        """A tie's source as a reader knows it: ``CuCr2O4 scale``."""
        if path.startswith("vars."):
            return path.removeprefix("vars.")
        if path not in group_of:
            return path
        glob, label = group_of[path]
        return f"{label} {leaf(path)}" if "*" in glob else label

    def rule(tie) -> str:
        """The right-hand side of a user's tie, ``0.1 × CuCr2O4 scale``."""
        if tie.expression is not None:
            return tie.expression
        terms = [called(p) if c == 1 else f"{c:g} × {called(p)}" for p, c in tie.terms]
        return " + ".join(terms + ([f"{tie.const:g}"] if tie.const else []))

    out = []
    for group in groups:
        paths = [path for path in moving if group_of[path] == group]
        free = [path for path in paths if path in frees]
        out.append({
            "glob": group[0], "label": group[1], "members": [leaf(p) for p in free],
            "held": bool(free) and all(any(fnmatchcase(p, h) for h in held) for p in free),
            "follows": [{"member": leaf(p), "rule": rule(by_path[p].tie),
                         "sources": [called(q) for q in by_path[p].tie.sources]}
                        for p in paths if p not in frees]})
    return out


def setup_payload(setup: SeriesSetup, *, running: bool, has_result: bool,
                  mode: str, plan_preset: str | None, n_stages: int) -> dict:
    """The staged list, the settings, and the protocol the run will inherit.

    ``sigma_mixed`` is the one judgement here rather than a description: a series
    whose files disagree about carrying esds is fitted under two weighting
    policies, which is a correctness property invisible once the files are read
    (CLAUDE.md, Weights) and worth surfacing *before* the chain runs rather than
    as a footnote on its trajectories.
    """
    members = [m.as_dict() for m in setup.members]
    sigma = {m.has_sigma for m in setup.members}
    return {
        "patterns": members,
        "n_patterns": len(members),
        "settings": {"carry": list(setup.carry), "refit": setup.refit,
                     "direction": setup.direction, "x_label": setup.x_label,
                     "held": list(setup.held)},
        "choices": {"refit": list(REFIT_MODES), "direction": list(DIRECTIONS)},
        "carry_help": CARRY_HELP,
        "defaults": dict(DEFAULTS),
        # the protocol is the project's, quoted so a panel never re-derives it
        "protocol": {"mode": mode, "plan": plan_preset, "n_stages": n_stages},
        "has_x": setup.x is not None,
        "sigma_mixed": len(sigma) > 1,
        "has_result": has_result,
        "running": running,
    }


# ----------------------------------------------------------------------
# the trace's vocabulary (WP-1317)
# ----------------------------------------------------------------------
#: Every mark the series trace draws, and what it reads, written **once**.
#:
#: The rule this table keeps is issue #141's: the flag list and the event
#: markers are one vocabulary, read from the :class:`SeriesResult`, never a
#: second set invented view-side.  So each row names the field it is read from,
#: and :func:`trace` is the only code that reads it; the route serves the table
#: beside the trace, the panel draws what it is told, and the GUI guide's table
#: is held to these rows both ways by ``tests/test_gui_series_trace.py``.
#:
#: Three sources, in order of how much the library has already judged:
#:
#: - a **series verdict on a pattern**: a ``SeriesResult.diagnostics`` row whose
#:   ``where`` names one pattern, as the per-pattern fences all do
#:   (``schemas.sequential._pattern_name``, a name the series refuses to
#:   give two patterns).  The codes are an open
#:   vocabulary (root ``CLAUDE.md``, Guards), so a code this table has no row for
#:   is still drawn, with :data:`OTHER_MARK` and its own name.  A series-level
#:   row with no pattern in ``where`` (``SEQUENTIAL_PERSISTENT_FINDING``,
#:   ``…_CANCELLED``) stays the panel's banner and
#:   Fences strip: it says something about the chain, not about a point of it.
#: - the **pattern's own findings**: each ``SeriesEntry.diagnostics`` code,
#:   counted per pattern.  A count and not a glyph per code, because a fit's own
#:   codes include the ones that fire on every pattern, and those raise every
#:   bar alike while a cluster still stands out above them.
#: - the **largest step** of the parameter on show: its first row in
#:   ``SeriesResult.steps``, which is sorted largest first.  A rank, not a
#:   threshold — the field calls no step a jump (WP-2003), so neither does the
#:   trace; it says where that parameter moved most.
TRACE_VOCABULARY: tuple[dict[str, str], ...] = (
    {"key": "SERIES_PATTERN_FAILED", "mark": "bar", "label": "failed",
     "source": "SeriesResult.diagnostics",
     "means": "every rung of the ladder raised, so this pattern has no fit and "
              "no point on any trajectory"},
    {"key": "SEQUENTIAL_UNRECOVERED", "mark": "cross", "label": "unrecovered",
     "source": "SeriesResult.diagnostics",
     "means": "the fit diverged on every rung: its values are not a "
              "measurement, and it seeded no successor"},
    {"key": "SEQUENTIAL_RESEED", "mark": "ring", "label": "reseeded",
     "source": "SeriesResult.diagnostics",
     "means": "a good fit reached from the initial model, not from its "
              "neighbour, so it is no evidence the trajectory is continuous here"},
    {"key": "findings", "mark": "count", "label": "findings",
     "source": "SeriesEntry.diagnostics",
     "means": "how many codes this pattern's own fit raised; a cluster of tall "
              "bars is where the fits changed character"},
    {"key": "largest_step", "mark": "band", "label": "largest step",
     "source": "SeriesResult.steps",
     "means": "the pair of patterns between which the parameter on show moved "
              "most, in its esds; a rank, never a verdict"},
)

#: The mark a series verdict gets when :data:`TRACE_VOCABULARY` has no row for
#: its code: drawn and named by its code rather than dropped.
OTHER_MARK = "tick"


def trace(series: SeriesResult,
          coordinates: list[float | None] | None = None) -> dict:
    """The series on its own axis: one point per pattern, with its marks.

    Every pattern the chain reached is a point, a failed one included, in
    index order — the order the chain is numbered in, which is the scrubber's
    axis.  ``x`` is the pattern's series coordinate, the entry's own
    (``SeriesEntry.x``, or ``SeriesFailure.x`` for one that failed).  A failure
    stored before it had that field takes the one ``coordinates`` (the staged
    members' ``x``) gives at its index, or ``None``.  ``marks`` are the codes of the series verdicts naming the
    pattern, and ``findings`` its own fit's codes with their worst level,
    both as :data:`TRACE_VOCABULARY` says.

    The largest steps are served per path, so the panel marks the parameter
    on show without a round trip when the reader picks another.  A path with
    no esd on any step has none, as ``steps`` ranks only measured ones first.
    """
    points: dict[int, dict] = {}
    names: dict[str, int] = {}
    for entry in series.entries:
        stats = entry.statistics
        levels: dict[str, str] = {}
        for d in entry.diagnostics:
            if _LEVEL_RANK[d.level] > _LEVEL_RANK.get(levels.get(d.code, ""), -1):
                levels[d.code] = d.level
        points[entry.index] = {
            "index": entry.index, "label": entry.label, "x": entry.x,
            "status": entry.status,
            "rwp": stats.rwp if stats is not None else None,
            "marks": [],
            "findings": [{"code": c, "level": v} for c, v in sorted(levels.items())]}
        names[_pattern_name(entry.index, entry.label)] = entry.index
    for failure in series.failures:
        at = failure.x
        if at is None and coordinates is not None and failure.index < len(coordinates):
            at = coordinates[failure.index]
        points.setdefault(failure.index, {
            "index": failure.index, "label": failure.label, "x": at,
            "status": "failed", "rwp": None, "marks": [], "findings": []})
        names.setdefault(_pattern_name(failure.index, failure.label), failure.index)
    for d in series.diagnostics:
        if d.where and d.where[0] in names:
            point = points[names[d.where[0]]]
            # ``direction="both"`` adds the backward chain's failures here too,
            # naming a pattern whose reported (forward) fit stands: that one
            # has a point on every trajectory, so "failed" would be false of it
            if d.code == "SERIES_PATTERN_FAILED" and point["status"] != "failed":
                continue
            if d.code not in point["marks"]:
                point["marks"].append(d.code)
    largest: dict[str, dict] = {}
    for s in series.steps or []:
        if s.size_esd is not None and s.path not in largest:
            largest[s.path] = {"indices": list(s.indices),
                               "size_esd": s.size_esd,
                               "cold_ratio": s.cold_ratio}
    return {
        "x_label": series.x_label,
        "points": [points[i] for i in sorted(points)],
        "largest_steps": largest,
        "vocabulary": [dict(row) for row in TRACE_VOCABULARY],
        "other_mark": OTHER_MARK,
    }


#: a diagnostic level's rank, for keeping a code's worst level per pattern
_LEVEL_RANK = {"info": 0, "warning": 1, "error": 2}


# ----------------------------------------------------------------------
# the answer
# ----------------------------------------------------------------------
def shown_paths(series: SeriesResult) -> list[str]:
    """Every path the Results step plots, as :meth:`SeriesResult.to_table` takes
    them: the refined ones, then each phase's weight fraction, then its R_Bragg.

    One list, so the saved table holds what the step shows.  A derived curve
    with no point on any pattern is left out, since ``to_table`` refuses it.
    """
    # R_Bragg is gathered apart from the fractions: QPA needs Z and a molar
    # mass, a structure R does not, so a phase can carry one without the other
    derived = [f"qpa.{name}" for name in series._qpa_phases()]
    derived += [f"r_bragg.{name}" for name in series.agreement_phases()]
    return series.paths() + [p for p in derived if len(series.resolve_trajectory(p))]


def trajectories(series: SeriesResult,
                 backward: SeriesResult | None = None,
                 relative: frozenset[str] = frozenset(),
                 angles: frozenset[str] = frozenset()) -> list[dict]:
    """Every parameter's path across the series, plus the QPA fractions.

    One entry per dot-path in first-seen order, then one ``qpa.<phase>`` per
    phase a Rietveld fit weighed.  ``n_sigma`` is the path's largest
    forward-backward gap in combined esds, read off
    ``SeriesResult.direction_gaps`` (WP-2003, C5), ``None`` where no row of
    the path has a size or the comparison did not run.  ``gap_at`` names the
    pattern that gap sits at and the rung each chain kept there, so a panel
    can say when the two chains kept different attempts and the gap measures
    the ladder as well as the order.  It is ``None`` exactly where
    ``n_sigma`` is.  ``backward`` is the second walk's value at each of the
    curve's patterns, ``None`` where that walk has none, and
    ``backward_only`` its points on the patterns the first walk has no value
    for.  Both are served for every curve: an agreement index has no esd, which
    leaves its gap without a size and says nothing against its values.  The
    steps between neighbouring patterns are not repeated
    here: they are ``SeriesResult.steps``, served whole in ``result``.

    ``relative`` paths keep their backward values and get no ``n_sigma``,
    because the record has no row for them (``sequential._relative_paths``).
    ``angles`` is kept for the caller's signature; the record already compares
    those paths modulo a turn (#604).
    """
    # the record lists gaps largest |gap_esd| first, so the first row of a
    # path with a size is its largest
    largest: dict[str, Any] = {}
    for g in series.direction_gaps or []:
        if g.gap_esd is not None:
            largest.setdefault(g.path, g)
    out = []
    for path in shown_paths(series):
        traj = series.resolve_trajectory(path)
        if not len(traj):
            continue
        row = {"path": path, "x": list(traj.x), "x_label": traj.x_label,
               "value": list(traj.value), "stderr": list(traj.stderr),
               "labels": list(traj.labels),
               "backward": None, "backward_only": [], "n_sigma": None,
               "gap_at": None}
        if backward is not None:
            other = (backward.resolve_trajectory(path) if series.is_derived_path(path)
                     else backward._points(path))
            # paired by the pattern, never by position: a walk skips a pattern
            # on which the value was held or the fit failed
            second = {backward.entries[p].index: v
                      for p, v in zip(other.positions, other.value, strict=True)}
            if second:
                first = [series.entries[p].index for p in traj.positions]
                row["backward"] = [second.pop(i, None) for i in first]
                row["backward_only"] = [{"index": i, "value": second[i]}
                                        for i in sorted(second)]
            top = largest.get(path)
            if path not in relative and top is not None:
                row["n_sigma"] = abs(top.gap_esd)
                row["gap_at"] = {"label": top.label, "index": top.index,
                                 "forward_rung": top.forward_rung,
                                 "backward_rung": top.backward_rung}
        out.append(row)
    return out


def result_payload(series: SeriesResult, backward: SeriesResult | None, *,
                   running: bool, curves: list[bool],
                   relative: frozenset[str] = frozenset(),
                   angles: frozenset[str] = frozenset(),
                   coordinates: list[float | None] | None = None) -> dict:
    """The series answer as a client needs it: entries, trajectories, fences,
    and the trace the panel scrubs along (:func:`trace`).

    ``curves`` says per entry whether this session still holds that pattern's
    full :class:`~rietx.schemas.results.RefinementResult` — a
    :class:`SeriesResult` stores summaries, not curves (its module docstring), so
    the per-pattern plot is served from the runner in memory and a panel must
    know which rows it may open.

    No path is hoisted as path-dependent: ``SeriesResult.direction_gaps``, in
    ``result``, ranks every gap with no threshold (WP-2003, C5), and each
    trajectory's ``n_sigma`` is its largest.

    ``rejected`` says per entry whether the library quarantined it, by the
    test the chain itself applies (:func:`~rietx.schemas.sequential._rejected`:
    the solver diverged, or the fit carries an ``error``-level code), so the
    panel marks what the library marked and re-derives nothing.  A rejected
    entry is the one ``SEQUENTIAL_UNRECOVERED`` names: it seeded no successor
    and joined no median.  A pattern stepped over because it fits no better
    than the background alone is not marked; its entry's ``carried`` is
    ``False``.

    ``relative`` is the runner's ``sequential._relative_paths``, and
    ``angles`` its ``sequential._angle_paths``, both passed on to
    :func:`trajectories`.  ``coordinates`` are the staged members' ``x``, which
    place a failed pattern on the trace (:func:`trace`).
    """
    return {
        "result": series.model_dump(mode="json"),
        "trajectories": trajectories(series, backward, relative, angles),
        "trace": trace(series, coordinates),
        "has_backward": backward is not None,
        "n_iterations": series.n_iterations,
        "curves": list(curves),
        "rejected": [_rejected(entry) for entry in series.entries],
        "running": running,
    }


# ----------------------------------------------------------------------
# the map: every member on one grid (WP-2243)
# ----------------------------------------------------------------------
#: About the most cells (rows times columns) the map route sends in one
#: answer, each a float64 in up to two arrays. At 34 patterns that is 44 000
#: columns, every channel of a lab or synchrotron scan at its own step; at 68
#: patterns, 22 000. Past it, neighbouring columns merge into one cell.
#: *(Chosen: WP-2243, 2026-11-24 — ten curves payloads' worth,
#: ``viz.packed.CURVES_CEILING``, so the largest answer is 24 MB over loopback
#: and the browser's binning per row stays a loop over 1.5 M floats.)*
MAP_CELLS = 1_500_000

#: How long one map answer spends recomputing a saved series' fits before it
#: answers with the rest counted as pending (WP-2376 task 3). A replay costs
#: about 0.1 s a pattern, so 200 patterns arrive in about 20 answers.
#: *(Chosen: WP-2376, 2026-12-17 — the counts draw within about a second of
#: opening, and each answer after shows the fill moving.)*
MAP_REPLAY_SECONDS = 1.0


def map_grid(grids: list[np.ndarray], n_rows: int,
             cells: int = MAP_CELLS) -> tuple[np.ndarray, np.ndarray]:
    """The 2θ of each map column, and the edges of the cells around them.

    Members that share their channels keep them: the grid is the first
    member's own, and each cell holds one channel of each member. Members that
    do not (two ranges, two steps) go onto a uniform grid over the span they
    cover together, at the finest member's median step. A grid that fine
    invents nothing, and a coarser one would merge channels a member resolves.
    Past ``cells`` (rows times columns) the grid merges ``k`` neighbouring
    columns into one cell.

    The edges are the midpoints between neighbouring columns, so a channel
    falls in the cell of the column nearest it.
    """
    first = np.asarray(grids[0], dtype=float)
    if all(len(g) == len(first) and np.array_equal(g, first) for g in grids[1:]):
        grid = first
    else:
        step = min(float(np.median(np.diff(g))) for g in grids if len(g) > 1)
        lo, hi = min(float(g[0]) for g in grids), max(float(g[-1]) for g in grids)
        grid = np.linspace(lo, hi, int(round((hi - lo) / step)) + 1)
    if len(grid) == 1:
        return grid, np.array([grid[0] - 0.5, grid[0] + 0.5])
    mid = (grid[:-1] + grid[1:]) / 2
    edges = np.concatenate([[2 * grid[0] - mid[0]], mid, [2 * grid[-1] - mid[-1]]])
    k = -(-n_rows * len(grid) // cells)
    if k > 1:
        n = len(grid)
        edges = edges[::k] if n % k == 0 else np.append(edges[::k], edges[-1])
        grid = (edges[:-1] + edges[1:]) / 2
    return grid, edges


def binned(tt: np.ndarray, values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """The mean of ``values`` in each cell between ``edges``, NaN where none falls."""
    n = len(edges) - 1
    at = np.searchsorted(edges, tt, side="right") - 1
    ok = (at >= 0) & (at < n)
    count = np.bincount(at[ok], minlength=n)
    total = np.bincount(at[ok], weights=np.asarray(values, dtype=float)[ok],
                        minlength=n)
    out = np.full(n, np.nan)
    np.divide(total, count, out=out, where=count > 0)
    return out


def map_payload(setup: SeriesSetup, data: list[PatternData],
                fits: dict[int, Any], *, running: bool,
                rwp: dict[int, float | None], pending: int = 0,
                failed: frozenset[int] = frozenset()) -> Packed:
    """Every staged member's counts, and each fitted one's difference, on one grid.

    The Map graph draws each pattern as a row (WP-2243 task 7), and before a
    run it draws the counts alone, which is the series' pre-visualisation. A
    row is a staged member, in series order. ``obs`` is the mean count of the
    member's channels in each cell (:func:`map_grid`), over every channel the
    file holds, since a map of the data is not a picture of a fit's protocol.
    ``diff`` is the mean of (obs − calc)/σ over the channels the member's fit
    kept, built by :func:`~rietx.viz.packed.curve_arrays`, so its σ is the one
    every residual in the package divides by (``RefinementResult.sig()``). A
    cell with no such channel is NaN, and so is every cell of a member without
    a fit. ``fitted`` says which rows have one, and ``diff`` is absent when
    none does.

    ``fits`` maps a member's position to its result. ``rwp`` maps it to the
    Rwp its entry records, for the hover readout. ``pending`` counts the
    fitted rows whose fit a saved series has not yet recomputed (WP-2376),
    so the page asks again while it is above zero.  ``failed`` holds the
    members on which every attempt raised, so the page never calls one
    unfitted "yet".
    """
    tts = [d.tt() for d in data]
    grid, edges = map_grid(tts, len(data))
    obs = np.stack([binned(tt, d.y(), edges) for tt, d in zip(tts, data)])
    arrays: dict[str, np.ndarray] = {"two_theta": grid, "obs": obs.ravel()}
    if fits:
        diff = np.full_like(obs, np.nan)
        for at, res in fits.items():
            tt = tts[at]
            c = curve_arrays(tt, data[at].y(), np.ones(len(tt), bool), res,
                             weighted=None, ceiling=len(tt))
            diff[at] = binned(tt[c.arrays["fitted"]], c.arrays["delta"], edges)
        arrays["diff"] = diff.ravel()
    return Packed({
        "n_rows": len(data), "n_cols": len(grid),
        "labels": setup.labels, "x": [m.x for m in setup.members],
        "axis": setup.axis_label,
        "fitted": [i in fits for i in range(len(data))],
        "failed": [i in failed for i in range(len(data))],
        "rwp": [rwp.get(i) for i in range(len(data))],
        "channels": [len(tt) for tt in tts],
        "running": running,
        "pending": pending,
    }, arrays)
