"""The refinement history DAG: immutable nodes, mutable named refs.

Hand-rolled parent pointers rather than a graph library — the dependency
budget is locked at numpy/scipy/pydantic/gemmi (docs/DESIGN.md), and the
operations needed here (lineage, children, leaves, best) are a few lines each
over a dict.
"""

from __future__ import annotations

import functools
import json
import math
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

from .. import _atom_paths, _symcode, _writer
from .._atom_paths import SEGMENT
from .._nearmiss import check_choice, did_you_mean
from ..crystallography.stored_images import OtherImage, phases_before, settle
from ..crystallography.twins import (
    carry_action_constraints,
    carry_state_constraints,
    labels_renamed,
    matched_labels,
    merge_site_twins,
    numbering_moves,
    renamed_labels,
)
from ..schemas.common import SCHEMA_VERSION, Diagnostic, Parameter, phase_modes
from ..schemas.history import (
    Annotation,
    HistoryNode,
    HistoryRecord,
    NodeAction,
    NodeMetrics,
    PlanSpec,
    RefinementState,
    TreeHeader,
)
from ..schemas.migrate import (
    LABEL_PATHS_SINCE,
    UNSTAMPED_SCHEMA,
    AtomNumbering,
    declared_range_repairs,
    newest_declared_since,
    respelled,
    restore_declared_ranges,
    schema_key,
)
from ..schemas.pattern import PatternData
from ..schemas.structure import (
    Phase,
    restraint_atoms,
    restraint_images,
    restraint_on,
    restraint_with_images,
    structure_as_it_ran,
)
from .store import (
    LogEnd,
    append_record,
    fingerprint,
    read_numbered_records,
    refuse_existing_log,
    set_aside,
    torn_file,
    write_records,
)

HEAD = "head"

#: The steps that put another model in place of the one before, so that nothing
#: a fit said of its values reaches past them.  A site an edit leaves alone keeps
#: the count its fit used (``refine._fitted_sites``, WP-2418).
NEW_MODEL_KINDS = ("edit_model", "merge")

#: The ``HistoryNode.notes`` key that says which steps one ``fit`` or
#: ``run_stage`` call made: the id of the call's first step (WP-2398).  Nothing
#: else in a step says it.
CALL_NOTE = "call"
#: The marks on a step whose structure or instrument was read from a file, each
#: holding the file's name.  The step's diagnostics are what the reader said.
#: An empty name ends an earlier file's list: the model came from no file.
STRUCTURE_FILE_NOTE = "structure_file"
INSTRUMENT_FILE_NOTE = "instrument_file"
#: The files one step read: for each of the two marks, a name and the reader's list.
FilesRead = dict[str, tuple[str, list[Diagnostic]]]
_FILES_READ: ContextVar[FilesRead] = ContextVar("_FILES_READ")


@contextmanager
def model_read_from(read: FilesRead) -> Iterator[None]:
    """The step committed inside takes its model from the files in ``read``.

    A file's name goes in the step's notes and what its reader said in the
    step's diagnostics.  Every step already has both fields, so nothing stored
    changes shape.  Said around the call and not to it, since the call is a
    caller's own verb (``Project.create``, ``Refinement.edit``) and the GUI
    alone reads the model's files.
    """
    token = _FILES_READ.set(read)
    try:
        yield
    finally:
        _FILES_READ.reset(token)


_PHASE_PATH = re.compile(rf"^phases\.(\d+)(?:\.atoms\.({SEGMENT}))?")


def _rows_now(rows: list[Diagnostic], then, now) -> list[Diagnostic]:
    """``rows`` with each path at its phase's present index and its atom's present label.

    A phase is followed by name and an atom by its label within the phase.  A
    renamed one stands where it stood.  A phase of another name that shares no
    atom label with the old one is another phase, such as an indexed cell
    adopted in its place.  A row whose phases or atoms have all been removed
    is dropped, and so is one about phases of one name once any of them goes.
    An assignment a suggestion spells out (``structure.phases[0].atoms[1]``) is
    renumbered with them, and the suggestion is left out once a phase or an atom
    it names is gone.
    """
    was, names = [p.name for p in then.phases], [p.name for p in now.phases]
    had = [[a.label for a in p.atoms] for p in then.phases]
    has = [[a.label for a in p.atoms] for p in now.phases]

    def phase_now(i: int) -> int | None:
        at = [k for k, name in enumerate(names) if name == was[i]]
        if at:
            # two files can name their phases alike: paired in order, and
            # where one of them is gone the names do not say which
            return at[was[:i].count(was[i])] if len(at) >= was.count(was[i]) else None
        renamed = (i < len(names) and names[i] not in was
                   and not set(had[i]).isdisjoint(has[i]))
        return i if renamed else None

    def atom_now(old: list[str], new: list[str], label: str) -> str | None:
        if label in new:
            return label
        now = new[old.index(label)] if len(new) == len(old) else label
        return None if now in old else now

    def path_now(path: str) -> str | None:
        m = _PHASE_PATH.match(path)
        if m is None:
            return path
        i = int(m[1])
        k = phase_now(i)
        if k is None:
            return None
        if m[2] is None:
            return f"phases.{k}{path[m.end():]}"
        label = atom_now(had[i], has[k], m[2])
        return None if label is None else _atom_paths.base(k, [label], 0) + path[m.end():]

    def advice_now(text: str | None) -> str | None:
        # a reader's row is about one phase, so its assignments are too
        m = re.search(r"\bstructure\.phases\[(\d+)\]", text or "")
        if m is None:
            return text
        i = int(m[1])
        k = phase_now(i) if i < len(was) else None
        if k is None:
            return None
        at: dict[str, int] = {}
        for j in re.findall(r"\batoms\[(\d+)\]", text):
            label = atom_now(had[i], has[k], had[i][int(j)]) if int(j) < len(had[i]) else None
            if label is None:
                return None
            at[j] = has[k].index(label)
        text = re.sub(r"\batoms\[(\d+)\]", lambda m: f"atoms[{at[m[1]]}]", text)
        return re.sub(r"\bstructure\.phases\[\d+\]", f"structure.phases[{k}]", text)

    out = []
    for d in rows:
        where = [w for w in map(path_now, d.where) if w is not None]
        if where or not d.where:
            out.append(d.model_copy(update={
                "where": where, "suggestion": advice_now(d.suggestion)}))
    return out


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


#: What ``carry_state_constraints`` puts between a message and its constraint note.
_CONSTRAINTS = " Constraints: "


def _tie_stored_cells(pending: Sequence[Any]) -> list[Diagnostic]:
    """Read each stored cell entry its space group ties as its source (WP-2150).

    ``ParameterTable`` has always built a tied entry (b and c from a on a cubic
    cell; β and γ from α on rhombohedral axes) from its source, and since
    WP-2150 it refuses a stored value further from that source than its
    tolerance (``symmetry.check_cell_ties``).  A node an older release
    committed before any fit wrote the tied value back can hold one, and an old
    file always opens.  Every fit of such a node built the entry from its
    source, so reading it that way changes no number the history ever
    produced.  Said once per phase and entry as ``HISTORY_CELL_TIE_CORRECTED``,
    naming how many nodes held it.  A group that does not resolve is left to
    the table's own refusal.
    """
    from ..crystallography.symmetry import (
        cell_constraints,
        cell_tie_deviation,
        cell_tie_tolerance,
        constrained_cell,
    )

    # a history repeats the same few groups in every node, so each is
    # resolved once (keyed by what the group is read from)
    groups: dict[tuple, Any] = {}
    found: dict[tuple[int, str], list[tuple[float, float, str, str]]] = {}
    for item in pending:
        if not isinstance(item, HistoryNode):
            continue
        for ip, phase in enumerate(item.state.structure.phases):
            declared = phase.parent_cell
            key = ((declared.space_group,) if declared is not None else
                   (phase.space_group, tuple(phase.symmetry_operations or ())))
            if key not in groups:
                resolved = constrained_cell(phase)
                groups[key] = (None if resolved is None else
                               (resolved[0], resolved[1].xhm(),
                                cell_constraints(resolved[1]).ties))
            if groups[key] is None:
                continue
            path, symbol, ties = groups[key]
            cell = declared.cell if declared is not None else phase.cell
            for name, source in ties.items():
                entry, origin = getattr(cell, name), getattr(cell, source)
                off = cell_tie_deviation(name, entry.value, origin.value)
                if not off > cell_tie_tolerance(name):
                    continue              # within tolerance, or not a number
                found.setdefault((ip, f"{path}.{name}"), []).append(
                    (entry.value, origin.value, symbol, source))
                entry.value = origin.value
    out: list[Diagnostic] = []
    for (ip, where), group in found.items():
        value, target, symbol, source = group[0]
        name = where.rsplit(".", 1)[1]
        unit = " Å" if name in ("a", "b", "c") else "°"
        stored = f" (stored in {len(group)} nodes)" if len(group) > 1 else ""
        out.append(Diagnostic(
            level="info", code="HISTORY_CELL_TIE_CORRECTED",
            where=[f"phases.{ip}.{where}"],
            message=(f"this history stores {name} = {value}{unit} and {source} = "
                     f"{target}{unit} under space group {symbol!r}, whose "
                     f"symmetry makes {name} equal to {source}. Every fit of it "
                     f"built {name} from {source}, so {name} was read as "
                     f"{target}{unit}{stored}."),
            value=float(len(group))))
    return out


