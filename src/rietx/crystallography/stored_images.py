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

**A fit may have counted another list** than the one its restraint's number was
written in, and then it pulled another contact (issue #2719).  Which list a fit
counted follows from the release that ran it, so :func:`settle` also returns
each restraint a saved fit held at an image it was not written for
(:class:`OtherImage`).

A structure saved on its own has no steps, so nothing can settle it later.  It
opens on the image an earlier release fitted from the same file
(:func:`on_codes`) and warns, with what the restraint measures at each image it
could mean (:func:`open_line`).
"""

from __future__ import annotations

import functools
from collections.abc import Collection, Mapping, Sequence
from typing import Any, NamedTuple

import numpy as np

from .. import _symcode
from ..schemas.migrate import schema_key
from ..schemas.structure import (
    _RESTRAINT_KIND,
    AngleRestraint,
    BondRestraint,
    Phase,
    PlanarityRestraint,
    Restraint,
    Structure,
    TorsionRestraint,
    restraint_atoms,
    restraint_images,
    restraint_with_images,
)
from .symmetry import _group_arrays, group_key, resolve_group, site_orbit

#: The first schema whose fits counted a site's images once a call (release
#: 1.11, WP-2052), where each stage had counted them afresh.  A development
#: build already stamped 0.60 before WP-2052 reads as the release.
_ONCE_A_CALL = "0.60"
#: The first whose calls keep the count of the fit before them while the site
#: stands where that fit left it (release 1.15, WP-2418).
_KEPT_BETWEEN_CALLS = "0.64"

#: What releases 1.11 to 1.14 recorded on a stage of a plan with more to come,
#: and the name of the stage a plan added at its end.  Literals, since a stored
#: file keeps them whatever ``schemas.plan`` and ``strategy.staged`` say later.
_PLAN_FTOL = 1e-6
_CLOSING_STAGE = "closing"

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


class OpenImage(NamedTuple):
    """One image a structure saved alone does not state."""

    field: str
    entry: int | None
    #: the codes it could mean, ``None`` for the nearest image
    codes: tuple[str | None, ...]
    #: the one it was read as
    read: str | None
    #: the stored shift that names no operation, where that is what is open
    shift: tuple[int, ...] | None = None


def on_codes(phase: Phase, k: int, images, *, stored: bool) -> tuple[Restraint, list[OpenImage]]:
    """Restraint ``k`` of ``phase``, its stored image numbers written as codes,
    and each image the file left open and this read chose.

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
    chosen: list[OpenImage] = []
    same = next((m for m in every if np.array_equal(rot[m], np.eye(3))
                 and not tran[m].any()), None)
    for field, entry, op, shift in images:
        if op is None and entry == 0:      # the atom as stored, plus its shift
            op = same
            codes[field, entry] = _symcode.write_held(op, shift)
            continue
        if op is None:
            codes[field, entry] = _symcode.write_held(None, shift) if stored else None
            if not stored:
                moved = None if same is None else _symcode.write(same, shift)
                chosen.append(OpenImage(field, entry, (None, *([moved] if moved else [])),
                                        None, tuple(shift)))
            continue
        label = _imaged_atom(r, field, entry)
        lists = [every]
        if every and labels.count(label) == 1:   # otherwise the phase refuses the label
            own, exact = _split(phase, label)
            lists = [own] if exact and not stored else [own, every]
        said = _said(op, shift, lists)
        if not stored and _symcode.two_readings(said):
            both, said = _symcode.readings(said), _said(op, shift, [own])
            chosen.append(OpenImage(field, entry, tuple(both), said))
        codes[field, entry] = said
    return restraint_with_images(r, codes), chosen


def _said_value(value: float | None, unit: str, places: int) -> str:
    """A value as the warning gives it.  Degrees are rounded before they are
    wrapped, so that none reads as -180 or -0."""
    if value is None:
        return "not measured"
    if unit == "°":
        from ..model.restraints import wrap_degrees

        value = wrap_degrees(round(value, places))
    return f"{value:.{places}f}{unit}"


def open_line(phase: Phase, k: int, chosen: Sequence[OpenImage], sites) -> str:
    """The warning's line for restraint ``k`` of ``phase``: what it measures at
    each image in ``chosen``, beside the restraint's target where it has one.

    ``sites`` is the phase's orbit split, ``None`` where its group resolves to
    none and nothing can be measured.  The values are shown and nothing is
    chosen by them: a restraint can be met at a copy it was not written for.
    """
    from ..model.restraints import contact_value

    r = phase.restraints[k]
    unit, places = ("°", 1) if isinstance(r, (AngleRestraint, TorsionRestraint)) else (" Å", 3)

    said = functools.partial(_said_value, unit=unit, places=places)
    parts = []
    for image in chosen:
        name = image.field if image.entry is None else f"{image.field}[{image.entry}]"
        at = []
        for code in image.codes:
            one = restraint_with_images(r, {(image.field, image.entry): code})
            value = None if sites is None else contact_value(phase, one, sites)
            at.append(f"{'nearest image' if code is None else repr(code)} {said(value)}")
        why = ""
        if image.shift is not None:
            moved = image.codes[1:]
            why = (f" (a stored shift of ({','.join(map(str, image.shift))}) cells names no operation"
                   + (f", and {moved[0]!r} is the atom moved by it" if moved else "") + ")")
        read = "the nearest image" if image.read is None else repr(image.read)
        parts.append(f"{name} {' or '.join(at)}{why}, read as {read}")

    head = (f"restraint {k} ({_RESTRAINT_KIND[type(r).__name__]} on "
            f"{', '.join(label for _, label in restraint_atoms(r))})")
    if isinstance(r, BondRestraint):
        head += f", target {said(r.target)}"
    elif isinstance(r, (AngleRestraint, TorsionRestraint)):
        head += f", target {said(r.target_deg)}"
    elif isinstance(r, PlanarityRestraint):
        head += ", largest distance of an atom from the plane"
    if len(chosen) > 1:
        head += ", each image with the others as read"
    if sites is None:
        head += ", nothing measured, since the space group does not resolve"
    return f"{head}: {'; '.join(parts)}"


def _imaged_atom(r: Restraint, field: str, entry: int | None) -> str:
    return (r.atoms[entry] if entry is not None
            else getattr(r, field.replace("symmetry_", "atom_")))


class OtherImage(NamedTuple):
    """How a saved fit counted one restraint at an image it was not written for."""

    #: the code of each image the fit counted, by the restraint's field and entry
    codes: Mapping[tuple[str, int | None], str]
    #: ``False`` where the file does not say whether the fit counted afresh
    sure: bool


def phases_before(old: Structure, new: Structure) -> dict[int, tuple[int, dict[str, str]]]:
    """Each phase of ``new`` that the step before, ``old``, holds in the same
    group: its index there and {its label there: the label here}."""
    from .twins import _matched_atoms, _phase_pairs

    out = {}
    for io, i in _phase_pairs(old, new, placed=False, recorded=True):
        po, pn = old.phases[io], new.phases[i]
        if (po.space_group, po.symmetry_operations) == (pn.space_group, pn.symmetry_operations):
            out[i] = io, {po.atoms[a].label: pn.atoms[b].label
                          for a, b in _matched_atoms(old, io, new, i, placed=False)}
    return out


def settle(steps: Sequence[Any], written: str, accepted: Collection[str] = ()
           ) -> dict[str, dict[tuple[int, int], OtherImage]]:
    """Decide each number a history's ``steps`` hold with two readings, in place.

    ``steps`` are ``HistoryNode`` objects, each after its parents, and
    ``written`` is the schema of a step that states none.  ``accepted`` holds
    the id of each step a call's accepted answer is noted on, which ends that
    call.  See the module docstring for the rule.  Returns, by the id of each
    saved fit, the restraints whose images it counted elsewhere than they were
    written for, by phase and place.
    """
    if not any(ph._images_from_numbers for item in steps
               for ph in item.state.structure.phases):
        return {}
    by_id = {item.id: item for item in steps}

    # read before a code is written, since a renamed phase is told by all it holds
    came = {(parent, item.id): phases_before(by_id[parent].state.structure, item.state.structure)
            for item in steps for parent in item.parents if parent in by_id}

    def before(at: str, ip: int) -> list[tuple[Any, int, dict[str, str]]]:
        """Each parent's (step, phase index, {its label: the label here}), the
        same phase in the same group."""
        return [(by_id[parent], *came[parent, at][ip]) for parent in by_id[at].parents
                if ip in came.get((parent, at), {})]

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
        for step, io, now in before(item.id, ip):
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
            for step, io, now in before(at.id, i):
                was = next((old for old, new in now.items() if new == name), None)
                if was is None or (step.id, io, was) in seen:
                    continue
                seen.add((step.id, io, was))
                old = step.state.structure.phases[io]
                own, exact = _split(old, was)
                out.extend([own] if exact else [own, every])
                ask.append((step, io, was))
        return out

    def source(at: tuple[str, int, str]) -> tuple[str, int, str] | None:
        """Atom ``at`` = (step, phase index, label) in the step before, or
        ``None`` where there are two, or the phase or its group is another."""
        item, ip, label = by_id[at[0]], at[1], at[2]
        if len(item.parents) != 1:
            return None
        return next(((step.id, io, old) for step, io, now in before(item.id, ip)
                     for old, new in now.items() if new == label), None)

    def site(at: tuple[str, int, str]) -> tuple[float, ...]:
        atom = next(a for a in by_id[at[0]].state.structure.phases[at[1]].atoms
                    if a.label == at[2])
        return atom.x.value, atom.y.value, atom.z.value, atom.occ.value

    lists: dict[tuple[str, int, str], tuple[tuple[int, ...], bool] | None] = {}

    def counted(at: tuple[str, int, str]) -> tuple[tuple[int, ...], bool] | None:
        """The operations saved fit ``at`` = (step, phase index, label) counted
        the atom's images by, and whether the file settles it.

        The atom's own list where the fit started, or a longer one it kept from
        the fit before, by the rule of the release that ran it
        (:data:`_ONCE_A_CALL`, :data:`_KEPT_BETWEEN_CALLS`).  Between those two
        it matters whether two stages on end were one call.  They were two where
        the first ends a call whose answer was accepted (``accepted``, noted
        from 1.13), or is a plan's closing stage.  They were one where the first ran as a stage of a plan with
        more to come: such a stage records the plan's looser tolerance
        (:data:`_PLAN_FTOL`) or windows sized for a refit (``movement_slack``).
        They were one too where the second is a plan's closing stage, by its name.
        No other tolerance tells: ``run_stage`` takes its own, and 1.11 and 1.12 recorded
        the closing stage's window tolerance for each.  So a call stopped part
        way and run again reads as one, and so does a stage run alone at exactly
        the plan's tolerance.  Otherwise the file does not say, and that covers a
        plan given an ``intermediate_ftol`` of its own.
        :func:`rietx.refine._fitted_sites` answers the same for a step drawn
        again, from the measured pattern, which no reader has.
        """
        chain = []
        while at is not None and at not in lists:
            start = source(at)
            if start is None:
                lists[at] = None
                break
            item, own = by_id[at[0]], _split(
                by_id[start[0]].state.structure.phases[start[1]], start[2])[0]
            version = schema_key(item.schema_version or written)
            behind: tuple[str, int, str] | None = start
            one_call = True
            if version < schema_key(_ONCE_A_CALL):
                behind = None
            elif version < schema_key(_KEPT_BETWEEN_CALLS):
                last = by_id[start[0]]
                in_plan = last.action.ftol == _PLAN_FTOL or last.action.movement_slack
                if (last.action.kind != "stage" or last.id in accepted
                        or last.action.name == _CLOSING_STAGE and not in_plan):
                    behind = None
                one_call = (in_plan or item.action.name == _CLOSING_STAGE
                            and item.action.window_area_tol is not None)
            else:
                while behind is not None and by_id[behind[0]].action.kind != "stage":
                    was = source(behind)
                    behind = was if was is not None and site(was) == site(behind) else None
            chain.append((at, own, behind, one_call))
            at = behind
        for here, own, behind, keeps in reversed(chain):
            earlier = None if behind is None else lists[behind]
            if earlier is None or len(earlier[0]) <= len(own):
                lists[here] = own, earlier is None or earlier[1]
            else:
                lists[here] = earlier if keeps else (own, False)
        return lists[chain[0][0]] if chain else lists[at]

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

    other: dict[str, dict[tuple[int, int], OtherImage]] = {}
    for item in steps:
        if item.action.kind != "stage" or len(item.parents) != 1:
            continue
        for ip, phase in enumerate(item.state.structure.phases):
            if not phase._images_from_numbers or _group_of(phase) is None:
                continue
            labels = [a.label for a in phase.atoms]
            for k, images in phase._images_from_numbers.items():
                r = phase.restraints[k]
                meant = {(field, entry): code for field, entry, _, code in restraint_images(r)}
                if any(_symcode.fault(code) is not None for code in meant.values()):
                    continue               # named by its own code already
                ran, sure = {}, True
                for field, entry, op, shift in images:
                    label = _imaged_atom(r, field, entry)
                    if op is None or labels.count(label) != 1:
                        continue
                    found = counted((item.id, ip, label))
                    if found is None or not 0 <= op < len(found[0]):
                        continue
                    ran[field, entry] = _symcode.write_held(found[0][op], shift)
                    if ran[field, entry] != meant[field, entry]:
                        sure = sure and found[1]
                if any(code != meant[at] for at, code in ran.items()):
                    other.setdefault(item.id, {})[ip, k] = OtherImage(ran, sure)

    for item in steps:                     # read once; the codes are the record
        for phase in item.state.structure.phases:
            phase._images_from_numbers = {}
    return other
