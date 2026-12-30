"""The corrections a phase's ⋯ menu switches on and off (WP-2378).

Anisotropic strain, preferred orientation and extinction are opt-in blocks of
``Phase``.  Declaring one adds rows to the parameter table, so a switch is one
``Refinement.edit``.  Each block is built by the library: the strain's seed is
:meth:`StephensStrain.isotropic`, and the parameter table refuses a texture
order that the Laue class gives no term.

:func:`choices` says what is on and what cannot be added, with the reason.
Nothing here knows HTTP or commits a step.  The session does both.
"""

from __future__ import annotations

from ..model.profiles.caglioti import microstrain_from_strain_coefficient
from ..schemas.instrument import Instrument
from ..schemas.structure import (
    ExpressionRestraint,
    LinearRestraint,
    Phase,
    PreferredOrientation,
    SphericalHarmonicTexture,
    StephensStrain,
    Structure,
    ValueRestraint,
    needs_atoms,
)
from ..strategy.staged import STRAIN_SEED_PPM
from . import method

#: The features the route takes, by their names in ``rietx.features``, each with
#: the ``Phase`` field that declares it.
FIELDS: dict[str, str] = {
    "stephens_strain": "microstrain",
    "march_dollase": "preferred_orientation",
    "spherical_harmonics_texture": "texture",
    "primary_extinction": "extinction",
}

#: A phase holds one of these at a time (``SphericalHarmonicTexture``, WP-1960).
ORIENTATION: tuple[str, ...] = ("march_dollase", "spherical_harmonics_texture")

#: What a history step calls each one.
TITLES: dict[str, str] = {
    "stephens_strain": "anisotropic strain",
    "march_dollase": "March-Dollase",
    "spherical_harmonics_texture": "spherical harmonics",
    "primary_extinction": "extinction",
}

_NOUN = {"stephens_strain": "anisotropic strain",
         "march_dollase": "preferred orientation",
         "spherical_harmonics_texture": "preferred orientation",
         "primary_extinction": "extinction"}

_NO_ATOMS = "This phase has a cell and no atoms, so {noun} has no intensities to act on."
_REFINED = ("This phase is fitted by {way}, which takes each intensity from the pattern, "
            "so {noun} would change nothing.")
_EXTRACTED = "This phase's extracted intensities already carry its extinction."
_FLIGHT_TIME = "rietx cannot apply {noun} to a time-of-flight pattern yet."


def unavailable(phase: Phase, way: str, feature: str, *, flight_time: bool) -> str | None:
    """Why ``feature`` cannot be added to ``phase``, or ``None``.

    ``way`` is the phase's method, as :func:`rietx.gui.method.choices` names it.
    A Pawley or Le Bail phase calculates no intensity, so the three corrections
    of one reach no row of the fit there, while a strain width still refines.
    """
    noun = _NOUN[feature]
    if flight_time and feature != "primary_extinction":
        return _FLIGHT_TIME.format(noun=noun)
    if feature == "stephens_strain":
        return None
    if needs_atoms(phase):
        return _NO_ATOMS.format(noun=noun)
    if way in ("pawley", "lebail"):
        return _REFINED.format(way="Pawley" if way == "pawley" else "Le Bail", noun=noun)
    if way == "extracted" and feature == "primary_extinction":
        return _EXTRACTED
    return None


def choices(structure: Structure, instrument: Instrument, mode: str) -> list[dict]:
    """Per phase, each feature's ``on``, and ``reason`` where it cannot be added."""
    ways = method.methods(structure, mode) or [mode] * len(structure.phases)
    flight_time = instrument.source.kind == "neutron_tof"
    return [{feature: {"on": getattr(phase, field) is not None,
                       "reason": unavailable(phase, way, feature, flight_time=flight_time)}
             for feature, field in FIELDS.items()}
            for phase, way in zip(structure.phases, ways, strict=True)]


def strain_seed_ppm(phase: Phase) -> float:
    """The spread of ΔM/M, in ppm, an anisotropic strain starts from.

    The one that draws the phase's Lorentzian strain width, or
    ``STRAIN_SEED_PPM`` where it has none, since S = 0 is no legal start.
    M is 1/d², so ΔM/M is twice the Δd/d a width coefficient reads as.
    """
    width = phase.lor_strain.value
    return (2e6 * microstrain_from_strain_coefficient(width) if width > 0.0
            else STRAIN_SEED_PPM)


def declare(phase: Phase, feature: str, *, axis=None, order=None) -> str:
    """Put ``feature`` on ``phase`` in place and return the python that does it,
    ``phase`` standing for the phase.  A ``ValueError`` is the schema's.

    The strain block replaces ``lor_strain``, which the table then locks.  The
    schema refuses the pair while that row is ticked, so its tick comes off.
    """
    if feature == "stephens_strain":
        ppm = strain_seed_ppm(phase)
        untick = phase.lor_strain.vary is True
        if untick:
            phase.lor_strain.vary = None
        phase.microstrain = StephensStrain.isotropic(ppm, phase.cell)
        return (("phase.lor_strain.vary = None; " if untick else "")
                + f"phase.microstrain = StephensStrain.isotropic({ppm!r}, phase.cell)")
    if feature == "march_dollase":
        block = PreferredOrientation(axis=tuple(axis))
        phase.texture = None
        phase.preferred_orientation = block
        return f"phase.preferred_orientation = PreferredOrientation(axis={tuple(axis)!r})"
    if feature == "spherical_harmonics_texture":
        block = SphericalHarmonicTexture(order=order)
        phase.preferred_orientation = None
        phase.texture = block
        return f"phase.texture = SphericalHarmonicTexture(order={order!r})"
    phase.extinction = 0.0
    return "phase.extinction = 0.0"


def under(path: str, i: int, fields) -> bool:
    """Whether ``path`` is one of phase ``i``'s parameters in these ``fields``."""
    parts = path.split(".")
    return parts[:2] == ["phases", str(i)] and len(parts) > 2 and parts[2] in fields


def drop_restraints(structure: Structure, i: int, fields) -> list[str]:
    """Take out, in place, each restraint on a parameter these ``fields`` of
    phase ``i`` held, and return a name for each.

    ``Refinement.edit`` drops a tie whose parameter an edit removed, and a
    restraint whose atom it removed.  It leaves a restraint on any other path,
    and the next fit then raises.
    """
    dropped: list[str] = []

    def kept(rows: list) -> list:
        out = []
        for r in rows:
            paths = ([r.path] if isinstance(r, ValueRestraint)
                     else list(r.paths.values()) if isinstance(r, ExpressionRestraint)
                     else [path for path, _ in r.terms] if isinstance(r, LinearRestraint)
                     else [])
            gone = [p for p in paths if under(p, i, fields)]
            dropped.extend(gone)
            if not gone:
                out.append(r)
        return out

    for phase in structure.phases:
        rows = kept(phase.restraints)
        if len(rows) != len(phase.restraints):
            phase.restraints = rows
    rows = kept(structure.restraints)
    if len(rows) != len(structure.restraints):
        structure.restraints = rows
    return dropped
