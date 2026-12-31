"""A stored restraint's image number, read as a CIF symmetry code (WP-2435).

Up to release 1.15 a restraint named the symmetry image of an atom by
``op_index``, a place in the list of operations that give *that atom* its
separate images (:func:`~.symmetry.site_orbit`): all of the group's on a
general position, the first of each coset of the stabiliser on a special one.
Today it is a code counted in the group's own list, so a stored number is
translated through the list it counted.

**Which list that was** is read from the document and never guessed.  A fit
that carried an atom onto a special position went on counting the longer list
(``SITE_MULTIPLICITY_KEPT``), so on a special position a number can have two
readings:

* **both give one operation**: that one.
* **the step before holds the same restraint**: it is the same contact, so that
  step's code (:func:`settle`).  On a general position that code is exact.  A
  restraint is the same one where the step begins with the whole list of the
  step before, in its order, and the restraint has the length or angle it had
  there (:data:`_MEANT`).  Rows built again after a landing can repeat an
  old row's number and mean another image, and they never keep the old list
  whole: a build lists each contact once, where the old list held an atom
  beside the position and its twin.  A restraint typed again for another
  contact can repeat the number in its old place, and its length or angle
  tells.  One retuned since the landing reads the same way, so it keeps both
  codes too.  One typed again with the same length or angle is the same text
  as the old one and reads as it, and so does a plane, which has neither.
  Two parents that differ leave both codes.
* **no step before has the atom on a longer list or beside the position, and it
  sits exactly on it**: no fit put it there, since a fit stops beside a position
  and stores where it stopped.  Its own list.
* **otherwise** the file cannot say.  Both codes are kept, joined
  (:func:`rietx._symcode.either`), the first from the longer list, and the
  reader names the restraint.

A structure saved on its own has no steps, so nothing can settle it later.  It
opens on the image an earlier release fitted from the same file and warns
(:func:`on_codes`).
"""

from __future__ import annotations

import functools
from collections.abc import Sequence
from typing import Any

import numpy as np

from .. import _symcode
from ..schemas.structure import (
    Phase,
    Restraint,
    restraint_atoms,
    restraint_images,
    restraint_with_images,
)
from .symmetry import _group_arrays, group_key, resolve_group, site_orbit

#: The fields that say which contact a restraint was written for, beside its
#: atoms and its images: the length or angle it was given.  ``sigma`` and
#: ``weight`` say how hard it pulls, whichever contact it is.
_MEANT = ("target", "target_deg", "min_distance", "max_distance")


def _meant(r: Restraint) -> tuple[float | None, ...]:
    """The length or angle ``r`` was given, by field.

    Read from the instance's own values, since asking a model for a field it
    lacks is slow, and a history asks this of every restraint of every step.
    """
    held = vars(r)
    return tuple(held.get(field) for field in _MEANT)


def _group_of(phase: Phase):
    """The phase's group, or ``None`` where it resolves to none, which the
    parameter table refuses and a stored document opens with."""
    try:
        return resolve_group(phase.space_group, phase.symmetry_operations)
    except (ValueError, RuntimeError):
        return None


def _split(phase: Phase, label: str) -> tuple[tuple[int, ...], bool]:
    """The operations giving atom ``label`` its separate images, by their place
    in the group's list, and whether it sits exactly where it was read to sit."""
    atom = next(a for a in phase.atoms if a.label == label)
    ops = phase.symmetry_operations
    return _split_at(phase.space_group, None if ops is None else tuple(ops),
                     atom.x.value, atom.y.value, atom.z.value)


@functools.lru_cache(maxsize=4096)
def _split_at(space_group: str, operations: tuple[str, ...] | None,
              x: float, y: float, z: float) -> tuple[tuple[int, ...], bool]:
    """:func:`_split` by what it depends on.  A history asks it of the same few
    sites for every restraint of every step."""
    orbit = site_orbit(resolve_group(space_group, operations),
                       np.array([x, y, z], dtype=np.float64))
    return tuple(int(m) for m in orbit.ops), orbit.shift == 0.0