def _merge_stored_twins(pending: Sequence[Any]) -> list[Diagnostic]:
    """Put each stored site whose own images coincide on its special position.

    Applied to every node's structure as a log is read (issue #1007), so a
    coordinate a script or an older release stored a few 1e-5 off a mirror
    counts the atoms it does everywhere else.  A site whose merge would halve a
    part-occupied split pair is left as stored and said as ``SITE_TWINS_KEPT``
    (Yue's ruling on #1014).  Nodes of one history repeat the same site but
    not its coordinate (a refined one differs in every node), so the finding
    is said once per phase and atom, naming how many nodes held it.

    A node's action names paths too (a stage's ``turn_on``, a ``set_value``'s
    ``values``), in the numbering of the state it acted on, which is its
    parent's; they follow that state's renumbering
    (:func:`~rietx.crystallography.twins.carry_action_constraints`), or a
    ``cherry_pick`` of the stage would free another direction on the merged
    site (#1014, round 5).
    """
    found: dict[tuple[str, tuple[str, ...]], list[Diagnostic]] = {}
    renumbered: dict[str, dict] = {}
    action_notes: dict[str, list[str]] = {}
    for item in pending:
        if not isinstance(item, HistoryNode):
            continue
        local: list[Diagnostic] = []
        merged = merge_site_twins(item.state.structure, diagnostics=local,
                                  source="this history")
        moves: dict = {}
        if local:
            moves = numbering_moves(item.state.structure, merged)
            item.state.structure = merged
            carry_state_constraints(item.state, moves, local)
        renumbered[item.id] = moves
        acted_on = renumbered.get(item.parents[0], {}) if item.parents else moves
        if acted_on:
            for site, notes in carry_action_constraints(item.action, acted_on).items():
                action_notes.setdefault(site, []).extend(notes)
        for d in local:
            found.setdefault((d.code, tuple(d.where)), []).append(d)
    out: list[Diagnostic] = []
    for (code, where), group in found.items():
        first = group[0]
        # every node's own constraint note, said once: the first node is often
        # the root, which holds nothing, while a later one holds the hold
        # (#1014, round 5)
        head = first.message.split(_CONSTRAINTS, 1)[0]
        notes = [note for d in group for part in d.message.split(_CONSTRAINTS)[1:]
                 for note in part.removesuffix(".").split("; ")]
        if code == "SITE_TWINS_MERGED" and len(where) == 1:
            notes.extend(action_notes.pop(where[0], []))
        notes = list(dict.fromkeys(notes))
        message = head + (_CONSTRAINTS + "; ".join(notes) + "." if notes else "")
        if len(group) > 1:
            message += f" (stored in {len(group)} nodes)"
        out.append(first.model_copy(update={"message": message}))
    return out


def _parent_first(steps: Sequence[HistoryNode]) -> list[HistoryNode]:
    """``steps`` with each after its first parent, which a clashing log can hold later."""
    by_id = {node.id: node for node in steps}
    done: dict[str, HistoryNode] = {}
    for node in steps:
        line = []
        while node is not None and node.id not in done and node not in line:
            line.append(node)
            node = by_id.get(node.parents[0]) if node.parents else None
        done.update((n.id, n) for n in reversed(line))
    return list(done.values())


def _labels_of(phase: Phase, parent: tuple[list[str], list[str]] | None,
               ) -> tuple[list[str], list[str]]:
    """A stored phase's atom labels, as its log holds them and as they are read.

    A label a phase now refuses is renamed (:func:`~.crystallography.twins.
    renamed_labels`; Yue's ruling of 2026-12-11).  An atom the ``parent`` step's
    phase holds takes the name it was given there, so one atom keeps one name
    down a history.
    """
    held = [a.label for a in phase.atoms]
    for k, old, _ in phase._labels_from_indices:
        held[k] = old
    read = list(held)
    for k, _, new in renamed_labels(held, [a.species for a in phase.atoms]):
        read[k] = new
    if parent is not None and read != held:
        given = dict(matched_labels(parent[0], held))
        there = {k: parent[1][j] for j, k in given.items()}
        if len({there.get(k, x) for k, x in enumerate(read)}) == len(read):
            read = [there.get(k, x) for k, x in enumerate(read)]
    return held, read


def _paths_on_labels(steps: Sequence[HistoryNode], header: TreeHeader, written: str,
                     numbered: set[str]) -> list[Diagnostic]:
    """Read every atom a stored step names by its place onto its label (WP-2140).

    A path numbered its atom until :data:`~.schemas.migrate.LABEL_PATHS_SINCE`.
    A step's state counts its own atoms and its action the atoms of the state it
    acted on, its parent's.  The header's plan counts the first step's.  In
    memory only: the log keeps what it held, and no number moves.  ``numbered``
    holds the steps whose line names an atom by its place, so a log written
    since costs no walk.

    Before the paths, each atom whose label a phase now refuses takes one it can
    hold, in the atom, the restraints and the rigid bodies of its phase, and
    that is said once per phase and renaming (``ATOM_LABELS_RENAMED``).
    """
    cache: dict[tuple, AtomNumbering] = {}
    labels: dict[str, list[tuple[list[str], list[str]]]] = {}
    phase_names: dict[str, list[str]] = {}
    renamed: dict[tuple, list[HistoryNode]] = {}
    lost: dict[str, None] = {}

    def on_labels(owner, fields: Sequence[str], count: AtomNumbering, places: bool) -> None:
        for field in fields:
            globs = getattr(owner, field)
            gone: list[str] = []
            now = count.globs(globs, places=places, lost=gone)
            lost.update(dict.fromkeys(gone))
            if now != globs:
                setattr(owner, field, now)

    for item in _parent_first(steps):
        places = schema_key(item.schema_version or written) < schema_key(LABEL_PATHS_SINCE)
        phases = list(item.state.structure.phases)
        before = dict(zip(phase_names.get(item.parents[0], ()), labels[item.parents[0]],
                          strict=True)) if item.parents and item.parents[0] in labels else {}
        phase_names[item.id] = [ph.name for ph in phases]
        names = labels[item.id] = [_labels_of(ph, before.get(ph.name)) for ph in phases]
        for i, (ph, (held, read)) in enumerate(zip(phases, names, strict=True)):
            if read == held:
                continue
            renames = tuple((k, a, b) for k, (a, b) in
                            enumerate(zip(held, read, strict=True)) if a != b)
            phases[i] = ph._with_labels(read)
            renamed.setdefault((i, ph.name, renames), []).append(item)
        if any(read != held for held, read in names):
            item.state.structure = item.state.structure.model_copy(update={"phases": phases})
        if not places and item.id not in numbered:
            continue
        key = tuple(tuple(read) for _, read in names)
        count = cache.setdefault(key, AtomNumbering(key))
        acted_on = count
        if item.parents and item.parents[0] in labels:
            parent = tuple(tuple(read) for _, read in labels[item.parents[0]])
            acted_on = cache.setdefault(parent, AtomNumbering(parent))
        action = item.action
        on_labels(action, ("turn_on", "turn_off", "unset", "untied", "held", "unheld"),
                  acted_on, places)
        # both hold frozen parts a caller may share, so each is replaced whole
        item.action = respelled(action, acted_on.text)
        item.state = respelled(item.state, count.text)
        item.metrics = respelled(item.metrics, count.text)
        item.diagnostics = respelled(item.diagnostics, count.text)
        item.notes = respelled(item.notes, count.text)
    if header.plan is not None and steps:
        root = tuple(tuple(read) for _, read in labels[steps[0].id])
        count = cache.setdefault(root, AtomNumbering(root))
        for stage in header.plan.stages:
            on_labels(stage, ("turn_on", "turn_off"), count,
                      schema_key(written) < schema_key(LABEL_PATHS_SINCE))
    out: list[Diagnostic] = []
    for (ip, name, renames), nodes in renamed.items():
        note = labels_renamed("this history", name, renames,
                              nodes[0].state.structure.phases[ip].atoms, f"phases.{ip}")
        held_in = "" if len(nodes) == 1 else f" (stored in {len(nodes)} nodes)"
        out.append(note.model_copy(update={
            "message": note.message + held_in,
            "suggestion": "Refer to these atoms by their new labels."}))
    if lost:
        out.append(Diagnostic(
            level="info", code="HISTORY_ATOM_REFERENCES_KEPT",
            message=(f"this history records {len(lost)} stage pattern(s) that counted "
                     f"atoms by their place and reached none: {', '.join(lost)}. "
                     "Each is left out, since the atom labels now in a path would "
                     "make it reach some."),
            suggestion="Nothing the history fitted changes.",
            value=float(len(lost))))
    return out


def _stored_places_kept(steps: Sequence[HistoryNode]) -> list[Diagnostic]:
    """Name each stored path that counts an atom its structure does not have.

    An earlier release kept such a path and it reached nothing; it still does,
    so it stops no fit (WP-2140).
    """
    found: dict[str, None] = {}

    def look(text: str) -> str:
        if _atom_paths.is_numbered(text):
            found[text] = None
        return text

    for item in steps:
        for part in (item.action, item.state.free_paths, item.state.holds, item.state.ties):
            respelled(part, look)
    if not found:
        return []
    return [Diagnostic(
        level="info", code="HISTORY_ATOM_REFERENCES_KEPT",
        message=(f"this history holds {len(found)} path(s) counting an atom past the "
                 f"end of the list, which reach nothing: {', '.join(found)}."),
        suggestion="Nothing to do: a fit passes over them.",
        value=float(len(found)))]


