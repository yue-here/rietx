"""The certified standards :meth:`rietx.Structure.from_standard` builds (WP-2358 R4).

``data/nist_srm.json`` holds one entry per NIST Standard Reference Material:
the certified cell with its uncertainty and temperature, the use the
certificate states, the crystallite size and strain it gives, and its issue
date.  Every one of those is read from the certificate the entry names.  The
atomic coordinates are not in the certificates, and each entry names its own
source for them.

**The cell is fixed** (``vary=False``), which is what lets a calibration
measure the instrument against it.  Its value is the certified one at 22.5 °C
and nothing corrects it for the temperature of a scan: 1 K moves silicon's or
LaB6's cell by a few parts per million.

**A standard brings its own peak width** (ruled 2026-12-23).  The certificate's
size and strain are fixed on the phase, so a calibration does not give them to
the instrument, and every fit of that phase says so (``STANDARD_WIDTH_HELD``).
A strain coefficient is a number of degrees whatever the wavelength.  A size
coefficient is ``K·λ/L`` (Scherrer, 1918, *Nachr. Ges. Wiss. Göttingen* 1918,
98), so it is written where the phase meets an instrument, by
:func:`with_own_width`.

**SRM 674b's crystallite sizes are not applied.**  Its Table 6 puts half of the
rutile, by mass, in crystallites under 3.6 nm.  Lines that broad, close to 1°
at Cu Kα, could not give the separate intensities its Table 5 lists for 301 at
69.00° and 112 at 69.80°.  Its text calls the grains equi-axial and not
aggregated, and Table 7 finds a median particle near 1 µm.  Nothing in the
certificate says which table to believe, so the entry quotes the sizes and the
plan is left the widths.
"""

from __future__ import annotations

import json
import math
import warnings
from dataclasses import dataclass, replace
from functools import cache
from importlib import resources
from typing import TYPE_CHECKING

from .._nearmiss import check_choice
from ..model.profiles.caglioti import (
    d_size_coefficient_for_size,
    size_coefficient_for_size,
)
from ..schemas.common import Diagnostic

if TYPE_CHECKING:
    from ..schemas.structure import Phase, Structure

#: The Scherrer constant that turns a NIST size into the FWHM it was read from.
#: The 640 and 660 certificates read the size off "the FWHM term varying as
#: 1/cosθ", fitted with TOPAS and, for 640e, 640f and 660c, with NIST's own
#: Python code.  TOPAS's Lorentzian size term is FWHM = λ/(L·cosθ), K = 1
#: (``docs/practice.md``, the ``CS_L`` row).  NIST's code defines its size the
#: same way: a Lorentzian of half-width λ/(2L·cosθ) in radians of 2θ, its scale
#: noted there as TOPAS's (M. Mendenhall's emission convolver, read 2026-12-23
#: in the copy GSAS-II ships; the audit row names the file).  So the
#: "mean volume-weighted domain size" of the newer certificates is an FWHM's
#: length, and the 2/π of an integral breadth does not apply.  SRM 640c states
#: both numbers, 0.0065(5)°/cosθ and 1.4 µm at Cu Kα, and they give
#: K = 1.03(8).  The package's own readings use K = 0.9, so one of these sizes
#: reads back 10 % smaller from a fit.
NIST_SIZE_K = 1.0