def _said(op: int, shift, lists: Sequence[tuple[int, ...]]) -> str:
    """The code of number ``op``, or each it has where ``lists`` disagree.

    A number past every list was compiled by no release; it is read in the
    group's list, and past that one stays a code that names no operation.
    """
    ordered = sorted(set(lists), key=len, reverse=True)
    ops = list(dict.fromkeys(ops[op] for ops in ordered if 0 <= op < len(ops)))
    return _symcode.either([_symcode.write_held(m, shift) for m in ops or [op]])


def on_codes(phase: Phase, k: int, images, *, stored: bool) -> tuple[Restraint, list[str]]:
    """Restraint ``k`` of ``phase``, its stored image numbers written as codes,
    and a sentence for each image the file left open and this read chose.

    ``images`` is what ``schemas.structure._old_images`` read.  In a
    ``stored`` history every number with two readings keeps both, for
    :func:`settle` to decide, and nothing is chosen.  A structure read alone has
    no step before it, so it takes the image a release fitted from the same
    file.  A number counts the atom's own list, as release 1.15 counted it.  A shift
    with no operation is the nearest image, as releases up to 1.14 read it; 1.15
    refused such a file.
    """
    r = phase.restraints[k]
    group = _group_of(phase)
    rot, tran = _group_arrays(group_key(group))[1:] if group is not None else ((), ())
    every = tuple(range(len(rot)))
    labels = [a.label for a in phase.atoms]
    codes: dict[tuple[str, int | None], str | None] = {}
    chosen: list[str] = []
    same = next((m for m in every if np.array_equal(rot[m], np.eye(3))
                 and not tran[m].any()), None)
    for field, entry, op, shift in images:
        name = field if entry is None else f"{field}[{entry}]"
        if op is None and entry == 0:      # the atom as stored, plus its shift
            op = same
            codes[field, entry] = _symcode.write_held(op, shift)
            continue
        if op is None:
            codes[field, entry] = _symcode.write_held(None, shift) if stored else None
            if not stored:
                moved = None if same is None else _symcode.write(same, shift)
                chosen.append(
                    f"{name}: a stored shift of ({','.join(map(str, shift))}) cells names no "
                    "operation. It was read as the nearest image, as releases up to 1.14 "
                    "read it" + (f"; {moved!r} is the atom moved by that shift" if moved else ""))
            continue
        label = _imaged_atom(r, field, entry)
        lists = [every]
        if every and labels.count(label) == 1:   # otherwise the phase refuses the label
            own, exact = _split(phase, label)
            lists = [own] if exact and not stored else [own, every]
        said = _said(op, shift, lists)
        if not stored and _symcode.two_readings(said):
            both, said = _symcode.readings(said), _said(op, shift, [own])
            chosen.append(f"{name}: a stored number could mean "
                          f"{' or '.join(map(repr, both))}. It was read as {said!r}, as "
                          "release 1.15 read it")
        codes[field, entry] = said
    return restraint_with_images(r, codes), chosen


def _imaged_atom(r: Restraint, field: str, entry: int | None) -> str:
    return (r.atoms[entry] if entry is not None
            else getattr(r, field.replace("symmetry_", "atom_")))