def _stored_atom_references(pending: Sequence[Any]) -> list[Diagnostic]:
    """Say where a stored structure names its atoms as construction now refuses.

    Construction refuses a restraint naming an atom the phase lacks
    (WP-2140).  A history written before the
    rule may hold one, and an old file always opens, so its reader skips the
    check (:data:`~rietx.schemas.common.STORED_DOCUMENT`) and this says so,
    once per finding, as ``HISTORY_ATOM_REFERENCES_KEPT``.  Nothing is
    repaired and no number moves.  The next edit refuses until the structure is
    put right, and so does a Rietveld fit where a restraint names no atom, which the
    index error of an earlier release stopped too.
    ``info``, since the finding guards no result number.
    """
    found: dict[str, list[str]] = {}
    for item in pending:
        if not isinstance(item, HistoryNode):
            continue
        try:
            # a stored image that no code states has its own note
            structure_as_it_ran(item.state.structure)._check_atom_references()
        except ValueError as exc:
            found.setdefault(str(exc), []).append(item.id)
    out: list[Diagnostic] = []
    for message, nodes in found.items():
        held = (f"node {nodes[0]}" if len(nodes) == 1 else
                f"{len(nodes)} nodes, {nodes[0]} to {nodes[-1]}")
        out.append(Diagnostic(
            level="info", code="HISTORY_ATOM_REFERENCES_KEPT",
            message=(f"this history's structure in {held} breaks a rule a new "
                     f"structure is held to, and is read as stored: {message}."),
            suggestion=("To edit this structure, first point each restraint at an "
                        "atom the phase has, then apply it with "
                        "Refinement.edit, which refuses until then."),
            value=float(len(nodes))))
    return out


def _asked_lengths(r: Any, ip: int) -> str:
    """The call that measures each code a stored two-atom restraint of phase ``ip`` could mean."""
    images = restraint_images(r)
    if len(images) != 1 or images[0][0] != "symmetry_j" or not _symcode.two_readings(images[0][3]):
        return ""
    asked = json.dumps({"phase_index": ip, "distances": [
        [r.atom_i, [r.atom_j, code]] for code in _symcode.readings(images[0][3])]})
    return f", and Refinement.geometry({asked}) measures these"


def _stored_restraint_images(pending: Sequence[Any], head: str | None) -> list[Diagnostic]:
    """Name each stored restraint whose symmetry image no code states.

    Up to release 1.15 a restraint named an image by a number and a cell shift,
    which are read as a code (:mod:`~rietx.crystallography.stored_images`).
    Three cannot be: a number with two readings, a shift with no number
    (WP-2425), and a shift no code can write.  An
    old file always opens (Yue's ruling of 2026-11-03), so the reader keeps
    what the file says and this names it, once per restraint, as
    ``HISTORY_RESTRAINT_IMAGE_UNSTATED``.  A ``warning``, since the saved
    coordinates may have been pulled towards an image the caller did not ask for.  Said
    for a restraint the **head** holds, or the last fit above it, whose
    coordinates an edit since then has kept.  A restraint only an earlier step
    holds is not said, since the note would stand at every opening after the
    caller has put it right and fitted again.
    """
    by_id = {n.id: n for n in pending if isinstance(n, HistoryNode)}
    fitted = by_id.get(head)
    while fitted is not None and fitted.action.kind != "stage":
        fitted = by_id.get(fitted.parent)
    standing = {head, None if fitted is None else fitted.id}
    found: dict[tuple[int, int, str], list[HistoryNode]] = {}
    for item in pending:
        if not isinstance(item, HistoryNode):
            continue
        for ip, phase in enumerate(item.state.structure.phases):
            for k, r in enumerate(phase.restraints):
                unread = ", and ".join(
                    f"{field if entry is None else f'{field}[{entry}]'}: {fault}"
                    for field, entry, _, code in restraint_images(r)
                    if (fault := _symcode.fault(code)) is not None)
                if unread:
                    kind = type(r).__name__.removesuffix("Restraint").lower()
                    on = ", ".join(label for _, label in restraint_atoms(r))
                    said = (f"restraint {k} of phase {phase.name!r} ({kind} on {on}) "
                            f"has no single symmetry image. {unread}")
                    found.setdefault((ip, k, said), []).append(item)
    out: list[Diagnostic] = []
    for (ip, k, said), nodes in found.items():
        last = next((n for n in reversed(nodes) if n.id in standing), None)
        if last is None:
            continue
        phase = last.state.structure.phases[ip]
        at = {a.label: j for j, a in enumerate(phase.atoms)}
        held = (f"node {nodes[0].id}" if len(nodes) == 1 else
                f"{len(nodes)} nodes, {nodes[0].id} to {nodes[-1].id}")
        out.append(Diagnostic(
            level="warning", code="HISTORY_RESTRAINT_IMAGE_UNSTATED",
            where=[_atom_paths.base(ip, phase.atoms, at[label]) for label in dict.fromkeys(
                label for _, label in restraint_atoms(phase.restraints[k])) if label in at],
            message=(f"{said}. It is in {held}. The history opens. At a step that holds "
                     "it, an edit and a call that uses the restraint (fit, evaluate, "
                     "suggest) are refused."),
            suggestion=("Check these atoms' distances and angles before you quote them. To "
                        "refit, set the symmetry code of every restraint named, on a copy "
                        "of the structure, and apply the copy in one edit with "
                        "Refinement.edit. Refinement.geometry() prints the code of each "
                        f"contact it lists{_asked_lengths(phase.restraints[k], ip)}."),
            value=float(len(nodes))))
    return out


def _restraint_reader(phase: Phase, ip: int, *, snapped: bool = False
                      ) -> Callable[[Any], list[Any] | None]:
    """What reads a restraint at the coordinates of ``phase``, as a fit's report
    rows, or ``None`` where it has no value there (a plane on a line).

    ``snapped`` takes each atom at the special position it counts as.
    """
    from types import SimpleNamespace

    from ..crystallography.structure_factor import phase_orbit_split
    from ..crystallography.symmetry import resolve_group, site_orbit
    from ..model.restraints import (
        CompiledRestraints,
        _phase_values,
        resolve_phase_restraints,
        summarise_restraints,
    )

    phase = phase.model_copy(update={"restraints": []}, deep=True)
    if snapped:
        group = resolve_group(phase.space_group, phase.symmetry_operations)
        for atom in phase.atoms:
            stood = (atom.x.value, atom.y.value, atom.z.value)
            # given in [0, 1), where a code counts cells from the atom as stored
            # new parameters, since the position can be past a limit set on the old
            atom.x, atom.y, atom.z = (
                Parameter(value=float(x + round(was - x)))
                for was, x in zip(stood, site_orbit(group, stood).position, strict=True))
    cell = phase.cell.lengths_angles()
    sites = SimpleNamespace(ops=phase_orbit_split(phase))
    values = _phase_values(phase, ip, cell)
    labels = {ip: [a.label for a in phase.atoms]}

    def read(r: Any) -> list[Any] | None:
        try:
            items = resolve_phase_restraints(
                phase.model_copy(update={"restraints": [r]}), ip, sites, cell)
        except (ValueError, RuntimeError):
            return None
        return summarise_restraints(CompiledRestraints(items, labels=labels), values).rows
    return read


def _pull_alike(one: list[Any] | None, two: list[Any] | None) -> bool:
    """Whether a restraint pulls alike at two images, from its rows at each, read
    with every atom at the special position it counts as.

    It does where both read the same, since two operations can reach one place
    there, and a plane's distances are the same with every sign turned.  It does
    too where a distance limit is met at both, since such a row pulls nothing.

    *(Chosen: WP-2435, 2026-12-31 — 1e-5 Å or degrees between two readings of one
    contact: two operations reaching one place differ by rounding alone.)*
    """
    if one is None or two is None:
        return False

    def same(sign: float) -> bool:
        apart = (a.computed - sign * b.computed for a, b in zip(one, two, strict=True))
        if one[0].kind == "torsion":           # 180 and -179.999... are one angle
            apart = (math.remainder(d, 360.0) for d in apart)
        return all(abs(d) <= 1e-5 for d in apart)
    if same(1.0) or one[0].kind == "planarity" and same(-1.0):
        return True
    return all(a.kind in ("tether", "anti_bump") and a.deviation == b.deviation == 0.0
               for a, b in zip(one, two, strict=True))


def _cell_of(phase: Phase) -> tuple[float, ...]:
    return tuple(phase.cell.lengths_angles())


def _sites(phase: Phase, labels: Iterable[str]) -> list[tuple[float, float, float] | None]:
    """Where ``phase`` holds each atom named in ``labels``, ``None`` for one it lacks."""
    at = {a.label: (a.x.value, a.y.value, a.z.value) for a in phase.atoms}
    return [at.get(label) for label in labels]


class _Held(NamedTuple):
    """The fits a restraint's present coordinates come from, all of which counted
    it at another image."""

    #: the last such fit, its phase's index and the restraint's place there
    last: HistoryNode
    phase: int
    place: int
    #: the step before the first of them, its phase's index, and the
    #: restraint's atoms by their labels there
    before: HistoryNode
    before_phase: int
    before_on: tuple[str, ...]
    #: which of the restraint's numbers (:func:`_numbers`) are still what they
    #: left: without the cell where a later fit moved it with the restraint on
    #: the image it was written for, and without what a merge took from elsewhere
    live: frozenset[int]


