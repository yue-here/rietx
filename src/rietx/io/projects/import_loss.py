"""What a project reader says about a term it does not take from the file (WP-1911).

A project file states a whole experiment, and a reader builds a
:class:`~rietx.schemas.Structure` from it.  What the file states beyond that
stays on the format's own model, where a caller who never opens the model does
not see it.  :mod:`~rietx.io.projects.export_loss` names what a *writer* leaves
out, and this module is the same for a reader.

Two cases differ in what the caller does next, so each has a code:

* :data:`CODE_INTENSITY` (warning): the file's calculated intensities used the
  term and the built structure has none, such as a preferred orientation, an
  extinction or an absorption.  rietx computes another pattern from the same
  sites until the caller declares the term.
* :data:`CODE_SETTING` (info): the file states an instrument or refinement
  setting that a ``Structure`` has no place for, such as a peak width, a zero
  shift, a fitted range or a refine flag.

A term at its off state is not named, since leaving it out changes nothing.

``tests/test_import_loss.py`` holds both halves of the check.  Every field a
reader parses is sorted there into carried, named, refused or silent with a
reason, and each row is measured by planting another value.
"""

from __future__ import annotations

from collections.abc import Iterable

from ...schemas.common import Diagnostic

#: The file's intensities used this term and the built structure has none.
CODE_INTENSITY = "IMPORT_CORRECTION_NOT_CARRIED"
#: The file states this setting and the built structure has no place for it.
CODE_SETTING = "IMPORT_SETTING_NOT_CARRIED"

#: ``(what the file states, the dot-path it would sit on, the histogram,
#: pattern or phase it belongs to)``.  An empty string is "no path" and "the
#: whole file".
Item = tuple[str, str, str]

#: How many owners a message spells out before it counts the rest.
_MOST_OWNERS = 3


def corrections_left_out(diagnostics: list[Diagnostic] | None, named: str,
                         items: Iterable[Item], *, held: str) -> None:
    """Name the terms of the file's intensities the build leaves out."""
    said, where = _said(items)
    if diagnostics is not None and said:
        diagnostics.append(Diagnostic(
            level="warning", code="IMPORT_CORRECTION_NOT_CARRIED",
            message=(f"{named}: the file's calculated intensities include {said}. "
                     f"The structure built here holds none of this. {held}"),
            suggestion="Declare each term on the structure or the instrument, "
                       "then refine it.",
            where=where))


def settings_left_out(diagnostics: list[Diagnostic] | None, named: str,
                      items: Iterable[Item], *, held: str) -> None:
    """Name the settings the file states and a ``Structure`` cannot hold."""
    said, where = _said(items)
    if diagnostics is not None and said:
        diagnostics.append(Diagnostic(
            level="info", code="IMPORT_SETTING_NOT_CARRIED",
            message=(f"{named}: the file also states {said}. "
                     f"The structure built here holds none of this. {held}"),
            suggestion="Set the instrument, the fitted range and the stages of "
                       "the refinement yourself.",
            where=where))


def _said(items: Iterable[Item]) -> tuple[str, list[str]]:
    """The items as one phrase, grouped by owner, and their dot-paths."""
    items = list(items)
    where = list(dict.fromkeys(path for _, path, _ in items if path))
    owners: dict[str, list[str]] = {}
    for text, _, owner in items:
        owners.setdefault(owner, []).append(text)
    said = ["; ".join(owners.pop(""))] if "" in owners else []
    said += [f"in {owner}: {'; '.join(texts)}"
             for owner, texts in list(owners.items())[:_MOST_OWNERS]]
    if len(owners) > _MOST_OWNERS:
        kind = next(iter(owners)).split()[0]     # "histogram 1", "phase 2 (…)"
        said.append(f"and terms in {len(owners) - _MOST_OWNERS} more {kind}s")
    return "; ".join(said), where


def listed(names: Iterable[str], most: int = 8) -> str:
    """``a, b, c`` or ``a, b, … and N more``, so a message on a large
    structure stays readable."""
    names = list(names)
    if len(names) <= most:
        return ", ".join(names)
    return f"{', '.join(names[:most])} and {len(names) - most} more"


def site_flags(cell: bool, atoms: Iterable, **letters: str) -> str:
    """The refine flags on one phase as a phrase, or ``""`` for none.

    ``letters`` maps a word to the attribute of an atom that holds its flag.
    The flags are named and never applied: what a plan does with a flag that
    came from a file is WP-2341's.
    """
    atoms = list(atoms)
    free = ["the cell"] if cell else []
    for words, attribute in letters.items():
        sites = [a.label for a in atoms if getattr(a, attribute)]
        if sites:
            free.append(f"the {words} of {listed(sites)}")
    return f"refine flags on {'; '.join(free)}" if free else ""