@dataclass(frozen=True)
class OwnWidth:
    """What a standard's certificate says its own peaks are broadened by.

    ``size_nm`` waits for a wavelength; ``size_deg`` and ``wavelength`` hold
    the FWHM coefficient in degrees where the certificate gives that instead.
    ``written`` is the ``Phase.lor_size`` last written from them, in that
    phase's unit, and ``None`` until the phase meets an instrument.
    """

    size_nm: float | None = None
    size_deg: float | None = None
    wavelength: float | None = None
    strain_deg: float = 0.0
    written: float | None = None

    def lor_size(self, wavelength: float | None) -> float:
        """``Phase.lor_size`` at ``wavelength`` (Å), or on a white beam's d axis."""
        if self.size_deg is not None:
            per_a = math.radians(self.size_deg) / self.wavelength
            return per_a if wavelength is None else math.degrees(per_a * wavelength)
        if wavelength is None:
            return d_size_coefficient_for_size(10.0 * self.size_nm, NIST_SIZE_K)
        return size_coefficient_for_size(10.0 * self.size_nm, wavelength, NIST_SIZE_K)

    def stands_on(self, phase: "Phase") -> bool:
        """Is ``phase.lor_size`` still what the certificate set, or still to be?

        ``False`` once the caller has freed it or given it another value.
        """
        return phase.lor_size.vary is False and math.isclose(
            phase.lor_size.value, self.written or 0.0, rel_tol=1e-9)


@cache
def _library() -> dict:
    text = resources.files("rietx.data").joinpath("nist_srm.json").read_text(
        encoding="utf-8")
    return json.loads(text)


def standards() -> dict[str, dict]:
    """Every entry by its name, as the data file states it."""
    return _library()["standards"]


def check_standard(name: str) -> None:
    """Refuse a name that is no entry, saying what to write instead."""
    known = standards()
    if name in known:
        return
    if isinstance(name, str):
        parts = [k for k in known if k.startswith(f"{name} ")]
        if parts:
            raise ValueError(
                f"{name!r} is a set of {len(parts)} powders, each with its own "
                f"cell: name one, {', '.join(map(repr, parts))}")
        why = _library()["unread"].get(name)
        if why:
            raise ValueError(
                f"{name!r} is not in the library, because {why}. Build the "
                "phase yourself, set its cell to the certified value and fix "
                "it (vary=False)")
    check_choice("standard", name, known)


def structure_from_standard(name: str, *, own_width: bool = True) -> "Structure":
    """See :meth:`rietx.Structure.from_standard`."""
    from ..schemas.common import Parameter
    from ..schemas.structure import Atom, Cell, Phase, Structure

    check_standard(name)
    entry = standards()[name]
    a = entry["cell"]["a"][0]
    c = entry["cell"].get("c", [a])[0]
    hexagonal = entry["space_group"].startswith(("P 63", "R"))
    lengths = {"a": a, "b": a, "c": c}
    angles = {"alpha": 90.0, "beta": 90.0, "gamma": 120.0 if hexagonal else 90.0}
    phase = Phase(
        name=name, space_group=entry["space_group"],
        cell=Cell(**{k: Parameter(value=v, vary=False, unit="A")
                     for k, v in lengths.items()},
                  **{k: Parameter(value=v, vary=False, unit="deg")
                     for k, v in angles.items()}),
        atoms=[Atom(label=label, species=species, x=Parameter(value=x),
                    y=Parameter(value=y), z=Parameter(value=z))
               for label, species, x, y, z in entry["atoms"]])
    if own_width:
        _state_own_width(phase, entry)
    return Structure(phases=[phase])


def _state_own_width(phase: "Phase", entry: dict) -> None:
    """Fix the strain the certificate states, and leave its size to be written."""
    if entry["size_nm"] is None:
        return
    fwhm = entry["fwhm_deg"]
    if fwhm is not None:
        width = OwnWidth(size_deg=fwhm["size"], wavelength=fwhm["wavelength"],
                         strain_deg=fwhm["strain"])
    else:
        width = OwnWidth(size_nm=entry["size_nm"])
    phase.lor_strain.value = width.strain_deg
    phase.lor_strain.vary = False
    phase.lor_size.vary = False
    phase._own_width = width