def _imaged(r: Any) -> tuple[str, tuple, tuple[str, ...]] | None:
    """What makes ``r`` the same restraint in two steps: its kind, its images and
    the atoms it is on, in order.  ``None`` for one that names no image."""
    images = tuple((field, entry, code) for field, entry, _, code in restraint_images(r))
    return (type(r).__name__, images, tuple(label for _, label in restraint_atoms(r))
            ) if images else None


def _numbers(phase: Phase, labels: Iterable[str]) -> list[float | None]:
    """The numbers a restraint on ``labels`` is measured from: three coordinates an
    atom, ``None`` for an atom it lacks, then the cell."""
    return [x for site in _sites(phase, labels) for x in site or (None,) * 3
            ] + list(_cell_of(phase))


def _held_elsewhere(by_id: dict[str, HistoryNode], head: HistoryNode, ip: int,
                    other: dict[str, dict[tuple[int, int], OtherImage]]
                    ) -> list[tuple[int | None, tuple[str, ...], list[_Held]]]:
    """The restraints of phase ``ip`` whose atoms or cell were last moved, among
    the fits that used them, by one that counted another image.

    Each as its place in the head, or ``None`` for one a later step no longer
    holds, its atoms by their labels in the head, and the fits, a row for each
    line of steps its numbers came down.

    Each restraint is followed back from ``head`` on its own, through the renames
    of its atoms and its phase.  A merge takes each number from one side, so each
    is followed to the first parent that holds it, and to the first of all where
    none does.  A step that moved nothing of the restraint is passed over, and so
    is one that did not use it: an edit, a structure-free fit, a weight of zero.  A
    fit that moved its atoms ends the search where it held the restraint at the
    image it was written for, or held it no longer.  One that moved the cell alone
    leaves the atoms where the wrong contact pulled them, so the search goes on
    for them.
    """
    @functools.cache
    def came(at: str, i: int) -> list[tuple[HistoryNode, int, dict[str, str]]]:
        """Each parent's (step, phase index, {label at the step: label there})."""
        out = []
        for parent in by_id[at].parents:
            old = by_id.get(parent)
            back = old and phases_before(old.state.structure, by_id[at].state.structure).get(i)
            if back:
                out.append((old, back[0], {now: was for was, now in back[1].items()}))
        return out

    @functools.cache
    def places(at: str, i: int) -> dict[tuple, list[int]]:
        out: dict[tuple, list[int]] = {}
        for k, r in enumerate(by_id[at].state.structure.phases[i].restraints):
            if (key := _imaged(r)) is not None:
                out.setdefault(key, []).append(k)
        return out

    @functools.cache
    def solved(at: str, i: int) -> bool:
        """Whether the step is a fit that weighed the phase's restraints."""
        step = by_id[at]
        return (step.action.kind == "stage" and step.action.restraint_weight_scale > 0.0
                and phase_modes(step.state.structure, step.state.mode)[i] == "rietveld")

    def follow(kind: str, images: tuple, on: tuple[str, ...]) -> list[_Held]:
        out: list[_Held] = []
        coordinates = 3 * len(on)
        walks: list[tuple] = [(head, ip, on, frozenset(range(coordinates + 6)), None)]
        while walks:
            step, i, on, live, found = walks.pop()
            here = step.state.structure.phases[i]
            stands = _numbers(here, on)
            back = []                          # each parent, and what of it stood there already
            for old, io, then in came(step.id, i):
                if all(label in then for label in on):
                    was = tuple(then[label] for label in on)
                    there = _numbers(old.state.structure.phases[io], was)
                    back.append((old, io, was, {j for j in live if there[j] == stands[j]}))
            if not live or not back:
                out += [found] if found is not None else []
                continue
            if len(back) > 1:                  # shared out, so no more walks than numbers
                shares, left = [], live
                for *at, same in back:
                    shares.append((at, left & same))
                    left -= same
                shares[0] = shares[0][0], shares[0][1] | left
                shares.sort(key=lambda share: min(share[1], default=coordinates) >= coordinates)
                walks += [(*at, share, found and found._replace(
                    live=found.live - (live - share))) for at, share in reversed(shares) if share]
                continue
            (old, io, was, same), = back
            if solved(step.id, i) and same != live:
                held = places(step.id, i).get((kind, images, on), [])
                used = [k for k in held if here.restraints[k].weight != 0.0]
                if used or not held:
                    wrong = next((k for k in used if (i, k) in other.get(step.id, {})), None)
                    if wrong is not None:
                        found = (_Held(step, i, wrong, old, io, was, live) if found is None
                                 else found._replace(before=old, before_phase=io, before_on=was))
                    elif min(live - same) < coordinates:
                        out += [found] if found is not None else []
                        continue
                    else:
                        live = frozenset(j for j in live if j < coordinates)
            walks.append((old, io, was, live, found))
        return out

    # what the head holds, then what a fit held and a later step took out
    asked: dict[tuple, int | None] = {}
    top = head.state.structure.phases[ip].restraints
    for key, held in places(head.id, ip).items():
        asked[key] = next((k for k in held if top[k].weight != 0.0), held[0])
    seen = {(head.id, ip)}
    ask = [(head, ip, {a.label: a.label for a in head.state.structure.phases[ip].atoms})]
    while ask:
        step, i, names = ask.pop()
        phase = step.state.structure.phases[i]
        for at, k in other.get(step.id, {}):
            if at != i:
                continue
            kind, images, on = _imaged(phase.restraints[k])
            if all(label in names for label in on):
                asked.setdefault((kind, images, tuple(names[label] for label in on)), None)
        for old, io, then in came(step.id, i):
            if (old.id, io) not in seen:
                seen.add((old.id, io))
                ask.append((old, io, {was: names[now] for now, was in then.items()
                                      if now in names}))
    out = [(k, key[2], held) for key, k in asked.items()
           if (held := follow(*key))]
    return sorted(out, key=lambda row: (row[0] is None, row[0] or 0, row[2][0].place))


