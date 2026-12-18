"""The built-in plans as the Plan menu lists them (WP-2378, plan menu).

The menu needs two facts about each preset that ``PLAN_INFO`` does not carry.
Both are the menu's, not the package's, so they live here and
``capabilities()`` does not change.

**The order.** The maintainer, 2026-12-18: "we should order the plans by
usefulness. general-purpose first, then lab only, then series, then magnetic."
:data:`PLAN_GROUPS` names each preset's group. It is data, because no field of
``PLAN_INFO`` says it. ``modes`` does not separate the groups, and the titles
are prose. ``tests/test_gui_plan_menu.py`` holds its keys equal to
``PLAN_PRESETS``. Within a group a preset keeps the place it had before, which
is ``capabilities()``'s order, by name.

**Why the open project cannot use one.** The maintainer asked, the same day:
"can we auto-hide plans that aren't applicable to the loaded data/instrument?"
Each group has one test, read off the project's own model:

- *lab*: the source is no X-ray tube. A neutron source never is. An X-ray
  source with two lines or more is a tube's doublet. An X-ray source with one
  line is a tube only when that line is a tabulated anode's Kα1
  (``background.identify_anode``), as behind a Ge(111) monochromator. Any other
  single wavelength reads as a synchrotron's. An anode rietx does not
  tabulate reads the same way, and the menu's reason says what it saw.
- *series*: fewer than two patterns are staged under Series. The Series panel
  needs two before it runs.
- *magnetic*: no atom carries a magnetic moment, so the moments both plans
  free do not exist.
- *general*: never.

``lab_bragg_brentano`` adds one more, since its own description is "Bragg-Brentano
flat-plate order": a geometry stated as anything else. An unstated geometry is
no evidence, so it does not grey the plan.

A reason greys a row in the GUI and refuses the click. Nothing here refuses a
preset to a script: ``resolve_plan`` takes every name it knows.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..schemas.instrument import Instrument
from ..schemas.structure import Structure

#: The groups, in the order the menu lists them (the maintainer, 2026-12-18).
GROUP_ORDER: tuple[str, ...] = ("general", "lab", "series", "magnetic")

#: Each preset's group.  Keys are held equal to ``PLAN_PRESETS`` by a test.
PLAN_GROUPS: dict[str, str] = {
    "mccusker_default": "general",
    "mccusker_structural": "general",
    "profile_only": "general",
    "pawley_default": "general",
    "lab_bragg_brentano": "lab",
    "lab_calibrate": "lab",
    "lab_sample_refine": "lab",
    "series_sample_refine": "series",
    "magnetic_structural": "magnetic",
    "magnetic_width": "magnetic",
}

#: A stated geometry other than Bragg-Brentano, in the words a reason uses.
_GEOMETRY_WORDS = {
    "debye_scherrer": "a Debye-Scherrer capillary",
    "flat_plate_transmission": "a flat plate in transmission",
}


def _not_a_tube(instrument: Instrument) -> str | None:
    """Why the source is no X-ray tube, or ``None`` when it may be one."""
    from ..background import identify_anode

    source = instrument.source
    if source.kind != "xray_cw":
        return "For an X-ray tube. This project's source is neutrons."
    lines = source.lines
    if len(lines) == 1 and identify_anode(lines[0].wavelength.value) is None:
        return (f"For an X-ray tube. This project's one wavelength, "
                f"{lines[0].wavelength.value:.4f} Å, is no tube's Kα1.")
    return None


def unavailable(name: str, *, instrument: Instrument, structure: Structure,
                n_series: int) -> str | None:
    """Why the open project cannot use preset ``name``, or ``None``.

    ``n_series`` is how many patterns are staged under Series.  The reason is
    two short sentences: what the plan is for, then what the project has.
    """
    group = PLAN_GROUPS[name]
    if group == "lab":
        why = _not_a_tube(instrument)
        if why:
            return why
        stated = _GEOMETRY_WORDS.get(instrument.geometry.kind)
        if name == "lab_bragg_brentano" and stated:
            return f"For a Bragg-Brentano flat plate. This project's geometry is {stated}."
        return None
    if group == "series" and n_series < 2:
        return "For a series. Stage two patterns or more under Series first."
    if group == "magnetic" and not any(
            atom.moment is not None for phase in structure.phases for atom in phase.atoms):
        return "For a magnetic structure. No atom in this project carries a moment."
    return None


def menu_plans(plans: Sequence[dict], *, instrument: Instrument | None = None,
               structure: Structure | None = None, n_series: int = 0) -> list[dict]:
    """``plans`` (``capabilities()``'s rows) in the menu's order.

    Each row gains ``group`` and ``unavailable``, the reason or ``None``.  With
    no project open every reason is ``None``, since there is nothing to judge.
    """
    rank = {group: i for i, group in enumerate(GROUP_ORDER)}
    ordered = sorted(enumerate(plans), key=lambda pair: (rank[PLAN_GROUPS[pair[1]["name"]]], pair[0]))
    out = []
    for _, row in ordered:
        name = row["name"]
        why = (None if instrument is None or structure is None else
               unavailable(name, instrument=instrument, structure=structure, n_series=n_series))
        out.append({**row, "group": PLAN_GROUPS[name], "unavailable": why})
    return out