def with_own_width(structure: "Structure", source,
                   own_sources: "dict[int, object] | None" = None) -> "Structure":
    """``structure`` with each standard's stated size written for ``source``.

    The value and its unit: degrees at a scan's wavelength, K/L in Å⁻¹ on a
    time-of-flight bank.  A size already written is written again where the
    source has changed.  ``own_sources`` maps a phase's place to a source of
    its own, for a joint fit that does not share that phase's size.

    The same object where nothing changes, which is every structure
    :func:`structure_from_standard` did not build; a copy otherwise.  A phase
    whose ``lor_size`` the caller has since set or freed keeps the caller's.
    """
    from ..params.multi import _main_wavelength
    from ..schemas.structure import BANK_SIZE_UNITS, SCAN_SIZE_UNITS

    new = {}
    for ip, phase in enumerate(structure.phases):
        width = phase._own_width
        if width is None or not width.stands_on(phase):
            continue
        beam = (own_sources or {}).get(ip, source)
        bank = beam.kind == "neutron_tof"
        value = width.lor_size(None if bank else _main_wavelength(beam))
        if value != width.written:
            new[ip] = (value, (BANK_SIZE_UNITS if bank else SCAN_SIZE_UNITS)["lor_size"])
    if not new:
        return structure
    out = structure.model_copy(deep=True)
    for ip, (value, unit) in new.items():
        phase = out.phases[ip]
        phase.lor_size.value, phase.lor_size.unit = value, unit
        phase._own_width = replace(phase._own_width, written=value)
    return out


def restate_own_width(structure: "Structure", start: "Structure") -> None:
    """Note each certificate's size again where ``structure`` restates ``start``'s.

    For a joint fit's own copy of ``start``, whose shared size the parameter
    table has just put into the pattern's unit.
    """
    for phase, was in zip(structure.phases, start.phases, strict=True):
        if was._own_width is not None and was._own_width.written is not None \
                and was._own_width.stands_on(was):
            phase._own_width = replace(phase._own_width, written=phase.lor_size.value)


def warn_unwritten_width(phases: "list[Phase]") -> None:
    """Warn that a document of ``phases`` loses a standard's size.

    The size waits on the phase for a wavelength and no document stores it, so
    a copy read back holds ``lor_size`` fixed at zero.
    """
    names = [p.name for p in phases if p._own_width is not None
             and p._own_width.written is None and p._own_width.stands_on(p)]
    if names:
        warnings.warn(
            f"this copy loses the crystallite size of {', '.join(map(repr, names))}: "
            "it is written as lor_size when the structure meets an instrument, and "
            "until then lor_size is 0 and fixed. A calibration from the copy gives "
            "that width to the instrument. Save the structure of a Refinement built "
            "on it (ref.structure), or call from_standard again where you read it",
            UserWarning, stacklevel=4)


def standard_width_diagnostics(structure: "Structure", *, scope: str = "",
                               phases=None) -> list[Diagnostic]:
    """``STANDARD_WIDTH_HELD``: a width in this fit is a certificate's, not the data's.

    One per phase whose size :func:`with_own_width` wrote and the caller has
    left.  ``info``: the fit did what ``from_standard`` says, and the number is
    what separates the standard's width from the instrument's.  ``scope``
    prefixes the paths of one pattern of a joint fit, and ``phases`` limits the
    places asked.
    """
    out = []
    for ip, phase in enumerate(structure.phases):
        width = phase._own_width
        if ((phases is not None and ip not in phases) or width is None
                or width.written is None or not width.stands_on(phase)):
            continue
        held = [("lor_size", phase.lor_size)]
        if phase.lor_strain.vary is False and phase.lor_strain.value == width.strain_deg:
            held.append(("lor_strain", phase.lor_strain))
        shown = " and ".join(f"{name} {p.value:.3g} {p.unit}" for name, p in held)
        out.append(Diagnostic(
            level="info", code="STANDARD_WIDTH_HELD", value=phase.lor_size.value,
            where=[f"{scope}phases.{ip}.{name}" for name, _ in held],
            message=f"Phase {phase.name!r} kept the peak width its certificate "
                    f"states, {shown}, fixed. The instrument's widths leave it out."))
    return out