def _stored_other_images(pending: Sequence[Any], head: str | None,
                         other: dict[str, dict[tuple[int, int], OtherImage]]
                         ) -> list[Diagnostic]:
    """Name each restraint a saved fit held at an image it was not written for,
    where the head stands on what that fit did.

    Up to release 1.15 a restraint's image was a number in a list that shortened
    when a fit carried the atom onto a special position, so the next fit could
    pull another contact to the same target (issue #2719).  The reader puts the
    restraint back on the contact it was written for, and the coordinates that
    fit saved stay as they are.  ``other`` is what
    :func:`~rietx.crystallography.stored_images.settle` found of each fit, and
    :func:`_held_elsewhere` says which fit the head's coordinates come from.
    Said as ``HISTORY_OTHER_IMAGE_RESTRAINED``: once per restraint, with both
    codes, the value at each and the step before the first fit in a row that held
    it so.  A ``warning``, since a bond length read from these coordinates may be
    the restraint's doing.

    Said too of a restraint a later step took out or changed, since its atoms still stand
    where the fit pulled them.  Not said where the cell and the restraint's atoms
    stand again where they stood before those fits, or where both images pull
    alike (:func:`_pull_alike`).
    """
    by_id = {n.id: n for n in pending if isinstance(n, HistoryNode)}
    top = by_id.get(head)
    if top is None or not other:
        return []

    @functools.cache
    def behind(at: str) -> int:
        """How many steps ``at`` came from."""
        seen, ask = {at}, [at]
        while ask:
            new = [p for p in by_id[ask.pop()].parents if p in by_id and p not in seen]
            seen.update(new)
            ask += new
        return len(seen)

    out: list[Diagnostic] = []
    for ip, phase in enumerate(top.state.structure.phases):
        held = _held_elsewhere(by_id, top, ip, other)
        if not held:
            continue
        cell, labels_now = _cell_of(phase), [a.label for a in phase.atoms]
        read = _restraint_reader(phase, ip)
        at = {label: j for j, label in enumerate(labels_now)}
        pulls: dict[tuple[str, int], Callable[[Any], list[Any] | None]] = {}

        def pulled(step: HistoryNode, i: int, r: Any, *, pulls: dict = pulls) -> list[Any] | None:
            """``r`` as ``step`` holds its atoms, each at the special position it counts as."""
            if (step.id, i) not in pulls:
                pulls[step.id, i] = _restraint_reader(
                    step.state.structure.phases[i], i, snapped=True)
            return pulls[step.id, i](r)

        def written(fit: _Held, k: int | None, on: tuple[str, ...], *,
                    phase: Phase = phase) -> tuple[Any, Any, dict]:
            """The restraint as that fit held it, as the head does, and the fit's codes."""
            meant = fit.last.state.structure.phases[fit.phase].restraints[fit.place]
            was_on = [label for _, label in restraint_atoms(meant)]
            r = (phase.restraints[k] if k is not None else
                 restraint_on(meant, dict(zip(was_on, on, strict=True))))
            return meant, r, dict(other[fit.last.id][fit.phase, fit.place].codes)

        def stands(fit: _Held, k: int | None, on: tuple[str, ...], *,
                   phase: Phase = phase, pulled: Callable = pulled) -> bool:
            """Whether the head still holds what the fit's other contact may have moved."""
            now = _numbers(phase, on)
            start = _numbers(fit.before.state.structure.phases[fit.before_phase], fit.before_on)
            if all(now[j] == start[j] for j in fit.live):
                return False
            meant, r, codes = written(fit, k, on)

            def count(at: Phase, x: Any) -> int:
                return sum(_imaged(y) == _imaged(restraint_with_images(x, codes))
                           for y in at.restraints)
            if k is None and count(phase, r) > count(
                    fit.last.state.structure.phases[fit.phase], meant):
                return False                   # set since to the contact that fit restrained
            ends = [pulled(fit.last, fit.phase, x)
                    for x in (meant, restraint_with_images(meant, codes))]
            if not _pull_alike(*ends):
                return True
            if ends[0][0].kind not in ("tether", "anti_bump"):
                return False
            # a limit met where the last fit ended may have pulled at its start
            first = restraint_on(meant, dict(zip(
                [label for _, label in restraint_atoms(meant)], fit.before_on, strict=True)))
            ran = pulled(fit.before, fit.before_phase, restraint_with_images(first, codes))
            return not (ran is None or ran[0].deviation == 0.0 or _pull_alike(
                pulled(fit.before, fit.before_phase, first), ran))

        for k, on, fits in held:
            still = [fit for fit in fits if stands(fit, k, on)]
            if not still:
                continue
            # the step to go back to has none of the others behind it
            fit = min(still, key=lambda fit: behind(fit.before.id)) if still[1:] else still[0]
            _, r, codes = written(fit, k, on)
            record = other[fit.last.id][fit.phase, fit.place]
            fitted = fit.last.state.structure.phases[fit.phase]
            images = {(field, entry): (label, code) for field, entry, label, code
                      in restraint_images(r)}
            changed = [a for a, code in codes.items() if code != images[a][1]]

            def said(codes: dict, rows: list[Any] | None, *, images: dict = images,
                     changed: list = changed) -> str:
                text = " and ".join(codes[a] if len(images) == 1 else
                                    f"{images[a][0]} at {codes[a]}" for a in changed)
                if rows is None:
                    return text
                if rows[0].kind == "planarity":
                    furthest = max(abs(row.computed) for row in rows)
                    return f"{text}, now up to {furthest:.3f} Å from the plane"
                unit = "°" if rows[0].kind in ("angle", "torsion") else " Å"
                return f"{text}, now {rows[0].computed:.3f}{unit}"

            rows = read(r)
            kind = type(r).__name__.removesuffix("Restraint").lower()
            asked = next(((name, unit) for field, name, unit in (
                ("target", "target", " Å"), ("target_deg", "target", "°"),
                ("min_distance", "shortest distance allowed", " Å"),
                ("max_distance", "longest distance allowed", " Å")) if hasattr(r, field)), None)
            target = ("" if asked is None or rows is None else
                      f" Its {asked[0]} is {rows[0].target:g}{asked[1]}.")
            since = ("as that fit left them" if cell == _cell_of(fitted) and _sites(
                phase, labels_now) == [(a.x.value, a.y.value, a.z.value) for a in fitted.atoms]
                else "that fit left, as changed since")
            which = (f"restraint {k} of phase {phase.name!r}" if k is not None else
                     f"restraint {fit.place} of phase {fitted.name!r} in {fit.last.id}")
            opens = (f"The history opens with the restraint on the contact it was written for "
                     f"and the coordinates {since}." if k is not None else
                     f"A later step took that restraint out or changed it, and the history "
                     f"opens with the coordinates {since}.")
            wanted = (" If the contact that fit restrained is the one you want, set its code on a "
                      "copy of the structure and apply the copy with Refinement.edit."
                      if k is not None else "")
            out.append(Diagnostic(
                level="warning", code="HISTORY_OTHER_IMAGE_RESTRAINED",
                where=[_atom_paths.base(ip, phase.atoms, at[label])
                       for label in dict.fromkeys(on)],
                message=(
                    f"{which} ({kind} on {', '.join(on)}) was "
                    f"written for {said({a: c for a, (_, c) in images.items()}, rows)}. The fit "
                    f"saved as {fit.last.id} "
                    f"{'restrained' if record.sure else 'may have restrained'} "
                    f"{said(codes, read(restraint_with_images(r, codes)))}."
                    f"{target} An earlier release counted this atom's images afresh once a fit had "
                    f"carried it onto a special position. {opens}"),
                suggestion=(
                    "Do not quote a distance or angle of these atoms from the saved coordinates. "
                    f"Go back to the step before that fit with "
                    f"Refinement.checkout({fit.before.id!r}) and fit again from there: a fit from "
                    f"the saved coordinates can stop in a wrong minimum.{wanted}"),
                value=None if rows is None else max((row.computed for row in rows), key=abs)))
    return out


def _stored_moment_ions(pending: Sequence[Any], head: str | None) -> list[Diagnostic]:
    """Name each moment site a stored structure leaves with a bare ion.

    1.14.0 read a bare ``Moment(ion="Fe")`` as the element's most common ICSD
    ion and saved it as written.  This release refuses a bare ion (the
    2026-12-20 ruling), and an old file always opens (Yue's ruling of
    2026-11-03), so the reader skips that check
    (:data:`~rietx.schemas.common.STORED_DOCUMENT`) and this says so, once per
    site, as ``HISTORY_MOMENT_ION_UNSTATED``.  No ion is picked or recorded: the
    next fit, and every other ``Refinement.edit``, refuses the structure until
    the ion is stated
    (:meth:`~rietx.schemas.structure.Structure._refuse_unstated_moment_ions`).
    The saved fit's numbers stay readable, and the message says which ion
    1.14.0 fitted the label as, or that it refused the label.  A ``MAGNETIC_ION_ASSUMED`` note
    1.14.0 stored with a node is quoted when the record holds one, as
    information only; the record usually holds none, since that note went to
    the fit's result and not to the history.  A ``warning``, since the next fit
    refuses.  Said only for a site the **head** holds bare: where only an
    earlier node does, the head states its ion and the next fit runs, so
    nothing is owed, and a checkout of that node and a fit from it refuse with
    the site named.
    """
    from ..crystallography.magnetic.form_factor import bare_label_error, stored_bare_ion

    sites: dict[tuple[int, int, str, str, str], list[str]] = {}
    said: dict[tuple[int, int], str] = {}
    for item in pending:
        if not isinstance(item, HistoryNode):
            continue
        phases = item.state.structure.phases
        for ip, j, label, ion in item.state.structure._unstated_moment_ions():
            path = f"{_atom_paths.base(ip, phases[ip].atoms, j)}.moment.ion"
            sites.setdefault((ip, j, label, ion, path), []).append(item.id)
            for d in item.diagnostics:
                if (d.code == "MAGNETIC_ION_ASSUMED"
                        and d.where == [path]):
                    said.setdefault((ip, j), d.message)
    out: list[Diagnostic] = []
    for (ip, j, label, ion, path), nodes in sites.items():
        if head not in nodes:
            continue
        held = (f"node {nodes[0]}" if len(nodes) == 1 else
                f"{len(nodes)} nodes, {nodes[0]} to {nodes[-1]}")
        recorded = (f" The ion 1.14.0 used is in the record, for information only: "
                    f"{said[(ip, j)]}" if (ip, j) in said else "")
        read_as = stored_bare_ion(ion)
        used = ("Release 1.14.0 refused that label, so an earlier release saved it."
                if read_as is None else
                f"Release 1.14.0 fitted that label as {read_as!r}; a release before "
                f"it did not read a bare label that way.")
        out.append(Diagnostic(
            level="warning", code="HISTORY_MOMENT_ION_UNSTATED",
            where=[path],
            message=(f"site {label!r} (phases[{ip}].atoms[{j}]) in {held} states its "
                     f"moment's ion as the bare {ion!r}, which this release refuses "
                     f"and picks no ion for. The history opens as stored and its "
                     f"saved numbers stay readable; the next fit, and every other "
                     f"Refinement.edit, refuses until the ion is stated. {used} "
                     f"{bare_label_error(ion).args[0]}{recorded}"),
            suggestion=(f"State the ion on a copy and apply it: "
                        f"copy = ref.structure.model_copy(deep=True); "
                        f"copy.phases[{ip}].atoms[{j}].moment.ion = '<ion>'; "
                        f"ref.edit(structure=copy)."),
            value=float(len(nodes))))
    return out


def _earlier_tree_skipped(path: str | Path, n_trees: int, loaded_from: int,
                          header: TreeHeader, first: int, last: int,
                          n: int) -> Diagnostic:
    """The ``HISTORY_EARLIER_TREE_SKIPPED`` note for one tree ``load`` skipped."""
    when = f", recorded {header.created_utc}" if header.created_utc else ""
    nodes = f"{n} node" + ("" if n == 1 else "s")
    lines = f"line {first}" if first == last else f"lines {first}-{last}"
    return Diagnostic(
        level="warning", code="HISTORY_EARLIER_TREE_SKIPPED",
        message=(f"{path} holds {n_trees} trees; loaded the last, from line "
                 f"{loaded_from}, and skipped the tree at {lines} "
                 f"({nodes}{when})."),
        suggestion=(f"To read the skipped tree, copy {lines} into a "
                    "file of their own and load that file with RefinementTree.load."),
        value=float(n))


