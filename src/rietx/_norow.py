"""Why a result has no row for a parameter path, in words (WP-2422).

:attr:`RefinementResult.parameters` lists what a fit could move, so a held or
fixed parameter is absent from it (WP-1999), and a caller reading one got
``KeyError: 'phases.0.cell.a'`` and no cause.  :func:`no_row` reads the cause
off the record the result already carries, the stages and the diagnostics.

A result does not list its model's fixed parameters.  So a path no stage
touched, under a name rietx has, may be fixed or may be missing from this
model, and the message says both.  Only a name outside the parameter
vocabulary (:func:`rietx.help.help_key_for`) is called wrong.

The package is imported lazily, as :mod:`rietx.schemas` reads this module.
"""

from __future__ import annotations

import re
from fnmatch import fnmatchcase
from typing import TYPE_CHECKING

from . import _atom_paths
from ._nearmiss import did_you_mean, quoted

if TYPE_CHECKING:
    from .schemas.results import RefinementResult, StageResult

#: the diagnostics whose message opens with the reason a stage held a path
#: (``StageResult.held``), quoted where one names the path
HOLD_CODES = ("PHASE_UNCONSTRAINED", "SCALE_B_INSEPARABLE", "INSTRUMENT_WIDTH_HELD")

_SCOPE = re.compile(r"^pattern\.(\d+)\.")
_PHASE = re.compile(r"^phases\.(\d+)\.")


def _bare(path: str) -> str:
    return _SCOPE.sub("", path)


def no_row(path: str, result: RefinementResult) -> str:
    """The message for ``path``, which no row of ``result.parameters`` carries."""
    rows = [p.path for p in result.parameters]
    if any(c in path for c in "*?["):
        hits = [r for r in rows if fnmatchcase(r, path)]
        return (f"{path!r} is a pattern, and this call takes one path; "
                + (f"it matches {_some(hits)}." if hits else "it matches no row."))
    if (scope := _other_scope(path, rows, len(result.patterns))) is not None:
        return scope
    ref = "JointRefinement" if result.patterns else "Refinement"
    table = f"{ref}.parameters() lists every parameter with its value and why it is fixed."
    if (why := _recorded(path, result)) is not None:
        return f"{path!r} has no row in this result: {why} {table}"
    if _atom_paths.is_numbered(path):
        tail = path.rpartition("atoms.")[2].partition(".")[2]
        like = [r for r in rows if (at := _atom_paths.split(_bare(r))) and at.rest == tail]
        return (f"{path!r} names an atom by its place in the list, and a path names it "
                f"by its label{f', as {_some(like)}' if like else ''}. {table}")
    known = [*rows, *(p for sr in result.stages or []
                      for p in (*sr.held, *sr.fixed, *sr.blocked_by_hold))]
    # `cell_volumes` has one entry per phase of the model, in every mode
    if (wrong := no_such_name(path, known, len(result.cell_volumes or ()))) is not None:
        return f"{wrong} {table}"
    # a variable's name is the caller's own, so only there can a known family
    # hide a typo; a nearest row says nothing about a fixed schema name
    hint = did_you_mean(path, rows, n=1) if _bare(path).startswith("vars.") else ""
    return (f"{path!r} has no row in this result: the fit kept it, or what it is "
            f"tied to, fixed, or the model has no such parameter{'; ' + hint if hint else '.'} "
            f"{table}")


def _some(paths: list[str], n: int = 3) -> str:
    more = len(paths) - n
    return (quoted(paths, conjunction="and") if more <= 0
            else f"{', '.join(map(repr, paths[:n]))} and {more} more")


def _other_scope(path: str, rows: list[str], n_patterns: int) -> str | None:
    """A joint fit's row under its other spelling, shared against per pattern."""
    bare = _bare(path)
    if bare != path:
        h = int(_SCOPE.match(path).group(1))
        if n_patterns and h >= n_patterns:
            return (f"{path!r} has no row in this result: the fit has {n_patterns} "
                    f"patterns, pattern.0 to pattern.{n_patterns - 1}.")
        if bare not in rows:
            return None
        if not n_patterns:
            # `for_pattern(h)` keeps no h, so whether `bare` is the row asked
            # for or another pattern's cannot be told from here
            return (f"{path!r} has no row in this result, which covers one pattern "
                    f"and names its rows without one; the row is {bare!r}, for the "
                    "pattern this result covers.")
        return (f"{path!r} has no row in this result; the row is {bare!r}, with no "
                "pattern in its name.")
    per = [r for r in rows if r != path and _bare(r) == path]
    return (f"{path!r} has no row in this result; each pattern has its own: "
            f"{_some(per)}." if per else None)