def settle(steps: Sequence[Any]) -> None:
    """Decide each number a history's ``steps`` hold with two readings, in place.

    ``steps`` are ``HistoryNode`` objects, each after its parents.  See the
    module docstring for the rule.
    """
    from .twins import _matched_atoms, _phase_pairs

    if not any(ph._images_from_numbers for item in steps
               for ph in item.state.structure.phases):
        return
    by_id = {item.id: item for item in steps}

    def same(old, new) -> dict[int, tuple[int, dict[str, str]]]:
        """``{phase index in new: (its index in old, {its label: the label here})}``."""
        return {i: (io, {old.phases[io].atoms[a].label: new.phases[i].atoms[b].label
                         for a, b in _matched_atoms(old, io, new, i, placed=False)})
                for io, i in _phase_pairs(old, new, placed=False, recorded=True)}

    # read before a code is written, since a renamed phase is told by all it holds
    came = {(parent, item.id): same(by_id[parent].state.structure, item.state.structure)
            for item in steps for parent in item.parents if parent in by_id}

    def before(item, ip: int) -> list[tuple[Any, int, dict[str, str]]]:
        """Each parent's (step, phase index, {its label: the label here}), the
        same phase in the same group."""
        out = []
        for parent in item.parents:
            io, labels = came.get((parent, item.id), {}).get(ip, (None, {}))
            if io is None:
                continue
            po, pn = by_id[parent].state.structure.phases[io], item.state.structure.phases[ip]
            if (po.space_group, po.symmetry_operations) == (pn.space_group, pn.symmetry_operations):
                out.append((by_id[parent], io, labels))
        return out

    def rows(phase: Phase, now: dict[str, str] | None = None) -> list[tuple[int, tuple]]:
        """Each restraint's place and what its document said of its atoms and
        images, atoms as ``now`` and less the rows on an atom ``now`` lacks."""
        out = []
        for k, r in enumerate(phase.restraints):
            on = [label if now is None else now.get(label) for _, label in restraint_atoms(r)]
            if None not in on:
                out.append((k, (type(r).__name__, tuple(on),
                                tuple(phase._images_from_numbers.get(k, ())))))
        return out

    def kept(item, ip: int) -> dict[tuple[int, str, int | None], list[str]]:
        """The codes of the step before, by the restraint, field and entry here,
        from each parent whose whole list this step begins with, less each
        restraint given another length or angle since."""
        out: dict[tuple[int, str, int | None], list[str]] = {}
        phase = item.state.structure.phases[ip]
        here = rows(phase)
        for step, io, now in before(item, ip):
            old = step.state.structure.phases[io]
            was = rows(old, now)
            if [said for _, said in was] != [said for _, said in here[:len(was)]]:
                continue
            for (ko, _), (k, _) in zip(was, here, strict=False):
                if _meant(old.restraints[ko]) != _meant(phase.restraints[k]):
                    continue
                for field, entry, _, code in restraint_images(old.restraints[ko]):
                    out.setdefault((k, field, entry), []).append(code)
        return out

    def lists_before(item, ip: int, label: str,
                     every: tuple[int, ...]) -> list[tuple[int, ...]]:
        """The atom's list in every step this one came from, and the group's,
        ``every``, where one had it beside the position: a fit may have put it
        there before the history began."""
        out, seen, ask = [], set(), [(item, ip, label)]
        while ask:
            at, i, name = ask.pop()
            for step, io, now in before(at, i):
                was = next((old for old, new in now.items() if new == name), None)
                if was is None or (step.id, io, was) in seen:
                    continue
                seen.add((step.id, io, was))
                old = step.state.structure.phases[io]
                own, exact = _split(old, was)
                out.extend([own] if exact else [own, every])
                ask.append((step, io, was))
        return out

    for item in steps:
        for ip, phase in enumerate(item.state.structure.phases):
            if not phase._images_from_numbers:
                continue
            group = _group_of(phase)
            if group is None:
                continue
            every = tuple(range(len(_group_arrays(group_key(group))[1])))
            labels = [a.label for a in phase.atoms]
            carried: dict[tuple[int, str, int | None], list[str]] | None = None
            for k, images in phase._images_from_numbers.items():
                r = phase.restraints[k]
                codes: dict[tuple[str, int | None], str] = {}
                for field, entry, op, shift in images:
                    label = _imaged_atom(r, field, entry)
                    if op is None or labels.count(label) != 1:
                        continue
                    own, exact = _split(phase, label)
                    if own == every:
                        continue           # a general position counts the group's list
                    if carried is None:
                        carried = kept(item, ip)
                    codes[field, entry] = (
                        _symcode.either(carried[k, field, entry])
                        if (k, field, entry) in carried else
                        _said(op, shift, [own, *lists_before(item, ip, label, every),
                                          *([] if exact else [every])]))
                if codes:
                    phase.restraints[k] = restraint_with_images(r, codes)

    for item in steps:                     # read once; the codes are the record
        for phase in item.state.structure.phases:
            phase._images_from_numbers = {}