def _last_line_skipped(path: str | Path, lineno: int, torn: bytes) -> Diagnostic:
    """The ``HISTORY_LAST_LINE_SKIPPED`` note for a log that ends mid-record."""
    size = f"{len(torn)} byte" + ("" if len(torn) == 1 else "s")
    return Diagnostic(
        level="warning", code="HISTORY_LAST_LINE_SKIPPED",
        message=(f"{path} ends in half a line (line {lineno}, {size}): a program "
                 "was stopped while it wrote it, or the file was not copied whole. "
                 "Every line before it was read. What the half line would have "
                 "recorded is not in this history."),
        suggestion=("Check the last step, and run again what is missing after it. "
                    "The next write moves the half line to "
                    f"{torn_file(path).name} beside the log, and nothing is deleted."),
        value=float(len(torn)))


def _spans(lines: Iterable[int]) -> str:
    """``line 4`` or ``lines 4, 7-9``, for a message that names lines."""
    runs: list[list[int]] = []
    for n in sorted(lines):
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    text = ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)
    return ("line " if len(runs) == 1 and runs[0][0] == runs[0][1] else "lines ") + text


def _clashing_steps_skipped(path: str | Path,
                            held: dict[str, list[tuple[int, HistoryNode]]]) -> list[Diagnostic]:
    """The ``HISTORY_CLASHING_STEP_SKIPPED`` note for ids the log holds twice.

    ``held`` is every node line of the loaded tree by id, in file order.  An
    earlier line equal to the kept one is not said, since this file holds
    nothing the load left out and the reader has nothing to do.  ``save``
    wrote such lines while a loaded clash stood twice in the order; the step
    lost there is in no line a note could name.
    """
    left_out: list[tuple[int, HistoryNode]] = []
    kept: set[int] = set()
    for *earlier, (kept_line, kept_node) in held.values():
        if not earlier:
            continue
        # as written, since a NaN a step stores is not equal to itself
        kept_text = kept_node.model_dump_json()
        differ = [(line, node) for line, node in earlier
                  if node.model_dump_json() != kept_text]
        if differ:
            left_out.extend(differ)
            kept.add(kept_line)
    if not left_out:
        return []
    left_out.sort(key=lambda row: row[0])
    steps = ", ".join(
        f"{node.id} {node.action.kind}:{node.action.name}".rstrip(":") + f" (line {line})"
        for line, node in left_out)
    one = len(kept) == 1
    return [Diagnostic(
        level="warning", code="HISTORY_CLASHING_STEP_SKIPPED",
        message=(f"{path} holds {len(kept)} step number{'' if one else 's'} more than "
                 f"once. The last line of {'it' if one else 'each'} was loaded. "
                 f"Left out: {steps}."),
        suggestion=(f"To read what was left out, copy the file, delete {_spans(kept)} "
                    "from the copy, and load the copy with RefinementTree.load."),
        value=float(len(left_out)))]


