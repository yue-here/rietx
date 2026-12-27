"""How a dot-path names an atom: the one place that spells it and reads it back.

An atom's parameters sit under ``phases.<phase>.atoms.<atom>.``.  Every path
that names one is built here and read back here, so what stands for
``<atom>`` is decided once (WP-2140): the atom's label, unique in its phase
and never all digits, so ``phases.0.atoms.O1.biso`` names one atom whatever
is added, removed or reordered beside it.  ``tests/test_atom_paths.py`` fails
on a second spelling anywhere in ``src``.

Until schema 0.64 the segment was the atom's place in ``Phase.atoms``.  A
stored document is read into labels (``schemas/migrate.py``), and a place a
caller writes is refused with the label's path (:func:`refuse_numbered`).

**A builder takes the atom list and the place, never the place alone**, since
only the list turns one into the other.  It holds a phase's atoms, or their
labels, or their JSON objects.

**A compiled model stays on places.**  It holds each phase's :func:`bases`,
built once where a stage compiles, and reads a value at ``bases[j] + ".x"``.

Private, and importing nothing from the package, so ``schemas`` can use it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from fnmatch import fnmatchcase
from typing import NamedTuple

#: What an atom's segment may hold, as regex text for a caller's own pattern:
#: the alphabet of an atom label (``schemas.structure.LABEL_ALLOWED_CHARACTERS``).
SEGMENT = r"[A-Za-z0-9_]+"

#: An atom's base, ``phases.0.atoms.O1``, as regex text with no group in it.
BASE = rf"phases\.\d+\.atoms\.{SEGMENT}"

_ATOM = re.compile(rf"(phases\.(\d+)\.atoms\.({SEGMENT}))(?:\.(.+))?")


class AtomPath(NamedTuple):
    """A path naming an atom, taken apart: ``base`` is ``phases.0.atoms.O1``,
    ``atom`` its last segment as text, and ``rest`` what follows (``""`` for
    the atom itself)."""

    base: str
    phase: int
    atom: str
    rest: str


def _label(atom) -> str:
    if isinstance(atom, str):
        return atom
    return atom["label"] if isinstance(atom, dict) else atom.label


def segment(atoms: Sequence, j: int) -> str:
    """What stands for ``atoms[j]`` in a path: its label."""
    return _label(atoms[j])


def place(atom: str, atoms: Sequence) -> int | None:
    """The place in ``atoms`` that ``atom``, a path's segment, names."""
    return next((j for j, a in enumerate(atoms) if _label(a) == atom), None)


def place_as_saved(atom: str, atoms: Sequence) -> int | None:
    """:func:`place` for an answer saved before schema 0.64 too, whose paths
    keep the place they were written with (a ``SeriesResult``'s rows)."""
    if atom.isdecimal():
        return int(atom) if int(atom) < len(atoms) else None
    return place(atom, atoms)


def as_saved(path: str, phases: Sequence) -> str:
    """``path`` as an answer saved before schema 0.64 spells it, by place."""
    if (at := split(path)) is None or (j := place(at.atom, phases[at.phase].atoms)) is None:
        return path
    head = f"phases.{at.phase}.atoms.{j}"
    return f"{head}.{at.rest}" if at.rest else head


def local(atoms: Sequence, j: int) -> str:
    """``atoms.O1``: the path of ``atoms[j]`` as its own phase spells it."""
    return f"atoms.{segment(atoms, j)}"


def under(prefix: str, atoms: Sequence, j: int) -> str:
    """The path of ``atoms[j]`` under ``prefix``, its phase's own path."""
    return f"{prefix}.{local(atoms, j)}"


def base(phase: int, atoms: Sequence, j: int) -> str:
    """``phases.0.atoms.O1``: what every path of ``atoms[j]`` starts with."""
    return under(f"phases.{phase}", atoms, j)


def bases(phase: int, atoms: Sequence) -> tuple[str, ...]:
    """:func:`base` of every atom of a phase, in the list's order."""
    return tuple(base(phase, atoms, j) for j in range(len(atoms)))


def split(path: str) -> AtomPath | None:
    """``path`` taken apart, or ``None`` where it names no one atom, which a
    glob over the atoms does not."""
    m = _ATOM.fullmatch(path)
    return None if m is None else AtomPath(m[1], int(m[2]), m[3], m[4] or "")


