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
  sites until the caller declares the term.  A CIF's hydrogens without
  positions and its modulation (:func:`modulation_left_out`) are named here.
* :data:`CODE_SETTING` (info): the file departs from the usual refinement in a
  way a ``Structure`` has no place for, such as an excluded region, an
  anisotropic broadening or a phase the fit did not use.  A record or key the
  reader does not know is named here too.

A term at its off state is not named, since leaving it out changes nothing.
What nearly every file states is not named either: the wavelength, the peak
widths, the zero, the fitted range, the scale and the refine flags.  A
diagnostic that fires on every file tells nobody which file to look at
(docs/rulings.md, 2026-10-23), and those values stay on the parsed model.
The polarisation is named where it differs from the one an ``Instrument``
preset sets (:func:`polarization_left_out`), since a wrong one moves every B
and leaves Rwp nearly alone.

**The rule for a project reader: every parsed field has a fate, and the fate is
measured** (WP-1911).  ``tests/test_import_loss.py`` sorts each field into
carried, named, refused or silent with a reason, and plants another value to
check.  A reader's new field adds its row there, and a build names what it
lacks through this module alone.
"""

from __future__ import annotations

from collections.abc import Iterable

from ...schemas.common import Diagnostic

#: The file's intensities used this term and the built structure has none.
CODE_INTENSITY = "IMPORT_CORRECTION_NOT_CARRIED"
#: The file departs from the usual here and the built structure has no place for it.
CODE_SETTING = "IMPORT_FIELD_NOT_CARRIED"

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
            suggestion="Declare each term rietx models, starting from the file's "
                       "value, and refine it only where your data support it.",
            where=where))


def preset_polarization(wavelength: float | None) -> tuple[float, ...]:
    """The K an ``Instrument`` preset sets at ``wavelength``: 0.5 at a tube's
    Kα line and ``DEBYE_SCHERRER_POLARIZATION`` elsewhere. Both, where the file
    states no wavelength and so does not say which."""
    from ...schemas.instrument import DEBYE_SCHERRER_POLARIZATION, tube_line

    if not wavelength:
        return (0.5, DEBYE_SCHERRER_POLARIZATION)
    return (0.5 if tube_line(wavelength) else DEBYE_SCHERRER_POLARIZATION,)


def polarization_left_out(diagnostics: list[Diagnostic] | None, named: str,
                          stated: Iterable[tuple[float, str, float | None, str]],
                          *, reader: str = "") -> None:
    """Name the X-ray polarisation a file's fit used, where a preset sets another.

    ``stated`` is ``(rietx's K, the file's own words, the wavelength, the
    histogram)`` per pattern, ``""`` for the whole file. ``reader`` is the
    function that carries it into an ``Instrument``, where the format has one.
    A caller with neutrons calls nothing: their factor has no K.
    """
    if diagnostics is None:
        return
    values: dict[tuple, list[str]] = {}
    for k, words, wavelength, owner in stated:
        if not 0.0 <= k <= 1.0:             # GSAS-II refines it without a bound
            polarization_unread(
                diagnostics, named, words + (f" in {owner}" if owner else ""),
                "a polarisation is a fraction from 0 to 1")
            continue
        presets = preset_polarization(wavelength)
        # to the digits a file writes, since most state K or an angle to two
        if all(round(k, 3) != round(p, 3) for p in presets):
            values.setdefault((k, words, presets), []).append(owner)
    for (k, words, presets), owners in values.items():
        at = [o for o in owners if o]
        diagnostics.append(Diagnostic(
            level="warning", code="IMPORT_CORRECTION_NOT_CARRIED",
            message=(f"{named}: the file's fit used the polarisation K = {k:.4g} "
                     f"({words}){' in ' + listed(at, _MOST_OWNERS) if at else ''}. "
                     f"A Structure has no place for it, and an Instrument preset "
                     f"sets {' or '.join(f'{p:g}' for p in presets)} at this "
                     f"wavelength. A wrong K moves every B and barely moves Rwp."),
            suggestion=(f"Set instrument.source.polarization.value = {k:.4g} on "
                        f"the instrument you fit with, and hold it."
                        + (f" {reader} sets it for you." if reader else "")),
            where=["instrument.polarization"], value=k))


def polarization_unread(diagnostics: list[Diagnostic] | None, named: str,
                        words: str, why: str) -> None:
    """Name a polarisation the file states in a convention or form that gives
    no K, in the file's own words."""
    if diagnostics is not None:
        diagnostics.append(Diagnostic(
            level="warning", code="IMPORT_CORRECTION_NOT_CARRIED",
            message=(f"{named}: the file states a polarisation correction, "
                     f"{words}, and {why}, so no K was read from it. A wrong K "
                     f"moves every B and barely moves Rwp."),
            suggestion=("Set instrument.source.polarization.value to the beam's "
                        "own K and hold it: 0.5 for a tube with no crystal, and "
                        "1/(1 + cos²2θm) for a mosaic crystal set at 2θm."),
            where=["instrument.polarization"]))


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


def modulation_left_out(diagnostics: list[Diagnostic], named: str, stated: str,
                        subsystems: int, *, unsettled: dict[str, tuple[float, float]],
                        no_site: Iterable[str]) -> None:
    """Say that a modulated structure was built as its average (#1450).

    ``stated`` is what the file says of the modulation.  ``unsettled`` holds the
    listed occupancy of each site below the fraction of the modulation period
    it exists over, and that fraction: the dictionary leaves open whether the
    one counts the other.  ``no_site`` names what the file gives such a fraction
    and lists no site for, such as a rigid group.
    ``subsystems`` is how many the sites belong to.  A composite crystal's
    subsystems each have a cell of their own (IUCr modulated-structures
    dictionary, ``_cell_subsystem.matrix_W``), so sites built in one cell are
    not its average either.
    """
    also = ""
    if unsettled:
        also += (" " + listed(f"{label} ({occ:.4g}, over {width:.4g})"
                              for label, (occ, width) in unsettled.items())
                 + ": the listed occupancy is below the fraction of the modulation "
                   "period the site exists over, and it may or may not count that "
                   "fraction. It was read as listed, as if it does. Compare the "
                   "composition with the file's formula.")
    if no_site := list(no_site):
        also += (f" The file also gives such a fraction for {listed(no_site)}, which "
                 f"names no site here, so it was not used.")
    built = ("The structure built here is the average alone. It has no satellite "
             "reflections, and its main reflections' intensities lack the modulation."
             if subsystems < 2 else
             f"The sites belong to {subsystems} subsystems with a cell each, and the "
             f"structure built here puts them all in one cell, without the modulation. "
             f"Its intensities are not the crystal's.")
    diagnostics.append(Diagnostic(
        level="warning", code="IMPORT_CORRECTION_NOT_CARRIED",
        message=(f"{named}: the file describes a modulated structure, with "
                 f"{stated}. {built}{also}"),
        suggestion=("rietx refines no modulation of a nuclear structure. Refine it in "
                    "a program with a superspace model, and quote no Biso, occupancy "
                    "or position fitted here as the modulated structure's."),
        where=["phases.0"]))


def settings_left_out(diagnostics: list[Diagnostic] | None, named: str,
                      items: Iterable[Item], *, held: str) -> None:
    """Name where the file departs from the usual and a ``Structure`` cannot."""
    said, where = _said(items)
    if diagnostics is not None and said:
        diagnostics.append(Diagnostic(
            level="info", code="IMPORT_FIELD_NOT_CARRIED",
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
