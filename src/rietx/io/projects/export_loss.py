"""What a project writer does with a setting its format cannot state (WP-2378).

A writer refuses such a setting by default, because the file would compute a
different pattern from rietx's (``io/CLAUDE.md`` § Project writers).  The
maintainer ruled on 2026-12-17 that an export should still be possible:
"They should then still be allowed to export the file, just without those
settings (closest equivalent offered)."  So each writer takes ``strict=``.
``strict=True`` (the default) keeps the refusal.  ``strict=False`` writes the
closest equivalent the format has, or leaves the setting out, and names each
one in ``diagnostics=`` as :data:`CODE`, the way a pattern reader names a
repair.

The keyword name is provisional: new API names are the maintainer's.

The GUI's export dialog lists the same settings in a compact form (the
maintainer's ruling of 2026-12-17: "Not exported:" then a structured list).
Each site that names a setting also states it as a :class:`Loss`: the setting
in a few words, and the closest equivalent the file holds, if any.  A
:class:`Loss` is recorded only inside :func:`collecting`, which the GUI opens
around one write, so a Python caller's diagnostics are unchanged.  The words
sit beside the message they shorten, at the site, rather than in a table read
back from the message.

What a writer never writes is a third case (WP-1911, #2582): a fitted
background in a ``.pcr``, which this package does not translate into
FullProf's points, polynomials or Chebyshev series, or a sample width in a
``.EXP`` written with no histogram.  Refusing it would refuse nearly every
export, so :func:`not_written` names it at either ``strict``.

A loss that leaves the calculated pattern alone is named the same way, and
never refused: a restraint or a rigid body (:func:`constraints_left_out`) and
a refine flag (:func:`flags_left_out`) say what a refinement may do, and the
file computes rietx's pattern without them (WP-1911).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from ...schemas.common import Diagnostic
from ...schemas.structure import is_scaffold_phase

#: The code every writer uses for a setting it changed (warning): the other
#: program computes a different pattern from the file than rietx computes from
#: the model.
CODE = "EXPORT_SETTING_CHANGED"
#: The code for a setting the file states exactly for the other program, in a
#: form rietx's own reader of that format refuses (info): a different
#: consequence, so a different code rather than a level on one.
CODE_READ_BACK = "EXPORT_NOT_READ_BACK"
#: The code for what the model carries and the file leaves out at either
#: ``strict`` (warning), because refusing it would refuse nearly every export.
CODE_NOT_WRITTEN = "EXPORT_FIELD_NOT_WRITTEN"


@dataclass(frozen=True)
class Loss:
    """One setting a file does not state as rietx computes it, as the export
    dialog lists it (WP-2378).

    ``where`` holds the setting's dot-paths: the first one places the line
    under the instrument or under a phase, and atom paths add the atoms'
    labels.  ``setting`` names it in a few words, without the phase or the
    atoms.  ``instead`` is the closest equivalent the file holds, as a short
    phrase ("as TCH pseudo-Voigt"); ``None`` means the file leaves it out.
    """

    where: tuple[str, ...]
    setting: str
    instead: str | None = None


_LOSSES: ContextVar[list | None] = ContextVar("export_losses", default=None)


@contextmanager
def collecting() -> Iterator[list]:
    """Collect every :class:`Loss` the writers record during the block."""
    losses: list = []
    token = _LOSSES.set(losses)
    try:
        yield losses
    finally:
        _LOSSES.reset(token)


def record(where, setting: str, instead: str | None = None) -> None:
    """Record one :class:`Loss` inside :func:`collecting`; outside it, nothing.

    A site calls it beside the diagnostic that names the same setting in full.
    """
    losses = _LOSSES.get()
    if losses is not None:
        paths = (where,) if isinstance(where, str) else tuple(where)
        losses.append(Loss(paths, setting, instead))


def refuse_without_atoms(structure, verb: str) -> None:
    """Refuse a phase that states a cell and no atoms, whatever ``strict`` is.

    Its one atom is a placeholder
    (:func:`~rietx.schemas.structure.lebail_scaffold`), and the other program
    would calculate intensities from it.  A setting has a closest equivalent to
    write.  Atoms nobody stated have none.
    """
    bare = [ph.name for ph in structure.phases if is_scaffold_phase(ph)]
    if bare:
        one = len(bare) == 1
        raise ValueError(
            f"{verb}: phase{'' if one else 's'} {', '.join(map(repr, bare))} "
            f"state{'s' if one else ''} a cell and no atoms, and the file states "
            "a structure. Give the phase its atoms, or remove it from the "
            "structure you write")


def check_strict(strict: bool, diagnostics: list | None) -> None:
    """Refuse ``strict=False`` with nowhere to say what changed, before any work.

    The likeliest misuse of the keyword: a file that silently lacks a setting
    reads as a faithful export (Rule 4's API test).
    """
    if strict not in (True, False):
        raise ValueError(f"strict must be True or False, not {strict!r}")
    if not strict and diagnostics is None:
        raise ValueError(
            "strict=False writes a file without the settings its format cannot "
            "state, and names each one in diagnostics=. Pass diagnostics=[] to "
            "receive that list")


def setting_changed(strict: bool, diagnostics: list | None, refusal: str, *,
                    where: str, message: str, level: str = "warning",
                    setting: str | None = None,
                    instead: str | None = None) -> None:
    """Raise ``refusal`` under ``strict``, else record ``message`` and return.

    ``message`` names the setting with its value, then what the file holds
    instead, in short sentences.  ``setting`` and ``instead`` are the same
    fact in the export dialog's compact form (:class:`Loss`).  A warning
    always carries ``setting``.  An info note does not: the other program
    computes the file exactly, and only rietx's own reader declines it, so the
    dialog does not list it.  The caller then writes the substitute it names.
    """
    if strict:
        raise ValueError(refusal)
    assert diagnostics is not None  # check_strict ran first
    if level != "info":
        if setting is None:
            raise TypeError("a lost setting names itself for the export "
                            "dialog: pass setting=")
        record(where, setting, instead)
    if level == "info":
        diagnostics.append(Diagnostic(level="info", code="EXPORT_NOT_READ_BACK",
                                      where=[where], message=message))
    else:
        diagnostics.append(Diagnostic(level="warning", code="EXPORT_SETTING_CHANGED",
                                      where=[where], message=message))


def not_written(diagnostics: list | None, *, where, file: str, what: str,
                instead: str, suggestion: str) -> None:
    """Name what ``file`` leaves out, whatever ``strict`` is (#2582).

    ``what`` completes "The {file} does not state …".  ``instead`` is a
    few sentences: what stands in its place, and whether it is held.
    ``suggestion`` is what to do in the other program.  With no list to
    append to it says nothing, as every other writer note does.  The site
    calls :func:`record` for the export dialog itself, one line per setting.
    """
    if diagnostics is not None:
        diagnostics.append(Diagnostic(
            level="warning", code="EXPORT_FIELD_NOT_WRITTEN",
            message=f"The {file} does not state {what}. {instead}",
            suggestion=suggestion, where=list(where)))


def and_list(words: list[str]) -> str:
    """``a``, ``a and b`` or ``a, b and c``, for a message."""
    return " and ".join(filter(None, [", ".join(words[:-1]), words[-1]]))


#: What a peak equation's target is called in a message.
_TARGET_WORDS = {
    "lor_fwhm": "Lorentzian width",
    "gauss_fwhm": "Gaussian width",
    "gauss_fwhm_squared": "Gaussian width",
    "shift": "peak position",
    "intensity_factor": "peak intensity",
}


def peak_equations(structure=None, instrument=None) -> list[tuple[str, str]]:
    """``(path, words)`` of each declared peak equation, for a file without it.

    Declared is the test, as it is for the peak tail
    (:func:`~rietx.schemas.instrument.tail_in_use`), whatever the equation
    evaluates to.  A ``tail_extent`` is that tail, which each writer names on
    its own, so it is left out here.  A ``Table1D`` needs no name of its own:
    only an equation reads one.
    """
    owners = [(f"phases.{i}", f" of {ph.name!r}", ph)
              for i, ph in enumerate(structure.phases if structure else [])]
    if instrument is not None:
        owners.append(("instrument", "", instrument))
    return [(f"{base}.peak_equations.{j}",
             f"peak equation on the {_TARGET_WORDS[eq.target]}{whose} "
             f"({eq.target} = {eq.expression})")
            for base, whose, owner in owners
            for j, eq in enumerate(owner.peak_equations)
            if eq.target != "tail_extent"]


#: A peak equation's line in the export dialog.
PEAK_EQUATION = "Peak equation"


def lose_peak_equations(lose, rows, *, program: str) -> None:
    """Hand each row of :func:`peak_equations` to ``lose``, which is
    :func:`lost` or a writer's own :func:`setting_changed`: the file would
    compute a different pattern, so it is refused under ``strict``."""
    for path, words in rows:
        lose(f"{path} is a {words}, and this writer does not state one in "
             f"{program}, so the file would compute a different pattern. "
             f"Refine without the equation, or pass strict=False with "
             f"diagnostics=[] to write the file without it",
             where=path, setting=PEAK_EQUATION,
             message=f"{words[0].upper()}{words[1:]}. The file states none.")


def absorption_in_use(geometry) -> tuple[str, str, str] | None:
    """``(path, why, how to switch it off)`` where rietx applies an absorption
    correction, else None.  The third is empty on a transmission plate.

    Stated or implied (``CompiledModel._absorption``): a ``mu_r`` above 0; a
    capillary radius, from which rietx estimates one; a ``mu_t`` or a thickness
    on a plate; and a transmission plate's volume factor, which always acts and
    so has no switch (:func:`plate_factor_alone`).
    """
    name = "mu_t" if geometry.mu_t is not None else "thickness_mm"
    clear = " and ".join(f"instrument.geometry.{n}" for n in ("mu_t", "thickness_mm")
                         if getattr(geometry, n) is not None)
    if geometry.kind == "debye_scherrer":
        off = "Set instrument.geometry.mu_r to 0 to switch it off in rietx"
        if geometry.mu_r:
            return ("instrument.geometry.mu_r",
                    f"instrument.geometry.mu_r is {geometry.mu_r!r}", off)
        if geometry.mu_r is None and geometry.capillary_radius_mm is not None:
            return ("instrument.geometry.capillary_radius_mm",
                    "instrument.geometry.capillary_radius_mm is declared, "
                    "so rietx estimates a mu_r from the composition", off)
    elif geometry.kind == "flat_plate_transmission":
        why = ("instrument.geometry.kind is 'flat_plate_transmission', "
               "whose sec(theta) volume factor rietx always applies")
        if plate_factor_alone(geometry):
            return "instrument.geometry.kind", why, ""
        return (f"instrument.geometry.{name}",
                f"{why}, and {clear} adds the plate's absorption", "")
    elif clear:
        return (f"instrument.geometry.{name}",
                f"{clear} {'are' if ' and ' in clear else 'is'} declared, so "
                "rietx applies a finite-thickness reflection correction",
                f"Set {clear} to None to switch it off in rietx")
    return None


def automatic_slit_in_use(geometry) -> tuple[str, str, str] | None:
    """``(path, refusal, message)`` where rietx multiplies the pattern by the
    sin(theta) of an automatic divergence slit, which no writer states."""
    if geometry.divergence_slit != "automatic":
        return None
    return ("instrument.geometry.divergence_slit",
            "instrument.geometry.divergence_slit is 'automatic', so rietx "
            "multiplies every reflection by sin(theta), and this writer states "
            "no such factor, so the file would compute a different pattern",
            "Automatic divergence slit. The file states none.")


#: What a loss line calls the overspill correction.
OVERSPILL = "Beam overspill correction"


def overspill_in_use(geometry) -> tuple[str, str, str] | None:
    """``(path, refusal, message)`` where rietx weakens the peaks below the
    angle at which the beam grows longer than the specimen."""
    if geometry.specimen_length_mm is None:
        return None
    return ("instrument.geometry.specimen_length_mm",
            f"instrument.geometry.specimen_length_mm is "
            f"{geometry.specimen_length_mm:g}, so rietx weakens every "
            f"reflection at an angle where the beam is longer than that, and "
            f"this writer states no such factor, so the file would compute a "
            f"different pattern",
            "Beam overspill correction. The file states none.")


def plate_factor_alone(geometry) -> bool:
    """Whether a transmission plate's sec(theta) volume factor is all that
    :func:`absorption_in_use` finds: the geometry with no absorption stated."""
    return (geometry.kind == "flat_plate_transmission" and not geometry.mu_t
            and geometry.thickness_mm is None)


def _left_out(diagnostics: list | None, code: str, *, message: str,
              suggestion: str, where: list[str]) -> None:
    """Append one note under the writer's own ``code``, as :func:`not_written`."""
    if diagnostics is not None:
        diagnostics.append(Diagnostic(level="warning", code=code, message=message,
                                      suggestion=suggestion, where=where))


def constraints_left_out(diagnostics: list | None, structure, *, code: str,
                         file: str, program: str) -> None:
    """Name the restraints and rigid bodies ``file`` does not state.

    Neither moves the calculated pattern, so no writer refuses one.
    """
    where, counts, bodies = [], [], []
    for i, ph in enumerate(structure.phases):
        if ph.restraints:
            where.append(f"phases.{i}.restraints")
            counts.append(f"{len(ph.restraints)} on {ph.name!r}")
            record(where[-1], "Restraints")
        for b, body in enumerate(ph.rigid_bodies):
            where.append(f"phases.{i}.rigid_bodies.{b}")
            bodies.append(f"{body.name!r} of {ph.name!r}")
            record(where[-1], "Rigid body", "as separate atoms")
    if structure.restraints:
        # a restraint across phases is the structure's (WP-1942)
        where.append("restraints")
        counts.append(f"{len(structure.restraints)} across phases")
        record("restraints", "Restraints")
    if not where:
        return
    what = []
    if counts:
        what.append(f"the restraints ({', '.join(counts)})")
    if bodies:
        what.append(f"the rigid bod{'y' if len(bodies) == 1 else 'ies'} "
                    f"{and_list(bodies)}")
    atoms = (" It lists a rigid body's atoms one by one, where the body puts them."
             if bodies else "")
    advice = []
    if counts:
        advice.append(f"Set the restraints in {program} if you want them there too.")
    if bodies:
        advice.append(f"Define the rigid bod{'y' if len(bodies) == 1 else 'ies'} in "
                      f"{program} if you want a rigid body there, or free the atoms.")
    them = "it" if not counts and len(bodies) == 1 else "them"
    _left_out(
        diagnostics, code, where=where,
        message=(f"The {file} does not state {and_list(what)}.{atoms} The "
                 f"calculated pattern does not depend on {them}, and {program} "
                 f"refines without {them}."),
        suggestion=" ".join(advice))


def flags_left_out(diagnostics: list | None, structure, paths, named, *,
                   code: str, file: str, program: str) -> None:
    """Name the refine flags at ``paths``, which ``file`` does not state.

    ``named`` holds the dot-paths of the terms the writer has named as left
    out, whose flags need no second note.  A peak equation, a peak tail and a
    monochromator box are always named where one is declared, under paths that
    are not the start of their coefficients', so those are left out by name.
    """
    from ...help import _setting_words

    paths = [p for p in paths if ".peak_equations." not in p
             and not p.startswith("instrument.profile.box_")
             and not any(p == w or p.startswith(f"{w}.") for w in named)]
    if not paths:
        return
    groups: dict[str, list[str]] = {}
    for path in paths:
        owner = ".".join(path.split(".")[:2]) if path.startswith("phases.") else ""
        groups.setdefault(owner, []).append(path)
    for group in groups.values():
        record(group, "Refine flags of "
               + _setting_words(group, start=False, place=False))
    one = len(paths) == 1
    _left_out(
        diagnostics, code, where=paths,
        message=(f"The {file} does not state the refine flag{'' if one else 's'} "
                 f"of the {_setting_words(paths, structure, start=False)}, so "
                 f"{program} does not refine {'it' if one else 'them'}."),
        suggestion=(f"If you want {'it' if one else 'them'} refined there, free "
                    f"{'it' if one else 'each'} in {program} where it can be."))


def background_freed(diagnostics: list, paths: list[str]) -> None:
    """Name the held background coefficients a TOPAS file refines all the same."""
    if not paths:
        return
    terms = [p.rsplit(".", 1)[-1] for p in paths]
    words = f"background coefficient{'s' if len(terms) > 1 else ''} {and_list(terms)}"
    record(paths, f"Held {words}", "as refined")
    _left_out(
        diagnostics, "TOPAS_FIELD_NOT_WRITTEN", where=paths,
        message=(f"The .inp does not state that rietx holds {words}. TOPAS's "
                 f"bkg takes one refine flag for every coefficient, so TOPAS "
                 f"refines them all."),
        suggestion="Free or hold every coefficient in rietx before you compare "
                   "refinements.")


def intensities_not_written(diagnostics: list | None, structure, *, file: str,
                            program: str, code: str = CODE_NOT_WRITTEN) -> None:
    """Name each phase whose peak intensities rietx does not take from its atoms.

    Such a phase is marked in ``Phase.intensities``, and each mark has its own
    note.  ``"pawley"`` refines the intensities.  ``"extracted"`` holds them
    while the scale refines, to reach a weight fraction, so a fit there with
    free intensities would lose what the phase is for.  FullProf's counterpart
    is ``Jbt = 3``: intensities held as a file gives them (``Irf = 2``) and the
    scale refined (``docs/practice.md`` § A structure-free phase beside a
    structural one).  The table is |F|² (:meth:`rietx.Refinement.extracted_phase`),
    and which form a ``Jbt = 3`` file expects is not checked.  TOPAS's is an
    ``hkl_Is`` phase, whose weight fraction needs a cell mass and volume stated
    (same section).  GSAS-II leaves a Pawley phase out of its mass fractions,
    and no GSAS counterpart is known here.

    The phase has atoms of its own, since
    :func:`refuse_without_atoms` stopped one with only the placeholder.  The
    file states those atoms, so the other program computes these intensities
    from atoms the fit did not use.  A phase that ``fit(mode="pawley")`` or
    ``"lebail"`` treated as structure-free is not named, because nothing in
    the ``Structure`` records the mode.
    """
    check = f"Before you refine in {program}, check the phase's atoms in the file"
    kinds = {
        "pawley": ("which rietx fits without a structure",
                   f"{check}, or fit the phase without a structure there too."),
        "extracted": (
            "which rietx holds as |F|² extracted from another fit while the "
            "scale refines",
            {"FullProf": "In FullProf, give the phase the same intensities in a "
                         "reflection file, in the form FullProf reads, and "
                         "refine its scale (Jbt = 3 with Irf = 2).",
             "TOPAS": "In TOPAS, give the phase the same intensities as an hkl_Is "
                      "phase, in the form TOPAS reads, and refine its scale. A "
                      "weight fraction there needs the cell mass and volume stated.",
             }.get(program, f"{check}. A fit without a structure there gives the "
                            "phase no meaningful weight fraction.")),
    }
    for kind, (how, suggestion) in kinds.items():
        phases = [(i, ph) for i, ph in enumerate(structure.phases)
                  if ph.intensities == kind]
        if not phases:
            continue
        where = [f"phases.{i}.intensities" for i, _ in phases]
        record(where, "Peak intensities", "computed from the atoms")
        names = and_list([repr(ph.name) for _, ph in phases])
        _left_out(
            diagnostics, code, where=where,
            message=(f"The {file} does not state the peak intensities of {names}, "
                     f"{how}. {program} computes them from the atoms in the file "
                     f"instead."),
            suggestion=suggestion)


# The TOPAS and GSAS writers reach their refusals through several helper
# layers, so the policy rides in a context variable that the public writer sets
# for the length of one write, rather than as a keyword through every helper.
_POLICY: ContextVar[tuple[bool, list | None]] = ContextVar(
    "export_loss_policy", default=(True, None))


@contextmanager
def policy(strict: bool, diagnostics: list | None):
    """Hold ``strict`` and ``diagnostics`` for :func:`lost` during one write."""
    check_strict(strict, diagnostics)
    token = _POLICY.set((strict, diagnostics))
    try:
        yield
    finally:
        _POLICY.reset(token)


def export_strict() -> bool:
    """Whether the write :func:`policy` holds is strict (True outside one)."""
    return _POLICY.get()[0]


def lost(refusal: str, *, where: str, message: str, level: str = "warning",
         setting: str | None = None, instead: str | None = None) -> None:
    """:func:`setting_changed` under the policy :func:`policy` set (strict
    outside one, so a helper called directly keeps refusing)."""
    strict, diagnostics = _POLICY.get()
    setting_changed(strict, diagnostics, refusal, where=where, message=message,
                    level=level, setting=setting, instead=instead)
