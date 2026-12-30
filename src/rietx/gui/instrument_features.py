"""What the Instrument band's ⋯ menu adds to an instrument and takes off (WP-2378).

Surface roughness is an opt-in block of ``Geometry``, and a broad background
peak and an extra peak are members of ``Instrument.extra_components``.  Each
adds rows to the parameter table, so a click is one ``Refinement.edit``, as a
phase's corrections are (:mod:`rietx.gui.phase_features`).  Every starting
value is the schema's own default.

Nothing here knows HTTP or commits a step.  The session does both.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from pydantic import ValidationError

from ..schemas.common import Parameter
from ..schemas.instrument import (
    HumpComponent,
    Instrument,
    PeakComponent,
    RoughnessPitschke,
    RoughnessSuortti,
)
from ..schemas.structure import Structure
from . import method

#: The two roughness models, by their ``kind``.
ROUGHNESS: dict[str, type] = {"suortti": RoughnessSuortti, "pitschke": RoughnessPitschke}

#: The two components the menu adds, by their ``kind``, as a history step calls them.
COMPONENTS: dict[str, str] = {"hump": "broad background peak", "peak": "extra peak"}

_ROUGHNESS_PATH = "instrument.geometry.surface_roughness"
_LIST_PATH = "instrument.extra_components"
_NEEDS_PLATE = "Surface roughness needs X-ray data from a Bragg-Brentano instrument."
_REFINED = ("Every phase is fitted by {way}, which takes each intensity from the pattern, "
            "so surface roughness would change nothing.")
_WAYS = {"pawley": "Pawley", "lebail": "Le Bail"}


def choices(instrument: Instrument, structure: Structure, mode: str) -> dict:
    """The roughness model that is ``on``, and the ``reason`` none can be.

    The schema decides where one applies: its validators refuse the block off
    a Bragg-Brentano plate and off an X-ray source.  So one is tried on a
    copy, and nothing here states that rule a second time.  A fit whose every
    phase takes its intensities from the pattern reads no roughness, as it
    reads none of a phase's intensity corrections
    (:func:`rietx.gui.phase_features.unavailable`).
    """
    block = instrument.geometry.surface_roughness
    if block is not None:
        return {"roughness": {"on": block.kind, "reason": None}}
    trial = instrument.model_dump()
    trial["geometry"]["surface_roughness"] = {"kind": "suortti"}
    try:
        Instrument.model_validate(trial)
    except ValidationError:
        return {"roughness": {"on": None, "reason": _NEEDS_PLATE}}
    ways = {_WAYS.get(way) for way in method.methods(structure, mode) or [None]}
    if ways and None not in ways:
        return {"roughness": {"on": None, "reason": _REFINED.format(
            way=" or ".join(sorted(ways, reverse=True)))}}
    return {"roughness": {"on": None, "reason": None}}


def set_roughness(instrument: Instrument, kind: str | None) -> str:
    """Put model ``kind`` on ``instrument`` in place, or take it off, and
    return the python that does it."""
    block = None if kind is None else ROUGHNESS[kind]()
    instrument.geometry.surface_roughness = block
    return ("instrument.geometry.surface_roughness = "
            + ("None" if block is None else f"{type(block).__name__}()"))


def add_component(instrument: Instrument, kind: str, two_theta: float, *,
                  height: float | None = None, span: tuple[float, float]) -> str:
    """Append a component at ``two_theta`` in place and return the python.

    A sharp peak's centre must carry finite limits, which size its frozen
    window, and the schema has no default for them.  It takes the pattern's
    own 2θ range, ``span``.  Where the pattern runs past the angle at which
    the longest emission line stops diffracting, the upper limit is that
    angle, since a window with an end off the sphere drops that line.
    """
    if kind == "hump":
        instrument.extra_components.append(HumpComponent(
            position=Parameter(value=two_theta), height=Parameter(value=height, min=0.0)))
        made = (f"HumpComponent(position=Parameter(value={two_theta!r}), "
                f"height=Parameter(value={height!r}, min=0.0))")
    else:
        lo, hi = span
        lines = [line.wavelength.value for line in instrument.source.lines]
        last = math.floor(2e3 * math.degrees(math.asin(lines[0] / max(lines)))) / 1e3
        if two_theta < last:
            hi = min(hi, last)
        instrument.extra_components.append(PeakComponent(
            center=Parameter(value=two_theta, min=lo, max=hi)))
        made = f"PeakComponent(center=Parameter(value={two_theta!r}, min={lo!r}, max={hi!r}))"
    return f"instrument.extra_components.append({made})"


def place(component) -> float:
    """Where a component sits, in °2θ."""
    return (component.position if component.kind == "hump" else component.center).value


def is_roughness(path: str) -> bool:
    """Whether ``path`` is one of a roughness model's parameters."""
    return path.startswith(_ROUGHNESS_PATH + ".")


def without_roughness(path: str) -> str | None:
    """How a path reads once the roughness model is gone or replaced."""
    return None if is_roughness(path) else path


def _component(path: str) -> tuple[int, str] | None:
    """The number and the field a component's path names."""
    if not path.startswith(_LIST_PATH + "."):
        return None
    number, _, field = path[len(_LIST_PATH) + 1:].partition(".")
    return (int(number), field) if number.isdigit() else None


def is_component(index: int) -> Callable[[str], bool]:
    """Whether a path is one of component ``index``'s."""
    def named(path: str) -> bool:
        at = _component(path)
        return at is not None and at[0] == index
    return named


def without_component(index: int) -> Callable[[str], str | None]:
    """How a path reads once component ``index`` is gone: ``None`` for its own,
    and one place up for each after it."""
    def renumber(path: str) -> str | None:
        at = _component(path)
        if at is None or at[0] < index:
            return path
        return None if at[0] == index else f"{_LIST_PATH}.{at[0] - 1}.{at[1]}"
    return renumber