def _recorded(path: str, result: RefinementResult) -> str | None:
    """What the last stage to name ``path`` did with it, or ``None``.

    A result drawn again at a step of the history has no stage records
    (``stages`` is ``None``, WP-1990), so there only the mode can say."""
    records = result.stages or []
    bare = _bare(path)

    def named(recorded: str) -> bool:
        # a shared path is recorded bare and a pattern's own is scoped, in a
        # joint result and in its per-pattern views alike
        return (recorded in (path, bare)
                or (path == bare and _bare(recorded) == bare))

    def source(sr: StageResult) -> str | None:
        """The held column that kept ``path`` still, itself or what it follows."""
        return next((q for q in sr.held
                     if named(q) or any(map(named, sr.held_reach.get(q, ())))), None)

    def first(recorded: list[str]) -> str | None:
        return next(filter(named, recorded), None)

    def it(recorded: str) -> str:
        # a one-pattern view keeps every pattern's stage records, so a path
        # recorded under another name is quoted as recorded
        return "it" if recorded == path else repr(recorded)

    for sr in reversed(records):
        if (held := source(sr)) is not None:
            stages = [s.name for s in records if source(s) is not None]
            follows = "" if named(held) else ", which sets it"
            return (f"the fit did not measure it. Stage{'' if len(stages) == 1 else 's'} "
                    f"{quoted(stages, conjunction='and')} held {it(held)}{follows}."
                    + _quote(held, result))
        if (fixed := first(sr.fixed)) is not None:
            return f"stage {sr.name!r} fixed {it(fixed)}, through its turn_off."
        if any(map(named, sr.cell_reset or ())):
            return (f"its cell ran away in stage {sr.name!r}, which put it back at "
                    "its starting value and held it (CELL_RUNAWAY).")
        if any(map(named, sr.fixed_by_mode)):
            if result.mode == "rietveld":
                return "its phase's intensities setting keeps it fixed."
            return f"a fit with mode={result.mode!r} keeps it fixed."
        if (blocked := first(sr.blocked_by_hold)) is not None:
            # the λ–cell fence's refusal is recorded there too (WP-2148)
            if declined := _quote(blocked, result, ("WAVELENGTH_NOT_FREED",)):
                before = [s.name for s in result.stages if first(s.freed)]
                return (f"stage {before[-1]!r} refined it and a later stage left it "
                        "fixed, so the fit's answer does not measure it." if before
                        else "the fit did not measure it.") + declined
            # and one another stage freed has no finding: an earlier stage's
            # record, or none, says more than a hold nobody made
            if (_bare(blocked).endswith(".wavelength")
                    and not _quote(blocked, result, ("HOLD_BLOCKED_PLAN",))):
                continue
            return (f"{it(blocked)} was set to stay fixed (vary=False, or a hold), so "
                    f"stage {sr.name!r} did not refine it.")
    if result.mode != "rietveld":
        from .refine import mode_fixed_path
        if mode_fixed_path(bare, result.mode):
            return f"a fit with mode={result.mode!r} keeps it fixed."
    elif (phase := _PHASE.match(bare)) is not None and result.qpa is not None:
        # a phase fitted by Pawley beside Rietveld ones (WP-2062)
        from .refine import mode_fixed_path
        ip, rows = int(phase.group(1)), result.qpa.phases
        if (ip < len(rows) and rows[ip].name in result.qpa.structure_free_phases
                and mode_fixed_path(bare, "pawley")):
            return "its phase's intensities setting keeps it fixed."
    return None


def _quote(held: str, result: RefinementResult,
           codes: tuple[str, ...] = HOLD_CODES) -> str:
    """The first sentence of the diagnostic that says why ``held`` was held."""
    for d in result.diagnostics:
        if d.code in codes and held in d.where:
            first = re.split(r"\.\s+(?=[A-Z])", d.message, maxsplit=1)[0]
            return f" {d.code}: {first.rstrip('.')}."
    return ""


def no_such_name(path: str, known: list[str], n_phases: int) -> str | None:
    """The refusal of a path that can be no parameter of this model, or ``None``.

    ``known`` is what the near match is drawn from, and ``n_phases`` is the
    model's phase count, 0 where the record does not carry it."""
    from .help import help_key_for
    from .params.vector import retired_spelling

    bare = _bare(path)
    phase = _PHASE.match(bare)
    if phase is not None and n_phases and int(phase.group(1)) >= n_phases:
        return (f"{path!r} names no parameter: the model has {n_phases} "
                f"phase{'' if n_phases == 1 else 's'}, counted from phases.0.")
    if (current := retired_spelling(path)) is not None:
        return f"{path!r} is a retired name, now spelled {current!r}."
    if help_key_for(bare) is not None:
        return None
    hint = did_you_mean(path, known, n=1)
    return f"{path!r} names no parameter{'; ' + hint if hint else '.'}"
