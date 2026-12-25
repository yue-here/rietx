"""How a dot-path names an atom: the one place that spells it and reads it back.

An atom's parameters sit under ``phases.<phase>.atoms.<atom>.``.  Every path
that names one is built here and read back here, so what stands for
``<atom>`` is decided once (WP-2140).  Today it is the atom's place in
``Phase.atoms``.  ``tests/test_atom_paths.py`` fails on a second spelling
anywhere in ``src``.

**A builder takes the atom list and the place, never the place alone.**  A
label is unique within its phase and a place is not a label, so only the list
turns one into the other.  It holds a phase's atoms, or their labels.

**A compiled model stays on places.**  It holds each phase's :func:`bases`,
built once where a stage compiles, and reads a value at ``bases[j] + ".x"``.

Private, and importing nothing from the package, so ``schemas`` can use it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

#: What an atom's segment may hold, as regex text for a caller's own pattern:
#: the alphabet of an atom label (``schemas.structure.LABEL_ALLOWED_CHARACTERS``),
#: which the digits of a place are part of.
SEGMENT = r"[A-Za-z0-9_]+"

#: An atom's base, ``phases.0.atoms.3``, as regex text with no group in it.
BASE = rf"phases\.\d+\.atoms\.{SEGMENT}"

_ATOM = re.compile(rf"(phases\.(\d+)\.atoms\.({SEGMENT}))(?:\.(.+))?")


class AtomPath(NamedTuple):
    """A path naming an atom, taken apart: ``base`` is ``phases.0.atoms.3``,
    ``atom`` its last segment as text, and ``rest`` what follows (``""`` for
    the atom itself)."""

    base: str
    phase: int
    atom: str
    rest: str


def segment(atoms: Sequence, j: int) -> str:
    """What stands for ``atoms[j]`` in a path."""
    return str(range(len(atoms))[j])


def place(atom: str, atoms: Sequence) -> int | None:
    """The place in ``atoms`` that ``atom``, a path's segment, names."""
    if not atom.isdecimal():
        return None
    j = int(atom)
    return j if j < len(atoms) else None


def local(atoms: Sequence, j: int) -> str:
    """``atoms.3``: the path of ``atoms[j]`` as its own phase spells it."""
    return f"atoms.{segment(atoms, j)}"


def under(prefix: str, atoms: Sequence, j: int) -> str:
    """The path of ``atoms[j]`` under ``prefix``, its phase's own path."""
    return f"{prefix}.{local(atoms, j)}"


def base(phase: int, atoms: Sequence, j: int) -> str:
    """``phases.0.atoms.3``: what every path of ``atoms[j]`` starts with."""
    return under(f"phases.{phase}", atoms, j)


def bases(phase: int, atoms: Sequence) -> tuple[str, ...]:
    """:func:`base` of every atom of a phase, in the list's order."""
    return tuple(base(phase, atoms, j) for j in range(len(atoms)))


def split(path: str) -> AtomPath | None:
    """``path`` taken apart, or ``None`` where it names no one atom, which a
    glob over the atoms does not."""
    m = _ATOM.fullmatch(path)
    return None if m is None else AtomPath(m[1], int(m[2]), m[3], m[4] or "")


def locate(path: str, phases: Sequence) -> tuple[int, int] | None:
    """The (phase, place) of the atom ``path`` names in ``phases``, or
    ``None`` where it names none of theirs."""
    at = split(path)
    if at is None or at.phase >= len(phases):
        return None
    j = place(at.atom, phases[at.phase].atoms)
    return None if j is None else (at.phase, j)