def head(glob: str) -> str | None:
    """``phases.0.atoms.O1`` where ``glob``, a path or a pattern, names that one
    atom outright, or ``None``: ``phases.0.atoms.O1.dof.*`` does and
    ``phases.*.atoms.O1.biso`` does not.  A joint fit's scope
    (``pattern.0.``) in front is read past."""
    m = re.match(rf"(?:pattern\.\d+\.)?({BASE})\.", glob)
    return None if m is None else m[1]


#: a phase's or an atom's segment in a glob, with everything before it
_PICK = re.compile(r"(?:^|\.)(?:phases|atoms)\.([^.]+)(?=\.)")


def picked(glob: str) -> list[str]:
    """The parts of ``glob`` that pick phases or atoms, each as a pattern.

    ``phases.*.atoms.Fe*.biso`` picks atoms, ``phases.*.atoms.Fe*.*``, and
    ``phases.1.cell.*`` picks a phase, ``phases.1.*``.  A segment of nothing but
    ``*`` and ``?`` takes whatever is there and picks nothing.  A part that
    matches no path names a phase or an atom the model lacks.  A joint fit's scope
    (``pattern.0.``) in front is left off, since a shared row has no scoped name.
    """
    glob = re.sub(r"^pattern\.[^.]+\.", "", glob)
    return [f"{glob[:m.end()]}.*" for m in _PICK.finditer(glob) if m[1].strip("*?")]


def missing(glob: str, known: Iterable[str]) -> bool:
    """Whether ``glob`` picks a phase or an atom that no path in ``known`` has."""
    return any(not any(fnmatchcase(p, part) for p in known) for part in picked(glob))


def locate(path: str, phases: Sequence) -> tuple[int, int] | None:
    """The (phase, place) of the atom ``path`` names in ``phases``, or
    ``None`` where it names none of theirs."""
    at = split(path)
    if at is None or at.phase >= len(phases):
        return None
    j = place(at.atom, phases[at.phase].atoms)
    return None if j is None else (at.phase, j)


#: An atom named by its place, ``atoms.3``, in a path or a glob: the spelling
#: before schema 0.64, and no label, since a label is never all digits.
_NUMBERED = re.compile(r"(?:(?<=\.)|^)atoms\.(\d+)(?=\.|$)")


def is_numbered(glob: str) -> bool:
    """Whether ``glob``, a path or a pattern, names an atom by its place."""
    return _NUMBERED.search(glob) is not None


def on_labels(glob: str, phases: Sequence) -> list[str]:
    """``glob`` with the atom it numbers named by its label, once per phase it
    reaches.  Empty where ``glob`` numbers no atom, or one no phase has.

    ``phases`` holds each phase, or each phase's atoms.
    """
    m = _NUMBERED.search(glob)
    if m is None:
        return []
    scope, _, before = glob[:m.start()].rpartition("phases.")
    before = before.rstrip(".")
    out = []
    for i, phase in enumerate(phases):
        atoms = getattr(phase, "atoms", phase)
        if int(m[1]) < len(atoms) and fnmatchcase(str(i), before or "*"):
            out.append(f"{scope}phases.{i}.{local(atoms, int(m[1]))}{glob[m.end():]}")
    return out


def refusal(globs: Iterable[str], phases: Sequence, *, past_end: bool = True) -> str | None:
    """Why ``globs`` are refused where one names an atom by its place (WP-2140).

    The message gives the path to write.  ``past_end=False`` passes a number no
    phase has an atom for, which a plan reports as any path its model lacks.
    """
    said = []
    for glob in dict.fromkeys(globs):
        if not is_numbered(glob):
            continue
        if now := on_labels(glob, phases):
            said.append(f"{glob!r} is now {' and '.join(map(repr, now))}")
        elif past_end:
            said.append(f"{glob!r} numbers an atom this model does not have")
    if not said:
        return None
    return ("a parameter path names an atom by its label, not by its place in the "
            f"list: {'; '.join(said)}")


def refuse_numbered(globs: Iterable[str], phases: Sequence, *, past_end: bool = True) -> None:
    """Raise ``ValueError`` with :func:`refusal`'s message, where it has one."""
    if (message := refusal(globs, phases, past_end=past_end)) is not None:
        raise ValueError(message)
