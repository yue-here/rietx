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
the instrument.  A strain coefficient is a number of degrees whatever the
wavelength.  A size coefficient is ``K·λ/L`` (Scherrer, 1918, *Nachr. Ges.
Wiss. Göttingen* 1918, 98), so it is written where the phase meets an
instrument, by :func:`with_own_width`.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import cache
from importlib import resources
from statistics import NormalDist
from typing import TYPE_CHECKING

from .._nearmiss import check_choice
from ..model.profiles.caglioti import (
    d_size_coefficient_for_size,
    size_coefficient_for_size,
)

if TYPE_CHECKING:
    from ..schemas.structure import Phase, Structure

#: The Scherrer constant that turns a NIST size into the FWHM it was read from.
#: The 640 and 660 certificates read the size off "the FWHM term varying as
#: 1/cosθ", fitted with TOPAS, whose Lorentzian size term is
#: FWHM = λ/(L·cosθ), K = 1 (``docs/practice.md``, the ``CS_L`` row).  SRM 640c
#: states both numbers, 0.0065(5)°/cosθ and 1.4 µm at Cu Kα, and they give
#: K = 1.03(8).  The package's own readings use K = 0.9, so one of these sizes
#: reads back 10 % smaller from a fit.
NIST_SIZE_K = 1.0


def lorentzian_size(d10: float, d50: float, d90: float) -> float:
    """The size whose Lorentzian FWHM, ``λ/(L·cosθ)``, a powder's peaks match.

    SRM 674b states no size but a distribution: spheres, log-normal in
    diameter, with ``d10``, ``d50`` and ``d90`` (nm) at 10, 50 and 90 % by mass.
    The integral breadth of such a peak is ``λ/(L_V·cosθ)`` with L_V the
    volume-weighted mean column length, 3/4 of the mass-mean diameter for
    spheres (Scherrer's breadth in Stokes & Wilson, 1942, *Proc. Camb. Phil.
    Soc.* 38, 313; log-normal spheres in Popa & Balzar, 2002, *J. Appl.
    Cryst.* 35, 338).  A Lorentzian's FWHM is 2/π of its integral breadth, so
    the Lorentzian of the same area and height has L = (π/2)·L_V.
    """
    sigma = math.log(d90 / d10) / (2.0 * NormalDist().inv_cdf(0.9))
    return (math.pi / 2.0) * 0.75 * d50 * math.exp(0.5 * sigma * sigma)


@dataclass(frozen=True)
class OwnWidth:
    """What a standard's certificate says its own peaks are broadened by.

    ``size_nm`` waits for a wavelength; ``size_deg`` and ``wavelength`` hold
    the FWHM coefficient in degrees where the certificate gives that instead.
    """

    size_nm: float | None = None
    size_deg: float | None = None
    wavelength: float | None = None

    def lor_size(self, wavelength: float | None) -> float:
        """``Phase.lor_size`` at ``wavelength`` (Å), or on a white beam's d axis."""
        if self.size_deg is not None:
            per_a = math.radians(self.size_deg) / self.wavelength
            return per_a if wavelength is None else math.degrees(per_a * wavelength)
        if wavelength is None:
            return d_size_coefficient_for_size(10.0 * self.size_nm, NIST_SIZE_K)
        return size_coefficient_for_size(10.0 * self.size_nm, wavelength, NIST_SIZE_K)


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
    fwhm, strain = entry["fwhm_deg"], entry["microstrain"]
    size = entry["size_nm"]
    if entry["size_quantiles_nm"] is not None:
        size = lorentzian_size(*entry["size_quantiles_nm"])
    if size is None:
        return
    if fwhm is not None:
        phase.lor_strain.value = fwhm["strain"]
        width = OwnWidth(size_deg=fwhm["size"], wavelength=fwhm["wavelength"])
    else:
        # NIST's ε₀ is an r.m.s. strain read off a Lorentzian width going as
        # tanθ, 4·ε₀·tanθ in radians (Stokes & Wilson, 1944, Proc. Phys. Soc.
        # 56, 174: a breadth is 4·e·tanθ)
        phase.lor_strain.value = math.degrees(4.0 * (strain or 0.0))
        width = OwnWidth(size_nm=size)
    phase.lor_strain.vary = False
    phase.lor_size.vary = False
    phase._own_width = width


def with_own_width(structure: "Structure", source) -> "Structure":
    """``structure`` with each standard's stated size written for ``source``.

    The same object where no phase waits for one, which is every structure
    :func:`structure_from_standard` did not build; a copy otherwise.  A phase
    whose ``lor_size`` the caller has since set or freed keeps the caller's.
    """
    if not any(p._own_width is not None for p in structure.phases):
        return structure
    out = structure.model_copy(deep=True)
    lam = None if source.kind == "neutron_tof" else source.primary_wavelength
    for phase in out.phases:
        width, phase._own_width = phase._own_width, None
        if (width is not None and phase.lor_size.vary is False
                and phase.lor_size.value == 0.0):
            phase.lor_size.value = width.lor_size(lam)
    return out
