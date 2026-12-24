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


def intensities_not_written(diagnostics: list | None, structure, *, file: str,
                            program: str) -> None:
    """Name each phase whose peak intensities rietx does not take from its atoms.

    Such a phase is marked in ``Phase.intensities``, and each mark has its own
    note.  ``"pawley"`` refines the intensities.  ``"extracted"`` holds them
    while the scale refines, to reach a weight fraction, so a fit there with
    free intensities would lose what the phase is for.  FullProf's counterpart
    is ``Jbt = 3``: intensities held as a file gives them (``Irf = 2``) and the
    scale refined (``docs/practice.md`` § A structure-free phase beside a
    structural one).  The table is |F|² (:meth:`rietx.Refinement.extracted_phase`),
    and which form a ``Jbt = 3`` file expects is not checked.  No GSAS
    counterpart is known here.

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
             "GSAS": f"{check}. A fit without a structure there gives the phase "
                     "no meaningful weight fraction."}[program]),
    }
    for kind, (how, suggestion) in kinds.items():
        phases = [(i, ph) for i, ph in enumerate(structure.phases)
                  if ph.intensities == kind]
        if not phases:
            continue
        where = [f"phases.{i}.intensities" for i, _ in phases]
        record(where, "Peak intensities", "computed from the atoms")
        names = and_list([repr(ph.name) for _, ph in phases])
        not_written(
            diagnostics, where=where, file=file,
            what=f"the peak intensities of {names}, {how}",
            instead=f"{program} computes them from the atoms in the file instead.",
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
