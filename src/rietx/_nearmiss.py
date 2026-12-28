"""The one "did you mean" in the package: a missing name answered with the closest real one.

These surfaces answer a name that does not exist with the name that does: a
top-level attribute (``rietx.__getattr__``), a schema field read
(``schemas.common.Base.__getattr__``) or typed into a constructor or a stored
document (``schemas.common._name_the_likely_word``, WP-2421), a word of a
``.rxt`` document (``gui.textdoc``), a ``rietx`` command or option (``cli``), a
recipe field (``io.recipe``), a ``Stage``/``RefinementPlan`` field
(``strategy.staged``), and a stage ``turn_on`` path that names no parameter
(``STAGE_PATH_UNKNOWN``, WP-1414).  The ``Refinement`` verbs that take a
path answer an unknown one through it too (``refine._path_hint``, WP-1951).
They share this module so that "closest"
means one thing everywhere, and a change to it is one edit.

Standard-library only and importing nothing from the package, because
``rietx/__init__.py`` reaches it before anything else is built.

**Case is folded before the ratio.**  ``difflib`` is case-sensitive, so on a
dot path it answered ``instrument.profile.U`` — Caglioti's U as every paper
writes it — with ``instrument.profile.y``, a real path one character away and
the wrong parameter.  An exact match up to case is therefore offered first; the
``difflib`` ranking (cutoff 0.6, the value all three older call sites used)
fills the rest.

**A word the package spells two ways is offered under its other spelling**
(WP-1913, #728 item 5).  An estimated standard deviation is ``stderr`` on
``RefinedParameter``, the geometry rows and QPA's ``weight_fraction_stderr``,
and ``esd`` on ``ParameterRow`` and the parametric rows.  ``difflib`` scores
``esd`` against ``stderr`` at 0.22, under the cutoff, so
``RefinedParameter(...).esd`` never named the field.  :data:`SYNONYMS` swaps
one dot- or underscore-delimited word at a time.  A candidate equal to a
swapped name up to case comes second, after the case-only match.  The hint is
a pointer and never an alias: the attribute still raises.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Iterable

#: ``difflib.get_close_matches``' own default, and what every call site used
#: before they shared this module
CUTOFF = 0.6

#: one word the package spells two ways, mapped both ways; a pair is added only
#: where both spellings are real field names somewhere in the schemas
SYNONYMS: dict[str, str] = {"esd": "stderr", "stderr": "esd"}

#: a word some names were renamed from, mapped old to new only: a missing name
#: spelled with the old word is offered the real name spelled with the new one.
#: WP-2305 renamed the joint fit's "histogram" to "pattern", so
#: ``result.histograms`` names ``patterns`` and ``for_histogram`` names
#: ``for_pattern``.  WP-2062 renamed the indexer's cell check for the Pawley fit
#: it runs, so ``candidate.lebail`` names ``pawley`` and ``lebail_rwp`` names
#: ``pawley_rwp``; Le Bail names that still describe Le Bail keep the word, and
#: a name that exists is never respelled.  #2020 renamed
#: ``DistortionTotal.driving`` to ``primary``, the word ``IrrepModes`` uses for
#: the same question; ``DistortionCandidate.driving`` exists, so it keeps it.
#: WP-2004 made ``FitReport.unmatched`` the whole list of ``residual_peaks``
RENAMED_WORDS: dict[str, str] = {
    "histogram": "pattern", "histograms": "patterns", "lebail": "pawley",
    "driving": "primary", "unmatched": "residual_peaks",
}


def _respelled(name: str) -> list[str]:
    """``name`` with each :data:`SYNONYMS` or :data:`RENAMED_WORDS` word swapped, one at a time."""
    parts = re.split(r"([._])", name)
    forms = []
    for i, part in enumerate(parts):
        other = SYNONYMS.get(part.casefold()) or RENAMED_WORDS.get(part.casefold())
        if other is not None:
            forms.append("".join(parts[:i] + [other] + parts[i + 1:]))
    return forms


def near_misses(name: str, candidates: Iterable[str], *, n: int = 3) -> list[str]:
    """Up to ``n`` of ``candidates`` closest to ``name``, best first.

    Exact matches up to case come first, then a match under the other
    spelling of a :data:`SYNONYMS` word or the new one of a
    :data:`RENAMED_WORDS` word, then ``difflib``'s ranking at
    :data:`CUTOFF`, without repeats.  Empty when nothing is close, which a
    caller renders as no hint at all rather than as a guess, and for a ``name``
    that is no string (``tree[None]``), so a lookup's own refusal stands.
    """
    if not isinstance(name, str):
        return []
    pool = list(dict.fromkeys(candidates))
    folded = name.casefold()
    exact = [c for c in pool if c.casefold() == folded and c != name]
    forms = {form.casefold() for form in _respelled(name)}
    respelled = [c for c in pool if c.casefold() in forms]
    ranked = difflib.get_close_matches(name, pool, n=n, cutoff=CUTOFF)
    return list(dict.fromkeys(exact + respelled + ranked))[:n]


def quoted(names: Iterable[str], *, conjunction: str = "or") -> str:
    """``'a', 'b' or 'c'``: each name quoted on its own, the last two joined.

    Each name is quoted by itself so a caller can copy any one of them.
    Quoting the joined string made three names read as one that does not exist
    (``'read_pattern, index_pattern, read_topas_inp'``, issue #1837).
    """
    parts = [repr(name) for name in names]
    if len(parts) <= 1:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {conjunction} {parts[-1]}"


def did_you_mean(name: str, candidates: Iterable[str], *, n: int = 3) -> str:
    """``"did you mean 'x'?"`` for the closest candidates, or ``""`` for none.

    Several matches read ``did you mean 'x', 'y' or 'z'?`` (:func:`quoted`).
    """
    close = near_misses(name, candidates, n=n)
    return f"did you mean {quoted(close)}?" if close else ""


def refuse_retired(where: str, given: dict, retired: dict[str, str]) -> None:
    """Raise for a keyword ``where`` does not take, naming its replacement.

    A call that dropped a keyword catches it with ``**retired`` and hands
    ``given`` here.  That catches every unknown keyword, so one ``retired`` does
    not know is refused as Python would refuse it, naming the keyword.
    """
    for name in given:
        if name in retired:
            raise TypeError(f"{where} has no keyword {name!r}: {retired[name]}")
    if given:
        name = next(iter(given))
        raise TypeError(f"{where} got an unexpected keyword argument {name!r}")


def check_choice(argument: str, value: object, choices: Iterable[str]) -> None:
    """Refuse ``value`` for ``argument`` unless it is one of ``choices``.

    The one form every public call uses to refuse a choice it cannot honour,
    before any work (DESIGN § Rules, 4; WP-2302).  The message names the
    argument, every valid choice and the closest one::

        unknown mode 'lebial'; mode takes 'rietveld', 'lebail' or 'pawley';
        did you mean 'lebail'?

    ``choices`` is the live registry (``get_args(Mode)``, ``SOLVERS``,
    ``BACKEND_NAMES``), never a copy of it.
    """
    pool = list(choices)
    if value in pool:
        return
    message = f"unknown {argument} {value!r}; {argument} takes {quoted(pool)}"
    hint = did_you_mean(value, pool, n=1) if isinstance(value, str) else ""
    raise ValueError(f"{message}; {hint}" if hint else message)