class RefinementTree:
    """A record of every state a refinement passed through, and how.

    Parameters
    ----------
    header
        What identifies the tree and the pattern it was fitted to. :meth:`for_data`
        builds one from a pattern.
    path
        The JSONL file that each later step is appended to. The header itself is not
        written, and :meth:`for_data` writes it. ``None`` keeps the tree in memory.

    Notes
    -----
    Nodes are append-only and never mutated in place except through
    :meth:`annotate`, which is itself recorded as an overlay.  ``refs`` maps
    names (``head`` and any user tags) to node ids.
    """

    def __init__(self, header: TreeHeader, *, path: str | Path | None = None):
        self.header = header
        self.path = Path(path) if path is not None else None
        self.nodes: dict[str, HistoryNode] = {}
        self.order: list[str] = []
        self.refs: dict[str, str] = {}
        #: notes every step :meth:`add` commits gets, set by whoever holds the
        #: tree: an open window marks the person's steps (WP-2398)
        self._marks: dict[str, str] = {}
        self._in_call = False
        self._call: str | None = None
        #: where this process left the log, so a second writer is met at the
        #: next append rather than written over (WP-2397)
        self._end = LogEnd()
        #: what must be written before this log's next line, each once: a
        #: document beside it that counts atoms as the log's head did (WP-2140)
        self._before_append: list[Callable[[], None]] = []

    # -- construction ---------------------------------------------------
    @classmethod
    def for_data(cls, data: PatternData, *, path: str | Path | None = None,
                 plan: Any = None, package_version: str = "") -> "RefinementTree":
        """A new tree pinned to ``data``, its header appended to ``path`` if given.

        A ``path`` that already holds a log raises ``FileExistsError`` naming
        it, because a log holds one tree (WP-2031).  Appending a second header
        restarted the node ids at ``n0000``, and the reload held each id twice.
        """
        if path is not None:
            refuse_existing_log(path)
        created = _utcnow()
        # The pattern's abscissa **as measured** — ``x()`` rather than
        # ``two_theta``, which is ``None`` on a time-of-flight pattern.  The
        # fingerprint is a hash of the bytes and the count is a channel count,
        # so neither is a statement about the quantity: what a tree pins is
        # *this data*, and it pins it the same way on either axis.
        x = data.x()
        fp = fingerprint(x, data.intensity)
        header = TreeHeader(
            tree_id=f"t{fp[:8]}",
            created_utc=created,
            data_fingerprint=fp,
            data_source=data.metadata.get("source_file", ""),
            n_points=len(x),
            plan=PlanSpec.from_plan(plan) if plan is not None else None,
            package_version=package_version,
        )
        tree = cls(header, path=path)
        if tree.path is not None:
            tree._append(HistoryRecord(record="header", header=header))
        return tree

    @classmethod
    def load(cls, path: str | Path, *,
             diagnostics: list[Diagnostic] | None = None,
             ) -> "RefinementTree":
        """Rebuild a tree from its JSONL log.

        ``diagnostics``, when a list is passed, collects what the load
        **repaired** — the channel :func:`~rietx.io.readers.read_pattern` and
        :func:`~rietx.crystallography.cif.structure_from_cif` take, for the
        same reason: a reader may correct a document only where it can say that
        it did.  Today that is one repair: a caller's own ``Parameter`` that a
        release before its class inherited left unbounded (issue #204) gets
        its field's declared range back in every node that stored it, one
        ``DECLARED_RANGE_RESTORED`` per parameter; where any node's value lies
        outside that range the parameter is left as stored in all of them, as
        ``DECLARED_RANGE_NOT_RESTORED``.  No value ever moves
        (:func:`~rietx.schemas.migrate.restore_declared_ranges`).  The other
        repair moves a coordinate: a site within 5e-4 (fractional) of its
        special position (a stored ``y = 0.2501`` on a mirror at ¼) is put on the
        special position they collapse to, in every node that stored it, and
        said once per site as ``SITE_TWINS_MERGED`` (issue #1007).  A third
        reads a cell entry its space group ties (b to a on a tetragonal cell)
        as its source where a node stores it further off than the table now
        accepts, which is what every fit of that node built, said once per
        entry as ``HISTORY_CELL_TIE_CORRECTED`` (WP-2150).  A fourth reads the
        number a restraint of release 1.15 or before named its symmetry image
        by as a symmetry code (:mod:`~rietx.crystallography.stored_images`), and
        one the file cannot decide is said as
        ``HISTORY_RESTRAINT_IMAGE_UNSTATED`` (WP-2435).  One whose
        atoms stand where a saved fit put them while it held another image than
        the one the restraint was written for is ``HISTORY_OTHER_IMAGE_RESTRAINED``.

        Records are applied **in file order**, replaying exactly what the
        in-memory tree did as each was appended: a node record advances HEAD
        (:meth:`add` does), an annotation's refs overlay whatever HEAD was when
        it was written.  File order is the only thing that says which of the two
        came last, and reading it wrongly cost both halves of "resume where the
        session left off" (WP-1005): nodes-then-annotations put HEAD at the node
        an old ``checkout`` had annotated rather than at the last node committed
        after it, and a log written by a plain ``fit`` — which appends nodes and
        no annotation at all — reloaded with **no HEAD**, so ``tree["head"]``
        raised and there was nothing to resume from.

        A log holds one tree (WP-2031), and a release before that rule could write
        a second one after it by appending a rerun to a reused ``history=``
        path.  Such a file still opens: the **last** tree is loaded, and each
        earlier one is skipped and said once as ``HISTORY_EARLIER_TREE_SKIPPED``
        with its line range.  The last because the store only appends: a node
        committed on the loaded tree lands at the end of the file, inside the
        last tree, so only that choice reloads with the node in it.  Merging
        the trees, as those releases read them, held each restarted id twice.

        A log whose **last** line is half a record opens without it, said once
        as ``HISTORY_LAST_LINE_SKIPPED`` (WP-2397): a process stopped while it
        wrote that line.  The load changes nothing on disk.  The next append
        moves the half line to a file beside the log first.  A malformed line
        anywhere else still raises.

        A release before WP-2397 let two programs write one log, each numbering
        its steps by its own count, so an id can stand on two lines.  The later
        line is loaded, the id stands once in :attr:`order`, where it first
        came, and the steps left out are said once per log as
        ``HISTORY_CLASHING_STEP_SKIPPED`` with their lines (WP-2407).  The file
        cannot say which program a later step, tag or note followed.
        """
        end = LogEnd()
        header: TreeHeader | None = None
        header_line = 0
        pending: list[HistoryNode | Annotation] = []
        held: dict[str, list[tuple[int, HistoryNode]]] = {}
        earlier: list[tuple[TreeHeader, int, int, int]] = []
        last_line = 0
        by_place: set[int] = set()
        for lineno, rec in read_numbered_records(path, end=end, by_place=by_place):
            if rec.record == "header" and rec.header is not None:
                if header is not None:
                    earlier.append((header, header_line, last_line, sum(
                        isinstance(r, HistoryNode) for r in pending)))
                    pending, held = [], {}
                header, header_line = rec.header, lineno
            elif rec.record == "node" and rec.node is not None:
                pending.append(rec.node)
                held.setdefault(rec.node.id, []).append((lineno, rec.node))
            elif rec.record == "annotation" and rec.annotation is not None:
                pending.append(rec.annotation)
            last_line = lineno
        if header is None:
            raise ValueError(f"{path}: no header record; not a history log")
        # before any repair below, which would speak of a step nobody can reach
        clashing = _clashing_steps_skipped(path, held)
        left_out = {id(node) for rows in held.values() for _, node in rows[:-1]}
        pending = [item for item in pending if id(item) not in left_out]
        # for the repairs: a kept line can come after its child's, and a step's
        # action is read in its parent's numbering
        steps = [rows[-1][1] for rows in held.values()]

        # a header that never stamped its schema is older than any inheritance;
        # a node carries its own stamp once one exists, since a log outlives
        # the release that began it (``HistoryNode.schema_version``)
        written = (header.schema_version if "schema_version" in header.model_fields_set
                   else UNSTAMPED_SCHEMA)
        # first, so that every repair below reads and says labels
        on_labels = _paths_on_labels(steps, header, written, {
            node.id for rows in held.values() for line, node in rows[-1:]
            if line in by_place})
        from ..refine import REFIT_KEY_NOTE  # refine imports this module

        accepted = {item.id for item in steps if REFIT_KEY_NOTE in item.notes} | {
            item.node_id for item in pending
            if isinstance(item, Annotation) and REFIT_KEY_NOTE in item.notes}
        other_images = settle(_parent_first(steps), written, accepted)
        found: dict[str, list[tuple[str, dict]]] = {}
        if schema_key(written) < newest_declared_since():
            for item in steps:
                at = item.schema_version or written
                for model, prefix in ((item.state.structure, ""),
                                      (item.state.instrument, "instrument.")):
                    for c in declared_range_repairs(model, at, prefix):
                        found.setdefault(c["path"], []).append((item.id, c))
        notes = [_earlier_tree_skipped(path, len(earlier) + 1, header_line, *tree)
                 for tree in earlier]
        notes.extend(clashing)
        notes.extend(restore_declared_ranges(found, "this history"))
        notes.extend(_tie_stored_cells(steps))
        notes.extend(_merge_stored_twins(steps))
        notes.extend(on_labels)
        notes.extend(_stored_atom_references(steps))
        if by_place:
            notes.extend(_stored_places_kept(steps))

        tree = cls(header, path=path)
        tree._end = end
        for item in pending:
            if isinstance(item, HistoryNode):
                tree.nodes[item.id] = item
                tree.refs[HEAD] = item.id  # committing advanced HEAD, as in add()
            else:
                tree._apply_annotation(item)
        # each id once, where it first came, so a parent stands before its child
        tree.order = list(held)
        tree.nodes = {i: tree.nodes[i] for i in held}
        # after the tree, since which node is HEAD decides how it reads
        notes.extend(_stored_moment_ions(steps, tree.refs.get(HEAD)))
        notes.extend(_stored_restraint_images(steps, tree.refs.get(HEAD)))
        notes.extend(_stored_other_images(steps, tree.refs.get(HEAD), other_images))
        if end.torn:
            notes.append(_last_line_skipped(path, last_line + 1, end.torn))
        if diagnostics is not None:
            diagnostics.extend(notes)
        return tree

    # -- mutation -------------------------------------------------------
    @contextmanager
    def _one_call(self) -> Iterator[None]:
        """Steps added inside carry one :data:`CALL_NOTE`, the first one's id.

        A call made inside another belongs to the outer one.
        """
        if self._in_call:
            yield
            return
        self._in_call, self._call = True, None
        try:
            yield
        finally:
            self._in_call = False
    def _append(self, record: HistoryRecord) -> None:
        """Write one record, before the tree in memory takes it: a step that
        could not be written is not in the tree either."""
        if self.path is None:
            return
        with self._turn():
            self._check_writer()
            while self._before_append:
                self._before_append[0]()
                del self._before_append[0]
            append_record(self.path, record, end=self._end)

    @contextmanager
    def _turn(self) -> Iterator[None]:
        """Nobody takes the project over between the check inside and the write."""
        root = None if self.path is None else _writer.project_root_of(self.path)
        with self._end.lock, nullcontext() if root is None else _writer.turn(root):
            yield

    def _check_writer(self) -> None:
        """Raise ``ProjectInUseError`` when another program writes this log.

        Two questions (:mod:`rietx._writer`): does somebody else hold the
        project, and did anybody write the log since this process read it.
        """
        if self.path is None:
            return
        root = _writer.project_root_of(self.path)
        if root is not None:
            _writer.check(root)
        self._end.check(self.path)

    def _next_id(self) -> str:
        """One past the highest number held.

        The count of steps where the numbers run without a gap.  They do not
        where a release before WP-2407 went on from a log that held one twice.
        """
        numbers = (int(i[1:]) for i in self.order if i[1:].isdecimal())
        return f"n{max(numbers, default=-1) + 1:04d}"

    def add(self, *, parents: Sequence[str], action: NodeAction,
            state: RefinementState, metrics: NodeMetrics | None = None,
            diagnostics: Iterable = (), label: str = "",
            notes: dict[str, str] | None = None) -> HistoryNode:
        """Commit a step.  ``notes`` replaces the marks a new step gets here,
        for one made elsewhere that brings its own."""
        if notes is None:
            notes = dict(self._marks)
            if self._in_call:
                self._call = self._call or self._next_id()
                notes[CALL_NOTE] = self._call
        read = _FILES_READ.get({})
        node = HistoryNode(
            schema_version=SCHEMA_VERSION,
            id=self._next_id(),
            parents=list(parents),
            action=action,
            state=state,
            metrics=metrics or NodeMetrics(),
            diagnostics=[*diagnostics, *(d for _, said in read.values() for d in said)],
            label=label,
            created_utc=_utcnow(),
            notes={**notes, **{mark: name for mark, (name, _) in read.items()}},
        )
        self._append(HistoryRecord(record="node", node=node))
        self.nodes[node.id] = node
        self.order.append(node.id)
        self.refs[HEAD] = node.id  # committing advances HEAD, as in git
        return node

    def _file_diagnostics(self) -> list[Diagnostic]:
        """What the readers of the working model's files repaired or assumed.

        The project keeps no copy of a CIF or an instrument file, so the step
        that read one keeps its reader's list.  For each of the two this is the
        nearest such step at or above the head, along first parents: a later
        file replaces an earlier one's list, and a step back past the file
        takes its list away.  A row about a phase or an atom follows it to its
        present place, and goes when it does.
        """
        out: list[Diagnostic] = []
        wanted = [STRUCTURE_FILE_NOTE, INSTRUMENT_FILE_NOTE]
        head = self.nodes.get(self.head or "")
        node = head
        while node is not None and wanted:
            for note in [w for w in wanted if w in node.notes]:
                wanted.remove(note)
                rows = [d for d in node.diagnostics
                        if any(w.startswith("instrument") for w in d.where)
                        == (note == INSTRUMENT_FILE_NOTE)]
                if note == STRUCTURE_FILE_NOTE:
                    rows = _rows_now(rows, node.state.structure, head.state.structure)
                out.extend(rows)
            node = self.nodes.get(node.parents[0]) if node.parents else None
        return out

    def annotate(self, node_id: str, *, label: str | None = None,
                 scores: dict[str, float] | None = None,
                 notes: dict[str, str] | None = None,
                 refs: dict[str, str] | None = None) -> None:
        ann = Annotation(node_id=self.resolve(node_id), label=label,
                         scores=scores or {}, notes=notes or {}, refs=refs or {})
        self._append(HistoryRecord(record="annotation", annotation=ann))
        self._apply_annotation(ann)

    def _apply_annotation(self, ann: Annotation) -> None:
        self.refs.update(ann.refs)
        node = self.nodes.get(ann.node_id)
        if node is None:
            return
        if ann.label is not None:
            node.label = ann.label
        node.scores.update(ann.scores)
        node.notes.update(ann.notes)

    def tag(self, node_id: str, name: str) -> None:
        """Name a node, so branches are addressable by intent not by index."""
        if name == HEAD:
            raise ValueError("'head' is reserved; use checkout() to move it")
        self.annotate(node_id, refs={name: self.resolve(node_id)})

    def set_head(self, node_id: str) -> None:
        if self.resolve(node_id) == self.head:
            return          # a reload already resumes here, so opening writes nothing
        self.annotate(node_id, refs={HEAD: self.resolve(node_id)})

    # -- queries --------------------------------------------------------
    def resolve(self, key: str) -> str:
        """Accept either a node id or a ref name."""
        if key in self.refs:
            return self.refs[key]
        if key in self.nodes:
            return key
        hint = did_you_mean(key, [*self.refs, *self.nodes], n=1)
        raise KeyError(f"unknown node or ref {key!r}; known refs: "
                       f"{sorted(self.refs)}" + (f"; {hint}" if hint else ""))

    def __getitem__(self, key: str) -> HistoryNode:
        return self.nodes[self.resolve(key)]

    def __len__(self) -> int:
        return len(self.order)

    def __str__(self) -> str:
        """:meth:`summary`, so ``print(tree)`` and a notebook cell draw the tree
        (WP-1544)."""
        return self.summary()

    def _repr_pretty_(self, p, cycle) -> None:
        p.text(str(self))

    def __contains__(self, key: str) -> bool:
        return key in self.nodes or key in self.refs

    @property
    def head(self) -> str | None:
        return self.refs.get(HEAD)

    @property
    def root(self) -> HistoryNode | None:
        for nid in self.order:
            if not self.nodes[nid].parents:
                return self.nodes[nid]
        return None

    def children(self, node_id: str) -> list[HistoryNode]:
        target = self.resolve(node_id)
        return [self.nodes[n] for n in self.order if target in self.nodes[n].parents]

    def _children_by_node(self) -> dict[str, list[HistoryNode]]:
        """:meth:`children` of every node that has any, from one walk of the
        tree.  A drawing of the whole tree reads this, since asking node by node
        walks it once per node."""
        out: dict[str, list[HistoryNode]] = {}
        for node in [self.nodes[n] for n in self.order]:
            for parent in dict.fromkeys(node.parents):
                out.setdefault(parent, []).append(node)
        return out

    def leaves(self) -> list[HistoryNode]:
        parented = {p for n in self.nodes.values() for p in n.parents}
        return [self.nodes[n] for n in self.order if n not in parented]

    def lineage(self, node_id: str) -> list[HistoryNode]:
        """Root → node, following first parents."""
        chain: list[HistoryNode] = []
        cur: str | None = self.resolve(node_id)
        seen: set[str] = set()
        while cur is not None and cur not in seen:
            seen.add(cur)
            node = self.nodes[cur]
            chain.append(node)
            cur = node.parent
        return list(reversed(chain))

    def ancestors(self, node_id: str) -> set[str]:
        """All ancestors (following *every* parent), including the node."""
        out: set[str] = set()
        stack = [self.resolve(node_id)]
        while stack:
            cur = stack.pop()
            if cur in out:
                continue
            out.add(cur)
            stack.extend(self.nodes[cur].parents)
        return out

    def common_ancestor(self, a: str, b: str) -> str | None:
        """The merge base: the latest node that is an ancestor of both.

        "Latest" by insertion order — ids are sequential, so the max over the
        intersection is the most recent shared state (sufficient for a DAG
        grown by append-only commits)."""
        shared = self.ancestors(a) & self.ancestors(b)
        if not shared:
            return None
        return max(shared, key=lambda nid: self.order.index(nid))

    def best(self, metric: str = "rwp", *, minimize: bool = True) -> HistoryNode:
        """The node whose statistics hold the smallest ``metric`` (the largest
        under ``minimize=False``).  ``metric`` is a numeric
        :class:`~rietx.schemas.results.Statistics` field; any other name is
        refused, because no node carries it and the answer would read as
        "nothing scored yet" (WP-2302)."""
        from ..schemas.results import Statistics

        check_choice("metric", metric, tuple(
            name for name, field in Statistics.model_fields.items()
            if field.annotation in (float, int, float | None)))
        scored = [n for n in self.nodes.values()
                  if n.metrics.statistics is not None
                  and getattr(n.metrics.statistics, metric, None) is not None]
        if not scored:
            raise ValueError("no node carries statistics yet")
        return (min if minimize else max)(
            scored, key=lambda n: getattr(n.metrics.statistics, metric))

    def compare(self, node_ids: Sequence[str]) -> list[dict]:
        """A flat metric table for the given nodes — for humans and for agents."""
        rows = []
        for key in node_ids:
            node = self[key]
            stats = node.metrics.statistics
            rows.append({
                "id": node.id,
                "label": node.label,
                "action": f"{node.action.kind}:{node.action.name}".rstrip(":"),
                "status": node.metrics.status,
                "n_free": stats.n_free_parameters if stats else None,
                "rwp": stats.rwp if stats else None,
                "gof": stats.gof if stats else None,
                "chi2": stats.chi2 if stats else None,
            })
        return rows

    def diff(self, a: str, b: str, *, rtol: float = 1e-12) -> dict[str, tuple[float, float]]:
        """Parameter values that differ between two nodes."""
        va, vb = self._values(self[a]), self._values(self[b])
        out: dict[str, tuple[float, float]] = {}
        for path in sorted(set(va) | set(vb)):
            x, y = va.get(path), vb.get(path)
            if x is None or y is None or abs(x - y) > rtol * max(1.0, abs(x), abs(y)):
                out[path] = (x, y)  # type: ignore[assignment]
        return out

    def _fit_behind(self, node_id: str) -> HistoryNode | None:
        """The fitted node whose values ``node_id`` still holds, itself included.

        A fit's node records its statistics and an edit's records none.  Freeing,
        holding or tying a parameter leaves every value, so the fit before it
        still describes the model.  ``None`` where a value moved since, where
        the model was replaced or merged, and before any fit.
        """
        node = self[node_id]
        while node.metrics.statistics is None:
            if node.parent is None or node.action.kind in NEW_MODEL_KINDS:
                return None
            node = self[node.parent]
        return None if node.id != node_id and self.diff(node.id, node_id) else node

    @staticmethod
    def _values(node: HistoryNode) -> dict[str, float]:
        from ..params.vector import VAR_PREFIX, ParameterTable

        table = ParameterTable(node.state.structure, node.state.instrument,
                               recorded=True)
        values = {e.path: e.value for e in table.entries}
        # a named variable (WP-1119) has no model field, so a table built from
        # the structure and instrument alone has no row for it; its value is on
        # the state, and without this a diff of two nodes a variable moved
        # between reports its dependents and never the quantity that moved them
        values.update({f"{VAR_PREFIX}{name}": prm.value
                       for name, prm in node.state.variables.items()})
        return values

    # -- rendering ------------------------------------------------------
    def summary(self) -> str:
        """The tree with Rwp per node; ``*`` marks HEAD.

        Indentation marks a fork, never a step: a node with one child is
        followed by that child in the same column, as ``git log --graph``
        draws a straight history.  Indenting every child put a 40-stage chain
        40 levels deep and made the text wider than the screen (WP-1545).
        """
        head = self.head
        children = self._children_by_node()
        lines = [f"{self.header.tree_id}  {len(self.order)} nodes"
                 f"  data={self.header.data_source or self.header.data_fingerprint[:8]}"]

        def line(node: HistoryNode, prefix: str) -> str:
            mark = "*" if node.id == head else " "
            rwp = node.rwp
            stat = f"Rwp {rwp:.4f}" if rwp is not None else "—"
            name = f"{node.action.kind}:{node.action.name}".rstrip(":")
            tags = [k for k, v in self.refs.items() if v == node.id and k != HEAD]
            tag = f"  [{', '.join(sorted(tags))}]" if tags else ""
            return f"{prefix}{mark}{node.id}  {name:<22} {stat}{tag}"

        def render(node: HistoryNode, first: str, rest: str) -> None:
            # a chain is a loop rather than a recursion, so its length is not
            # bounded by the interpreter's stack
            lines.append(line(node, first))
            kids = children.get(node.id, [])
            while len(kids) == 1:
                node = kids[0]
                lines.append(line(node, rest))
                kids = children.get(node.id, [])
            for i, kid in enumerate(kids):
                last = i == len(kids) - 1
                render(kid, rest + ("└─ " if last else "├─ "),
                       rest + ("   " if last else "│  "))

        root = self.root
        if root is not None:
            render(root, "", "")
        return "\n".join(lines)

    def to_mermaid(self) -> str:
        lines = ["graph TD"]
        for nid in self.order:
            node = self.nodes[nid]
            rwp = node.rwp
            stat = f"<br/>Rwp {rwp:.4f}" if rwp is not None else ""
            name = f"{node.action.kind}:{node.action.name}".rstrip(":")
            lines.append(f'    {nid}["{nid}<br/>{name}{stat}"]')
            for parent in node.parents:
                lines.append(f"    {parent} --> {nid}")
        return "\n".join(lines)

    # -- persistence ----------------------------------------------------
    def records(self) -> list[HistoryRecord]:
        recs = [HistoryRecord(record="header", header=self.header)]
        recs += [HistoryRecord(record="node", node=self.nodes[n]) for n in self.order]
        if self.refs:
            recs.append(HistoryRecord(record="annotation", annotation=Annotation(
                node_id=self.refs.get(HEAD, ""), refs=dict(self.refs))))
        return recs

    def save(self, path: str | Path) -> None:
        if self.path is not None and Path(path) == self.path:
            with self._turn():
                self._check_writer()
                if self._end.torn:      # the rewrite below would drop it
                    set_aside(self.path, self._end.torn)
                write_records(path, self.records())
        else:
            write_records(path, self.records())
        self.path = Path(path)
        self._end = LogEnd(size=self.path.stat().st_size)
