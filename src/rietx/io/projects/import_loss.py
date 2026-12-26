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
* :data:`CODE_SETTING` (info): the file departs from the usual refinement in a
  way a ``Structure`` has no place for, such as an excluded region, an
  anisotropic broadening or a phase the fit did not use.  A record or key the
  reader does not know is named here too.

A term at its off state is not named, since leaving it out changes nothing.
What nearly every file states is not named either: the wavelength, the peak
widths, the zero, the fitted range, the scale and the refine flags.  A
diagnostic that fires on every file tells nobody which file to look at
(docs/rulings.md, 2026-10-23), and those values stay on the parsed model.

``tests/test_import_loss.py`` holds both halves of the check.  Every field a
reader parses is sorted there into carried, named, refused or silent with a
reason, and each row is measured by planting another value.
"""

from __future__ import annotations

from collections.abc import Iterable

from ...schemas.common import Diagnostic

#: The file's intensities used this term and the built structure has none.
CODE_INTENSITY = "IMPORT_CORRECTION_NOT_CARRIED"
#: The file departs from the usual here and the built structure has no place for it.
CODE_SETTING = "IMPORT_SETTING_NOT_CARRIED"

#: ``(what the file states, the dot-path it would sit on, the histogram,
#: pattern or phase it belongs to)``.  An empty string is "no path" and "the
#: whole file".
Item = tuple[str, str, str]

#: What a named March-Dollase ratio says of itself.  No output of GSAS or GSAS-II
#: in the repository measures which way their ratio runs.
RATIO_UNMEASURED = "rietx's r may be this or its inverse, which has not been measured"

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
            suggestion="Declare each term rietx models, starting from the file's "
                       "value, and refine it only where your data support it.",
            where=where))


def hydrogens_left_out(diagnostics: list[Diagnostic], named: str,
                       counts: dict[str, int], where: list[str]) -> None:
    """Name the hydrogens a CIF counts on a site and gives no coordinates.

    The dictionary defines the count and says nothing of the file's own
    intensities, so the message speaks of the built structure's alone.
    """
    diagnostics.append(Diagnostic(
        level="warning", code="IMPORT_CORRECTION_NOT_CARRIED",
        message=(f"{named}: the file counts hydrogens attached to "
                 + listed(f"{k} ({n})" for k, n in counts.items())
                 + " and gives them no coordinates, so the intensities of the "
                   "structure built here lack them. The numbers are in "
                   "_atom_site_attached_hydrogens."),
        suggestion=("Add each hydrogen as an atom, with its position from a "
                    "neutron structure or from geometry."),
        where=where))


def settings_left_out(diagnostics: list[Diagnostic] | None, named: str,
                      items: Iterable[Item], *, held: str) -> None:
    """Name where the file departs from the usual and a ``Structure`` cannot."""
    said, where = _said(items)
    if diagnostics is not None and said:
        diagnostics.append(Diagnostic(
            level="info", code="IMPORT_SETTING_NOT_CARRIED",
            message=(f"{named}: the file also states {said}. "
                     f"The structure built here holds none of this. {held}"),
            suggestion="Read each one in the file or on the reader's model, and "
                       "declare what your own fit needs.",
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
